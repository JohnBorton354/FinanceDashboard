"""
Import History Repository
Tracks labeled CSV import sources (e.g. "Capital One") and the history of
files imported under each, so repeat imports can be flagged and gaps in
date coverage can be detected.
"""

import json
import sqlite3
from datetime import date, timedelta
from typing import Dict, List, Optional


class ImportHistoryMixin:

    def list_import_sources(self) -> List[Dict]:
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT * FROM import_sources ORDER BY name')
                columns = [d[0] for d in cursor.description]
                return [dict(zip(columns, row)) for row in cursor.fetchall()]
        except Exception as e:
            self.logger.error(f"Error listing import sources: {e}")
            return []

    def create_import_source(self, name: str, source_type: str = "other") -> int:
        """Create a new import source, or return the existing id if the name
        is already in use (names are unique)."""
        self.logger.debug(f"Creating import source {name}")
        with self.get_connection() as conn:
            cursor = conn.cursor()
            try:
                cursor.execute(
                    'INSERT INTO import_sources (name, source_type) VALUES (?, ?)',
                    (name, source_type)
                )
                return cursor.lastrowid
            except sqlite3.IntegrityError:
                cursor.execute('SELECT id FROM import_sources WHERE name = ?', (name,))
                return cursor.fetchone()[0]

    def list_import_history(self, source_id: int) -> List[Dict]:
        self.logger.debug(f"Listing import history for source {source_id}")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    'SELECT * FROM import_history WHERE import_source_id = ? ORDER BY date_range_start',
                    (source_id,)
                )
                columns = [d[0] for d in cursor.description]
                return [dict(zip(columns, row)) for row in cursor.fetchall()]
        except Exception as e:
            self.logger.error(f"Error listing import history for source {source_id}: {e}")
            return []

    def find_import_by_hash(self, file_hash: str) -> Optional[Dict]:
        """Look up a previous import of this exact file, across all sources."""
        self.logger.debug(f"Looking up import by hash {file_hash}")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT h.*, s.name as source_name FROM import_history h
                    JOIN import_sources s ON s.id = h.import_source_id
                    WHERE h.file_hash = ?
                    ORDER BY h.created_at DESC LIMIT 1
                ''', (file_hash,))
                row = cursor.fetchone()
                if row:
                    columns = [d[0] for d in cursor.description]
                    return dict(zip(columns, row))
        except Exception as e:
            self.logger.error(f"Error finding import by hash: {e}")
        return None

    def get_last_import_for_source(self, source_id: int) -> Optional[Dict]:
        """Most recent import (by date_range_end) for a source - used to
        suggest the next statement's start date and to flag gaps at preview time."""
        history = self.list_import_history(source_id)
        if not history:
            return None
        return max(history, key=lambda h: h['date_range_end'] or '')

    def record_import(self, source_id: int, filename: str, file_hash: str,
                       row_count: int, date_range_start: str, date_range_end: str) -> int:
        self.logger.debug(f"Recording import of {filename} for source {source_id}")
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO import_history (
                    import_source_id, filename, file_hash, row_count,
                    date_range_start, date_range_end
                ) VALUES (?, ?, ?, ?, ?, ?)
            ''', (source_id, filename, file_hash, row_count, date_range_start, date_range_end))
            return cursor.lastrowid

    def get_source_transaction_stats(self, source_id: int) -> Dict:
        """Actual transaction-level coverage for a source: how many transactions
        are tagged with it (including ones associated via duplicate-matching on
        a re-import, not just freshly inserted ones) and the date span they cover.
        This is ground truth from the transactions table itself, complementing
        the file-level view from list_import_history/get_import_gaps.
        """
        self.logger.debug(f"Getting transaction stats for source {source_id}")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT COUNT(*), MIN(date), MAX(date)
                    FROM transactions
                    WHERE import_source_id = ?
                ''', (source_id,))
                count, min_date, max_date = cursor.fetchone()
                return {'count': count or 0, 'min_date': min_date, 'max_date': max_date}
        except Exception as e:
            self.logger.error(f"Error getting transaction stats for source {source_id}: {e}")
            return {'count': 0, 'min_date': None, 'max_date': None}

    def get_import_gaps(self, source_id: int) -> List[Dict]:
        """Find gaps of more than one day between consecutive imports for a source."""
        history = self.list_import_history(source_id)
        gaps = []
        for prev, curr in zip(history, history[1:]):
            if not prev['date_range_end'] or not curr['date_range_start']:
                continue
            prev_end = date.fromisoformat(prev['date_range_end'])
            curr_start = date.fromisoformat(curr['date_range_start'])
            if (curr_start - prev_end).days > 1:
                gaps.append({
                    'gap_start': (prev_end + timedelta(days=1)).isoformat(),
                    'gap_end': (curr_start - timedelta(days=1)).isoformat(),
                })
        return gaps

    def get_import_source_column_mapping(self, source_id: int) -> Optional[Dict[str, Optional[str]]]:
        """A previously-saved role -> CSV header correction for this source
        (e.g. {"transaction_date": "Transaction Date"}), or None if the
        user has never corrected one - callers should fall back to fresh
        auto-detection in that case."""
        self.logger.debug(f"Getting column mapping for source {source_id}")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT column_mapping FROM import_sources WHERE id = ?', (source_id,))
                row = cursor.fetchone()
                if row and row[0]:
                    return json.loads(row[0])
        except Exception as e:
            self.logger.error(f"Error getting column mapping for source {source_id}: {e}")
        return None

    def save_import_source_column_mapping(self, source_id: int, mapping: Dict[str, Optional[str]]) -> bool:
        """Save a user-corrected role -> CSV header mapping for this source,
        so it's auto-applied (without re-asking) on every later import from
        the same source."""
        self.logger.debug(f"Saving column mapping for source {source_id}")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    'UPDATE import_sources SET column_mapping = ? WHERE id = ?',
                    (json.dumps(mapping), source_id)
                )
                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error saving column mapping for source {source_id}: {e}")
            return False
