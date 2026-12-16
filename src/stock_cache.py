"""
Stock Cache Module
Provides centralized caching for stock data to reduce API calls and startup time.
Also provides rate-limited yfinance API access to prevent rate limiting.

Storage:
  - Price history: SQLite database (stock_price_history table)
  - Fundamentals/metrics: SQLite database (stock_daily_metrics table)
  - Market cap history: SQLite database (stock_market_cap_history table)

Note: Data is only refreshed when user explicitly requests it via the refresh button.
No automatic background updates are performed.
"""

import time
import threading
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Any, Tuple
from Logger import Logger

# Lazy import to avoid circular dependencies
_data_manager_instance = None

def _get_data_manager():
    """Lazy getter for DataManager to avoid circular imports."""
    global _data_manager_instance
    if _data_manager_instance is None:
        import os
        from data_manager import DataManager
        # Use absolute path to Database/finance_data.db to match API
        db_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'Database', 'finance_data.db'))
        _data_manager_instance = DataManager(db_file=db_path)
    return _data_manager_instance

# No longer using file-based caching - all data comes from SQLite database

MARKET_CLOSE_HOUR_ET = 16  # 4 PM Eastern


def is_after_market_close() -> bool:
    """True if the US market has closed for today (4 PM ET)."""
    utc_now = datetime.now(timezone.utc)
    et_offset = timedelta(hours=-4) if 3 <= utc_now.month <= 11 else timedelta(hours=-5)
    et_now = utc_now + et_offset
    return et_now.hour >= MARKET_CLOSE_HOUR_ET


def is_weekend() -> bool:
    """True if today is Saturday or Sunday (local date)."""
    return datetime.now().weekday() >= 5


def _market_close_utc() -> datetime:
    """Return today's market close as a UTC-aware datetime."""
    utc_now = datetime.now(timezone.utc)
    # 4 PM ET = 20:00 UTC (EDT, Mar–Nov) or 21:00 UTC (EST)
    close_hour_utc = 20 if 3 <= utc_now.month <= 11 else 21
    return utc_now.replace(hour=close_hour_utc, minute=0, second=0, microsecond=0)


# Global flag to disable API queries (set from settings)
_api_queries_disabled = False


def set_api_queries_disabled(disabled: bool):
    """Set whether API queries should be disabled (use cached data only)."""
    global _api_queries_disabled
    _api_queries_disabled = disabled
    Logger.get_instance().info(f"API queries disabled: {disabled}")


def is_api_queries_disabled() -> bool:
    """Check if API queries are disabled."""
    return _api_queries_disabled


