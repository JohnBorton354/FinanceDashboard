"""
Crypto Cache Module
Provides caching for cryptocurrency data.
Historical price data is scraped from Yahoo Finance / CoinGecko HTML pages.
CoinGecko API is used only for realtime market data (coin list, coin details).
"""

import os
import json
import time
import threading
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import requests
from bs4 import BeautifulSoup

try:
    import ccxt
    CCXT_AVAILABLE = True
except ImportError:
    CCXT_AVAILABLE = False

from Logger import Logger

# Global shutdown flag
_shutdown_flag = False

# Global flag to disable API queries (set from settings)
_api_queries_disabled = False


def signal_shutdown():
    """Signal background threads to stop."""
    global _shutdown_flag
    _shutdown_flag = True


def is_shutting_down() -> bool:
    """Check if shutdown has been signaled."""
    return _shutdown_flag


def set_crypto_api_disabled(disabled: bool):
    """Set whether crypto API queries should be disabled."""
    global _api_queries_disabled
    _api_queries_disabled = disabled
    Logger.get_instance().info(f"Crypto API queries disabled: {disabled}")


def is_crypto_api_disabled() -> bool:
    """Check if crypto API queries are disabled."""
    return _api_queries_disabled


class CoinGeckoRateLimiter:
    """Rate limiter for CoinGecko API (free tier: ~10-30 calls/minute)."""

    _instance = None
    _lock = threading.Lock()

    DEFAULT_DELAY = 2.5        # 2.5 seconds between calls (safe for free tier)
    BURST_DELAY = 5.0          # Delay after errors
    RATE_LIMIT_PAUSE = 60.0    # Pause when rate limited

    @classmethod
    def get_instance(cls) -> 'CoinGeckoRateLimiter':
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    def __init__(self):
        self._last_call_time = 0.0
        self._error_count = 0
        self._rate_limit_until = 0.0
        self._call_count = 0
        self._lock = threading.Lock()
        self.logger = Logger.get_instance()

    def wait(self):
        """Wait appropriate time before API call."""
        self._wait_if_paused()

        with self._lock:
            now = time.time()
            elapsed = now - self._last_call_time
            delay = self._get_delay()
            if elapsed < delay:
                time.sleep(delay - elapsed)
            self._last_call_time = time.time()
            self._call_count += 1

    def _wait_if_paused(self):
        """Wait if we're in a rate limit pause."""
        now = time.time()
        if now < self._rate_limit_until:
            wait_time = self._rate_limit_until - now
            self.logger.info(f"Rate limit pause: waiting {wait_time:.1f}s")
            time.sleep(wait_time)

    def _get_delay(self) -> float:
        if self._error_count > 0:
            return self.BURST_DELAY * min(self._error_count, 4)
        return self.DEFAULT_DELAY

    def report_rate_limit(self):
        """Called when 429 error received."""
        with self._lock:
            self._rate_limit_until = time.time() + self.RATE_LIMIT_PAUSE
            self._error_count += 1
            self.logger.warning(f"Rate limited! Pausing for {self.RATE_LIMIT_PAUSE}s")

    def report_error(self):
        """Called when API error occurs."""
        with self._lock:
            self._error_count += 1

    def report_success(self):
        """Called when API call succeeds."""
        with self._lock:
            self._error_count = max(0, self._error_count - 1)


def get_rate_limiter() -> CoinGeckoRateLimiter:
    """Get the singleton rate limiter instance."""
    return CoinGeckoRateLimiter.get_instance()


