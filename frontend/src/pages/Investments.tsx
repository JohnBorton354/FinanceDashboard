import { useState, useMemo, useCallback, useRef } from 'react';
import { useQuery, useQueries, useMutation, useQueryClient } from '@tanstack/react-query';
import { Plus, Trash2, RefreshCw, TrendingUp, TrendingDown, Edit2, Briefcase, Bitcoin, BarChart3, Settings, Search, WifiOff, ChevronUp, ChevronDown, Square } from 'lucide-react';
import {
  Tooltip,
  Legend,
  ResponsiveContainer,
  XAxis,
  YAxis,
  AreaChart,
  Area,
  LineChart,
  Line,
  Treemap,
} from 'recharts';
import { api } from '../api/client';
import { Button } from '../components/Button';
import { Modal } from '../components/Modal';
import { Input } from '../components/Input';
import { Select } from '../components/Select';
import type { Portfolio, StockHolding, CryptoHolding } from '../types';
import { formatDate, parseLocalDate } from '../utils/date';

// Sector colors for charts
const SECTOR_COLORS: Record<string, string> = {
  'Technology': '#4a90e2',
  'Healthcare': '#6bcf7f',
  'Finance': '#ffd93d',
  'Consumer': '#9b59b6',
  'Energy': '#e67e22',
  'Industrial': '#3498db',
  'Communication': '#1abc9c',
  'Materials': '#e74c3c',
  'Utilities': '#95a5a6',
  'Real Estate': '#8e44ad',
  'Other': '#7f8c8d',
};

// Validated 8-slot categorical palette (dark-surface variant), fixed order -
// identity colors are assigned to holdings in this order and never cycled or
// reassigned by rank (see holdingColors below). A 9th+ distinct holding folds
// into "Other" (muted gray) rather than reusing or generating a hue.
const HOLDING_PALETTE = ['#3987e5', '#199e70', '#c98500', '#008300', '#9085e9', '#e66767', '#d55181', '#d95926'];
const HOLDING_OTHER_COLOR = '#898781';

// Diverging performance scale for the Industry Performance treemap - this
// app's own established gain/loss convention (green up, red down, already
// used by every other chart here) rather than the dataviz skill's generic
// blue/red default, validated for the dark surface via
// validate_palette.js. Gray at zero, saturating toward each pole with
// |avgChange| so magnitude reads through color intensity, not just sign.
const PERFORMANCE_POSITIVE = [0x0c, 0xa3, 0x0c] as const; // #0ca30c
const PERFORMANCE_NEGATIVE = [0xd0, 0x3b, 0x3b] as const; // #d03b3b
const PERFORMANCE_NEUTRAL = [0x89, 0x87, 0x81] as const; // #898781

function performanceColor(change: number, maxAbsChange: number): string {
  const pole = change >= 0 ? PERFORMANCE_POSITIVE : PERFORMANCE_NEGATIVE;
  const t = maxAbsChange > 0 ? Math.min(1, Math.abs(change) / maxAbsChange) : 0;
  const mix = (a: number, b: number) => Math.round(a + (b - a) * t);
  const [r, g, b] = [mix(PERFORMANCE_NEUTRAL[0], pole[0]), mix(PERFORMANCE_NEUTRAL[1], pole[1]), mix(PERFORMANCE_NEUTRAL[2], pole[2])];
  return `rgb(${r}, ${g}, ${b})`;
}

