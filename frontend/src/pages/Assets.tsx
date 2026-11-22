import { useMemo, useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Plus, Trash2, Edit2, Car, Home, Laptop, Package, TrendingUp } from 'lucide-react';
import { PieChart, Pie, Cell, Tooltip, ResponsiveContainer, LineChart, Line, XAxis, YAxis } from 'recharts';
import { api } from '../api/client';
import { Button } from '../components/Button';
import { Modal } from '../components/Modal';
import { Input } from '../components/Input';
import { Select } from '../components/Select';
import type { Asset, AssetValueEvent } from '../types';
import { formatDate, parseLocalDate } from '../utils/date';

// Fallback annual rate of change by category when there isn't enough logged
// value history to derive a real trend (negative = appreciates).
const DEFAULT_ANNUAL_RATE: Record<string, number> = {
  Vehicle: 0.15,
  Electronics: 0.20,
  Equipment: 0.15,
  Furniture: 0.10,
  'Real Estate': -0.03,
  Jewelry: 0,
  Collectibles: 0,
  Other: 0.05,
};

interface ProjectionPoint {
  date: string;
  projected: number;
}

// Projects an asset's value forward, preferring an annualized rate derived
// from its own logged value history (if there's enough of it) over the
// category default.
function projectAssetValue(asset: Asset, history: { date: string; value: number }[], months = 60): ProjectionPoint[] {
  let annualRate = DEFAULT_ANNUAL_RATE[asset.category] ?? 0.05;

  if (history.length >= 2) {
    const first = history[0];
    const last = history[history.length - 1];
    const years = (parseLocalDate(last.date).getTime() - parseLocalDate(first.date).getTime()) / (365.25 * 86400000);
    if (years > 0.1 && first.value > 0 && last.value > 0) {
      annualRate = 1 - Math.pow(last.value / first.value, 1 / years);
    }
  }

  const monthlyFactor = Math.pow(1 - annualRate, 1 / 12);
  const start = new Date();
  const points: ProjectionPoint[] = [{ date: start.toISOString().split('T')[0], projected: asset.current_value }];
  let value = asset.current_value;
  for (let m = 1; m <= months; m++) {
    value *= monthlyFactor;
    const d = new Date(start);
    d.setMonth(d.getMonth() + m);
    points.push({ date: d.toISOString().split('T')[0], projected: Math.max(0, value) });
  }
  return points;
}

const EXPENSE_CATEGORIES = [
  { value: 'Maintenance', label: 'Maintenance' },
  { value: 'Repair', label: 'Repair' },
  { value: 'Insurance', label: 'Insurance' },
  { value: 'Other', label: 'Other' },
];

const ASSET_CATEGORIES = [
  { value: 'Vehicle', label: 'Vehicle' },
  { value: 'Real Estate', label: 'Real Estate' },
  { value: 'Electronics', label: 'Electronics' },
  { value: 'Furniture', label: 'Furniture' },
  { value: 'Jewelry', label: 'Jewelry' },
  { value: 'Collectibles', label: 'Collectibles' },
  { value: 'Equipment', label: 'Equipment' },
  { value: 'Other', label: 'Other' },
];

const COLORS = ['#4a90e2', '#6bcf7f', '#ff6b6b', '#ffd93d', '#9b59b6', '#1abc9c', '#e67e22', '#3498db'];

