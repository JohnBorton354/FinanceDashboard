"""
Reimbursements Repository
Money received back from someone else against a specific transaction (e.g. a
friend paying back their share of a dinner charged to one card) - linked to
that transaction so the original amount stays intact for credit card points/
cash back tracking, while the reimbursed total offsets what counts as
"spent" elsewhere (dashboard/budgets/spending - see get_transactions_df's
net_amount column in repositories/transactions.py).
"""

from typing import Dict, List, Optional


class ReimbursementsMixin:

    def get_reimbursements_for_transaction(self, transaction_id: int) -> List[Dict]:
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT * FROM reimbursements
                    WHERE transaction_id = ?
                    ORDER BY date DESC, id DESC
                ''', (transaction_id,))
                return [dict(r) for r in cursor.fetchall()]
        except Exception as e:
            self.logger.error(f"Error getting reimbursements: {e}")
            return []

    def add_reimbursement(self, transaction_id: int, date: str, amount: float,
                          notes: Optional[str] = None) -> Optional[int]:
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO reimbursements (transaction_id, date, amount, notes)
                    VALUES (?, ?, ?, ?)
                ''', (transaction_id, date, amount, notes))
                return cursor.lastrowid
        except Exception as e:
            self.logger.error(f"Error adding reimbursement: {e}")
            return None

    def update_reimbursement(self, reimbursement_id: int, date: str, amount: float,
                             notes: Optional[str] = None) -> bool:
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE reimbursements SET date = ?, amount = ?, notes = ?
                    WHERE id = ?
                ''', (date, amount, notes, reimbursement_id))
                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error updating reimbursement: {e}")
            return False

    def delete_reimbursement(self, reimbursement_id: int) -> bool:
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM reimbursements WHERE id = ?', (reimbursement_id,))
                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error deleting reimbursement: {e}")
            return False
