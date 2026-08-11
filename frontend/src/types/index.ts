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