class CryptoCache:
    """Centralized cache manager for cryptocurrency data."""

    _instance = None
    _cache_dir = None
    _lock = threading.Lock()

    CACHE_MAX_AGE = {
        'coin_list': timedelta(hours=1),
        'market_data': timedelta(minutes=30),
        'price_history': timedelta(hours=6),
    }

    @classmethod
    def get_instance(cls) -> 'CryptoCache':
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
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
            self._cache_dir = os.path.join(os.path.dirname(__file__), '..', 'CryptoCache')

        self._dirs = {
            'lists': os.path.join(self._cache_dir, 'lists'),
            'market_data': os.path.join(self._cache_dir, 'market_data'),
            'price_history': os.path.join(self._cache_dir, 'price_history'),
        }

        for dir_path in [self._cache_dir] + list(self._dirs.values()):
            if not os.path.exists(dir_path):
                try:
                    os.makedirs(dir_path)
                except Exception as e:
                    self.logger.error(f"Failed to create cache directory {dir_path}: {e}")

    def _read_cache_file(self, file_path: str) -> Optional[Dict]:
        """Read JSON from cache file."""
        try:
            if os.path.exists(file_path):
                with open(file_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception as e:
            self.logger.error(f"Error reading cache file {file_path}: {e}")
        return None

    def _write_cache_file(self, file_path: str, data: Dict):
        """Write JSON to cache file."""
        try:
            os.makedirs(os.path.dirname(file_path), exist_ok=True)
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            self.logger.error(f"Error writing cache file {file_path}: {e}")

    def _is_cache_fresh(self, file_path: str, max_age: timedelta) -> bool:
        """Check if cache file is fresh enough."""
        try:
            if not os.path.exists(file_path):
                return False
            mtime = datetime.fromtimestamp(os.path.getmtime(file_path))
            return datetime.now() - mtime < max_age
        except Exception:
            return False

    def _is_from_today(self, file_path: str) -> bool:
        """Return True if the cache file was written today (same calendar date)."""
        try:
            if not os.path.exists(file_path):
                return False
            data = self._read_cache_file(file_path)
            if data and '_cached_at' in data:
                cached_date = datetime.fromisoformat(data['_cached_at']).date()
                return cached_date == datetime.now().date()
            # Fall back to file mtime when _cached_at is absent
            mtime_date = datetime.fromtimestamp(os.path.getmtime(file_path)).date()
            return mtime_date == datetime.now().date()
        except Exception:
            return False

    # ------------------------------------------------------------------
    # Coin List Methods
    # ------------------------------------------------------------------

    def get_coin_list(self) -> Optional[List[Dict]]:
        """Get cached list of top coins (if already fetched today)."""
        file_path = os.path.join(self._dirs['lists'], 'top_coins.json')
        if self._is_from_today(file_path):
            data = self._read_cache_file(file_path)
            if data and 'coins' in data:
                return data['coins']
        return None

    def get_stale_coin_list(self) -> Optional[List[Dict]]:
        """Get cached coin list regardless of age."""
        file_path = os.path.join(self._dirs['lists'], 'top_coins.json')
        data = self._read_cache_file(file_path)
        if data and 'coins' in data:
            return data['coins']
        return None

    def save_coin_list(self, coins: List[Dict]):
        """Save coin list to cache."""
        file_path = os.path.join(self._dirs['lists'], 'top_coins.json')
        data = {
            '_cached_at': datetime.now().isoformat(),
            'coins': coins
        }
        self._write_cache_file(file_path, data)
        # Also update memory cache
        self._memory_cache['coin_list'] = coins

    # ------------------------------------------------------------------
    # Market Data Methods (per-coin current data)
    # ------------------------------------------------------------------

    def get_market_data(self, coin_id: str) -> Optional[Dict]:
        """Get cached market data for a coin (if already fetched today)."""
        file_path = os.path.join(self._dirs['market_data'], f'{coin_id}.json')
        if self._is_from_today(file_path):
            return self._read_cache_file(file_path)
        return None

    def save_market_data(self, coin_id: str, data: Dict):
        """Save market data for a coin."""
        file_path = os.path.join(self._dirs['market_data'], f'{coin_id}.json')
        data['_cached_at'] = datetime.now().isoformat()
        self._write_cache_file(file_path, data)

    def get_bulk_market_caps(self) -> Dict[str, float]:
        """Get all cached market caps from coin list."""
        cache_key = '_bulk_market_caps'
        if cache_key in self._memory_cache:
            return self._memory_cache[cache_key]

        caps = {}
        coins = self.get_stale_coin_list()
        if coins:
            for coin in coins:
                coin_id = coin.get('id')
                mcap = coin.get('market_cap', 0)
                if coin_id and mcap:
                    caps[coin_id] = float(mcap)

        self._memory_cache[cache_key] = caps
        return caps

    # ------------------------------------------------------------------
    # Price History Methods
    # ------------------------------------------------------------------

    def get_price_history(self, coin_id: str) -> Optional[Dict[str, float]]:
        """Get cached price history for a coin."""
        file_path = os.path.join(self._dirs['price_history'], f'{coin_id}.json')
        data = self._read_cache_file(file_path)
        if data and 'prices' in data:
            return data['prices']
        return None

    def save_price_history(self, coin_id: str, prices: Dict[str, float]):
        """Save price history for a coin."""
        file_path = os.path.join(self._dirs['price_history'], f'{coin_id}.json')
        data = {
            '_cached_at': datetime.now().isoformat(),
            'coin_id': coin_id,
            'prices': prices
        }
        self._write_cache_file(file_path, data)

    def update_price_history(self, coin_id: str, new_prices: Dict[str, float]):
        """Merge new prices into existing history."""
        existing = self.get_price_history(coin_id) or {}
        existing.update(new_prices)
        self.save_price_history(coin_id, existing)

    def is_price_history_fresh(self, coin_id: str) -> bool:
        """Return True if price history was already fetched today."""
        file_path = os.path.join(self._dirs['price_history'], f'{coin_id}.json')
        return self._is_from_today(file_path)

    # ------------------------------------------------------------------
    # Cache Management
    # ------------------------------------------------------------------

    def clear_memory_cache(self):
        """Clear in-memory cache."""
        self._memory_cache.clear()

    def get_cache_stats(self) -> Dict:
        """Get cache statistics."""
        stats = {
            'cache_dir': self._cache_dir,
            'lists': 0,
            'market_data': 0,
            'price_history': 0,
        }
        try:
            for category, dir_path in self._dirs.items():
                if os.path.exists(dir_path):
                    stats[category] = len(os.listdir(dir_path))
        except Exception:
            pass
        return stats

    def get_bulk_price_history(self, coin_ids: List[str]) -> Dict[str, Dict[str, float]]:
        """Get price history for multiple coins from cache.

        Args:
            coin_ids: List of CoinGecko coin IDs

        Returns:
            Dict mapping coin_id to {date_str: price}
        """
        result = {}
        for coin_id in coin_ids:
            prices = self.get_price_history(coin_id)
            if prices:
                result[coin_id] = prices
        return result

    def get_coins_needing_price_history(self, coin_ids: List[str]) -> Dict[str, Optional[str]]:
        """Check which coins need price history updates.

        Args:
            coin_ids: List of CoinGecko coin IDs to check

        Returns:
            Dict mapping coin_id to:
              - None if no history exists (needs full fetch)
              - last_date_str if history exists but may need update
            Only coins that need updating are included.
        """
        needs_update = {}
        for coin_id in coin_ids:
            file_path = os.path.join(self._dirs['price_history'], f'{coin_id}.json')

            if not os.path.exists(file_path):
                # No history at all
                needs_update[coin_id] = None
            elif not self._is_from_today(file_path):
                # Has history but stale
                prices = self.get_price_history(coin_id)
                if prices:
                    last_date = max(prices.keys())
                    needs_update[coin_id] = last_date
                else:
                    needs_update[coin_id] = None

        return needs_update


def get_cache() -> CryptoCache:
    """Get the singleton cache instance."""
    return CryptoCache.get_instance()


# ------------------------------------------------------------------
# CoinGecko API Functions
# ------------------------------------------------------------------

COINGECKO_BASE_URL = "https://api.coingecko.com/api/v3"


def fetch_with_retry(url: str, params: dict = None, max_retries: int = 3) -> Optional[Dict]:
    """Fetch data from CoinGecko with retry logic and rate limiting."""
    logger = Logger.get_instance()
    limiter = get_rate_limiter()

    for attempt in range(max_retries):
        if is_shutting_down():
            return None

        limiter.wait()

        try:
            response = requests.get(url, params=params, timeout=15)

            if response.status_code == 429:
                limiter.report_rate_limit()
                continue

            response.raise_for_status()
            limiter.report_success()
            return response.json()

        except requests.exceptions.RequestException as e:
            logger.error(f"CoinGecko API error (attempt {attempt + 1}): {e}")
            limiter.report_error()

            if attempt == max_retries - 1:
                return None

    return None


def fetch_top_cryptos(per_page: int = 250) -> List[Dict]:
    """Fetch top cryptocurrencies by market cap.

    Returns list of coins with: id, symbol, name, current_price, market_cap,
    price_change_percentage_24h, price_change_percentage_7d,
    price_change_percentage_30d, high_24h, low_24h, total_volume
    """
    logger = Logger.get_instance()
    cache = get_cache()

    # Try cache first
    cached = cache.get_coin_list()
    if cached:
        logger.debug("Using cached coin list")
        return cached

    # Check if API queries are disabled
    if is_crypto_api_disabled():
        logger.debug("Crypto API queries disabled, returning empty list")
        return []

    # Fetch from API
    url = f"{COINGECKO_BASE_URL}/coins/markets"
    params = {
        'vs_currency': 'usd',
        'order': 'market_cap_desc',
        'per_page': per_page,
        'page': 1,
        'sparkline': 'false',
        'price_change_percentage': '24h,7d,30d'
    }

    data = fetch_with_retry(url, params)
    if data:
        cache.save_coin_list(data)
        logger.info(f"Fetched {len(data)} cryptocurrencies from CoinGecko")
        return data

    # Fall back to stale cache
    stale = cache.get_stale_coin_list()
    if stale:
        logger.warning("Using stale coin list from cache")
        return stale

    return []


def fetch_coin_details(coin_id: str) -> Optional[Dict]:
    """Fetch detailed info for a specific coin."""
    logger = Logger.get_instance()
    cache = get_cache()

    # Try cache first
    cached = cache.get_market_data(coin_id)
    if cached:
        return cached

    url = f"{COINGECKO_BASE_URL}/coins/{coin_id}"
    params = {
        'localization': 'false',
        'tickers': 'false',
        'market_data': 'true',
        'community_data': 'false',
        'developer_data': 'false',
        'sparkline': 'false'
    }

    data = fetch_with_retry(url, params)
    if data:
        cache.save_market_data(coin_id, data)
        return data

    return None


# ------------------------------------------------------------------
# Historical Price Scraping (no CoinGecko API quota used)
# ------------------------------------------------------------------

_SCRAPE_HEADERS = {
    'User-Agent': (
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
        'AppleWebKit/537.36 (KHTML, like Gecko) '
        'Chrome/124.0.0.0 Safari/537.36'
    ),
    'Accept-Language': 'en-US,en;q=0.9',
}

# Well-known mappings for coins whose CoinGecko ID doesn't derive cleanly from symbol
_YAHOO_TICKER_OVERRIDES = {
    'avalanche-2': 'AVAX-USD',
    'binancecoin': 'BNB-USD',
    'bitcoin-cash': 'BCH-USD',
    'shiba-inu': 'SHIB-USD',
    'wrapped-bitcoin': 'WBTC-USD',
    'staked-ether': 'STETH-USD',
    'crypto-com-chain': 'CRO-USD',
}


def _coin_id_to_yahoo_ticker(coin_id: str) -> Optional[str]:
    """Map a CoinGecko coin ID to a Yahoo Finance ticker (e.g., bitcoin → BTC-USD)."""
    if coin_id in _YAHOO_TICKER_OVERRIDES:
        return _YAHOO_TICKER_OVERRIDES[coin_id]
    # Derive from cached coin list symbol
    coins = get_cache().get_stale_coin_list()
    if coins:
        for coin in coins:
            if coin.get('id') == coin_id:
                sym = coin.get('symbol', '').upper()
                if sym:
                    return f"{sym}-USD"
    return None


def scrape_price_history_yahoo(coin_id: str, days: int = 365) -> Dict[str, float]:
    """Fetch historical closing prices from Yahoo Finance v8 chart API (JSON, no auth)."""
    logger = Logger.get_instance()
    ticker = _coin_id_to_yahoo_ticker(coin_id)
    if not ticker:
        logger.debug(f"No Yahoo Finance ticker found for {coin_id}")
        return {}

    end_ts = int(datetime.now().timestamp())
    start_ts = int((datetime.now() - timedelta(days=days)).timestamp())
    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
        f"?interval=1d&period1={start_ts}&period2={end_ts}"
    )

    try:
        resp = requests.get(url, headers=_SCRAPE_HEADERS, timeout=15)
        if resp.status_code in (404, 422):
            logger.debug(f"Yahoo Finance v8: no data for {ticker}")
            return {}
        resp.raise_for_status()

        data = resp.json()
        result = data.get('chart', {}).get('result')
        if not result:
            error = data.get('chart', {}).get('error')
            logger.debug(f"Yahoo Finance v8: empty result for {ticker} — {error}")
            return {}

        timestamps = result[0].get('timestamp', [])
        closes = (
            result[0]
            .get('indicators', {})
            .get('quote', [{}])[0]
            .get('close', [])
        )

        prices: Dict[str, float] = {}
        for ts, close in zip(timestamps, closes):
            if close is not None:
                date_str = datetime.fromtimestamp(ts).strftime('%Y-%m-%d')
                prices[date_str] = float(close)

        if prices:
            logger.info(f"Yahoo Finance v8: {len(prices)} days for {coin_id} ({ticker})")
        return prices

    except Exception as e:
        logger.warning(f"Yahoo Finance v8 scrape failed for {coin_id}: {e}")
        return {}


