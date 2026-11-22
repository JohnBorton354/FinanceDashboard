import { useEffect, useMemo, useState } from 'react';
import { useQuery, useQueries, useMutation, useQueryClient, keepPreviousData } from '@tanstack/react-query';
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
  AreaChart,
  Area,
} from 'recharts';
import { Plus, Trash2, Settings as SettingsIcon } from 'lucide-react';
import { api } from '../api/client';
import { useDebouncedValue } from '../hooks/useDebouncedValue';
import { Input } from '../components/Input';
import { Select } from '../components/Select';
import { Button } from '../components/Button';
import { Modal } from '../components/Modal';
import { parseLocalDate, formatDate } from '../utils/date';
import type {
  TaxJob,
  TaxYearSettings,
  TaxBracket,
  StateRateInfo,
  FederalTaxDetail,
  SocialSecurityDetail,
  MedicareDetail,
  TaxCalculation,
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
  retirement_pct_traditional: 0,
  retirement_pct_roth: 0,
  employer_match_pct: 0,
  hsa_contrib: 0,
  ira_contrib: 0,
  other_pretax: 0,
  mortgage_interest: 0,
  salt: 0,
  charitable: 0,
  medical: 0,
  other_itemized: 0,
  federal_withholding: 0,
  state_withholding: 0,
  hsa_employer_contrib: 0,
};

function formatMoney(amount: number): string {
  return `$${amount.toLocaleString('en-US', { minimumFractionDigits: 0, maximumFractionDigits: 0 })}`;
}

