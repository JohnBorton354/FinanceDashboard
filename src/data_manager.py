"""
Data Manager - SQLite Version
Handles all data operations using SQLite database with two tables:
- transaction_types: Stores unique transaction type definitions
- transactions: Stores individual transaction records with foreign key to transaction_types
"""

import sqlite3
import os
import pandas as pd
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
from contextlib import contextmanager


# Valid date range options
DATE_RANGES = [
    "All Time", "Last 30 Days", "Last 90 Days", "Last 6 Months", "Last Year"
]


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
        """Initialize database schema"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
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
            
            # Create indexes for better query performance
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
    
    def cleanup_unused_transaction_types(self) -> int:
        """
        Remove transaction types that are not referenced by any transactions.
        Returns the number of types removed.
        """
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    DELETE FROM transaction_types
                    WHERE id NOT IN (
                        SELECT DISTINCT transaction_type_id FROM transactions
                    )
                ''')
                return cursor.rowcount
        except Exception as e:
            print(f"Error cleaning up transaction types: {e}")
            return 0
    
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
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT DISTINCT subcategory 
                    FROM transaction_types 
                    WHERE type = ? AND category = ? AND subcategory IS NOT NULL
                    ORDER BY subcategory
                ''', (type, category))
                
                return [row[0] for row in cursor.fetchall()]
        except Exception as e:
            print(f"Error getting subcategories: {e}")
            return []


class CategoryMapper:
    """Learns and applies category/subcategory mappings based on transaction descriptions"""
    
    def __init__(self, data_manager: DataManager, mapping_file='category_mappings.json'):
        self.data_manager = data_manager
        self.mapping_file = mapping_file
        self.mappings = self.load_mappings()
    
    def load_mappings(self) -> Dict:
        """Load saved category mappings from file"""
        if os.path.exists(self.mapping_file):
            try:
                import json
                with open(self.mapping_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                print(f"Error loading mappings: {e}")
                return {}
        return {}
    
    def save_mappings(self):
        """Save category mappings to file"""
        try:
            import json
            with open(self.mapping_file, 'w', encoding='utf-8') as f:
                json.dump(self.mappings, indent=2, fp=f)
        except Exception as e:
            print(f"Error saving mappings: {e}")
    
    def learn_from_transaction(self, description: str, category: str, 
                              subcategory: str, transaction_type: str, 
                              single: bool = True):
        """Learn category/subcategory mapping from a transaction"""
        if not description:
            return
        
        # Create a normalized key from description
        key = self._normalize_description(description)
        
        # Store the mapping
        self.mappings[key] = {
            'category': category,
            'subcategory': subcategory,
            'type': transaction_type,
            'original_description': description
        }
        
        if single:
            self.save_mappings()

    def predict_category(self, description: str, transaction_type: str) -> Optional[Dict]:
        """Predict category/subcategory based on description"""
        if not description:
            return None
        
        key = self._normalize_description(description)
        
        # Exact match
        if key in self.mappings:
            mapping = self.mappings[key]
            # Don't predict if marked as ambiguous
            if mapping.get('ambiguous'):
                return None
            if mapping['type'] == transaction_type:
                return {
                    'category': mapping['category'],
                    'subcategory': mapping['subcategory']
                }
        
        return None
    
    def _normalize_description(self, description: str) -> str:
        """Normalize description for matching"""
        # Convert to lowercase, remove extra whitespace
        normalized = ' '.join(description.lower().split())
        # Remove common punctuation
        for char in '.,!?;:':
            normalized = normalized.replace(char, '')
        return normalized