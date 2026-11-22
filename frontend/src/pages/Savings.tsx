import { useMemo, useState } from 'react';
import { useQueries, useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Plus, Trash2, Edit2, TrendingUp } from 'lucide-react';
import { LineChart, Line, BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts';
import { api } from '../api/client';
import { Button } from '../components/Button';
import { Modal } from '../components/Modal';
import { Input } from '../components/Input';
import { Select } from '../components/Select';
import { ProgressBar } from '../components/ProgressBar';
import type { HistoryPoint, SavingsAccount } from '../types';
import { formatDate, parseLocalDate } from '../utils/date';

const MS_PER_DAY = 86400000;
const DAYS_PER_MONTH = 30.44;

// Projects when an account will hit its goal from its own recent
// contribution rate (last 6 months of logged activity, or its full history
// if shorter). Returns null if there's not enough history to trust a rate,
// or if the account isn't currently trending toward its goal.
function projectGoalDate(history: HistoryPoint[], goalAmount: number): { monthsRemaining: number; projectedDate: Date } | null {
  if (history.length < 2) return null;
  const latest = history[history.length - 1];
  if (latest.value >= goalAmount) return null;

  const latestDate = parseLocalDate(latest.date);
  const windowStart = new Date(latestDate);
  windowStart.setMonth(windowStart.getMonth() - 6);
  const windowStartStr = windowStart.toISOString().split('T')[0];

  let reference = history[0];
  for (const point of history) {
    if (point.date <= windowStartStr) reference = point;
    else break;
  }
  const referenceDate = parseLocalDate(reference.date);
  const spanDays = (latestDate.getTime() - referenceDate.getTime()) / MS_PER_DAY;
  if (spanDays < 14) return null; // too little history to trust a rate

  const ratePerMonth = ((latest.value - reference.value) / spanDays) * DAYS_PER_MONTH;
  if (ratePerMonth <= 0) return null;

  const monthsRemaining = (goalAmount - latest.value) / ratePerMonth;
  const projectedDate = new Date(latestDate);
  projectedDate.setDate(projectedDate.getDate() + Math.round(monthsRemaining * DAYS_PER_MONTH));
  return { monthsRemaining, projectedDate };
}

function formatMonthsAway(months: number): string {
  const totalMonths = Math.max(1, Math.round(months));
  const years = Math.floor(totalMonths / 12);
  const remainder = totalMonths % 12;
  if (years === 0) return `${remainder}mo`;
  if (remainder === 0) return `${years}y`;
  return `${years}y ${remainder}mo`;
}

const ACCOUNT_TYPES = [
  { value: 'Savings', label: 'Savings' },
  { value: 'High-Yield Savings', label: 'High-Yield Savings' },
  { value: 'Money Market', label: 'Money Market' },
  { value: 'CD', label: 'CD' },
  { value: 'Checking', label: 'Checking' },
  { value: 'Other', label: 'Other' },
];

function formatMoney(amount: number): string {
  return `$${amount.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

export default function Savings() {
  const queryClient = useQueryClient();
  const [showAddModal, setShowAddModal] = useState(false);
  const [editAccount, setEditAccount] = useState<SavingsAccount | null>(null);
  const [historyAccount, setHistoryAccount] = useState<SavingsAccount | null>(null);

  const { data: historyData = [] } = useQuery({
    queryKey: ['savings-account-history', historyAccount?.id],
    queryFn: () => api.savingsAccounts.history(historyAccount!.id),
    enabled: !!historyAccount,
  });

  const { data: accounts, isLoading } = useQuery({
    queryKey: ['savings-accounts'],
    queryFn: () => api.savingsAccounts.list(),
  });

  // Savings rate over time: % of income saved (Contribution transactions /
  // Income transactions) per month - distinct from the per-account goal
  // projections above, which track balance growth toward a specific target.
  // This tracks the underlying saving behavior regardless of any goal.
  const { data: savingsRateData = [] } = useQuery({
    queryKey: ['savings-rate-history'],
    queryFn: () => api.savingsAccounts.rateHistory(),
  });

  const avgSavingsRate = useMemo(() => {
    const totalIncome = savingsRateData.reduce((sum, p) => sum + p.income, 0);
    const totalContributions = savingsRateData.reduce((sum, p) => sum + p.contributions, 0);
    return totalIncome > 0 ? (totalContributions / totalIncome) * 100 : 0;
  }, [savingsRateData]);

  const latestSavingsRate = savingsRateData[savingsRateData.length - 1]?.savings_rate ?? 0;

  const accountsWithGoals = useMemo(
    () => (accounts ?? []).filter((a) => a.goal_amount && a.goal_amount > 0),
    [accounts]
  );

  const goalHistoryResults = useQueries({
    queries: accountsWithGoals.map((a) => ({
      queryKey: ['savings-account-history', a.id],
      queryFn: () => api.savingsAccounts.history(a.id),
    })),
  });

  const goalProjections = useMemo(() => {
    const map: Record<number, ReturnType<typeof projectGoalDate>> = {};
    accountsWithGoals.forEach((a, i) => {
      const history = goalHistoryResults[i]?.data;
      if (history) map[a.id] = projectGoalDate(history, a.goal_amount!);
    });
    return map;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [accountsWithGoals, goalHistoryResults]);

  const createMutation = useMutation({
    mutationFn: (data: Omit<SavingsAccount, 'id'>) => api.savingsAccounts.create(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['savings-accounts'] });
      queryClient.invalidateQueries({ queryKey: ['pinned-accounts'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      setShowAddModal(false);
    },
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, data }: { id: number; data: Partial<SavingsAccount> }) =>
      api.savingsAccounts.update(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['savings-accounts'] });
      queryClient.invalidateQueries({ queryKey: ['pinned-accounts'] });
      setEditAccount(null);
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => api.savingsAccounts.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['savings-accounts'] });
      queryClient.invalidateQueries({ queryKey: ['pinned-accounts'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
    },
  });

  const handleSubmit = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const formData = new FormData(e.currentTarget);

    const data = {
      name: formData.get('name') as string,
      bank: formData.get('bank') as string || undefined,
      balance: parseFloat(formData.get('balance') as string) || 0,
      interest_rate: parseFloat(formData.get('interest_rate') as string) || 0,
      account_type: formData.get('account_type') as string || undefined,
      opened_date: formData.get('opened_date') as string || undefined,
      notes: formData.get('notes') as string || undefined,
      show_on_home: formData.get('show_on_home') === 'on' ? 1 : 0,
      goal_amount: parseFloat(formData.get('goal_amount') as string) || undefined,
    };

    if (editAccount) {
      updateMutation.mutate({ id: editAccount.id, data });
    } else {
      createMutation.mutate(data);
    }
  };

  const totalBalance = accounts?.reduce((sum, acc) => sum + acc.balance, 0) || 0;

  return (
    <div className="p-6">
      <div className="flex justify-between items-center mb-6">
        <div>
          <h1 className="text-2xl font-bold">Savings Accounts</h1>
          <p className="text-gray-400">
            Total Balance: <span className="text-white font-semibold">{formatMoney(totalBalance)}</span>
          </p>
        </div>
        <Button onClick={() => setShowAddModal(true)}>
          <Plus size={20} className="mr-2" />
          Add Account
        </Button>
      </div>

      {/* Savings Rate Over Time */}
      {savingsRateData.length > 0 && (
        <div className="bg-gray-800 rounded-lg p-4 border border-gray-700 mb-6">
          <div className="flex justify-between items-start mb-4">
            <div>
              <h2 className="text-lg font-semibold">Savings Rate Over Time</h2>
              <p className="text-sm text-gray-400">% of income saved each month (Contributions ÷ Income)</p>
            </div>
            <div className="text-right">
              <div className="text-2xl font-bold text-primary">{avgSavingsRate.toFixed(1)}%</div>
              <div className="text-xs text-gray-400">overall average</div>
            </div>
          </div>
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={savingsRateData}>
              <XAxis
                dataKey="month"
                stroke="#888"
                tick={{ fill: '#888', fontSize: 12 }}
                tickFormatter={(val) => parseLocalDate(`${val}-01`).toLocaleDateString('en-US', { month: 'short', year: '2-digit' })}
              />
              <YAxis stroke="#888" tick={{ fill: '#888', fontSize: 12 }} tickFormatter={(val) => `${val}%`} />
              <Tooltip
                contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                formatter={(value: number, name: string) =>
                  name === 'savings_rate' ? [`${value.toFixed(1)}%`, 'Savings Rate'] : [formatMoney(value), name]
                }
                labelFormatter={(label) => parseLocalDate(`${label}-01`).toLocaleDateString('en-US', { month: 'long', year: 'numeric' })}
              />
              <Bar dataKey="savings_rate" fill="#6bcf7f" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
          <div className="text-xs text-gray-500 mt-2">
            Latest month: <span className="text-gray-300">{latestSavingsRate.toFixed(1)}%</span>
          </div>
        </div>
      )}

      {/* Accounts Grid */}
      <div className="grid grid-cols-2 gap-4">
        {isLoading ? (
          <div className="col-span-2 text-center text-gray-400 py-8">Loading...</div>
        ) : !accounts?.length ? (
          <div className="col-span-2 text-center text-gray-400 py-8">
            No savings accounts. Click "Add Account" to create one.
          </div>
        ) : (
          accounts.map((account: SavingsAccount) => (
            <div
              key={account.id}
              className="bg-gray-800 rounded-lg p-4 border border-gray-700"
            >
              <div className="flex justify-between items-start mb-2">
                <div>
                  <h3 className="font-semibold text-lg">{account.name}</h3>
                  <div className="text-sm text-gray-400">
                    {account.bank && <span>{account.bank} • </span>}
                    {account.account_type}
                  </div>
                </div>
                <div className="flex gap-1">
                  {account.show_on_home ? (
                    <span className="text-xs bg-primary/20 text-primary px-2 py-1 rounded">
                      Tracked
                    </span>
                  ) : null}
                  <button
                    className="p-1 hover:bg-gray-600 rounded"
                    onClick={() => setHistoryAccount(account)}
                    title="History"
                  >
                    <TrendingUp size={16} />
                  </button>
                  <button
                    className="p-1 hover:bg-gray-600 rounded"
                    onClick={() => setEditAccount(account)}
                  >
                    <Edit2 size={16} />
                  </button>
                  <button
                    className="p-1 hover:bg-red-600 rounded"
                    onClick={() => {
                      if (window.confirm(`Are you sure you want to delete "${account.name}"?`)) {
                        deleteMutation.mutate(account.id);
                      }
                    }}
                  >
                    <Trash2 size={16} />
                  </button>
                </div>
              </div>

              <div className="text-2xl font-bold mb-2">
                {formatMoney(account.balance)}
              </div>

              {account.interest_rate ? (
                <div className="text-sm text-gray-400 mb-2">
                  {account.interest_rate}% APY
                </div>
              ) : null}

              {account.goal_amount && account.goal_amount > 0 && (
                <div className="mt-3">
                  <ProgressBar
                    value={(account.balance / account.goal_amount) * 100}
                    color={account.balance >= account.goal_amount ? 'success' : 'primary'}
                  />
                  <div className="text-sm text-gray-400 mt-1">
                    Goal: {formatMoney(account.goal_amount)}
                  </div>
                  {account.balance < account.goal_amount && (
                    goalProjections[account.id] ? (
                      <div className="text-sm text-primary mt-1">
                        On track to reach goal in ~{formatMonthsAway(goalProjections[account.id]!.monthsRemaining)}
                        {' '}({goalProjections[account.id]!.projectedDate.toLocaleDateString('en-US', { month: 'short', year: 'numeric' })})
                      </div>
                    ) : (
                      <div className="text-sm text-gray-500 mt-1">
                        Not enough recent activity to project a goal date
                      </div>
                    )
                  )}
                </div>
              )}
            </div>
          ))
        )}
      </div>

      {/* Add/Edit Modal */}
      <Modal
        isOpen={showAddModal || !!editAccount}
        onClose={() => {
          setShowAddModal(false);
          setEditAccount(null);
        }}
        title={editAccount ? 'Edit Account' : 'Add Savings Account'}
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          <Input
            name="name"
            label="Account Name"
            defaultValue={editAccount?.name}
            required
          />
          <Input name="bank" label="Bank" defaultValue={editAccount?.bank} />
          <Select
            name="account_type"
            label="Account Type"
            options={[{ value: '', label: 'Select type' }, ...ACCOUNT_TYPES]}
            defaultValue={editAccount?.account_type}
          />
          <Input
            name="balance"
            type="number"
            step="0.01"
            label="Balance"
            defaultValue={editAccount?.balance}
            required
          />
          <Input
            name="interest_rate"
            type="number"
            step="0.01"
            label="Interest Rate (%)"
            defaultValue={editAccount?.interest_rate}
          />
          <Input
            name="opened_date"
            type="date"
            label="Opened Date"
            defaultValue={editAccount?.opened_date}
          />
          <Input
            name="goal_amount"
            type="number"
            step="0.01"
            label="Goal Amount (optional)"
            defaultValue={editAccount?.goal_amount}
          />

          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              name="show_on_home"
              defaultChecked={!!editAccount?.show_on_home}
              className="rounded"
            />
            Show on Home Tab
          </label>

          <Input name="notes" label="Notes" defaultValue={editAccount?.notes} />

          <div className="flex gap-2 pt-4">
            <Button
              type="submit"
              variant="success"
              className="flex-1"
              disabled={createMutation.isPending || updateMutation.isPending}
            >
              {editAccount ? 'Save Changes' : 'Add Account'}
            </Button>
            <Button
              type="button"
              variant="secondary"
              onClick={() => {
                setShowAddModal(false);
                setEditAccount(null);
              }}
            >
              Cancel
            </Button>
          </div>
        </form>
      </Modal>

      {/* History Modal */}
      <Modal
        isOpen={!!historyAccount}
        onClose={() => setHistoryAccount(null)}
        title={`${historyAccount?.name ?? ''} History`}
        size="lg"
      >
        {historyData.length > 0 ? (
          <ResponsiveContainer width="100%" height={280}>
            <LineChart data={historyData}>
              <XAxis
                dataKey="date"
                stroke="#888"
                tick={{ fill: '#888', fontSize: 12 }}
                tickFormatter={(val) => parseLocalDate(val).toLocaleDateString('en-US', { month: 'short', year: '2-digit' })}
              />
              <YAxis stroke="#888" tick={{ fill: '#888', fontSize: 12 }} tickFormatter={(val) => `$${(val / 1000).toFixed(1)}k`} />
              <Tooltip
                contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                formatter={(value: number) => [formatMoney(value), 'Balance']}
                labelFormatter={(label) => formatDate(label)}
              />
              <Line type="stepAfter" dataKey="value" stroke="#4a90e2" strokeWidth={2} dot={{ r: 3 }} />
            </LineChart>
          </ResponsiveContainer>
        ) : (
          <p className="text-gray-400 text-sm">
            No activity logged for this account yet. Use "Log Activity" on the Account Activity tab to add contributions, withdrawals, or interest.
          </p>
        )}
      </Modal>
    </div>
  );
}
