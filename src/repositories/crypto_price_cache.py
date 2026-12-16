"""
Crypto Price Cache Repository
Thin delegations to the shared SecurityCache engine (see security_cache.py)
for everything structurally identical to the stock cache, plus crypto-only
logic that doesn't generalize: daily metrics (different columns + alias
fallback than stock's) and the "all crypto with data" listing (different
joins/filters/ordering than stock's).
"""

from datetime import datetime
from typing import Dict, List, Optional

from repositories.security_cache import SecurityCache


class CryptoPriceCacheMixin:

    @property
    def _crypto_cache(self) -> SecurityCache:
        if not hasattr(self, '_crypto_cache_instance'):
            self._crypto_cache_instance = SecurityCache(
                self,
                entity_table='crypto_cache',
                id_column='crypto_id',
                key_column='coin_id',
                price_table='crypto_price_history',
                market_cap_table='crypto_market_cap_history',
            )
        return self._crypto_cache_instance

    def get_or_create_crypto(self, coin_id: str, symbol: str = None,
                              name: str = None) -> Optional[int]:
        """Get existing crypto ID or create new entry. Returns crypto_id."""
        self.logger.debug(f"get_or_create_crypto: {coin_id}")
        try:
            # symbol is NOT NULL on crypto_cache - only defaulted to coin_id on
            # insert, never forced onto an existing row the caller didn't ask to update.
            update_fields = {'symbol': symbol.upper() if symbol else None, 'name': name}
            insert_fields = {'symbol': symbol.upper() if symbol else coin_id.upper(), 'name': name}
            return self._crypto_cache.get_or_create(coin_id.lower(), update_fields, insert_fields)
        except Exception as e:
            self.logger.error(f"Error in get_or_create_crypto: {e}")
            return None

    def get_crypto_id(self, coin_id: str) -> Optional[int]:
        """Get crypto ID by coin_id, returns None if not found."""
        try:
            return self._crypto_cache.get_id(coin_id.lower())
        except Exception as e:
            self.logger.error(f"Error getting crypto ID: {e}")
            return None

    def close_crypto(self, coin_id: str) -> bool:
        """Mark a crypto as closed (no longer tracked)."""
        self.logger.debug(f"close_crypto: {coin_id}")
        try:
            return self._crypto_cache.close(coin_id.lower())
        except Exception as e:
            self.logger.error(f"Error closing crypto: {e}")
            return False

    def save_crypto_price(self, coin_id: str, date: str, close_price: float,
                          volume: float = None) -> bool:
        """Save a single price point for a crypto."""
        try:
            crypto_id = self.get_or_create_crypto(coin_id)
            if not crypto_id:
                return False
            return self._crypto_cache.save_price(crypto_id, date, close_price, {'volume': volume})
        except Exception as e:
            self.logger.error(f"Error saving crypto price: {e}")
            return False

    def save_crypto_prices_bulk(self, coin_id: str, prices: Dict[str, float]) -> bool:
        """Save multiple price points for a crypto. prices = {date: close_price}."""
        try:
            crypto_id = self.get_or_create_crypto(coin_id)
            if not crypto_id:
                return False
            return self._crypto_cache.save_prices_bulk(crypto_id, prices)
        except Exception as e:
            self.logger.error(f"Error saving bulk crypto prices: {e}")
            return False

    def get_crypto_price_history(self, coin_id: str, start_date: str = None,
                                  end_date: str = None) -> Dict[str, float]:
        """Get price history for a crypto. Returns {date: close_price}."""
        try:
            crypto_id = self.get_crypto_id(coin_id)
            if not crypto_id:
                return {}
            return self._crypto_cache.get_price_history(crypto_id, start_date, end_date)
        except Exception as e:
            self.logger.error(f"Error getting crypto price history: {e}")
            return {}

    def get_crypto_price_history_last_date(self, coin_id: str) -> Optional[str]:
        """Get the most recent date in price history for a crypto."""
        try:
            crypto_id = self.get_crypto_id(coin_id)
            if not crypto_id:
                return None
            return self._crypto_cache.get_price_history_last_date(crypto_id)
        except Exception as e:
            self.logger.error(f"Error getting last crypto price date: {e}")
            return None

    def save_crypto_market_cap(self, coin_id: str, date: str, market_cap: float) -> bool:
        """Save market cap for a crypto on a specific date."""
        try:
            crypto_id = self.get_or_create_crypto(coin_id)
            if not crypto_id:
                return False
            return self._crypto_cache.save_market_cap(crypto_id, date, market_cap)
        except Exception as e:
            self.logger.error(f"Error saving crypto market cap: {e}")
            return False

    def get_crypto_market_cap_history(self, coin_id: str, start_date: str = None,
                                       end_date: str = None) -> Dict[str, float]:
        """Get market cap history. Returns {date: market_cap}."""
        try:
            crypto_id = self.get_crypto_id(coin_id)
            if not crypto_id:
                return {}
            return self._crypto_cache.get_market_cap_history(crypto_id, start_date, end_date)
        except Exception as e:
            self.logger.error(f"Error getting crypto market cap history: {e}")
            return {}

    def save_crypto_daily_metrics(self, coin_id: str, date: str, metrics: Dict) -> bool:
        """Save daily metrics for a crypto."""
        try:
            crypto_id = self.get_or_create_crypto(coin_id)
            if not crypto_id:
                return False
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR REPLACE INTO crypto_daily_metrics
                    (crypto_id, date, circulating_supply, total_supply, max_supply,
                     market_cap_rank, fully_diluted_valuation, ath, ath_change_percent,
                     atl, atl_change_percent, price_change_24h_pct, price_change_7d_pct,
                     price_change_30d_pct, sma_50, sma_200, rsi_14, volume_24h)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    crypto_id, date,
                    metrics.get('circulating_supply'),
                    metrics.get('total_supply'),
                    metrics.get('max_supply'),
                    metrics.get('market_cap_rank'),
                    metrics.get('fully_diluted_valuation'),
                    metrics.get('ath'),
                    metrics.get('ath_change_percent'),
                    metrics.get('atl'),
                    metrics.get('atl_change_percent'),
                    metrics.get('price_change_24h_pct') or metrics.get('price_change_percentage_24h'),
                    metrics.get('price_change_7d_pct') or metrics.get('price_change_percentage_7d'),
                    metrics.get('price_change_30d_pct') or metrics.get('price_change_percentage_30d'),
                    metrics.get('sma_50'),
                    metrics.get('sma_200'),
                    metrics.get('rsi_14'),
                    metrics.get('volume_24h') or metrics.get('total_volume')
                ))
                return True
        except Exception as e:
            self.logger.error(f"Error saving crypto daily metrics: {e}")
            return False

    def get_crypto_daily_metrics(self, coin_id: str, date: str = None) -> Optional[Dict]:
        """Get daily metrics for a crypto. If date is None, returns most recent."""
        try:
            crypto_id = self.get_crypto_id(coin_id)
            if not crypto_id:
                return None
            with self.get_connection() as conn:
                cursor = conn.cursor()
                if date:
                    cursor.execute('''
                        SELECT * FROM crypto_daily_metrics WHERE crypto_id = ? AND date = ?
                    ''', (crypto_id, date))
                else:
                    cursor.execute('''
                        SELECT * FROM crypto_daily_metrics WHERE crypto_id = ?
                        ORDER BY date DESC LIMIT 1
                    ''', (crypto_id,))
                row = cursor.fetchone()
                return dict(row) if row else None
        except Exception as e:
            self.logger.error(f"Error getting crypto daily metrics: {e}")
            return None

    def get_all_crypto_with_data(self) -> List[Dict]:
        """Get all cryptocurrencies with their latest price and market cap data.

        Returns list of dicts with keys:
            coin_id, symbol, name, price, change, change_percent, market_cap, last_updated
        """
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT
                        cc.coin_id,
                        cc.symbol,
                        cc.name,
                        cc.created_at,
                        latest_price.close_price as price,
                        latest_price.date as price_date,
                        latest_mcap.market_cap
                    FROM crypto_cache cc
                    LEFT JOIN (
                        SELECT cph.crypto_id, cph.close_price, cph.date
                        FROM crypto_price_history cph
                        INNER JOIN (
                            SELECT crypto_id, MAX(date) as max_date
                            FROM crypto_price_history
                            GROUP BY crypto_id
                        ) latest ON cph.crypto_id = latest.crypto_id AND cph.date = latest.max_date
                    ) latest_price ON cc.id = latest_price.crypto_id
                    LEFT JOIN (
                        SELECT cmh.crypto_id, cmh.market_cap
                        FROM crypto_market_cap_history cmh
                        INNER JOIN (
                            SELECT crypto_id, MAX(date) as max_date
                            FROM crypto_market_cap_history
                            GROUP BY crypto_id
                        ) latest ON cmh.crypto_id = latest.crypto_id AND cmh.date = latest.max_date
                    ) latest_mcap ON cc.id = latest_mcap.crypto_id
                    WHERE cc.closed_at IS NULL
                    ORDER BY latest_mcap.market_cap DESC NULLS LAST
                ''')
                rows = cursor.fetchall()

                # Get previous close for each crypto
                prev_closes = {}
                cursor.execute('''
                    SELECT cc.coin_id, cph.close_price
                    FROM crypto_price_history cph
                    JOIN crypto_cache cc ON cph.crypto_id = cc.id
                    WHERE (cph.crypto_id, cph.date) IN (
                        SELECT crypto_id, MAX(date)
                        FROM crypto_price_history
                        WHERE date < (
                            SELECT MAX(date) FROM crypto_price_history cph2
                            WHERE cph2.crypto_id = crypto_price_history.crypto_id
                        )
                        GROUP BY crypto_id
                    )
                ''')
                for r in cursor.fetchall():
                    prev_closes[r['coin_id']] = r['close_price']

                result = []
                for row in rows:
                    price = row['price']
                    prev_close = prev_closes.get(row['coin_id'])
                    change = None
                    change_percent = None
                    if price and prev_close and prev_close > 0:
                        change = price - prev_close
                        change_percent = (change / prev_close) * 100

                    result.append({
                        'coin_id': row['coin_id'],
                        'symbol': row['symbol'],
                        'name': row['name'],
                        'price': price,
                        'change': change,
                        'change_percent': change_percent,
                        'market_cap': row['market_cap'],
                        'last_updated': row['price_date'] or row['created_at'],
                    })
                return result
        except Exception as e:
            self.logger.error(f"Error getting all crypto with data: {e}")
            return []

    def get_bulk_crypto_period_changes(self, period: str = '1mo') -> Dict[str, float]:
        """Calculate percentage change over a period for all crypto efficiently."""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                # Get the latest date in the database to use as end_date
                cursor.execute('SELECT MAX(date) FROM crypto_price_history')
                max_date_row = cursor.fetchone()
                if not max_date_row or not max_date_row[0]:
                    return {}
                end_date = datetime.strptime(max_date_row[0], '%Y-%m-%d')

            return self._crypto_cache.get_bulk_period_changes(period, end_date=end_date)
        except Exception as e:
            self.logger.error(f"Error calculating bulk crypto period changes: {e}")
            return {}

    def get_cryptos_needing_price_update(self, coin_ids: List[str], today_str: str = None) -> Dict[str, Optional[str]]:
        """Return coin_ids that need price updates."""
        if today_str is None:
            today_str = datetime.now().strftime('%Y-%m-%d')
        needs: Dict[str, Optional[str]] = {}
        for coin_id in coin_ids:
            last_date = self.get_crypto_price_history_last_date(coin_id)
            if last_date is None:
                needs[coin_id] = None
            elif last_date < today_str:
                needs[coin_id] = last_date
        return needs

    def get_bulk_crypto_price_history(self, coin_ids: List[str]) -> Dict[str, Dict[str, float]]:
        """Get price history for multiple cryptos."""
        result = {}
        for coin_id in coin_ids:
            prices = self.get_crypto_price_history(coin_id)
            if prices:
                result[coin_id] = prices
        return result

    def get_bulk_crypto_market_caps(self) -> Dict[str, float]:
        """Get most recent market cap for all cryptos."""
        try:
            return self._crypto_cache.get_bulk_latest_market_caps()
        except Exception as e:
            self.logger.error(f"Error getting bulk crypto market caps: {e}")
            return {}

    def get_all_cached_cryptos(self, include_closed: bool = False) -> List[Dict]:
        """Get all cached cryptos."""
        try:
            return self._crypto_cache.get_all_cached(include_closed)
        except Exception as e:
            self.logger.error(f"Error getting cached cryptos: {e}")
            return []

    def calculate_crypto_technicals(self, coin_id: str, as_of_date: str = None) -> Dict:
        """Calculate technical indicators for a crypto based on price history.

        Args:
            coin_id: Crypto coin ID
            as_of_date: Date to calculate as of (default: today)

        Returns:
            Dict with sma_50, sma_200, rsi_14
        """
        try:
            prices_dict = self.get_crypto_price_history(coin_id)
            if not prices_dict:
                return {}
            return self._crypto_cache.calculate_base_technicals(prices_dict, as_of_date)
        except Exception as e:
            self.logger.error(f"Error calculating crypto technicals: {e}")
            return {}

    def update_crypto_technicals(self, coin_id: str, date: str = None) -> bool:
        """Calculate and update technical indicators for a crypto's daily metrics.

        Args:
            coin_id: Crypto coin ID
            date: Date to update (default: today)

        Returns:
            True if successful
        """
        if date is None:
            date = datetime.now().strftime('%Y-%m-%d')

        try:
            technicals = self.calculate_crypto_technicals(coin_id, date)
            if not technicals:
                return False

            # Get existing metrics or create new
            metrics = self.get_crypto_daily_metrics(coin_id, date) or {}
            metrics.update(technicals)

            return self.save_crypto_daily_metrics(coin_id, date, metrics)
        except Exception as e:
            self.logger.error(f"Error updating crypto technicals: {e}")
            return False
