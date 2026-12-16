"""
Net Worth History Repository
Combines savings/loan account_transactions, possession asset_value_events,
and stock/crypto buy-sell ledgers into one net-worth-over-time series. Also
owns the one-time backfill that seeds an initial event for every account,
possession, and holding that predates this feature (so existing data isn't
invisible to it).

Not to be confused with the legacy, dormant NetWorthMixin (net_worth.py),
which matched transactions to accounts by name string and is unused by the
API - this module is what actually powers the Dashboard net worth chart.
"""

import re
from typing import Dict, List
from datetime import datetime


def _merge_forward_fill_sum(series_list: List[Dict[str, float]]) -> List[Dict]:
    """Each input is a {date: value} dict already representing that series'
    absolute value as of that date (not a delta). Forward-fills every series
    across the combined date axis and sums them."""
    if not series_list:
        return []
    all_dates = sorted(set().union(*[s.keys() for s in series_list]))
    last_values = [0.0] * len(series_list)
    result = []
    for d in all_dates:
        total = 0.0
        for i, s in enumerate(series_list):
            if d in s:
                last_values[i] = s[d]
            total += last_values[i]
        result.append({'date': d, 'value': total})
    return result


def _merge_forward_fill_components(named_series: Dict[str, Dict[str, float]]) -> List[Dict]:
    """Like _merge_forward_fill_sum but keeps each named series as its own
    field on the output rows (plus a summed 'value') instead of collapsing
    them into a single total - powers the composition-over-time chart."""
    if not named_series:
        return []
    names = list(named_series.keys())
    all_dates = sorted(set().union(*[s.keys() for s in named_series.values()]))
    last_values = {name: 0.0 for name in names}
    result = []
    for d in all_dates:
        row: Dict = {'date': d}
        total = 0.0
        for name in names:
            s = named_series[name]
            if d in s:
                last_values[name] = s[d]
            row[name] = last_values[name]
            total += last_values[name]
        row['value'] = total
        result.append(row)
    return result


