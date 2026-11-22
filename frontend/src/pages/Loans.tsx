import { useMemo, useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Plus, Trash2, Pencil, TrendingUp, Zap, RefreshCw } from 'lucide-react';
import { AreaChart, Area, LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts';
import { api } from '../api/client';
import { Button } from '../components/Button';
import { Modal } from '../components/Modal';
import { Input } from '../components/Input';
import { Select } from '../components/Select';
import { ProgressBar } from '../components/ProgressBar';
import type { Loan } from '../types';
import { formatDate, parseLocalDate } from '../utils/date';

interface AmortizationPoint {
  month: number;
  balance: number;
  principal: number;
  interest: number;
}

function calculateAmortization(
  balance: number,
  annualRate: number,
  monthlyPayment: number
): AmortizationPoint[] {
  const points: AmortizationPoint[] = [];
  const monthlyRate = annualRate / 100 / 12;
  let currentBalance = balance;
  let month = 0;

  points.push({ month: 0, balance: currentBalance, principal: 0, interest: 0 });

  while (currentBalance > 0 && month < 600) {
    month++;
    const interestPayment = currentBalance * monthlyRate;
    const principalPayment = Math.min(monthlyPayment - interestPayment, currentBalance);
    currentBalance = Math.max(0, currentBalance - principalPayment);

    points.push({
      month,
      balance: Math.round(currentBalance * 100) / 100,
      principal: Math.round(principalPayment * 100) / 100,
      interest: Math.round(interestPayment * 100) / 100,
    });

    if (principalPayment <= 0) break;
  }

  return points;
}

function formatPayoffTime(months: number): string {
  const years = Math.floor(months / 12);
  const remainingMonths = months % 12;
  if (years === 0) return `${remainingMonths}mo`;
  if (remainingMonths === 0) return `${years}y`;
  return `${years}y ${remainingMonths}mo`;
}

interface PayoffStrategyLoan {
  id: number;
  name: string;
  balance: number;
  rate: number;
  minPayment: number;
}

interface PayoffStrategyResult {
  totalMonths: number;
  totalInterest: number;
  payoffOrder: { id: number; name: string; month: number }[];
  history: { month: number; totalBalance: number }[];
}

// Simulates paying off multiple loans at once with a shared pool of "extra"
// money beyond everyone's minimum payment. Avalanche sends the extra to the
// highest-rate loan first (minimizes total interest); snowball sends it to
// the smallest-balance loan first (clears individual loans faster, which is
// often easier to stick with). As each loan is paid off, its minimum payment
// joins the pool for whichever loan is targeted next.
function simulatePayoffStrategy(
  loans: PayoffStrategyLoan[],
  extraPerMonth: number,
  strategy: 'avalanche' | 'snowball'
): PayoffStrategyResult {
  const remaining = loans.map((l) => ({ ...l }));
  const payoffOrder: { id: number; name: string; month: number }[] = [];
  const history: { month: number; totalBalance: number }[] = [
    { month: 0, totalBalance: remaining.reduce((s, l) => s + l.balance, 0) },
  ];
  let totalInterest = 0;
  let month = 0;

  while (remaining.some((l) => l.balance > 0.01) && month < 600) {
    month += 1;
    const active = remaining.filter((l) => l.balance > 0.01);
    const paidOff = remaining.filter((l) => l.balance <= 0.01);
    const freedMinimums = paidOff.reduce((s, l) => s + l.minPayment, 0);

    // Accrue interest, then pay each active loan's own minimum.
    active.forEach((l) => {
      const interest = l.balance * (l.rate / 100 / 12);
      totalInterest += interest;
      l.balance += interest;
      l.balance -= Math.min(l.minPayment, l.balance);
    });

    // Send the shared pool (extra budget + freed-up minimums) to the
    // priority loan, cascading to the next if it gets paid off mid-month.
    let pool = extraPerMonth + freedMinimums;
    const sorted = [...active].sort((a, b) => strategy === 'avalanche' ? b.rate - a.rate : a.balance - b.balance);
    for (const l of sorted) {
      if (pool <= 0 || l.balance <= 0) continue;
      const payment = Math.min(pool, l.balance);
      l.balance -= payment;
      pool -= payment;
    }

    active.forEach((l) => {
      if (l.balance <= 0.01 && !payoffOrder.some((p) => p.id === l.id)) {
        payoffOrder.push({ id: l.id, name: l.name, month });
      }
    });

    history.push({ month, totalBalance: remaining.reduce((s, l) => s + Math.max(0, l.balance), 0) });
  }

  return { totalMonths: month, totalInterest, payoffOrder, history };
}

function AmortizationChart({ balance, rate, monthlyPayment }: { balance: number; rate: number; monthlyPayment: number }) {
  if (!monthlyPayment || monthlyPayment <= 0 || !rate) {
    return (
      <div className="flex items-center justify-center h-full text-gray-500 text-xs text-center">
        Add payment & rate<br />to see payoff chart
      </div>
    );
  }

  const monthlyRate = rate / 100 / 12;
  const minPayment = balance * monthlyRate;
  if (monthlyPayment <= minPayment) {
    return (
      <div className="flex items-center justify-center h-full text-red-400 text-xs text-center px-2">
        Payment too low<br />to pay off loan
      </div>
    );
  }

  const data = calculateAmortization(balance, rate, monthlyPayment);
  const payoffMonths = data.length - 1;
  const totalInterest = data.reduce((sum, p) => sum + p.interest, 0);

  return (
    <div className="h-full flex flex-col">
      <div className="text-xs text-gray-400 mb-1 text-center">
        Payoff: <span className="text-white font-medium">{formatPayoffTime(payoffMonths)}</span>
        {' · '}
        Interest: <span className="text-yellow-400 font-medium">${totalInterest.toLocaleString('en-US', { maximumFractionDigits: 0 })}</span>
      </div>
      <div className="flex-1 min-h-0">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={data} margin={{ top: 5, right: 5, left: 5, bottom: 5 }}>
            <defs>
              <linearGradient id="balanceGradient" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#ef4444" stopOpacity={0.3} />
                <stop offset="95%" stopColor="#ef4444" stopOpacity={0} />
              </linearGradient>
            </defs>
            <XAxis dataKey="month" hide />
            <YAxis hide domain={[0, 'dataMax']} />
            <Tooltip
              contentStyle={{ backgroundColor: '#1f2937', border: '1px solid #374151', borderRadius: '0.5rem' }}
              labelStyle={{ color: '#9ca3af' }}
              formatter={(value: number) => [`$${value.toLocaleString()}`, 'Balance']}
              labelFormatter={(label) => `Month ${label}`}
            />
            <Area
              type="monotone"
              dataKey="balance"
              stroke="#ef4444"
              fill="url(#balanceGradient)"
              strokeWidth={2}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

const LOAN_TYPES = [
  { value: 'Mortgage', label: 'Mortgage' },
  { value: 'Auto Loan', label: 'Auto Loan' },
  { value: 'Student Loan', label: 'Student Loan' },
  { value: 'Personal Loan', label: 'Personal Loan' },
  { value: 'Credit Card', label: 'Credit Card' },
  { value: 'Medical Debt', label: 'Medical Debt' },
  { value: 'Other', label: 'Other' },
];

function formatMoney(amount: number): string {
  return `$${amount.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

function calculateRequiredPayment(balance: number, annualRate: number, months: number): number {
  if (balance <= 0 || months <= 0) return 0;
  if (annualRate <= 0) return balance / months;

  const monthlyRate = annualRate / 100 / 12;
  const payment = balance * (monthlyRate * Math.pow(1 + monthlyRate, months)) / (Math.pow(1 + monthlyRate, months) - 1);
  return Math.ceil(payment * 100) / 100;
}

function getMonthsUntilDate(targetDate: string): number {
  if (!targetDate) return 0;
  const target = parseLocalDate(targetDate);
  const now = new Date();
  const months = (target.getFullYear() - now.getFullYear()) * 12 + (target.getMonth() - now.getMonth());
  return Math.max(0, months);
}

interface LoanFormProps {
  loan: Loan | null;
  onSubmit: (e: React.FormEvent<HTMLFormElement>) => void;
  onCancel: () => void;
  isPending: boolean;
}

function LoanForm({ loan, onSubmit, onCancel, isPending }: LoanFormProps) {
  const [balance, setBalance] = useState(loan?.remaining_balance || 0);
  const [rate, setRate] = useState(loan?.interest_rate || 0);
  const [payment, setPayment] = useState(loan?.monthly_payment || 0);
  const [targetDate, setTargetDate] = useState('');

  const targetMonths = getMonthsUntilDate(targetDate);
  const recommendedPayment = calculateRequiredPayment(balance, rate, targetMonths);

  // Minimum payment to pay off in 50 years (600 months)
  const minPayment = balance > 0 && rate > 0 ? calculateRequiredPayment(balance, rate, 600) : 0;
  const paymentTooLow = balance > 0 && rate > 0 && payment > 0 && payment < minPayment;

  const applyRecommendedPayment = () => {
    if (recommendedPayment > 0) {
      setPayment(recommendedPayment);
      const paymentInput = document.querySelector('input[name="monthly_payment"]') as HTMLInputElement;
      if (paymentInput) paymentInput.value = recommendedPayment.toString();
    }
  };

  const applyMinPayment = () => {
    if (minPayment > 0) {
      setPayment(minPayment);
      const paymentInput = document.querySelector('input[name="monthly_payment"]') as HTMLInputElement;
      if (paymentInput) paymentInput.value = minPayment.toString();
    }
  };

  return (
    <form onSubmit={onSubmit} className="space-y-4">
      <div className="flex gap-6">
        {/* Left side - Form fields */}
        <div className="flex-1 space-y-4">
          <Input name="name" label="Loan Name" defaultValue={loan?.name} required />
          <Select
            name="type"
            label="Loan Type"
            options={LOAN_TYPES}
            defaultValue={loan?.type}
            required
          />
          <Input
            name="original_amount"
            type="number"
            step="0.01"
            label="Original Amount"
            defaultValue={loan?.original_amount}
            required
          />
          <Input
            name="remaining_balance"
            type="number"
            step="0.01"
            label="Remaining Balance"
            defaultValue={loan?.remaining_balance}
            onChange={(e) => setBalance(parseFloat(e.target.value) || 0)}
            required
          />
          <Input
            name="interest_rate"
            type="number"
            step="0.01"
            label="Interest Rate (%)"
            defaultValue={loan?.interest_rate}
            onChange={(e) => setRate(parseFloat(e.target.value) || 0)}
          />
          <div>
            <Input
              name="monthly_payment"
              type="number"
              step="0.01"
              label="Monthly Payment"
              defaultValue={loan?.monthly_payment}
              onChange={(e) => setPayment(parseFloat(e.target.value) || 0)}
            />
            {paymentTooLow && (
              <div className="mt-1 text-xs text-red-400 flex items-center gap-2">
                <span>Min {formatMoney(minPayment)}/mo to pay off in 50 years</span>
                <button
                  type="button"
                  onClick={applyMinPayment}
                  className="underline hover:text-red-300"
                >
                  Apply
                </button>
              </div>
            )}
          </div>
          <Input
            name="origination_date"
            type="date"
            label="Origination Date"
            defaultValue={loan?.origination_date}
          />
          <Input name="notes" label="Notes" defaultValue={loan?.notes} />
        </div>

        {/* Right side - Amortization preview */}
        <div className="w-56 flex-shrink-0">
          <div className="text-sm font-medium text-gray-300 mb-2">Payoff Preview</div>
          <div className="h-40 bg-gray-700/50 rounded-lg p-2">
            <AmortizationChart balance={balance} rate={rate} monthlyPayment={payment} />
          </div>

          {/* Target payoff date calculator */}
          <div className="mt-4 space-y-2">
            <label className="block text-sm text-gray-400">Target Payoff Date</label>
            <input
              type="date"
              className="w-full bg-gray-700 border border-gray-600 rounded px-3 py-1.5 text-sm"
              value={targetDate}
              onChange={(e) => setTargetDate(e.target.value)}
              min={new Date().toISOString().split('T')[0]}
            />
            {targetMonths > 0 && balance > 0 && rate > 0 && (
              <div className="bg-gray-700/50 rounded p-2 text-center">
                <div className="text-xs text-gray-400">Recommended payment:</div>
                <div className="text-lg font-semibold text-green-400">
                  {formatMoney(recommendedPayment)}/mo
                </div>
                <div className="text-xs text-gray-500 mb-2">
                  ({targetMonths} months)
                </div>
                <button
                  type="button"
                  onClick={applyRecommendedPayment}
                  className="text-xs bg-green-600 hover:bg-green-500 px-3 py-1 rounded"
                >
                  Apply
                </button>
              </div>
            )}
          </div>
        </div>
      </div>

      <div className="flex gap-2 pt-4">
        <Button type="submit" variant="success" className="flex-1" disabled={isPending || paymentTooLow}>
          {loan ? 'Save Changes' : 'Add Loan'}
        </Button>
        <Button type="button" variant="secondary" onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </form>
  );
}

export default function Loans() {
  const queryClient = useQueryClient();
  const [showModal, setShowModal] = useState(false);
  const [editingLoan, setEditingLoan] = useState<Loan | null>(null);
  const [historyLoan, setHistoryLoan] = useState<Loan | null>(null);
  const [showStrategyModal, setShowStrategyModal] = useState(false);
  const [extraPayment, setExtraPayment] = useState(200);
  const [whatIfLoan, setWhatIfLoan] = useState<Loan | null>(null);
  const [whatIfExtra, setWhatIfExtra] = useState(100);
  const [refinanceLoan, setRefinanceLoan] = useState<Loan | null>(null);
  const [refinanceRate, setRefinanceRate] = useState(0);
  const [refinanceTermYears, setRefinanceTermYears] = useState(15);
  const [refinanceClosingCosts, setRefinanceClosingCosts] = useState(0);

  const [showArchived, setShowArchived] = useState(false);
  const { data: loans, isLoading } = useQuery({
    queryKey: ['loans', showArchived],
    queryFn: () => api.loans.list(showArchived),
  });

  const { data: historyData = [] } = useQuery({
    queryKey: ['loan-history', historyLoan?.id],
    queryFn: () => api.loans.history(historyLoan!.id),
    enabled: !!historyLoan,
  });

  const createMutation = useMutation({
    mutationFn: (data: Omit<Loan, 'id'>) => api.loans.create(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['loans'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
    },
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, data }: { id: number; data: Partial<Loan> }) => api.loans.update(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['loans'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => api.loans.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['loans'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
    },
  });

  const openAddModal = () => {
    setEditingLoan(null);
    setShowModal(true);
  };

  const openEditModal = (loan: Loan) => {
    setEditingLoan(loan);
    setShowModal(true);
  };

  const closeModal = () => {
    setShowModal(false);
    setEditingLoan(null);
  };

  const handleSubmit = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const formData = new FormData(e.currentTarget);

    const loanData = {
      name: formData.get('name') as string,
      type: formData.get('type') as string,
      original_amount: parseFloat(formData.get('original_amount') as string),
      remaining_balance: parseFloat(formData.get('remaining_balance') as string),
      interest_rate: parseFloat(formData.get('interest_rate') as string) || 0,
      monthly_payment: parseFloat(formData.get('monthly_payment') as string) || 0,
      origination_date: formData.get('origination_date') as string || undefined,
      notes: formData.get('notes') as string || undefined,
    };

    if (editingLoan) {
      updateMutation.mutate({ id: editingLoan.id, data: loanData });
    } else {
      createMutation.mutate(loanData);
    }
    closeModal();
  };

  const totalDebt = loans?.reduce((sum, loan) => sum + loan.remaining_balance, 0) || 0;

  // Only loans that actually have a rate and minimum payment can be meaningfully
  // simulated - a loan missing either would otherwise always "win" every
  // priority comparison for the wrong reason.
  const strategyLoans: PayoffStrategyLoan[] = useMemo(
    () => (loans ?? [])
      .filter((l) => l.remaining_balance > 0 && l.monthly_payment && l.monthly_payment > 0)
      .map((l) => ({ id: l.id, name: l.name, balance: l.remaining_balance, rate: l.interest_rate || 0, minPayment: l.monthly_payment! })),
    [loans]
  );

  const avalancheResult = useMemo(
    () => simulatePayoffStrategy(strategyLoans, extraPayment, 'avalanche'),
    [strategyLoans, extraPayment]
  );
  const snowballResult = useMemo(
    () => simulatePayoffStrategy(strategyLoans, extraPayment, 'snowball'),
    [strategyLoans, extraPayment]
  );

  const strategyChartData = useMemo(() => {
    const maxMonth = Math.max(avalancheResult.totalMonths, snowballResult.totalMonths);
    const avalancheByMonth = new Map(avalancheResult.history.map((h) => [h.month, h.totalBalance]));
    const snowballByMonth = new Map(snowballResult.history.map((h) => [h.month, h.totalBalance]));
    const points = [];
    for (let m = 0; m <= maxMonth; m++) {
      points.push({
        month: m,
        avalanche: avalancheByMonth.get(m) ?? 0,
        snowball: snowballByMonth.get(m) ?? 0,
      });
    }
    return points;
  }, [avalancheResult, snowballResult]);

  // Single-loan "what if I paid extra" - a narrower, more common question
  // than the multi-loan strategy comparison above: not "what's the best
  // priority across all my loans" but "what does extra on this one loan
  // actually buy me". Reuses the same calculateAmortization used by each
  // card's own mini payoff chart, just run twice (current payment vs
  // current + extra) so the two can be compared directly.
  const whatIfMonthlyRate = (whatIfLoan?.interest_rate || 0) / 100 / 12;
  const whatIfMinPayment = (whatIfLoan?.remaining_balance || 0) * whatIfMonthlyRate;
  const whatIfValid = !!whatIfLoan && !!whatIfLoan.monthly_payment && whatIfLoan.monthly_payment > whatIfMinPayment;

  const whatIfBaseline = useMemo(
    () => (whatIfValid ? calculateAmortization(whatIfLoan!.remaining_balance, whatIfLoan!.interest_rate || 0, whatIfLoan!.monthly_payment!) : []),
    [whatIfLoan, whatIfValid]
  );
  const whatIfWithExtra = useMemo(
    () => (whatIfValid ? calculateAmortization(whatIfLoan!.remaining_balance, whatIfLoan!.interest_rate || 0, whatIfLoan!.monthly_payment! + whatIfExtra) : []),
    [whatIfLoan, whatIfValid, whatIfExtra]
  );

  const whatIfBaselineMonths = whatIfBaseline.length - 1;
  const whatIfBaselineInterest = whatIfBaseline.reduce((sum, p) => sum + p.interest, 0);
  const whatIfExtraMonths = whatIfWithExtra.length - 1;
  const whatIfExtraInterest = whatIfWithExtra.reduce((sum, p) => sum + p.interest, 0);

  const whatIfChartData = useMemo(() => {
    const maxMonth = Math.max(whatIfBaseline.length, whatIfWithExtra.length) - 1;
    const points = [];
    for (let m = 0; m <= maxMonth; m++) {
      points.push({
        month: m,
        current: whatIfBaseline[m]?.balance ?? 0,
        withExtra: whatIfWithExtra[m]?.balance ?? 0,
      });
    }
    return points;
  }, [whatIfBaseline, whatIfWithExtra]);

  // Refinance comparison: a new rate/term for the same remaining balance,
  // computing the new required monthly payment the same way the Add/Edit
  // Loan form's "Target Payoff Date" helper already does
  // (calculateRequiredPayment), then amortizing both plans the same way the
  // Extra Payment What-If above does, so the two "what does changing X do"
  // tools share identical math rather than two slightly different payoff
  // simulators. Closing costs are treated as cash paid upfront (not rolled
  // into the new balance) so they can be weighed against the interest saved.
  const refinanceTermMonths = Math.round(refinanceTermYears * 12);
  const refinanceValid = !!refinanceLoan && refinanceLoan.remaining_balance > 0 && refinanceRate >= 0 && refinanceTermMonths > 0;
  const refinanceNewPayment = refinanceValid
    ? calculateRequiredPayment(refinanceLoan!.remaining_balance, refinanceRate, refinanceTermMonths)
    : 0;

  const refinanceHasBaseline = !!refinanceLoan?.monthly_payment && !!refinanceLoan?.interest_rate;
  const refinanceBaseline = useMemo(
    () =>
      refinanceHasBaseline
        ? calculateAmortization(refinanceLoan!.remaining_balance, refinanceLoan!.interest_rate!, refinanceLoan!.monthly_payment!)
        : [],
    [refinanceLoan, refinanceHasBaseline]
  );
  const refinanceNew = useMemo(
    () => (refinanceValid ? calculateAmortization(refinanceLoan!.remaining_balance, refinanceRate, refinanceNewPayment) : []),
    [refinanceLoan, refinanceValid, refinanceRate, refinanceNewPayment]
  );

  const refinanceBaselineMonths = refinanceBaseline.length - 1;
  const refinanceBaselineInterest = refinanceBaseline.reduce((sum, p) => sum + p.interest, 0);
  const refinanceNewMonths = refinanceNew.length - 1;
  const refinanceNewInterest = refinanceNew.reduce((sum, p) => sum + p.interest, 0);

  const refinanceMonthlyDelta = refinanceLoan ? refinanceNewPayment - (refinanceLoan.monthly_payment || 0) : 0;
  const refinanceInterestSaved = refinanceHasBaseline ? refinanceBaselineInterest - refinanceNewInterest : 0;
  const refinanceNetSavings = refinanceInterestSaved - refinanceClosingCosts;
  // Only meaningful when the new plan actually lowers the monthly payment -
  // if it doesn't, there's no monthly cash flow to recoup the closing costs
  // from (the loan might still save money overall via total interest, just
  // not via a break-even-on-cash-flow framing).
  const refinanceBreakEvenMonths =
    refinanceMonthlyDelta < -0.01 && refinanceClosingCosts > 0
      ? Math.ceil(refinanceClosingCosts / Math.abs(refinanceMonthlyDelta))
      : null;

  const refinanceChartData = useMemo(() => {
    const maxMonth = Math.max(refinanceBaseline.length, refinanceNew.length) - 1;
    const points = [];
    for (let m = 0; m <= maxMonth; m++) {
      points.push({
        month: m,
        current: refinanceBaseline[m]?.balance ?? 0,
        refinanced: refinanceNew[m]?.balance ?? 0,
      });
    }
    return points;
  }, [refinanceBaseline, refinanceNew]);

  const openRefinanceModal = (loan: Loan) => {
    const baseline =
      loan.monthly_payment && loan.interest_rate
        ? calculateAmortization(loan.remaining_balance, loan.interest_rate, loan.monthly_payment)
        : [];
    const baselineMonths = baseline.length > 1 ? baseline.length - 1 : 360;
    setRefinanceLoan(loan);
    setRefinanceRate(loan.interest_rate || 0);
    setRefinanceTermYears(Math.max(1, Math.round(baselineMonths / 12)));
    setRefinanceClosingCosts(0);
  };

  return (
    <div className="p-6">
      <div className="flex justify-between items-center mb-6">
        <div>
          <h1 className="text-2xl font-bold">Loans & Debt</h1>
          <p className="text-gray-400">
            Total Debt: <span className="text-red-400 font-semibold">{formatMoney(totalDebt)}</span>
          </p>
        </div>
        <div className="flex items-center gap-4">
          <label className="flex items-center gap-2 text-sm text-gray-400">
            <input
              type="checkbox"
              checked={showArchived}
              onChange={(e) => setShowArchived(e.target.checked)}
              className="rounded"
            />
            Show paid-off loans
          </label>
          <div className="flex gap-2">
            {strategyLoans.length >= 2 && (
              <Button variant="secondary" onClick={() => setShowStrategyModal(true)}>
                Compare Payoff Strategies
              </Button>
            )}
            <Button onClick={openAddModal}>
              <Plus size={20} className="mr-2" />
              Add Loan
            </Button>
          </div>
        </div>
      </div>

      {/* Loans Grid */}
      <div className="grid grid-cols-2 gap-4">
        {isLoading ? (
          <div className="col-span-2 text-center text-gray-400 py-8">Loading...</div>
        ) : !loans?.length ? (
          <div className="col-span-2 text-center text-gray-400 py-8">
            No loans. Click "Add Loan" to track one.
          </div>
        ) : (
          loans.map((loan: Loan) => {
            const paidOff = loan.original_amount - loan.remaining_balance;
            const paidPercent = (paidOff / loan.original_amount) * 100;

            return (
              <div
                key={loan.id}
                className={`bg-gray-800 rounded-lg p-4 border flex gap-4 ${loan.archived ? 'border-gray-600 opacity-60' : 'border-gray-700'}`}
              >
                {/* Left side - Loan info */}
                <div className="flex-1 min-w-0">
                  <div className="flex justify-between items-start mb-2">
                    <div>
                      <h3 className="font-semibold text-lg flex items-center gap-2">
                        {loan.name}
                        {!!loan.archived && (
                          <span className="text-xs font-normal bg-gray-700 text-gray-400 px-2 py-0.5 rounded-full">
                            Paid Off
                          </span>
                        )}
                      </h3>
                      <div className="text-sm text-gray-400">{loan.type}</div>
                    </div>
                    <div className="flex gap-1">
                      <button
                        className="p-1 hover:bg-gray-600 rounded"
                        onClick={() => { setWhatIfLoan(loan); setWhatIfExtra(100); }}
                        title="Extra payment what-if"
                      >
                        <Zap size={16} />
                      </button>
                      <button
                        className="p-1 hover:bg-gray-600 rounded"
                        onClick={() => openRefinanceModal(loan)}
                        title="Refinance comparison"
                      >
                        <RefreshCw size={16} />
                      </button>
                      <button
                        className="p-1 hover:bg-gray-600 rounded"
                        onClick={() => setHistoryLoan(loan)}
                        title="Payment history"
                      >
                        <TrendingUp size={16} />
                      </button>
                      <button
                        className="p-1 hover:bg-blue-600 rounded"
                        onClick={() => openEditModal(loan)}
                        title="Edit loan"
                      >
                        <Pencil size={16} />
                      </button>
                      <button
                        className="p-1 hover:bg-red-600 rounded"
                        onClick={() => {
                          if (window.confirm(`Are you sure you want to delete "${loan.name}"?`)) {
                            deleteMutation.mutate(loan.id);
                          }
                        }}
                        title="Delete loan"
                      >
                        <Trash2 size={16} />
                      </button>
                    </div>
                  </div>

                  <div className="text-2xl font-bold text-red-400 mb-2">
                    {formatMoney(loan.remaining_balance)}
                    <span className="text-sm text-gray-400 font-normal ml-2">
                      remaining
                    </span>
                  </div>

                  <ProgressBar
                    value={paidPercent}
                    color={paidPercent >= 100 ? 'success' : 'primary'}
                  />

                  <div className="flex justify-between text-sm text-gray-400 mt-2">
                    <span>{formatMoney(paidOff)} paid ({paidPercent.toFixed(0)}%)</span>
                    <span>of {formatMoney(loan.original_amount)}</span>
                  </div>

                  <div className="grid grid-cols-2 gap-2 mt-3 text-sm">
                    {loan.interest_rate ? (
                      <div className="text-gray-400">
                        Rate: <span className="text-white">{loan.interest_rate}%</span>
                      </div>
                    ) : null}
                    {loan.monthly_payment ? (
                      <div className="text-gray-400">
                        Payment: <span className="text-white">{formatMoney(loan.monthly_payment)}/mo</span>
                      </div>
                    ) : null}
                  </div>
                </div>

                {/* Right side - Amortization chart */}
                <div className="w-48 h-32 flex-shrink-0 border-l border-gray-700 pl-4">
                  <AmortizationChart
                    balance={loan.remaining_balance}
                    rate={loan.interest_rate || 0}
                    monthlyPayment={loan.monthly_payment || 0}
                  />
                </div>
              </div>
            );
          })
        )}
      </div>

      {/* Add/Edit Loan Modal */}
      <Modal isOpen={showModal} onClose={closeModal} title={editingLoan ? 'Edit Loan' : 'Add Loan'}>
        <LoanForm
          loan={editingLoan}
          onSubmit={handleSubmit}
          onCancel={closeModal}
          isPending={createMutation.isPending || updateMutation.isPending}
        />
      </Modal>

      {/* Extra Payment What-If Modal */}
      <Modal
        isOpen={!!whatIfLoan}
        onClose={() => setWhatIfLoan(null)}
        title={`${whatIfLoan?.name ?? ''} - Extra Payment What-If`}
        size="lg"
        confirmOnClose={false}
      >
        {whatIfLoan && whatIfLoan.remaining_balance <= 0 ? (
          <p className="text-green-400 text-sm">This loan is already paid off - nothing to project.</p>
        ) : !whatIfLoan?.monthly_payment || !whatIfLoan?.interest_rate ? (
          <p className="text-gray-400 text-sm">
            Add a monthly payment and interest rate to this loan first to see what extra payments would do.
          </p>
        ) : !whatIfValid ? (
          <p className="text-red-400 text-sm">
            This loan's current monthly payment doesn't even cover the interest it's accruing, so it can never pay
            itself off as-is - raise the payment (or add extra below) before this comparison means anything.
          </p>
        ) : (
          <div className="space-y-6">
            <div className="max-w-xs">
              <Input
                label="Extra Payment per Month"
                type="number"
                step="10"
                min="0"
                value={whatIfExtra}
                onChange={(e) => setWhatIfExtra(Math.max(0, parseFloat(e.target.value) || 0))}
              />
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div className="bg-gray-700/50 rounded-lg p-4 border border-gray-600">
                <h3 className="font-semibold text-gray-300 mb-2">Current Plan</h3>
                <div className="text-sm text-gray-300 space-y-1">
                  <div>{formatMoney(whatIfLoan.monthly_payment)}/mo</div>
                  <div>Debt-free in <span className="text-white font-medium">{formatPayoffTime(whatIfBaselineMonths)}</span></div>
                  <div>Total interest: <span className="text-white font-medium">{formatMoney(whatIfBaselineInterest)}</span></div>
                </div>
              </div>
              <div className="bg-gray-700/50 rounded-lg p-4 border border-green-700">
                <h3 className="font-semibold text-green-400 mb-2">With Extra</h3>
                <div className="text-sm text-gray-300 space-y-1">
                  <div>{formatMoney(whatIfLoan.monthly_payment + whatIfExtra)}/mo</div>
                  <div>Debt-free in <span className="text-white font-medium">{formatPayoffTime(whatIfExtraMonths)}</span></div>
                  <div>Total interest: <span className="text-white font-medium">{formatMoney(whatIfExtraInterest)}</span></div>
                </div>
              </div>
            </div>

            {whatIfExtra > 0 && (
              <p className="text-sm text-center text-gray-400">
                ${whatIfExtra.toLocaleString()} extra a month pays this off{' '}
                <span className="text-white font-medium">{formatPayoffTime(whatIfBaselineMonths - whatIfExtraMonths)} sooner</span>
                {' '}and saves{' '}
                <span className="text-white font-medium">{formatMoney(whatIfBaselineInterest - whatIfExtraInterest)}</span>
                {' '}in interest.
              </p>
            )}

            <ResponsiveContainer width="100%" height={240}>
              <LineChart data={whatIfChartData}>
                <XAxis dataKey="month" stroke="#888" tick={{ fill: '#888', fontSize: 12 }} label={{ value: 'Months', position: 'insideBottom', offset: -5, fill: '#888' }} />
                <YAxis stroke="#888" tick={{ fill: '#888', fontSize: 12 }} tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                  formatter={(value: number, name: string) => [formatMoney(value), name]}
                  labelFormatter={(label) => `Month ${label}`}
                />
                <Line type="monotone" dataKey="current" name="Current Plan" stroke="#9ca3af" strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="withExtra" name="With Extra" stroke="#6bcf7f" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </Modal>

      {/* Refinance Comparison Modal */}
      <Modal
        isOpen={!!refinanceLoan}
        onClose={() => setRefinanceLoan(null)}
        title={`${refinanceLoan?.name ?? ''} - Refinance Comparison`}
        size="lg"
        confirmOnClose={false}
      >
        {refinanceLoan && refinanceLoan.remaining_balance <= 0 ? (
          <p className="text-green-400 text-sm">This loan is already paid off - nothing to refinance.</p>
        ) : (
          <div className="space-y-6">
            <div className="grid grid-cols-3 gap-4 max-w-xl">
              <Input
                label="New Rate (%)"
                type="number"
                step="0.01"
                min="0"
                value={refinanceRate}
                onChange={(e) => setRefinanceRate(Math.max(0, parseFloat(e.target.value) || 0))}
              />
              <Input
                label="New Term (years)"
                type="number"
                step="1"
                min="1"
                value={refinanceTermYears}
                onChange={(e) => setRefinanceTermYears(Math.max(1, parseFloat(e.target.value) || 1))}
              />
              <Input
                label="Closing Costs"
                type="number"
                step="100"
                min="0"
                value={refinanceClosingCosts}
                onChange={(e) => setRefinanceClosingCosts(Math.max(0, parseFloat(e.target.value) || 0))}
              />
            </div>

            <div className={`grid gap-4 ${refinanceHasBaseline ? 'grid-cols-2' : 'grid-cols-1'}`}>
              {refinanceHasBaseline && (
                <div className="bg-gray-700/50 rounded-lg p-4 border border-gray-600">
                  <h3 className="font-semibold text-gray-300 mb-2">Current Loan</h3>
                  <div className="text-sm text-gray-300 space-y-1">
                    <div>{refinanceLoan!.interest_rate}% · {formatMoney(refinanceLoan!.monthly_payment!)}/mo</div>
                    <div>Debt-free in <span className="text-white font-medium">{formatPayoffTime(refinanceBaselineMonths)}</span></div>
                    <div>Total interest: <span className="text-white font-medium">{formatMoney(refinanceBaselineInterest)}</span></div>
                  </div>
                </div>
              )}
              <div className="bg-gray-700/50 rounded-lg p-4 border border-green-700">
                <h3 className="font-semibold text-green-400 mb-2">Refinanced</h3>
                <div className="text-sm text-gray-300 space-y-1">
                  <div>{refinanceRate}% · {formatMoney(refinanceNewPayment)}/mo</div>
                  <div>Debt-free in <span className="text-white font-medium">{formatPayoffTime(refinanceNewMonths)}</span></div>
                  <div>Total interest: <span className="text-white font-medium">{formatMoney(refinanceNewInterest)}</span></div>
                  {refinanceClosingCosts > 0 && (
                    <div>Closing costs: <span className="text-white font-medium">{formatMoney(refinanceClosingCosts)}</span></div>
                  )}
                </div>
              </div>
            </div>

            {!refinanceHasBaseline && (
              <p className="text-xs text-gray-500">
                This loan has no current rate/payment set, so only the refinanced plan is shown - add both to
                the loan to see a side-by-side comparison.
              </p>
            )}

            {refinanceHasBaseline && (
              <div className="text-sm text-center text-gray-300 space-y-1">
                <p>
                  Monthly payment {refinanceMonthlyDelta <= 0 ? 'drops' : 'rises'} by{' '}
                  <span className="text-white font-medium">{formatMoney(Math.abs(refinanceMonthlyDelta))}</span>
                  {' '}and total interest {refinanceInterestSaved >= 0 ? 'saves' : 'costs'}{' '}
                  <span className="text-white font-medium">{formatMoney(Math.abs(refinanceInterestSaved))}</span>
                  {refinanceClosingCosts > 0 && (
                    <>
                      {' '}before closing costs, netting{' '}
                      <span className={refinanceNetSavings >= 0 ? 'text-green-400 font-medium' : 'text-red-400 font-medium'}>
                        {refinanceNetSavings >= 0 ? '+' : '-'}{formatMoney(Math.abs(refinanceNetSavings))}
                      </span>
                      {' '}overall
                    </>
                  )}.
                </p>
                {refinanceBreakEvenMonths !== null && (
                  <p className="text-gray-400">
                    Breaks even on closing costs after{' '}
                    <span className="text-white font-medium">{formatPayoffTime(refinanceBreakEvenMonths)}</span>{' '}
                    of lower payments.
                  </p>
                )}
              </div>
            )}

            {refinanceHasBaseline && (
              <ResponsiveContainer width="100%" height={240}>
                <LineChart data={refinanceChartData}>
                  <XAxis dataKey="month" stroke="#888" tick={{ fill: '#888', fontSize: 12 }} label={{ value: 'Months', position: 'insideBottom', offset: -5, fill: '#888' }} />
                  <YAxis stroke="#888" tick={{ fill: '#888', fontSize: 12 }} tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                    formatter={(value: number, name: string) => [formatMoney(value), name]}
                    labelFormatter={(label) => `Month ${label}`}
                  />
                  <Line type="monotone" dataKey="current" name="Current Loan" stroke="#9ca3af" strokeWidth={2} dot={false} />
                  <Line type="monotone" dataKey="refinanced" name="Refinanced" stroke="#6bcf7f" strokeWidth={2} dot={false} />
                </LineChart>
              </ResponsiveContainer>
            )}
          </div>
        )}
      </Modal>

      {/* Payment History Modal */}
      <Modal
        isOpen={!!historyLoan}
        onClose={() => setHistoryLoan(null)}
        title={`${historyLoan?.name ?? ''} - Actual Payment History`}
        size="lg"
      >
        {historyData.length > 0 ? (
          <>
            <ResponsiveContainer width="100%" height={280}>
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
                  formatter={(value: number) => [formatMoney(value), 'Remaining Balance']}
                  labelFormatter={(label) => formatDate(label)}
                />
                <Line type="stepAfter" dataKey="value" stroke="#ff6b6b" strokeWidth={2} dot={{ r: 3 }} />
              </LineChart>
            </ResponsiveContainer>
            {historyData[historyData.length - 1].value === 0 && (
              <p className="text-center text-green-400 text-sm mt-2">
                Paid off as of {formatDate(historyData[historyData.length - 1].date)}
              </p>
            )}
          </>
        ) : (
          <p className="text-gray-400 text-sm">
            No payments logged for this loan yet. Use "Log Activity" on the Account Activity tab to record payments.
          </p>
        )}
      </Modal>

      {/* Payoff Strategy Comparison Modal */}
      <Modal
        isOpen={showStrategyModal}
        onClose={() => setShowStrategyModal(false)}
        title="Compare Payoff Strategies"
        size="xl"
        confirmOnClose={false}
      >
        <div className="space-y-6">
          <p className="text-sm text-gray-400">
            Avalanche sends extra payments to your highest-interest loan first (minimizes total interest paid).
            Snowball sends it to your smallest-balance loan first (clears individual loans faster). Both assume
            every loan's current minimum payment continues, and that a paid-off loan's minimum rolls into the next target.
          </p>

          <div className="max-w-xs">
            <Input
              label="Extra Payment per Month (beyond minimums)"
              type="number"
              step="10"
              min="0"
              value={extraPayment}
              onChange={(e) => setExtraPayment(Math.max(0, parseFloat(e.target.value) || 0))}
            />
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div className="bg-gray-700/50 rounded-lg p-4 border border-blue-700">
              <h3 className="font-semibold text-blue-400 mb-2">Avalanche (highest rate first)</h3>
              <div className="text-sm text-gray-300 space-y-1">
                <div>Debt-free in <span className="text-white font-medium">{formatPayoffTime(avalancheResult.totalMonths)}</span></div>
                <div>Total interest: <span className="text-white font-medium">{formatMoney(avalancheResult.totalInterest)}</span></div>
              </div>
              <div className="mt-3 space-y-1">
                {avalancheResult.payoffOrder.map((p, i) => (
                  <div key={p.id} className="text-xs text-gray-400 flex justify-between">
                    <span>{i + 1}. {p.name}</span>
                    <span>{formatPayoffTime(p.month)}</span>
                  </div>
                ))}
              </div>
            </div>
            <div className="bg-gray-700/50 rounded-lg p-4 border border-green-700">
              <h3 className="font-semibold text-green-400 mb-2">Snowball (smallest balance first)</h3>
              <div className="text-sm text-gray-300 space-y-1">
                <div>Debt-free in <span className="text-white font-medium">{formatPayoffTime(snowballResult.totalMonths)}</span></div>
                <div>Total interest: <span className="text-white font-medium">{formatMoney(snowballResult.totalInterest)}</span></div>
              </div>
              <div className="mt-3 space-y-1">
                {snowballResult.payoffOrder.map((p, i) => (
                  <div key={p.id} className="text-xs text-gray-400 flex justify-between">
                    <span>{i + 1}. {p.name}</span>
                    <span>{formatPayoffTime(p.month)}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {Math.abs(avalancheResult.totalInterest - snowballResult.totalInterest) > 1 && (
            <p className="text-sm text-center text-gray-400">
              Avalanche saves{' '}
              <span className="text-white font-medium">
                {formatMoney(Math.abs(avalancheResult.totalInterest - snowballResult.totalInterest))}
              </span>{' '}
              in interest over snowball{avalancheResult.totalInterest > snowballResult.totalInterest ? ' (snowball wins here)' : ''}.
            </p>
          )}

          <ResponsiveContainer width="100%" height={260}>
            <LineChart data={strategyChartData}>
              <XAxis dataKey="month" stroke="#888" tick={{ fill: '#888', fontSize: 12 }} label={{ value: 'Months', position: 'insideBottom', offset: -5, fill: '#888' }} />
              <YAxis stroke="#888" tick={{ fill: '#888', fontSize: 12 }} tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} />
              <Tooltip
                contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                formatter={(value: number, name: string) => [formatMoney(value), name]}
                labelFormatter={(label) => `Month ${label}`}
              />
              <Line type="monotone" dataKey="avalanche" name="Avalanche" stroke="#4a90e2" strokeWidth={2} dot={false} />
              <Line type="monotone" dataKey="snowball" name="Snowball" stroke="#6bcf7f" strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </Modal>
    </div>
  );
}
