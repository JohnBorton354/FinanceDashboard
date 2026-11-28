import { useEffect, useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  LineChart,
  Line,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from 'recharts';
import { AlertTriangle, Check, Trash2 } from 'lucide-react';
import { api } from '../api/client';
import { Select } from '../components/Select';
import { Input } from '../components/Input';
import { Button } from '../components/Button';
import { KPICard } from '../components/KPICard';
import { parseLocalDate } from '../utils/date';

function formatMoney(amount: number): string {
  return `$${amount.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

const monthTick = (val: string) =>
  parseLocalDate(`${val}-01`).toLocaleDateString('en-US', { month: 'short', year: '2-digit' });

type SubTab = 'overview' | 'coverage' | 'rules';

export default function CreditCards() {
  const queryClient = useQueryClient();
  const [selectedSourceId, setSelectedSourceId] = useState<number | ''>('');
  const [subTab, setSubTab] = useState<SubTab>('overview');
  const [ruleCategory, setRuleCategory] = useState('');
  const [ruleRate, setRuleRate] = useState('');

  const { data: importSources = [] } = useQuery({ queryKey: ['import-sources'], queryFn: api.importSources.list });
  const cards = useMemo(() => importSources.filter((s) => s.source_type === 'credit_card'), [importSources]);

  // Default to the first card once the list loads, without stomping on a
  // deliberate selection (e.g. if the list refetches after a rule change).
  useEffect(() => {
    if (selectedSourceId === '' && cards.length > 0) {
      setSelectedSourceId(cards[0].id);
    }
  }, [cards, selectedSourceId]);

  const hasSelection = typeof selectedSourceId === 'number';
  const selectedCard = cards.find((c) => c.id === selectedSourceId);

  const { data: stats } = useQuery({
    queryKey: ['import-stats', selectedSourceId],
    queryFn: () => api.importSources.stats(selectedSourceId as number),
    enabled: hasSelection,
  });

  const { data: history = [] } = useQuery({
    queryKey: ['import-history', selectedSourceId],
    queryFn: () => api.importSources.history(selectedSourceId as number),
    enabled: hasSelection,
  });

  const { data: gapsData } = useQuery({
    queryKey: ['import-gaps', selectedSourceId],
    queryFn: () => api.importSources.gaps(selectedSourceId as number),
    enabled: hasSelection,
  });
  const gaps = gapsData?.gaps ?? [];

  const { data: cashbackRules = [] } = useQuery({
    queryKey: ['cashback-rules', selectedSourceId],
    queryFn: () => api.importSources.cashbackRules(selectedSourceId as number),
    enabled: hasSelection,
  });

  const { data: cashbackEarned } = useQuery({
    queryKey: ['cashback-earned', selectedSourceId],
    queryFn: () => api.importSources.cashbackEarned(selectedSourceId as number),
    enabled: hasSelection,
  });

  const { data: cashbackByMonth = [] } = useQuery({
    queryKey: ['cashback-earned-by-month', selectedSourceId],
    queryFn: () => api.importSources.cashbackEarnedByMonth(selectedSourceId as number),
    enabled: hasSelection,
  });

  const { data: expenseCategories } = useQuery({
    queryKey: ['categories', 'Expense'],
    queryFn: () => api.categories.list('Expense'),
  });

  // Must start with 'transactions' so it's invalidated after
  // adding/editing/importing transactions elsewhere in the app.
  const { data: transactions = [] } = useQuery({
    queryKey: ['transactions', 'credit-card', selectedSourceId],
    queryFn: () => api.transactions.list({ importSourceId: selectedSourceId as number, type: 'Expense', limit: 5000 }),
    enabled: hasSelection,
  });

  const saveCashbackRuleMutation = useMutation({
    mutationFn: ({ category, rate }: { category: string | null; rate: number }) =>
      api.importSources.saveCashbackRule(selectedSourceId as number, category, rate),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['cashback-rules', selectedSourceId] });
      queryClient.invalidateQueries({ queryKey: ['cashback-earned', selectedSourceId] });
      queryClient.invalidateQueries({ queryKey: ['cashback-earned-by-month', selectedSourceId] });
      setRuleCategory('');
      setRuleRate('');
    },
  });

  const deleteCashbackRuleMutation = useMutation({
    mutationFn: (ruleId: number) => api.importSources.deleteCashbackRule(ruleId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['cashback-rules', selectedSourceId] });
      queryClient.invalidateQueries({ queryKey: ['cashback-earned', selectedSourceId] });
      queryClient.invalidateQueries({ queryKey: ['cashback-earned-by-month', selectedSourceId] });
    },
  });

  // Monthly spend (net_amount, same field/same query shape Spending.tsx's
  // own per-source filter uses - keeps the two pages in agreement) + count.
  const monthlyUsage = useMemo(() => {
    const byMonth: Record<string, { month: string; spend: number; count: number }> = {};
    transactions.forEach((tx) => {
      const month = tx.date.substring(0, 7);
      if (!byMonth[month]) byMonth[month] = { month, spend: 0, count: 0 };
      byMonth[month].spend += tx.net_amount;
      byMonth[month].count += 1;
    });
    return Object.values(byMonth).sort((a, b) => a.month.localeCompare(b.month));
  }, [transactions]);

  const topCategories = useMemo(() => {
    const byCategory: Record<string, number> = {};
    transactions.forEach((tx) => {
      const category = tx.category || 'Uncategorized';
      byCategory[category] = (byCategory[category] || 0) + tx.net_amount;
    });
    return Object.entries(byCategory)
      .map(([category, amount]) => ({ category, amount }))
      .sort((a, b) => b.amount - a.amount)
      .slice(0, 8);
  }, [transactions]);

  // Transactions already come back sorted by date DESC from the backend.
  const recentTransactions = transactions.slice(0, 10);

  const lifetimeSpend = monthlyUsage.reduce((sum, m) => sum + m.spend, 0);

  return (
    <div className="p-6">
      <h1 className="text-2xl font-bold mb-6">Credit Cards</h1>

      {cards.length === 0 ? (
        <div className="bg-gray-800 rounded-lg border border-gray-700 p-8 text-center text-gray-400">
          No credit card sources yet. Go to Import and create one (type "Credit Card") when uploading a file.
        </div>
      ) : (
        <>
          <div className="mb-6 max-w-sm">
            <Select
              label="Card"
              value={selectedSourceId === '' ? '' : String(selectedSourceId)}
              onChange={(e) => setSelectedSourceId(e.target.value ? parseInt(e.target.value, 10) : '')}
              options={cards.map((c) => ({ value: String(c.id), label: c.name }))}
            />
          </div>

          <div className="flex gap-2 border-b border-gray-700 pb-2 mb-6">
            {(['overview', 'coverage', 'rules'] as SubTab[]).map((tab) => (
              <button
                key={tab}
                className={`px-4 py-2 rounded-t font-medium capitalize ${
                  subTab === tab ? 'bg-gray-700 text-white' : 'text-gray-400 hover:text-white'
                }`}
                onClick={() => setSubTab(tab)}
              >
                {tab === 'rules' ? 'Cashback Rules' : tab}
              </button>
            ))}
          </div>

          {subTab === 'overview' && (
            <div className="space-y-6">
              <div className="grid grid-cols-3 gap-4">
                <KPICard title="Lifetime Spend" value={lifetimeSpend} />
                <KPICard title="Lifetime Cash Back Earned" value={cashbackEarned?.total_earned} positive />
                <KPICard title="Transactions Tracked" value={stats?.count} format="number" />
              </div>

              <div className="grid grid-cols-2 gap-6">
                <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
                  <h2 className="text-lg font-semibold mb-4">Usage Over Time</h2>
                  {monthlyUsage.length === 0 ? (
                    <div className="text-sm text-gray-500 py-8 text-center">No transactions for this card yet.</div>
                  ) : (
                    <ResponsiveContainer width="100%" height={260}>
                      <LineChart data={monthlyUsage}>
                        <XAxis dataKey="month" stroke="#888" tick={{ fill: '#888', fontSize: 12 }} tickFormatter={monthTick} />
                        <YAxis
                          stroke="#888"
                          tick={{ fill: '#888', fontSize: 12 }}
                          tickFormatter={(val) => `$${(val / 1000).toFixed(1)}k`}
                        />
                        <Tooltip
                          contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                          itemStyle={{ color: '#fff' }}
                          labelStyle={{ color: '#d1d5db' }}
                          labelFormatter={(val) => monthTick(String(val))}
                          formatter={(value: number) => [formatMoney(value), 'Spend']}
                        />
                        <Line type="monotone" dataKey="spend" stroke="#4a90e2" strokeWidth={2} dot={false} />
                      </LineChart>
                    </ResponsiveContainer>
                  )}
                </div>

                <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
                  <h2 className="text-lg font-semibold mb-4">Cashback Over Time</h2>
                  {cashbackByMonth.length === 0 ? (
                    <div className="text-sm text-gray-500 py-8 text-center">
                      No cash back earned yet - set up rules in the Cashback Rules tab.
                    </div>
                  ) : (
                    <ResponsiveContainer width="100%" height={260}>
                      <BarChart data={cashbackByMonth}>
                        <XAxis dataKey="month" stroke="#888" tick={{ fill: '#888', fontSize: 12 }} tickFormatter={monthTick} />
                        <YAxis
                          stroke="#888"
                          tick={{ fill: '#888', fontSize: 12 }}
                          tickFormatter={(val) => `$${val.toFixed(0)}`}
                        />
                        <Tooltip
                          contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                          itemStyle={{ color: '#fff' }}
                          labelStyle={{ color: '#d1d5db' }}
                          labelFormatter={(val) => monthTick(String(val))}
                          formatter={(value: number) => [formatMoney(value), 'Earned']}
                        />
                        <Bar dataKey="total_earned" fill="#6bcf7f" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  )}
                </div>
              </div>

              <div className="grid grid-cols-2 gap-6">
                <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
                  <h2 className="text-lg font-semibold mb-4">Top Categories</h2>
                  {topCategories.length === 0 ? (
                    <div className="text-sm text-gray-500 py-8 text-center">No spending to break down yet.</div>
                  ) : (
                    <ResponsiveContainer width="100%" height={260}>
                      <BarChart data={topCategories} layout="vertical">
                        <XAxis type="number" hide />
                        <YAxis type="category" dataKey="category" stroke="#888" tick={{ fill: '#888', fontSize: 12 }} width={120} />
                        <Tooltip
                          contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                          itemStyle={{ color: '#fff' }}
                          labelStyle={{ color: '#d1d5db' }}
                          formatter={(value: number) => [formatMoney(value), 'Spend']}
                        />
                        <Bar dataKey="amount" fill="#4a90e2" radius={[0, 4, 4, 0]}>
                          {topCategories.map((_, i) => <Cell key={i} />)}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  )}
                </div>

                <div className="bg-gray-800 rounded-lg border border-gray-700">
                  <h2 className="text-lg font-semibold p-4 pb-0">Recent Transactions</h2>
                  {recentTransactions.length === 0 ? (
                    <div className="text-sm text-gray-500 p-4 text-center">No transactions for this card yet.</div>
                  ) : (
                    <div className="divide-y divide-gray-700">
                      {recentTransactions.map((tx) => (
                        <div key={tx.id} className="flex justify-between items-center px-4 py-2 text-sm">
                          <div>
                            <div className="text-gray-200">{tx.description}</div>
                            <div className="text-gray-500 text-xs">{tx.date} · {tx.category}</div>
                          </div>
                          <div className="text-right text-gray-200 font-medium">{formatMoney(tx.amount)}</div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </div>
          )}

          {subTab === 'coverage' && (
            <div className="bg-gray-800 rounded-lg border border-gray-700 p-4">
              <div className="grid grid-cols-2 gap-6">
                <div>
                  <div className="text-xs font-semibold text-gray-400 mb-2">Imported Files</div>
                  {history.length === 0 ? (
                    <div className="text-sm text-gray-500">No files imported under this card yet.</div>
                  ) : (
                    <div className="space-y-1 max-h-64 overflow-auto">
                      {history.map((h) => (
                        <div key={h.id} className="flex justify-between gap-4 text-sm">
                          <span className="text-gray-300">{h.filename}</span>
                          <span className="text-gray-400 flex-shrink-0">
                            {h.date_range_start} → {h.date_range_end} ({h.row_count} rows)
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
                <div>
                  <div className="text-xs font-semibold text-gray-400 mb-2">Coverage Gaps</div>
                  {gaps.length === 0 ? (
                    <div className="text-sm text-gray-500 flex items-center gap-1">
                      <Check size={14} className="text-green-400" /> No gaps detected between imports.
                    </div>
                  ) : (
                    <div className="space-y-1 max-h-64 overflow-auto">
                      {gaps.map((g, i) => (
                        <div key={i} className="text-sm text-yellow-400 flex items-center gap-1">
                          <AlertTriangle size={14} className="flex-shrink-0" />
                          {g.gap_start} to {g.gap_end}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
              <div className="mt-4 pt-4 border-t border-gray-700 text-sm text-gray-400">
                {stats?.min_date && stats?.max_date
                  ? `${stats.count} transaction(s) tracked, ${stats.min_date} → ${stats.max_date}`
                  : 'No transactions tracked for this card yet.'}
              </div>
            </div>
          )}

          {subTab === 'rules' && (
            <div className="bg-gray-800 rounded-lg border border-gray-700 p-4">
              <div className="flex justify-between items-center mb-3">
                <h2 className="font-semibold">Cash-Back Rules{selectedCard ? ` - ${selectedCard.name}` : ''}</h2>
                {cashbackEarned && (
                  <div className="text-sm">
                    Earned so far: <span className="text-green-400 font-semibold">{formatMoney(cashbackEarned.total_earned)}</span>
                  </div>
                )}
              </div>

              {cashbackRules.length > 0 ? (
                <div className="space-y-1 mb-4">
                  {cashbackRules.map((r) => {
                    const matched = cashbackEarned?.by_category.find((c) => c.category === r.category);
                    return (
                      <div key={r.id} className="flex items-center justify-between text-sm bg-gray-900/40 rounded px-2 py-1">
                        <span className="text-gray-300">
                          {r.category ?? <em className="text-gray-400">Everything else</em>} - {r.rate}%
                          {matched && (
                            <span className="text-gray-500 ml-2">
                              ({formatMoney(matched.spent)} spent → {formatMoney(matched.earned)} earned)
                            </span>
                          )}
                        </span>
                        <button
                          className="p-1 hover:bg-red-600 rounded"
                          onClick={() => deleteCashbackRuleMutation.mutate(r.id)}
                          title="Delete rule"
                        >
                          <Trash2 size={12} />
                        </button>
                      </div>
                    );
                  })}
                </div>
              ) : (
                <div className="text-sm text-gray-500 mb-4">No cash-back rules set for this card yet.</div>
              )}

              {cashbackEarned && cashbackEarned.unmatched_spent > 0 && (
                <div className="text-xs text-gray-500 mb-4">
                  {formatMoney(cashbackEarned.unmatched_spent)} spent in categories with no rule - not counted above.
                </div>
              )}

              <div className="flex items-end gap-2 max-w-xl">
                <Select
                  value={ruleCategory}
                  onChange={(e) => setRuleCategory(e.target.value)}
                  options={[
                    { value: '', label: 'Everything else (catch-all)' },
                    ...(expenseCategories?.categories ?? []).map((c) => ({ value: c, label: c })),
                  ]}
                  className="flex-1"
                />
                <Input
                  type="number"
                  step="0.1"
                  placeholder="Rate %"
                  value={ruleRate}
                  onChange={(e) => setRuleRate(e.target.value)}
                  className="w-24"
                />
                <Button
                  size="sm"
                  disabled={!ruleRate || saveCashbackRuleMutation.isPending}
                  onClick={() => saveCashbackRuleMutation.mutate({ category: ruleCategory || null, rate: parseFloat(ruleRate) || 0 })}
                >
                  Add
                </Button>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
