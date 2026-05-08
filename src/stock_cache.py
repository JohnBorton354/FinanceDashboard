"""
Stock Cache Module
Provides centralized caching for stock data to reduce API calls and startup time.
Also provides rate-limited yfinance API access to prevent rate limiting.
"""

import json
import os
import time
import threading
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Any
from Logger import Logger

# Cache configuration
CACHE_MAX_AGE = {
    'stock_list': timedelta(days=7),      # Stock lists (S&P 500, Nasdaq) - refresh weekly
    'performance': timedelta(hours=4),     # Performance data - refresh every 4 hours during market
    'fundamentals': timedelta(days=1),     # P/E, market cap, etc. - refresh daily
    'price_history': timedelta(days=1),   # Price history - update daily for latest prices
}

# US Eastern timezone offset (ET is UTC-5, EDT is UTC-4)
MARKET_CLOSE_HOUR = 16  # 4 PM ET


def is_after_market_close() -> bool:
    """Check if current time is after US market close (4 PM ET)"""
    now = datetime.now()
    # Approximate ET by using UTC-4 (EDT) or UTC-5 (EST)
    # For simplicity, use UTC-4 during daylight saving, UTC-5 otherwise
    # A more robust solution would use pytz, but this avoids extra dependencies
    utc_now = datetime.now(timezone.utc)
    # Rough approximation: March-November use EDT (UTC-4), else EST (UTC-5)
    month = utc_now.month
    if 3 <= month <= 11:
        et_offset = timedelta(hours=-4)  # EDT
    else:
        et_offset = timedelta(hours=-5)  # EST
    et_now = utc_now + et_offset
    return et_now.hour >= MARKET_CLOSE_HOUR


def is_weekend() -> bool:
    """Check if today is a weekend"""
    return datetime.now().weekday() >= 5  # Saturday=5, Sunday=6


