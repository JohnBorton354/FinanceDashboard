import { useMemo, useState } from 'react';
import { useQueries, useQuery } from '@tanstack/react-query';
import {
  LineChart,
  Line,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  Legend,
} from 'recharts';
import { AlertTriangle } from 'lucide-react';
import { api } from '../api/client';
import { KPICard } from '../components/KPICard';
import { TrackedAccountCard } from '../components/TrackedAccountCard';
import { ProgressBar } from '../components/ProgressBar';
import { Select } from '../components/Select';
import { Input } from '../components/Input';
import { Button } from '../components/Button';
import { logger } from '../utils/logger';
import { parseLocalDate } from '../utils/date';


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

// Maps the dashboard's selected date range to the closest period bucket the
// cached stock/crypto history endpoints understand, so the portfolio history
// chart only has to fetch (from cache, not live) as much as it needs.
function periodForDateRange(range: { start?: string; end?: string }): string {
  if (!range.start) return '5y';
  const days = Math.ceil((Date.now() - new Date(range.start).getTime()) / 86400000);
  if (days <= 35) return '1mo';
  if (days <= 95) return '3mo';
  if (days <= 185) return '6mo';
  if (days <= 370) return '1y';
  if (days <= 740) return '2y';
  return '5y';
}

export default function Dashboard() {
  const [chartType, setChartType] = useState<ChartType>('networth');
  const [networthView, setNetworthView] = useState<'trend' | 'composition'>('trend');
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

  const { data: pinnedAccounts } = useQuery({
    queryKey: ['pinned-accounts'],
    queryFn: () => api.savingsAccounts.pinned(),
  });

  // Emergency fund runway - always fetched (like Tracked Accounts below),
  // independent of the chart tab/date range controls above.
  const { data: profile } = useQuery({
    queryKey: ['profile'],
    queryFn: () => api.profile.get(),
  });

  const { data: allSavingsAccounts } = useQuery({
    queryKey: ['savings-accounts'],
    queryFn: () => api.savingsAccounts.list(),
  });

  // Fixed trailing 6-month window, independent of the page's own date range
  // picker, so the runway estimate doesn't change just because the user is
  // browsing a different chart period.
  const { data: recentExpenseTransactions } = useQuery({
    queryKey: ['transactions', 'emergency-fund-expenses'],
    queryFn: () => {
      const end = new Date();
      const start = new Date(end);
      start.setMonth(start.getMonth() - 6);
      return api.transactions.list({
        startDate: start.toISOString().split('T')[0],
        endDate: end.toISOString().split('T')[0],
        type: 'Expense',
      });
    },
  });

  const { data: netWorthHistory } = useQuery({
    queryKey: ['net-worth-history', dateRange],
    queryFn: () => api.dashboard.netWorthHistory(dateRange.start, dateRange.end),
    enabled: chartType === 'networth',
  });

  const { data: transactions } = useQuery({
    // Must start with 'transactions' so it's swept up by the
    // invalidateQueries({ queryKey: ['transactions'] }) calls that run after
    // adding/editing/importing transactions elsewhere in the app - otherwise
    // this chart stays stale until a hard reload.
    queryKey: ['transactions', 'dashboard-chart', dateRange],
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

  const period = periodForDateRange(dateRange);

  const stockHistoryResults = useQueries({
    queries: (stockHoldings || []).map((h) => ({
      queryKey: ['stock-history-overview', h.symbol, period],
      queryFn: () => api.stocks.history(h.symbol, period),
      enabled: chartType === 'portfolio',
    })),
  });

  const cryptoHistoryResults = useQueries({
    queries: (cryptoHoldings || []).map((h) => ({
      queryKey: ['crypto-history-overview', h.coin_id, period],
      queryFn: () => api.crypto.history(h.coin_id, period),
      enabled: chartType === 'portfolio',
    })),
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

  // Current portfolio value/gain-loss - shared by the top stats row and the
  // allocation breakdown below the history chart.
  const portfolioSummary = useMemo(() => {
    const stockPrices: Record<string, number> = {};
    cachedStocks?.forEach((s) => { if (s.price) stockPrices[s.symbol] = s.price; });
    const cryptoPrices: Record<string, number> = {};
    cachedCrypto?.forEach((c) => { if (c.price) cryptoPrices[c.coinId] = c.price; });

    let stockValue = 0, stockCost = 0;
    stockHoldings?.forEach((h) => {
      stockCost += h.shares * h.purchase_price;
      stockValue += h.shares * (stockPrices[h.symbol] || h.purchase_price);
    });

    let cryptoValue = 0, cryptoCost = 0;
    cryptoHoldings?.forEach((h) => {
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
    ].filter((d) => d.value > 0);

    return { stockValue, stockCost, cryptoValue, cryptoCost, totalValue, totalCost, totalGain, totalGainPercent, pieData };
  }, [stockHoldings, cryptoHoldings, cachedStocks, cachedCrypto]);

  // Combines every holding's cached price history (forward-filled across
  // holdings with different trading calendars) into one total-value-by-date
  // series for the portfolio history line chart.
  const portfolioHistory = useMemo(() => {
    if (chartType !== 'portfolio' || !stockHoldings || !cryptoHoldings) return [];

    const stockSeries: Record<string, { date: string; close: number }[]> = {};
    stockHoldings.forEach((h, i) => {
      stockSeries[h.symbol] = stockHistoryResults[i]?.data?.data || [];
    });
    const cryptoSeries: Record<string, { date: string; close: number }[]> = {};
    cryptoHoldings.forEach((h, i) => {
      cryptoSeries[h.coin_id] = cryptoHistoryResults[i]?.data?.data || [];
    });

    const allDates = new Set<string>();
    Object.values(stockSeries).forEach((series) => series.forEach((p) => allDates.add(p.date)));
    Object.values(cryptoSeries).forEach((series) => series.forEach((p) => allDates.add(p.date)));
    const sortedDates = Array.from(allDates).sort();

    const stockPointer: Record<string, number> = {};
    const lastStockPrice: Record<string, number> = {};
    const cryptoPointer: Record<string, number> = {};
    const lastCryptoPrice: Record<string, number> = {};

    const points = sortedDates.map((date) => {
      let value = 0;
      stockHoldings.forEach((h) => {
        const series = stockSeries[h.symbol] || [];
        let p = stockPointer[h.symbol] ?? 0;
        while (p < series.length && series[p].date <= date) {
          lastStockPrice[h.symbol] = series[p].close;
          p += 1;
        }
        stockPointer[h.symbol] = p;
        value += h.shares * (lastStockPrice[h.symbol] ?? h.purchase_price);
      });
      cryptoHoldings.forEach((h) => {
        const series = cryptoSeries[h.coin_id] || [];
        let p = cryptoPointer[h.coin_id] ?? 0;
        while (p < series.length && series[p].date <= date) {
          lastCryptoPrice[h.coin_id] = series[p].close;
          p += 1;
        }
        cryptoPointer[h.coin_id] = p;
        value += h.amount * (lastCryptoPrice[h.coin_id] ?? h.purchase_price);
      });
      return { date, value };
    });

    if (!dateRange.start && !dateRange.end) return points;
    return points.filter((p) => (!dateRange.start || p.date >= dateRange.start) && (!dateRange.end || p.date <= dateRange.end));
    // stockHistoryResults/cryptoHistoryResults are plain arrays of query results (new reference each render) -
    // intentionally included so the merge recomputes once their data actually arrives.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [chartType, stockHoldings, cryptoHoldings, stockHistoryResults, cryptoHistoryResults, dateRange.start, dateRange.end]);

  // The stats row changes with the selected chart instead of showing the
  // same four numbers regardless of which tab is active.
  const statCards = useMemo(() => {
    if (chartType === 'networth') {
      return [
        { title: 'Net Worth', value: summary?.net_worth },
        { title: 'Total Assets', value: summary?.total_assets },
        { title: 'Total Investments', value: summary?.total_investments },
        { title: 'Total Debt', value: summary?.total_debt, negative: true },
      ];
    }
    if (chartType === 'transactions') {
      const netSavings = summary?.net_savings ?? 0;
      return [
        { title: 'Total Income', value: summary?.total_income, positive: true },
        { title: 'Total Expenses', value: summary?.total_expenses, negative: true },
        { title: 'Net Savings', value: summary?.net_savings, positive: netSavings > 0, negative: netSavings < 0 },
      ];
    }
    return [
      { title: 'Portfolio Value', value: portfolioSummary.totalValue },
      { title: 'Total Gain/Loss', value: portfolioSummary.totalGain, positive: portfolioSummary.totalGain >= 0, negative: portfolioSummary.totalGain < 0 },
      { title: 'Total Gain/Loss %', value: portfolioSummary.totalGainPercent, positive: portfolioSummary.totalGainPercent >= 0, negative: portfolioSummary.totalGainPercent < 0, format: 'percent' as const },
    ];
  }, [chartType, summary, portfolioSummary]);

  // "+X% over 12mo" - compares the latest net worth point to whichever
  // point is closest to (but not after) 12 months earlier.
  const netWorthGrowth = useMemo(() => {
    if (!netWorthHistory || netWorthHistory.length < 2) return null;
    const latest = netWorthHistory[netWorthHistory.length - 1];
    const latestDate = parseLocalDate(latest.date);
    const targetDate = new Date(latestDate);
    targetDate.setFullYear(targetDate.getFullYear() - 1);
    const targetStr = targetDate.toISOString().split('T')[0];

    let reference = netWorthHistory[0];
    for (const point of netWorthHistory) {
      if (point.date <= targetStr) reference = point;
      else break;
    }
    if (reference.date === latest.date || reference.date > targetStr) return null;

    const delta = latest.value - reference.value;
    const percent = reference.value !== 0 ? (delta / Math.abs(reference.value)) * 100 : null;
    return { delta, percent, spanDays: Math.round((latestDate.getTime() - parseLocalDate(reference.date).getTime()) / 86400000) };
  }, [netWorthHistory]);

  // Dates where net worth moved sharply day-over-day - rendered as visible
  // dots on an otherwise dot-free line so real activity (a big contribution,
  // a sale, a value update) stands out from ordinary market drift.
  const notableNetWorthDates = useMemo(() => {
    const dates = new Set<string>();
    if (!netWorthHistory || netWorthHistory.length < 2) return dates;
    for (let i = 1; i < netWorthHistory.length; i++) {
      const prev = netWorthHistory[i - 1].value;
      const curr = netWorthHistory[i].value;
      const delta = Math.abs(curr - prev);
      const threshold = Math.max(500, Math.abs(prev) * 0.03);
      if (delta >= threshold) dates.add(netWorthHistory[i].date);
    }
    return dates;
  }, [netWorthHistory]);

  // First date net worth crossed each round-number threshold (ascending only -
  // a later dip back below a threshold doesn't un-cross it).
  const netWorthMilestones = useMemo(() => {
    if (!netWorthHistory || netWorthHistory.length === 0) return [];
    const thresholds = [10000, 25000, 50000, 100000, 250000, 500000, 1000000, 2000000, 5000000];
    const result: { threshold: number; date: string }[] = [];
    let idx = 0;
    for (const threshold of thresholds) {
      while (idx < netWorthHistory.length && netWorthHistory[idx].value < threshold) idx += 1;
      if (idx >= netWorthHistory.length) break;
      result.push({ threshold, date: netWorthHistory[idx].date });
    }
    return result;
  }, [netWorthHistory]);

  const milestoneByDate = useMemo(() => {
    const map = new Map<string, number>();
    netWorthMilestones.forEach((m) => map.set(m.date, m.threshold));
    return map;
  }, [netWorthMilestones]);

  const NotableDot = (props: { cx?: number; cy?: number; payload?: { date: string } }) => {
    const { cx, cy, payload } = props;
    if (cx === undefined || cy === undefined || !payload) return <></>;
    if (milestoneByDate.has(payload.date)) {
      return <circle cx={cx} cy={cy} r={6} fill="#ffd93d" stroke="#0a0f1a" strokeWidth={1.5} />;
    }
    if (notableNetWorthDates.has(payload.date)) {
      return <circle cx={cx} cy={cy} r={4} fill="#4a90e2" stroke="#0a0f1a" strokeWidth={1.5} />;
    }
    return <></>;
  };

  // Emergency fund runway - emergency_fund_account is stored as a plain name
  // string on the profile (not a real FK), so it's resolved by matching
  // against the live savings accounts list.
  const emergencyFundAccount = useMemo(
    () => allSavingsAccounts?.find((a) => a.name === profile?.emergency_fund_account) ?? null,
    [allSavingsAccounts, profile]
  );

  const avgMonthlyExpenses6mo = useMemo(() => {
    if (!recentExpenseTransactions) return null;
    const total = recentExpenseTransactions.reduce((sum, tx) => sum + tx.amount, 0);
    return total / 6;
  }, [recentExpenseTransactions]);

  const emergencyFundMonthsCovered = emergencyFundAccount && avgMonthlyExpenses6mo
    ? emergencyFundAccount.balance / avgMonthlyExpenses6mo
    : null;

  const emergencyFundTargetMonths = profile?.emergency_fund_months
    ? parseFloat(profile.emergency_fund_months)
    : null;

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

      {/* Stats - change based on the selected chart */}
      <div className={`grid gap-4 ${statCards.length === 4 ? 'grid-cols-4' : 'grid-cols-3'}`}>
        {statCards.map((card) => (
          <KPICard key={card.title} {...card} />
        ))}
      </div>

      {/* Main Chart */}
      <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold flex items-center gap-2">
            {chartType === 'networth' && 'Net Worth Over Time'}
            {chartType === 'transactions' && 'Monthly Income vs Expenses'}
            {chartType === 'portfolio' && 'Portfolio Value Over Time'}
            {chartType === 'networth' && netWorthGrowth && netWorthGrowth.percent !== null && (
              <span className={`text-sm font-medium ${netWorthGrowth.delta >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                {netWorthGrowth.delta >= 0 ? '+' : ''}{netWorthGrowth.percent.toFixed(1)}%
                {' '}over {netWorthGrowth.spanDays >= 360 ? '12mo' : `${netWorthGrowth.spanDays}d`}
              </span>
            )}
          </h2>
          {chartType === 'networth' && (
            <div className="flex gap-1">
              <button
                className={`px-3 py-1 rounded text-sm font-medium ${networthView === 'trend' ? 'bg-primary text-white' : 'bg-gray-700 hover:bg-gray-600'}`}
                onClick={() => setNetworthView('trend')}
              >
                Trend
              </button>
              <button
                className={`px-3 py-1 rounded text-sm font-medium ${networthView === 'composition' ? 'bg-primary text-white' : 'bg-gray-700 hover:bg-gray-600'}`}
                onClick={() => setNetworthView('composition')}
              >
                Composition
              </button>
            </div>
          )}
        </div>

        {chartType === 'networth' && (
          netWorthHistory && netWorthHistory.length > 0 ? (
            <>
            {networthView === 'trend' ? (
              <ResponsiveContainer width="100%" height={300}>
                <LineChart data={netWorthHistory}>
                  <XAxis
                    dataKey="date"
                    stroke="#888"
                    tick={{ fill: '#888', fontSize: 12 }}
                    tickFormatter={(val) => parseLocalDate(val).toLocaleDateString('en-US', { month: 'short', year: '2-digit' })}
                  />
                  <YAxis stroke="#888" tick={{ fill: '#888', fontSize: 12 }} tickFormatter={(val) => `$${(val / 1000).toFixed(0)}k`} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                    formatter={(value: number) => [formatMoney(value), 'Net Worth']}
                    labelFormatter={(label) => parseLocalDate(label).toLocaleDateString()}
                  />
                  <Line type="monotone" dataKey="value" stroke="#4a90e2" strokeWidth={2} dot={<NotableDot />} />
                </LineChart>
              </ResponsiveContainer>
            ) : null}
            {networthView === 'trend' && netWorthMilestones.length > 0 && (
              <div className="flex flex-wrap gap-2 mt-3">
                {netWorthMilestones.map((m) => (
                  <span
                    key={m.threshold}
                    className="text-xs bg-yellow-900/40 text-yellow-300 border border-yellow-700/50 px-2 py-1 rounded-full"
                  >
                    🎉 ${m.threshold >= 1000000 ? `${m.threshold / 1000000}M` : `${m.threshold / 1000}k`} on{' '}
                    {parseLocalDate(m.date).toLocaleDateString('en-US', { month: 'short', year: 'numeric' })}
                  </span>
                ))}
              </div>
            )}
            {networthView === 'composition' && (
              <ResponsiveContainer width="100%" height={300}>
                <AreaChart data={netWorthHistory}>
                  <XAxis
                    dataKey="date"
                    stroke="#888"
                    tick={{ fill: '#888', fontSize: 12 }}
                    tickFormatter={(val) => parseLocalDate(val).toLocaleDateString('en-US', { month: 'short', year: '2-digit' })}
                  />
                  <YAxis stroke="#888" tick={{ fill: '#888', fontSize: 12 }} tickFormatter={(val) => `$${(val / 1000).toFixed(0)}k`} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                    formatter={(value: number, name: string) => [formatMoney(value), name]}
                    labelFormatter={(label) => parseLocalDate(label).toLocaleDateString()}
                  />
                  <Legend />
                  <Area type="monotone" dataKey="savings" name="Savings" stackId="nw" stroke="#4a90e2" fill="#4a90e2" fillOpacity={0.7} />
                  <Area type="monotone" dataKey="assets" name="Assets" stackId="nw" stroke="#9b59b6" fill="#9b59b6" fillOpacity={0.7} />
                  <Area type="monotone" dataKey="investments" name="Investments" stackId="nw" stroke="#6bcf7f" fill="#6bcf7f" fillOpacity={0.7} />
                  <Area type="monotone" dataKey="debt" name="Debt" stackId="nw" stroke="#ff6b6b" fill="#ff6b6b" fillOpacity={0.7} />
                </AreaChart>
              </ResponsiveContainer>
            )}
            </>
          ) : (
            <p className="text-gray-400 text-sm">
              No net worth history yet - it builds up as you log savings/loan activity, asset value updates, and investment buys/sells.
            </p>
          )
        )}

        {chartType === 'transactions' && (
          <ResponsiveContainer width="100%" height={350}>
            <LineChart data={monthlyData}>
              <XAxis dataKey="date" stroke="#888" tick={{ fill: '#888', fontSize: 12 }} />
              <YAxis stroke="#888" tick={{ fill: '#888', fontSize: 12 }} tickFormatter={(val) => `$${(val / 1000).toFixed(0)}k`} />
              <Tooltip
                contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                formatter={(value: number) => [formatMoney(value)]}
              />
              <Legend />
              <Line type="monotone" dataKey="income" name="Income" stroke="#6bcf7f" strokeWidth={2} />
              <Line type="monotone" dataKey="expense" name="Expenses" stroke="#ff6b6b" strokeWidth={2} />
            </LineChart>
          </ResponsiveContainer>
        )}

        {chartType === 'portfolio' && (
          <div className="space-y-6">
            {portfolioHistory.length > 0 ? (
              <ResponsiveContainer width="100%" height={300}>
                <LineChart data={portfolioHistory}>
                  <XAxis
                    dataKey="date"
                    stroke="#888"
                    tick={{ fill: '#888', fontSize: 12 }}
                    tickFormatter={(val) => parseLocalDate(val).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })}
                  />
                  <YAxis stroke="#888" tick={{ fill: '#888', fontSize: 12 }} tickFormatter={(val) => `$${(val / 1000).toFixed(0)}k`} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                    formatter={(value: number) => [formatMoney(value), 'Portfolio Value']}
                    labelFormatter={(label) => parseLocalDate(label).toLocaleDateString()}
                  />
                  <Line type="monotone" dataKey="value" stroke="#4a90e2" strokeWidth={2} dot={false} />
                </LineChart>
              </ResponsiveContainer>
            ) : (
              <p className="text-gray-400 text-sm">
                No cached price history yet for your holdings - refresh prices from the Investments page to populate this chart.
              </p>
            )}

            {portfolioSummary.pieData.length > 0 && (
              <div className="flex gap-6 items-center border-t border-gray-700 pt-6">
                <div className="flex-1">
                  <ResponsiveContainer width="100%" height={200}>
                    <PieChart>
                      <Pie
                        data={portfolioSummary.pieData}
                        dataKey="value"
                        nameKey="name"
                        cx="50%"
                        cy="50%"
                        outerRadius={80}
                        label={({ name, percent }) => `${name} (${(percent * 100).toFixed(0)}%)`}
                      >
                        {portfolioSummary.pieData.map((entry, index) => (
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
                <div className="flex-1 grid grid-cols-2 gap-4">
                  <div className="bg-gray-700/50 rounded-lg p-3">
                    <div className="text-sm text-gray-400">Stocks</div>
                    <div className="text-lg font-semibold">{formatMoney(portfolioSummary.stockValue)}</div>
                    <div className="text-xs text-gray-500">{stockHoldings?.length || 0} holdings</div>
                  </div>
                  <div className="bg-gray-700/50 rounded-lg p-3">
                    <div className="text-sm text-gray-400">Crypto</div>
                    <div className="text-lg font-semibold">{formatMoney(portfolioSummary.cryptoValue)}</div>
                    <div className="text-xs text-gray-500">{cryptoHoldings?.length || 0} holdings</div>
                  </div>
                </div>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Emergency Fund Runway */}
      <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
        <h2 className="text-lg font-semibold mb-3">Emergency Fund Runway</h2>
        {!profile?.emergency_fund_account ? (
          <p className="text-gray-400">
            No emergency fund account set. Choose one in Profile to see how many months of expenses it covers.
          </p>
        ) : !emergencyFundAccount ? (
          <p className="text-gray-400">
            Profile points to "{profile.emergency_fund_account}", but no savings account with that name exists anymore.
          </p>
        ) : (
          <>
            <div className="flex items-center justify-between mb-2">
              <span className="text-gray-400">{emergencyFundAccount.name}</span>
              <span className="text-white font-semibold">{formatMoney(emergencyFundAccount.balance)}</span>
            </div>
            {emergencyFundMonthsCovered !== null ? (
              <>
                <div className="text-2xl font-bold mb-2">
                  {emergencyFundMonthsCovered.toFixed(1)} months covered
                  {emergencyFundTargetMonths && (
                    <span className="text-sm text-gray-400 font-normal"> of {emergencyFundTargetMonths}-month goal</span>
                  )}
                </div>
                {emergencyFundTargetMonths ? (
                  <ProgressBar
                    value={(emergencyFundMonthsCovered / emergencyFundTargetMonths) * 100}
                    color={emergencyFundMonthsCovered >= emergencyFundTargetMonths ? 'success' : 'primary'}
                  />
                ) : null}
                <div className="text-xs text-gray-500 mt-2">
                  Based on average {formatMoney(avgMonthlyExpenses6mo ?? 0)}/month spending over the last 6 months
                </div>
              </>
            ) : (
              <p className="text-gray-400 text-sm">Not enough expense history to estimate runway.</p>
            )}
          </>
        )}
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
