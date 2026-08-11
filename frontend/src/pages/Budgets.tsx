import { useState, useEffect, useMemo } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Save, Check, X } from 'lucide-react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  Cell,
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
import { ProgressBar } from '../components/ProgressBar';
import type { Budget, Transaction } from '../types';

type ViewMode = 'current' | 'history' | 'yearly';

function formatMoney(amount: number): string {
  return `$${amount.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

export default function Budgets() {
  const queryClient = useQueryClient();
  const [viewMode, setViewMode] = useState<ViewMode>('current');
  const [selectedYear, setSelectedYear] = useState(new Date().getFullYear());
  const [selectedMonth, setSelectedMonth] = useState(new Date().getMonth());
  const [budgetValues, setBudgetValues] = useState<Record<string, number>>({});
  const [hasChanges, setHasChanges] = useState(false);
  const [useLogScale, setUseLogScale] = useState(true);
  const [selectedCategoryFilter, setSelectedCategoryFilter] = useState<string>('all');

  const { data: budgets, isLoading: budgetsLoading } = useQuery({
    queryKey: ['budgets'],
    queryFn: () => api.budgets.list(),
  });

  // Fetch all transactions for history analysis
  const { data: allTransactions } = useQuery({
    queryKey: ['transactions-all'],
    queryFn: () => api.transactions.list({}),
  });

  const { data: categoriesData } = useQuery({
    queryKey: ['categories', 'Expense'],
    queryFn: () => api.categories.list('Expense'),
  });

  const saveMutation = useMutation({
    mutationFn: (budgets: Budget[]) => api.budgets.save(budgets),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['budgets'] });
      setHasChanges(false);
    },
  });

  // Initialize budget values from fetched data
  useEffect(() => {
    if (budgets) {
      const values: Record<string, number> = {};
      budgets.forEach((b: Budget) => {
        values[b.category] = b.amount;
      });
      setBudgetValues(values);
    }
  }, [budgets]);

  // Get available years from transactions
  const availableYears = useMemo(() => {
    if (!allTransactions) return [new Date().getFullYear()];
    const years = new Set<number>();
    allTransactions.forEach((tx: Transaction) => {
      years.add(new Date(tx.date).getFullYear());
    });
    return Array.from(years).sort((a, b) => b - a);
  }, [allTransactions]);

  // Calculate spending for a specific month
  const getMonthSpending = (year: number, month: number) => {
    if (!allTransactions) return {};
    const spending: Record<string, number> = {};
    allTransactions.forEach((tx: Transaction) => {
      const txDate = new Date(tx.date);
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
      const txDate = new Date(tx.date);
      if (tx.type === 'Expense' && txDate.getFullYear() === year) {
        spending[tx.category] = (spending[tx.category] || 0) + tx.amount;
      }
    });
    return spending;
  };

  // Determine budget status for a month: 'green' | 'yellow' | 'red'
  const getMonthStatus = (year: number, month: number): 'green' | 'yellow' | 'red' | 'none' => {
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
    if (!allTransactions || !budgets) return [];
    const months = [];
    for (let m = 0; m < 12; m++) {
      const spending = getMonthSpending(selectedYear, m);
      const totalSpent = Object.values(spending).reduce((sum, v) => sum + v, 0);
      const totalBudget = Object.values(budgetValues).reduce((sum, v) => sum + v, 0);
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
  }, [allTransactions, selectedYear, budgetValues]);

  const DAY_NAMES = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

  // Daily expense scatter data for selected month
  const dailyExpenses = useMemo(() => {
    if (!allTransactions) return [];

    return allTransactions
      .filter((tx: Transaction) => {
        const txDate = new Date(tx.date);
        return tx.type === 'Expense' &&
          txDate.getFullYear() === selectedYear &&
          txDate.getMonth() === selectedMonth;
      })
      .map((tx: Transaction) => {
        const txDate = new Date(tx.date);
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


  // Category-level history for selected month
  const categoryHistory = useMemo(() => {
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
  }, [selectedYear, selectedMonth, budgetValues, allTransactions, viewMode]);

  const handleBudgetChange = (category: string, value: string) => {
    setBudgetValues((prev) => ({
      ...prev,
      [category]: parseFloat(value) || 0,
    }));
    setHasChanges(true);
  };

  const handleSave = () => {
    const budgetList: Budget[] = Object.entries(budgetValues)
      .filter(([_, amount]) => amount > 0)
      .map(([category, amount]) => ({ category, amount }));
    saveMutation.mutate(budgetList);
  };

  // Current period spending
  const currentSpending = viewMode === 'yearly'
    ? getYearSpending(selectedYear)
    : getMonthSpending(selectedYear, selectedMonth);

  const allCategories = new Set<string>();
  budgets?.forEach((b: Budget) => allCategories.add(b.category));
  categoriesData?.categories?.forEach((c: string) => allCategories.add(c));
  const categories = Array.from(allCategories).sort();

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

  return (
    <div className="p-6 space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-2xl font-bold">Budgets</h1>
          <p className="text-gray-400">Track spending against your budget limits</p>
        </div>
        <div className="flex gap-2">
          <Button onClick={handleSave} disabled={!hasChanges || saveMutation.isPending}>
            <Save size={20} className="mr-2" />
            {saveMutation.isPending ? 'Saving...' : 'Save Budgets'}
          </Button>
        </div>
      </div>

      {/* View Mode Tabs */}
      <div className="flex gap-2 border-b border-gray-700 pb-2">
        <button
          className={`px-4 py-2 rounded-t font-medium ${viewMode === 'current' ? 'bg-gray-700 text-white' : 'text-gray-400 hover:text-white'}`}
          onClick={() => setViewMode('current')}
        >
          Set Budgets
        </button>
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
      </div>

      {/* Period Selector */}
      {viewMode !== 'current' && (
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

      {/* Current Month View - Set Budgets */}
      {viewMode === 'current' && (
        <>
          <div className="grid grid-cols-2 gap-4">
            {budgetsLoading ? (
              <div className="col-span-2 text-center text-gray-400 py-8">Loading...</div>
            ) : (
              categories.map((category) => {
                const budget = budgetValues[category] || 0;
                const spent = currentSpending[category] || 0;
                const remaining = budget - spent;
                const percentUsed = budget > 0 ? (spent / budget) * 100 : 0;
                const isOverBudget = spent > budget && budget > 0;

                return (
                  <div key={category} className="bg-gray-800 rounded-lg p-4 border border-gray-700">
                    <div className="flex justify-between items-start mb-3">
                      <h3 className="font-semibold">{category}</h3>
                      <div className="w-32">
                        <Input
                          type="number"
                          step="0.01"
                          value={budgetValues[category] || ''}
                          onChange={(e) => handleBudgetChange(category, e.target.value)}
                          placeholder="0.00"
                          className="text-right"
                        />
                      </div>
                    </div>

                    {budget > 0 && (
                      <>
                        <ProgressBar
                          value={percentUsed}
                          color={isOverBudget ? 'danger' : percentUsed > 80 ? 'warning' : 'primary'}
                        />
                        <div className="flex justify-between text-sm mt-2">
                          <span className={isOverBudget ? 'text-red-400' : 'text-gray-400'}>
                            {formatMoney(spent)} spent
                          </span>
                          <span className={remaining < 0 ? 'text-red-400' : 'text-green-400'}>
                            {formatMoney(Math.abs(remaining))} {remaining < 0 ? 'over' : 'remaining'}
                          </span>
                        </div>
                      </>
                    )}

                    {budget === 0 && spent > 0 && (
                      <div className="text-sm text-gray-400">
                        {formatMoney(spent)} spent (no budget set)
                      </div>
                    )}
                  </div>
                );
              })
            )}
          </div>
        </>
      )}

      {/* Monthly History View */}
      {viewMode === 'history' && (
        <>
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

          {/* Selected Month Details */}
          <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
            <h2 className="text-lg font-semibold mb-4">{monthName} {selectedYear} - Category Breakdown</h2>
            <div className="overflow-auto max-h-80 rounded-lg border border-gray-700">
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
                        No budgets set. Go to "Set Budgets" to create budgets.
                      </td>
                    </tr>
                  ) : (
                    categoryHistory.map((cat) => (
                      <tr key={cat.category} className="border-t border-gray-700">
                        <td className="p-3 font-medium">{cat.category}</td>
                        <td className="p-3 text-right">{formatMoney(cat.budget)}</td>
                        <td className="p-3 text-right">{formatMoney(cat.spent)}</td>
                        <td className={`p-3 text-right ${cat.variance >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                          {cat.variance >= 0 ? '+' : ''}{formatMoney(Math.abs(cat.variance))}
                        </td>
                        <td className="p-3 text-center">
                          {cat.metBudget ? (
                            <span className="inline-flex items-center gap-1 text-green-400">
                              <Check size={16} /> Met
                            </span>
                          ) : (
                            <span className="inline-flex items-center gap-1 text-red-400">
                              <X size={16} /> Over
                            </span>
                          )}
                        </td>
                        <td className="p-3">
                          <div className="bg-gray-600 rounded-full h-2">
                            <div
                              className={`h-2 rounded-full ${cat.metBudget ? 'bg-green-500' : 'bg-red-500'}`}
                              style={{ width: `${Math.min(cat.percentUsed, 100)}%` }}
                            />
                          </div>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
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
                {formatMoney(Object.values(budgetValues).reduce((sum, v) => sum + v, 0) * 12)}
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
                const annualBudget = Object.values(budgetValues).reduce((sum, v) => sum + v, 0) * 12;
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

          {/* Monthly Overview Bar Chart */}
          <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
            <h2 className="text-lg font-semibold mb-4">{selectedYear} Monthly Overview</h2>
            <ResponsiveContainer width="100%" height={250}>
              <BarChart data={monthlyHistory}>
                <XAxis dataKey="month" stroke="#888" />
                <YAxis stroke="#888" tickFormatter={(v) => `$${(v/1000).toFixed(0)}k`} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                  formatter={(value: number, name: string) => [formatMoney(value), name === 'spent' ? 'Spent' : 'Budget']}
                />
                <Legend />
                <Bar dataKey="budget" name="Budget" fill="#4a90e2" opacity={0.5} />
                <Bar dataKey="spent" name="Spent">
                  {monthlyHistory.map((entry, index) => (
                    <Cell
                      key={index}
                      fill={entry.metBudget ? '#6bcf7f' : '#ff6b6b'}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
            <p className="text-sm text-gray-400 text-center mt-2">
              Green = Under budget, Red = Over budget
            </p>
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
            <h2 className="text-lg font-semibold mb-4">{selectedYear} Annual Category Summary</h2>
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
                        No budgets set.
                      </td>
                    </tr>
                  ) : (
                    categoryHistory.map((cat) => (
                      <tr key={cat.category} className="border-t border-gray-700">
                        <td className="p-3 font-medium">{cat.category}</td>
                        <td className="p-3 text-right">{formatMoney(cat.budget)}</td>
                        <td className="p-3 text-right">{formatMoney(cat.spent)}</td>
                        <td className={`p-3 text-right ${cat.variance >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                          {cat.variance >= 0 ? '+' : ''}{formatMoney(Math.abs(cat.variance))}
                        </td>
                        <td className="p-3 text-center">
                          {cat.metBudget ? (
                            <span className="inline-flex items-center gap-1 text-green-400">
                              <Check size={16} /> Under
                            </span>
                          ) : (
                            <span className="inline-flex items-center gap-1 text-red-400">
                              <X size={16} /> Over
                            </span>
                          )}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}

      {/* Summary Footer */}
      {viewMode === 'current' && (
        <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
          <h2 className="font-semibold mb-3">Current Month Summary</h2>
          <div className="grid grid-cols-3 gap-4 text-center">
            <div>
              <div className="text-gray-400 text-sm">Total Budget</div>
              <div className="text-xl font-bold">
                {formatMoney(Object.values(budgetValues).reduce((sum, v) => sum + v, 0))}
              </div>
            </div>
            <div>
              <div className="text-gray-400 text-sm">Total Spent</div>
              <div className="text-xl font-bold text-red-400">
                {formatMoney(Object.values(currentSpending).reduce((sum, v) => sum + v, 0))}
              </div>
            </div>
            <div>
              <div className="text-gray-400 text-sm">Remaining</div>
              <div className="text-xl font-bold text-green-400">
                {formatMoney(Object.values(budgetValues).reduce((sum, v) => sum + v, 0) -
                  Object.values(currentSpending).reduce((sum, v) => sum + v, 0))}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
