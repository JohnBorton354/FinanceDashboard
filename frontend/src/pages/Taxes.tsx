import { useState, useMemo } from 'react';
import { useQuery } from '@tanstack/react-query';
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
import { Plus, Trash2, Edit2, Save } from 'lucide-react';
import { api } from '../api/client';
import { Input } from '../components/Input';
import { Select } from '../components/Select';
import { Button } from '../components/Button';
import { Modal } from '../components/Modal';

const FILING_STATUSES = [
  { value: 'Single', label: 'Single' },
  { value: 'Married Filing Jointly', label: 'Married Filing Jointly' },
  { value: 'Married Filing Separately', label: 'Married Filing Separately' },
  { value: 'Head of Household', label: 'Head of Household' },
];

// State Tax Rates (2024)
const STATE_TAX_RATES: Record<string, { rate: number; name: string }> = {
  'AL': { rate: 5.0, name: 'Alabama' },
  'AK': { rate: 0, name: 'Alaska' },
  'AZ': { rate: 2.5, name: 'Arizona' },
  'AR': { rate: 4.4, name: 'Arkansas' },
  'CA': { rate: 9.3, name: 'California' },
  'CO': { rate: 4.4, name: 'Colorado' },
  'CT': { rate: 5.0, name: 'Connecticut' },
  'DE': { rate: 6.6, name: 'Delaware' },
  'FL': { rate: 0, name: 'Florida' },
  'GA': { rate: 5.49, name: 'Georgia' },
  'HI': { rate: 8.25, name: 'Hawaii' },
  'ID': { rate: 5.8, name: 'Idaho' },
  'IL': { rate: 4.95, name: 'Illinois' },
  'IN': { rate: 3.05, name: 'Indiana' },
  'IA': { rate: 5.7, name: 'Iowa' },
  'KS': { rate: 5.7, name: 'Kansas' },
  'KY': { rate: 4.0, name: 'Kentucky' },
  'LA': { rate: 4.25, name: 'Louisiana' },
  'ME': { rate: 7.15, name: 'Maine' },
  'MD': { rate: 5.75, name: 'Maryland' },
  'MA': { rate: 5.0, name: 'Massachusetts' },
  'MI': { rate: 4.25, name: 'Michigan' },
  'MN': { rate: 7.85, name: 'Minnesota' },
  'MS': { rate: 5.0, name: 'Mississippi' },
  'MO': { rate: 4.8, name: 'Missouri' },
  'MT': { rate: 5.9, name: 'Montana' },
  'NE': { rate: 5.84, name: 'Nebraska' },
  'NV': { rate: 0, name: 'Nevada' },
  'NH': { rate: 0, name: 'New Hampshire' },
  'NJ': { rate: 6.37, name: 'New Jersey' },
  'NM': { rate: 5.9, name: 'New Mexico' },
  'NY': { rate: 6.85, name: 'New York' },
  'NC': { rate: 4.75, name: 'North Carolina' },
  'ND': { rate: 1.95, name: 'North Dakota' },
  'OH': { rate: 3.5, name: 'Ohio' },
  'OK': { rate: 4.75, name: 'Oklahoma' },
  'OR': { rate: 9.0, name: 'Oregon' },
  'PA': { rate: 3.07, name: 'Pennsylvania' },
  'RI': { rate: 5.99, name: 'Rhode Island' },
  'SC': { rate: 6.4, name: 'South Carolina' },
  'SD': { rate: 0, name: 'South Dakota' },
  'TN': { rate: 0, name: 'Tennessee' },
  'TX': { rate: 0, name: 'Texas' },
  'UT': { rate: 4.65, name: 'Utah' },
  'VT': { rate: 7.6, name: 'Vermont' },
  'VA': { rate: 5.75, name: 'Virginia' },
  'WA': { rate: 0, name: 'Washington' },
  'WV': { rate: 5.12, name: 'West Virginia' },
  'WI': { rate: 5.3, name: 'Wisconsin' },
  'WY': { rate: 0, name: 'Wyoming' },
  'DC': { rate: 8.95, name: 'Washington D.C.' },
};

