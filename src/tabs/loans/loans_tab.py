"""
Loans Tab
Manages loans and debt with payment tracking, amortization calculator, and payoff charts.
"""

import tkinter as tk
from tkinter import ttk
import ttkbootstrap as ttkbt
from ttkbootstrap.widgets import DateEntry
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Callable
from Logger import Logger
from utils import center_dialog, show_info, show_warning, show_error, ask_yes_no
from scaling import FontSizes, get_scaled_font


class LoansTab:
    """Loans and Debt Management Tab"""

    def __init__(self, notebook, data_manager, refresh_callback: Callable, skip_initial_refresh: bool = False):
        self.notebook = notebook
        self.data_manager = data_manager
        self.refresh_callback = refresh_callback
        self.frame = ttk.Frame(self.notebook)
        self.notebook.add(self.frame, text="Loans & Debt")
        self.initialized = False

        self.logger = Logger.get_instance()
        self.logger.debug("LoansTab: Entered")

        # Create interface
        self._create_layout()

        # Initial update
        if not skip_initial_refresh:
            self.update_display()

        self.initialized = True

    def _create_layout(self):
        """Create the main layout"""
        self.logger.debug("LoansTab: Creating layout")

        # Top summary frame
        summary_frame = ttk.LabelFrame(self.frame, text="Debt Summary", padding=10)
        summary_frame.pack(fill='x', padx=10, pady=5)

        summary_grid = ttk.Frame(summary_frame)
        summary_grid.pack(fill='x')

        self.total_debt_label = ttk.Label(summary_grid, text="Total Debt: $0.00",
                                          font=get_scaled_font('Arial', FontSizes.LARGE, 'bold'), foreground='#ff6b6b')
        self.total_debt_label.grid(row=0, column=0, padx=20, pady=5)

        self.monthly_payments_label = ttk.Label(summary_grid, text="Monthly Payments: $0.00",
                                                 font=get_scaled_font('Arial', FontSizes.LARGE, 'bold'), foreground='#ffd93d')
        self.monthly_payments_label.grid(row=0, column=1, padx=20, pady=5)

        self.interest_accrued_label = ttk.Label(summary_grid, text="Interest Accrued: $0.00",
                                                 font=get_scaled_font('Arial', FontSizes.LARGE, 'bold'), foreground='#ff9f43')
        self.interest_accrued_label.grid(row=0, column=2, padx=20, pady=5)

        # Notebook for loans and calculator
        self.loan_notebook = ttk.Notebook(self.frame)
        self.loan_notebook.pack(fill='both', expand=True, padx=10, pady=5)

        # Create tabs
        self._create_loans_tab()
        self._create_calculator_tab()

    def _create_loans_tab(self):
        """Create loans management tab"""
        frame = ttk.Frame(self.loan_notebook)
        self.loan_notebook.add(frame, text="Manage Loans")

        # Create paned window for table and chart
        paned = ttk.PanedWindow(frame, orient='vertical')
        paned.pack(fill='both', expand=True, padx=5, pady=5)

        # Top pane: Table section
        table_frame = ttk.Frame(paned)
        paned.add(table_frame, weight=1)

        # Control buttons
        btn_frame = ttk.Frame(table_frame)
        btn_frame.pack(fill='x', padx=5, pady=5)

        ttk.Button(btn_frame, text="Add Loan",
                   command=self._add_loan).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Edit Selected",
                   command=self._edit_loan_selected).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Delete Selected",
                   command=self._delete_loan).pack(side='left', padx=5)

        # Loans table
        tree_frame = ttk.Frame(table_frame)
        tree_frame.pack(fill='both', expand=True, padx=5, pady=5)

        columns = ('name', 'type', 'origination_date', 'original_amount', 'remaining_balance', 'interest_accrued',
                   'interest_rate', 'monthly_payment', 'monthly_contribution', 'notes')
        self.loans_tree = ttk.Treeview(tree_frame, columns=columns, show='headings', height=8)

        self.loans_tree.heading('name', text='Loan Name')
        self.loans_tree.heading('type', text='Type')
        self.loans_tree.heading('origination_date', text='Origination Date')
        self.loans_tree.heading('original_amount', text='Original Amount')
        self.loans_tree.heading('remaining_balance', text='Remaining Balance')
        self.loans_tree.heading('interest_accrued', text='Interest Accrued')
        self.loans_tree.heading('interest_rate', text='Interest Rate %')
        self.loans_tree.heading('monthly_payment', text='Monthly Payment')
        self.loans_tree.heading('monthly_contribution', text='Monthly Contrib.')
        self.loans_tree.heading('notes', text='Notes')

        self.loans_tree.column('name', width=110)
        self.loans_tree.column('type', width=90)
        self.loans_tree.column('origination_date', width=100)
        self.loans_tree.column('original_amount', width=110, anchor='e')
        self.loans_tree.column('remaining_balance', width=110, anchor='e')
        self.loans_tree.column('interest_accrued', width=100, anchor='e')
        self.loans_tree.column('interest_rate', width=90, anchor='e')
        self.loans_tree.column('monthly_payment', width=100, anchor='e')
        self.loans_tree.column('monthly_contribution', width=100, anchor='e')
        self.loans_tree.column('notes', width=120)

        scrollbar = ttk.Scrollbar(tree_frame, orient='vertical', command=self.loans_tree.yview)
        self.loans_tree.configure(yscrollcommand=scrollbar.set)

        self.loans_tree.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')

        # Double-click to add payment
        self.loans_tree.bind('<Double-1>', lambda e: self._add_payment())

        # Bottom pane: Chart section
        chart_frame = ttk.LabelFrame(paned, text="Payoff Progress (Double-click item to add payment)", padding=5)
        paned.add(chart_frame, weight=1)

        # Chart controls
        chart_ctrl = ttk.Frame(chart_frame)
        chart_ctrl.pack(fill='x', pady=(0, 5))

        ttk.Label(chart_ctrl, text="View:").pack(side='left', padx=(0, 5))
        self.loan_history_var = tk.StringVar(value="All Loans")
        self.loan_history_combo = ttk.Combobox(chart_ctrl, textvariable=self.loan_history_var,
                                                state='readonly', width=25)
        self.loan_history_combo.pack(side='left', padx=5)
        self.loan_history_combo.bind('<<ComboboxSelected>>', lambda _: self._update_loan_chart())

        # Matplotlib chart
        self.loan_fig, self.loan_ax = plt.subplots(figsize=(10, 3), constrained_layout=True)
        self.loan_fig.patch.set_facecolor("#1e1e1e")
        self.loan_ax.set_facecolor("#1e1e1e")
        self.loan_canvas = FigureCanvasTkAgg(self.loan_fig, chart_frame)
        loan_widget = self.loan_canvas.get_tk_widget()
        loan_widget.configure(width=0, height=0)
        loan_widget.pack(fill='both', expand=True)
        loan_widget.bind('<Configure>', lambda e: self._on_chart_resize(e, self.loan_fig, self.loan_canvas))

        # Tooltip for loan chart
        self.loan_tooltip = self.loan_ax.annotate(
            "", xy=(0, 0), xytext=(15, 15), textcoords="offset points",
            bbox=dict(boxstyle="round,pad=0.5", facecolor="#2b2b2b", edgecolor="gray", alpha=0.9),
            fontsize=9, color="white", visible=False, zorder=100
        )
        self.loan_chart_data = {'dates': [], 'values': [], 'payments': []}
        self.loan_canvas.mpl_connect('motion_notify_event', self._on_loan_chart_hover)

    def _create_calculator_tab(self):
        """Create loan amortization calculator tab"""
        frame = ttk.Frame(self.loan_notebook)
        self.loan_notebook.add(frame, text="Amortization Calculator")

        # Input frame
        input_frame = ttk.LabelFrame(frame, text="Loan Amortization Calculator", padding=10)
        input_frame.pack(fill='x', padx=10, pady=5)

        # Input fields
        ttk.Label(input_frame, text="Loan Amount:").grid(row=0, column=0, sticky='e', padx=5, pady=5)
        self.calc_principal = ttk.Entry(input_frame, width=15)
        self.calc_principal.grid(row=0, column=1, padx=5, pady=5)
        self.calc_principal.insert(0, "100000")

        ttk.Label(input_frame, text="Interest Rate (%):").grid(row=0, column=2, sticky='e', padx=5, pady=5)
        self.calc_rate = ttk.Entry(input_frame, width=15)
        self.calc_rate.grid(row=0, column=3, padx=5, pady=5)
        self.calc_rate.insert(0, "6.5")

        ttk.Label(input_frame, text="Loan Term (years):").grid(row=1, column=0, sticky='e', padx=5, pady=5)
        self.calc_years = ttk.Entry(input_frame, width=15)
        self.calc_years.grid(row=1, column=1, padx=5, pady=5)
        self.calc_years.insert(0, "30")

        ttk.Label(input_frame, text="Extra Monthly Payment:").grid(row=1, column=2, sticky='e', padx=5, pady=5)
        self.calc_extra = ttk.Entry(input_frame, width=15)
        self.calc_extra.grid(row=1, column=3, padx=5, pady=5)
        self.calc_extra.insert(0, "0")

        ttk.Button(input_frame, text="Calculate",
                   command=self._calculate).grid(row=2, column=1, columnspan=2, pady=10)

        # Results display
        results_frame = ttk.LabelFrame(frame, text="Results", padding=10)
        results_frame.pack(fill='x', padx=10, pady=5)

        self.calc_results_text = tk.Text(results_frame, height=6, width=80)
        self.calc_results_text.pack(fill='x', padx=5, pady=5)

        # Graph
        graph_frame = ttk.LabelFrame(frame, text="Amortization Schedule", padding=10)
        graph_frame.pack(fill='both', expand=True, padx=10, pady=5)

        self.calc_fig, self.calc_ax = plt.subplots(figsize=(10, 4), constrained_layout=True)
        self.calc_fig.patch.set_facecolor("#1e1e1e")
        self.calc_ax.set_facecolor("#1e1e1e")

        self.calc_canvas = FigureCanvasTkAgg(self.calc_fig, graph_frame)
        calc_widget = self.calc_canvas.get_tk_widget()
        calc_widget.configure(width=0, height=0)
        calc_widget.pack(fill='both', expand=True)
        calc_widget.bind('<Configure>', lambda e: self._on_chart_resize(e, self.calc_fig, self.calc_canvas))

    def _on_chart_resize(self, event, fig, canvas):
        """Handle chart resize"""
        if event.width > 50 and event.height > 50:
            fig.set_size_inches(
                event.width / fig.dpi,
                event.height / fig.dpi,
                forward=False
            )
            canvas.draw_idle()

    def _calculate(self):
        """Perform loan amortization calculation"""
        try:
            principal = float(self.calc_principal.get())
            rate = float(self.calc_rate.get())
            years = int(self.calc_years.get())
            extra_payment = float(self.calc_extra.get() or 0)

            monthly_rate = (rate / 100) / 12
            months = years * 12

            # Calculate standard monthly payment
            if monthly_rate > 0:
                monthly_payment = principal * (monthly_rate * (1 + monthly_rate) ** months) / ((1 + monthly_rate) ** months - 1)
            else:
                monthly_payment = principal / months

            total_payment = monthly_payment + extra_payment

            # Calculate amortization schedule
            balance = principal
            principal_paid = []
            interest_paid = []
            balances = []
            total_interest = 0
            actual_months = 0

            for month in range(1, months + 1):
                if balance <= 0:
                    break

                interest = balance * monthly_rate
                total_interest += interest

                principal_portion = min(total_payment - interest, balance)
                balance = max(0, balance - principal_portion)

                principal_paid.append(principal_portion)
                interest_paid.append(interest)
                balances.append(balance)
                actual_months = month

                if balance <= 0:
                    break

            # Calculate comparison without extra payments
            balance_no_extra = principal
            total_interest_no_extra = 0

            for month in range(1, months + 1):
                interest = balance_no_extra * monthly_rate
                total_interest_no_extra += interest
                principal_portion = min(monthly_payment - interest, balance_no_extra)
                balance_no_extra = max(0, balance_no_extra - principal_portion)

                if balance_no_extra <= 0:
                    break

            # Display results
            self.calc_results_text.delete(1.0, tk.END)
            results = (
                f"Monthly Payment: ${monthly_payment:,.2f}\n"
                f"Total Payment (with extra): ${total_payment:,.2f}\n"
                f"Total Interest Paid: ${total_interest:,.2f}\n"
                f"Payoff Time: {actual_months} months ({actual_months / 12:.1f} years)\n"
            )

            if extra_payment > 0:
                months_saved = months - actual_months
                interest_saved = total_interest_no_extra - total_interest
                results += f"\nWith ${extra_payment:,.2f}/month extra:\n"
                results += f"  - Save {months_saved} months ({months_saved / 12:.1f} years)\n"
                results += f"  - Save ${interest_saved:,.2f} in interest"

            self.calc_results_text.insert(1.0, results)

            # Plot
            self.calc_ax.clear()
            self.calc_ax.set_facecolor("#1e1e1e")

            months_range = list(range(1, len(balances) + 1))

            # Stacked area chart
            cum_principal = np.cumsum(principal_paid)
            cum_interest = np.cumsum(interest_paid)

            self.calc_ax.fill_between(months_range, 0, cum_principal, alpha=0.7, color='#6bcf7f', label='Principal Paid')
            self.calc_ax.fill_between(months_range, cum_principal, cum_principal + cum_interest, alpha=0.7, color='#ff6b6b', label='Interest Paid')
            self.calc_ax.plot(months_range, balances, color='cyan', linewidth=2, label='Remaining Balance')

            self.calc_ax.set_xlabel("Months", color='wheat')
            self.calc_ax.set_ylabel("Amount ($)", color='wheat')
            self.calc_ax.tick_params(colors='wheat')
            self.calc_ax.legend(facecolor='#2b2b2b', labelcolor='wheat', fontsize=8)
            self.calc_ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'${x:,.0f}'))

            for spine in self.calc_ax.spines.values():
                spine.set_color('wheat')
                spine.set_alpha(0.3)

            self.calc_ax.set_title("Loan Amortization Schedule", fontsize=12, fontweight='bold', color='wheat')
            self.calc_canvas.draw()

        except ValueError as e:
            show_error(self.frame, "Error", "Please enter valid numbers")

    def _add_loan(self):
        """Add new loan dialog"""
        dialog = tk.Toplevel(self.frame)
        dialog.withdraw()
        dialog.title("Add Loan")
        dialog.transient(self.frame)

        ttk.Label(dialog, text="Loan Name:").grid(row=0, column=0, sticky='e', padx=5, pady=5)
        name_entry = ttk.Entry(dialog, width=30)
        name_entry.grid(row=0, column=1, padx=5, pady=5)

        ttk.Label(dialog, text="Type:").grid(row=1, column=0, sticky='e', padx=5, pady=5)
        type_var = tk.StringVar()
        type_combo = ttk.Combobox(dialog, textvariable=type_var, width=27,
                                  values=['Mortgage', 'Auto Loan', 'Student Loan',
                                          'Personal Loan', 'Credit Card', 'Medical Debt', 'Other'])
        type_combo.grid(row=1, column=1, padx=5, pady=5)

        ttk.Label(dialog, text="Origination Date:").grid(row=2, column=0, sticky='e', padx=5, pady=5)
        date_entry = DateEntry(dialog, width=27, dateformat='%Y-%m-%d')
        date_entry.grid(row=2, column=1, padx=5, pady=5)

        ttk.Label(dialog, text="Original Amount:").grid(row=3, column=0, sticky='e', padx=5, pady=5)
        amount_entry = ttk.Entry(dialog, width=30)
        amount_entry.grid(row=3, column=1, padx=5, pady=5)

        ttk.Label(dialog, text="Remaining Balance:").grid(row=4, column=0, sticky='e', padx=5, pady=5)
        balance_entry = ttk.Entry(dialog, width=30)
        balance_entry.grid(row=4, column=1, padx=5, pady=5)

        ttk.Label(dialog, text="Interest Rate (%):").grid(row=5, column=0, sticky='e', padx=5, pady=5)
        rate_entry = ttk.Entry(dialog, width=30)
        rate_entry.grid(row=5, column=1, padx=5, pady=5)

        ttk.Label(dialog, text="Monthly Payment:").grid(row=6, column=0, sticky='e', padx=5, pady=5)
        payment_entry = ttk.Entry(dialog, width=30)
        payment_entry.grid(row=6, column=1, padx=5, pady=5)

        ttk.Label(dialog, text="Notes:").grid(row=7, column=0, sticky='ne', padx=5, pady=5)
        notes_text = tk.Text(dialog, width=30, height=3)
        notes_text.grid(row=7, column=1, padx=5, pady=5)

        def save():
            result = self.data_manager.add_loan(
                name=name_entry.get(),
                type=type_var.get(),
                original_amount=float(amount_entry.get() or 0),
                remaining_balance=float(balance_entry.get() or 0),
                interest_rate=float(rate_entry.get() or 0),
                monthly_payment=float(payment_entry.get() or 0),
                origination_date=date_entry.get_date().strftime("%Y-%m-%d"),
                notes=notes_text.get(1.0, tk.END).strip()
            )

            if result:
                self.refresh_callback()
                dialog.destroy()
            else:
                show_error(dialog, "Error", "Failed to save loan")

        ttk.Button(dialog, text="Save", command=save).grid(row=8, column=0, columnspan=2, pady=10)
        center_dialog(dialog, self.frame)
        dialog.deiconify()
        dialog.grab_set()

    def _edit_loan_selected(self):
        """Edit selected loan"""
        selected = self.loans_tree.selection()
        if not selected:
            show_warning(self.frame, "Warning", "Please select a loan to edit")
            return

        tags = self.loans_tree.item(selected[0])['tags']
        if tags:
            loan_id = int(tags[0])
            self._edit_loan(loan_id)

    def _edit_loan(self, loan_id):
        """Edit loan dialog"""
        loans_df = self.data_manager.get_loans_df()
        loan = loans_df[loans_df['id'] == loan_id].iloc[0]

        dialog = tk.Toplevel(self.frame)
        dialog.withdraw()
        dialog.title("Edit Loan")
        dialog.transient(self.frame)

        ttk.Label(dialog, text="Loan Name:").grid(row=0, column=0, sticky='e', padx=5, pady=5)
        name_entry = ttk.Entry(dialog, width=30)
        name_entry.grid(row=0, column=1, padx=5, pady=5)
        name_entry.insert(0, loan['name'])

        ttk.Label(dialog, text="Type:").grid(row=1, column=0, sticky='e', padx=5, pady=5)
        type_var = tk.StringVar(value=loan.get('type', ''))
        type_combo = ttk.Combobox(dialog, textvariable=type_var, width=27,
                                  values=['Mortgage', 'Auto Loan', 'Student Loan',
                                          'Personal Loan', 'Credit Card', 'Medical Debt', 'Other'])
        type_combo.grid(row=1, column=1, padx=5, pady=5)

        ttk.Label(dialog, text="Original Amount:").grid(row=2, column=0, sticky='e', padx=5, pady=5)
        amount_entry = ttk.Entry(dialog, width=30)
        amount_entry.grid(row=2, column=1, padx=5, pady=5)
        amount_entry.insert(0, str(loan.get('original_amount', 0)))

        ttk.Label(dialog, text="Remaining Balance:").grid(row=3, column=0, sticky='e', padx=5, pady=5)
        balance_entry = ttk.Entry(dialog, width=30)
        balance_entry.grid(row=3, column=1, padx=5, pady=5)
        balance_entry.insert(0, str(loan.get('remaining_balance', 0)))

        ttk.Label(dialog, text="Interest Rate (%):").grid(row=4, column=0, sticky='e', padx=5, pady=5)
        rate_entry = ttk.Entry(dialog, width=30)
        rate_entry.grid(row=4, column=1, padx=5, pady=5)
        rate_entry.insert(0, str(loan.get('interest_rate', 0)))

        ttk.Label(dialog, text="Monthly Payment:").grid(row=5, column=0, sticky='e', padx=5, pady=5)
        payment_entry = ttk.Entry(dialog, width=30)
        payment_entry.grid(row=5, column=1, padx=5, pady=5)
        payment_entry.insert(0, str(loan.get('monthly_payment', 0)))

        ttk.Label(dialog, text="Notes:").grid(row=6, column=0, sticky='ne', padx=5, pady=5)
        notes_text = tk.Text(dialog, width=30, height=3)
        notes_text.grid(row=6, column=1, padx=5, pady=5)
        notes_text.insert(1.0, loan.get('notes', ''))

        def save():
            self.data_manager.update_loan(
                loan_id,
                name=name_entry.get(),
                type=type_var.get(),
                original_amount=float(amount_entry.get() or 0),
                remaining_balance=float(balance_entry.get() or 0),
                interest_rate=float(rate_entry.get() or 0),
                monthly_payment=float(payment_entry.get() or 0),
                notes=notes_text.get(1.0, tk.END).strip()
            )
            self.refresh_callback()
            dialog.destroy()

        ttk.Button(dialog, text="Save", command=save).grid(row=7, column=0, columnspan=2, pady=10)
        center_dialog(dialog, self.frame)
        dialog.deiconify()
        dialog.grab_set()

    def _delete_loan(self):
        """Delete selected loan"""
        selected = self.loans_tree.selection()
        if not selected:
            show_warning(self.frame, "Warning", "Please select a loan to delete")
            return

        if not ask_yes_no(self.frame, "Confirm Delete", "Are you sure you want to delete this loan?"):
            return

        tags = self.loans_tree.item(selected[0])['tags']
        if tags:
            loan_id = int(tags[0])
            self.data_manager.delete_loan(loan_id)
            self.refresh_callback()

    def _add_payment(self):
        """Add payment to selected loan"""
        selected = self.loans_tree.selection()
        if not selected:
            return

        tags = self.loans_tree.item(selected[0])['tags']
        if not tags:
            return

        loan_id = int(tags[0])

        dialog = tk.Toplevel(self.frame)
        dialog.withdraw()
        dialog.title("Add Payment")
        dialog.transient(self.frame)

        ttk.Label(dialog, text="Date:").grid(row=0, column=0, sticky='e', padx=5, pady=5)
        date_entry = DateEntry(dialog, width=27, dateformat='%Y-%m-%d')
        date_entry.grid(row=0, column=1, padx=5, pady=5)

        ttk.Label(dialog, text="Payment Amount:").grid(row=1, column=0, sticky='e', padx=5, pady=5)
        amount_entry = ttk.Entry(dialog, width=30)
        amount_entry.grid(row=1, column=1, padx=5, pady=5)

        def save():
            try:
                amount = float(amount_entry.get())
                date = date_entry.get_date().strftime("%Y-%m-%d")

                self.data_manager.add_asset_history_record(
                    'loan', loan_id, date, amount, 'payment'
                )

                self.refresh_callback()
                dialog.destroy()
            except ValueError:
                show_error(dialog, "Error", "Please enter a valid amount")

        ttk.Button(dialog, text="Save", command=save).grid(row=2, column=0, columnspan=2, pady=10)
        center_dialog(dialog, self.frame)
        dialog.deiconify()
        dialog.grab_set()

    def update_display(self):
        """Update all displays"""
        self.logger.debug("LoansTab: Updating display")

        # Update loans table
        for item in self.loans_tree.get_children():
            self.loans_tree.delete(item)

        loans_df = self.data_manager.get_loans_df()
        total_debt = 0
        total_monthly = 0
        total_interest_accrued = 0

        for _, row in loans_df.iterrows():
            monthly_contrib = row.get('monthly_contribution', 0) or 0
            # Get effective balance with accrued interest
            effective_balance = self.data_manager.update_loan_balance_from_contributions(row['id'])

            # Calculate interest accrued since last payment
            interest_accrued = self._calculate_loan_interest_accrued(row, effective_balance)

            total_debt += effective_balance
            total_monthly += row.get('monthly_payment', 0) or 0
            total_interest_accrued += interest_accrued

            self.loans_tree.insert('', 'end', tags=(str(row['id']),), values=(
                row['name'],
                row['type'],
                row['origination_date'] or '',
                f"${row['original_amount']:,.2f}",
                f"${effective_balance:,.2f}",
                f"${interest_accrued:,.2f}",
                f"{row['interest_rate']:.2f}%",
                f"${row['monthly_payment']:,.2f}",
                f"${monthly_contrib:,.2f}",
                row['notes']
            ))

        # Update summary labels
        self.total_debt_label.config(text=f"Total Debt: ${total_debt:,.2f}")
        self.monthly_payments_label.config(text=f"Monthly Payments: ${total_monthly:,.2f}")
        self.interest_accrued_label.config(text=f"Interest Accrued: ${total_interest_accrued:,.2f}")

        # Update chart dropdown and chart
        self._populate_loan_selector()
        self._update_loan_chart()

    def _calculate_loan_interest_accrued(self, loan_row, current_balance):
        """Calculate interest accrued on a loan since the last payment date"""
        interest_rate = loan_row.get('interest_rate', 0) or 0
        if interest_rate <= 0 or current_balance <= 0:
            return 0.0

        monthly_rate = (interest_rate / 100) / 12

        # Get the last payment date from asset history
        loan_id = loan_row['id']
        history_df = self.data_manager.get_asset_history('loan', loan_id)

        if not history_df.empty:
            history_df = history_df.copy()
            history_df['parsed_date'] = pd.to_datetime(history_df['record_date'], errors='coerce')
            history_df = history_df.dropna(subset=['parsed_date'])

            if not history_df.empty:
                last_payment_date = history_df['parsed_date'].max()
            else:
                last_payment_date = self._parse_date(loan_row.get('origination_date'))
        else:
            last_payment_date = self._parse_date(loan_row.get('origination_date'))

        if last_payment_date is None:
            return 0.0

        # Calculate interest from last payment date to today
        today = datetime.now()
        days_elapsed = (today - last_payment_date).days

        if days_elapsed <= 0:
            return 0.0

        # Calculate daily interest accrued
        daily_rate = monthly_rate / 30.44
        interest_accrued = current_balance * daily_rate * days_elapsed

        return interest_accrued

    def _parse_date(self, date_str):
        """Parse a date string to datetime"""
        if pd.isna(date_str) or not date_str:
            return None
        try:
            return pd.to_datetime(date_str)
        except Exception:
            return None

    def _populate_loan_selector(self):
        """Populate loan selector"""
        loans_df = self.data_manager.get_loans_df()
        options = ["All Loans"] + list(loans_df['name'].unique())
        self.loan_history_combo['values'] = options

    def _update_loan_chart(self):
        """Update loan payoff progress chart"""
        self.loan_ax.clear()
        self.loan_ax.set_facecolor("#1e1e1e")

        # Recreate tooltip annotation after clear
        self.loan_tooltip = self.loan_ax.annotate(
            "", xy=(0, 0), xytext=(15, 15), textcoords="offset points",
            bbox=dict(boxstyle="round,pad=0.5", facecolor="#2b2b2b", edgecolor="gray", alpha=0.9),
            fontsize=9, color="white", visible=False, zorder=100
        )

        selected = self.loan_history_var.get()
        loans_df = self.data_manager.get_loans_df()

        try:
            if selected == 'All Loans':
                df = self.data_manager.get_all_assets_history('loan')
                title = "All Loans - Remaining Balance Over Time"
                value_col = 'total_value'
                original_amount = loans_df['original_amount'].sum() if not loans_df.empty else 0
                if not loans_df.empty and loans_df['origination_date'].notna().any():
                    parsed_dates = pd.to_datetime(loans_df['origination_date'], errors='coerce')
                    valid_dates = parsed_dates.dropna()
                    origination_date = valid_dates.min() if not valid_dates.empty else None
                else:
                    origination_date = None
                # Weighted average interest rate
                if not loans_df.empty and 'interest_rate' in loans_df.columns:
                    total_amount = loans_df['original_amount'].sum()
                    if total_amount > 0:
                        interest_rate = (loans_df['original_amount'] * loans_df['interest_rate'].fillna(0)).sum() / total_amount
                    else:
                        interest_rate = 0
                else:
                    interest_rate = 0
            else:
                assets = self.data_manager.get_asset_names_for_type('loan')
                asset_id = next((a['id'] for a in assets if a['name'] == selected), None)
                if asset_id is None:
                    self.loan_chart_data = {'dates': [], 'values': [], 'payments': []}
                    self._show_no_data_message()
                    return
                df = self.data_manager.get_asset_history('loan', asset_id)
                title = f"{selected} - Payoff Progress"
                value_col = 'value'
                loan_row = loans_df[loans_df['id'] == asset_id]
                original_amount = loan_row['original_amount'].iloc[0] if not loan_row.empty else 0
                if not loan_row.empty and pd.notna(loan_row['origination_date'].iloc[0]):
                    origination_date = pd.to_datetime(loan_row['origination_date'].iloc[0], errors='coerce')
                else:
                    origination_date = None
                interest_rate = loan_row['interest_rate'].iloc[0] if not loan_row.empty else 0
                interest_rate = interest_rate if pd.notna(interest_rate) else 0

            monthly_rate = (interest_rate / 100) / 12 if interest_rate > 0 else 0

            # Build date/balance/payment series
            all_dates = []
            all_balances = []
            all_payments = []

            if origination_date is not None:
                all_dates.append(origination_date)
                all_balances.append(original_amount)
                all_payments.append(0)

                if not df.empty:
                    df = df.copy()
                    df['parsed_date'] = pd.to_datetime(df['record_date'], errors='coerce')
                    df = df.dropna(subset=['parsed_date']).sort_values('parsed_date')

                    if not df.empty:
                        current_balance = original_amount
                        last_date = origination_date

                        for _, row in df.iterrows():
                            payment_date = row['parsed_date']
                            val = row[value_col]

                            # Calculate interest accrued
                            if monthly_rate > 0 and last_date is not None:
                                days_elapsed = (payment_date - last_date).days
                                months_elapsed = days_elapsed / 30.44
                                if months_elapsed > 0:
                                    accrued_interest = current_balance * ((1 + monthly_rate) ** months_elapsed - 1)
                                    current_balance += accrued_interest

                            current_balance = max(0, current_balance - val)

                            all_dates.append(payment_date)
                            all_balances.append(current_balance)
                            all_payments.append(val)

                            last_date = payment_date

                # Add today point
                today = datetime.now()
                if all_dates and all_balances[-1] > 0 and monthly_rate > 0:
                    days_elapsed = (today - last_date).days
                    if days_elapsed > 0:
                        months_elapsed = days_elapsed / 30.44
                        accrued_interest = all_balances[-1] * ((1 + monthly_rate) ** months_elapsed - 1)
                        current_balance = all_balances[-1] + accrued_interest
                        all_dates.append(today)
                        all_balances.append(current_balance)
                        all_payments.append(0)

            elif not df.empty:
                df = df.copy()
                df['parsed_date'] = pd.to_datetime(df['record_date'], errors='coerce')
                df = df.dropna(subset=['parsed_date']).sort_values('parsed_date')

                if df.empty:
                    self.loan_chart_data = {'dates': [], 'values': [], 'payments': []}
                    self._show_no_data_message()
                    return

                current_balance = original_amount
                last_date = None

                for i, (_, row) in enumerate(df.iterrows()):
                    payment_date = row['parsed_date']
                    val = row[value_col]

                    if monthly_rate > 0 and last_date is not None and i > 0:
                        days_elapsed = (payment_date - last_date).days
                        months_elapsed = days_elapsed / 30.44
                        if months_elapsed > 0:
                            accrued_interest = current_balance * ((1 + monthly_rate) ** months_elapsed - 1)
                            current_balance += accrued_interest

                    current_balance = max(0, current_balance - val)

                    all_dates.append(payment_date)
                    all_balances.append(current_balance)
                    all_payments.append(val)

                    last_date = payment_date

                # Add today point
                today = datetime.now()
                if all_dates and all_balances[-1] > 0 and monthly_rate > 0:
                    days_elapsed = (today - last_date).days
                    if days_elapsed > 0:
                        months_elapsed = days_elapsed / 30.44
                        accrued_interest = all_balances[-1] * ((1 + monthly_rate) ** months_elapsed - 1)
                        current_balance = all_balances[-1] + accrued_interest
                        all_dates.append(today)
                        all_balances.append(current_balance)
                        all_payments.append(0)
            else:
                self.loan_chart_data = {'dates': [], 'values': [], 'payments': []}
                self._show_no_data_message()
                return

            # Store chart data for tooltip
            self.loan_chart_data = {
                'dates': all_dates,
                'values': all_balances,
                'payments': all_payments
            }

            # Convert dates to matplotlib format
            date_nums = mdates.date2num(pd.to_datetime(all_dates))

            # Plot remaining balance
            self.loan_ax.plot(date_nums, all_balances, 'cyan', linewidth=2, drawstyle='steps-post', label='Remaining Balance')
            self.loan_ax.fill_between(date_nums, all_balances, alpha=0.3, color='cyan', step='post')

            # Configure x-axis
            self.loan_ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m-%d'))
            self.loan_ax.xaxis.set_major_locator(mdates.AutoDateLocator())
            self.loan_fig.autofmt_xdate(rotation=30)

            # Reference lines
            if original_amount > 0:
                self.loan_ax.axhline(y=original_amount, color='red', linestyle='--', linewidth=1.5,
                                     label=f'Original: ${original_amount:,.0f}', alpha=0.7)
                self.loan_ax.axhline(y=0, color='lime', linestyle='--', linewidth=1.5,
                                     label='Paid Off', alpha=0.7)
                self.loan_ax.legend(facecolor='#2e2e2e', edgecolor='wheat', labelcolor='wheat', fontsize=8)

            self.loan_ax.set_title(title, fontsize=11, fontweight='bold', color='wheat')
            self.loan_ax.set_xlabel("Date", color='wheat', fontsize=9)
            self.loan_ax.set_ylabel("Balance ($)", color='wheat', fontsize=9)
            self.loan_ax.tick_params(colors='wheat', labelsize=8)
            self.loan_ax.grid(True, alpha=0.3, color='gray')
            for spine in self.loan_ax.spines.values():
                spine.set_color('wheat')

            self.loan_fig.tight_layout()
            self.loan_canvas.draw()

        except Exception as e:
            self.logger.error(f"Error updating loan chart: {e}")
            self.loan_chart_data = {'dates': [], 'values': [], 'payments': []}
            self._show_no_data_message()

    def _show_no_data_message(self):
        """Show no data available message on chart"""
        self.loan_ax.text(0.5, 0.5, "No data available", ha='center', va='center',
                          color='wheat', fontsize=12, transform=self.loan_ax.transAxes)
        for spine in self.loan_ax.spines.values():
            spine.set_color('wheat')
            spine.set_alpha(0.3)
        self.loan_canvas.draw()

    def _on_loan_chart_hover(self, event):
        """Handle hover events on loan chart"""
        if not event.inaxes == self.loan_ax:
            self.loan_tooltip.set_visible(False)
            self.loan_canvas.draw_idle()
            return

        if not self.loan_chart_data['dates']:
            return

        try:
            event_date = plt.num2date(event.xdata)
            dates = self.loan_chart_data['dates']
            values = self.loan_chart_data['values']

            # Find closest date
            min_dist = float('inf')
            closest_idx = 0
            for i, d in enumerate(dates):
                dist = abs((d - event_date).total_seconds())
                if dist < min_dist:
                    min_dist = dist
                    closest_idx = i

            # Show tooltip if close enough
            if min_dist < 86400 * 30:  # Within 30 days
                date = dates[closest_idx]
                value = values[closest_idx]
                payment = self.loan_chart_data['payments'][closest_idx]

                tooltip_text = f"{date.strftime('%Y-%m-%d')}\nBalance: ${value:,.2f}"
                if payment > 0:
                    tooltip_text += f"\nPayment: ${payment:,.2f}"

                self.loan_tooltip.xy = (plt.date2num(date), value)
                self.loan_tooltip.set_text(tooltip_text)
                self.loan_tooltip.set_visible(True)
            else:
                self.loan_tooltip.set_visible(False)

            self.loan_canvas.draw_idle()
        except Exception:
            pass
