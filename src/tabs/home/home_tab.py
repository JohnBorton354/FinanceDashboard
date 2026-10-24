"""
Home Tab - Dashboard with charts and KPIs
"""

import tkinter as tk
from tkinter import ttk, filedialog
from ttkbootstrap.widgets import DateEntry
import matplotlib.pyplot as plt
import csv
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.ticker import FuncFormatter
import pandas as pd
from datetime import datetime
from typing import Callable
from Logger import *
from utils import show_info, show_error, ask_yes_no, bind_date_autoformat
from constants import (INCOME_CATEGORIES, EXPENSE_CATEGORIES, CONTRIBUTION_CATEGORIES,
                       INCOME_SUBCATEGORIES, EXPENSE_SUBCATEGORIES, CONTRIBUTION_SUBCATEGORIES)
from scaling import (ScalingManager, FontSizes, get_scaled_font, get_scaled_dimension)
from stock_cache import rate_limited_ticker


class HomeTab:
    def __init__(self, notebook, transaction_manager, refresh_callback: Callable,
                 tutorial_callback: Callable = None, skip_initial_refresh: bool = False):
        self.initialized = False
        self.notebook = notebook
        self.transaction_manager = transaction_manager
        self.refresh_callback = refresh_callback
        self.tutorial_callback = tutorial_callback
        self.logger = Logger.get_instance()
        self.logger.debug("Entered")

        # Main frame
        self.frame = ttk.Frame(self.notebook)
        self.notebook.add(self.frame, text="Home")

        # Filter date entries (initialized in _create_controls)
        self.filter_date_start = None
        self.filter_date_end = None
        self._filters_initialized = False

        # Portfolio selection state
        self._portfolio_toggles = {}  # {portfolio_id: BooleanVar}
        self._portfolio_colors = {}  # {portfolio_id: color}
        self._portfolio_lines = {}  # {portfolio_id: line_data for tooltip}

        self._create_controls()

        # Layout
        self._create_layout()

        if not skip_initial_refresh:
            self.update_dashboard()
        self.initialized = True

    # ---------------- CONTROLS ---------------- #
    def _create_controls(self):
        self.logger.debug("Entered")
        ctrl_frame = ttk.Frame(self.frame)
        ctrl_frame.pack(fill="x", padx=10, pady=5)

        # Chart type toggle buttons
        self.chart_type_var = tk.StringVar(value="Net Worth")
        toggle_frame = ttk.Frame(ctrl_frame)
        toggle_frame.pack(side=tk.LEFT, padx=(0, 20))

        btn_width = max(12, int(14 * ScalingManager.get_scale_factor()))
        self.btn_net_worth = tk.Button(
            toggle_frame, text="Net Worth", font=get_scaled_font("Arial", FontSizes.MEDIUM, "bold"),
            width=btn_width, height=1, relief=tk.RAISED, cursor="hand2",
            command=lambda: self._select_chart_type("Net Worth")
        )
        self.btn_net_worth.pack(side=tk.LEFT, padx=(0, 2))

        self.btn_transactions = tk.Button(
            toggle_frame, text="Transactions", font=get_scaled_font("Arial", FontSizes.MEDIUM, "bold"),
            width=btn_width, height=1, relief=tk.RAISED, cursor="hand2",
            command=lambda: self._select_chart_type("Transactions")
        )
        self.btn_transactions.pack(side=tk.LEFT, padx=(0, 2))

        self.btn_portfolios = tk.Button(
            toggle_frame, text="Portfolios", font=get_scaled_font("Arial", FontSizes.MEDIUM, "bold"),
            width=btn_width, height=1, relief=tk.RAISED, cursor="hand2",
            command=lambda: self._select_chart_type("Portfolios")
        )
        self.btn_portfolios.pack(side=tk.LEFT)

        # Set initial button states
        self._update_toggle_buttons()

        # Quick date range dropdown
        ttk.Label(ctrl_frame, text="Quick Range:").pack(side=tk.LEFT, padx=(0, 5))
        self.quick_range_var = tk.StringVar(value="All Time")
        options = ["All Time", "Last 30 Days", "Last 90 Days", "Last 6 Months", "Last Year", "YTD"]
        ttk.OptionMenu(ctrl_frame, self.quick_range_var, options[0], *options,
                      command=self._on_quick_range_selected).pack(side=tk.LEFT, padx=(0, 15))

        ttk.Label(ctrl_frame, text="Date From:").pack(side=tk.LEFT, padx=(0, 5))
        self.filter_date_start = DateEntry(ctrl_frame, width=12, dateformat='%Y-%m-%d')
        self.filter_date_start.pack(side=tk.LEFT, padx=(0, 10))
        self.filter_date_start.bind('<<DateEntrySelected>>', lambda e: self.update_dashboard())
        bind_date_autoformat(self.filter_date_start.entry)

        ttk.Label(ctrl_frame, text="Date To:").pack(side=tk.LEFT, padx=(0, 5))
        self.filter_date_end = DateEntry(ctrl_frame, width=12, dateformat='%Y-%m-%d')
        self.filter_date_end.pack(side=tk.LEFT, padx=(0, 15))
        self.filter_date_end.bind('<<DateEntrySelected>>', lambda e: self.update_dashboard())
        bind_date_autoformat(self.filter_date_end.entry)

        ttk.Button(ctrl_frame, text="Clear Filters", command=self._clear_date_filters).pack(side='left', padx=5)
        ttk.Button(ctrl_frame, text="Clear All Data", command=self.delete_all_data).pack(side='left', padx=5)
        ttk.Button(ctrl_frame, text="Export All to CSV", command=self.export_to_csv).pack(side='left', padx=5)

    def _select_chart_type(self, chart_type):
        """Handle chart type button selection"""
        self.chart_type_var.set(chart_type)
        self._update_toggle_buttons()
        self._update_portfolio_buttons_visibility()
        self.update_dashboard()

    def _update_portfolio_buttons_visibility(self):
        """Show/hide portfolio toggle buttons based on chart type"""
        if self.chart_type_var.get() == "Portfolios":
            self.portfolio_btns_frame.pack(fill="x", pady=(0, 5), before=self.canvas.get_tk_widget().master)
        else:
            self.portfolio_btns_frame.pack_forget()

    def _update_toggle_buttons(self):
        """Update toggle button appearance based on selection"""
        selected = self.chart_type_var.get()
        # Active style: sunken, highlighted background
        # Inactive style: raised, normal background
        buttons = [
            (self.btn_net_worth, "Net Worth"),
            (self.btn_transactions, "Transactions"),
            (self.btn_portfolios, "Portfolios"),
        ]
        for btn, name in buttons:
            if selected == name:
                btn.config(relief=tk.SUNKEN, bg="#4a90d9", fg="white")
            else:
                btn.config(relief=tk.RAISED, bg="#3d3d3d", fg="white")

    def _on_quick_range_selected(self, selection):
        """Set date boxes based on quick range selection"""
        today = datetime.now()
        today_str = today.strftime("%m/%d/%Y")

        # Clear existing dates
        self._clear_date_entry(self.filter_date_start)
        self._clear_date_entry(self.filter_date_end)

        if selection == "All Time":
            # Leave both empty for all data
            pass
        elif selection == "Last 30 Days":
            start = today - pd.DateOffset(days=30)
            self._set_date_entry(self.filter_date_start, start.strftime("%m/%d/%Y"))
            self._set_date_entry(self.filter_date_end, today_str)
        elif selection == "Last 90 Days":
            start = today - pd.DateOffset(days=90)
            self._set_date_entry(self.filter_date_start, start.strftime("%m/%d/%Y"))
            self._set_date_entry(self.filter_date_end, today_str)
        elif selection == "Last 6 Months":
            start = today - pd.DateOffset(months=6)
            self._set_date_entry(self.filter_date_start, start.strftime("%m/%d/%Y"))
            self._set_date_entry(self.filter_date_end, today_str)
        elif selection == "Last Year":
            start = today - pd.DateOffset(years=1)
            self._set_date_entry(self.filter_date_start, start.strftime("%m/%d/%Y"))
            self._set_date_entry(self.filter_date_end, today_str)
        elif selection == "YTD":
            start = datetime(today.year, 1, 1)
            self._set_date_entry(self.filter_date_start, start.strftime("%m/%d/%Y"))
            self._set_date_entry(self.filter_date_end, today_str)

        self.update_dashboard()

    def _clear_date_entry(self, date_entry):
        """Safely clear a DateEntry widget"""
        try:
            if hasattr(date_entry, 'entry'):
                date_entry.entry.delete(0, 'end')
        except Exception:
            pass

    def _set_date_entry(self, date_entry, date_str):
        """Safely set a DateEntry widget value"""
        try:
            if hasattr(date_entry, 'entry'):
                date_entry.entry.delete(0, 'end')
                date_entry.entry.insert(0, date_str)
        except Exception:
            pass

    def _clear_date_filters(self):
        """Reset date filters to the full data range (All Time)"""
        self._clear_date_entry(self.filter_date_start)
        self._clear_date_entry(self.filter_date_end)
        self._filters_initialized = False  # triggers min/max re-population on next update
        self.quick_range_var.set("All Time")
        self.update_dashboard()

    def delete_all_data(self):
        self.logger.debug("Entered")

        if not ask_yes_no(self.frame, "Confirm Delete All Data",
            "This will delete ALL data including:\n\n"
            "• All transactions\n"
            "• All investments\n"
            "• All savings accounts\n"
            "• All loans\n"
            "• All possessions\n"
            "• All budgets\n\n"
            "This cannot be undone. Continue?"):
            return

        self.transaction_manager.delete_all_data()
        self.refresh_callback()


    def export_to_csv(self):
        self.logger.debug("Entered")

        """Export all data with assets at top, related transactions grouped, income/expense at bottom"""
        transactions_df = self.transaction_manager.get_transactions_df()
        investments_df = self.transaction_manager.get_investments_df()
        savings_df = self.transaction_manager.get_savings_accounts_df()
        loans_df = self.transaction_manager.get_loans_df()
        possessions_df = self.transaction_manager.get_possessions_df()

        total_items = (len(transactions_df) + len(investments_df) +
                      len(savings_df) + len(loans_df) + len(possessions_df))

        if total_items == 0:
            show_info(self.frame, "No Data", "There is no data to export.")
            return

        # Ask user for save location
        filename = filedialog.asksaveasfilename(
            title="Export All Data to CSV",
            defaultextension=".csv",
            initialfile=f"finance_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
        )

        if not filename:
            return

        # Separate contribution transactions from income/expense
        contribution_txs = transactions_df[transactions_df['type'] == 'Contribution'] if not transactions_df.empty else None
        other_txs = transactions_df[transactions_df['type'] != 'Contribution'] if not transactions_df.empty else None

        try:
            with open(filename, 'w', newline='', encoding='utf-8') as file:
                tx_fields = ['date', 'type', 'category', 'subcategory', 'amount', 'description']

                def format_date(val):
                    """Format date to YYYY-MM-DD without time"""
                    if pd.notna(val):
                        try:
                            return pd.to_datetime(val).strftime('%Y-%m-%d')
                        except Exception:
                            return val
                    return val

                def format_tx_row(tx, fields):
                    """Format a transaction row with proper date formatting"""
                    return {k: (format_date(tx[k]) if k == 'date' else tx[k]) for k in fields}

                # --- INVESTMENTS SECTION (with related transactions) ---
                file.write("# SECTION: INVESTMENTS\n")
                if not investments_df.empty:
                    inv_fields = ['name', 'type', 'initial_investment', 'current_value',
                                 'return_rate', 'acquisition_date', 'monthly_contribution', 'notes']
                    writer = csv.DictWriter(file, fieldnames=inv_fields)
                    writer.writeheader()

                    for _, inv in investments_df.iterrows():
                        writer.writerow({
                            'name': inv['name'],
                            'type': inv.get('type', ''),
                            'initial_investment': inv.get('initial_investment', 0),
                            'current_value': inv.get('current_value', 0),
                            'return_rate': inv.get('return_rate', 0),
                            'acquisition_date': inv.get('acquisition_date', ''),
                            'monthly_contribution': inv.get('monthly_contribution', 0),
                            'notes': inv.get('notes', '')
                        })

                # Investment-related transactions
                if contribution_txs is not None and not contribution_txs.empty:
                    inv_txs = contribution_txs[contribution_txs['category'] == 'Investment']
                    if not inv_txs.empty:
                        file.write("# TRANSACTIONS: INVESTMENTS\n")
                        writer = csv.DictWriter(file, fieldnames=tx_fields)
                        writer.writeheader()
                        for _, tx in inv_txs.sort_values(by='date').iterrows():
                            writer.writerow(format_tx_row(tx, tx_fields))

                # --- SAVINGS ACCOUNTS SECTION (with related transactions) ---
                file.write("\n# SECTION: SAVINGS_ACCOUNTS\n")
                if not savings_df.empty:
                    sav_fields = ['name', 'bank', 'balance', 'interest_rate',
                                 'account_type', 'opened_date', 'monthly_contribution', 'notes']
                    writer = csv.DictWriter(file, fieldnames=sav_fields)
                    writer.writeheader()

                    for _, sav in savings_df.iterrows():
                        writer.writerow({
                            'name': sav['name'],
                            'bank': sav.get('bank', ''),
                            'balance': sav.get('balance', 0),
                            'interest_rate': sav.get('interest_rate', 0),
                            'account_type': sav.get('account_type', ''),
                            'opened_date': sav.get('opened_date', ''),
                            'monthly_contribution': sav.get('monthly_contribution', 0),
                            'notes': sav.get('notes', '')
                        })

                # Savings-related transactions
                if contribution_txs is not None and not contribution_txs.empty:
                    sav_txs = contribution_txs[contribution_txs['category'] == 'Savings']
                    if not sav_txs.empty:
                        file.write("# TRANSACTIONS: SAVINGS_ACCOUNTS\n")
                        writer = csv.DictWriter(file, fieldnames=tx_fields)
                        writer.writeheader()
                        for _, tx in sav_txs.sort_values(by='date').iterrows():
                            writer.writerow(format_tx_row(tx, tx_fields))

                # --- LOANS SECTION (with related transactions) ---
                file.write("\n# SECTION: LOANS\n")
                if not loans_df.empty:
                    loan_fields = ['name', 'type', 'original_amount', 'remaining_balance',
                                  'interest_rate', 'monthly_payment', 'monthly_contribution', 'origination_date', 'notes']
                    writer = csv.DictWriter(file, fieldnames=loan_fields)
                    writer.writeheader()

                    for _, loan in loans_df.iterrows():
                        writer.writerow({
                            'name': loan['name'],
                            'type': loan.get('type', ''),
                            'original_amount': loan.get('original_amount', 0),
                            'remaining_balance': loan.get('remaining_balance', 0),
                            'interest_rate': loan.get('interest_rate', 0),
                            'monthly_payment': loan.get('monthly_payment', 0),
                            'monthly_contribution': loan.get('monthly_contribution', 0),
                            'origination_date': loan.get('origination_date', ''),
                            'notes': loan.get('notes', '')
                        })

                # Loan-related transactions
                if contribution_txs is not None and not contribution_txs.empty:
                    loan_txs = contribution_txs[contribution_txs['category'] == 'Loan']
                    if not loan_txs.empty:
                        file.write("# TRANSACTIONS: LOANS\n")
                        writer = csv.DictWriter(file, fieldnames=tx_fields)
                        writer.writeheader()
                        for _, tx in loan_txs.sort_values(by='date').iterrows():
                            writer.writerow(format_tx_row(tx, tx_fields))

                # --- POSSESSIONS SECTION ---
                file.write("\n# SECTION: POSSESSIONS\n")
                if not possessions_df.empty:
                    poss_fields = ['name', 'category', 'purchase_date', 'purchase_price',
                                  'current_value', 'notes']
                    writer = csv.DictWriter(file, fieldnames=poss_fields)
                    writer.writeheader()

                    for _, poss in possessions_df.iterrows():
                        writer.writerow({
                            'name': poss['name'],
                            'category': poss.get('category', ''),
                            'purchase_date': poss.get('purchase_date', ''),
                            'purchase_price': poss.get('purchase_price', 0),
                            'current_value': poss.get('current_value', 0),
                            'notes': poss.get('notes', '')
                        })

                # --- INCOME/EXPENSE TRANSACTIONS (at bottom, sorted by date) ---
                file.write("\n# SECTION: TRANSACTIONS\n")
                if other_txs is not None and not other_txs.empty:
                    writer = csv.DictWriter(file, fieldnames=tx_fields)
                    writer.writeheader()

                    sorted_transactions = other_txs.sort_values(by='date')
                    for _, tx in sorted_transactions.iterrows():
                        writer.writerow(format_tx_row(tx, tx_fields))

                # --- CUSTOM CATEGORIES SECTION ---
                custom_categories = self.transaction_manager.get_all_custom_categories_for_export()
                if custom_categories:
                    file.write("\n# SECTION: CUSTOM_CATEGORIES\n")
                    cat_fields = ['transaction_type', 'category', 'subcategory', 'budget_period']
                    writer = csv.DictWriter(file, fieldnames=cat_fields)
                    writer.writeheader()
                    for cat in custom_categories:
                        writer.writerow({
                            'transaction_type': cat.get('transaction_type', ''),
                            'category': cat.get('category', ''),
                            'subcategory': cat.get('subcategory', ''),
                            'budget_period': cat.get('budget_period', 'monthly')
                        })

                # --- HIDDEN CATEGORIES SECTION ---
                hidden_categories = self.transaction_manager.get_all_hidden_categories_for_export()
                if hidden_categories:
                    file.write("\n# SECTION: HIDDEN_CATEGORIES\n")
                    hidden_fields = ['transaction_type', 'category', 'subcategory']
                    writer = csv.DictWriter(file, fieldnames=hidden_fields)
                    writer.writeheader()
                    for cat in hidden_categories:
                        writer.writerow({
                            'transaction_type': cat.get('transaction_type', ''),
                            'category': cat.get('category', ''),
                            'subcategory': cat.get('subcategory', '')
                        })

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

            # Summary message
            contrib_count = len(contribution_txs) if contribution_txs is not None and not contribution_txs.empty else 0
            other_count = len(other_txs) if other_txs is not None and not other_txs.empty else 0
            summary = f"Exported to:\n{filename}\n\n"
            summary += f"Investments: {len(investments_df)}\n"
            summary += f"Savings Accounts: {len(savings_df)}\n"
            summary += f"Loans: {len(loans_df)}\n"
            summary += f"Possessions: {len(possessions_df)}\n"
            summary += f"Contribution Transactions: {contrib_count}\n"
            summary += f"Income/Expense Transactions: {other_count}"
            show_info(self.frame, "Export Successful", summary)

        except Exception as e:
            show_error(self.frame, "Export Error", f"Failed to export data: {str(e)}")
    # ---------------- LAYOUT ---------------- #
    def _create_layout(self):
        self.logger.debug("Entered")

        # Top bar with Show Tutorial button
        if self.tutorial_callback:
            top_bar = ttk.Frame(self.frame)
            top_bar.pack(fill="x", padx=10, pady=(5, 0))
            ttk.Button(top_bar, text="Show Tutorial",
                      command=self.tutorial_callback).pack(side="right")

        # Charts + KPIs frame
        main_frame = ttk.Frame(self.frame)
        main_frame.pack(fill="both", expand=True, padx=10, pady=5)

        # Portfolio toggle buttons frame (hidden by default, shown for Portfolios view)
        self.portfolio_btns_frame = ttk.Frame(main_frame)
        # Will be packed/unpacked dynamically based on chart type

        # Net worth chart
        chart_frame = ttk.Frame(main_frame)
        chart_frame.pack(fill="both", expand=True, side="top")

        self.fig, self.ax_networth = plt.subplots(1, 1, figsize=(12, 5))

        # Dark background
        self.fig.patch.set_facecolor("#1e1e1e")
        self.ax_networth.set_facecolor("#1e1e1e")

        self.canvas = FigureCanvasTkAgg(self.fig, chart_frame)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)

        # Tooltip annotation (hidden by default)
        self.tooltip_annot = self.ax_networth.annotate(
            "", xy=(0, 0), xytext=(10, 10),
            textcoords="offset points",
            bbox=dict(boxstyle="round,pad=0.5", fc="#2e2e2e", ec="white", alpha=0.95),
            fontsize=9, color="white",
            zorder=100  # Ensure tooltip is on top
        )
        self.tooltip_annot.set_visible(False)

        # Store chart data for tooltip (includes breakdown info)
        self.chart_dates = []
        self.chart_values = []
        self.chart_breakdown = []  # Detailed breakdown for each data point

        # Connect motion event for tooltip
        self.canvas.mpl_connect('motion_notify_event', self._on_chart_hover)

        # KPI cards frame
        kpi_frame = ttk.Frame(main_frame)
        kpi_frame.pack(fill="x", pady=10)

        # Top row KPIs - Row 1: Income and Assets
        top_row1_frame = ttk.Frame(kpi_frame)
        top_row1_frame.pack(fill="x", pady=(0, 5))

        self.total_income_label = ttk.Label(
            top_row1_frame,
            text="Total Income: $0.00",
            font=get_scaled_font("Arial", FontSizes.MEDIUM, "bold"),
            foreground="green"
        )
        self.total_income_label.pack(side="left", expand=True, padx=5)

        self.total_assets_label = ttk.Label(
            top_row1_frame,
            text="Total Assets: $0.00",
            font=get_scaled_font("Arial", FontSizes.MEDIUM, "bold"),
            foreground="green"
        )
        self.total_assets_label.pack(side="left", expand=True, padx=5)

        # Top row KPIs - Row 2: Expenses and Liabilities
        top_row2_frame = ttk.Frame(kpi_frame)
        top_row2_frame.pack(fill="x", pady=(0, 5))

        self.total_expense_label = ttk.Label(
            top_row2_frame,
            text="Total Expenses: $0.00",
            font=get_scaled_font("Arial", FontSizes.MEDIUM, "bold"),
            foreground="red"
        )
        self.total_expense_label.pack(side="left", expand=True, padx=5)

        self.total_liabilities_label = ttk.Label(
            top_row2_frame,
            text="Total Liabilities: $0.00",
            font=get_scaled_font("Arial", FontSizes.MEDIUM, "bold"),
            foreground="red"
        )
        self.total_liabilities_label.pack(side="left", expand=True, padx=5)

        # Middle row KPI (Net Worth - prominently displayed)
        middle_kpi_frame = ttk.Frame(kpi_frame)
        middle_kpi_frame.pack(fill="x", pady=5)

        self.net_worth_label = ttk.Label(
            middle_kpi_frame,
            text="Net Worth: $0.00",
            font=get_scaled_font("Arial", FontSizes.XLARGE, "bold"),
            foreground="white"
        )
        self.net_worth_label.pack(side="left", expand=True)

        # Bottom row KPIs (Monthly averages)
        bottom_kpi_frame = ttk.Frame(kpi_frame)
        bottom_kpi_frame.pack(fill="x")

        self.avg_income_label = ttk.Label(
            bottom_kpi_frame,
            text="Avg Monthly Income: $0.00",
            font=get_scaled_font("Arial", FontSizes.NORMAL)
        )
        self.avg_income_label.pack(side="left", expand=True, padx=5)

        self.avg_expense_label = ttk.Label(
            bottom_kpi_frame,
            text="Avg Monthly Expense: $0.00",
            font=get_scaled_font("Arial", FontSizes.NORMAL)
        )
        self.avg_expense_label.pack(side="left", expand=True, padx=5)

        # Budget Status section
        budget_frame = ttk.LabelFrame(main_frame, text="Budget Status", padding=10)
        budget_frame.pack(fill="x", pady=(10, 0))

        # Container for two columns with separator
        budget_columns = ttk.Frame(budget_frame)
        budget_columns.pack(fill="x")

        # Annual budget (left column)
        year_column = ttk.Frame(budget_columns)
        year_column.pack(side="left", expand=True, fill="both")

        ttk.Label(year_column, text="Annual", font=get_scaled_font("Arial", FontSizes.LARGE, "bold")).pack(anchor="w")

        year_header = ttk.Frame(year_column)
        year_header.pack(fill="x", pady=(0, 5))

        self.year_label = ttk.Label(year_header, text="", font=get_scaled_font("Arial", FontSizes.MEDIUM, "bold"))
        self.year_label.pack(side="left", padx=(0, 10))

        self.year_status_label = ttk.Label(year_header, text="No budget set", font=get_scaled_font("Arial", FontSizes.MEDIUM))
        self.year_status_label.pack(side="left", padx=(0, 10))

        self.year_progress = ttk.Progressbar(year_header, length=get_scaled_dimension(120), mode='determinate')
        self.year_progress.pack(side="left", padx=(0, 10))

        self.year_details_label = ttk.Label(year_header, text="", font=get_scaled_font("Arial", FontSizes.NORMAL))
        self.year_details_label.pack(side="left")

        # Annual categories at risk
        self.year_risk_label = ttk.Label(year_column, text="", font=get_scaled_font("Arial", FontSizes.SMALL),
                                         wraplength=get_scaled_dimension(380), justify="left")
        self.year_risk_label.pack(fill="x", anchor="w")

        # Vertical separator
        separator = ttk.Separator(budget_columns, orient="vertical")
        separator.pack(side="left", fill="y", padx=15)

        # Monthly budget (right column)
        month_column = ttk.Frame(budget_columns)
        month_column.pack(side="left", expand=True, fill="both")

        ttk.Label(month_column, text="Monthly", font=get_scaled_font("Arial", FontSizes.LARGE, "bold")).pack(anchor="w")

        month_header = ttk.Frame(month_column)
        month_header.pack(fill="x", pady=(0, 5))

        self.current_month_label = ttk.Label(month_header, text="", font=get_scaled_font("Arial", FontSizes.MEDIUM, "bold"))
        self.current_month_label.pack(side="left", padx=(0, 10))

        self.current_month_status = ttk.Label(month_header, text="No budget set", font=get_scaled_font("Arial", FontSizes.MEDIUM))
        self.current_month_status.pack(side="left", padx=(0, 10))

        self.current_month_progress = ttk.Progressbar(month_header, length=get_scaled_dimension(120), mode='determinate')
        self.current_month_progress.pack(side="left", padx=(0, 10))

        self.current_month_details = ttk.Label(month_header, text="", font=get_scaled_font("Arial", FontSizes.NORMAL))
        self.current_month_details.pack(side="left")

        # Monthly categories at risk
        self.month_risk_label = ttk.Label(month_column, text="", font=get_scaled_font("Arial", FontSizes.SMALL),
                                          wraplength=get_scaled_dimension(380), justify="left")
        self.month_risk_label.pack(fill="x", anchor="w")

        # Tracked Accounts section (pinned savings accounts)
        self.tracked_accounts_frame = ttk.LabelFrame(main_frame, text="Tracked Accounts", padding=10)
        self.tracked_accounts_frame.pack(fill="x", pady=(10, 0))

        # Container for dynamic account widgets
        self.tracked_accounts_container = ttk.Frame(self.tracked_accounts_frame)
        self.tracked_accounts_container.pack(fill="x")

        # Placeholder when no accounts are tracked
        self.no_tracked_accounts_label = ttk.Label(
            self.tracked_accounts_container,
            text="No accounts tracked. Mark accounts as 'Show on Home Tab' in the Savings tab.",
            font=get_scaled_font("Arial", FontSizes.SMALL),
            foreground="gray"
        )
        self.no_tracked_accounts_label.pack(anchor="w")


    # ---------------- DASHBOARD UPDATE ---------------- #
    def update_dashboard(self):
        self.logger.debug("Entered")

        """Update dashboard with improved error handling and performance"""
        df = self.transaction_manager.get_transactions_df()
        if df.empty:
            self._clear_charts()
            self._show_empty_state()
            return

        # On first load, set filter dates to the full data range so all data is visible
        if not self._filters_initialized and not df.empty:
            min_date = df['date'].min()
            max_date = df['date'].max()
            if pd.notna(min_date) and pd.notna(max_date):
                self._set_date_entry(self.filter_date_start, min_date.strftime("%Y-%m-%d"))
                self._set_date_entry(self.filter_date_end, max_date.strftime("%Y-%m-%d"))
            self._filters_initialized = True

        # Apply filter
        df = self._apply_filter(df)
        if df.empty:
            self._clear_charts()
            self._show_empty_state("No transactions match the current filter")
            return

        # --- KPIs ---
        total_income = df[df["type"] == "Income"]["amount"].sum()
        total_expense = df[df["type"] == "Expense"]["amount"].sum()

        # Get asset and liability data
        net_worth_data = self.transaction_manager.get_net_worth()
        total_assets = net_worth_data['total_assets']
        total_liabilities = net_worth_data['total_liabilities']

        # Add stock and crypto holdings value to assets (only portfolios that count in net worth)
        stock_holdings_value = self._get_stock_holdings_networth_value()
        crypto_holdings_value = self._get_crypto_holdings_networth_value()
        total_assets += stock_holdings_value + crypto_holdings_value

        # Calculate net worth: Assets - Liabilities
        net_worth = total_assets - total_liabilities

        # Calculate monthly averages
        monthly = df.groupby([df["date"].dt.to_period("M"), "type"])["amount"].sum().unstack(fill_value=0)

        if not monthly.empty:
            monthly.index = monthly.index.to_timestamp()
            avg_income = monthly.get("Income", pd.Series([0])).mean()
            avg_expense = monthly.get("Expense", pd.Series([0])).mean()
        else:
            avg_income = 0
            avg_expense = 0

        # Update KPI labels
        self.total_income_label.config(text=f"Total Income: ${total_income:,.2f}")
        self.total_expense_label.config(text=f"Total Expenses: ${total_expense:,.2f}")
        self.total_assets_label.config(text=f"Total Assets: ${total_assets:,.2f}")
        self.total_liabilities_label.config(text=f"Total Liabilities: ${total_liabilities:,.2f}")

        # Net worth with color coding
        net_worth_color = "green" if net_worth >= 0 else "red"
        self.net_worth_label.config(
            text=f"Net Worth: ${net_worth:,.2f}",
            foreground=net_worth_color
        )

        self.avg_income_label.config(text=f"Avg Monthly Income: ${avg_income:,.2f}")
        self.avg_expense_label.config(text=f"Avg Monthly Expense: ${avg_expense:,.2f}")

        # --- Chart based on selection ---
        self.ax_networth.clear()
        self.ax_networth.set_facecolor("#1e1e1e")
        self.chart_dates = []
        self.chart_values = []
        self.chart_breakdown = []

        # Recreate tooltip annotation (clear() removes all artists)
        self.tooltip_annot = self.ax_networth.annotate(
            "", xy=(0, 0), xytext=(10, 10),
            textcoords="offset points",
            bbox=dict(boxstyle="round,pad=0.5", fc="#2e2e2e", ec="white", alpha=0.95),
            fontsize=9, color="white",
            zorder=100  # Ensure tooltip is on top
        )
        self.tooltip_annot.set_visible(False)

        chart_type = self.chart_type_var.get()

        try:
            if chart_type == "Net Worth":
                self._render_net_worth_chart(df)
            elif chart_type == "Portfolios":
                self._render_portfolio_chart()
            else:
                self._render_transactions_chart(df)

            # Common formatting
            self.ax_networth.tick_params(
                colors="white",
                labelsize=9,
                rotation=30
            )

            # Format y-axis to show currency
            def currency_formatter(x, p):
                return f'${x:,.0f}'
            self.ax_networth.yaxis.set_major_formatter(FuncFormatter(currency_formatter))

            # Style spines
            for spine in self.ax_networth.spines.values():
                spine.set_color("white")
                spine.set_linewidth(0.5)

            # Add grid lines
            self.ax_networth.grid(True, alpha=0.3, linestyle='--', color='gray')

        except Exception as e:
            self.logger.error(f"Error updating chart: {e}")
            import traceback
            traceback.print_exc()
            self.ax_networth.text(
                0.5, 0.5,
                "Error loading chart",
                ha='center',
                va='center',
                color='white',
                transform=self.ax_networth.transAxes
            )

        self.fig.tight_layout()
        self.canvas.draw()

        # --- Budget Status ---
        self._update_budget_status()

        # --- Emergency Fund ---
        self._update_emergency_fund_status()

    def _update_emergency_fund_status(self):
        """Update the tracked accounts section with pinned savings accounts"""
        try:
            # Clear existing widgets
            for widget in self.tracked_accounts_container.winfo_children():
                widget.destroy()

            # Get pinned accounts
            pinned_accounts = self.transaction_manager.get_home_pinned_accounts()

            if not pinned_accounts:
                # Show placeholder message
                ttk.Label(
                    self.tracked_accounts_container,
                    text="No accounts tracked. Mark accounts as 'Show on Home Tab' in the Savings tab.",
                    font=get_scaled_font("Arial", FontSizes.SMALL),
                    foreground="gray"
                ).pack(anchor="w")
                return

            # Create widget for each pinned account
            for i, account in enumerate(pinned_accounts):
                if i > 0:
                    ttk.Separator(self.tracked_accounts_container, orient='horizontal').pack(
                        fill='x', pady=8)

                account_frame = ttk.Frame(self.tracked_accounts_container)
                account_frame.pack(fill="x", pady=2)

                # Account info row
                info_row = ttk.Frame(account_frame)
                info_row.pack(fill="x")

                # Account name and type
                name_text = account['name']
                if account.get('account_type'):
                    name_text += f" ({account['account_type']})"
                ttk.Label(
                    info_row,
                    text=name_text,
                    font=get_scaled_font("Arial", FontSizes.MEDIUM, "bold")
                ).pack(side="left")

                # Current balance
                balance = account.get('balance', 0) or 0
                balance_label = ttk.Label(
                    info_row,
                    text=f"${balance:,.2f}",
                    font=get_scaled_font("Arial", FontSizes.MEDIUM)
                )
                balance_label.pack(side="right")

                # Progress bar and goal (if goal is set)
                goal_amount = account.get('goal_amount')
                if goal_amount and goal_amount > 0:
                    progress_row = ttk.Frame(account_frame)
                    progress_row.pack(fill="x", pady=(4, 0))

                    progress_pct = min((balance / goal_amount) * 100, 100)
                    progress_bar = ttk.Progressbar(
                        progress_row,
                        length=get_scaled_dimension(300),
                        mode='determinate',
                        value=progress_pct
                    )
                    progress_bar.pack(side="left")

                    # Goal text
                    if progress_pct >= 100:
                        goal_text = f"Goal reached! (${goal_amount:,.0f})"
                        goal_color = "#44ff44"
                    else:
                        remaining = goal_amount - balance
                        goal_text = f"${remaining:,.0f} to go ({progress_pct:.0f}% of ${goal_amount:,.0f})"
                        goal_color = "gray"

                    ttk.Label(
                        progress_row,
                        text=goal_text,
                        font=get_scaled_font("Arial", FontSizes.SMALL),
                        foreground=goal_color
                    ).pack(side="left", padx=(10, 0))

        except Exception as e:
            self.logger.error(f"Error updating tracked accounts: {e}")
            for widget in self.tracked_accounts_container.winfo_children():
                widget.destroy()
            ttk.Label(
                self.tracked_accounts_container,
                text="Error loading tracked accounts",
                foreground="red"
            ).pack(anchor="w")

    def _update_budget_status(self):
        """Update the budget status section with current year and month status"""
        self.logger.debug("Entered")

        from datetime import datetime
        import calendar

        now = datetime.now()
        current_year = now.year
        current_month = now.month

        # Get budgets
        monthly_budgets = self.transaction_manager.get_budgets('monthly')
        yearly_budgets = self.transaction_manager.get_budgets('yearly')

        monthly_budget_dict = {b['category']: b['amount'] for b in monthly_budgets}
        yearly_budget_dict = {b['category']: b['amount'] for b in yearly_budgets}

        # Get all transactions
        df = self.transaction_manager.get_transactions_df()

        # Calculate budget status for current year
        self._update_period_status(
            df, str(current_year), 'yearly',
            monthly_budget_dict, yearly_budget_dict,
            self.year_label, self.year_status_label,
            self.year_progress, self.year_details_label,
            str(current_year)
        )

        # Calculate budget status for current month
        current_period = f"{current_year}-{current_month:02d}"
        month_name = calendar.month_name[current_month]
        self._update_period_status(
            df, current_period, 'monthly',
            monthly_budget_dict, yearly_budget_dict,
            self.current_month_label, self.current_month_status,
            self.current_month_progress, self.current_month_details,
            month_name
        )

        # Update categories at risk for each period
        self._update_categories_at_risk(df, str(current_year), 'yearly',
                                        monthly_budget_dict, yearly_budget_dict, self.year_risk_label)
        self._update_categories_at_risk(df, current_period, 'monthly',
                                        monthly_budget_dict, yearly_budget_dict, self.month_risk_label)

    def _update_categories_at_risk(self, df, period, period_type, monthly_budget_dict, yearly_budget_dict, target_label):
        """Update the categories at risk display for a specific period"""
        ANNUAL_ONLY_CATEGORIES = {'Insurance', 'Property Tax', 'HOA', 'Subscriptions'}

        if not monthly_budget_dict and not yearly_budget_dict:
            target_label.config(text="")
            return

        # Build effective budgets based on period type
        effective_budgets = {}
        if period_type == 'monthly':
            for category, amount in monthly_budget_dict.items():
                if category not in ANNUAL_ONLY_CATEGORIES:
                    effective_budgets[category] = amount
            for category, amount in yearly_budget_dict.items():
                if category in ANNUAL_ONLY_CATEGORIES:
                    effective_budgets[category] = amount / 12
        else:  # yearly
            for category, amount in monthly_budget_dict.items():
                if category not in ANNUAL_ONLY_CATEGORIES:
                    effective_budgets[category] = amount * 12
            for category, amount in yearly_budget_dict.items():
                if category in ANNUAL_ONLY_CATEGORIES:
                    effective_budgets[category] = amount

        if df.empty:
            target_label.config(text="")
            return

        # Filter transactions by period
        if period_type == 'monthly':
            df_filtered = df[df['date'].dt.to_period('M') == pd.Period(period)]
        else:  # yearly
            df_filtered = df[df['date'].dt.year == int(period)]

        df_expenses = df_filtered[df_filtered['type'] == 'Expense']
        spending = df_expenses.groupby('category')['amount'].sum().to_dict()

        # Find categories at risk (>80%) or over budget (>100%)
        over_budget = []
        at_risk = []

        for category, budget in effective_budgets.items():
            if budget > 0:
                spent = spending.get(category, 0)
                percentage = (spent / budget) * 100
                if percentage > 100:
                    over_budget.append(f"{category}: ${spent:,.0f}/${budget:,.0f} ({percentage:.0f}%)")
                elif percentage > 80:
                    at_risk.append(f"{category}: ${spent:,.0f}/${budget:,.0f} ({percentage:.0f}%)")

        # Build display text
        parts = []
        if over_budget:
            parts.append(f"Over: {', '.join(over_budget)}")
        if at_risk:
            parts.append(f"Near: {', '.join(at_risk)}")

        if parts:
            target_label.config(
                text=" | ".join(parts),
                foreground="#ff6666" if over_budget else "#ffaa00"
            )
        else:
            target_label.config(text="All categories on track", foreground="#44ff44")

    def _update_period_status(self, df, period, period_type, monthly_budget_dict,
                              yearly_budget_dict, label, status_label, progress, details_label, label_text):
        """Update status labels for a specific period"""
        from datetime import datetime

        # Annual-only categories (typically paid yearly)
        ANNUAL_ONLY_CATEGORIES = {'Insurance', 'Property Tax', 'HOA', 'Subscriptions'}

        label.config(text=label_text)

        # Build effective budgets
        total_budget = 0
        if period_type == 'monthly':
            for category, amount in monthly_budget_dict.items():
                if category not in ANNUAL_ONLY_CATEGORIES:
                    total_budget += amount
            for category, amount in yearly_budget_dict.items():
                if category in ANNUAL_ONLY_CATEGORIES:
                    total_budget += amount / 12
        else:  # yearly
            for category, amount in monthly_budget_dict.items():
                if category not in ANNUAL_ONLY_CATEGORIES:
                    total_budget += amount * 12
            for category, amount in yearly_budget_dict.items():
                if category in ANNUAL_ONLY_CATEGORIES:
                    total_budget += amount

        if total_budget == 0:
            status_label.config(text="No budget set", foreground="gray")
            progress['value'] = 0
            details_label.config(text="")
            return

        # Filter transactions by period
        if df.empty:
            total_spent = 0
        else:
            if period_type == 'monthly':
                df_filtered = df[df['date'].dt.to_period('M') == pd.Period(period)]
            else:  # yearly
                df_filtered = df[df['date'].dt.year == int(period)]

            # Filter expenses only
            df_expenses = df_filtered[df_filtered['type'] == 'Expense']
            total_spent = df_expenses['amount'].sum()

        if period_type == 'yearly':
            # Prorated annual budget based on months elapsed
            now = datetime.now()
            months_elapsed = now.month
            prorated_budget = total_budget * (months_elapsed / 12)

            # Calculate percentage against prorated budget
            percentage = (total_spent / prorated_budget) * 100 if prorated_budget > 0 else 0

            # Update progress bar (cap at 100 for display)
            progress['value'] = min(percentage, 100)

            # Calculate over/under amount against prorated
            difference = total_spent - prorated_budget

            # Determine status and color based on prorated comparison
            if percentage > 100:
                status_text = "Over Pace"
                color = "#ff4444"
            elif percentage > 85:
                status_text = "Warning"
                color = "#ffaa00"
            else:
                status_text = "On Track"
                color = "#44ff44"

            status_label.config(text=status_text, foreground=color)

            # Show prorated info: spent vs prorated / total budget, and how much over/under
            if difference > 0:
                diff_text = f"+${difference:,.0f}"
            else:
                diff_text = f"-${abs(difference):,.0f}"

            details_label.config(
                text=f"${total_spent:,.0f} / ${prorated_budget:,.0f} of ${total_budget:,.0f} ({months_elapsed}/12 mo) [{diff_text}]",
                foreground="white"
            )
        else:  # monthly
            # Calculate percentage against full monthly budget
            percentage = (total_spent / total_budget) * 100 if total_budget > 0 else 0

            # Update progress bar (cap at 100 for display)
            progress['value'] = min(percentage, 100)

            # Calculate over/under amount
            difference = total_spent - total_budget

            # Determine status and color
            if percentage > 100:
                status_text = "Over Budget"
                color = "#ff4444"
            elif percentage > 80:
                status_text = "Warning"
                color = "#ffaa00"
            else:
                status_text = "On Track"
                color = "#44ff44"

            status_label.config(text=status_text, foreground=color)

            # Show spent/budget and how much over/under
            if difference > 0:
                diff_text = f"+${difference:,.0f}"
            else:
                diff_text = f"-${abs(difference):,.0f}"

            details_label.config(
                text=f"${total_spent:,.0f} / ${total_budget:,.0f} ({percentage:.0f}%) [{diff_text}]",
                foreground="white"
            )

    def _get_date_entry_value(self, date_entry):
        """Safely get value from a DateEntry widget"""
        try:
            if hasattr(date_entry, 'entry'):
                return date_entry.entry.get().strip()
        except Exception:
            pass
        return ""

    def _apply_filter(self, df):
        self.logger.debug("Entered")
        """Apply date range filter to dataframe"""
        # Get date filter values
        start_str = self._get_date_entry_value(self.filter_date_start)
        end_str = self._get_date_entry_value(self.filter_date_end)

        # Parse start date
        date_start = None
        if start_str:
            try:
                date_start = pd.to_datetime(start_str, format='%m/%d/%Y')
            except (ValueError, Exception):
                try:
                    date_start = pd.to_datetime(start_str)
                except (ValueError, Exception):
                    pass

        # Parse end date
        date_end = None
        if end_str:
            try:
                date_end = pd.to_datetime(end_str, format='%m/%d/%Y')
            except (ValueError, Exception):
                try:
                    date_end = pd.to_datetime(end_str)
                except (ValueError, Exception):
                    pass

        # Apply filters
        if date_start is not None:
            df = df[df["date"] >= date_start]
        if date_end is not None:
            df = df[df["date"] <= date_end]

        return df

    def _show_empty_state(self, message="No transactions to display"):
        self.logger.debug("Entered")
        """Show empty state message when no data available"""
        # Get asset and liability data even when no transactions
        net_worth_data = self.transaction_manager.get_net_worth()
        total_assets = net_worth_data['total_assets']
        total_liabilities = net_worth_data['total_liabilities']

        # Add stock and crypto holdings value to assets
        stock_holdings_value = self._get_stock_holdings_networth_value()
        crypto_holdings_value = self._get_crypto_holdings_networth_value()
        total_assets += stock_holdings_value + crypto_holdings_value

        # Calculate true net worth: Assets - Liabilities
        net_worth = total_assets - total_liabilities

        # Update KPIs
        self.total_income_label.config(text="Total Income: $0.00")
        self.total_expense_label.config(text="Total Expenses: $0.00")
        self.total_assets_label.config(text=f"Total Assets: ${total_assets:,.2f}")
        self.total_liabilities_label.config(text=f"Total Liabilities: ${total_liabilities:,.2f}")
        self.avg_income_label.config(text="Avg Monthly Income: $0.00")
        self.avg_expense_label.config(text="Avg Monthly Expense: $0.00")

        # Net worth with color coding
        net_worth_color = "green" if net_worth >= 0 else "red"
        self.net_worth_label.config(
            text=f"Net Worth: ${net_worth:,.2f}",
            foreground=net_worth_color
        )
        
        # Show message in chart area
        self.ax_networth.clear()
        self.ax_networth.set_facecolor("#1e1e1e")
        self.chart_dates = []
        self.chart_values = []
        self.chart_breakdown = []
        self.ax_networth.text(
            0.5, 0.5,
            message,
            ha='center',
            va='center',
            color='white',
            fontsize=12,
            transform=self.ax_networth.transAxes
        )
        self.ax_networth.set_xticks([])
        self.ax_networth.set_yticks([])
        for spine in self.ax_networth.spines.values():
            spine.set_color("white")

        self.canvas.draw()

        # Update budget status
        self._update_budget_status()

        # Update emergency fund status
        self._update_emergency_fund_status()

    def _clear_charts(self):
        self.logger.debug("Entered")
        """Clear all chart data"""
        self.ax_networth.clear()
        self.ax_networth.set_facecolor("#1e1e1e")
        self.chart_dates = []
        self.chart_values = []
        self.chart_breakdown = []
        for spine in self.ax_networth.spines.values():
            spine.set_color("white")
        self.canvas.draw()

    def _get_stock_holdings_networth_value(self) -> float:
        """Calculate total value of stock holdings that count towards net worth.

        Uses cached prices from the database - no API calls.
        Falls back to purchase price if no cached price is available.
        """
        from stock_cache import get_cache

        # Get holdings for portfolios that count in net worth (plus unassigned)
        holdings_df = self.transaction_manager.get_holdings_for_networth()

        if holdings_df.empty:
            return 0.0

        total_value = 0.0
        cache = get_cache()
        price_cache = {}

        for _, row in holdings_df.iterrows():
            symbol = row['symbol']
            shares = row['shares']
            purchase_price = row.get('purchase_price', 0)

            # Get cached price (no API calls)
            if symbol not in price_cache:
                price = 0

                # Try fundamentals cache first
                data = cache.get_any_fundamentals(symbol)
                if data:
                    price = data.get('currentPrice') or data.get('regularMarketPrice') or 0

                # Fall back to latest price from price history
                if not price:
                    prices = cache.get_price_history(symbol)
                    if prices:
                        try:
                            # Get the most recent price
                            sorted_dates = sorted(prices.keys())
                            if sorted_dates:
                                price = float(prices[sorted_dates[-1]])
                        except Exception:
                            pass

                # Final fallback: use purchase price
                price_cache[symbol] = price if price > 0 else purchase_price

            current_price = price_cache.get(symbol, purchase_price)
            total_value += shares * current_price

        return total_value

    def _get_crypto_holdings_networth_value(self) -> float:
        """Calculate total value of crypto holdings that count towards net worth.

        Mirrors _get_stock_holdings_networth_value - crypto holdings were
        previously never counted here regardless of portfolio assignment.
        Uses cached prices from the database - no API calls.
        Falls back to purchase price if no cached price is available.
        """
        from crypto_cache import get_cache

        # Get holdings for portfolios that count in net worth (plus unassigned)
        holdings_df = self.transaction_manager.get_crypto_holdings_for_networth()

        if holdings_df.empty:
            return 0.0

        total_value = 0.0
        cache = get_cache()
        price_cache = {}

        for _, row in holdings_df.iterrows():
            coin_id = row['coin_id']
            amount = row['amount']
            purchase_price = row.get('purchase_price', 0)

            # Get cached price (no API calls) - crypto's only cached price
            # source is price history (there's no separate current-price
            # fundamentals cache for crypto the way there is for stocks)
            if coin_id not in price_cache:
                price = 0

                prices = cache.get_price_history(coin_id)
                if prices:
                    try:
                        sorted_dates = sorted(prices.keys())
                        if sorted_dates:
                            price = float(prices[sorted_dates[-1]])
                    except Exception:
                        pass

                # Final fallback: use purchase price
                price_cache[coin_id] = price if price > 0 else purchase_price

            current_price = price_cache.get(coin_id, purchase_price)
            total_value += amount * current_price

        return total_value

    def _render_net_worth_chart(self, _df):
        """Render the Net Worth chart showing assets and liabilities over time"""
        # Get filter dates directly from the DateEntry widgets (net worth uses all data)
        start_str = self.filter_date_start.entry.get().strip()
        end_str = self.filter_date_end.entry.get().strip()

        filter_start_date = None
        filter_end_date = None
        if start_str:
            try:
                filter_start_date = pd.to_datetime(start_str)
            except ValueError:
                pass
        if end_str:
            try:
                filter_end_date = pd.to_datetime(end_str)
            except ValueError:
                pass

        # Get assets and liabilities timeline (initial values at origination)
        assets_liabilities_df = self.transaction_manager.get_assets_liabilities_timeline()

        # Get ALL transactions to find contributions that change asset/liability values
        all_transactions = self.transaction_manager.get_transactions_df()

        # Create a combined timeline with breakdown by asset type
        combined_data = []

        # Add initial asset/liability values at origination dates
        for _, row in assets_liabilities_df.iterrows():
            category = row.get('category', 'other')
            data_entry = {
                'date': row['date'],
                'investment': 0,
                'savings': 0,
                'possession': 0,
                'loan': 0
            }
            if row['type'] == 'asset':
                if category == 'investment':
                    data_entry['investment'] = row['amount']
                elif category == 'savings':
                    data_entry['savings'] = row['amount']
                elif category == 'possession':
                    data_entry['possession'] = row['amount']
            else:  # liability
                data_entry['loan'] = row['amount']
            combined_data.append(data_entry)

        # Get asset names to determine contribution types
        investments_df = self.transaction_manager.get_investments_df()
        savings_df = self.transaction_manager.get_savings_accounts_df()
        loans_df = self.transaction_manager.get_loans_df()

        investment_names = set(investments_df['name'].tolist()) if not investments_df.empty else set()
        savings_names = set(savings_df['name'].tolist()) if not savings_df.empty else set()
        loan_names = set(loans_df['name'].tolist()) if not loans_df.empty else set()

        # Get contribution transactions to process alongside interest
        loan_payments_by_loan = {}  # {loan_name: [(date, amount), ...]}
        other_contributions = []  # Non-loan contributions

        # Generic contribution categories that map to asset types
        investment_categories = {'401k', 'IRA', 'Roth IRA'}
        savings_categories = {'Emergency Fund', 'General Savings', 'Other Savings'}

        if not all_transactions.empty:
            contributions = all_transactions[all_transactions['type'] == 'Contribution'].copy()
            # Exclude Prior Payments (they're already reflected in origination values)
            # Use fillna to handle NaN subcategories properly
            contributions = contributions[contributions['subcategory'].fillna('').astype(str) != 'Prior Payment']

            for _, row in contributions.iterrows():
                category = row['category']
                description = row.get('description', '')

                # Skip if both category and description are NaN or empty
                if (pd.isna(category) or category == '') and (pd.isna(description) or description == ''):
                    continue

                # Normalize for comparison
                category_str = str(category) if not pd.isna(category) else ''
                description_str = str(description) if not pd.isna(description) else ''

                # First try to match by category (asset name), then by description
                matched = False

                # Check loan names (category or description)
                if category_str in loan_names:
                    if category_str not in loan_payments_by_loan:
                        loan_payments_by_loan[category_str] = []
                    loan_payments_by_loan[category_str].append((pd.to_datetime(row['date']), row['amount']))
                    matched = True
                elif description_str in loan_names:
                    if description_str not in loan_payments_by_loan:
                        loan_payments_by_loan[description_str] = []
                    loan_payments_by_loan[description_str].append((pd.to_datetime(row['date']), row['amount']))
                    matched = True

                # Check investment names (category or description)
                if not matched:
                    if category_str in investment_names:
                        other_contributions.append({
                            'date': row['date'],
                            'investment': row['amount'],
                            'savings': 0,
                            'possession': 0,
                            'loan': 0
                        })
                        matched = True
                    elif description_str in investment_names:
                        other_contributions.append({
                            'date': row['date'],
                            'investment': row['amount'],
                            'savings': 0,
                            'possession': 0,
                            'loan': 0
                        })
                        matched = True

                # Check savings names (category or description)
                if not matched:
                    if category_str in savings_names:
                        other_contributions.append({
                            'date': row['date'],
                            'investment': 0,
                            'savings': row['amount'],
                            'possession': 0,
                            'loan': 0
                        })
                        matched = True
                    elif description_str in savings_names:
                        other_contributions.append({
                            'date': row['date'],
                            'investment': 0,
                            'savings': row['amount'],
                            'possession': 0,
                            'loan': 0
                        })
                        matched = True

                # Handle generic contribution categories if not matched to specific asset
                if not matched:
                    if category_str in investment_categories:
                        # Generic investment contribution (401k, IRA, Roth IRA)
                        other_contributions.append({
                            'date': row['date'],
                            'investment': row['amount'],
                            'savings': 0,
                            'possession': 0,
                            'loan': 0
                        })
                    elif category_str in savings_categories:
                        # Generic savings contribution (Emergency Fund, General Savings, etc.)
                        other_contributions.append({
                            'date': row['date'],
                            'investment': 0,
                            'savings': row['amount'],
                            'possession': 0,
                            'loan': 0
                        })

        # Add monthly interest accrual entries for loans, accounting for payments
        if not loans_df.empty:
            from dateutil.relativedelta import relativedelta
            now = pd.Timestamp.now()

            for _, loan in loans_df.iterrows():
                loan_name = loan['name']
                orig_date_raw = loan.get('origination_date')
                interest_rate = loan.get('interest_rate', 0) or 0
                original_amount = loan.get('original_amount', 0) or 0

                # Get payments for this loan
                payments = sorted(loan_payments_by_loan.get(loan_name, []), key=lambda x: x[0])

                if pd.notna(orig_date_raw) and interest_rate > 0:
                    try:
                        orig_date = pd.to_datetime(orig_date_raw)
                        monthly_rate = (interest_rate / 100) / 12

                        payment_idx = 0

                        # Calculate interest month by month, accounting for payments
                        current_date = orig_date + relativedelta(months=1)
                        running_balance = original_amount

                        while current_date <= now and running_balance > 0:
                            # Apply any payments made before this interest date
                            while payment_idx < len(payments) and payments[payment_idx][0] < current_date:
                                payment_date, payment_amount = payments[payment_idx]
                                # Add payment entry (reduces loan balance)
                                combined_data.append({
                                    'date': payment_date,
                                    'investment': 0,
                                    'savings': 0,
                                    'possession': 0,
                                    'loan': -payment_amount
                                })
                                running_balance = max(0, running_balance - payment_amount)
                                payment_idx += 1

                            # Calculate interest on current balance
                            if running_balance > 0:
                                monthly_interest = running_balance * monthly_rate
                                if monthly_interest > 0:
                                    combined_data.append({
                                        'date': current_date,
                                        'investment': 0,
                                        'savings': 0,
                                        'possession': 0,
                                        'loan': monthly_interest
                                    })
                                running_balance += monthly_interest

                            current_date += relativedelta(months=1)

                        # Add any remaining payments after the last interest date
                        while payment_idx < len(payments):
                            payment_date, payment_amount = payments[payment_idx]
                            combined_data.append({
                                'date': payment_date,
                                'investment': 0,
                                'savings': 0,
                                'possession': 0,
                                'loan': -payment_amount
                            })
                            payment_idx += 1

                    except Exception as e:
                        self.logger.error(f"Error calculating interest for loan {loan_name}: {e}")
                        # Fallback: add payments without interest calculation
                        for payment_date, payment_amount in payments:
                            combined_data.append({
                                'date': payment_date,
                                'investment': 0,
                                'savings': 0,
                                'possession': 0,
                                'loan': -payment_amount
                            })
                else:
                    # No interest rate - just add payments directly
                    for payment_date, payment_amount in payments:
                        combined_data.append({
                            'date': payment_date,
                            'investment': 0,
                            'savings': 0,
                            'possession': 0,
                            'loan': -payment_amount
                        })

        # Add non-loan contributions
        combined_data.extend(other_contributions)

        if combined_data:
            # Create combined DataFrame and sort by date
            combined_df = pd.DataFrame(combined_data).sort_values('date')

            # Group by date to get net totals for each day
            combined_df = combined_df.groupby('date').agg({
                'investment': 'sum',
                'savings': 'sum',
                'possession': 'sum',
                'loan': 'sum'
            }).reset_index()

            # Calculate cumulative values from ALL historical data for each type
            combined_df['cum_investment'] = combined_df['investment'].cumsum()
            combined_df['cum_savings'] = combined_df['savings'].cumsum()
            combined_df['cum_possession'] = combined_df['possession'].cumsum()
            combined_df['cum_loan'] = combined_df['loan'].cumsum()

            # Calculate total assets and liabilities
            combined_df['cumulative_assets'] = (combined_df['cum_investment'] +
                                                combined_df['cum_savings'] +
                                                combined_df['cum_possession'])
            combined_df['cumulative_liabilities'] = combined_df['cum_loan']

            # Net worth = Assets - Liabilities
            combined_df['net_worth'] = (combined_df['cumulative_assets'] -
                                       combined_df['cumulative_liabilities'])

            # Store full data for interpolation before filtering
            full_df = combined_df.copy()

            # Filter display range only (net worth is already calculated from all data)
            # But add interpolated boundary points for continuous display
            display_df = combined_df.copy()

            if filter_start_date is not None:
                # Find the last value before filter start for interpolation
                before_start = full_df[full_df['date'] < filter_start_date]
                if not before_start.empty:
                    # Add interpolated point at filter start date
                    last_row = before_start.iloc[-1]
                    start_row = pd.DataFrame([{
                        'date': filter_start_date,
                        'investment': 0, 'savings': 0, 'possession': 0, 'loan': 0,
                        'cum_investment': last_row['cum_investment'],
                        'cum_savings': last_row['cum_savings'],
                        'cum_possession': last_row['cum_possession'],
                        'cum_loan': last_row['cum_loan'],
                        'cumulative_assets': last_row['cumulative_assets'],
                        'cumulative_liabilities': last_row['cumulative_liabilities'],
                        'net_worth': last_row['net_worth']
                    }])
                    display_df = pd.concat([start_row, display_df[display_df['date'] >= filter_start_date]])
                else:
                    display_df = display_df[display_df['date'] >= filter_start_date]

            if filter_end_date is not None:
                # Find the last value before or at filter end for interpolation
                at_or_before_end = full_df[full_df['date'] <= filter_end_date]
                after_end = display_df[display_df['date'] > filter_end_date]
                if not at_or_before_end.empty and not after_end.empty:
                    # Add interpolated point at filter end date
                    last_row = at_or_before_end.iloc[-1]
                    end_row = pd.DataFrame([{
                        'date': filter_end_date,
                        'investment': 0, 'savings': 0, 'possession': 0, 'loan': 0,
                        'cum_investment': last_row['cum_investment'],
                        'cum_savings': last_row['cum_savings'],
                        'cum_possession': last_row['cum_possession'],
                        'cum_loan': last_row['cum_loan'],
                        'cumulative_assets': last_row['cumulative_assets'],
                        'cumulative_liabilities': last_row['cumulative_liabilities'],
                        'net_worth': last_row['net_worth']
                    }])
                    display_df = pd.concat([display_df[display_df['date'] <= filter_end_date], end_row])
                else:
                    display_df = display_df[display_df['date'] <= filter_end_date]

            display_df = display_df.sort_values('date').drop_duplicates(subset=['date'], keep='last')

            # Always extend chart to today's date with current net worth for continuity
            today = pd.Timestamp.now().normalize()
            if not display_df.empty and not full_df.empty:
                last_data_date = display_df['date'].max()
                # Get the actual current net worth (the final cumulative value from all data)
                current_row = full_df.iloc[-1]

                # If we have a filter end date that's not today, or no filter, extend to today
                if last_data_date < today:
                    today_row = pd.DataFrame([{
                        'date': today,
                        'investment': 0, 'savings': 0, 'possession': 0, 'loan': 0,
                        'cum_investment': current_row['cum_investment'],
                        'cum_savings': current_row['cum_savings'],
                        'cum_possession': current_row['cum_possession'],
                        'cum_loan': current_row['cum_loan'],
                        'cumulative_assets': current_row['cumulative_assets'],
                        'cumulative_liabilities': current_row['cumulative_liabilities'],
                        'net_worth': current_row['net_worth']
                    }])
                    display_df = pd.concat([display_df, today_row]).sort_values('date').drop_duplicates(subset=['date'], keep='last')

            if display_df.empty:
                # If still empty but we have data, show interpolated value
                if filter_start_date is not None and not full_df.empty:
                    before_start = full_df[full_df['date'] <= filter_start_date]
                    if not before_start.empty:
                        # Show a single point with the last known value
                        last_row = before_start.iloc[-1]
                        last_value = last_row['net_worth']
                        self.chart_dates = [filter_start_date]
                        self.chart_values = [last_value]
                        self.chart_breakdown = [{
                            'investment': last_row['cum_investment'],
                            'savings': last_row['cum_savings'],
                            'possession': last_row['cum_possession'],
                            'loan': last_row['cum_loan'],
                            'net_worth': last_value
                        }]
                        self.ax_networth.axhline(y=last_value, color='cyan', linewidth=2, alpha=0.9)
                        self.ax_networth.text(
                            0.5, 0.5, f"Net Worth: ${last_value:,.2f}\n(No changes in selected range)",
                            ha='center', va='center', fontsize=12, color='wheat',
                            transform=self.ax_networth.transAxes
                        )
                        return
                self.chart_breakdown = []
                self.ax_networth.text(
                    0.5, 0.5, "No data in selected date range",
                    ha='center', va='center', fontsize=12, color='wheat',
                    transform=self.ax_networth.transAxes
                )
                return

            # Store chart data for tooltip with breakdown
            self.chart_dates = display_df['date'].tolist()
            self.chart_values = display_df['net_worth'].tolist()
            self.chart_breakdown = [
                {
                    'investment': row['cum_investment'],
                    'savings': row['cum_savings'],
                    'possession': row['cum_possession'],
                    'loan': row['cum_loan'],
                    'net_worth': row['net_worth']
                }
                for _, row in display_df.iterrows()
            ]

            # Plot net worth over time
            line_color = "cyan" if display_df["net_worth"].iloc[-1] >= 0 else "red"
            self.ax_networth.plot(
                display_df["date"],
                display_df["net_worth"],
                color=line_color,
                linewidth=2,
                alpha=0.9
            )

            # Add fill under curve
            self.ax_networth.fill_between(
                display_df["date"],
                display_df["net_worth"],
                0,
                alpha=0.2,
                color=line_color
            )

            # Add zero line reference
            if display_df["net_worth"].min() < 0 or display_df["net_worth"].max() > 0:
                self.ax_networth.axhline(
                    y=0,
                    color='white',
                    linestyle='--',
                    linewidth=0.5,
                    alpha=0.5
                )
        else:
            # No assets or liabilities data
            self.chart_dates = []
            self.chart_values = []
            self.chart_breakdown = []
            self.ax_networth.text(
                0.5, 0.5, "No assets or liabilities to display",
                ha='center', va='center', fontsize=12, color='wheat',
                transform=self.ax_networth.transAxes
            )

        # Set title
        self.ax_networth.set_title(
            "Cumulative Net Worth Over Time",
            fontsize=12,
            fontweight="bold",
            color="white",
            pad=10
        )

    def _render_transactions_chart(self, df):
        """Render the Transactions chart showing cumulative income/expenses over time"""
        # Filter to only Income and Expense transactions
        tx_df = df[df['type'].isin(['Income', 'Expense'])].copy()

        if tx_df.empty:
            self.chart_dates = []
            self.chart_values = []
            self.chart_breakdown = []
            self.ax_networth.text(
                0.5, 0.5, "No income or expense transactions to display",
                ha='center', va='center', fontsize=12, color='wheat',
                transform=self.ax_networth.transAxes
            )
            return

        # Get ALL transactions for cumulative calculation (to start where we left off when filtered)
        all_transactions = self.transaction_manager.get_transactions_df()
        all_tx = all_transactions[all_transactions['type'].isin(['Income', 'Expense'])].copy()

        if all_tx.empty:
            self.chart_dates = []
            self.chart_values = []
            self.chart_breakdown = []
            return

        # Calculate income and expense amounts separately
        all_tx['income_amt'] = all_tx.apply(
            lambda x: x['amount'] if x['type'] == 'Income' else 0,
            axis=1
        )
        all_tx['expense_amt'] = all_tx.apply(
            lambda x: x['amount'] if x['type'] == 'Expense' else 0,
            axis=1
        )
        all_tx['net'] = all_tx['income_amt'] - all_tx['expense_amt']

        # Group by date
        daily = all_tx.groupby('date').agg({
            'income_amt': 'sum',
            'expense_amt': 'sum',
            'net': 'sum'
        }).reset_index()
        daily = daily.sort_values('date')

        # Calculate cumulative sums
        daily['cumulative'] = daily['net'].cumsum()
        daily['cumulative_income'] = daily['income_amt'].cumsum()
        daily['cumulative_expense'] = daily['expense_amt'].cumsum()

        # Filter to only show data within the filtered range
        filter_start_date = tx_df['date'].min()
        daily_filtered = daily[daily['date'] >= filter_start_date]

        if daily_filtered.empty:
            self.chart_dates = []
            self.chart_values = []
            self.chart_breakdown = []
            return

        # Store chart data for tooltip with breakdown
        self.chart_dates = daily_filtered['date'].tolist()
        self.chart_values = daily_filtered['cumulative'].tolist()
        self.chart_breakdown = [
            {
                'income': row['cumulative_income'],
                'expense': row['cumulative_expense'],
                'net': row['cumulative']
            }
            for _, row in daily_filtered.iterrows()
        ]

        # Plot cumulative cash flow
        line_color = "green" if daily_filtered["cumulative"].iloc[-1] >= 0 else "red"
        self.ax_networth.plot(
            daily_filtered["date"],
            daily_filtered["cumulative"],
            color=line_color,
            linewidth=2,
            alpha=0.9
        )

        # Add fill under curve
        self.ax_networth.fill_between(
            daily_filtered["date"],
            daily_filtered["cumulative"],
            0,
            alpha=0.2,
            color=line_color
        )

        # Add zero line reference
        if daily_filtered["cumulative"].min() < 0 or daily_filtered["cumulative"].max() > 0:
            self.ax_networth.axhline(
                y=0,
                color='white',
                linestyle='--',
                linewidth=0.5,
                alpha=0.5
            )

        # Set title
        self.ax_networth.set_title(
            "Cumulative Cash Flow (Income - Expenses)",
            fontsize=12,
            fontweight="bold",
            color="white",
            pad=10
        )

    def _render_portfolio_chart(self):
        """Render the Portfolio Tracking chart showing portfolio value over time as line graphs"""

        # Get all portfolios
        portfolios = self.transaction_manager.get_portfolios()

        # Build portfolio list including unassigned
        portfolio_list = []
        for p in portfolios:
            portfolio_list.append({
                'id': p['id'],
                'name': p['name'],
                'count_in_networth': p.get('count_in_networth', 1)
            })

        # Check for unassigned holdings
        unassigned_df = self.transaction_manager.get_portfolio_holdings(None)
        if not unassigned_df.empty:
            portfolio_list.append({
                'id': -1,  # Special ID for unassigned
                'name': '(Unassigned)',
                'count_in_networth': 1
            })

        if not portfolio_list:
            self.chart_dates = []
            self.chart_values = []
            self.chart_breakdown = []
            self._portfolio_lines = {}
            self.ax_networth.text(
                0.5, 0.5, "No portfolios or holdings found.\nGo to Manage Stocks tab to add holdings.",
                ha='center', va='center', fontsize=12, color='wheat',
                transform=self.ax_networth.transAxes
            )
            return

        # Create/update portfolio toggle buttons
        self._update_portfolio_toggle_buttons(portfolio_list)

        # Get date filters
        start_str = self.filter_date_start.entry.get().strip()
        end_str = self.filter_date_end.entry.get().strip()

        filter_start_date = None
        filter_end_date = None
        if start_str:
            try:
                filter_start_date = pd.to_datetime(start_str)
            except ValueError:
                pass
        if end_str:
            try:
                filter_end_date = pd.to_datetime(end_str)
            except ValueError:
                pass

        # Assign colors to portfolios
        color_palette = ['#4a90e2', '#6bcf7f', '#ff6b6b', '#ffd93d', '#9b59b6', '#1abc9c', '#e67e22', '#e91e63']
        for i, p in enumerate(portfolio_list):
            if p['id'] not in self._portfolio_colors:
                self._portfolio_colors[p['id']] = color_palette[i % len(color_palette)]

        # Initialize toggle state if new portfolios
        for p in portfolio_list:
            if p['id'] not in self._portfolio_toggles:
                self._portfolio_toggles[p['id']] = tk.BooleanVar(value=True)

        # Fetch price history for all holdings
        all_holdings = self.transaction_manager.get_stock_holdings_df()
        if all_holdings.empty:
            self.chart_dates = []
            self.chart_values = []
            self.chart_breakdown = []
            self._portfolio_lines = {}
            self.ax_networth.text(
                0.5, 0.5, "No stock holdings found.",
                ha='center', va='center', fontsize=12, color='wheat',
                transform=self.ax_networth.transAxes
            )
            return

        # Get unique symbols and fetch price history
        symbols = all_holdings['symbol'].unique().tolist()
        price_history = {}

        for symbol in symbols:
            try:
                ticker = rate_limited_ticker(symbol)
                # Fetch max history to cover all date ranges
                hist = ticker.history(period="5y")
                if not hist.empty:
                    price_history[symbol] = hist['Close'].to_dict()
            except Exception as e:
                self.logger.error(f"Error fetching history for {symbol}: {e}")

        if not price_history:
            self.chart_dates = []
            self.chart_values = []
            self.chart_breakdown = []
            self._portfolio_lines = {}
            self.ax_networth.text(
                0.5, 0.5, "Could not fetch price history.",
                ha='center', va='center', fontsize=12, color='wheat',
                transform=self.ax_networth.transAxes
            )
            return

        # Build date range from price history
        all_dates = set()
        for symbol_prices in price_history.values():
            all_dates.update(symbol_prices.keys())
        all_dates = sorted(all_dates)

        if not all_dates:
            return

        # Calculate portfolio values over time
        self._portfolio_lines = {}

        for p in portfolio_list:
            portfolio_id = p['id']

            # Get holdings for this portfolio
            if portfolio_id == -1:
                holdings_df = self.transaction_manager.get_portfolio_holdings(None)
            else:
                holdings_df = self.transaction_manager.get_portfolio_holdings(portfolio_id)

            if holdings_df.empty:
                continue

            # Calculate value for each date
            portfolio_values = []
            portfolio_dates = []

            for date in all_dates:
                date_ts = pd.Timestamp(date)
                # Normalize to timezone-naive for comparison
                if date_ts.tzinfo is not None:
                    date_ts = date_ts.tz_localize(None)

                # Apply date filter
                if filter_start_date and date_ts < filter_start_date:
                    continue
                if filter_end_date and date_ts > filter_end_date:
                    continue

                total_value = 0.0
                has_data = False

                for _, row in holdings_df.iterrows():
                    symbol = row['symbol']
                    shares = row['shares']
                    purchase_date_str = row.get('purchase_date', '')

                    # Only count holding after purchase date
                    if purchase_date_str:
                        try:
                            purchase_date = pd.to_datetime(purchase_date_str)
                            if date_ts < purchase_date:
                                continue
                        except Exception:
                            pass

                    # Get price for this date
                    if symbol in price_history:
                        symbol_prices = price_history[symbol]
                        # Find closest price on or before this date
                        price = None
                        for price_date in sorted(symbol_prices.keys(), reverse=True):
                            if price_date <= date:
                                price = symbol_prices[price_date]
                                break
                        if price is not None:
                            total_value += shares * price
                            has_data = True

                if has_data:
                    portfolio_dates.append(date_ts)
                    portfolio_values.append(total_value)

            if portfolio_dates:
                self._portfolio_lines[portfolio_id] = {
                    'name': p['name'],
                    'dates': portfolio_dates,
                    'values': portfolio_values,
                    'color': self._portfolio_colors[portfolio_id],
                    'count_in_networth': p['count_in_networth']
                }

        # Plot selected portfolios
        any_plotted = False
        all_dates_plotted = []
        all_values_plotted = []

        for portfolio_id, line_data in self._portfolio_lines.items():
            if portfolio_id in self._portfolio_toggles and self._portfolio_toggles[portfolio_id].get():
                dates = line_data['dates']
                values = line_data['values']
                color = line_data['color']
                name = line_data['name']

                if dates and values:
                    self.ax_networth.plot(dates, values, color=color, linewidth=2, alpha=0.9, label=name)
                    any_plotted = True
                    all_dates_plotted.extend(dates)
                    all_values_plotted.extend(values)

        if not any_plotted:
            self.chart_dates = []
            self.chart_values = []
            self.chart_breakdown = []
            self.ax_networth.text(
                0.5, 0.5, "No portfolios selected or no data in date range.",
                ha='center', va='center', fontsize=12, color='wheat',
                transform=self.ax_networth.transAxes
            )
            return

        # Store combined chart data for tooltip
        self.chart_dates = sorted(set(all_dates_plotted))
        self.chart_values = all_values_plotted
        self.chart_breakdown = []  # Will use _portfolio_lines for tooltip

        # Add legend
        self.ax_networth.legend(loc='upper left', fontsize=9, facecolor='#2e2e2e', edgecolor='white',
                                labelcolor='white')

        # Calculate total current value
        total_current = sum(
            line_data['values'][-1] if line_data['values'] else 0
            for pid, line_data in self._portfolio_lines.items()
            if pid in self._portfolio_toggles and self._portfolio_toggles[pid].get()
        )

        # Set title
        self.ax_networth.set_title(
            f"Portfolio Performance Over Time (Current: ${total_current:,.0f})",
            fontsize=12,
            fontweight="bold",
            color="white",
            pad=10
        )

    def _update_portfolio_toggle_buttons(self, portfolio_list):
        """Create/update portfolio toggle buttons"""
        # Clear existing buttons
        for widget in self.portfolio_btns_frame.winfo_children():
            widget.destroy()

        ttk.Label(self.portfolio_btns_frame, text="Show:", font=get_scaled_font('Segoe UI', FontSizes.SMALL)).pack(side='left', padx=(5, 10))

        color_palette = ['#4a90e2', '#6bcf7f', '#ff6b6b', '#ffd93d', '#9b59b6', '#1abc9c', '#e67e22', '#e91e63']

        for i, p in enumerate(portfolio_list):
            portfolio_id = p['id']
            name = p['name']
            color = color_palette[i % len(color_palette)]
            self._portfolio_colors[portfolio_id] = color

            # Initialize toggle if needed
            if portfolio_id not in self._portfolio_toggles:
                self._portfolio_toggles[portfolio_id] = tk.BooleanVar(value=True)

            # Create toggle button
            btn = tk.Checkbutton(
                self.portfolio_btns_frame,
                text=name,
                variable=self._portfolio_toggles[portfolio_id],
                command=self.update_dashboard,
                font=get_scaled_font('Segoe UI', FontSizes.SMALL),
                bg='#2b3e50',
                fg=color,
                selectcolor='#1e1e1e',
                activebackground='#2b3e50',
                activeforeground=color
            )
            btn.pack(side='left', padx=5)

    def _on_chart_hover(self, event):
        """Handle mouse hover over chart to show tooltip with detailed breakdown"""
        if event.inaxes != self.ax_networth:
            self.tooltip_annot.set_visible(False)
            self.canvas.draw_idle()
            return

        chart_type = self.chart_type_var.get()

        # For portfolio charts, use special handling
        if chart_type == "Portfolios":
            self._on_portfolio_chart_hover(event)
            return

        if not self.chart_dates or not self.chart_values:
            self.tooltip_annot.set_visible(False)
            self.canvas.draw_idle()
            return

        # Find the nearest date point to the mouse position
        try:
            import matplotlib.dates as mdates

            # Find closest date in chart data
            min_dist = float('inf')
            closest_idx = 0
            for i, date in enumerate(self.chart_dates):
                # Convert to matplotlib date number for comparison
                if hasattr(date, 'timestamp'):
                    date_num = mdates.date2num(date)
                else:
                    date_num = mdates.date2num(pd.to_datetime(date))
                dist = abs(date_num - event.xdata)
                if dist < min_dist:
                    min_dist = dist
                    closest_idx = i

            # Only show tooltip if mouse is reasonably close to data
            if min_dist < 5:  # Within ~5 days
                date = self.chart_dates[closest_idx]
                value = self.chart_values[closest_idx]

                # Format date
                if hasattr(date, 'strftime'):
                    date_str = date.strftime('%Y-%m-%d')
                else:
                    date_str = str(date)[:10]

                # Build tooltip text based on chart type
                if chart_type == "Transactions" and self.chart_breakdown and closest_idx < len(self.chart_breakdown):
                    # Transactions tooltip: show net, income, expenses
                    breakdown = self.chart_breakdown[closest_idx]
                    tooltip_text = (
                        f"{date_str}\n"
                        f"Net Cash Flow: ${breakdown['net']:,.2f}\n"
                        f"Total Income: ${breakdown['income']:,.2f}\n"
                        f"Total Expenses: ${breakdown['expense']:,.2f}"
                    )
                elif chart_type == "Net Worth" and self.chart_breakdown and closest_idx < len(self.chart_breakdown):
                    # Net worth tooltip: show breakdown by asset type
                    breakdown = self.chart_breakdown[closest_idx]
                    tooltip_text = (
                        f"{date_str}\n"
                        f"Net Worth: ${breakdown['net_worth']:,.2f}\n"
                        f"─────────────\n"
                        f"Investments: ${breakdown['investment']:,.2f}\n"
                        f"Savings: ${breakdown['savings']:,.2f}\n"
                        f"Possessions: ${breakdown['possession']:,.2f}\n"
                        f"Loans: -${breakdown['loan']:,.2f}"
                    )
                else:
                    # Fallback: just show value
                    tooltip_text = f"{date_str}\n${value:,.2f}"

                # Update annotation - position at cursor location
                self.tooltip_annot.xy = (event.xdata, event.ydata)
                self.tooltip_annot.set_text(tooltip_text)

                # Adjust tooltip offset to prevent floating off screen on the right
                # Get figure dimensions and cursor position in pixels
                fig_width = self.fig.get_figwidth() * self.fig.dpi
                x_frac = event.x / fig_width if fig_width > 0 else 0

                # If cursor is in the right 30% of the chart, position tooltip to the left
                if x_frac > 0.7:
                    self.tooltip_annot.set_anncoords("offset points")
                    self.tooltip_annot.xyann = (-150, 10)  # Offset to the left
                else:
                    self.tooltip_annot.set_anncoords("offset points")
                    self.tooltip_annot.xyann = (10, 10)  # Default offset to the right

                self.tooltip_annot.set_visible(True)
            else:
                self.tooltip_annot.set_visible(False)

            self.canvas.draw_idle()
        except Exception as e:
            self.logger.error(f"Error in chart hover: {e}")
            self.tooltip_annot.set_visible(False)
            self.canvas.draw_idle()

    def _on_portfolio_chart_hover(self, event):
        """Handle mouse hover specifically for portfolio line charts"""
        if not self._portfolio_lines:
            self.tooltip_annot.set_visible(False)
            self.canvas.draw_idle()
            return

        try:
            import matplotlib.dates as mdates

            # Find closest date across all portfolio lines
            closest_date = None
            min_dist = float('inf')

            for portfolio_id, line_data in self._portfolio_lines.items():
                if portfolio_id not in self._portfolio_toggles or not self._portfolio_toggles[portfolio_id].get():
                    continue

                for date in line_data['dates']:
                    date_num = mdates.date2num(date)
                    dist = abs(date_num - event.xdata)
                    if dist < min_dist:
                        min_dist = dist
                        closest_date = date

            if closest_date is None or min_dist > 5:
                self.tooltip_annot.set_visible(False)
                self.canvas.draw_idle()
                return

            # Format date
            date_str = closest_date.strftime('%Y-%m-%d')

            # Build tooltip with values for all visible portfolios at this date
            tooltip_lines = [date_str, "─────────────"]
            total_value = 0

            for portfolio_id, line_data in self._portfolio_lines.items():
                if portfolio_id not in self._portfolio_toggles or not self._portfolio_toggles[portfolio_id].get():
                    continue

                # Find value at or near this date
                value = None
                for i, d in enumerate(line_data['dates']):
                    if d == closest_date:
                        value = line_data['values'][i]
                        break
                    elif d > closest_date:
                        # Use previous value if exact date not found
                        if i > 0:
                            value = line_data['values'][i-1]
                        break

                if value is None and line_data['values']:
                    value = line_data['values'][-1]

                if value is not None:
                    name = line_data['name']
                    tooltip_lines.append(f"{name}: ${value:,.0f}")
                    total_value += value

            tooltip_lines.append("─────────────")
            tooltip_lines.append(f"Total: ${total_value:,.0f}")

            tooltip_text = "\n".join(tooltip_lines)

            # Update annotation
            self.tooltip_annot.xy = (event.xdata, event.ydata)
            self.tooltip_annot.set_text(tooltip_text)

            # Adjust tooltip offset
            fig_width = self.fig.get_figwidth() * self.fig.dpi
            x_frac = event.x / fig_width if fig_width > 0 else 0

            if x_frac > 0.7:
                self.tooltip_annot.xyann = (-150, 10)
            else:
                self.tooltip_annot.xyann = (10, 10)

            self.tooltip_annot.set_visible(True)
            self.canvas.draw_idle()

        except Exception as e:
            self.logger.error(f"Error in portfolio chart hover: {e}")
            self.tooltip_annot.set_visible(False)
            self.canvas.draw_idle()