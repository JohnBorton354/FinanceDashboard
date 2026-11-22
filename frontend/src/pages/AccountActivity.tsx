import { useState, useEffect } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Plus, Trash2, Edit2 } from 'lucide-react';
import { api } from '../api/client';
import { Button } from '../components/Button';
import { Modal } from '../components/Modal';
import { Input } from '../components/Input';
import { Select } from '../components/Select';
import type { AccountActivityType, AccountActivityEventType, AccountTransaction } from '../types';
import { formatDate } from '../utils/date';

const SAVINGS_EVENT_TYPES: { value: AccountActivityEventType; label: string }[] = [
  { value: 'contribution', label: 'Contribution' },
  { value: 'withdrawal', label: 'Withdrawal' },
  { value: 'interest', label: 'Interest' },
  { value: 'adjustment', label: 'Adjustment' },
];

const LOAN_EVENT_TYPES: { value: AccountActivityEventType; label: string }[] = [
  { value: 'payment', label: 'Payment' },
  { value: 'interest', label: 'Interest Accrued' },
  { value: 'adjustment', label: 'Adjustment' },
];

const EVENT_TYPE_LABELS: Record<AccountActivityEventType, string> = {
  contribution: 'Contribution',
  withdrawal: 'Withdrawal',
  interest: 'Interest',
  payment: 'Payment',
  adjustment: 'Adjustment',
};

const EVENT_TYPE_COLORS: Record<AccountActivityEventType, string> = {
  contribution: 'bg-green-900 text-green-300',
  withdrawal: 'bg-red-900 text-red-300',
  interest: 'bg-yellow-900 text-yellow-300',
  payment: 'bg-blue-900 text-blue-300',
  adjustment: 'bg-gray-600 text-gray-200',
};

