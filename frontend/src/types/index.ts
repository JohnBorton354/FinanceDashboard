export interface Transaction {
  id: number;
  date: string;
  amount: number;
  description: string;
  type: 'Income' | 'Expense' | 'Contribution';
  category: string;
  subcategory?: string;
}

export interface TransactionCreate {
  date: string;
  amount: number;
  description: string;
  type: 'Income' | 'Expense' | 'Contribution';
  category: string;
  subcategory?: string;
}

export interface SavingsAccount {
  id: number;
  name: string;
  bank?: string;
  balance: number;
  interest_rate?: number;
  account_type?: string;
  opened_date?: string;
  notes?: string;
  show_on_home?: number;
  goal_amount?: number;
}

export interface Loan {
  id: number;
  name: string;
  type: string;
  original_amount: number;
  remaining_balance: number;
  interest_rate?: number;
  monthly_payment?: number;
  origination_date?: string;
  notes?: string;
}

export interface Subscription {
  id: number;
  description: string;
  amount: number;
  type: string;
  category: string;
  subcategory?: string;
  frequency: string;
  start_date: string;
  end_date?: string;
  is_active: number;
  notes?: string;
  last_generated_date?: string;
}

export interface Portfolio {
  id: number;
  name: string;
  count_in_networth?: number;
  cash_balance?: number;
}

export interface StockHolding {
  id: number;
  symbol: string;
  shares: number;
  purchase_price: number;
  purchase_date?: string;
  portfolio_id?: number;
  notes?: string;
}

export interface CryptoHolding {
  id: number;
  coin_id: string;
  symbol: string;
  amount: number;
  purchase_price: number;
  purchase_date?: string;
  portfolio_id?: number;
  notes?: string;
}

export interface Budget {
  category: string;
  amount: number;
}

export interface DashboardSummary {
  total_income: number;
  total_expenses: number;
  net_savings: number;
  net_worth: number;
  total_savings: number;
  total_investments: number;
  total_debt: number;
}

export interface NetWorthDataPoint {
  date: string;
  value: number;
}

export interface SpendingByCategory {
  category: string;
  amount: number;
}

export interface Profile {
  name?: string;
  email?: string;
  birthday?: string;
  filing_status?: string;
  state?: string;
  retirement_age?: number;
  current_age?: number;
  emergency_fund_months?: string;
  emergency_fund_account?: string;
  // Offline mode settings
  disable_stock_discovery?: boolean;
  disable_crypto_discovery?: boolean;
  disable_live_prices?: boolean;
}

export interface StockQuote {
  symbol: string;
  price: number;
  name?: string;
  change?: number;
  changePercent?: number;
  marketCap?: number;
  pe?: number;
  pb?: number;
  dividendYield?: number;
  fiftyTwoWeekHigh?: number;
  fiftyTwoWeekLow?: number;
  sector?: string;
  lastUpdated?: string;
}

export interface CachedStockData {
  symbol: string;
  name: string;
  sector: string;
  price?: number;
  change?: number;
  changePercent?: number;
  marketCap?: number;
  lastUpdated?: string;
}

export interface Asset {
  id: number;
  name: string;
  category: string;
  purchase_date?: string;
  purchase_price: number;
  current_value: number;
  notes?: string;
}

export interface TaxYearSettings {
  filing_status: string;
  dependents: number;
  deduction_type: 'standard' | 'itemized';
  other_credits: number;
}

export interface TaxJob {
  id: number;
  label: string;
  state: string;
  city: string;
  start_date?: string | null;
  end_date?: string | null;
  salary: number;
  bonus: number;
  other_income: number;
  retirement_contrib: number;
  hsa_contrib: number;
  ira_contrib: number;
  other_pretax: number;
  mortgage_interest: number;
  salt: number;
  charitable: number;
  medical: number;
  other_itemized: number;
}

export interface TaxBracket {
  limit: number | null;
  rate: number;
}

export interface StateRateInfo {
  flat_rate: number | null;
  brackets: TaxBracket[];
}

export interface TaxJobBreakdown {
  id: number;
  label: string;
  state: string;
  city: string;
  gross_income: number;
  allocated_federal_fica: number;
  state_tax: number;
  city_tax: number;
  total_tax: number;
  take_home: number;
  state_rate: StateRateInfo;
}

export interface FederalBracketDetail {
  bracket_start: number;
  bracket_end: number | null;
  rate: number;
  taxed_amount: number;
  tax: number;
}

export interface BonusTaxDetail {
  amount_under_1m: number;
  rate_under_1m: number;
  tax_under_1m: number;
  amount_over_1m: number;
  rate_over_1m: number;
  tax_over_1m: number;
}

export interface FederalTaxDetail {
  brackets: FederalBracketDetail[];
  regular_tax: number;
  bonus: BonusTaxDetail | null;
  credits: number;
}

export interface SocialSecurityDetail {
  wage_base: number;
  taxable_amount: number;
  rate: number;
  tax: number;
  capped: boolean;
}

export interface MedicareAdditionalDetail {
  threshold: number;
  amount_over_threshold: number;
  rate: number;
  tax: number;
}

export interface MedicareDetail {
  taxable_amount: number;
  rate: number;
  tax: number;
  additional: MedicareAdditionalDetail | null;
}

export interface TaxCalculation {
  year: number;
  gross_income: number;
  agi: number;
  taxable_income: number;
  federal_tax: number;
  state_tax: number;
  city_tax: number;
  social_security: number;
  medicare: number;
  fica: number;
  total_tax: number;
  credits: number;
  take_home: number;
  effective_rate: number;
  jobs: TaxJobBreakdown[];
  federal_tax_detail: FederalTaxDetail;
  social_security_detail: SocialSecurityDetail;
  medicare_detail: MedicareDetail;
}

export interface TaxYearDetail {
  settings: TaxYearSettings;
  jobs: TaxJob[];
  calculation: TaxCalculation;
  federal_brackets: TaxBracket[];
}

export interface ImportSource {
  id: number;
  name: string;
  source_type: 'credit_card' | 'income_statement' | 'other';
  created_at?: string;
}

export interface ImportHistoryEntry {
  id: number;
  import_source_id: number;
  filename: string;
  file_hash: string;
  row_count: number;
  date_range_start?: string;
  date_range_end?: string;
  created_at?: string;
}

export interface ImportGap {
  gap_start: string;
  gap_end: string;
}
