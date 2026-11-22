"""
Savings Repository
CRUD and effective-balance (contributions + interest) math for savings accounts.
"""

import pandas as pd
from typing import Dict, List, Optional


class SavingsMixin:

    def add_savings_account(self, name: str, bank: str = None, balance: float = 0,
                           interest_rate: float = 0, account_type: str = None,
                           opened_date: str = None, notes: str = None,
                           show_on_home: bool = False, goal_amount: float = None) -> Optional[int]:
        self.logger.debug("Entered")
        """Add a new savings account"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO savings_accounts (name, bank, balance, interest_rate,
                                                 account_type, opened_date, notes,
                                                 show_on_home, goal_amount)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (name, bank, balance, interest_rate, account_type, opened_date, notes,
                      1 if show_on_home else 0, goal_amount))
                return cursor.lastrowid
        except Exception as e:
            self.logger.error(f"Error adding savings account: {e}")
            return None

    def update_savings_account(self, account_id: int, name: str = None, bank: str = None,
                              balance: float = None, interest_rate: float = None,
                              account_type: str = None, opened_date: str = None,
                              notes: str = None, monthly_contribution: float = None,
                              show_on_home: bool = None, goal_amount: float = None) -> bool:

        self.logger.debug("Entered")
        """Update an existing savings account"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                # Get current values
                cursor.execute('SELECT * FROM savings_accounts WHERE id = ?', (account_id,))
                current = cursor.fetchone()
                if not current:
                    return False

                # Use provided values or keep current ones
                new_name = name if name is not None else current['name']
                new_bank = bank if bank is not None else current['bank']
                new_balance = balance if balance is not None else current['balance']
                new_interest_rate = interest_rate if interest_rate is not None else current['interest_rate']
                new_account_type = account_type if account_type is not None else current['account_type']
                new_opened_date = opened_date if opened_date is not None else current['opened_date']
                new_notes = notes if notes is not None else current['notes']
                new_monthly_contribution = monthly_contribution if monthly_contribution is not None else (current['monthly_contribution'] or 0)
                new_show_on_home = (1 if show_on_home else 0) if show_on_home is not None else (current['show_on_home'] or 0)
                new_goal_amount = goal_amount if goal_amount is not None else current['goal_amount']

                cursor.execute('''
                    UPDATE savings_accounts
                    SET name = ?, bank = ?, balance = ?, interest_rate = ?,
                        account_type = ?, opened_date = ?, notes = ?, monthly_contribution = ?,
                        show_on_home = ?, goal_amount = ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                ''', (new_name, new_bank, new_balance, new_interest_rate,
                      new_account_type, new_opened_date, new_notes, new_monthly_contribution,
                      new_show_on_home, new_goal_amount, account_id))

                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error updating savings account: {e}")
            return False

    def delete_savings_account(self, account_id: int) -> bool:
        self.logger.debug("Entered")
        """Delete a savings account and its logged account_transactions
        history - see LoansMixin.delete_loan for why this can't rely on a
        database-level cascade."""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "DELETE FROM account_transactions WHERE account_type = 'savings' AND account_id = ?",
                    (account_id,)
                )
                cursor.execute('DELETE FROM savings_accounts WHERE id = ?', (account_id,))
                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error deleting savings account: {e}")
            return False

    def get_savings_accounts_df(self) -> pd.DataFrame:
        self.logger.debug("Entered")
        """Get all savings accounts as DataFrame"""
        try:
            with self.get_connection() as conn:
                df = pd.read_sql_query('SELECT * FROM savings_accounts ORDER BY name', conn)
                return df
        except Exception as e:
            self.logger.error(f"Error getting savings accounts: {e}")
            return pd.DataFrame()

    def get_home_pinned_accounts(self) -> List[Dict]:
        """Get savings accounts marked to show on home tab"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                # Check if show_on_home column exists
                cursor.execute("PRAGMA table_info(savings_accounts)")
                columns = [col[1] for col in cursor.fetchall()]
                if 'show_on_home' not in columns:
                    return []  # Column doesn't exist yet, return empty

                cursor.execute('''
                    SELECT id, name, bank, balance, goal_amount, account_type
                    FROM savings_accounts
                    WHERE show_on_home = 1
                    ORDER BY name
                ''')
                rows = cursor.fetchall()
                return [dict(row) for row in rows]
        except Exception as e:
            self.logger.error(f"Error getting home pinned accounts: {e}")
            return []

    def get_total_savings_balance(self) -> float:
        self.logger.debug("Entered")
        """Get total balance of all savings accounts"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT SUM(balance) FROM savings_accounts')
                result = cursor.fetchone()[0]
                return result if result else 0.0
        except Exception as e:
            self.logger.error(f"Error getting total savings balance: {e}")
            return 0.0

    def get_savings_effective_balance(self, account_id: int) -> float:
        """
        Calculate the effective balance of a savings account including contributions and interest.

        This calculates the balance by:
        1. Starting from initial balance at opened_date
        2. Adding any contributions made (from contribution transactions)
        3. Applying interest rate if available

        Returns the current effective balance.
        """
        self.logger.debug(f"Calculating effective balance for savings account id={account_id}")
        try:
            from datetime import datetime
            from dateutil.relativedelta import relativedelta

            with self.get_connection() as conn:
                cursor = conn.cursor()

                # Get savings account details
                cursor.execute('''
                    SELECT name, balance, interest_rate, opened_date
                    FROM savings_accounts WHERE id = ?
                ''', (account_id,))
                result = cursor.fetchone()
                if not result:
                    return 0.0

                name, initial_balance, interest_rate, opened_date = result
                initial_balance = initial_balance or 0
                interest_rate = interest_rate or 0

                # Get all contributions for this savings account (where description OR category matches name)
                # Savings contributions typically have category like 'Emergency Fund', 'General Savings', etc.
                cursor.execute('''
                    SELECT a.date, a.amount FROM transactions a JOIN transaction_types b
                    ON a.transaction_type_id = b.id
                    WHERE b.type = 'Contribution' AND (b.description = ? OR b.category = ?)
                    ORDER BY date
                ''', (name, name))
                contributions = cursor.fetchall()

                # Calculate total contributions
                total_contributions = sum(amount for _, amount in contributions)

                # If no opened date or interest rate, use simple sum
                if not opened_date or not interest_rate:
                    return initial_balance + total_contributions

                # Parse opened date
                try:
                    if isinstance(opened_date, str):
                        open_date = datetime.strptime(opened_date.split(' ')[0], '%Y-%m-%d')
                    else:
                        open_date = opened_date
                except:
                    # Fallback to simple calculation
                    return initial_balance + total_contributions

                # Build contribution schedule by month
                contribution_by_month = {}
                for contrib_date, amount in contributions:
                    try:
                        if isinstance(contrib_date, str):
                            cd_date = datetime.strptime(contrib_date.split(' ')[0], '%Y-%m-%d')
                        else:
                            cd_date = contrib_date
                        month_key = (cd_date.year, cd_date.month)
                        contribution_by_month[month_key] = contribution_by_month.get(month_key, 0) + amount
                    except:
                        continue

                # Calculate balance month by month with interest
                monthly_rate = (interest_rate / 100) / 12
                balance = initial_balance
                current_date = open_date
                now = datetime.now()

                while current_date < now:
                    # Apply any contributions made this month
                    month_key = (current_date.year, current_date.month)
                    if month_key in contribution_by_month:
                        balance += contribution_by_month[month_key]

                    # Apply monthly interest
                    if monthly_rate > 0:
                        interest = balance * monthly_rate
                        balance += interest

                    # Move to next month
                    current_date += relativedelta(months=1)

                return max(0, balance)

        except Exception as e:
            self.logger.error(f"Error calculating effective savings balance: {e}")
            # Fallback to stored balance
            try:
                with self.get_connection() as conn:
                    cursor = conn.cursor()
                    cursor.execute('SELECT balance FROM savings_accounts WHERE id = ?', (account_id,))
                    result = cursor.fetchone()
                    return result[0] if result else 0.0
            except:
                return 0.0

    def get_total_savings_with_contributions(self) -> float:
        """Get total balance of all savings accounts including contributions and interest"""
        self.logger.debug("Entered")
        try:
            savings_df = self.get_savings_accounts_df()
            if savings_df.empty:
                return 0.0

            total = 0.0
            for _, account in savings_df.iterrows():
                total += self.get_savings_effective_balance(account['id'])
            return total
        except Exception as e:
            self.logger.error(f"Error getting total savings with contributions: {e}")
            return self.get_total_savings_balance()
