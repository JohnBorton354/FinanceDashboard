"""
Budgets Repository
CRUD for monthly/yearly category budget limits, scoped per calendar year so
e.g. 2025's grocery budget can differ from 2026's.
"""

from datetime import datetime
from typing import Dict, List, Optional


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
                year INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(category, period_type, year)
            )
        ''')

        # One-time migration: older DBs have this table without `year` (one
        # budget per category applied uniformly to every year). Rebuild it,
        # treating those rows as this calendar year's budgets so existing
        # values aren't lost - the user can now also set other years.
        cursor.execute("PRAGMA table_info(budgets)")
        columns = [col[1] for col in cursor.fetchall()]
        if 'year' not in columns:
            current_year = datetime.now().year
            cursor.execute("ALTER TABLE budgets RENAME TO budgets_old")
            cursor.execute('''
                CREATE TABLE budgets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    category TEXT NOT NULL,
                    amount REAL NOT NULL,
                    period_type TEXT NOT NULL CHECK(period_type IN ('monthly', 'yearly')),
                    year INTEGER NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(category, period_type, year)
                )
            ''')
            cursor.execute(f'''
                INSERT INTO budgets (category, amount, period_type, year, created_at, updated_at)
                SELECT category, amount, period_type, {current_year}, created_at, updated_at FROM budgets_old
            ''')
            cursor.execute("DROP TABLE budgets_old")
            self.logger.info(f"Migrated budgets table to be year-scoped (existing rows assigned to {current_year})")

        conn.commit()

    def get_budgets(self, period_type: str = 'monthly', year: Optional[int] = None) -> List[Dict]:
        self.logger.debug("Entered")
        """Get all budgets for a specific period type and year (defaults to this calendar year)"""
        if period_type not in ['monthly', 'yearly']:
            raise ValueError("period_type must be 'monthly' or 'yearly'")
        if year is None:
            year = datetime.now().year

        try:
            with self.get_connection() as conn:
                self._create_budgets_table(conn)
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT category, amount, period_type, year
                    FROM budgets
                    WHERE period_type = ? AND year = ?
                    ORDER BY category
                ''', (period_type, year))

                results = cursor.fetchall()
                return [{'category': row['category'],
                        'amount': row['amount'],
                        'period_type': row['period_type'],
                        'year': row['year']}
                       for row in results]
        except Exception as e:
            self.logger.error(f"Error getting budgets: {e}")
            return []

    def set_budget(self, category: str, amount: float, period_type: str = 'monthly', year: Optional[int] = None) -> bool:
        self.logger.debug("Entered")
        """Set or update a budget for a category in a given year (defaults to this calendar year)"""
        if period_type not in ['monthly', 'yearly']:
            raise ValueError("period_type must be 'monthly' or 'yearly'")
        if year is None:
            year = datetime.now().year

        try:
            with self.get_connection() as conn:
                self._create_budgets_table(conn)
                cursor = conn.cursor()

                # Insert or replace the budget
                cursor.execute('''
                    INSERT INTO budgets (category, amount, period_type, year)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(category, period_type, year)
                    DO UPDATE SET amount = ?, updated_at = CURRENT_TIMESTAMP
                ''', (category, amount, period_type, year, amount))

                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error setting budget: {e}")
            return False

    def save_budgets(self, budgets: Dict[str, float], period_type: str = 'monthly', year: Optional[int] = None) -> bool:
        """Save multiple budgets at once for a year, replacing existing ones for that year/period type."""
        self.logger.debug(f"Saving {len(budgets)} budgets")
        if year is None:
            year = datetime.now().year
        try:
            with self.get_connection() as conn:
                self._create_budgets_table(conn)
                cursor = conn.cursor()

                # Clear existing budgets for this period type/year
                cursor.execute('DELETE FROM budgets WHERE period_type = ? AND year = ?', (period_type, year))

                # Insert new budgets
                for category, amount in budgets.items():
                    if amount > 0:
                        cursor.execute('''
                            INSERT INTO budgets (category, amount, period_type, year)
                            VALUES (?, ?, ?, ?)
                        ''', (category, amount, period_type, year))

                return True
        except Exception as e:
            self.logger.error(f"Error saving budgets: {e}")
            return False

    def delete_budget(self, category: str, period_type: str = 'monthly', year: Optional[int] = None) -> bool:
        self.logger.debug("Entered")
        """Delete a budget for a category in a given year (defaults to this calendar year)"""
        if year is None:
            year = datetime.now().year
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    DELETE FROM budgets
                    WHERE category = ? AND period_type = ? AND year = ?
                ''', (category, period_type, year))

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