// Weekday (Mon-Fri) count between two dates, inclusive of both endpoints -
// doesn't account for holidays, just a standard business-day count. Used to
// prorate an annual salary rate down to what a job's own start/end date
// range actually earned.
function countWorkdays(startStr: string, endStr: string): number {
  const start = parseLocalDate(startStr);
  const end = parseLocalDate(endStr);
  if (start > end) return 0;
  let count = 0;
  const d = new Date(start);
  while (d <= end) {
    const day = d.getDay();
    if (day !== 0 && day !== 6) count++;
    d.setDate(d.getDate() + 1);
  }
  return count;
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

function JobScenarioForm({
  job,
  onChange,
  stateRate,
  deferralLimit,
}: {
  job: Omit<TaxJob, 'id'>;
  onChange: React.Dispatch<React.SetStateAction<Omit<TaxJob, 'id'>>>;
  stateRate?: StateRateInfo;
  deferralLimit?: number;
}) {
  const contributionTotal = (job.salary * (job.retirement_pct_traditional + job.retirement_pct_roth)) / 100;
  const overLimit = !!deferralLimit && contributionTotal > deferralLimit;
  return (
    <div className="space-y-3">
      <Input label="Label" value={job.label} onChange={(e) => onChange((f) => ({ ...f, label: e.target.value }))} />
      <div className="grid grid-cols-2 gap-3">
        <Select label="State" value={job.state} onChange={(e) => onChange((f) => ({ ...f, state: e.target.value }))} options={US_STATES} />
        <Input label="City (optional)" value={job.city} onChange={(e) => onChange((f) => ({ ...f, city: e.target.value }))} />
      </div>
      {stateRate && (
        <div className="text-xs bg-gray-700/30 rounded p-2">
          <span className="text-gray-400">State tax rate ({job.state || 'none'}): </span>
          <StateRateDisplay info={stateRate} />
        </div>
      )}
      <div className="grid grid-cols-2 gap-3">
        <Input label="Salary" type="number" value={job.salary} onChange={(e) => onChange((f) => ({ ...f, salary: parseFloat(e.target.value) || 0 }))} />
        <Input label="Bonus" type="number" value={job.bonus} onChange={(e) => onChange((f) => ({ ...f, bonus: parseFloat(e.target.value) || 0 }))} />
      </div>
      <div className="grid grid-cols-2 gap-3">
        <Input
          label="Traditional 401(k) %"
          type="number"
          step="0.1"
          value={job.retirement_pct_traditional}
          onChange={(e) => onChange((f) => ({ ...f, retirement_pct_traditional: parseFloat(e.target.value) || 0 }))}
        />
        <Input
          label="Roth 401(k) %"
          type="number"
          step="0.1"
          value={job.retirement_pct_roth}
          onChange={(e) => onChange((f) => ({ ...f, retirement_pct_roth: parseFloat(e.target.value) || 0 }))}
        />
      </div>
      {!!deferralLimit && (
        <p className={`text-xs ${overLimit ? 'text-red-400 font-medium' : 'text-gray-500'}`}>
          {formatMoney(contributionTotal)} of {formatMoney(deferralLimit)} employee deferral limit
          (traditional + roth combined){overLimit ? ' - exceeds the limit' : ''}
        </p>
      )}
      <Input
        label="Employer Match %"
        type="number"
        step="0.1"
        value={job.employer_match_pct}
        onChange={(e) => onChange((f) => ({ ...f, employer_match_pct: parseFloat(e.target.value) || 0 }))}
      />
      <div className="grid grid-cols-2 gap-3">
        <Input label="My HSA" type="number" value={job.hsa_contrib} onChange={(e) => onChange((f) => ({ ...f, hsa_contrib: parseFloat(e.target.value) || 0 }))} />
        <Input label="Employer HSA" type="number" value={job.hsa_employer_contrib} onChange={(e) => onChange((f) => ({ ...f, hsa_employer_contrib: parseFloat(e.target.value) || 0 }))} />
      </div>
      <div className="grid grid-cols-2 gap-3">
        <Input label="IRA Contribution" type="number" value={job.ira_contrib} onChange={(e) => onChange((f) => ({ ...f, ira_contrib: parseFloat(e.target.value) || 0 }))} />
        <Input label="Other Pre-Tax" type="number" value={job.other_pretax} onChange={(e) => onChange((f) => ({ ...f, other_pretax: parseFloat(e.target.value) || 0 }))} />
      </div>
    </div>
  );
}

type ViewMode = 'calculator' | 'history' | 'contributions' | 'compare' | 'rothVsTraditional';

export default function Taxes() {
  const queryClient = useQueryClient();
  const [viewMode, setViewMode] = useState<ViewMode>('calculator');
  const [selectedYear, setSelectedYear] = useState(new Date().getFullYear());

  const [showSettingsModal, setShowSettingsModal] = useState(false);
  const [settingsForm, setSettingsForm] = useState<TaxYearSettings>(DEFAULT_SETTINGS);

  const [showJobModal, setShowJobModal] = useState(false);
  const [editingJob, setEditingJob] = useState<TaxJob | null>(null);
  const [jobForm, setJobForm] = useState<Omit<TaxJob, 'id'>>(EMPTY_JOB);
  const [confirmDeleteJob, setConfirmDeleteJob] = useState(false);
  // Scratch input for the "prorate salary from an annual rate" helper below
  // the Salary field - never persisted itself, just used to compute a
  // suggested Salary value from the job's own date range.
  const [annualRateInput, setAnnualRateInput] = useState('');

  const pctDollars = (pct: number) => (jobForm.salary * pct) / 100;

  // Compare Jobs: two hypothetical job scenarios, evaluated statelessly via
  // /api/tax/calculate (never persisted as a real tax_jobs row) so comparing
  // offers doesn't pollute real tax history with scratch entries. Filing
  // status/dependents/credits are shared (they don't change based on which
  // job you take) and default from the currently-selected year's settings.
  const [compareSettings, setCompareSettings] = useState<TaxYearSettings>(DEFAULT_SETTINGS);
  const [jobA, setJobA] = useState<Omit<TaxJob, 'id'>>({ ...EMPTY_JOB, label: 'Job A' });
  const [jobB, setJobB] = useState<Omit<TaxJob, 'id'>>({ ...EMPTY_JOB, label: 'Job B' });

  // Roth vs Traditional: shift the real jobs' retirement split (traditional
  // vs Roth %) while holding every other number constant, to isolate the
  // tax effect of the split itself - and project the tax on an expected
  // retirement withdrawal under each approach.
  const [rothShiftPct, setRothShiftPct] = useState(50);
  const [withdrawalAmount, setWithdrawalAmount] = useState(60000);
  const [yearsUntilRetirement, setYearsUntilRetirement] = useState(25);
  const [withdrawalInflationRate, setWithdrawalInflationRate] = useState(2.5);
  const [withdrawalState, setWithdrawalState] = useState('');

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
    // Keep showing the previous year's numbers while the new one loads
    // instead of flashing every stat to blank/zero on each year switch.
    placeholderData: keepPreviousData,
  });

  useEffect(() => {
    if (yearDetail?.settings) setSettingsForm(yearDetail.settings);
  }, [yearDetail?.settings, selectedYear]);

  useEffect(() => {
    if (yearDetail?.settings) setCompareSettings(yearDetail.settings);
  }, [yearDetail?.settings, selectedYear]);

  // Default the slider to the real jobs' actual current split (so it starts
  // showing "no change") and the withdrawal state to the first real job's
  // state, re-syncing whenever the selected year's jobs load/change.
  useEffect(() => {
    const realJobs = yearDetail?.jobs ?? [];
    const totalPct = realJobs.reduce((s, j) => s + j.retirement_pct_traditional + j.retirement_pct_roth, 0);
    const rothPct = realJobs.reduce((s, j) => s + j.retirement_pct_roth, 0);
    setRothShiftPct(totalPct > 0 ? Math.round((rothPct / totalPct) * 100) : 50);
    setWithdrawalState(realJobs[0]?.state ?? '');
  }, [yearDetail?.jobs, selectedYear]);

  const jobs = yearDetail?.jobs ?? [];
  const calc = yearDetail?.calculation;
  const federalBrackets = yearDetail?.federal_brackets ?? [];
  // 401(k)/403(b) elective deferral limit for the selected year - Traditional
  // and Roth employee contributions share one combined cap (the IRS doesn't
  // give each its own limit), so this is checked against their sum, not
  // either one individually. Excludes employer match (separate, higher
  // limit) and the age-50+ catch-up allowance (not trackable - no DOB here).
  const retirementDeferralLimit = yearDetail?.retirement_deferral_limit ?? 0;
  const jobContributionTotal = pctDollars(jobForm.retirement_pct_traditional) + pctDollars(jobForm.retirement_pct_roth);
  const jobOverDeferralLimit = retirementDeferralLimit > 0 && jobContributionTotal > retirementDeferralLimit;

  // Debounced so typing in any Compare Jobs field doesn't fire a network
  // request - and flash the comparison table to empty while it's in
  // flight - on every single keystroke.
  const debouncedCompareSettings = useDebouncedValue(compareSettings, 400);
  const debouncedJobA = useDebouncedValue(jobA, 400);
  const debouncedJobB = useDebouncedValue(jobB, 400);

  const { data: resultA } = useQuery({
    queryKey: ['tax-compare', selectedYear, debouncedCompareSettings, debouncedJobA],
    queryFn: () => api.tax.calculateScenario(selectedYear, debouncedCompareSettings, [debouncedJobA]),
    placeholderData: keepPreviousData,
  });
  const { data: resultB } = useQuery({
    queryKey: ['tax-compare', selectedYear, debouncedCompareSettings, debouncedJobB],
    queryFn: () => api.tax.calculateScenario(selectedYear, debouncedCompareSettings, [debouncedJobB]),
    placeholderData: keepPreviousData,
  });
  const calcA = resultA?.calculation;
  const calcB = resultB?.calculation;
  // Federal brackets only depend on year + filing status, which are shared
  // between both scenarios, so either side's response works here.
  const compareFederalBrackets = resultA?.federal_brackets ?? [];

  // Roth vs Traditional - current year: redistribute the real jobs' total
  // retirement % between traditional/Roth per the slider, keeping every
  // other number (salary, employer match, state, HSA...) identical, so the
  // comparison isolates just the tax effect of the split.
  const debouncedRothShiftPct = useDebouncedValue(rothShiftPct, 300);
  const whatIfJobs = useMemo(
    () =>
      jobs.map((j) => {
        const totalPct = j.retirement_pct_traditional + j.retirement_pct_roth;
        const rothShareDollars = totalPct * (debouncedRothShiftPct / 100);
        return { ...j, retirement_pct_roth: rothShareDollars, retirement_pct_traditional: totalPct - rothShareDollars };
      }),
    [jobs, debouncedRothShiftPct]
  );
  const { data: rothShiftResult } = useQuery({
    queryKey: ['tax-roth-shift', selectedYear, settingsForm, whatIfJobs],
    queryFn: () => api.tax.calculateScenario(selectedYear, settingsForm, whatIfJobs),
    enabled: jobs.length > 0,
    placeholderData: keepPreviousData,
  });
  const rothShiftCalc = rothShiftResult?.calculation;

  // Roth vs Traditional - at retirement: project the tax on an expected
  // annual withdrawal, inflating brackets/deduction/the withdrawal itself
  // forward by years_until_retirement at the assumed inflation rate.
  const debouncedWithdrawalInputs = useDebouncedValue(
    {
      annual_withdrawal: withdrawalAmount,
      years_until_retirement: yearsUntilRetirement,
      inflation_rate: withdrawalInflationRate / 100,
      filing_status: settingsForm.filing_status,
      state: withdrawalState,
    },
    400
  );
  const { data: withdrawalResult } = useQuery({
    queryKey: ['tax-retirement-withdrawal', debouncedWithdrawalInputs],
    queryFn: () => api.tax.calculateRetirementWithdrawal(debouncedWithdrawalInputs),
    placeholderData: keepPreviousData,
  });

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
      setConfirmDeleteJob(false);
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

  // Years with no jobs entered yet (gross_income === 0) clutter the trend
  // line at zero - keep them in the table (so they're still manageable) but
  // leave them out of the plot.
  const chartHistoryRows = historyRows.filter(
    (r) => r.calculation.jobs.length > 0 && r.calculation.gross_income > 0
  );

  // Year-over-year % change for the Tax History table - looked up by the
  // literal prior calendar year (year - 1), not just "the previous row in
  // the sorted list," so a gap year (no data entered) correctly shows no
  // comparison instead of a misleading multi-year jump.
  const calcByYear = new Map(historyRows.map((r) => [r.calculation.year, r.calculation]));
  const yoyChange = (year: number, getValue: (c: TaxCalculation) => number): number | null => {
    const current = calcByYear.get(year);
    const previous = calcByYear.get(year - 1);
    if (!current || !previous) return null;
    const prevValue = getValue(previous);
    if (prevValue === 0) return null;
    return ((getValue(current) - prevValue) / prevValue) * 100;
  };
  const YoYBadge = ({ change }: { change: number | null }) => {
    if (change === null) return null;
    const color = change > 0 ? 'text-green-400' : change < 0 ? 'text-red-400' : 'text-gray-400';
    return (
      <span className={`text-xs ml-1 ${color}`}>
        ({change >= 0 ? '+' : ''}{change.toFixed(1)}%)
      </span>
    );
  };

  const contributionsChartData = chartHistoryRows
    .map((r) => r.calculation)
    .slice()
    .reverse()
    .map((c) => ({
      year: c.year,
      'My Traditional 401(k)': c.retirement_contributions.employee_traditional,
      'My Roth 401(k)': c.retirement_contributions.employee_roth,
      'Employer 401(k) Match': c.retirement_contributions.employer_match,
      'My HSA': c.hsa_contributions.employee,
      'Employer HSA': c.hsa_contributions.employer,
    }));
  const contributionsTotals = chartHistoryRows.reduce(
    (totals, r) => ({
      traditional: totals.traditional + r.calculation.retirement_contributions.employee_traditional,
      roth: totals.roth + r.calculation.retirement_contributions.employee_roth,
      employerMatch: totals.employerMatch + r.calculation.retirement_contributions.employer_match,
      hsaEmployee: totals.hsaEmployee + r.calculation.hsa_contributions.employee,
      hsaEmployer: totals.hsaEmployer + r.calculation.hsa_contributions.employer,
    }),
    { traditional: 0, roth: 0, employerMatch: 0, hsaEmployee: 0, hsaEmployer: 0 }
  );
  const retirement401kTotal = contributionsTotals.traditional + contributionsTotals.roth + contributionsTotals.employerMatch;
  const hsaTotal = contributionsTotals.hsaEmployee + contributionsTotals.hsaEmployer;

  const openAddJob = () => {
    setEditingJob(null);
    setJobForm({ ...EMPTY_JOB, start_date: `${selectedYear}-01-01`, end_date: `${selectedYear}-12-31` });
    setConfirmDeleteJob(false);
    setAnnualRateInput('');
    setShowJobModal(true);
  };

  const round2 = (n: number) => Math.round(n * 100) / 100;

  const openJobDetails = (job: TaxJob) => {
    setEditingJob(job);
    setJobForm({
      ...job,
      // Round percents for display - values migrated from an old dollar
      // amount divide out to long floats (e.g. 13000/120000*100).
      retirement_pct_traditional: round2(job.retirement_pct_traditional),
      retirement_pct_roth: round2(job.retirement_pct_roth),
      employer_match_pct: round2(job.employer_match_pct),
    });
    setConfirmDeleteJob(false);
    setAnnualRateInput('');
    setShowJobModal(true);
  };

  const editingJobBreakdown = editingJob ? calc?.jobs.find((j) => j.id === editingJob.id) : undefined;

  // Prorate-from-annual-rate helper (job modal): workdays actually worked
  // in this job's own date range vs. workdays in the whole selected year,
  // applied to an annual rate the user types in - a suggestion that still
  // has to be explicitly applied to the real Salary field, not an automatic
  // reinterpretation of it (existing jobs' Salary values are already actual
  // earned amounts for their period, not annual rates - silently re-
  // prorating them would corrupt real history).
  const jobWorkdays = jobForm.start_date && jobForm.end_date ? countWorkdays(jobForm.start_date, jobForm.end_date) : 0;
  const yearWorkdays = countWorkdays(`${selectedYear}-01-01`, `${selectedYear}-12-31`);
  const proratedSalaryFromRate =
    annualRateInput && jobWorkdays > 0 && yearWorkdays > 0
      ? (parseFloat(annualRateInput) || 0) * (jobWorkdays / yearWorkdays)
      : 0;

  const retirementHsaTotal = jobs.reduce(
    (sum, j) => sum + (j.salary * (j.retirement_pct_traditional + j.retirement_pct_roth)) / 100 + j.hsa_contrib,
    0
  );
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
        <button
          className={`px-4 py-2 rounded-t font-medium ${viewMode === 'contributions' ? 'bg-gray-700 text-white' : 'text-gray-400 hover:text-white'}`}
          onClick={() => setViewMode('contributions')}
        >
          Contributions Over Time
        </button>
        <button
          className={`px-4 py-2 rounded-t font-medium ${viewMode === 'compare' ? 'bg-gray-700 text-white' : 'text-gray-400 hover:text-white'}`}
          onClick={() => setViewMode('compare')}
        >
          Compare Jobs
        </button>
        <button
          className={`px-4 py-2 rounded-t font-medium ${viewMode === 'rothVsTraditional' ? 'bg-gray-700 text-white' : 'text-gray-400 hover:text-white'}`}
          onClick={() => setViewMode('rothVsTraditional')}
        >
          Roth vs Traditional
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
                <h2 className="text-lg font-semibold mb-4">Retirement &amp; HSA Contributions</h2>
                <div className="space-y-2">
                  <div className="flex justify-between">
                    <span className="text-gray-400">My 401(k)/403(b)</span>
                    <span className="font-semibold">{formatMoney(calc?.retirement_contributions.employee ?? 0)}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-gray-400">Employer Match</span>
                    <span className="font-semibold text-green-400">{formatMoney(calc?.retirement_contributions.employer_match ?? 0)}</span>
                  </div>
                  <div className="flex justify-between border-t border-gray-700 pt-2">
                    <span className="text-gray-400 font-semibold">Total Retirement</span>
                    <span className="font-bold text-green-400">{formatMoney(calc?.retirement_contributions.total ?? 0)}</span>
                  </div>
                </div>
                <div className="space-y-2 mt-4 pt-3 border-t border-gray-700">
                  <div className="flex justify-between">
                    <span className="text-gray-400">My HSA</span>
                    <span className="font-semibold">{formatMoney(calc?.hsa_contributions.employee ?? 0)}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-gray-400">Employer HSA</span>
                    <span className="font-semibold text-green-400">{formatMoney(calc?.hsa_contributions.employer ?? 0)}</span>
                  </div>
                  <div className="flex justify-between border-t border-gray-700 pt-2">
                    <span className="text-gray-400 font-semibold">Total HSA</span>
                    <span className="font-bold text-green-400">{formatMoney(calc?.hsa_contributions.total ?? 0)}</span>
                  </div>
                </div>
                {(calc?.retirement_contributions.employee_roth ?? 0) > 0 && (
                  <p className="text-xs text-gray-500 mt-2">
                    Includes {formatMoney(calc!.retirement_contributions.employee_roth)} Roth (taxed as
                    ordinary income now, not part of the pretax/AGI reduction above).
                  </p>
                )}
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
                    <span className="text-gray-300">
                      Expected Paycheck <span className="text-xs text-gray-500">(biweekly, 26/yr)</span>
                    </span>
                    <span className="font-semibold text-green-400">{formatMoney((calc?.take_home ?? 0) / 26)}</span>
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
          {chartHistoryRows.length > 0 && (
            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
              <h2 className="text-lg font-semibold mb-4">Income & Taxes Over Time</h2>
              <ResponsiveContainer width="100%" height={300}>
                <LineChart data={chartHistoryRows.map((r) => r.calculation).slice().reverse()}>
                  <XAxis dataKey="year" stroke="#888" />
                  <YAxis stroke="#888" tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                    formatter={(value: number) => [formatMoney(value)]}
                  />
                  <Legend />
                  <Line type="monotone" dataKey="gross_income" name="Gross Income (Salary)" stroke="#4a90e2" strokeWidth={2} />
                  <Line type="monotone" dataKey="take_home" name="Take Home" stroke="#6bcf7f" strokeWidth={2} />
                  <Line type="monotone" dataKey="total_tax" name="Total Tax" stroke="#ff6b6b" strokeWidth={2} />
                  <Line type="monotone" dataKey="net_worth_increase" name="Net Worth Added" stroke="#ffd93d" strokeWidth={2} strokeDasharray="5 5" />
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
                  <th className="text-right p-3">Gross Income (Salary)</th>
                  <th className="text-right p-3">Total Tax</th>
                  <th className="text-right p-3">Take Home</th>
                  <th className="text-right p-3">Retirement Contributions</th>
                  <th className="text-right p-3">Net Worth Added</th>
                  <th className="text-right p-3">Eff. Rate</th>
                  <th className="text-center p-3">Actions</th>
                </tr>
              </thead>
              <tbody>
                {historyRows.length === 0 ? (
                  <tr>
                    <td colSpan={9} className="p-4 text-center text-gray-400">
                      No tax years yet. Use "Tax Calculator" to add one.
                    </td>
                  </tr>
                ) : (
                  historyRows.map(({ calculation }) => (
                    <tr key={calculation.year} className="border-t border-gray-700 hover:bg-gray-700/50">
                      <td className="p-3 font-semibold">{calculation.year}</td>
                      <td className="p-3 text-right">{calculation.jobs.length}</td>
                      <td className="p-3 text-right">
                        {formatMoney(calculation.gross_income)}
                        <YoYBadge change={yoyChange(calculation.year, (c) => c.gross_income)} />
                      </td>
                      <td className="p-3 text-right text-red-400">{formatMoney(calculation.total_tax)}</td>
                      <td className="p-3 text-right text-green-400 font-semibold">
                        {formatMoney(calculation.take_home)}
                        <YoYBadge change={yoyChange(calculation.year, (c) => c.take_home)} />
                      </td>
                      <td className="p-3 text-right">
                        {formatMoney(calculation.retirement_contributions.total)}
                        <YoYBadge change={yoyChange(calculation.year, (c) => c.retirement_contributions.total)} />
                      </td>
                      <td className="p-3 text-right text-yellow-400 font-semibold">
                        {formatMoney(calculation.net_worth_increase)}
                        <YoYBadge change={yoyChange(calculation.year, (c) => c.net_worth_increase)} />
                      </td>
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

      {viewMode === 'contributions' && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-6">
            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
              <h2 className="text-sm text-gray-400 mb-1">401(k)/403(b) Total</h2>
              <div className="text-2xl font-bold text-blue-400">{formatMoney(retirement401kTotal)}</div>
              <div className="flex flex-wrap gap-x-4 gap-y-1 mt-2 text-xs">
                <span className="text-gray-400">Traditional <span className="text-gray-200 font-medium">{formatMoney(contributionsTotals.traditional)}</span></span>
                <span className="text-gray-400">Roth <span className="text-gray-200 font-medium">{formatMoney(contributionsTotals.roth)}</span></span>
                <span className="text-gray-400">Employer Match <span className="text-gray-200 font-medium">{formatMoney(contributionsTotals.employerMatch)}</span></span>
              </div>
            </div>
            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
              <h2 className="text-sm text-gray-400 mb-1">HSA Total</h2>
              <div className="text-2xl font-bold text-purple-400">{formatMoney(hsaTotal)}</div>
              <div className="flex flex-wrap gap-x-4 gap-y-1 mt-2 text-xs">
                <span className="text-gray-400">Mine <span className="text-gray-200 font-medium">{formatMoney(contributionsTotals.hsaEmployee)}</span></span>
                <span className="text-gray-400">Employer <span className="text-gray-200 font-medium">{formatMoney(contributionsTotals.hsaEmployer)}</span></span>
              </div>
            </div>
          </div>

          {contributionsChartData.length > 0 ? (
            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
              <h2 className="text-lg font-semibold mb-4">Retirement & HSA Contributions Over Time</h2>
              <ResponsiveContainer width="100%" height={340}>
                <AreaChart data={contributionsChartData}>
                  <XAxis dataKey="year" stroke="#888" />
                  <YAxis stroke="#888" tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                    formatter={(value: number) => [formatMoney(value)]}
                  />
                  <Legend />
                  <Area type="monotone" dataKey="My Traditional 401(k)" stackId="c" stroke="#4a90e2" fill="#4a90e2" />
                  <Area type="monotone" dataKey="My Roth 401(k)" stackId="c" stroke="#6bcf7f" fill="#6bcf7f" />
                  <Area type="monotone" dataKey="Employer 401(k) Match" stackId="c" stroke="#ffd93d" fill="#ffd93d" />
                  <Area type="monotone" dataKey="My HSA" stackId="c" stroke="#9b59b6" fill="#9b59b6" />
                  <Area type="monotone" dataKey="Employer HSA" stackId="c" stroke="#ff6b6b" fill="#ff6b6b" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="bg-gray-800 rounded-lg p-8 border border-gray-700 text-center text-gray-400">
              No years with contributions yet. Enter retirement/HSA contributions on a job in the Tax Calculator tab.
            </div>
          )}
        </div>
      )}

      {viewMode === 'compare' && (
        <div className="space-y-4">
          <p className="text-sm text-gray-400">
            Compare two hypothetical jobs for {selectedYear} to see which nets more take-home pay, more retirement
            contributions, and a higher total net worth increase for the year. Nothing here is saved - use
            "Add Job" in the Tax Calculator tab to track a job you're actually working.
          </p>

          <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
            <h2 className="text-sm font-semibold mb-3 text-gray-300">Shared Settings (same regardless of which job)</h2>
            <div className="grid grid-cols-3 gap-4">
              <Select
                label="Filing Status"
                value={compareSettings.filing_status}
                onChange={(e) => setCompareSettings((s) => ({ ...s, filing_status: e.target.value }))}
                options={FILING_STATUSES}
              />
              <Input
                label="Dependents"
                type="number"
                value={compareSettings.dependents}
                onChange={(e) => setCompareSettings((s) => ({ ...s, dependents: parseInt(e.target.value) || 0 }))}
              />
              <Input
                label="Other Tax Credits"
                type="number"
                value={compareSettings.other_credits}
                onChange={(e) => setCompareSettings((s) => ({ ...s, other_credits: parseFloat(e.target.value) || 0 }))}
              />
            </div>
            <p className="text-xs text-gray-500 mt-2">
              Uses the standard deduction for comparison simplicity - switch to the Tax Calculator tab for
              itemized scenarios.
            </p>
          </div>

          {compareFederalBrackets.length > 0 && (
            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
              <h2 className="text-sm font-semibold mb-2 text-gray-300">
                Federal Brackets ({compareSettings.filing_status}) - applies to both jobs, shown once
              </h2>
              <div className="grid grid-cols-7 gap-2 text-xs">
                {formatBracketRange(compareFederalBrackets).map((row, i) => (
                  <div key={i}>
                    <div className="text-gray-400">{row.range}</div>
                    <div className="font-medium">{row.rate}</div>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="grid grid-cols-2 gap-6">
            <div className="bg-gray-800 rounded-lg p-4 border border-blue-700">
              <h2 className="font-semibold text-blue-400 mb-3">{jobA.label || 'Job A'}</h2>
              <JobScenarioForm job={jobA} onChange={setJobA} stateRate={calcA?.jobs[0]?.state_rate} deferralLimit={retirementDeferralLimit} />
            </div>
            <div className="bg-gray-800 rounded-lg p-4 border border-green-700">
              <h2 className="font-semibold text-green-400 mb-3">{jobB.label || 'Job B'}</h2>
              <JobScenarioForm job={jobB} onChange={setJobB} stateRate={calcB?.jobs[0]?.state_rate} deferralLimit={retirementDeferralLimit} />
            </div>
          </div>

          {calcA && calcB && (
            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
              <h2 className="text-lg font-semibold mb-4">Comparison</h2>
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-gray-400 text-left">
                    <th className="pb-2 font-normal"></th>
                    <th className="pb-2 font-normal text-right">{jobA.label || 'Job A'}</th>
                    <th className="pb-2 font-normal text-right">{jobB.label || 'Job B'}</th>
                    <th className="pb-2 font-normal text-right">Winner</th>
                  </tr>
                </thead>
                <tbody>
                  {[
                    { label: 'Federal + FICA Tax', a: calcA.jobs[0].allocated_federal_fica, b: calcB.jobs[0].allocated_federal_fica, lowerIsBetter: true, tieThreshold: 0.5 },
                    { label: 'State/City Tax', a: calcA.jobs[0].state_tax + calcA.jobs[0].city_tax, b: calcB.jobs[0].state_tax + calcB.jobs[0].city_tax, lowerIsBetter: true, tieThreshold: 0.5 },
                    { label: 'Effective Tax Rate', a: calcA.effective_rate, b: calcB.effective_rate, lowerIsBetter: true, tieThreshold: 0.01, isPercent: true },
                    { label: 'Take Home', a: calcA.take_home, b: calcB.take_home, tieThreshold: 0.5 },
                    { label: 'Retirement Contributions (incl. employer)', a: calcA.retirement_contributions.total, b: calcB.retirement_contributions.total, tieThreshold: 0.5 },
                    { label: 'Net Worth Increase', a: calcA.net_worth_increase, b: calcB.net_worth_increase, emphasize: true, tieThreshold: 0.5 },
                  ].map((row) => {
                    const format = (v: number) => (row.isPercent ? `${v.toFixed(2)}%` : formatMoney(v));
                    const aWins = row.lowerIsBetter ? row.a < row.b : row.a > row.b;
                    const bWins = row.lowerIsBetter ? row.b < row.a : row.b > row.a;
                    const diff = Math.abs(row.a - row.b);
                    return (
                      <tr key={row.label} className="border-t border-gray-700">
                        <td className={`py-2 ${row.emphasize ? 'font-semibold text-gray-200' : 'text-gray-400'}`}>{row.label}</td>
                        <td className={`py-2 text-right font-medium ${aWins ? 'text-green-400' : 'text-white'}`}>{format(row.a)}</td>
                        <td className={`py-2 text-right font-medium ${bWins ? 'text-green-400' : 'text-white'}`}>{format(row.b)}</td>
                        <td className="py-2 text-right text-xs text-gray-400">
                          {diff > row.tieThreshold ? `${aWins ? (jobA.label || 'Job A') : (jobB.label || 'Job B')} ${row.lowerIsBetter ? '-' : '+'}${format(diff)}` : 'Tie'}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {viewMode === 'rothVsTraditional' && (
        <div className="space-y-6">
          <p className="text-sm text-gray-400">
            Traditional contributions lower your taxable income now but are taxed as ordinary income when
            withdrawn in retirement. Roth contributions are taxed now but withdraw tax-free later. These two
            tools show both halves of that trade-off using your real {selectedYear} jobs.
          </p>

          <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
            <h2 className="text-lg font-semibold mb-1">This Year: Shift the Contribution Split</h2>
            <p className="text-xs text-gray-400 mb-4">
              Keeps every job's total retirement contribution % the same - only how much of it is Traditional
              vs Roth changes. Uses the real {selectedYear} jobs from the Tax Calculator tab; nothing here is saved.
            </p>
            {jobs.length === 0 ? (
              <p className="text-sm text-gray-400">Add a job for {selectedYear} in the Tax Calculator tab first.</p>
            ) : (
              <>
                <div className="mb-4">
                  <div className="flex justify-between text-sm mb-1">
                    <span className="text-gray-400">All Traditional</span>
                    <span className="font-semibold">
                      {rothShiftPct}% Roth / {100 - rothShiftPct}% Traditional
                    </span>
                    <span className="text-gray-400">All Roth</span>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={100}
                    value={rothShiftPct}
                    onChange={(e) => setRothShiftPct(parseInt(e.target.value, 10))}
                    className="w-full accent-primary"
                  />
                </div>
                {calc && rothShiftCalc && (
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="text-gray-400 text-left">
                        <th className="pb-2 font-normal"></th>
                        <th className="pb-2 font-normal text-right">Current Split</th>
                        <th className="pb-2 font-normal text-right">What-If</th>
                        <th className="pb-2 font-normal text-right">Difference</th>
                      </tr>
                    </thead>
                    <tbody>
                      {[
                        { label: 'AGI', a: calc.agi, b: rothShiftCalc.agi, lowerIsBetter: true },
                        { label: 'Federal Tax', a: calc.federal_tax, b: rothShiftCalc.federal_tax, lowerIsBetter: true },
                        { label: 'Take Home', a: calc.take_home, b: rothShiftCalc.take_home },
                        { label: 'Net Worth Increase', a: calc.net_worth_increase, b: rothShiftCalc.net_worth_increase, emphasize: true },
                      ].map((row) => {
                        const diff = row.b - row.a;
                        const diffGood = row.lowerIsBetter ? diff < 0 : diff > 0;
                        return (
                          <tr key={row.label} className="border-t border-gray-700">
                            <td className={`py-2 ${row.emphasize ? 'font-semibold text-gray-200' : 'text-gray-400'}`}>{row.label}</td>
                            <td className="py-2 text-right">{formatMoney(row.a)}</td>
                            <td className="py-2 text-right font-medium">{formatMoney(row.b)}</td>
                            <td className={`py-2 text-right font-medium ${diff === 0 ? 'text-gray-400' : diffGood ? 'text-green-400' : 'text-red-400'}`}>
                              {diff === 0 ? '—' : `${diff > 0 ? '+' : ''}${formatMoney(diff)}`}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                )}
              </>
            )}
          </div>

          <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
            <h2 className="text-lg font-semibold mb-1">At Retirement: Estimate the Withdrawal Tax</h2>
            <p className="text-xs text-gray-400 mb-4">
              Projects your expected annual withdrawal and today's tax brackets/standard deduction forward by
              the assumed inflation rate, then compares what you'd actually keep: a Traditional withdrawal is
              taxed as ordinary income (no FICA on retirement distributions); a Roth withdrawal is tax-free.
            </p>
            <div className="grid grid-cols-4 gap-4 mb-4">
              <Input
                label="Expected Annual Withdrawal (today's $)"
                type="number"
                value={withdrawalAmount}
                onChange={(e) => setWithdrawalAmount(parseFloat(e.target.value) || 0)}
              />
              <Input
                label="Years Until Retirement"
                type="number"
                value={yearsUntilRetirement}
                onChange={(e) => setYearsUntilRetirement(parseInt(e.target.value, 10) || 0)}
              />
              <Input
                label="Assumed Inflation Rate (%/yr)"
                type="number"
                step="0.1"
                value={withdrawalInflationRate}
                onChange={(e) => setWithdrawalInflationRate(parseFloat(e.target.value) || 0)}
              />
              <Select
                label="State in Retirement"
                value={withdrawalState}
                onChange={(e) => setWithdrawalState(e.target.value)}
                options={US_STATES}
              />
            </div>

            {withdrawalResult && (
              <>
                <p className="text-sm text-gray-300 mb-3">
                  By then, {formatMoney(withdrawalAmount)}/year in today's dollars is about{' '}
                  <span className="font-semibold">{formatMoney(withdrawalResult.future_withdrawal)}</span>/year,
                  with the standard deduction projected to{' '}
                  {formatMoney(withdrawalResult.inflated_standard_deduction)} (filing {settingsForm.filing_status}).
                </p>
                <div className="grid grid-cols-2 gap-6">
                  <div className="rounded-lg border border-gray-700 p-3">
                    <h3 className="font-semibold text-red-400 mb-2">Traditional Withdrawal</h3>
                    <div className="space-y-1 text-sm">
                      <div className="flex justify-between">
                        <span className="text-gray-400">Federal Tax</span>
                        <span>{formatMoney(withdrawalResult.traditional.federal_tax)}</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-gray-400">State Tax</span>
                        <span>{formatMoney(withdrawalResult.traditional.state_tax)}</span>
                      </div>
                      <div className="flex justify-between border-t border-gray-700 pt-1">
                        <span className="text-gray-400 font-semibold">Total Tax</span>
                        <span className="font-semibold text-red-400">{formatMoney(withdrawalResult.traditional.total_tax)}</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-gray-300">Effective Rate</span>
                        <span>{withdrawalResult.traditional.effective_rate.toFixed(2)}%</span>
                      </div>
                      <div className="flex justify-between font-bold pt-1">
                        <span>Net Spendable</span>
                        <span className="text-green-400">{formatMoney(withdrawalResult.traditional.net_spendable)}</span>
                      </div>
                    </div>
                  </div>
                  <div className="rounded-lg border border-green-700 p-3 bg-green-900/10">
                    <h3 className="font-semibold text-green-400 mb-2">Roth Withdrawal</h3>
                    <div className="space-y-1 text-sm">
                      <div className="flex justify-between">
                        <span className="text-gray-400">Federal Tax</span>
                        <span>$0</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-gray-400">State Tax</span>
                        <span>$0</span>
                      </div>
                      <div className="flex justify-between border-t border-gray-700 pt-1">
                        <span className="text-gray-400 font-semibold">Total Tax</span>
                        <span className="font-semibold">$0</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-gray-300">Effective Rate</span>
                        <span>0.00%</span>
                      </div>
                      <div className="flex justify-between font-bold pt-1">
                        <span>Net Spendable</span>
                        <span className="text-green-400">{formatMoney(withdrawalResult.roth.net_spendable)}</span>
                      </div>
                    </div>
                  </div>
                </div>
                <p className="text-sm text-center mt-4 text-gray-300">
                  Withdrawing from Roth instead of Traditional keeps an extra{' '}
                  <span className="font-semibold text-green-400">{formatMoney(withdrawalResult.roth_advantage)}</span>
                  /year at this withdrawal level - assuming the same {withdrawalInflationRate.toFixed(1)}%/yr
                  bracket inflation applies to both.
                </p>

                <details className="mt-4 text-xs text-gray-400">
                  <summary className="cursor-pointer hover:text-gray-200">
                    Projected federal brackets in {withdrawalResult.base_year + yearsUntilRetirement} ({settingsForm.filing_status})
                  </summary>
                  <div className="grid grid-cols-7 gap-2 mt-2">
                    {formatBracketRange(withdrawalResult.inflated_federal_brackets).map((row, i) => (
                      <div key={i}>
                        <div>{row.range}</div>
                        <div className="font-medium text-gray-200">{row.rate}</div>
                      </div>
                    ))}
                  </div>
                </details>
              </>
            )}
          </div>
        </div>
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
        onClose={() => { setShowJobModal(false); setEditingJob(null); setConfirmDeleteJob(false); }}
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

          <div className="bg-gray-700/30 rounded-lg p-3">
            <div className="flex items-end gap-3">
              <div className="flex-1">
                <Input
                  label="Prorate Salary From an Annual Rate (optional)"
                  type="number"
                  placeholder="e.g. 120000"
                  value={annualRateInput}
                  onChange={(e) => setAnnualRateInput(e.target.value)}
                />
              </div>
              <Button
                type="button"
                variant="secondary"
                disabled={!annualRateInput || jobWorkdays === 0}
                onClick={() => {
                  setJobForm((f) => ({ ...f, salary: Math.round(proratedSalaryFromRate) }));
                  setAnnualRateInput('');
                }}
              >
                Apply to Salary
              </Button>
            </div>
            {jobForm.start_date && jobForm.end_date ? (
              <p className="text-xs text-gray-400 mt-2">
                {jobWorkdays} workdays worked ({formatDate(jobForm.start_date)} - {formatDate(jobForm.end_date)}) of{' '}
                {yearWorkdays} workdays in {selectedYear}
                {annualRateInput && jobWorkdays > 0 && (
                  <> = <span className="text-white font-medium">{formatMoney(proratedSalaryFromRate)}</span> for this period</>
                )}
              </p>
            ) : (
              <p className="text-xs text-gray-500 mt-2">Set a start/end date above to prorate a rate by workdays.</p>
            )}
          </div>

          <div className="border-t border-gray-700 pt-3">
            <h3 className="font-semibold text-sm mb-2">Retirement & HSA Contributions</h3>
            <div className="grid grid-cols-3 gap-4">
              <Input
                label="My Traditional 401(k)/403(b) %"
                type="number"
                step="0.1"
                value={jobForm.retirement_pct_traditional}
                onChange={(e) => setJobForm((f) => ({ ...f, retirement_pct_traditional: parseFloat(e.target.value) || 0 }))}
              />
              <Input
                label="My Roth 401(k)/403(b) %"
                type="number"
                step="0.1"
                value={jobForm.retirement_pct_roth}
                onChange={(e) => setJobForm((f) => ({ ...f, retirement_pct_roth: parseFloat(e.target.value) || 0 }))}
              />
              <Input
                label="Employer Match %"
                type="number"
                step="0.1"
                value={jobForm.employer_match_pct}
                onChange={(e) => setJobForm((f) => ({ ...f, employer_match_pct: parseFloat(e.target.value) || 0 }))}
              />
            </div>
            <p className="text-xs text-gray-400 mt-1">
              = {formatMoney(pctDollars(jobForm.retirement_pct_traditional))} traditional
              {' + '}{formatMoney(pctDollars(jobForm.retirement_pct_roth))} roth
              {' + '}{formatMoney(pctDollars(jobForm.employer_match_pct))} employer match, based on
              {' '}{formatMoney(jobForm.salary)} salary. Traditional and Roth can both be nonzero at
              once (a split contribution).
            </p>
            {retirementDeferralLimit > 0 && (
              <p className={`text-xs mt-1 ${jobOverDeferralLimit ? 'text-red-400 font-medium' : 'text-gray-500'}`}>
                {formatMoney(jobContributionTotal)} of {formatMoney(retirementDeferralLimit)} {selectedYear} employee
                deferral limit used (traditional + roth combined - doesn't include an age-50+ catch-up).
                {jobOverDeferralLimit && ' Reduce the traditional/roth % before saving.'}
              </p>
            )}
            <div className="grid grid-cols-2 gap-4 mt-3">
              <Input
                label="My HSA Contribution"
                type="number"
                value={jobForm.hsa_contrib}
                onChange={(e) => setJobForm((f) => ({ ...f, hsa_contrib: parseFloat(e.target.value) || 0 }))}
              />
              <Input
                label="Employer HSA Contribution"
                type="number"
                value={jobForm.hsa_employer_contrib}
                onChange={(e) => setJobForm((f) => ({ ...f, hsa_employer_contrib: parseFloat(e.target.value) || 0 }))}
              />
            </div>
            <p className="text-xs text-gray-400 mt-1">
              Employer match/contributions were never part of your pay, so they're excluded from
              the tax calculation and only shown in the Retirement &amp; HSA Contributions stat. A
              Roth 401(k) contribution is taxed as ordinary income now (no AGI reduction), unlike
              Traditional.
            </p>
          </div>

          <div className="border-t border-gray-700 pt-3">
            <h3 className="font-semibold text-sm mb-2">Other Pre-Tax Deductions</h3>
            <div className="grid grid-cols-2 gap-4">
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

          <div className="border-t border-gray-700 pt-3">
            <h3 className="font-semibold text-sm mb-2">Tax Withholding (optional)</h3>
            <p className="text-xs text-gray-400 mb-2">
              What was actually withheld from this job's paychecks (per your paystub/W2), to compare against the estimate below.
            </p>
            <div className="grid grid-cols-2 gap-4">
              <Input
                label="Federal + FICA Withheld"
                type="number"
                value={jobForm.federal_withholding}
                onChange={(e) => setJobForm((f) => ({ ...f, federal_withholding: parseFloat(e.target.value) || 0 }))}
              />
              <Input
                label="State/City Withheld"
                type="number"
                value={jobForm.state_withholding}
                onChange={(e) => setJobForm((f) => ({ ...f, state_withholding: parseFloat(e.target.value) || 0 }))}
              />
            </div>
          </div>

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
                {(editingJobBreakdown.retirement_traditional_dollars > 0 || editingJobBreakdown.retirement_roth_dollars > 0) && (
                  <div className="border-t border-gray-700 pt-1 mt-1 space-y-1">
                    {editingJobBreakdown.retirement_traditional_dollars > 0 && (
                      <div className="flex justify-between">
                        <span className="text-gray-400">My Traditional 401(k)</span>
                        <span>{formatMoney(editingJobBreakdown.retirement_traditional_dollars)}</span>
                      </div>
                    )}
                    {editingJobBreakdown.retirement_roth_dollars > 0 && (
                      <div className="flex justify-between">
                        <span className="text-gray-400">My Roth 401(k)</span>
                        <span>{formatMoney(editingJobBreakdown.retirement_roth_dollars)}</span>
                      </div>
                    )}
                  </div>
                )}
                {(editingJobBreakdown.employer_match > 0 || editingJobBreakdown.hsa_employer_contrib > 0) && (
                  <div className="border-t border-gray-700 pt-1 mt-1 space-y-1">
                    {editingJobBreakdown.employer_match > 0 && (
                      <div className="flex justify-between">
                        <span className="text-gray-400">+ Employer 401(k) Match</span>
                        <span className="text-green-400">{formatMoney(editingJobBreakdown.employer_match)}</span>
                      </div>
                    )}
                    {editingJobBreakdown.hsa_employer_contrib > 0 && (
                      <div className="flex justify-between">
                        <span className="text-gray-400">+ Employer HSA Contribution</span>
                        <span className="text-green-400">{formatMoney(editingJobBreakdown.hsa_employer_contrib)}</span>
                      </div>
                    )}
                  </div>
                )}
              </div>
              <h4 className="text-xs font-semibold text-gray-400 mb-1">State Rate ({editingJob.state || 'none'})</h4>
              <StateRateDisplay info={editingJobBreakdown.state_rate} />

              {(jobForm.federal_withholding > 0 || jobForm.state_withholding > 0) && (
                <div className="border-t border-gray-700 mt-3 pt-3">
                  <h4 className="text-xs font-semibold text-gray-400 mb-2">Withholding vs. Estimate</h4>
                  <div className="space-y-1 text-sm">
                    {jobForm.federal_withholding > 0 && (() => {
                      const diff = jobForm.federal_withholding - editingJobBreakdown.allocated_federal_fica;
                      return (
                        <div className="flex justify-between">
                          <span className="text-gray-400">Federal + FICA</span>
                          <span className={diff >= 0 ? 'text-green-400' : 'text-red-400'}>
                            {diff >= 0 ? 'Refund ~' : 'Owe ~'}{formatMoney(Math.abs(diff))}
                          </span>
                        </div>
                      );
                    })()}
                    {jobForm.state_withholding > 0 && (() => {
                      const diff = jobForm.state_withholding - (editingJobBreakdown.state_tax + editingJobBreakdown.city_tax);
                      return (
                        <div className="flex justify-between">
                          <span className="text-gray-400">State / City</span>
                          <span className={diff >= 0 ? 'text-green-400' : 'text-red-400'}>
                            {diff >= 0 ? 'Refund ~' : 'Owe ~'}{formatMoney(Math.abs(diff))}
                          </span>
                        </div>
                      );
                    })()}
                  </div>
                </div>
              )}
            </div>
          )}

          {confirmDeleteJob ? (
            <div className="flex items-center gap-2 pt-2 bg-red-900/20 border border-red-800 rounded-lg p-3">
              <span className="flex-1 text-sm text-red-300">
                Delete "{editingJob?.label || 'this job'}"? This can't be undone.
              </span>
              <Button
                variant="danger"
                onClick={() => editingJob && deleteJobMutation.mutate(editingJob.id)}
                disabled={deleteJobMutation.isPending}
              >
                {deleteJobMutation.isPending ? 'Deleting...' : 'Confirm Delete'}
              </Button>
              <Button variant="secondary" onClick={() => setConfirmDeleteJob(false)}>
                Cancel
              </Button>
            </div>
          ) : (
            <div className="flex gap-2 pt-2">
              <Button className="flex-1" onClick={() => saveJobMutation.mutate(jobForm)} disabled={jobOverDeferralLimit}>
                {editingJob ? 'Save Changes' : 'Add Job'}
              </Button>
              {editingJob && (
                <Button variant="danger" onClick={() => setConfirmDeleteJob(true)}>
                  <Trash2 size={16} />
                </Button>
              )}
              <Button variant="secondary" onClick={() => { setShowJobModal(false); setEditingJob(null); }}>
                Cancel
              </Button>
            </div>
          )}
        </div>
      </Modal>
    </div>
  );
}