function formatMoney(amount: number): string {
  return `$${amount.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

function getCategoryIcon(category: string) {
  switch (category) {
    case 'Vehicle':
      return <Car size={20} />;
    case 'Real Estate':
      return <Home size={20} />;
    case 'Electronics':
      return <Laptop size={20} />;
    default:
      return <Package size={20} />;
  }
}

export default function Assets() {
  const queryClient = useQueryClient();
  const [showAddModal, setShowAddModal] = useState(false);
  const [editAsset, setEditAsset] = useState<Asset | null>(null);
  const [historyAsset, setHistoryAsset] = useState<Asset | null>(null);
  const [historyTab, setHistoryTab] = useState<'value' | 'expenses'>('value');

  const { data: assets, isLoading } = useQuery({
    queryKey: ['assets'],
    queryFn: () => api.assets.list(),
  });

  const { data: historyData = [] } = useQuery({
    queryKey: ['asset-history', historyAsset?.id],
    queryFn: () => api.assets.history(historyAsset!.id),
    enabled: !!historyAsset,
  });

  // Individually-editable log of value snapshots, distinct from historyData
  // above (which is the same events, pre-shaped for the chart) - lets a
  // mis-entered value be fixed without delete + re-add.
  const { data: valueEventsData = [] } = useQuery({
    queryKey: ['asset-value-events', historyAsset?.id],
    queryFn: () => api.assets.valueEvents(historyAsset!.id),
    enabled: !!historyAsset,
  });
  const [editValueEvent, setEditValueEvent] = useState<AssetValueEvent | null>(null);

  // Expense log: upkeep costs (maintenance/repair/insurance/other) logged
  // against this asset - distinct from value events, which snapshot what
  // the asset is worth. Fetched regardless of which modal tab is active so
  // the True Cost of Ownership stat stays correct on both.
  const { data: expensesData = [] } = useQuery({
    queryKey: ['asset-expenses', historyAsset?.id],
    queryFn: () => api.assets.expenses(historyAsset!.id),
    enabled: !!historyAsset,
  });

  const totalExpenses = useMemo(() => expensesData.reduce((sum, e) => sum + e.amount, 0), [expensesData]);
  // Depreciation lost so far (purchase price - current value) plus every
  // dollar spent keeping the asset running - what it has actually cost to
  // own, which a depreciation/appreciation figure alone doesn't capture.
  const trueCostOfOwnership = historyAsset
    ? (historyAsset.purchase_price - historyAsset.current_value) + totalExpenses
    : 0;

  const projectionData = useMemo(
    () => (historyAsset ? projectAssetValue(historyAsset, historyData) : []),
    [historyAsset, historyData]
  );

  const addValueEventMutation = useMutation({
    mutationFn: ({ id, date, value, notes }: { id: number; date: string; value: number; notes?: string }) =>
      api.assets.addValueEvent(id, { date, value, notes }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['assets'] });
      queryClient.invalidateQueries({ queryKey: ['asset-history'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      queryClient.invalidateQueries({ queryKey: ['net-worth-history'] });
    },
  });

  const updateValueEventMutation = useMutation({
    mutationFn: ({ id, date, value, notes }: { id: number; date: string; value: number; notes?: string }) =>
      api.assets.updateValueEvent(id, { date, value, notes }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['assets'] });
      queryClient.invalidateQueries({ queryKey: ['asset-history'] });
      queryClient.invalidateQueries({ queryKey: ['asset-value-events'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      queryClient.invalidateQueries({ queryKey: ['net-worth-history'] });
      setEditValueEvent(null);
    },
  });

  const deleteValueEventMutation = useMutation({
    mutationFn: (eventId: number) => api.assets.deleteValueEvent(eventId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['assets'] });
      queryClient.invalidateQueries({ queryKey: ['asset-history'] });
      queryClient.invalidateQueries({ queryKey: ['asset-value-events'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      queryClient.invalidateQueries({ queryKey: ['net-worth-history'] });
    },
  });

  const addExpenseMutation = useMutation({
    mutationFn: ({ id, date, category, amount, notes }: { id: number; date: string; category: string; amount: number; notes?: string }) =>
      api.assets.addExpense(id, { date, category, amount, notes }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['asset-expenses'] });
    },
  });

  const deleteExpenseMutation = useMutation({
    mutationFn: (expenseId: number) => api.assets.deleteExpense(expenseId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['asset-expenses'] });
    },
  });

  const createMutation = useMutation({
    mutationFn: (data: Omit<Asset, 'id'>) => api.assets.create(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['assets'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      setShowAddModal(false);
    },
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, data }: { id: number; data: Partial<Asset> }) =>
      api.assets.update(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['assets'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      // A changed current_value now also logs a value event on the backend
      // (see update_possession) - invalidate the same net-worth/history
      // keys the dedicated value-event mutations above do, so an edit made
      // here shows up immediately instead of only after some unrelated
      // refetch.
      queryClient.invalidateQueries({ queryKey: ['asset-history'] });
      queryClient.invalidateQueries({ queryKey: ['net-worth-history'] });
      queryClient.invalidateQueries({ queryKey: ['asset-value-events'] });
      setEditAsset(null);
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => api.assets.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['assets'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
    },
  });

  const handleSubmit = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const formData = new FormData(e.currentTarget);

    const data = {
      name: formData.get('name') as string,
      category: formData.get('category') as string,
      purchase_date: formData.get('purchase_date') as string || undefined,
      purchase_price: parseFloat(formData.get('purchase_price') as string) || 0,
      current_value: parseFloat(formData.get('current_value') as string) || 0,
      notes: formData.get('notes') as string || undefined,
    };

    if (editAsset) {
      updateMutation.mutate({ id: editAsset.id, data });
    } else {
      createMutation.mutate(data);
    }
  };

  const totalPurchaseValue = assets?.reduce((sum, a) => sum + a.purchase_price, 0) || 0;
  const totalCurrentValue = assets?.reduce((sum, a) => sum + a.current_value, 0) || 0;
  const totalDepreciation = totalPurchaseValue - totalCurrentValue;

  // Group by category for pie chart
  const categoryData = assets?.reduce((acc: Record<string, number>, asset) => {
    acc[asset.category] = (acc[asset.category] || 0) + asset.current_value;
    return acc;
  }, {});

  const pieData = categoryData
    ? Object.entries(categoryData).map(([category, value]) => ({ category, value }))
    : [];

  return (
    <div className="p-6 space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-2xl font-bold">Assets</h1>
          <p className="text-gray-400">Track your property, vehicles, and valuables</p>
        </div>
        <Button onClick={() => setShowAddModal(true)}>
          <Plus size={20} className="mr-2" />
          Add Asset
        </Button>
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-4 gap-4">
        <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
          <div className="text-gray-400 text-sm">Total Assets</div>
          <div className="text-2xl font-bold">{assets?.length || 0}</div>
        </div>
        <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
          <div className="text-gray-400 text-sm">Purchase Value</div>
          <div className="text-2xl font-bold">{formatMoney(totalPurchaseValue)}</div>
        </div>
        <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
          <div className="text-gray-400 text-sm">Current Value</div>
          <div className="text-2xl font-bold text-green-400">{formatMoney(totalCurrentValue)}</div>
        </div>
        <div className={`rounded-lg p-4 border ${totalDepreciation > 0 ? 'bg-red-900/30 border-red-700' : 'bg-green-900/30 border-green-700'}`}>
          <div className="text-gray-400 text-sm">{totalDepreciation > 0 ? 'Depreciation' : 'Appreciation'}</div>
          <div className={`text-2xl font-bold ${totalDepreciation > 0 ? 'text-red-400' : 'text-green-400'}`}>
            {totalDepreciation > 0 ? '-' : '+'}{formatMoney(Math.abs(totalDepreciation))}
          </div>
        </div>
      </div>

      {/* Charts and Table */}
      <div className="grid grid-cols-3 gap-6">
        {/* Pie Chart */}
        <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
          <h2 className="text-lg font-semibold mb-4">Value by Category</h2>
          {pieData.length > 0 ? (
            <ResponsiveContainer width="100%" height={250}>
              <PieChart>
                <Pie
                  data={pieData}
                  dataKey="value"
                  nameKey="category"
                  cx="50%"
                  cy="50%"
                  outerRadius={80}
                  innerRadius={50}
                  label={({ category, percent }) => `${category} (${(percent * 100).toFixed(0)}%)`}
                  labelLine={{ stroke: '#888' }}
                >
                  {pieData.map((_, index) => (
                    <Cell key={index} fill={COLORS[index % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip
                  contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                  formatter={(value: number) => [formatMoney(value), 'Value']}
                />
              </PieChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-[250px] flex items-center justify-center text-gray-400">
              No assets to display
            </div>
          )}
        </div>

        {/* Assets Table */}
        <div className="col-span-2 bg-gray-800 rounded-lg border border-gray-700 overflow-hidden">
          <table className="w-full">
            <thead className="bg-gray-700">
              <tr>
                <th className="text-left p-3">Asset</th>
                <th className="text-left p-3">Category</th>
                <th className="text-left p-3">Purchase Date</th>
                <th className="text-right p-3">Purchase Price</th>
                <th className="text-right p-3">Current Value</th>
                <th className="text-right p-3">Change</th>
                <th className="text-center p-3">Actions</th>
              </tr>
            </thead>
            <tbody>
              {isLoading ? (
                <tr>
                  <td colSpan={7} className="p-4 text-center text-gray-400">Loading...</td>
                </tr>
              ) : !assets?.length ? (
                <tr>
                  <td colSpan={7} className="p-4 text-center text-gray-400">
                    No assets. Click "Add Asset" to track one.
                  </td>
                </tr>
              ) : (
                assets.map((asset: Asset) => {
                  const change = asset.current_value - asset.purchase_price;
                  const changePercent = asset.purchase_price > 0
                    ? (change / asset.purchase_price) * 100
                    : 0;
                  const isPositive = change >= 0;

                  return (
                    <tr key={asset.id} className="border-t border-gray-700 hover:bg-gray-700/50">
                      <td className="p-3">
                        <div className="flex items-center gap-2">
                          <span className="text-gray-400">{getCategoryIcon(asset.category)}</span>
                          <span className="font-medium">{asset.name}</span>
                        </div>
                      </td>
                      <td className="p-3">{asset.category}</td>
                      <td className="p-3 text-gray-400">
                        {asset.purchase_date ? formatDate(asset.purchase_date) : '-'}
                      </td>
                      <td className="p-3 text-right">{formatMoney(asset.purchase_price)}</td>
                      <td className="p-3 text-right font-medium">{formatMoney(asset.current_value)}</td>
                      <td className={`p-3 text-right ${isPositive ? 'text-green-400' : 'text-red-400'}`}>
                        {isPositive ? '+' : ''}{formatMoney(change)}
                        <span className="text-xs ml-1">({isPositive ? '+' : ''}{changePercent.toFixed(1)}%)</span>
                      </td>
                      <td className="p-3 text-center">
                        <button
                          className="p-1 hover:bg-gray-600 rounded mr-1"
                          onClick={() => { setHistoryAsset(asset); setHistoryTab('value'); }}
                          title="Value history & expenses"
                        >
                          <TrendingUp size={16} />
                        </button>
                        <button
                          className="p-1 hover:bg-gray-600 rounded mr-1"
                          onClick={() => setEditAsset(asset)}
                        >
                          <Edit2 size={16} />
                        </button>
                        <button
                          className="p-1 hover:bg-red-600 rounded"
                          onClick={() => {
                            if (window.confirm(`Are you sure you want to delete "${asset.name}"?`)) {
                              deleteMutation.mutate(asset.id);
                            }
                          }}
                        >
                          <Trash2 size={16} />
                        </button>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Add/Edit Asset Modal */}
      <Modal
        isOpen={showAddModal || !!editAsset}
        onClose={() => {
          setShowAddModal(false);
          setEditAsset(null);
        }}
        title={editAsset ? 'Edit Asset' : 'Add Asset'}
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          <Input
            name="name"
            label="Asset Name"
            placeholder="e.g., 2020 Honda Accord"
            defaultValue={editAsset?.name}
            required
          />
          <Select
            name="category"
            label="Category"
            options={ASSET_CATEGORIES}
            defaultValue={editAsset?.category || 'Vehicle'}
            required
          />
          <Input
            name="purchase_date"
            type="date"
            label="Purchase Date"
            defaultValue={editAsset?.purchase_date}
          />
          <div className="grid grid-cols-2 gap-4">
            <Input
              name="purchase_price"
              type="number"
              step="0.01"
              label="Purchase Price"
              defaultValue={editAsset?.purchase_price}
              required
            />
            <Input
              name="current_value"
              type="number"
              step="0.01"
              label="Current Value"
              defaultValue={editAsset?.current_value}
              required
            />
          </div>
          <Input
            name="notes"
            label="Notes"
            defaultValue={editAsset?.notes}
          />

          <div className="flex gap-2 pt-4">
            <Button
              type="submit"
              variant="success"
              className="flex-1"
              disabled={createMutation.isPending || updateMutation.isPending}
            >
              {editAsset ? 'Save Changes' : 'Add Asset'}
            </Button>
            <Button
              type="button"
              variant="secondary"
              onClick={() => {
                setShowAddModal(false);
                setEditAsset(null);
              }}
            >
              Cancel
            </Button>
          </div>
        </form>
      </Modal>

      {/* Value History / Expense Log Modal */}
      <Modal
        isOpen={!!historyAsset}
        onClose={() => setHistoryAsset(null)}
        title={`${historyAsset?.name ?? ''} - Value & Expenses`}
        size="lg"
      >
        <div className="space-y-6">
          <div className="bg-gray-700/50 rounded-lg p-3 flex justify-between items-center">
            <div>
              <div className="text-sm font-medium text-gray-300">True Cost of Ownership</div>
              <div className="text-xs text-gray-500">Depreciation so far + every logged upkeep cost</div>
            </div>
            <div className={`text-xl font-bold ${trueCostOfOwnership >= 0 ? 'text-red-400' : 'text-green-400'}`}>
              {trueCostOfOwnership >= 0 ? '' : '+'}{formatMoney(Math.abs(trueCostOfOwnership))}
            </div>
          </div>

          <div className="flex gap-2 border-b border-gray-700 pb-2">
            <button
              className={`px-3 py-1.5 rounded-t text-sm font-medium ${historyTab === 'value' ? 'bg-gray-700 text-white' : 'text-gray-400 hover:text-white'}`}
              onClick={() => setHistoryTab('value')}
            >
              Value History
            </button>
            <button
              className={`px-3 py-1.5 rounded-t text-sm font-medium ${historyTab === 'expenses' ? 'bg-gray-700 text-white' : 'text-gray-400 hover:text-white'}`}
              onClick={() => setHistoryTab('expenses')}
            >
              Expense Log {expensesData.length > 0 ? `(${expensesData.length})` : ''}
            </button>
          </div>

          {historyTab === 'value' && (
          <>
          {historyData.length > 0 ? (
            <ResponsiveContainer width="100%" height={240}>
              <LineChart data={historyData}>
                <XAxis
                  dataKey="date"
                  stroke="#888"
                  tick={{ fill: '#888', fontSize: 12 }}
                  tickFormatter={(val) => parseLocalDate(val).toLocaleDateString('en-US', { month: 'short', year: '2-digit' })}
                />
                <YAxis stroke="#888" tick={{ fill: '#888', fontSize: 12 }} tickFormatter={(val) => `$${(val / 1000).toFixed(1)}k`} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                  formatter={(value: number) => [formatMoney(value), 'Value']}
                  labelFormatter={(label) => formatDate(label)}
                />
                <Line type="stepAfter" dataKey="value" stroke="#9b59b6" strokeWidth={2} dot={{ r: 3 }} />
              </LineChart>
            </ResponsiveContainer>
          ) : (
            <p className="text-gray-400 text-sm">No value history yet.</p>
          )}

          <div className="border-t border-gray-700 pt-4">
            <h3 className="text-sm font-medium text-gray-300 mb-1">5-Year Projected Value</h3>
            <p className="text-xs text-gray-500 mb-3">
              {historyData.length >= 2
                ? "Projected from this asset's own logged value history."
                : `Projected using a typical rate for ${historyAsset?.category ?? 'this category'} - log more value updates for a projection based on its actual trend.`}
            </p>
            <ResponsiveContainer width="100%" height={200}>
              <LineChart data={projectionData}>
                <XAxis
                  dataKey="date"
                  stroke="#888"
                  tick={{ fill: '#888', fontSize: 12 }}
                  tickFormatter={(val) => parseLocalDate(val).toLocaleDateString('en-US', { month: 'short', year: '2-digit' })}
                />
                <YAxis stroke="#888" tick={{ fill: '#888', fontSize: 12 }} tickFormatter={(val) => `$${(val / 1000).toFixed(1)}k`} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                  formatter={(value: number) => [formatMoney(value), 'Projected Value']}
                  labelFormatter={(label) => formatDate(label)}
                />
                <Line type="monotone" dataKey="projected" stroke="#9b59b6" strokeWidth={2} strokeDasharray="5 5" dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>

          <form
            className="border-t border-gray-700 pt-4 space-y-3"
            onSubmit={(e) => {
              e.preventDefault();
              if (!historyAsset) return;
              const formData = new FormData(e.currentTarget);
              addValueEventMutation.mutate({
                id: historyAsset.id,
                date: formData.get('date') as string,
                value: parseFloat(formData.get('value') as string),
                notes: (formData.get('notes') as string) || undefined,
              });
              (e.target as HTMLFormElement).reset();
            }}
          >
            <div className="text-sm font-medium text-gray-300">Log a Value Update</div>
            <div className="grid grid-cols-2 gap-3">
              <Input name="date" type="date" label="Date" defaultValue={new Date().toISOString().split('T')[0]} required />
              <Input name="value" type="number" step="0.01" label="New Value" required />
            </div>
            <Input name="notes" label="Notes (optional)" placeholder="e.g., appraisal, damage" />
            <Button type="submit" variant="success" disabled={addValueEventMutation.isPending}>
              {addValueEventMutation.isPending ? 'Logging...' : 'Log Value Update'}
            </Button>
          </form>

          {valueEventsData.length > 0 && (
            <div className="border-t border-gray-700 pt-4">
              <h3 className="text-sm font-medium text-gray-300 mb-2">Logged Value Updates</h3>
              <div className="border border-gray-700 rounded-lg overflow-hidden">
                <table className="w-full text-sm">
                  <thead className="bg-gray-700">
                    <tr>
                      <th className="text-left p-2">Date</th>
                      <th className="text-right p-2">Value</th>
                      <th className="text-left p-2">Notes</th>
                      <th className="text-center p-2"></th>
                    </tr>
                  </thead>
                  <tbody>
                    {valueEventsData.map((ev) => (
                      <tr key={ev.id} className="border-t border-gray-700">
                        <td className="p-2">{formatDate(ev.date)}</td>
                        <td className="p-2 text-right font-medium">{formatMoney(ev.value)}</td>
                        <td className="p-2 text-gray-400">{ev.notes || '-'}</td>
                        <td className="p-2 text-center whitespace-nowrap">
                          <button
                            className="p-1 hover:bg-gray-600 rounded mr-1"
                            onClick={() => setEditValueEvent(ev)}
                            title="Edit"
                          >
                            <Edit2 size={14} />
                          </button>
                          <button
                            className="p-1 hover:bg-red-600 rounded"
                            onClick={() => deleteValueEventMutation.mutate(ev.id)}
                            title="Delete"
                          >
                            <Trash2 size={14} />
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
          </>
          )}

          {historyTab === 'expenses' && (
          <>
            <div className="flex justify-between items-center">
              <h3 className="text-sm font-medium text-gray-300">Logged Costs</h3>
              <div className="text-sm text-gray-400">
                Total: <span className="text-white font-semibold">{formatMoney(totalExpenses)}</span>
              </div>
            </div>
            {expensesData.length > 0 ? (
              <div className="border border-gray-700 rounded-lg overflow-hidden">
                <table className="w-full text-sm">
                  <thead className="bg-gray-700">
                    <tr>
                      <th className="text-left p-2">Date</th>
                      <th className="text-left p-2">Category</th>
                      <th className="text-left p-2">Notes</th>
                      <th className="text-right p-2">Amount</th>
                      <th className="text-center p-2"></th>
                    </tr>
                  </thead>
                  <tbody>
                    {expensesData.map((e) => (
                      <tr key={e.id} className="border-t border-gray-700">
                        <td className="p-2">{formatDate(e.date)}</td>
                        <td className="p-2 text-gray-400">{e.category}</td>
                        <td className="p-2 text-gray-400">{e.notes || '-'}</td>
                        <td className="p-2 text-right font-medium">{formatMoney(e.amount)}</td>
                        <td className="p-2 text-center">
                          <button
                            className="p-1 hover:bg-red-600 rounded"
                            onClick={() => deleteExpenseMutation.mutate(e.id)}
                            title="Delete"
                          >
                            <Trash2 size={14} />
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="text-gray-400 text-sm">No costs logged for this asset yet.</p>
            )}

            <form
              className="border-t border-gray-700 pt-4 space-y-3"
              onSubmit={(e) => {
                e.preventDefault();
                if (!historyAsset) return;
                const formData = new FormData(e.currentTarget);
                addExpenseMutation.mutate({
                  id: historyAsset.id,
                  date: formData.get('date') as string,
                  category: formData.get('category') as string,
                  amount: parseFloat(formData.get('amount') as string),
                  notes: (formData.get('notes') as string) || undefined,
                });
                (e.target as HTMLFormElement).reset();
              }}
            >
              <div className="text-sm font-medium text-gray-300">Log a Cost</div>
              <div className="grid grid-cols-3 gap-3">
                <Input name="date" type="date" label="Date" defaultValue={new Date().toISOString().split('T')[0]} required />
                <Select name="category" label="Category" options={EXPENSE_CATEGORIES} defaultValue="Maintenance" required />
                <Input name="amount" type="number" step="0.01" label="Amount" required />
              </div>
              <Input name="notes" label="Notes (optional)" placeholder="e.g., oil change, new tires" />
              <Button type="submit" variant="success" disabled={addExpenseMutation.isPending}>
                {addExpenseMutation.isPending ? 'Logging...' : 'Log Cost'}
              </Button>
            </form>
          </>
          )}
        </div>
      </Modal>

      {/* Edit Value Event Modal */}
      <Modal
        isOpen={!!editValueEvent}
        onClose={() => setEditValueEvent(null)}
        title="Edit Value Update"
        size="sm"
      >
        {editValueEvent && (
          <form
            className="space-y-3"
            onSubmit={(e) => {
              e.preventDefault();
              const formData = new FormData(e.currentTarget);
              updateValueEventMutation.mutate({
                id: editValueEvent.id,
                date: formData.get('date') as string,
                value: parseFloat(formData.get('value') as string),
                notes: (formData.get('notes') as string) || undefined,
              });
            }}
          >
            <div className="grid grid-cols-2 gap-3">
              <Input name="date" type="date" label="Date" defaultValue={editValueEvent.date} required />
              <Input name="value" type="number" step="0.01" label="Value" defaultValue={editValueEvent.value} required />
            </div>
            <Input name="notes" label="Notes (optional)" defaultValue={editValueEvent.notes ?? ''} />
            <div className="flex gap-2 pt-2">
              <Button type="submit" variant="success" className="flex-1" disabled={updateValueEventMutation.isPending}>
                {updateValueEventMutation.isPending ? 'Saving...' : 'Save Changes'}
              </Button>
              <Button type="button" variant="secondary" onClick={() => setEditValueEvent(null)}>
                Cancel
              </Button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
}
