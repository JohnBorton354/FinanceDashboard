"""
Stock Cache Module
Provides centralized caching for stock data to reduce API calls and startup time.
Also provides rate-limited yfinance API access to prevent rate limiting.

Cache structure:
  StockCache/
    lists/              - sp500.json, nasdaq100.json  (refreshed at most weekly)
    performance/
      1d/2026-05-09.json  - daily snapshot per period (never deleted)
      5d/...
      ...
    fundamentals/
      AAPL/2026-05-09.json  - daily snapshot per symbol (never deleted)
      ...
    price_history/
      AAPL.json           - cumulative {date: close} dict (only grows)

Freshness rules:
  - Stock lists: re-fetch from Wikipedia only if file absent OR >7 days old.
  - Performance / fundamentals: one snapshot per calendar day.
      Fresh if: written today AND (market still open OR written after today's close).
  - Price history: incremental; only missing dates are fetched.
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
            'performance':  os.path.join(self._cache_dir, 'performance'),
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

    def _get_performance_file(self, period: str, date_str: str = None) -> str:
        """Path to a dated performance snapshot: performance/<period>/<date>.json"""
        if date_str is None:
            date_str = datetime.now().strftime('%Y-%m-%d')
        return os.path.join(self._dirs['performance'], period, f"{date_str}.json")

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
          - It was written today, AND
          - Either the market is still open (or it's a weekend),
            OR the file was written AFTER today's market close.
        This ensures we re-fetch once after close to capture final prices,
        but not on every subsequent access.
        """
        if not os.path.exists(file_path):
            return False
        try:
            mtime_utc = datetime.fromtimestamp(os.path.getmtime(file_path), tz=timezone.utc)
            today_utc = datetime.now(timezone.utc).date()

            if mtime_utc.date() != today_utc:
                return False

            # Weekend: market doesn't trade, whatever we have is fine
            if is_weekend():
                return True

            # Market still open: use what we have
            if not is_after_market_close():
                return True

            # Market closed: only fresh if written after today's close
            return mtime_utc >= _market_close_utc()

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
    # Performance Data Caching  (date-based)
    # ========================================

    def get_performance_data(self, period: str) -> Optional[Dict[str, float]]:
        """Return today's performance snapshot, or None if a fresh fetch is needed."""
        cache_key = f"performance_{period}"
        today_str = datetime.now().strftime('%Y-%m-%d')

        # Session memory – valid for today without re-checking disk freshness
        if cache_key in self._memory_cache:
            mem = self._memory_cache[cache_key]
            if mem.get('date') == today_str:
                return mem['data']

        # Disk cache – check freshness before trusting
        file_path = self._get_performance_file(period, today_str)
        if self._is_today_data_fresh(file_path):
            data = self._read_cache_file(file_path)
            if data and 'performance' in data:
                self._memory_cache[cache_key] = {
                    'data': data['performance'],
                    'date': today_str,
                }
                return data['performance']

        return None

    def get_single_performance(self, symbol: str, period: str) -> Optional[float]:
        perf_data = self.get_performance_data(period)
        if perf_data and symbol in perf_data:
            return perf_data[symbol]
        return None

    def save_performance_data(self, period: str, performance: Dict[str, float]):
        """Persist today's full performance snapshot to disk."""
        today_str = datetime.now().strftime('%Y-%m-%d')
        file_path = self._get_performance_file(period, today_str)
        data = {
            'timestamp': datetime.now().isoformat(),
            'period': period,
            'date': today_str,
            'performance': performance,
        }
        self._write_cache_file(file_path, data)
        self._memory_cache[f"performance_{period}"] = {
            'data': performance,
            'date': today_str,
        }

    def update_performance(self, symbol: str, period: str, change: float):
        """Merge a single symbol's result into today's in-memory snapshot."""
        cache_key = f"performance_{period}"
        today_str = datetime.now().strftime('%Y-%m-%d')

        # Accumulate into existing today memory or start fresh
        if cache_key in self._memory_cache and self._memory_cache[cache_key].get('date') == today_str:
            perf_data = dict(self._memory_cache[cache_key]['data'])
        else:
            # Seed from disk if today's file already exists
            file_path = self._get_performance_file(period, today_str)
            disk = self._read_cache_file(file_path) if os.path.exists(file_path) else None
            perf_data = dict(disk.get('performance', {})) if disk else {}

        perf_data[symbol] = change
        self._memory_cache[cache_key] = {'data': perf_data, 'date': today_str}

    def flush_performance_cache(self, period: str):
        """Write today's in-memory performance snapshot to disk."""
        cache_key = f"performance_{period}"
        today_str = datetime.now().strftime('%Y-%m-%d')
        mem = self._memory_cache.get(cache_key)
        if mem and mem.get('date') == today_str:
            self.save_performance_data(period, mem['data'])

    def get_missing_symbols(self, symbols: List[str], period: str) -> List[str]:
        """Return symbols absent from today's performance cache."""
        cached = self.get_performance_data(period)
        if cached is None:
            # No fresh snapshot at all – everything needs fetching
            return list(symbols)
        return [s for s in symbols if s not in cached]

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

    def get_bulk_market_caps(self) -> Dict[str, float]:
        """Return the most recently cached market cap for every symbol, any date.

        Unlike get_bulk_fundamentals(), this never filters by freshness — a
        market cap from a week ago is still useful for the list display.
        """
        caps = {}
        fund_dir = self._dirs.get('fundamentals', '')
        if not os.path.exists(fund_dir):
            return caps
        for symbol in os.listdir(fund_dir):
            symbol_dir = os.path.join(fund_dir, symbol)
            if not os.path.isdir(symbol_dir):
                continue
            try:
                date_files = sorted(f for f in os.listdir(symbol_dir) if f.endswith('.json'))
                if not date_files:
                    continue
                data = self._read_cache_file(os.path.join(symbol_dir, date_files[-1]))
                if data and data.get('marketCap'):
                    caps[symbol] = float(data['marketCap'])
            except Exception:
                continue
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
            'performance': 0,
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

    def _get_delay(self) -> float:
        if self._error_count > 0:
            return self.BURST_DELAY * min(self._error_count, 4)
        elif self._call_count > 10:
            return self.BURST_DELAY
        return self.DEFAULT_DELAY

    def wait(self):
        with self._lock:
            now = time.time()
            elapsed = now - self._last_call_time
            delay = self._get_delay()
            if elapsed < delay:
                time.sleep(delay - elapsed)
            self._last_call_time = time.time()
            self._call_count += 1

    def wait_for_batch(self):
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


def rate_limited_ticker(symbol: str):
    import yfinance as yf
    get_rate_limiter().wait()
    _increment_query_count(f"Ticker({symbol})")
    return yf.Ticker(symbol)


def rate_limited_download(*args, **kwargs):
    import yfinance as yf
    get_rate_limiter().wait_for_batch()
    _increment_query_count(f"download({args[0] if args else '?'})")
    # threads=False avoids yfinance spawning non-daemon threads that delay app shutdown
    kwargs.setdefault('threads', False)
    return yf.download(*args, **kwargs)
