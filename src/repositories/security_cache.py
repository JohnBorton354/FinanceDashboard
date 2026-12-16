"""
Security Cache
Generic, config-driven engine shared by the stock and crypto price caches.

Price history, market-cap history, entity get-or-create/close/reopen, and
bulk period-change math are structurally identical between stock and crypto
(confirmed against database_schema.py - only the FK column name and entity
key column differ). Those are implemented once here.

Daily metrics (stock_daily_metrics vs crypto_daily_metrics) and the "all
securities/crypto with data" listing queries are NOT unified here - they
have genuinely different columns, joins, filters and alias-fallback logic
per asset type, so they stay hand-written in stock_price_cache.py /
crypto_price_cache.py to avoid flattening real behavioral differences into
a lossy generic method.

Not a DataManager mixin - instantiated once per asset type and held as an
attribute by StockPriceCacheMixin / CryptoPriceCacheMixin, which expose the
actual DataManager-facing method names as thin delegations.
"""

from typing import Dict, List, Optional

from technical_indicators import calculate_sma, calculate_rsi, calculate_avg_volume


class SecurityCache:

    def __init__(self, owner, entity_table: str, id_column: str, key_column: str,
                 price_table: str, market_cap_table: str):
        """
        owner: the DataManager instance (provides get_connection())
        entity_table: 'stock_cache' / 'crypto_cache'
        id_column: FK column name used in child tables ('stock_id' / 'crypto_id')
        key_column: natural key column on entity_table ('symbol' / 'coin_id')
        price_table: 'stock_price_history' / 'crypto_price_history'
        market_cap_table: 'stock_market_cap_history' / 'crypto_market_cap_history'
        """
        self.owner = owner
        self.entity_table = entity_table
        self.id_column = id_column
        self.key_column = key_column
        self.price_table = price_table
        self.market_cap_table = market_cap_table

    def get_connection(self):
        return self.owner.get_connection()

    def get_or_create(self, key_value: str, update_fields: Dict = None,
                       insert_fields: Dict = None) -> Optional[int]:
        """Get existing entity ID or create new entry.

        update_fields: applied (only truthy values) when the row already exists.
        insert_fields: used verbatim (including None values) when inserting a new
        row. Defaults to update_fields when not given separately - stock's
        get_or_create_stock uses the same values for both; crypto's
        get_or_create_crypto needs a defaulted symbol on insert only, so it
        passes the two separately.
        """
        update_fields = update_fields or {}
        insert_fields = insert_fields if insert_fields is not None else update_fields
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(f'SELECT id FROM {self.entity_table} WHERE {self.key_column} = ?', (key_value,))
            row = cursor.fetchone()
            if row:
                updates, values = [], []
                for col, val in update_fields.items():
                    if val:
                        updates.append(f"{col} = ?")
                        values.append(val)
                if updates:
                    values.append(key_value)
                    cursor.execute(f'''
                        UPDATE {self.entity_table} SET {", ".join(updates)} WHERE {self.key_column} = ?
                    ''', values)
                return row[0]
            else:
                columns = [self.key_column] + list(insert_fields.keys())
                values = [key_value] + list(insert_fields.values())
                placeholders = ','.join(['?' for _ in columns])
                cursor.execute(f'''
                    INSERT INTO {self.entity_table} ({", ".join(columns)})
                    VALUES ({placeholders})
                ''', values)
                return cursor.lastrowid

    def get_id(self, key_value: str) -> Optional[int]:
        """Get entity ID by key, returns None if not found."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(f'SELECT id FROM {self.entity_table} WHERE {self.key_column} = ?', (key_value,))
            row = cursor.fetchone()
            return row[0] if row else None

    def close(self, key_value: str) -> bool:
        """Mark an entity as closed (no longer tracked)."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(f'''
                UPDATE {self.entity_table} SET closed_at = CURRENT_TIMESTAMP WHERE {self.key_column} = ?
            ''', (key_value,))
            return cursor.rowcount > 0

    def reopen(self, key_value: str) -> bool:
        """Reopen a previously closed entity."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(f'''
                UPDATE {self.entity_table} SET closed_at = NULL WHERE {self.key_column} = ?
            ''', (key_value,))
            return cursor.rowcount > 0

    def save_price(self, entity_id: int, date: str, close_price: float,
                   extra_columns: Dict = None) -> bool:
        """Save a single price point given an already-resolved entity_id."""
        extra_columns = extra_columns or {}
        columns = [self.id_column, 'date', 'close_price'] + list(extra_columns.keys())
        values = [entity_id, date, close_price] + list(extra_columns.values())
        placeholders = ','.join(['?' for _ in columns])
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(f'''
                INSERT OR REPLACE INTO {self.price_table} ({", ".join(columns)})
                VALUES ({placeholders})
            ''', values)
            return True

    def save_prices_bulk(self, entity_id: int, prices: Dict[str, float]) -> bool:
        """Save multiple close-only price points. prices = {date: close_price}."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            for date, close_price in prices.items():
                cursor.execute(f'''
                    INSERT OR REPLACE INTO {self.price_table}
                    ({self.id_column}, date, close_price)
                    VALUES (?, ?, ?)
                ''', (entity_id, date, close_price))
            return True

    def get_price_history(self, entity_id: int, start_date: str = None,
                           end_date: str = None) -> Dict[str, float]:
        """Get price history given an already-resolved entity_id. Returns {date: close_price}."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            query = f'SELECT date, close_price FROM {self.price_table} WHERE {self.id_column} = ?'
            params = [entity_id]
            if start_date:
                query += ' AND date >= ?'
                params.append(start_date)
            if end_date:
                query += ' AND date <= ?'
                params.append(end_date)
            query += ' ORDER BY date'
            cursor.execute(query, params)
            return {row[0]: row[1] for row in cursor.fetchall()}

    def get_price_history_last_date(self, entity_id: int) -> Optional[str]:
        """Get the most recent date in price history given an already-resolved entity_id."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(f'''
                SELECT MAX(date) FROM {self.price_table} WHERE {self.id_column} = ?
            ''', (entity_id,))
            row = cursor.fetchone()
            return row[0] if row and row[0] else None

    def save_market_cap(self, entity_id: int, date: str, market_cap: float) -> bool:
        """Save market cap given an already-resolved entity_id."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(f'''
                INSERT OR REPLACE INTO {self.market_cap_table}
                ({self.id_column}, date, market_cap)
                VALUES (?, ?, ?)
            ''', (entity_id, date, market_cap))
            return True

    def get_market_cap_history(self, entity_id: int, start_date: str = None,
                                end_date: str = None) -> Dict[str, float]:
        """Get market cap history given an already-resolved entity_id. Returns {date: market_cap}."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            query = f'SELECT date, market_cap FROM {self.market_cap_table} WHERE {self.id_column} = ?'
            params = [entity_id]
            if start_date:
                query += ' AND date >= ?'
                params.append(start_date)
            if end_date:
                query += ' AND date <= ?'
                params.append(end_date)
            query += ' ORDER BY date'
            cursor.execute(query, params)
            return {row[0]: row[1] for row in cursor.fetchall()}

    def get_bulk_period_changes(self, period: str, end_date=None) -> Dict[str, float]:
        """Calculate percentage change over a period for all entities, keyed by natural key.

        end_date: optional datetime to use as the period end (crypto uses the
        latest date in the DB; stock uses "now" - callers resolve this).
        """
        from datetime import datetime, timedelta

        if end_date is None:
            end_date = datetime.now()

        period_days = {
            '1d': 1, '5d': 7, '1w': 7, '1mo': 30, '3mo': 90,
            '6mo': 180, '1y': 365, '2y': 730, '5y': 1825,
        }
        # 'all' means from inception - no lower bound needed, every row in
        # the price table already satisfies date >= this sentinel.
        if period == 'all':
            start_str = '0001-01-01'
        else:
            start_date = end_date - timedelta(days=period_days.get(period, 30))
            start_str = start_date.strftime('%Y-%m-%d')

        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(f'''
                SELECT
                    e.{self.key_column} as key_value,
                    start_prices.close_price as start_price,
                    end_prices.close_price as end_price
                FROM {self.entity_table} e
                LEFT JOIN (
                    SELECT ph.{self.id_column} as entity_id, ph.close_price
                    FROM {self.price_table} ph
                    INNER JOIN (
                        SELECT {self.id_column}, MIN(date) as min_date
                        FROM {self.price_table}
                        WHERE date >= ?
                        GROUP BY {self.id_column}
                    ) first_in_period ON ph.{self.id_column} = first_in_period.{self.id_column}
                                      AND ph.date = first_in_period.min_date
                ) start_prices ON e.id = start_prices.entity_id
                LEFT JOIN (
                    SELECT ph.{self.id_column} as entity_id, ph.close_price
                    FROM {self.price_table} ph
                    INNER JOIN (
                        SELECT {self.id_column}, MAX(date) as max_date
                        FROM {self.price_table}
                        GROUP BY {self.id_column}
                    ) latest ON ph.{self.id_column} = latest.{self.id_column}
                             AND ph.date = latest.max_date
                ) end_prices ON e.id = end_prices.entity_id
            ''', (start_str,))

            results = {}
            for row in cursor.fetchall():
                if row['start_price'] and row['end_price'] and row['start_price'] > 0:
                    change = ((row['end_price'] - row['start_price']) / row['start_price']) * 100
                    results[row['key_value']] = change
            return results

    def get_needing_price_update(self, key_values: List[str], today_str: str = None) -> Dict[str, Optional[str]]:
        """Return keys that need price updates. {key: last_date}, last_date None if no history."""
        from datetime import datetime

        if today_str is None:
            today_str = datetime.now().strftime('%Y-%m-%d')
        needs: Dict[str, Optional[str]] = {}
        for key_value in key_values:
            entity_id = self.get_id(key_value)
            last_date = self.get_price_history_last_date(entity_id) if entity_id else None
            if last_date is None:
                needs[key_value] = None
            elif last_date < today_str:
                needs[key_value] = last_date
        return needs

    def get_bulk_latest_market_caps(self) -> Dict[str, float]:
        """Get most recent market cap for all entities, keyed by natural key."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(f'''
                SELECT e.{self.key_column}, mh.market_cap
                FROM {self.entity_table} e
                INNER JOIN (
                    SELECT {self.id_column}, market_cap, MAX(date) as max_date
                    FROM {self.market_cap_table}
                    GROUP BY {self.id_column}
                ) mh ON e.id = mh.{self.id_column}
            ''')
            return {row[0]: row[1] for row in cursor.fetchall()}

    def get_all_cached(self, include_closed: bool = False) -> List[Dict]:
        """Get all entity rows."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            if include_closed:
                cursor.execute(f'SELECT * FROM {self.entity_table} ORDER BY {self.key_column}')
            else:
                cursor.execute(f'SELECT * FROM {self.entity_table} WHERE closed_at IS NULL ORDER BY {self.key_column}')
            return [dict(row) for row in cursor.fetchall()]

    def calculate_base_technicals(self, price_history: Dict[str, float],
                                   as_of_date: str = None) -> Dict:
        """Calculate SMA/RSI from a price history dict already fetched by the caller.

        Returns dict with sma_50, sma_200, rsi_14 (shared across stock/crypto;
        stock additionally layers on avg_volume_10d - see StockPriceCacheMixin).
        """
        if not price_history:
            return {}

        sorted_dates = sorted(price_history.keys())
        if as_of_date:
            sorted_dates = [d for d in sorted_dates if d <= as_of_date]

        prices = [price_history[d] for d in sorted_dates]

        return {
            'sma_50': calculate_sma(prices, 50),
            'sma_200': calculate_sma(prices, 200),
            'rsi_14': calculate_rsi(prices, 14),
        }