// Federal Tax Brackets by Year
const TAX_BRACKETS_BY_YEAR: Record<number, Record<string, Array<{ limit: number; rate: number }>>> = {
  2024: {
    'Single': [
      { limit: 11600, rate: 0.10 }, { limit: 47150, rate: 0.12 }, { limit: 100525, rate: 0.22 },
      { limit: 191950, rate: 0.24 }, { limit: 243725, rate: 0.32 }, { limit: 609350, rate: 0.35 },
      { limit: Infinity, rate: 0.37 },
    ],
    'Married Filing Jointly': [
      { limit: 23200, rate: 0.10 }, { limit: 94300, rate: 0.12 }, { limit: 201050, rate: 0.22 },
      { limit: 383900, rate: 0.24 }, { limit: 487450, rate: 0.32 }, { limit: 731200, rate: 0.35 },
      { limit: Infinity, rate: 0.37 },
    ],
    'Married Filing Separately': [
      { limit: 11600, rate: 0.10 }, { limit: 47150, rate: 0.12 }, { limit: 100525, rate: 0.22 },
      { limit: 191950, rate: 0.24 }, { limit: 243725, rate: 0.32 }, { limit: 365600, rate: 0.35 },
      { limit: Infinity, rate: 0.37 },
    ],
    'Head of Household': [
      { limit: 16550, rate: 0.10 }, { limit: 63100, rate: 0.12 }, { limit: 100500, rate: 0.22 },
      { limit: 191950, rate: 0.24 }, { limit: 243700, rate: 0.32 }, { limit: 609350, rate: 0.35 },
      { limit: Infinity, rate: 0.37 },
    ],
  },
  2025: {
    'Single': [
      { limit: 11925, rate: 0.10 }, { limit: 48475, rate: 0.12 }, { limit: 103350, rate: 0.22 },
      { limit: 197300, rate: 0.24 }, { limit: 250525, rate: 0.32 }, { limit: 626350, rate: 0.35 },
      { limit: Infinity, rate: 0.37 },
    ],
    'Married Filing Jointly': [
      { limit: 23850, rate: 0.10 }, { limit: 96950, rate: 0.12 }, { limit: 206700, rate: 0.22 },
      { limit: 394600, rate: 0.24 }, { limit: 501050, rate: 0.32 }, { limit: 751600, rate: 0.35 },
      { limit: Infinity, rate: 0.37 },
    ],
    'Married Filing Separately': [
      { limit: 11925, rate: 0.10 }, { limit: 48475, rate: 0.12 }, { limit: 103350, rate: 0.22 },
      { limit: 197300, rate: 0.24 }, { limit: 250525, rate: 0.32 }, { limit: 375800, rate: 0.35 },
      { limit: Infinity, rate: 0.37 },
    ],
    'Head of Household': [
      { limit: 17000, rate: 0.10 }, { limit: 64850, rate: 0.12 }, { limit: 103350, rate: 0.22 },
      { limit: 197300, rate: 0.24 }, { limit: 250500, rate: 0.32 }, { limit: 626350, rate: 0.35 },
      { limit: Infinity, rate: 0.37 },
    ],
  },
  2026: {
    'Single': [
      { limit: 12200, rate: 0.10 }, { limit: 49600, rate: 0.12 }, { limit: 105800, rate: 0.22 },
      { limit: 201900, rate: 0.24 }, { limit: 256500, rate: 0.32 }, { limit: 641100, rate: 0.35 },
      { limit: Infinity, rate: 0.37 },
    ],
    'Married Filing Jointly': [
      { limit: 24400, rate: 0.10 }, { limit: 99200, rate: 0.12 }, { limit: 211600, rate: 0.22 },
      { limit: 403800, rate: 0.24 }, { limit: 513000, rate: 0.32 }, { limit: 769200, rate: 0.35 },
      { limit: Infinity, rate: 0.37 },
    ],
    'Married Filing Separately': [
      { limit: 12200, rate: 0.10 }, { limit: 49600, rate: 0.12 }, { limit: 105800, rate: 0.22 },
      { limit: 201900, rate: 0.24 }, { limit: 256500, rate: 0.32 }, { limit: 384600, rate: 0.35 },
      { limit: Infinity, rate: 0.37 },
    ],
    'Head of Household': [
      { limit: 17400, rate: 0.10 }, { limit: 66400, rate: 0.12 }, { limit: 105800, rate: 0.22 },
      { limit: 201900, rate: 0.24 }, { limit: 256500, rate: 0.32 }, { limit: 641100, rate: 0.35 },
      { limit: Infinity, rate: 0.37 },
    ],
  },
};

const STANDARD_DEDUCTIONS_BY_YEAR: Record<number, Record<string, number>> = {
  2024: { 'Single': 14600, 'Married Filing Jointly': 29200, 'Married Filing Separately': 14600, 'Head of Household': 21900 },
  2025: { 'Single': 15000, 'Married Filing Jointly': 30000, 'Married Filing Separately': 15000, 'Head of Household': 22500 },
  2026: { 'Single': 15350, 'Married Filing Jointly': 30700, 'Married Filing Separately': 15350, 'Head of Household': 23050 },
};

type FilingStatus = 'Single' | 'Married Filing Jointly' | 'Married Filing Separately' | 'Head of Household';
type ViewMode = 'calculator' | 'history';

interface TaxYearEntry {
  id?: number;
  year: number;
  grossSalary: number;
  bonusIncome: number;
  otherIncome: number;
  retirement401k: number;
  hsaContribution: number;
  otherDeductions: number;
  filingStatus: FilingStatus;
  state: string;
  stateTaxRate: number;
  cityTaxRate: number;
  federalTaxPaid: number;
  stateTaxPaid: number;
  cityTaxPaid: number;
  ficaTaxPaid: number;
  notes: string;
}