class StockCache:
    """Centralized cache manager for stock data using SQLite database."""

    _instance = None

    @classmethod
    def get_instance(cls) -> 'StockCache':
        if cls._instance is None:
            cls._instance = StockCache()
        return cls._instance

    @classmethod
    def set_cache_dir(cls, cache_dir: str):
        """No-op for backwards compatibility. File-based caching is no longer used."""
        pass

    def __init__(self):
        self.logger = Logger.get_instance()
        self._memory_cache: Dict = {}
        self._stock_lists: Dict[str, List[tuple]] = {}  # Memory cache for stock lists

    # ========================================
    # Stock List Caching (database-backed with memory cache)
    # ========================================

    def get_stock_list(self, list_name: str) -> Optional[List[tuple]]:
        """Return cached stock list from memory or database."""
        # Check memory cache first
        if list_name in self._stock_lists:
            return self._stock_lists[list_name]

        # Try loading from database
        dm = _get_data_manager()
        stocks = dm.get_stock_list(list_name)
        if stocks:
            self._stock_lists[list_name] = stocks
            self.logger.debug(f"Loaded {len(stocks)} stocks from database for {list_name}")
            return stocks
        return None

    def save_stock_list(self, list_name: str, stocks: List[tuple]):
        """Save stock list to memory cache and database."""
        if stocks:
            self._stock_lists[list_name] = stocks
            # Persist to database
            dm = _get_data_manager()
            dm.save_stock_list(list_name, stocks)

    def get_stale_stock_list(self, list_name: str) -> Optional[List[tuple]]:
        """Return cached stock list from memory or database (same as get_stock_list)."""
        return self.get_stock_list(list_name)

    # ========================================
    # Fundamentals Data Caching  (database-backed)
    # ========================================

    def get_fundamentals(self, symbol: str) -> Optional[Dict]:
        """Return today's cached fundamentals, or None if a fresh fetch is needed."""
        today_str = datetime.now().strftime('%Y-%m-%d')
        dm = _get_data_manager()
        metrics = dm.get_stock_daily_metrics(symbol, today_str)
        if metrics:
            # Check freshness based on market hours
            if self._is_metrics_fresh(today_str):
                return metrics
        return None

    def _is_metrics_fresh(self, date_str: str) -> bool:
        """Check if metrics for a given date are fresh (don't need re-fetching)."""
        today_str = datetime.now().strftime('%Y-%m-%d')
        if date_str != today_str:
            return True  # Historical data is always "fresh"
        # Weekend: data is fresh
        if is_weekend():
            return True
        # After market close: fresh
        if is_after_market_close():
            return True
        # During market hours: data may need refresh but use what we have
        return True

    def save_fundamentals(self, symbol: str, data: Dict):
        """Persist today's fundamentals snapshot for a symbol."""
        today_str = datetime.now().strftime('%Y-%m-%d')
        dm = _get_data_manager()

        # Save metrics to database
        dm.save_stock_daily_metrics(symbol, today_str, data)

        # Also save market cap to history if present
        market_cap = data.get('marketCap')
        if market_cap and float(market_cap) > 0:
            dm.save_stock_market_cap(symbol, today_str, float(market_cap))

    def get_bulk_fundamentals(self) -> Dict[str, Dict]:
        """Return today's cached fundamentals for all symbols that have them."""
        today_str = datetime.now().strftime('%Y-%m-%d')
        dm = _get_data_manager()
        fundamentals = {}

        # Get all cached stocks
        stocks = dm.get_all_cached_stocks()
        for stock in stocks:
            symbol = stock['symbol']
            metrics = dm.get_stock_daily_metrics(symbol, today_str)
            if metrics:
                fundamentals[symbol] = metrics

        return fundamentals

    def get_bulk_market_caps(self, force_reload: bool = False) -> Dict[str, float]:
        """Return the most recently cached market cap for every symbol.

        Args:
            force_reload: If True, reload from database (memory cache is no longer used).
        """
        dm = _get_data_manager()
        return dm.get_bulk_market_caps()

    def get_any_fundamentals(self, symbol: str) -> Optional[Dict]:
        """Return the most recently cached fundamentals for a symbol, any date.

        Unlike get_fundamentals(), this never checks freshness — stale data from
        yesterday is still good enough for immediate display before a live refresh.
        """
        dm = _get_data_manager()
        return dm.get_stock_daily_metrics(symbol)  # Gets most recent if no date

    def get_stale_fundamentals(self, symbols: List[str], required_fields: List[str] = None) -> List[str]:
        """Return symbols whose today's fundamentals are absent, stale, or incomplete."""
        if required_fields is None:
            required_fields = ['peg_ratio', 'dividend_yield', 'pb_ratio']

        stale = []
        today_str = datetime.now().strftime('%Y-%m-%d')
        dm = _get_data_manager()

        for symbol in symbols:
            metrics = dm.get_stock_daily_metrics(symbol, today_str)
            if not metrics:
                stale.append(symbol)
                continue

            if any(metrics.get(f) is None for f in required_fields):
                stale.append(symbol)

        return stale

    # ========================================
    # Price History Caching  (database-backed)
    # ========================================

    def get_price_history(self, symbol: str) -> Optional[Dict[str, float]]:
        """Return the full cached {date: close} history for a symbol."""
        dm = _get_data_manager()
        prices = dm.get_stock_price_history(symbol)
        return prices if prices else None

    def save_price_history(self, symbol: str, prices: Dict[str, float]):
        """Save price history for a symbol (bulk insert)."""
        dm = _get_data_manager()
        dm.save_stock_prices_bulk(symbol, prices)

    def save_price_history_ohlcv(self, symbol: str, prices: List[Dict],
                                  name: str = None, sector: str = None,
                                  industry: str = None):
        """Save price history with OHLCV data for a symbol.

        Args:
            symbol: Stock symbol
            prices: List of dicts with keys: date, close, open, high, low, volume
            name: Optional company name to save in stock_cache
            sector: Optional sector to save in stock_cache
            industry: Optional industry to save in stock_cache
        """
        dm = _get_data_manager()
        dm.save_stock_prices_bulk_ohlcv(symbol, prices, name=name, sector=sector, industry=industry)

    def update_price_history(self, symbol: str, new_prices: Dict[str, float]):
        """Merge new {date: close} entries into the existing cache (never shrinks)."""
        dm = _get_data_manager()
        # Database handles upserts, so just save the new prices
        dm.save_stock_prices_bulk(symbol, new_prices)

    def get_price_history_last_date(self, symbol: str) -> Optional[str]:
        dm = _get_data_manager()
        return dm.get_stock_price_history_last_date(symbol)

    def get_symbols_needing_price_history(self, symbols: List[str]) -> Dict[str, Optional[str]]:
        """Return a dict of symbols that need price history updates.

        Values:
          None          → no history at all; caller should fetch full 5-year history.
          '<YYYY-MM-DD>' → has history up to this date; caller should fetch incrementally.

        A symbol is omitted (no update needed) when today's close is already present
        and the market is closed for the day.
        """
        needs: Dict[str, Optional[str]] = {}
        today_str = datetime.now().strftime('%Y-%m-%d')
        after_close = is_after_market_close() and not is_weekend()
        dm = _get_data_manager()

        for symbol in symbols:
            last_date_str = dm.get_stock_price_history_last_date(symbol)
            if not last_date_str:
                needs[symbol] = None  # no history → full 5-year fetch
                continue

            # Already have today's close and market is done → skip
            if last_date_str == today_str and after_close:
                continue

            # Have today's price but market still open → use what we have, skip
            if last_date_str == today_str:
                continue

            # Have some history but missing recent dates → incremental update
            needs[symbol] = last_date_str

        return needs

    def get_bulk_price_history(self, symbols: List[str]) -> Dict[str, Dict[str, float]]:
        dm = _get_data_manager()
        return dm.get_bulk_stock_price_history(symbols)

    # ========================================
    # Market Cap History Caching (database-backed)
    # ========================================

    def get_market_cap_history(self, symbol: str) -> Optional[Dict[str, float]]:
        """Return the full cached {date: market_cap} history for a symbol."""
        dm = _get_data_manager()
        return dm.get_stock_market_cap_history(symbol)

    def save_market_cap_history(self, symbol: str, market_caps: Dict[str, float]):
        """Save market cap history for a symbol."""
        dm = _get_data_manager()
        for date_str, mcap in market_caps.items():
            dm.save_stock_market_cap(symbol, date_str, mcap)

    def update_fundamentals_partial(self, symbol: str, updates: Dict):
        """Merge updates into today's fundamentals without overwriting existing fields."""
        existing = self.get_fundamentals(symbol) or self.get_any_fundamentals(symbol) or {}
        for key, value in updates.items():
            if value is not None:
                existing[key] = value
        self.save_fundamentals(symbol, existing)

    def get_symbols_needing_ratios(self, symbols: List[str]) -> List[str]:
        """Return symbols that need ticker.info calls for fundamental ratios.

        These ratios cannot be obtained from yf.download() and require ticker.info:
        - pe_ratio, pb_ratio, peg_ratio, dividend_yield, forward_pe, profit_margin, marketCap
        """
        required_ratios = ['pe_ratio', 'pb_ratio', 'peg_ratio']
        needs_ratios = []
        dm = _get_data_manager()
        today_str = datetime.now().strftime('%Y-%m-%d')

        for symbol in symbols:
            fund = dm.get_stock_daily_metrics(symbol, today_str)
            if not fund:
                needs_ratios.append(symbol)
                continue
            # Check if any required ratio is missing
            if any(fund.get(r) is None for r in required_ratios):
                needs_ratios.append(symbol)

        return needs_ratios

    # ========================================
    # Cache Management
    # ========================================

    def clear_cache(self, category: Optional[str] = None):
        """Clear memory cache. Database data is preserved."""
        self._memory_cache.clear()
        self.logger.info("Memory cache cleared. Database data preserved.")

    def get_cache_stats(self) -> Dict:
        """Get statistics about cached data from database."""
        dm = _get_data_manager()
        stats = {
            'stocks_tracked': 0,
        }

        try:
            stocks = dm.get_all_cached_stocks()
            stats['stocks_tracked'] = len(stocks)
        except Exception as e:
            self.logger.error(f"Error getting cache stats from database: {e}")

        return stats


