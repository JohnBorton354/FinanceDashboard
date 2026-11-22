import { useState, useMemo } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  PieChart,
  Pie,
  Cell,
  Tooltip,
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Legend,
  BarChart,
  Bar,
  ReferenceLine,
} from 'recharts';
import { api } from '../api/client';
import { Select } from '../components/Select';
import { Button } from '../components/Button';
import type { Transaction } from '../types';
import { parseLocalDate } from '../utils/date';

// Calendar months spanned between two YYYY-MM-DD dates, inclusive of both
// ends (e.g. Jan 15 to Mar 3 = 3 months: Jan, Feb, Mar).
function countMonthsInclusive(startStr: string, endStr: string): number {
  const start = parseLocalDate(startStr);
  const end = parseLocalDate(endStr);
  return (end.getFullYear() - start.getFullYear()) * 12 + (end.getMonth() - start.getMonth()) + 1;
}

// Fixed color for "Total" line - distinct from category colors
const TOTAL_COLOR = '#ffffff';

// Generate a unique color for each category based on its name (deterministic)
function generateCategoryColor(category: string, index: number): string {
  // Base colors - chosen to be visually distinct
  const baseColors = [
    '#4a90e2', // blue
    '#6bcf7f', // green
    '#ffd93d', // yellow
    '#9b59b6', // purple
    '#1abc9c', // teal
    '#e67e22', // orange
    '#3498db', // light blue
    '#2ecc71', // emerald
    '#f39c12', // gold
    '#8e44ad', // dark purple
    '#16a085', // dark teal
    '#d35400', // dark orange
    '#27ae60', // forest green
    '#2980b9', // ocean blue
    '#c0392b', // dark red
    '#7f8c8d', // gray
  ];

  // Use index to pick base color, ensuring no repeats within visible range
  if (index < baseColors.length) {
    return baseColors[index];
  }

  // For additional categories, generate color from hash of category name
  let hash = 0;
  for (let i = 0; i < category.length; i++) {
    hash = category.charCodeAt(i) + ((hash << 5) - hash);
  }

  // Generate HSL color with good saturation and lightness
  const hue = Math.abs(hash % 360);
  const saturation = 60 + (Math.abs(hash >> 8) % 20); // 60-80%
  const lightness = 45 + (Math.abs(hash >> 16) % 15); // 45-60%

  return `hsl(${hue}, ${saturation}%, ${lightness}%)`;
}

// Build a color map for categories to ensure consistency
function buildCategoryColorMap(categories: string[]): Record<string, string> {
  const colorMap: Record<string, string> = {};
  categories.forEach((cat, index) => {
    colorMap[cat] = generateCategoryColor(cat, index);
  });
  return colorMap;
}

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

// Amount + a year-over-year % badge, looked up directly by year key (not
// array-index adjacency) so a gap year with no data correctly shows no
// comparison instead of a misleading multi-year jump - same approach as the
// Tax History tab's yoyChange. Spending is colored opposite of the Tax tab's
// take-home convention: an increase in spending is red (worse), a decrease
// is green (better).
function yoyCellContent(current: number | undefined, previous: number | undefined) {
  const change =
    current !== undefined && previous !== undefined && previous !== 0
      ? ((current - previous) / previous) * 100
      : null;
  return (
    <>
      {current !== undefined ? formatMoney(current) : <span className="text-gray-500">-</span>}
      {change !== null && (
        <span className={`text-xs ml-1 ${change > 0 ? 'text-red-400' : change < 0 ? 'text-green-400' : 'text-gray-400'}`}>
          ({change >= 0 ? '+' : ''}{change.toFixed(1)}%)
        </span>
      )}
    </>
  );
}

