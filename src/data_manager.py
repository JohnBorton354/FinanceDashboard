"""
Data Manager
Handles all data operations including loading, saving, and filtering transactions and assets.
Now supports Income, Expense, and Retirement/Savings transaction types.
"""

import json
import os
import pandas as pd
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import constants

class CategoryMapper:
    """Learns and applies category/subtype mappings based on transaction descriptions"""
    
    def __init__(self, mapping_file='category_mappings.json'):
        self.mapping_file = mapping_file
        self.mappings = self.load_mappings()
    
    def load_mappings(self) -> Dict:
        """Load saved category mappings from file"""
        if os.path.exists(self.mapping_file):
            try:
                with open(self.mapping_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                print(f"Error loading mappings: {e}")
                return {}
        return {}
    
    def save_mappings(self):
        """Save category mappings to file"""
        try:
            with open(self.mapping_file, 'w', encoding='utf-8') as f:
                json.dump(self.mappings, indent=2, fp=f)
        except Exception as e:
            print(f"Error saving mappings: {e}")
    
    def learn_from_transaction(self, description: str, category: str, subtype: str, transaction_type: str, single = True):
        """Learn category/subtype mapping from a transaction"""
        if not description:
            return
        
        # Create a normalized key from description
        key = self._normalize_description(description)
        
        # Check if this description already exists with different category/subtype
        # if key in self.mappings:
        #     existing = self.mappings[key]
        #     # If mapping conflict detected, mark as ambiguous and don't use for prediction
        #     print("prev: {}, {}, {}".format(existing['category'], existing['subtype'], existing['type']))
        #     print("post: {}, {}, {}".format(category, subtype, transaction_type))
        #     if (existing['category'] != category or 
        #         existing['subtype'] != subtype or 
        #         existing['type'] != transaction_type):
        #         self.mappings[key] = {
        #             'category': None,
        #             'subtype': None,
        #             'type': None,
        #             'ambiguous': True,
        #             'original_description': description
        #         }
        #         return
        
        # Store the mapping
        self.mappings[key] = {
            'category': category,
            'subtype': subtype,
            'type': transaction_type,
            'original_description': description
        }
        if single:
            self.save_mappings()
    
    def learn_from_transactions(self, transactions: List[Dict], single = False):
        """Learn from multiple transactions"""
        for txn in transactions:
            if txn.get('description') and txn.get('category'):
                self.learn_from_transaction(
                    txn['description'],
                    txn['category'],
                    txn.get('subtype', ''),
                    txn['type']
                )
        self.save_mappings()
    
    def predict_category(self, description: str, transaction_type: str) -> Optional[Dict]:
        """Predict category/subtype based on description"""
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
                    'subtype': mapping['subtype']
                }
        
        # Don't do partial matching - only use exact matches to avoid ambiguity
        return None
    
    def _normalize_description(self, description: str) -> str:
        """Normalize description for matching"""
        # Convert to lowercase, remove extra whitespace
        normalized = ' '.join(description.lower().split())
        # Remove common punctuation
        for char in '.,!?;:':
            normalized = normalized.replace(char, '')
        return normalized


