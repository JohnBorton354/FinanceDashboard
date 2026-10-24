"""
Profile Repository
Key-value user profile / settings storage.
"""

from typing import Dict, Optional


class ProfileMixin:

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
