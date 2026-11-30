"""
Portfolios Repository
CRUD for portfolios, plus stock-holding assignment/net-worth queries.

get_portfolio_holdings / assign_holding_to_portfolio / move_holdings_to_portfolio
are intentionally stock-only - their only callers are stock-specific UI
(stock_holdings_tab, stock_management_tab, portfolio_data_tab) that expects
stock-shaped columns (symbol/shares/purchase_price), and there's no crypto
"assign to portfolio" UI today.

delete_portfolio DOES cascade to crypto_holdings as well as stock_holdings -
previously it only touched stock_holdings, which left crypto_holdings rows
with a dangling portfolio_id FK after a portfolio was deleted.
"""

import pandas as pd
from typing import Dict, List, Optional


class PortfoliosMixin:

    def create_portfolio(self, name: str, description: str = None,
                         count_in_networth: bool = True, cash_balance: float = 0) -> Optional[int]:
        """Create a new portfolio"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO portfolios (name, description, count_in_networth, cash_balance)
                    VALUES (?, ?, ?, ?)
                ''', (name, description, 1 if count_in_networth else 0, cash_balance))
                return cursor.lastrowid
        except Exception as e:
            self.logger.error(f"Error creating portfolio: {e}")
            return None

    def update_portfolio(self, portfolio_id: int, name: str = None, description: str = None,
                        count_in_networth: bool = None, cash_balance: float = None) -> bool:
        """Update a portfolio"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                updates = []
                values = []
                if name is not None:
                    updates.append("name = ?")
                    values.append(name)
                if description is not None:
                    updates.append("description = ?")
                    values.append(description)
                if count_in_networth is not None:
                    updates.append("count_in_networth = ?")
                    values.append(1 if count_in_networth else 0)
                if cash_balance is not None:
                    updates.append("cash_balance = ?")
                    values.append(cash_balance)
                if updates:
                    updates.append("updated_at = CURRENT_TIMESTAMP")
                    values.append(portfolio_id)
                    cursor.execute(f'''
                        UPDATE portfolios SET {", ".join(updates)} WHERE id = ?
                    ''', values)
                    return True
                return False
        except Exception as e:
            self.logger.error(f"Error updating portfolio: {e}")
            return False

    def delete_portfolio(self, portfolio_id: int, delete_holdings: bool = False) -> bool:
        """Delete a portfolio. If delete_holdings is False, holdings (stock and
        crypto) are moved to unassigned; otherwise they're deleted too."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                if delete_holdings:
                    # Delete all holdings in this portfolio
                    cursor.execute('DELETE FROM stock_holdings WHERE portfolio_id = ?', (portfolio_id,))
                    cursor.execute('DELETE FROM crypto_holdings WHERE portfolio_id = ?', (portfolio_id,))
                else:
                    # Move holdings to unassigned (portfolio_id = NULL)
                    cursor.execute('UPDATE stock_holdings SET portfolio_id = NULL WHERE portfolio_id = ?', (portfolio_id,))
                    cursor.execute('UPDATE crypto_holdings SET portfolio_id = NULL WHERE portfolio_id = ?', (portfolio_id,))
                # Delete the portfolio
                cursor.execute('DELETE FROM portfolios WHERE id = ?', (portfolio_id,))
                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error deleting portfolio: {e}")
            return False

    def get_portfolios(self) -> List[Dict]:
        """Get all portfolios"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT * FROM portfolios ORDER BY name')
                rows = cursor.fetchall()
                return [dict(row) for row in rows]
        except Exception as e:
            self.logger.error(f"Error getting portfolios: {e}")
            return []

    def get_portfolio(self, portfolio_id: int) -> Optional[Dict]:
        """Get a single portfolio by ID"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT * FROM portfolios WHERE id = ?', (portfolio_id,))
                row = cursor.fetchone()
                if row:
                    return dict(row)
                return None
        except Exception as e:
            self.logger.error(f"Error getting portfolio: {e}")
            return None

    def get_portfolio_holdings(self, portfolio_id: int) -> pd.DataFrame:
        """Get all stock holdings in a specific portfolio"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                if portfolio_id is None:
                    # Get unassigned holdings
                    df = pd.read_sql_query(
                        'SELECT * FROM stock_holdings WHERE portfolio_id IS NULL ORDER BY symbol',
                        conn
                    )
                else:
                    df = pd.read_sql_query(
                        'SELECT * FROM stock_holdings WHERE portfolio_id = ? ORDER BY symbol',
                        conn,
                        params=(portfolio_id,)
                    )
                return df
        except Exception as e:
            self.logger.error(f"Error getting portfolio holdings: {e}")
            return pd.DataFrame()

    def assign_holding_to_portfolio(self, holding_id: int, portfolio_id: int) -> bool:
        """Assign a stock holding to a portfolio (use None to unassign)"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE stock_holdings SET portfolio_id = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                ''', (portfolio_id, holding_id))
                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error assigning holding to portfolio: {e}")
            return False

    def move_holdings_to_portfolio(self, holding_ids: List[int], portfolio_id: int) -> bool:
        """Move multiple holdings to a portfolio"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                placeholders = ','.join(['?' for _ in holding_ids])
                cursor.execute(f'''
                    UPDATE stock_holdings SET portfolio_id = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id IN ({placeholders})
                ''', [portfolio_id] + holding_ids)
                return True
        except Exception as e:
            self.logger.error(f"Error moving holdings to portfolio: {e}")
            return False

    def get_portfolios_for_networth(self) -> List[Dict]:
        """Get portfolios that count towards net worth"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT * FROM portfolios WHERE count_in_networth = 1 ORDER BY name')
                rows = cursor.fetchall()
                return [dict(row) for row in rows]
        except Exception as e:
            self.logger.error(f"Error getting portfolios for networth: {e}")
            return []

    def get_holdings_for_networth(self) -> pd.DataFrame:
        """Get all stock holdings that count towards net worth (in portfolios with count_in_networth=1 or unassigned)"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                # Holdings in portfolios that count, plus unassigned holdings
                df = pd.read_sql_query('''
                    SELECT sh.*, p.name as portfolio_name, p.count_in_networth
                    FROM stock_holdings sh
                    LEFT JOIN portfolios p ON sh.portfolio_id = p.id
                    WHERE sh.portfolio_id IS NULL OR p.count_in_networth = 1
                    ORDER BY sh.symbol
                ''', conn)
                return df
        except Exception as e:
            self.logger.error(f"Error getting holdings for networth: {e}")
            return pd.DataFrame()
