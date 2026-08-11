import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Plus, Trash2, Pencil } from 'lucide-react';
import { AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts';
import { api } from '../api/client';
import { Button } from '../components/Button';
import { Modal } from '../components/Modal';
import { Input } from '../components/Input';
import { Select } from '../components/Select';
import { ProgressBar } from '../components/ProgressBar';
import type { Loan } from '../types';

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
  const target = new Date(targetDate);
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

  const { data: loans, isLoading } = useQuery({
    queryKey: ['loans'],
    queryFn: () => api.loans.list(),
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

  return (
    <div className="p-6">
      <div className="flex justify-between items-center mb-6">
        <div>
          <h1 className="text-2xl font-bold">Loans & Debt</h1>
          <p className="text-gray-400">
            Total Debt: <span className="text-red-400 font-semibold">{formatMoney(totalDebt)}</span>
          </p>
        </div>
        <Button onClick={openAddModal}>
          <Plus size={20} className="mr-2" />
          Add Loan
        </Button>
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
                className="bg-gray-800 rounded-lg p-4 border border-gray-700 flex gap-4"
              >
                {/* Left side - Loan info */}
                <div className="flex-1 min-w-0">
                  <div className="flex justify-between items-start mb-2">
                    <div>
                      <h3 className="font-semibold text-lg">{loan.name}</h3>
                      <div className="text-sm text-gray-400">{loan.type}</div>
                    </div>
                    <div className="flex gap-1">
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
    </div>
  );
}
