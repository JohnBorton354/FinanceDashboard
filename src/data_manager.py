"""
Data Manager - SQLite Version
Handles all financial data operations using SQLite database with multiple tables:

Transaction Management:
- transaction_types: Stores unique transaction type definitions (category mappings)
- transactions: Stores individual transaction records with foreign key to transaction_types

Asset Management:
- possessions: Tracks physical assets (vehicles, electronics, etc.)
- investments: Tracks investment accounts (401k, IRA, stocks, etc.)
- savings_accounts: Tracks savings/checking accounts
- loans: Tracks debts and loans (mortgages, auto loans, etc.)
"""

import sqlite3
import pandas as pd
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
from contextlib import contextmanager
from Logger import *

from constants import *
from database_schema import (
    TABLES, INDEXES, MIGRATIONS, TABLE_CREATION_ORDER,
    get_all_create_table_sql, get_all_create_index_sql
)

# Valid date range options

def get_app_base_path() -> str:
    """Get the base path for app data folders.

    For executables: directory containing the executable
    For development: current working directory
    """
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    else:
        return os.getcwd()
    
def get_logs_path(filename: str) -> str:
    """Get path for log files in the Logs subfolder.

    Creates the Logs folder if it doesn't exist.
    """
    base_path = get_app_base_path()
    logs_folder = os.path.join(base_path, "Logs")

    # Create Logs folder if it doesn't exist
    if not os.path.exists(logs_folder):
        os.makedirs(logs_folder)

    return os.path.join(logs_folder, filename)


def get_data_path(filename: str) -> str:
    """Get path for data files (database) in the Database subfolder.

    If filename is already an absolute path, returns it directly.
    Otherwise, creates the Database folder if it doesn't exist and returns path within it.
    """
    # If already an absolute path, use it directly
    if os.path.isabs(filename):
        return filename

    base_path = get_app_base_path()
    db_folder = os.path.join(base_path, "Database")

    # Create Database folder if it doesn't exist
    if not os.path.exists(db_folder):
        os.makedirs(db_folder)

    return os.path.join(db_folder, filename)

