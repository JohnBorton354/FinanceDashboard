"""
Tax Repository
CRUD for per-year tax planning data.
"""

import os
from typing import Dict, Optional


class TaxMixin:

    def get_all_tax_data(self) -> Dict[int, Dict]:
        """Get all tax data entries keyed by year.

        Returns:
            Dict mapping year (int) to tax entry data (Dict)
        """
        self.logger.debug("Entered")
        result = {}
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT * FROM tax_data ORDER BY year')
                columns = [description[0] for description in cursor.description]
                for row in cursor.fetchall():
                    entry = dict(zip(columns, row))
                    year = entry.pop('year')
                    # Remove internal fields
                    entry.pop('id', None)
                    entry.pop('created_at', None)
                    entry.pop('updated_at', None)
                    result[year] = entry
        except Exception as e:
            self.logger.error(f"Error getting tax data: {e}")
        return result

    def get_tax_entry(self, year: int) -> Optional[Dict]:
        """Get tax data for a specific year.

        Args:
            year: The tax year to retrieve

        Returns:
            Tax entry dict or None if not found
        """
        self.logger.debug(f"Getting tax entry for year {year}")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT * FROM tax_data WHERE year = ?', (year,))
                row = cursor.fetchone()
                if row:
                    columns = [description[0] for description in cursor.description]
                    entry = dict(zip(columns, row))
                    # Remove internal fields
                    entry.pop('id', None)
                    entry.pop('year', None)
                    entry.pop('created_at', None)
                    entry.pop('updated_at', None)
                    return entry
        except Exception as e:
            self.logger.error(f"Error getting tax entry for year {year}: {e}")
        return None

    def save_tax_entry(self, year: int, data: Dict) -> bool:
        """Save or update tax data for a specific year.

        Args:
            year: The tax year
            data: Dict containing tax fields (salary, deductions, etc.)

        Returns:
            True if successful, False otherwise
        """
        self.logger.debug(f"Saving tax entry for year {year}")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR REPLACE INTO tax_data (
                        year, salary, bonus, other_income, filing_status, state, city, dependents,
                        retirement_contrib, hsa_contrib, ira_contrib, other_pretax,
                        deduction_type, mortgage_interest, salt, charitable, medical,
                        other_itemized, other_credits, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ''', (
                    year,
                    data.get('salary', 0),
                    data.get('bonus', 0),
                    data.get('other_income', 0),
                    data.get('filing_status', 'Single'),
                    data.get('state', ''),
                    data.get('city', ''),
                    data.get('dependents', 0),
                    data.get('retirement_contrib', 0),
                    data.get('hsa_contrib', 0),
                    data.get('ira_contrib', 0),
                    data.get('other_pretax', 0),
                    data.get('deduction_type', 'standard'),
                    data.get('mortgage_interest', 0),
                    data.get('salt', 0),
                    data.get('charitable', 0),
                    data.get('medical', 0),
                    data.get('other_itemized', 0),
                    data.get('other_credits', 0)
                ))
                return True
        except Exception as e:
            self.logger.error(f"Error saving tax entry for year {year}: {e}")
            return False

    def delete_tax_entry(self, year: int) -> bool:
        """Delete tax data for a specific year.

        Args:
            year: The tax year to delete

        Returns:
            True if successful, False otherwise
        """
        self.logger.debug(f"Deleting tax entry for year {year}")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM tax_data WHERE year = ?', (year,))
                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error deleting tax entry for year {year}: {e}")
            return False

    def import_tax_data_from_json(self, json_path: str) -> int:
        """Import tax data from a JSON file (migration helper).

        Args:
            json_path: Path to the tax_data.json file

        Returns:
            Number of entries imported
        """
        self.logger.debug(f"Importing tax data from {json_path}")
        imported = 0
        try:
            import json
            if os.path.exists(json_path):
                with open(json_path, 'r') as f:
                    data = json.load(f)
                for year_str, entry in data.items():
                    year = int(year_str)
                    if self.save_tax_entry(year, entry):
                        imported += 1
                self.logger.info(f"Imported {imported} tax entries from JSON")
        except Exception as e:
            self.logger.error(f"Error importing tax data from JSON: {e}")
        return imported
