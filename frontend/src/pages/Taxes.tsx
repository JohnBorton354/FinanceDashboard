import { useEffect, useMemo, useState } from 'react';
import { useQuery, useQueries, useMutation, useQueryClient } from '@tanstack/react-query';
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
} from 'recharts';
import { Plus, Trash2, Settings as SettingsIcon } from 'lucide-react';
import { api } from '../api/client';
import { Input } from '../components/Input';
import { Select } from '../components/Select';
import { Button } from '../components/Button';
import { Modal } from '../components/Modal';
import type {
  TaxJob,
  TaxYearSettings,
  TaxBracket,
  StateRateInfo,
  FederalTaxDetail,
  SocialSecurityDetail,
  MedicareDetail,
} from '../types';

const FILING_STATUSES = [
  { value: 'Single', label: 'Single' },
  { value: 'Married Filing Jointly', label: 'Married Filing Jointly' },
  { value: 'Married Filing Separately', label: 'Married Filing Separately' },
  { value: 'Head of Household', label: 'Head of Household' },
];

const US_STATES = [
  '', 'Alabama', 'Alaska', 'Arizona', 'Arkansas', 'California', 'Colorado', 'Connecticut',
  'Delaware', 'Florida', 'Georgia', 'Hawaii', 'Idaho', 'Illinois', 'Indiana', 'Iowa', 'Kansas',
  'Kentucky', 'Louisiana', 'Maine', 'Maryland', 'Massachusetts', 'Michigan', 'Minnesota',
  'Mississippi', 'Missouri', 'Montana', 'Nebraska', 'Nevada', 'New Hampshire', 'New Jersey',
  'New Mexico', 'New York', 'North Carolina', 'North Dakota', 'Ohio', 'Oklahoma', 'Oregon',
  'Pennsylvania', 'Rhode Island', 'South Carolina', 'South Dakota', 'Tennessee', 'Texas',
  'Utah', 'Vermont', 'Virginia', 'Washington', 'West Virginia', 'Wisconsin', 'Wyoming',
  'District of Columbia',
].map((s) => ({ value: s, label: s || 'None' }));

const DEFAULT_SETTINGS: TaxYearSettings = {
  filing_status: 'Single',
  dependents: 0,
  deduction_type: 'standard',
  other_credits: 0,
};

const EMPTY_JOB: Omit<TaxJob, 'id'> = {
  label: '',
  state: '',
  city: '',
  start_date: null,
  end_date: null,
  salary: 0,
  bonus: 0,
  other_income: 0,
  retirement_contrib: 0,
  hsa_contrib: 0,
  ira_contrib: 0,
  other_pretax: 0,
  mortgage_interest: 0,
  salt: 0,
  charitable: 0,
  medical: 0,
  other_itemized: 0,
};

function formatMoney(amount: number): string {
  return `$${amount.toLocaleString('en-US', { minimumFractionDigits: 0, maximumFractionDigits: 0 })}`;
}

function formatBracketRange(brackets: TaxBracket[]): { range: string; rate: string }[] {
  let prev = 0;
  return brackets.map((b) => {
    const row = {
      range: `${formatMoney(prev)} - ${b.limit === null ? '∞' : formatMoney(b.limit)}`,
      rate: `${(b.rate * 100).toFixed(1)}%`,
    };
    prev = b.limit ?? prev;
    return row;
  });
}

function StateRateDisplay({ info }: { info: StateRateInfo }) {
  if (info.flat_rate !== null) {
    return <span>{(info.flat_rate * 100).toFixed(2)}% flat</span>;
  }
  if (info.brackets.length === 0) {
    return <span>No state tax</span>;
  }
  return (
    <div className="space-y-0.5">
      {formatBracketRange(info.brackets).map((row, i) => (
        <div key={i} className="flex justify-between gap-4 text-xs">
          <span className="text-gray-400">{row.range}</span>
          <span>{row.rate}</span>
        </div>
      ))}
    </div>
  );
}

