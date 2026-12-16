"""
Legacy Investments Repository
CRUD and effective-value math for the generic "investments" table
(401k/IRA/Roth-style manual accounts) - distinct from stock/crypto holdings.
"""

import pandas as pd
from typing import Optional


class LegacyInvestmentsMixin:

    def add_investment(self, name: str, type: str, initial_investment: float = 0,
                      current_value: float = 0, return_rate: float = 0,
                      acquisition_date: str = None, notes: str = None) -> Optional[int]:
        self.logger.debug("Entered")
        """Add a new investment"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO investments (name, type, initial_investment,
                                           current_value, return_rate, acquisition_date, notes)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (name, type, initial_investment, current_value, return_rate, acquisition_date, notes))
                return cursor.lastrowid
        except Exception as e:
            self.logger.error(f"Error adding investment: {e}")
            return None

    def update_investment(self, investment_id: int, name: str = None, type: str = None,
                         initial_investment: float = None, current_value: float = None,
                         return_rate: float = None, acquisition_date: str = None,
                         notes: str = None, monthly_contribution: float = None) -> bool:
        self.logger.debug("Entered")
        """Update an existing investment"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                # Get current values
                cursor.execute('SELECT * FROM investments WHERE id = ?', (investment_id,))
                current = cursor.fetchone()
                if not current:
                    return False

                # Use provided values or keep current ones
                new_name = name if name is not None else current['name']
                new_type = type if type is not None else current['type']
                new_initial = initial_investment if initial_investment is not None else current['initial_investment']
                new_current_value = current_value if current_value is not None else current['current_value']
                new_return_rate = return_rate if return_rate is not None else current['return_rate']
                new_acquisition_date = acquisition_date if acquisition_date is not None else current['acquisition_date']
                new_notes = notes if notes is not None else current['notes']
                new_monthly_contribution = monthly_contribution if monthly_contribution is not None else (current['monthly_contribution'] or 0)

                cursor.execute('''
                    UPDATE investments
                    SET name = ?, type = ?, initial_investment = ?, current_value = ?,
                        return_rate = ?, acquisition_date = ?, notes = ?, monthly_contribution = ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                ''', (new_name, new_type, new_initial, new_current_value,
                      new_return_rate, new_acquisition_date, new_notes, new_monthly_contribution, investment_id))

                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error updating investment: {e}")
            return False

    def delete_investment(self, investment_id: int) -> bool:
        self.logger.debug("Entered")
        """Delete an investment"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM investments WHERE id = ?', (investment_id,))
                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error deleting investment: {e}")
            return False

    def get_investments_df(self) -> pd.DataFrame:
        self.logger.debug("Entered")
        """Get all investments as DataFrame"""
        try:
            with self.get_connection() as conn:
                df = pd.read_sql_query('SELECT * FROM investments ORDER BY name', conn)
                return df
        except Exception as e:
            self.logger.error(f"Error getting investments: {e}")
            return pd.DataFrame()

    def get_total_investments_value(self) -> float:
        self.logger.debug("Entered")
        """Get total current value of all investments"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT SUM(current_value) FROM investments')
                result = cursor.fetchone()[0]
                return result if result else 0.0
        except Exception as e:
            self.logger.error(f"Error getting total investments value: {e}")
            return 0.0

    def get_investment_effective_value(self, investment_id: int) -> float:
        """
        Calculate the effective value of an investment including contributions.

        This calculates the value by:
        1. Starting from initial_investment at acquisition_date
        2. Adding any contributions made (from contribution transactions)
        3. Optionally applying return rate if available

        Returns the current effective value.
        """
        self.logger.debug(f"Calculating effective value for investment id={investment_id}")
        try:
            from datetime import datetime
            from dateutil.relativedelta import relativedelta

            with self.get_connection() as conn:
                cursor = conn.cursor()

                # Get investment details
                cursor.execute('''
                    SELECT name, initial_investment, current_value, return_rate, acquisition_date
                    FROM investments WHERE id = ?
                ''', (investment_id,))
                result = cursor.fetchone()
                if not result:
                    return 0.0

                name, initial_investment, _current_value, return_rate, acquisition_date = result
                initial_investment = initial_investment or 0
                return_rate = return_rate or 0

                # Get all contributions for this investment (where description OR category matches name)
                # Investment contributions typically have category like '401k', 'IRA', etc.
                cursor.execute('''
                    SELECT a.date, a.amount FROM transactions a JOIN transaction_types b
                    ON a.transaction_type_id = b.id
                    WHERE b.type = 'Contribution' AND (b.description = ? OR b.category = ?)
                    ORDER BY date
                ''', (name, name))
                contributions = cursor.fetchall()

                # Calculate total contributions
                total_contributions = sum(amount for _, amount in contributions)

                # If no acquisition date or return rate, use simple sum
                if not acquisition_date or not return_rate:
                    return initial_investment + total_contributions

                # Parse acquisition date
                try:
                    if isinstance(acquisition_date, str):
                        acq_date = datetime.strptime(acquisition_date.split(' ')[0], '%Y-%m-%d')
                    else:
                        acq_date = acquisition_date
                except:
                    # Fallback to simple calculation
                    return initial_investment + total_contributions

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

                # Calculate value month by month with returns
                monthly_rate = (return_rate / 100) / 12
                value = initial_investment
                current_date = acq_date
                now = datetime.now()

                while current_date < now:
                    # Apply any contributions made this month
                    month_key = (current_date.year, current_date.month)
                    if month_key in contribution_by_month:
                        value += contribution_by_month[month_key]

                    # Apply monthly return
                    if monthly_rate > 0:
                        returns = value * monthly_rate
                        value += returns

                    # Move to next month
                    current_date += relativedelta(months=1)

                return max(0, value)

        except Exception as e:
            self.logger.error(f"Error calculating effective investment value: {e}")
            # Fallback to stored current_value
            try:
                with self.get_connection() as conn:
                    cursor = conn.cursor()
                    cursor.execute('SELECT current_value FROM investments WHERE id = ?', (investment_id,))
                    result = cursor.fetchone()
                    return result[0] if result else 0.0
            except:
                return 0.0

    def get_total_investments_with_contributions(self) -> float:
        """Get total value of all investments including contributions and returns"""
        self.logger.debug("Entered")
        try:
            investments_df = self.get_investments_df()
            if investments_df.empty:
                return 0.0

            total = 0.0
            for _, investment in investments_df.iterrows():
                total += self.get_investment_effective_value(investment['id'])
            return total
        except Exception as e:
            self.logger.error(f"Error getting total investments with contributions: {e}")
            return self.get_total_investments_value()