class NetWorthHistoryMixin:

    def _symbol_value_history(self, shares_history: List[Dict], price_history: Dict[str, float],
                               fallback_price: float, shares_key: str) -> Dict[str, float]:
        """date -> value for one symbol/coin, forward-filling both the share
        count (from its buy/sell ledger) and the market price (from the
        cached price history), falling back to the lot's purchase price for
        any date before real price history is available."""
        dates = sorted(set(h['date'] for h in shares_history) | set(price_history.keys()))
        result = {}
        idx = 0
        current_shares = 0.0
        last_price = fallback_price
        for d in dates:
            while idx < len(shares_history) and shares_history[idx]['date'] <= d:
                current_shares = shares_history[idx][shares_key]
                idx += 1
            if d in price_history:
                last_price = price_history[d]
            result[d] = current_shares * last_price
        return result

    def get_total_investments_value_history(self, start_date: str = None, end_date: str = None) -> List[Dict]:
        """Combined stock + crypto holdings value over time, from each
        symbol/coin's buy/sell ledger times its cached market price history."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT DISTINCT symbol FROM stock_transactions')
                symbols = [r[0] for r in cursor.fetchall()]
                cursor.execute('SELECT DISTINCT coin_id FROM crypto_transactions')
                coin_ids = [r[0] for r in cursor.fetchall()]

            series_list = []
            for symbol in symbols:
                shares_history = self.get_stock_shares_history(symbol)
                if not shares_history:
                    continue
                price_history = self.get_stock_price_history(symbol) or {}
                fallback = shares_history[0]['shares'] and self._first_stock_lot_price(symbol)
                series_list.append(self._symbol_value_history(shares_history, price_history, fallback or 0, 'shares'))

            for coin_id in coin_ids:
                amount_history = self.get_crypto_amount_history(coin_id)
                if not amount_history:
                    continue
                price_history = self.get_crypto_price_history(coin_id) or {}
                fallback = self._first_crypto_lot_price(coin_id)
                series_list.append(self._symbol_value_history(amount_history, price_history, fallback or 0, 'amount'))

            history = _merge_forward_fill_sum(series_list)
            if start_date:
                history = [h for h in history if h['date'] >= start_date]
            if end_date:
                history = [h for h in history if h['date'] <= end_date]
            return history
        except Exception as e:
            self.logger.error(f"Error getting total investments value history: {e}")
            return []

    def _first_stock_lot_price(self, symbol: str) -> float:
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT price_per_share FROM stock_transactions
                    WHERE symbol = ? ORDER BY transaction_date, id LIMIT 1
                ''', (symbol,))
                row = cursor.fetchone()
                return row[0] if row else 0.0
        except Exception:
            return 0.0

    def _first_crypto_lot_price(self, coin_id: str) -> float:
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT price_per_unit FROM crypto_transactions
                    WHERE coin_id = ? ORDER BY transaction_date, id LIMIT 1
                ''', (coin_id,))
                row = cursor.fetchone()
                return row[0] if row else 0.0
        except Exception:
            return 0.0

    def get_net_worth_history(self, start_date: str = None, end_date: str = None) -> List[Dict]:
        """Combined net worth over time: savings + possessions + investments
        - loan debt, each sourced from its own real event ledger rather than
        derived from day-to-day transactions. Each point also carries the
        per-category breakdown (savings/assets/investments/debt) alongside
        the summed 'value', so one endpoint serves both the net worth line
        chart and the composition-over-time stacked chart."""
        self.logger.debug("Entered")
        try:
            savings_series = {h['date']: h['value'] for h in self.get_account_type_balance_history('savings')}
            debt_series = {h['date']: -h['value'] for h in self.get_account_type_balance_history('loan')}
            assets_series = {h['date']: h['value'] for h in self.get_total_possessions_value_history()}
            investments_series = {h['date']: h['value'] for h in self.get_total_investments_value_history()}

            history = _merge_forward_fill_components({
                'savings': savings_series,
                'debt': debt_series,
                'assets': assets_series,
                'investments': investments_series,
            })

            # Carry the last known values forward to today (or the requested
            # end_date) so the line doesn't visually stop at whatever date
            # the most recent logged event happens to be.
            target_end = end_date or datetime.now().strftime('%Y-%m-%d')
            if history and history[-1]['date'] < target_end:
                history.append({**history[-1], 'date': target_end})

            if start_date:
                history = [h for h in history if h['date'] >= start_date]
            if end_date:
                history = [h for h in history if h['date'] <= end_date]
            return history
        except Exception as e:
            self.logger.error(f"Error getting net worth history: {e}")
            return []

    def backfill_net_worth_events(self):
        """One-time, idempotent seed: gives every pre-existing savings
        account, loan, possession, and stock/crypto holding an initial
        history entry so this feature isn't blind to data that predates it.
        No-ops per-row once that row already has at least one event/transaction."""
        self.logger.debug("Entered")
        today = datetime.now().strftime('%Y-%m-%d')
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()

                # Savings accounts
                cursor.execute('SELECT id, balance, opened_date, created_at FROM savings_accounts')
                for row in cursor.fetchall():
                    account_id, balance, opened_date, created_at = row
                    cursor.execute(
                        'SELECT COUNT(*) FROM account_transactions WHERE account_type = ? AND account_id = ?',
                        ('savings', account_id)
                    )
                    if cursor.fetchone()[0] > 0:
                        continue
                    date = self._normalize_date(opened_date) or self._normalize_date(created_at) or today
                    cursor.execute('''
                        INSERT INTO account_transactions (account_type, account_id, date, event_type, amount, notes)
                        VALUES ('savings', ?, ?, 'adjustment', ?, 'Starting balance (backfilled)')
                    ''', (account_id, date, balance or 0))

                # Loans
                cursor.execute('SELECT id, remaining_balance, created_at FROM loans')
                for row in cursor.fetchall():
                    account_id, remaining_balance, created_at = row
                    cursor.execute(
                        'SELECT COUNT(*) FROM account_transactions WHERE account_type = ? AND account_id = ?',
                        ('loan', account_id)
                    )
                    if cursor.fetchone()[0] > 0:
                        continue
                    date = self._normalize_date(created_at) or today
                    cursor.execute('''
                        INSERT INTO account_transactions (account_type, account_id, date, event_type, amount, notes)
                        VALUES ('loan', ?, ?, 'adjustment', ?, 'Starting balance (backfilled)')
                    ''', (account_id, date, remaining_balance or 0))

                # Possessions
                cursor.execute('SELECT id, current_value, purchase_date, created_at FROM possessions')
                for row in cursor.fetchall():
                    possession_id, current_value, purchase_date, created_at = row
                    cursor.execute(
                        'SELECT COUNT(*) FROM asset_value_events WHERE possession_id = ?', (possession_id,)
                    )
                    if cursor.fetchone()[0] > 0:
                        continue
                    date = self._normalize_date(purchase_date) or self._normalize_date(created_at) or today
                    cursor.execute('''
                        INSERT INTO asset_value_events (possession_id, date, value, notes)
                        VALUES (?, ?, ?, 'Starting value (backfilled)')
                    ''', (possession_id, date, current_value or 0))

                # Stock holdings - reconcile rather than skip-if-any-exist:
                # a holding can already have *some* transactions (e.g. a
                # partial buy logged before this feature was wired up) that
                # don't sum to its current share count. Top up the
                # difference with one more 'buy' so cumulative history
                # actually matches the holding's real current shares.
                cursor.execute('SELECT id, symbol, shares, purchase_price, purchase_date, portfolio_id, created_at FROM stock_holdings')
                for row in cursor.fetchall():
                    holding_id, symbol, shares, purchase_price, purchase_date, portfolio_id, created_at = row
                    cursor.execute('''
                        SELECT COALESCE(SUM(CASE WHEN LOWER(transaction_type) = 'buy' THEN shares ELSE -shares END), 0)
                        FROM stock_transactions WHERE holding_id = ?
                    ''', (holding_id,))
                    tracked_shares = cursor.fetchone()[0] or 0
                    gap = (shares or 0) - tracked_shares
                    if abs(gap) < 1e-9:
                        continue
                    date = self._normalize_date(purchase_date) or self._normalize_date(created_at) or today
                    note = 'Initial lot (backfilled)' if tracked_shares == 0 else 'Reconciling adjustment (backfilled)'
                    cursor.execute('''
                        INSERT INTO stock_transactions
                            (holding_id, symbol, transaction_type, shares, price_per_share, transaction_date, portfolio_id, notes)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (holding_id, symbol, 'buy' if gap > 0 else 'sell', abs(gap),
                          purchase_price or 0, date, portfolio_id, note))

                # Crypto holdings (same reconciling logic as stock holdings)
                cursor.execute('SELECT id, coin_id, symbol, amount, purchase_price, purchase_date, portfolio_id, created_at FROM crypto_holdings')
                for row in cursor.fetchall():
                    holding_id, coin_id, symbol, amount, purchase_price, purchase_date, portfolio_id, created_at = row
                    cursor.execute('''
                        SELECT COALESCE(SUM(CASE WHEN transaction_type = 'buy' THEN amount ELSE -amount END), 0)
                        FROM crypto_transactions WHERE crypto_holding_id = ?
                    ''', (holding_id,))
                    tracked_amount = cursor.fetchone()[0] or 0
                    gap = (amount or 0) - tracked_amount
                    if abs(gap) < 1e-9:
                        continue
                    date = self._normalize_date(purchase_date) or self._normalize_date(created_at) or today
                    note = 'Initial lot (backfilled)' if tracked_amount == 0 else 'Reconciling adjustment (backfilled)'
                    cursor.execute('''
                        INSERT INTO crypto_transactions
                            (crypto_holding_id, coin_id, symbol, transaction_type, amount, price_per_unit, transaction_date, portfolio_id, notes)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (holding_id, coin_id, symbol, 'buy' if gap > 0 else 'sell', abs(gap),
                          purchase_price or 0, date, portfolio_id, note))
        except Exception as e:
            self.logger.error(f"Error backfilling net worth events: {e}")

    def backfill_archived_status(self):
        """One-time, idempotent: archives any loan/stock/crypto holding that
        was already at a zero balance before the archived column existed, so
        it drops out of the active list without needing a new transaction to
        trigger it. No-ops per-row once archived is already set."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "UPDATE loans SET archived = 1 WHERE COALESCE(remaining_balance, 0) <= 0 AND COALESCE(archived, 0) = 0"
                )
                cursor.execute(
                    "UPDATE stock_holdings SET archived = 1 WHERE COALESCE(shares, 0) <= 0 AND COALESCE(archived, 0) = 0"
                )
                cursor.execute(
                    "UPDATE crypto_holdings SET archived = 1 WHERE COALESCE(amount, 0) <= 0 AND COALESCE(archived, 0) = 0"
                )
        except Exception as e:
            self.logger.error(f"Error backfilling archived status: {e}")

    @staticmethod
    def _normalize_date(value) -> str:
        """Returns a YYYY-MM-DD string, or None. Source date columns aren't
        all guaranteed ISO (e.g. a purchase_date entered as '05/04/26') -
        sorting those as raw strings would silently corrupt chronological
        order, since '05/04/26' < '2021-...' lexicographically."""
        if not value:
            return None
        s = str(value).split(' ')[0].split('T')[0]
        if re.match(r'^\d{4}-\d{2}-\d{2}$', s):
            return s
        for fmt in ('%m/%d/%y', '%m/%d/%Y'):
            try:
                return datetime.strptime(s, fmt).strftime('%Y-%m-%d')
            except ValueError:
                continue
        return s
