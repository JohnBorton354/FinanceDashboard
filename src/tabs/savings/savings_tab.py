"""
Savings Tab
Manages savings accounts and possessions with value tracking and charts.
"""

import tkinter as tk
from tkinter import ttk
import ttkbootstrap as ttkbt
from ttkbootstrap.widgets import DateEntry
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Callable
from Logger import Logger
from utils import center_dialog, show_info, show_warning, show_error, ask_yes_no, bind_date_autoformat
from scaling import FontSizes, get_scaled_font


class SavingsTab:
    """Savings and Possessions Management Tab"""

    def __init__(self, notebook, data_manager, refresh_callback: Callable, skip_initial_refresh: bool = False):
        self.notebook = notebook
        self.data_manager = data_manager
        self.refresh_callback = refresh_callback
        self.frame = ttk.Frame(self.notebook)
        self.notebook.add(self.frame, text="Savings & Assets")
        self.initialized = False

        self.logger = Logger.get_instance()
        self.logger.debug("SavingsTab: Entered")

        # Create interface
        self._create_layout()

        # Initial update
        if not skip_initial_refresh:
            self.update_display()

        self.initialized = True

    def _create_layout(self):
        """Create the main layout"""
        self.logger.debug("SavingsTab: Creating layout")

        # Top summary frame
        summary_frame = ttk.LabelFrame(self.frame, text="Savings Summary", padding=10)
        summary_frame.pack(fill='x', padx=10, pady=5)

        summary_grid = ttk.Frame(summary_frame)
        summary_grid.pack(fill='x')

        self.total_savings_label = ttk.Label(summary_grid, text="Total Savings: $0.00",
                                             font=get_scaled_font('Arial', FontSizes.LARGE, 'bold'), foreground='green')
        self.total_savings_label.grid(row=0, column=0, padx=20, pady=5)

        self.total_possessions_label = ttk.Label(summary_grid, text="Total Possessions: $0.00",
                                                  font=get_scaled_font('Arial', FontSizes.LARGE, 'bold'), foreground='#4a90e2')
        self.total_possessions_label.grid(row=0, column=1, padx=20, pady=5)

        self.total_assets_label = ttk.Label(summary_grid, text="Total Assets: $0.00",
                                            font=get_scaled_font('Arial', FontSizes.LARGE, 'bold'), foreground='#6bcf7f')
        self.total_assets_label.grid(row=0, column=2, padx=20, pady=5)

        # Notebook for savings and possessions
        self.asset_notebook = ttk.Notebook(self.frame)
        self.asset_notebook.pack(fill='both', expand=True, padx=10, pady=5)

        # Create tabs
        self._create_savings_tab()
        self._create_possessions_tab()
        self._create_calculator_tab()

    def _create_savings_tab(self):
        """Create savings accounts management tab"""
        frame = ttk.Frame(self.asset_notebook)
        self.asset_notebook.add(frame, text="Savings Accounts")

        # Create paned window for table and chart
        paned = ttk.PanedWindow(frame, orient='vertical')
        paned.pack(fill='both', expand=True, padx=5, pady=5)

        # Top pane: Table section
        table_frame = ttk.Frame(paned)
        paned.add(table_frame, weight=1)

        # Control buttons
        btn_frame = ttk.Frame(table_frame)
        btn_frame.pack(fill='x', padx=5, pady=5)

        ttk.Button(btn_frame, text="Add Savings Account",
                   command=self._add_savings).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Edit Selected",
                   command=lambda: self._edit_asset('savings')).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Delete Selected",
                   command=lambda: self._delete_asset('savings')).pack(side='left', padx=5)

        # Savings table
        tree_frame = ttk.Frame(table_frame)
        tree_frame.pack(fill='both', expand=True, padx=5, pady=5)

        columns = ('name', 'bank', 'opened_date', 'balance', 'interest_rate', 'monthly_contribution', 'type', 'notes')
        self.savings_tree = ttk.Treeview(tree_frame, columns=columns, show='headings', height=8)

        self.savings_tree.heading('name', text='Account Name')
        self.savings_tree.heading('bank', text='Bank')
        self.savings_tree.heading('opened_date', text='Opened Date')
        self.savings_tree.heading('balance', text='Balance')
        self.savings_tree.heading('interest_rate', text='Interest Rate %')
        self.savings_tree.heading('monthly_contribution', text='Monthly Contrib.')
        self.savings_tree.heading('type', text='Account Type')
        self.savings_tree.heading('notes', text='Notes')

        self.savings_tree.column('name', width=140)
        self.savings_tree.column('bank', width=100)
        self.savings_tree.column('opened_date', width=100)
        self.savings_tree.column('balance', width=110, anchor='e')
        self.savings_tree.column('interest_rate', width=90, anchor='e')
        self.savings_tree.column('monthly_contribution', width=100, anchor='e')
        self.savings_tree.column('type', width=120)
        self.savings_tree.column('notes', width=200)

        scrollbar = ttk.Scrollbar(tree_frame, orient='vertical', command=self.savings_tree.yview)
        self.savings_tree.configure(yscrollcommand=scrollbar.set)

        self.savings_tree.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')

        # Double-click to add deposit
        self.savings_tree.bind('<Double-1>', lambda e: self._add_value_entry('savings'))

        # Bottom pane: Chart section
        chart_frame = ttk.LabelFrame(paned, text="Balance History (Double-click item to add deposit)", padding=5)
        paned.add(chart_frame, weight=1)

        # Chart controls
        chart_ctrl = ttk.Frame(chart_frame)
        chart_ctrl.pack(fill='x', pady=(0, 5))

        ttk.Label(chart_ctrl, text="View:").pack(side='left', padx=(0, 5))
        self.savings_history_var = tk.StringVar(value="All Savings")
        self.savings_history_combo = ttk.Combobox(chart_ctrl, textvariable=self.savings_history_var,
                                                   state='readonly', width=25)
        self.savings_history_combo.pack(side='left', padx=5)
        self.savings_history_combo.bind('<<ComboboxSelected>>', lambda _: self._update_savings_chart())

        # Matplotlib chart
        self.savings_fig, self.savings_ax = plt.subplots(figsize=(10, 3))
        self.savings_fig.patch.set_facecolor("#1e1e1e")
        self.savings_ax.set_facecolor("#1e1e1e")
        self.savings_canvas = FigureCanvasTkAgg(self.savings_fig, chart_frame)
        self.savings_canvas.get_tk_widget().pack(fill='both', expand=True)

        # Tooltip for savings chart
        self.savings_tooltip = self.savings_ax.annotate(
            "", xy=(0, 0), xytext=(15, 15), textcoords="offset points",
            bbox=dict(boxstyle="round,pad=0.5", facecolor="#2b2b2b", edgecolor="gray", alpha=0.9),
            fontsize=9, color="white", visible=False, zorder=100
        )
        self.savings_chart_data = {'dates': [], 'values': [], 'contributions': []}
        self.savings_canvas.mpl_connect('motion_notify_event',
            lambda e: self._on_asset_chart_hover(e, self.savings_ax, self.savings_canvas,
                self.savings_tooltip, self.savings_chart_data, 'Savings'))

    def _create_possessions_tab(self):
        """Create possessions management tab"""
        frame = ttk.Frame(self.asset_notebook)
        self.asset_notebook.add(frame, text="Possessions")

        # Create paned window for table and chart
        paned = ttk.PanedWindow(frame, orient='vertical')
        paned.pack(fill='both', expand=True, padx=5, pady=5)

        # Top pane: Table section
        table_frame = ttk.Frame(paned)
        paned.add(table_frame, weight=1)

        # Control buttons
        btn_frame = ttk.Frame(table_frame)
        btn_frame.pack(fill='x', padx=5, pady=5)

        ttk.Button(btn_frame, text="Add Possession",
                   command=self._add_possession).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Edit Selected",
                   command=lambda: self._edit_asset('possessions')).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Delete Selected",
                   command=lambda: self._delete_asset('possessions')).pack(side='left', padx=5)

        # Possessions table
        tree_frame = ttk.Frame(table_frame)
        tree_frame.pack(fill='both', expand=True, padx=5, pady=5)

        columns = ('name', 'category', 'purchase_date', 'purchase_price', 'current_value', 'notes')
        self.possessions_tree = ttk.Treeview(tree_frame, columns=columns, show='headings', height=8)

        self.possessions_tree.heading('name', text='Name')
        self.possessions_tree.heading('category', text='Category')
        self.possessions_tree.heading('purchase_date', text='Purchase Date')
        self.possessions_tree.heading('purchase_price', text='Purchase Price')
        self.possessions_tree.heading('current_value', text='Current Value')
        self.possessions_tree.heading('notes', text='Notes')

        self.possessions_tree.column('name', width=150)
        self.possessions_tree.column('category', width=120)
        self.possessions_tree.column('purchase_date', width=100)
        self.possessions_tree.column('purchase_price', width=120, anchor='e')
        self.possessions_tree.column('current_value', width=120, anchor='e')
        self.possessions_tree.column('notes', width=200)

        scrollbar = ttk.Scrollbar(tree_frame, orient='vertical', command=self.possessions_tree.yview)
        self.possessions_tree.configure(yscrollcommand=scrollbar.set)

        self.possessions_tree.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')

        # Double-click to update value
        self.possessions_tree.bind('<Double-1>', lambda e: self._add_value_entry('possession'))

        # Bottom pane: Chart section
        chart_frame = ttk.LabelFrame(paned, text="Value History (Double-click item to update value)", padding=5)
        paned.add(chart_frame, weight=1)

        # Chart controls
        chart_ctrl = ttk.Frame(chart_frame)
        chart_ctrl.pack(fill='x', pady=(0, 5))

        ttk.Label(chart_ctrl, text="View:").pack(side='left', padx=(0, 5))
        self.possession_history_var = tk.StringVar(value="All Possessions")
        self.possession_history_combo = ttk.Combobox(chart_ctrl, textvariable=self.possession_history_var,
                                                      state='readonly', width=25)
        self.possession_history_combo.pack(side='left', padx=5)
        self.possession_history_combo.bind('<<ComboboxSelected>>', lambda _: self._update_possessions_chart())

        # Matplotlib chart
        self.possession_fig, self.possession_ax = plt.subplots(figsize=(10, 3))
        self.possession_fig.patch.set_facecolor("#1e1e1e")
        self.possession_ax.set_facecolor("#1e1e1e")
        self.possession_canvas = FigureCanvasTkAgg(self.possession_fig, chart_frame)
        self.possession_canvas.get_tk_widget().pack(fill='both', expand=True)

    def _create_calculator_tab(self):
        """Create savings growth calculator tab"""
        frame = ttk.Frame(self.asset_notebook)
        self.asset_notebook.add(frame, text="Calculator")

        # Input frame
        input_frame = ttk.LabelFrame(frame, text="Savings Growth Calculator", padding=10)
        input_frame.pack(fill='x', padx=10, pady=5)

        # Input fields
        ttk.Label(input_frame, text="Initial Amount:").grid(row=0, column=0, sticky='e', padx=5, pady=5)
        self.calc_principal = ttk.Entry(input_frame, width=15)
        self.calc_principal.grid(row=0, column=1, padx=5, pady=5)
        self.calc_principal.insert(0, "10000")

        ttk.Label(input_frame, text="Interest Rate (%):").grid(row=0, column=2, sticky='e', padx=5, pady=5)
        self.calc_rate = ttk.Entry(input_frame, width=15)
        self.calc_rate.grid(row=0, column=3, padx=5, pady=5)
        self.calc_rate.insert(0, "5.0")

        ttk.Label(input_frame, text="Time Period (years):").grid(row=1, column=0, sticky='e', padx=5, pady=5)
        self.calc_years = ttk.Entry(input_frame, width=15)
        self.calc_years.grid(row=1, column=1, padx=5, pady=5)
        self.calc_years.insert(0, "10")

        ttk.Label(input_frame, text="Monthly Deposit:").grid(row=1, column=2, sticky='e', padx=5, pady=5)
        self.calc_deposit = ttk.Entry(input_frame, width=15)
        self.calc_deposit.grid(row=1, column=3, padx=5, pady=5)
        self.calc_deposit.insert(0, "100")

        ttk.Button(input_frame, text="Calculate",
                   command=self._calculate).grid(row=2, column=1, columnspan=2, pady=10)

        # Results display
        results_frame = ttk.LabelFrame(frame, text="Results", padding=10)
        results_frame.pack(fill='x', padx=10, pady=5)

        self.calc_results_text = tk.Text(results_frame, height=5, width=80)
        self.calc_results_text.pack(fill='x', padx=5, pady=5)

        # Graph
        graph_frame = ttk.LabelFrame(frame, text="Growth Projection", padding=10)
        graph_frame.pack(fill='both', expand=True, padx=10, pady=5)

        self.calc_fig, self.calc_ax = plt.subplots(figsize=(10, 4))
        self.calc_fig.patch.set_facecolor("#1e1e1e")
        self.calc_ax.set_facecolor("#1e1e1e")

        self.calc_canvas = FigureCanvasTkAgg(self.calc_fig, graph_frame)
        self.calc_canvas.get_tk_widget().pack(fill='both', expand=True)

    def _calculate(self):
        """Perform savings growth calculation"""
        try:
            principal = float(self.calc_principal.get())
            rate = float(self.calc_rate.get())
            years = int(self.calc_years.get())
            monthly_deposit = float(self.calc_deposit.get() or 0)

            monthly_rate = (rate / 100) / 12
            months = years * 12

            # Calculate growth over time
            balances = []
            deposits = []
            interest_earned = []
            balance = principal
            total_deposits = principal

            for month in range(months + 1):
                balances.append(balance)
                deposits.append(total_deposits)
                interest_earned.append(balance - total_deposits)

                if month < months:
                    interest = balance * monthly_rate
                    balance += interest + monthly_deposit
                    total_deposits += monthly_deposit

            final_balance = balances[-1]
            total_interest = final_balance - total_deposits

            # Display results
            self.calc_results_text.delete(1.0, tk.END)
            results = (
                f"Final Balance: ${final_balance:,.2f}\n"
                f"Total Deposits: ${total_deposits:,.2f}\n"
                f"Total Interest Earned: ${total_interest:,.2f}\n"
                f"Effective Annual Return: {((final_balance / principal) ** (1/years) - 1) * 100:.2f}%"
            )
            self.calc_results_text.insert(1.0, results)

            # Plot
            self.calc_ax.clear()
            self.calc_ax.set_facecolor("#1e1e1e")

            months_range = list(range(months + 1))

            self.calc_ax.fill_between(months_range, 0, deposits, alpha=0.5, color='#4a90e2', label='Deposits')
            self.calc_ax.fill_between(months_range, deposits, balances, alpha=0.5, color='#6bcf7f', label='Interest')
            self.calc_ax.plot(months_range, balances, color='#ffd93d', linewidth=2, label='Total Balance')

            self.calc_ax.set_xlabel("Months", color='wheat')
            self.calc_ax.set_ylabel("Balance ($)", color='wheat')
            self.calc_ax.tick_params(colors='wheat')
            self.calc_ax.legend(facecolor='#2b2b2b', labelcolor='wheat')
            self.calc_ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'${x:,.0f}'))

            for spine in self.calc_ax.spines.values():
                spine.set_color('wheat')
                spine.set_alpha(0.3)

            self.calc_ax.set_title("Savings Growth Projection", fontsize=12, fontweight='bold', color='wheat')
            self.calc_canvas.draw()

        except ValueError as e:
            show_error(self.frame, "Error", "Please enter valid numbers")

    def _add_savings(self):
        """Add new savings account dialog"""
        dialog = tk.Toplevel(self.frame)
        dialog.withdraw()
        dialog.title("Add Savings Account")
        dialog.transient(self.frame)

        ttk.Label(dialog, text="Account Name:").grid(row=0, column=0, sticky='e', padx=5, pady=5)
        name_entry = ttk.Entry(dialog, width=30)
        name_entry.grid(row=0, column=1, padx=5, pady=5)

        ttk.Label(dialog, text="Bank:").grid(row=1, column=0, sticky='e', padx=5, pady=5)
        bank_entry = ttk.Entry(dialog, width=30)
        bank_entry.grid(row=1, column=1, padx=5, pady=5)

        ttk.Label(dialog, text="Opened Date:").grid(row=2, column=0, sticky='e', padx=5, pady=5)
        date_entry = DateEntry(dialog, width=27, dateformat='%Y-%m-%d')
        date_entry.grid(row=2, column=1, padx=5, pady=5)
        bind_date_autoformat(date_entry.entry)

        ttk.Label(dialog, text="Balance:").grid(row=3, column=0, sticky='e', padx=5, pady=5)
        balance_entry = ttk.Entry(dialog, width=30)
        balance_entry.grid(row=3, column=1, padx=5, pady=5)

        ttk.Label(dialog, text="Interest Rate (%):").grid(row=4, column=0, sticky='e', padx=5, pady=5)
        rate_entry = ttk.Entry(dialog, width=30)
        rate_entry.grid(row=4, column=1, padx=5, pady=5)

        ttk.Label(dialog, text="Account Type:").grid(row=5, column=0, sticky='e', padx=5, pady=5)
        type_var = tk.StringVar()
        type_combo = ttk.Combobox(dialog, textvariable=type_var, width=27,
                                  values=['Savings', 'High-Yield Savings', 'Money Market',
                                          'CD', 'Checking', 'Other'])
        type_combo.grid(row=5, column=1, padx=5, pady=5)

        ttk.Label(dialog, text="Notes:").grid(row=6, column=0, sticky='ne', padx=5, pady=5)
        notes_text = tk.Text(dialog, width=30, height=3)
        notes_text.grid(row=6, column=1, padx=5, pady=5)

        # Show on Home Tab option
        show_on_home_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(dialog, text="Show on Home Tab", variable=show_on_home_var).grid(
            row=7, column=0, columnspan=2, pady=5)

        # Goal Amount (for tracking progress)
        ttk.Label(dialog, text="Goal Amount:").grid(row=8, column=0, sticky='e', padx=5, pady=5)
        goal_entry = ttk.Entry(dialog, width=30)
        goal_entry.grid(row=8, column=1, padx=5, pady=5)
        ttk.Label(dialog, text="(optional - for tracking progress)", foreground='gray').grid(
            row=9, column=1, sticky='w', padx=5)

        def save():
            goal_amount = None
            if goal_entry.get().strip():
                try:
                    goal_amount = float(goal_entry.get().replace(',', '').replace('$', ''))
                except ValueError:
                    pass

            result = self.data_manager.add_savings_account(
                name=name_entry.get(),
                bank=bank_entry.get(),
                balance=float(balance_entry.get() or 0),
                interest_rate=float(rate_entry.get() or 0),
                account_type=type_var.get(),
                opened_date=date_entry.get_date().strftime("%Y-%m-%d"),
                notes=notes_text.get(1.0, tk.END).strip(),
                show_on_home=show_on_home_var.get(),
                goal_amount=goal_amount
            )

            if result:
                self.refresh_callback()
                dialog.destroy()
            else:
                show_error(dialog, "Error", "Failed to save savings account")

        ttk.Button(dialog, text="Save", command=save).grid(row=10, column=0, columnspan=2, pady=10)
        center_dialog(dialog, self.frame)
        dialog.deiconify()
        dialog.grab_set()

    def _add_possession(self):
        """Add new possession dialog"""
        dialog = tk.Toplevel(self.frame)
        dialog.withdraw()
        dialog.title("Add Possession")
        dialog.transient(self.frame)

        ttk.Label(dialog, text="Name:").grid(row=0, column=0, sticky='e', padx=5, pady=5)
        name_entry = ttk.Entry(dialog, width=30)
        name_entry.grid(row=0, column=1, padx=5, pady=5)

        ttk.Label(dialog, text="Category:").grid(row=1, column=0, sticky='e', padx=5, pady=5)
        category_var = tk.StringVar()
        category_combo = ttk.Combobox(dialog, textvariable=category_var, width=27,
                                      values=['Vehicle', 'Real Estate', 'Electronics',
                                              'Jewelry', 'Furniture', 'Collectibles', 'Other'])
        category_combo.grid(row=1, column=1, padx=5, pady=5)

        ttk.Label(dialog, text="Purchase Date:").grid(row=2, column=0, sticky='e', padx=5, pady=5)
        date_entry = DateEntry(dialog, width=27, dateformat='%Y-%m-%d')
        date_entry.grid(row=2, column=1, padx=5, pady=5)
        bind_date_autoformat(date_entry.entry)

        ttk.Label(dialog, text="Purchase Price:").grid(row=3, column=0, sticky='e', padx=5, pady=5)
        purchase_entry = ttk.Entry(dialog, width=30)
        purchase_entry.grid(row=3, column=1, padx=5, pady=5)

        ttk.Label(dialog, text="Current Value:").grid(row=4, column=0, sticky='e', padx=5, pady=5)
        value_entry = ttk.Entry(dialog, width=30)
        value_entry.grid(row=4, column=1, padx=5, pady=5)

        ttk.Label(dialog, text="Notes:").grid(row=5, column=0, sticky='ne', padx=5, pady=5)
        notes_text = tk.Text(dialog, width=30, height=4)
        notes_text.grid(row=5, column=1, padx=5, pady=5)

        def save():
            result = self.data_manager.add_possession(
                name=name_entry.get(),
                category=category_var.get(),
                purchase_date=date_entry.get_date().strftime("%Y-%m-%d"),
                purchase_price=float(purchase_entry.get() or 0),
                current_value=float(value_entry.get() or 0),
                notes=notes_text.get(1.0, tk.END).strip()
            )

            if result:
                self.refresh_callback()
                dialog.destroy()
            else:
                show_error(dialog, "Error", "Failed to save possession")

        ttk.Button(dialog, text="Save", command=save).grid(row=6, column=0, columnspan=2, pady=10)
        center_dialog(dialog, self.frame)
        dialog.deiconify()
        dialog.grab_set()

    def _edit_asset(self, asset_type):
        """Edit selected asset"""
        if asset_type == 'savings':
            tree = self.savings_tree
        else:
            tree = self.possessions_tree

        selected = tree.selection()
        if not selected:
            show_warning(self.frame, "Warning", "Please select an item to edit")
            return

        tags = tree.item(selected[0])['tags']
        if tags:
            asset_id = int(tags[0])
            if asset_type == 'savings':
                self._edit_savings(asset_id)
            else:
                self._edit_possession(asset_id)

    def _delete_asset(self, asset_type):
        """Delete selected asset"""
        if asset_type == 'savings':
            tree = self.savings_tree
        else:
            tree = self.possessions_tree

        selected = tree.selection()
        if not selected:
            show_warning(self.frame, "Warning", "Please select an item to delete")
            return

        if not ask_yes_no(self.frame, "Confirm Delete", "Are you sure you want to delete this item?"):
            return

        tags = tree.item(selected[0])['tags']
        if tags:
            asset_id = int(tags[0])
            if asset_type == 'savings':
                self.data_manager.delete_savings_account(asset_id)
            else:
                self.data_manager.delete_possession(asset_id)
            self.refresh_callback()

    def _add_value_entry(self, asset_type):
        """Add value entry for asset history tracking"""
        if asset_type == 'savings':
            tree = self.savings_tree
            title = "Add Deposit"
            amount_label = "Deposit Amount:"
        else:
            tree = self.possessions_tree
            title = "Update Value"
            amount_label = "New Value:"

        selected = tree.selection()
        if not selected:
            return

        tags = tree.item(selected[0])['tags']
        if not tags:
            return

        asset_id = int(tags[0])

        dialog = tk.Toplevel(self.frame)
        dialog.withdraw()
        dialog.title(title)
        dialog.transient(self.frame)

        ttk.Label(dialog, text="Date:").grid(row=0, column=0, sticky='e', padx=5, pady=5)
        date_entry = DateEntry(dialog, width=27, dateformat='%Y-%m-%d')
        date_entry.grid(row=0, column=1, padx=5, pady=5)
        bind_date_autoformat(date_entry.entry)

        ttk.Label(dialog, text=amount_label).grid(row=1, column=0, sticky='e', padx=5, pady=5)
        amount_entry = ttk.Entry(dialog, width=30)
        amount_entry.grid(row=1, column=1, padx=5, pady=5)

        def save():
            try:
                amount = float(amount_entry.get())
                date = date_entry.get_date().strftime("%Y-%m-%d")

                if asset_type == 'savings':
                    self.data_manager.add_asset_history_record(
                        'savings', asset_id, date, amount, 'deposit'
                    )
                else:
                    self.data_manager.add_asset_history_record(
                        'possession', asset_id, date, amount, 'value_update'
                    )

                self.refresh_callback()
                dialog.destroy()
            except ValueError:
                show_error(dialog, "Error", "Please enter a valid amount")

        ttk.Button(dialog, text="Save", command=save).grid(row=2, column=0, columnspan=2, pady=10)
        center_dialog(dialog, self.frame)
        dialog.deiconify()
        dialog.grab_set()

    def _edit_savings(self, account_id):
        """Edit savings account"""
        savings_df = self.data_manager.get_savings_accounts_df()
        account = savings_df[savings_df['id'] == account_id].iloc[0]

        dialog = tk.Toplevel(self.frame)
        dialog.withdraw()
        dialog.title("Edit Savings Account")
        dialog.transient(self.frame)

        ttk.Label(dialog, text="Account Name:").grid(row=0, column=0, sticky='e', padx=5, pady=5)
        name_entry = ttk.Entry(dialog, width=30)
        name_entry.grid(row=0, column=1, padx=5, pady=5)
        name_entry.insert(0, account['name'])

        ttk.Label(dialog, text="Bank:").grid(row=1, column=0, sticky='e', padx=5, pady=5)
        bank_entry = ttk.Entry(dialog, width=30)
        bank_entry.grid(row=1, column=1, padx=5, pady=5)
        bank_entry.insert(0, account.get('bank', ''))

        ttk.Label(dialog, text="Balance:").grid(row=2, column=0, sticky='e', padx=5, pady=5)
        balance_entry = ttk.Entry(dialog, width=30)
        balance_entry.grid(row=2, column=1, padx=5, pady=5)
        balance_entry.insert(0, str(account['balance']))

        ttk.Label(dialog, text="Interest Rate (%):").grid(row=3, column=0, sticky='e', padx=5, pady=5)
        rate_entry = ttk.Entry(dialog, width=30)
        rate_entry.grid(row=3, column=1, padx=5, pady=5)
        rate_entry.insert(0, str(account.get('interest_rate', 0)))

        ttk.Label(dialog, text="Account Type:").grid(row=4, column=0, sticky='e', padx=5, pady=5)
        type_var = tk.StringVar(value=account.get('account_type', ''))
        type_combo = ttk.Combobox(dialog, textvariable=type_var, width=27,
                                  values=['Savings', 'High-Yield Savings', 'Money Market',
                                          'CD', 'Checking', 'Other'])
        type_combo.grid(row=4, column=1, padx=5, pady=5)

        ttk.Label(dialog, text="Notes:").grid(row=5, column=0, sticky='ne', padx=5, pady=5)
        notes_text = tk.Text(dialog, width=30, height=3)
        notes_text.grid(row=5, column=1, padx=5, pady=5)
        notes_text.insert(1.0, account.get('notes', ''))

        # Show on Home Tab option
        show_on_home_var = tk.BooleanVar(value=bool(account.get('show_on_home', 0)))
        ttk.Checkbutton(dialog, text="Show on Home Tab", variable=show_on_home_var).grid(
            row=6, column=0, columnspan=2, pady=5)

        # Goal Amount
        ttk.Label(dialog, text="Goal Amount:").grid(row=7, column=0, sticky='e', padx=5, pady=5)
        goal_entry = ttk.Entry(dialog, width=30)
        goal_entry.grid(row=7, column=1, padx=5, pady=5)
        if account.get('goal_amount'):
            goal_entry.insert(0, str(account['goal_amount']))
        ttk.Label(dialog, text="(optional - for tracking progress)", foreground='gray').grid(
            row=8, column=1, sticky='w', padx=5)

        def save():
            goal_amount = None
            if goal_entry.get().strip():
                try:
                    goal_amount = float(goal_entry.get().replace(',', '').replace('$', ''))
                except ValueError:
                    pass

            self.data_manager.update_savings_account(
                account_id,
                name=name_entry.get(),
                bank=bank_entry.get(),
                balance=float(balance_entry.get() or 0),
                interest_rate=float(rate_entry.get() or 0),
                account_type=type_var.get(),
                notes=notes_text.get(1.0, tk.END).strip(),
                show_on_home=show_on_home_var.get(),
                goal_amount=goal_amount
            )
            self.refresh_callback()
            dialog.destroy()

        ttk.Button(dialog, text="Save", command=save).grid(row=9, column=0, columnspan=2, pady=10)
        center_dialog(dialog, self.frame)
        dialog.deiconify()
        dialog.grab_set()

    def _edit_possession(self, possession_id):
        """Edit possession"""
        possessions_df = self.data_manager.get_possessions_df()
        possession = possessions_df[possessions_df['id'] == possession_id].iloc[0]

        dialog = tk.Toplevel(self.frame)
        dialog.withdraw()
        dialog.title("Edit Possession")
        dialog.transient(self.frame)

        ttk.Label(dialog, text="Name:").grid(row=0, column=0, sticky='e', padx=5, pady=5)
        name_entry = ttk.Entry(dialog, width=30)
        name_entry.grid(row=0, column=1, padx=5, pady=5)
        name_entry.insert(0, possession['name'])

        ttk.Label(dialog, text="Category:").grid(row=1, column=0, sticky='e', padx=5, pady=5)
        category_var = tk.StringVar(value=possession.get('category', ''))
        category_combo = ttk.Combobox(dialog, textvariable=category_var, width=27,
                                      values=['Vehicle', 'Real Estate', 'Electronics',
                                              'Jewelry', 'Furniture', 'Collectibles', 'Other'])
        category_combo.grid(row=1, column=1, padx=5, pady=5)

        ttk.Label(dialog, text="Purchase Price:").grid(row=2, column=0, sticky='e', padx=5, pady=5)
        purchase_entry = ttk.Entry(dialog, width=30)
        purchase_entry.grid(row=2, column=1, padx=5, pady=5)
        purchase_entry.insert(0, str(possession.get('purchase_price', 0)))

        ttk.Label(dialog, text="Current Value:").grid(row=3, column=0, sticky='e', padx=5, pady=5)
        value_entry = ttk.Entry(dialog, width=30)
        value_entry.grid(row=3, column=1, padx=5, pady=5)
        value_entry.insert(0, str(possession['current_value']))

        ttk.Label(dialog, text="Notes:").grid(row=4, column=0, sticky='ne', padx=5, pady=5)
        notes_text = tk.Text(dialog, width=30, height=4)
        notes_text.grid(row=4, column=1, padx=5, pady=5)
        notes_text.insert(1.0, possession.get('notes', ''))

        def save():
            self.data_manager.update_possession(
                possession_id,
                name=name_entry.get(),
                category=category_var.get(),
                purchase_price=float(purchase_entry.get() or 0),
                current_value=float(value_entry.get() or 0),
                notes=notes_text.get(1.0, tk.END).strip()
            )
            self.refresh_callback()
            dialog.destroy()

        ttk.Button(dialog, text="Save", command=save).grid(row=5, column=0, columnspan=2, pady=10)
        center_dialog(dialog, self.frame)
        dialog.deiconify()
        dialog.grab_set()

    def update_display(self):
        """Update all displays"""
        self.logger.debug("SavingsTab: Updating display")

        # Update summary
        total_savings = self.data_manager.get_total_savings_with_contributions()
        total_possessions = self.data_manager.get_total_possessions_value()
        total_assets = total_savings + total_possessions

        self.total_savings_label.config(text=f"Total Savings: ${total_savings:,.2f}")
        self.total_possessions_label.config(text=f"Total Possessions: ${total_possessions:,.2f}")
        self.total_assets_label.config(text=f"Total Assets: ${total_assets:,.2f}")

        # Update savings table
        for item in self.savings_tree.get_children():
            self.savings_tree.delete(item)

        savings_df = self.data_manager.get_savings_accounts_df()
        for _, row in savings_df.iterrows():
            monthly_contrib = row.get('monthly_contribution', 0) or 0
            self.savings_tree.insert('', 'end', tags=(str(row['id']),), values=(
                row['name'],
                row['bank'],
                row['opened_date'] or '',
                f"${row['balance']:,.2f}",
                f"{row['interest_rate']:.2f}%",
                f"${monthly_contrib:,.2f}",
                row['account_type'],
                row['notes']
            ))

        # Update possessions table
        for item in self.possessions_tree.get_children():
            self.possessions_tree.delete(item)

        possessions_df = self.data_manager.get_possessions_df()
        for _, row in possessions_df.iterrows():
            self.possessions_tree.insert('', 'end', tags=(str(row['id']),), values=(
                row['name'],
                row['category'],
                row['purchase_date'],
                f"${row['purchase_price']:,.2f}",
                f"${row['current_value']:,.2f}",
                row['notes']
            ))

        # Update chart dropdowns and charts
        self._populate_savings_selector()
        self._populate_possession_selector()
        self._update_savings_chart()
        self._update_possessions_chart()

    def _populate_savings_selector(self):
        """Populate savings account selector"""
        savings_df = self.data_manager.get_savings_accounts_df()
        options = ["All Savings"] + list(savings_df['name'].unique())
        self.savings_history_combo['values'] = options

    def _populate_possession_selector(self):
        """Populate possession selector"""
        possessions_df = self.data_manager.get_possessions_df()
        options = ["All Possessions"] + list(possessions_df['name'].unique())
        self.possession_history_combo['values'] = options

    def _update_savings_chart(self):
        """Update savings balance history chart"""
        self.savings_ax.clear()
        self.savings_ax.set_facecolor("#1e1e1e")

        selected = self.savings_history_var.get()

        if selected == "All Savings":
            history_df = self.data_manager.get_all_assets_history('savings')
        else:
            savings_df = self.data_manager.get_savings_accounts_df()
            account = savings_df[savings_df['name'] == selected]
            if account.empty:
                self._show_no_data_message(self.savings_ax, self.savings_canvas)
                return
            account_id = account.iloc[0]['id']
            history_df = self.data_manager.get_asset_history('savings', account_id)

        if history_df.empty:
            self._show_no_data_message(self.savings_ax, self.savings_canvas)
            return

        # Parse dates and plot
        history_df = history_df.copy()
        history_df['parsed_date'] = pd.to_datetime(history_df['record_date'], errors='coerce')
        history_df = history_df.dropna(subset=['parsed_date'])
        history_df = history_df.sort_values('parsed_date')

        if history_df.empty:
            self._show_no_data_message(self.savings_ax, self.savings_canvas)
            return

        # Store data for tooltips
        self.savings_chart_data = {
            'dates': history_df['parsed_date'].tolist(),
            'values': history_df['value'].tolist(),
            'contributions': history_df.get('contribution', [0] * len(history_df)).tolist()
        }

        self.savings_ax.plot(history_df['parsed_date'], history_df['value'],
                             color='#6bcf7f', linewidth=2, marker='o', markersize=4)
        self.savings_ax.fill_between(history_df['parsed_date'], 0, history_df['value'],
                                     alpha=0.3, color='#6bcf7f')

        self.savings_ax.set_xlabel("Date", color='wheat')
        self.savings_ax.set_ylabel("Balance ($)", color='wheat')
        self.savings_ax.tick_params(colors='wheat')
        self.savings_ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'${x:,.0f}'))

        for spine in self.savings_ax.spines.values():
            spine.set_color('wheat')
            spine.set_alpha(0.3)

        self.savings_ax.set_title(f"Savings Balance History - {selected}", fontsize=10, color='wheat')
        self.savings_canvas.draw()

    def _update_possessions_chart(self):
        """Update possessions value history chart"""
        self.possession_ax.clear()
        self.possession_ax.set_facecolor("#1e1e1e")

        selected = self.possession_history_var.get()

        if selected == "All Possessions":
            history_df = self.data_manager.get_all_assets_history('possession')
        else:
            possessions_df = self.data_manager.get_possessions_df()
            possession = possessions_df[possessions_df['name'] == selected]
            if possession.empty:
                self._show_no_data_message(self.possession_ax, self.possession_canvas)
                return
            possession_id = possession.iloc[0]['id']
            history_df = self.data_manager.get_asset_history('possession', possession_id)

        if history_df.empty:
            self._show_no_data_message(self.possession_ax, self.possession_canvas)
            return

        # Parse dates and plot
        history_df = history_df.copy()
        history_df['parsed_date'] = pd.to_datetime(history_df['record_date'], errors='coerce')
        history_df = history_df.dropna(subset=['parsed_date'])
        history_df = history_df.sort_values('parsed_date')

        if history_df.empty:
            self._show_no_data_message(self.possession_ax, self.possession_canvas)
            return

        self.possession_ax.plot(history_df['parsed_date'], history_df['value'],
                                color='#4a90e2', linewidth=2, marker='o', markersize=4)
        self.possession_ax.fill_between(history_df['parsed_date'], 0, history_df['value'],
                                        alpha=0.3, color='#4a90e2')

        self.possession_ax.set_xlabel("Date", color='wheat')
        self.possession_ax.set_ylabel("Value ($)", color='wheat')
        self.possession_ax.tick_params(colors='wheat')
        self.possession_ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'${x:,.0f}'))

        for spine in self.possession_ax.spines.values():
            spine.set_color('wheat')
            spine.set_alpha(0.3)

        self.possession_ax.set_title(f"Possession Value History - {selected}", fontsize=10, color='wheat')
        self.possession_canvas.draw()

    def _show_no_data_message(self, ax, canvas):
        """Show no data available message on chart"""
        ax.text(0.5, 0.5, "No data available", ha='center', va='center',
                color='wheat', fontsize=12, transform=ax.transAxes)
        for spine in ax.spines.values():
            spine.set_color('wheat')
            spine.set_alpha(0.3)
        canvas.draw()

    def _on_asset_chart_hover(self, event, ax, canvas, tooltip, chart_data, asset_type):
        """Handle hover events on asset charts"""
        if not event.inaxes == ax:
            tooltip.set_visible(False)
            canvas.draw_idle()
            return

        if not chart_data['dates']:
            return

        # Find closest point
        dates = chart_data['dates']
        values = chart_data['values']

        if not dates:
            return

        # Convert event x to date
        try:
            event_date = plt.num2date(event.xdata)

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

                tooltip.xy = (plt.date2num(date), value)
                tooltip.set_text(f"{date.strftime('%Y-%m-%d')}\n${value:,.2f}")
                tooltip.set_visible(True)
            else:
                tooltip.set_visible(False)

            canvas.draw_idle()
        except Exception:
            pass
