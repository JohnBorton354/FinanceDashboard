import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Plus, Trash2, Edit2, Play, TrendingUp, Sparkles } from 'lucide-react';
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts';
import { api } from '../api/client';
import { Button } from '../components/Button';
import { Modal } from '../components/Modal';
import { Input } from '../components/Input';
import { Select } from '../components/Select';
import type { RecurringChargeSuggestion, Subscription } from '../types';
import { formatDate } from '../utils/date';

const FREQUENCIES = [
  { value: 'weekly', label: 'Weekly' },
  { value: 'biweekly', label: 'Biweekly' },
  { value: 'monthly', label: 'Monthly' },
  { value: 'bimonthly', label: 'Every 2 Months' },
  { value: 'quarterly', label: 'Quarterly' },
  { value: 'semiannual', label: 'Every 6 Months' },
  { value: 'annual', label: 'Annual' },
];

const FREQUENCY_MULTIPLIERS: Record<string, number> = {
  weekly: 52,
  biweekly: 26,
  monthly: 12,
  bimonthly: 6,
  quarterly: 4,
  semiannual: 2,
  annual: 1,
};

function formatMoney(amount: number): string {
  return `$${amount.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

export default function Subscriptions() {
  const queryClient = useQueryClient();
  const [showAddModal, setShowAddModal] = useState(false);
  const [prefillSuggestion, setPrefillSuggestion] = useState<RecurringChargeSuggestion | null>(null);
  const [editingSub, setEditingSub] = useState<Subscription | null>(null);

  const { data: subscriptions, isLoading } = useQuery({
    queryKey: ['subscriptions'],
    queryFn: () => api.subscriptions.list(),
  });

  const { data: categoriesData } = useQuery({
    queryKey: ['categories', 'Expense'],
    queryFn: () => api.categories.list('Expense'),
  });

  const { data: spendingHistory = [] } = useQuery({
    queryKey: ['subscription-spending-history'],
    queryFn: () => api.subscriptions.spendingHistory(),
  });

  const { data: priceChanges = [] } = useQuery({
    queryKey: ['subscription-price-changes'],
    queryFn: () => api.subscriptions.priceChanges(),
  });

  const { data: recurringUntracked = [] } = useQuery({
    queryKey: ['subscription-recurring-untracked'],
    queryFn: () => api.subscriptions.recurringUntracked(),
  });

  const createMutation = useMutation({
    mutationFn: (data: Omit<Subscription, 'id' | 'last_generated_date'>) => api.subscriptions.create(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['subscriptions'] });
      queryClient.invalidateQueries({ queryKey: ['subscription-recurring-untracked'] });
      setShowAddModal(false);
      setPrefillSuggestion(null);
    },
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, data }: { id: number; data: Partial<Subscription> }) => api.subscriptions.update(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['subscriptions'] });
      setShowAddModal(false);
      setEditingSub(null);
    },
  });

  const dismissMutation = useMutation({
    mutationFn: (description: string) => api.subscriptions.dismissSuggestion(description),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['subscription-recurring-untracked'] }),
  });

  const openAddFromSuggestion = (suggestion: RecurringChargeSuggestion) => {
    setPrefillSuggestion(suggestion);
    setEditingSub(null);
    setShowAddModal(true);
  };

  const openEditModal = (sub: Subscription) => {
    setEditingSub(sub);
    setPrefillSuggestion(null);
    setShowAddModal(true);
  };

  const closeModal = () => {
    setShowAddModal(false);
    setPrefillSuggestion(null);
    setEditingSub(null);
  };

  const deleteMutation = useMutation({
    mutationFn: (id: number) => api.subscriptions.delete(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['subscriptions'] }),
  });

  const generateMutation = useMutation({
    mutationFn: () => api.subscriptions.generate(),
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ['subscriptions'] });
      queryClient.invalidateQueries({ queryKey: ['transactions'] });
      alert(`Generated ${data.generated_count} transaction(s)`);
    },
  });

  const handleSubmit = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const formData = new FormData(e.currentTarget);

    // When editing, an empty field must be sent as explicit null (not
    // undefined, which JSON.stringify drops from the request body) so the
    // backend actually clears the stored value instead of leaving it as-is.
    const emptyValue = editingSub ? null : undefined;
    const data = {
      description: formData.get('description') as string,
      amount: parseFloat(formData.get('amount') as string),
      type: formData.get('type') as string,
      category: formData.get('category') as string,
      subcategory: (formData.get('subcategory') as string) || emptyValue,
      frequency: formData.get('frequency') as string,
      start_date: formData.get('start_date') as string,
      end_date: (formData.get('end_date') as string) || emptyValue,
      notes: (formData.get('notes') as string) || emptyValue,
    };

    if (editingSub) {
      updateMutation.mutate({
        id: editingSub.id,
        data: { ...data, is_active: formData.get('is_active') ? 1 : 0 },
      });
    } else {
      createMutation.mutate({ ...data, is_active: 1 });
    }
  };

  const totalMonthly = subscriptions
    ?.filter((s: Subscription) => s.is_active)
    .reduce((sum, s) => sum + (s.amount * FREQUENCY_MULTIPLIERS[s.frequency]) / 12, 0) || 0;

  const totalAnnual = subscriptions
    ?.filter((s: Subscription) => s.is_active)
    .reduce((sum, s) => sum + s.amount * FREQUENCY_MULTIPLIERS[s.frequency], 0) || 0;

  return (
    <div className="p-6">
      <div className="flex justify-between items-center mb-6">
        <div>
          <h1 className="text-2xl font-bold">Subscriptions</h1>
          <div className="text-gray-400 text-sm">
            Monthly: <span className="text-white font-semibold">{formatMoney(totalMonthly)}</span>
            {' • '}
            Annual: <span className="text-white font-semibold">{formatMoney(totalAnnual)}</span>
          </div>
        </div>
        <div className="flex gap-2">
          <Button variant="secondary" onClick={() => generateMutation.mutate()}>
            <Play size={20} className="mr-2" />
            Generate Due
          </Button>
          <Button onClick={() => { setEditingSub(null); setPrefillSuggestion(null); setShowAddModal(true); }}>
            <Plus size={20} className="mr-2" />
            Add Subscription
          </Button>
        </div>
      </div>

      {/* Spending Trend */}
      {spendingHistory.length > 0 && (
        <div className="bg-gray-800 rounded-lg p-4 border border-gray-700 mb-6">
          <h2 className="text-lg font-semibold mb-4">Subscription Spending Trend</h2>
          <ResponsiveContainer width="100%" height={220}>
            <LineChart data={spendingHistory}>
              <XAxis dataKey="month" stroke="#888" tick={{ fill: '#888', fontSize: 12 }} />
              <YAxis stroke="#888" tick={{ fill: '#888', fontSize: 12 }} tickFormatter={(v) => `$${v.toFixed(0)}`} />
              <Tooltip
                contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                formatter={(value: number) => [formatMoney(value), 'Total']}
              />
              <Line type="monotone" dataKey="total" stroke="#4a90e2" strokeWidth={2} dot={{ r: 3 }} />
            </LineChart>
          </ResponsiveContainer>
          <p className="text-xs text-gray-400 mt-2">
            Actual amounts charged each month, from generated transactions - not just the subscription's current price.
          </p>
        </div>
      )}

      {/* Price Changes Detected */}
      {priceChanges.length > 0 && (
        <div className="bg-yellow-900/20 border border-yellow-700 rounded-lg p-4 mb-6">
          <h2 className="text-lg font-semibold mb-3 flex items-center gap-2 text-yellow-300">
            <TrendingUp size={20} />
            Price Changes Detected
          </h2>
          <div className="space-y-2">
            {priceChanges.map((change, i) => (
              <div key={i} className="flex justify-between text-sm">
                <span className="text-gray-200">{change.description} <span className="text-gray-500">({formatDate(change.date)})</span></span>
                <span className={change.new_amount > change.old_amount ? 'text-red-400' : 'text-green-400'}>
                  {formatMoney(change.old_amount)} → {formatMoney(change.new_amount)}
                  {' '}({change.new_amount > change.old_amount ? '+' : ''}{formatMoney(change.new_amount - change.old_amount)})
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Recurring Charges Found */}
      {recurringUntracked.length > 0 && (
        <div className="bg-gray-800 rounded-lg p-4 border border-gray-700 mb-6">
          <h2 className="text-lg font-semibold mb-1 flex items-center gap-2">
            <Sparkles size={20} className="text-primary" />
            Recurring Charges Found
          </h2>
          <p className="text-xs text-gray-400 mb-3">
            Expense transactions that repeat roughly monthly at a similar amount but aren't tracked as a subscription yet.
          </p>
          <div className="space-y-2">
            {recurringUntracked.map((s) => (
              <div key={s.description} className="flex items-center justify-between bg-gray-700/50 rounded-lg p-3">
                <div>
                  <div className="font-medium">{s.description}</div>
                  <div className="text-xs text-gray-400">
                    {s.category} · {formatMoney(s.avg_amount)} avg · seen {s.occurrences}x · last {formatDate(s.last_date)}
                  </div>
                </div>
                <div className="flex gap-2">
                  <Button size="sm" variant="secondary" onClick={() => openAddFromSuggestion(s)}>
                    Add as Subscription
                  </Button>
                  <Button
                    size="sm"
                    variant="secondary"
                    disabled={dismissMutation.isPending}
                    onClick={() => dismissMutation.mutate(s.description)}
                  >
                    Dismiss
                  </Button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Subscriptions Table */}
      <div className="bg-gray-800 rounded-lg border border-gray-700 overflow-hidden">
        <table className="w-full">
          <thead className="bg-gray-700">
            <tr>
              <th className="text-left p-3">Description</th>
              <th className="text-left p-3">Category</th>
              <th className="text-left p-3">Frequency</th>
              <th className="text-right p-3">Amount</th>
              <th className="text-right p-3">Annual Cost</th>
              <th className="text-left p-3">Status</th>
              <th className="text-center p-3">Actions</th>
            </tr>
          </thead>
          <tbody>
            {isLoading ? (
              <tr>
                <td colSpan={7} className="p-4 text-center text-gray-400">Loading...</td>
              </tr>
            ) : !subscriptions?.length ? (
              <tr>
                <td colSpan={7} className="p-4 text-center text-gray-400">
                  No subscriptions. Click "Add Subscription" to create one.
                </td>
              </tr>
            ) : (
              subscriptions.map((sub: Subscription) => {
                const annualCost = sub.amount * FREQUENCY_MULTIPLIERS[sub.frequency];
                return (
                  <tr key={sub.id} className="border-t border-gray-700 hover:bg-gray-700/50">
                    <td className="p-3 font-medium">{sub.description}</td>
                    <td className="p-3">{sub.category}</td>
                    <td className="p-3 capitalize">{sub.frequency}</td>
                    <td className="p-3 text-right">{formatMoney(sub.amount)}</td>
                    <td className="p-3 text-right font-medium">{formatMoney(annualCost)}</td>
                    <td className="p-3">
                      <span
                        className={`px-2 py-1 rounded text-sm ${
                          sub.is_active
                            ? 'bg-green-900 text-green-300'
                            : 'bg-gray-600 text-gray-300'
                        }`}
                      >
                        {sub.is_active ? 'Active' : 'Paused'}
                      </span>
                    </td>
                    <td className="p-3 text-center">
                      <button className="p-1 hover:bg-gray-600 rounded mr-1" onClick={() => openEditModal(sub)}>
                        <Edit2 size={16} />
                      </button>
                      <button
                        className="p-1 hover:bg-red-600 rounded"
                        onClick={() => {
                          if (window.confirm(`Are you sure you want to delete subscription "${sub.description}"?`)) {
                            deleteMutation.mutate(sub.id);
                          }
                        }}
                      >
                        <Trash2 size={16} />
                      </button>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {/* Add/Edit Subscription Modal */}
      <Modal
        isOpen={showAddModal}
        onClose={closeModal}
        title={editingSub ? 'Edit Subscription' : 'Add Subscription'}
        size="lg"
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          <Input
            name="description"
            label="Description"
            placeholder="e.g., Netflix"
            defaultValue={editingSub?.description ?? prefillSuggestion?.description}
            required
          />
          <div className="grid grid-cols-2 gap-4">
            <Input
              name="amount"
              type="number"
              step="0.01"
              label="Amount"
              defaultValue={editingSub?.amount ?? prefillSuggestion?.avg_amount}
              required
            />
            <Select
              name="frequency"
              label="Frequency"
              options={FREQUENCIES}
              defaultValue={editingSub?.frequency ?? (prefillSuggestion ? 'monthly' : undefined)}
              required
            />
          </div>
          <div className="grid grid-cols-2 gap-4">
            <Select
              name="type"
              label="Type"
              options={[
                { value: 'Expense', label: 'Expense' },
                { value: 'Income', label: 'Income' },
              ]}
              defaultValue={editingSub?.type}
              required
            />
            <Select
              name="category"
              label="Category"
              options={[
                { value: '', label: 'Select category' },
                ...(categoriesData?.categories || []).map((c) => ({ value: c, label: c })),
              ]}
              defaultValue={editingSub?.category ?? prefillSuggestion?.category}
              required
            />
          </div>
          <Input
            name="subcategory"
            label="Subcategory (optional)"
            defaultValue={editingSub?.subcategory ?? prefillSuggestion?.subcategory ?? undefined}
          />
          <div className="grid grid-cols-2 gap-4">
            <Input
              name="start_date"
              type="date"
              label="Start Date"
              defaultValue={editingSub?.start_date ?? prefillSuggestion?.last_date ?? undefined}
              required
            />
            <Input name="end_date" type="date" label="End Date (optional)" defaultValue={editingSub?.end_date ?? undefined} />
          </div>
          <Input name="notes" label="Notes" defaultValue={editingSub?.notes ?? undefined} />
          {editingSub && (
            <label className="flex items-center gap-2 text-sm text-gray-300">
              <input type="checkbox" name="is_active" defaultChecked={!!editingSub.is_active} />
              Active (unchecked = paused, won't generate transactions)
            </label>
          )}

          <div className="flex gap-2 pt-4">
            <Button
              type="submit"
              variant="success"
              className="flex-1"
              disabled={createMutation.isPending || updateMutation.isPending}
            >
              {editingSub ? 'Save Changes' : 'Add Subscription'}
            </Button>
            <Button type="button" variant="secondary" onClick={closeModal}>
              Cancel
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
