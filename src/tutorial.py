"""
Tutorial Module - First-time User Onboarding
Provides an interactive tutorial for new users when running as a frozen executable.
"""

import tkinter as tk
from tkinter import ttk
import json
import os
import sys
from datetime import datetime, timedelta
from typing import Callable, List, Optional
import pandas as pd
from constants import (INCOME_CATEGORIES, EXPENSE_CATEGORIES, CONTRIBUTION_CATEGORIES,
                       INCOME_SUBCATEGORIES, EXPENSE_SUBCATEGORIES, CONTRIBUTION_SUBCATEGORIES)
from scaling import FontSizes, get_scaled_font


def get_config_path() -> str:
    """Get the path to the tutorial config file."""
    if getattr(sys, 'frozen', False):
        base_path = os.path.dirname(sys.executable)
    else:
        base_path = os.getcwd()

    config_folder = os.path.join(base_path, "Config")
    if not os.path.exists(config_folder):
        os.makedirs(config_folder)

    return os.path.join(config_folder, "app_settings.json")


def load_settings() -> dict:
    """Load application settings from config file."""
    config_path = get_config_path()
    if os.path.exists(config_path):
        try:
            with open(config_path, 'r') as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return {}
    return {}


def save_settings(settings: dict):
    """Save application settings to config file."""
    config_path = get_config_path()
    try:
        with open(config_path, 'w') as f:
            json.dump(settings, f, indent=2)
    except IOError:
        pass


def should_show_tutorial(data_manager, force_check: bool = False) -> bool:
    """Check if tutorial should be shown.

    Returns True if:
    - Running as frozen executable (or force_check is True)
    - User hasn't disabled the tutorial
    - Database has no data (first time user)

    Args:
        data_manager: The DataManager instance
        force_check: If True, skip the frozen executable check (for testing)
    """
    # Only show in frozen (exe) mode, unless force_check is True
    if not force_check and not getattr(sys, 'frozen', False):
        return False

    # Check if user has disabled the tutorial
    settings = load_settings()
    if settings.get('tutorial_completed', False):
        return False

    # Check if database has any data
    # If database is new or there's an error, show the tutorial
    try:
        transactions = data_manager.get_transactions_df()
        investments = data_manager.get_investments_df()
        savings = data_manager.get_savings_accounts_df()
        loans = data_manager.get_loans_df()
        possessions = data_manager.get_possessions_df()

        has_data = (
            (transactions is not None and not transactions.empty) or
            (investments is not None and not investments.empty) or
            (savings is not None and not savings.empty) or
            (loans is not None and not loans.empty) or
            (possessions is not None and not possessions.empty)
        )

        return not has_data
    except Exception:
        # If there's an error (e.g., database not ready), show tutorial
        return True


