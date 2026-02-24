"""
Tutorial Module - First-time User Onboarding
Provides an interactive tutorial for new users when running as a frozen executable.
"""

import tkinter as tk
from tkinter import ttk
import json
import os
import sys
from typing import Callable, List, Dict, Optional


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


class TutorialOverlay:
    """Creates an overlay highlight effect for tutorial steps."""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.overlay_windows = []

    def highlight_widget(self, widget: tk.Widget, padding: int = 5):
        """Create a highlight border around a widget."""
        self.clear_highlights()

        # Get widget position relative to root
        widget.update_idletasks()
        x = widget.winfo_rootx()
        y = widget.winfo_rooty()
        width = widget.winfo_width()
        height = widget.winfo_height()

        # Create highlight border (4 thin windows forming a rectangle)
        border_width = 3
        border_color = "#00d4ff"  # Cyan highlight

        # Top border
        top = tk.Toplevel(self.root)
        top.overrideredirect(True)
        top.attributes('-topmost', True)
        top.configure(bg=border_color)
        top.geometry(f"{width + 2*padding}x{border_width}+{x - padding}+{y - padding}")
        self.overlay_windows.append(top)

        # Bottom border
        bottom = tk.Toplevel(self.root)
        bottom.overrideredirect(True)
        bottom.attributes('-topmost', True)
        bottom.configure(bg=border_color)
        bottom.geometry(f"{width + 2*padding}x{border_width}+{x - padding}+{y + height + padding - border_width}")
        self.overlay_windows.append(bottom)

        # Left border
        left = tk.Toplevel(self.root)
        left.overrideredirect(True)
        left.attributes('-topmost', True)
        left.configure(bg=border_color)
        left.geometry(f"{border_width}x{height + 2*padding}+{x - padding}+{y - padding}")
        self.overlay_windows.append(left)

        # Right border
        right = tk.Toplevel(self.root)
        right.overrideredirect(True)
        right.attributes('-topmost', True)
        right.configure(bg=border_color)
        right.geometry(f"{border_width}x{height + 2*padding}+{x + width + padding - border_width}+{y - padding}")
        self.overlay_windows.append(right)

    def clear_highlights(self):
        """Remove all highlight overlays."""
        for window in self.overlay_windows:
            try:
                window.destroy()
            except tk.TclError:
                pass
        self.overlay_windows = []


class TutorialStep:
    """Represents a single step in the tutorial."""

    def __init__(self, title: str, description: str, tab_index: Optional[int] = None,
                 highlight_widget: Optional[str] = None):
        self.title = title
        self.description = description
        self.tab_index = tab_index  # Which tab to show (0-indexed)
        self.highlight_widget = highlight_widget  # Widget path to highlight