# Convenience accessor
def get_cache() -> StockCache:
    return StockCache.get_instance()


def calculate_period_change(prices: Dict[str, float], period: str) -> Optional[float]:
    """Calculate % change over a period from a cached {date: price} dict.

    Finds the price at the start of the period (or earliest available) and
    compares it to the most recent price.
    """
    if not prices:
        return None

    period_days = {
        '1d': 1, '2d': 2, '5d': 5,
        '1mo': 30, '3mo': 90, '6mo': 180, '1y': 365, '5y': 1825,
    }
    days = period_days.get(period)
    if days is None:
        return None

    sorted_dates = sorted(prices.keys())
    if len(sorted_dates) < 2:
        return None

    end_price = prices[sorted_dates[-1]]
    target_start = datetime.now() - timedelta(days=days)
    start_price = None

    for date_str in sorted_dates:
        try:
            if datetime.strptime(date_str, '%Y-%m-%d') <= target_start:
                start_price = prices[date_str]
            else:
                break
        except Exception:
            continue

    if start_price is None:
        start_price = prices[sorted_dates[0]]

    if not start_price or start_price <= 0:
        return None

    return ((end_price - start_price) / start_price) * 100


# Global shutdown flag — set this before quitting to let background threads exit cleanly.
_shutdown_event = threading.Event()


