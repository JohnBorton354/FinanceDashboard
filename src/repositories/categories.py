"""
Categories Repository
Custom category/subcategory management and hide/show visibility for the
budget UI - distinct from TransactionsMixin.get_categories/get_subcategories,
which derive from the transaction_types table directly.
"""

from typing import Dict, List

from constants import *


class CategoriesMixin:

    def add_custom_category(self, transaction_type: str, category: str, budget_period: str = 'monthly') -> bool:
        """Add a custom category (without subcategory)"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR IGNORE INTO custom_categories (transaction_type, category, subcategory, budget_period)
                    VALUES (?, ?, NULL, ?)
                ''', (transaction_type, category, budget_period))
                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error adding custom category: {e}")
            return False

    def add_custom_subcategory(self, transaction_type: str, category: str, subcategory: str) -> bool:
        """Add a custom subcategory"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR IGNORE INTO custom_categories (transaction_type, category, subcategory)
                    VALUES (?, ?, ?)
                ''', (transaction_type, category, subcategory))
                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error adding custom subcategory: {e}")
            return False

    def get_custom_categories(self, transaction_type: str) -> List[str]:
        """Get all custom categories for a transaction type"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT DISTINCT category FROM custom_categories
                    WHERE transaction_type = ? AND subcategory IS NULL
                    ORDER BY category
                ''', (transaction_type,))
                return [row['category'] for row in cursor.fetchall()]
        except Exception as e:
            self.logger.error(f"Error getting custom categories: {e}")
            return []

    def get_custom_subcategories(self, transaction_type: str, category: str) -> List[str]:
        """Get all custom subcategories for a category"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT subcategory FROM custom_categories
                    WHERE transaction_type = ? AND category = ? AND subcategory IS NOT NULL
                    ORDER BY subcategory
                ''', (transaction_type, category))
                return [row['subcategory'] for row in cursor.fetchall()]
        except Exception as e:
            self.logger.error(f"Error getting custom subcategories: {e}")
            return []

    def get_all_categories(self, transaction_type: str) -> List[str]:
        """Get all categories (default + custom) for a transaction type"""
        self.logger.debug("Entered")
        # Get default categories
        if transaction_type == "Income":
            default_cats = list(INCOME_CATEGORIES)
        elif transaction_type == "Expense":
            default_cats = list(EXPENSE_CATEGORIES)
        else:
            default_cats = list(CONTRIBUTION_CATEGORIES)

        # Add custom categories
        custom_cats = self.get_custom_categories(transaction_type)
        all_cats = default_cats + [c for c in custom_cats if c not in default_cats]
        return sorted(all_cats)

    def get_all_subcategories(self, transaction_type: str, category: str) -> List[str]:
        """Get all subcategories (default + custom) for a category"""
        self.logger.debug("Entered")
        # Get default subcategories
        if transaction_type == "Income":
            default_subcats = list(INCOME_SUBCATEGORIES.get(category, []))
        elif transaction_type == "Expense":
            default_subcats = list(EXPENSE_SUBCATEGORIES.get(category, []))
        else:
            default_subcats = list(CONTRIBUTION_SUBCATEGORIES.get(category, []))

        # Add custom subcategories
        custom_subcats = self.get_custom_subcategories(transaction_type, category)
        all_subcats = default_subcats + [s for s in custom_subcats if s not in default_subcats]
        return sorted(all_subcats)

    def delete_custom_category(self, transaction_type: str, category: str) -> bool:
        """Delete a custom category and all its subcategories.
        Updates any transactions using this category to have '???' as category/subcategory."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                # First, update transaction_types that use this category to set category/subcategory to '???'
                cursor.execute('''
                    UPDATE transaction_types
                    SET category = '???', subcategory = '???', updated_at = CURRENT_TIMESTAMP
                    WHERE type = ? AND category = ?
                ''', (transaction_type, category))
                updated_count = cursor.rowcount

                # Then delete from custom_categories
                cursor.execute('''
                    DELETE FROM custom_categories
                    WHERE transaction_type = ? AND category = ?
                ''', (transaction_type, category))

                if updated_count > 0:
                    self.logger.info(f"Updated {updated_count} transaction types to '???' after deleting category '{category}'")

                return True
        except Exception as e:
            self.logger.error(f"Error deleting custom category: {e}")
            return False

    def delete_custom_subcategory(self, transaction_type: str, category: str, subcategory: str) -> bool:
        """Delete a custom subcategory.
        Updates any transactions using this subcategory to have '???' as subcategory."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                # First, update transaction_types that use this subcategory to set subcategory to '???'
                cursor.execute('''
                    UPDATE transaction_types
                    SET subcategory = '???', updated_at = CURRENT_TIMESTAMP
                    WHERE type = ? AND category = ? AND subcategory = ?
                ''', (transaction_type, category, subcategory))
                updated_count = cursor.rowcount

                # Then delete from custom_categories
                cursor.execute('''
                    DELETE FROM custom_categories
                    WHERE transaction_type = ? AND category = ? AND subcategory = ?
                ''', (transaction_type, category, subcategory))

                if updated_count > 0:
                    self.logger.info(f"Updated {updated_count} transaction types to '???' after deleting subcategory '{subcategory}'")

                return True
        except Exception as e:
            self.logger.error(f"Error deleting custom subcategory: {e}")
            return False

    def reset_custom_categories(self) -> bool:
        """Delete all custom categories.
        Updates any transactions using custom categories to have '???' as category/subcategory."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                # Get all custom categories before deleting
                cursor.execute('SELECT DISTINCT transaction_type, category FROM custom_categories WHERE subcategory IS NULL')
                custom_cats = cursor.fetchall()

                # Update transaction_types for each custom category
                for row in custom_cats:
                    trans_type, category = row['transaction_type'], row['category']
                    cursor.execute('''
                        UPDATE transaction_types
                        SET category = '???', subcategory = '???', updated_at = CURRENT_TIMESTAMP
                        WHERE type = ? AND category = ?
                    ''', (trans_type, category))

                # Also handle custom subcategories (where category is default but subcategory is custom)
                cursor.execute('SELECT DISTINCT transaction_type, category, subcategory FROM custom_categories WHERE subcategory IS NOT NULL')
                custom_subcats = cursor.fetchall()

                for row in custom_subcats:
                    trans_type, category, subcategory = row['transaction_type'], row['category'], row['subcategory']
                    cursor.execute('''
                        UPDATE transaction_types
                        SET subcategory = '???', updated_at = CURRENT_TIMESTAMP
                        WHERE type = ? AND category = ? AND subcategory = ?
                    ''', (trans_type, category, subcategory))

                # Delete all custom categories
                cursor.execute('DELETE FROM custom_categories')
                return True
        except Exception as e:
            self.logger.error(f"Error resetting custom categories: {e}")
            return False

    def get_custom_categories_with_budget_period(self, transaction_type: str) -> List[Dict]:
        """Get custom categories with their budget period info"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT DISTINCT category, budget_period FROM custom_categories
                    WHERE transaction_type = ? AND subcategory IS NULL
                    ORDER BY category
                ''', (transaction_type,))
                return [{'category': row['category'], 'budget_period': row['budget_period'] or 'monthly'}
                        for row in cursor.fetchall()]
        except Exception as e:
            self.logger.error(f"Error getting custom categories with budget period: {e}")
            return []

    def get_annual_only_categories(self) -> List[str]:
        """Get all annual-only categories (default + custom)"""
        self.logger.debug("Entered")
        # Start with default annual-only categories
        annual_cats = list(ANNUAL_ONLY_CATEGORIES)

        # Add custom expense categories marked as annual
        custom = self.get_custom_categories_with_budget_period('Expense')
        for item in custom:
            if item['budget_period'] == 'annual' and item['category'] not in annual_cats:
                annual_cats.append(item['category'])

        return annual_cats

    def get_all_expense_categories_for_budget(self) -> List[Dict]:
        """Get all expense categories with their budget period for the budget tab"""
        self.logger.debug("Entered")
        categories = []

        # Add default expense categories
        for cat in EXPENSE_CATEGORIES:
            is_annual = cat in ANNUAL_ONLY_CATEGORIES
            categories.append({
                'category': cat,
                'budget_period': 'annual' if is_annual else 'monthly',
                'is_custom': False
            })

        # Add custom expense categories
        custom = self.get_custom_categories_with_budget_period('Expense')
        for item in custom:
            if item['category'] not in [c['category'] for c in categories]:
                categories.append({
                    'category': item['category'],
                    'budget_period': item['budget_period'],
                    'is_custom': True
                })

        return sorted(categories, key=lambda x: x['category'])

    def get_hidden_categories(self, transaction_type: str) -> List[str]:
        """Get all hidden categories for a transaction type"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT DISTINCT category FROM hidden_categories
                    WHERE transaction_type = ? AND subcategory IS NULL
                    ORDER BY category
                ''', (transaction_type,))
                return [row['category'] for row in cursor.fetchall()]
        except Exception as e:
            self.logger.error(f"Error getting hidden categories: {e}")
            return []

    def hide_category(self, transaction_type: str, category: str) -> bool:
        """Hide a default category"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR IGNORE INTO hidden_categories (transaction_type, category, subcategory)
                    VALUES (?, ?, NULL)
                ''', (transaction_type, category))
                return True
        except Exception as e:
            self.logger.error(f"Error hiding category: {e}")
            return False

    def show_category(self, transaction_type: str, category: str) -> bool:
        """Show (unhide) a previously hidden category"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    DELETE FROM hidden_categories
                    WHERE transaction_type = ? AND category = ? AND subcategory IS NULL
                ''', (transaction_type, category))
                return True
        except Exception as e:
            self.logger.error(f"Error showing category: {e}")
            return False

    def get_hidden_subcategories(self, transaction_type: str, category: str) -> List[str]:
        """Get all hidden subcategories for a category"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT subcategory FROM hidden_categories
                    WHERE transaction_type = ? AND category = ? AND subcategory IS NOT NULL
                    ORDER BY subcategory
                ''', (transaction_type, category))
                return [row['subcategory'] for row in cursor.fetchall()]
        except Exception as e:
            self.logger.error(f"Error getting hidden subcategories: {e}")
            return []

    def hide_subcategory(self, transaction_type: str, category: str, subcategory: str) -> bool:
        """Hide a default subcategory"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR IGNORE INTO hidden_categories (transaction_type, category, subcategory)
                    VALUES (?, ?, ?)
                ''', (transaction_type, category, subcategory))
                return True
        except Exception as e:
            self.logger.error(f"Error hiding subcategory: {e}")
            return False

    def show_subcategory(self, transaction_type: str, category: str, subcategory: str) -> bool:
        """Show (unhide) a previously hidden subcategory"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    DELETE FROM hidden_categories
                    WHERE transaction_type = ? AND category = ? AND subcategory = ?
                ''', (transaction_type, category, subcategory))
                return True
        except Exception as e:
            self.logger.error(f"Error showing subcategory: {e}")
            return False

    def clear_hidden_categories(self) -> bool:
        """Clear all hidden categories (show all default categories)"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM hidden_categories')
                return True
        except Exception as e:
            self.logger.error(f"Error clearing hidden categories: {e}")
            return False

    def get_visible_categories(self, transaction_type: str) -> List[str]:
        """Get all visible categories (default - hidden + custom) for a transaction type"""
        self.logger.debug("Entered")
        # Get default categories
        if transaction_type == "Income":
            default_cats = list(INCOME_CATEGORIES)
        elif transaction_type == "Expense":
            default_cats = list(EXPENSE_CATEGORIES)
        else:
            default_cats = list(CONTRIBUTION_CATEGORIES)

        # Remove hidden categories
        hidden_cats = self.get_hidden_categories(transaction_type)
        visible_default = [c for c in default_cats if c not in hidden_cats]

        # Add custom categories
        custom_cats = self.get_custom_categories(transaction_type)
        all_cats = visible_default + [c for c in custom_cats if c not in visible_default]
        return sorted(all_cats)

    def get_visible_subcategories(self, transaction_type: str, category: str) -> List[str]:
        """Get all visible subcategories (default - hidden + custom) for a category"""
        self.logger.debug("Entered")
        # Get default subcategories
        if transaction_type == "Income":
            default_subcats = list(INCOME_SUBCATEGORIES.get(category, []))
        elif transaction_type == "Expense":
            default_subcats = list(EXPENSE_SUBCATEGORIES.get(category, []))
        else:
            default_subcats = list(CONTRIBUTION_SUBCATEGORIES.get(category, []))

        # Remove hidden subcategories
        hidden_subcats = self.get_hidden_subcategories(transaction_type, category)
        visible_default = [s for s in default_subcats if s not in hidden_subcats]

        # Add custom subcategories
        custom_subcats = self.get_custom_subcategories(transaction_type, category)
        all_subcats = visible_default + [s for s in custom_subcats if s not in visible_default]
        return sorted(all_subcats)

    def get_all_custom_categories_for_export(self) -> List[Dict]:
        """Get all custom categories for export"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT transaction_type, category, subcategory, budget_period
                    FROM custom_categories
                    ORDER BY transaction_type, category, subcategory
                ''')
                return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            self.logger.error(f"Error getting custom categories for export: {e}")
            return []

    def get_all_hidden_categories_for_export(self) -> List[Dict]:
        """Get all hidden categories for export"""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT transaction_type, category, subcategory
                    FROM hidden_categories
                    ORDER BY transaction_type, category, subcategory
                ''')
                return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            self.logger.error(f"Error getting hidden categories for export: {e}")
            return []

    def import_custom_categories(self, categories: List[Dict]) -> int:
        """Import custom categories from backup"""
        self.logger.debug("Entered")
        imported = 0
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                for cat in categories:
                    try:
                        cursor.execute('''
                            INSERT OR IGNORE INTO custom_categories
                            (transaction_type, category, subcategory, budget_period)
                            VALUES (?, ?, ?, ?)
                        ''', (
                            cat.get('transaction_type'),
                            cat.get('category'),
                            cat.get('subcategory'),
                            cat.get('budget_period', 'monthly')
                        ))
                        if cursor.rowcount > 0:
                            imported += 1
                    except Exception as e:
                        self.logger.error(f"Error importing custom category: {e}")
                return imported
        except Exception as e:
            self.logger.error(f"Error importing custom categories: {e}")
            return imported

    def import_hidden_categories(self, categories: List[Dict]) -> int:
        """Import hidden categories from backup"""
        self.logger.debug("Entered")
        imported = 0
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                for cat in categories:
                    try:
                        cursor.execute('''
                            INSERT OR IGNORE INTO hidden_categories
                            (transaction_type, category, subcategory)
                            VALUES (?, ?, ?)
                        ''', (
                            cat.get('transaction_type'),
                            cat.get('category'),
                            cat.get('subcategory')
                        ))
                        if cursor.rowcount > 0:
                            imported += 1
                    except Exception as e:
                        self.logger.error(f"Error importing hidden category: {e}")
                return imported
        except Exception as e:
            self.logger.error(f"Error importing hidden categories: {e}")
            return imported