function HoverTooltip({ children, tooltip }: { children: React.ReactNode; tooltip: React.ReactNode }) {
  return (
    <div className="relative group/tip cursor-help">
      {children}
      <div className="invisible opacity-0 group-hover/tip:visible group-hover/tip:opacity-100 transition-opacity absolute z-20 left-0 top-full mt-1 w-72 bg-gray-900 border border-gray-600 rounded-lg p-3 shadow-xl text-xs">
        {tooltip}
      </div>
    </div>
  );
}

function FederalTaxTooltip({ detail }: { detail: FederalTaxDetail }) {
  return (
    <div className="space-y-1">
      <div className="font-semibold text-gray-200 mb-1">Federal Tax Brackets</div>
      {detail.brackets.map((b, i) => (
        <div key={i} className="flex justify-between gap-3">
          <span className="text-gray-400">
            {formatMoney(b.bracket_start)}-{b.bracket_end === null ? '∞' : formatMoney(b.bracket_end)} @ {(b.rate * 100).toFixed(0)}%
          </span>
          <span>{formatMoney(b.taxed_amount)} × {(b.rate * 100).toFixed(0)}% = {formatMoney(b.tax)}</span>
        </div>
      ))}
      {detail.bonus && (
        <>
          <div className="font-semibold text-gray-200 mt-2 pt-1 border-t border-gray-700">Bonus (supplemental rate)</div>
          <div className="flex justify-between gap-3">
            <span className="text-gray-400">{formatMoney(detail.bonus.amount_under_1m)} × 22%</span>
            <span>{formatMoney(detail.bonus.tax_under_1m)}</span>
          </div>
          {detail.bonus.amount_over_1m > 0 && (
            <div className="flex justify-between gap-3">
              <span className="text-gray-400">{formatMoney(detail.bonus.amount_over_1m)} × 37%</span>
              <span>{formatMoney(detail.bonus.tax_over_1m)}</span>
            </div>
          )}
        </>
      )}
      {detail.credits > 0 && (
        <div className="flex justify-between gap-3 mt-2 pt-1 border-t border-gray-700">
          <span className="text-gray-400">− Credits</span>
          <span>−{formatMoney(detail.credits)}</span>
        </div>
      )}
    </div>
  );
}

function RateTooltip({ detail }: { detail: SocialSecurityDetail }) {
  return (
    <div className="flex justify-between gap-3">
      <span className="text-gray-400">
        {formatMoney(detail.taxable_amount)}{detail.capped ? ` (capped at ${formatMoney(detail.wage_base)})` : ''} × {(detail.rate * 100).toFixed(1)}%
      </span>
      <span>{formatMoney(detail.tax)}</span>
    </div>
  );
}

function MedicareTooltip({ detail }: { detail: MedicareDetail }) {
  return (
    <div className="space-y-1">
      <div className="flex justify-between gap-3">
        <span className="text-gray-400">{formatMoney(detail.taxable_amount)} × {(detail.rate * 100).toFixed(2)}%</span>
        <span>{formatMoney(detail.tax)}</span>
      </div>
      {detail.additional && (
        <div className="flex justify-between gap-3">
          <span className="text-gray-400">
            +{formatMoney(detail.additional.amount_over_threshold)} over {formatMoney(detail.additional.threshold)} × {(detail.additional.rate * 100).toFixed(1)}%
          </span>
          <span>{formatMoney(detail.additional.tax)}</span>
        </div>
      )}
    </div>
  );
}

type ViewMode = 'calculator' | 'history';

