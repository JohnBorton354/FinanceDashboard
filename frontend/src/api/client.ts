import type {
  Transaction,
  TransactionCreate,
  SavingsAccount,
  Loan,
  Subscription,
  Portfolio,
  StockHolding,
  CryptoHolding,
  Budget,
  DashboardSummary,
  NetWorthDataPoint,
  SpendingByCategory,
  Profile,
  Asset,
  TaxYearSettings,
  TaxJob,
  TaxYearDetail,
  ImportSource,
  ImportHistoryEntry,
  ImportGap,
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
    list: (filters?: { startDate?: string; endDate?: string; type?: string; category?: string; limit?: number }) => {
      const params = new URLSearchParams();
      if (filters?.startDate) params.set('start_date', filters.startDate);
      if (filters?.endDate) params.set('end_date', filters.endDate);
      if (filters?.type) params.set('type', filters.type);
      if (filters?.category) params.set('category', filters.category);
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
  },

  // Savings Accounts
  savingsAccounts: {
    list: () => fetchJson<SavingsAccount[]>(`${API_BASE}/savings-accounts`),
    pinned: () => fetchJson<SavingsAccount[]>(`${API_BASE}/savings-accounts/pinned`),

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
  },

  // Loans
  loans: {
    list: () => fetchJson<Loan[]>(`${API_BASE}/loans`),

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
  },

  // Portfolios
  portfolios: {
    list: () => fetchJson<Portfolio[]>(`${API_BASE}/portfolios`),

    create: (data: { name: string; count_in_networth?: boolean }) =>
      fetchJson<Portfolio>(`${API_BASE}/portfolios`, {
        method: 'POST',
        body: JSON.stringify(data),
      }),

    delete: (id: number, deleteHoldings?: boolean) =>
      fetchJson<{ status: string }>(`${API_BASE}/portfolios/${id}?delete_holdings=${deleteHoldings || false}`, {
        method: 'DELETE',
      }),
  },

  // Stock Holdings
  stockHoldings: {
    list: (portfolioId?: number) => {
      const params = portfolioId !== undefined ? `?portfolio_id=${portfolioId}` : '';
      return fetchJson<StockHolding[]>(`${API_BASE}/stock-holdings${params}`);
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
  },

  // Crypto Holdings
  cryptoHoldings: {
    list: (portfolioId?: number) => {
      const params = portfolioId !== undefined ? `?portfolio_id=${portfolioId}` : '';
      return fetchJson<CryptoHolding[]>(`${API_BASE}/crypto-holdings${params}`);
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
  },

  // Budgets
  budgets: {
    list: () => fetchJson<Budget[]>(`${API_BASE}/budgets`),

    save: (budgets: Budget[]) =>
      fetchJson<{ status: string }>(`${API_BASE}/budgets`, {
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

    netWorthHistory: (startDate?: string, endDate?: string) => {
      const params = new URLSearchParams();
      if (startDate) params.set('start_date', startDate);
      if (endDate) params.set('end_date', endDate);
      return fetchJson<NetWorthDataPoint[]>(`${API_BASE}/dashboard/net-worth-history?${params}`);
    },

    spendingByCategory: (startDate?: string, endDate?: string) => {
      const params = new URLSearchParams();
      if (startDate) params.set('start_date', startDate);
      if (endDate) params.set('end_date', endDate);
      return fetchJson<SpendingByCategory[]>(`${API_BASE}/dashboard/spending-by-category?${params}`);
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
      fetchJson<{ usd: number; usd_24h_change?: number }>(`${API_BASE}/crypto/${coinId}/price`),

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
  },

  // Import/Export
  import: {
    preview: async (file: File, sourceId?: number) => {
      const formData = new FormData();
      formData.append('file', file);
      if (sourceId !== undefined) formData.append('source_id', String(sourceId));
      const response = await fetch(`${API_BASE}/import/csv`, {
        method: 'POST',
        body: formData,
      });
      return response.json() as Promise<{
        transactions: Array<TransactionCreate & { is_duplicate: boolean }>;
        total: number;
        file_hash: string;
        date_range_start?: string;
        date_range_end?: string;
        duplicate_import?: { filename: string; source_name: string; created_at: string } | null;
        gap_warning?: { previous_import_end: string; this_import_start: string } | null;
      }>;
    },

    confirm: (transactions: TransactionCreate[], sourceId?: number, filename?: string, fileHash?: string) =>
      fetchJson<{ imported: number; total: number }>(`${API_BASE}/import/csv/confirm`, {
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
    csv: () => `${API_BASE}/export/csv`,
  },
};
