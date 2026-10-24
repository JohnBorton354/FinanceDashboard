"""
Stock Holdings Repository
CRUD for stock_holdings and stock_transactions (buy/sell portfolio tracking).
Not to be confused with the stock price cache (see stock_price_cache.py).
"""

import pandas as pd
from typing import Dict, Optional


class StockHoldingsMixin:

    def add_stock_holding(self, symbol: str, shares: float, purchase_price: float = 0,
                          purchase_date: str = None, notes: str = None,
                          portfolio_id: int = None) -> Optional[int]:
        """Add a new stock holding"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO stock_holdings (symbol, shares, purchase_price, purchase_date, notes, portfolio_id)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (symbol.upper(), shares, purchase_price, purchase_date, notes, portfolio_id))
                return cursor.lastrowid
        except Exception as e:
            self.logger.error(f"Error adding stock holding: {e}")
            return None

    def update_stock_holding(self, holding_id: int, symbol: str = None, shares: float = None,
                             purchase_price: float = None, purchase_date: str = None,
                             notes: str = None) -> bool:
        """Update an existing stock holding"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                updates = []
                values = []
                if symbol is not None:
                    updates.append("symbol = ?")
                    values.append(symbol.upper())
                if shares is not None:
                    updates.append("shares = ?")
                    values.append(shares)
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
                        UPDATE stock_holdings SET {", ".join(updates)} WHERE id = ?
                    ''', values)
                    return True
                return False
        except Exception as e:
            self.logger.error(f"Error updating stock holding: {e}")
            return False

    def delete_stock_holding(self, holding_id: int) -> bool:
        """Delete a stock holding"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM stock_holdings WHERE id = ?', (holding_id,))
                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error deleting stock holding: {e}")
            return False

    def get_stock_holdings_df(self, portfolio_id: int = None) -> pd.DataFrame:
        """Get stock holdings as DataFrame, optionally filtered by portfolio"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                if portfolio_id is not None:
                    df = pd.read_sql_query(
                        '''SELECT sh.*, p.name as portfolio_name
                           FROM stock_holdings sh
                           LEFT JOIN portfolios p ON sh.portfolio_id = p.id
                           WHERE sh.portfolio_id = ?
                           ORDER BY sh.symbol''',
                        conn, params=(portfolio_id,)
                    )
                else:
                    df = pd.read_sql_query(
                        '''SELECT sh.*, p.name as portfolio_name
                           FROM stock_holdings sh
                           LEFT JOIN portfolios p ON sh.portfolio_id = p.id
                           ORDER BY sh.symbol''',
                        conn
                    )
                return df
        except Exception as e:
            self.logger.error(f"Error getting stock holdings: {e}")
            return pd.DataFrame()

    def get_stock_holding(self, holding_id: int) -> Optional[Dict]:
        """Get a single stock holding by ID"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT * FROM stock_holdings WHERE id = ?', (holding_id,))
                row = cursor.fetchone()
                if row:
                    return dict(row)
                return None
        except Exception as e:
            self.logger.error(f"Error getting stock holding: {e}")
            return None

    def add_stock_transaction(self, holding_id: int, symbol: str, transaction_type: str,
                               shares: float, price_per_share: float, transaction_date: str,
                               portfolio_id: int = None, notes: str = None) -> Optional[int]:
        """Record a stock buy or sell transaction"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO stock_transactions
                        (holding_id, symbol, transaction_type, shares, price_per_share,
                         transaction_date, portfolio_id, notes)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (holding_id, symbol.upper(), transaction_type, shares,
                      price_per_share, transaction_date, portfolio_id, notes))
                return cursor.lastrowid
        except Exception as e:
            self.logger.error(f"Error adding stock transaction: {e}")
            return None

    def get_stock_transactions(self, symbol: str = None, portfolio_id: int = None,
                                transaction_type: str = None) -> pd.DataFrame:
        """Get stock transactions, optionally filtered"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                conditions = []
                params = []
                if symbol:
                    conditions.append("symbol = ?")
                    params.append(symbol.upper())
                if portfolio_id is not None:
                    conditions.append("portfolio_id = ?")
                    params.append(portfolio_id)
                if transaction_type:
                    conditions.append("transaction_type = ?")
                    params.append(transaction_type)
                where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
                df = pd.read_sql_query(
                    f"SELECT * FROM stock_transactions {where} ORDER BY transaction_date",
                    conn, params=params
                )
                return df
        except Exception as e:
            self.logger.error(f"Error getting stock transactions: {e}")
            return pd.DataFrame()

    def get_all_stock_transactions(self, portfolio_id: int = None) -> pd.DataFrame:
        """Get all stock transactions with portfolio names for export"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                if portfolio_id is None:
                    # All transactions
                    query = '''
                        SELECT st.*, p.name as portfolio_name
                        FROM stock_transactions st
                        LEFT JOIN portfolios p ON st.portfolio_id = p.id
                        ORDER BY st.transaction_date DESC
                    '''
                    return pd.read_sql_query(query, conn)
                elif portfolio_id == -1:
                    # Unassigned only
                    query = '''
                        SELECT st.*, NULL as portfolio_name
                        FROM stock_transactions st
                        WHERE st.portfolio_id IS NULL
                        ORDER BY st.transaction_date DESC
                    '''
                    return pd.read_sql_query(query, conn)
                else:
                    # Specific portfolio
                    query = '''
                        SELECT st.*, p.name as portfolio_name
                        FROM stock_transactions st
                        LEFT JOIN portfolios p ON st.portfolio_id = p.id
                        WHERE st.portfolio_id = ?
                        ORDER BY st.transaction_date DESC
                    '''
                    return pd.read_sql_query(query, conn, params=[portfolio_id])
        except Exception as e:
            self.logger.error(f"Error getting all stock transactions: {e}")
            return pd.DataFrame()

    def sell_stock_holding(self, holding_id: int, shares_to_sell: float,
                            price_per_share: float, sell_date: str) -> bool:
        """Sell shares from a holding and add proceeds to portfolio cash"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT * FROM stock_holdings WHERE id = ?', (holding_id,))
                row = cursor.fetchone()
                if not row:
                    return False
                holding = dict(row)
                current_shares = holding['shares']
                portfolio_id = holding['portfolio_id']
                symbol = holding['symbol']

                if shares_to_sell > current_shares + 1e-9:
                    return False

                proceeds = shares_to_sell * price_per_share

                cursor.execute('''
                    INSERT INTO stock_transactions
                        (holding_id, symbol, transaction_type, shares, price_per_share,
                         transaction_date, portfolio_id)
                    VALUES (?, ?, 'sell', ?, ?, ?, ?)
                ''', (holding_id, symbol, shares_to_sell, price_per_share, sell_date, portfolio_id))

                remaining = current_shares - shares_to_sell
                if remaining < 1e-9:
                    cursor.execute('DELETE FROM stock_holdings WHERE id = ?', (holding_id,))
                else:
                    cursor.execute('''
                        UPDATE stock_holdings SET shares = ?, updated_at = CURRENT_TIMESTAMP
                        WHERE id = ?
                    ''', (remaining, holding_id))

                if portfolio_id:
                    cursor.execute('''
                        UPDATE portfolios
                        SET cash_balance = COALESCE(cash_balance, 0) + ?,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE id = ?
                    ''', (proceeds, portfolio_id))
                return True
        except Exception as e:
            self.logger.error(f"Error selling stock holding: {e}")
            return False

    def get_portfolio_cash(self, portfolio_id: int) -> float:
        """Get the cash balance of a portfolio"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT cash_balance FROM portfolios WHERE id = ?', (portfolio_id,))
                row = cursor.fetchone()
                return float(row[0] or 0) if row else 0.0
        except Exception as e:
            self.logger.error(f"Error getting portfolio cash: {e}")
            return 0.0