class DummyDataManager:
    """Creates and manages dummy data for the tutorial."""

    def __init__(self, data_manager):
        self.data_manager = data_manager
        self.created_transaction_ids = []
        self.created_investment_ids = []
        self.created_savings_ids = []
        self.created_loan_ids = []
        self.created_possession_ids = []

    def create_dummy_data(self):
        """Create sample data for the tutorial demonstration."""
        today = datetime.now()

        # Create sample transactions (last 3 months with realistic variety)
        transactions = [
            # Current month - Income
            {"description": "Monthly Salary", "amount": 5000, "type": "Income",
             "category": "Salary", "days_ago": 5},
            {"description": "Freelance Web Design", "amount": 800, "type": "Income",
             "category": "Side Income", "days_ago": 8},
            # Current month - Expenses
            {"description": "Rent Payment", "amount": 1500, "type": "Expense",
             "category": "Housing", "days_ago": 1},
            {"description": "Grocery Store - Weekly", "amount": 145.50, "type": "Expense",
             "category": "Food", "days_ago": 2},
            {"description": "Gas Station", "amount": 52.00, "type": "Expense",
             "category": "Transportation", "days_ago": 3},
            {"description": "Coffee Shop", "amount": 12.50, "type": "Expense",
             "category": "Food", "days_ago": 4},
            {"description": "Electric Bill", "amount": 125.00, "type": "Expense",
             "category": "Utilities", "days_ago": 7},
            {"description": "Netflix Subscription", "amount": 15.99, "type": "Expense",
             "category": "Entertainment", "days_ago": 10},
            {"description": "Gym Membership", "amount": 45.00, "type": "Expense",
             "category": "Health", "days_ago": 12},
            {"description": "Restaurant - Date Night", "amount": 95.00, "type": "Expense",
             "category": "Food", "days_ago": 14},

            # Last month - Income
            {"description": "Monthly Salary", "amount": 5000, "type": "Income",
             "category": "Salary", "days_ago": 35},
            {"description": "Dividend Payment", "amount": 125.00, "type": "Income",
             "category": "Investment", "days_ago": 38},
            # Last month - Expenses
            {"description": "Rent Payment", "amount": 1500, "type": "Expense",
             "category": "Housing", "days_ago": 32},
            {"description": "Grocery Store - Weekly", "amount": 162.30, "type": "Expense",
             "category": "Food", "days_ago": 33},
            {"description": "Internet Bill", "amount": 79.99, "type": "Expense",
             "category": "Utilities", "days_ago": 36},
            {"description": "Gas Station", "amount": 48.50, "type": "Expense",
             "category": "Transportation", "days_ago": 40},
            {"description": "Phone Bill", "amount": 85.00, "type": "Expense",
             "category": "Utilities", "days_ago": 42},
            {"description": "Clothing - New Shoes", "amount": 120.00, "type": "Expense",
             "category": "Shopping", "days_ago": 45},
            {"description": "Doctor Visit Copay", "amount": 30.00, "type": "Expense",
             "category": "Health", "days_ago": 48},

            # Two months ago - Income
            {"description": "Monthly Salary", "amount": 5000, "type": "Income",
             "category": "Salary", "days_ago": 65},
            {"description": "Tax Refund", "amount": 1200, "type": "Income",
             "category": "Other Income", "days_ago": 70},
            # Two months ago - Expenses
            {"description": "Rent Payment", "amount": 1500, "type": "Expense",
             "category": "Housing", "days_ago": 62},
            {"description": "Grocery Store - Weekly", "amount": 138.75, "type": "Expense",
             "category": "Food", "days_ago": 63},
            {"description": "Car Insurance - Quarterly", "amount": 450.00, "type": "Expense",
             "category": "Insurance", "days_ago": 68},
            {"description": "Electric Bill", "amount": 110.00, "type": "Expense",
             "category": "Utilities", "days_ago": 72},
            {"description": "Amazon Purchase", "amount": 67.50, "type": "Expense",
             "category": "Shopping", "days_ago": 75},
            {"description": "Spotify Premium", "amount": 10.99, "type": "Expense",
             "category": "Entertainment", "days_ago": 78},
        ]

        for tx in transactions:
            date = (today - timedelta(days=tx["days_ago"])).strftime("%Y-%m-%d")
            tx_id = self.data_manager.add_transaction(
                description=tx["description"],
                amount=tx["amount"],
                type=tx["type"],
                category=tx["category"],
                date=date
            )
            if tx_id:
                self.created_transaction_ids.append(tx_id)

        # Create sample investment
        inv_id = self.data_manager.add_investment(
            name="401(k) Retirement",
            type="Retirement",
            initial_investment=15000,
            current_value=18500,
            return_rate=7.5,
            acquisition_date=(today - timedelta(days=365)).strftime("%Y-%m-%d"),
            notes="Demo retirement account"
        )
        if inv_id:
            self.created_investment_ids.append(inv_id)
            # Update with monthly contribution
            self.data_manager.update_investment(inv_id, monthly_contribution=500)

        # Create sample savings account
        sav_id = self.data_manager.add_savings_account(
            name="Emergency Fund",
            bank="Demo Bank",
            balance=8000,
            interest_rate=4.5,
            account_type="High-Yield Savings",
            opened_date=(today - timedelta(days=180)).strftime("%Y-%m-%d"),
            notes="Demo emergency fund"
        )
        if sav_id:
            self.created_savings_ids.append(sav_id)
            # Update with monthly contribution
            self.data_manager.update_savings_account(sav_id, monthly_contribution=200)

        # Create sample loan
        loan_id = self.data_manager.add_loan(
            name="Car Loan",
            type="Auto",
            original_amount=25000,
            remaining_balance=18000,
            interest_rate=5.5,
            monthly_payment=450,
            origination_date=(today - timedelta(days=400)).strftime("%Y-%m-%d"),
            notes="Demo car loan"
        )
        if loan_id:
            self.created_loan_ids.append(loan_id)

        # Create sample possession
        poss_id = self.data_manager.add_possession(
            name="2020 Honda Civic",
            category="Vehicle",
            purchase_date=(today - timedelta(days=400)).strftime("%Y-%m-%d"),
            purchase_price=22000,
            current_value=18000,
            notes="Demo vehicle"
        )
        if poss_id:
            self.created_possession_ids.append(poss_id)

        # Create sample budgets (monthly)
        budgets = [
            {"category": "Food", "amount": 600},
            {"category": "Housing", "amount": 1600},
            {"category": "Utilities", "amount": 350},
            {"category": "Transportation", "amount": 200},
            {"category": "Entertainment", "amount": 150},
            {"category": "Shopping", "amount": 200},
            {"category": "Health", "amount": 100},
            {"category": "Insurance", "amount": 200},
        ]
        for budget in budgets:
            try:
                self.data_manager.set_budget(
                    category=budget["category"],
                    amount=budget["amount"],
                    period_type='monthly'
                )
            except Exception:
                pass

        # Create contribution/payment history for assets
        # Investment contributions (401k - monthly $500 contributions for past 6 months)
        for months_ago in range(1, 7):
            contrib_date = (today - timedelta(days=months_ago * 30)).strftime("%Y-%m-%d")
            tx_id = self.data_manager.add_transaction(
                description="401(k) Retirement",
                amount=500,
                type="Contribution",
                category="401(k) Retirement",
                date=contrib_date,
                notes="Monthly 401(k) contribution"
            )
            if tx_id:
                self.created_transaction_ids.append(tx_id)

        # Savings deposits (Emergency Fund - monthly $200 deposits for past 6 months)
        for months_ago in range(1, 7):
            deposit_date = (today - timedelta(days=months_ago * 30 + 2)).strftime("%Y-%m-%d")
            tx_id = self.data_manager.add_transaction(
                description="Emergency Fund",
                amount=200,
                type="Contribution",
                category="Emergency Fund",
                date=deposit_date,
                notes="Monthly savings deposit"
            )
            if tx_id:
                self.created_transaction_ids.append(tx_id)

        # Loan payments (Car Loan - monthly $450 payments for past 6 months)
        for months_ago in range(1, 7):
            payment_date = (today - timedelta(days=months_ago * 30 + 5)).strftime("%Y-%m-%d")
            tx_id = self.data_manager.add_transaction(
                description="Car Loan",
                amount=450,
                type="Contribution",
                category="Car Loan",
                date=payment_date,
                notes="Monthly car loan payment"
            )
            if tx_id:
                self.created_transaction_ids.append(tx_id)

    def clear_dummy_data(self):
        """Remove all dummy data created during the tutorial."""
        # Delete transactions
        for tx_id in self.created_transaction_ids:
            try:
                self.data_manager.delete_transaction(tx_id)
            except Exception:
                pass

        # Delete investments
        for inv_id in self.created_investment_ids:
            try:
                self.data_manager.delete_investment(inv_id)
            except Exception:
                pass

        # Delete savings accounts
        for sav_id in self.created_savings_ids:
            try:
                self.data_manager.delete_savings_account(sav_id)
            except Exception:
                pass

        # Delete loans
        for loan_id in self.created_loan_ids:
            try:
                self.data_manager.delete_loan(loan_id)
            except Exception:
                pass

        # Delete possessions
        for poss_id in self.created_possession_ids:
            try:
                self.data_manager.delete_possession(poss_id)
            except Exception:
                pass

        # Clear budgets
        try:
            self.data_manager.clear_all_budgets()
        except Exception:
            pass

        # Clear the tracking lists
        self.created_transaction_ids = []
        self.created_investment_ids = []
        self.created_savings_ids = []
        self.created_loan_ids = []
        self.created_possession_ids = []

    def export_dummy_data(self) -> str:
        """Export the current dummy data to a CSV file and return the path."""
        from tkinter import filedialog
        import csv

        # Get save location
        if getattr(sys, 'frozen', False):
            initial_dir = os.path.dirname(sys.executable)
        else:
            initial_dir = os.getcwd()

        filepath = os.path.join(initial_dir, "tutorial_sample_data.csv")

        try:
            with open(filepath, 'w', newline='', encoding='utf-8') as file:
                # Get all transactions
                tx_df = self.data_manager.get_transactions_df()
                contrib_fields = ['date', 'amount', 'notes']

                def format_date(val):
                    """Format date to YYYY-MM-DD without time"""
                    if pd.notna(val):
                        try:
                            return pd.to_datetime(val).strftime('%Y-%m-%d')
                        except Exception:
                            return val
                    return val

                def format_row(row, fields):
                    """Format a row with proper date formatting"""
                    return {k: (format_date(row.get(k, '')) if k == 'date' else row.get(k, '')) for k in fields}

                # Transactions (Income/Expense only)
                file.write("# SECTION: TRANSACTIONS\n")
                if tx_df is not None and not tx_df.empty:
                    tx_fields = ['date', 'description', 'amount', 'type', 'category']
                    writer = csv.DictWriter(file, fieldnames=tx_fields)
                    writer.writeheader()
                    regular_tx = tx_df[tx_df['type'].isin(['Income', 'Expense'])]
                    for _, tx in regular_tx.iterrows():
                        writer.writerow(format_row(tx, tx_fields))

                # Investments
                file.write("\n# SECTION: INVESTMENTS\n")
                inv_df = self.data_manager.get_investments_df()
                if inv_df is not None and not inv_df.empty:
                    inv_fields = ['name', 'type', 'initial_investment', 'current_value',
                                 'return_rate', 'monthly_contribution', 'acquisition_date', 'notes']
                    writer = csv.DictWriter(file, fieldnames=inv_fields)
                    writer.writeheader()
                    for _, inv in inv_df.iterrows():
                        writer.writerow({k: inv.get(k, '') for k in inv_fields})

                    # Investment contribution history
                    file.write("\n# INVESTMENT_CONTRIBUTIONS\n")
                    writer = csv.DictWriter(file, fieldnames=['asset_name'] + contrib_fields)
                    writer.writeheader()
                    if tx_df is not None and not tx_df.empty:
                        for _, inv in inv_df.iterrows():
                            inv_name = inv.get('name', '')
                            inv_contribs = tx_df[(tx_df['type'] == 'Contribution') &
                                                 (tx_df['category'] == inv_name)]
                            for _, contrib in inv_contribs.iterrows():
                                writer.writerow({
                                    'asset_name': inv_name,
                                    'date': format_date(contrib.get('date', '')),
                                    'amount': contrib.get('amount', ''),
                                    'notes': contrib.get('notes', '')
                                })

                # Savings
                file.write("\n# SECTION: SAVINGS_ACCOUNTS\n")
                sav_df = self.data_manager.get_savings_accounts_df()
                if sav_df is not None and not sav_df.empty:
                    sav_fields = ['name', 'bank', 'balance', 'interest_rate',
                                 'monthly_contribution', 'account_type', 'opened_date', 'notes']
                    writer = csv.DictWriter(file, fieldnames=sav_fields)
                    writer.writeheader()
                    for _, sav in sav_df.iterrows():
                        writer.writerow({k: sav.get(k, '') for k in sav_fields})

                    # Savings deposit history
                    file.write("\n# SAVINGS_DEPOSITS\n")
                    writer = csv.DictWriter(file, fieldnames=['asset_name'] + contrib_fields)
                    writer.writeheader()
                    if tx_df is not None and not tx_df.empty:
                        for _, sav in sav_df.iterrows():
                            sav_name = sav.get('name', '')
                            sav_deposits = tx_df[(tx_df['type'] == 'Contribution') &
                                                 (tx_df['category'] == sav_name)]
                            for _, deposit in sav_deposits.iterrows():
                                writer.writerow({
                                    'asset_name': sav_name,
                                    'date': format_date(deposit.get('date', '')),
                                    'amount': deposit.get('amount', ''),
                                    'notes': deposit.get('notes', '')
                                })

                # Loans
                file.write("\n# SECTION: LOANS\n")
                loan_df = self.data_manager.get_loans_df()
                if loan_df is not None and not loan_df.empty:
                    loan_fields = ['name', 'type', 'original_amount', 'remaining_balance',
                                  'interest_rate', 'monthly_payment', 'monthly_contribution',
                                  'origination_date', 'notes']
                    writer = csv.DictWriter(file, fieldnames=loan_fields)
                    writer.writeheader()
                    for _, loan in loan_df.iterrows():
                        writer.writerow({k: loan.get(k, '') for k in loan_fields})

                    # Loan payment history
                    file.write("\n# LOAN_PAYMENTS\n")
                    writer = csv.DictWriter(file, fieldnames=['asset_name'] + contrib_fields)
                    writer.writeheader()
                    if tx_df is not None and not tx_df.empty:
                        for _, loan in loan_df.iterrows():
                            loan_name = loan.get('name', '')
                            loan_payments = tx_df[(tx_df['type'] == 'Contribution') &
                                                  (tx_df['category'] == loan_name)]
                            for _, payment in loan_payments.iterrows():
                                writer.writerow({
                                    'asset_name': loan_name,
                                    'date': format_date(payment.get('date', '')),
                                    'amount': payment.get('amount', ''),
                                    'notes': payment.get('notes', '')
                                })

                # Possessions
                file.write("\n# SECTION: POSSESSIONS\n")
                poss_df = self.data_manager.get_possessions_df()
                if poss_df is not None and not poss_df.empty:
                    poss_fields = ['name', 'category', 'purchase_date', 'purchase_price',
                                  'current_value', 'notes']
                    writer = csv.DictWriter(file, fieldnames=poss_fields)
                    writer.writeheader()
                    for _, poss in poss_df.iterrows():
                        writer.writerow({k: poss.get(k, '') for k in poss_fields})

                # --- CATEGORIES REFERENCE SECTION (ignored on import) ---
                file.write("\n# REFERENCE: CATEGORIES\n")
                file.write("# This section lists allowed categories and subcategories for reference.\n")
                file.write("# It is ignored when importing data.\n\n")

                file.write("# INCOME CATEGORIES:\n")
                for cat in INCOME_CATEGORIES:
                    subcats = INCOME_SUBCATEGORIES.get(cat, [])
                    file.write(f"#   {cat}: {', '.join(subcats)}\n")

                file.write("\n# EXPENSE CATEGORIES:\n")
                for cat in EXPENSE_CATEGORIES:
                    subcats = EXPENSE_SUBCATEGORIES.get(cat, [])
                    file.write(f"#   {cat}: {', '.join(subcats)}\n")

                file.write("\n# CONTRIBUTION CATEGORIES (for Savings/Investment/Loan deposits):\n")
                for cat in CONTRIBUTION_CATEGORIES:
                    subcats = CONTRIBUTION_SUBCATEGORIES.get(cat, [])
                    file.write(f"#   {cat}: {', '.join(subcats)}\n")

            return filepath
        except Exception:
            return None

    def hard_clear_all_data(self):
        """Hard clear ALL data from the database (not just tracked dummy data)."""
        try:
            # Clear all transactions
            tx_df = self.data_manager.get_transactions_df()
            if tx_df is not None and not tx_df.empty:
                for _, tx in tx_df.iterrows():
                    try:
                        self.data_manager.delete_transaction(tx['id'])
                    except Exception:
                        pass

            # Clear all investments
            inv_df = self.data_manager.get_investments_df()
            if inv_df is not None and not inv_df.empty:
                for _, inv in inv_df.iterrows():
                    try:
                        self.data_manager.delete_investment(inv['id'])
                    except Exception:
                        pass

            # Clear all savings accounts
            sav_df = self.data_manager.get_savings_accounts_df()
            if sav_df is not None and not sav_df.empty:
                for _, sav in sav_df.iterrows():
                    try:
                        self.data_manager.delete_savings_account(sav['id'])
                    except Exception:
                        pass

            # Clear all loans
            loan_df = self.data_manager.get_loans_df()
            if loan_df is not None and not loan_df.empty:
                for _, loan in loan_df.iterrows():
                    try:
                        self.data_manager.delete_loan(loan['id'])
                    except Exception:
                        pass

            # Clear all possessions
            poss_df = self.data_manager.get_possessions_df()
            if poss_df is not None and not poss_df.empty:
                for _, poss in poss_df.iterrows():
                    try:
                        self.data_manager.delete_possession(poss['id'])
                    except Exception:
                        pass

            # Clear all budgets
            try:
                self.data_manager.clear_all_budgets()
            except Exception:
                pass

            # Clear the tracking lists
            self.created_transaction_ids = []
            self.created_investment_ids = []
            self.created_savings_ids = []
            self.created_loan_ids = []
            self.created_possession_ids = []

        except Exception:
            pass


