"""
Possessions Repository
CRUD for physical assets (vehicles, electronics, etc.).
"""

import pandas as pd
from typing import Optional


class PossessionsMixin:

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
