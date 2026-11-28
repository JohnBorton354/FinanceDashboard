import { useState, useEffect, useMemo, useRef } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Plus, Trash2, Edit2, Copy, ArrowUp, ArrowDown, ArrowUpDown, Sparkles, X } from 'lucide-react';
import { api } from '../api/client';
import { Button } from '../components/Button';
import { Modal } from '../components/Modal';
import { Input } from '../components/Input';
import { Select } from '../components/Select';
import { MultiSelect } from '../components/MultiSelect';
import type { Transaction, TransactionCreate } from '../types';
import { formatDate } from '../utils/date';
import { useDebouncedValue } from '../hooks/useDebouncedValue';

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
  const [deleteTarget, setDeleteTarget] = useState<Transaction | null>(null);
  const [cloneDraft, setCloneDraft] = useState<Transaction | null>(null);
  const [addAnother, setAddAnother] = useState(false);
  const [applyToSimilar, setApplyToSimilar] = useState(false);
  const [quickRange, setQuickRange] = useState('all');
  const [filters, setFilters] = useState({
    startDate: '',
    endDate: '',
    type: '',
    categories: [] as string[],
    subcategories: [] as string[],
    description: '',
    minAmount: '',
    maxAmount: '',
    sourceId: '',
  });
  const [selectedType, setSelectedType] = useState<string>('Expense');
  const [sortField, setSortField] = useState<SortField>('date');
  const [sortDirection, setSortDirection] = useState<SortDirection>('desc');

  // Bulk editing: select rows by id (persists across filter changes - a
  // filtered-out row stays selected, same as e.g. Gmail), act on them via a
  // bulk-update/bulk-delete call instead of one request per row.
  const [selectedIds, setSelectedIds] = useState<Set<number>>(new Set());
  const [showBulkEditModal, setShowBulkEditModal] = useState(false);
  const [bulkDeleteConfirm, setBulkDeleteConfirm] = useState(false);
  const [bulkEditForm, setBulkEditForm] = useState({ type: '', category: '', subcategory: '' });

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
    queryKey: ['transactions', { ...dateRange, type: filters.type, sourceId: filters.sourceId }],
    queryFn: () => api.transactions.list({
      startDate: dateRange.startDate,
      endDate: dateRange.endDate,
      type: filters.type || undefined,
      importSourceId: filters.sourceId ? parseInt(filters.sourceId) : undefined,
    }),
  });

  const { data: categoriesData } = useQuery({
    queryKey: ['categories', selectedType],
    queryFn: () => api.categories.list(selectedType),
  });

  const [selectedCategory, setSelectedCategory] = useState('');
  const [selectedSubcategory, setSelectedSubcategory] = useState('');
  const { data: subcategoriesData } = useQuery({
    queryKey: ['subcategories', selectedType, selectedCategory],
    queryFn: () => api.categories.subcategories(selectedType, selectedCategory),
    enabled: !!selectedCategory,
  });

  // Which category list the bulk-edit modal's Category dropdown shows -
  // follows whatever Type is picked in that modal, defaulting to Expense
  // (the common case: fixing mis-categorized rows from an import) when
  // Type is left at "Don't change".
  const bulkCategoryType = bulkEditForm.type || 'Expense';
  const { data: bulkCategoriesData } = useQuery({
    queryKey: ['categories', bulkCategoryType],
    queryFn: () => api.categories.list(bulkCategoryType),
    enabled: showBulkEditModal,
  });
  const { data: bulkSubcategoriesData } = useQuery({
    queryKey: ['subcategories', bulkCategoryType, bulkEditForm.category],
    queryFn: () => api.categories.subcategories(bulkCategoryType, bulkEditForm.category),
    enabled: showBulkEditModal && !!bulkEditForm.category,
  });

  const { data: importSources = [] } = useQuery({
    queryKey: ['import-sources'],
    queryFn: () => api.importSources.list(),
  });

  // Category/Subcategory filter options are derived from whatever's
  // actually in the currently-loaded transactions, not the category-taxonomy
  // endpoint - the taxonomy is scoped to a single type, but this filter
  // should offer every category/subcategory present regardless of type.
  const availableCategoryOptions = useMemo(() => {
    if (!transactions) return [];
    const values = new Set<string>();
    transactions.forEach((tx) => {
      if (tx.category) values.add(tx.category);
    });
    return Array.from(values).sort((a, b) => a.localeCompare(b));
  }, [transactions]);

  // Scoped to the currently selected categories (if any) - picking a
  // category first and then narrowing by subcategory is the expected flow,
  // so an unrelated category's subcategories shouldn't clutter the list.
  const availableSubcategoryOptions = useMemo(() => {
    if (!transactions) return [];
    const values = new Set<string>();
    transactions.forEach((tx) => {
      if (!tx.subcategory) return;
      if (filters.categories.length > 0 && !filters.categories.includes(tx.category)) return;
      values.add(tx.subcategory);
    });
    return Array.from(values).sort((a, b) => a.localeCompare(b));
  }, [transactions, filters.categories]);

  // Filter and sort transactions
  const filteredAndSortedTransactions = useMemo(() => {
    if (!transactions) return [];

    let result = [...transactions];

    // Filter by category/subcategory (multi-select, client-side since the
    // list API only accepts a single category)
    if (filters.categories.length > 0) {
      result = result.filter(tx => filters.categories.includes(tx.category));
    }
    if (filters.subcategories.length > 0) {
      result = result.filter(tx => tx.subcategory && filters.subcategories.includes(tx.subcategory));
    }

    // Filter by description
    if (filters.description) {
      const searchTerm = filters.description.toLowerCase();
      result = result.filter(tx =>
        tx.description.toLowerCase().includes(searchTerm)
      );
    }

    // Filter by amount range
    const minAmount = parseFloat(filters.minAmount);
    if (!isNaN(minAmount)) {
      result = result.filter(tx => tx.amount >= minAmount);
    }
    const maxAmount = parseFloat(filters.maxAmount);
    if (!isNaN(maxAmount)) {
      result = result.filter(tx => tx.amount <= maxAmount);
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
  }, [transactions, filters.categories, filters.subcategories, filters.description, filters.minAmount, filters.maxAmount, sortField, sortDirection]);

  // Calculate totals for displayed transactions
  const transactionTotals = useMemo(() => {
    let income = 0;
    let expenses = 0;
    filteredAndSortedTransactions.forEach((tx) => {
      if (tx.type === 'Income') {
        income += tx.amount;
      } else {
        expenses += tx.net_amount;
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
      setCloneDraft(null);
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

  // "Apply to All Similar" - instead of updating just this one row,
  // propagates type/category/subcategory/source to every transaction with
  // the identical description (this one included, since it already
  // shares that description) in a single backend call.
  const applyToSimilarMutation = useMutation({
    mutationFn: (data: { description: string; type: string; category: string; subcategory?: string; import_source_id?: number | null }) =>
      api.transactions.applyToSimilar(data),
    onSuccess: (result) => {
      queryClient.invalidateQueries({ queryKey: ['transactions'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      setEditTransaction(null);
      alert(`Updated ${result.updated} transaction(s) with this description.`);
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => api.transactions.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['transactions'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      setDeleteTarget(null);
    },
  });

  // Reimbursements - money received back from someone else against the
  // transaction being edited. Only meaningful once a transaction exists
  // (not for Add/Clone), so this is scoped to editTransaction.
  const { data: reimbursements } = useQuery({
    queryKey: ['reimbursements', editTransaction?.id],
    queryFn: () => api.reimbursements.list(editTransaction!.id),
    enabled: !!editTransaction,
  });

  const [reimbursementDraft, setReimbursementDraft] = useState({
    date: new Date().toISOString().split('T')[0],
    amount: '',
    notes: '',
  });

  const addReimbursementMutation = useMutation({
    mutationFn: (data: { date: string; amount: number; notes?: string }) =>
      api.reimbursements.create(editTransaction!.id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['reimbursements', editTransaction?.id] });
      queryClient.invalidateQueries({ queryKey: ['transactions'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      setReimbursementDraft({ date: new Date().toISOString().split('T')[0], amount: '', notes: '' });
    },
  });

  const deleteReimbursementMutation = useMutation({
    mutationFn: (id: number) => api.reimbursements.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['reimbursements', editTransaction?.id] });
      queryClient.invalidateQueries({ queryKey: ['transactions'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
    },
  });

  // Derived from the live reimbursements query (not editTransaction.net_amount,
  // which is a stale snapshot taken when the modal opened) so the running net
  // updates immediately as reimbursements are added/removed in this session.
  const liveReimbursedTotal = (reimbursements ?? []).reduce((sum, r) => sum + r.amount, 0);

  const bulkUpdateMutation = useMutation({
    mutationFn: () =>
      api.transactions.bulkUpdate(Array.from(selectedIds), {
        type: bulkEditForm.type || undefined,
        category: bulkEditForm.category || undefined,
        subcategory: bulkEditForm.subcategory || undefined,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['transactions'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      setShowBulkEditModal(false);
      setBulkEditForm({ type: '', category: '', subcategory: '' });
      setSelectedIds(new Set());
    },
  });

  const bulkDeleteMutation = useMutation({
    mutationFn: () => api.transactions.bulkDelete(Array.from(selectedIds)),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['transactions'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      setBulkDeleteConfirm(false);
      setSelectedIds(new Set());
    },
  });

  const toggleSelected = (id: number) => {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const allVisibleSelected =
    filteredAndSortedTransactions.length > 0 && filteredAndSortedTransactions.every((tx) => selectedIds.has(tx.id));
  const toggleSelectAllVisible = () => {
    setSelectedIds((prev) => {
      if (allVisibleSelected) {
        const next = new Set(prev);
        filteredAndSortedTransactions.forEach((tx) => next.delete(tx.id));
        return next;
      }
      const next = new Set(prev);
      filteredAndSortedTransactions.forEach((tx) => next.add(tx.id));
      return next;
    });
  };

  const handleSubmit = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const formData = new FormData(e.currentTarget);

    const sourceRaw = formData.get('import_source_id') as string;

    const data = {
      date: formData.get('date') as string,
      amount: parseFloat(formData.get('amount') as string),
      description: formData.get('description') as string,
      type: formData.get('type') as 'Income' | 'Expense' | 'Contribution',
      category: formData.get('category') as string,
      subcategory: formData.get('subcategory') as string || undefined,
      import_source_id: sourceRaw ? parseInt(sourceRaw, 10) : null,
    };

    if (editTransaction) {
      if (applyToSimilar) {
        applyToSimilarMutation.mutate({
          description: data.description,
          type: data.type,
          category: data.category,
          subcategory: data.subcategory,
          import_source_id: data.import_source_id,
        });
      } else {
        updateMutation.mutate({ id: editTransaction.id, data });
      }
    } else {
      createMutation.mutate(data);
      if (addAnother) {
        (e.target as HTMLFormElement).amount.value = '';
        (e.target as HTMLFormElement).description.value = '';
      }
    }
  };

  // Pre-fills the Add form with another transaction's details as a draft -
  // nothing is written until the user actually submits (or clears) the form,
  // so cancelling leaves no row behind.
  const handleClone = (tx: Transaction) => {
    setEditTransaction(null);
    setCloneDraft({ ...tx, date: new Date().toISOString().split('T')[0] });
    setSelectedType(tx.type);
    setShowAddModal(true);
  };

  const clearFilters = () => {
    setQuickRange('all');
    setFilters({ startDate: '', endDate: '', type: '', categories: [], subcategories: [], description: '', minAmount: '', maxAmount: '', sourceId: '' });
  };

  // Exports exactly what's currently on screen - filteredAndSortedTransactions
  // already has every active filter applied (server-side date/type/category/
  // source plus the client-side description/amount-range ones), so this is
  // the one array guaranteed to match what the user is looking at, rather
  // than re-deriving a separate filter set server-side that could drift out
  // of sync with the table.
  const exportFilteredCsv = () => {
    const escapeCsv = (value: string | number) => {
      const s = String(value ?? '');
      return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
    };
    const header = ['date', 'amount', 'description', 'type', 'category', 'subcategory', 'source'];
    const lines = [header.join(',')];
    filteredAndSortedTransactions.forEach((tx) => {
      lines.push([
        tx.date, tx.amount, tx.description, tx.type, tx.category, tx.subcategory ?? '', tx.source ?? '',
      ].map(escapeCsv).join(','));
    });
    const blob = new Blob([lines.join('\n')], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `transactions_${exportFilenameSuffix()}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  // A compact, filesystem-safe summary of whichever filters are active, so
  // re-exporting under slightly different filters doesn't silently
  // overwrite the same generic "transactions.csv" in the user's downloads.
  const exportFilenameSuffix = () => {
    const parts: string[] = [];
    if (filters.sourceId) {
      const sourceName = importSources.find((s) => String(s.id) === filters.sourceId)?.name;
      if (sourceName) parts.push(sourceName);
    }
    if (filters.type) parts.push(filters.type);
    if (filters.categories.length > 0) parts.push(filters.categories.join('-'));
    if (filters.subcategories.length > 0) parts.push(filters.subcategories.join('-'));
    if (dateRange.startDate || dateRange.endDate) {
      parts.push(`${dateRange.startDate || 'start'}_to_${dateRange.endDate || 'now'}`);
    } else if (quickRange !== 'all') {
      parts.push(quickRange === 'ytd' ? 'ytd' : `last${quickRange}days`);
    }
    if (filters.description) parts.push(`desc-${filters.description}`);
    if (filters.minAmount) parts.push(`min${filters.minAmount}`);
    if (filters.maxAmount) parts.push(`max${filters.maxAmount}`);
    if (parts.length === 0) return 'all';
    return parts.join('_').replace(/[^a-zA-Z0-9_\-]+/g, '-');
  };

  useEffect(() => {
    // Covers Add (fresh defaults), Edit, and Clone - previously only
    // editTransaction was handled here, so cloning a non-Expense
    // transaction left selectedType stale at whatever it was before,
    // mismatching the category dropdown against defaultValue={formDefaults}.
    // Now also drives selectedCategory, which the new Subcategory dropdown
    // depends on to fetch the right options.
    if (showAddModal || editTransaction || cloneDraft) {
      const source = editTransaction ?? cloneDraft;
      setSelectedType(source?.type || 'Expense');
      setSelectedCategory(source?.category || '');
      setSelectedSubcategory(source?.subcategory || '');
      setApplyToSimilar(false);
      setReimbursementDraft({ date: new Date().toISOString().split('T')[0], amount: '', notes: '' });
    }
  }, [showAddModal, editTransaction, cloneDraft]);

  const formDefaults = editTransaction ?? cloneDraft;

  // Live category suggestion as the user types a description - the
  // description Input stays uncontrolled (defaultValue, matching the rest
  // of this form) and just mirrors its value into this tracking state via
  // onChange, so the "Apply" action below can write directly into the
  // (also uncontrolled) category/subcategory fields via formRef, the same
  // imperative-DOM pattern "Add Another" already uses to reset the form.
  const formRef = useRef<HTMLFormElement>(null);
  const [liveDescription, setLiveDescription] = useState('');
  useEffect(() => {
    if (showAddModal || editTransaction) {
      setLiveDescription(formDefaults?.description ?? '');
    }
  }, [showAddModal, editTransaction, formDefaults]);
  const debouncedDescription = useDebouncedValue(liveDescription, 400);
  const { data: prediction } = useQuery({
    queryKey: ['predict-category', debouncedDescription, selectedType],
    queryFn: () => api.transactions.predict(debouncedDescription, selectedType),
    enabled: (showAddModal || !!editTransaction) && debouncedDescription.trim().length >= 3,
  });
  // Only offer a suggestion whose type already matches what's selected -
  // applying a category from a different type would require switching Type
  // first (which reloads the category list), more complexity than this
  // quick-win feature is worth.
  const applicablePrediction = prediction && prediction.type === selectedType ? prediction : null;

  const applyPrediction = () => {
    if (!applicablePrediction || !formRef.current) return;
    // Category stays an uncontrolled field (matches the rest of this form),
    // so it's still written imperatively - but Subcategory is now a
    // controlled Select (its options depend on the category, which this
    // same click is changing), so it goes through state instead.
    const form = formRef.current as HTMLFormElement & { category: HTMLSelectElement };
    form.category.value = applicablePrediction.category;
    setSelectedCategory(applicablePrediction.category);
    setSelectedSubcategory(applicablePrediction.subcategory ?? '');
  };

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
        <MultiSelect
          placeholder="All Categories"
          selected={filters.categories}
          onChange={(categories) => {
            // Drop any selected subcategory that no longer belongs to one of
            // the newly-selected categories, so the filter doesn't silently
            // keep applying a now-irrelevant subcategory the dropdown no
            // longer even shows as an option.
            const stillValid = new Set(
              (transactions ?? [])
                .filter((tx) => tx.subcategory && (categories.length === 0 || categories.includes(tx.category)))
                .map((tx) => tx.subcategory as string)
            );
            setFilters({
              ...filters,
              categories,
              subcategories: filters.subcategories.filter((s) => stillValid.has(s)),
            });
          }}
          options={availableCategoryOptions.map((c) => ({ value: c, label: c }))}
          className="min-w-[160px]"
        />
        <MultiSelect
          placeholder="All Subcategories"
          selected={filters.subcategories}
          onChange={(subcategories) => setFilters({ ...filters, subcategories })}
          options={availableSubcategoryOptions.map((s) => ({ value: s, label: s }))}
          className="min-w-[160px]"
        />
        <Select
          value={filters.sourceId}
          onChange={(e) => setFilters({ ...filters, sourceId: e.target.value })}
          options={[
            { value: '', label: 'All Sources' },
            ...importSources.map((s) => ({ value: String(s.id), label: s.name })),
          ]}
        />
        <Input
          type="text"
          placeholder="Search description..."
          value={filters.description}
          onChange={(e) => setFilters({ ...filters, description: e.target.value })}
          className="min-w-[200px]"
        />
        <Input
          type="number"
          placeholder="Min Amount"
          value={filters.minAmount}
          onChange={(e) => setFilters({ ...filters, minAmount: e.target.value })}
          className="w-32"
        />
        <Input
          type="number"
          placeholder="Max Amount"
          value={filters.maxAmount}
          onChange={(e) => setFilters({ ...filters, maxAmount: e.target.value })}
          className="w-32"
        />
        <Button variant="secondary" onClick={clearFilters}>
          Clear
        </Button>
        <Button variant="secondary" onClick={exportFilteredCsv} disabled={filteredAndSortedTransactions.length === 0}>
          Export {filteredAndSortedTransactions.length} Transaction{filteredAndSortedTransactions.length === 1 ? '' : 's'}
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

      {/* Bulk action bar */}
      {selectedIds.size > 0 && (
        <div className="flex items-center gap-3 mb-4 bg-primary/10 border border-primary/40 rounded-lg px-4 py-2">
          <span className="text-sm font-medium">{selectedIds.size} selected</span>
          <Button size="sm" onClick={() => setShowBulkEditModal(true)}>
            <Edit2 size={14} className="mr-1" />
            Edit Selected
          </Button>
          <Button size="sm" variant="danger" onClick={() => setBulkDeleteConfirm(true)}>
            <Trash2 size={14} className="mr-1" />
            Delete Selected
          </Button>
          <button
            className="flex items-center gap-1 text-sm text-gray-400 hover:text-white ml-auto"
            onClick={() => setSelectedIds(new Set())}
          >
            <X size={14} />
            Clear
          </button>
        </div>
      )}

      {/* Transactions Table */}
      <div className="bg-gray-800 rounded-lg border border-gray-700 overflow-auto max-h-[calc(100vh-280px)]">
        <table className="w-full">
          <thead className="bg-gray-700 sticky top-0 z-10">
            <tr>
              <th className="p-3 w-10">
                <input
                  type="checkbox"
                  checked={allVisibleSelected}
                  onChange={toggleSelectAllVisible}
                  className="rounded"
                  aria-label="Select all visible transactions"
                />
              </th>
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
              <th className="text-left p-3">Source</th>
              <th className="text-center p-3">Actions</th>
            </tr>
          </thead>
          <tbody>
            {isLoading ? (
              <tr>
                <td colSpan={8} className="p-4 text-center text-gray-400">
                  Loading...
                </td>
              </tr>
            ) : !filteredAndSortedTransactions.length ? (
              <tr>
                <td colSpan={8} className="p-4 text-center text-gray-400">
                  No transactions found
                </td>
              </tr>
            ) : (
              filteredAndSortedTransactions.map((tx: Transaction) => (
                <tr key={tx.id} className={`border-t border-gray-700 hover:bg-gray-700/50 ${selectedIds.has(tx.id) ? 'bg-primary/5' : ''}`}>
                  <td className="p-3">
                    <input
                      type="checkbox"
                      checked={selectedIds.has(tx.id)}
                      onChange={() => toggleSelected(tx.id)}
                      className="rounded"
                      aria-label={`Select ${tx.description}`}
                    />
                  </td>
                  <td className="p-3">{formatDate(tx.date)}</td>
                  <td className="p-3">{tx.description}</td>
                  <td className="p-3">
                    {tx.category || <span className="text-gray-500 italic">Uncategorized</span>}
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
                    {tx.reimbursed_total > 0 && (
                      <div
                        className="text-xs text-gray-400 font-normal"
                        title={`Reimbursed ${formatMoney(tx.reimbursed_total)} - net ${formatMoney(tx.net_amount)}`}
                      >
                        net {formatMoney(tx.net_amount)}
                      </div>
                    )}
                  </td>
                  <td className="p-3 text-gray-400">{tx.source || '—'}</td>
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
                      onClick={() => setDeleteTarget(tx)}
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
          setCloneDraft(null);
        }}
        title={editTransaction ? 'Edit Transaction' : cloneDraft ? 'Clone Transaction' : 'Add Transaction'}
        size="lg"
      >
        <form ref={formRef} onSubmit={handleSubmit} className="space-y-4">
          <Input
            name="date"
            type="date"
            label="Date"
            defaultValue={formDefaults?.date || new Date().toISOString().split('T')[0]}
            required
          />
          <Select
            name="type"
            label="Type"
            options={TRANSACTION_TYPES}
            defaultValue={formDefaults?.type || 'Expense'}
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
            defaultValue={formDefaults?.category}
            onChange={(e) => {
              setSelectedCategory(e.target.value);
              setSelectedSubcategory('');
            }}
            required
          />
          <Select
            name="subcategory"
            label="Subcategory (optional)"
            value={selectedSubcategory}
            onChange={(e) => setSelectedSubcategory(e.target.value)}
            options={[
              { value: '', label: 'None' },
              ...(selectedSubcategory && !(subcategoriesData?.categories ?? []).includes(selectedSubcategory)
                ? [{ value: selectedSubcategory, label: selectedSubcategory }]
                : []),
              ...(subcategoriesData?.categories ?? []).map((s) => ({ value: s, label: s })),
            ]}
          />
          <Input
            name="amount"
            type="number"
            step="0.01"
            label="Amount"
            defaultValue={formDefaults?.amount}
            required
          />
          <Input
            name="description"
            label="Description"
            defaultValue={formDefaults?.description}
            onChange={(e) => setLiveDescription(e.target.value)}
            required
          />
          {applicablePrediction && (
            <button
              type="button"
              onClick={applyPrediction}
              className="flex items-center gap-2 text-sm bg-primary/10 hover:bg-primary/20 border border-primary/40 rounded px-3 py-2 w-full text-left transition-colors"
            >
              <Sparkles size={14} className="text-primary flex-shrink-0" />
              <span>
                Suggested: <span className="font-medium">{applicablePrediction.category}</span>
                {applicablePrediction.subcategory && <span className="text-gray-400"> / {applicablePrediction.subcategory}</span>}
              </span>
              <span className="ml-auto text-primary text-xs">Apply</span>
            </button>
          )}
          <Select
            name="import_source_id"
            label="Source (optional)"
            defaultValue={formDefaults?.import_source_id ? String(formDefaults.import_source_id) : ''}
            options={[
              { value: '', label: 'No source' },
              ...importSources.map((s) => ({ value: String(s.id), label: s.name })),
            ]}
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

          {editTransaction && (
            <label className="flex items-center gap-2 text-sm" title="Copies Type/Category/Subcategory/Source onto every other transaction with this exact description, instead of just this one">
              <input
                type="checkbox"
                checked={applyToSimilar}
                onChange={(e) => setApplyToSimilar(e.target.checked)}
                className="rounded"
              />
              Apply to all transactions with this description
            </label>
          )}

          {editTransaction && (
            <div className="border-t border-gray-700 pt-3 space-y-2">
              <div className="text-sm font-medium text-gray-300" title="Money received back from someone else for this charge - the original amount above stays intact (e.g. for credit card points), while this offsets what counts as spent elsewhere in the app">
                Reimbursed by Others
              </div>
              {reimbursements && reimbursements.length > 0 && (
                <div className="space-y-1">
                  {reimbursements.map((r) => (
                    <div key={r.id} className="flex items-center justify-between gap-2 text-sm bg-gray-900/40 rounded px-2 py-1">
                      <span className="text-gray-300">
                        {r.date} · {formatMoney(r.amount)}
                        {r.notes && <span className="text-gray-500"> ({r.notes})</span>}
                      </span>
                      <button
                        type="button"
                        onClick={() => deleteReimbursementMutation.mutate(r.id)}
                        className="text-gray-400 hover:text-red-400"
                      >
                        <X size={14} />
                      </button>
                    </div>
                  ))}
                </div>
              )}
              <div className="flex gap-2 items-end">
                <Input
                  type="date"
                  value={reimbursementDraft.date}
                  onChange={(e) => setReimbursementDraft((d) => ({ ...d, date: e.target.value }))}
                  className="flex-1"
                />
                <Input
                  type="number"
                  step="0.01"
                  placeholder="Amount"
                  value={reimbursementDraft.amount}
                  onChange={(e) => setReimbursementDraft((d) => ({ ...d, amount: e.target.value }))}
                  className="w-28"
                />
                <Input
                  placeholder="Notes (optional)"
                  value={reimbursementDraft.notes}
                  onChange={(e) => setReimbursementDraft((d) => ({ ...d, notes: e.target.value }))}
                  className="flex-1"
                />
                <Button
                  type="button"
                  variant="secondary"
                  disabled={addReimbursementMutation.isPending || !reimbursementDraft.amount}
                  onClick={() => {
                    const amount = parseFloat(reimbursementDraft.amount);
                    if (!amount || amount <= 0) return;
                    addReimbursementMutation.mutate({
                      date: reimbursementDraft.date,
                      amount,
                      notes: reimbursementDraft.notes || undefined,
                    });
                  }}
                >
                  Add
                </Button>
              </div>
              {liveReimbursedTotal > 0 && (
                <div className="text-xs text-gray-400">
                  Reimbursed {formatMoney(liveReimbursedTotal)} of {formatMoney(editTransaction.amount)} · net {formatMoney(editTransaction.amount - liveReimbursedTotal)}
                </div>
              )}
            </div>
          )}

          <div className="flex gap-2 pt-4">
            <Button
              type="submit"
              variant="success"
              className="flex-1"
              disabled={createMutation.isPending || updateMutation.isPending || applyToSimilarMutation.isPending}
            >
              {editTransaction
                ? applyToSimilar
                  ? applyToSimilarMutation.isPending ? 'Applying...' : 'Apply to Similar'
                  : updateMutation.isPending ? 'Saving...' : 'Save Changes'
                : createMutation.isPending ? 'Adding...' : 'Add Transaction'}
            </Button>
            <Button
              type="button"
              variant="secondary"
              onClick={() => {
                setShowAddModal(false);
                setEditTransaction(null);
                setCloneDraft(null);
              }}
            >
              Cancel
            </Button>
          </div>
        </form>
      </Modal>

      {/* Delete Confirmation Modal */}
      <Modal
        isOpen={!!deleteTarget}
        onClose={() => setDeleteTarget(null)}
        title="Delete Transaction"
        size="sm"
        confirmOnClose={false}
      >
        {deleteTarget && (
          <div className="space-y-4">
            <p className="text-gray-300">
              Delete <span className="font-semibold text-white">"{deleteTarget.description}"</span> for{' '}
              <span className="font-semibold text-white">{formatMoney(deleteTarget.amount)}</span> on{' '}
              {formatDate(deleteTarget.date)}?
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

      {/* Bulk Edit Modal */}
      <Modal
        isOpen={showBulkEditModal}
        onClose={() => setShowBulkEditModal(false)}
        title={`Edit ${selectedIds.size} Transaction${selectedIds.size === 1 ? '' : 's'}`}
      >
        <div className="space-y-4">
          <p className="text-sm text-gray-400">
            Only fields you change here are applied - leave a field at "Don't change" to keep each
            transaction's existing value.
          </p>
          <Select
            label="Type"
            value={bulkEditForm.type}
            onChange={(e) => setBulkEditForm((f) => ({ ...f, type: e.target.value, category: '' }))}
            options={[{ value: '', label: "Don't change" }, ...TRANSACTION_TYPES]}
          />
          <Select
            label="Category"
            value={bulkEditForm.category}
            onChange={(e) => setBulkEditForm((f) => ({ ...f, category: e.target.value, subcategory: '' }))}
            options={[
              { value: '', label: "Don't change" },
              ...(bulkCategoriesData?.categories || []).map((c) => ({ value: c, label: c })),
            ]}
          />
          <Select
            label="Subcategory"
            value={bulkEditForm.subcategory}
            onChange={(e) => setBulkEditForm((f) => ({ ...f, subcategory: e.target.value }))}
            disabled={!bulkEditForm.category}
            options={[
              { value: '', label: bulkEditForm.category ? "Don't change" : 'Pick a category first' },
              ...(bulkSubcategoriesData?.categories || []).map((s) => ({ value: s, label: s })),
            ]}
          />
          <div className="flex gap-2 pt-2">
            <Button
              className="flex-1"
              onClick={() => bulkUpdateMutation.mutate()}
              disabled={
                bulkUpdateMutation.isPending ||
                (!bulkEditForm.type && !bulkEditForm.category && !bulkEditForm.subcategory)
              }
            >
              {bulkUpdateMutation.isPending ? 'Applying...' : `Apply to ${selectedIds.size}`}
            </Button>
            <Button variant="secondary" onClick={() => setShowBulkEditModal(false)}>
              Cancel
            </Button>
          </div>
        </div>
      </Modal>

      {/* Bulk Delete Confirmation Modal */}
      <Modal
        isOpen={bulkDeleteConfirm}
        onClose={() => setBulkDeleteConfirm(false)}
        title="Delete Transactions"
        size="sm"
        confirmOnClose={false}
      >
        <div className="space-y-4">
          <p className="text-gray-300">
            Delete <span className="font-semibold text-white">{selectedIds.size}</span> selected
            transaction{selectedIds.size === 1 ? '' : 's'}? This can't be undone.
          </p>
          <div className="flex gap-2">
            <Button
              variant="danger"
              className="flex-1"
              onClick={() => bulkDeleteMutation.mutate()}
              disabled={bulkDeleteMutation.isPending}
            >
              {bulkDeleteMutation.isPending ? 'Deleting...' : 'Delete'}
            </Button>
            <Button variant="secondary" onClick={() => setBulkDeleteConfirm(false)}>
              Cancel
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