def signal_shutdown():
    """Call when the application is closing to allow threads to exit early."""
    _shutdown_event.set()


def is_shutting_down() -> bool:
    return _shutdown_event.is_set()


# ============================================================
# yfinance rate limiting
# ============================================================

class YFinanceRateLimiter:
    """Token-bucket rate limiter for yfinance API calls."""

    _instance = None
    _lock = threading.Lock()

    DEFAULT_DELAY = 0.25
    BURST_DELAY   = 0.5
    BATCH_DELAY   = 1.0
    RATE_LIMIT_PAUSE = 60.0  # Pause duration when rate limited

    @classmethod
    def get_instance(cls) -> 'YFinanceRateLimiter':
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = YFinanceRateLimiter()
        return cls._instance

    def __init__(self):
        self.logger = Logger.get_instance()
        self._last_call_time = 0.0
        self._call_count = 0
        self._error_count = 0
        self._lock = threading.Lock()
        self._paused_until = 0.0  # Timestamp when pause ends

    def _get_delay(self) -> float:
        if self._error_count > 0:
            return self.BURST_DELAY * min(self._error_count, 4)
        elif self._call_count > 10:
            return self.BURST_DELAY
        return self.DEFAULT_DELAY

    def _wait_if_paused(self):
        """Wait if rate limiting pause is active. Returns True if we waited."""
        now = time.time()
        if now < self._paused_until:
            wait_time = self._paused_until - now
            self.logger.info(f"Rate limit pause active, waiting {wait_time:.1f}s...")
            # Check for shutdown periodically during long waits
            while time.time() < self._paused_until:
                if is_shutting_down():
                    return True
                remaining = self._paused_until - time.time()
                time.sleep(min(1.0, remaining) if remaining > 0 else 0)
            self.logger.info("Rate limit pause ended, resuming requests")
            return True
        return False

    def trigger_rate_limit_pause(self):
        """Pause all API requests for 60 seconds due to rate limiting."""
        with self._lock:
            self._paused_until = time.time() + self.RATE_LIMIT_PAUSE
            self._error_count = 0  # Reset error count after pause
            self.logger.warning(f"Rate limit hit! Pausing all requests for {self.RATE_LIMIT_PAUSE}s")

    def is_paused(self) -> bool:
        """Check if rate limiting pause is currently active."""
        return time.time() < self._paused_until

    def wait(self):
        # First check if we're in a rate limit pause
        self._wait_if_paused()
        if is_shutting_down():
            return

        with self._lock:
            now = time.time()
            elapsed = now - self._last_call_time
            delay = self._get_delay()
            if elapsed < delay:
                time.sleep(delay - elapsed)
            self._last_call_time = time.time()
            self._call_count += 1

    def wait_for_batch(self):
        # First check if we're in a rate limit pause
        self._wait_if_paused()
        if is_shutting_down():
            return

        with self._lock:
            now = time.time()
            elapsed = now - self._last_call_time
            if elapsed < self.BATCH_DELAY:
                time.sleep(self.BATCH_DELAY - elapsed)
            self._last_call_time = time.time()
            self._call_count += 1

    def report_error(self):
        with self._lock:
            self._error_count += 1
            self.logger.warning(f"YFinance API error reported, error count: {self._error_count}")

    def report_rate_limit(self):
        """Report a rate limit error and trigger 60-second pause."""
        self.trigger_rate_limit_pause()

    def report_success(self):
        with self._lock:
            if self._error_count > 0:
                self._error_count = max(0, self._error_count - 1)

    def reset_call_count(self):
        with self._lock:
            self._call_count = 0


