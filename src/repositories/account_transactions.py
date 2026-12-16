"""
Account Transactions Repository
Unified contribution/withdrawal/interest/payment ledger shared by savings
accounts and loans - the two dollar-denominated "account with a balance"
domains that otherwise have no record of how their balance changed over time.
Powers the "Account Activity" tab and each account's own history/plot.

Investments (stock/crypto) have their own share-based buy/sell ledger (see
stock_holdings.py / crypto_holdings.py) since a flat dollar delta doesn't
capture a brokerage position. Possessions use asset_value_events (snapshots,
not deltas) since a physical asset's value is reappraised, not contributed to.
"""

import pandas as pd
from typing import Dict, List, Optional


def account_transaction_delta(account_type: str, event_type: str, amount: float) -> float:
    """Signed delta to apply to the account's tracked balance field
    (savings_accounts.balance or loans.remaining_balance) for one event.

    `amount` is the positive magnitude the user entered for every event_type
    except 'adjustment', where it's already a signed correction.
    """
    if event_type == 'adjustment':
        return amount
    if event_type == 'interest':
        return abs(amount)
    if account_type == 'loan':
        # A loan payment (or an ad-hoc "withdrawal", e.g. redrawing a HELOC in
        # reverse) reduces remaining_balance; anything else increases it.
        return -abs(amount) if event_type in ('payment', 'withdrawal') else abs(amount)
    return -abs(amount) if event_type == 'withdrawal' else abs(amount)


