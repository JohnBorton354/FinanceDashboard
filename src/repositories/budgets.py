"""
Budgets Repository
CRUD for monthly/yearly category budget limits.
"""

from typing import Dict, List


class BudgetsMixin:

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