def get_rate_limiter() -> YFinanceRateLimiter:
    return YFinanceRateLimiter.get_instance()


# ── yfinance query counter ────────────────────────────────────────────────────
_yf_query_count = 0
_yf_query_lock = threading.Lock()


def _increment_query_count(label: str) -> int:
    """Increment the global yfinance query counter and log the new total."""
    global _yf_query_count
    with _yf_query_lock:
        _yf_query_count += 1
        count = _yf_query_count
    Logger.get_instance().info(f"[yfinance] query #{count} — {label}")
    return count


def get_yfinance_query_count() -> int:
    """Return the current total number of yfinance API calls made this session."""
    return _yf_query_count


def _is_rate_limit_error(error: Exception) -> bool:
    """Check if an exception indicates rate limiting."""
    error_str = str(error).lower()
    return any(indicator in error_str for indicator in [
        '429', 'too many requests', 'rate limit', 'ratelimit',
        'exceeded', 'throttl', 'try again later'
    ])


def rate_limited_ticker(symbol: str):
    """Get a yfinance Ticker with rate limiting.

    Note: This only creates the Ticker object - no API call is made until
    you access properties like .info, .history, etc.
    """
    if is_api_queries_disabled():
        return None

    import yfinance as yf
    limiter = get_rate_limiter()

    if is_shutting_down():
        return None

    limiter.wait()
    _increment_query_count(f"Ticker({symbol})")
    return yf.Ticker(symbol)


def fetch_ticker_info(symbol: str, max_retries: int = 2) -> Optional[Dict]:
    """Fetch ticker info with rate limiting and retry on rate limit errors.

    This actually makes an API call to get the ticker's info dict.
    Use this when you need the actual data, not during loading screen.
    """
    if is_api_queries_disabled():
        return None

    limiter = get_rate_limiter()

    for attempt in range(max_retries + 1):
        if is_shutting_down():
            return None

        try:
            ticker = rate_limited_ticker(symbol)
            if ticker is None:
                return None
            info = ticker.info
            limiter.report_success()
            return info
        except Exception as e:
            if _is_rate_limit_error(e):
                Logger.get_instance().warning(f"Rate limit detected for {symbol}: {e}")
                limiter.report_rate_limit()
                if attempt < max_retries:
                    continue  # Retry after pause
            else:
                limiter.report_error()
                raise

    return None


