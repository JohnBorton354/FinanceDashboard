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

export default function Spending() {
  const [quickRange, setQuickRange] = useState('all');
  const [selectedCategory, setSelectedCategory] = useState<string | null>(null);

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
    queryKey: ['transactions', 'spending', dateRange],
    queryFn: () => api.transactions.list({
      startDate: dateRange.startDate,
      endDate: dateRange.endDate,
      type: 'Expense',
    }),
  });

  const { data: incomeTransactions } = useQuery({
    queryKey: ['transactions', 'spending-income', dateRange],
    queryFn: () => api.transactions.list({
      startDate: dateRange.startDate,
      endDate: dateRange.endDate,
      type: 'Income',
    }),
  });

  // Calculate spending by category
  const spendingByCategory = useMemo(() => {
    if (!transactions) return [];
    const categoryTotals: Record<string, number> = {};
    transactions.forEach((tx: Transaction) => {
      if (tx.type === 'Expense') {
        const category = tx.category || 'Uncategorized';
        categoryTotals[category] = (categoryTotals[category] || 0) + tx.amount;
      }
    });
    return Object.entries(categoryTotals)
      .map(([category, amount]) => ({ category, amount }))
      .sort((a, b) => b.amount - a.amount);
  }, [transactions]);

  const totalIncome = useMemo(
    () => (incomeTransactions ?? []).reduce((sum, tx) => sum + tx.amount, 0),
    [incomeTransactions]
  );

  // Income -> top expense categories -> net savings, as a waterfall: each
  // bar's "base" is invisible (just positions it at the right height) and
  // its "value" is the visible chunk, stacked together.
  const waterfallData = useMemo(() => {
    if (!transactions) return [];
    const TOP_N = 5;
    const topCats = spendingByCategory.slice(0, TOP_N);
    const otherTotal = spendingByCategory.slice(TOP_N).reduce((sum, c) => sum + c.amount, 0);

    const steps: { label: string; delta: number; color: string }[] = [
      { label: 'Income', delta: totalIncome, color: '#6bcf7f' },
      ...topCats.map((c) => ({ label: c.category, delta: -c.amount, color: '#ff6b6b' })),
    ];
    if (otherTotal > 0) steps.push({ label: 'Other', delta: -otherTotal, color: '#e67e22' });

    let cumulative = 0;
    const bars = steps.map((step) => {
      const start = cumulative;
      cumulative += step.delta;
      return {
        label: step.label,
        base: Math.min(start, cumulative),
        value: Math.abs(step.delta),
        color: step.color,
      };
    });

    bars.push({
      label: 'Net Savings',
      base: Math.min(0, cumulative),
      value: Math.abs(cumulative),
      color: cumulative >= 0 ? '#4a90e2' : '#ff6b6b',
    });
    return bars;
  }, [transactions, spendingByCategory, totalIncome]);

  // Calculate spending by subcategory for selected category
  const spendingBySubcategory = useMemo(() => {
    if (!transactions || !selectedCategory) return [];
    const subcategoryTotals: Record<string, number> = {};
    transactions.forEach((tx: Transaction) => {
      if (tx.type === 'Expense' && (tx.category || 'Uncategorized') === selectedCategory) {
        const subcat = tx.subcategory || 'Other';
        subcategoryTotals[subcat] = (subcategoryTotals[subcat] || 0) + tx.amount;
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
        monthlyTotals[month].total += tx.amount;
        monthlyTotals[month][category] = (monthlyTotals[month][category] || 0) + tx.amount;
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
        monthlyTotals[month].total += tx.amount;
        monthlyTotals[month][subcat] = (monthlyTotals[month][subcat] || 0) + tx.amount;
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
  const avgMonthlySpending = monthlyTrend.length > 0
    ? monthlyTrend.reduce((sum, m) => sum + m.total, 0) / monthlyTrend.length
    : 0;

  // Average for selected category subcategories
  const avgMonthlySubcategorySpending = monthlySubcategoryTrend.length > 0
    ? monthlySubcategoryTrend.reduce((sum, m) => sum + (m.total as number), 0) / monthlySubcategoryTrend.length
    : 0;

  // Current average based on selection
  const currentAverage = selectedCategory ? avgMonthlySubcategorySpending : avgMonthlySpending;

  return (
    <div className="p-6 space-y-6">
      <div className="flex justify-between items-center">
        <h1 className="text-2xl font-bold">Spending Analysis</h1>
        <div className="flex gap-4 items-center">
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
        </div>
      </div>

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

      {/* Cash Flow Waterfall */}
      <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
        <h2 className="text-lg font-semibold mb-1">Cash Flow</h2>
        <p className="text-xs text-gray-400 mb-4">
          Income flowing through your top expense categories down to what's left over, for the selected period.
        </p>
        {waterfallData.length === 0 || totalIncome === 0 ? (
          <div className="text-center text-gray-400 py-8">No income data for this period</div>
        ) : (
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={waterfallData}>
              <XAxis dataKey="label" stroke="#888" tick={{ fill: '#888', fontSize: 11 }} interval={0} angle={-20} textAnchor="end" height={60} />
              <YAxis stroke="#888" tick={{ fill: '#888', fontSize: 12 }} tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} />
              <Tooltip
                content={({ active, payload }) => {
                  if (!active || !payload || !payload.length) return null;
                  const entry = payload.find((p) => p.dataKey === 'value');
                  if (!entry) return null;
                  const data = entry.payload as { label: string; value: number };
                  return (
                    <div className="bg-gray-700 border border-gray-600 rounded p-2 text-sm shadow-lg">
                      <div className="font-semibold text-white">{data.label}</div>
                      <div className="text-gray-200">{formatMoney(data.value)}</div>
                    </div>
                  );
                }}
              />
              <Bar dataKey="base" stackId="wf" fill="transparent" isAnimationActive={false} />
              <Bar dataKey="value" stackId="wf" radius={[4, 4, 0, 0]}>
                {waterfallData.map((entry, index) => (
                  <Cell key={index} fill={entry.color} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        )}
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
    </div>
  );
}
