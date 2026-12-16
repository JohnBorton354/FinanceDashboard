"""
Stock Price Cache Repository
Thin delegations to the shared SecurityCache engine (see security_cache.py)
for everything structurally identical to the crypto cache, plus stock-only
logic that doesn't generalize: the stock_securities index-list feature,
daily metrics (different columns + alias-fallback than crypto's), and the
"all securities with data" listing (different joins/filters than crypto's).
"""

from datetime import datetime
from typing import Dict, List, Optional

from repositories.security_cache import SecurityCache


class StockPriceCacheMixin:

    @property
    def _stock_cache(self) -> SecurityCache:
        if not hasattr(self, '_stock_cache_instance'):
            self._stock_cache_instance = SecurityCache(
                self,
                entity_table='stock_cache',
                id_column='stock_id',
                key_column='symbol',
                price_table='stock_price_history',
                market_cap_table='stock_market_cap_history',
            )
        return self._stock_cache_instance

    def get_or_create_stock(self, symbol: str, name: str = None,
                            sector: str = None, industry: str = None) -> Optional[int]:
        """Get existing stock ID or create new entry. Returns stock_id."""
        self.logger.debug(f"get_or_create_stock: {symbol}")
        try:
            fields = {'name': name, 'sector': sector, 'industry': industry}
            return self._stock_cache.get_or_create(symbol.upper(), update_fields=fields)
        except Exception as e:
            self.logger.error(f"Error in get_or_create_stock: {e}")
            return None

    def get_stock_id(self, symbol: str) -> Optional[int]:
        """Get stock ID by symbol, returns None if not found."""
        try:
            return self._stock_cache.get_id(symbol.upper())
        except Exception as e:
            self.logger.error(f"Error getting stock ID: {e}")
            return None

    def close_stock(self, symbol: str) -> bool:
        """Mark a stock as closed (no longer tracked)."""
        self.logger.debug(f"close_stock: {symbol}")
        try:
            return self._stock_cache.close(symbol.upper())
        except Exception as e:
            self.logger.error(f"Error closing stock: {e}")
            return False

    def reopen_stock(self, symbol: str) -> bool:
        """Reopen a previously closed stock."""
        try:
            return self._stock_cache.reopen(symbol.upper())
        except Exception as e:
            self.logger.error(f"Error reopening stock: {e}")
            return False

    def save_stock_price(self, symbol: str, date: str, close_price: float,
                         open_price: float = None, high_price: float = None,
                         low_price: float = None, volume: int = None) -> bool:
        """Save a single price point for a stock."""
        try:
            stock_id = self.get_or_create_stock(symbol)
            if not stock_id:
                return False
            return self._stock_cache.save_price(stock_id, date, close_price, {
                'open_price': open_price, 'high_price': high_price,
                'low_price': low_price, 'volume': volume,
            })
        except Exception as e:
            self.logger.error(f"Error saving stock price: {e}")
            return False

    def save_stock_prices_bulk(self, symbol: str, prices: Dict[str, float]) -> bool:
        """Save multiple price points for a stock. prices = {date: close_price}."""
        try:
            stock_id = self.get_or_create_stock(symbol)
            if not stock_id:
                return False
            return self._stock_cache.save_prices_bulk(stock_id, prices)
        except Exception as e:
            self.logger.error(f"Error saving bulk stock prices: {e}")
            return False

    def save_stock_prices_bulk_ohlcv(self, symbol: str, prices: List[Dict],
                                      name: str = None, sector: str = None,
                                      industry: str = None) -> bool:
        """Save multiple OHLCV price points for a stock.

        Args:
            symbol: Stock symbol
            prices: List of dicts with keys: date, close, open, high, low, volume
            name: Optional company name to save in stock_cache
            sector: Optional sector to save in stock_cache
            industry: Optional industry to save in stock_cache
        """
        try:
            stock_id = self.get_or_create_stock(symbol, name=name, sector=sector, industry=industry)
            if not stock_id:
                return False
            for price_data in prices:
                self._stock_cache.save_price(stock_id, price_data.get('date'), price_data.get('close'), {
                    'open_price': price_data.get('open'),
                    'high_price': price_data.get('high'),
                    'low_price': price_data.get('low'),
                    'volume': price_data.get('volume'),
                })
            return True
        except Exception as e:
            self.logger.error(f"Error saving bulk OHLCV stock prices: {e}")
            return False

    def get_stock_price_history(self, symbol: str, start_date: str = None,
                                 end_date: str = None) -> Dict[str, float]:
        """Get price history for a stock. Returns {date: close_price}."""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                # Try stock_cache first (more complete data)
                cursor.execute('SELECT id FROM stock_cache WHERE symbol = ?', (symbol.upper(),))
                cache_row = cursor.fetchone()

                stock_id = None
                if cache_row:
                    stock_id = cache_row[0]
                else:
                    # Fall back to stock_securities
                    cursor.execute('SELECT id FROM stock_securities WHERE symbol = ?', (symbol.upper(),))
                    sec_row = cursor.fetchone()
                    if sec_row:
                        stock_id = sec_row[0]

                if not stock_id:
                    print(f"[DEBUG] No stock_id found for {symbol}")
                    return {}

            result = self._stock_cache.get_price_history(stock_id, start_date, end_date)
            print(f"[DEBUG] Found {len(result)} price history records for {symbol} (stock_id={stock_id})")
            return result
        except Exception as e:
            print(f"[DEBUG] Error getting stock price history for {symbol}: {e}")
            self.logger.error(f"Error getting stock price history: {e}")
            return {}

    def get_stock_price_history_last_date(self, symbol: str) -> Optional[str]:
        """Get the most recent date in price history for a stock."""
        try:
            stock_id = self.get_stock_id(symbol)
            if not stock_id:
                return None
            return self._stock_cache.get_price_history_last_date(stock_id)
        except Exception as e:
            self.logger.error(f"Error getting last price date: {e}")
            return None

    def save_stock_market_cap(self, symbol: str, date: str, market_cap: float) -> bool:
        """Save market cap for a stock on a specific date."""
        try:
            stock_id = self.get_or_create_stock(symbol)
            if not stock_id:
                return False
            return self._stock_cache.save_market_cap(stock_id, date, market_cap)
        except Exception as e:
            self.logger.error(f"Error saving market cap: {e}")
            return False

    def get_stock_market_cap_history(self, symbol: str, start_date: str = None,
                                      end_date: str = None) -> Dict[str, float]:
        """Get market cap history. Returns {date: market_cap}."""
        try:
            stock_id = self.get_stock_id(symbol)
            if not stock_id:
                return {}
            return self._stock_cache.get_market_cap_history(stock_id, start_date, end_date)
        except Exception as e:
            self.logger.error(f"Error getting market cap history: {e}")
            return {}

    def save_stock_daily_metrics(self, symbol: str, date: str, metrics: Dict) -> bool:
        """Save daily metrics for a stock."""
        try:
            stock_id = self.get_or_create_stock(symbol)
            if not stock_id:
                return False
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR REPLACE INTO stock_daily_metrics
                    (stock_id, date, pe_ratio, pb_ratio, peg_ratio, forward_pe,
                     dividend_yield, profit_margin, fifty_two_week_high, fifty_two_week_low,
                     current_price, sma_50, sma_200, rsi_14, volume, avg_volume_10d, beta)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    stock_id, date,
                    metrics.get('pe_ratio'),
                    metrics.get('pb_ratio'),
                    metrics.get('peg_ratio'),
                    metrics.get('forward_pe'),
                    metrics.get('dividend_yield'),
                    metrics.get('profit_margin'),
                    metrics.get('fifty_two_week_high') or metrics.get('fiftyTwoWeekHigh'),
                    metrics.get('fifty_two_week_low') or metrics.get('fiftyTwoWeekLow'),
                    metrics.get('current_price') or metrics.get('currentPrice'),
                    metrics.get('sma_50'),
                    metrics.get('sma_200'),
                    metrics.get('rsi_14'),
                    metrics.get('volume'),
                    metrics.get('avg_volume_10d'),
                    metrics.get('beta')
                ))
                return True
        except Exception as e:
            self.logger.error(f"Error saving stock daily metrics: {e}")
            return False

    def get_stock_daily_metrics(self, symbol: str, date: str = None) -> Optional[Dict]:
        """Get daily metrics for a stock. If date is None, returns most recent."""
        try:
            stock_id = self.get_stock_id(symbol)
            if not stock_id:
                return None
            with self.get_connection() as conn:
                cursor = conn.cursor()
                if date:
                    cursor.execute('''
                        SELECT * FROM stock_daily_metrics WHERE stock_id = ? AND date = ?
                    ''', (stock_id, date))
                else:
                    cursor.execute('''
                        SELECT * FROM stock_daily_metrics WHERE stock_id = ?
                        ORDER BY date DESC LIMIT 1
                    ''', (stock_id,))
                row = cursor.fetchone()
                return dict(row) if row else None
        except Exception as e:
            self.logger.error(f"Error getting stock daily metrics: {e}")
            return None

    # ========================================
    # Stock Securities List (Index Components) - no crypto equivalent
    # ========================================

    def save_stock_list(self, list_name: str, stocks: List[tuple]) -> bool:
        """Save a stock list (e.g., S&P 500, Russell 1000) to the database.

        Args:
            list_name: Name of the list (e.g., 'sp500', 'russell1000')
            stocks: List of tuples (symbol, name, sector, security_type, is_sp500)
        """
        if not stocks:
            return False
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

                for stock in stocks:
                    if len(stock) >= 5:
                        symbol, name, sector, security_type, is_sp500 = stock[:5]
                    elif len(stock) >= 4:
                        symbol, name, sector, security_type = stock[:4]
                        is_sp500 = 0
                    else:
                        continue

                    cursor.execute('''
                        INSERT OR REPLACE INTO stock_securities
                        (symbol, name, sector, security_type, is_sp500, list_name, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    ''', (symbol, name, sector, security_type, 1 if is_sp500 else 0, list_name, now))

                conn.commit()
                self.logger.info(f"Saved {len(stocks)} stocks to {list_name}")
                return True
        except Exception as e:
            self.logger.error(f"Error saving stock list {list_name}: {e}")
            return False

    def get_stock_list(self, list_name: str) -> Optional[List[tuple]]:
        """Get a saved stock list from the database.

        Returns list of tuples (symbol, name, sector, security_type, is_sp500)
        """
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT symbol, name, sector, security_type, is_sp500
                    FROM stock_securities WHERE list_name = ?
                    ORDER BY symbol
                ''', (list_name,))
                rows = cursor.fetchall()
                if rows:
                    return [(row['symbol'], row['name'], row['sector'],
                             row['security_type'], bool(row['is_sp500'])) for row in rows]
                return None
        except Exception as e:
            self.logger.error(f"Error getting stock list {list_name}: {e}")
            return None

    def get_stock_list_last_update(self, list_name: str) -> Optional[str]:
        """Get the last update timestamp for a stock list."""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT MAX(updated_at) as last_update FROM stock_securities WHERE list_name = ?
                ''', (list_name,))
                row = cursor.fetchone()
                return row['last_update'] if row and row['last_update'] else None
        except Exception as e:
            self.logger.error(f"Error getting stock list update time: {e}")
            return None

    def get_all_securities(self) -> List[tuple]:
        """Get all unique securities across all lists.

        Returns list of tuples (symbol, name, sector, security_type, is_sp500)
        """
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT DISTINCT symbol, name, sector, security_type, MAX(is_sp500) as is_sp500
                    FROM stock_securities
                    GROUP BY symbol
                    ORDER BY symbol
                ''')
                rows = cursor.fetchall()
                return [(row['symbol'], row['name'], row['sector'],
                         row['security_type'], bool(row['is_sp500'])) for row in rows]
        except Exception as e:
            self.logger.error(f"Error getting all securities: {e}")
            return []

    def get_stock_period_change(self, symbol: str, period: str = '1mo') -> Optional[float]:
        """Calculate percentage change over a period for a stock.

        Returns None if not enough historical data.
        """
        try:
            from datetime import timedelta

            # Calculate start date based on period
            end_date = datetime.now()
            if period == '1w':
                start_date = end_date - timedelta(days=7)
            elif period == '1mo':
                start_date = end_date - timedelta(days=30)
            elif period == '3mo':
                start_date = end_date - timedelta(days=90)
            elif period == '6mo':
                start_date = end_date - timedelta(days=180)
            elif period == '1y':
                start_date = end_date - timedelta(days=365)
            else:
                start_date = end_date - timedelta(days=30)

            stock_id = self.get_stock_id(symbol)
            if not stock_id:
                return None

            with self.get_connection() as conn:
                cursor = conn.cursor()
                # Get the earliest price in the period and the latest price
                cursor.execute('''
                    SELECT
                        (SELECT close_price FROM stock_price_history
                         WHERE stock_id = ? AND date >= ? ORDER BY date ASC LIMIT 1) as start_price,
                        (SELECT close_price FROM stock_price_history
                         WHERE stock_id = ? ORDER BY date DESC LIMIT 1) as end_price
                ''', (stock_id, start_date.strftime('%Y-%m-%d'), stock_id))
                row = cursor.fetchone()
                if row and row['start_price'] and row['end_price'] and row['start_price'] > 0:
                    return ((row['end_price'] - row['start_price']) / row['start_price']) * 100
                return None
        except Exception as e:
            self.logger.error(f"Error calculating period change for {symbol}: {e}")
            return None

    def get_bulk_stock_period_changes(self, symbols: List[str], period: str = '1mo') -> Dict[str, float]:
        """Calculate percentage change over a period for multiple stocks efficiently.

        Note: `symbols` is accepted for call-site compatibility but unused -
        this has always computed changes for every cached stock, not just
        the symbols passed in (preserved as-is from the original implementation).
        """
        try:
            return self._stock_cache.get_bulk_period_changes(period)
        except Exception as e:
            self.logger.error(f"Error calculating bulk period changes: {e}")
            return {}

    def get_all_securities_with_data(self) -> List[Dict]:
        """Get all securities with their latest price and market cap data.

        Returns list of dicts with keys:
            symbol, name, sector, security_type, is_sp500,
            price, prev_close, change, change_percent, market_cap, pe_ratio, last_updated
        """
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                # Get latest prices for each stock (two most recent dates)
                cursor.execute('''
                    SELECT
                        ss.symbol,
                        ss.name,
                        ss.sector,
                        ss.security_type,
                        MAX(ss.is_sp500) as is_sp500,
                        ss.updated_at,
                        latest_price.close_price as price,
                        latest_price.date as price_date,
                        latest_mcap.market_cap,
                        latest_metrics.pe_ratio,
                        latest_metrics.current_price as metrics_price
                    FROM stock_securities ss
                    LEFT JOIN stock_cache sc ON ss.symbol = sc.symbol
                    LEFT JOIN (
                        SELECT sph.stock_id, sph.close_price, sph.date
                        FROM stock_price_history sph
                        INNER JOIN (
                            SELECT stock_id, MAX(date) as max_date
                            FROM stock_price_history
                            GROUP BY stock_id
                        ) latest ON sph.stock_id = latest.stock_id AND sph.date = latest.max_date
                    ) latest_price ON sc.id = latest_price.stock_id
                    LEFT JOIN (
                        SELECT smh.stock_id, smh.market_cap
                        FROM stock_market_cap_history smh
                        INNER JOIN (
                            SELECT stock_id, MAX(date) as max_date
                            FROM stock_market_cap_history
                            GROUP BY stock_id
                        ) latest ON smh.stock_id = latest.stock_id AND smh.date = latest.max_date
                    ) latest_mcap ON sc.id = latest_mcap.stock_id
                    LEFT JOIN (
                        SELECT sdm.stock_id, sdm.pe_ratio, sdm.current_price
                        FROM stock_daily_metrics sdm
                        INNER JOIN (
                            SELECT stock_id, MAX(date) as max_date
                            FROM stock_daily_metrics
                            GROUP BY stock_id
                        ) latest ON sdm.stock_id = latest.stock_id AND sdm.date = latest.max_date
                    ) latest_metrics ON sc.id = latest_metrics.stock_id
                    GROUP BY ss.symbol
                    ORDER BY ss.symbol
                ''')
                rows = cursor.fetchall()

                # Build symbol to stock_id mapping for prev close lookup
                symbol_to_stock_id = {}
                cursor.execute('SELECT id, symbol FROM stock_cache')
                for r in cursor.fetchall():
                    symbol_to_stock_id[r['symbol']] = r['id']

                # Get previous close for each stock (second most recent date)
                prev_closes = {}
                cursor.execute('''
                    SELECT sc.symbol, sph.close_price
                    FROM stock_price_history sph
                    JOIN stock_cache sc ON sph.stock_id = sc.id
                    WHERE (sph.stock_id, sph.date) IN (
                        SELECT stock_id, MAX(date)
                        FROM stock_price_history
                        WHERE date < (
                            SELECT MAX(date) FROM stock_price_history sph2
                            WHERE sph2.stock_id = stock_price_history.stock_id
                        )
                        GROUP BY stock_id
                    )
                ''')
                for r in cursor.fetchall():
                    prev_closes[r['symbol']] = r['close_price']

                result = []
                for row in rows:
                    price = row['price'] or row['metrics_price']
                    prev_close = prev_closes.get(row['symbol'])
                    change = None
                    change_percent = None
                    if price and prev_close and prev_close > 0:
                        change = price - prev_close
                        change_percent = (change / prev_close) * 100

                    result.append({
                        'symbol': row['symbol'],
                        'name': row['name'],
                        'sector': row['sector'],
                        'security_type': row['security_type'],
                        'is_sp500': bool(row['is_sp500']),
                        'price': price,
                        'change': change,
                        'change_percent': change_percent,
                        'market_cap': row['market_cap'],
                        'pe_ratio': row['pe_ratio'],
                        'last_updated': row['price_date'] or row['updated_at'],
                    })
                return result
        except Exception as e:
            self.logger.error(f"Error getting all securities with data: {e}")
            return []

    def get_stocks_needing_price_update(self, symbols: List[str], today_str: str = None) -> Dict[str, Optional[str]]:
        """Return symbols that need price updates.

        Returns dict of {symbol: last_date} where last_date is None if no history exists.
        """
        if today_str is None:
            today_str = datetime.now().strftime('%Y-%m-%d')
        needs: Dict[str, Optional[str]] = {}
        for symbol in symbols:
            last_date = self.get_stock_price_history_last_date(symbol)
            if last_date is None:
                needs[symbol] = None
            elif last_date < today_str:
                needs[symbol] = last_date
        return needs

    def get_bulk_stock_price_history(self, symbols: List[str]) -> Dict[str, Dict[str, float]]:
        """Get price history for multiple symbols."""
        result = {}
        for symbol in symbols:
            prices = self.get_stock_price_history(symbol)
            if prices:
                result[symbol] = prices
        return result

    def get_bulk_market_caps(self) -> Dict[str, float]:
        """Get most recent market cap for all stocks."""
        try:
            return self._stock_cache.get_bulk_latest_market_caps()
        except Exception as e:
            self.logger.error(f"Error getting bulk market caps: {e}")
            return {}

    def get_all_cached_stocks(self, include_closed: bool = False) -> List[Dict]:
        """Get all cached stocks."""
        try:
            return self._stock_cache.get_all_cached(include_closed)
        except Exception as e:
            self.logger.error(f"Error getting cached stocks: {e}")
            return []

    def calculate_stock_technicals(self, symbol: str, as_of_date: str = None) -> Dict:
        """Calculate technical indicators for a stock based on price history.

        Args:
            symbol: Stock symbol
            as_of_date: Date to calculate as of (default: today)

        Returns:
            Dict with sma_50, sma_200, rsi_14, avg_volume_10d
        """
        try:
            prices_dict = self.get_stock_price_history(symbol)
            if not prices_dict:
                return {}

            result = self._stock_cache.calculate_base_technicals(prices_dict, as_of_date)

            # Get volume data for avg_volume_10d (stock-only - crypto technicals don't include this)
            stock_id = self.get_stock_id(symbol)
            if stock_id:
                with self.get_connection() as conn:
                    cursor = conn.cursor()
                    query = '''
                        SELECT volume FROM stock_price_history
                        WHERE stock_id = ? AND volume IS NOT NULL
                        ORDER BY date DESC LIMIT 10
                    '''
                    cursor.execute(query, (stock_id,))
                    volumes = [row[0] for row in cursor.fetchall() if row[0]]
                    if volumes:
                        result['avg_volume_10d'] = int(sum(volumes) / len(volumes))

            return result
        except Exception as e:
            self.logger.error(f"Error calculating stock technicals: {e}")
            return {}

    def update_stock_technicals(self, symbol: str, date: str = None) -> bool:
        """Calculate and update technical indicators for a stock's daily metrics.

        Args:
            symbol: Stock symbol
            date: Date to update (default: today)

        Returns:
            True if successful
        """
        if date is None:
            date = datetime.now().strftime('%Y-%m-%d')

        try:
            technicals = self.calculate_stock_technicals(symbol, date)
            if not technicals:
                return False

            # Get existing metrics or create new
            metrics = self.get_stock_daily_metrics(symbol, date) or {}
            metrics.update(technicals)

            return self.save_stock_daily_metrics(symbol, date, metrics)
        except Exception as e:
            self.logger.error(f"Error updating stock technicals: {e}")
            return False