def rate_limited_download(*args, **kwargs):
    """Download data with rate limiting and retry on rate limit errors."""
    if is_api_queries_disabled():
        return None

    import yfinance as yf
    limiter = get_rate_limiter()
    max_retries = 2

    for attempt in range(max_retries + 1):
        if is_shutting_down():
            return None

        limiter.wait_for_batch()
        _increment_query_count(f"download({args[0] if args else '?'})")
        # threads=False avoids yfinance spawning non-daemon threads that delay app shutdown
        kwargs.setdefault('threads', False)

        try:
            result = yf.download(*args, **kwargs)
            # Check if result is empty which may indicate rate limiting
            if result is not None and not result.empty:
                limiter.report_success()
            return result
        except Exception as e:
            if _is_rate_limit_error(e):
                Logger.get_instance().warning(f"Rate limit detected during download: {e}")
                limiter.report_rate_limit()
                if attempt < max_retries:
                    continue  # Retry after pause
            else:
                limiter.report_error()
            raise

    # Final attempt - but still respect API disabled setting
    if is_api_queries_disabled():
        return None
    return yf.download(*args, **kwargs)


def batch_fetch_price_fundamentals(symbols: List[str]) -> Dict[str, Dict]:
    """Batch fetch price-related fundamentals using yf.download().

    Returns dict of {symbol: {currentPrice, volume, fiftyTwoWeekHigh, fiftyTwoWeekLow}}
    This is much faster than individual ticker.info calls for getting price data.
    """
    import pandas as pd
    logger = Logger.get_instance()
    results = {}

    if not symbols or is_shutting_down():
        return results

    try:
        # Fetch 1 year of data to calculate 52-week high/low
        data = rate_limited_download(
            symbols,
            period='1y',
            group_by='ticker',
            progress=False,
        )

        if data is None or data.empty:
            return results

        # Handle single vs multiple symbols
        if len(symbols) == 1:
            symbol = symbols[0]
            if 'Close' in data.columns and 'High' in data.columns and 'Low' in data.columns:
                closes = data['Close'].dropna()
                highs = data['High'].dropna()
                lows = data['Low'].dropna()
                if len(closes) > 0:
                    results[symbol] = {
                        'currentPrice': float(closes.iloc[-1]),
                        'volume': int(data['Volume'].iloc[-1]) if 'Volume' in data.columns and pd.notna(data['Volume'].iloc[-1]) else 0,
                        'fiftyTwoWeekHigh': float(highs.max()),
                        'fiftyTwoWeekLow': float(lows.min()),
                    }
        else:
            for symbol in symbols:
                try:
                    if symbol not in data.columns.get_level_values(0):
                        continue
                    sym_data = data[symbol]
                    if 'Close' not in sym_data.columns:
                        continue
                    closes = sym_data['Close'].dropna()
                    highs = sym_data['High'].dropna() if 'High' in sym_data.columns else closes
                    lows = sym_data['Low'].dropna() if 'Low' in sym_data.columns else closes
                    if len(closes) > 0:
                        results[symbol] = {
                            'currentPrice': float(closes.iloc[-1]),
                            'volume': int(sym_data['Volume'].iloc[-1]) if 'Volume' in sym_data.columns and pd.notna(sym_data['Volume'].iloc[-1]) else 0,
                            'fiftyTwoWeekHigh': float(highs.max()),
                            'fiftyTwoWeekLow': float(lows.min()),
                        }
                except Exception as e:
                    logger.debug(f"Error processing {symbol} in batch: {e}")

        logger.info(f"Batch fetched price fundamentals for {len(results)}/{len(symbols)} symbols")

    except Exception as e:
        logger.error(f"Error in batch_fetch_price_fundamentals: {e}")

    return results
