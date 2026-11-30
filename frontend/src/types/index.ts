export interface Transaction {
  id: number;
  date: string;
  amount: number;
  description: string;
  type: 'Income' | 'Expense' | 'Contribution';
  category: string;
  subcategory?: string;
  import_source_id?: number | null;
  source?: string | null;
  // amount stays the original/gross charge (credit card points/cash back are
  // earned on this); reimbursed_total/net_amount reflect anything logged
  // against it via api.reimbursements - net_amount is what dashboard/budget/
  // spending totals should sum instead of amount.
  reimbursed_total: number;
  net_amount: number;
}

export interface Reimbursement {
  id: number;
  transaction_id: number;
  date: string;
  amount: number;
  notes?: string | null;
}

export interface ReimbursementCreate {
  date: string;
  amount: number;
  notes?: string;
}

export interface TransactionCreate {
  date: string;
  amount: number;
  description: string;
  type: 'Income' | 'Expense' | 'Contribution';
  category: string;
  subcategory?: string;
  import_source_id?: number | null;
}

export interface CategoryPrediction {
  description: string;
  type: 'Income' | 'Expense' | 'Contribution';
  category: string;
  subcategory?: string | null;
  // 'exact' (same description seen before) | 'normalized' (same merchant,
  // different store number/POS prefix, or a substring match) | 'fuzzy'
  // (similarity-scored guess - render less confidently than the others).
  confidence?: 'exact' | 'normalized' | 'fuzzy' | null;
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
  archived?: number;
  // Mortgage-only cost-of-ownership fields (0/unused for every other loan
  // type) - home_value is the current value, grown/shrunk forward for the
  // equity chart by home_appreciation_rate (percent per year, can be
  // negative for depreciation; 0 means flat).
  home_value?: number;
  home_appreciation_rate?: number;
  // property_tax_rate/home_insurance_rate/upkeep_rate are each a percent of
  // home_value per year (e.g. 1.25), not a dollar amount - the annual figure
  // is computed on the fly, not stored. home_insurance_annual/upkeep_monthly
  // are the flat-dollar alternative for insurance/upkeep (whichever the
  // form's mode toggle was set to - a nonzero rate takes precedence over
  // the dollar figure). HOA is dollar-only.
  property_tax_rate?: number;
  home_insurance_annual?: number;
  home_insurance_rate?: number;
  hoa_monthly?: number;
  upkeep_monthly?: number;
  upkeep_rate?: number;
}

export interface Subscription {
  id: number;
  description: string;
  amount: number;
  type: string;
  category: string;
  subcategory?: string | null;
  frequency: string;
  start_date: string;
  end_date?: string | null;
  is_active: number;
  notes?: string | null;
  last_generated_date?: string;
}

export interface SubscriptionSpendingPoint {
  month: string;
  total: number;
}

export interface SubscriptionPriceChange {
  subscription_id: number;
  description: string;
  date: string;
  old_amount: number;
  new_amount: number;
}

export interface RecurringChargeSuggestion {
  description: string;
  category: string;
  subcategory?: string | null;
  avg_amount: number;
  occurrences: number;
  last_date: string;
}

export interface Portfolio {
  id: number;
  name: string;
  description?: string | null;
  count_in_networth?: number;
  cash_balance?: number;
}

export interface PortfolioValue {
  portfolio_id: number | null;
  name: string;
  stock_value: number;
  crypto_value: number;
  cash_balance: number;
  total_value: number;
}

export interface StockHolding {
  id: number;
  symbol: string;
  shares: number;
  purchase_price: number;
  purchase_date?: string;
  portfolio_id?: number;
  notes?: string;
  archived?: number;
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
  archived?: number;
}

export interface Budget {
  category: string;
  amount: number;
  year?: number;
  period_type?: 'monthly' | 'yearly';
}

export interface DashboardSummary {
  total_income: number;
  total_expenses: number;
  net_savings: number;
  net_worth: number;
  total_savings: number;
  total_assets: number;
  total_investments: number;
  total_debt: number;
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
  // Target stock allocation % (0-100) - crypto target is just 100 minus this.
  // Stored as a string for consistency with the rest of this key-value profile store.
  target_stock_allocation?: string;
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
  // Percent of this job's salary (10 means 10%) - traditional and roth can
  // both be nonzero at once (split contribution).
  retirement_pct_traditional: number;
  retirement_pct_roth: number;
  employer_match_pct: number;
  hsa_contrib: number;
  ira_contrib: number;
  other_pretax: number;
  mortgage_interest: number;
  salt: number;
  charitable: number;
  medical: number;
  other_itemized: number;
  federal_withholding: number;
  state_withholding: number;
  hsa_employer_contrib: number;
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
  retirement_traditional_dollars: number;
  retirement_roth_dollars: number;
  employer_match: number;
  total_retirement_contribution: number;
  hsa_employer_contrib: number;
  total_hsa_contribution: number;
}