class StockCache:
    """Centralized cache manager for stock data"""

    _instance = None
    _cache_dir = None

    @classmethod
    def get_instance(cls) -> 'StockCache':
        """Get singleton instance"""
        if cls._instance is None:
            cls._instance = StockCache()
        return cls._instance

    @classmethod
    def set_cache_dir(cls, cache_dir: str):
        """Set the cache directory (called from dashboard on startup)"""
        cls._cache_dir = cache_dir
        if cls._instance:
            cls._instance._init_cache_dir()

    def __init__(self):
        self.logger = Logger.get_instance()
        self._memory_cache = {}  # In-memory cache for fast access
        self._init_cache_dir()

    def _init_cache_dir(self):
        """Initialize cache directory structure"""
        if not self._cache_dir:
            # Default fallback - use current directory
            self._cache_dir = os.path.join(os.path.dirname(__file__), '..', 'StockCache')

        # Create subdirectories
        self._dirs = {
            'lists': os.path.join(self._cache_dir, 'lists'),
            'performance': os.path.join(self._cache_dir, 'performance'),
            'fundamentals': os.path.join(self._cache_dir, 'fundamentals'),
            'price_history': os.path.join(self._cache_dir, 'price_history'),
        }

        for dir_path in [self._cache_dir] + list(self._dirs.values()):
            if not os.path.exists(dir_path):
                try:
                    os.makedirs(dir_path)
                except Exception as e:
                    self.logger.error(f"Failed to create cache directory {dir_path}: {e}")

    def _get_file_path(self, category: str, key: str) -> str:
        """Get file path for a cache entry"""
        safe_key = key.replace('/', '_').replace('\\', '_')
        return os.path.join(self._dirs.get(category, self._cache_dir), f"{safe_key}.json")

    def _is_cache_valid(self, file_path: str, max_age: timedelta) -> bool:
        """Check if cache file exists and is not expired"""
        if not os.path.exists(file_path):
            return False

        try:
            modified_time = datetime.fromtimestamp(os.path.getmtime(file_path))
            return datetime.now() - modified_time < max_age
        except Exception:
            return False

    def _read_cache_file(self, file_path: str) -> Optional[Dict]:
        """Read and parse a cache file"""
        try:
            if os.path.exists(file_path):
                with open(file_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception as e:
            self.logger.error(f"Error reading cache file {file_path}: {e}")
        return None

    def _write_cache_file(self, file_path: str, data: Any):
        """Write data to cache file"""
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, default=str)
        except Exception as e:
            self.logger.error(f"Error writing cache file {file_path}: {e}")

    # ========================================
    # Stock List Caching (S&P 500, Nasdaq, etc.)
    # ========================================

    def _validate_stock_list(self, data) -> bool:
        """Validate that cached data is a valid stock list"""
        if not isinstance(data, list):
            return False
        if len(data) == 0:
            return False
        # Check first item is a tuple/list with expected structure
        first = data[0]
        if not isinstance(first, (list, tuple)):
            return False
        if len(first) < 2:  # At minimum need symbol and name
            return False
        # Check symbol looks valid (not HTML)
        symbol = str(first[0])
        if '<' in symbol or '>' in symbol or len(symbol) > 10:
            return False
        return True

    def get_stock_list(self, list_name: str) -> Optional[List[tuple]]:
        """Get cached stock list"""
        file_path = self._get_file_path('lists', list_name)

        if self._is_cache_valid(file_path, CACHE_MAX_AGE['stock_list']):
            data = self._read_cache_file(file_path)
            if data and self._validate_stock_list(data):
                return [tuple(item) for item in data]
            elif data:
                # Invalid cache data, delete it
                self.logger.warning(f"Invalid stock list cache for {list_name}, removing")
                try:
                    import os
                    os.remove(file_path)
                except Exception:
                    pass
        return None

    def save_stock_list(self, list_name: str, stocks: List[tuple]):
        """Save stock list to cache"""
        # Validate before saving
        if not self._validate_stock_list(stocks):
            self.logger.error(f"Refusing to cache invalid stock list for {list_name}")
            return
        file_path = self._get_file_path('lists', list_name)
        self._write_cache_file(file_path, stocks)

    def get_stale_stock_list(self, list_name: str) -> Optional[List[tuple]]:
        """Get stock list even if stale (for fallback)"""
        file_path = self._get_file_path('lists', list_name)
        data = self._read_cache_file(file_path)
        if data and self._validate_stock_list(data):
            return [tuple(item) for item in data]
        return None

    # ========================================
    # Performance Data Caching
    # ========================================

    def get_performance_data(self, period: str) -> Optional[Dict[str, float]]:
        """Get cached performance data for all stocks for a period"""
        cache_key = f"performance_{period}"

        # Check memory cache first
        if cache_key in self._memory_cache:
            mem_data = self._memory_cache[cache_key]
            if datetime.now() - mem_data['timestamp'] < CACHE_MAX_AGE['performance']:
                return mem_data['data']

        # Check file cache
        file_path = self._get_file_path('performance', period)
        if self._is_cache_valid(file_path, CACHE_MAX_AGE['performance']):
            data = self._read_cache_file(file_path)
            if data and 'performance' in data:
                # Update memory cache
                self._memory_cache[cache_key] = {
                    'data': data['performance'],
                    'timestamp': datetime.now()
                }
                return data['performance']
        return None

    def get_single_performance(self, symbol: str, period: str) -> Optional[float]:
        """Get cached performance for a single stock"""
        perf_data = self.get_performance_data(period)
        if perf_data and symbol in perf_data:
            return perf_data[symbol]
        return None

    def save_performance_data(self, period: str, performance: Dict[str, float]):
        """Save performance data for all stocks"""
        file_path = self._get_file_path('performance', period)
        data = {
            'timestamp': datetime.now().isoformat(),
            'period': period,
            'performance': performance
        }
        self._write_cache_file(file_path, data)

        # Update memory cache
        cache_key = f"performance_{period}"
        self._memory_cache[cache_key] = {
            'data': performance,
            'timestamp': datetime.now()
        }

    def update_performance(self, symbol: str, period: str, change: float):
        """Update performance for a single stock (batch updates are more efficient)"""
        cache_key = f"performance_{period}"

        # Get existing data
        perf_data = self.get_performance_data(period) or {}
        perf_data[symbol] = change

        # Update memory cache immediately
        self._memory_cache[cache_key] = {
            'data': perf_data,
            'timestamp': datetime.now()
        }

    def flush_performance_cache(self, period: str):
        """Write memory cache to file"""
        cache_key = f"performance_{period}"
        if cache_key in self._memory_cache:
            self.save_performance_data(period, self._memory_cache[cache_key]['data'])

    # ========================================
    # Fundamentals Data Caching (P/E, etc.)
    # ========================================

    def get_fundamentals(self, symbol: str) -> Optional[Dict]:
        """Get cached fundamental data for a stock"""
        file_path = self._get_file_path('fundamentals', symbol)

        if self._is_cache_valid(file_path, CACHE_MAX_AGE['fundamentals']):
            return self._read_cache_file(file_path)
        return None

    def save_fundamentals(self, symbol: str, data: Dict):
        """Save fundamental data for a stock"""
        file_path = self._get_file_path('fundamentals', symbol)
        data['_cached_at'] = datetime.now().isoformat()
        self._write_cache_file(file_path, data)

    def get_bulk_fundamentals(self) -> Dict[str, Dict]:
        """Get all cached fundamentals"""
        fundamentals = {}
        fund_dir = self._dirs.get('fundamentals', '')

        if os.path.exists(fund_dir):
            for filename in os.listdir(fund_dir):
                if filename.endswith('.json'):
                    symbol = filename[:-5]  # Remove .json
                    file_path = os.path.join(fund_dir, filename)
                    if self._is_cache_valid(file_path, CACHE_MAX_AGE['fundamentals']):
                        data = self._read_cache_file(file_path)
                        if data:
                            fundamentals[symbol] = data

        return fundamentals

    # ========================================
    # Price History Caching (5-year daily closes)
    # ========================================

    def get_price_history(self, symbol: str) -> Optional[Dict[str, float]]:
        """Get cached price history for a stock (date string -> closing price)"""
        file_path = self._get_file_path('price_history', symbol)
        data = self._read_cache_file(file_path)
        if data and 'prices' in data:
            return data['prices']
        return None

    def save_price_history(self, symbol: str, prices: Dict[str, float]):
        """Save price history for a stock"""
        file_path = self._get_file_path('price_history', symbol)
        data = {
            '_cached_at': datetime.now().isoformat(),
            'symbol': symbol,
            'prices': prices
        }
        self._write_cache_file(file_path, data)

    def update_price_history(self, symbol: str, new_prices: Dict[str, float]):
        """Update price history by merging new prices with existing cache"""
        existing = self.get_price_history(symbol) or {}
        existing.update(new_prices)
        self.save_price_history(symbol, existing)

    def get_price_history_last_date(self, symbol: str) -> Optional[str]:
        """Get the last cached date for a symbol's price history"""
        prices = self.get_price_history(symbol)
        if prices:
            dates = sorted(prices.keys())
            if dates:
                return dates[-1]
        return None

    def get_symbols_needing_price_history(self, symbols: List[str], min_days: int = 1250) -> List[str]:
        """Get symbols that need price history fetch (missing or incomplete 5-year data)"""
        needs_fetch = []
        today = datetime.now().date()

        for symbol in symbols:
            prices = self.get_price_history(symbol)
            if not prices:
                needs_fetch.append(symbol)
                continue

            # Check if we have recent data (within last 2 trading days)
            last_date_str = self.get_price_history_last_date(symbol)
            if last_date_str:
                try:
                    last_date = datetime.strptime(last_date_str, '%Y-%m-%d').date()
                    days_stale = (today - last_date).days
                    # Need update if more than 2 days old (accounting for weekends)
                    if days_stale > 3:
                        needs_fetch.append(symbol)
                except Exception:
                    needs_fetch.append(symbol)

        return needs_fetch

    def get_bulk_price_history(self, symbols: List[str]) -> Dict[str, Dict[str, float]]:
        """Get cached price history for multiple symbols"""
        result = {}
        for symbol in symbols:
            prices = self.get_price_history(symbol)
            if prices:
                result[symbol] = prices
        return result

    # ========================================
    # Cache Management
    # ========================================

    def get_missing_symbols(self, symbols: List[str], period: str) -> List[str]:
        """Get list of symbols that need fresh performance data"""
        cached = self.get_performance_data(period) or {}
        return [s for s in symbols if s not in cached]

    def _is_fundamentals_fresh_for_today(self, file_path: str) -> bool:
        """Check if fundamentals were cached today and market is closed.

        If it's after market close (4 PM ET) or a weekend, and the cache
        was updated today, the data is considered fresh.
        """
        if not os.path.exists(file_path):
            return False

        # Only apply this optimization after market close or on weekends
        if not (is_after_market_close() or is_weekend()):
            return False

        try:
            modified_time = datetime.fromtimestamp(os.path.getmtime(file_path))
            today = datetime.now().date()
            return modified_time.date() == today
        except Exception:
            return False

    def get_stale_fundamentals(self, symbols: List[str], required_fields: List[str] = None) -> List[str]:
        """Get list of symbols that need fresh fundamental data.

        Args:
            symbols: List of stock symbols to check
            required_fields: List of field names that must be present in cached data.
                           If any are missing, the symbol is considered stale.

        Note: If it's after market close (4 PM ET) and data was fetched today,
              it's considered fresh since fundamentals don't change after hours.
        """
        if required_fields is None:
            required_fields = ['peg_ratio', 'dividend_yield', 'pb_ratio']

        stale = []
        for symbol in symbols:
            file_path = self._get_file_path('fundamentals', symbol)

            # If data was fetched today and market is closed, it's fresh
            if self._is_fundamentals_fresh_for_today(file_path):
                # Still check for required fields
                data = self._read_cache_file(file_path)
                if data:
                    missing_fields = [f for f in required_fields if f not in data or data[f] is None]
                    if missing_fields:
                        stale.append(symbol)
                continue

            # Check if cache is expired
            if not self._is_cache_valid(file_path, CACHE_MAX_AGE['fundamentals']):
                stale.append(symbol)
                continue

            # Check if required fields are present
            data = self._read_cache_file(file_path)
            if data:
                missing_fields = [f for f in required_fields if f not in data or data[f] is None]
                if missing_fields:
                    stale.append(symbol)

        return stale

    def clear_cache(self, category: Optional[str] = None):
        """Clear cache files"""
        if category and category in self._dirs:
            dirs_to_clear = [self._dirs[category]]
        else:
            dirs_to_clear = list(self._dirs.values())

        for dir_path in dirs_to_clear:
            if os.path.exists(dir_path):
                for filename in os.listdir(dir_path):
                    try:
                        os.remove(os.path.join(dir_path, filename))
                    except Exception as e:
                        self.logger.error(f"Error clearing cache file: {e}")

        # Clear memory cache
        self._memory_cache.clear()

    def get_cache_stats(self) -> Dict:
        """Get cache statistics"""
        stats = {
            'lists': 0,
            'performance': 0,
            'fundamentals': 0,
            'price_history': 0,
            'total_size_mb': 0
        }

        total_size = 0
        for category, dir_path in self._dirs.items():
            if os.path.exists(dir_path):
                files = os.listdir(dir_path)
                stats[category] = len(files)
                for f in files:
                    total_size += os.path.getsize(os.path.join(dir_path, f))

        stats['total_size_mb'] = round(total_size / (1024 * 1024), 2)
        return stats


