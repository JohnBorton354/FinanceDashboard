import type {
  Transaction,
  TransactionCreate,
  Reimbursement,
  ReimbursementCreate,
  CashbackMonthEarned,
  CategoryPrediction,
  SavingsAccount,
  SavingsRatePoint,
  Loan,
  Subscription,
  SubscriptionSpendingPoint,
  SubscriptionPriceChange,
  RecurringChargeSuggestion,
  Portfolio,
  PortfolioValue,
  StockHolding,
  CryptoHolding,
  Budget,
  DashboardSummary,
  SpendingByCategory,
  Profile,
  Asset,
  TaxYearSettings,
  TaxScenarioResult,
  TaxJob,
  TaxYearDetail,
  RetirementWithdrawalResult,
  ImportSource,
  ImportHistoryEntry,
  ImportGap,
  ImportSourceStats,
  CashbackRule,
  CashbackEarnedResult,
  AccountTransaction,
  AccountTransactionCreate,
  AccountActivityType,
  AssetValueEvent,
  AssetValueEventCreate,
  AssetExpense,
  AssetExpenseCreate,
  StockTransactionCreate,
  CryptoTransactionCreate,
  HistoryPoint,
  NetWorthHistoryPoint,
  RealizedGainsResponse,
  TaxLossHarvestingResponse,
} from '../types';
import { logger } from '../utils/logger';

const API_BASE = '/api';