export default function Spending() {
  const [viewMode, setViewMode] = useState<'overview' | 'yearOverYear'>('overview');
  const [quickRange, setQuickRange] = useState('all');
  const [sourceId, setSourceId] = useState('');
  const [selectedCategory, setSelectedCategory] = useState<string | null>(null);
  const [yoyCategory, setYoyCategory] = useState<string | null>(null);

  // For the Source filter - lets the Monthly Spending Trend (and the rest
  // of the Overview tab) scope to a single credit card/account instead of
  // everything combined.
  const { data: importSources = [] } = useQuery({
    queryKey: ['import-sources'],
    queryFn: api.importSources.list,
  });

  const getDateRange = () => {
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

  const { data: transactions } = useQuery({
    // Must start with 'transactions' so it's invalidated after
    // adding/editing/importing transactions elsewhere in the app.
    queryKey: ['transactions', 'spending', dateRange, sourceId],
    queryFn: () => api.transactions.list({
      startDate: dateRange.startDate,
      endDate: dateRange.endDate,
      type: 'Expense',
      importSourceId: sourceId ? parseInt(sourceId, 10) : undefined,
    }),
  });

  // Year over Year tab needs full history regardless of the Overview tab's
  // quick-range filter.
  const { data: allExpenses } = useQuery({
    queryKey: ['transactions', 'spending', 'all-years'],
    queryFn: () => api.transactions.list({ type: 'Expense' }),
  });

  // year -> total, and year -> category -> total, across all history
  const { years, yearlyTotals, yearlyCategoryTotals } = useMemo(() => {
    const yearlyTotals: Record<number, number> = {};
    const yearlyCategoryTotals: Record<number, Record<string, number>> = {};
    (allExpenses ?? []).forEach((tx: Transaction) => {
      const year = parseInt(tx.date.substring(0, 4), 10);
      const category = tx.category || 'Uncategorized';
      yearlyTotals[year] = (yearlyTotals[year] || 0) + tx.net_amount;
      if (!yearlyCategoryTotals[year]) yearlyCategoryTotals[year] = {};
      yearlyCategoryTotals[year][category] = (yearlyCategoryTotals[year][category] || 0) + tx.net_amount;
    });
    const years = Object.keys(yearlyTotals).map(Number).sort((a, b) => a - b);
    return { years, yearlyTotals, yearlyCategoryTotals };
  }, [allExpenses]);

  // Categories for the matrix table, sorted by their most recent year's
  // spend (descending) so the biggest current categories sort to the top.
  const yoyCategories = useMemo(() => {
    if (years.length === 0) return [];
    const latestTotals = yearlyCategoryTotals[years[years.length - 1]] ?? {};
    const allCategories = new Set<string>();
    years.forEach((y) => Object.keys(yearlyCategoryTotals[y] ?? {}).forEach((c) => allCategories.add(c)));
    return Array.from(allCategories).sort((a, b) => (latestTotals[b] ?? 0) - (latestTotals[a] ?? 0));
  }, [years, yearlyCategoryTotals]);

  // year -> subcategory -> total, scoped to the drilled-into category
  const { yearlySubcategoryTotals, yoySubcategories } = useMemo(() => {
    const yearlySubcategoryTotals: Record<number, Record<string, number>> = {};
    if (!yoyCategory) return { yearlySubcategoryTotals, yoySubcategories: [] as string[] };
    (allExpenses ?? []).forEach((tx: Transaction) => {
      if ((tx.category || 'Uncategorized') !== yoyCategory) return;
      const year = parseInt(tx.date.substring(0, 4), 10);
      const subcat = tx.subcategory || 'Other';
      if (!yearlySubcategoryTotals[year]) yearlySubcategoryTotals[year] = {};
      yearlySubcategoryTotals[year][subcat] = (yearlySubcategoryTotals[year][subcat] || 0) + tx.net_amount;
    });
    const latestTotals = years.length > 0 ? yearlySubcategoryTotals[years[years.length - 1]] ?? {} : {};
    const allSubcategories = new Set<string>();
    years.forEach((y) => Object.keys(yearlySubcategoryTotals[y] ?? {}).forEach((s) => allSubcategories.add(s)));
    const yoySubcategories = Array.from(allSubcategories).sort((a, b) => (latestTotals[b] ?? 0) - (latestTotals[a] ?? 0));
    return { yearlySubcategoryTotals, yoySubcategories };
  }, [allExpenses, yoyCategory, years]);

  // Calculate spending by category
  const spendingByCategory = useMemo(() => {
    if (!transactions) return [];
    const categoryTotals: Record<string, number> = {};
    transactions.forEach((tx: Transaction) => {
      if (tx.type === 'Expense') {
        const category = tx.category || 'Uncategorized';
        categoryTotals[category] = (categoryTotals[category] || 0) + tx.net_amount;
      }
    });
    return Object.entries(categoryTotals)
      .map(([category, amount]) => ({ category, amount }))
      .sort((a, b) => b.amount - a.amount);
  }, [transactions]);

  // Calculate spending by subcategory for selected category
  const spendingBySubcategory = useMemo(() => {
    if (!transactions || !selectedCategory) return [];
    const subcategoryTotals: Record<string, number> = {};
    transactions.forEach((tx: Transaction) => {
      if (tx.type === 'Expense' && (tx.category || 'Uncategorized') === selectedCategory) {
        const subcat = tx.subcategory || 'Other';
        subcategoryTotals[subcat] = (subcategoryTotals[subcat] || 0) + tx.net_amount;
      }
    });
    return Object.entries(subcategoryTotals)
      .map(([subcategory, amount]) => ({ subcategory, amount }))
      .sort((a, b) => b.amount - a.amount);
  }, [transactions, selectedCategory]);

  // Calculate monthly spending trend
  const monthlyTrend = useMemo(() => {
    if (!transactions) return [] as Array<{ month: string; total: number; [category: string]: string | number }>;
    const monthlyTotals: Record<string, { total: number; [category: string]: number }> = {};

    transactions.forEach((tx: Transaction) => {
      if (tx.type === 'Expense') {
        const month = tx.date.substring(0, 7); // YYYY-MM
        const category = tx.category || 'Uncategorized';
        if (!monthlyTotals[month]) {
          monthlyTotals[month] = { total: 0 };
        }
        monthlyTotals[month].total += tx.net_amount;
        monthlyTotals[month][category] = (monthlyTotals[month][category] || 0) + tx.net_amount;
      }
    });

    return Object.entries(monthlyTotals)
      .map(([month, data]) => ({ month, ...data } as { month: string; total: number; [category: string]: string | number }))
      .sort((a, b) => a.month.localeCompare(b.month));
  }, [transactions]);

  // Calculate monthly subcategory trend for selected category
  const monthlySubcategoryTrend = useMemo(() => {
    if (!transactions || !selectedCategory) return [];
    const monthlyTotals: Record<string, { total: number; [subcategory: string]: number }> = {};

    transactions.forEach((tx: Transaction) => {
      if (tx.type === 'Expense' && (tx.category || 'Uncategorized') === selectedCategory) {
        const month = tx.date.substring(0, 7);
        const subcat = tx.subcategory || 'Other';
        if (!monthlyTotals[month]) {
          monthlyTotals[month] = { total: 0 };
        }
        monthlyTotals[month].total += tx.net_amount;
        monthlyTotals[month][subcat] = (monthlyTotals[month][subcat] || 0) + tx.net_amount;
      }
    });

    return Object.entries(monthlyTotals)
      .map(([month, data]) => ({ month, ...data }))
      .sort((a, b) => a.month.localeCompare(b.month));
  }, [transactions, selectedCategory]);

  // Get top categories for trend chart
  const topCategories = spendingByCategory.slice(0, 5).map(c => c.category);

  // Get top subcategories for selected category trend chart
  const topSubcategories = spendingBySubcategory.slice(0, 5).map(s => s.subcategory);

  // Build consistent color map for all categories
  const categoryColors = useMemo(() => {
    return buildCategoryColorMap(spendingByCategory.map(c => c.category));
  }, [spendingByCategory]);

  // Build color map for subcategories
  const subcategoryColors = useMemo(() => {
    return buildCategoryColorMap(spendingBySubcategory.map(s => s.subcategory));
  }, [spendingBySubcategory]);

  const totalSpending = spendingByCategory.reduce((sum, c) => sum + c.amount, 0);

  // Total months actually spanned by the selected period - NOT the count of
  // months that happen to have a transaction in them, which understates the
  // span (and so overstates the average) whenever a month had zero spending
  // logged. For a quick range, use its real start/end; for "All Time", fall
  // back to the span between the earliest and latest month that has data,
  // since there's no explicit range to measure against.
  const totalMonthsInRange = useMemo(() => {
    if (dateRange.startDate && dateRange.endDate) {
      return Math.max(1, countMonthsInclusive(dateRange.startDate, dateRange.endDate));
    }
    if (monthlyTrend.length === 0) return 0;
    return Math.max(1, countMonthsInclusive(`${monthlyTrend[0].month}-01`, `${monthlyTrend[monthlyTrend.length - 1].month}-01`));
  }, [dateRange, monthlyTrend]);

  const avgMonthlySpending = totalMonthsInRange > 0
    ? monthlyTrend.reduce((sum, m) => sum + m.total, 0) / totalMonthsInRange
    : 0;

  // Average for selected category subcategories - same denominator as
  // above (the period's real month span), not just months this specific
  // category had activity in.
  const avgMonthlySubcategorySpending = totalMonthsInRange > 0
    ? monthlySubcategoryTrend.reduce((sum, m) => sum + (m.total as number), 0) / totalMonthsInRange
    : 0;

  // Current average based on selection
  const currentAverage = selectedCategory ? avgMonthlySubcategorySpending : avgMonthlySpending;

  return (
    <div className="p-6 space-y-6">
      <div className="flex justify-between items-center">
        <h1 className="text-2xl font-bold">Spending Analysis</h1>
        <div className="flex gap-4 items-center">
          {viewMode === 'overview' && (
            <>
              <Select
                value={sourceId}
                onChange={(e) => setSourceId(e.target.value)}
                options={[
                  { value: '', label: 'All Sources' },
                  ...importSources.map((s) => ({ value: String(s.id), label: s.name })),
                ]}
                className="w-40"
              />
              <Select
                value={quickRange}
                onChange={(e) => setQuickRange(e.target.value)}
                options={QUICK_RANGES}
              />
              {selectedCategory && (
                <Button variant="secondary" onClick={() => setSelectedCategory(null)}>
                  Clear Selection
                </Button>
              )}
            </>
          )}
        </div>
      </div>

      <div className="flex gap-2 border-b border-gray-700 pb-2">
        <button
          className={`px-4 py-2 rounded-t font-medium ${viewMode === 'overview' ? 'bg-gray-700 text-white' : 'text-gray-400 hover:text-white'}`}
          onClick={() => setViewMode('overview')}
        >
          Overview
        </button>
        <button
          className={`px-4 py-2 rounded-t font-medium ${viewMode === 'yearOverYear' ? 'bg-gray-700 text-white' : 'text-gray-400 hover:text-white'}`}
          onClick={() => setViewMode('yearOverYear')}
        >
          Year over Year
        </button>
      </div>

      {viewMode === 'overview' && (
      <>
      {/* Summary Cards */}
      <div className="grid grid-cols-3 gap-4">
        <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
          <div className="text-gray-400 text-sm">Total Spending</div>
          <div className="text-2xl font-bold text-red-400">{formatMoney(totalSpending)}</div>
        </div>
        <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
          <div className="text-gray-400 text-sm">Average Monthly</div>
          <div className="text-2xl font-bold">{formatMoney(avgMonthlySpending)}</div>
        </div>
        <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
          <div className="text-gray-400 text-sm">Categories</div>
          <div className="text-2xl font-bold">{spendingByCategory.length}</div>
        </div>
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-2 gap-6">
        {/* Category Pie Chart */}
        <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
          <h2 className="text-lg font-semibold mb-4">
            Spending by Category
            {selectedCategory && <span className="text-primary ml-2">({selectedCategory})</span>}
          </h2>
          <ResponsiveContainer width="100%" height={300}>
            <PieChart>
              <Pie
                data={spendingByCategory}
                dataKey="amount"
                nameKey="category"
                cx="50%"
                cy="50%"
                outerRadius={100}
                innerRadius={60}
                label={({ category, percent }) => `${category} (${(percent * 100).toFixed(0)}%)`}
                labelLine={{ stroke: '#888' }}
                onClick={(data) => setSelectedCategory(data.category)}
                style={{ cursor: 'pointer' }}
              >
                {spendingByCategory.map((item, index) => (
                  <Cell
                    key={index}
                    fill={categoryColors[item.category]}
                    stroke={item.category === selectedCategory ? '#fff' : 'transparent'}
                    strokeWidth={2}
                  />
                ))}
              </Pie>
              <Tooltip
                contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                itemStyle={{ color: '#fff' }}
                labelStyle={{ color: '#d1d5db' }}
                formatter={(value: number) => [formatMoney(value), 'Amount']}
              />
            </PieChart>
          </ResponsiveContainer>
          <p className="text-sm text-gray-400 text-center mt-2">Click a category to see breakdown</p>
        </div>

        {/* Subcategory Chart or Top Expenses */}
        <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
          <h2 className="text-lg font-semibold mb-4">
            {selectedCategory ? `${selectedCategory} Breakdown` : 'Top Expenses by Category'}
          </h2>
          <ResponsiveContainer width="100%" height={300}>
            {selectedCategory ? (
              <PieChart>
                <Pie
                  data={spendingBySubcategory}
                  dataKey="amount"
                  nameKey="subcategory"
                  cx="50%"
                  cy="50%"
                  outerRadius={100}
                  innerRadius={60}
                  label={({ subcategory, percent }) => `${subcategory} (${(percent * 100).toFixed(0)}%)`}
                  labelLine={{ stroke: '#888' }}
                >
                  {spendingBySubcategory.map((item, index) => (
                    <Cell key={index} fill={generateCategoryColor(item.subcategory, index)} />
                  ))}
                </Pie>
                <Tooltip
                  contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                itemStyle={{ color: '#fff' }}
                labelStyle={{ color: '#d1d5db' }}
                  formatter={(value: number) => [formatMoney(value), 'Amount']}
                />
              </PieChart>
            ) : (
              <BarChart data={spendingByCategory.slice(0, 8)} layout="vertical">
                <XAxis type="number" hide />
                <YAxis
                  type="category"
                  dataKey="category"
                  stroke="#888"
                  tick={{ fill: '#888', fontSize: 12 }}
                  width={120}
                />
                <Tooltip
                  contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                itemStyle={{ color: '#fff' }}
                labelStyle={{ color: '#d1d5db' }}
                  formatter={(value: number) => [formatMoney(value), 'Amount']}
                />
                <Bar dataKey="amount" radius={[0, 4, 4, 0]}>
                  {spendingByCategory.slice(0, 8).map((item, index) => (
                    <Cell key={index} fill={categoryColors[item.category]} />
                  ))}
                </Bar>
              </BarChart>
            )}
          </ResponsiveContainer>
        </div>
      </div>

      {/* Monthly Trend Chart */}
      <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
        <h2 className="text-lg font-semibold mb-4">
          Monthly Spending Trend
          {sourceId && (
            <span className="text-primary ml-2">
              - {importSources.find((s) => String(s.id) === sourceId)?.name ?? 'Source'}
            </span>
          )}
          {selectedCategory && <span className="text-primary ml-2">- {selectedCategory}</span>}
        </h2>
        <ResponsiveContainer width="100%" height={300}>
          <LineChart data={selectedCategory ? monthlySubcategoryTrend : monthlyTrend} margin={{ right: 120 }}>
            <XAxis
              dataKey="month"
              stroke="#888"
              tick={{ fill: '#888', fontSize: 12 }}
            />
            <YAxis
              stroke="#888"
              tick={{ fill: '#888', fontSize: 12 }}
              tickCount={8}
              tickFormatter={(val) => {
                if (val >= 10000) return `$${(val / 1000).toFixed(0)}k`;
                if (val >= 1000) return `$${(val / 1000).toFixed(1)}k`;
                return `$${val.toFixed(0)}`;
              }}
            />
            <Tooltip
              contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
              itemStyle={{ color: '#fff' }}
              labelStyle={{ color: '#d1d5db', fontWeight: 'bold', marginBottom: '4px' }}
              formatter={(value: number, name: string) => [formatMoney(value), name]}
            />
            <Legend />
            <ReferenceLine
              y={currentAverage}
              stroke="#ffd700"
              strokeWidth={2}
              strokeDasharray="8 4"
              label={{
                value: `Avg: ${formatMoney(currentAverage)}`,
                fill: '#ffd700',
                fontSize: 12,
                position: 'insideBottomRight',
              }}
            />
            <Line
              type="monotone"
              dataKey="total"
              name={selectedCategory ? `Total ${selectedCategory}` : 'Total'}
              stroke={TOTAL_COLOR}
              strokeWidth={3}
              dot={false}
            />
            {selectedCategory ? (
              topSubcategories.map((subcat) => (
                <Line
                  key={subcat}
                  type="monotone"
                  dataKey={subcat}
                  name={subcat}
                  stroke={subcategoryColors[subcat]}
                  strokeWidth={2}
                  dot={false}
                  strokeDasharray="5 5"
                />
              ))
            ) : (
              topCategories.map((cat) => (
                <Line
                  key={cat}
                  type="monotone"
                  dataKey={cat}
                  name={cat}
                  stroke={categoryColors[cat]}
                  strokeWidth={2}
                  dot={false}
                  strokeDasharray="5 5"
                />
              ))
            )}
          </LineChart>
        </ResponsiveContainer>
      </div>

      {/* Category Details Table */}
      <div className="bg-gray-800 rounded-lg border border-gray-700 overflow-hidden">
        <div className="p-4 border-b border-gray-700">
          <h2 className="text-lg font-semibold">Category Breakdown</h2>
        </div>
        <table className="w-full">
          <thead className="bg-gray-700">
            <tr>
              <th className="text-left p-3">Category</th>
              <th className="text-right p-3">Amount</th>
              <th className="text-right p-3">% of Total</th>
              <th className="text-left p-3">Bar</th>
            </tr>
          </thead>
          <tbody>
            {spendingByCategory.map((cat) => (
              <tr
                key={cat.category}
                className={`border-t border-gray-700 hover:bg-gray-700/50 cursor-pointer ${
                  selectedCategory === cat.category ? 'bg-gray-700' : ''
                }`}
                onClick={() => setSelectedCategory(cat.category === selectedCategory ? null : cat.category)}
              >
                <td className="p-3 flex items-center gap-2">
                  <span
                    className="w-3 h-3 rounded-full"
                    style={{ backgroundColor: categoryColors[cat.category] }}
                  />
                  {cat.category}
                </td>
                <td className="p-3 text-right font-medium">{formatMoney(cat.amount)}</td>
                <td className="p-3 text-right text-gray-400">
                  {((cat.amount / totalSpending) * 100).toFixed(1)}%
                </td>
                <td className="p-3 w-48">
                  <div className="bg-gray-600 rounded-full h-2">
                    <div
                      className="h-2 rounded-full"
                      style={{
                        width: `${(cat.amount / spendingByCategory[0]?.amount) * 100}%`,
                        backgroundColor: categoryColors[cat.category],
                      }}
                    />
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      </>
      )}

      {viewMode === 'yearOverYear' && (
      <>
      {/* Total Spending Over Time */}
      {years.length > 0 && (
        <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
          <h2 className="text-lg font-semibold mb-4">Total Spending Over Time</h2>
          <ResponsiveContainer width="100%" height={250}>
            <LineChart data={years.map((y) => ({ year: y, total: yearlyTotals[y] }))}>
              <XAxis dataKey="year" stroke="#888" />
              <YAxis
                stroke="#888"
                tickFormatter={(v) => (v >= 1000 ? `$${(v / 1000).toFixed(0)}k` : `$${v}`)}
              />
              <Tooltip
                contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                formatter={(value: number) => [formatMoney(value), 'Total Spending']}
              />
              <Line type="monotone" dataKey="total" stroke="#ff6b6b" strokeWidth={2} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Total Spending by Year */}
      <div className="bg-gray-800 rounded-lg border border-gray-700 overflow-hidden">
        <div className="p-4 border-b border-gray-700">
          <h2 className="text-lg font-semibold">Total Spending by Year</h2>
        </div>
        <table className="w-full">
          <thead className="bg-gray-700">
            <tr>
              <th className="text-left p-3">Year</th>
              <th className="text-right p-3">Total Spending</th>
            </tr>
          </thead>
          <tbody>
            {years.length === 0 ? (
              <tr>
                <td colSpan={2} className="p-4 text-center text-gray-400">No expense data yet.</td>
              </tr>
            ) : (
              years.slice().reverse().map((year) => (
                <tr key={year} className="border-t border-gray-700 hover:bg-gray-700/50">
                  <td className="p-3 font-semibold">{year}</td>
                  <td className="p-3 text-right font-medium text-red-400">
                    {yoyCellContent(yearlyTotals[year], yearlyTotals[year - 1])}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Category x Year matrix */}
      <div className="bg-gray-800 rounded-lg border border-gray-700 overflow-hidden">
        <div className="p-4 border-b border-gray-700">
          <h2 className="text-lg font-semibold">Spending by Category, Year over Year</h2>
          <p className="text-sm text-gray-400">Click a category to see its subcategory breakdown</p>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead className="bg-gray-700">
              <tr>
                <th className="text-left p-3">Category</th>
                {years.map((y) => (
                  <th key={y} className="text-right p-3">{y}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {yoyCategories.length === 0 ? (
                <tr>
                  <td colSpan={years.length + 1} className="p-4 text-center text-gray-400">No expense data yet.</td>
                </tr>
              ) : (
                yoyCategories.map((cat) => (
                  <tr
                    key={cat}
                    className={`border-t border-gray-700 hover:bg-gray-700/50 cursor-pointer ${
                      yoyCategory === cat ? 'bg-gray-700' : ''
                    }`}
                    onClick={() => setYoyCategory(cat === yoyCategory ? null : cat)}
                  >
                    <td className="p-3 font-medium">{cat}</td>
                    {years.map((y) => (
                      <td key={y} className="p-3 text-right">
                        {yoyCellContent(yearlyCategoryTotals[y]?.[cat], yearlyCategoryTotals[y - 1]?.[cat])}
                      </td>
                    ))}
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Subcategory drill-down for the selected category */}
      {yoyCategory && (
        <div className="bg-gray-800 rounded-lg border border-gray-700 overflow-hidden">
          <div className="p-4 border-b border-gray-700 flex justify-between items-center">
            <div>
              <h2 className="text-lg font-semibold">{yoyCategory} — Subcategories, Year over Year</h2>
            </div>
            <Button variant="secondary" size="sm" onClick={() => setYoyCategory(null)}>
              Close
            </Button>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="bg-gray-700">
                <tr>
                  <th className="text-left p-3">Subcategory</th>
                  {years.map((y) => (
                    <th key={y} className="text-right p-3">{y}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {yoySubcategories.length === 0 ? (
                  <tr>
                    <td colSpan={years.length + 1} className="p-4 text-center text-gray-400">
                      No subcategory data for this category.
                    </td>
                  </tr>
                ) : (
                  yoySubcategories.map((sub) => (
                    <tr key={sub} className="border-t border-gray-700 hover:bg-gray-700/50">
                      <td className="p-3 font-medium">{sub}</td>
                      {years.map((y) => (
                        <td key={y} className="p-3 text-right">
                          {yoyCellContent(yearlySubcategoryTotals[y]?.[sub], yearlySubcategoryTotals[y - 1]?.[sub])}
                        </td>
                      ))}
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
      </>
      )}
    </div>
  );
}
