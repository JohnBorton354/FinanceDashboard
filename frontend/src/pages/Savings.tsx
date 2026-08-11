import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Plus, Trash2, Edit2 } from 'lucide-react';
import { api } from '../api/client';
import { Button } from '../components/Button';
import { Modal } from '../components/Modal';
import { Input } from '../components/Input';
import { Select } from '../components/Select';
import { ProgressBar } from '../components/ProgressBar';
import type { SavingsAccount } from '../types';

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

  const { data: accounts, isLoading } = useQuery({
    queryKey: ['savings-accounts'],
    queryFn: () => api.savingsAccounts.list(),
  });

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
    </div>
  );
}