function formatMoney(amount: number): string {
  return `$${amount.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

function calculateFederalTax(taxableIncome: number, filingStatus: FilingStatus, year: number) {
  const brackets = TAX_BRACKETS_BY_YEAR[year]?.[filingStatus] || TAX_BRACKETS_BY_YEAR[2024][filingStatus];
  let tax = 0;
  let previousLimit = 0;

  for (const bracket of brackets) {
    if (taxableIncome <= previousLimit) break;
    const taxableInBracket = Math.min(taxableIncome, bracket.limit) - previousLimit;
    tax += taxableInBracket * bracket.rate;
    previousLimit = bracket.limit;
  }

  return tax;
}

// Local storage for tax history (will be replaced with API when backend is updated)
const TAX_HISTORY_KEY = 'finance_dashboard_tax_history';

function loadTaxHistory(): TaxYearEntry[] {
  try {
    const stored = localStorage.getItem(TAX_HISTORY_KEY);
    return stored ? JSON.parse(stored) : [];
  } catch {
    return [];
  }
}

function saveTaxHistory(entries: TaxYearEntry[]) {
  localStorage.setItem(TAX_HISTORY_KEY, JSON.stringify(entries));
}

export default function Taxes() {
  const [viewMode, setViewMode] = useState<ViewMode>('calculator');
  const [selectedYear, setSelectedYear] = useState(new Date().getFullYear());
  const [grossIncome, setGrossIncome] = useState(100000);
  const [bonusAmount, setBonusAmount] = useState(0);
  const [otherIncome, setOtherIncome] = useState(0);
  const [filingStatus, setFilingStatus] = useState<FilingStatus>('Single');
  const [additionalDeductions, setAdditionalDeductions] = useState(0);
  const [selectedState, setSelectedState] = useState('');
  const [customStateRate, setCustomStateRate] = useState<number | null>(null);
  const [customCityRate, setCustomCityRate] = useState<number | null>(null);
  const [preRetirement401k, setPreRetirement401k] = useState(0);
  const [hsaContribution, setHsaContribution] = useState(0);

  // Tax history state
  const [taxHistory, setTaxHistory] = useState<TaxYearEntry[]>(() => loadTaxHistory());
  const [showAddYear, setShowAddYear] = useState(false);
  const [editingEntry, setEditingEntry] = useState<TaxYearEntry | null>(null);
  const [newEntry, setNewEntry] = useState<Partial<TaxYearEntry>>({
    year: new Date().getFullYear(),
    grossSalary: 0,
    bonusIncome: 0,
    otherIncome: 0,
    retirement401k: 0,
    hsaContribution: 0,
    otherDeductions: 0,
    filingStatus: 'Single',
    state: '',
    stateTaxRate: 0,
    cityTaxRate: 0,
    federalTaxPaid: 0,
    stateTaxPaid: 0,
    cityTaxPaid: 0,
    ficaTaxPaid: 0,
    notes: '',
  });

  const { data: _profile } = useQuery({
    queryKey: ['profile'],
    queryFn: () => api.profile.get(),
  });

  // Get state options
  const stateOptions = useMemo(() => {
    return [
      { value: '', label: 'Select State' },
      ...Object.entries(STATE_TAX_RATES)
        .sort((a, b) => a[1].name.localeCompare(b[1].name))
        .map(([code, data]) => ({
          value: code,
          label: `${data.name} (${data.rate}%)`,
        })),
    ];
  }, []);

  // Calculate effective state and city tax rates
  const stateTaxRate = customStateRate !== null ? customStateRate : (selectedState ? STATE_TAX_RATES[selectedState]?.rate || 0 : 0);
  const cityTaxRate = customCityRate !== null ? customCityRate : 0;

  const calculations = useMemo(() => {
    const totalGrossIncome = grossIncome + bonusAmount + otherIncome;
    const standardDeduction = STANDARD_DEDUCTIONS_BY_YEAR[selectedYear]?.[filingStatus] || 14600;
    const totalDeductions = standardDeduction + additionalDeductions + preRetirement401k + hsaContribution;

    // Regular income for bracket-based taxation
    const regularTaxableIncome = Math.max(0, grossIncome + otherIncome - totalDeductions);

    // Federal tax on regular income
    const regularFederalTax = calculateFederalTax(regularTaxableIncome, filingStatus, selectedYear);

    // Bonus federal tax (22% supplemental rate, 37% over $1M)
    const bonusUnder1M = Math.min(bonusAmount, 1000000);
    const bonusOver1M = Math.max(0, bonusAmount - 1000000);
    const bonusFederalTax = (bonusUnder1M * 0.22) + (bonusOver1M * 0.37);

    const federalTax = regularFederalTax + bonusFederalTax;

    // State and city taxes
    const totalTaxableIncome = regularTaxableIncome + bonusAmount;
    const stateTax = totalTaxableIncome * (stateTaxRate / 100);
    const cityTax = totalTaxableIncome * (cityTaxRate / 100);

    // FICA taxes
    const socialSecurityTax = Math.min(totalGrossIncome, 168600) * 0.062;
    const medicareTax = totalGrossIncome * 0.0145;
    const additionalMedicare = totalGrossIncome > 200000 ? (totalGrossIncome - 200000) * 0.009 : 0;
    const ficaTax = socialSecurityTax + medicareTax + additionalMedicare;

    const totalTax = federalTax + stateTax + cityTax + ficaTax;
    const effectiveRate = totalGrossIncome > 0 ? (totalTax / totalGrossIncome) * 100 : 0;
    const takeHome = totalGrossIncome - totalTax;
    const monthlyTakeHome = takeHome / 12;

    return {
      standardDeduction,
      totalDeductions,
      taxableIncome: totalTaxableIncome,
      regularTaxableIncome,
      federalTax,
      regularFederalTax,
      bonusFederalTax,
      stateTax,
      cityTax,
      socialSecurityTax,
      medicareTax,
      additionalMedicare,
      ficaTax,
      totalTax,
      effectiveRate,
      takeHome,
      monthlyTakeHome,
      totalGrossIncome,
    };
  }, [grossIncome, bonusAmount, otherIncome, filingStatus, additionalDeductions, stateTaxRate, cityTaxRate, preRetirement401k, hsaContribution, selectedYear]);

  // Calculate computed taxes for an entry
  const computeTaxes = (entry: Partial<TaxYearEntry>) => {
    const totalGross = (entry.grossSalary || 0) + (entry.bonusIncome || 0) + (entry.otherIncome || 0);
    const standardDeduction = STANDARD_DEDUCTIONS_BY_YEAR[entry.year || 2024]?.[entry.filingStatus || 'Single'] || 14600;
    const totalDeductions = standardDeduction + (entry.retirement401k || 0) + (entry.hsaContribution || 0) + (entry.otherDeductions || 0);
    const taxableIncome = Math.max(0, totalGross - totalDeductions);

    const federalTax = calculateFederalTax(taxableIncome - (entry.bonusIncome || 0), entry.filingStatus as FilingStatus || 'Single', entry.year || 2024)
      + Math.min(entry.bonusIncome || 0, 1000000) * 0.22
      + Math.max(0, (entry.bonusIncome || 0) - 1000000) * 0.37;

    const stateTax = taxableIncome * ((entry.stateTaxRate || 0) / 100);
    const cityTax = taxableIncome * ((entry.cityTaxRate || 0) / 100);
    const ficaTax = Math.min(totalGross, 168600) * 0.062 + totalGross * 0.0145;

    return { federalTax, stateTax, cityTax, ficaTax, totalGross, taxableIncome };
  };

  const handleSaveEntry = () => {
    const entry: TaxYearEntry = {
      id: editingEntry?.id || Date.now(),
      year: newEntry.year || new Date().getFullYear(),
      grossSalary: newEntry.grossSalary || 0,
      bonusIncome: newEntry.bonusIncome || 0,
      otherIncome: newEntry.otherIncome || 0,
      retirement401k: newEntry.retirement401k || 0,
      hsaContribution: newEntry.hsaContribution || 0,
      otherDeductions: newEntry.otherDeductions || 0,
      filingStatus: (newEntry.filingStatus as FilingStatus) || 'Single',
      state: newEntry.state || '',
      stateTaxRate: newEntry.stateTaxRate || 0,
      cityTaxRate: newEntry.cityTaxRate || 0,
      federalTaxPaid: newEntry.federalTaxPaid || 0,
      stateTaxPaid: newEntry.stateTaxPaid || 0,
      cityTaxPaid: newEntry.cityTaxPaid || 0,
      ficaTaxPaid: newEntry.ficaTaxPaid || 0,
      notes: newEntry.notes || '',
    };

    let updated: TaxYearEntry[];
    if (editingEntry) {
      updated = taxHistory.map(e => e.id === editingEntry.id ? entry : e);
    } else {
      updated = [...taxHistory.filter(e => e.year !== entry.year), entry];
    }

    updated.sort((a, b) => b.year - a.year);
    setTaxHistory(updated);
    saveTaxHistory(updated);
    setShowAddYear(false);
    setEditingEntry(null);
    setNewEntry({
      year: new Date().getFullYear(),
      grossSalary: 0,
      bonusIncome: 0,
      otherIncome: 0,
      retirement401k: 0,
      hsaContribution: 0,
      otherDeductions: 0,
      filingStatus: 'Single',
      state: '',
      stateTaxRate: 0,
      cityTaxRate: 0,
      federalTaxPaid: 0,
      stateTaxPaid: 0,
      cityTaxPaid: 0,
      ficaTaxPaid: 0,
      notes: '',
    });
  };

  const handleDeleteEntry = (id: number) => {
    if (window.confirm('Delete this tax year entry?')) {
      const updated = taxHistory.filter(e => e.id !== id);
      setTaxHistory(updated);
      saveTaxHistory(updated);
    }
  };

  const handleEditEntry = (entry: TaxYearEntry) => {
    setEditingEntry(entry);
    setNewEntry({ ...entry });
    setShowAddYear(true);
  };

  const handleComputeTaxes = () => {
    const computed = computeTaxes(newEntry);
    setNewEntry(prev => ({
      ...prev,
      federalTaxPaid: Math.round(computed.federalTax * 100) / 100,
      stateTaxPaid: Math.round(computed.stateTax * 100) / 100,
      cityTaxPaid: Math.round(computed.cityTax * 100) / 100,
      ficaTaxPaid: Math.round(computed.ficaTax * 100) / 100,
    }));
  };

  // Historical chart data
  const historicalChartData = taxHistory.map(entry => {
    const totalGross = entry.grossSalary + entry.bonusIncome + entry.otherIncome;
    const totalTax = entry.federalTaxPaid + entry.stateTaxPaid + entry.cityTaxPaid + entry.ficaTaxPaid;
    return {
      year: entry.year,
      income: totalGross,
      totalTax,
      takeHome: totalGross - totalTax,
      federalTax: entry.federalTaxPaid,
      stateTax: entry.stateTaxPaid,
      cityTax: entry.cityTaxPaid,
      ficaTax: entry.ficaTaxPaid,
      effectiveRate: totalGross > 0 ? ((totalTax / totalGross) * 100).toFixed(1) : '0',
    };
  }).reverse();

  const chartData = [
    { name: 'Federal Tax', value: calculations.federalTax, color: '#4a90e2' },
    { name: 'State Tax', value: calculations.stateTax, color: '#6bcf7f' },
    { name: 'City Tax', value: calculations.cityTax, color: '#9b59b6' },
    { name: 'Social Security', value: calculations.socialSecurityTax, color: '#ffd93d' },
    { name: 'Medicare', value: calculations.medicareTax + calculations.additionalMedicare, color: '#ff6b6b' },
  ].filter(item => item.value > 0);

  const brackets = TAX_BRACKETS_BY_YEAR[selectedYear]?.[filingStatus] || TAX_BRACKETS_BY_YEAR[2024][filingStatus];
  const bracketData = brackets.map((bracket, i, arr) => {
    const prevLimit = i === 0 ? 0 : arr[i - 1].limit;
    return {
      range: `$${prevLimit.toLocaleString()} - ${bracket.limit === Infinity ? '∞' : '$' + bracket.limit.toLocaleString()}`,
      rate: bracket.rate * 100,
    };
  });

  return (
    <div className="p-6 space-y-6">
      <div className="flex justify-between items-center">
        <h1 className="text-2xl font-bold">Tax Calculator</h1>
        <Select
          value={String(selectedYear)}
          onChange={(e) => setSelectedYear(parseInt(e.target.value))}
          options={[2024, 2025, 2026].map(y => ({ value: String(y), label: `Tax Year ${y}` }))}
        />
      </div>

      {/* View Mode Tabs */}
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
        <div className="grid grid-cols-3 gap-6">
          {/* Left: Inputs */}
          <div className="space-y-4">
            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
              <h2 className="text-lg font-semibold mb-4">Income</h2>
              <div className="space-y-3">
                <div>
                  <label className="block text-sm text-gray-400 mb-1">Gross Annual Salary</label>
                  <Input
                    type="number"
                    value={grossIncome}
                    onChange={(e) => setGrossIncome(parseFloat(e.target.value) || 0)}
                  />
                </div>
                <div>
                  <label className="block text-sm text-gray-400 mb-1">Bonus Amount</label>
                  <Input
                    type="number"
                    value={bonusAmount}
                    onChange={(e) => setBonusAmount(parseFloat(e.target.value) || 0)}
                  />
                  <div className="text-xs text-gray-500 mt-1">Taxed at 22% federal supplemental rate</div>
                </div>
                <div>
                  <label className="block text-sm text-gray-400 mb-1">Other Income</label>
                  <Input
                    type="number"
                    value={otherIncome}
                    onChange={(e) => setOtherIncome(parseFloat(e.target.value) || 0)}
                  />
                </div>
                <Select
                  label="Filing Status"
                  value={filingStatus}
                  onChange={(e) => setFilingStatus(e.target.value as FilingStatus)}
                  options={FILING_STATUSES}
                />
              </div>
            </div>

            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
              <h2 className="text-lg font-semibold mb-4">Deductions</h2>
              <div className="space-y-3">
                <div className="text-sm text-gray-400">
                  Standard Deduction: {formatMoney(calculations.standardDeduction)}
                </div>
                <div>
                  <label className="block text-sm text-gray-400 mb-1">401(k) Contribution</label>
                  <Input
                    type="number"
                    value={preRetirement401k}
                    onChange={(e) => setPreRetirement401k(parseFloat(e.target.value) || 0)}
                  />
                </div>
                <div>
                  <label className="block text-sm text-gray-400 mb-1">HSA Contribution</label>
                  <Input
                    type="number"
                    value={hsaContribution}
                    onChange={(e) => setHsaContribution(parseFloat(e.target.value) || 0)}
                  />
                </div>
                <div>
                  <label className="block text-sm text-gray-400 mb-1">Other Deductions</label>
                  <Input
                    type="number"
                    value={additionalDeductions}
                    onChange={(e) => setAdditionalDeductions(parseFloat(e.target.value) || 0)}
                  />
                </div>
              </div>
            </div>

            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
              <h2 className="text-lg font-semibold mb-4">State & City Tax</h2>
              <div className="space-y-3">
                <Select
                  label="State"
                  value={selectedState}
                  onChange={(e) => {
                    setSelectedState(e.target.value);
                    setCustomStateRate(STATE_TAX_RATES[e.target.value]?.rate || null);
                  }}
                  options={stateOptions}
                />
                <div>
                  <label className="block text-sm text-gray-400 mb-1">State Tax Rate (%)</label>
                  <Input
                    type="number"
                    step="0.01"
                    value={stateTaxRate}
                    onChange={(e) => setCustomStateRate(parseFloat(e.target.value) || 0)}
                  />
                </div>
                <div>
                  <label className="block text-sm text-gray-400 mb-1">City Tax Rate (%)</label>
                  <Input
                    type="number"
                    step="0.01"
                    value={cityTaxRate}
                    onChange={(e) => setCustomCityRate(parseFloat(e.target.value) || 0)}
                  />
                </div>
              </div>
            </div>
          </div>

          {/* Middle: Results */}
          <div className="space-y-4">
            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
              <h2 className="text-lg font-semibold mb-4">Tax Summary</h2>
              <div className="space-y-2">
                <div className="flex justify-between">
                  <span className="text-gray-400">Salary</span>
                  <span className="font-semibold">{formatMoney(grossIncome)}</span>
                </div>
                {bonusAmount > 0 && (
                  <div className="flex justify-between">
                    <span className="text-gray-400">Bonus</span>
                    <span className="font-semibold">{formatMoney(bonusAmount)}</span>
                  </div>
                )}
                {otherIncome > 0 && (
                  <div className="flex justify-between">
                    <span className="text-gray-400">Other Income</span>
                    <span className="font-semibold">{formatMoney(otherIncome)}</span>
                  </div>
                )}
                <div className="flex justify-between border-t border-gray-700 pt-2">
                  <span className="text-gray-400">Total Gross Income</span>
                  <span className="font-semibold">{formatMoney(calculations.totalGrossIncome)}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-400">Total Deductions</span>
                  <span className="font-semibold text-green-400">-{formatMoney(calculations.totalDeductions)}</span>
                </div>
                <div className="flex justify-between border-t border-gray-700 pt-2">
                  <span className="text-gray-400">Taxable Income</span>
                  <span className="font-semibold">{formatMoney(calculations.taxableIncome)}</span>
                </div>
              </div>
            </div>

            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
              <h2 className="text-lg font-semibold mb-4">Tax Breakdown</h2>
              <div className="space-y-2">
                <div className="flex justify-between">
                  <span className="text-gray-400">Federal Tax</span>
                  <span className="font-semibold text-red-400">{formatMoney(calculations.federalTax)}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-400">State Tax ({stateTaxRate}%)</span>
                  <span className="font-semibold text-red-400">{formatMoney(calculations.stateTax)}</span>
                </div>
                {calculations.cityTax > 0 && (
                  <div className="flex justify-between">
                    <span className="text-gray-400">City Tax ({cityTaxRate}%)</span>
                    <span className="font-semibold text-red-400">{formatMoney(calculations.cityTax)}</span>
                  </div>
                )}
                <div className="flex justify-between">
                  <span className="text-gray-400">FICA</span>
                  <span className="font-semibold text-red-400">{formatMoney(calculations.ficaTax)}</span>
                </div>
                <div className="flex justify-between border-t border-gray-700 pt-2">
                  <span className="text-gray-400 font-semibold">Total Tax</span>
                  <span className="font-bold text-red-400">{formatMoney(calculations.totalTax)}</span>
                </div>
              </div>
            </div>

            <div className="bg-green-900/30 rounded-lg p-4 border border-green-700">
              <h2 className="text-lg font-semibold mb-4 text-green-400">Take Home</h2>
              <div className="space-y-2">
                <div className="flex justify-between">
                  <span className="text-gray-300">Annual</span>
                  <span className="font-bold text-2xl text-green-400">{formatMoney(calculations.takeHome)}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-300">Monthly</span>
                  <span className="font-semibold text-green-400">{formatMoney(calculations.monthlyTakeHome)}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-300">Effective Tax Rate</span>
                  <span className="font-semibold">{calculations.effectiveRate.toFixed(2)}%</span>
                </div>
              </div>
            </div>
          </div>

          {/* Right: Charts */}
          <div className="space-y-4">
            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
              <h2 className="text-lg font-semibold mb-4">Tax Distribution</h2>
              <ResponsiveContainer width="100%" height={200}>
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

            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
              <h2 className="text-lg font-semibold mb-4">{selectedYear} Tax Brackets ({filingStatus})</h2>
              <div className="space-y-2 text-sm">
                {bracketData.map((bracket, i) => (
                  <div key={i} className="flex justify-between">
                    <span className="text-gray-400">{bracket.range}</span>
                    <span className="font-semibold">{bracket.rate}%</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {viewMode === 'history' && (
        <>
          <div className="flex justify-end mb-4">
            <Button onClick={() => setShowAddYear(true)}>
              <Plus size={20} className="mr-2" />
              Add Tax Year
            </Button>
          </div>

          {/* Historical Chart */}
          {historicalChartData.length > 0 && (
            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
              <h2 className="text-lg font-semibold mb-4">Income & Taxes Over Time</h2>
              <ResponsiveContainer width="100%" height={300}>
                <LineChart data={historicalChartData}>
                  <XAxis dataKey="year" stroke="#888" />
                  <YAxis stroke="#888" tickFormatter={(v) => `$${(v/1000).toFixed(0)}k`} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                    formatter={(value: number) => [formatMoney(value)]}
                  />
                  <Legend />
                  <Line type="monotone" dataKey="income" name="Gross Income" stroke="#4a90e2" strokeWidth={2} />
                  <Line type="monotone" dataKey="takeHome" name="Take Home" stroke="#6bcf7f" strokeWidth={2} />
                  <Line type="monotone" dataKey="totalTax" name="Total Tax" stroke="#ff6b6b" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}

          {/* Historical Table */}
          <div className="bg-gray-800 rounded-lg border border-gray-700 overflow-hidden">
            <table className="w-full">
              <thead className="bg-gray-700">
                <tr>
                  <th className="text-left p-3">Year</th>
                  <th className="text-right p-3">Gross Income</th>
                  <th className="text-right p-3">Federal Tax</th>
                  <th className="text-right p-3">State Tax</th>
                  <th className="text-right p-3">City Tax</th>
                  <th className="text-right p-3">FICA</th>
                  <th className="text-right p-3">Total Tax</th>
                  <th className="text-right p-3">Take Home</th>
                  <th className="text-right p-3">Eff. Rate</th>
                  <th className="text-center p-3">Actions</th>
                </tr>
              </thead>
              <tbody>
                {taxHistory.length === 0 ? (
                  <tr>
                    <td colSpan={10} className="p-4 text-center text-gray-400">
                      No tax history. Click "Add Tax Year" to enter your first year.
                    </td>
                  </tr>
                ) : (
                  taxHistory.map((entry) => {
                    const totalGross = entry.grossSalary + entry.bonusIncome + entry.otherIncome;
                    const totalTax = entry.federalTaxPaid + entry.stateTaxPaid + entry.cityTaxPaid + entry.ficaTaxPaid;
                    const takeHome = totalGross - totalTax;
                    const effectiveRate = totalGross > 0 ? ((totalTax / totalGross) * 100).toFixed(1) : '0';

                    return (
                      <tr key={entry.id} className="border-t border-gray-700 hover:bg-gray-700/50">
                        <td className="p-3 font-semibold">{entry.year}</td>
                        <td className="p-3 text-right">{formatMoney(totalGross)}</td>
                        <td className="p-3 text-right text-red-400">{formatMoney(entry.federalTaxPaid)}</td>
                        <td className="p-3 text-right text-red-400">{formatMoney(entry.stateTaxPaid)}</td>
                        <td className="p-3 text-right text-red-400">{formatMoney(entry.cityTaxPaid)}</td>
                        <td className="p-3 text-right text-red-400">{formatMoney(entry.ficaTaxPaid)}</td>
                        <td className="p-3 text-right text-red-400 font-semibold">{formatMoney(totalTax)}</td>
                        <td className="p-3 text-right text-green-400 font-semibold">{formatMoney(takeHome)}</td>
                        <td className="p-3 text-right">{effectiveRate}%</td>
                        <td className="p-3 text-center">
                          <button className="p-1 hover:bg-gray-600 rounded mr-1" onClick={() => handleEditEntry(entry)}>
                            <Edit2 size={16} />
                          </button>
                          <button className="p-1 hover:bg-red-600 rounded" onClick={() => handleDeleteEntry(entry.id!)}>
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

          {/* Tax Breakdown by Year */}
          {historicalChartData.length > 0 && (
            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
              <h2 className="text-lg font-semibold mb-4">Tax Breakdown by Year</h2>
              <ResponsiveContainer width="100%" height={250}>
                <BarChart data={historicalChartData}>
                  <XAxis dataKey="year" stroke="#888" />
                  <YAxis stroke="#888" tickFormatter={(v) => `$${(v/1000).toFixed(0)}k`} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                    formatter={(value: number) => [formatMoney(value)]}
                  />
                  <Legend />
                  <Bar dataKey="federalTax" name="Federal" stackId="tax" fill="#4a90e2" />
                  <Bar dataKey="stateTax" name="State" stackId="tax" fill="#6bcf7f" />
                  <Bar dataKey="cityTax" name="City" stackId="tax" fill="#9b59b6" />
                  <Bar dataKey="ficaTax" name="FICA" stackId="tax" fill="#ffd93d" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </>
      )}

      {/* Add/Edit Tax Year Modal */}
      <Modal
        isOpen={showAddYear}
        onClose={() => {
          setShowAddYear(false);
          setEditingEntry(null);
        }}
        title={editingEntry ? `Edit Tax Year ${editingEntry.year}` : 'Add Tax Year'}
        size="lg"
      >
        <div className="space-y-4">
          <div className="grid grid-cols-3 gap-4">
            <Input
              label="Tax Year"
              type="number"
              value={newEntry.year}
              onChange={(e) => setNewEntry(prev => ({ ...prev, year: parseInt(e.target.value) }))}
            />
            <Select
              label="Filing Status"
              value={newEntry.filingStatus || 'Single'}
              onChange={(e) => setNewEntry(prev => ({ ...prev, filingStatus: e.target.value as FilingStatus }))}
              options={FILING_STATUSES}
            />
            <Select
              label="State"
              value={newEntry.state || ''}
              onChange={(e) => setNewEntry(prev => ({
                ...prev,
                state: e.target.value,
                stateTaxRate: STATE_TAX_RATES[e.target.value]?.rate || prev.stateTaxRate
              }))}
              options={stateOptions}
            />
          </div>

          <div className="border-t border-gray-700 pt-4">
            <h3 className="font-semibold mb-3">Income</h3>
            <div className="grid grid-cols-3 gap-4">
              <Input
                label="Gross Salary"
                type="number"
                value={newEntry.grossSalary}
                onChange={(e) => setNewEntry(prev => ({ ...prev, grossSalary: parseFloat(e.target.value) || 0 }))}
              />
              <Input
                label="Bonus Income"
                type="number"
                value={newEntry.bonusIncome}
                onChange={(e) => setNewEntry(prev => ({ ...prev, bonusIncome: parseFloat(e.target.value) || 0 }))}
              />
              <Input
                label="Other Income"
                type="number"
                value={newEntry.otherIncome}
                onChange={(e) => setNewEntry(prev => ({ ...prev, otherIncome: parseFloat(e.target.value) || 0 }))}
              />
            </div>
          </div>

          <div className="border-t border-gray-700 pt-4">
            <h3 className="font-semibold mb-3">Deductions</h3>
            <div className="grid grid-cols-3 gap-4">
              <Input
                label="401(k) Contributions"
                type="number"
                value={newEntry.retirement401k}
                onChange={(e) => setNewEntry(prev => ({ ...prev, retirement401k: parseFloat(e.target.value) || 0 }))}
              />
              <Input
                label="HSA Contributions"
                type="number"
                value={newEntry.hsaContribution}
                onChange={(e) => setNewEntry(prev => ({ ...prev, hsaContribution: parseFloat(e.target.value) || 0 }))}
              />
              <Input
                label="Other Deductions"
                type="number"
                value={newEntry.otherDeductions}
                onChange={(e) => setNewEntry(prev => ({ ...prev, otherDeductions: parseFloat(e.target.value) || 0 }))}
              />
            </div>
          </div>

          <div className="border-t border-gray-700 pt-4">
            <div className="flex justify-between items-center mb-3">
              <h3 className="font-semibold">Taxes Paid</h3>
              <Button variant="secondary" size="sm" onClick={handleComputeTaxes}>
                Compute Taxes
              </Button>
            </div>
            <div className="grid grid-cols-4 gap-4">
              <Input
                label="Federal Tax Paid"
                type="number"
                value={newEntry.federalTaxPaid}
                onChange={(e) => setNewEntry(prev => ({ ...prev, federalTaxPaid: parseFloat(e.target.value) || 0 }))}
              />
              <Input
                label="State Tax Paid"
                type="number"
                value={newEntry.stateTaxPaid}
                onChange={(e) => setNewEntry(prev => ({ ...prev, stateTaxPaid: parseFloat(e.target.value) || 0 }))}
              />
              <Input
                label="City Tax Paid"
                type="number"
                value={newEntry.cityTaxPaid}
                onChange={(e) => setNewEntry(prev => ({ ...prev, cityTaxPaid: parseFloat(e.target.value) || 0 }))}
              />
              <Input
                label="FICA Paid"
                type="number"
                value={newEntry.ficaTaxPaid}
                onChange={(e) => setNewEntry(prev => ({ ...prev, ficaTaxPaid: parseFloat(e.target.value) || 0 }))}
              />
            </div>
            <div className="grid grid-cols-2 gap-4 mt-3">
              <Input
                label="State Tax Rate (%)"
                type="number"
                step="0.01"
                value={newEntry.stateTaxRate}
                onChange={(e) => setNewEntry(prev => ({ ...prev, stateTaxRate: parseFloat(e.target.value) || 0 }))}
              />
              <Input
                label="City Tax Rate (%)"
                type="number"
                step="0.01"
                value={newEntry.cityTaxRate}
                onChange={(e) => setNewEntry(prev => ({ ...prev, cityTaxRate: parseFloat(e.target.value) || 0 }))}
              />
            </div>
          </div>

          <div className="border-t border-gray-700 pt-4">
            <Input
              label="Notes"
              value={newEntry.notes}
              onChange={(e) => setNewEntry(prev => ({ ...prev, notes: e.target.value }))}
            />
          </div>

          <div className="flex gap-2 pt-4">
            <Button variant="success" className="flex-1" onClick={handleSaveEntry}>
              <Save size={20} className="mr-2" />
              {editingEntry ? 'Save Changes' : 'Add Tax Year'}
            </Button>
            <Button variant="secondary" onClick={() => { setShowAddYear(false); setEditingEntry(null); }}>
              Cancel
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
