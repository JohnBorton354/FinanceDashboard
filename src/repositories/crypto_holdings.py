"""
Crypto Holdings Repository
CRUD for crypto_holdings and crypto_transactions (buy/sell portfolio tracking).
Not to be confused with the crypto price cache (see crypto_price_cache.py).
"""

import pandas as pd
from typing import Dict, List, Optional


class CryptoHoldingsMixin:

    def add_crypto_holding(self, coin_id: str, symbol: str, amount: float,
                           purchase_price: float = 0, purchase_date: str = None,
                           notes: str = None, portfolio_id: int = None) -> Optional[int]:
        """Add a new cryptocurrency holding, logging its initial lot as a
        'buy' transaction so it has history from day one."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO crypto_holdings (coin_id, symbol, amount, purchase_price, purchase_date, notes, portfolio_id)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (coin_id.lower(), symbol.upper(), amount, purchase_price, purchase_date, notes, portfolio_id))
                holding_id = cursor.lastrowid
                if holding_id and amount:
                    cursor.execute('''
                        INSERT INTO crypto_transactions
                            (crypto_holding_id, coin_id, symbol, transaction_type, amount,
                             price_per_unit, transaction_date, portfolio_id, notes)
                        VALUES (?, ?, ?, 'buy', ?, ?, ?, ?, ?)
                    ''', (holding_id, coin_id.lower(), symbol.upper(), amount, purchase_price,
                          purchase_date, portfolio_id, notes))
                return holding_id
        except Exception as e:
            self.logger.error(f"Error adding crypto holding: {e}")
            return None

    def buy_more_crypto(self, holding_id: int, amount: float, price_per_unit: float,
                         date: str, notes: str = None) -> bool:
        """Add to an existing crypto holding, logging a 'buy' transaction and
        updating the holding's amount and weighted-average cost basis."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT * FROM crypto_holdings WHERE id = ?', (holding_id,))
                row = cursor.fetchone()
                if not row:
                    return False
                holding = dict(row)

                new_amount = holding['amount'] + amount
                old_cost = holding['amount'] * (holding['purchase_price'] or 0)
                new_cost = amount * price_per_unit
                new_avg_price = (old_cost + new_cost) / new_amount if new_amount > 0 else price_per_unit

                cursor.execute('''
                    INSERT INTO crypto_transactions
                        (crypto_holding_id, coin_id, symbol, transaction_type, amount,
                         price_per_unit, transaction_date, portfolio_id, notes)
                    VALUES (?, ?, ?, 'buy', ?, ?, ?, ?, ?)
                ''', (holding_id, holding['coin_id'], holding['symbol'], amount, price_per_unit,
                      date, holding['portfolio_id'], notes))

                cursor.execute('''
                    UPDATE crypto_holdings SET amount = ?, purchase_price = ?, archived = 0, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                ''', (new_amount, new_avg_price, holding_id))
                return True
        except Exception as e:
            self.logger.error(f"Error buying more crypto: {e}")
            return False

    def sell_crypto_holding(self, holding_id: int, amount_to_sell: float,
                             price_per_unit: float, sell_date: str) -> bool:
        """Sell from a crypto holding and add proceeds to portfolio cash -
        mirrors StockHoldingsMixin.sell_stock_holding."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT * FROM crypto_holdings WHERE id = ?', (holding_id,))
                row = cursor.fetchone()
                if not row:
                    return False
                holding = dict(row)
                current_amount = holding['amount']
                portfolio_id = holding['portfolio_id']

                if amount_to_sell > current_amount + 1e-9:
                    return False

                proceeds = amount_to_sell * price_per_unit
                cost_basis_per_unit = holding['purchase_price'] or 0
                realized_gain = (price_per_unit - cost_basis_per_unit) * amount_to_sell

                cursor.execute('''
                    INSERT INTO crypto_transactions
                        (crypto_holding_id, coin_id, symbol, transaction_type, amount,
                         price_per_unit, transaction_date, portfolio_id, realized_gain)
                    VALUES (?, ?, ?, 'sell', ?, ?, ?, ?, ?)
                ''', (holding_id, holding['coin_id'], holding['symbol'], amount_to_sell,
                      price_per_unit, sell_date, portfolio_id, realized_gain))

                remaining = current_amount - amount_to_sell
                if remaining < 1e-9:
                    # Archive rather than delete - mirrors
                    # StockHoldingsMixin.sell_stock_holding.
                    cursor.execute('''
                        UPDATE crypto_holdings SET amount = 0, archived = 1, updated_at = CURRENT_TIMESTAMP
                        WHERE id = ?
                    ''', (holding_id,))
                else:
                    cursor.execute('''
                        UPDATE crypto_holdings SET amount = ?, updated_at = CURRENT_TIMESTAMP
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
            self.logger.error(f"Error selling crypto holding: {e}")
            return False

    def get_crypto_transactions(self, coin_id: str = None, portfolio_id: int = None,
                                 transaction_type: str = None) -> pd.DataFrame:
        """Get crypto transactions, optionally filtered"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                conditions = []
                params = []
                if coin_id:
                    conditions.append("coin_id = ?")
                    params.append(coin_id.lower())
                if portfolio_id is not None:
                    conditions.append("portfolio_id = ?")
                    params.append(portfolio_id)
                if transaction_type:
                    conditions.append("transaction_type = ?")
                    params.append(transaction_type)
                where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
                df = pd.read_sql_query(
                    f"SELECT * FROM crypto_transactions {where} ORDER BY transaction_date",
                    conn, params=params
                )
                return df
        except Exception as e:
            self.logger.error(f"Error getting crypto transactions: {e}")
            return pd.DataFrame()

    def get_crypto_amount_history(self, coin_id: str) -> List[Dict]:
        """Cumulative amount held over time for one coin, derived from its
        buy/sell transaction ledger (sums across all holdings/lots of that
        coin, including ones since fully sold off)."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT transaction_date, transaction_type, amount FROM crypto_transactions
                    WHERE coin_id = ? ORDER BY transaction_date, id
                ''', (coin_id.lower(),))
                rows = cursor.fetchall()

            running = 0.0
            history = []
            for date, ttype, amount in rows:
                running += amount if ttype == 'buy' else -amount
                history.append({'date': date, 'amount': max(0, running)})
            return history
        except Exception as e:
            self.logger.error(f"Error getting crypto amount history: {e}")
            return []

    def get_crypto_realized_gains(self) -> List[Dict]:
        """Every logged crypto sale with its realized gain/loss, most recent first."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT id, symbol, amount, price_per_unit, transaction_date, realized_gain
                    FROM crypto_transactions
                    WHERE transaction_type = 'sell' AND realized_gain IS NOT NULL
                    ORDER BY transaction_date DESC, id DESC
                ''')
                return [dict(r) for r in cursor.fetchall()]
        except Exception as e:
            self.logger.error(f"Error getting crypto realized gains: {e}")
            return []

    def get_crypto_tax_loss_candidates(self) -> List[Dict]:
        """Currently-held crypto priced below its average cost basis -
        candidates to sell for a deductible capital loss. Mirrors
        StockHoldingsMixin.get_stock_tax_loss_candidates; queries only the
        coins actually held, not the full cached-crypto universe."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT h.id, h.symbol, h.amount, h.purchase_price,
                           latest_price.close_price as current_price
                    FROM crypto_holdings h
                    LEFT JOIN crypto_cache cc ON h.coin_id = cc.coin_id
                    LEFT JOIN (
                        SELECT cph.crypto_id, cph.close_price
                        FROM crypto_price_history cph
                        INNER JOIN (
                            SELECT crypto_id, MAX(date) as max_date
                            FROM crypto_price_history GROUP BY crypto_id
                        ) latest ON cph.crypto_id = latest.crypto_id AND cph.date = latest.max_date
                    ) latest_price ON cc.id = latest_price.crypto_id
                ''')
                rows = [dict(r) for r in cursor.fetchall()]

            candidates = []
            for r in rows:
                current = r['current_price']
                cost = r['purchase_price'] or 0
                if current is None or cost <= 0 or current >= cost:
                    continue
                candidates.append({
                    'id': r['id'], 'symbol': r['symbol'], 'quantity': r['amount'],
                    'cost_basis': cost, 'current_price': current,
                    'unrealized_loss': (current - cost) * r['amount'],
                    'unrealized_loss_pct': (current - cost) / cost * 100,
                })
            return candidates
        except Exception as e:
            self.logger.error(f"Error getting crypto tax-loss candidates: {e}")
            return []

    def get_total_crypto_realized_gains(self) -> float:
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT COALESCE(SUM(realized_gain), 0) FROM crypto_transactions
                    WHERE transaction_type = 'sell'
                ''')
                return cursor.fetchone()[0] or 0.0
        except Exception as e:
            self.logger.error(f"Error getting total crypto realized gains: {e}")
            return 0.0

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
        """Delete a crypto holding the user explicitly removed - also
        deletes its buy/sell ledger. See StockHoldingsMixin.delete_stock_holding
        for why this can't rely on a database-level cascade."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM crypto_transactions WHERE crypto_holding_id = ?', (holding_id,))
                cursor.execute('DELETE FROM crypto_holdings WHERE id = ?', (holding_id,))
                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error deleting crypto holding: {e}")
            return False

    def get_crypto_holdings_df(self, portfolio_id: int = None, include_archived: bool = False) -> pd.DataFrame:
        """Get crypto holdings as DataFrame, optionally filtered by portfolio.
        Fully-sold (archived) holdings are excluded by default."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                archived_clause = '' if include_archived else 'AND COALESCE(ch.archived, 0) = 0'
                if portfolio_id is not None:
                    df = pd.read_sql_query(
                        f'''SELECT ch.*, p.name as portfolio_name
                           FROM crypto_holdings ch
                           LEFT JOIN portfolios p ON ch.portfolio_id = p.id
                           WHERE ch.portfolio_id = ? {archived_clause}
                           ORDER BY ch.symbol''',
                        conn, params=(portfolio_id,)
                    )
                else:
                    df = pd.read_sql_query(
                        f'''SELECT ch.*, p.name as portfolio_name
                           FROM crypto_holdings ch
                           LEFT JOIN portfolios p ON ch.portfolio_id = p.id
                           WHERE 1=1 {archived_clause}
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
