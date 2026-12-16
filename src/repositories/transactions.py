"""
Transactions Repository
CRUD and querying for transactions and transaction_types (category mapping),
plus category/subcategory lookups derived from the transactions table.
"""

import re
import difflib
import pandas as pd
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple

from constants import *

# Minimum similarity (difflib ratio, 0-1) for a fuzzy merchant-key match to
# be trusted as a "fuzzy" prediction rather than discarded as no match at
# all. Seed value from IMPORT_CATEGORIZATION_PLAN.html Phase 3 - tune against
# real data once this is in use.
FUZZY_MATCH_THRESHOLD = 0.75


def normalize_merchant(description: str) -> str:
    """Strip common card-statement noise - POS aggregator prefixes
    (SQ */TST*/PY*/...), trailing store/location numbers, and punctuation -
    so two visits to the same merchant collapse to the same key even when
    the raw description differs (different store number, different POS
    processor tag). Used both to populate transaction_types.normalized_key
    and to key an unknown description for matching against it."""
    s = description.upper().strip()
    s = re.sub(r'^(SQ|TST|PY|SP|PP|IC)\s*\*\s*', '', s)
    s = re.sub(r'#?\s*\d{3,}$', '', s)
    s = re.sub(r'[^A-Z0-9 ]', ' ', s)
    s = re.sub(r'\s+', ' ', s).strip()
    return s


