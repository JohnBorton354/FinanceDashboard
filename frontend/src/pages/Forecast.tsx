import { useState, useMemo } from 'react';
import { useQuery, useQueries } from '@tanstack/react-query';
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  ReferenceLine,
  Legend,
} from 'recharts';
import { api } from '../api/client';
import { Input } from '../components/Input';
import type { Loan, SavingsAccount, Portfolio, StockHolding, CryptoHolding } from '../types';

function formatMoney(amount: number): string {
  const absAmount = Math.abs(amount);
  const formatted = absAmount.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  return amount < 0 ? `-$${formatted}` : `$${formatted}`;
}


interface ForecastItem {
  id: number | string;
  name: string;
  type: 'loan' | 'savings' | 'investment';
  currentBalance: number;
  interestRate: number;
  monthlyContribution: number;
}

export default function Forecast() {
  const [years, setYears] = useState(30);
  const [retirementAge, setRetirementAge] = useState(65);
  const [monthlyWithdrawal, setMonthlyWithdrawal] = useState(5000);
  const [adjustWithdrawalForInflation, setAdjustWithdrawalForInflation] = useState(true);
  const [inflationRate, setInflationRate] = useState(2.5);
  const [investmentReturnRate, setInvestmentReturnRate] = useState(7);
  const [withdrawLowestRateFirst, setWithdrawLowestRateFirst] = useState(true);

  // Editable overrides for each item
  const [itemOverrides, setItemOverrides] = useState<Record<string, { rate?: number; contribution?: number }>>({});

  const { data: loans = [] } = useQuery({
    queryKey: ['loans'],
    queryFn: () => api.loans.list(),
  });

  const { data: savingsAccounts = [] } = useQuery({
    queryKey: ['savings-accounts'],
    queryFn: () => api.savingsAccounts.list(),
  });

  const { data: portfolios = [] } = useQuery({
    queryKey: ['portfolios'],
    queryFn: () => api.portfolios.list(),
  });

  const { data: stockHoldings = [] } = useQuery({
    queryKey: ['stock-holdings', null],
    queryFn: () => api.stockHoldings.list(),
  });

  const { data: cryptoHoldings = [] } = useQuery({
    queryKey: ['crypto-holdings', null],
    queryFn: () => api.cryptoHoldings.list(),
  });

  // Fetch stock prices
  const stockSymbols = useMemo(() => [...new Set(stockHoldings.map((h: StockHolding) => h.symbol))], [stockHoldings]);
  const stockPriceQueries = useQueries({
    queries: stockSymbols.map((symbol) => ({
      queryKey: ['stock-quote', symbol],
      queryFn: () => api.stocks.quote(symbol),
      staleTime: 5 * 60 * 1000,
      retry: 1,
    })),
  });

  const stockPrices = useMemo(() => {
    const map: Record<string, number> = {};
    stockPriceQueries.forEach((query, index) => {
      if (query.data) {
        map[stockSymbols[index]] = query.data.price;
      }
    });
    return map;
  }, [stockPriceQueries, stockSymbols]);

  // Fetch crypto prices
  const cryptoIds = useMemo(() => [...new Set(cryptoHoldings.map((h: CryptoHolding) => h.coin_id))], [cryptoHoldings]);
  const cryptoPriceQueries = useQueries({
    queries: cryptoIds.map((coinId) => ({
      queryKey: ['crypto-price', coinId],
      queryFn: () => api.crypto.price(coinId),
      staleTime: 5 * 60 * 1000,
      retry: 1,
    })),
  });

  const cryptoPrices = useMemo(() => {
    const map: Record<string, number> = {};
    cryptoPriceQueries.forEach((query, index) => {
      if (query.data) {
        map[cryptoIds[index]] = query.data.usd;
      }
    });
    return map;
  }, [cryptoPriceQueries, cryptoIds]);

  // Calculate total investment value from holdings
  const totalInvestmentValue = useMemo(() => {
    let total = 0;
    stockHoldings.forEach((h: StockHolding) => {
      total += h.shares * (stockPrices[h.symbol] || h.purchase_price);
    });
    cryptoHoldings.forEach((h: CryptoHolding) => {
      total += h.amount * (cryptoPrices[h.coin_id] || h.purchase_price);
    });
    portfolios.forEach((p: Portfolio) => {
      total += p.cash_balance || 0;
    });
    return total;
  }, [stockHoldings, cryptoHoldings, portfolios, stockPrices, cryptoPrices]);

  const { data: summary } = useQuery({
    queryKey: ['dashboard-summary', {}],
    queryFn: () => api.dashboard.summary(),
  });

  const { data: profile } = useQuery({
    queryKey: ['profile'],
    queryFn: () => api.profile.get(),
  });

  const currentAge = profile?.current_age || 30;
  const currentYear = new Date().getFullYear();
  const yearsToRetirement = Math.max(0, retirementAge - currentAge);

  // Build forecast items from actual data
  const forecastItems = useMemo((): ForecastItem[] => {
    const items: ForecastItem[] = [];

    // Add loans (skip ones already paid off - nothing left to forecast)
    loans.filter((loan: Loan) => loan.remaining_balance > 0).forEach((loan: Loan) => {
      const key = `loan-${loan.id}`;
      items.push({
        id: loan.id,
        name: loan.name,
        type: 'loan',
        currentBalance: loan.remaining_balance,
        interestRate: itemOverrides[key]?.rate ?? (loan.interest_rate || 0),
        monthlyContribution: itemOverrides[key]?.contribution ?? (loan.monthly_payment || 0),
      });
    });

    // Add savings accounts
    savingsAccounts.forEach((account: SavingsAccount) => {
      const key = `savings-${account.id}`;
      items.push({
        id: account.id,
        name: account.name,
        type: 'savings',
        currentBalance: account.balance,
        interestRate: itemOverrides[key]?.rate ?? (account.interest_rate || 0),
        monthlyContribution: itemOverrides[key]?.contribution ?? 0,
      });
    });

    // Add consolidated investments (stocks + crypto + cash)
    if (totalInvestmentValue > 0 || portfolios.length > 0) {
      const key = 'investment-all';
      items.push({
        id: 'all',
        name: 'Investments',
        type: 'investment',
        currentBalance: totalInvestmentValue,
        interestRate: itemOverrides[key]?.rate ?? investmentReturnRate,
        monthlyContribution: itemOverrides[key]?.contribution ?? 0,
      });
    }

    return items;
  }, [loans, savingsAccounts, portfolios, totalInvestmentValue, itemOverrides, investmentReturnRate]);

  const updateItemOverride = (key: string, field: 'rate' | 'contribution', value: number) => {
    setItemOverrides(prev => ({
      ...prev,
      [key]: {
        ...prev[key],
        [field]: value,
      },
    }));
  };

  const MONTH_NAMES = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

  // Generate colors for each item
  const itemColors = useMemo(() => {
    const colors: Record<string, string> = {};
    const investmentColors = ['#4a90e2', '#3b82f6', '#6366f1', '#8b5cf6'];
    const savingsColors = ['#6bcf7f', '#22c55e', '#10b981', '#14b8a6'];
    const loanColors = ['#ef4444', '#f97316', '#f59e0b', '#eab308'];

    let invIdx = 0, savIdx = 0, loanIdx = 0;

    forecastItems.forEach(item => {
      const key = `${item.type}-${item.id}`;
      if (item.type === 'investment') {
        colors[key] = investmentColors[invIdx % investmentColors.length];
        invIdx++;
      } else if (item.type === 'savings') {
        colors[key] = savingsColors[savIdx % savingsColors.length];
        savIdx++;
      } else {
        colors[key] = loanColors[loanIdx % loanColors.length];
        loanIdx++;
      }
    });
    return colors;
  }, [forecastItems]);

  // Calculate forecast data - monthly data points with individual item tracking
  const { forecastData, depletionYear, depletionAge } = useMemo(() => {
    const data: Array<Record<string, number | string | boolean | null>> = [];

    // Track balances for each item
    const balances: Record<string, number> = {};
    forecastItems.forEach(item => {
      const key = `${item.type}-${item.id}`;
      balances[key] = item.currentBalance;
    });

    let foundDepletion = false;
    let depletionYearResult: number | null = null;
    let depletionAgeResult: number | null = null;

    const totalMonths = years * 12;

    for (let monthOffset = 0; monthOffset <= totalMonths; monthOffset++) {
      const yearOffset = Math.floor(monthOffset / 12);
      const monthInYear = monthOffset % 12;
      const age = currentAge + monthOffset / 12;
      const ageYears = Math.floor(age);
      const calendarYear = currentYear + yearOffset;
      const isRetired = age >= retirementAge;

      // Calculate totals
      let totalLoans = 0;
      let totalSavings = 0;
      let totalInvestments = 0;

      forecastItems.forEach(item => {
        const key = `${item.type}-${item.id}`;
        const balance = balances[key];

        if (item.type === 'loan') {
          totalLoans += Math.max(0, balance);
        } else if (item.type === 'savings') {
          totalSavings += Math.max(0, balance);
        } else {
          totalInvestments += Math.max(0, balance);
        }
      });

      const netWorth = totalSavings + totalInvestments - totalLoans;

      // Build data point with individual item values
      const dataPoint: Record<string, number | string | boolean | null> = {
        monthOffset,
        monthInYear,
        monthName: MONTH_NAMES[monthInYear],
        yearOffset,
        calendarYear,
        age,
        ageYears,
        totalLoans,
        totalSavings,
        totalInvestments,
        netWorth,
        isRetired,
      };

      // Add each item's current balance (null for paid-off loans so chart line ends)
      forecastItems.forEach(item => {
        const key = `${item.type}-${item.id}`;
        const balance = balances[key];
        if (item.type === 'loan' && balance <= 0) {
          dataPoint[key] = null; // Don't render paid-off loans
        } else {
          dataPoint[key] = Math.max(0, balance);
        }
      });

      data.push(dataPoint);

      // Check for depletion (all liquid assets gone)
      if (isRetired && !foundDepletion && (totalSavings + totalInvestments) <= 0) {
        foundDepletion = true;
        depletionYearResult = calendarYear;
        depletionAgeResult = ageYears;
      }

      // Apply monthly changes
      forecastItems.forEach(item => {
        const key = `${item.type}-${item.id}`;
        const monthlyRate = item.interestRate / 100 / 12;

        if (item.type === 'loan') {
          // Loans accrue interest and get paid down
          if (balances[key] > 0) {
            balances[key] *= (1 + monthlyRate);
            balances[key] -= item.monthlyContribution;
            if (balances[key] < 0) balances[key] = 0;
          }
        } else {
          // Savings and investments grow and receive contributions
          balances[key] *= (1 + monthlyRate);
          if (!isRetired) {
            balances[key] += item.monthlyContribution;
          }
        }
      });

      // Handle retirement withdrawals from investments/savings
      if (isRetired) {
        let withdrawal = monthlyWithdrawal;
        if (adjustWithdrawalForInflation) {
          withdrawal *= Math.pow(1 + inflationRate / 100, monthOffset / 12);
        }

        // Get all liquid assets (investments and savings)
        const liquidAssets = forecastItems
          .filter(i => i.type === 'investment' || i.type === 'savings')
          .map(i => ({
            key: `${i.type}-${i.id}`,
            rate: i.interestRate,
            type: i.type,
          }));

        // Sort by withdrawal order preference
        let sortedAssets: typeof liquidAssets;
        if (withdrawLowestRateFirst) {
          // Withdraw from lowest interest rate first (preserve high-earning assets)
          sortedAssets = [...liquidAssets].sort((a, b) => a.rate - b.rate);
        } else {
          // Default: investments first, then savings
          sortedAssets = [...liquidAssets].sort((a, b) => {
            if (a.type === 'investment' && b.type === 'savings') return -1;
            if (a.type === 'savings' && b.type === 'investment') return 1;
            return 0;
          });
        }

        let remaining = withdrawal;

        for (const { key } of sortedAssets) {
          if (remaining <= 0) break;
          const available = balances[key] || 0;
          const take = Math.min(available, remaining);
          balances[key] -= take;
          remaining -= take;
        }
      }
    }

    return { forecastData: data, depletionYear: depletionYearResult, depletionAge: depletionAgeResult };
  }, [forecastItems, years, currentAge, currentYear, retirementAge, monthlyWithdrawal, adjustWithdrawalForInflation, inflationRate, withdrawLowestRateFirst]);

  const totalCurrentLoans = forecastItems.filter(i => i.type === 'loan').reduce((sum, i) => sum + i.currentBalance, 0);
  const totalCurrentSavings = forecastItems.filter(i => i.type === 'savings').reduce((sum, i) => sum + i.currentBalance, 0);
  const totalCurrentInvestments = forecastItems.filter(i => i.type === 'investment').reduce((sum, i) => sum + i.currentBalance, 0);
  const currentNetWorth = summary?.net_worth || (totalCurrentSavings + totalCurrentInvestments - totalCurrentLoans);

  // Find data closest to retirement age
  const retirementData = forecastData.find(d => (d.ageYears as number) >= retirementAge);
  const finalData = forecastData[forecastData.length - 1];

  // Final nominal balance discounted back to today's purchasing power at
  // the same inflationRate already used for withdrawal adjustment above -
  // the nominal number alone overstates what that balance will actually
  // buy `years` from now.
  const finalNetWorth = (finalData?.netWorth as number) || 0;
  const finalNetWorthReal = finalNetWorth / Math.pow(1 + inflationRate / 100, years);

  // Custom tooltip component for forecast chart
  const ForecastTooltip = ({ active, payload }: { active?: boolean; payload?: Array<{ payload: Record<string, number | string | boolean> }> }) => {
    if (!active || !payload || !payload.length) return null;

    const data = payload[0].payload;
    const monthName = data.monthName as string;
    const calendarYear = data.calendarYear as number;
    const ageYears = data.ageYears as number;
    const isRetired = data.isRetired as boolean;

    const investments = forecastItems.filter(i => i.type === 'investment');
    const savings = forecastItems.filter(i => i.type === 'savings');
    const loans = forecastItems.filter(i => i.type === 'loan');

    return (
      <div className="bg-gray-800 border border-gray-600 rounded-lg p-3 shadow-lg min-w-[250px]">
        <div className="font-semibold text-white mb-2 flex justify-between">
          <span>{monthName} {calendarYear}</span>
          <span className="text-gray-400">Age {ageYears}</span>
        </div>
        {isRetired && <div className="text-yellow-400 text-xs mb-2">Retired</div>}

        {investments.length > 0 && (
          <div className="mb-2">
            <div className="text-blue-400 text-xs font-semibold mb-1">Investments</div>
            {investments.map(item => {
              const key = `${item.type}-${item.id}`;
              const value = data[key] as number;
              return (
                <div key={key} className="flex justify-between text-sm py-0.5">
                  <span className="text-gray-300 flex items-center gap-1">
                    <span className="w-2 h-2 rounded-full" style={{ backgroundColor: itemColors[key] }} />
                    {item.name}
                  </span>
                  <span className="text-white">{formatMoney(value)}</span>
                </div>
              );
            })}
          </div>
        )}

        {savings.length > 0 && (
          <div className="mb-2">
            <div className="text-green-400 text-xs font-semibold mb-1">Savings</div>
            {savings.map(item => {
              const key = `${item.type}-${item.id}`;
              const value = data[key] as number;
              return (
                <div key={key} className="flex justify-between text-sm py-0.5">
                  <span className="text-gray-300 flex items-center gap-1">
                    <span className="w-2 h-2 rounded-full" style={{ backgroundColor: itemColors[key] }} />
                    {item.name}
                  </span>
                  <span className="text-white">{formatMoney(value)}</span>
                </div>
              );
            })}
          </div>
        )}

        {loans.length > 0 && (
          <div className="mb-2">
            <div className="text-red-400 text-xs font-semibold mb-1">Loans</div>
            {loans.map(item => {
              const key = `${item.type}-${item.id}`;
              const value = data[key] as number | null;
              if (value === null || value === 0) return null; // Don't show paid-off loans
              return (
                <div key={key} className="flex justify-between text-sm py-0.5">
                  <span className="text-gray-300 flex items-center gap-1">
                    <span className="w-2 h-2 rounded-full" style={{ backgroundColor: itemColors[key] }} />
                    {item.name}
                  </span>
                  <span className="text-white">-{formatMoney(value)}</span>
                </div>
              );
            })}
          </div>
        )}

        <div className="border-t border-gray-600 pt-2 mt-2 flex justify-between font-semibold">
          <span className="text-gray-300">Net Worth</span>
          <span className={`${(data.netWorth as number) >= 0 ? 'text-green-400' : 'text-red-400'}`}>
            {formatMoney(data.netWorth as number)}
          </span>
        </div>
      </div>
    );
  };

  return (
    <div className="p-6 space-y-6">
      <h1 className="text-2xl font-bold">Financial Forecast</h1>

      {/* Global Controls */}
      <div className="grid grid-cols-6 gap-4 bg-gray-800 p-4 rounded-lg border border-gray-700">
        <div>
          <label className="block text-sm text-gray-400 mb-1">Forecast Years</label>
          <Input
            type="number"
            value={years}
            onChange={(e) => setYears(parseInt(e.target.value) || 30)}
            min={1}
            max={60}
          />
        </div>
        <div>
          <label className="block text-sm text-gray-400 mb-1">Retirement Age</label>
          <Input
            type="number"
            value={retirementAge}
            onChange={(e) => setRetirementAge(parseInt(e.target.value) || 65)}
          />
        </div>
        <div>
          <label className="block text-sm text-gray-400 mb-1">Monthly Withdrawal</label>
          <Input
            type="number"
            value={monthlyWithdrawal}
            onChange={(e) => setMonthlyWithdrawal(parseFloat(e.target.value) || 0)}
          />
        </div>
        <div>
          <label className="block text-sm text-gray-400 mb-1">Inflation Rate (%)</label>
          <Input
            type="number"
            step="0.1"
            value={inflationRate}
            onChange={(e) => setInflationRate(parseFloat(e.target.value) || 2.5)}
          />
        </div>
        <div>
          <label className="block text-sm text-gray-400 mb-1">Default Inv. Return (%)</label>
          <Input
            type="number"
            step="0.1"
            value={investmentReturnRate}
            onChange={(e) => setInvestmentReturnRate(parseFloat(e.target.value) || 7)}
          />
        </div>
        <div className="flex flex-col justify-end gap-2">
          <label className="flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={adjustWithdrawalForInflation}
              onChange={(e) => setAdjustWithdrawalForInflation(e.target.checked)}
              className="w-4 h-4 rounded border-gray-600 bg-gray-700"
            />
            <span className="text-sm text-gray-300">Adjust withdrawals for inflation</span>
          </label>
          <label className="flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={withdrawLowestRateFirst}
              onChange={(e) => setWithdrawLowestRateFirst(e.target.checked)}
              className="w-4 h-4 rounded border-gray-600 bg-gray-700"
            />
            <span className="text-sm text-gray-300">Withdraw from lowest rate first</span>
          </label>
        </div>
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-5 gap-4">
        <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
          <div className="text-gray-400 text-sm">Current Net Worth (Age {currentAge})</div>
          <div className="text-2xl font-bold">{formatMoney(currentNetWorth)}</div>
          <div className="text-xs text-gray-500 mt-1">{currentYear}</div>
        </div>
        <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
          <div className="text-gray-400 text-sm">At Retirement (Age {retirementAge})</div>
          <div className="text-2xl font-bold text-green-400">
            {formatMoney((retirementData?.netWorth as number) || 0)}
          </div>
          <div className="text-xs text-gray-500 mt-1">{currentYear + yearsToRetirement}</div>
        </div>
        <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
          <div className="text-gray-400 text-sm">Final Balance (Age {currentAge + years})</div>
          <div className={`text-2xl font-bold ${finalNetWorth >= 0 ? 'text-blue-400' : 'text-red-400'}`}>
            {formatMoney(finalNetWorth)}
          </div>
          <div className="text-xs text-gray-500 mt-1">{currentYear + years}</div>
          <div className="text-xs text-gray-400 mt-1" title={`Discounted at ${inflationRate}% annual inflation over ${years} years`}>
            {formatMoney(finalNetWorthReal)} in today's dollars
          </div>
        </div>
        <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
          <div className="text-gray-400 text-sm">Years to Retirement</div>
          <div className="text-2xl font-bold">{yearsToRetirement}</div>
        </div>
        <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
          <div className="text-gray-400 text-sm">Money Runs Out</div>
          <div className={`text-2xl font-bold ${depletionYear ? 'text-red-400' : 'text-green-400'}`}>
            {depletionYear ? `${depletionYear} (Age ${depletionAge})` : 'Never'}
          </div>
        </div>
      </div>

      {/* Stacked Area Chart */}
      <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
        <h2 className="text-lg font-semibold mb-4">Financial Projection</h2>
        <ResponsiveContainer width="100%" height={450}>
          <AreaChart data={forecastData}>
            <defs>
              {forecastItems.map(item => {
                const key = `${item.type}-${item.id}`;
                const color = itemColors[key];
                return (
                  <linearGradient key={key} id={`gradient-${key}`} x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor={color} stopOpacity={0.8}/>
                    <stop offset="95%" stopColor={color} stopOpacity={0.2}/>
                  </linearGradient>
                );
              })}
            </defs>
            <XAxis
              dataKey="calendarYear"
              stroke="#888"
              tick={{ fill: '#888', fontSize: 12 }}
              tickFormatter={(year) => String(year)}
              interval="preserveStartEnd"
            />
            <YAxis
              stroke="#888"
              tick={{ fill: '#888', fontSize: 12 }}
              tickFormatter={(val) => {
                const absVal = Math.abs(val);
                if (absVal >= 1000000) return `$${(val / 1000000).toFixed(1)}M`;
                if (absVal >= 1000) return `$${(val / 1000).toFixed(0)}K`;
                return `$${val}`;
              }}
            />
            <Tooltip content={<ForecastTooltip />} />
            <Legend
              wrapperStyle={{ paddingTop: '10px' }}
              formatter={(value) => <span className="text-sm text-gray-300">{value}</span>}
            />
            <ReferenceLine
              x={currentYear + yearsToRetirement}
              stroke="#fbbf24"
              strokeDasharray="5 5"
              label={{ value: 'Retirement', fill: '#fbbf24', position: 'top' }}
            />
            {/* Render investments (stacked) */}
            {forecastItems.filter(i => i.type === 'investment').map(item => {
              const key = `${item.type}-${item.id}`;
              return (
                <Area
                  key={key}
                  type="monotone"
                  dataKey={key}
                  name={item.name}
                  stackId="assets"
                  stroke={itemColors[key]}
                  fill={`url(#gradient-${key})`}
                />
              );
            })}
            {/* Render savings (stacked with investments) */}
            {forecastItems.filter(i => i.type === 'savings').map(item => {
              const key = `${item.type}-${item.id}`;
              return (
                <Area
                  key={key}
                  type="monotone"
                  dataKey={key}
                  name={item.name}
                  stackId="assets"
                  stroke={itemColors[key]}
                  fill={`url(#gradient-${key})`}
                />
              );
            })}
            {/* Render loans (separate, not stacked) */}
            {forecastItems.filter(i => i.type === 'loan').map(item => {
              const key = `${item.type}-${item.id}`;
              return (
                <Area
                  key={key}
                  type="monotone"
                  dataKey={key}
                  name={`${item.name} (Debt)`}
                  stroke={itemColors[key]}
                  fill={`url(#gradient-${key})`}
                  fillOpacity={0.3}
                />
              );
            })}
          </AreaChart>
        </ResponsiveContainer>
      </div>

      {/* Editable Items Tables */}
      <div className="grid grid-cols-3 gap-4">
        {/* Loans */}
        <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
          <h3 className="text-lg font-semibold mb-3 text-red-400">Loans</h3>
          {forecastItems.filter(i => i.type === 'loan').length === 0 ? (
            <p className="text-gray-500 text-sm">No loans</p>
          ) : (
            <div className="space-y-3">
              {forecastItems.filter(i => i.type === 'loan').map(item => {
                const key = `loan-${item.id}`;
                return (
                  <div key={key} className="bg-gray-700/50 rounded p-3">
                    <div className="font-medium mb-2">{item.name}</div>
                    <div className="text-sm text-gray-400 mb-2">
                      Balance: {formatMoney(item.currentBalance)}
                    </div>
                    <div className="grid grid-cols-2 gap-2">
                      <div>
                        <label className="block text-xs text-gray-500 mb-1">Rate (%)</label>
                        <Input
                          type="number"
                          step="0.1"
                          value={item.interestRate}
                          onChange={(e) => updateItemOverride(key, 'rate', parseFloat(e.target.value) || 0)}
                          className="text-sm"
                        />
                      </div>
                      <div>
                        <label className="block text-xs text-gray-500 mb-1">Payment/mo</label>
                        <Input
                          type="number"
                          value={item.monthlyContribution}
                          onChange={(e) => updateItemOverride(key, 'contribution', parseFloat(e.target.value) || 0)}
                          className="text-sm"
                        />
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
          <div className="mt-3 pt-3 border-t border-gray-600">
            <div className="text-sm text-gray-400">Total Debt</div>
            <div className="text-xl font-bold text-red-400">{formatMoney(totalCurrentLoans)}</div>
          </div>
        </div>

        {/* Savings */}
        <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
          <h3 className="text-lg font-semibold mb-3 text-green-400">Savings</h3>
          {forecastItems.filter(i => i.type === 'savings').length === 0 ? (
            <p className="text-gray-500 text-sm">No savings accounts</p>
          ) : (
            <div className="space-y-3">
              {forecastItems.filter(i => i.type === 'savings').map(item => {
                const key = `savings-${item.id}`;
                return (
                  <div key={key} className="bg-gray-700/50 rounded p-3">
                    <div className="font-medium mb-2">{item.name}</div>
                    <div className="text-sm text-gray-400 mb-2">
                      Balance: {formatMoney(item.currentBalance)}
                    </div>
                    <div className="grid grid-cols-2 gap-2">
                      <div>
                        <label className="block text-xs text-gray-500 mb-1">APY (%)</label>
                        <Input
                          type="number"
                          step="0.1"
                          value={item.interestRate}
                          onChange={(e) => updateItemOverride(key, 'rate', parseFloat(e.target.value) || 0)}
                          className="text-sm"
                        />
                      </div>
                      <div>
                        <label className="block text-xs text-gray-500 mb-1">Contrib/mo</label>
                        <Input
                          type="number"
                          value={item.monthlyContribution}
                          onChange={(e) => updateItemOverride(key, 'contribution', parseFloat(e.target.value) || 0)}
                          className="text-sm"
                        />
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
          <div className="mt-3 pt-3 border-t border-gray-600">
            <div className="text-sm text-gray-400">Total Savings</div>
            <div className="text-xl font-bold text-green-400">{formatMoney(totalCurrentSavings)}</div>
          </div>
        </div>

        {/* Investments */}
        <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
          <h3 className="text-lg font-semibold mb-3 text-blue-400">Investments</h3>
          {forecastItems.filter(i => i.type === 'investment').length === 0 ? (
            <p className="text-gray-500 text-sm">No investment portfolios</p>
          ) : (
            <div className="space-y-3">
              {forecastItems.filter(i => i.type === 'investment').map(item => {
                const key = `investment-${item.id}`;
                return (
                  <div key={key} className="bg-gray-700/50 rounded p-3">
                    <div className="font-medium mb-2">{item.name}</div>
                    <div className="text-sm text-gray-400 mb-2">
                      Balance: {formatMoney(item.currentBalance)}
                    </div>
                    <div className="grid grid-cols-2 gap-2">
                      <div>
                        <label className="block text-xs text-gray-500 mb-1">Return (%)</label>
                        <Input
                          type="number"
                          step="0.1"
                          value={item.interestRate}
                          onChange={(e) => updateItemOverride(key, 'rate', parseFloat(e.target.value) || 0)}
                          className="text-sm"
                        />
                      </div>
                      <div>
                        <label className="block text-xs text-gray-500 mb-1">Contrib/mo</label>
                        <Input
                          type="number"
                          value={item.monthlyContribution}
                          onChange={(e) => updateItemOverride(key, 'contribution', parseFloat(e.target.value) || 0)}
                          className="text-sm"
                        />
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
          <div className="mt-3 pt-3 border-t border-gray-600">
            <div className="text-sm text-gray-400">Total Investments</div>
            <div className="text-xl font-bold text-blue-400">{formatMoney(totalCurrentInvestments)}</div>
          </div>
        </div>
      </div>

      {/* Assumptions */}
      <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
        <h2 className="text-lg font-semibold mb-2">Assumptions</h2>
        <ul className="text-sm text-gray-400 list-disc list-inside space-y-1">
          <li>Contributions continue until retirement at age {retirementAge}</li>
          <li>Monthly withdrawals of {formatMoney(monthlyWithdrawal)} start at retirement
            {adjustWithdrawalForInflation && `, increasing ${inflationRate}% annually for inflation`}</li>
          <li>
            {withdrawLowestRateFirst
              ? 'Withdrawals come from lowest interest rate accounts first (preserves higher-earning assets)'
              : 'Withdrawals come from investments first, then savings'}
          </li>
          <li>Loan payments continue until each loan is paid off</li>
          <li>This projection does not account for taxes, market volatility, or unexpected expenses</li>
        </ul>
      </div>
    </div>
  );
}
