"""
Data Manager
Handles all data operations including loading, saving, and filtering transactions.
"""

import json
import os
import pandas as pd
from datetime import datetime, timedelta
from typing import List, Dict, Optional


class DataManager:
    """Manages transaction data operations"""
    
    def __init__(self, data_file: str = "finance_data.json"):
        self.data_file = data_file
        self.transactions = self.load_data()
    
    def load_data(self) -> List[Dict]:
        """Load transaction data from JSON file"""
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, 'r') as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                print(f"Error reading {self.data_file}, starting with empty data")
                return []
        return []
    
    def save_data(self) -> bool:
        """Save transaction data to JSON file"""
        try:
            with open(self.data_file, 'w') as f:
                json.dump(self.transactions, f, indent=2)
            return True
        except IOError as e:
            print(f"Error saving data: {e}")
            return False
    
    def add_transaction(self, transaction: Dict) -> bool:
        """Add a new transaction"""
        try:
            transaction['id'] = self.get_next_id()
            self.transactions.append(transaction)
            return self.save_data()
        except Exception as e:
            print(f"Error adding transaction: {e}")
            return False
    
    def delete_transaction(self, transaction_id: int) -> bool:
        """Delete a transaction by ID"""
        try:
            original_count = len(self.transactions)
            self.transactions = [t for t in self.transactions if t.get('id') != transaction_id]
            
            # Reassign IDs
            for i, transaction in enumerate(self.transactions):
                transaction['id'] = i + 1
            
            if len(self.transactions) < original_count:
                return self.save_data()
            return False
        except Exception as e:
            print(f"Error deleting transaction: {e}")
            return False
    
    def get_next_id(self) -> int:
        """Get the next available transaction ID"""
        return len(self.transactions) + 1
    
    def get_transactions_df(self) -> pd.DataFrame:
        """Get transactions as pandas DataFrame"""
        if not self.transactions:
            return pd.DataFrame()
        
        df = pd.DataFrame(self.transactions)
        df['date'] = pd.to_datetime(df['date'])
        return df
    
    def filter_by_date_range(self, df: pd.DataFrame, date_range: str) -> pd.DataFrame:
        """Filter dataframe by date range"""
        if df.empty or date_range == "All Time":
            return df
        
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
            return df
        
        return df[df['date'] >= start_date]
    
    def get_financial_summary(self, df: Optional[pd.DataFrame] = None) -> Dict:
        """Calculate financial summary statistics"""
        if df is None:
            df = self.get_transactions_df()
        
        if df.empty:
            return {
                'total_income': 0,
                'total_expenses': 0,
                'net_income': 0,
                'avg_monthly_income': 0,
                'avg_monthly_expenses': 0
            }
        
        income_df = df[df['type'] == 'Income']
        expense_df = df[df['type'] == 'Expense']
        
        total_income = income_df['amount'].sum() if not income_df.empty else 0
        total_expenses = expense_df['amount'].sum() if not expense_df.empty else 0
        net_income = total_income - total_expenses
        
        # Calculate monthly averages
        months = (df['date'].max() - df['date'].min()).days / 30.44 if len(df) > 1 else 1
        months = max(months, 1)
        
        return {
            'total_income': total_income,
            'total_expenses': total_expenses,
            'net_income': net_income,
            'avg_monthly_income': total_income / months,
            'avg_monthly_expenses': total_expenses / months
        }
    
    def get_category_breakdown(self, transaction_type: str, df: Optional[pd.DataFrame] = None) -> pd.Series:
        """Get category breakdown for income or expenses"""
        if df is None:
            df = self.get_transactions_df()
        
        if df.empty:
            return pd.Series()
        
        filtered_df = df[df['type'] == transaction_type]
        if filtered_df.empty:
            return pd.Series()
        
        return filtered_df.groupby('category')['amount'].sum().sort_values(ascending=False)
    
    def import_transactions(self, new_transactions: List[Dict]) -> bool:
        """Import multiple transactions"""
        try:
            next_id = self.get_next_id()
            
            for transaction in new_transactions:
                transaction['id'] = next_id
                self.transactions.append(transaction)
                next_id += 1
            
            return self.save_data()
        except Exception as e:
            print(f"Error importing transactions: {e}")
            return False
