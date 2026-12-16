"""
Loans Repository
CRUD and effective-balance (accrued interest) math for loans.
"""

import pandas as pd
from typing import Optional


class LoansMixin:

    def add_loan(self, name: str, type: str, original_amount: float = 0,
                remaining_balance: float = 0, interest_rate: float = 0,
                monthly_payment: float = 0, origination_date: str = None, notes: str = None,
                home_value: float = 0, home_appreciation_rate: float = 0, property_tax_rate: float = 0,
                home_insurance_annual: float = 0, home_insurance_rate: float = 0,
                hoa_monthly: float = 0,
                upkeep_monthly: float = 0, upkeep_rate: float = 0) -> Optional[int]:
        self.logger.debug("Entered")
        """Add a new loan"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO loans (name, type, original_amount, remaining_balance,
                                     interest_rate, monthly_payment, origination_date, notes,
                                     home_value, home_appreciation_rate, property_tax_rate, home_insurance_annual,
                                     home_insurance_rate, hoa_monthly, upkeep_monthly, upkeep_rate)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (name, type, original_amount, remaining_balance,
                      interest_rate, monthly_payment, origination_date, notes,
                      home_value, home_appreciation_rate, property_tax_rate, home_insurance_annual,
                      home_insurance_rate, hoa_monthly, upkeep_monthly, upkeep_rate))
                return cursor.lastrowid
        except Exception as e:
            self.logger.error(f"Error adding loan: {e}")
            return None

    def update_loan(self, loan_id: int, name: str = None, type: str = None,
                   original_amount: float = None, remaining_balance: float = None,
                   interest_rate: float = None, monthly_payment: float = None,
                   origination_date: str = None, notes: str = None,
                   monthly_contribution: float = None,
                   home_value: float = None, home_appreciation_rate: float = None, property_tax_rate: float = None,
                   home_insurance_annual: float = None, home_insurance_rate: float = None,
                   hoa_monthly: float = None,
                   upkeep_monthly: float = None, upkeep_rate: float = None) -> bool:
        self.logger.debug("Entered")
        """Update an existing loan"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                # Get current values
                cursor.execute('SELECT * FROM loans WHERE id = ?', (loan_id,))
                current = cursor.fetchone()
                if not current:
                    return False

                # Use provided values or keep current ones
                new_name = name if name is not None else current['name']
                new_type = type if type is not None else current['type']
                new_original = original_amount if original_amount is not None else current['original_amount']
                new_remaining = remaining_balance if remaining_balance is not None else current['remaining_balance']
                new_interest_rate = interest_rate if interest_rate is not None else current['interest_rate']
                new_monthly_payment = monthly_payment if monthly_payment is not None else current['monthly_payment']
                new_origination_date = origination_date if origination_date is not None else current['origination_date']
                new_notes = notes if notes is not None else current['notes']
                new_monthly_contribution = monthly_contribution if monthly_contribution is not None else (current['monthly_contribution'] or 0)
                new_home_value = home_value if home_value is not None else (current['home_value'] or 0)
                # Can be negative (depreciation) - current['home_appreciation_rate'] or 0
                # still preserves a stored negative value, since only 0/None are falsy.
                new_home_appreciation_rate = home_appreciation_rate if home_appreciation_rate is not None else (current['home_appreciation_rate'] or 0)
                new_property_tax_rate = property_tax_rate if property_tax_rate is not None else (current['property_tax_rate'] or 0)
                new_home_insurance_annual = home_insurance_annual if home_insurance_annual is not None else (current['home_insurance_annual'] or 0)
                new_home_insurance_rate = home_insurance_rate if home_insurance_rate is not None else (current['home_insurance_rate'] or 0)
                new_hoa_monthly = hoa_monthly if hoa_monthly is not None else (current['hoa_monthly'] or 0)
                new_upkeep_monthly = upkeep_monthly if upkeep_monthly is not None else (current['upkeep_monthly'] or 0)
                new_upkeep_rate = upkeep_rate if upkeep_rate is not None else (current['upkeep_rate'] or 0)
                # Archived status tracks remaining_balance directly - a direct
                # edit that pays a loan off (or reopens one) should archive/
                # unarchive it the same way a logged payment does.
                new_archived = 1 if new_remaining <= 0 else 0

                cursor.execute('''
                    UPDATE loans
                    SET name = ?, type = ?, original_amount = ?, remaining_balance = ?,
                        interest_rate = ?, monthly_payment = ?, origination_date = ?, notes = ?,
                        monthly_contribution = ?, home_value = ?, home_appreciation_rate = ?, property_tax_rate = ?,
                        home_insurance_annual = ?, home_insurance_rate = ?, hoa_monthly = ?,
                        upkeep_monthly = ?, upkeep_rate = ?,
                        archived = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                ''', (new_name, new_type, new_original, new_remaining,
                      new_interest_rate, new_monthly_payment, new_origination_date, new_notes,
                      new_monthly_contribution, new_home_value, new_home_appreciation_rate, new_property_tax_rate,
                      new_home_insurance_annual, new_home_insurance_rate, new_hoa_monthly,
                      new_upkeep_monthly, new_upkeep_rate,
                      new_archived, loan_id))

                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error updating loan: {e}")
            return False

    def delete_loan(self, loan_id: int) -> bool:
        self.logger.debug("Entered")
        """Delete a loan and its logged account_transactions history - a
        loan the user explicitly deleted (as opposed to one that was paid
        off, which gets archived instead) shouldn't keep contributing debt
        to net worth history forever. account_transactions is a polymorphic
        ledger (account_type/account_id) with no real FK to cascade through,
        so this has to be explicit."""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "DELETE FROM account_transactions WHERE account_type = 'loan' AND account_id = ?",
                    (loan_id,)
                )
                cursor.execute('DELETE FROM loans WHERE id = ?', (loan_id,))
                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error deleting loan: {e}")
            return False

    def get_loans_df(self, include_archived: bool = False) -> pd.DataFrame:
        self.logger.debug("Entered")
        """Get all loans as DataFrame - paid-off (archived) loans are
        excluded by default so they drop out of the active list without
        losing their history; pass include_archived=True to see them too."""
        try:
            with self.get_connection() as conn:
                where = '' if include_archived else 'WHERE COALESCE(archived, 0) = 0'
                df = pd.read_sql_query(f'SELECT * FROM loans {where} ORDER BY name', conn)
                return df
        except Exception as e:
            self.logger.error(f"Error getting loans: {e}")
            return pd.DataFrame()

    def get_total_debt(self) -> float:
        self.logger.debug("Entered")
        """Get total remaining balance of all loans"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT SUM(remaining_balance) FROM loans')
                result = cursor.fetchone()[0]
                return result if result else 0.0
        except Exception as e:
            self.logger.error(f"Error getting total debt: {e}")
            return 0.0

    def get_loan_remaining_balance(self, loan_id: int) -> Optional[float]:
        """Get remaining balance for a specific loan"""
        self.logger.debug(f"Getting remaining balance for loan id={loan_id}")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT remaining_balance FROM loans WHERE id = ?', (loan_id,))
                result = cursor.fetchone()
                return result[0] if result else None
        except Exception as e:
            self.logger.error(f"Error getting loan remaining balance: {e}")
            return None

    def get_loan_effective_balance(self, loan_id: int) -> float:
        """
        Calculate the effective remaining balance of a loan including accrued interest.

        This calculates the balance by:
        1. Starting from origination with original_amount
        2. For each payment, apply compound interest since last event
        3. Subtract the payment
        4. After last payment, accrue interest up to today

        Uses the same compound interest formula as the loan chart for consistency.
        Returns the current effective balance with interest applied.
        """
        self.logger.debug(f"Calculating effective balance for loan id={loan_id}")
        try:
            from datetime import datetime

            with self.get_connection() as conn:
                cursor = conn.cursor()

                # Get loan details
                cursor.execute('''
                    SELECT name, original_amount, remaining_balance, interest_rate, origination_date
                    FROM loans WHERE id = ?
                ''', (loan_id,))
                result = cursor.fetchone()
                if not result:
                    return 0.0

                name, original_amount, _remaining_balance, interest_rate, origination_date = result
                original_amount = original_amount or 0

                # Get all payments for this loan (contributions where description OR category matches loan name)
                cursor.execute('''
                    SELECT a.date, a.amount FROM transactions a JOIN transaction_types b
                    ON a.transaction_type_id = b.id
                    WHERE b.type = 'Contribution' AND (b.description = ? OR b.category = ?)
                    AND COALESCE(b.subcategory, '') != 'Prior Payment'
                    ORDER BY date
                ''', (name, name))
                payments = cursor.fetchall()

                # Calculate total payments
                total_payments = sum(amount for _, amount in payments)

                # If no interest rate, calculate simple balance
                if not interest_rate:
                    simple_balance = original_amount - total_payments
                    return max(0, simple_balance)

                # Parse origination date
                orig_date = None
                if origination_date:
                    try:
                        if isinstance(origination_date, str):
                            orig_date = datetime.strptime(origination_date.split(' ')[0], '%Y-%m-%d')
                        else:
                            orig_date = origination_date
                    except:
                        pass

                # If no origination date, use simple balance
                if not orig_date:
                    simple_balance = original_amount - total_payments
                    return max(0, simple_balance)

                # Parse payment dates and sort
                parsed_payments = []
                for pay_date, amount in payments:
                    try:
                        if isinstance(pay_date, str):
                            pd_date = datetime.strptime(pay_date.split(' ')[0], '%Y-%m-%d')
                        else:
                            pd_date = pay_date
                        parsed_payments.append((pd_date, amount))
                    except:
                        continue
                parsed_payments.sort(key=lambda x: x[0])

                # Calculate using compound interest between events (same as graph)
                monthly_rate = (interest_rate / 100) / 12
                balance = original_amount
                last_date = orig_date
                now = datetime.now()

                # Process each payment sequentially
                for payment_date, payment_amount in parsed_payments:
                    if balance <= 0:
                        break

                    # Calculate interest accrued since last date
                    if monthly_rate > 0 and last_date is not None:
                        days_elapsed = (payment_date - last_date).days
                        if days_elapsed > 0:
                            months_elapsed = days_elapsed / 30.44
                            accrued_interest = balance * ((1 + monthly_rate) ** months_elapsed - 1)
                            balance += accrued_interest

                    # Apply payment
                    balance = max(0, balance - payment_amount)
                    last_date = payment_date

                # Accrue interest from last payment to today
                if balance > 0 and monthly_rate > 0 and last_date is not None:
                    days_elapsed = (now - last_date).days
                    if days_elapsed > 0:
                        months_elapsed = days_elapsed / 30.44
                        accrued_interest = balance * ((1 + monthly_rate) ** months_elapsed - 1)
                        balance += accrued_interest

                return max(0, balance)

        except Exception as e:
            self.logger.error(f"Error calculating effective loan balance: {e}")
            # Fallback to stored remaining_balance
            return self.get_loan_remaining_balance(loan_id) or 0.0

    def get_total_debt_with_interest(self) -> float:
        """Get total remaining balance of all loans including accrued interest"""
        self.logger.debug("Entered")
        try:
            loans_df = self.get_loans_df()
            if loans_df.empty:
                return 0.0

            total = 0.0
            for _, loan in loans_df.iterrows():
                total += self.get_loan_effective_balance(loan['id'])
            return total
        except Exception as e:
            self.logger.error(f"Error getting total debt with interest: {e}")
            return self.get_total_debt()

    def update_loan_balance_from_contributions(self, loan_id: int) -> float:
        """
        Update a loan's remaining_balance based on all contribution payments made.
        Returns the new balance.
        """
        self.logger.debug(f"Updating loan balance from contributions for loan id={loan_id}")
        try:
            effective_balance = self.get_loan_effective_balance(loan_id)
            self.update_loan(loan_id, remaining_balance=effective_balance)
            return effective_balance
        except Exception as e:
            self.logger.error(f"Error updating loan balance from contributions: {e}")
            return self.get_loan_remaining_balance(loan_id) or 0.0
