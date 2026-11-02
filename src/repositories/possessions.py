"""
Possessions Repository
CRUD for physical assets (vehicles, electronics, etc.).
"""

import pandas as pd
from typing import Dict, List, Optional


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

    def add_possession_value_event(self, possession_id: int, date: str, value: float,
                                    notes: str = None) -> Optional[int]:
        """Log a value snapshot (appraisal, depreciation, damage, etc). If this
        is now the most recent snapshot for the possession, current_value is
        updated to match; a backdated entry only adds history, it does not
        override a more recent known value."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO asset_value_events (possession_id, date, value, notes)
                    VALUES (?, ?, ?, ?)
                ''', (possession_id, date, value, notes))
                new_id = cursor.lastrowid

                cursor.execute('''
                    SELECT value FROM asset_value_events
                    WHERE possession_id = ? ORDER BY date DESC, id DESC LIMIT 1
                ''', (possession_id,))
                latest = cursor.fetchone()
                if latest:
                    cursor.execute(
                        'UPDATE possessions SET current_value = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?',
                        (latest[0], possession_id)
                    )
                return new_id
        except Exception as e:
            self.logger.error(f"Error adding possession value event: {e}")
            return None

    def delete_possession_value_event(self, event_id: int) -> bool:
        """Delete a value snapshot and recompute current_value from whatever
        remains (leaves current_value untouched if no events remain)."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT possession_id FROM asset_value_events WHERE id = ?', (event_id,))
                row = cursor.fetchone()
                if not row:
                    return False
                possession_id = row[0]

                cursor.execute('DELETE FROM asset_value_events WHERE id = ?', (event_id,))
                deleted = cursor.rowcount > 0

                cursor.execute('''
                    SELECT value FROM asset_value_events
                    WHERE possession_id = ? ORDER BY date DESC, id DESC LIMIT 1
                ''', (possession_id,))
                latest = cursor.fetchone()
                if latest:
                    cursor.execute(
                        'UPDATE possessions SET current_value = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?',
                        (latest[0], possession_id)
                    )
                return deleted
        except Exception as e:
            self.logger.error(f"Error deleting possession value event: {e}")
            return False

    def get_possession_value_events(self, possession_id: int) -> List[Dict]:
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT * FROM asset_value_events WHERE possession_id = ? ORDER BY date DESC, id DESC
                ''', (possession_id,))
                return [dict(r) for r in cursor.fetchall()]
        except Exception as e:
            self.logger.error(f"Error getting possession value events: {e}")
            return []

    def get_total_possessions_value_history(self, start_date: str = None, end_date: str = None) -> List[Dict]:
        """Combined value-over-time across every possession, step-function
        carried forward from each one's most recent snapshot."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT possession_id, date, value FROM asset_value_events ORDER BY date, id
                ''')
                rows = cursor.fetchall()

            if not rows:
                return []

            all_dates = sorted(set(r[1] for r in rows))
            events_by_date: Dict[str, List] = {}
            for possession_id, date, value in rows:
                events_by_date.setdefault(date, []).append((possession_id, value))

            latest_by_possession: Dict[int, float] = {}
            history = []
            for date in all_dates:
                for possession_id, value in events_by_date[date]:
                    latest_by_possession[possession_id] = value
                history.append({'date': date, 'value': sum(latest_by_possession.values())})

            if start_date:
                history = [h for h in history if h['date'] >= start_date]
            if end_date:
                history = [h for h in history if h['date'] <= end_date]
            return history
        except Exception as e:
            self.logger.error(f"Error getting total possessions value history: {e}")
            return []