class DataManager:
    """Manages transaction data using SQLite database"""
    
    # Valid transaction types
    
    def __init__(self, db_file: str = "finance_data.db"):
        self.db_file = db_file
        self.logger = Logger.get_instance()
        self.logger.debug("Entered")
        self.init_database()
    
    @contextmanager
    def get_connection(self):
        """Context manager for database connections"""
        conn = sqlite3.connect(get_data_path(self.db_file))
        conn.row_factory = sqlite3.Row  # Enable column access by name
        try:
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            raise e
        finally:
            conn.close()
    
    def init_database(self):
        """Initialize database schema with all tables using centralized schema definitions"""
        self.logger.debug("Entered")
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # Create all tables from schema definitions (in correct order for FK constraints)
            for sql in get_all_create_table_sql():
                try:
                    cursor.execute(sql)
                except sqlite3.OperationalError as e:
                    self.logger.debug(f"Table creation note: {e}")

            # Create all indexes from schema definitions
            for sql in get_all_create_index_sql():
                try:
                    cursor.execute(sql)
                except sqlite3.OperationalError as e:
                    self.logger.debug(f"Index creation note: {e}")

            # Apply migrations for existing databases (add columns if missing)
            self._apply_schema_migrations(conn)

            # Add date columns to asset/liability tables if they don't exist
            self._add_date_columns_to_assets(conn)

            # Add monthly_contribution columns for forecast planning
            self._add_monthly_contribution_columns(conn)

    def _apply_schema_migrations(self, conn):
        """Apply schema migrations to add missing columns to existing tables"""
        cursor = conn.cursor()

        for migration in MIGRATIONS:
            try:
                # Check if column already exists
                cursor.execute(f"PRAGMA table_info({migration.table})")
                columns = [col[1] for col in cursor.fetchall()]

                if migration.column not in columns:
                    cursor.execute(migration.to_sql())
                    self.logger.info(f"Migration: Added {migration.column} to {migration.table}")
            except sqlite3.OperationalError as e:
                # Column already exists or table doesn't exist yet
                self.logger.debug(f"Migration note for {migration.table}.{migration.column}: {e}")

    def _populate_default_transaction_types(self, conn):
        self.logger.debug("Entered")
        """Populate transaction_types table with all possible combinations"""
        cursor = conn.cursor()

        # Check if table already has data
        cursor.execute('SELECT COUNT(*) FROM transaction_types')
        count = cursor.fetchone()[0]

        # if count > 0:
        #     # Already populated, skip
        #     return

        # Income combinations
        for category in INCOME_CATEGORIES:
            subcategories = INCOME_SUBCATEGORIES.get(category, [])
            if subcategories:
                for subcategory in subcategories:
                    description = f"Income - {category} - {subcategory}"
                    try:
                        cursor.execute('''
                            INSERT OR IGNORE INTO transaction_types (description, type, category, subcategory)
                            VALUES (?, ?, ?, ?)
                        ''', (description, 'Income', category, subcategory))
                    except Exception as e:
                        self.logger.error(f"Error inserting {description}: {e}")
            else:
                # Category with no subcategories
                description = f"Income - {category}"
                try:
                    cursor.execute('''
                        INSERT OR IGNORE INTO transaction_types (description, type, category, subcategory)
                        VALUES (?, ?, ?, ?)
                    ''', (description, 'Income', category, None))
                except Exception as e:
                    self.logger.error(f"Error inserting {description}: {e}")

        # Expense combinations
        for category in EXPENSE_CATEGORIES:
            subcategories = EXPENSE_SUBCATEGORIES.get(category, [])
            if subcategories:
                for subcategory in subcategories:
                    description = f"Expense - {category} - {subcategory}"
                    try:
                        cursor.execute('''
                            INSERT OR IGNORE INTO transaction_types (description, type, category, subcategory)
                            VALUES (?, ?, ?, ?)
                        ''', (description, 'Expense', category, subcategory))
                    except Exception as e:
                        self.logger.error(f"Error inserting {description}: {e}")
            else:
                # Category with no subcategories
                description = f"Expense - {category}"
                try:
                    cursor.execute('''
                        INSERT OR IGNORE INTO transaction_types (description, type, category, subcategory)
                        VALUES (?, ?, ?, ?)
                    ''', (description, 'Expense', category, None))
                except Exception as e:
                    self.logger.error(f"Error inserting {description}: {e}")

        # Contribution combinations
        for category in CONTRIBUTION_CATEGORIES:
            subcategories = CONTRIBUTION_SUBCATEGORIES.get(category, [])
            if subcategories:
                for subcategory in subcategories:
                    description = f"Contribution - {category} - {subcategory}"
                    try:
                        cursor.execute('''
                            INSERT OR IGNORE INTO transaction_types (description, type, category, subcategory)
                            VALUES (?, ?, ?, ?)
                        ''', (description, 'Contribution', category, subcategory))
                    except Exception as e:
                        self.logger.error(f"Error inserting {description}: {e}")
            else:
                # Category with no subcategories
                description = f"Contribution - {category}"
                try:
                    cursor.execute('''
                        INSERT OR IGNORE INTO transaction_types (description, type, category, subcategory)
                        VALUES (?, ?, ?, ?)
                    ''', (description, 'Contribution', category, None))
                except Exception as e:
                    self.logger.error(f"Error inserting {description}: {e}")

        conn.commit()

        # Count how many were inserted
        cursor.execute('SELECT COUNT(*) FROM transaction_types')
        total = cursor.fetchone()[0]
        cursor.execute('SELECT * FROM transaction_types')
        res = cursor.fetchall()

    def _add_date_columns_to_assets(self, conn):
        self.logger.debug("Entered")
        """Add date columns to asset/liability tables if they don't exist"""
        cursor = conn.cursor()

        # Add acquisition_date to investments
        try:
            cursor.execute('ALTER TABLE investments ADD COLUMN acquisition_date DATE')
            self.logger.info("Added acquisition_date column to investments table")
        except sqlite3.OperationalError:
            # Column already exists
            pass

        # Add opened_date to savings_accounts
        try:
            cursor.execute('ALTER TABLE savings_accounts ADD COLUMN opened_date DATE')
            self.logger.info("Added opened_date column to savings_accounts table")
        except sqlite3.OperationalError:
            # Column already exists
            pass

        # Add origination_date to loans
        try:
            cursor.execute('ALTER TABLE loans ADD COLUMN origination_date DATE')
            self.logger.info("Added origination_date column to loans table")
        except sqlite3.OperationalError:
            # Column already exists
            pass

        conn.commit()

    def _add_monthly_contribution_columns(self, conn):
        """Add monthly_contribution columns for forecast planning"""
        self.logger.debug("Entered")
        cursor = conn.cursor()

        # Add monthly_contribution to investments
        try:
            cursor.execute('ALTER TABLE investments ADD COLUMN monthly_contribution REAL DEFAULT 0')
            self.logger.info("Added monthly_contribution column to investments table")
        except sqlite3.OperationalError:
            # Column already exists
            pass

        # Add monthly_contribution to savings_accounts
        try:
            cursor.execute('ALTER TABLE savings_accounts ADD COLUMN monthly_contribution REAL DEFAULT 0')
            self.logger.info("Added monthly_contribution column to savings_accounts table")
        except sqlite3.OperationalError:
            # Column already exists
            pass

        # Add monthly_contribution to loans
        try:
            cursor.execute('ALTER TABLE loans ADD COLUMN monthly_contribution REAL DEFAULT 0')
            self.logger.info("Added monthly_contribution column to loans table")
        except sqlite3.OperationalError:
            # Column already exists
            pass

        conn.commit()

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
                       notes: str = None) -> bool:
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
                    INSERT INTO transactions (date, amount, transaction_type_id, notes)
                    VALUES (?, ?, ?, ?)
                ''', (date, amount, transaction_type_id, notes))
                new_id = cursor.lastrowid

            return new_id  # Returns ID on success (truthy), compatible with bool checks
            
        except Exception as e:
            self.logger.error(f"Error adding transaction: {e}")
            return False
    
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
                          subcategory: str = None, notes: str = None) -> bool:
        self.logger.debug("Entered")
        """Update an existing transaction"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                
                query = '''
                    SELECT t.*, tt.description, tt.type, tt.category, tt.subcategory
                    FROM transactions t
                    JOIN transaction_types tt ON t.transaction_type_id = tt.id
                    WHERE t.id = {}
                '''.format(transaction_id)
                # Get current transaction
                cursor.execute(query)
                
                current = cursor.fetchone()
                if not current:
                    self.logger.error(f"Transaction {transaction_id} not found")
                    self.logger.error("Using query: \n{}".format(query))
                    return False
                
                # Use current values if not provided
                new_date = date or current['date']
                new_amount = amount if amount is not None else current['amount']
                new_description = description or current['description']
                new_type = type or current['type']
                new_category = category or current['category']
                new_subcategory = subcategory if subcategory is not None else current['subcategory']
                new_notes = notes if notes is not None else current['notes']
                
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
                query = '''
                    UPDATE transactions 
                    SET date = '{}', amount = '{}', transaction_type_id = '{}' WHERE id = '{}'
                '''.format(new_date, new_amount, transaction_type_id, transaction_id)
                cursor.execute(query)
                
                return cursor.rowcount > 0
                
        except Exception as e:
            self.logger.error(f"Error updating transaction: {e}")
            return False
    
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
                query = '''
                    UPDATE transactions 
                    SET transaction_type_id = '{}'
                    WHERE transaction_type_id IN (
                        SELECT id FROM transaction_types WHERE description = '{}'
                    )
                '''.format(new_type_id, description)
                cursor.execute(query)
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
                    WHERE t.date = '{}' AND t.amount = '{}' AND tt.description = "{}"
                '''.format(date, amount, details)
            
                df = pd.read_sql_query(query, conn, parse_dates=['date'])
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
                        t.notes
                    FROM transactions t
                    JOIN transaction_types tt ON t.transaction_type_id = tt.id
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
        if not description:
            return None

        # Normalize description for matching
        normalized_desc = description.lower().strip()

        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                # Build query to find best match
                if transaction_type:
                    query = '''
                        SELECT description, type, category, subcategory
                        FROM transaction_types
                        WHERE type = ? AND LOWER(description) LIKE ?
                        ORDER BY LENGTH(description) ASC
                        LIMIT 1
                    '''
                    cursor.execute(query, (transaction_type, f'%{normalized_desc}%'))
                else:
                    query = '''
                        SELECT description, type, category, subcategory
                        FROM transaction_types
                        WHERE LOWER(description) LIKE ?
                        ORDER BY LENGTH(description) ASC
                        LIMIT 1
                    '''
                    cursor.execute(query, (f'%{normalized_desc}%',))

                result = cursor.fetchone()

                if result:
                    return {
                        'description': result['description'],
                        'type': result['type'],
                        'category': result['category'],
                        'subcategory': result['subcategory']
                    }

        except Exception as e:
            self.logger.error(f"Error predicting transaction type: {e}")

        return None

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

    # ============================================================
    # POSSESSIONS MANAGEMENT
    # ============================================================

    def add_possession(self, name: str, category: str, purchase_date: str = None,
                      purchase_price: float = 0, current_value: float = 0,
                      notes: str = None) -> Optional[int]:
        
        self.logger.debug("Entered")
        """Add a new possession"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO possessions (name, category, purchase_date,
                                           purchase_price, current_value, notes)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (name, category, purchase_date, purchase_price, current_value, notes))
                return cursor.lastrowid
        except Exception as e:
            self.logger.error(f"Error adding possession: {e}")
            return None

    def update_possession(self, possession_id: int, name: str = None, category: str = None,
                         purchase_date: str = None, purchase_price: float = None,
                         current_value: float = None, notes: str = None) -> bool:
        self.logger.debug("Entered")
        """Update an existing possession"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                # Get current values
                cursor.execute('SELECT * FROM possessions WHERE id = ?', (possession_id,))
                current = cursor.fetchone()
                if not current:
                    return False

                # Use provided values or keep current ones
                new_name = name if name is not None else current['name']
                new_category = category if category is not None else current['category']
                new_purchase_date = purchase_date if purchase_date is not None else current['purchase_date']
                new_purchase_price = purchase_price if purchase_price is not None else current['purchase_price']
                new_current_value = current_value if current_value is not None else current['current_value']
                new_notes = notes if notes is not None else current['notes']

                cursor.execute('''
                    UPDATE possessions
                    SET name = ?, category = ?, purchase_date = ?, purchase_price = ?,
                        current_value = ?, notes = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                ''', (new_name, new_category, new_purchase_date, new_purchase_price,
                      new_current_value, new_notes, possession_id))

                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error updating possession: {e}")
            return False

    def delete_possession(self, possession_id: int) -> bool:
        self.logger.debug("Entered")
        """Delete a possession"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM possessions WHERE id = ?', (possession_id,))
                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error deleting possession: {e}")
            return False

    def get_possessions_df(self) -> pd.DataFrame:
        self.logger.debug("Entered")
        """Get all possessions as DataFrame"""
        try:
            with self.get_connection() as conn:
                df = pd.read_sql_query('SELECT * FROM possessions ORDER BY name', conn)
                return df
        except Exception as e:
            self.logger.error(f"Error getting possessions: {e}")
            return pd.DataFrame()

    def get_total_possessions_value(self) -> float:
        self.logger.debug("Entered")
        """Get total current value of all possessions"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT SUM(current_value) FROM possessions')
                result = cursor.fetchone()[0]
                return result if result else 0.0
        except Exception as e:
            self.logger.error(f"Error getting total possessions value: {e}")
            return 0.0

    # ============================================================
    # INVESTMENTS MANAGEMENT
    # ============================================================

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

    # ============================================================
    # STOCK HOLDINGS MANAGEMENT
    # ============================================================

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

    # ============================================================
    # CRYPTO HOLDINGS MANAGEMENT
    # ============================================================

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

    # ============================================================
    # PORTFOLIO MANAGEMENT
    # ============================================================

    def create_portfolio(self, name: str, description: str = None,
                         count_in_networth: bool = True) -> Optional[int]:
        """Create a new portfolio"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO portfolios (name, description, count_in_networth)
                    VALUES (?, ?, ?)
                ''', (name, description, 1 if count_in_networth else 0))
                return cursor.lastrowid
        except Exception as e:
            self.logger.error(f"Error creating portfolio: {e}")
            return None

    def update_portfolio(self, portfolio_id: int, name: str = None, description: str = None,
                        count_in_networth: bool = None) -> bool:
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
        """Delete a portfolio. If delete_holdings is False, holdings are moved to unassigned."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                if delete_holdings:
                    # Delete all holdings in this portfolio
                    cursor.execute('DELETE FROM stock_holdings WHERE portfolio_id = ?', (portfolio_id,))
                else:
                    # Move holdings to unassigned (portfolio_id = NULL)
                    cursor.execute('UPDATE stock_holdings SET portfolio_id = NULL WHERE portfolio_id = ?', (portfolio_id,))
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
        """Get all holdings in a specific portfolio"""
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

    # ============================================================
    # SAVINGS ACCOUNTS MANAGEMENT
    # ============================================================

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
        """Delete a savings account"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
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

    # ============================================================
    # LOANS MANAGEMENT
    # ============================================================

    def add_loan(self, name: str, type: str, original_amount: float = 0,
                remaining_balance: float = 0, interest_rate: float = 0,
                monthly_payment: float = 0, origination_date: str = None, notes: str = None) -> Optional[int]:
        self.logger.debug("Entered")
        """Add a new loan"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO loans (name, type, original_amount, remaining_balance,
                                     interest_rate, monthly_payment, origination_date, notes)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (name, type, original_amount, remaining_balance,
                      interest_rate, monthly_payment, origination_date, notes))
                return cursor.lastrowid
        except Exception as e:
            self.logger.error(f"Error adding loan: {e}")
            return None

    def update_loan(self, loan_id: int, name: str = None, type: str = None,
                   original_amount: float = None, remaining_balance: float = None,
                   interest_rate: float = None, monthly_payment: float = None,
                   origination_date: str = None, notes: str = None,
                   monthly_contribution: float = None) -> bool:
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

                cursor.execute('''
                    UPDATE loans
                    SET name = ?, type = ?, original_amount = ?, remaining_balance = ?,
                        interest_rate = ?, monthly_payment = ?, origination_date = ?, notes = ?,
                        monthly_contribution = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                ''', (new_name, new_type, new_original, new_remaining,
                      new_interest_rate, new_monthly_payment, new_origination_date, new_notes,
                      new_monthly_contribution, loan_id))

                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error updating loan: {e}")
            return False

    def delete_loan(self, loan_id: int) -> bool:
        self.logger.debug("Entered")
        """Delete a loan"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM loans WHERE id = ?', (loan_id,))
                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error deleting loan: {e}")
            return False

    def get_loans_df(self) -> pd.DataFrame:
        self.logger.debug("Entered")
        """Get all loans as DataFrame"""
        try:
            with self.get_connection() as conn:
                df = pd.read_sql_query('SELECT * FROM loans ORDER BY name', conn)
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

    # ============================================================
    # SUBSCRIPTIONS / RECURRING BILLS MANAGEMENT
    # ============================================================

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

    def update_subscription(self, subscription_id: int, description: str = None,
                            amount: float = None, type: str = None,
                            category: str = None, subcategory: str = None,
                            frequency: str = None, start_date: str = None,
                            end_date: str = None, is_active: int = None,
                            notes: str = None) -> bool:
        """Update an existing subscription."""
        self.logger.debug(f"Updating subscription id={subscription_id}")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                # Build dynamic update query
                updates = []
                params = []

                if description is not None:
                    updates.append("description = ?")
                    params.append(description)
                if amount is not None:
                    updates.append("amount = ?")
                    params.append(amount)
                if type is not None:
                    updates.append("type = ?")
                    params.append(type)
                if category is not None:
                    updates.append("category = ?")
                    params.append(category)
                if subcategory is not None:
                    updates.append("subcategory = ?")
                    params.append(subcategory)
                if frequency is not None:
                    updates.append("frequency = ?")
                    params.append(frequency)
                    # Reset last_generated_date when frequency changes
                    updates.append("last_generated_date = NULL")
                if start_date is not None:
                    updates.append("start_date = ?")
                    params.append(start_date)
                    # Reset last_generated_date when start_date changes
                    # so next due is recalculated from the new start date
                    updates.append("last_generated_date = NULL")
                if end_date is not None:
                    updates.append("end_date = ?")
                    params.append(end_date)
                if is_active is not None:
                    updates.append("is_active = ?")
                    params.append(is_active)
                if notes is not None:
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

    # ============================================================
    # ASSET VALUE HISTORY MANAGEMENT
    # ============================================================

    def get_asset_history(self, asset_type: str, asset_id: int,
                          start_date: str = None, end_date: str = None) -> pd.DataFrame:
        """Get contribution history for a specific asset by matching transaction descriptions."""
        self.logger.debug(f"Getting history for {asset_type} id={asset_id}")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                # Get the asset name based on type
                if asset_type == 'investment':
                    cursor.execute('SELECT name FROM investments WHERE id = ?', (asset_id,))
                elif asset_type == 'savings':
                    cursor.execute('SELECT name FROM savings_accounts WHERE id = ?', (asset_id,))
                elif asset_type == 'loan':
                    cursor.execute('SELECT name FROM loans WHERE id = ?', (asset_id,))
                elif asset_type == 'possession':
                    # Possessions don't have transaction history - return purchase and current value points
                    cursor.execute('''SELECT name, purchase_date, purchase_price, current_value
                                     FROM possessions WHERE id = ?''', (asset_id,))
                    result = cursor.fetchone()
                    if not result:
                        return pd.DataFrame()
                    name, purchase_date, purchase_price, current_value = result
                    from datetime import datetime
                    today = datetime.now().strftime('%Y-%m-%d')
                    data = []
                    # Only add purchase date point if it exists and is valid
                    if purchase_date:
                        try:
                            # Normalize date format to YYYY-MM-DD
                            if ' ' in str(purchase_date):
                                purchase_date = str(purchase_date).split(' ')[0]
                            data.append({'record_date': purchase_date, 'value': purchase_price})
                        except:
                            pass
                    data.append({'record_date': today, 'value': current_value})
                    return pd.DataFrame(data)
                else:
                    return pd.DataFrame()

                result = cursor.fetchone()
                if not result:
                    return pd.DataFrame()

                asset_name = result[0]

                # Query transactions where description matches asset name
                query = '''
                    SELECT t.date as record_date, t.amount as value, t.notes
                    FROM transactions t
                    JOIN transaction_types tt ON t.transaction_type_id = tt.id
                    WHERE tt.description = ? AND tt.type = 'Contribution'
                '''
                params = [asset_name]

                if start_date:
                    query += ' AND t.date >= ?'
                    params.append(start_date)
                if end_date:
                    query += ' AND t.date <= ?'
                    params.append(end_date)

                query += ' ORDER BY t.date'
                return pd.read_sql_query(query, conn, params=params)
        except Exception as e:
            self.logger.error(f"Error getting asset history: {e}")
            return pd.DataFrame()

    def get_all_assets_history(self, asset_type: str,
                               start_date: str = None, end_date: str = None) -> pd.DataFrame:
        """Get aggregated contribution history for all assets of a type."""
        self.logger.debug(f"Getting all {asset_type} history")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                # Get all asset names for this type
                if asset_type == 'investment':
                    cursor.execute('SELECT name FROM investments')
                elif asset_type == 'savings':
                    cursor.execute('SELECT name FROM savings_accounts')
                elif asset_type == 'loan':
                    cursor.execute('SELECT name FROM loans')
                elif asset_type == 'possession':
                    # Possessions: aggregate purchase prices and current values
                    cursor.execute('''SELECT purchase_date, purchase_price, current_value
                                     FROM possessions WHERE purchase_date IS NOT NULL''')
                    rows = cursor.fetchall()
                    if not rows:
                        return pd.DataFrame()
                    from datetime import datetime
                    today = datetime.now().strftime('%Y-%m-%d')
                    # Group by date for purchase prices and sum current values for today
                    purchase_data = {}
                    total_current = 0
                    for purchase_date, purchase_price, current_value in rows:
                        # Normalize date format to YYYY-MM-DD (strip time component if present)
                        if purchase_date:
                            normalized_date = str(purchase_date).split(' ')[0] if ' ' in str(purchase_date) else str(purchase_date)
                            if normalized_date not in purchase_data:
                                purchase_data[normalized_date] = 0
                            purchase_data[normalized_date] += purchase_price
                        total_current += current_value
                    data = [{'record_date': date, 'total_value': value}
                            for date, value in purchase_data.items()]
                    data.append({'record_date': today, 'total_value': total_current})
                    df = pd.DataFrame(data).sort_values('record_date')
                    return df
                else:
                    return pd.DataFrame()

                asset_names = [row[0] for row in cursor.fetchall()]
                if not asset_names:
                    return pd.DataFrame()

                # Build query with placeholders for asset names
                placeholders = ','.join(['?' for _ in asset_names])
                query = f'''
                    SELECT t.date as record_date, SUM(t.amount) as total_value
                    FROM transactions t
                    JOIN transaction_types tt ON t.transaction_type_id = tt.id
                    WHERE tt.description IN ({placeholders}) AND tt.type = 'Contribution'
                '''
                params = asset_names.copy()

                if start_date:
                    query += ' AND t.date >= ?'
                    params.append(start_date)
                if end_date:
                    query += ' AND t.date <= ?'
                    params.append(end_date)

                query += ' GROUP BY t.date ORDER BY t.date'
                return pd.read_sql_query(query, conn, params=params)
        except Exception as e:
            self.logger.error(f"Error getting all assets history: {e}")
            return pd.DataFrame()

    def get_asset_names_for_type(self, asset_type: str) -> list:
        """Get list of asset names and IDs for a given type."""
        self.logger.debug(f"Getting asset names for {asset_type}")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                if asset_type == 'investment':
                    cursor.execute('SELECT id, name FROM investments ORDER BY name')
                elif asset_type == 'savings':
                    cursor.execute('SELECT id, name FROM savings_accounts ORDER BY name')
                elif asset_type == 'loan':
                    cursor.execute('SELECT id, name FROM loans ORDER BY name')
                elif asset_type == 'possession':
                    cursor.execute('SELECT id, name FROM possessions ORDER BY name')
                else:
                    return []
                return [{'id': row[0], 'name': row[1]} for row in cursor.fetchall()]
        except Exception as e:
            self.logger.error(f"Error getting asset names: {e}")
            return []

    def get_assets_for_contribution(self, category: str, subcategory: str = None) -> List[Dict]:
        """
        Get assets that match a contribution category and subcategory.
        Returns list of dicts with 'name', 'id', and 'asset_type' keys.
        """
        self.logger.debug(f"Getting assets for category={category}, subcategory={subcategory}")
        results = []

        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                # Investment types (401k, IRA, Roth IRA)
                if category in ['401k', 'IRA', 'Roth IRA']:
                    cursor.execute(
                        'SELECT id, name FROM investments WHERE type = ? ORDER BY name',
                        (category,)
                    )
                    for row in cursor.fetchall():
                        results.append({'id': row[0], 'name': row[1], 'asset_type': 'investment'})

                # Savings account types (Emergency Fund, General Savings, Other Savings)
                elif category in ['Emergency Fund', 'General Savings', 'Other Savings']:
                    cursor.execute(
                        'SELECT id, name FROM savings_accounts WHERE account_type = ? ORDER BY name',
                        (category,)
                    )
                    for row in cursor.fetchall():
                        results.append({'id': row[0], 'name': row[1], 'asset_type': 'savings'})

                # Loan types (matched by subcategory)
                elif category == 'Loan' and subcategory:
                    cursor.execute(
                        'SELECT id, name FROM loans WHERE type = ? ORDER BY name',
                        (subcategory,)
                    )
                    for row in cursor.fetchall():
                        results.append({'id': row[0], 'name': row[1], 'asset_type': 'loan'})

                return results

        except Exception as e:
            self.logger.error(f"Error getting assets for contribution: {e}")
            return []

    def find_matching_asset(self, description: str) -> dict:
        """Find an asset that matches a transaction description."""
        self.logger.debug(f"Finding asset matching: {description}")
        if not description:
            return None

        description_lower = description.lower().strip()

        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                # Check investments
                cursor.execute('SELECT id, name FROM investments')
                for row in cursor.fetchall():
                    if row[1].lower() in description_lower or description_lower in row[1].lower():
                        return {'asset_type': 'investment', 'asset_id': row[0], 'name': row[1]}

                # Check savings accounts
                cursor.execute('SELECT id, name FROM savings_accounts')
                for row in cursor.fetchall():
                    if row[1].lower() in description_lower or description_lower in row[1].lower():
                        return {'asset_type': 'savings', 'asset_id': row[0], 'name': row[1]}

                # Check loans
                cursor.execute('SELECT id, name FROM loans')
                for row in cursor.fetchall():
                    if row[1].lower() in description_lower or description_lower in row[1].lower():
                        return {'asset_type': 'loan', 'asset_id': row[0], 'name': row[1]}

                return None
        except Exception as e:
            self.logger.error(f"Error finding matching asset: {e}")
            return None

    def update_asset_from_transaction(self, asset_type: str, asset_id: int,
                                       amount: float, is_new_value: bool) -> bool:
        """Update asset current value from a transaction."""
        self.logger.debug(f"Updating {asset_type} id={asset_id} with amount={amount}, is_new_value={is_new_value}")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                if asset_type == 'investment':
                    if is_new_value:
                        new_value = amount
                    else:
                        cursor.execute('SELECT current_value FROM investments WHERE id = ?', (asset_id,))
                        current = cursor.fetchone()[0] or 0
                        new_value = current + amount
                    cursor.execute('UPDATE investments SET current_value = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?',
                                   (new_value, asset_id))

                elif asset_type == 'savings':
                    if is_new_value:
                        new_value = amount
                    else:
                        cursor.execute('SELECT balance FROM savings_accounts WHERE id = ?', (asset_id,))
                        current = cursor.fetchone()[0] or 0
                        new_value = current + amount
                    cursor.execute('UPDATE savings_accounts SET balance = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?',
                                   (new_value, asset_id))

                elif asset_type == 'loan':
                    if is_new_value:
                        new_value = amount
                    else:
                        cursor.execute('SELECT remaining_balance FROM loans WHERE id = ?', (asset_id,))
                        current = cursor.fetchone()[0] or 0
                        new_value = max(0, current - amount)  # Subtract payment, don't go negative
                    cursor.execute('UPDATE loans SET remaining_balance = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?',
                                   (new_value, asset_id))
                else:
                    return False

                return True

        except Exception as e:
            self.logger.error(f"Error updating asset from transaction: {e}")
            return False

    def reverse_asset_from_transaction(self, asset_type: str, asset_id: int, amount: float) -> bool:
        """Reverse asset update when a contribution transaction is deleted."""
        self.logger.debug(f"Reversing {asset_type} id={asset_id} by amount={amount}")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                if asset_type == 'investment':
                    cursor.execute('SELECT current_value FROM investments WHERE id = ?', (asset_id,))
                    current = cursor.fetchone()[0] or 0
                    new_value = max(0, current - amount)  # Subtract contribution
                    cursor.execute('UPDATE investments SET current_value = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?',
                                   (new_value, asset_id))

                elif asset_type == 'savings':
                    cursor.execute('SELECT balance FROM savings_accounts WHERE id = ?', (asset_id,))
                    current = cursor.fetchone()[0] or 0
                    new_value = max(0, current - amount)  # Subtract contribution
                    cursor.execute('UPDATE savings_accounts SET balance = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?',
                                   (new_value, asset_id))

                elif asset_type == 'loan':
                    cursor.execute('SELECT remaining_balance, original_amount FROM loans WHERE id = ?', (asset_id,))
                    row = cursor.fetchone()
                    current = row[0] or 0
                    original = row[1] or 0
                    new_value = min(original, current + amount)  # Add payment back, don't exceed original
                    cursor.execute('UPDATE loans SET remaining_balance = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?',
                                   (new_value, asset_id))
                else:
                    return False

                return True

        except Exception as e:
            self.logger.error(f"Error reversing asset from transaction: {e}")
            return False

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

    # ============================================================
    # COMPREHENSIVE FINANCIAL SUMMARY
    # ============================================================

    def get_average_monthly_expenses(self, months: int = 6) -> float:
        """Calculate average monthly expenses over the last N months"""
        self.logger.debug("Entered")
        try:
            df = self.get_transactions_df()
            if df.empty:
                return 0.0

            # Filter to expenses only
            expenses = df[df['type'] == 'Expense'].copy()
            if expenses.empty:
                return 0.0

            # Get the date range for the last N months
            from datetime import datetime
            from dateutil.relativedelta import relativedelta

            end_date = datetime.now()
            start_date = end_date - relativedelta(months=months)

            # Filter to date range
            expenses = expenses[expenses['date'] >= pd.Timestamp(start_date)]
            if expenses.empty:
                return 0.0

            # Calculate total and divide by months (or actual months if less data)
            total_expenses = expenses['amount'].sum()
            actual_months = len(expenses['date'].dt.to_period('M').unique())

            if actual_months == 0:
                return 0.0

            return total_expenses / actual_months

        except Exception as e:
            self.logger.error(f"Error calculating average monthly expenses: {e}")
            return 0.0

    def get_net_worth(self) -> Dict:
        self.logger.debug("Entered")
        """Calculate comprehensive net worth including contributions, interest, and returns"""
        assets = {
            'possessions': self.get_total_possessions_value(),
            'investments': self.get_total_investments_with_contributions(),  # Uses effective value with contributions
            'savings': self.get_total_savings_with_contributions()  # Uses effective balance with contributions
        }

        liabilities = {
            'loans': self.get_total_debt_with_interest()  # Uses effective balance with interest
        }

        total_assets = sum(assets.values())
        total_liabilities = sum(liabilities.values())
        net_worth = total_assets - total_liabilities

        return {
            'assets': assets,
            'total_assets': total_assets,
            'liabilities': liabilities,
            'total_liabilities': total_liabilities,
            'net_worth': net_worth
        }

    def get_assets_liabilities_timeline(self) -> pd.DataFrame:
        self.logger.debug("Entered")
        """
        Get all assets and liabilities with their dates for timeline visualization.
        Returns a DataFrame with columns: date, type, amount
        """
        timeline_data = []

        # Get possessions with purchase dates
        possessions_df = self.get_possessions_df()
        for _, row in possessions_df.iterrows():
            if pd.notna(row['purchase_date']):
                timeline_data.append({
                    'date': pd.to_datetime(row['purchase_date']),
                    'type': 'asset',
                    'category': 'possession',
                    'amount': row['current_value']
                })

        # Get investments with acquisition dates
        investments_df = self.get_investments_df()
        for _, row in investments_df.iterrows():
            if pd.notna(row['acquisition_date']):
                timeline_data.append({
                    'date': pd.to_datetime(row['acquisition_date']),
                    'type': 'asset',
                    'category': 'investment',
                    'amount': row['current_value']
                })

        # Get savings accounts with opened dates
        savings_df = self.get_savings_accounts_df()
        for _, row in savings_df.iterrows():
            if pd.notna(row['opened_date']):
                timeline_data.append({
                    'date': pd.to_datetime(row['opened_date']),
                    'type': 'asset',
                    'category': 'savings',
                    'amount': row['balance']
                })

        # Get loans with origination dates (liabilities use original_amount at origination)
        loans_df = self.get_loans_df()
        for _, row in loans_df.iterrows():
            if pd.notna(row['origination_date']):
                timeline_data.append({
                    'date': pd.to_datetime(row['origination_date']),
                    'type': 'liability',
                    'category': 'loan',
                    'amount': row['original_amount']  # Use original amount at origination date
                })

        if timeline_data:
            return pd.DataFrame(timeline_data).sort_values('date')
        else:
            return pd.DataFrame(columns=['date', 'type', 'category', 'amount'])

    # ============================================================
    # BUDGETS MANAGEMENT
    # ============================================================

    def _create_budgets_table(self, conn):
        self.logger.debug("Entered")
        """Create budgets table if it doesn't exist"""
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS budgets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category TEXT NOT NULL,
                amount REAL NOT NULL,
                period_type TEXT NOT NULL CHECK(period_type IN ('monthly', 'yearly')),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(category, period_type)
            )
        ''')
        conn.commit()

    def get_budgets(self, period_type: str = 'monthly') -> List[Dict]:
        self.logger.debug("Entered")
        """Get all budgets for a specific period type"""
        if period_type not in ['monthly', 'yearly']:
            raise ValueError("period_type must be 'monthly' or 'yearly'")

        try:
            with self.get_connection() as conn:
                self._create_budgets_table(conn)
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT category, amount, period_type
                    FROM budgets
                    WHERE period_type = ?
                    ORDER BY category
                ''', (period_type,))

                results = cursor.fetchall()
                return [{'category': row['category'],
                        'amount': row['amount'],
                        'period_type': row['period_type']}
                       for row in results]
        except Exception as e:
            self.logger.error(f"Error getting budgets: {e}")
            return []

    def set_budget(self, category: str, amount: float, period_type: str = 'monthly') -> bool:
        self.logger.debug("Entered")
        """Set or update a budget for a category"""
        if period_type not in ['monthly', 'yearly']:
            raise ValueError("period_type must be 'monthly' or 'yearly'")

        try:
            with self.get_connection() as conn:
                self._create_budgets_table(conn)
                cursor = conn.cursor()

                # Insert or replace the budget
                cursor.execute('''
                    INSERT INTO budgets (category, amount, period_type)
                    VALUES (?, ?, ?)
                    ON CONFLICT(category, period_type)
                    DO UPDATE SET amount = ?, updated_at = CURRENT_TIMESTAMP
                ''', (category, amount, period_type, amount))

                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error setting budget: {e}")
            return False

    def save_budgets(self, budgets: Dict[str, float], period_type: str = 'monthly') -> bool:
        """Save multiple budgets at once, replacing existing ones for the period type."""
        self.logger.debug(f"Saving {len(budgets)} budgets")
        try:
            with self.get_connection() as conn:
                self._create_budgets_table(conn)
                cursor = conn.cursor()

                # Clear existing budgets for this period type
                cursor.execute('DELETE FROM budgets WHERE period_type = ?', (period_type,))

                # Insert new budgets
                for category, amount in budgets.items():
                    if amount > 0:
                        cursor.execute('''
                            INSERT INTO budgets (category, amount, period_type)
                            VALUES (?, ?, ?)
                        ''', (category, amount, period_type))

                return True
        except Exception as e:
            self.logger.error(f"Error saving budgets: {e}")
            return False

    def delete_budget(self, category: str, period_type: str = 'monthly') -> bool:
        self.logger.debug("Entered")
        """Delete a budget for a category"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    DELETE FROM budgets
                    WHERE category = ? AND period_type = ?
                ''', (category, period_type))

                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error deleting budget: {e}")
            return False

    def clear_all_budgets(self) -> bool:
        self.logger.debug("Entered")
        """Delete all budgets (used for tutorial cleanup)"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM budgets')
                return True
        except Exception as e:
            self.logger.error(f"Error clearing all budgets: {e}")
            return False

    # ============================================================
    # USER PROFILE METHODS
    # ============================================================

    def save_user_profile(self, profile_data: Dict) -> bool:
        """Save user profile data as key-value pairs"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                for key, value in profile_data.items():
                    cursor.execute('''
                        INSERT INTO user_profile (key, value)
                        VALUES (?, ?)
                        ON CONFLICT(key)
                        DO UPDATE SET value = ?, updated_at = CURRENT_TIMESTAMP
                    ''', (key, str(value), str(value)))
                return True
        except Exception as e:
            self.logger.error(f"Error saving user profile: {e}")
            return False

    def get_user_profile(self) -> Dict:
        """Get all user profile data as a dictionary"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT key, value FROM user_profile')
                rows = cursor.fetchall()
                return {row['key']: row['value'] for row in rows}
        except Exception as e:
            self.logger.error(f"Error getting user profile: {e}")
            return {}

    def get_profile_value(self, key: str, default: str = None) -> Optional[str]:
        """Get a single profile value by key"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT value FROM user_profile WHERE key = ?', (key,))
                row = cursor.fetchone()
                return row['value'] if row else default
        except Exception as e:
            self.logger.error(f"Error getting profile value: {e}")
            return default

    # ============================================================
    # CUSTOM CATEGORY METHODS
    # ============================================================

    def add_custom_category(self, transaction_type: str, category: str, budget_period: str = 'monthly') -> bool:
        """Add a custom category (without subcategory)"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR IGNORE INTO custom_categories (transaction_type, category, subcategory, budget_period)
                    VALUES (?, ?, NULL, ?)
                ''', (transaction_type, category, budget_period))
                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error adding custom category: {e}")
            return False

    def add_custom_subcategory(self, transaction_type: str, category: str, subcategory: str) -> bool:
        """Add a custom subcategory"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR IGNORE INTO custom_categories (transaction_type, category, subcategory)
                    VALUES (?, ?, ?)
                ''', (transaction_type, category, subcategory))
                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error adding custom subcategory: {e}")
            return False

    def get_custom_categories(self, transaction_type: str) -> List[str]:
        """Get all custom categories for a transaction type"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT DISTINCT category FROM custom_categories
                    WHERE transaction_type = ? AND subcategory IS NULL
                    ORDER BY category
                ''', (transaction_type,))
                return [row['category'] for row in cursor.fetchall()]
        except Exception as e:
            self.logger.error(f"Error getting custom categories: {e}")
            return []

    def get_custom_subcategories(self, transaction_type: str, category: str) -> List[str]:
        """Get all custom subcategories for a category"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT subcategory FROM custom_categories
                    WHERE transaction_type = ? AND category = ? AND subcategory IS NOT NULL
                    ORDER BY subcategory
                ''', (transaction_type, category))
                return [row['subcategory'] for row in cursor.fetchall()]
        except Exception as e:
            self.logger.error(f"Error getting custom subcategories: {e}")
            return []

    def get_all_categories(self, transaction_type: str) -> List[str]:
        """Get all categories (default + custom) for a transaction type"""
        self.logger.debug("Entered")
        # Get default categories
        if transaction_type == "Income":
            default_cats = list(INCOME_CATEGORIES)
        elif transaction_type == "Expense":
            default_cats = list(EXPENSE_CATEGORIES)
        else:
            default_cats = list(CONTRIBUTION_CATEGORIES)

        # Add custom categories
        custom_cats = self.get_custom_categories(transaction_type)
        all_cats = default_cats + [c for c in custom_cats if c not in default_cats]
        return sorted(all_cats)

    def get_all_subcategories(self, transaction_type: str, category: str) -> List[str]:
        """Get all subcategories (default + custom) for a category"""
        self.logger.debug("Entered")
        # Get default subcategories
        if transaction_type == "Income":
            default_subcats = list(INCOME_SUBCATEGORIES.get(category, []))
        elif transaction_type == "Expense":
            default_subcats = list(EXPENSE_SUBCATEGORIES.get(category, []))
        else:
            default_subcats = list(CONTRIBUTION_SUBCATEGORIES.get(category, []))

        # Add custom subcategories
        custom_subcats = self.get_custom_subcategories(transaction_type, category)
        all_subcats = default_subcats + [s for s in custom_subcats if s not in default_subcats]
        return sorted(all_subcats)

    def delete_custom_category(self, transaction_type: str, category: str) -> bool:
        """Delete a custom category and all its subcategories.
        Updates any transactions using this category to have '???' as category/subcategory."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                # First, update transaction_types that use this category to set category/subcategory to '???'
                cursor.execute('''
                    UPDATE transaction_types
                    SET category = '???', subcategory = '???', updated_at = CURRENT_TIMESTAMP
                    WHERE type = ? AND category = ?
                ''', (transaction_type, category))
                updated_count = cursor.rowcount

                # Then delete from custom_categories
                cursor.execute('''
                    DELETE FROM custom_categories
                    WHERE transaction_type = ? AND category = ?
                ''', (transaction_type, category))

                if updated_count > 0:
                    self.logger.info(f"Updated {updated_count} transaction types to '???' after deleting category '{category}'")

                return True
        except Exception as e:
            self.logger.error(f"Error deleting custom category: {e}")
            return False

    def delete_custom_subcategory(self, transaction_type: str, category: str, subcategory: str) -> bool:
        """Delete a custom subcategory.
        Updates any transactions using this subcategory to have '???' as subcategory."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                # First, update transaction_types that use this subcategory to set subcategory to '???'
                cursor.execute('''
                    UPDATE transaction_types
                    SET subcategory = '???', updated_at = CURRENT_TIMESTAMP
                    WHERE type = ? AND category = ? AND subcategory = ?
                ''', (transaction_type, category, subcategory))
                updated_count = cursor.rowcount

                # Then delete from custom_categories
                cursor.execute('''
                    DELETE FROM custom_categories
                    WHERE transaction_type = ? AND category = ? AND subcategory = ?
                ''', (transaction_type, category, subcategory))

                if updated_count > 0:
                    self.logger.info(f"Updated {updated_count} transaction types to '???' after deleting subcategory '{subcategory}'")

                return True
        except Exception as e:
            self.logger.error(f"Error deleting custom subcategory: {e}")
            return False

    def reset_custom_categories(self) -> bool:
        """Delete all custom categories.
        Updates any transactions using custom categories to have '???' as category/subcategory."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                # Get all custom categories before deleting
                cursor.execute('SELECT DISTINCT transaction_type, category FROM custom_categories WHERE subcategory IS NULL')
                custom_cats = cursor.fetchall()

                # Update transaction_types for each custom category
                for row in custom_cats:
                    trans_type, category = row['transaction_type'], row['category']
                    cursor.execute('''
                        UPDATE transaction_types
                        SET category = '???', subcategory = '???', updated_at = CURRENT_TIMESTAMP
                        WHERE type = ? AND category = ?
                    ''', (trans_type, category))

                # Also handle custom subcategories (where category is default but subcategory is custom)
                cursor.execute('SELECT DISTINCT transaction_type, category, subcategory FROM custom_categories WHERE subcategory IS NOT NULL')
                custom_subcats = cursor.fetchall()

                for row in custom_subcats:
                    trans_type, category, subcategory = row['transaction_type'], row['category'], row['subcategory']
                    cursor.execute('''
                        UPDATE transaction_types
                        SET subcategory = '???', updated_at = CURRENT_TIMESTAMP
                        WHERE type = ? AND category = ? AND subcategory = ?
                    ''', (trans_type, category, subcategory))

                # Delete all custom categories
                cursor.execute('DELETE FROM custom_categories')
                return True
        except Exception as e:
            self.logger.error(f"Error resetting custom categories: {e}")
            return False

    def get_custom_categories_with_budget_period(self, transaction_type: str) -> List[Dict]:
        """Get custom categories with their budget period info"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT DISTINCT category, budget_period FROM custom_categories
                    WHERE transaction_type = ? AND subcategory IS NULL
                    ORDER BY category
                ''', (transaction_type,))
                return [{'category': row['category'], 'budget_period': row['budget_period'] or 'monthly'}
                        for row in cursor.fetchall()]
        except Exception as e:
            self.logger.error(f"Error getting custom categories with budget period: {e}")
            return []

    def get_annual_only_categories(self) -> List[str]:
        """Get all annual-only categories (default + custom)"""
        self.logger.debug("Entered")
        # Start with default annual-only categories
        annual_cats = list(ANNUAL_ONLY_CATEGORIES)

        # Add custom expense categories marked as annual
        custom = self.get_custom_categories_with_budget_period('Expense')
        for item in custom:
            if item['budget_period'] == 'annual' and item['category'] not in annual_cats:
                annual_cats.append(item['category'])

        return annual_cats

    def get_all_expense_categories_for_budget(self) -> List[Dict]:
        """Get all expense categories with their budget period for the budget tab"""
        self.logger.debug("Entered")
        categories = []

        # Add default expense categories
        for cat in EXPENSE_CATEGORIES:
            is_annual = cat in ANNUAL_ONLY_CATEGORIES
            categories.append({
                'category': cat,
                'budget_period': 'annual' if is_annual else 'monthly',
                'is_custom': False
            })

        # Add custom expense categories
        custom = self.get_custom_categories_with_budget_period('Expense')
        for item in custom:
            if item['category'] not in [c['category'] for c in categories]:
                categories.append({
                    'category': item['category'],
                    'budget_period': item['budget_period'],
                    'is_custom': True
                })

        return sorted(categories, key=lambda x: x['category'])

    # ============================================================
    # HIDDEN CATEGORY METHODS
    # ============================================================

    def get_hidden_categories(self, transaction_type: str) -> List[str]:
        """Get all hidden categories for a transaction type"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT DISTINCT category FROM hidden_categories
                    WHERE transaction_type = ? AND subcategory IS NULL
                    ORDER BY category
                ''', (transaction_type,))
                return [row['category'] for row in cursor.fetchall()]
        except Exception as e:
            self.logger.error(f"Error getting hidden categories: {e}")
            return []

    def hide_category(self, transaction_type: str, category: str) -> bool:
        """Hide a default category"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR IGNORE INTO hidden_categories (transaction_type, category, subcategory)
                    VALUES (?, ?, NULL)
                ''', (transaction_type, category))
                return True
        except Exception as e:
            self.logger.error(f"Error hiding category: {e}")
            return False

    def show_category(self, transaction_type: str, category: str) -> bool:
        """Show (unhide) a previously hidden category"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    DELETE FROM hidden_categories
                    WHERE transaction_type = ? AND category = ? AND subcategory IS NULL
                ''', (transaction_type, category))
                return True
        except Exception as e:
            self.logger.error(f"Error showing category: {e}")
            return False

    def get_hidden_subcategories(self, transaction_type: str, category: str) -> List[str]:
        """Get all hidden subcategories for a category"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT subcategory FROM hidden_categories
                    WHERE transaction_type = ? AND category = ? AND subcategory IS NOT NULL
                    ORDER BY subcategory
                ''', (transaction_type, category))
                return [row['subcategory'] for row in cursor.fetchall()]
        except Exception as e:
            self.logger.error(f"Error getting hidden subcategories: {e}")
            return []

    def hide_subcategory(self, transaction_type: str, category: str, subcategory: str) -> bool:
        """Hide a default subcategory"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR IGNORE INTO hidden_categories (transaction_type, category, subcategory)
                    VALUES (?, ?, ?)
                ''', (transaction_type, category, subcategory))
                return True
        except Exception as e:
            self.logger.error(f"Error hiding subcategory: {e}")
            return False

    def show_subcategory(self, transaction_type: str, category: str, subcategory: str) -> bool:
        """Show (unhide) a previously hidden subcategory"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    DELETE FROM hidden_categories
                    WHERE transaction_type = ? AND category = ? AND subcategory = ?
                ''', (transaction_type, category, subcategory))
                return True
        except Exception as e:
            self.logger.error(f"Error showing subcategory: {e}")
            return False

    def clear_hidden_categories(self) -> bool:
        """Clear all hidden categories (show all default categories)"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM hidden_categories')
                return True
        except Exception as e:
            self.logger.error(f"Error clearing hidden categories: {e}")
            return False

    def get_visible_categories(self, transaction_type: str) -> List[str]:
        """Get all visible categories (default - hidden + custom) for a transaction type"""
        self.logger.debug("Entered")
        # Get default categories
        if transaction_type == "Income":
            default_cats = list(INCOME_CATEGORIES)
        elif transaction_type == "Expense":
            default_cats = list(EXPENSE_CATEGORIES)
        else:
            default_cats = list(CONTRIBUTION_CATEGORIES)

        # Remove hidden categories
        hidden_cats = self.get_hidden_categories(transaction_type)
        visible_default = [c for c in default_cats if c not in hidden_cats]

        # Add custom categories
        custom_cats = self.get_custom_categories(transaction_type)
        all_cats = visible_default + [c for c in custom_cats if c not in visible_default]
        return sorted(all_cats)

    def get_visible_subcategories(self, transaction_type: str, category: str) -> List[str]:
        """Get all visible subcategories (default - hidden + custom) for a category"""
        self.logger.debug("Entered")
        # Get default subcategories
        if transaction_type == "Income":
            default_subcats = list(INCOME_SUBCATEGORIES.get(category, []))
        elif transaction_type == "Expense":
            default_subcats = list(EXPENSE_SUBCATEGORIES.get(category, []))
        else:
            default_subcats = list(CONTRIBUTION_SUBCATEGORIES.get(category, []))

        # Remove hidden subcategories
        hidden_subcats = self.get_hidden_subcategories(transaction_type, category)
        visible_default = [s for s in default_subcats if s not in hidden_subcats]

        # Add custom subcategories
        custom_subcats = self.get_custom_subcategories(transaction_type, category)
        all_subcats = visible_default + [s for s in custom_subcats if s not in visible_default]
        return sorted(all_subcats)

    def get_all_custom_categories_for_export(self) -> List[Dict]:
        """Get all custom categories for export"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT transaction_type, category, subcategory, budget_period
                    FROM custom_categories
                    ORDER BY transaction_type, category, subcategory
                ''')
                return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            self.logger.error(f"Error getting custom categories for export: {e}")
            return []

    def get_all_hidden_categories_for_export(self) -> List[Dict]:
        """Get all hidden categories for export"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT transaction_type, category, subcategory
                    FROM hidden_categories
                    ORDER BY transaction_type, category, subcategory
                ''')
                return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            self.logger.error(f"Error getting hidden categories for export: {e}")
            return []

    def import_custom_categories(self, categories: List[Dict]) -> int:
        """Import custom categories from backup"""
        self.logger.debug("Entered")
        imported = 0
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                for cat in categories:
                    try:
                        cursor.execute('''
                            INSERT OR IGNORE INTO custom_categories
                            (transaction_type, category, subcategory, budget_period)
                            VALUES (?, ?, ?, ?)
                        ''', (
                            cat.get('transaction_type'),
                            cat.get('category'),
                            cat.get('subcategory'),
                            cat.get('budget_period', 'monthly')
                        ))
                        if cursor.rowcount > 0:
                            imported += 1
                    except Exception as e:
                        self.logger.error(f"Error importing custom category: {e}")
                return imported
        except Exception as e:
            self.logger.error(f"Error importing custom categories: {e}")
            return imported

    def import_hidden_categories(self, categories: List[Dict]) -> int:
        """Import hidden categories from backup"""
        self.logger.debug("Entered")
        imported = 0
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                for cat in categories:
                    try:
                        cursor.execute('''
                            INSERT OR IGNORE INTO hidden_categories
                            (transaction_type, category, subcategory)
                            VALUES (?, ?, ?)
                        ''', (
                            cat.get('transaction_type'),
                            cat.get('category'),
                            cat.get('subcategory')
                        ))
                        if cursor.rowcount > 0:
                            imported += 1
                    except Exception as e:
                        self.logger.error(f"Error importing hidden category: {e}")
                return imported
        except Exception as e:
            self.logger.error(f"Error importing hidden categories: {e}")
            return imported

    # ============================================================
    # TAX DATA MANAGEMENT
    # ============================================================

    def get_all_tax_data(self) -> Dict[int, Dict]:
        """Get all tax data entries keyed by year.

        Returns:
            Dict mapping year (int) to tax entry data (Dict)
        """
        self.logger.debug("Entered")
        result = {}
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT * FROM tax_data ORDER BY year')
                columns = [description[0] for description in cursor.description]
                for row in cursor.fetchall():
                    entry = dict(zip(columns, row))
                    year = entry.pop('year')
                    # Remove internal fields
                    entry.pop('id', None)
                    entry.pop('created_at', None)
                    entry.pop('updated_at', None)
                    result[year] = entry
        except Exception as e:
            self.logger.error(f"Error getting tax data: {e}")
        return result

    def get_tax_entry(self, year: int) -> Optional[Dict]:
        """Get tax data for a specific year.

        Args:
            year: The tax year to retrieve

        Returns:
            Tax entry dict or None if not found
        """
        self.logger.debug(f"Getting tax entry for year {year}")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT * FROM tax_data WHERE year = ?', (year,))
                row = cursor.fetchone()
                if row:
                    columns = [description[0] for description in cursor.description]
                    entry = dict(zip(columns, row))
                    # Remove internal fields
                    entry.pop('id', None)
                    entry.pop('year', None)
                    entry.pop('created_at', None)
                    entry.pop('updated_at', None)
                    return entry
        except Exception as e:
            self.logger.error(f"Error getting tax entry for year {year}: {e}")
        return None

    def save_tax_entry(self, year: int, data: Dict) -> bool:
        """Save or update tax data for a specific year.

        Args:
            year: The tax year
            data: Dict containing tax fields (salary, deductions, etc.)

        Returns:
            True if successful, False otherwise
        """
        self.logger.debug(f"Saving tax entry for year {year}")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR REPLACE INTO tax_data (
                        year, salary, bonus, other_income, filing_status, state, city, dependents,
                        retirement_contrib, hsa_contrib, ira_contrib, other_pretax,
                        deduction_type, mortgage_interest, salt, charitable, medical,
                        other_itemized, other_credits, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ''', (
                    year,
                    data.get('salary', 0),
                    data.get('bonus', 0),
                    data.get('other_income', 0),
                    data.get('filing_status', 'Single'),
                    data.get('state', ''),
                    data.get('city', ''),
                    data.get('dependents', 0),
                    data.get('retirement_contrib', 0),
                    data.get('hsa_contrib', 0),
                    data.get('ira_contrib', 0),
                    data.get('other_pretax', 0),
                    data.get('deduction_type', 'standard'),
                    data.get('mortgage_interest', 0),
                    data.get('salt', 0),
                    data.get('charitable', 0),
                    data.get('medical', 0),
                    data.get('other_itemized', 0),
                    data.get('other_credits', 0)
                ))
                return True
        except Exception as e:
            self.logger.error(f"Error saving tax entry for year {year}: {e}")
            return False

    def delete_tax_entry(self, year: int) -> bool:
        """Delete tax data for a specific year.

        Args:
            year: The tax year to delete

        Returns:
            True if successful, False otherwise
        """
        self.logger.debug(f"Deleting tax entry for year {year}")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM tax_data WHERE year = ?', (year,))
                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error deleting tax entry for year {year}: {e}")
            return False

    def import_tax_data_from_json(self, json_path: str) -> int:
        """Import tax data from a JSON file (migration helper).

        Args:
            json_path: Path to the tax_data.json file

        Returns:
            Number of entries imported
        """
        self.logger.debug(f"Importing tax data from {json_path}")
        imported = 0
        try:
            import json
            if os.path.exists(json_path):
                with open(json_path, 'r') as f:
                    data = json.load(f)
                for year_str, entry in data.items():
                    year = int(year_str)
                    if self.save_tax_entry(year, entry):
                        imported += 1
                self.logger.info(f"Imported {imported} tax entries from JSON")
        except Exception as e:
            self.logger.error(f"Error importing tax data from JSON: {e}")
        return imported

    # ============================================================
    # STOCK CACHE MANAGEMENT
    # ============================================================

    def get_or_create_stock(self, symbol: str, name: str = None,
                            sector: str = None, industry: str = None) -> Optional[int]:
        """Get existing stock ID or create new entry. Returns stock_id."""
        self.logger.debug(f"get_or_create_stock: {symbol}")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT id FROM stock_cache WHERE symbol = ?', (symbol.upper(),))
                row = cursor.fetchone()
                if row:
                    # Update name/sector/industry if provided
                    if name or sector or industry:
                        updates = []
                        values = []
                        if name:
                            updates.append("name = ?")
                            values.append(name)
                        if sector:
                            updates.append("sector = ?")
                            values.append(sector)
                        if industry:
                            updates.append("industry = ?")
                            values.append(industry)
                        if updates:
                            values.append(symbol.upper())
                            cursor.execute(f'''
                                UPDATE stock_cache SET {", ".join(updates)} WHERE symbol = ?
                            ''', values)
                    return row[0]
                else:
                    cursor.execute('''
                        INSERT INTO stock_cache (symbol, name, sector, industry)
                        VALUES (?, ?, ?, ?)
                    ''', (symbol.upper(), name, sector, industry))
                    return cursor.lastrowid
        except Exception as e:
            self.logger.error(f"Error in get_or_create_stock: {e}")
            return None

    def get_stock_id(self, symbol: str) -> Optional[int]:
        """Get stock ID by symbol, returns None if not found."""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT id FROM stock_cache WHERE symbol = ?', (symbol.upper(),))
                row = cursor.fetchone()
                return row[0] if row else None
        except Exception as e:
            self.logger.error(f"Error getting stock ID: {e}")
            return None

    def close_stock(self, symbol: str) -> bool:
        """Mark a stock as closed (no longer tracked)."""
        self.logger.debug(f"close_stock: {symbol}")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE stock_cache SET closed_at = CURRENT_TIMESTAMP WHERE symbol = ?
                ''', (symbol.upper(),))
                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error closing stock: {e}")
            return False

    def reopen_stock(self, symbol: str) -> bool:
        """Reopen a previously closed stock."""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE stock_cache SET closed_at = NULL WHERE symbol = ?
                ''', (symbol.upper(),))
                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error reopening stock: {e}")
            return False

    def save_stock_price(self, symbol: str, date: str, close_price: float,
                         open_price: float = None, high_price: float = None,
                         low_price: float = None, volume: int = None) -> bool:
        """Save a single price point for a stock."""
        try:
            stock_id = self.get_or_create_stock(symbol)
            if not stock_id:
                return False
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR REPLACE INTO stock_price_history
                    (stock_id, date, close_price, open_price, high_price, low_price, volume)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (stock_id, date, close_price, open_price, high_price, low_price, volume))
                return True
        except Exception as e:
            self.logger.error(f"Error saving stock price: {e}")
            return False

    def save_stock_prices_bulk(self, symbol: str, prices: Dict[str, float]) -> bool:
        """Save multiple price points for a stock. prices = {date: close_price}."""
        try:
            stock_id = self.get_or_create_stock(symbol)
            if not stock_id:
                return False
            with self.get_connection() as conn:
                cursor = conn.cursor()
                for date, close_price in prices.items():
                    cursor.execute('''
                        INSERT OR REPLACE INTO stock_price_history
                        (stock_id, date, close_price)
                        VALUES (?, ?, ?)
                    ''', (stock_id, date, close_price))
                return True
        except Exception as e:
            self.logger.error(f"Error saving bulk stock prices: {e}")
            return False

    def save_stock_prices_bulk_ohlcv(self, symbol: str, prices: List[Dict],
                                      name: str = None, sector: str = None,
                                      industry: str = None) -> bool:
        """Save multiple OHLCV price points for a stock.

        Args:
            symbol: Stock symbol
            prices: List of dicts with keys: date, close, open, high, low, volume
            name: Optional company name to save in stock_cache
            sector: Optional sector to save in stock_cache
            industry: Optional industry to save in stock_cache
        """
        try:
            stock_id = self.get_or_create_stock(symbol, name=name, sector=sector, industry=industry)
            if not stock_id:
                return False
            with self.get_connection() as conn:
                cursor = conn.cursor()
                for price_data in prices:
                    cursor.execute('''
                        INSERT OR REPLACE INTO stock_price_history
                        (stock_id, date, close_price, open_price, high_price, low_price, volume)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        stock_id,
                        price_data.get('date'),
                        price_data.get('close'),
                        price_data.get('open'),
                        price_data.get('high'),
                        price_data.get('low'),
                        price_data.get('volume')
                    ))
                return True
        except Exception as e:
            self.logger.error(f"Error saving bulk OHLCV stock prices: {e}")
            return False

    def get_stock_price_history(self, symbol: str, start_date: str = None,
                                 end_date: str = None) -> Dict[str, float]:
        """Get price history for a stock. Returns {date: close_price}."""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                # Try stock_cache first (more complete data)
                cursor.execute('SELECT id FROM stock_cache WHERE symbol = ?', (symbol.upper(),))
                cache_row = cursor.fetchone()

                stock_id = None
                if cache_row:
                    stock_id = cache_row[0]
                else:
                    # Fall back to stock_securities
                    cursor.execute('SELECT id FROM stock_securities WHERE symbol = ?', (symbol.upper(),))
                    sec_row = cursor.fetchone()
                    if sec_row:
                        stock_id = sec_row[0]

                if not stock_id:
                    print(f"[DEBUG] No stock_id found for {symbol}")
                    return {}

                query = 'SELECT date, close_price FROM stock_price_history WHERE stock_id = ?'
                params = [stock_id]
                if start_date:
                    query += ' AND date >= ?'
                    params.append(start_date)
                if end_date:
                    query += ' AND date <= ?'
                    params.append(end_date)
                query += ' ORDER BY date'
                cursor.execute(query, params)
                results = cursor.fetchall()
                print(f"[DEBUG] Found {len(results)} price history records for {symbol} (stock_id={stock_id})")
                return {r[0]: r[1] for r in results}
        except Exception as e:
            print(f"[DEBUG] Error getting stock price history for {symbol}: {e}")
            self.logger.error(f"Error getting stock price history: {e}")
            return {}

    def get_stock_price_history_last_date(self, symbol: str) -> Optional[str]:
        """Get the most recent date in price history for a stock."""
        try:
            stock_id = self.get_stock_id(symbol)
            if not stock_id:
                return None
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT MAX(date) FROM stock_price_history WHERE stock_id = ?
                ''', (stock_id,))
                row = cursor.fetchone()
                return row[0] if row and row[0] else None
        except Exception as e:
            self.logger.error(f"Error getting last price date: {e}")
            return None

    def save_stock_market_cap(self, symbol: str, date: str, market_cap: float) -> bool:
        """Save market cap for a stock on a specific date."""
        try:
            stock_id = self.get_or_create_stock(symbol)
            if not stock_id:
                return False
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR REPLACE INTO stock_market_cap_history
                    (stock_id, date, market_cap)
                    VALUES (?, ?, ?)
                ''', (stock_id, date, market_cap))
                return True
        except Exception as e:
            self.logger.error(f"Error saving market cap: {e}")
            return False

    def get_stock_market_cap_history(self, symbol: str, start_date: str = None,
                                      end_date: str = None) -> Dict[str, float]:
        """Get market cap history. Returns {date: market_cap}."""
        try:
            stock_id = self.get_stock_id(symbol)
            if not stock_id:
                return {}
            with self.get_connection() as conn:
                cursor = conn.cursor()
                query = 'SELECT date, market_cap FROM stock_market_cap_history WHERE stock_id = ?'
                params = [stock_id]
                if start_date:
                    query += ' AND date >= ?'
                    params.append(start_date)
                if end_date:
                    query += ' AND date <= ?'
                    params.append(end_date)
                query += ' ORDER BY date'
                cursor.execute(query, params)
                return {row[0]: row[1] for row in cursor.fetchall()}
        except Exception as e:
            self.logger.error(f"Error getting market cap history: {e}")
            return {}

    def save_stock_daily_metrics(self, symbol: str, date: str, metrics: Dict) -> bool:
        """Save daily metrics for a stock."""
        try:
            stock_id = self.get_or_create_stock(symbol)
            if not stock_id:
                return False
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR REPLACE INTO stock_daily_metrics
                    (stock_id, date, pe_ratio, pb_ratio, peg_ratio, forward_pe,
                     dividend_yield, profit_margin, fifty_two_week_high, fifty_two_week_low,
                     current_price, sma_50, sma_200, rsi_14, volume, avg_volume_10d, beta)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    stock_id, date,
                    metrics.get('pe_ratio'),
                    metrics.get('pb_ratio'),
                    metrics.get('peg_ratio'),
                    metrics.get('forward_pe'),
                    metrics.get('dividend_yield'),
                    metrics.get('profit_margin'),
                    metrics.get('fifty_two_week_high') or metrics.get('fiftyTwoWeekHigh'),
                    metrics.get('fifty_two_week_low') or metrics.get('fiftyTwoWeekLow'),
                    metrics.get('current_price') or metrics.get('currentPrice'),
                    metrics.get('sma_50'),
                    metrics.get('sma_200'),
                    metrics.get('rsi_14'),
                    metrics.get('volume'),
                    metrics.get('avg_volume_10d'),
                    metrics.get('beta')
                ))
                return True
        except Exception as e:
            self.logger.error(f"Error saving stock daily metrics: {e}")
            return False

    def get_stock_daily_metrics(self, symbol: str, date: str = None) -> Optional[Dict]:
        """Get daily metrics for a stock. If date is None, returns most recent."""
        try:
            stock_id = self.get_stock_id(symbol)
            if not stock_id:
                return None
            with self.get_connection() as conn:
                cursor = conn.cursor()
                if date:
                    cursor.execute('''
                        SELECT * FROM stock_daily_metrics WHERE stock_id = ? AND date = ?
                    ''', (stock_id, date))
                else:
                    cursor.execute('''
                        SELECT * FROM stock_daily_metrics WHERE stock_id = ?
                        ORDER BY date DESC LIMIT 1
                    ''', (stock_id,))
                row = cursor.fetchone()
                return dict(row) if row else None
        except Exception as e:
            self.logger.error(f"Error getting stock daily metrics: {e}")
            return None

    # ========================================
    # Stock Securities List (Index Components)
    # ========================================

    def save_stock_list(self, list_name: str, stocks: List[tuple]) -> bool:
        """Save a stock list (e.g., S&P 500, Russell 1000) to the database.

        Args:
            list_name: Name of the list (e.g., 'sp500', 'russell1000')
            stocks: List of tuples (symbol, name, sector, security_type, is_sp500)
        """
        if not stocks:
            return False
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

                for stock in stocks:
                    if len(stock) >= 5:
                        symbol, name, sector, security_type, is_sp500 = stock[:5]
                    elif len(stock) >= 4:
                        symbol, name, sector, security_type = stock[:4]
                        is_sp500 = 0
                    else:
                        continue

                    cursor.execute('''
                        INSERT OR REPLACE INTO stock_securities
                        (symbol, name, sector, security_type, is_sp500, list_name, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    ''', (symbol, name, sector, security_type, 1 if is_sp500 else 0, list_name, now))

                conn.commit()
                self.logger.info(f"Saved {len(stocks)} stocks to {list_name}")
                return True
        except Exception as e:
            self.logger.error(f"Error saving stock list {list_name}: {e}")
            return False

    def get_stock_list(self, list_name: str) -> Optional[List[tuple]]:
        """Get a saved stock list from the database.

        Returns list of tuples (symbol, name, sector, security_type, is_sp500)
        """
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT symbol, name, sector, security_type, is_sp500
                    FROM stock_securities WHERE list_name = ?
                    ORDER BY symbol
                ''', (list_name,))
                rows = cursor.fetchall()
                if rows:
                    return [(row['symbol'], row['name'], row['sector'],
                             row['security_type'], bool(row['is_sp500'])) for row in rows]
                return None
        except Exception as e:
            self.logger.error(f"Error getting stock list {list_name}: {e}")
            return None

    def get_stock_list_last_update(self, list_name: str) -> Optional[str]:
        """Get the last update timestamp for a stock list."""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT MAX(updated_at) as last_update FROM stock_securities WHERE list_name = ?
                ''', (list_name,))
                row = cursor.fetchone()
                return row['last_update'] if row and row['last_update'] else None
        except Exception as e:
            self.logger.error(f"Error getting stock list update time: {e}")
            return None

    def get_all_securities(self) -> List[tuple]:
        """Get all unique securities across all lists.

        Returns list of tuples (symbol, name, sector, security_type, is_sp500)
        """
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT DISTINCT symbol, name, sector, security_type, MAX(is_sp500) as is_sp500
                    FROM stock_securities
                    GROUP BY symbol
                    ORDER BY symbol
                ''')
                rows = cursor.fetchall()
                return [(row['symbol'], row['name'], row['sector'],
                         row['security_type'], bool(row['is_sp500'])) for row in rows]
        except Exception as e:
            self.logger.error(f"Error getting all securities: {e}")
            return []

    def get_stock_period_change(self, symbol: str, period: str = '1mo') -> Optional[float]:
        """Calculate percentage change over a period for a stock.

        Returns None if not enough historical data.
        """
        try:
            from datetime import datetime, timedelta

            # Calculate start date based on period
            end_date = datetime.now()
            if period == '1w':
                start_date = end_date - timedelta(days=7)
            elif period == '1mo':
                start_date = end_date - timedelta(days=30)
            elif period == '3mo':
                start_date = end_date - timedelta(days=90)
            elif period == '6mo':
                start_date = end_date - timedelta(days=180)
            elif period == '1y':
                start_date = end_date - timedelta(days=365)
            else:
                start_date = end_date - timedelta(days=30)

            stock_id = self.get_stock_id(symbol)
            if not stock_id:
                return None

            with self.get_connection() as conn:
                cursor = conn.cursor()
                # Get the earliest price in the period and the latest price
                cursor.execute('''
                    SELECT
                        (SELECT close_price FROM stock_price_history
                         WHERE stock_id = ? AND date >= ? ORDER BY date ASC LIMIT 1) as start_price,
                        (SELECT close_price FROM stock_price_history
                         WHERE stock_id = ? ORDER BY date DESC LIMIT 1) as end_price
                ''', (stock_id, start_date.strftime('%Y-%m-%d'), stock_id))
                row = cursor.fetchone()
                if row and row['start_price'] and row['end_price'] and row['start_price'] > 0:
                    return ((row['end_price'] - row['start_price']) / row['start_price']) * 100
                return None
        except Exception as e:
            self.logger.error(f"Error calculating period change for {symbol}: {e}")
            return None

    def get_bulk_stock_period_changes(self, symbols: List[str], period: str = '1mo') -> Dict[str, float]:
        """Calculate percentage change over a period for multiple stocks efficiently."""
        try:
            from datetime import datetime, timedelta

            with self.get_connection() as conn:
                cursor = conn.cursor()

                # Use current date as end_date
                end_date = datetime.now()
                end_str = end_date.strftime('%Y-%m-%d')

                # Calculate start date based on period
                if period == '1d':
                    start_date = end_date - timedelta(days=1)
                elif period == '5d' or period == '1w':
                    start_date = end_date - timedelta(days=7)
                elif period == '1mo':
                    start_date = end_date - timedelta(days=30)
                elif period == '3mo':
                    start_date = end_date - timedelta(days=90)
                elif period == '6mo':
                    start_date = end_date - timedelta(days=180)
                elif period == '1y':
                    start_date = end_date - timedelta(days=365)
                elif period == '2y':
                    start_date = end_date - timedelta(days=730)
                elif period == '5y':
                    start_date = end_date - timedelta(days=1825)
                else:
                    start_date = end_date - timedelta(days=30)

                start_str = start_date.strftime('%Y-%m-%d')

                # Get start and end prices for all stocks in one query
                cursor.execute('''
                    SELECT
                        sc.symbol,
                        start_prices.close_price as start_price,
                        end_prices.close_price as end_price
                    FROM stock_cache sc
                    LEFT JOIN (
                        SELECT sph.stock_id, sph.close_price
                        FROM stock_price_history sph
                        INNER JOIN (
                            SELECT stock_id, MIN(date) as min_date
                            FROM stock_price_history
                            WHERE date >= ?
                            GROUP BY stock_id
                        ) first_in_period ON sph.stock_id = first_in_period.stock_id AND sph.date = first_in_period.min_date
                    ) start_prices ON sc.id = start_prices.stock_id
                    LEFT JOIN (
                        SELECT sph.stock_id, sph.close_price
                        FROM stock_price_history sph
                        INNER JOIN (
                            SELECT stock_id, MAX(date) as max_date
                            FROM stock_price_history
                            GROUP BY stock_id
                        ) latest ON sph.stock_id = latest.stock_id AND sph.date = latest.max_date
                    ) end_prices ON sc.id = end_prices.stock_id
                ''', (start_str,))

                results = {}
                for row in cursor.fetchall():
                    if row['start_price'] and row['end_price'] and row['start_price'] > 0:
                        change = ((row['end_price'] - row['start_price']) / row['start_price']) * 100
                        results[row['symbol']] = change
                return results
        except Exception as e:
            self.logger.error(f"Error calculating bulk period changes: {e}")
            return {}

    def get_all_securities_with_data(self) -> List[Dict]:
        """Get all securities with their latest price and market cap data.

        Returns list of dicts with keys:
            symbol, name, sector, security_type, is_sp500,
            price, prev_close, change, change_percent, market_cap, pe_ratio, last_updated
        """
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                # Get latest prices for each stock (two most recent dates)
                cursor.execute('''
                    SELECT
                        ss.symbol,
                        ss.name,
                        ss.sector,
                        ss.security_type,
                        MAX(ss.is_sp500) as is_sp500,
                        ss.updated_at,
                        latest_price.close_price as price,
                        latest_price.date as price_date,
                        latest_mcap.market_cap,
                        latest_metrics.pe_ratio,
                        latest_metrics.current_price as metrics_price
                    FROM stock_securities ss
                    LEFT JOIN stock_cache sc ON ss.symbol = sc.symbol
                    LEFT JOIN (
                        SELECT sph.stock_id, sph.close_price, sph.date
                        FROM stock_price_history sph
                        INNER JOIN (
                            SELECT stock_id, MAX(date) as max_date
                            FROM stock_price_history
                            GROUP BY stock_id
                        ) latest ON sph.stock_id = latest.stock_id AND sph.date = latest.max_date
                    ) latest_price ON sc.id = latest_price.stock_id
                    LEFT JOIN (
                        SELECT smh.stock_id, smh.market_cap
                        FROM stock_market_cap_history smh
                        INNER JOIN (
                            SELECT stock_id, MAX(date) as max_date
                            FROM stock_market_cap_history
                            GROUP BY stock_id
                        ) latest ON smh.stock_id = latest.stock_id AND smh.date = latest.max_date
                    ) latest_mcap ON sc.id = latest_mcap.stock_id
                    LEFT JOIN (
                        SELECT sdm.stock_id, sdm.pe_ratio, sdm.current_price
                        FROM stock_daily_metrics sdm
                        INNER JOIN (
                            SELECT stock_id, MAX(date) as max_date
                            FROM stock_daily_metrics
                            GROUP BY stock_id
                        ) latest ON sdm.stock_id = latest.stock_id AND sdm.date = latest.max_date
                    ) latest_metrics ON sc.id = latest_metrics.stock_id
                    GROUP BY ss.symbol
                    ORDER BY ss.symbol
                ''')
                rows = cursor.fetchall()

                # Build symbol to stock_id mapping for prev close lookup
                symbol_to_stock_id = {}
                cursor.execute('SELECT id, symbol FROM stock_cache')
                for r in cursor.fetchall():
                    symbol_to_stock_id[r['symbol']] = r['id']

                # Get previous close for each stock (second most recent date)
                prev_closes = {}
                cursor.execute('''
                    SELECT sc.symbol, sph.close_price
                    FROM stock_price_history sph
                    JOIN stock_cache sc ON sph.stock_id = sc.id
                    WHERE (sph.stock_id, sph.date) IN (
                        SELECT stock_id, MAX(date)
                        FROM stock_price_history
                        WHERE date < (
                            SELECT MAX(date) FROM stock_price_history sph2
                            WHERE sph2.stock_id = stock_price_history.stock_id
                        )
                        GROUP BY stock_id
                    )
                ''')
                for r in cursor.fetchall():
                    prev_closes[r['symbol']] = r['close_price']

                result = []
                for row in rows:
                    price = row['price'] or row['metrics_price']
                    prev_close = prev_closes.get(row['symbol'])
                    change = None
                    change_percent = None
                    if price and prev_close and prev_close > 0:
                        change = price - prev_close
                        change_percent = (change / prev_close) * 100

                    result.append({
                        'symbol': row['symbol'],
                        'name': row['name'],
                        'sector': row['sector'],
                        'security_type': row['security_type'],
                        'is_sp500': bool(row['is_sp500']),
                        'price': price,
                        'change': change,
                        'change_percent': change_percent,
                        'market_cap': row['market_cap'],
                        'pe_ratio': row['pe_ratio'],
                        'last_updated': row['price_date'] or row['updated_at'],
                    })
                return result
        except Exception as e:
            self.logger.error(f"Error getting all securities with data: {e}")
            return []

    def get_all_crypto_with_data(self) -> List[Dict]:
        """Get all cryptocurrencies with their latest price and market cap data.

        Returns list of dicts with keys:
            coin_id, symbol, name, price, change, change_percent, market_cap, last_updated
        """
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT
                        cc.coin_id,
                        cc.symbol,
                        cc.name,
                        cc.created_at,
                        latest_price.close_price as price,
                        latest_price.date as price_date,
                        latest_mcap.market_cap
                    FROM crypto_cache cc
                    LEFT JOIN (
                        SELECT cph.crypto_id, cph.close_price, cph.date
                        FROM crypto_price_history cph
                        INNER JOIN (
                            SELECT crypto_id, MAX(date) as max_date
                            FROM crypto_price_history
                            GROUP BY crypto_id
                        ) latest ON cph.crypto_id = latest.crypto_id AND cph.date = latest.max_date
                    ) latest_price ON cc.id = latest_price.crypto_id
                    LEFT JOIN (
                        SELECT cmh.crypto_id, cmh.market_cap
                        FROM crypto_market_cap_history cmh
                        INNER JOIN (
                            SELECT crypto_id, MAX(date) as max_date
                            FROM crypto_market_cap_history
                            GROUP BY crypto_id
                        ) latest ON cmh.crypto_id = latest.crypto_id AND cmh.date = latest.max_date
                    ) latest_mcap ON cc.id = latest_mcap.crypto_id
                    WHERE cc.closed_at IS NULL
                    ORDER BY latest_mcap.market_cap DESC NULLS LAST
                ''')
                rows = cursor.fetchall()

                # Get previous close for each crypto
                prev_closes = {}
                cursor.execute('''
                    SELECT cc.coin_id, cph.close_price
                    FROM crypto_price_history cph
                    JOIN crypto_cache cc ON cph.crypto_id = cc.id
                    WHERE (cph.crypto_id, cph.date) IN (
                        SELECT crypto_id, MAX(date)
                        FROM crypto_price_history
                        WHERE date < (
                            SELECT MAX(date) FROM crypto_price_history cph2
                            WHERE cph2.crypto_id = crypto_price_history.crypto_id
                        )
                        GROUP BY crypto_id
                    )
                ''')
                for r in cursor.fetchall():
                    prev_closes[r['coin_id']] = r['close_price']

                result = []
                for row in rows:
                    price = row['price']
                    prev_close = prev_closes.get(row['coin_id'])
                    change = None
                    change_percent = None
                    if price and prev_close and prev_close > 0:
                        change = price - prev_close
                        change_percent = (change / prev_close) * 100

                    result.append({
                        'coin_id': row['coin_id'],
                        'symbol': row['symbol'],
                        'name': row['name'],
                        'price': price,
                        'change': change,
                        'change_percent': change_percent,
                        'market_cap': row['market_cap'],
                        'last_updated': row['price_date'] or row['created_at'],
                    })
                return result
        except Exception as e:
            self.logger.error(f"Error getting all crypto with data: {e}")
            return []

    def get_bulk_crypto_period_changes(self, period: str = '1mo') -> Dict[str, float]:
        """Calculate percentage change over a period for all crypto efficiently."""
        try:
            from datetime import datetime, timedelta

            with self.get_connection() as conn:
                cursor = conn.cursor()

                # Get the latest date in the database to use as end_date
                cursor.execute('SELECT MAX(date) FROM crypto_price_history')
                max_date_row = cursor.fetchone()
                if not max_date_row or not max_date_row[0]:
                    return {}
                end_date = datetime.strptime(max_date_row[0], '%Y-%m-%d')

                # Calculate start date based on period
                if period == '1d':
                    start_date = end_date - timedelta(days=1)
                elif period == '5d' or period == '1w':
                    start_date = end_date - timedelta(days=7)
                elif period == '1mo':
                    start_date = end_date - timedelta(days=30)
                elif period == '3mo':
                    start_date = end_date - timedelta(days=90)
                elif period == '6mo':
                    start_date = end_date - timedelta(days=180)
                elif period == '1y':
                    start_date = end_date - timedelta(days=365)
                elif period == '2y':
                    start_date = end_date - timedelta(days=730)
                elif period == '5y':
                    start_date = end_date - timedelta(days=1825)
                else:
                    start_date = end_date - timedelta(days=30)

                start_str = start_date.strftime('%Y-%m-%d')

                cursor.execute('''
                    SELECT
                        cc.coin_id,
                        start_prices.close_price as start_price,
                        end_prices.close_price as end_price
                    FROM crypto_cache cc
                    LEFT JOIN (
                        SELECT cph.crypto_id, cph.close_price
                        FROM crypto_price_history cph
                        INNER JOIN (
                            SELECT crypto_id, MIN(date) as min_date
                            FROM crypto_price_history
                            WHERE date >= ?
                            GROUP BY crypto_id
                        ) first_in_period ON cph.crypto_id = first_in_period.crypto_id AND cph.date = first_in_period.min_date
                    ) start_prices ON cc.id = start_prices.crypto_id
                    LEFT JOIN (
                        SELECT cph.crypto_id, cph.close_price
                        FROM crypto_price_history cph
                        INNER JOIN (
                            SELECT crypto_id, MAX(date) as max_date
                            FROM crypto_price_history
                            GROUP BY crypto_id
                        ) latest ON cph.crypto_id = latest.crypto_id AND cph.date = latest.max_date
                    ) end_prices ON cc.id = end_prices.crypto_id
                ''', (start_str,))

                results = {}
                for row in cursor.fetchall():
                    if row['start_price'] and row['end_price'] and row['start_price'] > 0:
                        change = ((row['end_price'] - row['start_price']) / row['start_price']) * 100
                        results[row['coin_id']] = change
                return results
        except Exception as e:
            self.logger.error(f"Error calculating bulk crypto period changes: {e}")
            return {}

    def get_stocks_needing_price_update(self, symbols: List[str], today_str: str = None) -> Dict[str, Optional[str]]:
        """Return symbols that need price updates.

        Returns dict of {symbol: last_date} where last_date is None if no history exists.
        """
        if today_str is None:
            today_str = datetime.now().strftime('%Y-%m-%d')
        needs: Dict[str, Optional[str]] = {}
        for symbol in symbols:
            last_date = self.get_stock_price_history_last_date(symbol)
            if last_date is None:
                needs[symbol] = None
            elif last_date < today_str:
                needs[symbol] = last_date
        return needs

    def get_bulk_stock_price_history(self, symbols: List[str]) -> Dict[str, Dict[str, float]]:
        """Get price history for multiple symbols."""
        result = {}
        for symbol in symbols:
            prices = self.get_stock_price_history(symbol)
            if prices:
                result[symbol] = prices
        return result

    def get_bulk_market_caps(self) -> Dict[str, float]:
        """Get most recent market cap for all stocks."""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT sc.symbol, mh.market_cap
                    FROM stock_cache sc
                    INNER JOIN (
                        SELECT stock_id, market_cap, MAX(date) as max_date
                        FROM stock_market_cap_history
                        GROUP BY stock_id
                    ) mh ON sc.id = mh.stock_id
                ''')
                return {row[0]: row[1] for row in cursor.fetchall()}
        except Exception as e:
            self.logger.error(f"Error getting bulk market caps: {e}")
            return {}

    def get_all_cached_stocks(self, include_closed: bool = False) -> List[Dict]:
        """Get all cached stocks."""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                if include_closed:
                    cursor.execute('SELECT * FROM stock_cache ORDER BY symbol')
                else:
                    cursor.execute('SELECT * FROM stock_cache WHERE closed_at IS NULL ORDER BY symbol')
                return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            self.logger.error(f"Error getting cached stocks: {e}")
            return []

    # ============================================================
    # CRYPTO CACHE MANAGEMENT
    # ============================================================

    def get_or_create_crypto(self, coin_id: str, symbol: str = None,
                              name: str = None) -> Optional[int]:
        """Get existing crypto ID or create new entry. Returns crypto_id."""
        self.logger.debug(f"get_or_create_crypto: {coin_id}")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT id FROM crypto_cache WHERE coin_id = ?', (coin_id.lower(),))
                row = cursor.fetchone()
                if row:
                    # Update symbol/name if provided
                    if symbol or name:
                        updates = []
                        values = []
                        if symbol:
                            updates.append("symbol = ?")
                            values.append(symbol.upper())
                        if name:
                            updates.append("name = ?")
                            values.append(name)
                        if updates:
                            values.append(coin_id.lower())
                            cursor.execute(f'''
                                UPDATE crypto_cache SET {", ".join(updates)} WHERE coin_id = ?
                            ''', values)
                    return row[0]
                else:
                    # Use coin_id as symbol fallback if no symbol provided (symbol is NOT NULL)
                    actual_symbol = symbol.upper() if symbol else coin_id.upper()
                    cursor.execute('''
                        INSERT INTO crypto_cache (coin_id, symbol, name)
                        VALUES (?, ?, ?)
                    ''', (coin_id.lower(), actual_symbol, name))
                    return cursor.lastrowid
        except Exception as e:
            self.logger.error(f"Error in get_or_create_crypto: {e}")
            return None

    def get_crypto_id(self, coin_id: str) -> Optional[int]:
        """Get crypto ID by coin_id, returns None if not found."""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT id FROM crypto_cache WHERE coin_id = ?', (coin_id.lower(),))
                row = cursor.fetchone()
                return row[0] if row else None
        except Exception as e:
            self.logger.error(f"Error getting crypto ID: {e}")
            return None

    def close_crypto(self, coin_id: str) -> bool:
        """Mark a crypto as closed (no longer tracked)."""
        self.logger.debug(f"close_crypto: {coin_id}")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE crypto_cache SET closed_at = CURRENT_TIMESTAMP WHERE coin_id = ?
                ''', (coin_id.lower(),))
                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error closing crypto: {e}")
            return False

    def save_crypto_price(self, coin_id: str, date: str, close_price: float,
                          volume: float = None) -> bool:
        """Save a single price point for a crypto."""
        try:
            crypto_id = self.get_or_create_crypto(coin_id)
            if not crypto_id:
                return False
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR REPLACE INTO crypto_price_history
                    (crypto_id, date, close_price, volume)
                    VALUES (?, ?, ?, ?)
                ''', (crypto_id, date, close_price, volume))
                return True
        except Exception as e:
            self.logger.error(f"Error saving crypto price: {e}")
            return False

    def save_crypto_prices_bulk(self, coin_id: str, prices: Dict[str, float]) -> bool:
        """Save multiple price points for a crypto. prices = {date: close_price}."""
        try:
            crypto_id = self.get_or_create_crypto(coin_id)
            if not crypto_id:
                return False
            with self.get_connection() as conn:
                cursor = conn.cursor()
                for date, close_price in prices.items():
                    cursor.execute('''
                        INSERT OR REPLACE INTO crypto_price_history
                        (crypto_id, date, close_price)
                        VALUES (?, ?, ?)
                    ''', (crypto_id, date, close_price))
                return True
        except Exception as e:
            self.logger.error(f"Error saving bulk crypto prices: {e}")
            return False

    def get_crypto_price_history(self, coin_id: str, start_date: str = None,
                                  end_date: str = None) -> Dict[str, float]:
        """Get price history for a crypto. Returns {date: close_price}."""
        try:
            crypto_id = self.get_crypto_id(coin_id)
            if not crypto_id:
                return {}
            with self.get_connection() as conn:
                cursor = conn.cursor()
                query = 'SELECT date, close_price FROM crypto_price_history WHERE crypto_id = ?'
                params = [crypto_id]
                if start_date:
                    query += ' AND date >= ?'
                    params.append(start_date)
                if end_date:
                    query += ' AND date <= ?'
                    params.append(end_date)
                query += ' ORDER BY date'
                cursor.execute(query, params)
                return {row[0]: row[1] for row in cursor.fetchall()}
        except Exception as e:
            self.logger.error(f"Error getting crypto price history: {e}")
            return {}

    def get_crypto_price_history_last_date(self, coin_id: str) -> Optional[str]:
        """Get the most recent date in price history for a crypto."""
        try:
            crypto_id = self.get_crypto_id(coin_id)
            if not crypto_id:
                return None
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT MAX(date) FROM crypto_price_history WHERE crypto_id = ?
                ''', (crypto_id,))
                row = cursor.fetchone()
                return row[0] if row and row[0] else None
        except Exception as e:
            self.logger.error(f"Error getting last crypto price date: {e}")
            return None

    def save_crypto_market_cap(self, coin_id: str, date: str, market_cap: float) -> bool:
        """Save market cap for a crypto on a specific date."""
        try:
            crypto_id = self.get_or_create_crypto(coin_id)
            if not crypto_id:
                return False
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR REPLACE INTO crypto_market_cap_history
                    (crypto_id, date, market_cap)
                    VALUES (?, ?, ?)
                ''', (crypto_id, date, market_cap))
                return True
        except Exception as e:
            self.logger.error(f"Error saving crypto market cap: {e}")
            return False

    def get_crypto_market_cap_history(self, coin_id: str, start_date: str = None,
                                       end_date: str = None) -> Dict[str, float]:
        """Get market cap history. Returns {date: market_cap}."""
        try:
            crypto_id = self.get_crypto_id(coin_id)
            if not crypto_id:
                return {}
            with self.get_connection() as conn:
                cursor = conn.cursor()
                query = 'SELECT date, market_cap FROM crypto_market_cap_history WHERE crypto_id = ?'
                params = [crypto_id]
                if start_date:
                    query += ' AND date >= ?'
                    params.append(start_date)
                if end_date:
                    query += ' AND date <= ?'
                    params.append(end_date)
                query += ' ORDER BY date'
                cursor.execute(query, params)
                return {row[0]: row[1] for row in cursor.fetchall()}
        except Exception as e:
            self.logger.error(f"Error getting crypto market cap history: {e}")
            return {}

    def save_crypto_daily_metrics(self, coin_id: str, date: str, metrics: Dict) -> bool:
        """Save daily metrics for a crypto."""
        try:
            crypto_id = self.get_or_create_crypto(coin_id)
            if not crypto_id:
                return False
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR REPLACE INTO crypto_daily_metrics
                    (crypto_id, date, circulating_supply, total_supply, max_supply,
                     market_cap_rank, fully_diluted_valuation, ath, ath_change_percent,
                     atl, atl_change_percent, price_change_24h_pct, price_change_7d_pct,
                     price_change_30d_pct, sma_50, sma_200, rsi_14, volume_24h)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    crypto_id, date,
                    metrics.get('circulating_supply'),
                    metrics.get('total_supply'),
                    metrics.get('max_supply'),
                    metrics.get('market_cap_rank'),
                    metrics.get('fully_diluted_valuation'),
                    metrics.get('ath'),
                    metrics.get('ath_change_percent'),
                    metrics.get('atl'),
                    metrics.get('atl_change_percent'),
                    metrics.get('price_change_24h_pct') or metrics.get('price_change_percentage_24h'),
                    metrics.get('price_change_7d_pct') or metrics.get('price_change_percentage_7d'),
                    metrics.get('price_change_30d_pct') or metrics.get('price_change_percentage_30d'),
                    metrics.get('sma_50'),
                    metrics.get('sma_200'),
                    metrics.get('rsi_14'),
                    metrics.get('volume_24h') or metrics.get('total_volume')
                ))
                return True
        except Exception as e:
            self.logger.error(f"Error saving crypto daily metrics: {e}")
            return False

    def get_crypto_daily_metrics(self, coin_id: str, date: str = None) -> Optional[Dict]:
        """Get daily metrics for a crypto. If date is None, returns most recent."""
        try:
            crypto_id = self.get_crypto_id(coin_id)
            if not crypto_id:
                return None
            with self.get_connection() as conn:
                cursor = conn.cursor()
                if date:
                    cursor.execute('''
                        SELECT * FROM crypto_daily_metrics WHERE crypto_id = ? AND date = ?
                    ''', (crypto_id, date))
                else:
                    cursor.execute('''
                        SELECT * FROM crypto_daily_metrics WHERE crypto_id = ?
                        ORDER BY date DESC LIMIT 1
                    ''', (crypto_id,))
                row = cursor.fetchone()
                return dict(row) if row else None
        except Exception as e:
            self.logger.error(f"Error getting crypto daily metrics: {e}")
            return None

    def get_cryptos_needing_price_update(self, coin_ids: List[str], today_str: str = None) -> Dict[str, Optional[str]]:
        """Return coin_ids that need price updates."""
        if today_str is None:
            today_str = datetime.now().strftime('%Y-%m-%d')
        needs: Dict[str, Optional[str]] = {}
        for coin_id in coin_ids:
            last_date = self.get_crypto_price_history_last_date(coin_id)
            if last_date is None:
                needs[coin_id] = None
            elif last_date < today_str:
                needs[coin_id] = last_date
        return needs

    def get_bulk_crypto_price_history(self, coin_ids: List[str]) -> Dict[str, Dict[str, float]]:
        """Get price history for multiple cryptos."""
        result = {}
        for coin_id in coin_ids:
            prices = self.get_crypto_price_history(coin_id)
            if prices:
                result[coin_id] = prices
        return result

    def get_bulk_crypto_market_caps(self) -> Dict[str, float]:
        """Get most recent market cap for all cryptos."""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT cc.coin_id, mh.market_cap
                    FROM crypto_cache cc
                    INNER JOIN (
                        SELECT crypto_id, market_cap, MAX(date) as max_date
                        FROM crypto_market_cap_history
                        GROUP BY crypto_id
                    ) mh ON cc.id = mh.crypto_id
                ''')
                return {row[0]: row[1] for row in cursor.fetchall()}
        except Exception as e:
            self.logger.error(f"Error getting bulk crypto market caps: {e}")
            return {}

    def get_all_cached_cryptos(self, include_closed: bool = False) -> List[Dict]:
        """Get all cached cryptos."""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                if include_closed:
                    cursor.execute('SELECT * FROM crypto_cache ORDER BY coin_id')
                else:
                    cursor.execute('SELECT * FROM crypto_cache WHERE closed_at IS NULL ORDER BY coin_id')
                return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            self.logger.error(f"Error getting cached cryptos: {e}")
            return []

    # ============================================================
    # TECHNICAL INDICATOR CALCULATIONS
    # ============================================================

    @staticmethod
    def calculate_sma(prices: List[float], period: int) -> Optional[float]:
        """Calculate Simple Moving Average for a list of prices.

        Args:
            prices: List of prices in chronological order (oldest first)
            period: Number of periods for the SMA (e.g., 50, 200)

        Returns:
            SMA value or None if not enough data
        """
        if len(prices) < period:
            return None
        return sum(prices[-period:]) / period

    @staticmethod
    def calculate_rsi(prices: List[float], period: int = 14) -> Optional[float]:
        """Calculate Relative Strength Index.

        RSI = 100 - (100 / (1 + RS))
        RS = Average Gain / Average Loss over the period

        Args:
            prices: List of prices in chronological order (oldest first)
            period: Number of periods for RSI (default 14)

        Returns:
            RSI value (0-100) or None if not enough data
        """
        if len(prices) < period + 1:
            return None

        # Calculate price changes
        changes = [prices[i] - prices[i-1] for i in range(1, len(prices))]

        # Get the most recent 'period' changes
        recent_changes = changes[-period:]

        # Separate gains and losses
        gains = [c if c > 0 else 0 for c in recent_changes]
        losses = [-c if c < 0 else 0 for c in recent_changes]

        avg_gain = sum(gains) / period
        avg_loss = sum(losses) / period

        if avg_loss == 0:
            return 100.0  # No losses means RSI is 100

        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))
        return round(rsi, 2)

    @staticmethod
    def calculate_avg_volume(volumes: List[int], period: int = 10) -> Optional[int]:
        """Calculate average volume over a period.

        Args:
            volumes: List of volumes in chronological order
            period: Number of periods to average (default 10)

        Returns:
            Average volume or None if not enough data
        """
        if len(volumes) < period:
            return None
        return int(sum(volumes[-period:]) / period)

    def calculate_stock_technicals(self, symbol: str, as_of_date: str = None) -> Dict:
        """Calculate technical indicators for a stock based on price history.

        Args:
            symbol: Stock symbol
            as_of_date: Date to calculate as of (default: today)

        Returns:
            Dict with sma_50, sma_200, rsi_14, avg_volume_10d
        """
        try:
            # Get price history
            prices_dict = self.get_stock_price_history(symbol)
            if not prices_dict:
                return {}

            # Sort by date and get prices list
            sorted_dates = sorted(prices_dict.keys())
            if as_of_date:
                sorted_dates = [d for d in sorted_dates if d <= as_of_date]

            prices = [prices_dict[d] for d in sorted_dates]

            result = {
                'sma_50': self.calculate_sma(prices, 50),
                'sma_200': self.calculate_sma(prices, 200),
                'rsi_14': self.calculate_rsi(prices, 14),
            }

            # Get volume data for avg_volume_10d
            stock_id = self.get_stock_id(symbol)
            if stock_id:
                with self.get_connection() as conn:
                    cursor = conn.cursor()
                    query = '''
                        SELECT volume FROM stock_price_history
                        WHERE stock_id = ? AND volume IS NOT NULL
                        ORDER BY date DESC LIMIT 10
                    '''
                    cursor.execute(query, (stock_id,))
                    volumes = [row[0] for row in cursor.fetchall() if row[0]]
                    if volumes:
                        result['avg_volume_10d'] = int(sum(volumes) / len(volumes))

            return result
        except Exception as e:
            self.logger.error(f"Error calculating stock technicals: {e}")
            return {}

    def calculate_crypto_technicals(self, coin_id: str, as_of_date: str = None) -> Dict:
        """Calculate technical indicators for a crypto based on price history.

        Args:
            coin_id: Crypto coin ID
            as_of_date: Date to calculate as of (default: today)

        Returns:
            Dict with sma_50, sma_200, rsi_14
        """
        try:
            # Get price history
            prices_dict = self.get_crypto_price_history(coin_id)
            if not prices_dict:
                return {}

            # Sort by date and get prices list
            sorted_dates = sorted(prices_dict.keys())
            if as_of_date:
                sorted_dates = [d for d in sorted_dates if d <= as_of_date]

            prices = [prices_dict[d] for d in sorted_dates]

            return {
                'sma_50': self.calculate_sma(prices, 50),
                'sma_200': self.calculate_sma(prices, 200),
                'rsi_14': self.calculate_rsi(prices, 14),
            }
        except Exception as e:
            self.logger.error(f"Error calculating crypto technicals: {e}")
            return {}

    def update_stock_technicals(self, symbol: str, date: str = None) -> bool:
        """Calculate and update technical indicators for a stock's daily metrics.

        Args:
            symbol: Stock symbol
            date: Date to update (default: today)

        Returns:
            True if successful
        """
        if date is None:
            date = datetime.now().strftime('%Y-%m-%d')

        try:
            technicals = self.calculate_stock_technicals(symbol, date)
            if not technicals:
                return False

            # Get existing metrics or create new
            metrics = self.get_stock_daily_metrics(symbol, date) or {}
            metrics.update(technicals)

            return self.save_stock_daily_metrics(symbol, date, metrics)
        except Exception as e:
            self.logger.error(f"Error updating stock technicals: {e}")
            return False

    def update_crypto_technicals(self, coin_id: str, date: str = None) -> bool:
        """Calculate and update technical indicators for a crypto's daily metrics.

        Args:
            coin_id: Crypto coin ID
            date: Date to update (default: today)

        Returns:
            True if successful
        """
        if date is None:
            date = datetime.now().strftime('%Y-%m-%d')

        try:
            technicals = self.calculate_crypto_technicals(coin_id, date)
            if not technicals:
                return False

            # Get existing metrics or create new
            metrics = self.get_crypto_daily_metrics(coin_id, date) or {}
            metrics.update(technicals)

            return self.save_crypto_daily_metrics(coin_id, date, metrics)
        except Exception as e:
            self.logger.error(f"Error updating crypto technicals: {e}")
            return False