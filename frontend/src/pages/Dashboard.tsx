import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  BarChart,
  Bar,
  Legend,
} from 'recharts';
import { AlertTriangle } from 'lucide-react';
import { api } from '../api/client';
import { KPICard } from '../components/KPICard';
import { TrackedAccountCard } from '../components/TrackedAccountCard';
import { Select } from '../components/Select';
import { Input } from '../components/Input';
import { Button } from '../components/Button';
import { logger } from '../utils/logger';


const QUICK_RANGES = [
  { value: 'all', label: 'All Time' },
  { value: '30', label: 'Last 30 Days' },
  { value: '90', label: 'Last 90 Days' },
  { value: '180', label: 'Last 6 Months' },
  { value: '365', label: 'Last Year' },
  { value: 'ytd', label: 'Year to Date' },
];

type ChartType = 'networth' | 'transactions' | 'portfolio';

function formatMoney(amount: number): string {
  return `$${amount.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

export default function Dashboard() {
  const [chartType, setChartType] = useState<ChartType>('networth');
  const [quickRange, setQuickRange] = useState('all');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');

  const getDateRange = () => {
    if (startDate || endDate) {
      return { start: startDate || undefined, end: endDate || undefined };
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
    return { start: start.toISOString().split('T')[0], end: today.toISOString().split('T')[0] };
  };

  const dateRange = getDateRange();

  const { data: summary, isLoading: summaryLoading, error: summaryError } = useQuery({
    queryKey: ['dashboard-summary', dateRange],
    queryFn: async () => {
      logger.debug('Fetching dashboard summary', dateRange);
      const result = await api.dashboard.summary(dateRange.start, dateRange.end);
      logger.info('Dashboard summary loaded', result);
      return result;
    },
  });

  const { data: netWorthHistory } = useQuery({
    queryKey: ['net-worth-history', dateRange],
    queryFn: () => api.dashboard.netWorthHistory(dateRange.start, dateRange.end),
  });

  const { data: pinnedAccounts } = useQuery({
    queryKey: ['pinned-accounts'],
    queryFn: () => api.savingsAccounts.pinned(),
  });

  const { data: transactions } = useQuery({
    queryKey: ['transactions-chart', dateRange],
    queryFn: () => api.transactions.list({
      startDate: dateRange.start,
      endDate: dateRange.end,
    }),
    enabled: chartType === 'transactions',
  });

  // Portfolio data for portfolio tab
  const { data: stockHoldings } = useQuery({
    queryKey: ['stock-holdings', null],
    queryFn: () => api.stockHoldings.list(),
    enabled: chartType === 'portfolio',
  });

  const { data: cryptoHoldings } = useQuery({
    queryKey: ['crypto-holdings', null],
    queryFn: () => api.cryptoHoldings.list(),
    enabled: chartType === 'portfolio',
  });

  const { data: cachedStocks } = useQuery({
    queryKey: ['cached-stocks'],
    queryFn: () => api.stocks.cached(),
    enabled: chartType === 'portfolio',
  });

  const { data: cachedCrypto } = useQuery({
    queryKey: ['cached-crypto'],
    queryFn: () => api.crypto.cached(),
    enabled: chartType === 'portfolio',
  });

  const clearFilters = () => {
    setQuickRange('all');
    setStartDate('');
    setEndDate('');
  };

  const transactionChartData = transactions?.reduce((acc: Record<string, { date: string; income: number; expense: number }>, tx) => {
    const date = tx.date.substring(0, 7); // YYYY-MM
    if (!acc[date]) {
      acc[date] = { date, income: 0, expense: 0 };
    }
    if (tx.type === 'Income') {
      acc[date].income += tx.amount;
    } else if (tx.type === 'Expense') {
      acc[date].expense += tx.amount;
    }
    return acc;
  }, {});

  const monthlyData = transactionChartData
    ? Object.values(transactionChartData).sort((a, b) => a.date.localeCompare(b.date))
    : [];

  if (summaryLoading) {
    return (
      <div className="p-6 flex items-center justify-center h-full">
        <div className="text-gray-400">Loading...</div>
      </div>
    );
  }

  if (summaryError) {
    logger.error('Dashboard failed to load', summaryError);
    return (
      <div className="p-6 flex items-center justify-center h-full">
        <div className="bg-red-900/20 border border-red-700 rounded-lg p-6 text-center max-w-md">
          <AlertTriangle className="mx-auto mb-4 text-red-400" size={48} />
          <h2 className="text-xl font-semibold text-red-400 mb-2">Connection Error</h2>
          <p className="text-gray-400 mb-4">
            Unable to connect to the backend server. Please ensure the API is running.
          </p>
          <code className="block bg-gray-800 p-2 rounded text-sm text-gray-300 mb-4">
            cd api && uvicorn main:app --reload
          </code>
          <p className="text-sm text-gray-500">
            Error: {summaryError instanceof Error ? summaryError.message : 'Unknown error'}
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="p-6 space-y-6">
      {/* Controls */}
      <div className="flex items-center gap-4 bg-gray-800 p-4 rounded-lg border border-gray-700">
        <div className="flex gap-1">
          <button
            className={`px-4 py-2 rounded font-medium transition-colors ${
              chartType === 'networth' ? 'bg-primary text-white' : 'bg-gray-700 hover:bg-gray-600'
            }`}
            onClick={() => setChartType('networth')}
          >
            Net Worth
          </button>
          <button
            className={`px-4 py-2 rounded font-medium transition-colors ${
              chartType === 'transactions' ? 'bg-primary text-white' : 'bg-gray-700 hover:bg-gray-600'
            }`}
            onClick={() => setChartType('transactions')}
          >
            Transactions
          </button>
          <button
            className={`px-4 py-2 rounded font-medium transition-colors ${
              chartType === 'portfolio' ? 'bg-primary text-white' : 'bg-gray-700 hover:bg-gray-600'
            }`}
            onClick={() => setChartType('portfolio')}
          >
            Portfolio
          </button>
        </div>

        <div className="flex-1" />

        <Select
          value={quickRange}
          onChange={(e) => {
            setQuickRange(e.target.value);
            setStartDate('');
            setEndDate('');
          }}
          options={QUICK_RANGES}
        />
        <Input
          type="date"
          value={startDate}
          onChange={(e) => setStartDate(e.target.value)}
          placeholder="Start Date"
        />
        <Input
          type="date"
          value={endDate}
          onChange={(e) => setEndDate(e.target.value)}
          placeholder="End Date"
        />
        <Button variant="secondary" onClick={clearFilters}>
          Clear
        </Button>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-4 gap-4">
        <KPICard title="Net Worth" value={summary?.net_worth} />
        <KPICard title="Total Income" value={summary?.total_income} positive />
        <KPICard title="Total Expenses" value={summary?.total_expenses} negative />
        <KPICard title="Net Savings" value={summary?.net_savings} positive={summary?.net_savings ? summary.net_savings > 0 : false} />
      </div>

      {/* Main Chart */}
      <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
        <h2 className="text-lg font-semibold mb-4">
          {chartType === 'networth' && 'Net Worth Over Time'}
          {chartType === 'transactions' && 'Monthly Income vs Expenses'}
          {chartType === 'portfolio' && 'Investment Portfolio'}
        </h2>

        {chartType === 'networth' && (
          <ResponsiveContainer width="100%" height={350}>
            <LineChart data={netWorthHistory || []}>
              <XAxis
                dataKey="date"
                stroke="#888"
                tick={{ fill: '#888', fontSize: 12 }}
                tickFormatter={(val) => new Date(val).toLocaleDateString('en-US', { month: 'short', year: '2-digit' })}
              />
              <YAxis
                stroke="#888"
                tick={{ fill: '#888', fontSize: 12 }}
                tickFormatter={(val) => `$${(val / 1000).toFixed(0)}k`}
              />
              <Tooltip
                contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                formatter={(value: number) => [formatMoney(value), 'Net Worth']}
                labelFormatter={(label) => new Date(label).toLocaleDateString()}
              />
              <Line type="monotone" dataKey="value" stroke="#4a90e2" strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        )}

        {chartType === 'transactions' && (
          <ResponsiveContainer width="100%" height={350}>
            <BarChart data={monthlyData}>
              <XAxis dataKey="date" stroke="#888" tick={{ fill: '#888', fontSize: 12 }} />
              <YAxis stroke="#888" tick={{ fill: '#888', fontSize: 12 }} tickFormatter={(val) => `$${(val / 1000).toFixed(0)}k`} />
              <Tooltip
                contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                formatter={(value: number) => [formatMoney(value)]}
              />
              <Legend />
              <Bar dataKey="income" name="Income" fill="#6bcf7f" />
              <Bar dataKey="expense" name="Expenses" fill="#ff6b6b" />
            </BarChart>
          </ResponsiveContainer>
        )}

        {chartType === 'portfolio' && (() => {
          // Calculate portfolio summary
          const stockPrices: Record<string, number> = {};
          cachedStocks?.forEach(s => { if (s.price) stockPrices[s.symbol] = s.price; });
          const cryptoPrices: Record<string, number> = {};
          cachedCrypto?.forEach(c => { if (c.price) cryptoPrices[c.coinId] = c.price; });

          let stockValue = 0, stockCost = 0;
          stockHoldings?.forEach(h => {
            stockCost += h.shares * h.purchase_price;
            stockValue += h.shares * (stockPrices[h.symbol] || h.purchase_price);
          });

          let cryptoValue = 0, cryptoCost = 0;
          cryptoHoldings?.forEach(h => {
            cryptoCost += h.amount * h.purchase_price;
            cryptoValue += h.amount * (cryptoPrices[h.coin_id] || h.purchase_price);
          });

          const totalValue = stockValue + cryptoValue;
          const totalCost = stockCost + cryptoCost;
          const totalGain = totalValue - totalCost;
          const totalGainPercent = totalCost > 0 ? (totalGain / totalCost) * 100 : 0;

          const pieData = [
            { name: 'Stocks', value: stockValue, fill: '#4a90e2' },
            { name: 'Crypto', value: cryptoValue, fill: '#ffd93d' },
          ].filter(d => d.value > 0);

          return (
            <div className="flex gap-6">
              <div className="flex-1">
                <ResponsiveContainer width="100%" height={300}>
                  <PieChart>
                    <Pie
                      data={pieData}
                      dataKey="value"
                      nameKey="name"
                      cx="50%"
                      cy="50%"
                      outerRadius={100}
                      label={({ name, percent }) => `${name} (${(percent * 100).toFixed(0)}%)`}
                    >
                      {pieData.map((entry, index) => (
                        <Cell key={index} fill={entry.fill} />
                      ))}
                    </Pie>
                    <Tooltip
                      contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                      formatter={(value: number) => [formatMoney(value), 'Value']}
                    />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="flex-1 flex flex-col justify-center space-y-4">
                <div className="bg-gray-700/50 rounded-lg p-4">
                  <div className="text-sm text-gray-400">Total Portfolio Value</div>
                  <div className="text-2xl font-bold">{formatMoney(totalValue)}</div>
                </div>
                <div className="grid grid-cols-2 gap-4">
                  <div className="bg-gray-700/50 rounded-lg p-3">
                    <div className="text-sm text-gray-400">Stocks</div>
                    <div className="text-lg font-semibold">{formatMoney(stockValue)}</div>
                    <div className="text-xs text-gray-500">{stockHoldings?.length || 0} holdings</div>
                  </div>
                  <div className="bg-gray-700/50 rounded-lg p-3">
                    <div className="text-sm text-gray-400">Crypto</div>
                    <div className="text-lg font-semibold">{formatMoney(cryptoValue)}</div>
                    <div className="text-xs text-gray-500">{cryptoHoldings?.length || 0} holdings</div>
                  </div>
                </div>
                <div className="bg-gray-700/50 rounded-lg p-4">
                  <div className="text-sm text-gray-400">Total Gain/Loss</div>
                  <div className={`text-xl font-bold ${totalGain >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                    {totalGain >= 0 ? '+' : ''}{formatMoney(totalGain)} ({totalGainPercent >= 0 ? '+' : ''}{totalGainPercent.toFixed(2)}%)
                  </div>
                  <div className="text-xs text-gray-500">Cost basis: {formatMoney(totalCost)}</div>
                </div>
              </div>
            </div>
          );
        })()}
      </div>

      {/* Asset Summary */}
      <div className="grid grid-cols-3 gap-4">
        <KPICard title="Total Savings" value={summary?.total_savings} />
        <KPICard title="Total Investments" value={summary?.total_investments} />
        <KPICard title="Total Debt" value={summary?.total_debt} negative />
      </div>

      {/* Tracked Accounts */}
      <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
        <h2 className="text-lg font-semibold mb-4">Tracked Accounts</h2>
        {!pinnedAccounts?.length ? (
          <p className="text-gray-400">
            No accounts tracked. Mark accounts as "Show on Home" in the Savings section.
          </p>
        ) : (
          <div className="grid grid-cols-2 gap-4">
            {pinnedAccounts.map((account) => (
              <TrackedAccountCard key={account.id} account={account} />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