def scrape_price_history_cryptocompare(coin_id: str, days: int = 365) -> Dict[str, float]:
    """Fetch historical daily closing prices from CryptoCompare (free, no key required).

    Uses the histoday endpoint which supports up to 2000 days of history.
    Falls back gracefully if the coin symbol is not found.
    """
    logger = Logger.get_instance()

    # Resolve symbol from coin list (same lookup used for Yahoo tickers)
    symbol = None
    if coin_id in _YAHOO_TICKER_OVERRIDES:
        # Strip the '-USD' suffix to get the raw symbol
        symbol = _YAHOO_TICKER_OVERRIDES[coin_id].replace('-USD', '')
    else:
        coins = get_cache().get_stale_coin_list()
        if coins:
            for coin in coins:
                if coin.get('id') == coin_id:
                    symbol = coin.get('symbol', '').upper()
                    break

    if not symbol:
        logger.debug(f"CryptoCompare: no symbol found for {coin_id}")
        return {}

    limit = min(days, 2000)
    url = (
        f"https://min-api.cryptocompare.com/data/v2/histoday"
        f"?fsym={symbol}&tsym=USD&limit={limit}"
    )

    try:
        resp = requests.get(url, headers=_SCRAPE_HEADERS, timeout=15)
        resp.raise_for_status()
        data = resp.json()

        if data.get('Response') != 'Success':
            logger.debug(f"CryptoCompare: non-success response for {coin_id}: {data.get('Message')}")
            return {}

        rows = data.get('Data', {}).get('Data', [])
        prices: Dict[str, float] = {}
        for row in rows:
            ts = row.get('time')
            close = row.get('close')
            if ts and close and float(close) > 0:
                date_str = datetime.fromtimestamp(ts).strftime('%Y-%m-%d')
                prices[date_str] = float(close)

        if prices:
            logger.info(f"CryptoCompare: {len(prices)} days for {coin_id} ({symbol})")
        return prices

    except Exception as e:
        logger.warning(f"CryptoCompare fetch failed for {coin_id}: {e}")
        return {}


