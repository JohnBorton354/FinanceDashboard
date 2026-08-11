import { useState, useEffect, useMemo } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Plus, Trash2, Edit2, Copy, ArrowUp, ArrowDown, ArrowUpDown } from 'lucide-react';
import { api } from '../api/client';
import { Button } from '../components/Button';
import { Modal } from '../components/Modal';
import { Input } from '../components/Input';
import { Select } from '../components/Select';
import type { Transaction, TransactionCreate } from '../types';

const TRANSACTION_TYPES = [
  { value: 'Expense', label: 'Expense' },
  { value: 'Income', label: 'Income' },
  { value: 'Contribution', label: 'Contribution' },
];

const QUICK_RANGES = [
  { value: 'all', label: 'All Time' },
  { value: '30', label: 'Last 30 Days' },
  { value: '90', label: 'Last 90 Days' },
  { value: '180', label: 'Last 6 Months' },
  { value: '365', label: 'Last Year' },
  { value: 'ytd', label: 'Year to Date' },
];

function formatMoney(amount: number): string {
  return `$${amount.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

type SortField = 'date' | 'description' | 'category' | 'type' | 'amount';
type SortDirection = 'asc' | 'desc';

export default function Transactions() {
  const queryClient = useQueryClient();
  const [showAddModal, setShowAddModal] = useState(false);
  const [editTransaction, setEditTransaction] = useState<Transaction | null>(null);
  const [addAnother, setAddAnother] = useState(false);
  const [quickRange, setQuickRange] = useState('all');
  const [filters, setFilters] = useState({
    startDate: '',
    endDate: '',
    type: '',
    category: '',
    description: '',
  });
  const [selectedType, setSelectedType] = useState<string>('Expense');
  const [sortField, setSortField] = useState<SortField>('date');
  const [sortDirection, setSortDirection] = useState<SortDirection>('desc');

  const getDateRange = () => {
    if (filters.startDate || filters.endDate) {
      return { startDate: filters.startDate, endDate: filters.endDate };
    }
    if (quickRange === 'all') return {};
    const today = new Date();
    let start: Date;
    if (quickRange === 'ytd') {
      start = new Date(today.getFullYear(), 0, 1);
    } else {
      start = new Date(today);
      start.setDate(start.getDate() - parseInt(quickRange));
    }
    return { startDate: start.toISOString().split('T')[0], endDate: today.toISOString().split('T')[0] };
  };

  const dateRange = getDateRange();

  const { data: transactions, isLoading } = useQuery({
    queryKey: ['transactions', { ...dateRange, type: filters.type, category: filters.category }],
    queryFn: () => api.transactions.list({
      startDate: dateRange.startDate,
      endDate: dateRange.endDate,
      type: filters.type || undefined,
      category: filters.category || undefined,
    }),
  });

  const { data: categoriesData } = useQuery({
    queryKey: ['categories', selectedType],
    queryFn: () => api.categories.list(selectedType),
  });

  const { data: allExpenseCategories } = useQuery({
    queryKey: ['categories', 'Expense'],
    queryFn: () => api.categories.list('Expense'),
  });

  // Filter and sort transactions
  const filteredAndSortedTransactions = useMemo(() => {
    if (!transactions) return [];

    let result = [...transactions];

    // Filter by description
    if (filters.description) {
      const searchTerm = filters.description.toLowerCase();
      result = result.filter(tx =>
        tx.description.toLowerCase().includes(searchTerm)
      );
    }

    // Sort
    result.sort((a, b) => {
      let comparison = 0;
      switch (sortField) {
        case 'date':
          comparison = a.date.localeCompare(b.date);
          break;
        case 'description':
          comparison = a.description.localeCompare(b.description);
          break;
        case 'category':
          comparison = a.category.localeCompare(b.category);
          break;
        case 'type':
          comparison = a.type.localeCompare(b.type);
          break;
        case 'amount':
          comparison = a.amount - b.amount;
          break;
      }
      return sortDirection === 'asc' ? comparison : -comparison;
    });

    return result;
  }, [transactions, filters.description, sortField, sortDirection]);

  // Calculate totals for displayed transactions
  const transactionTotals = useMemo(() => {
    let income = 0;
    let expenses = 0;
    filteredAndSortedTransactions.forEach((tx) => {
      if (tx.type === 'Income') {
        income += tx.amount;
      } else {
        expenses += tx.amount;
      }
    });
    return { income, expenses, net: income - expenses };
  }, [filteredAndSortedTransactions]);

  const handleSort = (field: SortField) => {
    if (sortField === field) {
      setSortDirection(prev => prev === 'asc' ? 'desc' : 'asc');
    } else {
      setSortField(field);
      setSortDirection('desc');
    }
  };

  const SortIcon = ({ field }: { field: SortField }) => {
    if (sortField !== field) return <ArrowUpDown size={14} className="text-gray-500" />;
    return sortDirection === 'asc' ? <ArrowUp size={14} /> : <ArrowDown size={14} />;
  };

  const createMutation = useMutation({
    mutationFn: (data: TransactionCreate) => api.transactions.create(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['transactions'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      if (!addAnother) {
        setShowAddModal(false);
      }
    },
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, data }: { id: number; data: Partial<TransactionCreate> }) =>
      api.transactions.update(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['transactions'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      setEditTransaction(null);
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => api.transactions.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['transactions'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
    },
  });

  const handleSubmit = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const formData = new FormData(e.currentTarget);

    const data = {
      date: formData.get('date') as string,
      amount: parseFloat(formData.get('amount') as string),
      description: formData.get('description') as string,
      type: formData.get('type') as 'Income' | 'Expense' | 'Contribution',
      category: formData.get('category') as string,
      subcategory: formData.get('subcategory') as string || undefined,
    };

    if (editTransaction) {
      updateMutation.mutate({ id: editTransaction.id, data });
    } else {
      createMutation.mutate(data);
      if (addAnother) {
        (e.target as HTMLFormElement).amount.value = '';
        (e.target as HTMLFormElement).description.value = '';
      }
    }
  };

  const handleClone = (tx: Transaction) => {
    const clonedData: TransactionCreate = {
      date: new Date().toISOString().split('T')[0],
      amount: tx.amount,
      description: tx.description,
      type: tx.type,
      category: tx.category,
      subcategory: tx.subcategory,
    };
    createMutation.mutate(clonedData, {
      onSuccess: (newTx) => {
        setEditTransaction(newTx);
      },
    });
  };

  const clearFilters = () => {
    setQuickRange('all');
    setFilters({ startDate: '', endDate: '', type: '', category: '', description: '' });
  };

  useEffect(() => {
    if (editTransaction) {
      setSelectedType(editTransaction.type);
    }
  }, [editTransaction]);

  return (
    <div className="p-6">
      <div className="flex justify-between items-center mb-6">
        <h1 className="text-2xl font-bold">Transactions</h1>
        <Button onClick={() => setShowAddModal(true)}>
          <Plus size={20} className="mr-2" />
          Add Transaction
        </Button>
      </div>

      {/* Filters */}
      <div className="flex gap-4 mb-6 bg-gray-800 p-4 rounded-lg border border-gray-700 flex-wrap">
        <Select
          value={quickRange}
          onChange={(e) => {
            setQuickRange(e.target.value);
            setFilters({ ...filters, startDate: '', endDate: '' });
          }}
          options={QUICK_RANGES}
        />
        <Input
          type="date"
          placeholder="Start Date"
          value={filters.startDate}
          onChange={(e) => setFilters({ ...filters, startDate: e.target.value })}
        />
        <Input
          type="date"
          placeholder="End Date"
          value={filters.endDate}
          onChange={(e) => setFilters({ ...filters, endDate: e.target.value })}
        />
        <Select
          value={filters.type}
          onChange={(e) => setFilters({ ...filters, type: e.target.value })}
          options={[
            { value: '', label: 'All Types' },
            ...TRANSACTION_TYPES,
          ]}
        />
        <Select
          value={filters.category}
          onChange={(e) => setFilters({ ...filters, category: e.target.value })}
          options={[
            { value: '', label: 'All Categories' },
            ...(allExpenseCategories?.categories || []).map((c) => ({ value: c, label: c })),
          ]}
        />
        <Input
          type="text"
          placeholder="Search description..."
          value={filters.description}
          onChange={(e) => setFilters({ ...filters, description: e.target.value })}
          className="min-w-[200px]"
        />
        <Button variant="secondary" onClick={clearFilters}>
          Clear
        </Button>
        <div className="flex-1" />
        <div className="text-right self-center">
          <span className="text-gray-400">{filteredAndSortedTransactions.length} transactions</span>
          <span className="mx-2 text-gray-600">|</span>
          <span className="text-green-400">+{formatMoney(transactionTotals.income)}</span>
          <span className="mx-1 text-gray-600">/</span>
          <span className="text-red-400">-{formatMoney(transactionTotals.expenses)}</span>
          <span className="mx-1 text-gray-600">=</span>
          <span className={transactionTotals.net >= 0 ? 'text-green-400 font-semibold' : 'text-red-400 font-semibold'}>
            {transactionTotals.net >= 0 ? '+' : ''}{formatMoney(transactionTotals.net)}
          </span>
        </div>
      </div>

      {/* Transactions Table */}
      <div className="bg-gray-800 rounded-lg border border-gray-700 overflow-auto max-h-[calc(100vh-280px)]">
        <table className="w-full">
          <thead className="bg-gray-700 sticky top-0 z-10">
            <tr>
              <th
                className="text-left p-3 cursor-pointer hover:bg-gray-600 select-none"
                onClick={() => handleSort('date')}
              >
                <div className="flex items-center gap-2">
                  Date <SortIcon field="date" />
                </div>
              </th>
              <th
                className="text-left p-3 cursor-pointer hover:bg-gray-600 select-none"
                onClick={() => handleSort('description')}
              >
                <div className="flex items-center gap-2">
                  Description <SortIcon field="description" />
                </div>
              </th>
              <th
                className="text-left p-3 cursor-pointer hover:bg-gray-600 select-none"
                onClick={() => handleSort('category')}
              >
                <div className="flex items-center gap-2">
                  Category <SortIcon field="category" />
                </div>
              </th>
              <th
                className="text-left p-3 cursor-pointer hover:bg-gray-600 select-none"
                onClick={() => handleSort('type')}
              >
                <div className="flex items-center gap-2">
                  Type <SortIcon field="type" />
                </div>
              </th>
              <th
                className="text-right p-3 cursor-pointer hover:bg-gray-600 select-none"
                onClick={() => handleSort('amount')}
              >
                <div className="flex items-center justify-end gap-2">
                  Amount <SortIcon field="amount" />
                </div>
              </th>
              <th className="text-center p-3">Actions</th>
            </tr>
          </thead>
          <tbody>
            {isLoading ? (
              <tr>
                <td colSpan={6} className="p-4 text-center text-gray-400">
                  Loading...
                </td>
              </tr>
            ) : !filteredAndSortedTransactions.length ? (
              <tr>
                <td colSpan={6} className="p-4 text-center text-gray-400">
                  No transactions found
                </td>
              </tr>
            ) : (
              filteredAndSortedTransactions.map((tx: Transaction) => (
                <tr key={tx.id} className="border-t border-gray-700 hover:bg-gray-700/50">
                  <td className="p-3">{new Date(tx.date).toLocaleDateString()}</td>
                  <td className="p-3">{tx.description}</td>
                  <td className="p-3">
                    {tx.category}
                    {tx.subcategory && (
                      <span className="text-gray-400 ml-1">/ {tx.subcategory}</span>
                    )}
                  </td>
                  <td className="p-3">
                    <span
                      className={`px-2 py-1 rounded text-sm ${
                        tx.type === 'Income'
                          ? 'bg-green-900 text-green-300'
                          : tx.type === 'Expense'
                          ? 'bg-red-900 text-red-300'
                          : 'bg-blue-900 text-blue-300'
                      }`}
                    >
                      {tx.type}
                    </span>
                  </td>
                  <td
                    className={`p-3 text-right font-medium ${
                      tx.type === 'Income' ? 'text-green-400' : 'text-red-400'
                    }`}
                  >
                    {formatMoney(tx.amount)}
                  </td>
                  <td className="p-3 text-center">
                    <button
                      className="p-1 hover:bg-gray-600 rounded mr-1"
                      onClick={() => setEditTransaction(tx)}
                      title="Edit"
                    >
                      <Edit2 size={16} />
                    </button>
                    <button
                      className="p-1 hover:bg-gray-600 rounded mr-1"
                      onClick={() => handleClone(tx)}
                      title="Clone"
                    >
                      <Copy size={16} />
                    </button>
                    <button
                      className="p-1 hover:bg-red-600 rounded"
                      onClick={() => {
                        if (window.confirm(`Delete transaction "${tx.description}" for ${formatMoney(tx.amount)}?`)) {
                          deleteMutation.mutate(tx.id);
                        }
                      }}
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

      {/* Add/Edit Transaction Modal */}
      <Modal
        isOpen={showAddModal || !!editTransaction}
        onClose={() => {
          setShowAddModal(false);
          setEditTransaction(null);
        }}
        title={editTransaction ? 'Edit Transaction' : 'Add Transaction'}
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          <Input
            name="date"
            type="date"
            label="Date"
            defaultValue={editTransaction?.date || new Date().toISOString().split('T')[0]}
            required
          />
          <Select
            name="type"
            label="Type"
            options={TRANSACTION_TYPES}
            defaultValue={editTransaction?.type || 'Expense'}
            onChange={(e) => setSelectedType(e.target.value)}
            required
          />
          <Select
            name="category"
            label="Category"
            options={[
              { value: '', label: 'Select category' },
              ...(categoriesData?.categories || []).map((c) => ({ value: c, label: c })),
            ]}
            defaultValue={editTransaction?.category}
            required
          />
          <Input
            name="subcategory"
            label="Subcategory (optional)"
            defaultValue={editTransaction?.subcategory}
          />
          <Input
            name="amount"
            type="number"
            step="0.01"
            label="Amount"
            defaultValue={editTransaction?.amount}
            required
          />
          <Input
            name="description"
            label="Description"
            defaultValue={editTransaction?.description}
            required
          />

          {!editTransaction && (
            <label className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={addAnother}
                onChange={(e) => setAddAnother(e.target.checked)}
                className="rounded"
              />
              Add Another
            </label>
          )}

          <div className="flex gap-2 pt-4">
            <Button
              type="submit"
              variant="success"
              className="flex-1"
              disabled={createMutation.isPending || updateMutation.isPending}
            >
              {editTransaction
                ? updateMutation.isPending ? 'Saving...' : 'Save Changes'
                : createMutation.isPending ? 'Adding...' : 'Add Transaction'}
            </Button>
            <Button
              type="button"
              variant="secondary"
              onClick={() => {
                setShowAddModal(false);
                setEditTransaction(null);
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
