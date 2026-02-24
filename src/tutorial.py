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


def should_show_tutorial(data_manager) -> bool:
    """Check if tutorial should be shown.

    Returns True if:
    - Running as frozen executable
    - User hasn't disabled the tutorial
    - Database has no data (first time user)
    """
    # Only show in frozen (exe) mode
    if not getattr(sys, 'frozen', False):
        return False

    # Check if user has disabled the tutorial
    settings = load_settings()
    if settings.get('tutorial_completed', False):
        return False

    # Check if database has any data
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
        return False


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

        # Create sample transactions (last 3 months)
        transactions = [
            # Income
            {"description": "Monthly Salary", "amount": 5000, "type": "Income",
             "category": "Salary", "days_ago": 5},
            {"description": "Monthly Salary", "amount": 5000, "type": "Income",
             "category": "Salary", "days_ago": 35},
            {"description": "Freelance Work", "amount": 800, "type": "Income",
             "category": "Side Income", "days_ago": 15},
            # Expenses
            {"description": "Rent Payment", "amount": 1500, "type": "Expense",
             "category": "Housing", "days_ago": 3},
            {"description": "Grocery Shopping", "amount": 320, "type": "Expense",
             "category": "Food", "days_ago": 2},
            {"description": "Electric Bill", "amount": 120, "type": "Expense",
             "category": "Utilities", "days_ago": 7},
            {"description": "Gas Station", "amount": 55, "type": "Expense",
             "category": "Transportation", "days_ago": 4},
            {"description": "Netflix Subscription", "amount": 15.99, "type": "Expense",
             "category": "Entertainment", "days_ago": 10},
            {"description": "Restaurant Dinner", "amount": 85, "type": "Expense",
             "category": "Food", "days_ago": 6},
            {"description": "Internet Bill", "amount": 79.99, "type": "Expense",
             "category": "Utilities", "days_ago": 12},
            {"description": "Clothing Purchase", "amount": 150, "type": "Expense",
             "category": "Shopping", "days_ago": 20},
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
            notes="Demo retirement account",
            monthly_contribution=500
        )
        if inv_id:
            self.created_investment_ids.append(inv_id)

        # Create sample savings account
        sav_id = self.data_manager.add_savings_account(
            name="Emergency Fund",
            bank="Demo Bank",
            balance=8000,
            interest_rate=4.5,
            account_type="High-Yield Savings",
            opened_date=(today - timedelta(days=180)).strftime("%Y-%m-%d"),
            notes="Demo emergency fund",
            monthly_contribution=200
        )
        if sav_id:
            self.created_savings_ids.append(sav_id)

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


class TutorialStep:
    """Represents a single step in the tutorial."""

    def __init__(self, title: str, description: str, tab_index: Optional[int] = None,
                 action: str = None, button_text: str = "Next"):
        self.title = title
        self.description = description
        self.tab_index = tab_index
        self.action = action  # Special action: "open_budget_dialog", "wait_budget_saved"
        self.button_text = button_text


