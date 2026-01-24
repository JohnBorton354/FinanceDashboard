"""
Data Manager - SQLite Version
Handles all financial data operations using SQLite database with multiple tables:

Transaction Management:
- transaction_types: Stores unique transaction type definitions (category mappings)
- transactions: Stores individual transaction records with foreign key to transaction_types
- category_mappings: Learns and stores category predictions based on descriptions

Asset Management:
- possessions: Tracks physical assets (vehicles, electronics, etc.)
- investments: Tracks investment accounts (401k, IRA, stocks, etc.)
- savings_accounts: Tracks savings/checking accounts
- loans: Tracks debts and loans (mortgages, auto loans, etc.)
"""

import sqlite3
import os
import pandas as pd
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
from contextlib import contextmanager

from constants import *

# Valid date range options

class DataManager:
    """Manages transaction data using SQLite database"""
    
    # Valid transaction types
    VALID_TRANSACTION_TYPES = ['Income', 'Expense', 'Retirement/Savings']
    
    def __init__(self, db_file: str = "finance_data.db"):
        self.db_file = db_file
        self.init_database()
        self.category_mapper = CategoryMapper(self)
    
    @contextmanager
    def get_connection(self):
        """Context manager for database connections"""
        conn = sqlite3.connect(self.db_file)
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
        """Initialize database schema with all tables"""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # ============================================================
            # TRANSACTION MANAGEMENT TABLES
            # ============================================================

            # Create transaction_types table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS transaction_types (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    description TEXT NOT NULL UNIQUE,
                    type TEXT NOT NULL CHECK(type IN ('Income', 'Expense', 'Retirement/Savings')),
                    category TEXT NOT NULL,
                    subcategory TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            # Create transactions table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date DATE NOT NULL,
                    amount REAL NOT NULL CHECK(amount >= 0),
                    transaction_type_id INTEGER NOT NULL,
                    notes TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (transaction_type_id) REFERENCES transaction_types(id) ON DELETE RESTRICT
                )
            ''')

            # Create category_mappings table (for learned predictions)
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS category_mappings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    normalized_key TEXT NOT NULL UNIQUE,
                    original_description TEXT NOT NULL,
                    category TEXT NOT NULL,
                    subcategory TEXT,
                    transaction_type TEXT NOT NULL,
                    is_ambiguous BOOLEAN DEFAULT 0,
                    usage_count INTEGER DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            # ============================================================
            # ASSET MANAGEMENT TABLES
            # ============================================================

            # Create possessions table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS possessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    category TEXT NOT NULL,
                    purchase_date DATE,
                    purchase_price REAL DEFAULT 0,
                    current_value REAL DEFAULT 0,
                    notes TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            # Create investments table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS investments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    type TEXT NOT NULL,
                    initial_investment REAL DEFAULT 0,
                    current_value REAL DEFAULT 0,
                    return_rate REAL DEFAULT 0,
                    notes TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            # Create savings_accounts table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS savings_accounts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    bank TEXT,
                    balance REAL DEFAULT 0,
                    interest_rate REAL DEFAULT 0,
                    account_type TEXT,
                    notes TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            # Create loans table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS loans (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    type TEXT NOT NULL,
                    original_amount REAL DEFAULT 0,
                    remaining_balance REAL DEFAULT 0,
                    interest_rate REAL DEFAULT 0,
                    monthly_payment REAL DEFAULT 0,
                    notes TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            # ============================================================
            # INDEXES FOR PERFORMANCE
            # ============================================================

            # Transaction indexes
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_transactions_date
                ON transactions(date)
            ''')

            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_transactions_type_id
                ON transactions(transaction_type_id)
            ''')

            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_transaction_types_description
                ON transaction_types(description)
            ''')

            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_transaction_types_type_category
                ON transaction_types(type, category)
            ''')

            # Category mapping indexes
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_category_mappings_key
                ON category_mappings(normalized_key)
            ''')

            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_category_mappings_type
                ON category_mappings(transaction_type)
            ''')

            # Populate default transaction types
            self._populate_default_transaction_types(conn)

    def _populate_default_transaction_types(self, conn):
        """Populate transaction_types table with all possible combinations"""
        cursor = conn.cursor()

        # Check if table already has data
        cursor.execute('SELECT COUNT(*) FROM transaction_types')
        count = cursor.fetchone()[0]

        if count > 0:
            # Already populated, skip
            return

        print("Populating default transaction types...")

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
                        print(f"Error inserting {description}: {e}")
            else:
                # Category with no subcategories
                description = f"Income - {category}"
                try:
                    cursor.execute('''
                        INSERT OR IGNORE INTO transaction_types (description, type, category, subcategory)
                        VALUES (?, ?, ?, ?)
                    ''', (description, 'Income', category, None))
                except Exception as e:
                    print(f"Error inserting {description}: {e}")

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
                        print(f"Error inserting {description}: {e}")
            else:
                # Category with no subcategories
                description = f"Expense - {category}"
                try:
                    cursor.execute('''
                        INSERT OR IGNORE INTO transaction_types (description, type, category, subcategory)
                        VALUES (?, ?, ?, ?)
                    ''', (description, 'Expense', category, None))
                except Exception as e:
                    print(f"Error inserting {description}: {e}")

        # Retirement/Savings combinations
        for category in SAVINGS_CATEGORIES:
            subcategories = SAVINGS_SUBCATEGORIES.get(category, [])
            if subcategories:
                for subcategory in subcategories:
                    description = f"Retirement/Savings - {category} - {subcategory}"
                    try:
                        cursor.execute('''
                            INSERT OR IGNORE INTO transaction_types (description, type, category, subcategory)
                            VALUES (?, ?, ?, ?)
                        ''', (description, 'Retirement/Savings', category, subcategory))
                    except Exception as e:
                        print(f"Error inserting {description}: {e}")
            else:
                # Category with no subcategories
                description = f"Retirement/Savings - {category}"
                try:
                    cursor.execute('''
                        INSERT OR IGNORE INTO transaction_types (description, type, category, subcategory)
                        VALUES (?, ?, ?, ?)
                    ''', (description, 'Retirement/Savings', category, None))
                except Exception as e:
                    print(f"Error inserting {description}: {e}")

        conn.commit()

        # Count how many were inserted
        cursor.execute('SELECT COUNT(*) FROM transaction_types')
        total = cursor.fetchone()[0]
        print(f"Populated {total} default transaction types")

    def get_or_create_transaction_type(self, description: str, type: str, 
                                       category: str, subcategory: str = None) -> int:
        """
        Get existing transaction type ID or create new one.
        Returns the transaction_type_id.
        """
        if type not in self.VALID_TRANSACTION_TYPES:
            raise ValueError(f"Invalid transaction type: {type}")
        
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
        """Add a new transaction"""
        try:
            # Validate inputs
            if type not in self.VALID_TRANSACTION_TYPES:
                print(f"Invalid transaction type: {type}")
                return False
            
            if amount < 0:
                print("Amount must be non-negative")
                return False
            
            # Parse and validate date
            try:
                datetime.strptime(date, "%Y-%m-%d")
            except ValueError:
                print("Invalid date format. Use YYYY-MM-DD")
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
            
            # Learn from this transaction
            self.category_mapper.learn_from_transaction(
                description, category, subcategory or '', type
            )
            
            return True
            
        except Exception as e:
            print(f"Error adding transaction: {e}")
            return False
    
    def delete_transaction(self, transaction_id: int) -> bool:
        """Delete a transaction by ID"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM transactions WHERE id = ?', (transaction_id,))
                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error deleting transaction: {e}")
            return False
    
    def delete_all_transactions(self) -> bool:
        """Delete all transactions (but keep transaction types)"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM transactions')
            return True
        except Exception as e:
            print(f"Error deleting all transactions: {e}")
            return False
    
    def update_transaction(self, transaction_id: int, date: str = None, 
                          amount: float = None, description: str = None,
                          type: str = None, category: str = None, 
                          subcategory: str = None, notes: str = None) -> bool:
        """Update an existing transaction"""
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
                    print(f"Transaction {transaction_id} not found")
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
                if new_type not in self.VALID_TRANSACTION_TYPES:
                    print(f"Invalid transaction type: {new_type}")
                    return False
                
                if new_amount < 0:
                    print("Amount must be non-negative")
                    return False
                
                # Get or create transaction type
                transaction_type_id = self.get_or_create_transaction_type(
                    new_description, new_type, new_category, new_subcategory
                )
                
                # Update transaction
                cursor.execute('''
                    UPDATE transactions 
                    SET date = ?, amount = ?, transaction_type_id = ?, notes = ?
                    WHERE id = ?
                ''', (new_date, new_amount, transaction_type_id, new_notes, transaction_id))
                
                return cursor.rowcount > 0
                
        except Exception as e:
            print(f"Error updating transaction: {e}")
            return False
    
    def update_all_similar_transactions(self, description: str, type: str, 
                                       category: str, subcategory: str = None) -> int:
        """
        Update all transactions with matching description to have new type/category/subcategory.
        Returns the number of transactions updated.
        """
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
            
            # Learn from this update
            if updated_count > 0:
                self.category_mapper.learn_from_transaction(
                    description, category, subcategory or '', type
                )
            
            return updated_count
            
        except Exception as e:
            print(f"Error updating similar transactions: {e}")
            return 0
    
    def filter_by_date_range(self, date_range: str) -> Tuple[Optional[str], Optional[str]]:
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
            print(f"Invalid date range: {date_range}. Using 'All Time'.")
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
            
                print(query)
                df = pd.read_sql_query(query, conn, parse_dates=['date'])
                print(df)
                return df
                
        except Exception as e:
            print(f"Error getting transactions dataframe: {e}")
            return pd.DataFrame()



    def get_transactions_df(self, date_range: str = "All Time") -> pd.DataFrame:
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
            print(f"Error getting transactions dataframe: {e}")
            return pd.DataFrame()
    
    def get_transaction_types_df(self) -> pd.DataFrame:
        """Get all transaction types as DataFrame"""
        try:
            with self.get_connection() as conn:
                df = pd.read_sql_query('''
                    SELECT * FROM transaction_types ORDER BY description
                ''', conn)
                return df
        except Exception as e:
            print(f"Error getting transaction types: {e}")
            return pd.DataFrame()
    
    def get_financial_summary(self, date_range: str = "All Time") -> Dict:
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
        savings_df = df[df['type'] == 'Retirement/Savings']
        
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
        """Get category breakdown for specific transaction type"""
        if transaction_type not in self.VALID_TRANSACTION_TYPES:
            print(f"Invalid transaction type: {transaction_type}")
            return pd.Series()
        
        df = self.get_transactions_df(date_range)
        
        if df.empty:
            return pd.Series()
        
        filtered_df = df[df['type'] == transaction_type]
        if filtered_df.empty:
            return pd.Series()
        
        return filtered_df.groupby('category')['amount'].sum().sort_values(ascending=False)
    
    def get_savings_breakdown(self, date_range: str = "All Time") -> Dict:
        """Get detailed breakdown of retirement/savings by category"""
        df = self.get_transactions_df(date_range)
        
        if df.empty:
            return {}
        
        savings_df = df[df['type'] == 'Retirement/Savings']
        if savings_df.empty:
            return {}
        
        breakdown = savings_df.groupby('category')['amount'].sum().to_dict()
        breakdown['total'] = sum(breakdown.values())
        
        return breakdown
    
    def import_transactions(self, transactions: List[Dict]) -> Tuple[int, int]:
        """
        Import multiple transactions.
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
                
                if self.add_transaction(date, amount, description, txn_type, 
                                       category, subcategory, notes):
                    success_count += 1
                else:
                    failure_count += 1
                    
            except Exception as e:
                print(f"Error importing transaction: {e}")
                failure_count += 1
        
        return success_count, failure_count
    
    def learn_from_existing_data(self):
        """Learn categories from existing transactions"""
        try:
            df = self.get_transactions_df()
            if not df.empty:
                for _, row in df.iterrows():
                    self.category_mapper.learn_from_transaction(
                        row['description'],
                        row['category'],
                        row.get('subcategory', ''),
                        row['type'],
                        single=False
                    )
                self.category_mapper.save_mappings()
        except Exception as e:
            print(f"Error learning from existing data: {e}")
    
    def get_categories(self, type: str) -> List[str]:
        """Get all unique categories for a given transaction type from the database"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT DISTINCT category 
                    FROM transaction_types 
                    WHERE type = ?
                    ORDER BY category
                ''', (type,))
                
                return [row[0] for row in cursor.fetchall()]
        except Exception as e:
            print(f"Error getting categories: {e}")
            return []
    
    def get_subcategories(self, type: str, category: str) -> List[str]:
        """Get all unique subcategories for a given type and category from the database"""
        print("Getting subcategories")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                query = '''
                    SELECT DISTINCT subcategory 
                    FROM transaction_types 
                    WHERE type = '{}' AND category = '{}' AND subcategory IS NOT NULL
                    ORDER BY subcategory
                '''.format(type, category)
                cursor.execute(query)
                print(query)
                res = [row[0] for row in cursor.fetchall()]
                print("returning: ", res)
                return res
        except Exception as e:
            print(f"Error getting subcategories: {e}")
            return []

    # ============================================================
    # POSSESSIONS MANAGEMENT
    # ============================================================

    def add_possession(self, name: str, category: str, purchase_date: str = None,
                      purchase_price: float = 0, current_value: float = 0,
                      notes: str = None) -> Optional[int]:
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
            print(f"Error adding possession: {e}")
            return None

    def update_possession(self, possession_id: int, name: str = None, category: str = None,
                         purchase_date: str = None, purchase_price: float = None,
                         current_value: float = None, notes: str = None) -> bool:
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
            print(f"Error updating possession: {e}")
            return False

    def delete_possession(self, possession_id: int) -> bool:
        """Delete a possession"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM possessions WHERE id = ?', (possession_id,))
                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error deleting possession: {e}")
            return False

    def get_possessions_df(self) -> pd.DataFrame:
        """Get all possessions as DataFrame"""
        try:
            with self.get_connection() as conn:
                df = pd.read_sql_query('SELECT * FROM possessions ORDER BY name', conn)
                return df
        except Exception as e:
            print(f"Error getting possessions: {e}")
            return pd.DataFrame()

    def get_total_possessions_value(self) -> float:
        """Get total current value of all possessions"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT SUM(current_value) FROM possessions')
                result = cursor.fetchone()[0]
                return result if result else 0.0
        except Exception as e:
            print(f"Error getting total possessions value: {e}")
            return 0.0

    # ============================================================
    # INVESTMENTS MANAGEMENT
    # ============================================================

    def add_investment(self, name: str, type: str, initial_investment: float = 0,
                      current_value: float = 0, return_rate: float = 0,
                      notes: str = None) -> Optional[int]:
        """Add a new investment"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO investments (name, type, initial_investment,
                                           current_value, return_rate, notes)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (name, type, initial_investment, current_value, return_rate, notes))
                return cursor.lastrowid
        except Exception as e:
            print(f"Error adding investment: {e}")
            return None

    def update_investment(self, investment_id: int, name: str = None, type: str = None,
                         initial_investment: float = None, current_value: float = None,
                         return_rate: float = None, notes: str = None) -> bool:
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
                new_notes = notes if notes is not None else current['notes']

                cursor.execute('''
                    UPDATE investments
                    SET name = ?, type = ?, initial_investment = ?, current_value = ?,
                        return_rate = ?, notes = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                ''', (new_name, new_type, new_initial, new_current_value,
                      new_return_rate, new_notes, investment_id))

                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error updating investment: {e}")
            return False

    def delete_investment(self, investment_id: int) -> bool:
        """Delete an investment"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM investments WHERE id = ?', (investment_id,))
                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error deleting investment: {e}")
            return False

    def get_investments_df(self) -> pd.DataFrame:
        """Get all investments as DataFrame"""
        try:
            with self.get_connection() as conn:
                df = pd.read_sql_query('SELECT * FROM investments ORDER BY name', conn)
                return df
        except Exception as e:
            print(f"Error getting investments: {e}")
            return pd.DataFrame()

    def get_total_investments_value(self) -> float:
        """Get total current value of all investments"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT SUM(current_value) FROM investments')
                result = cursor.fetchone()[0]
                return result if result else 0.0
        except Exception as e:
            print(f"Error getting total investments value: {e}")
            return 0.0

    # ============================================================
    # SAVINGS ACCOUNTS MANAGEMENT
    # ============================================================

    def add_savings_account(self, name: str, bank: str = None, balance: float = 0,
                           interest_rate: float = 0, account_type: str = None,
                           notes: str = None) -> Optional[int]:
        """Add a new savings account"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO savings_accounts (name, bank, balance, interest_rate,
                                                 account_type, notes)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (name, bank, balance, interest_rate, account_type, notes))
                return cursor.lastrowid
        except Exception as e:
            print(f"Error adding savings account: {e}")
            return None

    def update_savings_account(self, account_id: int, name: str = None, bank: str = None,
                              balance: float = None, interest_rate: float = None,
                              account_type: str = None, notes: str = None) -> bool:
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
                new_notes = notes if notes is not None else current['notes']

                cursor.execute('''
                    UPDATE savings_accounts
                    SET name = ?, bank = ?, balance = ?, interest_rate = ?,
                        account_type = ?, notes = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                ''', (new_name, new_bank, new_balance, new_interest_rate,
                      new_account_type, new_notes, account_id))

                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error updating savings account: {e}")
            return False

    def delete_savings_account(self, account_id: int) -> bool:
        """Delete a savings account"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM savings_accounts WHERE id = ?', (account_id,))
                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error deleting savings account: {e}")
            return False

    def get_savings_accounts_df(self) -> pd.DataFrame:
        """Get all savings accounts as DataFrame"""
        try:
            with self.get_connection() as conn:
                df = pd.read_sql_query('SELECT * FROM savings_accounts ORDER BY name', conn)
                return df
        except Exception as e:
            print(f"Error getting savings accounts: {e}")
            return pd.DataFrame()

    def get_total_savings_balance(self) -> float:
        """Get total balance of all savings accounts"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT SUM(balance) FROM savings_accounts')
                result = cursor.fetchone()[0]
                return result if result else 0.0
        except Exception as e:
            print(f"Error getting total savings balance: {e}")
            return 0.0

    # ============================================================
    # LOANS MANAGEMENT
    # ============================================================

    def add_loan(self, name: str, type: str, original_amount: float = 0,
                remaining_balance: float = 0, interest_rate: float = 0,
                monthly_payment: float = 0, notes: str = None) -> Optional[int]:
        """Add a new loan"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO loans (name, type, original_amount, remaining_balance,
                                     interest_rate, monthly_payment, notes)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (name, type, original_amount, remaining_balance,
                      interest_rate, monthly_payment, notes))
                return cursor.lastrowid
        except Exception as e:
            print(f"Error adding loan: {e}")
            return None

    def update_loan(self, loan_id: int, name: str = None, type: str = None,
                   original_amount: float = None, remaining_balance: float = None,
                   interest_rate: float = None, monthly_payment: float = None,
                   notes: str = None) -> bool:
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
                new_notes = notes if notes is not None else current['notes']

                cursor.execute('''
                    UPDATE loans
                    SET name = ?, type = ?, original_amount = ?, remaining_balance = ?,
                        interest_rate = ?, monthly_payment = ?, notes = ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                ''', (new_name, new_type, new_original, new_remaining,
                      new_interest_rate, new_monthly_payment, new_notes, loan_id))

                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error updating loan: {e}")
            return False

    def delete_loan(self, loan_id: int) -> bool:
        """Delete a loan"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM loans WHERE id = ?', (loan_id,))
                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error deleting loan: {e}")
            return False

    def get_loans_df(self) -> pd.DataFrame:
        """Get all loans as DataFrame"""
        try:
            with self.get_connection() as conn:
                df = pd.read_sql_query('SELECT * FROM loans ORDER BY name', conn)
                return df
        except Exception as e:
            print(f"Error getting loans: {e}")
            return pd.DataFrame()

    def get_total_debt(self) -> float:
        """Get total remaining balance of all loans"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT SUM(remaining_balance) FROM loans')
                result = cursor.fetchone()[0]
                return result if result else 0.0
        except Exception as e:
            print(f"Error getting total debt: {e}")
            return 0.0

    # ============================================================
    # COMPREHENSIVE FINANCIAL SUMMARY
    # ============================================================

    def get_net_worth(self) -> Dict:
        """Calculate comprehensive net worth"""
        assets = {
            'possessions': self.get_total_possessions_value(),
            'investments': self.get_total_investments_value(),
            'savings': self.get_total_savings_balance()
        }

        liabilities = {
            'loans': self.get_total_debt()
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

    # ============================================================
    # DATA MIGRATION UTILITIES
    # ============================================================

    def migrate_assets_from_json(self, filepath: str = 'assets.json') -> Dict:
        """Migrate assets from JSON file to SQLite database"""
        if not os.path.exists(filepath):
            return {'success': False, 'message': 'File not found'}

        try:
            import json
            with open(filepath, 'r') as f:
                data = json.load(f)

            counts = {'possessions': 0, 'investments': 0, 'savings': 0, 'loans': 0}

            # Migrate possessions
            for item in data.get('possessions', []):
                if self.add_possession(
                    name=item['name'],
                    category=item['category'],
                    purchase_date=item.get('purchase_date'),
                    purchase_price=item.get('purchase_price', 0),
                    current_value=item.get('current_value', 0),
                    notes=item.get('notes')
                ):
                    counts['possessions'] += 1

            # Migrate investments
            for item in data.get('investments', []):
                if self.add_investment(
                    name=item['name'],
                    type=item['type'],
                    initial_investment=item.get('initial_investment', 0),
                    current_value=item.get('current_value', 0),
                    return_rate=item.get('return_rate', 0),
                    notes=item.get('notes')
                ):
                    counts['investments'] += 1

            # Migrate savings
            for item in data.get('savings', []):
                if self.add_savings_account(
                    name=item['name'],
                    bank=item.get('bank'),
                    balance=item.get('balance', 0),
                    interest_rate=item.get('interest_rate', 0),
                    account_type=item.get('type'),
                    notes=item.get('notes')
                ):
                    counts['savings'] += 1

            # Migrate loans
            for item in data.get('loans', []):
                if self.add_loan(
                    name=item['name'],
                    type=item['type'],
                    original_amount=item.get('original_amount', 0),
                    remaining_balance=item.get('remaining_balance', 0),
                    interest_rate=item.get('interest_rate', 0),
                    monthly_payment=item.get('monthly_payment', 0),
                    notes=item.get('notes')
                ):
                    counts['loans'] += 1

            return {
                'success': True,
                'counts': counts,
                'message': f"Migrated {sum(counts.values())} total items"
            }

        except Exception as e:
            return {'success': False, 'message': f"Migration error: {str(e)}"}


class CategoryMapper:
    """Learns and applies category/subcategory mappings based on transaction descriptions using SQLite"""

    def __init__(self, data_manager: DataManager, mapping_file='category_mappings.json'):
        self.data_manager = data_manager
        self.mapping_file = mapping_file
        # Attempt to migrate from JSON on first run
        self._migrate_from_json_if_needed()

    def _migrate_from_json_if_needed(self):
        """One-time migration from JSON to SQLite"""
        # Check if database is empty and JSON file exists
        try:
            with self.data_manager.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT COUNT(*) FROM category_mappings')
                count = cursor.fetchone()[0]

                # If database is empty and JSON exists, migrate
                if count == 0 and os.path.exists(self.mapping_file):
                    print(f"Migrating category mappings from {self.mapping_file} to SQLite...")
                    import json
                    with open(self.mapping_file, 'r', encoding='utf-8') as f:
                        mappings = json.load(f)

                    migrated = 0
                    for key, data in mappings.items():
                        cursor.execute('''
                            INSERT OR IGNORE INTO category_mappings
                            (normalized_key, original_description, category, subcategory,
                             transaction_type, is_ambiguous)
                            VALUES (?, ?, ?, ?, ?, ?)
                        ''', (key, data.get('original_description', ''),
                              data['category'], data.get('subcategory', ''),
                              data['type'], data.get('ambiguous', 0)))
                        if cursor.rowcount > 0:
                            migrated += 1

                    print(f"Migrated {migrated} category mappings to SQLite")
        except Exception as e:
            print(f"Error during category mapping migration: {e}")

    def load_mappings(self) -> Dict:
        """Load saved category mappings from database (for backward compatibility)"""
        mappings = {}
        try:
            with self.data_manager.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT * FROM category_mappings')
                for row in cursor.fetchall():
                    mappings[row['normalized_key']] = {
                        'category': row['category'],
                        'subcategory': row['subcategory'],
                        'type': row['transaction_type'],
                        'original_description': row['original_description'],
                        'ambiguous': bool(row['is_ambiguous'])
                    }
        except Exception as e:
            print(f"Error loading mappings from database: {e}")
        return mappings

    def save_mappings(self):
        """Save category mappings (deprecated - now uses learn_from_transaction)"""
        # This method is kept for backward compatibility but does nothing
        # since we now save directly to database in learn_from_transaction
        pass

    def learn_from_transaction(self, description: str, category: str,
                              subcategory: str, transaction_type: str,
                              single: bool = True):
        """Learn category/subcategory mapping from a transaction

        Note: 'single' parameter kept for backward compatibility but no longer used
        """
        if not description:
            return

        # Create a normalized key from description
        key = self._normalize_description(description)

        try:
            with self.data_manager.get_connection() as conn:
                cursor = conn.cursor()

                # Check if mapping already exists
                cursor.execute('''
                    SELECT id, usage_count FROM category_mappings
                    WHERE normalized_key = ?
                ''', (key,))

                existing = cursor.fetchone()

                if existing:
                    # Update existing mapping and increment usage count
                    cursor.execute('''
                        UPDATE category_mappings
                        SET category = ?, subcategory = ?, transaction_type = ?,
                            usage_count = usage_count + 1,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE id = ?
                    ''', (category, subcategory, transaction_type, existing['id']))
                else:
                    # Insert new mapping
                    cursor.execute('''
                        INSERT INTO category_mappings
                        (normalized_key, original_description, category, subcategory,
                         transaction_type, is_ambiguous)
                        VALUES (?, ?, ?, ?, ?, ?)
                    ''', (key, description, category, subcategory or '',
                          transaction_type, 0))

        except Exception as e:
            print(f"Error learning from transaction: {e}")

    def predict_category(self, description: str, transaction_type: str) -> Optional[Dict]:
        """Predict category/subcategory based on description"""
        if not description:
            return None

        key = self._normalize_description(description)

        try:
            with self.data_manager.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT category, subcategory, is_ambiguous
                    FROM category_mappings
                    WHERE normalized_key = ? AND transaction_type = ?
                ''', (key, transaction_type))

                result = cursor.fetchone()

                if result:
                    # Don't predict if marked as ambiguous
                    if result['is_ambiguous']:
                        return None

                    return {
                        'category': result['category'],
                        'subcategory': result['subcategory']
                    }
        except Exception as e:
            print(f"Error predicting category: {e}")

        return None

    def _normalize_description(self, description: str) -> str:
        """Normalize description for matching"""
        # Convert to lowercase, remove extra whitespace
        normalized = ' '.join(description.lower().split())
        # Remove common punctuation
        for char in '.,!?;:':
            normalized = normalized.replace(char, '')
        return normalized

    def get_all_mappings(self) -> pd.DataFrame:
        """Get all category mappings as DataFrame"""
        try:
            with self.data_manager.get_connection() as conn:
                df = pd.read_sql_query('''
                    SELECT * FROM category_mappings
                    ORDER BY usage_count DESC, original_description
                ''', conn)
                return df
        except Exception as e:
            print(f"Error getting all mappings: {e}")
            return pd.DataFrame()

    def delete_mapping(self, mapping_id: int) -> bool:
        """Delete a category mapping"""
        try:
            with self.data_manager.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM category_mappings WHERE id = ?', (mapping_id,))
                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error deleting mapping: {e}")
            return False

    def mark_as_ambiguous(self, normalized_key: str, is_ambiguous: bool = True) -> bool:
        """Mark a mapping as ambiguous (won't be used for predictions)"""
        try:
            with self.data_manager.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE category_mappings
                    SET is_ambiguous = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE normalized_key = ?
                ''', (1 if is_ambiguous else 0, normalized_key))
                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error marking as ambiguous: {e}")
            return False