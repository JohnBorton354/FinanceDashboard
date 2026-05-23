"""
Stock Cache Module
Provides centralized caching for stock data to reduce API calls and startup time.
Also provides rate-limited yfinance API access to prevent rate limiting.

Cache structure:
  StockCache/
    lists/              - sp500.json, nasdaq100.json  (refreshed at most weekly)
    fundamentals/
      AAPL/2026-05-09.json  - daily snapshot per symbol (never deleted)
      ...
    price_history/
      AAPL.json           - cumulative {date: close} dict (only grows)

Freshness rules:
  - Stock lists: re-fetch from Wikipedia only if file absent OR >7 days old.
  - Fundamentals: one snapshot per calendar day.
      Fresh if: written today AND (market still open OR written after today's close).
  - Price history: incremental; only missing dates are fetched.
  - Performance: calculated from price history using calculate_period_change().
  - Nothing is ever auto-cleared; clear_cache() is explicit / user-triggered.
"""

import json
import os
import time
import threading
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Any, Tuple
from Logger import Logger

CACHE_MAX_AGE = {
    'stock_list': timedelta(days=7),
}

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
    """Centralized cache manager for stock data."""

    _instance = None
    _cache_dir = None

    @classmethod
    def get_instance(cls) -> 'StockCache':
        if cls._instance is None:
            cls._instance = StockCache()
        return cls._instance

    @classmethod
    def set_cache_dir(cls, cache_dir: str):
        cls._cache_dir = cache_dir
        if cls._instance:
            cls._instance._init_cache_dir()

    def __init__(self):
        self.logger = Logger.get_instance()
        self._memory_cache: Dict = {}
        self._init_cache_dir()

    def _init_cache_dir(self):
        if not self._cache_dir:
            self._cache_dir = os.path.join(os.path.dirname(__file__), '..', 'StockCache')

        self._dirs = {
            'lists':        os.path.join(self._cache_dir, 'lists'),
            'fundamentals': os.path.join(self._cache_dir, 'fundamentals'),
            'price_history': os.path.join(self._cache_dir, 'price_history'),
        }

        for dir_path in [self._cache_dir] + list(self._dirs.values()):
            if not os.path.exists(dir_path):
                try:
                    os.makedirs(dir_path)
                except Exception as e:
                    self.logger.error(f"Failed to create cache directory {dir_path}: {e}")

    # ------------------------------------------------------------------
    # Path helpers
    # ------------------------------------------------------------------

    def _get_file_path(self, category: str, key: str) -> str:
        safe_key = key.replace('/', '_').replace('\\', '_')
        return os.path.join(self._dirs.get(category, self._cache_dir), f"{safe_key}.json")

    def _get_fundamentals_file(self, symbol: str, date_str: str = None) -> str:
        """Path to a dated fundamentals snapshot: fundamentals/<symbol>/<date>.json"""
        if date_str is None:
            date_str = datetime.now().strftime('%Y-%m-%d')
        return os.path.join(self._dirs['fundamentals'], symbol, f"{date_str}.json")

    # ------------------------------------------------------------------
    # Freshness helpers
    # ------------------------------------------------------------------

    def _is_today_data_fresh(self, file_path: str) -> bool:
        """True if today's cached file does NOT need re-fetching.

        A file is fresh when:
          - It was written within the last hour, OR
          - It was written today AND after market close, OR
          - It's a weekend and was written today.
        This ensures we re-fetch once after close to capture final prices,
        but not on every subsequent access.
        """
        if not os.path.exists(file_path):
            return False
        try:
            mtime_utc = datetime.fromtimestamp(os.path.getmtime(file_path), tz=timezone.utc)
            now_utc = datetime.now(timezone.utc)
            today_utc = now_utc.date()

            # Fresh if written within the last hour (regardless of date)
            if (now_utc - mtime_utc) < timedelta(hours=1):
                return True

            if mtime_utc.date() != today_utc:
                return False

            # Weekend: market doesn't trade, whatever we have is fine
            if is_weekend():
                return True

            # Market closed: fresh if written after today's close
            if is_after_market_close():
                return mtime_utc >= _market_close_utc()

            # Market still open: use what we have (already checked 1-hour rule above)
            return True

        except Exception:
            return False

    def _is_cache_valid(self, file_path: str, max_age: timedelta) -> bool:
        """Time-based validity check (used for stock lists only)."""
        if not os.path.exists(file_path):
            return False
        try:
            modified_time = datetime.fromtimestamp(os.path.getmtime(file_path))
            return datetime.now() - modified_time < max_age
        except Exception:
            return False

    # ------------------------------------------------------------------
    # I/O helpers
    # ------------------------------------------------------------------

    def _read_cache_file(self, file_path: str) -> Optional[Dict]:
        try:
            if os.path.exists(file_path):
                with open(file_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception as e:
            self.logger.error(f"Error reading cache file {file_path}: {e}")
        return None

    def _write_cache_file(self, file_path: str, data: Any):
        try:
            os.makedirs(os.path.dirname(file_path), exist_ok=True)
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, default=str)
        except Exception as e:
            self.logger.error(f"Error writing cache file {file_path}: {e}")

    # ========================================
    # Stock List Caching (S&P 500, Nasdaq, …)
    # ========================================

    def _validate_stock_list(self, data) -> bool:
        if not isinstance(data, list) or len(data) == 0:
            return False
        first = data[0]
        if not isinstance(first, (list, tuple)) or len(first) < 2:
            return False
        symbol = str(first[0])
        if '<' in symbol or '>' in symbol or len(symbol) > 10:
            return False
        return True

    def get_stock_list(self, list_name: str) -> Optional[List[tuple]]:
        """Return cached stock list if present and not older than 7 days.

        Wikipedia is parsed only when the cache is absent or over a week old.
        Invalid data is never deleted automatically; stale data is returned instead.
        """
        file_path = self._get_file_path('lists', list_name)

        if self._is_cache_valid(file_path, CACHE_MAX_AGE['stock_list']):
            data = self._read_cache_file(file_path)
            if data:
                if self._validate_stock_list(data):
                    return [tuple(item) for item in data]
                # Data present but invalid – return it stale rather than deleting
                self.logger.warning(f"Stock list cache for {list_name} failed validation; using as-is")
                return [tuple(item) for item in data]
        return None

    def save_stock_list(self, list_name: str, stocks: List[tuple]):
        if not self._validate_stock_list(stocks):
            self.logger.error(f"Refusing to cache invalid stock list for {list_name}")
            return
        file_path = self._get_file_path('lists', list_name)
        self._write_cache_file(file_path, stocks)

    def get_stale_stock_list(self, list_name: str) -> Optional[List[tuple]]:
        """Return cached stock list regardless of age (used as fallback)."""
        file_path = self._get_file_path('lists', list_name)
        data = self._read_cache_file(file_path)
        if data and self._validate_stock_list(data):
            return [tuple(item) for item in data]
        return None

    # ========================================
    # Fundamentals Data Caching  (date-based)
    # ========================================

    def get_fundamentals(self, symbol: str) -> Optional[Dict]:
        """Return today's cached fundamentals, or None if a fresh fetch is needed."""
        today_str = datetime.now().strftime('%Y-%m-%d')
        file_path = self._get_fundamentals_file(symbol, today_str)
        if self._is_today_data_fresh(file_path):
            return self._read_cache_file(file_path)
        return None

    def save_fundamentals(self, symbol: str, data: Dict):
        """Persist today's fundamentals snapshot for a symbol."""
        today_str = datetime.now().strftime('%Y-%m-%d')
        file_path = self._get_fundamentals_file(symbol, today_str)
        data['_cached_at'] = datetime.now().isoformat()
        self._write_cache_file(file_path, data)

    def get_bulk_fundamentals(self) -> Dict[str, Dict]:
        """Return today's cached fundamentals for all symbols that have them."""
        fundamentals = {}
        fund_dir = self._dirs.get('fundamentals', '')
        today_str = datetime.now().strftime('%Y-%m-%d')

        if not os.path.exists(fund_dir):
            return fundamentals

        for entry in os.listdir(fund_dir):
            symbol_dir = os.path.join(fund_dir, entry)
            if not os.path.isdir(symbol_dir):
                continue  # ignore legacy flat .json files
            file_path = os.path.join(symbol_dir, f"{today_str}.json")
            if self._is_today_data_fresh(file_path):
                data = self._read_cache_file(file_path)
                if data:
                    fundamentals[entry] = data

        return fundamentals

    def get_bulk_market_caps(self, force_reload: bool = False) -> Dict[str, float]:
        """Return the most recently cached market cap for every symbol, any date.

        Searches through ALL cached files (newest to oldest) until finding a
        market cap for each symbol. Results are cached in memory for fast access.

        Args:
            force_reload: If True, reload from disk even if cached in memory.
        """
        cache_key = '_bulk_market_caps'
        if not force_reload and cache_key in self._memory_cache:
            return self._memory_cache[cache_key]

        caps = {}
        fund_dir = self._dirs.get('fundamentals', '')
        if not os.path.exists(fund_dir):
            return caps

        for symbol in os.listdir(fund_dir):
            symbol_dir = os.path.join(fund_dir, symbol)
            if not os.path.isdir(symbol_dir):
                continue
            try:
                # Search files newest to oldest to find market cap
                date_files = sorted(
                    (f for f in os.listdir(symbol_dir) if f.endswith('.json')),
                    reverse=True
                )
                for file_name in date_files:
                    try:
                        data = self._read_cache_file(os.path.join(symbol_dir, file_name))
                        if data:
                            mcap = data.get('marketCap')
                            if mcap and float(mcap) > 0:
                                caps[symbol] = float(mcap)
                                break  # Found market cap, stop searching
                    except Exception:
                        continue
            except Exception:
                continue

        # Cache in memory for fast subsequent access
        self._memory_cache[cache_key] = caps
        self.logger.info(f"Loaded {len(caps)} market caps into memory cache")
        return caps

    def get_any_fundamentals(self, symbol: str) -> Optional[Dict]:
        """Return the most recently cached fundamentals for a symbol, any date.

        Unlike get_fundamentals(), this never checks freshness — stale data from
        yesterday is still good enough for immediate display before a live refresh.
        """
        symbol_dir = os.path.join(self._dirs['fundamentals'], symbol)
        if not os.path.isdir(symbol_dir):
            return None
        try:
            date_files = sorted(f for f in os.listdir(symbol_dir) if f.endswith('.json'))
            if not date_files:
                return None
            return self._read_cache_file(os.path.join(symbol_dir, date_files[-1]))
        except Exception:
            return None

    def get_stale_fundamentals(self, symbols: List[str], required_fields: List[str] = None) -> List[str]:
        """Return symbols whose today's fundamentals are absent, stale, or incomplete."""
        if required_fields is None:
            required_fields = ['peg_ratio', 'dividend_yield', 'pb_ratio']

        stale = []
        today_str = datetime.now().strftime('%Y-%m-%d')

        for symbol in symbols:
            file_path = self._get_fundamentals_file(symbol, today_str)

            if not self._is_today_data_fresh(file_path):
                stale.append(symbol)
                continue

            data = self._read_cache_file(file_path)
            if not data:
                stale.append(symbol)
                continue

            if any(f not in data or data[f] is None for f in required_fields):
                stale.append(symbol)

        return stale

    # ========================================
    # Price History Caching  (cumulative)
    # ========================================

    def get_price_history(self, symbol: str) -> Optional[Dict[str, float]]:
        """Return the full cached {date: close} history for a symbol."""
        file_path = self._get_file_path('price_history', symbol)
        data = self._read_cache_file(file_path)
        if data and 'prices' in data:
            return data['prices']
        return None

    def save_price_history(self, symbol: str, prices: Dict[str, float]):
        file_path = self._get_file_path('price_history', symbol)
        data = {
            '_cached_at': datetime.now().isoformat(),
            'symbol': symbol,
            'prices': prices,
        }
        self._write_cache_file(file_path, data)

    def update_price_history(self, symbol: str, new_prices: Dict[str, float]):
        """Merge new {date: close} entries into the existing cache (never shrinks)."""
        existing = self.get_price_history(symbol) or {}
        existing.update(new_prices)
        self.save_price_history(symbol, existing)

    def get_price_history_last_date(self, symbol: str) -> Optional[str]:
        prices = self.get_price_history(symbol)
        if prices:
            return max(prices.keys())
        return None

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

        for symbol in symbols:
            prices = self.get_price_history(symbol)
            if not prices:
                needs[symbol] = None  # no history → full 5-year fetch
                continue

            last_date_str = max(prices.keys())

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
        result = {}
        for symbol in symbols:
            prices = self.get_price_history(symbol)
            if prices:
                result[symbol] = prices
        return result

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

        for symbol in symbols:
            fund = self.get_fundamentals(symbol)
            if not fund:
                needs_ratios.append(symbol)
                continue
            # Check if any required ratio is missing
            if any(fund.get(r) is None for r in required_ratios):
                needs_ratios.append(symbol)

        return needs_ratios

    # ========================================
    # Cache Management  (user-triggered only)
    # ========================================

    def clear_cache(self, category: Optional[str] = None):
        """Remove cached files.  Must only be called by explicit user action."""
        if category and category in self._dirs:
            dirs_to_clear = [self._dirs[category]]
        else:
            dirs_to_clear = list(self._dirs.values())

        for dir_path in dirs_to_clear:
            if os.path.exists(dir_path):
                self._remove_dir_contents(dir_path)

        self._memory_cache.clear()

    def _remove_dir_contents(self, dir_path: str):
        """Recursively delete all files/subdirs inside dir_path (not dir_path itself)."""
        for entry in os.listdir(dir_path):
            entry_path = os.path.join(dir_path, entry)
            try:
                if os.path.isdir(entry_path):
                    self._remove_dir_contents(entry_path)
                    os.rmdir(entry_path)
                else:
                    os.remove(entry_path)
            except Exception as e:
                self.logger.error(f"Error clearing cache entry {entry_path}: {e}")

    def get_cache_stats(self) -> Dict:
        stats = {
            'lists': 0,
            'fundamentals': 0,
            'price_history': 0,
            'total_size_mb': 0,
        }
        total_size = 0
        for category, dir_path in self._dirs.items():
            if os.path.exists(dir_path):
                count, size = self._count_files_recursive(dir_path)
                stats[category] = count
                total_size += size
        stats['total_size_mb'] = round(total_size / (1024 * 1024), 2)
        return stats

    def _count_files_recursive(self, dir_path: str) -> Tuple[int, int]:
        count, size = 0, 0
        for entry in os.listdir(dir_path):
            entry_path = os.path.join(dir_path, entry)
            if os.path.isdir(entry_path):
                c, s = self._count_files_recursive(entry_path)
                count += c
                size += s
            else:
                count += 1
                try:
                    size += os.path.getsize(entry_path)
                except OSError:
                    pass
        return count, size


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