class AccountTransactionsMixin:

    def _balance_column(self, account_type: str) -> str:
        return 'remaining_balance' if account_type == 'loan' else 'balance'

    def _balance_table(self, account_type: str) -> str:
        return 'loans' if account_type == 'loan' else 'savings_accounts'

    def add_account_transaction(self, account_type: str, account_id: int, date: str,
                                 event_type: str, amount: float, notes: str = None) -> Optional[int]:
        """Log a contribution/withdrawal/interest/payment/adjustment and keep
        the account's cached balance field in sync."""
        self.logger.debug("Entered")
        try:
            delta = account_transaction_delta(account_type, event_type, amount)
            table = self._balance_table(account_type)
            column = self._balance_column(account_type)
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO account_transactions (account_type, account_id, date, event_type, amount, notes)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (account_type, account_id, date, event_type, amount, notes))
                new_id = cursor.lastrowid

                cursor.execute(f'SELECT {column} FROM {table} WHERE id = ?', (account_id,))
                row = cursor.fetchone()
                if row is not None:
                    new_balance = (row[0] or 0) + delta
                    if account_type == 'loan':
                        new_balance = max(0, new_balance)
                        # A payment that pays a loan off archives it (keeps
                        # its history, drops it from the active list); a
                        # later event that moves it back above $0 unarchives
                        # it automatically.
                        cursor.execute(
                            f'UPDATE {table} SET {column} = ?, archived = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?',
                            (new_balance, 1 if new_balance <= 0 else 0, account_id)
                        )
                    else:
                        cursor.execute(
                            f'UPDATE {table} SET {column} = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?',
                            (new_balance, account_id)
                        )
                return new_id
        except Exception as e:
            self.logger.error(f"Error adding account transaction: {e}")
            return None

    def update_account_transaction(self, transaction_id: int, date: str = None, event_type: str = None,
                                    amount: float = None, notes: str = None) -> bool:
        """Edit a logged event in place (preserving its id/created_at),
        reversing its old effect on the account's balance and reapplying the
        new one - fixes a data-entry mistake without the delete+re-add
        workaround losing the transaction's identity."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT * FROM account_transactions WHERE id = ?', (transaction_id,))
                row = cursor.fetchone()
                if not row:
                    return False
                current = dict(row)

                new_date = date if date is not None else current['date']
                new_event_type = event_type if event_type is not None else current['event_type']
                new_amount = amount if amount is not None else current['amount']
                new_notes = notes if notes is not None else current['notes']

                old_delta = account_transaction_delta(current['account_type'], current['event_type'], current['amount'])
                new_delta = account_transaction_delta(current['account_type'], new_event_type, new_amount)
                net_delta = new_delta - old_delta

                table = self._balance_table(current['account_type'])
                column = self._balance_column(current['account_type'])
                cursor.execute(f'SELECT {column} FROM {table} WHERE id = ?', (current['account_id'],))
                balance_row = cursor.fetchone()
                if balance_row is not None:
                    new_balance = (balance_row[0] or 0) + net_delta
                    if current['account_type'] == 'loan':
                        new_balance = max(0, new_balance)
                        cursor.execute(
                            f'UPDATE {table} SET {column} = ?, archived = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?',
                            (new_balance, 1 if new_balance <= 0 else 0, current['account_id'])
                        )
                    else:
                        cursor.execute(
                            f'UPDATE {table} SET {column} = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?',
                            (new_balance, current['account_id'])
                        )

                cursor.execute('''
                    UPDATE account_transactions SET date = ?, event_type = ?, amount = ?, notes = ?
                    WHERE id = ?
                ''', (new_date, new_event_type, new_amount, new_notes, transaction_id))
                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error updating account transaction: {e}")
            return False

    def delete_account_transaction(self, transaction_id: int) -> bool:
        """Delete a logged event and reverse its effect on the account's balance."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT * FROM account_transactions WHERE id = ?', (transaction_id,))
                row = cursor.fetchone()
                if not row:
                    return False
                event = dict(row)

                delta = account_transaction_delta(event['account_type'], event['event_type'], event['amount'])
                table = self._balance_table(event['account_type'])
                column = self._balance_column(event['account_type'])

                cursor.execute(f'SELECT {column} FROM {table} WHERE id = ?', (event['account_id'],))
                balance_row = cursor.fetchone()
                if balance_row is not None:
                    new_balance = (balance_row[0] or 0) - delta
                    if event['account_type'] == 'loan':
                        new_balance = max(0, new_balance)
                        cursor.execute(
                            f'UPDATE {table} SET {column} = ?, archived = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?',
                            (new_balance, 1 if new_balance <= 0 else 0, event['account_id'])
                        )
                    else:
                        cursor.execute(
                            f'UPDATE {table} SET {column} = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?',
                            (new_balance, event['account_id'])
                        )

                cursor.execute('DELETE FROM account_transactions WHERE id = ?', (transaction_id,))
                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error deleting account transaction: {e}")
            return False

    def get_account_transactions(self, account_type: str = None, account_id: int = None) -> List[Dict]:
        """List logged events, optionally scoped to one account or account type."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                conditions = []
                params = []
                if account_type:
                    conditions.append("account_type = ?")
                    params.append(account_type)
                if account_id is not None:
                    conditions.append("account_id = ?")
                    params.append(account_id)
                where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
                cursor = conn.cursor()
                cursor.execute(
                    f"SELECT * FROM account_transactions {where} ORDER BY date DESC, id DESC", params
                )
                return [dict(r) for r in cursor.fetchall()]
        except Exception as e:
            self.logger.error(f"Error getting account transactions: {e}")
            return []

    def get_account_balance_history(self, account_type: str, account_id: int) -> List[Dict]:
        """Cumulative balance over time for one account, derived from its events."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT date, event_type, amount FROM account_transactions
                    WHERE account_type = ? AND account_id = ?
                    ORDER BY date, id
                ''', (account_type, account_id))
                rows = cursor.fetchall()

            running = 0.0
            history = []
            for date, event_type, amount in rows:
                running += account_transaction_delta(account_type, event_type, amount)
                history.append({'date': date, 'balance': max(0, running) if account_type == 'loan' else running})
            return history
        except Exception as e:
            self.logger.error(f"Error getting account balance history: {e}")
            return []

    def get_account_type_balance_history(self, account_type: str,
                                          start_date: str = None, end_date: str = None) -> List[Dict]:
        """Combined balance-over-time across every account of a type (e.g. all
        savings accounts, or all loans), for the net worth chart. Accounts
        with no events yet (never been through the backfill/seed migration)
        are not reflected at all - this method is deliberately agnostic to
        that; callers should ensure accounts are seeded first."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT account_id, date, event_type, amount FROM account_transactions
                    WHERE account_type = ?
                    ORDER BY date, id
                ''', (account_type,))
                rows = cursor.fetchall()

            if not rows:
                return []

            running_by_account: Dict[int, float] = {}
            all_dates = sorted(set(r[1] for r in rows))
            events_by_date: Dict[str, List] = {}
            for account_id, date, event_type, amount in rows:
                events_by_date.setdefault(date, []).append((account_id, event_type, amount))

            history = []
            for date in all_dates:
                for account_id, event_type, amount in events_by_date[date]:
                    delta = account_transaction_delta(account_type, event_type, amount)
                    running_by_account[account_id] = running_by_account.get(account_id, 0.0) + delta
                    if account_type == 'loan':
                        running_by_account[account_id] = max(0, running_by_account[account_id])
                total = sum(running_by_account.values())
                history.append({'date': date, 'value': total})

            if start_date:
                history = [h for h in history if h['date'] >= start_date]
            if end_date:
                history = [h for h in history if h['date'] <= end_date]
            return history
        except Exception as e:
            self.logger.error(f"Error getting {account_type} balance history: {e}")
            return []