class Tutorial:
    """Main tutorial controller."""

    def __init__(self, root: tk.Tk, notebook: ttk.Notebook, on_complete: Callable = None):
        self.root = root
        self.notebook = notebook
        self.on_complete = on_complete
        self.overlay = TutorialOverlay(root)
        self.current_step = 0
        self.dialog = None

        # Define tutorial steps
        self.steps: List[TutorialStep] = [
            TutorialStep(
                "Welcome to Finance Dashboard!",
                "This tutorial will guide you through the main features of the application.\n\n"
                "Finance Dashboard helps you track your income, expenses, investments, "
                "and plan for your financial future.\n\n"
                "Click 'Next' to continue or 'Skip' to exit the tutorial.",
                tab_index=0
            ),
            TutorialStep(
                "Home Tab - Your Financial Overview",
                "The Home tab provides a summary of your financial health:\n\n"
                "- Net Worth: Total assets minus liabilities\n"
                "- Monthly Cash Flow: Income vs expenses\n"
                "- Asset Allocation: How your money is distributed\n"
                "- Recent Transactions: Quick view of recent activity\n\n"
                "You can also export your data as a backup from here.",
                tab_index=0
            ),
            TutorialStep(
                "Budget Tab - Track Your Spending",
                "The Budget tab helps you manage your monthly finances:\n\n"
                "- Set budget limits for different categories\n"
                "- Track spending against your budgets\n"
                "- View spending trends over time\n"
                "- Identify areas where you can save money",
                tab_index=1
            ),
            TutorialStep(
                "Timeline Tab - Transaction History",
                "The Timeline tab shows all your transactions:\n\n"
                "- View transactions by date range\n"
                "- Filter by category or type\n"
                "- Search for specific transactions\n"
                "- See running balance over time",
                tab_index=2
            ),
            TutorialStep(
                "Assets Tab - Manage Your Wealth",
                "The Assets tab tracks your investments and possessions:\n\n"
                "- Investments: Stocks, bonds, retirement accounts\n"
                "- Savings: Bank accounts, emergency funds\n"
                "- Loans: Track debts and payment progress\n"
                "- Possessions: Cars, property, valuables\n\n"
                "Each asset shows historical value charts.",
                tab_index=3
            ),
            TutorialStep(
                "Forecast Tab - Plan Your Future",
                "The Forecast tab projects your financial future:\n\n"
                "- Set monthly contributions for each asset\n"
                "- Adjust expected interest/return rates\n"
                "- Account for inflation\n"
                "- Simulate retirement scenarios\n"
                "- See when you'll reach financial goals",
                tab_index=4
            ),
            TutorialStep(
                "Input Tab - Add Transactions",
                "The Input tab is where you add new data:\n\n"
                "- Record income and expenses\n"
                "- Categorize transactions\n"
                "- Add recurring transactions\n"
                "- Create custom categories\n\n"
                "Regular data entry keeps your dashboard accurate.",
                tab_index=5
            ),
            TutorialStep(
                "Import Tab - Bulk Data Import",
                "The Import tab lets you import data in bulk:\n\n"
                "- Import from CSV files\n"
                "- Restore from backups\n"
                "- Map columns to the correct fields\n"
                "- Handle duplicates automatically\n\n"
                "Great for migrating from spreadsheets!",
                tab_index=6
            ),
            TutorialStep(
                "You're Ready to Start!",
                "Congratulations! You now know the basics of Finance Dashboard.\n\n"
                "Tips for getting started:\n"
                "1. Add your bank accounts in the Assets tab\n"
                "2. Enter recent transactions in the Input tab\n"
                "3. Set up a budget in the Budget tab\n"
                "4. Check the Forecast tab to plan ahead\n\n"
                "Click 'Finish' to begin using the application!",
                tab_index=0
            )
        ]

    def start(self):
        """Start the tutorial."""
        self.current_step = 0
        self._show_step()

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
        self.dialog.grab_set()

        # Make it modal and always on top
        self.dialog.attributes('-topmost', True)

        # Set size and position
        dialog_width = 500
        dialog_height = 350

        # Position in center-right of screen
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        x = screen_width - dialog_width - 50
        y = (screen_height - dialog_height) // 2

        self.dialog.geometry(f"{dialog_width}x{dialog_height}+{x}+{y}")
        self.dialog.resizable(False, False)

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
        progress = ttk.Progressbar(progress_frame, length=150, mode='determinate',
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

        desc_text = tk.Text(desc_frame, wrap='word', height=10, width=50,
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

        # Next/Finish button
        is_last = self.current_step == len(self.steps) - 1
        next_text = "Finish" if is_last else "Next"
        next_btn = ttk.Button(nav_frame, text=next_text,
                             command=self._next_step,
                             style='Accent.TButton' if is_last else 'TButton')
        next_btn.pack(side='left')

        # Handle window close
        self.dialog.protocol("WM_DELETE_WINDOW", self._skip_tutorial)

        # Focus the dialog
        self.dialog.focus_set()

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

        # Clear any highlights
        self.overlay.clear_highlights()

        # Create completion dialog
        completion = tk.Toplevel(self.root)
        completion.title("Tutorial Complete")
        completion.transient(self.root)
        completion.grab_set()
        completion.attributes('-topmost', True)

        # Size and center
        width = 400
        height = 200
        x = (self.root.winfo_screenwidth() - width) // 2
        y = (self.root.winfo_screenheight() - height) // 2
        completion.geometry(f"{width}x{height}+{x}+{y}")
        completion.resizable(False, False)

        # Content
        frame = ttk.Frame(completion, padding=20)
        frame.pack(fill='both', expand=True)

        if skipped:
            message = "Tutorial skipped.\n\nYou can explore the application on your own."
        else:
            message = "Tutorial complete!\n\nYou're ready to start managing your finances."

        ttk.Label(frame, text=message, font=("Segoe UI", 11),
                 justify='center').pack(pady=(0, 20))

        # Don't show again checkbox
        dont_show_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(frame, text="Don't show this tutorial again",
                       variable=dont_show_var).pack(pady=(0, 20))

        def on_close():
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
                          data_manager, on_complete: Callable = None):
    """Run the tutorial if conditions are met.

    Args:
        root: The main Tkinter root window
        notebook: The main notebook widget containing tabs
        data_manager: The DataManager instance
        on_complete: Optional callback when tutorial is finished
    """
    if should_show_tutorial(data_manager):
        # Delay slightly to ensure UI is fully rendered
        root.after(500, lambda: Tutorial(root, notebook, on_complete).start())
        return True
    return False
