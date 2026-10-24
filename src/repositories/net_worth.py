"""
Net Worth Repository
Cross-cutting asset/liability history and net-worth aggregation that spans
possessions, legacy investments, savings, and loans (identified generically
by an `asset_type` string). Does not touch stock/crypto holdings or
portfolios - see portfolios.py / stock_holdings.py / crypto_holdings.py.
"""

import pandas as pd
from typing import Dict, List


class NetWorthMixin:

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