class TutorialStep:
    """Represents a single step in the tutorial."""

    def __init__(self, title: str, description: str, tab_index: Optional[int] = None,
                 action: str = None, button_text: str = "Next",
                 section: str = None, interior_tab_index: Optional[int] = None):
        self.title = title
        self.description = description
        self.tab_index = tab_index
        self.action = action  # Special action: "open_budget_dialog", "wait_budget_saved"
        self.button_text = button_text
        self.section = section  # Sidebar section: "Home", "Profile", "Forecast", "Taxes", "Data"
        self.interior_tab_index = interior_tab_index  # For tabs within tabs (e.g., Assets sub-tabs)


class Tutorial:
    """Main tutorial controller."""

    def __init__(self, root: tk.Tk, notebook: ttk.Notebook, data_manager,
                 dashboard=None, on_complete: Callable = None, use_dummy_data: bool = True):
        self.root = root
        self.notebook = notebook
        self.data_manager = data_manager
        self.dashboard = dashboard
        self.on_complete = on_complete
        self.use_dummy_data = use_dummy_data
        self.current_step = 0
        self.dialog = None
        self.dummy_data_manager = DummyDataManager(data_manager)
        self.budget_dialog_waiting = False

        # UI elements for reusable dialog
        self.progress_label = None
        self.progress_bar = None
        self.title_label = None
        self.desc_text = None
        self.back_btn = None
        self.next_btn = None

        # Define tutorial steps - navigate through sidebar sections and interior tabs sequentially
        self.steps: List[TutorialStep] = [
            # Welcome - Home Section
            TutorialStep(
                "Welcome to Finance Dashboard!",
                "This tutorial will guide you through the application's features.\n\n"
                "We've loaded sample data so you can see everything in action. "
                "This demo data will be cleared when the tutorial ends.\n\n"
                "Feel free to click around while this tutorial is open!\n\n"
                "Click 'Begin Tour' to start exploring.",
                section="Home",
                tab_index=0,
                button_text="Begin Tour"
            ),
            # Home Section - Home Tab
            TutorialStep(
                "Home Tab",
                "Controls at the top:\n"
                "- 'Net Worth' / 'Transactions' buttons toggle the main chart\n"
                "- 'Quick Range' dropdown filters by preset date ranges\n"
                "- Date pickers for custom date filtering\n"
                "- 'Clear Filters' resets date range to all time\n"
                "- 'Export All to CSV' saves your data\n\n"
                "The main chart shows net worth history or transaction flow.\n"
                "KPI cards display totals for income, expenses, and net worth.\n"
                "The pie chart shows spending breakdown by category.",
                section="Home",
                tab_index=0
            ),
            # Home Section - Budget Tab
            TutorialStep(
                "Budget Tab",
                "Controls at the top:\n"
                "- 'Monthly' / 'Yearly' buttons switch budget view period\n"
                "- 'Set Budget' opens dialog to set category limits\n"
                "- Month/Year selectors filter the displayed period\n\n"
                "The calendar shows color-coded months:\n"
                "  Green = under budget, Yellow = near limit, Red = over budget\n\n"
                "The table compares Budget vs Actual spending per category.\n"
                "The bar chart visualizes budget vs actual amounts.",
                section="Home",
                tab_index=1
            ),
            # Home Section - Timeline Tab
            TutorialStep(
                "Timeline Tab",
                "Controls at the top:\n"
                "- 'Monthly' / 'Yearly' buttons change grouping period\n"
                "- Period selector (month/year dropdowns) filters data\n"
                "- Search box filters transactions by description\n\n"
                "The transaction table shows all entries with:\n"
                "  Color coding: Green = income, Red = expense\n"
                "  Double-click any row to edit that transaction\n\n"
                "The chart displays running balance over time.",
                section="Home",
                tab_index=2
            ),
            # Home Section - Assets Tab - Possessions
            TutorialStep(
                "Assets - Possessions",
                "Buttons at the top:\n"
                "- 'Add Possession' creates a new item\n"
                "- 'Edit Selected' modifies the highlighted row\n"
                "- 'Delete Selected' removes the highlighted item\n\n"
                "The table lists all possessions with purchase/current values.\n"
                "Double-click any row to add a new value entry.\n\n"
                "The dropdown above the chart selects which item to graph.\n"
                "The chart shows value history over time.",
                section="Home",
                tab_index=3,
                interior_tab_index=0
            ),
            # Home Section - Assets Tab - Investments
            TutorialStep(
                "Assets - Investments",
                "Buttons at the top:\n"
                "- 'Add Investment' creates a new account\n"
                "- 'Edit Selected' / 'Delete Selected' for modifications\n\n"
                "The table shows name, type, initial value, current value,\n"
                "return rate, and monthly contribution amount.\n\n"
                "Double-click to record a contribution or value update.\n"
                "The chart displays investment growth over time.\n"
                "Use the dropdown to view individual or all investments.",
                section="Home",
                tab_index=3,
                interior_tab_index=1
            ),
            # Home Section - Assets Tab - Savings
            TutorialStep(
                "Assets - Savings Accounts",
                "Buttons at the top:\n"
                "- 'Add Savings Account' creates a new account\n"
                "- 'Edit Selected' / 'Delete Selected' for modifications\n\n"
                "The table shows bank, balance, interest rate, and contributions.\n"
                "Double-click to record a deposit or balance update.\n\n"
                "The chart displays account balance history.\n"
                "Use the dropdown to filter by specific account.",
                section="Home",
                tab_index=3,
                interior_tab_index=2
            ),
            # Home Section - Assets Tab - Loans
            TutorialStep(
                "Assets - Loans",
                "Buttons at the top:\n"
                "- 'Add Loan' creates a new loan entry\n"
                "- 'Edit Selected' / 'Delete Selected' for modifications\n\n"
                "The table shows original amount, remaining balance,\n"
                "interest rate, and monthly payment.\n\n"
                "Double-click to record a payment or balance update.\n"
                "The chart shows remaining balance decreasing over time.",
                section="Home",
                tab_index=3,
                interior_tab_index=3
            ),
            # Profile Section - Your Profile
            TutorialStep(
                "Profile - Your Profile",
                "Personal Information section:\n"
                "- Name field personalizes tab titles throughout the app\n"
                "- Birthday auto-calculates your current age\n"
                "- State selection affects tax calculations\n\n"
                "Retirement Goals section:\n"
                "- Target Retirement Age for forecast projections\n"
                "- Monthly/Annual Withdrawal targets for retirement sim\n\n"
                "Click 'Save Profile' to store your settings.",
                section="Profile",
                tab_index=0
            ),
            # Profile Section - Categories
            TutorialStep(
                "Profile - Categories",
                "Transaction Type dropdown filters by Income/Expense/Contribution.\n\n"
                "Left panel - Default Categories:\n"
                "- Select a category and click 'Toggle Visibility' to hide/show\n"
                "- Hidden categories won't appear in dropdowns\n"
                "- Select category to see its subcategories below\n\n"
                "Right panel - Custom Categories:\n"
                "- Enter name and click 'Add Category' to create new ones\n"
                "- Select parent category to add subcategories\n"
                "- 'Delete Selected' removes custom categories\n\n"
                "'Restore All Defaults' resets visibility settings.",
                section="Profile",
                tab_index=1
            ),
            # Forecast Section
            TutorialStep(
                "Forecast Tab",
                "Controls at the top:\n"
                "- 'Forecast Years' slider sets projection length (1-50 years)\n"
                "- 'Inflation Rate' adjusts for purchasing power\n"
                "- 'Show Retirement' checkbox enables withdrawal simulation\n\n"
                "The asset table shows each item with:\n"
                "- Editable monthly contribution amounts\n"
                "- Editable expected return/interest rates\n"
                "- Checkbox to include/exclude from forecast\n\n"
                "The chart projects total net worth over time.\n"
                "Hover over the line to see values at any point.",
                section="Forecast",
                tab_index=0
            ),
            # Taxes Section
            TutorialStep(
                "Taxes Tab",
                "Left panel - Input Form:\n"
                "- Year selector with 'Load Year' / 'Remove Year' buttons\n"
                "- Income fields: Gross Salary, Other Income\n"
                "- Filing Status and State dropdowns for tax rates\n"
                "- Pre-tax deductions: 401(k), HSA, IRA contributions\n"
                "- Standard vs Itemized deduction toggle\n"
                "- 'Process Year' calculates and saves the entry\n\n"
                "Right panel - Results:\n"
                "- Tax breakdown table shows federal, state, FICA\n"
                "- Pie chart visualizes tax distribution\n"
                "- Multi-year comparison chart below",
                section="Taxes",
                tab_index=0
            ),
            # Data Section - Input Tab
            TutorialStep(
                "Data - Manage Transactions",
                "Add Transaction section:\n"
                "- Type dropdown: Income, Expense, or Contribution\n"
                "- Category/Subcategory dropdowns filter by type\n"
                "- Amount, Date, Description, and Notes fields\n"
                "- 'Add Transaction' button saves the entry\n\n"
                "Filter controls:\n"
                "- Date range pickers and type filter\n"
                "- 'Apply Filters' updates the table below\n\n"
                "Transaction table:\n"
                "- Double-click any row to edit\n"
                "- Select row and click 'Delete Selected' to remove",
                section="Data",
                tab_index=0
            ),
            # Data Section - Import Tab
            TutorialStep(
                "Data - Import Transactions",
                "Import options:\n"
                "- 'Select CSV File' opens file browser\n"
                "- Column mapping dropdowns match your CSV to app fields\n"
                "- 'Preview Import' shows what will be imported\n"
                "- 'Import Data' processes the file\n\n"
                "Backup/Restore section:\n"
                "- 'Export Backup' saves all data to a file\n"
                "- 'Restore Backup' loads from a previous export\n\n"
                "Click 'View CSV Format' to see the expected format.",
                section="Data",
                tab_index=1,
                action="show_csv_preview",
                button_text="View CSV Format"
            )
        ]

    def start(self):
        """Start the tutorial."""
        # Create dummy data first (only if enabled)
        if self.use_dummy_data:
            self.dummy_data_manager.create_dummy_data()

            # Refresh all tabs to show the dummy data
            if self.dashboard:
                self.dashboard.refresh_all_tabs()

        # Create the dialog once
        self._create_dialog()

        self.current_step = 0
        self._update_dialog_content()

    def _get_responsive_size(self, preferred_width, preferred_height, max_width_pct=0.9, max_height_pct=0.85):
        """Calculate responsive dialog size based on screen dimensions.

        Args:
            preferred_width: Ideal width for the dialog
            preferred_height: Ideal height for the dialog
            max_width_pct: Maximum percentage of screen width to use
            max_height_pct: Maximum percentage of screen height to use

        Returns:
            Tuple of (width, height) that fits the screen
        """
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()

        max_width = int(screen_width * max_width_pct)
        max_height = int(screen_height * max_height_pct)

        width = min(preferred_width, max_width)
        height = min(preferred_height, max_height)

        return width, height

    def _center_dialog(self, dialog, width, height):
        """Center dialog on screen with responsive sizing."""
        dialog.update_idletasks()
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        x = (screen_width - width) // 2
        y = (screen_height - height) // 2
        dialog.geometry(f"{width}x{height}+{x}+{y}")

    def _create_dialog(self):
        """Create the tutorial dialog once (reused for all steps)."""
        self.dialog = tk.Toplevel(self.root)
        self.dialog.title("Tutorial")

        # Keep on top but allow interaction with main window (non-modal)
        self.dialog.attributes('-topmost', True)

        # Set responsive size and center on screen
        preferred_width, preferred_height = 520, 380
        dialog_width, dialog_height = self._get_responsive_size(preferred_width, preferred_height)
        self._center_dialog(self.dialog, dialog_width, dialog_height)
        self.dialog.minsize(320, 280)  # Minimum usable size
        self.dialog.resizable(True, True)  # Allow user to resize

        # Main frame with padding
        main_frame = ttk.Frame(self.dialog, padding=20)
        main_frame.pack(fill='both', expand=True)

        # Progress indicator
        progress_frame = ttk.Frame(main_frame)
        progress_frame.pack(fill='x', pady=(0, 10))

        self.progress_label = ttk.Label(progress_frame, text="", font=("Segoe UI", 9))
        self.progress_label.pack(side='left')

        # Progress bar
        self.progress_bar = ttk.Progressbar(progress_frame, length=200, mode='determinate')
        self.progress_bar.pack(side='right')

        # Title
        self.title_label = ttk.Label(main_frame, text="",
                                    font=("Segoe UI", 14, "bold"),
                                    foreground="#00d4ff")
        self.title_label.pack(fill='x', pady=(0, 15))

        # Description (scrollable if needed)
        desc_frame = ttk.Frame(main_frame)
        desc_frame.pack(fill='both', expand=True, pady=(0, 15))

        self.desc_text = tk.Text(desc_frame, wrap='word', height=10, width=55,
                                font=("Segoe UI", 10), relief='flat',
                                bg='#2b3e50', fg='#e0e1dd',
                                padx=10, pady=10)
        self.desc_text.pack(fill='both', expand=True)

        # Button frame
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill='x', pady=(10, 0))

        # Skip button (left side)
        skip_btn = ttk.Button(button_frame, text="Skip Tutorial",
                             command=self._skip_tutorial)
        skip_btn.pack(side='left')

        # Navigation buttons (right side)
        self.nav_frame = ttk.Frame(button_frame)
        self.nav_frame.pack(side='right')

        # Back button
        self.back_btn = ttk.Button(self.nav_frame, text="Back", command=self._prev_step)

        # Next/Action button
        self.next_btn = ttk.Button(self.nav_frame, text="Next")

        # Handle window close
        self.dialog.protocol("WM_DELETE_WINDOW", self._skip_tutorial)

    def _update_dialog_content(self):
        """Update the dialog content for the current step."""
        if self.current_step >= len(self.steps):
            self._finish_tutorial()
            return

        step = self.steps[self.current_step]

        # Switch to the appropriate sidebar section if specified
        if step.section and self.dashboard:
            try:
                self.dashboard._select_section(step.section)
            except Exception:
                pass

        # Switch to the appropriate tab within the section
        if step.tab_index is not None and self.dashboard:
            try:
                # Get the notebook for the current section
                section = step.section or "Home"
                if section in self.dashboard.section_notebooks:
                    notebook = self.dashboard.section_notebooks[section]
                    notebook.select(step.tab_index)

                # Refresh all tabs
                self.dashboard.refresh_all_tabs()

                # Handle interior tabs (e.g., Assets sub-tabs)
                if step.interior_tab_index is not None:
                    if section == "Home" and step.tab_index == 3:  # Assets tab
                        if hasattr(self.dashboard, 'asset_tab') and hasattr(self.dashboard.asset_tab, 'asset_notebook'):
                            self.dashboard.asset_tab.asset_notebook.select(step.interior_tab_index)

                # Tab-specific configurations
                if section == "Home" and step.tab_index == 2:  # Timeline tab - set to Yearly view
                    if hasattr(self.dashboard, 'timeline_tab'):
                        self.dashboard.timeline_tab.timeline_mode_var.set("Yearly")
                        self.dashboard.timeline_tab._update_timeline_period_selector()

                elif section == "Data" and step.tab_index == 0:  # Input tab - set filter defaults
                    if hasattr(self.dashboard, 'input_tab'):
                        self.dashboard.input_tab._set_filter_defaults()
                        self.dashboard.input_tab.apply_filters()
            except tk.TclError:
                pass

        # Update the root to ensure tab is displayed
        self.root.update_idletasks()

        # Update progress
        self.dialog.title(f"Tutorial - Step {self.current_step + 1} of {len(self.steps)}")
        self.progress_label.config(text=f"Step {self.current_step + 1} of {len(self.steps)}")
        self.progress_bar.config(value=(self.current_step + 1) / len(self.steps) * 100)

        # Update title
        self.title_label.config(text=step.title)

        # Update description
        self.desc_text.config(state='normal')
        self.desc_text.delete('1.0', 'end')
        self.desc_text.insert('1.0', step.description)
        self.desc_text.config(state='disabled')

        # Update navigation buttons
        # Clear and rebuild nav buttons
        self.back_btn.pack_forget()
        self.next_btn.pack_forget()

        if self.current_step > 0:
            self.back_btn.pack(side='left', padx=(0, 5))

        self.next_btn.config(text=step.button_text, command=lambda s=step: self._handle_action(s))
        self.next_btn.pack(side='left')

        # Focus the dialog
        self.dialog.focus_set()

    def _show_step(self):
        """Display the current tutorial step (updates existing dialog)."""
        self._update_dialog_content()

    def _handle_action(self, step: TutorialStep):
        """Handle step action button click."""
        if step.action == "open_budget_dialog":
            # Close tutorial dialog temporarily
            if self.dialog:
                self.dialog.destroy()
                self.dialog = None

            # Open the budget dialog
            if self.dashboard and hasattr(self.dashboard, 'budget_tab'):
                # Set to yearly mode for simpler budget setup
                self.dashboard.budget_tab.period_type_var.set("Yearly")
                self.dashboard.budget_tab._on_period_type_changed()

                # Open the budget dialog
                self.dashboard.budget_tab._open_budget_dialog()

                # Wait for budget dialog to close, then continue
                self._wait_for_budget_dialog()
            else:
                # If no budget tab available, just continue
                self._next_step()
        elif step.action == "show_csv_preview":
            # Show CSV format preview dialog
            self._show_csv_preview_dialog()
        else:
            self._next_step()

    def _show_csv_preview_dialog(self):
        """Show a dialog with CSV format preview and template info."""
        # Close tutorial dialog temporarily
        if self.dialog:
            self.dialog.destroy()
            self.dialog = None

        # Create CSV preview dialog (non-modal)
        preview = tk.Toplevel(self.root)
        preview.title("CSV Format Preview")
        preview.attributes('-topmost', True)

        # Responsive size and center
        preferred_width, preferred_height = 700, 550
        width, height = self._get_responsive_size(preferred_width, preferred_height)
        self._center_dialog(preview, width, height)
        preview.minsize(400, 350)  # Minimum usable size
        preview.resizable(True, True)

        # Main frame
        main_frame = ttk.Frame(preview, padding=15)
        main_frame.pack(fill='both', expand=True)

        # Title
        ttk.Label(main_frame, text="CSV Export/Import Format",
                 font=("Segoe UI", 12, "bold")).pack(anchor='w', pady=(0, 10))

        # Notebook for different sections
        notebook = ttk.Notebook(main_frame)
        notebook.pack(fill='both', expand=True, pady=(0, 10))

        # Generate CSV preview from dummy data
        csv_sections = self._generate_csv_preview()

        for section_name, csv_content in csv_sections.items():
            frame = ttk.Frame(notebook, padding=10)
            notebook.add(frame, text=section_name)

            # Text widget with scrollbar
            text_frame = ttk.Frame(frame)
            text_frame.pack(fill='both', expand=True)

            text = tk.Text(text_frame, wrap='none', font=("Consolas", 9),
                          bg='#1e1e1e', fg='#d4d4d4', height=15)
            text.pack(side='left', fill='both', expand=True)

            scrollbar_y = ttk.Scrollbar(text_frame, orient='vertical', command=text.yview)
            scrollbar_y.pack(side='right', fill='y')
            text.config(yscrollcommand=scrollbar_y.set)

            scrollbar_x = ttk.Scrollbar(frame, orient='horizontal', command=text.xview)
            scrollbar_x.pack(fill='x')
            text.config(xscrollcommand=scrollbar_x.set)

            text.insert('1.0', csv_content)
            text.config(state='disabled')

        # Info label
        info_frame = ttk.Frame(main_frame)
        info_frame.pack(fill='x', pady=(10, 0))

        ttk.Label(info_frame,
                 text="A template.csv file is included in the application folder.\n"
                      "You can fill it out and import it to quickly add your data.",
                 font=("Segoe UI", 9), foreground="#a8dadc").pack(anchor='w')

        # Close button
        def on_close():
            preview.destroy()
            self._next_step()

        ttk.Button(main_frame, text="Continue Tutorial",
                  command=on_close).pack(pady=(10, 0))

        preview.protocol("WM_DELETE_WINDOW", on_close)
        preview.focus_set()

    def _format_aligned_table(self, headers: List[str], rows: List[List[str]]) -> str:
        """Format a table with aligned columns."""
        if not rows:
            return "  |  ".join(headers) + "\n"

        # Calculate max width for each column
        all_rows = [headers] + rows
        col_widths = []
        for col_idx in range(len(headers)):
            max_width = max(len(str(row[col_idx])) for row in all_rows if col_idx < len(row))
            col_widths.append(max_width)

        # Format each row
        lines = []
        for row in all_rows:
            formatted_cols = []
            for col_idx, value in enumerate(row):
                if col_idx < len(col_widths):
                    formatted_cols.append(str(value).ljust(col_widths[col_idx]))
            lines.append("  |  ".join(formatted_cols))

        return "\n".join(lines) + "\n"

    def _generate_csv_preview(self):
        """Generate CSV preview strings from the dummy data with aligned columns."""
        sections = {}

        # Transactions section
        tx_df = self.data_manager.get_transactions_df()
        tx_headers = ['date', 'description', 'amount', 'type', 'category']
        tx_rows = []
        if tx_df is not None and not tx_df.empty:
            for _, tx in tx_df.head(8).iterrows():
                tx_rows.append([
                    str(tx.get('date', '')),
                    str(tx.get('description', ''))[:25],  # Truncate long descriptions
                    f"${tx.get('amount', 0):,.2f}",
                    str(tx.get('type', '')),
                    str(tx.get('category', ''))
                ])
            remaining = len(tx_df) - 8
            if remaining > 0:
                tx_rows.append([f"... ({remaining} more rows)", "", "", "", ""])
        sections['Transactions'] = "# SECTION: TRANSACTIONS\n" + self._format_aligned_table(tx_headers, tx_rows)

        # Investments section
        inv_df = self.data_manager.get_investments_df()
        inv_headers = ['name', 'type', 'current_value', 'return_rate', 'monthly_contrib']
        inv_rows = []
        if inv_df is not None and not inv_df.empty:
            for _, inv in inv_df.iterrows():
                inv_rows.append([
                    str(inv.get('name', '')),
                    str(inv.get('type', '')),
                    f"${inv.get('current_value', 0):,.0f}",
                    f"{inv.get('return_rate', 0):.1f}%",
                    f"${inv.get('monthly_contribution', 0):,.0f}"
                ])
        sections['Investments'] = "# SECTION: INVESTMENTS\n" + self._format_aligned_table(inv_headers, inv_rows)

        # Savings section
        sav_df = self.data_manager.get_savings_accounts_df()
        sav_headers = ['name', 'bank', 'balance', 'interest_rate', 'monthly_contrib']
        sav_rows = []
        if sav_df is not None and not sav_df.empty:
            for _, sav in sav_df.iterrows():
                sav_rows.append([
                    str(sav.get('name', '')),
                    str(sav.get('bank', '')),
                    f"${sav.get('balance', 0):,.0f}",
                    f"{sav.get('interest_rate', 0):.1f}%",
                    f"${sav.get('monthly_contribution', 0):,.0f}"
                ])
        sections['Savings'] = "# SECTION: SAVINGS_ACCOUNTS\n" + self._format_aligned_table(sav_headers, sav_rows)

        # Loans section
        loan_df = self.data_manager.get_loans_df()
        loan_headers = ['name', 'type', 'remaining', 'interest', 'payment']
        loan_rows = []
        if loan_df is not None and not loan_df.empty:
            for _, loan in loan_df.iterrows():
                loan_rows.append([
                    str(loan.get('name', '')),
                    str(loan.get('type', '')),
                    f"${loan.get('remaining_balance', 0):,.0f}",
                    f"{loan.get('interest_rate', 0):.1f}%",
                    f"${loan.get('monthly_payment', 0):,.0f}"
                ])
        sections['Loans'] = "# SECTION: LOANS\n" + self._format_aligned_table(loan_headers, loan_rows)

        # Possessions section
        poss_df = self.data_manager.get_possessions_df()
        poss_headers = ['name', 'category', 'purchase_price', 'current_value']
        poss_rows = []
        if poss_df is not None and not poss_df.empty:
            for _, poss in poss_df.iterrows():
                poss_rows.append([
                    str(poss.get('name', '')),
                    str(poss.get('category', '')),
                    f"${poss.get('purchase_price', 0):,.0f}",
                    f"${poss.get('current_value', 0):,.0f}"
                ])
        sections['Possessions'] = "# SECTION: POSSESSIONS\n" + self._format_aligned_table(poss_headers, poss_rows)

        return sections

    def _wait_for_budget_dialog(self):
        """Wait for the budget dialog to close before continuing."""
        # Check if any toplevel windows are open (besides our dialog)
        def check_dialogs():
            # Look for open toplevel windows
            has_budget_dialog = False
            for widget in self.root.winfo_children():
                if isinstance(widget, tk.Toplevel):
                    try:
                        title = widget.title()
                        if "Budget" in title or "Set" in title:
                            has_budget_dialog = True
                            break
                    except tk.TclError:
                        pass

            if has_budget_dialog:
                # Still waiting, check again in 200ms
                self.root.after(200, check_dialogs)
            else:
                # Budget dialog closed, continue tutorial
                # Refresh to show budgets
                if self.dashboard:
                    self.dashboard.refresh_all_tabs()
                self._next_step()

        # Start checking after a short delay
        self.root.after(500, check_dialogs)

    def _next_step(self):
        """Move to the next step."""
        self.current_step += 1
        if self.current_step > len(self.steps):
            self._finish_tutorial()
        else:
            self._show_step()

    def _prev_step(self):
        """Move to the previous step."""
        if self.current_step > 0:
            self.current_step -= 1
            self._show_step()

    def _skip_tutorial(self):
        """Skip the rest of the tutorial."""
        self._show_completion_dialog(skipped=True)

    def _finish_tutorial(self):
        """Complete the tutorial normally."""
        self._show_completion_dialog(skipped=False)

    def _show_completion_dialog(self, skipped: bool = False):
        """Show the completion dialog with 'don't show again' option."""
        # Close tutorial dialog
        if self.dialog:
            try:
                self.dialog.destroy()
            except tk.TclError:
                pass

        # Return to Home section and first tab
        if self.dashboard:
            try:
                self.dashboard._select_section("Home")
                if "Home" in self.dashboard.section_notebooks:
                    self.dashboard.section_notebooks["Home"].select(0)
            except Exception:
                pass
        else:
            # Fallback for legacy notebook reference
            try:
                self.notebook.select(0)
            except Exception:
                pass

        # Create completion dialog (non-modal)
        completion = tk.Toplevel(self.root)
        completion.title("Tutorial Complete")
        completion.attributes('-topmost', True)

        # Responsive size and center
        preferred_width, preferred_height = 480, 280
        width, height = self._get_responsive_size(preferred_width, preferred_height)
        self._center_dialog(completion, width, height)
        completion.minsize(320, 220)  # Minimum usable size
        completion.resizable(True, True)

        # Content
        frame = ttk.Frame(completion, padding=20)
        frame.pack(fill='both', expand=True)

        # Different messages based on whether dummy data was used
        if self.use_dummy_data:
            if skipped:
                message = "Tutorial skipped.\n\nAll demo data will be cleared.\nYou can explore the application on your own."
            else:
                message = "Tutorial complete!\n\nAll demo data will be cleared.\nYou're ready to start managing your finances."
        else:
            if skipped:
                message = "Tutorial skipped.\n\nYou can explore the application on your own."
            else:
                message = "Tutorial complete!\n\nYou're now familiar with all the features.\nHappy budgeting!"

        ttk.Label(frame, text=message, font=("Segoe UI", 11),
                 justify='center').pack(pady=(0, 15))

        # Export and open file options only if using dummy data
        export_var = tk.BooleanVar(value=False)
        open_file_var = tk.BooleanVar(value=False)

        if self.use_dummy_data:
            export_var.set(True)
            ttk.Checkbutton(frame, text="Export sample data to CSV (for reference)",
                           variable=export_var).pack(pady=(0, 5))

            ttk.Checkbutton(frame, text="Open exported file in default editor",
                           variable=open_file_var).pack(pady=(0, 5))

        # Don't show again checkbox (only show if dummy data was used - first time tutorial)
        dont_show_var = tk.BooleanVar(value=False)
        if self.use_dummy_data:
            dont_show_var.set(True)
            ttk.Checkbutton(frame, text="Don't show this tutorial again",
                           variable=dont_show_var).pack(pady=(0, 15))

        # Status label for export
        status_label = ttk.Label(frame, text="", font=("Segoe UI", 9), foreground="#a8dadc")
        status_label.pack(pady=(0, 10))

        def on_close():
            export_path = None

            # Only handle dummy data cleanup if it was used
            if self.use_dummy_data:
                # Export data if checkbox is checked
                if export_var.get():
                    export_path = self.dummy_data_manager.export_dummy_data()
                    if export_path:
                        status_label.config(text=f"Exported to: {os.path.basename(export_path)}")
                        completion.update()

                # Hard clear ALL data from database
                self.dummy_data_manager.hard_clear_all_data()

                # Open exported file in default editor if requested
                if open_file_var.get() and export_path and os.path.exists(export_path):
                    try:
                        os.startfile(export_path)
                    except Exception:
                        pass  # Silently fail if unable to open

                # Refresh all tabs
                if self.dashboard:
                    self.dashboard.refresh_all_tabs()

                # Save preference
                if dont_show_var.get():
                    settings = load_settings()
                    settings['tutorial_completed'] = True
                    save_settings(settings)

            completion.destroy()

            # Call completion callback
            if self.on_complete:
                self.on_complete()

        ttk.Button(frame, text="Done" if not self.use_dummy_data else "Get Started",
                  command=on_close).pack()

        completion.protocol("WM_DELETE_WINDOW", on_close)
        completion.focus_set()