class DataManager:
    """Manages transaction and asset data operations"""
    
    # Valid transaction types
    VALID_TRANSACTION_TYPES = ['Income', 'Expense', 'Retirement/Savings']
    
    def __init__(self, data_file: str = "finance_data.json", assets_file: str = "assets_data.json"):
        self.data_file = data_file
        self.assets_file = assets_file
        self.transactions = self.load_data()
        self.assets = self.load_assets()

        self.category_mapper = CategoryMapper()
    
    def learn_from_existing_data(self):
        """Learn categories from existing transactions in the data manager"""
        try:
            existing_transactions = self.load_data()
            if existing_transactions:
                self.category_mapper.learn_from_transactions(existing_transactions)
        except Exception as e:
            print(f"Error learning from existing data: {e}")
    
    def update_all_similar_transactions(self, description, type, category, subtype):
        for transaction in self.transactions:
            if transaction["description"] == description:
                transaction["type"] = type
                transaction["category"] = category
                transaction["subtype"] = subtype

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
    
    def delete_transactions(self) -> bool:
        """Delete all transactions"""
        try:
            # Check if the file exists
            if os.path.isfile(self.data_file):
                os.remove(self.data_file)  # Delete the file
                print(f"File '{self.data_file}' has been deleted successfully.")
            else:
                print(f"File '{self.data_file}' does not exist.")
        except PermissionError:
            print(f"Permission denied: Unable to delete '{self.data_file}'.")
        except FileNotFoundError:
            print(f"File not found: '{self.data_file}'.")
        except Exception as e:
            print(f"An error occurred while deleting the file: {e}")

        self.transactions = self.load_data()
        return True

    def load_assets(self) -> List[Dict]:
        """Load asset data from JSON file"""
        if os.path.exists(self.assets_file):
            try:
                with open(self.assets_file, 'r') as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                print(f"Error reading {self.assets_file}, starting with empty assets")
                return []
        return []
    
    def save_assets(self) -> bool:
        """Save asset data to JSON file"""
        try:
            with open(self.assets_file, 'w') as f:
                json.dump(self.assets, f, indent=2)
            return True
        except IOError as e:
            print(f"Error saving assets: {e}")
            return False
    
    def add_transaction(self, transaction: Dict) -> bool:
        """Add a new transaction"""
        try:
            # Validate transaction type
            if transaction.get('type') not in self.VALID_TRANSACTION_TYPES:
                print(f"Invalid transaction type: {transaction.get('type')}")
                return False
            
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
    
    def add_asset(self, asset: Dict) -> bool:
        """Add a new asset"""
        try:
            asset['id'] = self.get_next_asset_id()
            asset['date_added'] = datetime.now().strftime("%Y-%m-%d")
            self.assets.append(asset)
            return self.save_assets()
        except Exception as e:
            print(f"Error adding asset: {e}")
            return False
    
    def update_asset(self, asset_id: int, updated_asset: Dict) -> bool:
        """Update an existing asset"""
        try:
            for i, asset in enumerate(self.assets):
                if asset.get('id') == asset_id:
                    updated_asset['id'] = asset_id
                    updated_asset['date_added'] = asset.get('date_added', datetime.now().strftime("%Y-%m-%d"))
                    updated_asset['last_updated'] = datetime.now().strftime("%Y-%m-%d")
                    self.assets[i] = updated_asset
                    return self.save_assets()
            return False
        except Exception as e:
            print(f"Error updating asset: {e}")
            return False
    
    def delete_asset(self, asset_id: int) -> bool:
        """Delete an asset by ID"""
        try:
            original_count = len(self.assets)
            self.assets = [a for a in self.assets if a.get('id') != asset_id]
            
            # Reassign IDs
            for i, asset in enumerate(self.assets):
                asset['id'] = i + 1
            
            if len(self.assets) < original_count:
                return self.save_assets()
            return False
        except Exception as e:
            print(f"Error deleting asset: {e}")
            return False
    
    def get_next_id(self) -> int:
        """Get the next available transaction ID"""
        return len(self.transactions) + 1
    
    def get_next_asset_id(self) -> int:
        """Get the next available asset ID"""
        return len(self.assets) + 1
    
    def get_transactions_df(self) -> pd.DataFrame:
        """Get transactions as pandas DataFrame"""
        if not self.transactions:
            return pd.DataFrame()
        
        df = pd.DataFrame(self.transactions)
        df['date'] = pd.to_datetime(df['date'])
        return df
    
    def get_assets_df(self) -> pd.DataFrame:
        """Get assets as pandas DataFrame"""
        if not self.assets:
            return pd.DataFrame()
        
        df = pd.DataFrame(self.assets)
        if 'date_added' in df.columns:
            df['date_added'] = pd.to_datetime(df['date_added'])
        return df
    
    def get_total_assets_value(self) -> float:
        """Calculate total value of all assets"""
        if not self.assets:
            return 0.0
        
        return sum(asset.get('current_value', 0) for asset in self.assets)
    
    def get_assets_by_type(self, asset_type: str) -> List[Dict]:
        """Get all assets of a specific type"""
        return [asset for asset in self.assets if asset.get('type') == asset_type]
    
    def get_net_worth(self) -> float:
        """Calculate net worth (assets - liabilities + cumulative savings)"""
        total_assets = sum(asset.get('current_value', 0) for asset in self.assets 
                          if not asset.get('is_liability', False))
        total_liabilities = sum(asset.get('current_value', 0) for asset in self.assets 
                               if asset.get('is_liability', False))
        
        # Calculate cumulative savings from transactions
        df = self.get_transactions_df()
        if not df.empty:
            cumulative_savings = df[df['type'] == 'Retirement/Savings']['amount'].sum()
        else:
            cumulative_savings = 0
        
        return total_assets - total_liabilities + cumulative_savings
    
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
        """Calculate financial summary statistics including retirement/savings"""
        if df is None:
            df = self.get_transactions_df()
        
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
        months = (df['date'].max() - df['date'].min()).days / 30.44 if len(df) > 1 else 1
        months = max(months, 1)
        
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
    
    def get_category_breakdown(self, transaction_type: str, df: Optional[pd.DataFrame] = None) -> pd.Series:
        """Get category breakdown for income, expenses, or retirement/savings"""
        if df is None:
            df = self.get_transactions_df()
        
        if df.empty:
            return pd.Series()
        
        # Validate transaction type
        if transaction_type not in self.VALID_TRANSACTION_TYPES:
            print(f"Invalid transaction type: {transaction_type}")
            return pd.Series()
        
        filtered_df = df[df['type'] == transaction_type]
        if filtered_df.empty:
            return pd.Series()
        
        return filtered_df.groupby('category')['amount'].sum().sort_values(ascending=False)
    
    def get_savings_breakdown(self, df: Optional[pd.DataFrame] = None) -> Dict:
        """Get detailed breakdown of retirement/savings by category"""
        if df is None:
            df = self.get_transactions_df()
        
        if df.empty:
            return {}
        
        savings_df = df[df['type'] == 'Retirement/Savings']
        if savings_df.empty:
            return {}
        
        breakdown = savings_df.groupby('category')['amount'].sum().to_dict()
        breakdown['total'] = sum(breakdown.values())
        
        return breakdown
    
    def import_transactions(self, new_transactions: List[Dict]) -> bool:
        """Import multiple transactions"""
        try:
            next_id = self.get_next_id()
            
            for transaction in new_transactions:
                # Validate transaction type
                if transaction.get('type') not in self.VALID_TRANSACTION_TYPES:
                    print(f"Skipping invalid transaction type: {transaction.get('type')}")
                    continue
                
                transaction['id'] = next_id
                self.transactions.append(transaction)
                next_id += 1
            
            return self.save_data()
        except Exception as e:
            print(f"Error importing transactions: {e}")
            return False

    def getCategories(self, type: str) -> List[str]:
        """Get categories for a given transaction type"""
        if type == "Income":
            return constants.INCOME_CATEGORIES
        elif type == "Expense":
            return constants.EXPENSE_CATEGORIES
        elif type == "Retirement/Savings":
            # Return retirement/savings categories from constants if they exist
            if hasattr(constants, 'SAVINGS_CATEGORIES'):
                return constants.SAVINGS_CATEGORIES
            else:
                # Default retirement/savings categories
                return [
                    '401k',
                    '403b',
                    'IRA',
                    'Roth IRA',
                    'HSA',
                    'Brokerage',
                    'Emergency Fund',
                    'Savings Account',
                    'Other'
                ]
        else:
            return []
    
    def getSubtypes(self, type: str, category: str) -> List[str]:
        """Get subtypes for a given transaction type and category"""
        if type == "Income":
            if category in constants.INCOME_SUBTYPES:
                return constants.INCOME_SUBTYPES[category]
            else:
                return []
        elif type == "Expense":
            if category in constants.EXPENSE_SUBTYPES:
                return constants.EXPENSE_SUBTYPES[category]
            else:
                return []
        elif type == "Retirement/Savings":
            # Return retirement/savings subtypes from constants if they exist
            if hasattr(constants, 'SAVINGS_SUBTYPES') and category in constants.SAVINGS_SUBTYPES:
                return constants.SAVINGS_SUBTYPES[category]
            else:
                # Default subtypes based on category
                default_subtypes = {
                    '401k': ['Pre-tax Contribution', 'Roth Contribution', 'Employer Match'],
                    '403b': ['Pre-tax Contribution', 'Roth Contribution', 'Employer Match'],
                    'IRA': ['Traditional IRA', 'Rollover'],
                    'Roth IRA': ['Contribution', 'Conversion'],
                    'HSA': ['Contribution', 'Investment'],
                    'Brokerage': ['Stock Purchase', 'Bond Purchase', 'Mutual Fund', 'ETF'],
                    'Emergency Fund': ['Regular Contribution', 'Lump Sum'],
                    'Savings Account': ['Regular Contribution', 'Transfer'],
                }
                return default_subtypes.get(category, [])
        else:
            return []