function formatMoney(amount: number): string {
  return `$${amount.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

function formatMarketCap(value: number): string {
  if (!value) return '-';
  if (value >= 1e12) return `$${(value / 1e12).toFixed(2)}T`;
  if (value >= 1e9) return `$${(value / 1e9).toFixed(2)}B`;
  if (value >= 1e6) return `$${(value / 1e6).toFixed(0)}M`;
  return `$${value.toLocaleString()}`;
}

// Comprehensive list of stocks for discovery (S&P 500 major components + popular stocks)
const DISCOVERY_STOCKS: Array<{ symbol: string; name: string; sector: string }> = [
  // Technology
  { symbol: 'AAPL', name: 'Apple Inc.', sector: 'Technology' },
  { symbol: 'MSFT', name: 'Microsoft Corporation', sector: 'Technology' },
  { symbol: 'GOOGL', name: 'Alphabet Inc.', sector: 'Technology' },
  { symbol: 'NVDA', name: 'NVIDIA Corporation', sector: 'Technology' },
  { symbol: 'META', name: 'Meta Platforms Inc.', sector: 'Technology' },
  { symbol: 'AVGO', name: 'Broadcom Inc.', sector: 'Technology' },
  { symbol: 'CSCO', name: 'Cisco Systems', sector: 'Technology' },
  { symbol: 'ADBE', name: 'Adobe Inc.', sector: 'Technology' },
  { symbol: 'CRM', name: 'Salesforce Inc.', sector: 'Technology' },
  { symbol: 'ORCL', name: 'Oracle Corporation', sector: 'Technology' },
  { symbol: 'AMD', name: 'Advanced Micro Devices', sector: 'Technology' },
  { symbol: 'INTC', name: 'Intel Corporation', sector: 'Technology' },
  { symbol: 'IBM', name: 'IBM Corporation', sector: 'Technology' },
  { symbol: 'QCOM', name: 'Qualcomm Inc.', sector: 'Technology' },
  { symbol: 'TXN', name: 'Texas Instruments', sector: 'Technology' },
  { symbol: 'NOW', name: 'ServiceNow Inc.', sector: 'Technology' },
  { symbol: 'INTU', name: 'Intuit Inc.', sector: 'Technology' },
  { symbol: 'AMAT', name: 'Applied Materials', sector: 'Technology' },
  { symbol: 'MU', name: 'Micron Technology', sector: 'Technology' },
  { symbol: 'LRCX', name: 'Lam Research', sector: 'Technology' },
  // Consumer
  { symbol: 'AMZN', name: 'Amazon.com Inc.', sector: 'Consumer' },
  { symbol: 'TSLA', name: 'Tesla Inc.', sector: 'Consumer' },
  { symbol: 'HD', name: 'Home Depot Inc.', sector: 'Consumer' },
  { symbol: 'MCD', name: 'McDonald\'s Corporation', sector: 'Consumer' },
  { symbol: 'NKE', name: 'Nike Inc.', sector: 'Consumer' },
  { symbol: 'SBUX', name: 'Starbucks Corporation', sector: 'Consumer' },
  { symbol: 'LOW', name: 'Lowe\'s Companies', sector: 'Consumer' },
  { symbol: 'TJX', name: 'TJX Companies', sector: 'Consumer' },
  { symbol: 'BKNG', name: 'Booking Holdings', sector: 'Consumer' },
  { symbol: 'CMG', name: 'Chipotle Mexican Grill', sector: 'Consumer' },
  { symbol: 'TGT', name: 'Target Corporation', sector: 'Consumer' },
  { symbol: 'COST', name: 'Costco Wholesale', sector: 'Consumer' },
  { symbol: 'WMT', name: 'Walmart Inc.', sector: 'Consumer' },
  { symbol: 'PG', name: 'Procter & Gamble', sector: 'Consumer' },
  { symbol: 'KO', name: 'Coca-Cola Company', sector: 'Consumer' },
  { symbol: 'PEP', name: 'PepsiCo Inc.', sector: 'Consumer' },
  // Healthcare
  { symbol: 'UNH', name: 'UnitedHealth Group', sector: 'Healthcare' },
  { symbol: 'JNJ', name: 'Johnson & Johnson', sector: 'Healthcare' },
  { symbol: 'LLY', name: 'Eli Lilly & Co.', sector: 'Healthcare' },
  { symbol: 'ABBV', name: 'AbbVie Inc.', sector: 'Healthcare' },
  { symbol: 'MRK', name: 'Merck & Co.', sector: 'Healthcare' },
  { symbol: 'PFE', name: 'Pfizer Inc.', sector: 'Healthcare' },
  { symbol: 'TMO', name: 'Thermo Fisher Scientific', sector: 'Healthcare' },
  { symbol: 'ABT', name: 'Abbott Laboratories', sector: 'Healthcare' },
  { symbol: 'DHR', name: 'Danaher Corporation', sector: 'Healthcare' },
  { symbol: 'BMY', name: 'Bristol-Myers Squibb', sector: 'Healthcare' },
  { symbol: 'AMGN', name: 'Amgen Inc.', sector: 'Healthcare' },
  { symbol: 'GILD', name: 'Gilead Sciences', sector: 'Healthcare' },
  { symbol: 'VRTX', name: 'Vertex Pharmaceuticals', sector: 'Healthcare' },
  { symbol: 'REGN', name: 'Regeneron Pharmaceuticals', sector: 'Healthcare' },
  { symbol: 'ISRG', name: 'Intuitive Surgical', sector: 'Healthcare' },
  // Finance
  { symbol: 'BRK.B', name: 'Berkshire Hathaway', sector: 'Finance' },
  { symbol: 'JPM', name: 'JPMorgan Chase', sector: 'Finance' },
  { symbol: 'V', name: 'Visa Inc.', sector: 'Finance' },
  { symbol: 'MA', name: 'Mastercard Inc.', sector: 'Finance' },
  { symbol: 'BAC', name: 'Bank of America', sector: 'Finance' },
  { symbol: 'WFC', name: 'Wells Fargo', sector: 'Finance' },
  { symbol: 'GS', name: 'Goldman Sachs', sector: 'Finance' },
  { symbol: 'MS', name: 'Morgan Stanley', sector: 'Finance' },
  { symbol: 'BLK', name: 'BlackRock Inc.', sector: 'Finance' },
  { symbol: 'C', name: 'Citigroup Inc.', sector: 'Finance' },
  { symbol: 'AXP', name: 'American Express', sector: 'Finance' },
  { symbol: 'SPGI', name: 'S&P Global', sector: 'Finance' },
  { symbol: 'SCHW', name: 'Charles Schwab', sector: 'Finance' },
  { symbol: 'CME', name: 'CME Group', sector: 'Finance' },
  { symbol: 'ICE', name: 'Intercontinental Exchange', sector: 'Finance' },
  // Energy
  { symbol: 'XOM', name: 'Exxon Mobil', sector: 'Energy' },
  { symbol: 'CVX', name: 'Chevron Corporation', sector: 'Energy' },
  { symbol: 'COP', name: 'ConocoPhillips', sector: 'Energy' },
  { symbol: 'SLB', name: 'Schlumberger', sector: 'Energy' },
  { symbol: 'EOG', name: 'EOG Resources', sector: 'Energy' },
  { symbol: 'MPC', name: 'Marathon Petroleum', sector: 'Energy' },
  { symbol: 'PSX', name: 'Phillips 66', sector: 'Energy' },
  { symbol: 'VLO', name: 'Valero Energy', sector: 'Energy' },
  { symbol: 'OXY', name: 'Occidental Petroleum', sector: 'Energy' },
  { symbol: 'HAL', name: 'Halliburton', sector: 'Energy' },
  // Industrial
  { symbol: 'CAT', name: 'Caterpillar Inc.', sector: 'Industrial' },
  { symbol: 'GE', name: 'General Electric', sector: 'Industrial' },
  { symbol: 'HON', name: 'Honeywell International', sector: 'Industrial' },
  { symbol: 'UNP', name: 'Union Pacific', sector: 'Industrial' },
  { symbol: 'RTX', name: 'RTX Corporation', sector: 'Industrial' },
  { symbol: 'BA', name: 'Boeing Company', sector: 'Industrial' },
  { symbol: 'LMT', name: 'Lockheed Martin', sector: 'Industrial' },
  { symbol: 'UPS', name: 'United Parcel Service', sector: 'Industrial' },
  { symbol: 'DE', name: 'Deere & Company', sector: 'Industrial' },
  { symbol: 'MMM', name: '3M Company', sector: 'Industrial' },
  // Communication
  { symbol: 'DIS', name: 'Walt Disney Company', sector: 'Communication' },
  { symbol: 'NFLX', name: 'Netflix Inc.', sector: 'Communication' },
  { symbol: 'CMCSA', name: 'Comcast Corporation', sector: 'Communication' },
  { symbol: 'VZ', name: 'Verizon Communications', sector: 'Communication' },
  { symbol: 'T', name: 'AT&T Inc.', sector: 'Communication' },
  { symbol: 'TMUS', name: 'T-Mobile US', sector: 'Communication' },
  // Utilities
  { symbol: 'NEE', name: 'NextEra Energy', sector: 'Utilities' },
  { symbol: 'DUK', name: 'Duke Energy', sector: 'Utilities' },
  { symbol: 'SO', name: 'Southern Company', sector: 'Utilities' },
  { symbol: 'D', name: 'Dominion Energy', sector: 'Utilities' },
  { symbol: 'AEP', name: 'American Electric Power', sector: 'Utilities' },
  // Real Estate
  { symbol: 'PLD', name: 'Prologis Inc.', sector: 'Real Estate' },
  { symbol: 'AMT', name: 'American Tower', sector: 'Real Estate' },
  { symbol: 'EQIX', name: 'Equinix Inc.', sector: 'Real Estate' },
  { symbol: 'CCI', name: 'Crown Castle', sector: 'Real Estate' },
  { symbol: 'PSA', name: 'Public Storage', sector: 'Real Estate' },
  // Materials
  { symbol: 'LIN', name: 'Linde plc', sector: 'Materials' },
  { symbol: 'APD', name: 'Air Products', sector: 'Materials' },
  { symbol: 'SHW', name: 'Sherwin-Williams', sector: 'Materials' },
  { symbol: 'ECL', name: 'Ecolab Inc.', sector: 'Materials' },
  { symbol: 'FCX', name: 'Freeport-McMoRan', sector: 'Materials' },
];

// Top cryptocurrencies for discovery
const DISCOVERY_CRYPTO: Array<{ coinId: string; symbol: string; name: string }> = [
  { coinId: 'bitcoin', symbol: 'BTC', name: 'Bitcoin' },
  { coinId: 'ethereum', symbol: 'ETH', name: 'Ethereum' },
  { coinId: 'tether', symbol: 'USDT', name: 'Tether' },
  { coinId: 'binancecoin', symbol: 'BNB', name: 'BNB' },
  { coinId: 'solana', symbol: 'SOL', name: 'Solana' },
  { coinId: 'usd-coin', symbol: 'USDC', name: 'USD Coin' },
  { coinId: 'ripple', symbol: 'XRP', name: 'XRP' },
  { coinId: 'dogecoin', symbol: 'DOGE', name: 'Dogecoin' },
  { coinId: 'cardano', symbol: 'ADA', name: 'Cardano' },
  { coinId: 'avalanche-2', symbol: 'AVAX', name: 'Avalanche' },
  { coinId: 'polkadot', symbol: 'DOT', name: 'Polkadot' },
  { coinId: 'chainlink', symbol: 'LINK', name: 'Chainlink' },
  { coinId: 'tron', symbol: 'TRX', name: 'TRON' },
  { coinId: 'polygon', symbol: 'MATIC', name: 'Polygon' },
  { coinId: 'litecoin', symbol: 'LTC', name: 'Litecoin' },
  { coinId: 'shiba-inu', symbol: 'SHIB', name: 'Shiba Inu' },
  { coinId: 'uniswap', symbol: 'UNI', name: 'Uniswap' },
  { coinId: 'stellar', symbol: 'XLM', name: 'Stellar' },
  { coinId: 'monero', symbol: 'XMR', name: 'Monero' },
  { coinId: 'ethereum-classic', symbol: 'ETC', name: 'Ethereum Classic' },
  { coinId: 'cosmos', symbol: 'ATOM', name: 'Cosmos' },
  { coinId: 'filecoin', symbol: 'FIL', name: 'Filecoin' },
  { coinId: 'aptos', symbol: 'APT', name: 'Aptos' },
  { coinId: 'near', symbol: 'NEAR', name: 'NEAR Protocol' },
  { coinId: 'algorand', symbol: 'ALGO', name: 'Algorand' },
];

type InvestmentTab = 'stockSummary' | 'stocks' | 'crypto' | 'portfolio' | 'market' | 'portfolios';

export default function Investments() {
  const queryClient = useQueryClient();
  const [activeTab, setActiveTab] = useState<InvestmentTab>('portfolio');
  const [showAddPortfolio, setShowAddPortfolio] = useState(false);
  const [showAddStock, setShowAddStock] = useState(false);
  const [showAddCrypto, setShowAddCrypto] = useState(false);
  const [editPortfolio, setEditPortfolio] = useState<Portfolio | null>(null);

  // Global time period filter (applies across all tabs)
  const [globalPeriod, setGlobalPeriod] = useState('1mo');

  // Stock discovery state
  const [stockSearch, setStockSearch] = useState('');
  const [stockSectorFilter, setStockSectorFilter] = useState('All');
  const [selectedStock, setSelectedStock] = useState<string | null>(null);
  const [stockSortColumn, setStockSortColumn] = useState<'symbol' | 'name' | 'sector' | 'price' | 'changePercent' | 'marketCap'>('marketCap');
  const [stockSortDirection, setStockSortDirection] = useState<'asc' | 'desc'>('desc');

  // Crypto discovery state
  const [cryptoSearch, setCryptoSearch] = useState('');
  const [selectedCrypto, setSelectedCrypto] = useState<string | null>(null);
  const [cryptoSortColumn, setCryptoSortColumn] = useState<'symbol' | 'name' | 'price' | 'change' | 'marketCap'>('marketCap');
  const [cryptoSortDirection, setCryptoSortDirection] = useState<'asc' | 'desc'>('desc');

  // Pre-fill for add modals
  const [prefillStock, setPrefillStock] = useState<{ symbol: string; price: number } | null>(null);
  const [prefillCrypto, setPrefillCrypto] = useState<{ coinId: string; symbol: string; price: number } | null>(null);

  // Manage (buy more / sell / history) modal for an existing holding - stores
  // just the id and derives the holding from the live query below, so the
  // modal reflects the new share count immediately after a buy/sell instead
  // of staying frozen at whatever it was when the row button was clicked.
  const [manageStockId, setManageStockId] = useState<number | null>(null);
  const [manageCryptoId, setManageCryptoId] = useState<number | null>(null);
  const [manageAction, setManageAction] = useState<'buy' | 'sell'>('buy');

  // Refresh state
  const [isRefreshingStocks, setIsRefreshingStocks] = useState(false);
  const [isRefreshingCrypto, setIsRefreshingCrypto] = useState(false);
  const [refreshProgress, setRefreshProgress] = useState({ current: 0, total: 0, type: '' });
  const [lastStockRefresh, setLastStockRefresh] = useState<Date | null>(null);
  const [lastCryptoRefresh, setLastCryptoRefresh] = useState<Date | null>(null);
  const cancelRefreshRef = useRef(false);

  // Live price cache (updated via batch refresh)
  const [livePrices] = useState<Record<string, { price: number; change?: number; changePercent?: number }>>({});
  const [liveCryptoPrices] = useState<Record<string, { usd: number; change?: number }>>({});

  // Profile for settings
  const { data: profile } = useQuery({
    queryKey: ['profile'],
    queryFn: () => api.profile.get(),
  });

  const isOfflineMode = profile?.disable_live_prices;
  const isStockDiscoveryDisabled = profile?.disable_stock_discovery;
  const isCryptoDiscoveryDisabled = profile?.disable_crypto_discovery;

  // Cached stock data from database
  const { data: cachedStocks = [] } = useQuery({
    queryKey: ['cached-stocks'],
    queryFn: () => api.stocks.cached(),
    staleTime: 10 * 60 * 1000,
    enabled: !isStockDiscoveryDisabled,
  });

  // Cached crypto data from database
  const { data: cachedCrypto = [] } = useQuery({
    queryKey: ['cached-crypto'],
    queryFn: () => api.crypto.cached(),
    staleTime: 10 * 60 * 1000,
    enabled: !isCryptoDiscoveryDisabled,
  });

  // Period-based changes for stocks
  const { data: stockPeriodChanges = {} } = useQuery({
    queryKey: ['stock-period-changes', globalPeriod],
    queryFn: () => api.stocks.periodChanges(globalPeriod),
    staleTime: 5 * 60 * 1000,
    enabled: !isStockDiscoveryDisabled,
  });

  // Period-based changes for crypto
  const { data: cryptoPeriodChanges = {} } = useQuery({
    queryKey: ['crypto-period-changes', globalPeriod],
    queryFn: () => api.crypto.periodChanges(globalPeriod),
    staleTime: 5 * 60 * 1000,
    enabled: !isCryptoDiscoveryDisabled,
  });

  // Build discovery stocks list from cached data with period-based changes
  const discoveryStocks = useMemo(() => {
    if (cachedStocks.length > 0) {
      return cachedStocks.map((s) => ({
        symbol: s.symbol,
        name: s.name,
        sector: s.sector,
        price: livePrices[s.symbol]?.price ?? s.price,
        change: livePrices[s.symbol]?.change ?? s.change,
        changePercent: stockPeriodChanges[s.symbol] ?? s.changePercent,
        marketCap: s.marketCap,
        lastUpdated: s.lastUpdated,
      }));
    }
    return DISCOVERY_STOCKS.map((s) => ({
      ...s,
      price: livePrices[s.symbol]?.price,
      change: livePrices[s.symbol]?.change,
      changePercent: stockPeriodChanges[s.symbol],
      marketCap: undefined as number | undefined,
    }));
  }, [cachedStocks, livePrices, stockPeriodChanges]);

  // Build discovery crypto list from cached data with period-based changes
  const discoveryCrypto = useMemo(() => {
    if (cachedCrypto.length > 0) {
      return cachedCrypto.map((c) => ({
        coinId: c.coinId,
        symbol: c.symbol,
        name: c.name,
        price: liveCryptoPrices[c.coinId]?.usd ?? c.price,
        change: cryptoPeriodChanges[c.coinId] ?? c.changePercent,
        marketCap: c.marketCap,
        lastUpdated: c.lastUpdated,
      }));
    }
    return DISCOVERY_CRYPTO.map((c) => ({
      ...c,
      price: liveCryptoPrices[c.coinId]?.usd,
      change: cryptoPeriodChanges[c.coinId],
      marketCap: undefined as number | undefined,
    }));
  }, [cachedCrypto, liveCryptoPrices, cryptoPeriodChanges]);

  // Data queries for portfolio summary
  const { data: portfolios = [] } = useQuery({
    queryKey: ['portfolios'],
    queryFn: () => api.portfolios.list(),
  });

  const [showArchivedHoldings, setShowArchivedHoldings] = useState(false);
  const { data: stockHoldings = [] } = useQuery({
    queryKey: ['stock-holdings', showArchivedHoldings],
    queryFn: () => api.stockHoldings.list(undefined, showArchivedHoldings),
  });

  const { data: cryptoHoldings = [] } = useQuery({
    queryKey: ['crypto-holdings', showArchivedHoldings],
    queryFn: () => api.cryptoHoldings.list(undefined, showArchivedHoldings),
  });

  const manageStock = stockHoldings.find((h: StockHolding) => h.id === manageStockId) ?? null;
  const manageCrypto = cryptoHoldings.find((h: CryptoHolding) => h.id === manageCryptoId) ?? null;

  // Fetch prices for holdings
  const holdingSymbols = useMemo(() => [...new Set(stockHoldings.map((h: StockHolding) => h.symbol))], [stockHoldings]);
  const holdingCryptoIds = useMemo(() => [...new Set(cryptoHoldings.map((h: CryptoHolding) => h.coin_id))], [cryptoHoldings]);

  // Filter and sort discovery stocks - moved above the refresh handlers
  // below (which need it, in their dependency arrays, to order refreshes
  // to match what's on screen) since a useCallback's dependency array is
  // evaluated eagerly every render, unlike the callback body itself.
  const filteredStocks = useMemo(() => {
    const filtered = discoveryStocks.filter((stock) => {
      const matchesSearch = !stockSearch ||
        stock.symbol.toLowerCase().includes(stockSearch.toLowerCase()) ||
        stock.name.toLowerCase().includes(stockSearch.toLowerCase());
      const matchesSector = stockSectorFilter === 'All' || stock.sector === stockSectorFilter;
      return matchesSearch && matchesSector;
    });

    return filtered.sort((a, b) => {
      let aVal: string | number | undefined;
      let bVal: string | number | undefined;

      switch (stockSortColumn) {
        case 'symbol': aVal = a.symbol; bVal = b.symbol; break;
        case 'name': aVal = a.name; bVal = b.name; break;
        case 'sector': aVal = a.sector; bVal = b.sector; break;
        case 'price': aVal = a.price ?? 0; bVal = b.price ?? 0; break;
        case 'changePercent': aVal = a.changePercent ?? 0; bVal = b.changePercent ?? 0; break;
        case 'marketCap': aVal = a.marketCap ?? 0; bVal = b.marketCap ?? 0; break;
      }

      if (typeof aVal === 'string' && typeof bVal === 'string') {
        return stockSortDirection === 'asc' ? aVal.localeCompare(bVal) : bVal.localeCompare(aVal);
      }
      const numA = Number(aVal) || 0;
      const numB = Number(bVal) || 0;
      return stockSortDirection === 'asc' ? numA - numB : numB - numA;
    });
  }, [discoveryStocks, stockSearch, stockSectorFilter, stockSortColumn, stockSortDirection]);

  // Filter and sort discovery crypto (use discoveryCrypto which combines cached + live data)
  const filteredCrypto = useMemo(() => {
    const filtered = discoveryCrypto.filter((crypto) => {
      return !cryptoSearch ||
        crypto.symbol.toLowerCase().includes(cryptoSearch.toLowerCase()) ||
        crypto.name.toLowerCase().includes(cryptoSearch.toLowerCase());
    });

    return filtered.sort((a, b) => {
      let aVal: string | number | undefined;
      let bVal: string | number | undefined;

      switch (cryptoSortColumn) {
        case 'symbol': aVal = a.symbol; bVal = b.symbol; break;
        case 'name': aVal = a.name; bVal = b.name; break;
        case 'price': aVal = a.price ?? 0; bVal = b.price ?? 0; break;
        case 'change': aVal = a.change ?? 0; bVal = b.change ?? 0; break;
        case 'marketCap': aVal = a.marketCap ?? 0; bVal = b.marketCap ?? 0; break;
      }

      if (typeof aVal === 'string' && typeof bVal === 'string') {
        return cryptoSortDirection === 'asc' ? aVal.localeCompare(bVal) : bVal.localeCompare(aVal);
      }
      const numA = Number(aVal) || 0;
      const numB = Number(bVal) || 0;
      return cryptoSortDirection === 'asc' ? numA - numB : numB - numA;
    });
  }, [discoveryCrypto, cryptoSearch, cryptoSortColumn, cryptoSortDirection]);

  // Stop refresh handler
  const handleStopRefresh = useCallback(() => {
    cancelRefreshRef.current = true;
  }, []);

  // Batch refresh stock prices and history
  const handleRefreshStocks = useCallback(async () => {
    if (isOfflineMode || isRefreshingStocks) return;

    cancelRefreshRef.current = false;
    setIsRefreshingStocks(true);
    try {
      // Refresh whatever's currently visible in the table first, in the
      // exact order it's sorted/filtered to right now - that's what the
      // user is looking at, so that's the order rows should visibly update
      // in as the progress bar advances, rather than some other ordering
      // that doesn't match what's on screen. Holdings and the rest of the
      // discovery universe (anything filtered out of the current table
      // view) still get refreshed too, just appended after.
      const visibleSymbols = filteredStocks.map((s) => s.symbol);
      const sortedDiscoveryStocks = [...discoveryStocks].sort((a, b) => (b.marketCap || 0) - (a.marketCap || 0));
      const allDiscoverySymbols = sortedDiscoveryStocks.map((s) => s.symbol);
      const allSymbols = [...new Set([...visibleSymbols, ...holdingSymbols, ...allDiscoverySymbols])];

      // Refresh in chunks to show progress
      const chunkSize = 10;
      setRefreshProgress({ current: 0, total: allSymbols.length, type: 'stocks' });

      let totalRefreshed = 0;
      let totalSkipped = 0;

      for (let i = 0; i < allSymbols.length; i += chunkSize) {
        if (cancelRefreshRef.current) {
          console.log('Stock refresh cancelled by user');
          break;
        }
        const chunk = allSymbols.slice(i, i + chunkSize);
        const result = await api.stocks.refresh(chunk);
        totalRefreshed += result.refreshed;
        totalSkipped += result.skipped;
        const completedCount = Math.min(i + chunkSize, allSymbols.length);
        setRefreshProgress({ current: completedCount, total: allSymbols.length, type: 'stocks' });
        // Invalidate after every chunk (not just once at the end) so the
        // table's rows actually update as the refresh progresses, instead
        // of the user staring at stale numbers until the whole thing
        // finishes.
        queryClient.invalidateQueries({ queryKey: ['cached-stocks'] });
        queryClient.invalidateQueries({ queryKey: ['stock-period-changes'] });
      }

      if (!cancelRefreshRef.current) {
        setLastStockRefresh(new Date());
      }
      console.log(`Refresh complete: ${totalRefreshed} updated, ${totalSkipped} skipped (already refreshed today)`);

      // Final invalidation covers history/quote too, for whichever stock is
      // currently selected in the detail panel
      queryClient.invalidateQueries({ queryKey: ['cached-stocks'] });
      queryClient.invalidateQueries({ queryKey: ['stock-period-changes'] });
      queryClient.invalidateQueries({ queryKey: ['stock-history'] });
      queryClient.invalidateQueries({ queryKey: ['stock-quote'] });
    } catch (error) {
      console.error('Failed to refresh stock prices:', error);
    } finally {
      setIsRefreshingStocks(false);
      setRefreshProgress({ current: 0, total: 0, type: '' });
      cancelRefreshRef.current = false;
    }
  }, [isOfflineMode, isRefreshingStocks, discoveryStocks, filteredStocks, holdingSymbols, queryClient]);

  // Batch refresh crypto prices and history
  const handleRefreshCrypto = useCallback(async () => {
    if (isOfflineMode || isRefreshingCrypto) return;

    cancelRefreshRef.current = false;
    setIsRefreshingCrypto(true);
    try {
      // Same reasoning as handleRefreshStocks above: whatever's currently
      // visible in the table, in its current sort/filter order, goes
      // first - holdings and the rest of the cached universe (anything
      // filtered out of view) are appended after.
      const visibleCoinIds = filteredCrypto.map((c) => c.coinId);
      const cachedCryptoIds = cachedCrypto.map((c) => c.coinId);
      const allCoinIds = [...new Set([...visibleCoinIds, ...holdingCryptoIds, ...cachedCryptoIds])];

      if (allCoinIds.length === 0) {
        return;
      }

      // Refresh in chunks to show progress (CoinGecko rate limits)
      const chunkSize = 5;
      setRefreshProgress({ current: 0, total: allCoinIds.length, type: 'crypto' });

      let totalRefreshed = 0;
      let totalSkipped = 0;

      for (let i = 0; i < allCoinIds.length; i += chunkSize) {
        if (cancelRefreshRef.current) {
          console.log('Crypto refresh cancelled by user');
          break;
        }
        const chunk = allCoinIds.slice(i, i + chunkSize);
        const result = await api.crypto.refresh(chunk);
        totalRefreshed += result.refreshed;
        totalSkipped += result.skipped;
        const completedCount = Math.min(i + chunkSize, allCoinIds.length);
        setRefreshProgress({ current: completedCount, total: allCoinIds.length, type: 'crypto' });
        // Invalidate after every chunk so the table's rows update as the
        // refresh progresses, not just once at the very end.
        queryClient.invalidateQueries({ queryKey: ['cached-crypto'] });
        queryClient.invalidateQueries({ queryKey: ['crypto-period-changes'] });
      }

      if (!cancelRefreshRef.current) {
        setLastCryptoRefresh(new Date());
      }
      console.log(`Crypto refresh complete: ${totalRefreshed} updated, ${totalSkipped} skipped`);

      // Final invalidation covers history/price too, for whichever coin is
      // currently selected in the detail panel
      queryClient.invalidateQueries({ queryKey: ['cached-crypto'] });
      queryClient.invalidateQueries({ queryKey: ['crypto-period-changes'] });
      queryClient.invalidateQueries({ queryKey: ['crypto-history'] });
      queryClient.invalidateQueries({ queryKey: ['crypto-price'] });
    } catch (error) {
      console.error('Failed to refresh crypto prices:', error);
    } finally {
      setIsRefreshingCrypto(false);
      setRefreshProgress({ current: 0, total: 0, type: '' });
      cancelRefreshRef.current = false;
    }
  }, [isOfflineMode, isRefreshingCrypto, cachedCrypto, filteredCrypto, holdingCryptoIds, queryClient]);

  // Build price maps for holdings from live prices or cached data
  const holdingStockPrices = useMemo(() => {
    const map: Record<string, number> = {};
    holdingSymbols.forEach((symbol) => {
      // Prefer live prices, fallback to cached
      const livePrice = livePrices[symbol]?.price;
      const cachedStock = cachedStocks.find((s) => s.symbol === symbol);
      map[symbol] = livePrice ?? cachedStock?.price ?? 0;
    });
    return map;
  }, [holdingSymbols, livePrices, cachedStocks]);

  const holdingCryptoPrices = useMemo(() => {
    const map: Record<string, number> = {};
    holdingCryptoIds.forEach((coinId) => {
      // Prefer live prices, fallback to cached - mirrors holdingStockPrices.
      // liveCryptoPrices is never populated (no setter is ever called), so
      // without the cachedCrypto fallback this always fell through to 0,
      // which made every crypto holding's unrealized gain/loss silently
      // show $0 everywhere on this page.
      const livePrice = liveCryptoPrices[coinId]?.usd;
      const cachedCoin = cachedCrypto.find((c) => c.coinId === coinId);
      map[coinId] = livePrice ?? cachedCoin?.price ?? 0;
    });
    return map;
  }, [holdingCryptoIds, liveCryptoPrices, cachedCrypto]);

  // Which portfolio the Portfolio Summary tab's value cards/breakdown are
  // scoped to - 'all' combines everything (unchanged default behavior),
  // 'unassigned' is holdings with no portfolio_id, otherwise a specific
  // portfolio's id. Only narrows portfolioTotals below (and whatever reads
  // it) - realized gains/tax-loss-harvesting stay global, they're not
  // tracked per-portfolio on the backend.
  const [portfolioFilter, setPortfolioFilter] = useState<number | 'all' | 'unassigned'>('all');

  const filteredStockHoldings = useMemo(() => {
    if (portfolioFilter === 'all') return stockHoldings;
    if (portfolioFilter === 'unassigned') return stockHoldings.filter((h: StockHolding) => h.portfolio_id == null);
    return stockHoldings.filter((h: StockHolding) => h.portfolio_id === portfolioFilter);
  }, [stockHoldings, portfolioFilter]);

  const filteredCryptoHoldings = useMemo(() => {
    if (portfolioFilter === 'all') return cryptoHoldings;
    if (portfolioFilter === 'unassigned') return cryptoHoldings.filter((h: CryptoHolding) => h.portfolio_id == null);
    return cryptoHoldings.filter((h: CryptoHolding) => h.portfolio_id === portfolioFilter);
  }, [cryptoHoldings, portfolioFilter]);

  // Calculate portfolio totals
  const portfolioTotals = useMemo(() => {
    let stockValue = 0;
    let stockCost = 0;
    filteredStockHoldings.forEach((h: StockHolding) => {
      stockCost += h.shares * h.purchase_price;
      stockValue += h.shares * (holdingStockPrices[h.symbol] || h.purchase_price);
    });

    let cryptoValue = 0;
    let cryptoCost = 0;
    filteredCryptoHoldings.forEach((h: CryptoHolding) => {
      cryptoCost += h.amount * h.purchase_price;
      cryptoValue += h.amount * (holdingCryptoPrices[h.coin_id] || h.purchase_price);
    });

    const totalValue = stockValue + cryptoValue;
    const totalCost = stockCost + cryptoCost;
    const totalGain = totalValue - totalCost;
    const totalGainPercent = totalCost > 0 ? (totalGain / totalCost) * 100 : 0;

    return { stockValue, stockCost, cryptoValue, cryptoCost, totalValue, totalCost, totalGain, totalGainPercent };
  }, [filteredStockHoldings, filteredCryptoHoldings, holdingStockPrices, holdingCryptoPrices]);

  // Per-holding value-over-time for the Portfolio Summary chart. Fetches
  // history for every distinct symbol/coin the user holds (across all
  // portfolios, not just the filtered one) once, gated to the portfolio
  // tab - switching the portfolio filter then just re-slices the same
  // cached history instead of re-fetching.
  const allHeldSymbols = useMemo(() => [...new Set(stockHoldings.map((h: StockHolding) => h.symbol))], [stockHoldings]);
  const allHeldCoinIds = useMemo(() => [...new Set(cryptoHoldings.map((h: CryptoHolding) => h.coin_id))], [cryptoHoldings]);

  const holdingStockHistoryResults = useQueries({
    queries: allHeldSymbols.map((symbol) => ({
      queryKey: ['stock-history', symbol, globalPeriod],
      queryFn: () => api.stocks.history(symbol, globalPeriod),
      enabled: activeTab === 'portfolio',
      staleTime: 5 * 60 * 1000,
    })),
  });
  const holdingCryptoHistoryResults = useQueries({
    queries: allHeldCoinIds.map((coinId) => ({
      queryKey: ['crypto-history', coinId, globalPeriod],
      queryFn: () => api.crypto.history(coinId, globalPeriod),
      enabled: activeTab === 'portfolio',
      staleTime: 5 * 60 * 1000,
    })),
  });

  // Stable identity -> color assignment, independent of the portfolio
  // filter or which holdings currently sort to the top - computed once
  // from every distinct symbol/coin the user holds, in a fixed
  // (alphabetical) order, so a given holding is always the same color.
  // Only the first 8 (the palette's token ceiling) get a real hue; any
  // further holdings always fold into "Other" rather than reuse one.
  const holdingColors = useMemo(() => {
    const allKeys = [...allHeldSymbols, ...allHeldCoinIds].sort();
    const colors: Record<string, string> = {};
    allKeys.forEach((key, i) => {
      colors[key] = i < HOLDING_PALETTE.length ? HOLDING_PALETTE[i] : HOLDING_OTHER_COLOR;
    });
    return colors;
  }, [allHeldSymbols, allHeldCoinIds]);

  // Merge every (filtered) holding's forward-filled price history into one
  // by-date series, combining same-symbol lots, capping the individually
  // plotted entities at the palette's token ceiling and folding the
  // smallest remainder into "Other" so the chart never grows an unbounded
  // number of series.
  const portfolioProgression = useMemo(() => {
    if (activeTab !== 'portfolio') return { data: [], entities: [] as { key: string; name: string; color: string }[] };

    type Entity = { key: string; name: string; shares: number; series: { date: string; close: number }[] };
    const entities = new Map<string, Entity>();

    filteredStockHoldings.forEach((h: StockHolding) => {
      const idx = allHeldSymbols.indexOf(h.symbol);
      const series = holdingStockHistoryResults[idx]?.data?.data || [];
      const existing = entities.get(h.symbol);
      if (existing) {
        existing.shares += h.shares;
      } else {
        entities.set(h.symbol, { key: h.symbol, name: h.symbol, shares: h.shares, series });
      }
    });
    filteredCryptoHoldings.forEach((h: CryptoHolding) => {
      const idx = allHeldCoinIds.indexOf(h.coin_id);
      const series = holdingCryptoHistoryResults[idx]?.data?.data || [];
      const existing = entities.get(h.coin_id);
      if (existing) {
        existing.shares += h.amount;
      } else {
        entities.set(h.coin_id, { key: h.coin_id, name: h.symbol.toUpperCase(), shares: h.amount, series });
      }
    });

    if (entities.size === 0) return { data: [], entities: [] };

    const allDates = new Set<string>();
    entities.forEach((e) => e.series.forEach((p) => allDates.add(p.date)));
    const sortedDates = Array.from(allDates).sort();

    const pointers: Record<string, number> = {};
    const lastPrice: Record<string, number> = {};
    const entityList = Array.from(entities.values());

    const rawData = sortedDates.map((date) => {
      const point: Record<string, number | string> = { date };
      let total = 0;
      entityList.forEach((e) => {
        let p = pointers[e.key] ?? 0;
        while (p < e.series.length && e.series[p].date <= date) {
          lastPrice[e.key] = e.series[p].close;
          p += 1;
        }
        pointers[e.key] = p;
        const value = e.shares * (lastPrice[e.key] ?? 0);
        point[e.key] = value;
        total += value;
      });
      point.total = total;
      return point;
    });

    // Rank by current (latest) value to decide which holdings get their own
    // band vs fold into "Other" - the color assignment itself stays keyed
    // to identity (holdingColors), never to this rank.
    const latest = rawData[rawData.length - 1];
    const ranked = [...entityList].sort((a, b) => (Number(latest?.[b.key]) || 0) - (Number(latest?.[a.key]) || 0));
    const shown = ranked.slice(0, HOLDING_PALETTE.length);
    const folded = ranked.slice(HOLDING_PALETTE.length);

    const data = folded.length === 0 ? rawData : rawData.map((point) => {
      const otherTotal = folded.reduce((sum, e) => sum + (Number(point[e.key]) || 0), 0);
      const next: Record<string, number | string> = { ...point, other: otherTotal };
      folded.forEach((e) => delete next[e.key]);
      return next;
    });

    const resultEntities = shown.map((e) => ({ key: e.key, name: e.name, color: holdingColors[e.key] || HOLDING_OTHER_COLOR }));
    if (folded.length > 0) {
      resultEntities.push({ key: 'other', name: `Other (${folded.length})`, color: HOLDING_OTHER_COLOR });
    }

    return { data, entities: resultEntities };
  }, [activeTab, filteredStockHoldings, filteredCryptoHoldings, allHeldSymbols, allHeldCoinIds, holdingStockHistoryResults, holdingCryptoHistoryResults, holdingColors]);

  // Calculate sector performance from cached stocks
  const sectorPerformance = useMemo(() => {
    const sectors: Record<string, { count: number; totalChange: number; avgPE: number; peCount: number; totalMarketCap: number }> = {};

    cachedStocks.forEach((s) => {
      if (!s.sector) return;
      if (!sectors[s.sector]) {
        sectors[s.sector] = { count: 0, totalChange: 0, avgPE: 0, peCount: 0, totalMarketCap: 0 };
      }
      sectors[s.sector].count++;
      if (stockPeriodChanges[s.symbol] !== undefined) {
        sectors[s.sector].totalChange += stockPeriodChanges[s.symbol];
      }
      if (s.pe && s.pe > 0 && s.pe < 500) {
        sectors[s.sector].avgPE += s.pe;
        sectors[s.sector].peCount++;
      }
      sectors[s.sector].totalMarketCap += s.marketCap || 0;
    });

    return Object.entries(sectors)
      .map(([sector, data]) => ({
        sector,
        count: data.count,
        avgChange: data.count > 0 ? data.totalChange / data.count : 0,
        avgPE: data.peCount > 0 ? data.avgPE / data.peCount : null,
        totalMarketCap: data.totalMarketCap,
      }))
      .sort((a, b) => b.avgChange - a.avgChange);
  }, [cachedStocks, stockPeriodChanges]);

  // Treemap input for Industry Performance - tile area is each sector's
  // total market cap (the "by market cap" axis), tile color is avgChange
  // (the performance axis), replacing the flat %-card grid with a single
  // plot that shows both at once.
  const sectorTreemapData = useMemo(
    () => sectorPerformance.filter((s) => s.totalMarketCap > 0).map((s) => ({
      name: s.sector,
      size: s.totalMarketCap,
      avgChange: s.avgChange,
      count: s.count,
      avgPE: s.avgPE,
    })),
    [sectorPerformance]
  );
  const sectorMaxAbsChange = useMemo(
    () => sectorTreemapData.reduce((max, s) => Math.max(max, Math.abs(s.avgChange)), 0),
    [sectorTreemapData]
  );

  // Group crypto by market cap tier
  const cryptoByTier = useMemo(() => {
    const tiers = {
      large: [] as typeof discoveryCrypto,    // > $10B
      mid: [] as typeof discoveryCrypto,      // $1B - $10B
      small: [] as typeof discoveryCrypto,    // < $1B
    };

    discoveryCrypto.forEach((c) => {
      const mcap = c.marketCap || 0;
      if (mcap > 10e9) tiers.large.push(c);
      else if (mcap > 1e9) tiers.mid.push(c);
      else tiers.small.push(c);
    });

    const calcTierStats = (tier: typeof discoveryCrypto) => {
      const withChange = tier.filter(c => c.change !== undefined);
      const avgChange = withChange.length > 0
        ? withChange.reduce((sum, c) => sum + (c.change || 0), 0) / withChange.length
        : 0;
      const totalMcap = tier.reduce((sum, c) => sum + (c.marketCap || 0), 0);
      return { count: tier.length, avgChange, totalMcap, top: tier.slice(0, 3) };
    };

    return {
      large: calcTierStats(tiers.large),
      mid: calcTierStats(tiers.mid),
      small: calcTierStats(tiers.small),
    };
  }, [discoveryCrypto]);

  // Generate stock recommendations based on P/E, price vs sector, etc.
  // Undervalued = low P/E + underperforming sector (potential rebound)
  const stockRecommendations = useMemo(() => {
    const sectorAvgPE: Record<string, number> = {};
    const sectorAvgChange: Record<string, number> = {};
    sectorPerformance.forEach(s => {
      if (s.avgPE) sectorAvgPE[s.sector] = s.avgPE;
      sectorAvgChange[s.sector] = s.avgChange;
    });

    return cachedStocks
      .filter(s => s.price && s.pe && s.pe > 0 && s.pe < 100 && s.sector && sectorAvgPE[s.sector])
      .map(s => {
        const stockPE = s.pe!;
        const sectorPE = sectorAvgPE[s.sector!] || stockPE;
        const peDiscount = ((sectorPE - stockPE) / sectorPE) * 100;
        const periodChange = stockPeriodChanges[s.symbol] || 0;
        const sectorChange = sectorAvgChange[s.sector!] || 0;
        const relativePerformance = periodChange - sectorChange; // Negative = underperforming sector
        // Score: P/E discount (50%) + underperformance magnitude (50%) - looking for beaten-down value stocks
        const underperformance = -relativePerformance; // Convert to positive for scoring
        const score = peDiscount * 0.5 + (underperformance > 0 ? underperformance * 0.5 : 0);
        return { ...s, peDiscount, score, sectorPE, periodChange, sectorChange, relativePerformance };
      })
      .filter(s => s.peDiscount > 10 && s.relativePerformance < 0) // P/E below avg AND underperforming sector
      .sort((a, b) => b.score - a.score)
      .slice(0, 10);
  }, [cachedStocks, sectorPerformance, stockPeriodChanges]);

  // Generate overvalued stock picks
  // Overvalued = high P/E + outperforming sector (potential correction)
  const overvaluedStocks = useMemo(() => {
    const sectorAvgPE: Record<string, number> = {};
    const sectorAvgChange: Record<string, number> = {};
    sectorPerformance.forEach(s => {
      if (s.avgPE) sectorAvgPE[s.sector] = s.avgPE;
      sectorAvgChange[s.sector] = s.avgChange;
    });

    return cachedStocks
      .filter(s => s.price && s.pe && s.pe > 0 && s.pe < 500 && s.sector && sectorAvgPE[s.sector])
      .map(s => {
        const stockPE = s.pe!;
        const sectorPE = sectorAvgPE[s.sector!] || stockPE;
        const pePremium = ((stockPE - sectorPE) / sectorPE) * 100;
        const periodChange = stockPeriodChanges[s.symbol] || 0;
        const sectorChange = sectorAvgChange[s.sector!] || 0;
        const relativePerformance = periodChange - sectorChange; // Positive = outperforming sector
        // Score: P/E premium (50%) + outperformance (50%) - looking for overextended stocks
        const score = pePremium * 0.5 + (relativePerformance > 0 ? relativePerformance * 0.5 : 0);
        return { ...s, pePremium, sectorPE, periodChange, sectorChange, relativePerformance, score };
      })
      .filter(s => s.pePremium > 20 && s.relativePerformance > 0) // P/E above avg AND outperforming sector
      .sort((a, b) => b.score - a.score)
      .slice(0, 10);
  }, [cachedStocks, sectorPerformance, stockPeriodChanges]);

  // Generate crypto recommendations based on performance and market cap
  const cryptoRecommendations = useMemo(() => {
    return discoveryCrypto
      .filter(c => c.price && c.marketCap && c.marketCap > 100e6) // At least $100M market cap
      .map(c => {
        const change = c.change || 0;
        const mcapScore = c.marketCap ? Math.log10(c.marketCap) / 12 : 0; // Normalize to 0-1
        const score = change * 0.6 + mcapScore * 40;
        return { ...c, score };
      })
      .sort((a, b) => b.score - a.score)
      .slice(0, 10);
  }, [discoveryCrypto]);

  // Sort handler helpers
  const handleStockSort = (column: typeof stockSortColumn) => {
    if (stockSortColumn === column) {
      setStockSortDirection(d => d === 'asc' ? 'desc' : 'asc');
    } else {
      setStockSortColumn(column);
      setStockSortDirection('desc');
    }
  };

  const handleCryptoSort = (column: typeof cryptoSortColumn) => {
    if (cryptoSortColumn === column) {
      setCryptoSortDirection(d => d === 'asc' ? 'desc' : 'asc');
    } else {
      setCryptoSortColumn(column);
      setCryptoSortDirection('desc');
    }
  };

  // Mutations
  const createPortfolioMutation = useMutation({
    mutationFn: (data: { name: string; count_in_networth: boolean; cash_balance?: number }) => api.portfolios.create(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['portfolios'] });
      setShowAddPortfolio(false);
    },
  });

  const deletePortfolioMutation = useMutation({
    mutationFn: (id: number) => api.portfolios.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['portfolios'] });
      queryClient.invalidateQueries({ queryKey: ['stock-holdings'] });
      queryClient.invalidateQueries({ queryKey: ['crypto-holdings'] });
    },
  });

  const updatePortfolioMutation = useMutation({
    mutationFn: ({ id, data }: { id: number; data: { name: string; description?: string; count_in_networth: boolean; cash_balance?: number } }) =>
      api.portfolios.update(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['portfolios'] });
      queryClient.invalidateQueries({ queryKey: ['portfolio-values'] });
      setEditPortfolio(null);
    },
  });

  const createStockMutation = useMutation({
    mutationFn: (data: Omit<StockHolding, 'id'>) => api.stockHoldings.create(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['stock-holdings'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      setShowAddStock(false);
      setPrefillStock(null);
    },
  });

  const deleteStockMutation = useMutation({
    mutationFn: (id: number) => api.stockHoldings.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['stock-holdings'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
    },
  });

  const createCryptoMutation = useMutation({
    mutationFn: (data: Omit<CryptoHolding, 'id'>) => api.cryptoHoldings.create(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['crypto-holdings'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      setShowAddCrypto(false);
      setPrefillCrypto(null);
    },
  });

  const deleteCryptoMutation = useMutation({
    mutationFn: (id: number) => api.cryptoHoldings.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['crypto-holdings'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
    },
  });

  const invalidateHoldingHistory = () => {
    queryClient.invalidateQueries({ queryKey: ['stock-holdings'] });
    queryClient.invalidateQueries({ queryKey: ['crypto-holdings'] });
    queryClient.invalidateQueries({ queryKey: ['stock-holding-history'] });
    queryClient.invalidateQueries({ queryKey: ['crypto-holding-history'] });
    queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
    queryClient.invalidateQueries({ queryKey: ['net-worth-history'] });
    queryClient.invalidateQueries({ queryKey: ['realized-gains'] });
  };

  const buyStockMutation = useMutation({
    mutationFn: ({ id, shares, price_per_share, date }: { id: number; shares: number; price_per_share: number; date: string }) =>
      api.stockHoldings.buy(id, { shares, price_per_share, date }),
    onSuccess: invalidateHoldingHistory,
  });

  const sellStockMutation = useMutation({
    mutationFn: ({ id, shares, price_per_share, date }: { id: number; shares: number; price_per_share: number; date: string }) =>
      api.stockHoldings.sell(id, { shares, price_per_share, date }),
    onSuccess: () => {
      invalidateHoldingHistory();
      setManageStockId(null);
    },
  });

  const buyCryptoMutation = useMutation({
    mutationFn: ({ id, amount, price_per_unit, date }: { id: number; amount: number; price_per_unit: number; date: string }) =>
      api.cryptoHoldings.buy(id, { amount, price_per_unit, date }),
    onSuccess: invalidateHoldingHistory,
  });

  const sellCryptoMutation = useMutation({
    mutationFn: ({ id, amount, price_per_unit, date }: { id: number; amount: number; price_per_unit: number; date: string }) =>
      api.cryptoHoldings.sell(id, { amount, price_per_unit, date }),
    onSuccess: () => {
      invalidateHoldingHistory();
      setManageCryptoId(null);
    },
  });

  const { data: stockHoldingHistory = [] } = useQuery({
    queryKey: ['stock-holding-history', manageStock?.id],
    queryFn: () => api.stockHoldings.history(manageStock!.id),
    enabled: !!manageStock,
  });

  const { data: cryptoHoldingHistory = [] } = useQuery({
    queryKey: ['crypto-holding-history', manageCrypto?.id],
    queryFn: () => api.cryptoHoldings.history(manageCrypto!.id),
    enabled: !!manageCrypto,
  });

  // Form handlers
  const handleAddPortfolio = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const formData = new FormData(e.currentTarget);
    createPortfolioMutation.mutate({
      name: formData.get('name') as string,
      count_in_networth: formData.get('count_in_networth') === 'on',
      cash_balance: parseFloat(formData.get('cash_balance') as string) || 0,
    });
  };

  const handleEditPortfolio = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (!editPortfolio) return;
    const formData = new FormData(e.currentTarget);
    updatePortfolioMutation.mutate({
      id: editPortfolio.id,
      data: {
        name: formData.get('name') as string,
        count_in_networth: formData.get('count_in_networth') === 'on',
        cash_balance: parseFloat(formData.get('cash_balance') as string) || 0,
      },
    });
  };

  const handleAddStock = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const formData = new FormData(e.currentTarget);
    const portfolioId = formData.get('portfolio_id') as string;
    createStockMutation.mutate({
      symbol: (formData.get('symbol') as string).toUpperCase(),
      shares: parseFloat(formData.get('shares') as string),
      purchase_price: parseFloat(formData.get('purchase_price') as string),
      purchase_date: formData.get('purchase_date') as string || undefined,
      portfolio_id: portfolioId ? parseInt(portfolioId) : undefined,
      notes: formData.get('notes') as string || undefined,
    });
  };

  const handleAddCrypto = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const formData = new FormData(e.currentTarget);
    const portfolioId = formData.get('portfolio_id') as string;
    createCryptoMutation.mutate({
      coin_id: (formData.get('coin_id') as string).toLowerCase(),
      symbol: (formData.get('symbol') as string).toUpperCase(),
      amount: parseFloat(formData.get('amount') as string),
      purchase_price: parseFloat(formData.get('purchase_price') as string),
      purchase_date: formData.get('purchase_date') as string || undefined,
      portfolio_id: portfolioId ? parseInt(portfolioId) : undefined,
      notes: formData.get('notes') as string || undefined,
    });
  };

  const sectors = ['All', 'Technology', 'Healthcare', 'Finance', 'Consumer', 'Energy', 'Industrial', 'Communication', 'Materials', 'Utilities', 'Real Estate'];

  const tabs = [
    { id: 'portfolio' as const, label: 'Portfolio Summary', icon: TrendingUp },
    { id: 'stockSummary' as const, label: 'Stock Summary', icon: BarChart3 },
    { id: 'stocks' as const, label: 'Stocks', icon: Briefcase },
    { id: 'crypto' as const, label: 'Crypto', icon: Bitcoin },
    { id: 'market' as const, label: 'Market', icon: Search },
    { id: 'portfolios' as const, label: 'Manage Portfolios', icon: Settings },
  ];

  const isGain = portfolioTotals.totalGain >= 0;

  const { data: realizedGainsData } = useQuery({
    queryKey: ['realized-gains'],
    queryFn: () => api.investments.realizedGains(),
    enabled: activeTab === 'portfolio',
  });

  const { data: taxLossData } = useQuery({
    queryKey: ['tax-loss-harvesting'],
    queryFn: () => api.investments.taxLossHarvesting(),
    enabled: activeTab === 'portfolio',
  });

  // Per-portfolio value breakdown (Retirement/HSA/Personal etc., plus an
  // "Unassigned" bucket) - lets the Portfolio Summary tab show a combined
  // total and let you click through individual portfolios, instead of
  // always lumping every holding together.
  const { data: portfolioValues = [] } = useQuery({
    queryKey: ['portfolio-values'],
    queryFn: () => api.portfolios.values(),
    enabled: activeTab === 'portfolio',
  });

  const [targetStockPctInput, setTargetStockPctInput] = useState<string | null>(null);
  const targetStockPct = targetStockPctInput !== null
    ? parseFloat(targetStockPctInput) || 0
    : parseFloat(profile?.target_stock_allocation ?? '') || null;

  const saveTargetAllocationMutation = useMutation({
    mutationFn: (pct: number) => api.profile.update({ ...profile, target_stock_allocation: String(pct) }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['profile'] });
      setTargetStockPctInput(null);
    },
  });

  const rebalanceSuggestion = useMemo(() => {
    if (targetStockPct === null || portfolioTotals.totalValue <= 0) return null;
    const currentStockPct = (portfolioTotals.stockValue / portfolioTotals.totalValue) * 100;
    const targetStockValue = portfolioTotals.totalValue * (targetStockPct / 100);
    const delta = targetStockValue - portfolioTotals.stockValue;
    return { currentStockPct, targetStockPct, delta };
  }, [targetStockPct, portfolioTotals]);

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex justify-between items-center">
        <div className="flex items-center gap-4">
          <h1 className="text-2xl font-bold">Investments</h1>
          {isOfflineMode && (
            <span className="flex items-center gap-1 px-2 py-1 bg-yellow-900/50 text-yellow-400 text-sm rounded">
              <WifiOff size={14} />
              Offline Mode
            </span>
          )}
        </div>
        <div className="flex items-center gap-3">
          {/* Global Time Period Filter */}
          <div className="flex items-center gap-2">
            <span className="text-sm text-gray-400">Time Period:</span>
            <Select
              value={globalPeriod}
              onChange={(e) => setGlobalPeriod(e.target.value)}
              options={[
                { value: '1d', label: '1 Day' },
                { value: '5d', label: '1 Week' },
                { value: '1mo', label: '1 Month' },
                { value: '3mo', label: '3 Months' },
                { value: '6mo', label: '6 Months' },
                { value: '1y', label: '1 Year' },
                { value: '2y', label: '2 Years' },
                { value: '5y', label: '5 Years' },
                { value: 'all', label: 'All Time' },
              ]}
            />
          </div>
          {/* Last refresh timestamps */}
          <div className="flex flex-col text-xs text-gray-500">
            {lastStockRefresh && !isRefreshingStocks && (
              <span>Stocks: {lastStockRefresh.toLocaleTimeString()}</span>
            )}
            {lastCryptoRefresh && !isRefreshingCrypto && (
              <span>Crypto: {lastCryptoRefresh.toLocaleTimeString()}</span>
            )}
          </div>

          {/* Progress bar when refreshing */}
          {(isRefreshingStocks || isRefreshingCrypto) && refreshProgress.total > 0 ? (
            <div className="flex items-center gap-2">
              <span className="text-xs text-gray-400 capitalize">{refreshProgress.type}:</span>
              <div className="w-32 h-2 bg-gray-700 rounded-full overflow-hidden">
                <div
                  className="h-full bg-primary transition-all duration-300"
                  style={{ width: `${(refreshProgress.current / refreshProgress.total) * 100}%` }}
                />
              </div>
              <span className="text-xs text-gray-400">
                {refreshProgress.current}/{refreshProgress.total}
              </span>
              <button
                onClick={handleStopRefresh}
                className="p-1 hover:bg-red-600 rounded text-gray-400 hover:text-white"
                title="Stop refresh"
              >
                <Square size={14} />
              </button>
            </div>
          ) : (
            <div className="flex gap-2">
              <Button
                variant="secondary"
                size="sm"
                onClick={handleRefreshStocks}
                disabled={isRefreshingStocks || isRefreshingCrypto || isOfflineMode}
              >
                <RefreshCw size={16} className={`mr-1 ${isRefreshingStocks ? 'animate-spin' : ''}`} />
                Stocks
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={handleRefreshCrypto}
                disabled={isRefreshingStocks || isRefreshingCrypto || isOfflineMode}
              >
                <RefreshCw size={16} className={`mr-1 ${isRefreshingCrypto ? 'animate-spin' : ''}`} />
                Crypto
              </Button>
            </div>
          )}
        </div>
      </div>

      {/* Tabs */}
      <div className="flex gap-1 bg-gray-800 p-1 rounded-lg w-fit">
        {tabs.map((tab) => {
          const Icon = tab.icon;
          return (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`flex items-center gap-2 px-4 py-2 rounded-md font-medium transition-colors ${
                activeTab === tab.id
                  ? 'bg-primary text-white'
                  : 'text-gray-400 hover:text-white hover:bg-gray-700'
              }`}
            >
              <Icon size={18} />
              {tab.label}
            </button>
          );
        })}
      </div>

      {/* Stock Summary Tab - Industry Performance & Picks */}
      {activeTab === 'stockSummary' && (
        <div className="space-y-6">
          {/* Industry Performance */}
          <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
            <div className="flex justify-between items-center mb-4">
              <h2 className="text-lg font-semibold">Industry Performance</h2>
              <span className="text-sm text-gray-400">
                Showing changes for: <span className="text-white font-medium">{
                  globalPeriod === '1d' ? '1 Day' :
                  globalPeriod === '5d' ? '1 Week' :
                  globalPeriod === '1mo' ? '1 Month' :
                  globalPeriod === '3mo' ? '3 Months' :
                  globalPeriod === '6mo' ? '6 Months' :
                  globalPeriod === '1y' ? '1 Year' :
                  globalPeriod === '2y' ? '2 Years' :
                  globalPeriod === '5y' ? '5 Years' : 'All Time'
                }</span>
              </span>
            </div>
            <ResponsiveContainer width="100%" height={420}>
              <Treemap
                data={sectorTreemapData}
                dataKey="size"
                stroke="#1f2937"
                fill="#374151"
                content={<SectorTreemapCell maxAbsChange={sectorMaxAbsChange} />}
              >
                <Tooltip content={<SectorTreemapTooltip />} />
              </Treemap>
            </ResponsiveContainer>
            <div className="flex items-center justify-center gap-4 mt-3 text-xs text-gray-400">
              <span className="flex items-center gap-1.5"><span className="inline-block w-3 h-3 rounded-sm" style={{ backgroundColor: performanceColor(-sectorMaxAbsChange, sectorMaxAbsChange) }} /> Declining</span>
              <span className="flex items-center gap-1.5"><span className="inline-block w-3 h-3 rounded-sm" style={{ backgroundColor: performanceColor(0, sectorMaxAbsChange) }} /> Flat</span>
              <span className="flex items-center gap-1.5"><span className="inline-block w-3 h-3 rounded-sm" style={{ backgroundColor: performanceColor(sectorMaxAbsChange, sectorMaxAbsChange) }} /> Rising</span>
              <span className="text-gray-500">· Tile size = total market cap</span>
            </div>
          </div>

          {/* Undervalued Picks */}
          <div className="grid grid-cols-2 gap-6">
            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
              <h2 className="text-lg font-semibold mb-4 text-green-400">Undervalued Picks</h2>
              <p className="text-sm text-gray-400 mb-3">Low P/E + lagging sector (potential rebound)</p>
              <div className="overflow-auto max-h-80">
                <table className="w-full text-sm">
                  <thead className="bg-gray-700 sticky top-0">
                    <tr>
                      <th className="text-left p-2">Stock</th>
                      <th className="text-right p-2">P/E Disc.</th>
                      <th className="text-right p-2">Change</th>
                      <th className="text-right p-2">vs Sector</th>
                    </tr>
                  </thead>
                  <tbody>
                    {stockRecommendations.map((s) => (
                      <tr key={s.symbol} className="border-t border-gray-700 hover:bg-gray-700/50 cursor-pointer"
                          onClick={() => { setSelectedStock(s.symbol); setActiveTab('stocks'); }}>
                        <td className="p-2">
                          <div className="font-semibold">{s.symbol}</div>
                          <div className="text-xs text-gray-400">{s.sector}</div>
                        </td>
                        <td className="p-2 text-right text-green-400">-{s.peDiscount?.toFixed(0)}%</td>
                        <td className={`p-2 text-right ${s.periodChange >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                          {s.periodChange >= 0 ? '+' : ''}{s.periodChange?.toFixed(1)}%
                        </td>
                        <td className={`p-2 text-right ${s.relativePerformance >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                          {s.relativePerformance >= 0 ? '+' : ''}{s.relativePerformance?.toFixed(1)}%
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
              <h2 className="text-lg font-semibold mb-4 text-red-400">Overvalued Picks</h2>
              <p className="text-sm text-gray-400 mb-3">High P/E + outperforming sector (potential correction)</p>
              <div className="overflow-auto max-h-80">
                <table className="w-full text-sm">
                  <thead className="bg-gray-700 sticky top-0">
                    <tr>
                      <th className="text-left p-2">Stock</th>
                      <th className="text-right p-2">P/E Prem.</th>
                      <th className="text-right p-2">Change</th>
                      <th className="text-right p-2">vs Sector</th>
                    </tr>
                  </thead>
                  <tbody>
                    {overvaluedStocks.map((s) => (
                      <tr key={s.symbol} className="border-t border-gray-700 hover:bg-gray-700/50 cursor-pointer"
                          onClick={() => { setSelectedStock(s.symbol); setActiveTab('stocks'); }}>
                        <td className="p-2">
                          <div className="font-semibold">{s.symbol}</div>
                          <div className="text-xs text-gray-400">{s.sector}</div>
                        </td>
                        <td className="p-2 text-right text-red-400">+{s.pePremium?.toFixed(0)}%</td>
                        <td className={`p-2 text-right ${s.periodChange >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                          {s.periodChange >= 0 ? '+' : ''}{s.periodChange?.toFixed(1)}%
                        </td>
                        <td className={`p-2 text-right ${s.relativePerformance >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                          {s.relativePerformance >= 0 ? '+' : ''}{s.relativePerformance?.toFixed(1)}%
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>

          {/* Crypto by Market Cap Tier */}
          <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
            <h2 className="text-lg font-semibold mb-4">Crypto by Market Cap</h2>
            <div className="grid grid-cols-3 gap-4">
              {Object.entries(cryptoByTier).map(([tier, data]) => (
                <div key={tier} className="bg-gray-700/50 rounded-lg p-3">
                  <div className="font-semibold capitalize mb-2">{tier} Cap</div>
                  <div className="text-sm text-gray-400">{data.count} coins</div>
                  <div className={`text-lg font-bold ${data.avgChange >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                    {data.avgChange >= 0 ? '+' : ''}{data.avgChange.toFixed(1)}%
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Portfolio Summary Tab */}
      {activeTab === 'portfolio' && (
        <div className="space-y-6">
          {/* Portfolio Switcher - click through individual portfolios
              (Retirement/HSA/Personal etc.) or view them combined. Narrows
              portfolioTotals below; Realized Gain/Loss and tax-loss
              harvesting stay global regardless of selection. */}
          {portfolioValues.length > 0 && (
            <div className="flex flex-wrap gap-2">
              <button
                onClick={() => setPortfolioFilter('all')}
                className={`px-4 py-2 rounded-lg border text-left transition-colors ${
                  portfolioFilter === 'all' ? 'bg-primary/20 border-primary' : 'bg-gray-800 border-gray-700 hover:border-gray-600'
                }`}
              >
                <div className="text-xs text-gray-400">All Portfolios</div>
                <div className="font-semibold">{formatMoney(portfolioValues.reduce((sum, p) => sum + p.total_value, 0))}</div>
              </button>
              {portfolioValues.map((p) => {
                const filterValue = p.portfolio_id ?? 'unassigned';
                return (
                  <button
                    key={filterValue}
                    onClick={() => setPortfolioFilter(filterValue)}
                    className={`px-4 py-2 rounded-lg border text-left transition-colors ${
                      portfolioFilter === filterValue ? 'bg-primary/20 border-primary' : 'bg-gray-800 border-gray-700 hover:border-gray-600'
                    }`}
                  >
                    <div className="text-xs text-gray-400">{p.name}</div>
                    <div className="font-semibold">{formatMoney(p.total_value)}</div>
                  </button>
                );
              })}
            </div>
          )}

          {/* Portfolio Progression - each held stock/crypto's value over
              time, stacked so the top of the stack reads as the combined
              total for whichever portfolio is selected above. */}
          <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
            <h2 className="text-lg font-semibold mb-4">Portfolio Progression</h2>
            {portfolioProgression.data.length === 0 ? (
              <p className="text-gray-400 text-sm py-16 text-center">
                No price history yet for these holdings - use the Refresh buttons above to populate this chart.
              </p>
            ) : (
              <ResponsiveContainer width="100%" height={380}>
                <AreaChart data={portfolioProgression.data}>
                  <defs>
                    {portfolioProgression.entities.map((e) => (
                      <linearGradient key={e.key} id={`holding-gradient-${e.key}`} x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor={e.color} stopOpacity={0.1} />
                        <stop offset="100%" stopColor={e.color} stopOpacity={0.1} />
                      </linearGradient>
                    ))}
                  </defs>
                  <XAxis
                    dataKey="date"
                    stroke="#898781"
                    tick={{ fill: '#898781', fontSize: 12 }}
                    tickFormatter={(val) => {
                      const d = parseLocalDate(val);
                      return `${d.getMonth() + 1}/${d.getDate()}`;
                    }}
                  />
                  <YAxis
                    stroke="#898781"
                    tick={{ fill: '#898781', fontSize: 12 }}
                    tickFormatter={(val) => {
                      const absVal = Math.abs(val);
                      if (absVal >= 1000000) return `$${(val / 1000000).toFixed(1)}M`;
                      if (absVal >= 1000) return `$${(val / 1000).toFixed(0)}K`;
                      return `$${val}`;
                    }}
                  />
                  <Tooltip content={<PortfolioProgressionTooltip entities={portfolioProgression.entities} />} />
                  <Legend wrapperStyle={{ fontSize: '0.8rem' }} formatter={(value) => <span className="text-gray-300">{value}</span>} />
                  {portfolioProgression.entities.map((e) => (
                    <Area
                      key={e.key}
                      type="monotone"
                      dataKey={e.key}
                      name={e.name}
                      stackId="holdings"
                      stroke={e.color}
                      strokeWidth={2}
                      fill={`url(#holding-gradient-${e.key})`}
                    />
                  ))}
                </AreaChart>
              </ResponsiveContainer>
            )}
          </div>

          {/* Portfolio Value Cards */}
          <div className="grid grid-cols-5 gap-4">
            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
              <div className="text-gray-400 text-sm">Total Cost Basis</div>
              <div className="text-2xl font-bold">{formatMoney(portfolioTotals.totalCost)}</div>
            </div>
            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
              <div className="text-gray-400 text-sm">Total Value</div>
              <div className="text-2xl font-bold">{formatMoney(portfolioTotals.totalValue)}</div>
            </div>
            <div className={`rounded-lg p-4 border ${isGain ? 'bg-green-900/30 border-green-700' : 'bg-red-900/30 border-red-700'}`}>
              <div className="text-gray-400 text-sm">Unrealized Gain/Loss</div>
              <div className={`text-2xl font-bold flex items-center gap-2 ${isGain ? 'text-green-400' : 'text-red-400'}`}>
                {isGain ? <TrendingUp size={24} /> : <TrendingDown size={24} />}
                {formatMoney(Math.abs(portfolioTotals.totalGain))}
              </div>
            </div>
            <div className={`rounded-lg p-4 border ${isGain ? 'bg-green-900/30 border-green-700' : 'bg-red-900/30 border-red-700'}`}>
              <div className="text-gray-400 text-sm">Return %</div>
              <div className={`text-2xl font-bold ${isGain ? 'text-green-400' : 'text-red-400'}`}>
                {isGain ? '+' : ''}{portfolioTotals.totalGainPercent.toFixed(2)}%
              </div>
            </div>
            <div className={`rounded-lg p-4 border ${(realizedGainsData?.total ?? 0) >= 0 ? 'bg-green-900/30 border-green-700' : 'bg-red-900/30 border-red-700'}`}>
              <div className="text-gray-400 text-sm">Realized Gain/Loss</div>
              <div className={`text-2xl font-bold ${(realizedGainsData?.total ?? 0) >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                {(realizedGainsData?.total ?? 0) >= 0 ? '+' : ''}{formatMoney(realizedGainsData?.total ?? 0)}
              </div>
              <div className="text-xs text-gray-500 mt-1">{realizedGainsData?.gains.length ?? 0} sale{realizedGainsData?.gains.length === 1 ? '' : 's'}</div>
            </div>
          </div>

          {/* Asset Type Breakdown */}
          <div className="grid grid-cols-2 gap-4">
            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
              <div className="flex items-center gap-2 mb-2">
                <Briefcase size={20} className="text-blue-400" />
                <span className="font-semibold">Stocks</span>
              </div>
              <div className="text-xl font-bold">{formatMoney(portfolioTotals.stockValue)}</div>
              <div className={`text-sm ${portfolioTotals.stockValue - portfolioTotals.stockCost >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                {portfolioTotals.stockValue - portfolioTotals.stockCost >= 0 ? '+' : ''}
                {formatMoney(portfolioTotals.stockValue - portfolioTotals.stockCost)}
              </div>
              <div className="text-sm text-gray-400 mt-1">{filteredStockHoldings.length} positions</div>
            </div>
            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
              <div className="flex items-center gap-2 mb-2">
                <Bitcoin size={20} className="text-orange-400" />
                <span className="font-semibold">Crypto</span>
              </div>
              <div className="text-xl font-bold">{formatMoney(portfolioTotals.cryptoValue)}</div>
              <div className={`text-sm ${portfolioTotals.cryptoValue - portfolioTotals.cryptoCost >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                {portfolioTotals.cryptoValue - portfolioTotals.cryptoCost >= 0 ? '+' : ''}
                {formatMoney(portfolioTotals.cryptoValue - portfolioTotals.cryptoCost)}
              </div>
              <div className="text-sm text-gray-400 mt-1">{filteredCryptoHoldings.length} positions</div>
            </div>
          </div>

          {/* Holdings Tables */}
          <div className="flex justify-end">
            <label className="flex items-center gap-2 text-sm text-gray-400">
              <input
                type="checkbox"
                checked={showArchivedHoldings}
                onChange={(e) => setShowArchivedHoldings(e.target.checked)}
                className="rounded"
              />
              Show fully-sold positions
            </label>
          </div>
          <div className="grid grid-cols-2 gap-6">
            {/* Stock Holdings */}
            <div className="bg-gray-800 rounded-lg border border-gray-700 overflow-hidden">
              <div className="p-4 border-b border-gray-700 flex justify-between items-center">
                <h2 className="text-lg font-semibold">Stock Holdings</h2>
                <Button size="sm" onClick={() => setActiveTab('stocks')}>
                  <Search size={16} className="mr-1" /> Browse Stocks
                </Button>
              </div>
              <table className="w-full">
                <thead className="bg-gray-700">
                  <tr>
                    <th className="text-left p-3">Symbol</th>
                    <th className="text-right p-3">Shares</th>
                    <th className="text-right p-3">Value</th>
                    <th className="text-right p-3">Gain/Loss</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredStockHoldings.length === 0 ? (
                    <tr><td colSpan={4} className="p-4 text-center text-gray-400">No stock holdings</td></tr>
                  ) : (
                    filteredStockHoldings.slice(0, 8).map((h: StockHolding) => {
                      const price = holdingStockPrices[h.symbol] || h.purchase_price;
                      const value = h.shares * price;
                      const gain = value - (h.shares * h.purchase_price);
                      return (
                        <tr key={h.id} className={`border-t border-gray-700 ${h.archived ? 'opacity-60' : ''}`}>
                          <td className="p-3 font-semibold">
                            {h.symbol}
                            {!!h.archived && (
                              <span className="ml-2 text-xs font-normal bg-gray-700 text-gray-400 px-2 py-0.5 rounded-full">Sold</span>
                            )}
                          </td>
                          <td className="p-3 text-right">{h.shares}</td>
                          <td className="p-3 text-right">{formatMoney(value)}</td>
                          <td className={`p-3 text-right ${gain >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                            {gain >= 0 ? '+' : ''}{formatMoney(gain)}
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>

            {/* Crypto Holdings */}
            <div className="bg-gray-800 rounded-lg border border-gray-700 overflow-hidden">
              <div className="p-4 border-b border-gray-700 flex justify-between items-center">
                <h2 className="text-lg font-semibold">Crypto Holdings</h2>
                <Button size="sm" onClick={() => setActiveTab('crypto')}>
                  <Search size={16} className="mr-1" /> Browse Crypto
                </Button>
              </div>
              <table className="w-full">
                <thead className="bg-gray-700">
                  <tr>
                    <th className="text-left p-3">Symbol</th>
                    <th className="text-right p-3">Amount</th>
                    <th className="text-right p-3">Value</th>
                    <th className="text-right p-3">Gain/Loss</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredCryptoHoldings.length === 0 ? (
                    <tr><td colSpan={4} className="p-4 text-center text-gray-400">No crypto holdings</td></tr>
                  ) : (
                    filteredCryptoHoldings.slice(0, 8).map((h: CryptoHolding) => {
                      const price = holdingCryptoPrices[h.coin_id] || h.purchase_price;
                      const value = h.amount * price;
                      const gain = value - (h.amount * h.purchase_price);
                      return (
                        <tr key={h.id} className={`border-t border-gray-700 ${h.archived ? 'opacity-60' : ''}`}>
                          <td className="p-3 font-semibold">
                            {h.symbol}
                            {!!h.archived && (
                              <span className="ml-2 text-xs font-normal bg-gray-700 text-gray-400 px-2 py-0.5 rounded-full">Sold</span>
                            )}
                          </td>
                          <td className="p-3 text-right">{h.amount.toLocaleString()}</td>
                          <td className="p-3 text-right">{formatMoney(value)}</td>
                          <td className={`p-3 text-right ${gain >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                            {gain >= 0 ? '+' : ''}{formatMoney(gain)}
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>
          </div>

          {/* Realized Gains */}
          {realizedGainsData && realizedGainsData.gains.length > 0 && (
            <div className="bg-gray-800 rounded-lg border border-gray-700 overflow-hidden">
              <div className="p-4 border-b border-gray-700">
                <h2 className="text-lg font-semibold">Realized Gains/Losses</h2>
                <p className="text-sm text-gray-400">Profit or loss actually locked in from sales, vs. cost basis at the time</p>
              </div>
              <table className="w-full">
                <thead className="bg-gray-700">
                  <tr>
                    <th className="text-left p-3">Date</th>
                    <th className="text-left p-3">Symbol</th>
                    <th className="text-left p-3">Type</th>
                    <th className="text-right p-3">Quantity</th>
                    <th className="text-right p-3">Sale Price</th>
                    <th className="text-right p-3">Gain/Loss</th>
                  </tr>
                </thead>
                <tbody>
                  {realizedGainsData.gains.map((g) => (
                    <tr key={`${g.asset_type}-${g.id}`} className="border-t border-gray-700">
                      <td className="p-3">{formatDate(g.date)}</td>
                      <td className="p-3 font-semibold">{g.symbol}</td>
                      <td className="p-3 text-gray-400">{g.asset_type === 'stock' ? 'Stock' : 'Crypto'}</td>
                      <td className="p-3 text-right">{g.quantity.toLocaleString()}</td>
                      <td className="p-3 text-right">{formatMoney(g.price)}</td>
                      <td className={`p-3 text-right font-medium ${g.realized_gain >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                        {g.realized_gain >= 0 ? '+' : ''}{formatMoney(g.realized_gain)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* Tax-Loss Harvesting */}
          {taxLossData && taxLossData.candidates.length > 0 && (
            <div className="bg-gray-800 rounded-lg border border-gray-700 overflow-hidden">
              <div className="p-4 border-b border-gray-700">
                <h2 className="text-lg font-semibold">Tax-Loss Harvesting</h2>
                <p className="text-sm text-gray-400">
                  Currently-held positions priced below their average cost basis - selling locks in a deductible
                  capital loss. Doesn't account for the wash-sale rule (rebuying the same security within 30 days
                  disallows the loss) - check that yourself before acting on this.
                </p>
              </div>
              <div className="grid grid-cols-3 gap-4 p-4 border-b border-gray-700">
                <div>
                  <div className="text-gray-400 text-sm">Harvestable Losses</div>
                  <div className="text-xl font-bold text-red-400">-{formatMoney(taxLossData.total_unrealized_losses)}</div>
                </div>
                <div>
                  <div className="text-gray-400 text-sm">Realized Gains This Year</div>
                  <div className={`text-xl font-bold ${taxLossData.realized_gains_this_year >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                    {taxLossData.realized_gains_this_year >= 0 ? '+' : ''}{formatMoney(taxLossData.realized_gains_this_year)}
                  </div>
                </div>
                <div>
                  <div className="text-gray-400 text-sm">Net After Harvesting</div>
                  <div className={`text-xl font-bold ${taxLossData.net_after_harvesting >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                    {taxLossData.net_after_harvesting >= 0 ? '+' : ''}{formatMoney(taxLossData.net_after_harvesting)}
                  </div>
                </div>
              </div>
              <table className="w-full">
                <thead className="bg-gray-700">
                  <tr>
                    <th className="text-left p-3">Symbol</th>
                    <th className="text-left p-3">Type</th>
                    <th className="text-right p-3">Quantity</th>
                    <th className="text-right p-3">Cost Basis</th>
                    <th className="text-right p-3">Current Price</th>
                    <th className="text-right p-3">Unrealized Loss</th>
                  </tr>
                </thead>
                <tbody>
                  {taxLossData.candidates.map((c) => (
                    <tr key={`${c.asset_type}-${c.id}`} className="border-t border-gray-700">
                      <td className="p-3 font-semibold">{c.symbol}</td>
                      <td className="p-3 text-gray-400">{c.asset_type === 'stock' ? 'Stock' : 'Crypto'}</td>
                      <td className="p-3 text-right">{c.quantity.toLocaleString()}</td>
                      <td className="p-3 text-right">{formatMoney(c.cost_basis)}</td>
                      <td className="p-3 text-right">{formatMoney(c.current_price)}</td>
                      <td className="p-3 text-right font-medium text-red-400">
                        -{formatMoney(Math.abs(c.unrealized_loss))} ({c.unrealized_loss_pct.toFixed(1)}%)
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* Target Allocation / Rebalancing */}
          <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
            <h2 className="text-lg font-semibold mb-3">Target Allocation</h2>
            <div className="flex items-end gap-3 mb-4">
              <div className="w-40">
                <Input
                  label="Target Stocks %"
                  type="number"
                  min="0"
                  max="100"
                  value={targetStockPctInput ?? (profile?.target_stock_allocation ?? '')}
                  onChange={(e) => setTargetStockPctInput(e.target.value)}
                  placeholder="e.g. 80"
                />
              </div>
              <div className="text-sm text-gray-400 pb-2">
                Target Crypto: {targetStockPct !== null ? `${(100 - targetStockPct).toFixed(0)}%` : '—'}
              </div>
              <Button
                size="sm"
                disabled={targetStockPct === null || saveTargetAllocationMutation.isPending}
                onClick={() => targetStockPct !== null && saveTargetAllocationMutation.mutate(targetStockPct)}
              >
                {saveTargetAllocationMutation.isPending ? 'Saving...' : 'Save Target'}
              </Button>
            </div>

            {rebalanceSuggestion && portfolioTotals.totalValue > 0 ? (
              <div className="bg-gray-700/50 rounded-lg p-4">
                <div className="flex justify-between text-sm mb-2">
                  <span className="text-gray-400">Current: Stocks {rebalanceSuggestion.currentStockPct.toFixed(0)}% / Crypto {(100 - rebalanceSuggestion.currentStockPct).toFixed(0)}%</span>
                  <span className="text-gray-400">Target: Stocks {rebalanceSuggestion.targetStockPct.toFixed(0)}% / Crypto {(100 - rebalanceSuggestion.targetStockPct).toFixed(0)}%</span>
                </div>
                {Math.abs(rebalanceSuggestion.delta) < 1 ? (
                  <div className="text-green-400 font-medium">You're at your target allocation.</div>
                ) : rebalanceSuggestion.delta > 0 ? (
                  <div className="font-medium">
                    Buy <span className="text-green-400">{formatMoney(rebalanceSuggestion.delta)}</span> more in stocks
                    {' '}(or sell that much crypto) to reach your target.
                  </div>
                ) : (
                  <div className="font-medium">
                    Sell <span className="text-red-400">{formatMoney(Math.abs(rebalanceSuggestion.delta))}</span> of stocks
                    {' '}(or buy that much crypto) to reach your target.
                  </div>
                )}
              </div>
            ) : (
              <p className="text-sm text-gray-400">Set a target stock allocation % to see rebalancing suggestions.</p>
            )}
          </div>
        </div>
      )}

      {/* Market Tab - market-wide info (sector performance, crypto market
          cap tiers, recommendations) that isn't specific to the user's own
          holdings, kept separate from the Portfolio Summary tab above. */}
      {activeTab === 'market' && (
        <div className="space-y-6">
            {/* Sector Performance */}
            <div className="bg-gray-800 rounded-lg border border-gray-700 p-4 mb-6">
              <h3 className="text-lg font-semibold mb-3">Sector Performance</h3>
              <div className="grid grid-cols-4 gap-3">
                {sectorPerformance.slice(0, 8).map((s) => (
                  <div key={s.sector} className="bg-gray-700/50 rounded-lg p-3">
                    <div className="font-medium text-sm truncate" title={s.sector}>{s.sector}</div>
                    <div className={`text-lg font-bold ${s.avgChange >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                      {s.avgChange >= 0 ? '+' : ''}{s.avgChange.toFixed(1)}%
                    </div>
                    <div className="text-xs text-gray-400">
                      {s.count} stocks {s.avgPE ? `· P/E ${s.avgPE.toFixed(1)}` : ''}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Crypto by Tier */}
            <div className="bg-gray-800 rounded-lg border border-gray-700 p-4 mb-6">
              <h3 className="text-lg font-semibold mb-3">Crypto by Market Cap</h3>
              <div className="grid grid-cols-3 gap-4">
                <div className="bg-gray-700/50 rounded-lg p-4">
                  <div className="flex items-center gap-2 mb-2">
                    <div className="w-3 h-3 rounded-full bg-blue-500"></div>
                    <span className="font-semibold">Large Cap (&gt;$10B)</span>
                  </div>
                  <div className={`text-2xl font-bold ${cryptoByTier.large.avgChange >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                    {cryptoByTier.large.avgChange >= 0 ? '+' : ''}{cryptoByTier.large.avgChange.toFixed(1)}%
                  </div>
                  <div className="text-sm text-gray-400">{cryptoByTier.large.count} coins · ${(cryptoByTier.large.totalMcap / 1e12).toFixed(2)}T total</div>
                  <div className="mt-2 text-xs text-gray-500">
                    {cryptoByTier.large.top.map(c => c.symbol).join(', ')}
                  </div>
                </div>
                <div className="bg-gray-700/50 rounded-lg p-4">
                  <div className="flex items-center gap-2 mb-2">
                    <div className="w-3 h-3 rounded-full bg-yellow-500"></div>
                    <span className="font-semibold">Mid Cap ($1B-$10B)</span>
                  </div>
                  <div className={`text-2xl font-bold ${cryptoByTier.mid.avgChange >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                    {cryptoByTier.mid.avgChange >= 0 ? '+' : ''}{cryptoByTier.mid.avgChange.toFixed(1)}%
                  </div>
                  <div className="text-sm text-gray-400">{cryptoByTier.mid.count} coins · ${(cryptoByTier.mid.totalMcap / 1e9).toFixed(1)}B total</div>
                  <div className="mt-2 text-xs text-gray-500">
                    {cryptoByTier.mid.top.map(c => c.symbol).join(', ')}
                  </div>
                </div>
                <div className="bg-gray-700/50 rounded-lg p-4">
                  <div className="flex items-center gap-2 mb-2">
                    <div className="w-3 h-3 rounded-full bg-orange-500"></div>
                    <span className="font-semibold">Small Cap (&lt;$1B)</span>
                  </div>
                  <div className={`text-2xl font-bold ${cryptoByTier.small.avgChange >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                    {cryptoByTier.small.avgChange >= 0 ? '+' : ''}{cryptoByTier.small.avgChange.toFixed(1)}%
                  </div>
                  <div className="text-sm text-gray-400">{cryptoByTier.small.count} coins · ${(cryptoByTier.small.totalMcap / 1e9).toFixed(1)}B total</div>
                  <div className="mt-2 text-xs text-gray-500">
                    {cryptoByTier.small.top.map(c => c.symbol).join(', ')}
                  </div>
                </div>
              </div>
            </div>

            {/* Recommendations */}
            <div className="grid grid-cols-2 gap-6">
              {/* Stock Recommendations */}
              <div className="bg-gray-800 rounded-lg border border-gray-700 overflow-hidden">
                <div className="p-4 border-b border-gray-700 bg-blue-900/20">
                  <h3 className="text-lg font-semibold">Stock Picks (Value)</h3>
                  <p className="text-xs text-gray-400">Stocks with P/E below sector average</p>
                </div>
                <div className="max-h-[300px] overflow-y-auto">
                  <table className="w-full">
                    <thead className="bg-gray-700 sticky top-0">
                      <tr>
                        <th className="text-left p-2 text-sm">Symbol</th>
                        <th className="text-right p-2 text-sm">P/E</th>
                        <th className="text-right p-2 text-sm">Sector P/E</th>
                        <th className="text-right p-2 text-sm">Discount</th>
                      </tr>
                    </thead>
                    <tbody>
                      {stockRecommendations.map((s) => (
                        <tr key={s.symbol} className="border-t border-gray-700 hover:bg-gray-700/50 cursor-pointer"
                            onClick={() => { setSelectedStock(s.symbol); setActiveTab('stocks'); }}>
                          <td className="p-2">
                            <div className="font-semibold">{s.symbol}</div>
                            <div className="text-xs text-gray-400 truncate max-w-[120px]">{s.name}</div>
                          </td>
                          <td className="p-2 text-right">{s.pe?.toFixed(1)}</td>
                          <td className="p-2 text-right text-gray-400">{s.sectorPE?.toFixed(1)}</td>
                          <td className="p-2 text-right text-green-400">-{s.peDiscount.toFixed(0)}%</td>
                        </tr>
                      ))}
                      {stockRecommendations.length === 0 && (
                        <tr><td colSpan={4} className="p-4 text-center text-gray-400">No recommendations available</td></tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Crypto Recommendations */}
              <div className="bg-gray-800 rounded-lg border border-gray-700 overflow-hidden">
                <div className="p-4 border-b border-gray-700 bg-orange-900/20">
                  <h3 className="text-lg font-semibold">Crypto Picks (Momentum)</h3>
                  <p className="text-xs text-gray-400">Top performers with strong market cap</p>
                </div>
                <div className="max-h-[300px] overflow-y-auto">
                  <table className="w-full">
                    <thead className="bg-gray-700 sticky top-0">
                      <tr>
                        <th className="text-left p-2 text-sm">Symbol</th>
                        <th className="text-right p-2 text-sm">Price</th>
                        <th className="text-right p-2 text-sm">Change</th>
                        <th className="text-right p-2 text-sm">Market Cap</th>
                      </tr>
                    </thead>
                    <tbody>
                      {cryptoRecommendations.map((c) => (
                        <tr key={c.coinId} className="border-t border-gray-700 hover:bg-gray-700/50 cursor-pointer"
                            onClick={() => { setSelectedCrypto(c.coinId); setActiveTab('crypto'); }}>
                          <td className="p-2">
                            <div className="font-semibold">{c.symbol}</div>
                            <div className="text-xs text-gray-400 truncate max-w-[120px]">{c.name}</div>
                          </td>
                          <td className="p-2 text-right">{c.price ? formatMoney(c.price) : '-'}</td>
                          <td className={`p-2 text-right ${(c.change || 0) >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                            {c.change !== undefined ? `${c.change >= 0 ? '+' : ''}${c.change.toFixed(1)}%` : '-'}
                          </td>
                          <td className="p-2 text-right text-gray-400">
                            {c.marketCap ? formatMarketCap(c.marketCap) : '-'}
                          </td>
                        </tr>
                      ))}
                      {cryptoRecommendations.length === 0 && (
                        <tr><td colSpan={4} className="p-4 text-center text-gray-400">No recommendations available</td></tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
        </div>
      )}

      {/* Stocks Discovery Tab */}
      {activeTab === 'stocks' && (
        <div className="flex gap-6">
          {/* Left Panel - Stock List */}
          <div className="flex-1 space-y-4">
            {/* Filters */}
            <div className="flex gap-4 items-center">
              <div className="flex-1">
                <Input
                  placeholder="Search stocks by symbol or name..."
                  value={stockSearch}
                  onChange={(e) => setStockSearch(e.target.value)}
                />
              </div>
              <Select
                value={stockSectorFilter}
                onChange={(e) => setStockSectorFilter(e.target.value)}
                options={sectors.map(s => ({ value: s, label: s }))}
              />
            </div>

            {/* Stock List */}
            <div className="bg-gray-800 rounded-lg border border-gray-700 overflow-hidden">
              <div className="p-3 border-b border-gray-700 bg-gray-700/50">
                <span className="text-sm text-gray-400">{filteredStocks.length} stocks</span>
              </div>
              <div className="max-h-[calc(100vh-200px)] overflow-y-auto">
                <table className="w-full">
                  <thead className="bg-gray-700 sticky top-0">
                    <tr>
                      <th
                        className="text-left p-3 cursor-pointer hover:bg-gray-600 select-none"
                        onClick={() => handleStockSort('symbol')}
                      >
                        <div className="flex items-center gap-1">
                          Symbol
                          {stockSortColumn === 'symbol' && (stockSortDirection === 'asc' ? <ChevronUp size={14} /> : <ChevronDown size={14} />)}
                        </div>
                      </th>
                      <th
                        className="text-left p-3 cursor-pointer hover:bg-gray-600 select-none"
                        onClick={() => handleStockSort('name')}
                      >
                        <div className="flex items-center gap-1">
                          Name
                          {stockSortColumn === 'name' && (stockSortDirection === 'asc' ? <ChevronUp size={14} /> : <ChevronDown size={14} />)}
                        </div>
                      </th>
                      <th
                        className="text-left p-3 cursor-pointer hover:bg-gray-600 select-none"
                        onClick={() => handleStockSort('sector')}
                      >
                        <div className="flex items-center gap-1">
                          Sector
                          {stockSortColumn === 'sector' && (stockSortDirection === 'asc' ? <ChevronUp size={14} /> : <ChevronDown size={14} />)}
                        </div>
                      </th>
                      <th
                        className="text-right p-3 cursor-pointer hover:bg-gray-600 select-none"
                        onClick={() => handleStockSort('price')}
                      >
                        <div className="flex items-center justify-end gap-1">
                          Price
                          {stockSortColumn === 'price' && (stockSortDirection === 'asc' ? <ChevronUp size={14} /> : <ChevronDown size={14} />)}
                        </div>
                      </th>
                      <th
                        className="text-right p-3 cursor-pointer hover:bg-gray-600 select-none"
                        onClick={() => handleStockSort('changePercent')}
                      >
                        <div className="flex items-center justify-end gap-1">
                          Change
                          {stockSortColumn === 'changePercent' && (stockSortDirection === 'asc' ? <ChevronUp size={14} /> : <ChevronDown size={14} />)}
                        </div>
                      </th>
                      <th
                        className="text-right p-3 cursor-pointer hover:bg-gray-600 select-none"
                        onClick={() => handleStockSort('marketCap')}
                      >
                        <div className="flex items-center justify-end gap-1">
                          Market Cap
                          {stockSortColumn === 'marketCap' && (stockSortDirection === 'asc' ? <ChevronUp size={14} /> : <ChevronDown size={14} />)}
                        </div>
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredStocks.map((stock) => (
                      <StockDiscoveryRow
                        key={stock.symbol}
                        stock={stock}
                        isSelected={selectedStock === stock.symbol}
                        onClick={() => setSelectedStock(stock.symbol)}
                      />
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>

          {/* Right Panel - Stock Detail */}
          <div className="w-[700px] sticky top-6 self-start">
            {selectedStock ? (
              <StockDetailPanel
                symbol={selectedStock}
                period={globalPeriod}
                periodChangePercent={stockPeriodChanges[selectedStock]}
                cachedStocks={cachedStocks}
                onAddToPortfolio={(symbol, price) => {
                  setPrefillStock({ symbol, price });
                  setShowAddStock(true);
                }}
              />
            ) : (
              <div className="bg-gray-800 rounded-lg p-8 border border-gray-700 text-center h-full flex flex-col items-center justify-center">
                <Briefcase size={48} className="text-gray-600 mb-4" />
                <h3 className="text-lg font-semibold mb-2">Select a Stock</h3>
                <p className="text-gray-400">Click on a stock from the list to view detailed information and charts</p>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Crypto Discovery Tab */}
      {activeTab === 'crypto' && (
        <div className="flex gap-6">
          {/* Left Panel - Crypto List */}
          <div className="flex-1 space-y-4">
            {/* Filters */}
            <div className="flex gap-4 items-center">
              <div className="flex-1">
                <Input
                  placeholder="Search crypto by symbol or name..."
                  value={cryptoSearch}
                  onChange={(e) => setCryptoSearch(e.target.value)}
                />
              </div>
            </div>

            {/* Crypto List */}
            <div className="bg-gray-800 rounded-lg border border-gray-700 overflow-hidden">
              <div className="p-3 border-b border-gray-700 bg-gray-700/50">
                <span className="text-sm text-gray-400">{filteredCrypto.length} cryptocurrencies</span>
              </div>
              <div className="max-h-[calc(100vh-350px)] overflow-y-auto">
                <table className="w-full">
                  <thead className="bg-gray-700 sticky top-0">
                    <tr>
                      <th
                        className="text-left p-3 cursor-pointer hover:bg-gray-600 select-none"
                        onClick={() => handleCryptoSort('symbol')}
                      >
                        <div className="flex items-center gap-1">
                          Symbol
                          {cryptoSortColumn === 'symbol' && (cryptoSortDirection === 'asc' ? <ChevronUp size={14} /> : <ChevronDown size={14} />)}
                        </div>
                      </th>
                      <th
                        className="text-left p-3 cursor-pointer hover:bg-gray-600 select-none"
                        onClick={() => handleCryptoSort('name')}
                      >
                        <div className="flex items-center gap-1">
                          Name
                          {cryptoSortColumn === 'name' && (cryptoSortDirection === 'asc' ? <ChevronUp size={14} /> : <ChevronDown size={14} />)}
                        </div>
                      </th>
                      <th
                        className="text-right p-3 cursor-pointer hover:bg-gray-600 select-none"
                        onClick={() => handleCryptoSort('price')}
                      >
                        <div className="flex items-center justify-end gap-1">
                          Price
                          {cryptoSortColumn === 'price' && (cryptoSortDirection === 'asc' ? <ChevronUp size={14} /> : <ChevronDown size={14} />)}
                        </div>
                      </th>
                      <th
                        className="text-right p-3 cursor-pointer hover:bg-gray-600 select-none"
                        onClick={() => handleCryptoSort('change')}
                      >
                        <div className="flex items-center justify-end gap-1">
                          24h Change
                          {cryptoSortColumn === 'change' && (cryptoSortDirection === 'asc' ? <ChevronUp size={14} /> : <ChevronDown size={14} />)}
                        </div>
                      </th>
                      <th
                        className="text-right p-3 cursor-pointer hover:bg-gray-600 select-none"
                        onClick={() => handleCryptoSort('marketCap')}
                      >
                        <div className="flex items-center justify-end gap-1">
                          Market Cap
                          {cryptoSortColumn === 'marketCap' && (cryptoSortDirection === 'asc' ? <ChevronUp size={14} /> : <ChevronDown size={14} />)}
                        </div>
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredCrypto.map((crypto) => (
                      <CryptoDiscoveryRow
                        key={crypto.coinId}
                        crypto={crypto}
                        isSelected={selectedCrypto === crypto.coinId}
                        onClick={() => setSelectedCrypto(crypto.coinId)}
                      />
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>

          {/* Right Panel - Crypto Detail */}
          <div className="w-[450px] sticky top-6 self-start">
            {selectedCrypto ? (
              <CryptoDetailPanel
                coinId={selectedCrypto}
                period={globalPeriod}
                periodChangePercent={cryptoPeriodChanges[selectedCrypto]}
                cachedCrypto={cachedCrypto}
                onAddToPortfolio={(coinId, symbol, price) => {
                  setPrefillCrypto({ coinId, symbol, price });
                  setShowAddCrypto(true);
                }}
              />
            ) : (
              <div className="bg-gray-800 rounded-lg p-8 border border-gray-700 text-center h-full flex flex-col items-center justify-center">
                <Bitcoin size={48} className="text-gray-600 mb-4" />
                <h3 className="text-lg font-semibold mb-2">Select a Cryptocurrency</h3>
                <p className="text-gray-400">Click on a crypto from the list to view detailed information and charts</p>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Manage Portfolios Tab */}
      {activeTab === 'portfolios' && (
        <div className="space-y-6">
          {/* Portfolios Section */}
          <div className="flex justify-between items-center">
            <h2 className="text-xl font-semibold">Portfolios</h2>
            <Button onClick={() => setShowAddPortfolio(true)}>
              <Plus size={20} className="mr-2" />
              New Portfolio
            </Button>
          </div>

          <div className="grid grid-cols-3 gap-4">
            {portfolios.length === 0 ? (
              <div className="col-span-3 text-center text-gray-400 py-8 bg-gray-800 rounded-lg border border-gray-700">
                No portfolios yet. Create one to organize your holdings.
              </div>
            ) : (
              portfolios.map((p: Portfolio) => (
                <div key={p.id} className="bg-gray-800 rounded-lg p-4 border border-gray-700">
                  <div className="flex justify-between items-start mb-4">
                    <div>
                      <h3 className="font-semibold text-lg">{p.name}</h3>
                      <span className={`text-xs px-2 py-0.5 rounded ${p.count_in_networth ? 'bg-green-900 text-green-400' : 'bg-gray-700 text-gray-400'}`}>
                        {p.count_in_networth ? 'In Net Worth' : 'Excluded'}
                      </span>
                    </div>
                    <div className="flex gap-1">
                      <button
                        className="p-1 hover:bg-gray-700 rounded"
                        onClick={() => setEditPortfolio(p)}
                      >
                        <Edit2 size={16} />
                      </button>
                      <button
                        className="p-1 hover:bg-red-600 rounded"
                        onClick={() => {
                          if (window.confirm(`Delete portfolio "${p.name}"?`)) {
                            deletePortfolioMutation.mutate(p.id);
                          }
                        }}
                      >
                        <Trash2 size={16} />
                      </button>
                    </div>
                  </div>
                  <div className="text-sm text-gray-400">
                    Cash Balance: {formatMoney(p.cash_balance || 0)}
                  </div>
                </div>
              ))
            )}
          </div>

          {/* All Holdings Section */}
          <div className="grid grid-cols-2 gap-6">
            {/* Stock Holdings */}
            <div className="bg-gray-800 rounded-lg border border-gray-700 overflow-hidden">
              <div className="p-4 border-b border-gray-700 flex justify-between items-center">
                <h2 className="text-lg font-semibold">Stock Holdings</h2>
                <Button size="sm" onClick={() => { setPrefillStock(null); setShowAddStock(true); }}>
                  <Plus size={16} className="mr-1" /> Add
                </Button>
              </div>
              <table className="w-full">
                <thead className="bg-gray-700">
                  <tr>
                    <th className="text-left p-3">Symbol</th>
                    <th className="text-right p-3">Shares</th>
                    <th className="text-right p-3">Avg Cost</th>
                    <th className="text-right p-3">Value</th>
                    <th className="text-center p-3">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {stockHoldings.length === 0 ? (
                    <tr><td colSpan={5} className="p-4 text-center text-gray-400">No stock holdings</td></tr>
                  ) : (
                    stockHoldings.map((h: StockHolding) => {
                      const price = holdingStockPrices[h.symbol] || h.purchase_price;
                      return (
                        <tr key={h.id} className="border-t border-gray-700">
                          <td className="p-3 font-semibold">{h.symbol}</td>
                          <td className="p-3 text-right">{h.shares}</td>
                          <td className="p-3 text-right">{formatMoney(h.purchase_price)}</td>
                          <td className="p-3 text-right">{formatMoney(h.shares * price)}</td>
                          <td className="p-3 text-center">
                            <button
                              className="p-1 hover:bg-gray-600 rounded mr-1"
                              onClick={() => { setManageStockId(h.id); setManageAction('buy'); }}
                              title="Buy more / sell / history"
                            >
                              <BarChart3 size={16} />
                            </button>
                            <button
                              className="p-1 hover:bg-red-600 rounded"
                              onClick={() => {
                                if (window.confirm(`Delete ${h.shares} shares of ${h.symbol}?`)) {
                                  deleteStockMutation.mutate(h.id);
                                }
                              }}
                            >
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

            {/* Crypto Holdings */}
            <div className="bg-gray-800 rounded-lg border border-gray-700 overflow-hidden">
              <div className="p-4 border-b border-gray-700 flex justify-between items-center">
                <h2 className="text-lg font-semibold">Crypto Holdings</h2>
                <Button size="sm" onClick={() => { setPrefillCrypto(null); setShowAddCrypto(true); }}>
                  <Plus size={16} className="mr-1" /> Add
                </Button>
              </div>
              <table className="w-full">
                <thead className="bg-gray-700">
                  <tr>
                    <th className="text-left p-3">Symbol</th>
                    <th className="text-right p-3">Amount</th>
                    <th className="text-right p-3">Avg Cost</th>
                    <th className="text-right p-3">Value</th>
                    <th className="text-center p-3">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {cryptoHoldings.length === 0 ? (
                    <tr><td colSpan={5} className="p-4 text-center text-gray-400">No crypto holdings</td></tr>
                  ) : (
                    cryptoHoldings.map((h: CryptoHolding) => {
                      const price = holdingCryptoPrices[h.coin_id] || h.purchase_price;
                      return (
                        <tr key={h.id} className="border-t border-gray-700">
                          <td className="p-3 font-semibold">{h.symbol}</td>
                          <td className="p-3 text-right">{h.amount.toLocaleString()}</td>
                          <td className="p-3 text-right">{formatMoney(h.purchase_price)}</td>
                          <td className="p-3 text-right">{formatMoney(h.amount * price)}</td>
                          <td className="p-3 text-center">
                            <button
                              className="p-1 hover:bg-gray-600 rounded mr-1"
                              onClick={() => { setManageCryptoId(h.id); setManageAction('buy'); }}
                              title="Buy more / sell / history"
                            >
                              <BarChart3 size={16} />
                            </button>
                            <button
                              className="p-1 hover:bg-red-600 rounded"
                              onClick={() => {
                                if (window.confirm(`Delete ${h.amount} ${h.symbol}?`)) {
                                  deleteCryptoMutation.mutate(h.id);
                                }
                              }}
                            >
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
          </div>
        </div>
      )}

      {/* Modals */}
      <Modal isOpen={showAddPortfolio} onClose={() => setShowAddPortfolio(false)} title="Create Portfolio">
        <form onSubmit={handleAddPortfolio} className="space-y-4">
          <Input name="name" label="Portfolio Name" required />
          <Input name="cash_balance" type="number" step="0.01" label="Cash Balance (uninvested)" defaultValue="0" />
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" name="count_in_networth" defaultChecked className="rounded" />
            Include in Net Worth
          </label>
          <div className="flex gap-2 pt-4">
            <Button type="submit" variant="success" className="flex-1" disabled={createPortfolioMutation.isPending}>
              {createPortfolioMutation.isPending ? 'Creating...' : 'Create Portfolio'}
            </Button>
            <Button type="button" variant="secondary" onClick={() => setShowAddPortfolio(false)}>
              Cancel
            </Button>
          </div>
        </form>
      </Modal>

      <Modal isOpen={!!editPortfolio} onClose={() => setEditPortfolio(null)} title="Edit Portfolio">
        <form onSubmit={handleEditPortfolio} className="space-y-4">
          <Input name="name" label="Portfolio Name" defaultValue={editPortfolio?.name} required />
          <Input name="cash_balance" type="number" step="0.01" label="Cash Balance (uninvested)" defaultValue={editPortfolio?.cash_balance ?? 0} />
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" name="count_in_networth" defaultChecked={!!editPortfolio?.count_in_networth} className="rounded" />
            Include in Net Worth
          </label>
          <div className="flex gap-2 pt-4">
            <Button type="submit" variant="success" className="flex-1" disabled={updatePortfolioMutation.isPending}>
              {updatePortfolioMutation.isPending ? 'Saving...' : 'Save Changes'}
            </Button>
            <Button type="button" variant="secondary" onClick={() => setEditPortfolio(null)}>
              Cancel
            </Button>
          </div>
        </form>
      </Modal>

      <Modal isOpen={showAddStock} onClose={() => { setShowAddStock(false); setPrefillStock(null); }} title="Add Stock to Portfolio">
        <form onSubmit={handleAddStock} className="space-y-4">
          <Input name="symbol" label="Symbol" placeholder="e.g., AAPL" required defaultValue={prefillStock?.symbol || ''} />
          <Input name="shares" type="number" step="0.0001" label="Shares" required />
          <Input name="purchase_price" type="number" step="0.01" label="Purchase Price per Share" required defaultValue={prefillStock?.price?.toString() || ''} />
          <Input name="purchase_date" type="date" label="Purchase Date" />
          <Select
            name="portfolio_id"
            label="Portfolio"
            options={[
              { value: '', label: 'Unassigned' },
              ...portfolios.map((p: Portfolio) => ({ value: String(p.id), label: p.name })),
            ]}
          />
          <Input name="notes" label="Notes" />
          <div className="flex gap-2 pt-4">
            <Button type="submit" variant="success" className="flex-1" disabled={createStockMutation.isPending}>
              {createStockMutation.isPending ? 'Adding...' : 'Add Stock'}
            </Button>
            <Button type="button" variant="secondary" onClick={() => { setShowAddStock(false); setPrefillStock(null); }}>
              Cancel
            </Button>
          </div>
        </form>
      </Modal>

      <Modal isOpen={showAddCrypto} onClose={() => { setShowAddCrypto(false); setPrefillCrypto(null); }} title="Add Crypto to Portfolio">
        <form onSubmit={handleAddCrypto} className="space-y-4">
          <Input name="coin_id" label="Coin ID" placeholder="e.g., bitcoin, ethereum" required defaultValue={prefillCrypto?.coinId || ''} />
          <Input name="symbol" label="Symbol" placeholder="e.g., BTC, ETH" required defaultValue={prefillCrypto?.symbol || ''} />
          <Input name="amount" type="number" step="0.00000001" label="Amount" required />
          <Input name="purchase_price" type="number" step="0.01" label="Purchase Price (USD per coin)" required defaultValue={prefillCrypto?.price?.toString() || ''} />
          <Input name="purchase_date" type="date" label="Purchase Date" />
          <Select
            name="portfolio_id"
            label="Portfolio"
            options={[
              { value: '', label: 'Unassigned' },
              ...portfolios.map((p: Portfolio) => ({ value: String(p.id), label: p.name })),
            ]}
          />
          <Input name="notes" label="Notes" />
          <div className="flex gap-2 pt-4">
            <Button type="submit" variant="success" className="flex-1" disabled={createCryptoMutation.isPending}>
              {createCryptoMutation.isPending ? 'Adding...' : 'Add Crypto'}
            </Button>
            <Button type="button" variant="secondary" onClick={() => { setShowAddCrypto(false); setPrefillCrypto(null); }}>
              Cancel
            </Button>
          </div>
        </form>
      </Modal>

      {/* Manage Stock Holding: buy more / sell / history */}
      <Modal
        isOpen={!!manageStock}
        onClose={() => setManageStockId(null)}
        title={`${manageStock?.symbol ?? ''} - ${manageStock?.shares ?? 0} shares`}
        size="lg"
      >
        <div className="space-y-6">
          {stockHoldingHistory.length > 0 && (
            <ResponsiveContainer width="100%" height={200}>
              <LineChart data={stockHoldingHistory}>
                <XAxis
                  dataKey="date"
                  stroke="#888"
                  tick={{ fill: '#888', fontSize: 11 }}
                  tickFormatter={(val) => parseLocalDate(val).toLocaleDateString('en-US', { month: 'short', year: '2-digit' })}
                />
                <YAxis stroke="#888" tick={{ fill: '#888', fontSize: 11 }} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                  formatter={(value: number) => [value, 'Shares']}
                  labelFormatter={(label) => formatDate(label)}
                />
                <Line type="stepAfter" dataKey="value" stroke="#4a90e2" strokeWidth={2} dot={{ r: 3 }} />
              </LineChart>
            </ResponsiveContainer>
          )}

          <div className="flex gap-2 border-b border-gray-700 pb-3">
            <button
              className={`px-3 py-1.5 rounded text-sm font-medium ${manageAction === 'buy' ? 'bg-green-600' : 'bg-gray-700 hover:bg-gray-600'}`}
              onClick={() => setManageAction('buy')}
            >
              Buy More
            </button>
            <button
              className={`px-3 py-1.5 rounded text-sm font-medium ${manageAction === 'sell' ? 'bg-red-600' : 'bg-gray-700 hover:bg-gray-600'}`}
              onClick={() => setManageAction('sell')}
            >
              Sell
            </button>
          </div>

          <form
            className="space-y-3"
            onSubmit={(e) => {
              e.preventDefault();
              if (!manageStock) return;
              const formData = new FormData(e.currentTarget);
              const payload = {
                id: manageStock.id,
                shares: parseFloat(formData.get('shares') as string),
                price_per_share: parseFloat(formData.get('price_per_share') as string),
                date: formData.get('date') as string,
              };
              if (manageAction === 'buy') {
                buyStockMutation.mutate(payload);
              } else {
                sellStockMutation.mutate(payload);
              }
              (e.target as HTMLFormElement).reset();
            }}
          >
            <div className="grid grid-cols-2 gap-3">
              <Input name="shares" type="number" step="0.0001" label="Shares" max={manageAction === 'sell' ? manageStock?.shares : undefined} required />
              <Input name="price_per_share" type="number" step="0.01" label="Price per Share" required />
            </div>
            <Input name="date" type="date" label="Date" defaultValue={new Date().toISOString().split('T')[0]} required />
            <Button
              type="submit"
              variant={manageAction === 'buy' ? 'success' : 'danger'}
              disabled={buyStockMutation.isPending || sellStockMutation.isPending}
            >
              {manageAction === 'buy'
                ? (buyStockMutation.isPending ? 'Buying...' : 'Buy More Shares')
                : (sellStockMutation.isPending ? 'Selling...' : 'Sell Shares')}
            </Button>
          </form>
        </div>
      </Modal>

      {/* Manage Crypto Holding: buy more / sell / history */}
      <Modal
        isOpen={!!manageCrypto}
        onClose={() => setManageCryptoId(null)}
        title={`${manageCrypto?.symbol ?? ''} - ${manageCrypto?.amount ?? 0}`}
        size="lg"
      >
        <div className="space-y-6">
          {cryptoHoldingHistory.length > 0 && (
            <ResponsiveContainer width="100%" height={200}>
              <LineChart data={cryptoHoldingHistory}>
                <XAxis
                  dataKey="date"
                  stroke="#888"
                  tick={{ fill: '#888', fontSize: 11 }}
                  tickFormatter={(val) => parseLocalDate(val).toLocaleDateString('en-US', { month: 'short', year: '2-digit' })}
                />
                <YAxis stroke="#888" tick={{ fill: '#888', fontSize: 11 }} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                  formatter={(value: number) => [value, 'Amount']}
                  labelFormatter={(label) => formatDate(label)}
                />
                <Line type="stepAfter" dataKey="value" stroke="#ffd93d" strokeWidth={2} dot={{ r: 3 }} />
              </LineChart>
            </ResponsiveContainer>
          )}

          <div className="flex gap-2 border-b border-gray-700 pb-3">
            <button
              className={`px-3 py-1.5 rounded text-sm font-medium ${manageAction === 'buy' ? 'bg-green-600' : 'bg-gray-700 hover:bg-gray-600'}`}
              onClick={() => setManageAction('buy')}
            >
              Buy More
            </button>
            <button
              className={`px-3 py-1.5 rounded text-sm font-medium ${manageAction === 'sell' ? 'bg-red-600' : 'bg-gray-700 hover:bg-gray-600'}`}
              onClick={() => setManageAction('sell')}
            >
              Sell
            </button>
          </div>

          <form
            className="space-y-3"
            onSubmit={(e) => {
              e.preventDefault();
              if (!manageCrypto) return;
              const formData = new FormData(e.currentTarget);
              const payload = {
                id: manageCrypto.id,
                amount: parseFloat(formData.get('amount') as string),
                price_per_unit: parseFloat(formData.get('price_per_unit') as string),
                date: formData.get('date') as string,
              };
              if (manageAction === 'buy') {
                buyCryptoMutation.mutate(payload);
              } else {
                sellCryptoMutation.mutate(payload);
              }
              (e.target as HTMLFormElement).reset();
            }}
          >
            <div className="grid grid-cols-2 gap-3">
              <Input name="amount" type="number" step="0.00000001" label="Amount" max={manageAction === 'sell' ? manageCrypto?.amount : undefined} required />
              <Input name="price_per_unit" type="number" step="0.01" label="Price per Unit" required />
            </div>
            <Input name="date" type="date" label="Date" defaultValue={new Date().toISOString().split('T')[0]} required />
            <Button
              type="submit"
              variant={manageAction === 'buy' ? 'success' : 'danger'}
              disabled={buyCryptoMutation.isPending || sellCryptoMutation.isPending}
            >
              {manageAction === 'buy'
                ? (buyCryptoMutation.isPending ? 'Buying...' : 'Buy More')
                : (sellCryptoMutation.isPending ? 'Selling...' : 'Sell')}
            </Button>
          </form>
        </div>
      </Modal>
    </div>
  );
}

// One tile of the Industry Performance treemap - a 2px surface-color gap
// outlines every tile (Recharts draws tiles edge-to-edge otherwise), and
// the sector name + avg change are direct-labeled on the tile itself
// (not just color) since the diverging scale alone sits in the CVD floor
// band. Labels are skipped below a size threshold rather than clipped -
// those tiles still carry their value via the tooltip.
function SectorTreemapCell(props: {
  x?: number; y?: number; width?: number; height?: number;
  name?: string; avgChange?: number; count?: number; maxAbsChange: number;
}) {
  const { x = 0, y = 0, width = 0, height = 0, name = '', avgChange = 0, count = 0, maxAbsChange } = props;
  const fill = performanceColor(avgChange, maxAbsChange);
  const canLabel = width > 70 && height > 40;
  return (
    <g>
      <rect x={x + 1} y={y + 1} width={Math.max(0, width - 2)} height={Math.max(0, height - 2)} fill={fill} rx={2} />
      {canLabel && (
        <>
          <text x={x + 8} y={y + 20} fill="#fff" fontSize={13} fontWeight={600}>{name}</text>
          <text x={x + 8} y={y + 38} fill="#fff" fontSize={12} fillOpacity={0.9}>
            {avgChange >= 0 ? '+' : ''}{avgChange.toFixed(1)}% · {count} stock{count === 1 ? '' : 's'}
          </text>
        </>
      )}
    </g>
  );
}

function SectorTreemapTooltip({ active, payload }: {
  active?: boolean;
  payload?: Array<{ payload: { name: string; size: number; avgChange: number; count: number; avgPE: number | null } }>;
}) {
  if (!active || !payload || payload.length === 0) return null;
  const d = payload[0].payload;
  return (
    <div className="bg-gray-800 border border-gray-600 rounded-lg p-3 shadow-lg">
      <div className="font-semibold text-white mb-1">{d.name}</div>
      <div className="text-sm text-gray-300">Market cap: <span className="text-white font-medium">{formatMarketCap(d.size)}</span></div>
      <div className="text-sm text-gray-300">
        Change: <span className={`font-medium ${d.avgChange >= 0 ? 'text-green-400' : 'text-red-400'}`}>
          {d.avgChange >= 0 ? '+' : ''}{d.avgChange.toFixed(1)}%
        </span>
      </div>
      <div className="text-sm text-gray-300">{d.count} stock{d.count === 1 ? '' : 's'}{d.avgPE ? ` · Avg P/E: ${d.avgPE.toFixed(1)}` : ''}</div>
    </div>
  );
}

// Tooltip for the Portfolio Progression chart - lists every held entity at
// the hovered date (line-key, not a filled box, per each row) with a bold
// Total beneath, since the stacked areas' combined height isn't otherwise
// labeled anywhere else on the chart.
function PortfolioProgressionTooltip({ active, payload, label, entities }: {
  active?: boolean;
  payload?: Array<{ payload: Record<string, number | string> }>;
  label?: string;
  entities: { key: string; name: string; color: string }[];
}) {
  if (!active || !payload || payload.length === 0) return null;
  const point = payload[0].payload;
  return (
    <div className="bg-gray-800 border border-gray-600 rounded-lg p-3 shadow-lg min-w-[200px]">
      <div className="text-gray-400 text-xs mb-2">{parseLocalDate(label as string).toLocaleDateString()}</div>
      {entities.map((e) => (
        <div key={e.key} className="flex justify-between items-center gap-3 text-sm py-0.5">
          <span className="flex items-center gap-2 text-gray-300">
            <span className="inline-block w-3 h-0.5" style={{ backgroundColor: e.color }} />
            {e.name}
          </span>
          <span className="text-white font-medium">{formatMoney(Number(point[e.key]) || 0)}</span>
        </div>
      ))}
      <div className="border-t border-gray-600 mt-2 pt-2 flex justify-between text-sm font-semibold">
        <span className="text-gray-300">Total</span>
        <span className="text-white">{formatMoney(Number(point.total) || 0)}</span>
      </div>
    </div>
  );
}

// Stock Discovery Row Component - uses pre-fetched data, no individual queries
function StockDiscoveryRow({ stock, isSelected, onClick }: {
  stock: { symbol: string; name: string; sector: string; price?: number; change?: number; changePercent?: number; marketCap?: number };
  isSelected: boolean;
  onClick: () => void;
}) {
  const changePercent = stock.changePercent || 0;
  const isPositive = changePercent >= 0;

  return (
    <tr
      className={`border-t border-gray-700 cursor-pointer transition-colors ${
        isSelected ? 'bg-primary/20' : 'hover:bg-gray-700/50'
      }`}
      onClick={onClick}
    >
      <td className="p-3 font-semibold">{stock.symbol}</td>
      <td className="p-3 text-gray-300 truncate max-w-[200px]">{stock.name}</td>
      <td className="p-3">
        <span
          className="px-2 py-1 rounded text-xs"
          style={{ backgroundColor: SECTOR_COLORS[stock.sector] + '30', color: SECTOR_COLORS[stock.sector] }}
        >
          {stock.sector}
        </span>
      </td>
      <td className="p-3 text-right">
        {stock.price ? formatMoney(stock.price) : <span className="text-gray-500">-</span>}
      </td>
      <td className={`p-3 text-right ${isPositive ? 'text-green-400' : 'text-red-400'}`}>
        {stock.changePercent !== undefined ? `${isPositive ? '+' : ''}${changePercent.toFixed(2)}%` : '-'}
      </td>
      <td className="p-3 text-right text-gray-400">
        {stock.marketCap ? formatMarketCap(stock.marketCap) : '-'}
      </td>
    </tr>
  );
}

// Crypto Discovery Row Component - uses pre-fetched data, no individual queries
function CryptoDiscoveryRow({ crypto, isSelected, onClick }: {
  crypto: { coinId: string; symbol: string; name: string; price?: number; change?: number; marketCap?: number };
  isSelected: boolean;
  onClick: () => void;
}) {
  const change24h = crypto.change || 0;
  const isPositive = change24h >= 0;

  return (
    <tr
      className={`border-t border-gray-700 cursor-pointer transition-colors ${
        isSelected ? 'bg-primary/20' : 'hover:bg-gray-700/50'
      }`}
      onClick={onClick}
    >
      <td className="p-3 font-semibold">{crypto.symbol}</td>
      <td className="p-3 text-gray-300">{crypto.name}</td>
      <td className="p-3 text-right">
        {crypto.price ? formatMoney(crypto.price) : <span className="text-gray-500">-</span>}
      </td>
      <td className={`p-3 text-right ${isPositive ? 'text-green-400' : 'text-red-400'}`}>
        {crypto.change !== undefined ? `${isPositive ? '+' : ''}${change24h.toFixed(2)}%` : '-'}
      </td>
      <td className="p-3 text-right text-gray-400">
        {crypto.marketCap ? formatMarketCap(crypto.marketCap) : '-'}
      </td>
    </tr>
  );
}

// Stock Detail Panel Component
function StockDetailPanel({ symbol, period, periodChangePercent, cachedStocks, onAddToPortfolio }: {
  symbol: string;
  period: string;
  periodChangePercent?: number;
  cachedStocks: { symbol: string; name: string; price?: number; marketCap?: number; pe?: number; sector?: string; lastUpdated?: string }[];
  onAddToPortfolio: (symbol: string, price: number) => void;
}) {
  const queryClient = useQueryClient();

  const { data: rawQuote, isLoading: quoteLoading } = useQuery({
    queryKey: ['stock-quote', symbol],
    queryFn: () => api.stocks.quote(symbol),
    staleTime: 5 * 60 * 1000,
    retry: 1,
  });

  const { data: historyResponse, isLoading: historyLoading } = useQuery({
    queryKey: ['stock-history', symbol, period],
    queryFn: () => api.stocks.history(symbol, period),
    staleTime: 5 * 60 * 1000,
    retry: 1,
  });

  // Refresh just this one symbol instead of the full batch refresh.
  const refreshSymbolMutation = useMutation({
    mutationFn: () => api.stocks.refresh([symbol]),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['stock-quote', symbol] });
      queryClient.invalidateQueries({ queryKey: ['stock-history', symbol] });
      queryClient.invalidateQueries({ queryKey: ['cached-stocks'] });
      queryClient.invalidateQueries({ queryKey: ['stock-period-changes'] });
    },
  });

  const history = historyResponse?.data || [];
  const isStale = historyResponse?.stale || false;
  const staleMessage = historyResponse?.message;

  // The quote query (slow/occasionally-unreliable, even with the backend now
  // preferring cached data) shouldn't block the whole panel - the page
  // already loaded this same symbol's row via the bulk /stocks/cached call,
  // so fall back to that instead of a dead end if the quote query fails.
  const cachedFallback = cachedStocks.find((s) => s.symbol === symbol);
  const quote = rawQuote ?? (cachedFallback?.price !== undefined ? {
    symbol,
    price: cachedFallback.price,
    name: cachedFallback.name || symbol,
    marketCap: cachedFallback.marketCap,
    pe: cachedFallback.pe,
    sector: cachedFallback.sector,
    lastUpdated: cachedFallback.lastUpdated,
  } : undefined);

  if (quoteLoading && !quote) {
    return (
      <div className="bg-gray-800 rounded-lg p-8 border border-gray-700 text-center">
        <div className="animate-spin w-8 h-8 border-4 border-primary border-t-transparent rounded-full mx-auto mb-4" />
        <p className="text-gray-400">Loading...</p>
      </div>
    );
  }

  if (!quote) {
    return (
      <div className="bg-gray-800 rounded-lg p-8 border border-gray-700 text-center">
        <p className="text-red-400">Failed to load stock data</p>
      </div>
    );
  }

  // Use the pre-calculated period change from the table data
  const periodChange = periodChangePercent ?? 0;
  const startPrice = history && history.length >= 2 ? history[0].close : quote.price;
  const periodDollarChange = startPrice * (periodChange / 100);
  const isPositive = periodChange >= 0;

  const periodLabel = period === '1d' ? '1D' : period === '5d' ? '1W' : period === '1mo' ? '1M' :
    period === '3mo' ? '3M' : period === '6mo' ? '6M' : period === '1y' ? '1Y' :
    period === '2y' ? '2Y' : period === '5y' ? '5Y' : 'ALL';

  return (
    <div className="bg-gray-800 rounded-lg border border-gray-700 overflow-hidden">
      {/* Header */}
      <div className="p-4 border-b border-gray-700">
        <div className="flex justify-between items-start mb-2">
          <div>
            <h2 className="text-2xl font-bold">{symbol}</h2>
            <p className="text-gray-400 text-sm">{quote.name}</p>
          </div>
          <div className="flex gap-2">
            <Button
              variant="secondary"
              onClick={() => refreshSymbolMutation.mutate()}
              disabled={refreshSymbolMutation.isPending}
              title={`Refresh just ${symbol}`}
            >
              <RefreshCw size={18} className={refreshSymbolMutation.isPending ? 'animate-spin' : ''} />
            </Button>
            <Button onClick={() => onAddToPortfolio(symbol, quote.price)}>
              <Plus size={18} className="mr-1" /> Add to Portfolio
            </Button>
          </div>
        </div>
        <div className="flex items-baseline gap-3">
          <span className="text-3xl font-bold">{formatMoney(quote.price)}</span>
          <span className={`text-lg ${isPositive ? 'text-green-400' : 'text-red-400'}`}>
            {isPositive ? '+' : ''}{formatMoney(periodDollarChange)} ({isPositive ? '+' : ''}{periodChange.toFixed(2)}%)
          </span>
          <span className="text-sm text-gray-500">{periodLabel}</span>
        </div>
        {quote.lastUpdated && (
          <div className="text-xs text-gray-500 mt-1">
            Last updated {new Date(quote.lastUpdated.replace(' ', 'T')).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })}
          </div>
        )}
      </div>

      {/* Chart */}
      <div className="p-4 border-b border-gray-700">
        <div className="flex justify-between items-center mb-3">
          <h3 className="text-sm font-semibold text-gray-400">Price History</h3>
          {isStale && (
            <span className="text-xs text-yellow-400 bg-yellow-900/30 px-2 py-1 rounded">
              {staleMessage || 'Data may be stale - please refresh'}
            </span>
          )}
        </div>
        {historyLoading ? (
          <div className="h-[360px] flex items-center justify-center text-gray-400">Loading chart...</div>
        ) : history && history.length > 0 ? (
          <ResponsiveContainer width="100%" height={360}>
            <AreaChart data={history}>
              <defs>
                <linearGradient id={`gradient-${symbol}`} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor={isPositive ? '#6bcf7f' : '#ff6b6b'} stopOpacity={0.3} />
                  <stop offset="95%" stopColor={isPositive ? '#6bcf7f' : '#ff6b6b'} stopOpacity={0} />
                </linearGradient>
              </defs>
              <XAxis
                dataKey="date"
                stroke="#888"
                tick={{ fill: '#888', fontSize: 10 }}
                tickFormatter={(val) => {
                  const d = parseLocalDate(val);
                  return `${d.getMonth() + 1}/${d.getDate()}`;
                }}
              />
              <YAxis
                stroke="#888"
                tick={{ fill: '#888', fontSize: 10 }}
                domain={['auto', 'auto']}
                tickFormatter={(val) => `$${val.toFixed(0)}`}
                width={50}
              />
              <Tooltip
                contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                formatter={(value: number) => [formatMoney(value), 'Price']}
                labelFormatter={(label) => parseLocalDate(label).toLocaleDateString()}
              />
              <Area
                type="monotone"
                dataKey="close"
                stroke={isPositive ? '#6bcf7f' : '#ff6b6b'}
                strokeWidth={2}
                fill={`url(#gradient-${symbol})`}
              />
            </AreaChart>
          </ResponsiveContainer>
        ) : (
          <div className="h-[360px] flex flex-col items-center justify-center text-gray-400">
            <p>No data available</p>
            <p className="text-sm text-yellow-400 mt-1">Please refresh to load price history</p>
          </div>
        )}
      </div>

      {/* Fundamentals */}
      <div className="p-4">
        <h3 className="text-sm font-semibold text-gray-400 mb-3">Fundamentals</h3>
        <div className="grid grid-cols-2 gap-3 text-sm">
          <div className="flex justify-between">
            <span className="text-gray-400">Market Cap</span>
            <span>{quote.marketCap ? formatMarketCap(quote.marketCap) : '-'}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-gray-400">P/E Ratio</span>
            <span>{quote.pe?.toFixed(2) || '-'}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-gray-400">52W High</span>
            <span>{quote.fiftyTwoWeekHigh ? formatMoney(quote.fiftyTwoWeekHigh) : '-'}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-gray-400">52W Low</span>
            <span>{quote.fiftyTwoWeekLow ? formatMoney(quote.fiftyTwoWeekLow) : '-'}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-gray-400">Sector</span>
            <span>{quote.sector || '-'}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-gray-400">Div Yield</span>
            <span>{quote.dividendYield ? `${(quote.dividendYield * 100).toFixed(2)}%` : '-'}</span>
          </div>
        </div>
      </div>
    </div>
  );
}

// Crypto Detail Panel Component
function CryptoDetailPanel({ coinId, period, periodChangePercent, cachedCrypto, onAddToPortfolio }: {
  coinId: string;
  period: string;
  periodChangePercent?: number;
  cachedCrypto: { coinId: string; price?: number; lastUpdated?: string }[];
  onAddToPortfolio: (coinId: string, symbol: string, price: number) => void;
}) {
  const cryptoInfo = DISCOVERY_CRYPTO.find(c => c.coinId === coinId);
  const queryClient = useQueryClient();

  const { data: rawPriceData, isLoading: priceLoading } = useQuery({
    queryKey: ['crypto-price', coinId],
    queryFn: () => api.crypto.price(coinId),
    staleTime: 5 * 60 * 1000,
    retry: 1,
  });

  const { data: historyResponse, isLoading: historyLoading } = useQuery({
    queryKey: ['crypto-history', coinId, period],
    queryFn: () => api.crypto.history(coinId, period),
    staleTime: 5 * 60 * 1000,
    retry: 1,
  });

  // Refresh just this one coin instead of the full batch refresh.
  const refreshCoinMutation = useMutation({
    mutationFn: () => api.crypto.refresh([coinId]),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['crypto-price', coinId] });
      queryClient.invalidateQueries({ queryKey: ['crypto-history', coinId] });
      queryClient.invalidateQueries({ queryKey: ['cached-crypto'] });
    },
  });

  const history = historyResponse?.data || [];
  const isStale = historyResponse?.stale || false;
  const staleMessage = historyResponse?.message;

  // Same reasoning as StockDetailPanel - don't let the price query block the
  // whole panel when the page already loaded this coin's row in bulk.
  const cachedFallback = cachedCrypto.find((c) => c.coinId === coinId);
  const priceData = rawPriceData ?? (cachedFallback?.price !== undefined ? {
    usd: cachedFallback.price,
    usd_24h_change: undefined,
    lastUpdated: cachedFallback.lastUpdated,
  } : undefined);

  if (priceLoading && !priceData) {
    return (
      <div className="bg-gray-800 rounded-lg p-8 border border-gray-700 text-center">
        <div className="animate-spin w-8 h-8 border-4 border-primary border-t-transparent rounded-full mx-auto mb-4" />
        <p className="text-gray-400">Loading...</p>
      </div>
    );
  }

  if (!priceData) {
    return (
      <div className="bg-gray-800 rounded-lg p-8 border border-gray-700 text-center">
        <p className="text-red-400">Failed to load crypto data</p>
      </div>
    );
  }

  // Use the pre-calculated period change from the table data
  const periodChange = periodChangePercent ?? 0;
  const isPositive = periodChange >= 0;

  const periodLabel = period === '1d' ? '1D' : period === '5d' ? '1W' : period === '1mo' ? '1M' :
    period === '3mo' ? '3M' : period === '6mo' ? '6M' : period === '1y' ? '1Y' :
    period === '2y' ? '2Y' : period === '5y' ? '5Y' : 'ALL';

  return (
    <div className="bg-gray-800 rounded-lg border border-gray-700 overflow-hidden">
      {/* Header */}
      <div className="p-4 border-b border-gray-700">
        <div className="flex justify-between items-start mb-2">
          <div>
            <h2 className="text-2xl font-bold">{cryptoInfo?.symbol || coinId.toUpperCase()}</h2>
            <p className="text-gray-400 text-sm">{cryptoInfo?.name || coinId}</p>
          </div>
          <div className="flex gap-2">
            <Button
              variant="secondary"
              onClick={() => refreshCoinMutation.mutate()}
              disabled={refreshCoinMutation.isPending}
              title={`Refresh just ${cryptoInfo?.symbol || coinId}`}
            >
              <RefreshCw size={18} className={refreshCoinMutation.isPending ? 'animate-spin' : ''} />
            </Button>
            <Button onClick={() => onAddToPortfolio(coinId, cryptoInfo?.symbol || '', priceData.usd)}>
              <Plus size={18} className="mr-1" /> Add to Portfolio
            </Button>
          </div>
        </div>
        <div className="flex items-baseline gap-3">
          <span className="text-3xl font-bold">{formatMoney(priceData.usd)}</span>
          <span className={`text-lg ${isPositive ? 'text-green-400' : 'text-red-400'}`}>
            {isPositive ? '+' : ''}{periodChange.toFixed(2)}%
          </span>
          <span className="text-sm text-gray-500">{periodLabel}</span>
        </div>
        {priceData.lastUpdated && (
          <div className="text-xs text-gray-500 mt-1">
            Last updated {new Date(priceData.lastUpdated.replace(' ', 'T')).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })}
          </div>
        )}
      </div>

      {/* Chart */}
      <div className="p-4 border-b border-gray-700">
        <div className="flex justify-between items-center mb-3">
          <h3 className="text-sm font-semibold text-gray-400">Price History</h3>
          {isStale && (
            <span className="text-xs text-yellow-400 bg-yellow-900/30 px-2 py-1 rounded">
              {staleMessage || 'Data may be stale - please refresh'}
            </span>
          )}
        </div>
        {historyLoading ? (
          <div className="h-[200px] flex items-center justify-center text-gray-400">Loading chart...</div>
        ) : history && history.length > 0 ? (
          <ResponsiveContainer width="100%" height={200}>
            <AreaChart data={history}>
              <defs>
                <linearGradient id={`gradient-crypto-${coinId}`} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor={isPositive ? '#6bcf7f' : '#ff6b6b'} stopOpacity={0.3} />
                  <stop offset="95%" stopColor={isPositive ? '#6bcf7f' : '#ff6b6b'} stopOpacity={0} />
                </linearGradient>
              </defs>
              <XAxis
                dataKey="date"
                stroke="#888"
                tick={{ fill: '#888', fontSize: 10 }}
                tickFormatter={(val) => {
                  const d = parseLocalDate(val);
                  return `${d.getMonth() + 1}/${d.getDate()}`;
                }}
              />
              <YAxis
                stroke="#888"
                tick={{ fill: '#888', fontSize: 10 }}
                domain={['auto', 'auto']}
                tickFormatter={(val) => `$${val.toFixed(0)}`}
                width={50}
              />
              <Tooltip
                contentStyle={{ backgroundColor: '#374151', border: '1px solid #4b5563', color: '#fff' }}
                formatter={(value: number) => [formatMoney(value), 'Price']}
                labelFormatter={(label) => parseLocalDate(label).toLocaleDateString()}
              />
              <Area
                type="monotone"
                dataKey="close"
                stroke={isPositive ? '#6bcf7f' : '#ff6b6b'}
                strokeWidth={2}
                fill={`url(#gradient-crypto-${coinId})`}
              />
            </AreaChart>
          </ResponsiveContainer>
        ) : (
          <div className="h-[200px] flex flex-col items-center justify-center text-gray-400">
            <p>No data available</p>
            <p className="text-sm text-yellow-400 mt-1">Please refresh to load price history</p>
          </div>
        )}
      </div>

      {/* Info */}
      <div className="p-4">
        <h3 className="text-sm font-semibold text-gray-400 mb-3">Information</h3>
        <div className="space-y-2 text-sm">
          <div className="flex justify-between">
            <span className="text-gray-400">Coin ID</span>
            <span>{coinId}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-gray-400">Symbol</span>
            <span>{cryptoInfo?.symbol}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-gray-400">{periodLabel} Change</span>
            <span className={isPositive ? 'text-green-400' : 'text-red-400'}>
              {isPositive ? '+' : ''}{periodChange.toFixed(2)}%
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