# Convenience function
def get_cache() -> StockCache:
    """Get the stock cache singleton"""
    return StockCache.get_instance()


class YFinanceRateLimiter:
    """Rate limiter for yfinance API calls to prevent rate limiting errors.

    Implements a token bucket algorithm with configurable delays between calls.
    """

    _instance = None
    _lock = threading.Lock()

    # Rate limiting configuration
    DEFAULT_DELAY = 0.25  # 250ms between calls (4 calls per second max)
    BURST_DELAY = 0.5     # 500ms after errors or heavy use
    BATCH_DELAY = 1.0     # 1 second between batch downloads

    @classmethod
    def get_instance(cls) -> 'YFinanceRateLimiter':
        """Get singleton instance"""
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
        """Get appropriate delay based on recent call patterns"""
        if self._error_count > 0:
            # Back off after errors
            return self.BURST_DELAY * min(self._error_count, 4)
        elif self._call_count > 10:
            # Slow down after many calls
            return self.BURST_DELAY
        return self.DEFAULT_DELAY

    def wait(self):
        """Wait for appropriate time before making an API call"""
        with self._lock:
            now = time.time()
            delay = self._get_delay()
            elapsed = now - self._last_call_time

            if elapsed < delay:
                sleep_time = delay - elapsed
                time.sleep(sleep_time)

            self._last_call_time = time.time()
            self._call_count += 1

    def wait_for_batch(self):
        """Wait before making a batch download call"""
        with self._lock:
            now = time.time()
            elapsed = now - self._last_call_time

            if elapsed < self.BATCH_DELAY:
                time.sleep(self.BATCH_DELAY - elapsed)

            self._last_call_time = time.time()
            self._call_count += 1

    def report_error(self):
        """Report an API error to increase backoff"""
        with self._lock:
            self._error_count += 1
            self.logger.warning(f"YFinance API error reported, error count: {self._error_count}")

    def report_success(self):
        """Report successful API call to decrease backoff"""
        with self._lock:
            if self._error_count > 0:
                self._error_count = max(0, self._error_count - 1)

    def reset_call_count(self):
        """Reset call count (e.g., at start of new operation)"""
        with self._lock:
            self._call_count = 0


def get_rate_limiter() -> YFinanceRateLimiter:
    """Get the rate limiter singleton"""
    return YFinanceRateLimiter.get_instance()


def rate_limited_ticker(symbol: str):
    """Get a yfinance Ticker with rate limiting applied.

    Usage:
        from stock_cache import rate_limited_ticker
        ticker = rate_limited_ticker('AAPL')
        info = ticker.info
    """
    import yfinance as yf
    limiter = get_rate_limiter()
    limiter.wait()
    return yf.Ticker(symbol)


def rate_limited_download(*args, **kwargs):
    """Perform a rate-limited yfinance download.

    Usage:
        from stock_cache import rate_limited_download
        data = rate_limited_download(['AAPL', 'GOOGL'], period='1mo')
    """
    import yfinance as yf
    limiter = get_rate_limiter()
    limiter.wait_for_batch()
    return yf.download(*args, **kwargs)