class Tutorial:
    """Main tutorial controller."""

    def __init__(self, root: tk.Tk, notebook: ttk.Notebook, data_manager,
                 dashboard=None, on_complete: Callable = None):
        self.root = root
        self.notebook = notebook
        self.data_manager = data_manager
        self.dashboard = dashboard
        self.on_complete = on_complete
        self.current_step = 0
        self.dialog = None
        self.dummy_data_manager = DummyDataManager(data_manager)
        self.budget_dialog_waiting = False

        # Define tutorial steps
        self.steps: List[TutorialStep] = [
            TutorialStep(
                "Welcome to Finance Dashboard!",
                "This tutorial will guide you through the main features of the application "
                "and help you get started.\n\n"
                "We've created some sample data so you can see how everything works. "
                "This demo data will be cleared when the tutorial ends.\n\n"
                "Click 'Begin Tour' to start exploring!",
                tab_index=0,
                button_text="Begin Tour"
            ),
            TutorialStep(
                "Home Tab - Your Financial Overview",
                "The Home tab shows your complete financial picture at a glance:\n\n"
                "- Net Worth: Your total assets minus liabilities\n"
                "- Monthly Cash Flow: Income vs expenses this month\n"
                "- Asset Allocation: How your money is distributed\n"
                "- Recent Transactions: Quick view of recent activity\n\n"
                "Notice the sample data displayed - this is demo data for the tutorial.",
                tab_index=0
            ),
            TutorialStep(
                "Budget Tab - Set Your First Budget",
                "The Budget tab helps you manage your monthly spending.\n\n"
                "Let's set up a budget now! When you click 'Set Budget', "
                "the budget configuration dialog will open.\n\n"
                "Try entering some budget amounts for different categories. "
                "For example:\n"
                "- Food: $500\n"
                "- Entertainment: $200\n"
                "- Transportation: $300\n\n"
                "After you save your budget, the tutorial will continue.",
                tab_index=1,
                action="open_budget_dialog",
                button_text="Set Budget"
            ),
            TutorialStep(
                "Budget Tracking",
                "Excellent! Your budget is now set up.\n\n"
                "Notice how the Budget tab shows:\n"
                "- Color-coded months (green = on track, yellow = warning, red = over budget)\n"
                "- Budget vs Actual comparison table\n"
                "- Visual chart of your spending\n\n"
                "You can switch between Monthly and Yearly views using the buttons at the top.",
                tab_index=1
            ),
            TutorialStep(
                "Timeline Tab - Transaction History",
                "The Timeline tab shows all your transactions in chronological order.\n\n"
                "You can see the sample transactions we created:\n"
                "- Filter by date range using the controls\n"
                "- Search for specific transactions\n"
                "- View running balance over time\n\n"
                "Each transaction is color-coded by type (income = green, expense = red).",
                tab_index=2
            ),
            TutorialStep(
                "Assets Tab - Manage Your Wealth",
                "The Assets tab tracks all your financial assets:\n\n"
                "- Investments: Retirement accounts, stocks, bonds\n"
                "- Savings: Bank accounts, emergency funds\n"
                "- Loans: Debts you're paying off\n"
                "- Possessions: Vehicles, property, valuables\n\n"
                "Click on any item to see its value history chart. "
                "You can edit items by double-clicking them.",
                tab_index=3
            ),
            TutorialStep(
                "Forecast Tab - Plan Your Future",
                "The Forecast tab projects your financial future:\n\n"
                "- Set monthly contributions for each asset\n"
                "- Adjust expected interest/return rates\n"
                "- Account for inflation\n"
                "- Enable retirement simulation to see withdrawal scenarios\n\n"
                "Hover over the chart to see detailed projections at any point in time.",
                tab_index=4
            ),
            TutorialStep(
                "Input Tab - Add Transactions",
                "The Input tab is where you record your financial activity:\n\n"
                "- Add income (salary, freelance, etc.)\n"
                "- Record expenses with categories\n"
                "- View and edit recent transactions\n"
                "- Create custom categories\n\n"
                "Regular data entry keeps your dashboard accurate and useful.",
                tab_index=5
            ),
            TutorialStep(
                "Import Tab - Bulk Data Import",
                "The Import tab helps you bring in data from other sources:\n\n"
                "- Import from CSV files (bank exports, spreadsheets)\n"
                "- Restore from backup files\n"
                "- Map columns to the correct fields\n"
                "- Handle duplicates automatically\n\n"
                "Great for migrating from other apps or spreadsheets!",
                tab_index=6
            ),
            TutorialStep(
                "You're Ready to Start!",
                "Congratulations! You've completed the tutorial.\n\n"
                "Quick tips for getting started:\n"
                "1. Add your real bank accounts in the Assets tab\n"
                "2. Enter your actual transactions in the Input tab\n"
                "3. Set realistic budgets in the Budget tab\n"
                "4. Check the Forecast tab to plan your financial future\n\n"
                "The demo data will be cleared when you click 'Finish'.\n"
                "You'll start fresh with your own data!",
                tab_index=0,
                button_text="Finish"
            )
        ]

    def start(self):
        """Start the tutorial."""
        # Create dummy data first
        self.dummy_data_manager.create_dummy_data()

        # Refresh all tabs to show the dummy data
        if self.dashboard:
            self.dashboard.refresh_all_tabs()

        self.current_step = 0
        self._show_step()

    def _center_dialog(self, dialog, width, height):
        """Center dialog on screen."""
        dialog.update_idletasks()
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        x = (screen_width - width) // 2
        y = (screen_height - height) // 2
        dialog.geometry(f"{width}x{height}+{x}+{y}")

    def _show_step(self):
        """Display the current tutorial step."""
        if self.current_step >= len(self.steps):
            self._finish_tutorial()
            return

        step = self.steps[self.current_step]

        # Switch to the appropriate tab if specified
        if step.tab_index is not None:
            try:
                self.notebook.select(step.tab_index)
                # Refresh the tab
                if self.dashboard:
                    self.dashboard.refresh_all_tabs()
            except tk.TclError:
                pass

        # Update the root to ensure tab is displayed
        self.root.update_idletasks()

        # Create or update the tutorial dialog
        self._show_dialog(step)

    def _show_dialog(self, step: TutorialStep):
        """Show the tutorial dialog for a step."""
        # Destroy existing dialog
        if self.dialog:
            try:
                self.dialog.destroy()
            except tk.TclError:
                pass

        # Create new dialog
        self.dialog = tk.Toplevel(self.root)
        self.dialog.title(f"Tutorial - Step {self.current_step + 1} of {len(self.steps)}")
        self.dialog.transient(self.root)

        # Make it modal and always on top
        self.dialog.attributes('-topmost', True)

        # Set size and center on screen
        dialog_width = 520
        dialog_height = 380
        self._center_dialog(self.dialog, dialog_width, dialog_height)
        self.dialog.resizable(False, False)

        # Grab focus after positioning
        self.dialog.grab_set()

        # Main frame with padding
        main_frame = ttk.Frame(self.dialog, padding=20)
        main_frame.pack(fill='both', expand=True)

        # Progress indicator
        progress_frame = ttk.Frame(main_frame)
        progress_frame.pack(fill='x', pady=(0, 10))

        progress_text = f"Step {self.current_step + 1} of {len(self.steps)}"
        ttk.Label(progress_frame, text=progress_text,
                 font=("Segoe UI", 9)).pack(side='left')

        # Progress bar
        progress = ttk.Progressbar(progress_frame, length=200, mode='determinate',
                                  value=(self.current_step + 1) / len(self.steps) * 100)
        progress.pack(side='right')

        # Title
        title_label = ttk.Label(main_frame, text=step.title,
                               font=("Segoe UI", 14, "bold"),
                               foreground="#00d4ff")
        title_label.pack(fill='x', pady=(0, 15))

        # Description (scrollable if needed)
        desc_frame = ttk.Frame(main_frame)
        desc_frame.pack(fill='both', expand=True, pady=(0, 15))

        desc_text = tk.Text(desc_frame, wrap='word', height=10, width=55,
                           font=("Segoe UI", 10), relief='flat',
                           bg='#2b3e50', fg='#e0e1dd',
                           padx=10, pady=10)
        desc_text.insert('1.0', step.description)
        desc_text.config(state='disabled')
        desc_text.pack(fill='both', expand=True)

        # Button frame
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill='x', pady=(10, 0))

        # Skip button (left side)
        skip_btn = ttk.Button(button_frame, text="Skip Tutorial",
                             command=self._skip_tutorial)
        skip_btn.pack(side='left')

        # Navigation buttons (right side)
        nav_frame = ttk.Frame(button_frame)
        nav_frame.pack(side='right')

        # Back button (not on first step)
        if self.current_step > 0:
            back_btn = ttk.Button(nav_frame, text="Back",
                                 command=self._prev_step)
            back_btn.pack(side='left', padx=(0, 5))

        # Next/Action button
        is_last = self.current_step == len(self.steps) - 1
        next_btn = ttk.Button(nav_frame, text=step.button_text,
                             command=lambda: self._handle_action(step))
        next_btn.pack(side='left')

        # Handle window close
        self.dialog.protocol("WM_DELETE_WINDOW", self._skip_tutorial)

        # Focus the dialog
        self.dialog.focus_set()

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
        else:
            self._next_step()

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
        if self.current_step >= len(self.steps):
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

        # Create completion dialog
        completion = tk.Toplevel(self.root)
        completion.title("Tutorial Complete")
        completion.transient(self.root)
        completion.attributes('-topmost', True)

        # Size and center
        width = 420
        height = 220
        self._center_dialog(completion, width, height)
        completion.resizable(False, False)
        completion.grab_set()

        # Content
        frame = ttk.Frame(completion, padding=20)
        frame.pack(fill='both', expand=True)

        if skipped:
            message = "Tutorial skipped.\n\nThe demo data has been cleared.\nYou can explore the application on your own."
        else:
            message = "Tutorial complete!\n\nThe demo data has been cleared.\nYou're ready to start managing your finances."

        ttk.Label(frame, text=message, font=("Segoe UI", 11),
                 justify='center').pack(pady=(0, 20))

        # Don't show again checkbox
        dont_show_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(frame, text="Don't show this tutorial again",
                       variable=dont_show_var).pack(pady=(0, 20))

        def on_close():
            # Clear dummy data
            self.dummy_data_manager.clear_dummy_data()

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

        ttk.Button(frame, text="Get Started",
                  command=on_close).pack()

        completion.protocol("WM_DELETE_WINDOW", on_close)
        completion.focus_set()


def run_tutorial_if_needed(root: tk.Tk, notebook: ttk.Notebook,
                          data_manager, dashboard=None, on_complete: Callable = None):
    """Run the tutorial if conditions are met.

    Args:
        root: The main Tkinter root window
        notebook: The main notebook widget containing tabs
        data_manager: The DataManager instance
        dashboard: The FinanceDashboard instance (for tab access)
        on_complete: Optional callback when tutorial is finished
    """
    if should_show_tutorial(data_manager):
        # Delay slightly to ensure UI is fully rendered
        root.after(500, lambda: Tutorial(root, notebook, data_manager, dashboard, on_complete).start())
        return True
    return False
