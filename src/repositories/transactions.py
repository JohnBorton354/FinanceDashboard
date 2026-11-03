"""
Transactions Repository
CRUD and querying for transactions and transaction_types (category mapping),
plus category/subcategory lookups derived from the transactions table.
"""

import pandas as pd
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple

from constants import *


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
                    SET type = ?, category = ?, subcategory = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                ''', (type, category, subcategory, transaction_type_id))

                return transaction_type_id
            else:
                # Create new transaction type
                cursor.execute('''
                    INSERT INTO transaction_types (description, type, category, subcategory)
                    VALUES (?, ?, ?, ?)
                ''', (description, type, category, subcategory))

                return cursor.lastrowid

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
                                       category: str, subcategory: str = None) -> int:
        """
        Update all transactions with matching description to have new type/category/subcategory.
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
                    SET transaction_type_id = ?
                    WHERE transaction_type_id IN (
                        SELECT id FROM transaction_types WHERE description = ?
                    )
                ''', (new_type_id, description))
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
                        t.notes,
                        t.import_source_id,
                        s.name as source
                    FROM transactions t
                    JOIN transaction_types tt ON t.transaction_type_id = tt.id
                    LEFT JOIN import_sources s ON s.id = t.import_source_id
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

    def _predict_transaction_type_with_cursor(self, cursor, description: str, transaction_type: str = None) -> Optional[Dict]:
        """Core match logic shared by predict_transaction_type (single) and
        predict_transaction_types_batch (many descriptions, one connection).
        Matches bidirectionally - either a previously-seen description
        contains the new one, or the new one contains a previously-seen one
        - since real bank descriptions can be a short recurring label (e.g.
        "Liberty") or a long one-off string with a unique per-transaction
        suffix (e.g. an Amazon order ID) that a one-directional substring
        match would miss. Shortest stored description wins, as a proxy for
        "most general/likely merchant name" over a longer coincidental match.
        """
        # A trivially short/empty description is never a useful match anchor
        # in either direction - an empty stored description in particular
        # would make "? LIKE '%' || description || '%'" degrade to '%%',
        # which matches literally every incoming description in SQLite.
        if not description or len(description.strip()) < 3:
            return None

        normalized_desc = description.lower().strip()
        pattern = f'%{normalized_desc}%'
        min_len = 3

        if transaction_type:
            query = '''
                SELECT description, type, category, subcategory
                FROM transaction_types
                WHERE type = ? AND LENGTH(description) >= ?
                  AND (LOWER(description) LIKE ? OR ? LIKE '%' || LOWER(description) || '%')
                ORDER BY LENGTH(description) ASC
                LIMIT 1
            '''
            cursor.execute(query, (transaction_type, min_len, pattern, normalized_desc))
        else:
            query = '''
                SELECT description, type, category, subcategory
                FROM transaction_types
                WHERE LENGTH(description) >= ?
                  AND (LOWER(description) LIKE ? OR ? LIKE '%' || LOWER(description) || '%')
                ORDER BY LENGTH(description) ASC
                LIMIT 1
            '''
            cursor.execute(query, (min_len, pattern, normalized_desc))

        result = cursor.fetchone()
        if result:
            return {
                'description': result['description'],
                'type': result['type'],
                'category': result['category'],
                'subcategory': result['subcategory'],
            }
        return None

    def predict_transaction_type(self, description: str, transaction_type: str = None) -> Optional[Dict]:
        self.logger.debug("Entered")
        """
        Predict transaction type details based on description matching.

        Args:
            description: The transaction description to match
            transaction_type: Optional filter by type ('Income', 'Expense', 'Contribution')

        Returns:
            Dictionary with type, category, subcategory, and full description, or None if no match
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
        prediction for dozens/hundreds of rows at once."""
        self.logger.debug("Entered")
        results: Dict[str, Optional[Dict]] = {}
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                for description in set(descriptions):
                    results[description] = self._predict_transaction_type_with_cursor(cursor, description, transaction_type)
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
