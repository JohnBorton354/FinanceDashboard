"""
Forecast Overrides Repository
Persists the Forecast page's per-item rate/contribution overrides (keyed by
the page's own `${type}-${id}` item key) so they survive a reload instead of
living only in React state.
"""

from typing import Dict, Optional


class ForecastMixin:

    def get_forecast_overrides(self) -> Dict[str, Dict]:
        """Get all forecast overrides, keyed by item_key."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT item_key, rate, contribution FROM forecast_overrides')
                rows = cursor.fetchall()
                return {row['item_key']: {'rate': row['rate'], 'contribution': row['contribution']} for row in rows}
        except Exception as e:
            self.logger.error(f"Error getting forecast overrides: {e}")
            return {}

    def save_forecast_override(self, item_key: str, rate: Optional[float] = None,
                               contribution: Optional[float] = None) -> bool:
        """Create or update the override for one forecast item."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT id FROM forecast_overrides WHERE item_key = ?', (item_key,))
                existing = cursor.fetchone()
                if existing:
                    cursor.execute('''
                        UPDATE forecast_overrides SET rate = ?, contribution = ?, updated_at = CURRENT_TIMESTAMP
                        WHERE item_key = ?
                    ''', (rate, contribution, item_key))
                else:
                    cursor.execute('''
                        INSERT INTO forecast_overrides (item_key, rate, contribution)
                        VALUES (?, ?, ?)
                    ''', (item_key, rate, contribution))
                return True
        except Exception as e:
            self.logger.error(f"Error saving forecast override: {e}")
            return False