def fetch_price_history_ccxt(coin_id: str, days: int = 365) -> Dict[str, float]:
    """Fetch historical daily closing prices using ccxt (Binance exchange).

    ccxt provides access to exchange APIs without rate limit concerns.
    Uses Binance as it has the most comprehensive crypto coverage.
    """
    if not CCXT_AVAILABLE:
        return {}

    logger = Logger.get_instance()

    # Resolve symbol from coin list
    symbol = None
    if coin_id in _YAHOO_TICKER_OVERRIDES:
        symbol = _YAHOO_TICKER_OVERRIDES[coin_id].replace('-USD', '')
    else:
        coins = get_cache().get_stale_coin_list()
        if coins:
            for coin in coins:
                if coin.get('id') == coin_id:
                    symbol = coin.get('symbol', '').upper()
                    break

    if not symbol:
        logger.debug(f"ccxt: no symbol found for {coin_id}")
        return {}

    # Try common trading pairs
    trading_pairs = [f"{symbol}/USDT", f"{symbol}/USD", f"{symbol}/BUSD"]

    try:
        # Use Binance - largest exchange with good historical data
        exchange = ccxt.binance({
            'enableRateLimit': True,
            'options': {'defaultType': 'spot'}
        })

        since = int((datetime.now() - timedelta(days=days)).timestamp() * 1000)
        prices: Dict[str, float] = {}

        for pair in trading_pairs:
            try:
                # Fetch daily OHLCV data
                ohlcv = exchange.fetch_ohlcv(pair, '1d', since=since, limit=days + 1)
                if ohlcv:
                    for candle in ohlcv:
                        timestamp, _open, _high, _low, close, _volume = candle
                        if close is not None:
                            date_str = datetime.fromtimestamp(timestamp / 1000).strftime('%Y-%m-%d')
                            prices[date_str] = float(close)

                    if prices:
                        logger.info(f"ccxt (Binance): {len(prices)} days for {coin_id} ({pair})")
                        return prices
            except ccxt.BadSymbol:
                # Pair doesn't exist on this exchange, try next
                continue
            except Exception as e:
                logger.debug(f"ccxt: {pair} failed: {e}")
                continue

        return {}

    except Exception as e:
        logger.warning(f"ccxt fetch failed for {coin_id}: {e}")
        return {}