class TransactionsMixin:

    def get_or_create_transaction_type(self, description: str, type: str,
                                       category: str, subcategory: str = None) -> int:
        self.logger.debug("Entered")
        """
        Get existing transaction type ID or create new one.
        Returns the transaction_type_id.
        """
        if type not in VALID_TRANSACTION_TYPES:
            raise ValueError(f"Invalid transaction type: {type}")

        if category == "???" or subcategory == "???":
            raise ValueError(f"Invalid transaction category: {category} or subcategory: {subcategory}")

        normalized_key = normalize_merchant(description)

        with self.get_connection() as conn:
            cursor = conn.cursor()

            # Try to find existing transaction type
            cursor.execute('''
                SELECT id FROM transaction_types
                WHERE description = ?
            ''', (description,))

            result = cursor.fetchone()

            if result:
                transaction_type_id = result[0]

                # Update the transaction type if category/subcategory changed
                cursor.execute('''
                    UPDATE transaction_types
                    SET type = ?, category = ?, subcategory = ?, normalized_key = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                ''', (type, category, subcategory, normalized_key, transaction_type_id))

                return transaction_type_id
            else:
                # Create new transaction type
                cursor.execute('''
                    INSERT INTO transaction_types (description, type, category, subcategory, normalized_key)
                    VALUES (?, ?, ?, ?, ?)
                ''', (description, type, category, subcategory, normalized_key))

                return cursor.lastrowid

    def backfill_normalized_keys(self) -> int:
        """One-time migration: compute normalized_key for every
        transaction_types row that predates the column (or whose value is
        still blank). No-ops (0 rows touched) once every row has one -
        going forward, get_or_create_transaction_type sets it directly, so
        this only ever has real work to do on the first run after this
        feature ships. Same pattern as backfill_archived_status/
        backfill_net_worth_events - called unconditionally from
        init_database()."""
        self.logger.debug("Entered")
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, description FROM transaction_types
                WHERE normalized_key IS NULL OR normalized_key = ''
            ''')
            rows = cursor.fetchall()
            for row in rows:
                cursor.execute(
                    'UPDATE transaction_types SET normalized_key = ? WHERE id = ?',
                    (normalize_merchant(row['description']), row['id'])
                )
            return len(rows)

    def migrate_bills_utilities_breakdown(self) -> int:
        """One-time migration: split the old single 'Bills & Utilities'
        category into 'Housing' (rent/mortgage), 'Utilities' (electric/gas/
        water/internet/phone), and 'Insurance' (now its own top-level
        category rather than a Bills & Utilities subcategory) - see
        constants.py for the new taxonomy. Also reclassifies a few
        Entertainment/Events rows that are really recreational sports
        (rock climbing, volleyball) into the new 'Sports & Recreation'
        subcategory, matched by known real descriptions rather than a
        blind keyword guess. No-ops once no transaction_types row has the
        old category/subcategory combination, i.e. every run after the
        first - called unconditionally from init_database()."""
        self.logger.debug("Entered")
        # subcategory (as stored under the old category) -> new category.
        # Old "Insurance" rows default to Home/Renters (the common case for
        # something billed alongside a Bills & Utilities statement);
        # specific real descriptions get a more precise subcategory below.
        SUBCATEGORY_TO_NEW_CATEGORY = {
            'Rent': 'Housing',
            'Mortgage': 'Housing',
            'Electric': 'Utilities',
            'Electricity': 'Utilities',
            'Gas': 'Utilities',
            'Water': 'Utilities',
            'Internet': 'Utilities',
            'Phone': 'Utilities',
            'Insurance': 'Insurance',
        }
        INSURANCE_DESCRIPTION_OVERRIDES = {
            'progressive': 'Auto',
        }
        SPORTS_RECREATION_DESCRIPTIONS = {'gravity vault voorhees', 'social sports', 'volleyball'}
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT id, description, subcategory FROM transaction_types WHERE category = 'Bills & Utilities'
                ''')
                rows = cursor.fetchall()
                updated = 0
                for row in rows:
                    old_subcategory = row['subcategory']
                    new_category = SUBCATEGORY_TO_NEW_CATEGORY.get(old_subcategory, 'Utilities')
                    if new_category == 'Insurance':
                        override = INSURANCE_DESCRIPTION_OVERRIDES.get((row['description'] or '').strip().lower())
                        new_subcategory = override or 'Home/Renters'
                    elif old_subcategory == 'Electricity':
                        new_subcategory = 'Electric'
                    else:
                        new_subcategory = old_subcategory
                    cursor.execute(
                        'UPDATE transaction_types SET category = ?, subcategory = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?',
                        (new_category, new_subcategory, row['id'])
                    )
                    updated += 1

                # The custom subcategory registration for "Electric" under
                # the old category needs to move to its new home too, or it
                # would show up as an orphaned option nobody can select.
                cursor.execute('''
                    UPDATE custom_categories SET category = 'Utilities'
                    WHERE category = 'Bills & Utilities' AND subcategory = 'Electric'
                ''')

                cursor.execute('''
                    SELECT id, description FROM transaction_types
                    WHERE category = 'Entertainment' AND subcategory = 'Events'
                ''')
                for row in cursor.fetchall():
                    if (row['description'] or '').strip().lower() in SPORTS_RECREATION_DESCRIPTIONS:
                        cursor.execute(
                            "UPDATE transaction_types SET subcategory = 'Sports & Recreation', updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                            (row['id'],)
                        )
                        updated += 1

                return updated
        except Exception as e:
            self.logger.error(f"Error migrating Bills & Utilities breakdown: {e}")
            return 0

    def migrate_pet_subcategories(self) -> int:
        """One-time migration: the old 'Basic Needs & Toys' Pet subcategory
        becomes 'Food & Litter' (the common case for a general pet-store
        run) - 'Toys & Accessories' is now a separate, more specific
        option for new purchases going forward, see constants.py. No-ops
        once no row has the old subcategory name, i.e. every run after the
        first - called unconditionally from init_database()."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE transaction_types SET subcategory = 'Food & Litter', updated_at = CURRENT_TIMESTAMP
                    WHERE category = 'Pet' AND subcategory = 'Basic Needs & Toys'
                ''')
                return cursor.rowcount
        except Exception as e:
            self.logger.error(f"Error migrating Pet subcategories: {e}")
            return 0

    def add_transaction(self, date: str, amount: float, description: str,
                       type: str, category: str, subcategory: str = None,
                       notes: str = None, import_source_id: int = None) -> bool:
        self.logger.debug("Entered")
        """Add a new transaction"""
        try:
            # Validate inputs
            if type not in VALID_TRANSACTION_TYPES:
                self.logger.error(f"Invalid transaction type: {type}")
                return False

            if amount < 0:
                self.logger.error("Amount must be non-negative")
                return False

            # Parse and validate date
            try:
                datetime.strptime(date, "%Y-%m-%d")
            except ValueError:
                self.logger.error("Invalid date format. Use YYYY-MM-DD")
                return False

            # Get or create transaction type
            transaction_type_id = self.get_or_create_transaction_type(
                description, type, category, subcategory
            )

            # Insert transaction
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO transactions (date, amount, transaction_type_id, notes, import_source_id)
                    VALUES (?, ?, ?, ?, ?)
                ''', (date, amount, transaction_type_id, notes, import_source_id))
                new_id = cursor.lastrowid

            return new_id  # Returns ID on success (truthy), compatible with bool checks

        except Exception as e:
            self.logger.error(f"Error adding transaction: {e}")
            return False

    def associate_transaction_with_source(self, date: str, amount: float,
                                          description: str, import_source_id: int) -> int:
        """Tag an already-existing transaction (matched by date+amount+description,
        the same match used for duplicate detection on import) with an import
        source, without re-inserting it. Used when a re-imported file's rows are
        recognized as duplicates - the existing transaction should still end up
        associated with the credit card/source it was just confirmed to belong to.
        Returns the number of transactions updated (normally 0 or 1).
        """
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE transactions
                    SET import_source_id = ?
                    WHERE id IN (
                        SELECT t.id FROM transactions t
                        JOIN transaction_types tt ON t.transaction_type_id = tt.id
                        WHERE t.date = ? AND t.amount = ? AND tt.description = ?
                    )
                ''', (import_source_id, date, amount, description))
                return cursor.rowcount
        except Exception as e:
            self.logger.error(f"Error associating transaction with source: {e}")
            return 0

    def delete_transaction(self, transaction_id: int) -> bool:
        self.logger.debug("Entered")
        """Delete a transaction by ID"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM transactions WHERE id = ?', (transaction_id,))
                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error deleting transaction: {e}")
            return False

    def delete_all_transactions(self) -> bool:
        self.logger.debug("Entered")
        """Delete all transactions (but keep transaction types)"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM transactions')
            return True
        except Exception as e:
            self.logger.error(f"Error deleting all transactions: {e}")
            return False

    def delete_all_data(self) -> bool:
        self.logger.debug("Entered")
        """Delete all data: transactions, investments, savings accounts, loans, and possessions"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM transactions')
                cursor.execute('DELETE FROM investments')
                cursor.execute('DELETE FROM savings_accounts')
                cursor.execute('DELETE FROM loans')
                cursor.execute('DELETE FROM possessions')
                cursor.execute('DELETE FROM budgets')
            return True
        except Exception as e:
            self.logger.error(f"Error deleting all data: {e}")
            return False

    def update_transaction(self, transaction_id: int, date: str = None,
                          amount: float = None, description: str = None,
                          type: str = None, category: str = None,
                          subcategory: str = None, notes: str = None,
                          import_source_id: int = None,
                          _import_source_id_set: bool = False) -> bool:
        self.logger.debug("Entered")
        """Update an existing transaction. import_source_id is only touched when
        _import_source_id_set is True, so callers can omit it to leave the
        transaction's source unchanged (vs. explicitly clearing it to None)."""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                # Get current transaction
                cursor.execute('''
                    SELECT t.*, tt.description, tt.type, tt.category, tt.subcategory
                    FROM transactions t
                    JOIN transaction_types tt ON t.transaction_type_id = tt.id
                    WHERE t.id = ?
                ''', (transaction_id,))

                current = cursor.fetchone()
                if not current:
                    self.logger.error(f"Transaction {transaction_id} not found")
                    return False

                # Use current values if not provided
                new_date = date or current['date']
                new_amount = amount if amount is not None else current['amount']
                new_description = description or current['description']
                new_type = type or current['type']
                new_category = category or current['category']
                new_subcategory = subcategory if subcategory is not None else current['subcategory']
                new_import_source_id = import_source_id if _import_source_id_set else current['import_source_id']

                # Validate
                if new_type not in VALID_TRANSACTION_TYPES:
                    self.logger.error(f"Invalid transaction type: {new_type}")
                    return False

                if new_amount < 0:
                    self.logger.error("Amount must be non-negative")
                    return False

                # Get or create transaction type
                transaction_type_id = self.get_or_create_transaction_type(
                    new_description, new_type, new_category, new_subcategory
                )

                # Update transaction
                cursor.execute('''
                    UPDATE transactions
                    SET date = ?, amount = ?, transaction_type_id = ?, import_source_id = ?
                    WHERE id = ?
                ''', (new_date, new_amount, transaction_type_id, new_import_source_id, transaction_id))

                return cursor.rowcount > 0

        except Exception as e:
            self.logger.error(f"Error updating transaction: {e}")
            return False

    def bulk_update_transactions(self, transaction_ids: List[int], type: str = None,
                                 category: str = None, subcategory: str = None) -> int:
        """Apply the same type/category/subcategory to multiple transactions
        by id, reusing update_transaction's own "omit a field to leave it
        unchanged" semantics for each one. Each transaction keeps its own
        description, so - same as a single edit already does - this also
        updates the shared transaction_types row for every description
        touched, which other transactions sharing that description pick up
        too, not just the ones selected here.
        Returns how many of the given ids were found and updated."""
        self.logger.debug("Entered")
        updated = 0
        for transaction_id in transaction_ids:
            if self.update_transaction(transaction_id, type=type, category=category, subcategory=subcategory):
                updated += 1
        return updated

    def bulk_delete_transactions(self, transaction_ids: List[int]) -> int:
        """Delete multiple transactions by id in one statement. Returns how
        many were actually deleted (ids that didn't exist are silently
        skipped, same as the DB's own DELETE ... WHERE id IN (...) behavior)."""
        self.logger.debug("Entered")
        if not transaction_ids:
            return 0
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                placeholders = ','.join('?' * len(transaction_ids))
                cursor.execute(f'DELETE FROM transactions WHERE id IN ({placeholders})', transaction_ids)
                return cursor.rowcount
        except Exception as e:
            self.logger.error(f"Error bulk deleting transactions: {e}")
            return 0

    def update_all_similar_transactions(self, description: str, type: str,
                                       category: str, subcategory: str = None,
                                       import_source_id: int = None) -> int:
        """
        Update every transaction with this exact description to have the
        same type/category/subcategory AND import_source_id (source) as
        given - the "Apply to All Similar" action when editing a
        transaction, to propagate a correction across every other
        transaction with the identical description in one step. Always
        applies import_source_id (including clearing it to None if that's
        what's given) rather than treating it as "leave unchanged" -
        unlike the single-transaction update_transaction, there's no
        partial-edit concept here, the whole point is copying one row's
        current values onto all its siblings.
        Returns the number of transactions updated.
        """
        self.logger.debug("Entered")
        try:
            # Get or create the new transaction type
            new_type_id = self.get_or_create_transaction_type(
                description, type, category, subcategory
            )

            with self.get_connection() as conn:
                cursor = conn.cursor()

                # Update all transactions with this description
                cursor.execute('''
                    UPDATE transactions
                    SET transaction_type_id = ?, import_source_id = ?
                    WHERE transaction_type_id IN (
                        SELECT id FROM transaction_types WHERE description = ?
                    )
                ''', (new_type_id, import_source_id, description))
                updated_count = cursor.rowcount

            return updated_count

        except Exception as e:
            self.logger.error(f"Error updating similar transactions: {e}")
            return 0

    def filter_by_date_range(self, date_range: str) -> Tuple[Optional[str], Optional[str]]:
        self.logger.debug("Entered")
        """
        Calculate start and end dates based on date range string.

        Args:
            date_range: One of "All Time", "Last 30 Days", "Last 90 Days",
                       "Last 6 Months", "Last Year"

        Returns:
            Tuple of (start_date, end_date) as strings in 'YYYY-MM-DD' format,
            or (None, None) for "All Time"
        """
        valid_ranges = ["All Time", "Last 30 Days", "Last 90 Days", "Last 6 Months", "Last Year"]

        if date_range not in valid_ranges:
            self.logger.error(f"Invalid date range: {date_range}. Using 'All Time'.")
            date_range = "All Time"

        if date_range == "All Time":
            return None, None

        end_date = datetime.now()

        if date_range == "Last 30 Days":
            start_date = end_date - timedelta(days=30)
        elif date_range == "Last 90 Days":
            start_date = end_date - timedelta(days=90)
        elif date_range == "Last 6 Months":
            start_date = end_date - timedelta(days=180)
        elif date_range == "Last Year":
            start_date = end_date - timedelta(days=365)
        else:
            return None, None

        return start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d')

    def get_transaction(self, date, details, amount):
        self.logger.debug("Entered")
        """Get transactions as pandas DataFrame with date filtering"""
        try:
            with self.get_connection() as conn:
                query = '''
                    SELECT
                        t.id,
                        t.date,
                        t.amount,
                        tt.description,
                        tt.type,
                        tt.category,
                        tt.subcategory,
                        t.notes
                    FROM transactions t
                    JOIN transaction_types tt ON t.transaction_type_id = tt.id
                    WHERE t.date = ? AND t.amount = ? AND tt.description = ?
                '''

                df = pd.read_sql_query(query, conn, params=(date, amount, details), parse_dates=['date'])
                return df

        except Exception as e:
            self.logger.error(f"Error getting transactions dataframe: {e}")
            return pd.DataFrame()

    def get_transactions_df(self, date_range: str = "All Time") -> pd.DataFrame:
        self.logger.debug("Entered")
        """Get transactions as pandas DataFrame with date filtering. amount is
        always the original/gross value (what was actually charged - used for
        credit card points/cash back and the CSV export/round-trip format);
        net_amount subtracts anything logged in reimbursements, and is what
        dashboard/budget/spending aggregations should sum instead."""
        try:
            with self.get_connection() as conn:
                query = '''
                    SELECT
                        t.id,
                        t.date,
                        t.amount,
                        tt.description,
                        tt.type,
                        tt.category,
                        tt.subcategory,
                        t.notes,
                        t.import_source_id,
                        s.name as source,
                        COALESCE(r.reimbursed_total, 0) as reimbursed_total,
                        t.amount - COALESCE(r.reimbursed_total, 0) as net_amount
                    FROM transactions t
                    JOIN transaction_types tt ON t.transaction_type_id = tt.id
                    LEFT JOIN import_sources s ON s.id = t.import_source_id
                    LEFT JOIN (
                        SELECT transaction_id, SUM(amount) as reimbursed_total
                        FROM reimbursements
                        GROUP BY transaction_id
                    ) r ON r.transaction_id = t.id
                '''

                # Add date filtering
                start_date, end_date = self.filter_by_date_range(date_range)
                if start_date and end_date:
                    query += f" WHERE t.date >= '{start_date}' AND t.date <= '{end_date}'"
                elif start_date:
                    query += f" WHERE t.date >= '{start_date}'"
                elif end_date:
                    query += f" WHERE t.date <= '{end_date}'"
                query += " ORDER BY t.date DESC"
                df = pd.read_sql_query(query, conn, parse_dates=['date'])
                return df

        except Exception as e:
            self.logger.error(f"Error getting transactions dataframe: {e}")
            return pd.DataFrame()

    def get_transaction_types_df(self) -> pd.DataFrame:
        self.logger.debug("Entered")
        """Get all transaction types as DataFrame"""
        try:
            with self.get_connection() as conn:
                df = pd.read_sql_query('''
                    SELECT * FROM transaction_types ORDER BY description
                ''', conn)
                return df
        except Exception as e:
            self.logger.error(f"Error getting transaction types: {e}")
            return pd.DataFrame()

    def get_financial_summary(self, date_range: str = "All Time") -> Dict:
        self.logger.debug("Entered")
        """Calculate financial summary statistics"""
        df = self.get_transactions_df(date_range)

        if df.empty:
            return {
                'total_income': 0,
                'total_expenses': 0,
                'total_savings': 0,
                'net_income': 0,
                'savings_rate': 0,
                'avg_monthly_income': 0,
                'avg_monthly_expenses': 0,
                'avg_monthly_savings': 0
            }

        income_df = df[df['type'] == 'Income']
        expense_df = df[df['type'] == 'Expense']
        savings_df = df[df['type'] == 'Contribution']

        total_income = income_df['amount'].sum() if not income_df.empty else 0
        total_expenses = expense_df['amount'].sum() if not expense_df.empty else 0
        total_savings = savings_df['amount'].sum() if not savings_df.empty else 0

        # Net income = Income - Expenses - Savings
        net_income = total_income - total_expenses - total_savings

        # Savings rate = Savings / Income (if income > 0)
        savings_rate = (total_savings / total_income * 100) if total_income > 0 else 0

        # Calculate monthly averages
        if len(df) > 1:
            months = (df['date'].max() - df['date'].min()).days / 30.44
            months = max(months, 1)
        else:
            months = 1

        return {
            'total_income': total_income,
            'total_expenses': total_expenses,
            'total_savings': total_savings,
            'net_income': net_income,
            'savings_rate': savings_rate,
            'avg_monthly_income': total_income / months,
            'avg_monthly_expenses': total_expenses / months,
            'avg_monthly_savings': total_savings / months
        }

    def get_savings_rate_history(self) -> List[Dict]:
        self.logger.debug("Entered")
        """Monthly savings rate (% of income saved) over time - Contribution
        amount / Income amount per calendar month, the same ratio
        get_financial_summary computes as a single all-time aggregate,
        broken out here as a time series for trend charting.

        "Contribution" here is the union of two otherwise-unlinked sources,
        so money tracked either way counts without having to be entered
        twice: type='Contribution' transactions (the day-to-day transaction
        ledger), AND event_type='contribution' entries logged against a
        savings account via Account Activity (self.get_account_transactions,
        from AccountTransactionsMixin - available here since DataManager
        composes every repository mixin onto one instance). Other
        account_transactions event types are deliberately excluded:
        'adjustment' is a balance correction/reconciliation, not necessarily
        new money saved out of income, and 'interest'/'withdrawal' aren't
        contributions either."""
        df = self.get_transactions_df("All Time")

        account_contributions_by_month: Dict[str, float] = {}
        for event in self.get_account_transactions(account_type='savings'):
            if event['event_type'] != 'contribution':
                continue
            month = str(event['date'])[:7]
            account_contributions_by_month[month] = account_contributions_by_month.get(month, 0.0) + event['amount']

        if df.empty and not account_contributions_by_month:
            return []

        pivot = None
        if not df.empty:
            df = df.copy()
            df['month'] = df['date'].dt.strftime('%Y-%m')
            pivot = df.groupby(['month', 'type'])['amount'].sum().unstack(fill_value=0)

        months = set(account_contributions_by_month.keys())
        if pivot is not None:
            months |= set(pivot.index)

        results = []
        for month in sorted(months):
            income = float(pivot.loc[month].get('Income', 0)) if pivot is not None and month in pivot.index else 0.0
            tx_contributions = float(pivot.loc[month].get('Contribution', 0)) if pivot is not None and month in pivot.index else 0.0
            contributions = tx_contributions + account_contributions_by_month.get(month, 0.0)
            savings_rate = (contributions / income * 100) if income > 0 else 0
            results.append({
                'month': month,
                'income': income,
                'contributions': contributions,
                'savings_rate': savings_rate,
            })
        return results

    def get_category_breakdown(self, transaction_type: str,
                              date_range: str = "All Time") -> pd.Series:
        self.logger.debug("Entered")
        """Get category breakdown for specific transaction type"""
        if transaction_type not in VALID_TRANSACTION_TYPES:
            self.logger.error(f"Invalid transaction type: {transaction_type}")
            return pd.Series()

        df = self.get_transactions_df(date_range)

        if df.empty:
            return pd.Series()

        filtered_df = df[df['type'] == transaction_type]
        if filtered_df.empty:
            return pd.Series()

        return filtered_df.groupby('category')['amount'].sum().sort_values(ascending=False)

    def get_savings_breakdown(self, date_range: str = "All Time") -> Dict:
        self.logger.debug("Entered")
        """Get detailed breakdown of retirement/savings by category"""
        df = self.get_transactions_df(date_range)

        if df.empty:
            return {}

        savings_df = df[df['type'] == 'Contribution']
        if savings_df.empty:
            return {}

        breakdown = savings_df.groupby('category')['amount'].sum().to_dict()
        breakdown['total'] = sum(breakdown.values())

        return breakdown

    def import_transactions(self, transactions: List[Dict]) -> Tuple[int, int]:
        self.logger.debug("Entered")
        """
        Import multiple transactions.
        Auto-adds missing categories/subcategories as custom categories.
        Returns (success_count, failure_count)
        """
        success_count = 0
        failure_count = 0

        for txn in transactions:
            try:
                # Extract fields
                date = txn.get('date', datetime.now().strftime('%Y-%m-%d'))
                amount = txn.get('amount', 0)
                description = txn.get('description', '')
                txn_type = txn.get('type', '')
                category = txn.get('category', '')
                subcategory = txn.get('subcategory') or txn.get('subcategory')
                notes = txn.get('notes')

                # Auto-add missing category/subcategory as custom if needed
                if txn_type and category and category != '???':
                    self._ensure_category_exists(txn_type, category, subcategory)

                if self.add_transaction(date, amount, description, txn_type,
                                       category, subcategory, notes):
                    success_count += 1
                else:
                    failure_count += 1

            except Exception as e:
                self.logger.error(f"Error importing transaction: {e}")
                failure_count += 1

        return success_count, failure_count

    def _ensure_category_exists(self, transaction_type: str, category: str, subcategory: str = None):
        """Ensure a category/subcategory exists, adding as custom if needed."""
        self.logger.debug("Entered")

        # Get default categories for this type
        if transaction_type == "Income":
            default_cats = INCOME_CATEGORIES
            default_subcats = INCOME_SUBCATEGORIES
        elif transaction_type == "Expense":
            default_cats = EXPENSE_CATEGORIES
            default_subcats = EXPENSE_SUBCATEGORIES
        elif transaction_type == "Contribution":
            default_cats = CONTRIBUTION_CATEGORIES
            default_subcats = CONTRIBUTION_SUBCATEGORIES
        else:
            return

        # Check if category exists (default or custom)
        if category not in default_cats:
            custom_cats = self.get_custom_categories(transaction_type)
            if category not in custom_cats:
                # Add as custom category (default to monthly budget period for expenses)
                self.add_custom_category(transaction_type, category, 'monthly')
                self.logger.info(f"Auto-added custom category '{category}' for {transaction_type}")

        # Check if subcategory exists (if provided)
        if subcategory and subcategory != '???':
            default_subcat_list = default_subcats.get(category, [])
            if subcategory not in default_subcat_list:
                custom_subcats = self.get_custom_subcategories(transaction_type, category)
                if subcategory not in custom_subcats:
                    # Add as custom subcategory
                    self.add_custom_subcategory(transaction_type, category, subcategory)
                    self.logger.info(f"Auto-added custom subcategory '{subcategory}' under '{category}'")

    def learn_from_existing_data(self):
        self.logger.debug("Entered")
        """
        Deprecated: This method is no longer needed as we use transaction_types table.
        Kept for backward compatibility but does nothing.
        """
        pass

    def _get_normalized_candidates(self, cursor, transaction_type: str = None) -> List[Dict]:
        """Every known (normalized_key, description, type, category,
        subcategory) row, optionally scoped by type - fetched once and
        reused across an entire batch of fuzzy lookups rather than re-querying
        per description. Rows with no normalized_key (shouldn't happen once
        backfill_normalized_keys has run, but defensive) or no category
        (real historical rows that predate category prediction entirely -
        confirmed ~118 of them in the live data - matching into one would
        just hand back another blank category) are excluded."""
        if transaction_type:
            cursor.execute('''
                SELECT normalized_key, description, type, category, subcategory
                FROM transaction_types
                WHERE type = ? AND normalized_key IS NOT NULL AND normalized_key != ''
                  AND category IS NOT NULL AND category != ''
            ''', (transaction_type,))
        else:
            cursor.execute('''
                SELECT normalized_key, description, type, category, subcategory
                FROM transaction_types
                WHERE normalized_key IS NOT NULL AND normalized_key != ''
                  AND category IS NOT NULL AND category != ''
            ''')
        return [dict(row) for row in cursor.fetchall()]

    def _fuzzy_match_merchant(self, merchant_key: str, candidates: List[Dict]) -> Optional[Dict]:
        """Best-scoring candidate by normalized-key similarity (difflib),
        above FUZZY_MATCH_THRESHOLD - lowest-confidence tier, only consulted
        once exact description/normalized-key/substring matching all miss."""
        if not merchant_key:
            return None
        best_row = None
        best_score = 0.0
        for row in candidates:
            score = difflib.SequenceMatcher(None, merchant_key, row['normalized_key']).ratio()
            if score > best_score:
                best_score = score
                best_row = row
        if best_row and best_score >= FUZZY_MATCH_THRESHOLD:
            return best_row
        return None

    def _predict_transaction_type_with_cursor(self, cursor, description: str, transaction_type: str = None,
                                               fuzzy_candidates: Optional[List[Dict]] = None) -> Optional[Dict]:
        """Core match logic shared by predict_transaction_type (single) and
        predict_transaction_types_batch (many descriptions, one connection).
        Tiered, cheapest/most-confident first - see
        IMPORT_CATEGORIZATION_PLAN.html §4-5 for the design:

        1. Exact description match (case-insensitive) - always wins
           regardless of length, so a short, coincidentally-matching
           substring elsewhere can never outrank a true repeat.
        2. Exact normalized-merchant-key match - resolves store-number/POS-
           prefix variance ("SHELL 10001414001" vs a prior "SHELL 55").
        3. Bidirectional substring match (the original matcher) - either a
           previously-seen description contains the new one, or vice versa,
           for whatever normalization doesn't catch. Real bank descriptions
           can be a short recurring label (e.g. "Liberty") or a long one-off
           string with a per-transaction suffix (e.g. an Amazon order ID), so
           both directions are tried; shortest stored description wins ties.
        4. Fuzzy normalized-key similarity (difflib) - lowest confidence,
           only tried once 1-3 all miss.

        Every hit is tagged with a 'confidence' key ('exact' | 'normalized' |
        'fuzzy' - tier 3 is reported as 'normalized' too, since both are
        still rule-based/deterministic rather than scored heuristics).
        """
        # A trivially short/empty description is never a useful match anchor
        # in either direction - an empty stored description in particular
        # would make "? LIKE '%' || description || '%'" degrade to '%%',
        # which matches literally every incoming description in SQLite.
        if not description or len(description.strip()) < 3:
            return None

        normalized_desc = description.lower().strip()
        merchant_key = normalize_merchant(description)
        type_clause = ' AND type = ?' if transaction_type else ''
        type_params: Tuple = (transaction_type,) if transaction_type else ()

        def row_to_prediction(row, confidence: str) -> Dict:
            return {
                'description': row['description'],
                'type': row['type'],
                'category': row['category'],
                'subcategory': row['subcategory'],
                'confidence': confidence,
            }

        # A historical row with no category of its own (real data: ~118 rows
        # that predate category prediction entirely, saved blank via the
        # add-transaction form or an old import flow) is excluded from every
        # tier below - matching into one would just hand back another blank
        # category "confidently" instead of correctly falling through to the
        # next tier (or to no match at all).
        has_category_clause = " AND category IS NOT NULL AND category != ''"

        # Tier 1: exact description match.
        cursor.execute(f'''
            SELECT description, type, category, subcategory FROM transaction_types
            WHERE LOWER(description) = ?{type_clause}{has_category_clause}
            LIMIT 1
        ''', (normalized_desc, *type_params))
        result = cursor.fetchone()
        if result:
            return row_to_prediction(result, 'exact')

        # Tier 2: exact normalized-merchant-key match.
        if merchant_key:
            cursor.execute(f'''
                SELECT description, type, category, subcategory FROM transaction_types
                WHERE normalized_key = ?{type_clause}{has_category_clause}
                ORDER BY LENGTH(description) ASC
                LIMIT 1
            ''', (merchant_key, *type_params))
            result = cursor.fetchone()
            if result:
                return row_to_prediction(result, 'normalized')

        # Tier 3: bidirectional substring match (original matcher).
        pattern = f'%{normalized_desc}%'
        cursor.execute(f'''
            SELECT description, type, category, subcategory FROM transaction_types
            WHERE LENGTH(description) >= 3
              AND (LOWER(description) LIKE ? OR ? LIKE '%' || LOWER(description) || '%'){type_clause}{has_category_clause}
            ORDER BY LENGTH(description) ASC
            LIMIT 1
        ''', (pattern, normalized_desc, *type_params))
        result = cursor.fetchone()
        if result:
            return row_to_prediction(result, 'normalized')

        # Tier 4: fuzzy normalized-key similarity.
        candidates = fuzzy_candidates if fuzzy_candidates is not None else self._get_normalized_candidates(cursor, transaction_type)
        fuzzy_row = self._fuzzy_match_merchant(merchant_key, candidates)
        if fuzzy_row:
            return row_to_prediction(fuzzy_row, 'fuzzy')

        return None

    def predict_transaction_type(self, description: str, transaction_type: str = None) -> Optional[Dict]:
        self.logger.debug("Entered")
        """
        Predict transaction type details based on description matching.

        Args:
            description: The transaction description to match
            transaction_type: Optional filter by type ('Income', 'Expense', 'Contribution')

        Returns:
            Dictionary with type, category, subcategory, confidence, and
            full description, or None if no match
        """
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                return self._predict_transaction_type_with_cursor(cursor, description, transaction_type)
        except Exception as e:
            self.logger.error(f"Error predicting transaction type: {e}")
            return None

    def predict_transaction_types_batch(self, descriptions: List[str], transaction_type: str = None) -> Dict[str, Optional[Dict]]:
        """Same matching as predict_transaction_type, for many descriptions
        over one connection - used by CSV import preview, which may need a
        prediction for dozens/hundreds of rows at once. Fuzzy-match
        candidates are fetched once and reused across the whole batch rather
        than once per description."""
        self.logger.debug("Entered")
        results: Dict[str, Optional[Dict]] = {}
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                fuzzy_candidates = self._get_normalized_candidates(cursor, transaction_type)
                for description in set(descriptions):
                    results[description] = self._predict_transaction_type_with_cursor(
                        cursor, description, transaction_type, fuzzy_candidates=fuzzy_candidates
                    )
        except Exception as e:
            self.logger.error(f"Error batch-predicting transaction types: {e}")
        return results

    def search_transaction_types(self, search_term: str, transaction_type: str = None, limit: int = 10) -> List[Dict]:
        self.logger.debug("Entered")
        """
        Search for transaction types by description.

        Args:
            search_term: Search term to match against descriptions
            transaction_type: Optional filter by type
            limit: Maximum number of results to return

        Returns:
            List of matching transaction type dictionaries
        """
        if not search_term:
            return []

        normalized_term = search_term.lower().strip()

        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                if transaction_type:
                    query = '''
                        SELECT id, description, type, category, subcategory
                        FROM transaction_types
                        WHERE type = ? AND LOWER(description) LIKE ?
                        ORDER BY LENGTH(description) ASC
                        LIMIT ?
                    '''
                    cursor.execute(query, (transaction_type, f'%{normalized_term}%', limit))
                else:
                    query = '''
                        SELECT id, description, type, category, subcategory
                        FROM transaction_types
                        WHERE LOWER(description) LIKE ?
                        ORDER BY LENGTH(description) ASC
                        LIMIT ?
                    '''
                    cursor.execute(query, (f'%{normalized_term}%', limit))

                results = []
                for row in cursor.fetchall():
                    results.append({
                        'id': row['id'],
                        'description': row['description'],
                        'type': row['type'],
                        'category': row['category'],
                        'subcategory': row['subcategory']
                    })

                return results

        except Exception as e:
            self.logger.error(f"Error searching transaction types: {e}")
            return []

    def get_categories(self, type: str) -> List[str]:
        self.logger.debug("Entered")
        """Get all categories for a transaction type (default + custom + used in transactions)"""
        try:
            # Get all categories (default + custom)
            all_cats = set(self.get_all_categories(type))

            # Also include any categories from existing transactions
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT DISTINCT category
                    FROM transaction_types
                    WHERE type = ?
                ''', (type,))
                for row in cursor.fetchall():
                    if row[0] and row[0] != '???':
                        all_cats.add(row[0])

            return sorted(list(all_cats))
        except Exception as e:
            self.logger.error(f"Error getting categories: {e}")
            return self.get_all_categories(type)

    def get_subcategories(self, type: str, category: str) -> List[str]:
        self.logger.debug("Entered")
        """Get all subcategories for a type and category (default + custom + used in transactions)"""
        try:
            # Get all subcategories (default + custom)
            all_subcats = set(self.get_all_subcategories(type, category))

            # Also include any subcategories from existing transactions
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT DISTINCT subcategory
                    FROM transaction_types
                    WHERE type = ? AND category = ? AND subcategory IS NOT NULL
                ''', (type, category))
                for row in cursor.fetchall():
                    if row[0] and row[0] != '???':
                        all_subcats.add(row[0])

            return sorted(list(all_subcats))
        except Exception as e:
            self.logger.error(f"Error getting subcategories: {e}")
            return self.get_all_subcategories(type, category)

    def get_transaction_by_id(self, transaction_id: int) -> Optional[Dict]:
        """Get a single transaction by ID"""
        self.logger.debug(f"Getting transaction id={transaction_id}")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT t.id, t.date, t.amount, tt.description, tt.type, tt.category, tt.subcategory
                    FROM transactions t
                    JOIN transaction_types tt ON t.transaction_type_id = tt.id
                    WHERE t.id = ?
                ''', (transaction_id,))
                row = cursor.fetchone()
                if row:
                    return {
                        'id': row[0],
                        'date': row[1],
                        'amount': row[2],
                        'description': row[3],
                        'type': row[4],
                        'category': row[5],
                        'subcategory': row[6]
                    }
                return None
        except Exception as e:
            self.logger.error(f"Error getting transaction by id: {e}")
            return None