export interface RetirementContributions {
  employee: number;
  employee_traditional: number;
  employee_roth: number;
  employer_match: number;
  total: number;
}

export interface HsaContributions {
  employee: number;
  employer: number;
  total: number;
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
  net_worth_increase: number;
  effective_rate: number;
  jobs: TaxJobBreakdown[];
  retirement_contributions: RetirementContributions;
  hsa_contributions: HsaContributions;
  federal_tax_detail: FederalTaxDetail;
  social_security_detail: SocialSecurityDetail;
  medicare_detail: MedicareDetail;
}

export interface TaxYearDetail {
  settings: TaxYearSettings;
  jobs: TaxJob[];
  calculation: TaxCalculation;
  federal_brackets: TaxBracket[];
  retirement_deferral_limit: number;
}

export interface TaxScenarioResult {
  calculation: TaxCalculation;
  federal_brackets: TaxBracket[];
}

export interface RetirementWithdrawalOutcome {
  federal_tax: number;
  state_tax: number;
  total_tax: number;
  net_spendable: number;
  effective_rate: number;
}

export interface RetirementWithdrawalResult {
  years_until_retirement: number;
  inflation_rate: number;
  base_year: number;
  future_withdrawal: number;
  inflated_standard_deduction: number;
  inflated_federal_brackets: TaxBracket[];
  taxable_income: number;
  traditional: RetirementWithdrawalOutcome;
  roth: RetirementWithdrawalOutcome;
  roth_advantage: number;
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

export interface ImportSourceStats {
  count: number;
  min_date?: string | null;
  max_date?: string | null;
}

export interface CashbackRule {
  id: number;
  import_source_id: number;
  category: string | null; // null = catch-all "everything else" rate
  rate: number;
  created_at?: string | null;
}

export interface CashbackCategoryEarned {
  category: string;
  spent: number;
  rate: number;
  earned: number;
}

export interface CashbackEarnedResult {
  total_earned: number;
  by_category: CashbackCategoryEarned[];
  unmatched_spent: number;
}

export interface CashbackMonthEarned {
  month: string; // 'YYYY-MM'
  total_earned: number;
  by_category: CashbackCategoryEarned[];
  unmatched_spent: number;
}

// =============================================================================
// NET WORTH HISTORY (account activity ledger, asset value events, investment
// buy/sell transactions, combined net-worth-over-time)
// =============================================================================

export type AccountActivityType = 'savings' | 'loan';
export type AccountActivityEventType = 'contribution' | 'withdrawal' | 'interest' | 'payment' | 'adjustment';

export interface AccountTransaction {
  id: number;
  account_type: AccountActivityType;
  account_id: number;
  date: string;
  event_type: AccountActivityEventType;
  amount: number;
  notes?: string | null;
  created_at?: string | null;
}

export interface AccountTransactionCreate {
  account_type: AccountActivityType;
  account_id: number;
  date: string;
  event_type: AccountActivityEventType;
  amount: number;
  notes?: string | null;
}

export interface AssetValueEvent {
  id: number;
  possession_id: number;
  date: string;
  value: number;
  notes?: string | null;
  created_at?: string | null;
}

export interface AssetValueEventCreate {
  date: string;
  value: number;
  notes?: string | null;
}

export interface AssetExpense {
  id: number;
  possession_id: number;
  date: string;
  category: string;
  amount: number;
  notes?: string | null;
  created_at?: string | null;
}

export interface AssetExpenseCreate {
  date: string;
  category: string;
  amount: number;
  notes?: string | null;
}

export interface StockTransactionCreate {
  shares: number;
  price_per_share: number;
  date: string;
  notes?: string | null;
}

export interface CryptoTransactionCreate {
  amount: number;
  price_per_unit: number;
  date: string;
  notes?: string | null;
}

export interface HistoryPoint {
  date: string;
  value: number;
}

export interface NetWorthHistoryPoint {
  date: string;
  value: number;
  savings: number;
  assets: number;
  investments: number;
  debt: number;
}

export interface SavingsRatePoint {
  month: string;
  income: number;
  contributions: number;
  savings_rate: number;
}

export interface RealizedGain {
  id: number;
  asset_type: 'stock' | 'crypto';
  symbol: string;
  quantity: number;
  price: number;
  date: string;
  realized_gain: number;
}

export interface RealizedGainsResponse {
  total: number;
  gains: RealizedGain[];
}

export interface TaxLossCandidate {
  id: number;
  asset_type: 'stock' | 'crypto';
  symbol: string;
  quantity: number;
  cost_basis: number;
  current_price: number;
  unrealized_loss: number;
  unrealized_loss_pct: number;
}

export interface TaxLossHarvestingResponse {
  candidates: TaxLossCandidate[];
  total_unrealized_losses: number;
  realized_gains_this_year: number;
  net_after_harvesting: number;
}