def fetch_price_history(coin_id: str, days: int = 365) -> Dict[str, float]:
    """Return historical daily closing prices for a coin.

    Fetch order (least API-quota usage first):
      1. Disk cache (if fresh)
      2. Yahoo Finance JSON API
      3. CryptoCompare histoday (free, no key)
      4. ccxt via Binance (no rate limit concerns)
      5. CoinGecko API (last resort — consumes quota)
    """
    logger = Logger.get_instance()
    cache = get_cache()

    if cache.is_price_history_fresh(coin_id):
        cached = cache.get_price_history(coin_id)
        if cached:
            return cached

    # If API queries are disabled, return cached data only
    if is_crypto_api_disabled():
        logger.debug(f"API queries disabled, returning cached price history for {coin_id}")
        cached = cache.get_price_history(coin_id)
        return cached or {}

    # ── 1. Yahoo Finance ──────────────────────────────────────────────────
    prices = scrape_price_history_yahoo(coin_id, days)
    if prices:
        cache.save_price_history(coin_id, prices)
        return prices

    # ── 2. CryptoCompare histoday (free, no key) ──────────────────────────
    if not is_shutting_down():
        prices = scrape_price_history_cryptocompare(coin_id, days)
        if prices:
            cache.save_price_history(coin_id, prices)
            return prices

    # ── 3. ccxt via Binance (no rate limit concerns) ──────────────────────
    if not is_shutting_down() and CCXT_AVAILABLE:
        prices = fetch_price_history_ccxt(coin_id, days)
        if prices:
            cache.save_price_history(coin_id, prices)
            return prices

    # ── 4. CoinGecko API (quota fallback) ─────────────────────────────────
    if not is_shutting_down():
        logger.warning(f"Falling back to CoinGecko API for {coin_id} history (scraping failed)")
        url = f"{COINGECKO_BASE_URL}/coins/{coin_id}/market_chart"
        data = fetch_with_retry(url, {'vs_currency': 'usd', 'days': days})
        if data and 'prices' in data:
            prices = {
                datetime.fromtimestamp(ts / 1000).strftime('%Y-%m-%d'): price
                for ts, price in data['prices']
            }
            cache.save_price_history(coin_id, prices)
            logger.info(f"CoinGecko API: fetched {len(prices)} days for {coin_id}")
            return prices

    cached = cache.get_price_history(coin_id)
    return cached or {}