function formatMoney(amount: number): string {
  return `$${amount.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

export default function AccountActivity() {
  const queryClient = useQueryClient();
  const [showAddModal, setShowAddModal] = useState(false);
  const [editTarget, setEditTarget] = useState<AccountTransaction | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<AccountTransaction | null>(null);
  const [filterType, setFilterType] = useState<'' | AccountActivityType>('');
  const [formAccountType, setFormAccountType] = useState<AccountActivityType>('savings');

  const { data: savingsAccounts = [] } = useQuery({
    queryKey: ['savings-accounts'],
    queryFn: () => api.savingsAccounts.list(),
  });

  // Includes archived (paid-off) loans - this page's activity log can
  // reference any loan regardless of its current archived status, and
  // without this a paid-off loan's past entries would fall back to showing
  // "Loan #N" instead of its real name.
  const { data: loans = [] } = useQuery({
    queryKey: ['loans', true],
    queryFn: () => api.loans.list(true),
  });

  const { data: entries = [], isLoading } = useQuery({
    queryKey: ['account-transactions', filterType],
    queryFn: () => api.accountTransactions.list(filterType || undefined),
  });

  const accountName = (accountType: AccountActivityType, accountId: number): string => {
    if (accountType === 'savings') {
      return savingsAccounts.find((a) => a.id === accountId)?.name ?? `Account #${accountId}`;
    }
    return loans.find((l) => l.id === accountId)?.name ?? `Loan #${accountId}`;
  };

  const invalidateEverything = () => {
    queryClient.invalidateQueries({ queryKey: ['account-transactions'] });
    queryClient.invalidateQueries({ queryKey: ['savings-accounts'] });
    queryClient.invalidateQueries({ queryKey: ['pinned-accounts'] });
    queryClient.invalidateQueries({ queryKey: ['loans'] });
    queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
    queryClient.invalidateQueries({ queryKey: ['net-worth-history'] });
    queryClient.invalidateQueries({ queryKey: ['savings-account-history'] });
    queryClient.invalidateQueries({ queryKey: ['loan-history'] });
  };

  const createMutation = useMutation({
    mutationFn: (data: {
      account_type: AccountActivityType; account_id: number; date: string;
      event_type: AccountActivityEventType; amount: number; notes?: string;
    }) => api.accountTransactions.create(data),
    onSuccess: () => {
      invalidateEverything();
      setShowAddModal(false);
    },
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, data }: { id: number; data: { date: string; event_type: AccountActivityEventType; amount: number; notes?: string } }) =>
      api.accountTransactions.update(id, data),
    onSuccess: () => {
      invalidateEverything();
      setEditTarget(null);
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => api.accountTransactions.delete(id),
    onSuccess: () => {
      invalidateEverything();
      setDeleteTarget(null);
    },
  });

  const accountOptions = formAccountType === 'savings'
    ? savingsAccounts.map((a) => ({ value: String(a.id), label: a.name }))
    : loans.map((l) => ({ value: String(l.id), label: l.name }));

  const eventTypeOptions = formAccountType === 'savings' ? SAVINGS_EVENT_TYPES : LOAN_EVENT_TYPES;

  const handleSubmit = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const formData = new FormData(e.currentTarget);
    const accountId = parseInt(formData.get('account_id') as string, 10);
    if (!accountId) return;
    createMutation.mutate({
      account_type: formAccountType,
      account_id: accountId,
      date: formData.get('date') as string,
      event_type: formData.get('event_type') as AccountActivityEventType,
      amount: parseFloat(formData.get('amount') as string),
      notes: (formData.get('notes') as string) || undefined,
    });
  };

  const sortedEntries = [...entries].sort((a, b) => b.date.localeCompare(a.date) || b.id - a.id);

  useEffect(() => {
    if (editTarget) setFormAccountType(editTarget.account_type);
  }, [editTarget]);

  const handleEditSubmit = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (!editTarget) return;
    const formData = new FormData(e.currentTarget);
    updateMutation.mutate({
      id: editTarget.id,
      data: {
        date: formData.get('date') as string,
        event_type: formData.get('event_type') as AccountActivityEventType,
        amount: parseFloat(formData.get('amount') as string),
        notes: (formData.get('notes') as string) || undefined,
      },
    });
  };

  return (
    <div className="p-6">
      <div className="flex justify-between items-center mb-6">
        <div>
          <h1 className="text-2xl font-bold">Account Activity</h1>
          <p className="text-gray-400 text-sm mt-1">
            Contributions, withdrawals, interest, and loan payments - separate from day-to-day transactions
          </p>
        </div>
        <Button onClick={() => setShowAddModal(true)}>
          <Plus size={20} className="mr-2" />
          Log Activity
        </Button>
      </div>

      <div className="flex gap-4 mb-6 bg-gray-800 p-4 rounded-lg border border-gray-700">
        <Select
          value={filterType}
          onChange={(e) => setFilterType(e.target.value as '' | AccountActivityType)}
          options={[
            { value: '', label: 'All Accounts' },
            { value: 'savings', label: 'Savings' },
            { value: 'loan', label: 'Loans' },
          ]}
        />
      </div>

      <div className="bg-gray-800 rounded-lg border border-gray-700 overflow-auto max-h-[calc(100vh-280px)]">
        <table className="w-full">
          <thead className="bg-gray-700 sticky top-0 z-10">
            <tr>
              <th className="text-left p-3">Date</th>
              <th className="text-left p-3">Account</th>
              <th className="text-left p-3">Type</th>
              <th className="text-right p-3">Amount</th>
              <th className="text-left p-3">Notes</th>
              <th className="text-center p-3">Actions</th>
            </tr>
          </thead>
          <tbody>
            {isLoading ? (
              <tr><td colSpan={6} className="p-4 text-center text-gray-400">Loading...</td></tr>
            ) : !sortedEntries.length ? (
              <tr><td colSpan={6} className="p-4 text-center text-gray-400">No account activity logged yet</td></tr>
            ) : (
              sortedEntries.map((entry) => (
                <tr key={entry.id} className="border-t border-gray-700 hover:bg-gray-700/50">
                  <td className="p-3">{formatDate(entry.date)}</td>
                  <td className="p-3">
                    {accountName(entry.account_type, entry.account_id)}
                    <span className="text-gray-500 text-xs ml-2">
                      {entry.account_type === 'savings' ? 'Savings' : 'Loan'}
                    </span>
                  </td>
                  <td className="p-3">
                    <span className={`px-2 py-1 rounded text-sm ${EVENT_TYPE_COLORS[entry.event_type]}`}>
                      {EVENT_TYPE_LABELS[entry.event_type]}
                    </span>
                  </td>
                  <td className="p-3 text-right font-medium">{formatMoney(entry.amount)}</td>
                  <td className="p-3 text-gray-400">{entry.notes || '—'}</td>
                  <td className="p-3 text-center">
                    <button
                      className="p-1 hover:bg-gray-600 rounded mr-1"
                      onClick={() => setEditTarget(entry)}
                      title="Edit"
                    >
                      <Edit2 size={16} />
                    </button>
                    <button
                      className="p-1 hover:bg-red-600 rounded"
                      onClick={() => setDeleteTarget(entry)}
                      title="Delete"
                    >
                      <Trash2 size={16} />
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Log Activity Modal */}
      <Modal
        isOpen={showAddModal}
        onClose={() => setShowAddModal(false)}
        title="Log Account Activity"
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          <Select
            name="account_type_select"
            label="Account Type"
            value={formAccountType}
            onChange={(e) => setFormAccountType(e.target.value as AccountActivityType)}
            options={[
              { value: 'savings', label: 'Savings Account' },
              { value: 'loan', label: 'Loan' },
            ]}
          />
          <Select
            name="account_id"
            label="Account"
            options={[{ value: '', label: 'Select account' }, ...accountOptions]}
            required
          />
          <Select
            name="event_type"
            label="Activity Type"
            options={eventTypeOptions}
          />
          <Input
            name="date"
            type="date"
            label="Date"
            defaultValue={new Date().toISOString().split('T')[0]}
            required
          />
          <Input
            name="amount"
            type="number"
            step="0.01"
            min="0"
            label="Amount"
            required
          />
          <Input
            name="notes"
            label="Notes (optional)"
          />

          <div className="flex gap-2 pt-4">
            <Button
              type="submit"
              variant="success"
              className="flex-1"
              disabled={createMutation.isPending}
            >
              {createMutation.isPending ? 'Logging...' : 'Log Activity'}
            </Button>
            <Button type="button" variant="secondary" onClick={() => setShowAddModal(false)}>
              Cancel
            </Button>
          </div>
        </form>
      </Modal>

      {/* Edit Activity Modal - account/account type aren't editable here;
          moving an entry to a different account is a delete + re-add, not
          an edit, so those fields are shown read-only for context. */}
      <Modal
        isOpen={!!editTarget}
        onClose={() => setEditTarget(null)}
        title="Edit Account Activity"
      >
        {editTarget && (
          <form onSubmit={handleEditSubmit} className="space-y-4">
            <p className="text-sm text-gray-400">
              {accountName(editTarget.account_type, editTarget.account_id)}
              <span className="text-gray-500 ml-2">{editTarget.account_type === 'savings' ? 'Savings' : 'Loan'}</span>
            </p>
            <Select
              name="event_type"
              label="Activity Type"
              defaultValue={editTarget.event_type}
              options={editTarget.account_type === 'savings' ? SAVINGS_EVENT_TYPES : LOAN_EVENT_TYPES}
            />
            <Input
              name="date"
              type="date"
              label="Date"
              defaultValue={editTarget.date}
              required
            />
            <Input
              name="amount"
              type="number"
              step="0.01"
              min="0"
              label="Amount"
              defaultValue={editTarget.amount}
              required
            />
            <Input
              name="notes"
              label="Notes (optional)"
              defaultValue={editTarget.notes ?? ''}
            />

            <div className="flex gap-2 pt-4">
              <Button
                type="submit"
                variant="success"
                className="flex-1"
                disabled={updateMutation.isPending}
              >
                {updateMutation.isPending ? 'Saving...' : 'Save Changes'}
              </Button>
              <Button type="button" variant="secondary" onClick={() => setEditTarget(null)}>
                Cancel
              </Button>
            </div>
          </form>
        )}
      </Modal>

      {/* Delete Confirmation Modal */}
      <Modal
        isOpen={!!deleteTarget}
        onClose={() => setDeleteTarget(null)}
        title="Delete Account Activity"
        size="sm"
        confirmOnClose={false}
      >
        {deleteTarget && (
          <div className="space-y-4">
            <p className="text-gray-300">
              Delete the <span className="font-semibold text-white">{EVENT_TYPE_LABELS[deleteTarget.event_type]}</span> of{' '}
              <span className="font-semibold text-white">{formatMoney(deleteTarget.amount)}</span> for{' '}
              <span className="font-semibold text-white">{accountName(deleteTarget.account_type, deleteTarget.account_id)}</span> on{' '}
              {formatDate(deleteTarget.date)}? This will also reverse its effect on the account's balance.
            </p>
            <div className="flex gap-2">
              <Button
                variant="danger"
                className="flex-1"
                onClick={() => deleteMutation.mutate(deleteTarget.id)}
                disabled={deleteMutation.isPending}
              >
                {deleteMutation.isPending ? 'Deleting...' : 'Delete'}
              </Button>
              <Button variant="secondary" onClick={() => setDeleteTarget(null)}>
                Cancel
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