async function fetchJson<T>(url: string, options?: RequestInit): Promise<T> {
  logger.debug(`API Request: ${options?.method || 'GET'} ${url}`);

  try {
    const response = await fetch(url, {
      ...options,
      headers: {
        'Content-Type': 'application/json',
        ...options?.headers,
      },
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Request failed' }));
      const errorMessage = error.detail || `HTTP ${response.status}: ${response.statusText}`;
      logger.error(`API Error: ${options?.method || 'GET'} ${url}`, {
        status: response.status,
        statusText: response.statusText,
        error: errorMessage,
      });
      throw new Error(errorMessage);
    }

    const data = await response.json();
    logger.debug(`API Response: ${options?.method || 'GET'} ${url}`, {
      dataType: Array.isArray(data) ? `Array(${data.length})` : typeof data
    });
    return data;
  } catch (error) {
    if (error instanceof TypeError && error.message.includes('fetch')) {
      logger.error(`API Network Error: ${url}`, {
        message: 'Network request failed - is the backend running?',
        originalError: error.message
      });
      throw new Error('Network error - unable to connect to server');
    }
    throw error;
  }
}

export const api = {
  // Transactions
  transactions: {
    list: (filters?: { startDate?: string; endDate?: string; type?: string; category?: string; importSourceId?: number; limit?: number }) => {
      const params = new URLSearchParams();
      if (filters?.startDate) params.set('start_date', filters.startDate);
      if (filters?.endDate) params.set('end_date', filters.endDate);
      if (filters?.type) params.set('type', filters.type);
      if (filters?.category) params.set('category', filters.category);
      if (filters?.importSourceId) params.set('import_source_id', String(filters.importSourceId));
      params.set('limit', String(filters?.limit || 5000)); // Default to 5000 to get all
      return fetchJson<Transaction[]>(`${API_BASE}/transactions?${params}`);
    },

    get: (id: number) => fetchJson<Transaction>(`${API_BASE}/transactions/${id}`),

    create: (data: TransactionCreate) =>
      fetchJson<Transaction>(`${API_BASE}/transactions`, {
        method: 'POST',
        body: JSON.stringify(data),
      }),

    update: (id: number, data: Partial<TransactionCreate>) =>
      fetchJson<{ status: string }>(`${API_BASE}/transactions/${id}`, {
        method: 'PUT',
        body: JSON.stringify(data),
      }),

    delete: (id: number) =>
      fetchJson<{ status: string }>(`${API_BASE}/transactions/${id}`, {
        method: 'DELETE',
      }),

    predict: (description: string, type?: string) => {
      const params = new URLSearchParams({ description });
      if (type) params.set('type', type);
      return fetchJson<CategoryPrediction | null>(`${API_BASE}/transactions/predict?${params}`);
    },

    predictBatch: (descriptions: string[]) =>
      fetchJson<Record<string, CategoryPrediction | null>>(`${API_BASE}/transactions/predict-batch`, {
        method: 'POST',
        body: JSON.stringify({ descriptions }),
      }),

    bulkUpdate: (transactionIds: number[], updates: { type?: string; category?: string; subcategory?: string }) =>
      fetchJson<{ updated: number }>(`${API_BASE}/transactions/bulk-update`, {
        method: 'POST',
        body: JSON.stringify({ transaction_ids: transactionIds, ...updates }),
      }),

    bulkDelete: (transactionIds: number[]) =>
      fetchJson<{ deleted: number }>(`${API_BASE}/transactions/bulk-delete`, {
        method: 'POST',
        body: JSON.stringify({ transaction_ids: transactionIds }),
      }),

    applyToSimilar: (data: { description: string; type: string; category: string; subcategory?: string; import_source_id?: number | null }) =>
      fetchJson<{ updated: number }>(`${API_BASE}/transactions/apply-to-similar`, {
        method: 'POST',
        body: JSON.stringify(data),
      }),
  },

  // Reimbursements - money received back from someone else against a
  // specific transaction (linked, not merged - see types/index.ts Transaction)
  reimbursements: {
    list: (transactionId: number) =>
      fetchJson<Reimbursement[]>(`${API_BASE}/transactions/${transactionId}/reimbursements`),

    create: (transactionId: number, data: ReimbursementCreate) =>
      fetchJson<Reimbursement>(`${API_BASE}/transactions/${transactionId}/reimbursements`, {
        method: 'POST',
        body: JSON.stringify(data),
      }),

    update: (id: number, data: ReimbursementCreate) =>
      fetchJson<{ status: string }>(`${API_BASE}/reimbursements/${id}`, {
        method: 'PUT',
        body: JSON.stringify(data),
      }),

    delete: (id: number) =>
      fetchJson<{ status: string }>(`${API_BASE}/reimbursements/${id}`, {
        method: 'DELETE',
      }),
  },

  // Savings Accounts
  savingsAccounts: {
    list: () => fetchJson<SavingsAccount[]>(`${API_BASE}/savings-accounts`),
    pinned: () => fetchJson<SavingsAccount[]>(`${API_BASE}/savings-accounts/pinned`),
    rateHistory: () => fetchJson<SavingsRatePoint[]>(`${API_BASE}/savings-accounts/rate-history`),

    create: (data: Omit<SavingsAccount, 'id'>) =>
      fetchJson<SavingsAccount>(`${API_BASE}/savings-accounts`, {
        method: 'POST',
        body: JSON.stringify(data),
      }),

    update: (id: number, data: Partial<SavingsAccount>) =>
      fetchJson<{ status: string }>(`${API_BASE}/savings-accounts/${id}`, {
        method: 'PUT',
        body: JSON.stringify(data),
      }),

    delete: (id: number) =>
      fetchJson<{ status: string }>(`${API_BASE}/savings-accounts/${id}`, {
        method: 'DELETE',
      }),

    history: (id: number) => fetchJson<HistoryPoint[]>(`${API_BASE}/savings-accounts/${id}/history`),
  },

  // Loans
  loans: {
    list: (includeArchived?: boolean) =>
      fetchJson<Loan[]>(`${API_BASE}/loans${includeArchived ? '?include_archived=true' : ''}`),

    create: (data: Omit<Loan, 'id'>) =>
      fetchJson<Loan>(`${API_BASE}/loans`, {
        method: 'POST',
        body: JSON.stringify(data),
      }),

    update: (id: number, data: Partial<Loan>) =>
      fetchJson<{ status: string }>(`${API_BASE}/loans/${id}`, {
        method: 'PUT',
        body: JSON.stringify(data),
      }),

    delete: (id: number) =>
      fetchJson<{ status: string }>(`${API_BASE}/loans/${id}`, {
        method: 'DELETE',
      }),

    history: (id: number) => fetchJson<HistoryPoint[]>(`${API_BASE}/loans/${id}/history`),
  },

  // Account Activity (contributions/withdrawals/interest/payments against
  // savings accounts and loans - kept separate from the general Transactions
  // table but formatted the same way: date, account, amount)
  accountTransactions: {
    list: (accountType?: AccountActivityType, accountId?: number) => {
      const params = new URLSearchParams();
      if (accountType) params.set('account_type', accountType);
      if (accountId !== undefined) params.set('account_id', String(accountId));
      return fetchJson<AccountTransaction[]>(`${API_BASE}/account-transactions?${params}`);
    },

    create: (data: AccountTransactionCreate) =>
      fetchJson<AccountTransaction>(`${API_BASE}/account-transactions`, {
        method: 'POST',
        body: JSON.stringify(data),
      }),

    update: (id: number, data: Partial<Omit<AccountTransactionCreate, 'account_type' | 'account_id'>>) =>
      fetchJson<{ status: string }>(`${API_BASE}/account-transactions/${id}`, {
        method: 'PUT',
        body: JSON.stringify(data),
      }),

    delete: (id: number) =>
      fetchJson<{ status: string }>(`${API_BASE}/account-transactions/${id}`, {
        method: 'DELETE',
      }),
  },

  // Assets (Possessions)
  assets: {
    list: () => fetchJson<Asset[]>(`${API_BASE}/assets`),

    create: (data: Omit<Asset, 'id'>) =>
      fetchJson<Asset>(`${API_BASE}/assets`, {
        method: 'POST',
        body: JSON.stringify(data),
      }),

    update: (id: number, data: Partial<Asset>) =>
      fetchJson<{ status: string }>(`${API_BASE}/assets/${id}`, {
        method: 'PUT',
        body: JSON.stringify(data),
      }),

    delete: (id: number) =>
      fetchJson<{ status: string }>(`${API_BASE}/assets/${id}`, {
        method: 'DELETE',
      }),

    history: (id: number) => fetchJson<HistoryPoint[]>(`${API_BASE}/assets/${id}/history`),

    valueEvents: (id: number) => fetchJson<AssetValueEvent[]>(`${API_BASE}/assets/${id}/value-events`),

    addValueEvent: (id: number, data: AssetValueEventCreate) =>
      fetchJson<AssetValueEvent>(`${API_BASE}/assets/${id}/value-events`, {
        method: 'POST',
        body: JSON.stringify(data),
      }),

    updateValueEvent: (eventId: number, data: Partial<AssetValueEventCreate>) =>
      fetchJson<{ status: string }>(`${API_BASE}/assets/value-events/${eventId}`, {
        method: 'PUT',
        body: JSON.stringify(data),
      }),

    deleteValueEvent: (eventId: number) =>
      fetchJson<{ status: string }>(`${API_BASE}/assets/value-events/${eventId}`, {
        method: 'DELETE',
      }),

    expenses: (id: number) => fetchJson<AssetExpense[]>(`${API_BASE}/assets/${id}/expenses`),

    addExpense: (id: number, data: AssetExpenseCreate) =>
      fetchJson<AssetExpense>(`${API_BASE}/assets/${id}/expenses`, {
        method: 'POST',
        body: JSON.stringify(data),
      }),

    deleteExpense: (expenseId: number) =>
      fetchJson<{ status: string }>(`${API_BASE}/assets/expenses/${expenseId}`, {
        method: 'DELETE',
      }),
  },

  // Subscriptions
  subscriptions: {
    list: () => fetchJson<Subscription[]>(`${API_BASE}/subscriptions`),

    create: (data: Omit<Subscription, 'id' | 'last_generated_date'>) =>
      fetchJson<Subscription>(`${API_BASE}/subscriptions`, {
        method: 'POST',
        body: JSON.stringify(data),
      }),

    update: (id: number, data: Partial<Subscription>) =>
      fetchJson<{ status: string }>(`${API_BASE}/subscriptions/${id}`, {
        method: 'PUT',
        body: JSON.stringify(data),
      }),

    delete: (id: number) =>
      fetchJson<{ status: string }>(`${API_BASE}/subscriptions/${id}`, {
        method: 'DELETE',
      }),

    generate: () =>
      fetchJson<{ generated_count: number }>(`${API_BASE}/subscriptions/generate`, {
        method: 'POST',
      }),

    spendingHistory: () => fetchJson<SubscriptionSpendingPoint[]>(`${API_BASE}/subscriptions/spending-history`),

    priceChanges: () => fetchJson<SubscriptionPriceChange[]>(`${API_BASE}/subscriptions/price-changes`),

    recurringUntracked: () => fetchJson<RecurringChargeSuggestion[]>(`${API_BASE}/subscriptions/recurring-untracked`),

    dismissSuggestion: (description: string) =>
      fetchJson<{ status: string }>(`${API_BASE}/subscriptions/recurring-untracked/dismiss`, {
        method: 'POST',
        body: JSON.stringify({ description }),
      }),
  },

  // Portfolios
  portfolios: {
    list: () => fetchJson<Portfolio[]>(`${API_BASE}/portfolios`),

    values: () => fetchJson<PortfolioValue[]>(`${API_BASE}/portfolios/values`),

    create: (data: { name: string; description?: string; count_in_networth?: boolean; cash_balance?: number }) =>
      fetchJson<Portfolio>(`${API_BASE}/portfolios`, {
        method: 'POST',
        body: JSON.stringify(data),
      }),

    update: (id: number, data: { name?: string; description?: string; count_in_networth?: boolean; cash_balance?: number }) =>
      fetchJson<{ status: string }>(`${API_BASE}/portfolios/${id}`, {
        method: 'PUT',
        body: JSON.stringify(data),
      }),

    delete: (id: number, deleteHoldings?: boolean) =>
      fetchJson<{ status: string }>(`${API_BASE}/portfolios/${id}?delete_holdings=${deleteHoldings || false}`, {
        method: 'DELETE',
      }),
  },

  // Forecast page's per-item rate/contribution overrides
  forecast: {
    overrides: () => fetchJson<Record<string, { rate: number | null; contribution: number | null }>>(`${API_BASE}/forecast/overrides`),

    saveOverride: (itemKey: string, data: { rate?: number | null; contribution?: number | null }) =>
      fetchJson<{ status: string }>(`${API_BASE}/forecast/overrides/${itemKey}`, {
        method: 'PUT',
        body: JSON.stringify(data),
      }),
  },

  // Stock Holdings
  stockHoldings: {
    list: (portfolioId?: number, includeArchived?: boolean) => {
      const params = new URLSearchParams();
      if (portfolioId !== undefined) params.set('portfolio_id', String(portfolioId));
      if (includeArchived) params.set('include_archived', 'true');
      const qs = params.toString();
      return fetchJson<StockHolding[]>(`${API_BASE}/stock-holdings${qs ? `?${qs}` : ''}`);
    },

    create: (data: Omit<StockHolding, 'id'>) =>
      fetchJson<StockHolding>(`${API_BASE}/stock-holdings`, {
        method: 'POST',
        body: JSON.stringify(data),
      }),

    delete: (id: number) =>
      fetchJson<{ status: string }>(`${API_BASE}/stock-holdings/${id}`, {
        method: 'DELETE',
      }),

    buy: (id: number, data: StockTransactionCreate) =>
      fetchJson<{ status: string }>(`${API_BASE}/stock-holdings/${id}/buy`, {
        method: 'POST',
        body: JSON.stringify(data),
      }),

    sell: (id: number, data: StockTransactionCreate) =>
      fetchJson<{ status: string }>(`${API_BASE}/stock-holdings/${id}/sell`, {
        method: 'POST',
        body: JSON.stringify(data),
      }),

    transactions: (id: number) => fetchJson<Array<{
      id: number; symbol: string; transaction_type: string; shares: number;
      price_per_share: number; transaction_date: string; notes?: string;
    }>>(`${API_BASE}/stock-holdings/${id}/transactions`),

    history: (id: number) => fetchJson<HistoryPoint[]>(`${API_BASE}/stock-holdings/${id}/history`),
  },

  // Crypto Holdings
  cryptoHoldings: {
    list: (portfolioId?: number, includeArchived?: boolean) => {
      const params = new URLSearchParams();
      if (portfolioId !== undefined) params.set('portfolio_id', String(portfolioId));
      if (includeArchived) params.set('include_archived', 'true');
      const qs = params.toString();
      return fetchJson<CryptoHolding[]>(`${API_BASE}/crypto-holdings${qs ? `?${qs}` : ''}`);
    },

    create: (data: Omit<CryptoHolding, 'id'>) =>
      fetchJson<CryptoHolding>(`${API_BASE}/crypto-holdings`, {
        method: 'POST',
        body: JSON.stringify(data),
      }),

    delete: (id: number) =>
      fetchJson<{ status: string }>(`${API_BASE}/crypto-holdings/${id}`, {
        method: 'DELETE',
      }),

    buy: (id: number, data: CryptoTransactionCreate) =>
      fetchJson<{ status: string }>(`${API_BASE}/crypto-holdings/${id}/buy`, {
        method: 'POST',
        body: JSON.stringify(data),
      }),

    sell: (id: number, data: CryptoTransactionCreate) =>
      fetchJson<{ status: string }>(`${API_BASE}/crypto-holdings/${id}/sell`, {
        method: 'POST',
        body: JSON.stringify(data),
      }),

    transactions: (id: number) => fetchJson<Array<{
      id: number; coin_id: string; symbol: string; transaction_type: string; amount: number;
      price_per_unit: number; transaction_date: string; notes?: string;
    }>>(`${API_BASE}/crypto-holdings/${id}/transactions`),

    history: (id: number) => fetchJson<HistoryPoint[]>(`${API_BASE}/crypto-holdings/${id}/history`),
  },

  // Investments (cross-cutting, not specific to stocks or crypto)
  investments: {
    realizedGains: () => fetchJson<RealizedGainsResponse>(`${API_BASE}/investments/realized-gains`),
    taxLossHarvesting: () => fetchJson<TaxLossHarvestingResponse>(`${API_BASE}/investments/tax-loss-harvesting`),
  },

  // Budgets
  budgets: {
    list: (year?: number) =>
      fetchJson<Budget[]>(`${API_BASE}/budgets${year ? `?year=${year}` : ''}`),

    save: (budgets: Budget[], year?: number) =>
      fetchJson<{ status: string }>(`${API_BASE}/budgets${year ? `?year=${year}` : ''}`, {
        method: 'POST',
        body: JSON.stringify(budgets),
      }),
  },

  // Categories
  categories: {
    list: (type: string) =>
      fetchJson<{ categories: string[] }>(`${API_BASE}/categories/${type}`),

    subcategories: (type: string, category: string) =>
      fetchJson<{ categories: string[] }>(`${API_BASE}/categories/${type}/${category}/subcategories`),
  },

  // Dashboard
  dashboard: {
    summary: (startDate?: string, endDate?: string) => {
      const params = new URLSearchParams();
      if (startDate) params.set('start_date', startDate);
      if (endDate) params.set('end_date', endDate);
      return fetchJson<DashboardSummary>(`${API_BASE}/dashboard/summary?${params}`);
    },

    spendingByCategory: (startDate?: string, endDate?: string) => {
      const params = new URLSearchParams();
      if (startDate) params.set('start_date', startDate);
      if (endDate) params.set('end_date', endDate);
      return fetchJson<SpendingByCategory[]>(`${API_BASE}/dashboard/spending-by-category?${params}`);
    },

    netWorthHistory: (startDate?: string, endDate?: string) => {
      const params = new URLSearchParams();
      if (startDate) params.set('start_date', startDate);
      if (endDate) params.set('end_date', endDate);
      return fetchJson<NetWorthHistoryPoint[]>(`${API_BASE}/dashboard/net-worth-history?${params}`);
    },
  },

  // Profile
  profile: {
    get: () => fetchJson<Profile>(`${API_BASE}/profile`),

    update: (data: Profile) =>
      fetchJson<{ status: string }>(`${API_BASE}/profile`, {
        method: 'PUT',
        body: JSON.stringify(data),
      }),
  },

  // Taxes
  tax: {
    listYears: () => fetchJson<{ years: number[] }>(`${API_BASE}/tax/years`),

    getYear: (year: number) => fetchJson<TaxYearDetail>(`${API_BASE}/tax/years/${year}`),

    saveYearSettings: (year: number, settings: TaxYearSettings) =>
      fetchJson<{ status: string }>(`${API_BASE}/tax/years/${year}`, {
        method: 'PUT',
        body: JSON.stringify(settings),
      }),

    deleteYear: (year: number) =>
      fetchJson<{ status: string }>(`${API_BASE}/tax/years/${year}`, {
        method: 'DELETE',
      }),

    createJob: (year: number, job: Omit<TaxJob, 'id'>) =>
      fetchJson<TaxJob>(`${API_BASE}/tax/years/${year}/jobs`, {
        method: 'POST',
        body: JSON.stringify(job),
      }),

    updateJob: (year: number, jobId: number, job: Omit<TaxJob, 'id'>) =>
      fetchJson<TaxJob>(`${API_BASE}/tax/years/${year}/jobs/${jobId}`, {
        method: 'PUT',
        body: JSON.stringify(job),
      }),

    deleteJob: (year: number, jobId: number) =>
      fetchJson<{ status: string }>(`${API_BASE}/tax/years/${year}/jobs/${jobId}`, {
        method: 'DELETE',
      }),

    calculateScenario: (year: number, settings: TaxYearSettings, jobs: Omit<TaxJob, 'id'>[]) =>
      fetchJson<TaxScenarioResult>(`${API_BASE}/tax/calculate`, {
        method: 'POST',
        body: JSON.stringify({ year, settings, jobs }),
      }),

    calculateRetirementWithdrawal: (params: {
      annual_withdrawal: number;
      years_until_retirement: number;
      inflation_rate: number;
      filing_status: string;
      state: string;
    }) =>
      fetchJson<RetirementWithdrawalResult>(`${API_BASE}/tax/retirement-withdrawal`, {
        method: 'POST',
        body: JSON.stringify(params),
      }),
  },

  // Stocks
  stocks: {
    quote: (symbol: string) =>
      fetchJson<{
        symbol: string;
        price: number;
        name: string;
        change?: number;
        changePercent?: number;
        marketCap?: number;
        pe?: number;
        pb?: number;
        dividendYield?: number;
        fiftyTwoWeekHigh?: number;
        fiftyTwoWeekLow?: number;
        volume?: number;
        avgVolume?: number;
        sector?: string;
        industry?: string;
        lastUpdated?: string;
      }>(`${API_BASE}/stocks/${symbol}/quote`),

    history: (symbol: string, period?: string) =>
      fetchJson<{
        data: { date: string; close: number }[];
        stale: boolean;
        lastDate?: string;
        message?: string;
      }>(`${API_BASE}/stocks/${symbol}/history?period=${period || '1y'}`),

    cached: () =>
      fetchJson<Array<{
        symbol: string;
        name: string;
        sector: string;
        type: string;
        is_sp500: boolean;
        price?: number;
        change?: number;
        changePercent?: number;
        marketCap?: number;
        pe?: number;
        lastUpdated?: string;
      }>>(`${API_BASE}/stocks/cached`),

    periodChanges: (period: string) =>
      fetchJson<Record<string, number>>(`${API_BASE}/stocks/period-changes?period=${period}`),

    batchQuote: (symbols: string[]) =>
      fetchJson<Array<{
        symbol: string;
        price: number;
        change?: number;
        changePercent?: number;
        name?: string;
        marketCap?: number;
        pe?: number;
        sector?: string;
      }>>(`${API_BASE}/stocks/batch-quote`, {
        method: 'POST',
        body: JSON.stringify(symbols),
      }),

    refresh: (symbols: string[]) =>
      fetchJson<{ refreshed: number; total: number; skipped: number }>(`${API_BASE}/stocks/refresh`, {
        method: 'POST',
        body: JSON.stringify(symbols),
      }),
  },

  // Crypto
  crypto: {
    price: (coinId: string) =>
      fetchJson<{ usd: number; usd_24h_change?: number; lastUpdated?: string }>(`${API_BASE}/crypto/${coinId}/price`),

    history: (coinId: string, period?: string) =>
      fetchJson<{
        data: { date: string; close: number }[];
        stale: boolean;
        lastDate?: string;
        message?: string;
      }>(`${API_BASE}/crypto/${coinId}/history?period=${period || '1y'}`),

    cached: () =>
      fetchJson<Array<{
        coinId: string;
        symbol: string;
        name: string;
        price?: number;
        change?: number;
        changePercent?: number;
        marketCap?: number;
        lastUpdated?: string;
      }>>(`${API_BASE}/crypto/cached`),

    periodChanges: (period: string) =>
      fetchJson<Record<string, number>>(`${API_BASE}/crypto/period-changes?period=${period}`),

    batchPrice: (coinIds: string[]) =>
      fetchJson<Array<{
        coinId: string;
        usd: number;
        usd_24h_change?: number;
        usd_market_cap?: number;
      }>>(`${API_BASE}/crypto/batch-price`, {
        method: 'POST',
        body: JSON.stringify(coinIds),
      }),

    refresh: (coinIds: string[]) =>
      fetchJson<{ refreshed: number; total: number; skipped: number }>(`${API_BASE}/crypto/refresh`, {
        method: 'POST',
        body: JSON.stringify(coinIds),
      }),
  },

  // Import sources (labeled CSV import history + gap detection)
  importSources: {
    list: () => fetchJson<ImportSource[]>(`${API_BASE}/import-sources`),

    create: (name: string, sourceType: string) =>
      fetchJson<ImportSource>(`${API_BASE}/import-sources`, {
        method: 'POST',
        body: JSON.stringify({ name, source_type: sourceType }),
      }),

    history: (sourceId: number) =>
      fetchJson<ImportHistoryEntry[]>(`${API_BASE}/import-sources/${sourceId}/history`),

    gaps: (sourceId: number) =>
      fetchJson<{ gaps: ImportGap[] }>(`${API_BASE}/import-sources/${sourceId}/gaps`),

    stats: (sourceId: number) =>
      fetchJson<ImportSourceStats>(`${API_BASE}/import-sources/${sourceId}/stats`),

    cashbackRules: (sourceId: number) =>
      fetchJson<CashbackRule[]>(`${API_BASE}/import-sources/${sourceId}/cashback-rules`),

    saveCashbackRule: (sourceId: number, category: string | null, rate: number) =>
      fetchJson<CashbackRule>(`${API_BASE}/import-sources/${sourceId}/cashback-rules`, {
        method: 'POST',
        body: JSON.stringify({ category, rate }),
      }),

    deleteCashbackRule: (ruleId: number) =>
      fetchJson<{ status: string }>(`${API_BASE}/import-sources/cashback-rules/${ruleId}`, {
        method: 'DELETE',
      }),

    cashbackEarned: (sourceId: number) =>
      fetchJson<CashbackEarnedResult>(`${API_BASE}/import-sources/${sourceId}/cashback-earned`),

    cashbackEarnedByMonth: (sourceId: number) =>
      fetchJson<CashbackMonthEarned[]>(`${API_BASE}/import-sources/${sourceId}/cashback-earned-by-month`),

    columnMapping: (sourceId: number) =>
      fetchJson<{ mapping: Record<string, string | null> | null }>(`${API_BASE}/import-sources/${sourceId}/column-mapping`),

    saveColumnMapping: (sourceId: number, mapping: Record<string, string | null>) =>
      fetchJson<{ status: string }>(`${API_BASE}/import-sources/${sourceId}/column-mapping`, {
        method: 'PUT',
        body: JSON.stringify({ mapping }),
      }),
  },

  // Import/Export
  import: {
    preview: async (file: File, sourceId?: number, columnMapping?: Record<string, string | null>) => {
      const formData = new FormData();
      formData.append('file', file);
      if (sourceId !== undefined) formData.append('source_id', String(sourceId));
      if (columnMapping) formData.append('column_mapping', JSON.stringify(columnMapping));
      const response = await fetch(`${API_BASE}/import/csv`, {
        method: 'POST',
        body: formData,
      });
      return response.json() as Promise<{
        transactions: Array<TransactionCreate & { raw_type: string; is_duplicate: boolean; possible_duplicate: boolean; source_name: string | null }>;
        total: number;
        file_hash: string;
        date_range_start?: string;
        date_range_end?: string;
        duplicate_import?: { filename: string; source_name: string; created_at: string } | null;
        gap_warning?: { previous_import_end: string; this_import_start: string } | null;
        available_columns: string[];
        detected_mapping: Record<string, string | null>;
      }>;
    },

    // Sends every previewed row, not just the ones left checked - duplicate
    // rows (selected=false, is_duplicate=true) still need to reach the backend
    // so the already-existing transaction gets associated with sourceId. Each
    // row's own source_name is used server-side when sourceId is undefined.
    confirm: (
      transactions: Array<TransactionCreate & { selected: boolean; is_duplicate: boolean; source_name: string | null }>,
      sourceId?: number,
      filename?: string,
      fileHash?: string
    ) =>
      fetchJson<{ imported: number; associated: number; total: number; failed_indices: number[] }>(`${API_BASE}/import/csv/confirm`, {
        method: 'POST',
        body: JSON.stringify({
          transactions,
          source_id: sourceId,
          filename,
          file_hash: fileHash,
        }),
      }),
  },

  export: {
    csv: (importSourceId?: number) =>
      importSourceId ? `${API_BASE}/export/csv?import_source_id=${importSourceId}` : `${API_BASE}/export/csv`,
  },
};
