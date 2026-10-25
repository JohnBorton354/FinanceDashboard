"""
Tax Repository
CRUD for per-year tax settings (tax_years) and the one-or-more jobs held
during that year (tax_jobs). Pure tax math lives in src/tax_calculator.py -
this module only persists the inputs.
"""

from typing import Dict, List, Optional


class TaxMixin:

    def list_tax_years(self) -> List[int]:
        """Get all years that have tax settings, most recent first."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT year FROM tax_years ORDER BY year DESC')
                return [row[0] for row in cursor.fetchall()]
        except Exception as e:
            self.logger.error(f"Error listing tax years: {e}")
            return []

    def get_tax_year(self, year: int) -> Optional[Dict]:
        """Get year-level tax settings (filing status, deductions, credits)."""
        self.logger.debug(f"Getting tax year {year}")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT * FROM tax_years WHERE year = ?', (year,))
                row = cursor.fetchone()
                if row:
                    columns = [d[0] for d in cursor.description]
                    return dict(zip(columns, row))
        except Exception as e:
            self.logger.error(f"Error getting tax year {year}: {e}")
        return None

    def save_tax_year(self, year: int, data: Dict) -> int:
        """Create or update year-level tax settings. Returns the tax_years.id.

        Uses an explicit SELECT-then-UPDATE/INSERT (not INSERT OR REPLACE) so
        the row's id is stable - tax_jobs rows reference it by id with
        ON DELETE CASCADE, and INSERT OR REPLACE would delete+reinsert the row
        (a new id) and cascade-delete every job already entered for that year.
        """
        self.logger.debug(f"Saving tax year {year}")
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT id FROM tax_years WHERE year = ?', (year,))
            existing = cursor.fetchone()
            fields = (
                data.get('filing_status', 'Single'),
                data.get('dependents', 0),
                data.get('deduction_type', 'standard'),
                data.get('other_credits', 0),
            )
            if existing:
                year_id = existing[0]
                cursor.execute('''
                    UPDATE tax_years SET
                        filing_status = ?, dependents = ?, deduction_type = ?,
                        other_credits = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                ''', fields + (year_id,))
            else:
                cursor.execute('''
                    INSERT INTO tax_years (
                        year, filing_status, dependents, deduction_type, other_credits
                    ) VALUES (?, ?, ?, ?, ?)
                ''', (year,) + fields)
                year_id = cursor.lastrowid
            return year_id

    def delete_tax_year(self, year: int) -> bool:
        """Delete a tax year and all of its jobs (ON DELETE CASCADE)."""
        self.logger.debug(f"Deleting tax year {year}")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM tax_years WHERE year = ?', (year,))
                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error deleting tax year {year}: {e}")
            return False

    def list_jobs_for_year(self, year: int) -> List[Dict]:
        """Get every job entered for a tax year."""
        self.logger.debug(f"Listing jobs for tax year {year}")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT j.* FROM tax_jobs j
                    JOIN tax_years y ON y.id = j.year_id
                    WHERE y.year = ?
                    ORDER BY j.id
                ''', (year,))
                columns = [d[0] for d in cursor.description]
                return [dict(zip(columns, row)) for row in cursor.fetchall()]
        except Exception as e:
            self.logger.error(f"Error listing jobs for tax year {year}: {e}")
            return []

    def save_tax_job(self, year: int, job_id: Optional[int], data: Dict) -> int:
        """Create or update a job row for a tax year. Creates the tax_years
        row with default settings first if this is the year's first job.
        Returns the tax_jobs.id.
        """
        self.logger.debug(f"Saving tax job {job_id} for year {year}")
        year_row = self.get_tax_year(year)
        year_id = year_row['id'] if year_row else self.save_tax_year(year, {})

        with self.get_connection() as conn:
            cursor = conn.cursor()
            fields = (
                data.get('label', ''),
                data.get('state', ''),
                data.get('city', ''),
                data.get('start_date'),
                data.get('end_date'),
                data.get('salary', 0),
                data.get('bonus', 0),
                data.get('other_income', 0),
                data.get('retirement_contrib', 0),
                data.get('hsa_contrib', 0),
                data.get('ira_contrib', 0),
                data.get('other_pretax', 0),
                data.get('mortgage_interest', 0),
                data.get('salt', 0),
                data.get('charitable', 0),
                data.get('medical', 0),
                data.get('other_itemized', 0),
            )
            if job_id:
                cursor.execute('''
                    UPDATE tax_jobs SET
                        label = ?, state = ?, city = ?, start_date = ?, end_date = ?,
                        salary = ?, bonus = ?, other_income = ?,
                        retirement_contrib = ?, hsa_contrib = ?,
                        ira_contrib = ?, other_pretax = ?, mortgage_interest = ?,
                        salt = ?, charitable = ?, medical = ?, other_itemized = ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ? AND year_id = ?
                ''', fields + (job_id, year_id))
                return job_id
            else:
                cursor.execute('''
                    INSERT INTO tax_jobs (
                        year_id, label, state, city, start_date, end_date,
                        salary, bonus, other_income, retirement_contrib, hsa_contrib,
                        ira_contrib, other_pretax, mortgage_interest, salt,
                        charitable, medical, other_itemized
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (year_id,) + fields)
                return cursor.lastrowid

    def delete_tax_job(self, job_id: int) -> bool:
        """Delete a single job row."""
        self.logger.debug(f"Deleting tax job {job_id}")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM tax_jobs WHERE id = ?', (job_id,))
                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error deleting tax job {job_id}: {e}")
            return False

    def migrate_legacy_tax_data(self) -> int:
        """One-time migration of the old single-job-per-year tax_data table
        into tax_years + one tax_jobs row each. No-ops once tax_years already
        has rows, so it's safe to call on every startup.
        """
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT COUNT(*) FROM tax_years')
                if cursor.fetchone()[0] > 0:
                    return 0
                cursor.execute('SELECT * FROM tax_data')
                columns = [d[0] for d in cursor.description]
                legacy_rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
        except Exception as e:
            self.logger.error(f"Error reading legacy tax_data for migration: {e}")
            return 0

        migrated = 0
        for row in legacy_rows:
            year = row['year']
            self.save_tax_year(year, {
                'filing_status': row.get('filing_status', 'Single'),
                'dependents': row.get('dependents', 0),
                'deduction_type': row.get('deduction_type', 'standard'),
                'other_credits': row.get('other_credits', 0),
            })
            self.save_tax_job(year, None, {
                'label': 'Job 1',
                'state': row.get('state', ''),
                'city': row.get('city', ''),
                'salary': row.get('salary', 0),
                'bonus': row.get('bonus', 0),
                'other_income': row.get('other_income', 0),
                'retirement_contrib': row.get('retirement_contrib', 0),
                'hsa_contrib': row.get('hsa_contrib', 0),
                'ira_contrib': row.get('ira_contrib', 0),
                'other_pretax': row.get('other_pretax', 0),
                'mortgage_interest': row.get('mortgage_interest', 0),
                'salt': row.get('salt', 0),
                'charitable': row.get('charitable', 0),
                'medical': row.get('medical', 0),
                'other_itemized': row.get('other_itemized', 0),
            })
            migrated += 1

        if migrated:
            self.logger.info(f"Migrated {migrated} legacy tax_data rows into tax_years/tax_jobs")
        return migrated
