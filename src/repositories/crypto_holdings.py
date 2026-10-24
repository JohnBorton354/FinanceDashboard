"""
Crypto Holdings Repository
CRUD for crypto_holdings (portfolio tracking).
Not to be confused with the crypto price cache (see crypto_price_cache.py).
"""

import pandas as pd
from typing import Dict, Optional


class CryptoHoldingsMixin:

    def add_crypto_holding(self, coin_id: str, symbol: str, amount: float,
                           purchase_price: float = 0, purchase_date: str = None,
                           notes: str = None, portfolio_id: int = None) -> Optional[int]:
        """Add a new cryptocurrency holding"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO crypto_holdings (coin_id, symbol, amount, purchase_price, purchase_date, notes, portfolio_id)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (coin_id.lower(), symbol.upper(), amount, purchase_price, purchase_date, notes, portfolio_id))
                return cursor.lastrowid
        except Exception as e:
            self.logger.error(f"Error adding crypto holding: {e}")
            return None

    def update_crypto_holding(self, holding_id: int, amount: float = None,
                              purchase_price: float = None, purchase_date: str = None,
                              notes: str = None) -> bool:
        """Update an existing crypto holding"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                updates = []
                values = []
                if amount is not None:
                    updates.append("amount = ?")
                    values.append(amount)
                if purchase_price is not None:
                    updates.append("purchase_price = ?")
                    values.append(purchase_price)
                if purchase_date is not None:
                    updates.append("purchase_date = ?")
                    values.append(purchase_date)
                if notes is not None:
                    updates.append("notes = ?")
                    values.append(notes)
                if updates:
                    updates.append("updated_at = CURRENT_TIMESTAMP")
                    values.append(holding_id)
                    cursor.execute(f'''
                        UPDATE crypto_holdings SET {", ".join(updates)} WHERE id = ?
                    ''', values)
                    return True
                return False
        except Exception as e:
            self.logger.error(f"Error updating crypto holding: {e}")
            return False

    def delete_crypto_holding(self, holding_id: int) -> bool:
        """Delete a crypto holding"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM crypto_holdings WHERE id = ?', (holding_id,))
                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error deleting crypto holding: {e}")
            return False

    def get_crypto_holdings_df(self, portfolio_id: int = None) -> pd.DataFrame:
        """Get crypto holdings as DataFrame, optionally filtered by portfolio"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                if portfolio_id is not None:
                    df = pd.read_sql_query(
                        '''SELECT ch.*, p.name as portfolio_name
                           FROM crypto_holdings ch
                           LEFT JOIN portfolios p ON ch.portfolio_id = p.id
                           WHERE ch.portfolio_id = ?
                           ORDER BY ch.symbol''',
                        conn, params=(portfolio_id,)
                    )
                else:
                    df = pd.read_sql_query(
                        '''SELECT ch.*, p.name as portfolio_name
                           FROM crypto_holdings ch
                           LEFT JOIN portfolios p ON ch.portfolio_id = p.id
                           ORDER BY ch.symbol''',
                        conn
                    )
                return df
        except Exception as e:
            self.logger.error(f"Error getting crypto holdings: {e}")
            return pd.DataFrame()

    def get_crypto_holding(self, holding_id: int) -> Optional[Dict]:
        """Get a single crypto holding by ID"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT * FROM crypto_holdings WHERE id = ?', (holding_id,))
                row = cursor.fetchone()
                if row:
                    return dict(row)
                return None
        except Exception as e:
            self.logger.error(f"Error getting crypto holding: {e}")
            return None

    def get_crypto_holdings_for_networth(self) -> pd.DataFrame:
        """Get all crypto holdings that count towards net worth (in portfolios with
        count_in_networth=1, or unassigned). Symmetric counterpart to
        StockHoldingsMixin's get_holdings_for_networth, added so crypto holdings
        are no longer invisible to portfolio-level net worth calculations."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                df = pd.read_sql_query('''
                    SELECT ch.*, p.name as portfolio_name, p.count_in_networth
                    FROM crypto_holdings ch
                    LEFT JOIN portfolios p ON ch.portfolio_id = p.id
                    WHERE ch.portfolio_id IS NULL OR p.count_in_networth = 1
                    ORDER BY ch.symbol
                ''', conn)
                return df
        except Exception as e:
            self.logger.error(f"Error getting crypto holdings for networth: {e}")
            return pd.DataFrame()
