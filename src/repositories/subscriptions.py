"""
Subscriptions Repository
CRUD for recurring bills/subscriptions, plus due-date calculation and
transaction-generation logic.
"""

import pandas as pd
from typing import Dict, List, Optional

# Sentinel distinguishing "caller didn't pass this field" from "caller passed
# None to explicitly clear it" - update_subscription's keyword args can't use
# None for the latter since optional fields (subcategory/end_date/notes) are
# cleared by writing SQL NULL.
_UNSET = object()


class SubscriptionsMixin:

    def add_subscription(self, description: str, amount: float, type: str,
                         category: str, subcategory: str = None,
                         frequency: str = 'monthly', start_date: str = None,
                         end_date: str = None, notes: str = None) -> Optional[int]:
        """Add a new subscription/recurring bill.

        Returns the new subscription ID, or None if failed.
        """
        self.logger.debug("Entered")
        if not start_date:
            from datetime import datetime
            start_date = datetime.now().strftime('%Y-%m-%d')

        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO subscriptions
                    (description, amount, type, category, subcategory, frequency,
                     start_date, end_date, notes, is_active)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                ''', (description, amount, type, category, subcategory, frequency,
                      start_date, end_date, notes))
                return cursor.lastrowid
        except Exception as e:
            self.logger.error(f"Error adding subscription: {e}")
            return None

    def update_subscription(self, subscription_id: int, description=_UNSET,
                            amount=_UNSET, type=_UNSET,
                            category=_UNSET, subcategory=_UNSET,
                            frequency=_UNSET, start_date=_UNSET,
                            end_date=_UNSET, is_active=_UNSET,
                            notes=_UNSET) -> bool:
        """Update an existing subscription. Every field defaults to the _UNSET
        sentinel (not None) so a caller can explicitly pass None for a nullable
        field (subcategory/end_date/notes) to clear it - a bare None default
        would make "clear this field" indistinguishable from "field not
        provided, leave as-is"."""
        self.logger.debug(f"Updating subscription id={subscription_id}")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                # Build dynamic update query
                updates = []
                params = []

                if description is not _UNSET:
                    updates.append("description = ?")
                    params.append(description)
                if amount is not _UNSET:
                    updates.append("amount = ?")
                    params.append(amount)
                if type is not _UNSET:
                    updates.append("type = ?")
                    params.append(type)
                if category is not _UNSET:
                    updates.append("category = ?")
                    params.append(category)
                if subcategory is not _UNSET:
                    updates.append("subcategory = ?")
                    params.append(subcategory)
                if frequency is not _UNSET:
                    updates.append("frequency = ?")
                    params.append(frequency)
                    # Reset last_generated_date when frequency changes
                    updates.append("last_generated_date = NULL")
                if start_date is not _UNSET:
                    updates.append("start_date = ?")
                    params.append(start_date)
                    # Reset last_generated_date when start_date changes
                    # so next due is recalculated from the new start date
                    updates.append("last_generated_date = NULL")
                if end_date is not _UNSET:
                    updates.append("end_date = ?")
                    params.append(end_date)
                if is_active is not _UNSET:
                    updates.append("is_active = ?")
                    params.append(is_active)
                if notes is not _UNSET:
                    updates.append("notes = ?")
                    params.append(notes)

                if not updates:
                    return True  # Nothing to update

                updates.append("updated_at = CURRENT_TIMESTAMP")
                params.append(subscription_id)

                query = f"UPDATE subscriptions SET {', '.join(updates)} WHERE id = ?"
                cursor.execute(query, params)
                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error updating subscription: {e}")
            return False

    def delete_subscription(self, subscription_id: int) -> bool:
        """Delete a subscription. Does NOT delete generated transactions."""
        self.logger.debug(f"Deleting subscription id={subscription_id}")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM subscriptions WHERE id = ?', (subscription_id,))
                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error deleting subscription: {e}")
            return False

    def get_subscriptions_df(self, active_only: bool = True) -> pd.DataFrame:
        """Get all subscriptions as a DataFrame."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                query = 'SELECT * FROM subscriptions'
                if active_only:
                    query += ' WHERE is_active = 1'
                query += ' ORDER BY description'
                return pd.read_sql_query(query, conn)
        except Exception as e:
            self.logger.error(f"Error getting subscriptions: {e}")
            return pd.DataFrame()

    def get_subscription_by_id(self, subscription_id: int) -> Optional[Dict]:
        """Get a single subscription by ID."""
        self.logger.debug(f"Getting subscription id={subscription_id}")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT * FROM subscriptions WHERE id = ?', (subscription_id,))
                row = cursor.fetchone()
                if row:
                    columns = [desc[0] for desc in cursor.description]
                    return dict(zip(columns, row))
                return None
        except Exception as e:
            self.logger.error(f"Error getting subscription: {e}")
            return None

    def calculate_next_due_date(self, last_date: str, frequency: str) -> str:
        """Calculate the next due date based on frequency.

        Args:
            last_date: The last transaction date (YYYY-MM-DD)
            frequency: One of weekly, biweekly, monthly, bimonthly, quarterly, semiannual, annual

        Returns:
            Next due date as YYYY-MM-DD string
        """
        from datetime import datetime, timedelta
        from dateutil.relativedelta import relativedelta

        dt = datetime.strptime(last_date, '%Y-%m-%d')

        frequency_map = {
            'weekly': relativedelta(weeks=1),
            'biweekly': relativedelta(weeks=2),
            'monthly': relativedelta(months=1),
            'bimonthly': relativedelta(months=2),
            'quarterly': relativedelta(months=3),
            'semiannual': relativedelta(months=6),
            'annual': relativedelta(years=1),
        }

        delta = frequency_map.get(frequency, relativedelta(months=1))
        next_date = dt + delta
        return next_date.strftime('%Y-%m-%d')

    def get_subscription_next_due_date(self, subscription: Dict) -> Optional[str]:
        """Get the next due date for a subscription.

        If last_generated_date exists, calculate from there.
        Otherwise, use start_date if it's in the future, or calculate from start_date.
        """
        from datetime import datetime
        import pandas as pd

        today = datetime.now().strftime('%Y-%m-%d')
        last_generated = subscription.get('last_generated_date')
        start_date = subscription.get('start_date')
        end_date = subscription.get('end_date')
        frequency = subscription.get('frequency', 'monthly')

        # Handle NaN/None values from pandas (NaN is float, not string)
        if last_generated is None or (isinstance(last_generated, float) and pd.isna(last_generated)) or last_generated == '':
            last_generated = None
        if end_date is None or (isinstance(end_date, float) and pd.isna(end_date)) or end_date == '':
            end_date = None

        # Check if subscription has ended
        if end_date and end_date < today:
            return None

        if last_generated:
            next_due = self.calculate_next_due_date(last_generated, frequency)
        else:
            # No transactions generated yet - start_date is the first due date
            next_due = start_date

        # Check if next due is past the end date
        if end_date and next_due and next_due > end_date:
            return None

        return next_due

    def get_due_subscriptions(self, as_of_date: str = None) -> List[Dict]:
        """Get subscriptions that have transactions due to be generated.

        Returns subscriptions where next_due_date <= as_of_date
        """
        self.logger.debug("Entered")
        from datetime import datetime

        if as_of_date is None:
            as_of_date = datetime.now().strftime('%Y-%m-%d')

        due_subscriptions = []
        subscriptions_df = self.get_subscriptions_df(active_only=True)

        for _, row in subscriptions_df.iterrows():
            sub = row.to_dict()
            next_due = self.get_subscription_next_due_date(sub)

            if next_due and next_due <= as_of_date:
                sub['next_due_date'] = next_due
                due_subscriptions.append(sub)

        return due_subscriptions

    def _transaction_exists_for_subscription_date(self, subscription_id: int, date: str) -> bool:
        """Check if a transaction already exists for this subscription on this date."""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT COUNT(*) FROM transactions
                    WHERE subscription_id = ? AND date = ?
                ''', (subscription_id, date))
                return cursor.fetchone()[0] > 0
        except Exception as e:
            self.logger.error(f"Error checking transaction existence: {e}")
            return False

    def generate_subscription_transaction(self, subscription_id: int,
                                          transaction_date: str) -> Optional[int]:
        """Generate a single transaction for a subscription.

        Creates transaction with subscription_id reference and updates last_generated_date.
        Returns the new transaction ID, or None if failed.
        """
        self.logger.debug(f"Generating transaction for subscription {subscription_id} on {transaction_date}")

        # Check if transaction already exists
        if self._transaction_exists_for_subscription_date(subscription_id, transaction_date):
            self.logger.debug(f"Transaction already exists for subscription {subscription_id} on {transaction_date}")
            return None

        # Get subscription details
        sub = self.get_subscription_by_id(subscription_id)
        if not sub:
            self.logger.error(f"Subscription {subscription_id} not found")
            return None

        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                # Get or create transaction type
                transaction_type_id = self.get_or_create_transaction_type(
                    sub['description'], sub['type'], sub['category'], sub.get('subcategory')
                )

                # Create the transaction with subscription_id reference
                cursor.execute('''
                    INSERT INTO transactions (date, amount, transaction_type_id, notes, subscription_id)
                    VALUES (?, ?, ?, ?, ?)
                ''', (transaction_date, sub['amount'], transaction_type_id,
                      sub.get('notes'), subscription_id))

                transaction_id = cursor.lastrowid

                # Update subscription's last_generated_date
                cursor.execute('''
                    UPDATE subscriptions
                    SET last_generated_date = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                ''', (transaction_date, subscription_id))

                self.logger.info(f"Generated transaction {transaction_id} for subscription {subscription_id}")
                return transaction_id

        except Exception as e:
            self.logger.error(f"Error generating subscription transaction: {e}")
            return None

    def process_all_due_subscriptions(self, as_of_date: str = None) -> List[int]:
        """Process all due subscriptions and generate transactions.

        For each active subscription, generates all missing transactions up to as_of_date.
        Returns list of generated transaction IDs.
        """
        self.logger.debug("Entered")
        from datetime import datetime

        if as_of_date is None:
            as_of_date = datetime.now().strftime('%Y-%m-%d')

        generated_ids = []
        subscriptions_df = self.get_subscriptions_df(active_only=True)

        for _, row in subscriptions_df.iterrows():
            sub = row.to_dict()
            subscription_id = sub['id']

            # Calculate all due dates for this subscription
            due_dates = self._get_all_due_dates_for_subscription(sub, as_of_date)

            for due_date in due_dates:
                txn_id = self.generate_subscription_transaction(subscription_id, due_date)
                if txn_id:
                    generated_ids.append(txn_id)

        if generated_ids:
            self.logger.info(f"Generated {len(generated_ids)} subscription transactions")

        return generated_ids

    def _get_all_due_dates_for_subscription(self, subscription: Dict,
                                             as_of_date: str) -> List[str]:
        """Get all due dates for a subscription up to as_of_date.

        Returns list of date strings that need transactions generated.
        """
        from datetime import datetime
        import pandas as pd

        due_dates = []
        last_generated = subscription.get('last_generated_date')
        start_date = subscription.get('start_date')
        end_date = subscription.get('end_date')
        frequency = subscription.get('frequency', 'monthly')
        subscription_id = subscription.get('id')

        # Handle NaN/None values from pandas
        if last_generated is None or (isinstance(last_generated, float) and pd.isna(last_generated)) or last_generated == '':
            last_generated = None
        if end_date is None or (isinstance(end_date, float) and pd.isna(end_date)) or end_date == '':
            end_date = None

        # Determine starting point for date calculation
        if last_generated:
            current_date = self.calculate_next_due_date(last_generated, frequency)
        else:
            current_date = start_date

        # Generate all due dates up to as_of_date
        while current_date and current_date <= as_of_date:
            # Check if past end date
            if end_date and current_date > end_date:
                break

            # Check if transaction already exists (belt and suspenders)
            if not self._transaction_exists_for_subscription_date(subscription_id, current_date):
                due_dates.append(current_date)

            # Move to next date
            current_date = self.calculate_next_due_date(current_date, frequency)

        return due_dates

    def get_subscription_transactions(self, subscription_id: int) -> pd.DataFrame:
        """Get all transactions generated from a specific subscription."""
        self.logger.debug(f"Getting transactions for subscription {subscription_id}")
        try:
            with self.get_connection() as conn:
                query = '''
                    SELECT t.id, t.date, t.amount, tt.description, tt.type, tt.category, tt.subcategory
                    FROM transactions t
                    JOIN transaction_types tt ON t.transaction_type_id = tt.id
                    WHERE t.subscription_id = ?
                    ORDER BY t.date DESC
                '''
                return pd.read_sql_query(query, conn, params=(subscription_id,))
        except Exception as e:
            self.logger.error(f"Error getting subscription transactions: {e}")
            return pd.DataFrame()

    def get_subscription_spending_history(self) -> List[Dict]:
        """Total subscription spend per month, summed across every subscription's
        generated transactions (identified by the subscription_id FK, not by
        category text matching)."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT strftime('%Y-%m', date) as month, SUM(amount) as total
                    FROM transactions
                    WHERE subscription_id IS NOT NULL
                    GROUP BY month
                    ORDER BY month
                ''')
                return [{'month': r[0], 'total': r[1]} for r in cursor.fetchall()]
        except Exception as e:
            self.logger.error(f"Error getting subscription spending history: {e}")
            return []

    def get_subscription_price_changes(self) -> List[Dict]:
        """Detects amount changes between consecutive generated transactions
        for the same subscription - i.e. actual logged price increases/decreases,
        not just the subscription's current `amount` field."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT t.subscription_id, s.description, t.date, t.amount
                    FROM transactions t
                    JOIN subscriptions s ON s.id = t.subscription_id
                    WHERE t.subscription_id IS NOT NULL
                    ORDER BY t.subscription_id, t.date
                ''')
                rows = cursor.fetchall()

            changes = []
            last_amount: Dict[int, float] = {}
            last_description: Dict[int, str] = {}
            for subscription_id, description, date, amount in rows:
                if subscription_id in last_amount and abs(amount - last_amount[subscription_id]) > 0.01:
                    changes.append({
                        'subscription_id': subscription_id,
                        'description': description,
                        'date': date,
                        'old_amount': last_amount[subscription_id],
                        'new_amount': amount,
                    })
                last_amount[subscription_id] = amount
                last_description[subscription_id] = description
            changes.sort(key=lambda c: c['date'], reverse=True)
            return changes
        except Exception as e:
            self.logger.error(f"Error getting subscription price changes: {e}")
            return []

    def detect_recurring_untracked_charges(self) -> List[Dict]:
        """Finds expense transactions that repeat roughly monthly at a similar
        amount but aren't linked to any subscription - likely bills/subscriptions
        never added to the Subscriptions tab. Excludes descriptions the user has
        already dismissed via dismiss_subscription_suggestion."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT tt.description, tt.category, tt.subcategory, t.date, t.amount
                    FROM transactions t
                    JOIN transaction_types tt ON t.transaction_type_id = tt.id
                    WHERE t.subscription_id IS NULL AND tt.type = 'Expense'
                    ORDER BY tt.description, t.date
                ''')
                rows = cursor.fetchall()
                dismissed = set(self.list_dismissed_subscription_suggestions())

            by_description: Dict[str, List[Dict]] = {}
            for description, category, subcategory, date, amount in rows:
                by_description.setdefault(description, []).append(
                    {'category': category, 'subcategory': subcategory, 'date': date, 'amount': amount}
                )

            from datetime import datetime
            suggestions = []
            for description, occurrences in by_description.items():
                if description in dismissed:
                    continue
                if len(occurrences) < 3:
                    continue
                amounts = [o['amount'] for o in occurrences]
                avg_amount = sum(amounts) / len(amounts)
                # All occurrences within 10% of the average - a "similar amount" bar
                if any(abs(a - avg_amount) > avg_amount * 0.1 + 0.5 for a in amounts):
                    continue
                dates = sorted(datetime.strptime(o['date'], '%Y-%m-%d') for o in occurrences)
                gaps = [(dates[i + 1] - dates[i]).days for i in range(len(dates) - 1)]
                # Roughly monthly cadence, allowing some missed/skipped months
                if not gaps or not all(20 <= g <= 95 for g in gaps):
                    continue
                suggestions.append({
                    'description': description,
                    'category': occurrences[-1]['category'],
                    'subcategory': occurrences[-1]['subcategory'],
                    'avg_amount': round(avg_amount, 2),
                    'occurrences': len(occurrences),
                    'last_date': dates[-1].strftime('%Y-%m-%d'),
                })
            suggestions.sort(key=lambda s: s['last_date'], reverse=True)
            return suggestions
        except Exception as e:
            self.logger.error(f"Error detecting recurring untracked charges: {e}")
            return []

    def dismiss_subscription_suggestion(self, description: str) -> bool:
        """Mark a "Recurring Charges Found" suggestion as dismissed so it stops
        reappearing. Idempotent - dismissing an already-dismissed description
        is a no-op, not an error."""
        self.logger.debug(f"Dismissing subscription suggestion: {description}")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    'INSERT OR IGNORE INTO dismissed_subscription_suggestions (description) VALUES (?)',
                    (description,)
                )
                return True
        except Exception as e:
            self.logger.error(f"Error dismissing subscription suggestion: {e}")
            return False

    def list_dismissed_subscription_suggestions(self) -> List[str]:
        """All descriptions dismissed from the recurring-charge suggestion list."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT description FROM dismissed_subscription_suggestions')
                return [row[0] for row in cursor.fetchall()]
        except Exception as e:
            self.logger.error(f"Error listing dismissed subscription suggestions: {e}")
            return []
