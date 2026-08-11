import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Plus, Trash2, Edit2, Play } from 'lucide-react';
import { api } from '../api/client';
import { Button } from '../components/Button';
import { Modal } from '../components/Modal';
import { Input } from '../components/Input';
import { Select } from '../components/Select';
import type { Subscription } from '../types';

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

  const { data: subscriptions, isLoading } = useQuery({
    queryKey: ['subscriptions'],
    queryFn: () => api.subscriptions.list(),
  });

  const { data: categoriesData } = useQuery({
    queryKey: ['categories', 'Expense'],
    queryFn: () => api.categories.list('Expense'),
  });

  const createMutation = useMutation({
    mutationFn: (data: Omit<Subscription, 'id' | 'last_generated_date'>) => api.subscriptions.create(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['subscriptions'] });
      setShowAddModal(false);
    },
  });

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

    createMutation.mutate({
      description: formData.get('description') as string,
      amount: parseFloat(formData.get('amount') as string),
      type: formData.get('type') as string,
      category: formData.get('category') as string,
      subcategory: formData.get('subcategory') as string || undefined,
      frequency: formData.get('frequency') as string,
      start_date: formData.get('start_date') as string,
      end_date: formData.get('end_date') as string || undefined,
      is_active: 1,
      notes: formData.get('notes') as string || undefined,
    });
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
          <Button onClick={() => setShowAddModal(true)}>
            <Plus size={20} className="mr-2" />
            Add Subscription
          </Button>
        </div>
      </div>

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
                      <button className="p-1 hover:bg-gray-600 rounded mr-1">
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

      {/* Add Subscription Modal */}
      <Modal isOpen={showAddModal} onClose={() => setShowAddModal(false)} title="Add Subscription" size="lg">
        <form onSubmit={handleSubmit} className="space-y-4">
          <Input name="description" label="Description" placeholder="e.g., Netflix" required />
          <div className="grid grid-cols-2 gap-4">
            <Input name="amount" type="number" step="0.01" label="Amount" required />
            <Select name="frequency" label="Frequency" options={FREQUENCIES} required />
          </div>
          <div className="grid grid-cols-2 gap-4">
            <Select
              name="type"
              label="Type"
              options={[
                { value: 'Expense', label: 'Expense' },
                { value: 'Income', label: 'Income' },
              ]}
              required
            />
            <Select
              name="category"
              label="Category"
              options={[
                { value: '', label: 'Select category' },
                ...(categoriesData?.categories || []).map((c) => ({ value: c, label: c })),
              ]}
              required
            />
          </div>
          <Input name="subcategory" label="Subcategory (optional)" />
          <div className="grid grid-cols-2 gap-4">
            <Input name="start_date" type="date" label="Start Date" required />
            <Input name="end_date" type="date" label="End Date (optional)" />
          </div>
          <Input name="notes" label="Notes" />

          <div className="flex gap-2 pt-4">
            <Button type="submit" variant="success" className="flex-1" disabled={createMutation.isPending}>
              Add Subscription
            </Button>
            <Button type="button" variant="secondary" onClick={() => setShowAddModal(false)}>
              Cancel
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