export default function Taxes() {
  const queryClient = useQueryClient();
  const [viewMode, setViewMode] = useState<ViewMode>('calculator');
  const [selectedYear, setSelectedYear] = useState(new Date().getFullYear());

  const [showSettingsModal, setShowSettingsModal] = useState(false);
  const [settingsForm, setSettingsForm] = useState<TaxYearSettings>(DEFAULT_SETTINGS);

  const [showJobModal, setShowJobModal] = useState(false);
  const [editingJob, setEditingJob] = useState<TaxJob | null>(null);
  const [jobForm, setJobForm] = useState<Omit<TaxJob, 'id'>>(EMPTY_JOB);

  const { data: yearsData } = useQuery({ queryKey: ['tax-years'], queryFn: api.tax.listYears });
  const years = yearsData?.years ?? [];

  const yearOptions = useMemo(() => {
    const currentCalendarYear = new Date().getFullYear();
    const nearbyRange = Array.from({ length: 6 }, (_, i) => currentCalendarYear - 3 + i);
    const all = Array.from(new Set([...years, ...nearbyRange])).sort((a, b) => b - a);
    return all.map((y) => ({ value: String(y), label: String(y) }));
  }, [years]);

  const { data: yearDetail } = useQuery({
    queryKey: ['tax-year', selectedYear],
    queryFn: () => api.tax.getYear(selectedYear),
  });

  useEffect(() => {
    if (yearDetail?.settings) setSettingsForm(yearDetail.settings);
  }, [yearDetail?.settings, selectedYear]);

  const jobs = yearDetail?.jobs ?? [];
  const calc = yearDetail?.calculation;
  const federalBrackets = yearDetail?.federal_brackets ?? [];

  const invalidateYear = () => {
    queryClient.invalidateQueries({ queryKey: ['tax-year', selectedYear] });
    queryClient.invalidateQueries({ queryKey: ['tax-years'] });
  };

  const saveSettingsMutation = useMutation({
    mutationFn: (settings: TaxYearSettings) => api.tax.saveYearSettings(selectedYear, settings),
    onSuccess: () => {
      invalidateYear();
      setShowSettingsModal(false);
    },
  });

  const saveJobMutation = useMutation({
    mutationFn: (job: Omit<TaxJob, 'id'>) =>
      editingJob ? api.tax.updateJob(selectedYear, editingJob.id, job) : api.tax.createJob(selectedYear, job),
    onSuccess: () => {
      invalidateYear();
      setShowJobModal(false);
      setEditingJob(null);
      setJobForm(EMPTY_JOB);
    },
  });

  const deleteJobMutation = useMutation({
    mutationFn: (jobId: number) => api.tax.deleteJob(selectedYear, jobId),
    onSuccess: () => {
      invalidateYear();
      setShowJobModal(false);
      setEditingJob(null);
    },
  });

  const deleteYearMutation = useMutation({
    mutationFn: (year: number) => api.tax.deleteYear(year),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['tax-years'] }),
  });

  // Tax History: fetch every known year's combined calculation for the overview table/chart
  const historyResults = useQueries({
    queries: years.map((year) => ({
      queryKey: ['tax-year', year],
      queryFn: () => api.tax.getYear(year),
    })),
  });
  const historyRows = historyResults
    .map((r) => r.data)
    .filter((d): d is NonNullable<typeof d> => !!d)
    .sort((a, b) => b.calculation.year - a.calculation.year);

  const openAddJob = () => {
    setEditingJob(null);
    setJobForm({ ...EMPTY_JOB, start_date: `${selectedYear}-01-01`, end_date: `${selectedYear}-12-31` });
    setShowJobModal(true);
  };

  const openJobDetails = (job: TaxJob) => {
    setEditingJob(job);
    setJobForm({ ...job });
    setShowJobModal(true);
  };

  const editingJobBreakdown = editingJob ? calc?.jobs.find((j) => j.id === editingJob.id) : undefined;

  const retirementHsaTotal = jobs.reduce((sum, j) => sum + j.retirement_contrib + j.hsa_contrib, 0);
  const otherPretaxTotal = jobs.reduce((sum, j) => sum + j.ira_contrib + j.other_pretax, 0);

  const chartData = calc
    ? [
        { name: 'Federal Tax', value: calc.federal_tax, color: '#4a90e2' },
        { name: 'State Tax', value: calc.state_tax, color: '#6bcf7f' },
        { name: 'City Tax', value: calc.city_tax, color: '#9b59b6' },
        { name: 'Social Security', value: calc.social_security, color: '#ffd93d' },
        { name: 'Medicare', value: calc.medicare, color: '#ff6b6b' },
      ].filter((d) => d.value > 0)
    : [];

  const settingsSummary = `${settingsForm.filing_status} · ${settingsForm.dependents} dependent${settingsForm.dependents === 1 ? '' : 's'} · ${settingsForm.deduction_type === 'itemized' ? 'Itemized' : 'Standard'} deduction`;

  return (
    <div className="p-6 space-y-6">
      <div className="flex justify-between items-center">
        <h1 className="text-2xl font-bold">Taxes</h1>
        <Select
          value={String(selectedYear)}
          onChange={(e) => setSelectedYear(parseInt(e.target.value, 10))}
          options={yearOptions}
          className="w-28"
        />
      </div>

      <div className="flex gap-2 border-b border-gray-700 pb-2">
        <button
          className={`px-4 py-2 rounded-t font-medium ${viewMode === 'calculator' ? 'bg-gray-700 text-white' : 'text-gray-400 hover:text-white'}`}
          onClick={() => setViewMode('calculator')}
        >
          Tax Calculator
        </button>
        <button
          className={`px-4 py-2 rounded-t font-medium ${viewMode === 'history' ? 'bg-gray-700 text-white' : 'text-gray-400 hover:text-white'}`}
          onClick={() => setViewMode('history')}
        >
          Tax History
        </button>
      </div>

      {viewMode === 'calculator' && (
        <div className="space-y-4">
          {/* Compact settings bar */}
          <div className="bg-gray-800 rounded-lg px-4 py-3 border border-gray-700 flex justify-between items-center">
            <span className="text-sm text-gray-300">{settingsSummary}</span>
            <Button variant="secondary" size="sm" onClick={() => setShowSettingsModal(true)}>
              <SettingsIcon size={14} className="mr-1" />
              Edit Settings
            </Button>
          </div>

          {/* Jobs strip */}
          <div className="flex gap-3 overflow-x-auto pb-1">
            {jobs.map((job) => (
              <button
                key={job.id}
                onClick={() => openJobDetails(job)}
                className="flex-shrink-0 w-48 text-left bg-gray-800 hover:bg-gray-700 rounded-lg p-3 border border-gray-700 transition-colors"
              >
                <div className="font-medium truncate">{job.label || 'Untitled job'}</div>
                <div className="text-xs text-gray-400 mt-1">{job.state || 'No state'}{job.city ? `, ${job.city}` : ''}</div>
                <div className="text-sm text-green-400 mt-1">{formatMoney(job.salary + job.bonus + job.other_income)}</div>
              </button>
            ))}
            <button
              onClick={openAddJob}
              className="flex-shrink-0 w-48 flex flex-col items-center justify-center gap-1 border-2 border-dashed border-gray-600 hover:border-primary rounded-lg p-3 text-gray-400 hover:text-white transition-colors"
            >
              <Plus size={20} />
              <span className="text-sm">Add Job</span>
            </button>
          </div>

          {/* Annual results - majority of the screen */}
          <div className="grid grid-cols-3 gap-6">
            <div className="space-y-4">
              <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
                <h2 className="text-lg font-semibold mb-4">Combined Summary</h2>
                <div className="space-y-2">
                  <div className="flex justify-between">
                    <span className="text-gray-400">Gross Income</span>
                    <span className="font-semibold">{formatMoney(calc?.gross_income ?? 0)}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-gray-400">AGI</span>
                    <span className="font-semibold">{formatMoney(calc?.agi ?? 0)}</span>
                  </div>
                  <div className="flex justify-between border-t border-gray-700 pt-2">
                    <span className="text-gray-400">Taxable Income</span>
                    <span className="font-semibold">{formatMoney(calc?.taxable_income ?? 0)}</span>
                  </div>
                </div>
              </div>

              <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
                <h2 className="text-lg font-semibold mb-4">Federal Brackets ({settingsForm.filing_status})</h2>
                <div className="space-y-1">
                  {formatBracketRange(federalBrackets).map((row, i) => (
                    <div key={i} className="flex justify-between text-sm">
                      <span className="text-gray-400">{row.range}</span>
                      <span>{row.rate}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            <div className="space-y-4">
              <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
                <h2 className="text-lg font-semibold mb-4">Tax Breakdown</h2>
                <div className="space-y-2">
                  <HoverTooltip
                    tooltip={calc && <FederalTaxTooltip detail={calc.federal_tax_detail} />}
                  >
                    <div className="flex justify-between">
                      <span className="text-gray-400 underline decoration-dotted">Federal Tax</span>
                      <span className="font-semibold text-red-400">{formatMoney(calc?.federal_tax ?? 0)}</span>
                    </div>
                  </HoverTooltip>
                  <div className="flex justify-between">
                    <span className="text-gray-400">State Tax</span>
                    <span className="font-semibold text-red-400">{formatMoney(calc?.state_tax ?? 0)}</span>
                  </div>
                  {!!calc?.city_tax && (
                    <div className="flex justify-between">
                      <span className="text-gray-400">City Tax</span>
                      <span className="font-semibold text-red-400">{formatMoney(calc.city_tax)}</span>
                    </div>
                  )}
                  <HoverTooltip
                    tooltip={calc && <RateTooltip detail={calc.social_security_detail} />}
                  >
                    <div className="flex justify-between">
                      <span className="text-gray-400 underline decoration-dotted">Social Security</span>
                      <span className="font-semibold text-red-400">{formatMoney(calc?.social_security ?? 0)}</span>
                    </div>
                  </HoverTooltip>
                  <HoverTooltip
                    tooltip={calc && <MedicareTooltip detail={calc.medicare_detail} />}
                  >
                    <div className="flex justify-between">
                      <span className="text-gray-400 underline decoration-dotted">Medicare</span>
                      <span className="font-semibold text-red-400">{formatMoney(calc?.medicare ?? 0)}</span>
                    </div>
                  </HoverTooltip>
                  <div className="flex justify-between border-t border-gray-700 pt-2">
                    <span className="text-gray-400 font-semibold">Total Tax</span>
                    <span className="font-bold text-red-400">{formatMoney(calc?.total_tax ?? 0)}</span>
                  </div>
                </div>
              </div>

              <div className="bg-green-900/30 rounded-lg p-4 border border-green-700">
                <h2 className="text-lg font-semibold mb-4 text-green-400">Take Home</h2>
                <div className="space-y-1 text-sm mb-3 pb-3 border-b border-green-800">
                  <div className="flex justify-between">
                    <span className="text-gray-300">Gross Income</span>
                    <span>{formatMoney(calc?.gross_income ?? 0)}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-gray-300">− Other Pre-Tax (IRA + other)</span>
                    <span className="text-red-300">−{formatMoney(otherPretaxTotal)}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-gray-300">− Retirement + HSA</span>
                    <span className="text-red-300">−{formatMoney(retirementHsaTotal)}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-gray-300">− Total Tax</span>
                    <span className="text-red-300">−{formatMoney(calc?.total_tax ?? 0)}</span>
                  </div>
                </div>
                <div className="space-y-2">
                  <div className="flex justify-between">
                    <span className="text-gray-300">Annual</span>
                    <span className="font-bold text-2xl text-green-400">{formatMoney(calc?.take_home ?? 0)}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-gray-300">Monthly</span>
                    <span className="font-semibold text-green-400">{formatMoney((calc?.take_home ?? 0) / 12)}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-gray-300">Effective Tax Rate</span>
                    <span className="font-semibold">{(calc?.effective_rate ?? 0).toFixed(2)}%</span>
                  </div>
                </div>
              </div>
            </div>

            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
              <h2 className="text-lg font-semibold mb-4">Tax Distribution</h2>
              <ResponsiveContainer width="100%" height={240}>
                <BarChart data={chartData} layout="vertical">
                  <XAxis type="number" hide />
                  <YAxis type="category" dataKey="name" stroke="#888" tick={{ fill: '#888', fontSize: 12 }} width={100} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                    formatter={(value: number) => [formatMoney(value), 'Amount']}
                  />
                  <Bar dataKey="value" radius={[0, 4, 4, 0]}>
                    {chartData.map((entry, index) => (
                      <Cell key={index} fill={entry.color} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}

      {viewMode === 'history' && (
        <>
          {historyRows.length > 0 && (
            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
              <h2 className="text-lg font-semibold mb-4">Income & Taxes Over Time</h2>
              <ResponsiveContainer width="100%" height={300}>
                <LineChart data={historyRows.map((r) => r.calculation).slice().reverse()}>
                  <XAxis dataKey="year" stroke="#888" />
                  <YAxis stroke="#888" tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                    formatter={(value: number) => [formatMoney(value)]}
                  />
                  <Legend />
                  <Line type="monotone" dataKey="gross_income" name="Gross Income" stroke="#4a90e2" strokeWidth={2} />
                  <Line type="monotone" dataKey="take_home" name="Take Home" stroke="#6bcf7f" strokeWidth={2} />
                  <Line type="monotone" dataKey="total_tax" name="Total Tax" stroke="#ff6b6b" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}

          <div className="bg-gray-800 rounded-lg border border-gray-700 overflow-hidden">
            <table className="w-full">
              <thead className="bg-gray-700">
                <tr>
                  <th className="text-left p-3">Year</th>
                  <th className="text-right p-3">Jobs</th>
                  <th className="text-right p-3">Gross Income</th>
                  <th className="text-right p-3">Total Tax</th>
                  <th className="text-right p-3">Take Home</th>
                  <th className="text-right p-3">Eff. Rate</th>
                  <th className="text-center p-3">Actions</th>
                </tr>
              </thead>
              <tbody>
                {historyRows.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="p-4 text-center text-gray-400">
                      No tax years yet. Use "Tax Calculator" to add one.
                    </td>
                  </tr>
                ) : (
                  historyRows.map(({ calculation }) => (
                    <tr key={calculation.year} className="border-t border-gray-700 hover:bg-gray-700/50">
                      <td className="p-3 font-semibold">{calculation.year}</td>
                      <td className="p-3 text-right">{calculation.jobs.length}</td>
                      <td className="p-3 text-right">{formatMoney(calculation.gross_income)}</td>
                      <td className="p-3 text-right text-red-400">{formatMoney(calculation.total_tax)}</td>
                      <td className="p-3 text-right text-green-400 font-semibold">{formatMoney(calculation.take_home)}</td>
                      <td className="p-3 text-right">{calculation.effective_rate.toFixed(1)}%</td>
                      <td className="p-3 text-center">
                        <button
                          className="px-2 py-1 text-xs bg-gray-600 hover:bg-gray-500 rounded mr-1"
                          onClick={() => { setSelectedYear(calculation.year); setViewMode('calculator'); }}
                        >
                          View
                        </button>
                        <button
                          className="p-1 hover:bg-red-600 rounded"
                          onClick={() => deleteYearMutation.mutate(calculation.year)}
                        >
                          <Trash2 size={14} />
                        </button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </>
      )}

      {/* Settings popup */}
      <Modal
        isOpen={showSettingsModal}
        onClose={() => setShowSettingsModal(false)}
        title={`${selectedYear} Settings`}
      >
        <div className="space-y-3">
          <Select
            label="Filing Status"
            value={settingsForm.filing_status}
            onChange={(e) => setSettingsForm((s) => ({ ...s, filing_status: e.target.value }))}
            options={FILING_STATUSES}
          />
          <Input
            label="Dependents (children under 17)"
            type="number"
            value={settingsForm.dependents}
            onChange={(e) => setSettingsForm((s) => ({ ...s, dependents: parseInt(e.target.value) || 0 }))}
          />
          <div>
            <label className="block text-sm text-gray-300 mb-1">Deduction</label>
            <div className="flex gap-4 text-sm">
              <label className="flex items-center gap-1">
                <input
                  type="radio"
                  checked={settingsForm.deduction_type === 'standard'}
                  onChange={() => setSettingsForm((s) => ({ ...s, deduction_type: 'standard' }))}
                />
                Standard
              </label>
              <label className="flex items-center gap-1">
                <input
                  type="radio"
                  checked={settingsForm.deduction_type === 'itemized'}
                  onChange={() => setSettingsForm((s) => ({ ...s, deduction_type: 'itemized' }))}
                />
                Itemized
              </label>
            </div>
            {settingsForm.deduction_type === 'itemized' && (
              <p className="text-xs text-gray-400 mt-1">
                Enter each job's mortgage interest, SALT, charitable, medical, and other itemized
                amounts on that job's card - they're summed automatically for the year.
              </p>
            )}
          </div>
          <Input
            label="Other Tax Credits"
            type="number"
            value={settingsForm.other_credits}
            onChange={(e) => setSettingsForm((s) => ({ ...s, other_credits: parseFloat(e.target.value) || 0 }))}
          />
          <Button className="w-full" onClick={() => saveSettingsMutation.mutate(settingsForm)}>
            Save Settings
          </Button>
        </div>
      </Modal>

      {/* Add/Edit/View Job popup */}
      <Modal
        isOpen={showJobModal}
        onClose={() => { setShowJobModal(false); setEditingJob(null); }}
        title={editingJob ? `${editingJob.label || 'Job'}` : `Add Job for ${selectedYear}`}
        size="lg"
      >
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <Input
              label="Label (e.g. employer name)"
              value={jobForm.label}
              onChange={(e) => setJobForm((f) => ({ ...f, label: e.target.value }))}
            />
            <Select
              label="State"
              value={jobForm.state}
              onChange={(e) => setJobForm((f) => ({ ...f, state: e.target.value }))}
              options={US_STATES}
            />
          </div>
          <Input
            label="City/Locality (optional)"
            value={jobForm.city}
            onChange={(e) => setJobForm((f) => ({ ...f, city: e.target.value }))}
          />
          <div className="grid grid-cols-2 gap-4">
            <Input
              label="Start Date"
              type="date"
              value={jobForm.start_date ?? ''}
              onChange={(e) => setJobForm((f) => ({ ...f, start_date: e.target.value || null }))}
            />
            <Input
              label="End Date"
              type="date"
              value={jobForm.end_date ?? ''}
              onChange={(e) => setJobForm((f) => ({ ...f, end_date: e.target.value || null }))}
            />
          </div>
          <div className="grid grid-cols-3 gap-4">
            <Input
              label="Salary"
              type="number"
              value={jobForm.salary}
              onChange={(e) => setJobForm((f) => ({ ...f, salary: parseFloat(e.target.value) || 0 }))}
            />
            <Input
              label="Bonus"
              type="number"
              value={jobForm.bonus}
              onChange={(e) => setJobForm((f) => ({ ...f, bonus: parseFloat(e.target.value) || 0 }))}
            />
            <Input
              label="Other Income"
              type="number"
              value={jobForm.other_income}
              onChange={(e) => setJobForm((f) => ({ ...f, other_income: parseFloat(e.target.value) || 0 }))}
            />
          </div>

          <div className="border-t border-gray-700 pt-3">
            <h3 className="font-semibold text-sm mb-2">Pre-Tax Deductions</h3>
            <div className="grid grid-cols-2 gap-4">
              <Input
                label="401(k)/403(b) Contributions"
                type="number"
                value={jobForm.retirement_contrib}
                onChange={(e) => setJobForm((f) => ({ ...f, retirement_contrib: parseFloat(e.target.value) || 0 }))}
              />
              <Input
                label="HSA Contributions"
                type="number"
                value={jobForm.hsa_contrib}
                onChange={(e) => setJobForm((f) => ({ ...f, hsa_contrib: parseFloat(e.target.value) || 0 }))}
              />
              <Input
                label="Traditional IRA Contributions"
                type="number"
                value={jobForm.ira_contrib}
                onChange={(e) => setJobForm((f) => ({ ...f, ira_contrib: parseFloat(e.target.value) || 0 }))}
              />
              <Input
                label="Other Pre-Tax Deductions"
                type="number"
                value={jobForm.other_pretax}
                onChange={(e) => setJobForm((f) => ({ ...f, other_pretax: parseFloat(e.target.value) || 0 }))}
              />
            </div>
          </div>

          {settingsForm.deduction_type === 'itemized' && (
            <div className="border-t border-gray-700 pt-3">
              <h3 className="font-semibold text-sm mb-2">Itemized Deductions (this job's share)</h3>
              <div className="grid grid-cols-2 gap-4">
                <Input
                  label="Mortgage Interest"
                  type="number"
                  value={jobForm.mortgage_interest}
                  onChange={(e) => setJobForm((f) => ({ ...f, mortgage_interest: parseFloat(e.target.value) || 0 }))}
                />
                <Input
                  label="State/Local Taxes (SALT)"
                  type="number"
                  value={jobForm.salt}
                  onChange={(e) => setJobForm((f) => ({ ...f, salt: parseFloat(e.target.value) || 0 }))}
                />
                <Input
                  label="Charitable Donations"
                  type="number"
                  value={jobForm.charitable}
                  onChange={(e) => setJobForm((f) => ({ ...f, charitable: parseFloat(e.target.value) || 0 }))}
                />
                <Input
                  label="Medical Expenses"
                  type="number"
                  value={jobForm.medical}
                  onChange={(e) => setJobForm((f) => ({ ...f, medical: parseFloat(e.target.value) || 0 }))}
                />
                <Input
                  label="Other Itemized"
                  type="number"
                  value={jobForm.other_itemized}
                  onChange={(e) => setJobForm((f) => ({ ...f, other_itemized: parseFloat(e.target.value) || 0 }))}
                />
              </div>
              <p className="text-xs text-gray-400 mt-1">
                Combined across all jobs this year, with the $10k SALT cap and the 7.5%-of-AGI
                medical threshold applied once to the total - not per job.
              </p>
            </div>
          )}

          {editingJob && editingJobBreakdown && (
            <div className="border-t border-gray-700 pt-3 bg-gray-700/30 -mx-1 px-1 rounded">
              <h3 className="font-semibold text-sm mb-2">Computed for {selectedYear}</h3>
              <div className="space-y-1 text-sm mb-3">
                <div className="flex justify-between">
                  <span className="text-gray-400">Gross</span>
                  <span>{formatMoney(editingJobBreakdown.gross_income)}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-400">Federal + FICA share</span>
                  <span>{formatMoney(editingJobBreakdown.allocated_federal_fica)}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-400">State / City tax</span>
                  <span>{formatMoney(editingJobBreakdown.state_tax + editingJobBreakdown.city_tax)}</span>
                </div>
                <div className="flex justify-between font-semibold text-green-400">
                  <span>Take Home</span>
                  <span>{formatMoney(editingJobBreakdown.take_home)}</span>
                </div>
              </div>
              <h4 className="text-xs font-semibold text-gray-400 mb-1">State Rate ({editingJob.state || 'none'})</h4>
              <StateRateDisplay info={editingJobBreakdown.state_rate} />
            </div>
          )}

          <div className="flex gap-2 pt-2">
            <Button className="flex-1" onClick={() => saveJobMutation.mutate(jobForm)}>
              {editingJob ? 'Save Changes' : 'Add Job'}
            </Button>
            {editingJob && (
              <Button variant="danger" onClick={() => deleteJobMutation.mutate(editingJob.id)}>
                <Trash2 size={16} />
              </Button>
            )}
            <Button variant="secondary" onClick={() => { setShowJobModal(false); setEditingJob(null); }}>
              Cancel
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