def batch_fetch_price_history(
    coin_ids: List[str],
    days: int = 365,
    progress_callback: Optional[callable] = None
) -> Dict[str, Dict[str, float]]:
    """Fetch price history for multiple coins with progress tracking.

    Args:
        coin_ids: List of CoinGecko coin IDs
        days: Number of days of history to fetch
        progress_callback: Optional callback(current, total) for progress updates

    Returns:
        Dict mapping coin_id to {date_str: price}
    """
    logger = Logger.get_instance()
    cache = get_cache()
    results = {}
    total = len(coin_ids)

    for idx, coin_id in enumerate(coin_ids):
        if is_shutting_down():
            break

        try:
            prices = fetch_price_history(coin_id, days)
            if prices:
                results[coin_id] = prices
        except Exception as e:
            logger.error(f"Error fetching price history for {coin_id}: {e}")

        if progress_callback:
            progress_callback(idx + 1, total)

    return results


def calculate_period_change(prices: Dict[str, float], days: int) -> Optional[float]:
    """Calculate percentage change over a period from price history."""
    if not prices:
        return None

    sorted_dates = sorted(prices.keys())
    if len(sorted_dates) < 2:
        return None

    end_price = prices[sorted_dates[-1]]
    target_start = datetime.now() - timedelta(days=days)

    start_price = None
    for date_str in sorted_dates:
        try:
            date = datetime.strptime(date_str, '%Y-%m-%d')
            if date <= target_start:
                start_price = prices[date_str]
            else:
                break
        except Exception:
            continue

    if start_price is None and sorted_dates:
        start_price = prices[sorted_dates[0]]

    if start_price and start_price > 0:
        return ((end_price - start_price) / start_price) * 100

    return None