def run_tutorial_if_needed(root: tk.Tk, notebook: ttk.Notebook,
                          data_manager, dashboard=None, on_complete: Callable = None,
                          force_check: bool = False):
    """Run the tutorial if conditions are met.

    Args:
        root: The main Tkinter root window
        notebook: The main notebook widget containing tabs
        data_manager: The DataManager instance
        dashboard: The FinanceDashboard instance (for tab access)
        on_complete: Optional callback when tutorial is finished
        force_check: If True, run tutorial even in development mode (for testing)
    """
    # Check for environment variable to force tutorial (for testing)
    if os.environ.get('FINANCE_DASHBOARD_TUTORIAL', '').lower() == 'true':
        force_check = True

    if should_show_tutorial(data_manager, force_check=force_check):
        # Delay slightly to ensure UI is fully rendered
        root.after(500, lambda: Tutorial(root, notebook, data_manager, dashboard, on_complete).start())
        return True
    return False


def show_tutorial(root: tk.Tk, notebook: ttk.Notebook, data_manager,
                  dashboard=None, on_complete: Callable = None):
    """Show the tutorial on demand (without dummy data if database has data).

    Args:
        root: The main Tkinter root window
        notebook: The main notebook widget containing tabs
        data_manager: The DataManager instance
        dashboard: The FinanceDashboard instance (for tab access)
        on_complete: Optional callback when tutorial is finished
    """
    # Check if there's existing data in the database
    has_data = False
    try:
        tx_df = data_manager.get_transactions_df()
        inv_df = data_manager.get_investments_df()
        sav_df = data_manager.get_savings_accounts_df()
        loans_df = data_manager.get_loans_df()
        poss_df = data_manager.get_possessions_df()

        has_data = (not tx_df.empty or not inv_df.empty or not sav_df.empty or
                   not loans_df.empty or not poss_df.empty)
    except Exception:
        pass

    # If there's existing data, run tutorial without dummy data
    use_dummy_data = not has_data

    Tutorial(root, notebook, data_manager, dashboard, on_complete, use_dummy_data).start()
