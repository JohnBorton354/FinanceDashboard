import { useState, useEffect, useMemo } from 'react';
import { useQuery, useQueries, useMutation, useQueryClient } from '@tanstack/react-query';
import { Settings as SettingsIcon, Check, X, ChevronDown, ChevronRight, Copy } from 'lucide-react';
import {
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  LineChart,
  Line,
  Legend,
  ScatterChart,
  Scatter,
  ZAxis,
} from 'recharts';
import { api } from '../api/client';
import { Button } from '../components/Button';
import { Input } from '../components/Input';
import { Select } from '../components/Select';
import { Modal } from '../components/Modal';
import { ProgressBar } from '../components/ProgressBar';
import type { Budget, Transaction } from '../types';
import { parseLocalDate } from '../utils/date';

type ViewMode = 'history' | 'yearly' | 'trend';

interface CategoryHistoryRow {
  category: string;
  budget: number;
  spent: number;
  variance: number;
  percentUsed: number;
  metBudget: boolean;
}

function formatMoney(amount: number): string {
  return `$${amount.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

function CategoryBreakdownRow({
  cat, expanded, onToggle, transactions, showProgress, metLabel,
}: {
  cat: CategoryHistoryRow;
  expanded: boolean;
  onToggle: () => void;
  transactions: Transaction[];
  showProgress: boolean;
  metLabel: string;
}) {
  const colSpan = showProgress ? 6 : 5;
  return (
    <>
      <tr className="border-t border-gray-700 hover:bg-gray-700/30 cursor-pointer" onClick={onToggle}>
        <td className="p-3 font-medium">
          <span className="inline-flex items-center gap-1">
            {expanded ? <ChevronDown size={14} className="text-gray-400" /> : <ChevronRight size={14} className="text-gray-400" />}
            {cat.category}
          </span>
        </td>
        <td className="p-3 text-right">{formatMoney(cat.budget)}</td>
        <td className="p-3 text-right">{formatMoney(cat.spent)}</td>
        <td className={`p-3 text-right ${cat.variance >= 0 ? 'text-green-400' : 'text-red-400'}`}>
          {cat.variance >= 0 ? '+' : ''}{formatMoney(Math.abs(cat.variance))}
        </td>
        <td className="p-3 text-center">
          {cat.metBudget ? (
            <span className="inline-flex items-center gap-1 text-green-400">
              <Check size={16} /> {metLabel}
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 text-red-400">
              <X size={16} /> Over
            </span>
          )}
        </td>
        {showProgress && (
          <td className="p-3">
            <div className="bg-gray-600 rounded-full h-2">
              <div
                className={`h-2 rounded-full ${cat.metBudget ? 'bg-green-500' : 'bg-red-500'}`}
                style={{ width: `${Math.min(cat.percentUsed, 100)}%` }}
              />
            </div>
          </td>
        )}
      </tr>
      {expanded && (
        <tr className="bg-gray-900/40">
          <td colSpan={colSpan} className="p-3">
            {transactions.length === 0 ? (
              <div className="text-sm text-gray-500 pl-5">No transactions contributed to this category in this period.</div>
            ) : (
              <div className="pl-5 space-y-1 max-h-48 overflow-auto">
                {transactions.map((tx) => (
                  <div key={tx.id} className="flex justify-between gap-4 text-sm">
                    <span className="text-gray-300">
                      {tx.date} · {tx.description}
                      {tx.subcategory && <span className="text-gray-500"> ({tx.subcategory})</span>}
                    </span>
                    <span className="text-gray-200 flex-shrink-0">{formatMoney(tx.amount)}</span>
                  </div>
                ))}
              </div>
            )}
          </td>
        </tr>
      )}
    </>
  );
}

export default function Budgets() {
  const queryClient = useQueryClient();
  const [viewMode, setViewMode] = useState<ViewMode>('history');
  const [selectedYear, setSelectedYear] = useState(new Date().getFullYear());
  const [selectedMonth, setSelectedMonth] = useState(new Date().getMonth());
  const [useLogScale, setUseLogScale] = useState(true);
  const [selectedCategoryFilter, setSelectedCategoryFilter] = useState<string>('all');
  const [expandedHistoryCategories, setExpandedHistoryCategories] = useState<Set<string>>(new Set());
  const [expandedYearlyCategories, setExpandedYearlyCategories] = useState<Set<string>>(new Set());

  const [showSetBudgetsModal, setShowSetBudgetsModal] = useState(false);
  const [modalYear, setModalYear] = useState(selectedYear);
  const [modalBudgetValues, setModalBudgetValues] = useState<Record<string, number>>({});
  const [modalHasChanges, setModalHasChanges] = useState(false);
  const [showCopyFromYear, setShowCopyFromYear] = useState(false);

  // Fetch all transactions for history analysis. Key must start with
  // 'transactions' so it's invalidated after adding/editing/importing
  // transactions elsewhere - otherwise budget breakdowns go stale.
  const { data: allTransactions } = useQuery({
    queryKey: ['transactions', 'all'],
    queryFn: () => api.transactions.list({}),
  });

  const { data: categoriesData } = useQuery({
    queryKey: ['categories', 'Expense'],
    queryFn: () => api.categories.list('Expense'),
  });

  // Get years with transaction data
  const availableYears = useMemo(() => {
    if (!allTransactions) return [new Date().getFullYear()];
    const years = new Set<number>();
    allTransactions.forEach((tx: Transaction) => {
      years.add(parseLocalDate(tx.date).getFullYear());
    });
    return Array.from(years).sort((a, b) => b - a);
  }, [allTransactions]);

  // Years selectable for budgeting: years with data, plus a nearby range so you
  // can set a budget for a year with no transactions yet (e.g. next year).
  const yearOptions = useMemo(() => {
    const currentCalendarYear = new Date().getFullYear();
    const nearbyRange = Array.from({ length: 6 }, (_, i) => currentCalendarYear - 3 + i);
    return Array.from(new Set([...availableYears, ...nearbyRange])).sort((a, b) => b - a);
  }, [availableYears]);

  // Budgets are set per year - fetch every selectable year's budgets at once
  const budgetYearQueries = useQueries({
    queries: yearOptions.map((year) => ({
      queryKey: ['budgets', year],
      queryFn: () => api.budgets.list(year),
    })),
  });

  const budgetsByYear = useMemo(() => {
    const map: Record<number, Record<string, number>> = {};
    yearOptions.forEach((year, i) => {
      const data = budgetYearQueries[i]?.data;
      const values: Record<string, number> = {};
      (data ?? []).forEach((b: Budget) => { values[b.category] = b.amount; });
      map[year] = values;
    });
    return map;
  }, [yearOptions, budgetYearQueries]);

  const saveMutation = useMutation({
    mutationFn: (budgets: Budget[]) => api.budgets.save(budgets, modalYear),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['budgets', modalYear] });
      setModalHasChanges(false);
      setShowSetBudgetsModal(false);
    },
  });

  const openSetBudgetsModal = () => {
    setModalYear(selectedYear);
    setShowSetBudgetsModal(true);
  };

  // Initialize/reset the modal's editable values whenever it opens or the
  // year being edited within it changes
  useEffect(() => {
    if (showSetBudgetsModal) {
      setModalBudgetValues(budgetsByYear[modalYear] ?? {});
      setModalHasChanges(false);
      setShowCopyFromYear(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [showSetBudgetsModal, modalYear]);

  const copyBudgetsFromYear = (sourceYear: number) => {
    setModalBudgetValues(budgetsByYear[sourceYear] ?? {});
    setModalHasChanges(true);
    setShowCopyFromYear(false);
  };

  // Calculate spending for a specific month
  const getMonthSpending = (year: number, month: number) => {
    if (!allTransactions) return {};
    const spending: Record<string, number> = {};
    allTransactions.forEach((tx: Transaction) => {
      const txDate = parseLocalDate(tx.date);
      if (tx.type === 'Expense' && txDate.getFullYear() === year && txDate.getMonth() === month) {
        spending[tx.category] = (spending[tx.category] || 0) + tx.amount;
      }
    });
    return spending;
  };

  // Calculate spending for entire year
  const getYearSpending = (year: number) => {
    if (!allTransactions) return {};
    const spending: Record<string, number> = {};
    allTransactions.forEach((tx: Transaction) => {
      const txDate = parseLocalDate(tx.date);
      if (tx.type === 'Expense' && txDate.getFullYear() === year) {
        spending[tx.category] = (spending[tx.category] || 0) + tx.amount;
      }
    });
    return spending;
  };

  // Transactions that contributed to a category's spending in a period (month, or
  // the whole year when month is null) - the "what made up this number" drill-down.
  const getCategoryTransactions = (year: number, month: number | null, category: string): Transaction[] => {
    if (!allTransactions) return [];
    return allTransactions
      .filter((tx: Transaction) => {
        if (tx.type !== 'Expense' || tx.category !== category) return false;
        const txDate = parseLocalDate(tx.date);
        if (txDate.getFullYear() !== year) return false;
        if (month !== null && txDate.getMonth() !== month) return false;
        return true;
      })
      .sort((a: Transaction, b: Transaction) => b.amount - a.amount);
  };

  const toggleExpanded = (set: Set<string>, setter: (s: Set<string>) => void, category: string) => {
    const next = new Set(set);
    if (next.has(category)) next.delete(category);
    else next.add(category);
    setter(next);
  };

  // Determine budget status for a month: 'green' | 'yellow' | 'red'
  const getMonthStatus = (year: number, month: number): 'green' | 'yellow' | 'red' | 'none' => {
    const budgetValues = budgetsByYear[year] ?? {};
    const spending = getMonthSpending(year, month);
    const totalSpent = Object.values(spending).reduce((sum, v) => sum + v, 0);
    const totalBudget = Object.values(budgetValues).reduce((sum, v) => sum + v, 0);

    if (totalSpent === 0 && totalBudget === 0) return 'none';
    if (totalBudget > 0 && totalSpent > totalBudget) return 'red';

    // Check if any category is over budget
    const anyOverBudget = Object.keys(budgetValues).some(cat => {
      const catBudget = budgetValues[cat] || 0;
      const catSpent = spending[cat] || 0;
      return catBudget > 0 && catSpent > catBudget;
    });

    if (anyOverBudget) return 'yellow';
    return 'green';
  };

  // Determine budget status for a year
  const getYearStatus = (year: number): 'green' | 'yellow' | 'red' | 'none' => {
    const budgetValues = budgetsByYear[year] ?? {};
    const spending = getYearSpending(year);
    const totalSpent = Object.values(spending).reduce((sum, v) => sum + v, 0);
    const annualBudget = Object.values(budgetValues).reduce((sum, v) => sum + v, 0) * 12;

    if (totalSpent === 0 && annualBudget === 0) return 'none';
    if (annualBudget > 0 && totalSpent > annualBudget) return 'red';

    // Check if any category is over annual budget
    const anyOverBudget = Object.keys(budgetValues).some(cat => {
      const catBudget = (budgetValues[cat] || 0) * 12;
      const catSpent = spending[cat] || 0;
      return catBudget > 0 && catSpent > catBudget;
    });

    if (anyOverBudget) return 'yellow';
    return 'green';
  };

  // Monthly history data for charts (used in yearly view)
  const monthlyHistory = useMemo(() => {
    if (!allTransactions) return [];
    const budgetValues = budgetsByYear[selectedYear] ?? {};
    const totalBudget = Object.values(budgetValues).reduce((sum, v) => sum + v, 0);
    const months = [];
    for (let m = 0; m < 12; m++) {
      const spending = getMonthSpending(selectedYear, m);
      const totalSpent = Object.values(spending).reduce((sum, v) => sum + v, 0);
      const metBudget = totalBudget > 0 && totalSpent <= totalBudget;

      months.push({
        month: new Date(selectedYear, m).toLocaleString('default', { month: 'short' }),
        monthIndex: m,
        spent: Math.round(totalSpent),
        budget: totalBudget,
        metBudget,
        variance: Math.round(totalBudget - totalSpent),
      });
    }
    return months;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [allTransactions, selectedYear, budgetsByYear]);

  // Budget vs actual across every month from the earliest year with data
  // through the current month - the multi-year counterpart to monthlyHistory
  // above (which is scoped to a single selected year).
  const multiYearHistory = useMemo(() => {
    if (!allTransactions || availableYears.length === 0) return [];
    const earliestYear = Math.min(...availableYears);
    const today = new Date();
    const months: { label: string; budget: number; spent: number; metBudget: boolean }[] = [];
    for (let year = earliestYear; year <= today.getFullYear(); year++) {
      const lastMonth = year === today.getFullYear() ? today.getMonth() : 11;
      const budgetValues = budgetsByYear[year] ?? {};
      const totalBudget = Object.values(budgetValues).reduce((sum, v) => sum + v, 0);
      for (let m = 0; m <= lastMonth; m++) {
        const spending = getMonthSpending(year, m);
        const totalSpent = Object.values(spending).reduce((sum, v) => sum + v, 0);
        months.push({
          label: `${new Date(year, m).toLocaleString('default', { month: 'short' })} '${String(year).slice(2)}`,
          budget: Math.round(totalBudget),
          spent: Math.round(totalSpent),
          metBudget: totalBudget === 0 || totalSpent <= totalBudget,
        });
      }
    }
    return months;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [allTransactions, availableYears, budgetsByYear]);

  const monthsWithBudgetData = multiYearHistory.filter((m) => m.budget > 0);
  const multiYearOverCount = monthsWithBudgetData.filter((m) => !m.metBudget).length;

  const DAY_NAMES = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

  // Daily expense scatter data for selected month
  const dailyExpenses = useMemo(() => {
    if (!allTransactions) return [];

    return allTransactions
      .filter((tx: Transaction) => {
        const txDate = parseLocalDate(tx.date);
        return tx.type === 'Expense' &&
          txDate.getFullYear() === selectedYear &&
          txDate.getMonth() === selectedMonth;
      })
      .map((tx: Transaction) => {
        const txDate = parseLocalDate(tx.date);
        return {
          day: txDate.getDate(),
          dayOfWeek: DAY_NAMES[txDate.getDay()],
          dayLabel: `${txDate.getDate()} (${DAY_NAMES[txDate.getDay()]})`,
          amount: tx.amount,
          category: tx.category,
          description: tx.description,
        };
      })
      .sort((a, b) => a.day - b.day);
  }, [allTransactions, selectedYear, selectedMonth]);

  // Filtered expenses based on category selection
  const filteredExpenses = useMemo(() => {
    if (selectedCategoryFilter === 'all') return dailyExpenses;
    return dailyExpenses.filter(e => e.category === selectedCategoryFilter);
  }, [dailyExpenses, selectedCategoryFilter]);

  // Get unique categories for color mapping
  const expenseCategories = useMemo(() => {
    const cats = new Set(dailyExpenses.map(e => e.category));
    return Array.from(cats);
  }, [dailyExpenses]);

  // Category-level history for selected period, using that period's own year's budgets
  const categoryHistory = useMemo(() => {
    const budgetValues = budgetsByYear[selectedYear] ?? {};
    const spending = viewMode === 'yearly'
      ? getYearSpending(selectedYear)
      : getMonthSpending(selectedYear, selectedMonth);

    const multiplier = viewMode === 'yearly' ? 12 : 1;

    return Object.keys(budgetValues)
      .filter(cat => budgetValues[cat] > 0)
      .map(category => {
        const budget = budgetValues[category] * multiplier;
        const spent = spending[category] || 0;
        return {
          category,
          budget,
          spent: Math.round(spent),
          variance: Math.round(budget - spent),
          percentUsed: budget > 0 ? (spent / budget) * 100 : 0,
          metBudget: spent <= budget,
        };
      })
      .sort((a, b) => b.spent - a.spent);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedYear, selectedMonth, budgetsByYear, allTransactions, viewMode]);

  const handleBudgetChange = (category: string, value: string) => {
    setModalBudgetValues((prev) => ({
      ...prev,
      [category]: parseFloat(value) || 0,
    }));
    setModalHasChanges(true);
  };

  const handleSave = () => {
    const budgetList: Budget[] = Object.entries(modalBudgetValues)
      .filter(([_, amount]) => amount > 0)
      .map(([category, amount]) => ({ category, amount }));
    saveMutation.mutate(budgetList);
  };

  // Categories offered in the Set Budgets modal: the default expense category
  // list, plus any category that already has a budget for the year being edited
  const modalCategories = useMemo(() => {
    const set = new Set<string>();
    Object.keys(budgetsByYear[modalYear] ?? {}).forEach((c) => set.add(c));
    categoriesData?.categories?.forEach((c: string) => set.add(c));
    return Array.from(set).sort();
  }, [budgetsByYear, modalYear, categoriesData]);

  // Years with an actual budget set (total > 0), excluding the year currently
  // being edited - offered as "copy from" sources
  const eligibleCopyYears = useMemo(() => {
    return yearOptions
      .filter((y) => y !== modalYear)
      .filter((y) => Object.values(budgetsByYear[y] ?? {}).reduce((sum, v) => sum + v, 0) > 0)
      .sort((a, b) => b - a);
  }, [yearOptions, modalYear, budgetsByYear]);

  const modalYearSpending = getMonthSpending(modalYear, new Date().getMonth());

  const monthName = new Date(selectedYear, selectedMonth).toLocaleString('default', { month: 'long' });

  // Status color classes
  const getStatusClasses = (status: 'green' | 'yellow' | 'red' | 'none', isSelected: boolean) => {
    const base = isSelected ? 'ring-2 ring-white' : '';
    switch (status) {
      case 'green':
        return `${base} bg-green-600 hover:bg-green-500 text-white`;
      case 'yellow':
        return `${base} bg-yellow-600 hover:bg-yellow-500 text-white`;
      case 'red':
        return `${base} bg-red-600 hover:bg-red-500 text-white`;
      default:
        return `${base} bg-gray-700 hover:bg-gray-600 text-gray-300`;
    }
  };

  const MONTH_NAMES = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

  // Today's month summary for the footer - always "now", independent of
  // whichever historical year/month the tabs above are browsing
  const today = new Date();
  const todayYear = today.getFullYear();
  const todayMonth = today.getMonth();
  const todayBudgetValues = budgetsByYear[todayYear] ?? {};
  const todaySpending = getMonthSpending(todayYear, todayMonth);

  return (
    <div className="p-6 space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-2xl font-bold">Budgets</h1>
          <p className="text-gray-400">Track spending against your budget limits</p>
        </div>
        <Button onClick={openSetBudgetsModal}>
          <SettingsIcon size={18} className="mr-2" />
          Set Budgets
        </Button>
      </div>

      {/* View Mode Tabs */}
      <div className="flex gap-2 border-b border-gray-700 pb-2">
        <button
          className={`px-4 py-2 rounded-t font-medium ${viewMode === 'history' ? 'bg-gray-700 text-white' : 'text-gray-400 hover:text-white'}`}
          onClick={() => setViewMode('history')}
        >
          Monthly History
        </button>
        <button
          className={`px-4 py-2 rounded-t font-medium ${viewMode === 'yearly' ? 'bg-gray-700 text-white' : 'text-gray-400 hover:text-white'}`}
          onClick={() => setViewMode('yearly')}
        >
          Yearly Summary
        </button>
        <button
          className={`px-4 py-2 rounded-t font-medium ${viewMode === 'trend' ? 'bg-gray-700 text-white' : 'text-gray-400 hover:text-white'}`}
          onClick={() => setViewMode('trend')}
        >
          Multi-Year Trend
        </button>
      </div>

      {/* Period Selector - not shown for the Multi-Year Trend view, which
          spans every year at once rather than browsing one at a time */}
      {viewMode !== 'trend' && (
        <div className="bg-gray-800 p-4 rounded-lg border border-gray-700 space-y-4">
          {/* Year Buttons */}
          <div>
            <div className="text-sm text-gray-400 mb-2">Select Year</div>
            <div className="flex flex-wrap gap-2">
              {availableYears.map(year => {
                const status = getYearStatus(year);
                const isSelected = year === selectedYear;
                return (
                  <button
                    key={year}
                    onClick={() => setSelectedYear(year)}
                    className={`px-4 py-2 rounded-lg font-medium transition-all ${getStatusClasses(status, isSelected)}`}
                  >
                    {year}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Month Buttons (only for history view) */}
          {viewMode === 'history' && (
            <div>
              <div className="text-sm text-gray-400 mb-2">Select Month</div>
              <div className="grid grid-cols-6 gap-2">
                {MONTH_NAMES.map((month, index) => {
                  const status = getMonthStatus(selectedYear, index);
                  const isSelected = index === selectedMonth;
                  return (
                    <button
                      key={month}
                      onClick={() => setSelectedMonth(index)}
                      className={`px-3 py-2 rounded-lg font-medium transition-all ${getStatusClasses(status, isSelected)}`}
                    >
                      {month}
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          {/* Legend */}
          <div className="flex gap-4 text-xs text-gray-400 pt-2 border-t border-gray-700">
            <span className="flex items-center gap-1">
              <span className="w-3 h-3 rounded bg-green-600"></span> All under budget
            </span>
            <span className="flex items-center gap-1">
              <span className="w-3 h-3 rounded bg-yellow-600"></span> Category over budget
            </span>
            <span className="flex items-center gap-1">
              <span className="w-3 h-3 rounded bg-red-600"></span> Total over budget
            </span>
          </div>
        </div>
      )}

      {/* Monthly History View */}
      {viewMode === 'history' && (
        <>
          {/* Selected Month Details */}
          <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
            <h2 className="text-lg font-semibold mb-1">{monthName} {selectedYear} - Category Breakdown</h2>
            <p className="text-xs text-gray-400 mb-4">Click a category to see which transactions contributed to it.</p>
            <div className="overflow-auto max-h-96 rounded-lg border border-gray-700">
              <table className="w-full">
                <thead className="bg-gray-700 sticky top-0">
                  <tr>
                    <th className="text-left p-3">Category</th>
                    <th className="text-right p-3">Budget</th>
                    <th className="text-right p-3">Spent</th>
                    <th className="text-right p-3">Variance</th>
                    <th className="text-center p-3">Status</th>
                    <th className="p-3 w-48">Progress</th>
                  </tr>
                </thead>
                <tbody>
                  {categoryHistory.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="p-4 text-center text-gray-400">
                        No budgets set for {selectedYear}. Click "Set Budgets" to create some.
                      </td>
                    </tr>
                  ) : (
                    categoryHistory.map((cat) => (
                      <CategoryBreakdownRow
                        key={cat.category}
                        cat={cat}
                        expanded={expandedHistoryCategories.has(cat.category)}
                        onToggle={() => toggleExpanded(expandedHistoryCategories, setExpandedHistoryCategories, cat.category)}
                        transactions={getCategoryTransactions(selectedYear, selectedMonth, cat.category)}
                        showProgress
                        metLabel="Met"
                      />
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>

          {/* Daily Expenses Scatter Plot */}
          <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
            <div className="flex justify-between items-center mb-4">
              <h2 className="text-lg font-semibold">{monthName} {selectedYear} - Daily Expenses</h2>
              <div className="flex items-center gap-4">
                <select
                  value={selectedCategoryFilter}
                  onChange={(e) => setSelectedCategoryFilter(e.target.value)}
                  className="bg-gray-700 border border-gray-600 rounded px-3 py-1 text-sm text-white"
                >
                  <option value="all">All Categories</option>
                  {expenseCategories.map(cat => (
                    <option key={cat} value={cat}>{cat}</option>
                  ))}
                </select>
                <label className="flex items-center gap-2 text-sm text-gray-400 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={useLogScale}
                    onChange={(e) => setUseLogScale(e.target.checked)}
                    className="w-4 h-4 rounded border-gray-600 bg-gray-700 text-primary focus:ring-primary"
                  />
                  Log scale
                </label>
              </div>
            </div>
            {filteredExpenses.length === 0 ? (
              <div className="text-center text-gray-400 py-8">No spending data for this month</div>
            ) : (
              <ResponsiveContainer width="100%" height={300}>
                <ScatterChart margin={{ top: 20, right: 20, bottom: 30, left: 60 }}>
                  <XAxis
                    type="number"
                    dataKey="day"
                    name="Day"
                    domain={[1, 31]}
                    stroke="#888"
                    tick={{ fill: '#888', fontSize: 11 }}
                    tickCount={10}
                    tickFormatter={(day) => {
                      const date = new Date(selectedYear, selectedMonth, day);
                      const dayName = DAY_NAMES[date.getDay()];
                      return `${day} ${dayName}`;
                    }}
                  />
                  <YAxis
                    type="number"
                    dataKey="amount"
                    name="Amount"
                    stroke="#888"
                    tick={{ fill: '#888', fontSize: 12 }}
                    scale={useLogScale ? 'log' : 'auto'}
                    domain={useLogScale ? ['auto', 'auto'] : [0, 'auto']}
                    tickFormatter={(v) => `$${v >= 1000 ? (v/1000).toFixed(0) + 'k' : v.toFixed(0)}`}
                  />
                  <ZAxis range={[150, 300]} />
                  <Tooltip
                    cursor={{ strokeDasharray: '3 3' }}
                    content={({ active, payload }) => {
                      if (!active || !payload || !payload.length) return null;
                      const data = payload[0]?.payload;
                      if (data && data.category) {
                        return (
                          <div className="bg-gray-700 border border-gray-600 rounded p-2 text-sm shadow-lg">
                            <div className="font-semibold text-white">{data.category}</div>
                            <div className="text-gray-300">{data.description}</div>
                            <div className="text-green-400 font-medium">{formatMoney(data.amount)}</div>
                            <div className="text-gray-400">Day {data.day} ({data.dayOfWeek})</div>
                          </div>
                        );
                      }
                      return null;
                    }}
                  />
                  <Legend />
                  {(selectedCategoryFilter === 'all' ? expenseCategories : [selectedCategoryFilter]).map((cat, idx) => {
                    const colors = ['#4a90e2', '#6bcf7f', '#ffd93d', '#ff6b6b', '#9b59b6', '#1abc9c', '#e67e22', '#3498db', '#2ecc71', '#f39c12'];
                    const catData = filteredExpenses.filter(e => e.category === cat);
                    const colorIdx = expenseCategories.indexOf(cat);
                    return (
                      <Scatter
                        key={cat}
                        name={cat}
                        data={catData}
                        fill={colors[(colorIdx >= 0 ? colorIdx : idx) % colors.length]}
                      />
                    );
                  })}
                </ScatterChart>
              </ResponsiveContainer>
            )}
            <p className="text-sm text-gray-400 text-center mt-2">
              Y-axis uses log scale. White curve shows spending density across the month.
            </p>
          </div>
        </>
      )}

      {/* Yearly Summary View */}
      {viewMode === 'yearly' && (
        <>
          {/* Yearly Summary Cards */}
          <div className="grid grid-cols-4 gap-4">
            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
              <div className="text-gray-400 text-sm">Annual Budget</div>
              <div className="text-2xl font-bold">
                {formatMoney(Object.values(budgetsByYear[selectedYear] ?? {}).reduce((sum, v) => sum + v, 0) * 12)}
              </div>
            </div>
            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
              <div className="text-gray-400 text-sm">Total Spent in {selectedYear}</div>
              <div className="text-2xl font-bold text-red-400">
                {formatMoney(Object.values(getYearSpending(selectedYear)).reduce((sum, v) => sum + v, 0))}
              </div>
            </div>
            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
              <div className="text-gray-400 text-sm">Months Under Budget</div>
              <div className="text-2xl font-bold text-green-400">
                {monthlyHistory.filter(m => m.metBudget && m.spent > 0).length} / {monthlyHistory.filter(m => m.spent > 0).length}
              </div>
            </div>
            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
              <div className="text-gray-400 text-sm">Annual Variance</div>
              {(() => {
                const annualBudget = Object.values(budgetsByYear[selectedYear] ?? {}).reduce((sum, v) => sum + v, 0) * 12;
                const annualSpent = Object.values(getYearSpending(selectedYear)).reduce((sum, v) => sum + v, 0);
                const variance = annualBudget - annualSpent;
                return (
                  <div className={`text-2xl font-bold ${variance >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                    {variance >= 0 ? '+' : '-'}{formatMoney(Math.abs(variance))}
                  </div>
                );
              })()}
            </div>
          </div>

          {/* Monthly Trend Line Chart */}
          <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
            <h2 className="text-lg font-semibold mb-4">{selectedYear} Monthly Spending Trend</h2>
            <ResponsiveContainer width="100%" height={300}>
              <LineChart data={monthlyHistory}>
                <XAxis dataKey="month" stroke="#888" />
                <YAxis stroke="#888" tickFormatter={(v) => `$${(v/1000).toFixed(0)}k`} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                  formatter={(value: number) => [formatMoney(value)]}
                />
                <Legend />
                <Line type="monotone" dataKey="budget" name="Budget" stroke="#4a90e2" strokeDasharray="5 5" />
                <Line type="monotone" dataKey="spent" name="Spent" stroke="#ff6b6b" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>

          {/* Year Category Breakdown */}
          <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
            <h2 className="text-lg font-semibold mb-1">{selectedYear} Annual Category Summary</h2>
            <p className="text-xs text-gray-400 mb-4">Click a category to see which transactions contributed to it.</p>
            <div className="overflow-auto max-h-80 rounded-lg border border-gray-700">
              <table className="w-full">
                <thead className="bg-gray-700 sticky top-0">
                  <tr>
                    <th className="text-left p-3">Category</th>
                    <th className="text-right p-3">Annual Budget</th>
                    <th className="text-right p-3">Total Spent</th>
                    <th className="text-right p-3">Variance</th>
                    <th className="text-center p-3">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {categoryHistory.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="p-4 text-center text-gray-400">
                        No budgets set for {selectedYear}.
                      </td>
                    </tr>
                  ) : (
                    categoryHistory.map((cat) => (
                      <CategoryBreakdownRow
                        key={cat.category}
                        cat={cat}
                        expanded={expandedYearlyCategories.has(cat.category)}
                        onToggle={() => toggleExpanded(expandedYearlyCategories, setExpandedYearlyCategories, cat.category)}
                        transactions={getCategoryTransactions(selectedYear, null, cat.category)}
                        showProgress={false}
                        metLabel="Under"
                      />
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}

      {/* Multi-Year Trend View */}
      {viewMode === 'trend' && (
        <>
          <div className="grid grid-cols-3 gap-4">
            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
              <div className="text-gray-400 text-sm">Months Tracked</div>
              <div className="text-2xl font-bold">{monthsWithBudgetData.length}</div>
            </div>
            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
              <div className="text-gray-400 text-sm">Months Under Budget</div>
              <div className="text-2xl font-bold text-green-400">
                {monthsWithBudgetData.length - multiYearOverCount} / {monthsWithBudgetData.length}
              </div>
            </div>
            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
              <div className="text-gray-400 text-sm">Months Over Budget</div>
              <div className={`text-2xl font-bold ${multiYearOverCount > 0 ? 'text-red-400' : 'text-green-400'}`}>
                {multiYearOverCount}
              </div>
            </div>
          </div>

          <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
            <h2 className="text-lg font-semibold mb-1">Budget vs. Actual Over Time</h2>
            <p className="text-xs text-gray-400 mb-4">
              Every month from your earliest tracked budget through today - dashed line is budget, solid is actual spending.
            </p>
            {multiYearHistory.length === 0 ? (
              <div className="text-center text-gray-400 py-8">No data yet</div>
            ) : (
              <ResponsiveContainer width="100%" height={320}>
                <LineChart data={multiYearHistory}>
                  <XAxis
                    dataKey="label"
                    stroke="#888"
                    tick={{ fill: '#888', fontSize: 11 }}
                    interval={multiYearHistory.length > 24 ? Math.floor(multiYearHistory.length / 24) : 0}
                  />
                  <YAxis stroke="#888" tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                    formatter={(value: number) => [formatMoney(value)]}
                  />
                  <Legend />
                  <Line type="monotone" dataKey="budget" name="Budget" stroke="#4a90e2" strokeDasharray="5 5" dot={false} />
                  <Line type="monotone" dataKey="spent" name="Spent" stroke="#ff6b6b" strokeWidth={2} dot={false} />
                </LineChart>
              </ResponsiveContainer>
            )}
          </div>
        </>
      )}

      {/* Summary Footer - always "this month", regardless of the tabs above */}
      <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
        <h2 className="font-semibold mb-3">Current Month Summary</h2>
        <div className="grid grid-cols-3 gap-4 text-center">
          <div>
            <div className="text-gray-400 text-sm">Total Budget</div>
            <div className="text-xl font-bold">
              {formatMoney(Object.values(todayBudgetValues).reduce((sum, v) => sum + v, 0))}
            </div>
          </div>
          <div>
            <div className="text-gray-400 text-sm">Total Spent</div>
            <div className="text-xl font-bold text-red-400">
              {formatMoney(Object.values(todaySpending).reduce((sum, v) => sum + v, 0))}
            </div>
          </div>
          <div>
            <div className="text-gray-400 text-sm">Remaining</div>
            <div className="text-xl font-bold text-green-400">
              {formatMoney(Object.values(todayBudgetValues).reduce((sum, v) => sum + v, 0) -
                Object.values(todaySpending).reduce((sum, v) => sum + v, 0))}
            </div>
          </div>
        </div>
      </div>

      {/* Set Budgets popup */}
      <Modal
        isOpen={showSetBudgetsModal}
        onClose={() => setShowSetBudgetsModal(false)}
        title={`Set Budgets for ${modalYear}`}
        size="xl"
      >
        <div className="space-y-4">
          <div className="flex items-end gap-2">
            <Select
              label="Year"
              value={String(modalYear)}
              onChange={(e) => setModalYear(parseInt(e.target.value, 10))}
              options={yearOptions.map((y) => ({ value: String(y), label: String(y) }))}
              className="w-32"
            />
            <Button
              type="button"
              variant="secondary"
              onClick={() => setShowCopyFromYear((v) => !v)}
              disabled={eligibleCopyYears.length === 0}
            >
              <Copy size={16} className="mr-2" />
              Copy from Year
            </Button>
            {showCopyFromYear && (
              <Select
                value=""
                onChange={(e) => e.target.value && copyBudgetsFromYear(parseInt(e.target.value, 10))}
                options={[
                  { value: '', label: 'Choose a year...' },
                  ...eligibleCopyYears.map((y) => ({ value: String(y), label: String(y) })),
                ]}
                className="w-40"
              />
            )}
          </div>
          {showCopyFromYear && (
            <p className="text-xs text-gray-400 -mt-2">
              This replaces the values below with the chosen year's budgets - you can still edit them before saving.
            </p>
          )}

          <div className="grid grid-cols-2 gap-4 max-h-[50vh] overflow-auto pr-1">
            {modalCategories.map((category) => {
              const budget = modalBudgetValues[category] || 0;
              const spent = modalYear === todayYear ? (modalYearSpending[category] || 0) : 0;
              const remaining = budget - spent;
              const percentUsed = budget > 0 ? (spent / budget) * 100 : 0;
              const isOverBudget = spent > budget && budget > 0;

              return (
                <div key={category} className="bg-gray-700/50 rounded-lg p-4 border border-gray-700">
                  <div className="flex justify-between items-start mb-3">
                    <h3 className="font-semibold">{category}</h3>
                    <div className="w-32">
                      <Input
                        type="number"
                        step="0.01"
                        value={modalBudgetValues[category] || ''}
                        onChange={(e) => handleBudgetChange(category, e.target.value)}
                        placeholder="0.00"
                        className="text-right"
                      />
                    </div>
                  </div>

                  {budget > 0 && modalYear === todayYear && (
                    <>
                      <ProgressBar
                        value={percentUsed}
                        color={isOverBudget ? 'danger' : percentUsed > 80 ? 'warning' : 'primary'}
                      />
                      <div className="flex justify-between text-sm mt-2">
                        <span className={isOverBudget ? 'text-red-400' : 'text-gray-400'}>
                          {formatMoney(spent)} spent this month
                        </span>
                        <span className={remaining < 0 ? 'text-red-400' : 'text-green-400'}>
                          {formatMoney(Math.abs(remaining))} {remaining < 0 ? 'over' : 'remaining'}
                        </span>
                      </div>
                    </>
                  )}
                </div>
              );
            })}
          </div>

          <div className="flex gap-2 pt-2 border-t border-gray-700">
            <Button
              className="flex-1"
              onClick={handleSave}
              disabled={!modalHasChanges || saveMutation.isPending}
            >
              {saveMutation.isPending ? 'Saving...' : `Save Budgets for ${modalYear}`}
            </Button>
            <Button variant="secondary" onClick={() => setShowSetBudgetsModal(false)}>
              Cancel
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
