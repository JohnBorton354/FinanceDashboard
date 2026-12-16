"""
Cash-Back Rules Repository
Per-credit-card cash-back rate rules (e.g. "2% on Groceries, 1% on
everything else"), and the calculation that matches a card's Expense
transactions against those rules to compute cash back earned over time.
"""

from typing import Dict, List, Optional


class CashbackMixin:

    def get_cashback_rules(self, import_source_id: int) -> List[Dict]:
        """List a source's cash-back rules, category-specific ones first and
        the catch-all ("everything else", category IS NULL) rule last."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT * FROM cashback_rules
                    WHERE import_source_id = ?
                    ORDER BY category IS NULL, category
                ''', (import_source_id,))
                return [dict(r) for r in cursor.fetchall()]
        except Exception as e:
            self.logger.error(f"Error getting cashback rules: {e}")
            return []

    def save_cashback_rule(self, import_source_id: int, category: Optional[str], rate: float) -> Optional[int]:
        """Create or update this source's rule for a category (None = the
        catch-all "everything else" rate) - at most one rule per
        (source, category) pair. Uses "category IS ?" rather than "=" so the
        catch-all rule (category IS NULL) is matched/updated correctly too -
        SQL's "=" never matches NULL, even against itself."""
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT id FROM cashback_rules WHERE import_source_id = ? AND category IS ?
                ''', (import_source_id, category))
                existing = cursor.fetchone()
                if existing:
                    cursor.execute('UPDATE cashback_rules SET rate = ? WHERE id = ?', (rate, existing[0]))
                    return existing[0]
                cursor.execute('''
                    INSERT INTO cashback_rules (import_source_id, category, rate) VALUES (?, ?, ?)
                ''', (import_source_id, category, rate))
                return cursor.lastrowid
        except Exception as e:
            self.logger.error(f"Error saving cashback rule: {e}")
            return None

    def delete_cashback_rule(self, rule_id: int) -> bool:
        self.logger.debug("Entered")
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM cashback_rules WHERE id = ?', (rule_id,))
                return cursor.rowcount > 0
        except Exception as e:
            self.logger.error(f"Error deleting cashback rule: {e}")
            return False

    def calculate_cashback_earned(self, import_source_id: int) -> Dict:
        """Total cash back earned on this source's Expense transactions,
        matching each transaction's category against its rules: the
        category-specific rate if one exists, else the catch-all rate if one
        exists, else the spending isn't tracked for cash back at all (shown
        as unmatched_spent, not silently dropped)."""
        self.logger.debug("Entered")
        rules = self.get_cashback_rules(import_source_id)
        rate_by_category = {r['category']: r['rate'] for r in rules if r['category']}
        catchall_rate = next((r['rate'] for r in rules if r['category'] is None), None)

        df = self.get_transactions_df("All Time")
        if not df.empty:
            df = df[(df['import_source_id'] == import_source_id) & (df['type'] == 'Expense')]
        if df.empty:
            return {'total_earned': 0.0, 'by_category': [], 'unmatched_spent': 0.0}

        grouped = df.groupby('category')['amount'].sum()

        by_category = []
        total_earned = 0.0
        unmatched_spent = 0.0
        for category, spent in grouped.items():
            spent = float(spent)
            rate = rate_by_category.get(category, catchall_rate)
            if rate is None:
                unmatched_spent += spent
                continue
            earned = spent * rate / 100
            total_earned += earned
            by_category.append({'category': category, 'spent': spent, 'rate': rate, 'earned': earned})

        by_category.sort(key=lambda c: c['earned'], reverse=True)
        return {'total_earned': total_earned, 'by_category': by_category, 'unmatched_spent': unmatched_spent}

    def calculate_cashback_earned_by_month(self, import_source_id: int) -> List[Dict]:
        """Same rule-matching as calculate_cashback_earned (category rate,
        else catch-all rate, else unmatched), bucketed by calendar month
        instead of a single lifetime total. Uses amount (gross) - cashback
        is earned on what was actually charged, independent of any later
        reimbursement tracked separately via net_amount."""
        self.logger.debug("Entered")
        rules = self.get_cashback_rules(import_source_id)
        rate_by_category = {r['category']: r['rate'] for r in rules if r['category']}
        catchall_rate = next((r['rate'] for r in rules if r['category'] is None), None)

        df = self.get_transactions_df("All Time")
        if not df.empty:
            df = df[(df['import_source_id'] == import_source_id) & (df['type'] == 'Expense')]
        if df.empty:
            return []

        df = df.copy()
        df['month'] = df['date'].dt.strftime('%Y-%m')
        grouped = df.groupby(['month', 'category'])['amount'].sum()

        months: Dict[str, Dict] = {}
        for (month, category), spent in grouped.items():
            spent = float(spent)
            bucket = months.setdefault(month, {'month': month, 'total_earned': 0.0, 'by_category': [], 'unmatched_spent': 0.0})
            rate = rate_by_category.get(category, catchall_rate)
            if rate is None:
                bucket['unmatched_spent'] += spent
                continue
            earned = spent * rate / 100
            bucket['total_earned'] += earned
            bucket['by_category'].append({'category': category, 'spent': spent, 'rate': rate, 'earned': earned})

        results = []
        for month in sorted(months):
            bucket = months[month]
            bucket['by_category'].sort(key=lambda c: c['earned'], reverse=True)
            results.append(bucket)
        return results
