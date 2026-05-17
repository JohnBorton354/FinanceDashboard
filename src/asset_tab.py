"""
Asset Management Tab
Tracks possessions, investments, savings accounts with interest/amortization calculations
"""

import tkinter as tk
from tkinter import ttk
import ttkbootstrap as ttkbt
from ttkbootstrap.widgets import DateEntry
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import pandas as pd
from datetime import datetime, timedelta
from typing import Callable
from Logger import *
from utils import center_dialog, show_info, show_warning, show_error, ask_yes_no
from scaling import FontSizes, get_scaled_font

class AssetTab:
    """Asset Management Tab"""
    
    def __init__(self, notebook, data_manager, refresh_callback: Callable, skip_initial_refresh: bool = False):
        self.notebook = notebook
        self.data_manager = data_manager
        self.refresh_callback = refresh_callback
        # Main frame
        self.frame = ttk.Frame(self.notebook)
        self.notebook.add(self.frame, text="Manage Assets")
        self.initialized = False
        
        self.logger = Logger.get_instance()
        self.logger.debug("Entered")
        # Create interface
        self._create_layout()
        
        # Initial update
        if not skip_initial_refresh:
            self.update_display()
    
    def _create_layout(self):
        self.logger.debug("Entered")
        """Create the main layout"""
        # Top summary frame
        summary_frame = ttk.LabelFrame(self.frame, text="Asset Summary", padding=10)
        summary_frame.pack(fill='x', padx=10, pady=5)
        
        summary_grid = ttk.Frame(summary_frame)
        summary_grid.pack(fill='x')
        
        self.total_assets_label = ttk.Label(summary_grid, text="Total Assets: $0.00",
                                           font=get_scaled_font('Arial', FontSizes.LARGE, 'bold'), foreground='green')
        self.total_assets_label.grid(row=0, column=0, padx=20, pady=5)

        self.total_debt_label = ttk.Label(summary_grid, text="Total Liabilities: $0.00",
                                         font=get_scaled_font('Arial', FontSizes.LARGE, 'bold'), foreground='red')
        self.total_debt_label.grid(row=0, column=1, padx=20, pady=5)

        self.net_worth_label = ttk.Label(summary_grid, text="Assets-Liabilities: $0.00",
                                        font=get_scaled_font('Arial', FontSizes.LARGE, 'bold'), foreground='blue')
        self.net_worth_label.grid(row=0, column=2, padx=20, pady=5)
        
        # Notebook for different asset types
        self.asset_notebook = ttk.Notebook(self.frame)
        self.asset_notebook.pack(fill='both', expand=True, padx=10, pady=5)
        
        # Create tabs
        self._create_possessions_tab()
        self._create_investments_tab()
        self._create_savings_tab()
        self._create_loans_tab()
        self._create_calculator_tab()
        self.initialized = True
    
    def _create_possessions_tab(self):
        self.logger.debug("Entered")
        """Create possessions management tab with value chart"""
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
        self.possession_fig, self.possession_ax = plt.subplots(figsize=(10, 3), constrained_layout=True)
        self.possession_fig.patch.set_facecolor("#1e1e1e")
        self.possession_ax.set_facecolor("#1e1e1e")
        self.possession_canvas = FigureCanvasTkAgg(self.possession_fig, chart_frame)
        possession_widget = self.possession_canvas.get_tk_widget()
        possession_widget.pack(fill='both', expand=True)
        possession_widget.bind('<Configure>', lambda e: (
            e.width > 50 and e.height > 50 and (
                self.possession_fig.set_size_inches(
                    e.width / self.possession_fig.dpi,
                    e.height / self.possession_fig.dpi,
                    forward=False),
                self.possession_canvas.draw_idle()
            )
        ))
    
    def _create_investments_tab(self):
        self.logger.debug("Entered")
        """Create investments management tab with value history chart"""
        frame = ttk.Frame(self.asset_notebook)
        self.asset_notebook.add(frame, text="Investments")

        # Create paned window for table and chart
        paned = ttk.PanedWindow(frame, orient='vertical')
        paned.pack(fill='both', expand=True, padx=5, pady=5)

        # Top pane: Table section
        table_frame = ttk.Frame(paned)
        paned.add(table_frame, weight=1)

        # Control buttons
        btn_frame = ttk.Frame(table_frame)
        btn_frame.pack(fill='x', padx=5, pady=5)

        ttk.Button(btn_frame, text="Add Investment",
                  command=self._add_investment).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Edit Selected",
                  command=lambda: self._edit_asset('investments')).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Delete Selected",
                  command=lambda: self._delete_asset('investments')).pack(side='left', padx=5)

        # Investments table
        tree_frame = ttk.Frame(table_frame)
        tree_frame.pack(fill='both', expand=True, padx=5, pady=5)

        columns = ('name', 'type', 'acquisition_date', 'initial_investment', 'current_value', 'return_rate', 'monthly_contribution', 'notes')
        self.investments_tree = ttk.Treeview(tree_frame, columns=columns, show='headings', height=8)

        self.investments_tree.heading('name', text='Account Name')
        self.investments_tree.heading('type', text='Type')
        self.investments_tree.heading('acquisition_date', text='Acquisition Date')
        self.investments_tree.heading('initial_investment', text='Initial Investment')
        self.investments_tree.heading('current_value', text='Current Value')
        self.investments_tree.heading('return_rate', text='Return Rate %')
        self.investments_tree.heading('monthly_contribution', text='Monthly Contrib.')
        self.investments_tree.heading('notes', text='Notes')

        self.investments_tree.column('name', width=140)
        self.investments_tree.column('type', width=100)
        self.investments_tree.column('acquisition_date', width=100)
        self.investments_tree.column('initial_investment', width=110, anchor='e')
        self.investments_tree.column('current_value', width=110, anchor='e')
        self.investments_tree.column('return_rate', width=90, anchor='e')
        self.investments_tree.column('monthly_contribution', width=100, anchor='e')
        self.investments_tree.column('notes', width=150)

        scrollbar = ttk.Scrollbar(tree_frame, orient='vertical', command=self.investments_tree.yview)
        self.investments_tree.configure(yscrollcommand=scrollbar.set)

        self.investments_tree.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')

        # Double-click to add contribution
        self.investments_tree.bind('<Double-1>', lambda e: self._add_value_entry('investment'))

        # Bottom pane: Chart section
        chart_frame = ttk.LabelFrame(paned, text="Value History (Double-click item to add contribution)", padding=5)
        paned.add(chart_frame, weight=1)

        # Chart controls
        chart_ctrl = ttk.Frame(chart_frame)
        chart_ctrl.pack(fill='x', pady=(0, 5))

        ttk.Label(chart_ctrl, text="View:").pack(side='left', padx=(0, 5))
        self.investment_history_var = tk.StringVar(value="All Investments")
        self.investment_history_combo = ttk.Combobox(chart_ctrl, textvariable=self.investment_history_var,
                                                      state='readonly', width=25)
        self.investment_history_combo.pack(side='left', padx=5)
        self.investment_history_combo.bind('<<ComboboxSelected>>', lambda _: self._update_investment_chart())

        # Matplotlib chart
        self.investment_fig, self.investment_ax = plt.subplots(figsize=(10, 3), constrained_layout=True)
        self.investment_fig.patch.set_facecolor("#1e1e1e")
        self.investment_ax.set_facecolor("#1e1e1e")
        self.investment_canvas = FigureCanvasTkAgg(self.investment_fig, chart_frame)
        investment_widget = self.investment_canvas.get_tk_widget()
        investment_widget.pack(fill='both', expand=True)
        investment_widget.bind('<Configure>', lambda e: (
            e.width > 50 and e.height > 50 and (
                self.investment_fig.set_size_inches(
                    e.width / self.investment_fig.dpi,
                    e.height / self.investment_fig.dpi,
                    forward=False),
                self.investment_canvas.draw_idle()
            )
        ))

        # Tooltip for investment chart
        self.investment_tooltip = self.investment_ax.annotate(
            "", xy=(0, 0), xytext=(15, 15), textcoords="offset points",
            bbox=dict(boxstyle="round,pad=0.5", facecolor="#2b2b2b", edgecolor="gray", alpha=0.9),
            fontsize=9, color="white", visible=False, zorder=100
        )
        self.investment_chart_data = {'dates': [], 'values': [], 'contributions': []}
        self.investment_canvas.mpl_connect('motion_notify_event',
            lambda e: self._on_asset_chart_hover(e, self.investment_ax, self.investment_canvas,
                self.investment_tooltip, self.investment_chart_data, 'Investment'))

    def _create_savings_tab(self):
        self.logger.debug("Entered")
        """Create savings accounts management tab with balance history chart"""
        frame = ttk.Frame(self.asset_notebook)
        self.asset_notebook.add(frame, text="Savings")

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
        self.savings_fig, self.savings_ax = plt.subplots(figsize=(10, 3), constrained_layout=True)
        self.savings_fig.patch.set_facecolor("#1e1e1e")
        self.savings_ax.set_facecolor("#1e1e1e")
        self.savings_canvas = FigureCanvasTkAgg(self.savings_fig, chart_frame)
        savings_widget = self.savings_canvas.get_tk_widget()
        savings_widget.pack(fill='both', expand=True)
        savings_widget.bind('<Configure>', lambda e: (
            e.width > 50 and e.height > 50 and (
                self.savings_fig.set_size_inches(
                    e.width / self.savings_fig.dpi,
                    e.height / self.savings_fig.dpi,
                    forward=False),
                self.savings_canvas.draw_idle()
            )
        ))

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

    def _create_loans_tab(self):
        self.logger.debug("Entered")
        """Create loans/debt management tab with payoff progress chart"""
        frame = ttk.Frame(self.asset_notebook)
        self.asset_notebook.add(frame, text="Loans/Debt")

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
                  command=lambda: self._edit_asset('loans')).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Delete Selected",
                  command=lambda: self._delete_asset('loans')).pack(side='left', padx=5)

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
        self.loans_tree.bind('<Double-1>', lambda e: self._add_value_entry('loan'))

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
        loan_widget.pack(fill='both', expand=True)
        loan_widget.bind('<Configure>', lambda e: (
            e.width > 50 and e.height > 50 and (
                self.loan_fig.set_size_inches(
                    e.width / self.loan_fig.dpi,
                    e.height / self.loan_fig.dpi,
                    forward=False),
                self.loan_canvas.draw_idle()
            )
        ))

        # Tooltip for loan chart
        self.loan_tooltip = self.loan_ax.annotate(
            "", xy=(0, 0), xytext=(15, 15), textcoords="offset points",
            bbox=dict(boxstyle="round,pad=0.5", facecolor="#2b2b2b", edgecolor="gray", alpha=0.9),
            fontsize=9, color="white", visible=False, zorder=100
        )
        self.loan_chart_data = {'dates': [], 'values': [], 'payments': []}
        self.loan_canvas.mpl_connect('motion_notify_event',
            lambda e: self._on_asset_chart_hover(e, self.loan_ax, self.loan_canvas,
                self.loan_tooltip, self.loan_chart_data, 'Loan'))

    def _create_calculator_tab(self):
        self.logger.debug("Entered")
        """Create interest/amortization calculator tab"""
        frame = ttk.Frame(self.asset_notebook)
        self.asset_notebook.add(frame, text="Calculator")
        
        # Split into input and output
        input_frame = ttk.LabelFrame(frame, text="Calculator Input", padding=10)
        input_frame.pack(fill='x', padx=10, pady=5)
        
        # Calculator type selection
        calc_frame = ttk.Frame(input_frame)
        calc_frame.grid(row=0, column=0, columnspan=4, pady=10)
        
        ttk.Label(calc_frame, text="Calculator Type:").pack(side='left', padx=5)
        self.calc_type_var = tk.StringVar(value="loan")
        ttk.Radiobutton(calc_frame, text="Loan Amortization", variable=self.calc_type_var, 
                       value="loan").pack(side='left', padx=10)
        ttk.Radiobutton(calc_frame, text="Savings/Investment Growth", variable=self.calc_type_var, 
                       value="investment").pack(side='left', padx=10)
        
        # Input fields
        ttk.Label(input_frame, text="Principal Amount:").grid(row=1, column=0, sticky='e', padx=5, pady=5)
        self.calc_principal = ttk.Entry(input_frame, width=15)
        self.calc_principal.grid(row=1, column=1, padx=5, pady=5)
        self.calc_principal.insert(0, "10000")
        
        ttk.Label(input_frame, text="Interest Rate (%):").grid(row=1, column=2, sticky='e', padx=5, pady=5)
        self.calc_rate = ttk.Entry(input_frame, width=15)
        self.calc_rate.grid(row=1, column=3, padx=5, pady=5)
        self.calc_rate.insert(0, "5.0")
        
        ttk.Label(input_frame, text="Time Period (years):").grid(row=2, column=0, sticky='e', padx=5, pady=5)
        self.calc_years = ttk.Entry(input_frame, width=15)
        self.calc_years.grid(row=2, column=1, padx=5, pady=5)
        self.calc_years.insert(0, "10")
        
        ttk.Label(input_frame, text="Monthly Payment:").grid(row=2, column=2, sticky='e', padx=5, pady=5)
        self.calc_payment = ttk.Entry(input_frame, width=15)
        self.calc_payment.grid(row=2, column=3, padx=5, pady=5)
        self.calc_payment.insert(0, "0")
        
        ttk.Button(input_frame, text="Calculate", 
                  command=self._calculate).grid(row=3, column=1, columnspan=2, pady=10)
        
        # Results display
        results_frame = ttk.LabelFrame(frame, text="Results", padding=10)
        results_frame.pack(fill='x', padx=10, pady=5)
        
        self.calc_results_text = tk.Text(results_frame, height=6, width=80)
        self.calc_results_text.pack(fill='x', padx=5, pady=5)
        
        # Graph
        graph_frame = ttk.LabelFrame(frame, text="Visualization", padding=10)
        graph_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        self.calc_fig, self.calc_ax = plt.subplots(figsize=(10, 5), constrained_layout=True)
        self.calc_fig.patch.set_facecolor("#1e1e1e")
        self.calc_ax.set_facecolor("#1e1e1e")

        self.calc_canvas = FigureCanvasTkAgg(self.calc_fig, graph_frame)
        calc_widget = self.calc_canvas.get_tk_widget()
        calc_widget.pack(fill='both', expand=True)
        calc_widget.bind('<Configure>', lambda e: (
            e.width > 50 and e.height > 50 and (
                self.calc_fig.set_size_inches(
                    e.width / self.calc_fig.dpi,
                    e.height / self.calc_fig.dpi,
                    forward=False),
                self.calc_canvas.draw_idle()
            )
        ))
    
    def _calculate(self):
        self.logger.debug("Entered")
        """Perform financial calculations"""
        try:
            principal = float(self.calc_principal.get())
            rate = float(self.calc_rate.get()) / 100 / 12  # Monthly rate
            years = float(self.calc_years.get())
            months = int(years * 12)
            monthly_payment = float(self.calc_payment.get())
            
            calc_type = self.calc_type_var.get()
            
            if calc_type == "loan":
                self._calculate_loan_amortization(principal, rate, months, monthly_payment)
            elif calc_type == "investment":
                self._calculate_investment_growth(principal, rate, months, monthly_payment)
            else:
                self.logger.error("Invalid radio button selection")
        except Exception as e:
            show_error(self.frame, "Calculation Error", f"Error in calculation: {str(e)}")
    
    def _calculate_loan_amortization(self, principal, monthly_rate, months, payment):
        self.logger.debug("Entered")
        """Calculate loan amortization schedule"""
        self.calc_ax.clear()
        self.calc_ax.set_facecolor("#1e1e1e")
        
        # Calculate monthly payment if not provided
        if payment == 0:
            if monthly_rate > 0:
                payment = principal * (monthly_rate * (1 + monthly_rate)**months) / ((1 + monthly_rate)**months - 1)
            else:
                payment = principal / months
        
        # Generate amortization schedule
        balance = principal
        balances = [balance]
        principal_paid = [0]
        interest_paid = [0]
        
        for month in range(months):
            interest = balance * monthly_rate
            principal_payment = payment - interest
            balance -= principal_payment
            
            balances.append(max(0, balance))
            principal_paid.append(principal_paid[len(principal_paid)-1] + principal_payment)
            interest_paid.append(interest_paid[len(interest_paid)-1] + interest)
            

            if balance <= 0:
                break
            
        
        # Plot
        months_range = range(len(balances))
        self.calc_ax.plot(months_range, balances, 'cyan', linewidth=2, label='Remaining Balance')
        # self.calc_ax.fill_between(months_range, balances, alpha=0.3, color='cyan')

        self.calc_ax.plot(months_range, principal_paid, 'lime', linewidth=2, label='Principal Paid')
        self.calc_ax.fill_between(months_range, principal_paid, alpha=0.3, color='lime')
        self.calc_ax.plot(months_range, interest_paid, 'orange', linewidth=2, label='Interest Paid')
        self.calc_ax.fill_between(months_range, interest_paid, alpha=0.3, color='orange')

        self.calc_ax.set_title("Loan Amortization Schedule", fontsize=12, fontweight='bold', color='wheat')
        self.calc_ax.set_xlabel("Month", color='wheat')
        self.calc_ax.set_ylabel("Amount ($)", color='wheat')
        self.calc_ax.tick_params(colors='wheat')
        self.calc_ax.legend(facecolor='#2e2e2e', edgecolor='wheat', labelcolor='wheat')
        self.calc_ax.grid(True, alpha=0.3, color='gray')
        
        for spine in self.calc_ax.spines.values():
            spine.set_color('wheat')
        
        self.calc_canvas.draw()
        
        # Display results
        total_paid = principal_paid[len(principal_paid)-1]
        total_interest = interest_paid[len(interest_paid)-1]
        
        results = f"""Loan Amortization Results:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Monthly Payment: ${payment:,.2f}
Total Amount Paid: ${total_paid:,.2f}
Total Interest Paid: ${total_interest:,.2f}
Payoff Time: {len(principal_paid)-1} months ({(len(principal_paid)-1)/12:.1f} years)"""
        
        self.calc_results_text.delete(1.0, tk.END)
        self.calc_results_text.insert(1.0, results)
    
    def _calculate_investment_growth(self, principal, monthly_rate, months, monthly_contribution):
        self.logger.debug("Entered")
        """Calculate investment growth with compound interest"""
        self.calc_ax.clear()
        self.calc_ax.set_facecolor("#1e1e1e")
        
        balances = [principal]
        contibution_total = [principal]
        
        balance = principal
        total_contibution = principal
        
        for month in range(months):
            balance = balance * (1 + monthly_rate) + monthly_contribution
            total_contibution += monthly_contribution
            
            balances.append(balance)

            contibution_total.append(total_contibution)

        # Plot
        months_range = range(len(balances))
        self.calc_ax.plot(months_range, balances, 'lime', linewidth=2, label='Investment Value')
        self.calc_ax.plot(months_range, contibution_total, 'orange', linewidth=2, 
                         linestyle='--', label='Total Contributions')
                         
        self.calc_ax.fill_between(months_range, balances, contibution_total, 
                                 alpha=0.3, color='lime', label='Gains')
        
        self.calc_ax.set_title("Investment Growth Projection", fontsize=12, fontweight='bold', color='wheat')
        self.calc_ax.set_xlabel("Month", color='wheat')
        self.calc_ax.set_xlim(0, None)
        self.calc_ax.set_ylim(0, None)
        self.calc_ax.set_ylabel("Amount ($)", color='wheat')
        self.calc_ax.tick_params(colors='wheat')
        self.calc_ax.legend(facecolor='#2e2e2e', edgecolor='wheat', labelcolor='wheat')
        self.calc_ax.grid(True, alpha=0.3, color='gray')
        
        for spine in self.calc_ax.spines.values():
            spine.set_color('wheat')
        
        self.calc_canvas.draw()
        
        # Display results
        final_value = balances[-1]
        total_contrib = contibution_total[-1]
        gains = final_value - total_contrib
        roi = (gains / total_contrib) * 100 if total_contrib > 0 else 0
        
        results = f"""Investment Growth Results:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Final Value: ${final_value:,.2f}
Total Contributions: ${total_contrib:,.2f}
Total Gains: ${gains:,.2f}
Return on Investment: {roi:.2f}%"""
        
        self.calc_results_text.delete(1.0, tk.END)
        self.calc_results_text.insert(1.0, results)
    
    def _calculate_savings_growth(self, principal, monthly_rate, months, monthly_deposit):
        self.logger.debug("Entered")
        """Calculate savings growth (similar to investment but typically lower rates)"""
        self._calculate_investment_growth(principal, monthly_rate, months, monthly_deposit)
        
        # Update title for savings context
        self.calc_ax.set_title("Savings Growth Projection", fontsize=12, fontweight='bold', color='wheat')
        self.calc_canvas.draw()
    
    def _add_possession(self):
        self.logger.debug("Entered")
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
            self.logger.debug("Entered")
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

    def _add_investment(self):
        self.logger.debug("Entered")
        """Add new investment dialog"""
        dialog = tk.Toplevel(self.frame)
        dialog.withdraw()
        dialog.title("Add Investment")
        dialog.transient(self.frame)

        ttk.Label(dialog, text="Account Name:").grid(row=0, column=0, sticky='e', padx=5, pady=5)
        name_entry = ttk.Entry(dialog, width=30)
        name_entry.grid(row=0, column=1, padx=5, pady=5)

        ttk.Label(dialog, text="Type:").grid(row=1, column=0, sticky='e', padx=5, pady=5)
        type_var = tk.StringVar()
        type_combo = ttk.Combobox(dialog, textvariable=type_var, width=27,
                                 values=['401k', 'IRA', 'Roth IRA', 'Brokerage',
                                        'Stocks', 'Bonds', 'Mutual Funds', 'ETF', 'Crypto', 'Other'])
        type_combo.grid(row=1, column=1, padx=5, pady=5)

        ttk.Label(dialog, text="Acquisition Date:").grid(row=2, column=0, sticky='e', padx=5, pady=5)
        date_entry = DateEntry(dialog, width=27, dateformat='%Y-%m-%d')
        date_entry.grid(row=2, column=1, padx=5, pady=5)

        ttk.Label(dialog, text="Initial Investment:").grid(row=3, column=0, sticky='e', padx=5, pady=5)
        initial_entry = ttk.Entry(dialog, width=30)
        initial_entry.grid(row=3, column=1, padx=5, pady=5)

        ttk.Label(dialog, text="Current Value:").grid(row=4, column=0, sticky='e', padx=5, pady=5)
        value_entry = ttk.Entry(dialog, width=30)
        value_entry.grid(row=4, column=1, padx=5, pady=5)

        ttk.Label(dialog, text="Return Rate (%):").grid(row=5, column=0, sticky='e', padx=5, pady=5)
        rate_entry = ttk.Entry(dialog, width=30)
        rate_entry.grid(row=5, column=1, padx=5, pady=5)

        ttk.Label(dialog, text="Notes:").grid(row=6, column=0, sticky='ne', padx=5, pady=5)
        notes_text = tk.Text(dialog, width=30, height=3)
        notes_text.grid(row=6, column=1, padx=5, pady=5)

        def save():
            self.logger.debug("Entered")
            result = self.data_manager.add_investment(
                name=name_entry.get(),
                type=type_var.get(),
                initial_investment=float(initial_entry.get() or 0),
                current_value=float(value_entry.get() or 0),
                return_rate=float(rate_entry.get() or 0),
                acquisition_date=date_entry.get_date().strftime("%Y-%m-%d"),
                notes=notes_text.get(1.0, tk.END).strip()
            )

            if result:
                self.refresh_callback()
                dialog.destroy()
            else:
                show_error(dialog, "Error", "Failed to save investment")

        ttk.Button(dialog, text="Save", command=save).grid(row=7, column=0, columnspan=2, pady=10)
        center_dialog(dialog, self.frame)
        dialog.deiconify()
        dialog.grab_set()

    def _add_savings(self):
        self.logger.debug("Entered")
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

        def save():
            self.logger.debug("Entered")
            result = self.data_manager.add_savings_account(
                name=name_entry.get(),
                bank=bank_entry.get(),
                balance=float(balance_entry.get() or 0),
                interest_rate=float(rate_entry.get() or 0),
                account_type=type_var.get(),
                opened_date=date_entry.get_date().strftime("%Y-%m-%d"),
                notes=notes_text.get(1.0, tk.END).strip()
            )

            if result:
                self.refresh_callback()
                dialog.destroy()
            else:
                show_error(dialog, "Error", "Failed to save savings account")

        ttk.Button(dialog, text="Save", command=save).grid(row=7, column=0, columnspan=2, pady=10)
        center_dialog(dialog, self.frame)
        dialog.deiconify()
        dialog.grab_set()

    def _add_loan(self):
        self.logger.debug("Entered")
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
                                        'Personal Loan', 'Credit Card', 'Other'])
        type_combo.grid(row=1, column=1, padx=5, pady=5)

        ttk.Label(dialog, text="Origination Date:").grid(row=2, column=0, sticky='e', padx=5, pady=5)
        date_entry = DateEntry(dialog, width=27, dateformat='%Y-%m-%d')
        date_entry.grid(row=2, column=1, padx=5, pady=5)

        ttk.Label(dialog, text="Original Amount:").grid(row=3, column=0, sticky='e', padx=5, pady=5)
        original_entry = ttk.Entry(dialog, width=30)
        original_entry.grid(row=3, column=1, padx=5, pady=5)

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
            self.logger.debug("Entered")
            loan_name = name_entry.get()
            loan_type = type_var.get()
            original_amount = float(original_entry.get() or 0)
            remaining_balance = float(balance_entry.get() or 0)

            result = self.data_manager.add_loan(
                name=loan_name,
                type=loan_type,
                original_amount=original_amount,
                remaining_balance=remaining_balance,
                interest_rate=float(rate_entry.get() or 0),
                monthly_payment=float(payment_entry.get() or 0),
                origination_date=date_entry.get_date().strftime("%Y-%m-%d"),
                notes=notes_text.get(1.0, tk.END).strip()
            )

            if result:
                # If remaining balance differs from original, create a Prior Payment contribution
                if original_amount > remaining_balance:
                    prior_payment = original_amount - remaining_balance
                    today = datetime.now().strftime("%Y-%m-%d")
                    self.data_manager.add_transaction(
                        date=today,
                        amount=prior_payment,
                        description=loan_name,
                        type="Contribution",
                        category="Loan",
                        subcategory="Prior Payment",
                        notes="Automatic prior payment for loan balance difference"
                    )
                self.refresh_callback()
                dialog.destroy()
            else:
                show_error(dialog, "Error", "Failed to save loan")

        ttk.Button(dialog, text="Save", command=save).grid(row=8, column=0, columnspan=2, pady=10)
        center_dialog(dialog, self.frame)
        dialog.deiconify()
        dialog.grab_set()

    def _edit_asset(self, asset_type):
        self.logger.debug("Entered")
        """Edit selected asset"""
        tree_map = {
            'possessions': (self.possessions_tree, self._edit_possession),
            'investments': (self.investments_tree, self._edit_investment),
            'savings': (self.savings_tree, self._edit_savings),
            'loans': (self.loans_tree, self._edit_loan)
        }

        tree_info = tree_map.get(asset_type)
        if not tree_info:
            return

        tree, edit_func = tree_info

        selection = tree.selection()
        if not selection:
            show_warning(self.frame, "No Selection", "Please select an item to edit")
            return

        # Get the item's ID from the tree's tags
        item_id = tree.item(selection[0])['tags'][0] if tree.item(selection[0])['tags'] else None

        if item_id:
            edit_func(int(item_id))
        else:
            show_error(self.frame, "Error", "Could not retrieve item ID")
    
    def _delete_asset(self, asset_type):
        self.logger.debug("Entered")
        """Delete selected asset"""
        tree_map = {
            'possessions': (self.possessions_tree, self.data_manager.delete_possession),
            'investments': (self.investments_tree, self.data_manager.delete_investment),
            'savings': (self.savings_tree, self.data_manager.delete_savings_account),
            'loans': (self.loans_tree, self.data_manager.delete_loan)
        }

        tree_info = tree_map.get(asset_type)
        if not tree_info:
            return

        tree, delete_func = tree_info

        selection = tree.selection()
        if not selection:
            show_warning(self.frame, "No Selection", "Please select an item to delete")
            return

        if not ask_yes_no(self.frame, "Confirm Delete", "Are you sure you want to delete this item?"):
            return

        # Get the item's ID from the tree's tags
        item_id = tree.item(selection[0])['tags'][0] if tree.item(selection[0])['tags'] else None

        if item_id and delete_func(int(item_id)):
            self.refresh_callback()
        else:
            show_error(self.frame, "Error", "Failed to delete item")

    def _add_value_entry(self, asset_type):
        """Add a contribution/payment/value update entry for the selected asset."""
        self.logger.debug(f"Adding value entry for {asset_type}")

        # Map asset types to their treeviews and labels
        type_config = {
            'possession': {
                'tree': self.possessions_tree,
                'title': 'Update Value',
                'label': 'New Current Value ($):',
                'action': 'update_value'
            },
            'investment': {
                'tree': self.investments_tree,
                'title': 'Add Contribution',
                'label': 'Contribution Amount ($):',
                'action': 'add_contribution'
            },
            'savings': {
                'tree': self.savings_tree,
                'title': 'Add Deposit',
                'label': 'Deposit Amount ($):',
                'action': 'add_contribution'
            },
            'loan': {
                'tree': self.loans_tree,
                'title': 'Add Payment',
                'label': 'Payment Amount ($):',
                'action': 'add_contribution'
            }
        }

        config = type_config.get(asset_type)
        if not config:
            return

        tree = config['tree']
        selection = tree.selection()
        if not selection:
            return

        # Get asset info
        item = tree.item(selection[0])
        item_id = item['tags'][0] if item['tags'] else None
        asset_name = item['values'][0] if item['values'] else 'Unknown'

        if not item_id:
            show_error(self.frame, "Error", "Could not retrieve item ID")
            return

        # Create dialog
        dialog = tk.Toplevel(self.frame)
        dialog.title(f"{config['title']} - {asset_name}")
        dialog.transient(self.frame.winfo_toplevel())
        dialog.grab_set()

        # Center dialog
        dialog.update_idletasks()
        width, height = 350, 200
        x = (dialog.winfo_screenwidth() - width) // 2
        y = (dialog.winfo_screenheight() - height) // 2
        dialog.geometry(f"{width}x{height}+{x}+{y}")
        dialog.resizable(False, False)

        frame = ttk.Frame(dialog, padding=20)
        frame.pack(fill='both', expand=True)

        # Date field
        ttk.Label(frame, text="Date:").grid(row=0, column=0, sticky='w', pady=5)
        date_entry = DateEntry(frame, width=15, dateformat='%Y-%m-%d')
        date_entry.grid(row=0, column=1, sticky='w', pady=5, padx=5)

        # Amount field
        ttk.Label(frame, text=config['label']).grid(row=1, column=0, sticky='w', pady=5)
        amount_var = tk.StringVar()
        amount_entry = ttk.Entry(frame, textvariable=amount_var, width=15)
        amount_entry.grid(row=1, column=1, sticky='w', pady=5, padx=5)

        # Notes field
        ttk.Label(frame, text="Notes (optional):").grid(row=2, column=0, sticky='w', pady=5)
        notes_var = tk.StringVar()
        notes_entry = ttk.Entry(frame, textvariable=notes_var, width=25)
        notes_entry.grid(row=2, column=1, sticky='w', pady=5, padx=5)

        def save():
            try:
                amount = float(amount_var.get())
                if amount <= 0:
                    show_error(dialog, "Error", "Amount must be greater than 0")
                    return
            except ValueError:
                show_error(dialog, "Error", "Please enter a valid amount")
                return

            # Get date using get_date() which returns a date object
            date_obj = date_entry.get_date()
            date_formatted = date_obj.strftime("%Y-%m-%d")

            notes = notes_var.get().strip() or None

            if config['action'] == 'update_value':
                # For possessions, directly update the current_value
                success = self.data_manager.update_possession(int(item_id), current_value=amount)
                if success:
                    dialog.destroy()
                    self.refresh_callback()
                else:
                    show_error(dialog, "Error", "Failed to update value")
            else:
                # For investments/savings/loans, add a contribution transaction
                success = self.data_manager.add_transaction(
                    date=date_formatted,
                    amount=amount,
                    description=asset_name,
                    type='Contribution',
                    category=asset_name,
                    notes=notes
                )
                if success:
                    # Also update the current value of the asset
                    if asset_type == 'investment':
                        # Get current value and add contribution
                        inv_df = self.data_manager.get_investments_df()
                        if inv_df is not None and not inv_df.empty:
                            inv = inv_df[inv_df['id'] == int(item_id)]
                            if not inv.empty:
                                new_value = float(inv.iloc[0]['current_value']) + amount
                                self.data_manager.update_investment(int(item_id), current_value=new_value)
                    elif asset_type == 'savings':
                        # Get current balance and add deposit
                        sav_df = self.data_manager.get_savings_accounts_df()
                        if sav_df is not None and not sav_df.empty:
                            sav = sav_df[sav_df['id'] == int(item_id)]
                            if not sav.empty:
                                new_balance = float(sav.iloc[0]['balance']) + amount
                                self.data_manager.update_savings_account(int(item_id), balance=new_balance)
                    elif asset_type == 'loan':
                        # Update loan balance based on all contributions with interest applied
                        self.data_manager.update_loan_balance_from_contributions(int(item_id))

                    dialog.destroy()
                    self.refresh_callback()
                else:
                    show_error(dialog, "Error", "Failed to add entry")

        # Buttons
        btn_frame = ttk.Frame(frame)
        btn_frame.grid(row=3, column=0, columnspan=2, pady=15)

        ttk.Button(btn_frame, text="Save", command=save).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Cancel", command=dialog.destroy).pack(side='left', padx=5)

        amount_entry.focus_set()

    def _edit_possession(self, possession_id):
        self.logger.debug("Entered")
        """Edit possession dialog"""
        # Get current data
        df = self.data_manager.get_possessions_df()
        current = df[df['id'] == possession_id]
        if current.empty:
            show_error(self.frame, "Error", "Possession not found")
            return

        current = current.iloc[0]

        dialog = tk.Toplevel(self.frame)
        dialog.withdraw()
        dialog.title("Edit Possession")
        dialog.transient(self.frame)

        ttk.Label(dialog, text="Name:").grid(row=0, column=0, sticky='e', padx=5, pady=5)
        name_entry = ttk.Entry(dialog, width=30)
        name_entry.grid(row=0, column=1, padx=5, pady=5)
        name_entry.insert(0, current['name'])

        ttk.Label(dialog, text="Category:").grid(row=1, column=0, sticky='e', padx=5, pady=5)
        category_var = tk.StringVar(value=current['category'])
        category_combo = ttk.Combobox(dialog, textvariable=category_var, width=27,
                                     values=['Vehicle', 'Real Estate', 'Electronics',
                                            'Jewelry', 'Furniture', 'Collectibles', 'Other'])
        category_combo.grid(row=1, column=1, padx=5, pady=5)

        ttk.Label(dialog, text="Purchase Date:").grid(row=2, column=0, sticky='e', padx=5, pady=5)
        date_entry = DateEntry(dialog, width=27, dateformat='%Y-%m-%d')
        date_entry.grid(row=2, column=1, padx=5, pady=5)
        if current['purchase_date']:
            date_entry.entry.delete(0, 'end')
            date_entry.entry.insert(0, current['purchase_date'])

        ttk.Label(dialog, text="Purchase Price:").grid(row=3, column=0, sticky='e', padx=5, pady=5)
        purchase_entry = ttk.Entry(dialog, width=30)
        purchase_entry.grid(row=3, column=1, padx=5, pady=5)
        purchase_entry.insert(0, str(current['purchase_price']))

        ttk.Label(dialog, text="Current Value:").grid(row=4, column=0, sticky='e', padx=5, pady=5)
        value_entry = ttk.Entry(dialog, width=30)
        value_entry.grid(row=4, column=1, padx=5, pady=5)
        value_entry.insert(0, str(current['current_value']))

        ttk.Label(dialog, text="Notes:").grid(row=5, column=0, sticky='ne', padx=5, pady=5)
        notes_text = tk.Text(dialog, width=30, height=4)
        notes_text.grid(row=5, column=1, padx=5, pady=5)
        notes_text.insert(1.0, current['notes'] or '')

        def save():
            self.logger.debug("Entered")
            result = self.data_manager.update_possession(
                possession_id=possession_id,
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
                show_error(dialog, "Error", "Failed to update possession")

        ttk.Button(dialog, text="Save", command=save).grid(row=6, column=0, columnspan=2, pady=10)
        center_dialog(dialog, self.frame)
        dialog.deiconify()
        dialog.grab_set()

    def _edit_investment(self, investment_id):
        self.logger.debug("Entered")
        """Edit investment dialog"""
        # Get current data
        df = self.data_manager.get_investments_df()
        current = df[df['id'] == investment_id]
        if current.empty:
            show_error(self.frame, "Error", "Investment not found")
            return

        current = current.iloc[0]

        dialog = tk.Toplevel(self.frame)
        dialog.withdraw()
        dialog.title("Edit Investment")
        dialog.transient(self.frame)

        ttk.Label(dialog, text="Account Name:").grid(row=0, column=0, sticky='e', padx=5, pady=5)
        name_entry = ttk.Entry(dialog, width=30)
        name_entry.grid(row=0, column=1, padx=5, pady=5)
        name_entry.insert(0, current['name'])

        ttk.Label(dialog, text="Type:").grid(row=1, column=0, sticky='e', padx=5, pady=5)
        type_var = tk.StringVar(value=current['type'])
        type_combo = ttk.Combobox(dialog, textvariable=type_var, width=27,
                                 values=['401k', 'IRA', 'Roth IRA', 'Brokerage',
                                        'Stocks', 'Bonds', 'Mutual Funds', 'ETF', 'Crypto', 'Other'])
        type_combo.grid(row=1, column=1, padx=5, pady=5)

        ttk.Label(dialog, text="Acquisition Date:").grid(row=2, column=0, sticky='e', padx=5, pady=5)
        date_entry = DateEntry(dialog, width=27, dateformat='%Y-%m-%d')
        date_entry.grid(row=2, column=1, padx=5, pady=5)
        if current['acquisition_date']:
            date_entry.entry.delete(0, 'end')
            date_entry.entry.insert(0, current['acquisition_date'])

        ttk.Label(dialog, text="Initial Investment:").grid(row=3, column=0, sticky='e', padx=5, pady=5)
        initial_entry = ttk.Entry(dialog, width=30)
        initial_entry.grid(row=3, column=1, padx=5, pady=5)
        initial_entry.insert(0, str(current['initial_investment']))

        ttk.Label(dialog, text="Current Value:").grid(row=4, column=0, sticky='e', padx=5, pady=5)
        value_entry = ttk.Entry(dialog, width=30)
        value_entry.grid(row=4, column=1, padx=5, pady=5)
        value_entry.insert(0, str(current['current_value']))

        ttk.Label(dialog, text="Return Rate (%):").grid(row=5, column=0, sticky='e', padx=5, pady=5)
        rate_entry = ttk.Entry(dialog, width=30)
        rate_entry.grid(row=5, column=1, padx=5, pady=5)
        rate_entry.insert(0, str(current['return_rate']))

        ttk.Label(dialog, text="Monthly Contribution:").grid(row=6, column=0, sticky='e', padx=5, pady=5)
        contrib_entry = ttk.Entry(dialog, width=30)
        contrib_entry.grid(row=6, column=1, padx=5, pady=5)
        contrib_entry.insert(0, str(current.get('monthly_contribution', 0) or 0))

        ttk.Label(dialog, text="Notes:").grid(row=7, column=0, sticky='ne', padx=5, pady=5)
        notes_text = tk.Text(dialog, width=30, height=3)
        notes_text.grid(row=7, column=1, padx=5, pady=5)
        notes_text.insert(1.0, current['notes'] or '')

        def save():
            self.logger.debug("Entered")
            result = self.data_manager.update_investment(
                investment_id=investment_id,
                name=name_entry.get(),
                type=type_var.get(),
                initial_investment=float(initial_entry.get() or 0),
                current_value=float(value_entry.get() or 0),
                return_rate=float(rate_entry.get() or 0),
                acquisition_date=date_entry.get_date().strftime("%Y-%m-%d"),
                monthly_contribution=float(contrib_entry.get() or 0),
                notes=notes_text.get(1.0, tk.END).strip()
            )

            if result:
                self.refresh_callback()
                dialog.destroy()
            else:
                show_error(dialog, "Error", "Failed to update investment")

        ttk.Button(dialog, text="Save", command=save).grid(row=8, column=0, columnspan=2, pady=10)
        center_dialog(dialog, self.frame)
        dialog.deiconify()
        dialog.grab_set()

    def _edit_savings(self, account_id):
        self.logger.debug("Entered")
        """Edit savings account dialog"""
        # Get current data
        df = self.data_manager.get_savings_accounts_df()
        current = df[df['id'] == account_id]
        if current.empty:
            show_error(self.frame, "Error", "Savings account not found")
            return

        current = current.iloc[0]

        dialog = tk.Toplevel(self.frame)
        dialog.withdraw()
        dialog.title("Edit Savings Account")
        dialog.transient(self.frame)

        ttk.Label(dialog, text="Account Name:").grid(row=0, column=0, sticky='e', padx=5, pady=5)
        name_entry = ttk.Entry(dialog, width=30)
        name_entry.grid(row=0, column=1, padx=5, pady=5)
        name_entry.insert(0, current['name'])

        ttk.Label(dialog, text="Bank:").grid(row=1, column=0, sticky='e', padx=5, pady=5)
        bank_entry = ttk.Entry(dialog, width=30)
        bank_entry.grid(row=1, column=1, padx=5, pady=5)
        bank_entry.insert(0, current['bank'] or '')

        ttk.Label(dialog, text="Opened Date:").grid(row=2, column=0, sticky='e', padx=5, pady=5)
        date_entry = DateEntry(dialog, width=27, dateformat='%Y-%m-%d')
        date_entry.grid(row=2, column=1, padx=5, pady=5)
        if current['opened_date']:
            date_entry.entry.delete(0, 'end')
            date_entry.entry.insert(0, current['opened_date'])

        ttk.Label(dialog, text="Balance:").grid(row=3, column=0, sticky='e', padx=5, pady=5)
        balance_entry = ttk.Entry(dialog, width=30)
        balance_entry.grid(row=3, column=1, padx=5, pady=5)
        balance_entry.insert(0, str(current['balance']))

        ttk.Label(dialog, text="Interest Rate (%):").grid(row=4, column=0, sticky='e', padx=5, pady=5)
        rate_entry = ttk.Entry(dialog, width=30)
        rate_entry.grid(row=4, column=1, padx=5, pady=5)
        rate_entry.insert(0, str(current['interest_rate']))

        ttk.Label(dialog, text="Account Type:").grid(row=5, column=0, sticky='e', padx=5, pady=5)
        type_var = tk.StringVar(value=current['account_type'] or '')
        type_combo = ttk.Combobox(dialog, textvariable=type_var, width=27,
                                 values=['Savings', 'High-Yield Savings', 'Money Market',
                                        'CD', 'Checking', 'Other'])
        type_combo.grid(row=5, column=1, padx=5, pady=5)

        ttk.Label(dialog, text="Monthly Contribution:").grid(row=6, column=0, sticky='e', padx=5, pady=5)
        contrib_entry = ttk.Entry(dialog, width=30)
        contrib_entry.grid(row=6, column=1, padx=5, pady=5)
        contrib_entry.insert(0, str(current.get('monthly_contribution', 0) or 0))

        ttk.Label(dialog, text="Notes:").grid(row=7, column=0, sticky='ne', padx=5, pady=5)
        notes_text = tk.Text(dialog, width=30, height=3)
        notes_text.grid(row=7, column=1, padx=5, pady=5)
        notes_text.insert(1.0, current['notes'] or '')

        def save():
            self.logger.debug("Entered")
            result = self.data_manager.update_savings_account(
                account_id=account_id,
                name=name_entry.get(),
                bank=bank_entry.get(),
                balance=float(balance_entry.get() or 0),
                interest_rate=float(rate_entry.get() or 0),
                account_type=type_var.get(),
                opened_date=date_entry.get_date().strftime("%Y-%m-%d"),
                monthly_contribution=float(contrib_entry.get() or 0),
                notes=notes_text.get(1.0, tk.END).strip()
            )

            if result:
                self.refresh_callback()
                dialog.destroy()
            else:
                show_error(dialog, "Error", "Failed to update savings account")

        ttk.Button(dialog, text="Save", command=save).grid(row=8, column=0, columnspan=2, pady=10)

        center_dialog(dialog, self.frame)
        dialog.deiconify()
        dialog.grab_set()

    def _edit_loan(self, loan_id):
        self.logger.debug("Entered")
        """Edit loan dialog"""
        # Get current data
        df = self.data_manager.get_loans_df()
        current = df[df['id'] == loan_id]
        if current.empty:
            show_error(self.frame, "Error", "Loan not found")
            return

        current = current.iloc[0]

        dialog = tk.Toplevel(self.frame)
        dialog.withdraw()
        dialog.title("Edit Loan")
        dialog.transient(self.frame)

        ttk.Label(dialog, text="Loan Name:").grid(row=0, column=0, sticky='e', padx=5, pady=5)
        name_entry = ttk.Entry(dialog, width=30)
        name_entry.grid(row=0, column=1, padx=5, pady=5)
        name_entry.insert(0, current['name'])

        ttk.Label(dialog, text="Type:").grid(row=1, column=0, sticky='e', padx=5, pady=5)
        type_var = tk.StringVar(value=current['type'])
        type_combo = ttk.Combobox(dialog, textvariable=type_var, width=27,
                                 values=['Mortgage', 'Auto Loan', 'Student Loan',
                                        'Personal Loan', 'Credit Card', 'Other'])
        type_combo.grid(row=1, column=1, padx=5, pady=5)

        ttk.Label(dialog, text="Origination Date:").grid(row=2, column=0, sticky='e', padx=5, pady=5)
        date_entry = DateEntry(dialog, width=27, dateformat='%Y-%m-%d')
        date_entry.grid(row=2, column=1, padx=5, pady=5)
        if current['origination_date']:
            date_entry.entry.delete(0, 'end')
            date_entry.entry.insert(0, current['origination_date'])

        ttk.Label(dialog, text="Original Amount:").grid(row=3, column=0, sticky='e', padx=5, pady=5)
        original_entry = ttk.Entry(dialog, width=30)
        original_entry.grid(row=3, column=1, padx=5, pady=5)
        original_entry.insert(0, str(current['original_amount']))

        ttk.Label(dialog, text="Remaining Balance:").grid(row=4, column=0, sticky='e', padx=5, pady=5)
        balance_entry = ttk.Entry(dialog, width=30)
        balance_entry.grid(row=4, column=1, padx=5, pady=5)
        balance_entry.insert(0, str(current['remaining_balance']))

        ttk.Label(dialog, text="Interest Rate (%):").grid(row=5, column=0, sticky='e', padx=5, pady=5)
        rate_entry = ttk.Entry(dialog, width=30)
        rate_entry.grid(row=5, column=1, padx=5, pady=5)
        rate_entry.insert(0, str(current['interest_rate']))

        ttk.Label(dialog, text="Monthly Payment:").grid(row=6, column=0, sticky='e', padx=5, pady=5)
        payment_entry = ttk.Entry(dialog, width=30)
        payment_entry.grid(row=6, column=1, padx=5, pady=5)
        payment_entry.insert(0, str(current['monthly_payment']))

        ttk.Label(dialog, text="Monthly Contribution:").grid(row=7, column=0, sticky='e', padx=5, pady=5)
        contrib_entry = ttk.Entry(dialog, width=30)
        contrib_entry.grid(row=7, column=1, padx=5, pady=5)
        contrib_entry.insert(0, str(current.get('monthly_contribution', 0) or 0))

        ttk.Label(dialog, text="Notes:").grid(row=8, column=0, sticky='ne', padx=5, pady=5)
        notes_text = tk.Text(dialog, width=30, height=3)
        notes_text.grid(row=8, column=1, padx=5, pady=5)
        notes_text.insert(1.0, current['notes'] or '')

        def save():
            self.logger.debug("Entered")
            result = self.data_manager.update_loan(
                loan_id=loan_id,
                name=name_entry.get(),
                type=type_var.get(),
                original_amount=float(original_entry.get() or 0),
                remaining_balance=float(balance_entry.get() or 0),
                interest_rate=float(rate_entry.get() or 0),
                monthly_payment=float(payment_entry.get() or 0),
                monthly_contribution=float(contrib_entry.get() or 0),
                origination_date=date_entry.get_date().strftime("%Y-%m-%d"),
                notes=notes_text.get(1.0, tk.END).strip()
            )

            if result:
                self.refresh_callback()
                dialog.destroy()
            else:
                show_error(dialog, "Error", "Failed to update loan")

        ttk.Button(dialog, text="Save", command=save).grid(row=9, column=0, columnspan=2, pady=10)

        center_dialog(dialog, self.frame)
        dialog.deiconify()
        dialog.grab_set()

    def update_display(self):
        self.logger.debug("Entered")
        """Update all displays"""
        # Update summary using net worth calculation
        net_worth_data = self.data_manager.get_net_worth()
        total_assets = net_worth_data['total_assets']
        total_debt = net_worth_data['total_liabilities']
        net_worth = net_worth_data['net_worth']

        self.total_assets_label.config(text=f"Total Assets: ${total_assets:,.2f}")
        self.total_debt_label.config(text=f"Total Liabilities: ${total_debt:,.2f}")

        net_color = 'green' if net_worth >= 0 else 'red'
        self.net_worth_label.config(text=f"Assets-Liabilities: ${net_worth:,.2f}", foreground=net_color)

        # Update possessions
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

        # Update investments
        for item in self.investments_tree.get_children():
            self.investments_tree.delete(item)

        investments_df = self.data_manager.get_investments_df()
        for _, row in investments_df.iterrows():
            monthly_contrib = row.get('monthly_contribution', 0) or 0
            self.investments_tree.insert('', 'end', tags=(str(row['id']),), values=(
                row['name'],
                row['type'],
                row['acquisition_date'] or '',
                f"${row['initial_investment']:,.2f}",
                f"${row['current_value']:,.2f}",
                f"{row['return_rate']:.2f}%",
                f"${monthly_contrib:,.2f}",
                row['notes']
            ))

        # Update savings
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

        # Update loans
        for item in self.loans_tree.get_children():
            self.loans_tree.delete(item)

        loans_df = self.data_manager.get_loans_df()
        for _, row in loans_df.iterrows():
            monthly_contrib = row.get('monthly_contribution', 0) or 0
            # Get effective balance with accrued interest and update stored remaining_balance
            effective_balance = self.data_manager.update_loan_balance_from_contributions(row['id'])

            # Calculate interest accrued since last payment
            interest_accrued = self._calculate_loan_interest_accrued(row, effective_balance)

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

        # Update chart dropdowns and charts
        self._populate_possession_selector()
        self._populate_investment_selector()
        self._populate_savings_selector()
        self._populate_loan_selector()
        self._update_possessions_chart()
        self._update_investment_chart()
        self._update_savings_chart()
        self._update_loan_chart()

    def _calculate_loan_interest_accrued(self, loan_row, current_balance):
        """Calculate interest accrued on a loan since the last payment date"""
        from datetime import datetime

        interest_rate = loan_row.get('interest_rate', 0) or 0
        if interest_rate <= 0 or current_balance <= 0:
            return 0.0

        monthly_rate = (interest_rate / 100) / 12

        # Get the last payment date from asset history
        loan_id = loan_row['id']
        history_df = self.data_manager.get_asset_history('loan', loan_id)

        if not history_df.empty:
            # Parse dates and get the most recent payment date
            history_df = history_df.copy()
            history_df['parsed_date'] = self._safe_parse_dates(history_df['record_date'])
            history_df = history_df.dropna(subset=['parsed_date'])

            if not history_df.empty:
                last_payment_date = history_df['parsed_date'].max()
            else:
                # No valid payment dates, use origination date
                if pd.notna(loan_row.get('origination_date')):
                    parsed = self._safe_parse_dates(pd.Series([loan_row['origination_date']]))
                    last_payment_date = parsed.iloc[0] if pd.notna(parsed.iloc[0]) else None
                else:
                    last_payment_date = None
        else:
            # No payments, use origination date
            if pd.notna(loan_row.get('origination_date')):
                parsed = self._safe_parse_dates(pd.Series([loan_row['origination_date']]))
                last_payment_date = parsed.iloc[0] if pd.notna(parsed.iloc[0]) else None
            else:
                last_payment_date = None

        if last_payment_date is None:
            return 0.0

        # Calculate interest from last payment date to today
        today = datetime.now()
        days_elapsed = (today - last_payment_date).days

        if days_elapsed <= 0:
            return 0.0

        months_elapsed = days_elapsed / 30.44  # Average days per month

        # Compound interest calculation
        interest_accrued = current_balance * ((1 + monthly_rate) ** months_elapsed - 1)

        return interest_accrued

    def _populate_possession_selector(self):
        """Populate possession history dropdown"""
        assets = self.data_manager.get_asset_names_for_type('possession')
        options = ['All Possessions'] + [a['name'] for a in assets]
        self.possession_history_combo['values'] = options
        if self.possession_history_var.get() not in options:
            self.possession_history_var.set('All Possessions')

    def _populate_investment_selector(self):
        """Populate investment history dropdown"""
        assets = self.data_manager.get_asset_names_for_type('investment')
        options = ['All Investments'] + [a['name'] for a in assets]
        self.investment_history_combo['values'] = options
        if self.investment_history_var.get() not in options:
            self.investment_history_var.set('All Investments')

    def _populate_savings_selector(self):
        """Populate savings history dropdown"""
        assets = self.data_manager.get_asset_names_for_type('savings')
        options = ['All Savings'] + [a['name'] for a in assets]
        self.savings_history_combo['values'] = options
        if self.savings_history_var.get() not in options:
            self.savings_history_var.set('All Savings')

    def _populate_loan_selector(self):
        """Populate loan history dropdown"""
        assets = self.data_manager.get_asset_names_for_type('loan')
        options = ['All Loans'] + [a['name'] for a in assets]
        self.loan_history_combo['values'] = options
        if self.loan_history_var.get() not in options:
            self.loan_history_var.set('All Loans')

    def _update_investment_chart(self):
        """Update investment growth chart based on selection"""
        self.investment_ax.clear()
        self.investment_ax.set_facecolor("#1e1e1e")

        # Recreate tooltip annotation after clear
        self.investment_tooltip = self.investment_ax.annotate(
            "", xy=(0, 0), xytext=(15, 15), textcoords="offset points",
            bbox=dict(boxstyle="round,pad=0.5", facecolor="#2b2b2b", edgecolor="gray", alpha=0.9),
            fontsize=9, color="white", visible=False, zorder=100
        )

        selected = self.investment_history_var.get()
        investments_df = self.data_manager.get_investments_df()

        try:
            if selected == 'All Investments':
                df = self.data_manager.get_all_assets_history('investment')
                title = "All Investments - Value Over Time"
                value_col = 'total_value'
                # Get total initial investment and earliest acquisition date
                initial_value = investments_df['initial_investment'].sum() if not investments_df.empty else 0
                if not investments_df.empty and investments_df['acquisition_date'].notna().any():
                    parsed_dates = self._safe_parse_dates(investments_df['acquisition_date'])
                    valid_dates = parsed_dates.dropna()
                    start_date = valid_dates.min() if not valid_dates.empty else None
                else:
                    start_date = None
            else:
                # Find asset ID by name
                assets = self.data_manager.get_asset_names_for_type('investment')
                asset_id = next((a['id'] for a in assets if a['name'] == selected), None)
                if asset_id is None:
                    self.investment_chart_data = {'dates': [], 'values': [], 'contributions': []}
                    self._show_no_data_message(self.investment_ax, self.investment_canvas)
                    return
                df = self.data_manager.get_asset_history('investment', asset_id)
                title = f"{selected} - Value Over Time"
                value_col = 'value'
                # Get initial investment and acquisition date for this specific investment
                inv_row = investments_df[investments_df['id'] == asset_id]
                initial_value = inv_row['initial_investment'].iloc[0] if not inv_row.empty else 0
                if not inv_row.empty and pd.notna(inv_row['acquisition_date'].iloc[0]):
                    parsed_date = self._safe_parse_dates(pd.Series([inv_row['acquisition_date'].iloc[0]]))
                    start_date = parsed_date.iloc[0] if pd.notna(parsed_date.iloc[0]) else None
                else:
                    start_date = None

            # Build date/value/contribution series starting from acquisition date with initial value
            all_dates = []
            all_values = []
            all_contributions = []

            if start_date is not None and initial_value > 0:
                all_dates.append(start_date)
                all_values.append(initial_value)
                all_contributions.append(initial_value)  # Initial investment as first contribution

            if not df.empty:
                # Parse transaction dates and sort by date
                df = df.copy()
                df['parsed_date'] = self._safe_parse_dates(df['record_date'])
                df = df.dropna(subset=['parsed_date']).sort_values('parsed_date')

                if not df.empty:
                    tx_dates = df['parsed_date'].tolist()
                    tx_values = df[value_col].tolist()
                    # Calculate cumulative values starting from initial
                    cumulative = initial_value
                    for i, val in enumerate(tx_values):
                        cumulative += val
                        all_dates.append(tx_dates[i])
                        all_values.append(cumulative)
                        all_contributions.append(val)

            if not all_dates:
                # No transaction history but we have initial value - show current value
                if initial_value > 0:
                    all_dates = [datetime.now()]
                    all_values = [initial_value]
                    all_contributions = [initial_value]
                else:
                    self.investment_chart_data = {'dates': [], 'values': [], 'contributions': []}
                    self._show_no_data_message(self.investment_ax, self.investment_canvas)
                    return

            # Store chart data for tooltip
            self.investment_chart_data = {
                'dates': all_dates,
                'values': all_values,
                'contributions': all_contributions
            }

            # Convert dates to matplotlib date numbers for proper time axis
            import matplotlib.dates as mdates
            dates = pd.Series(all_dates)
            values = pd.Series(all_values)
            date_nums = mdates.date2num(pd.to_datetime(dates))

            self.investment_ax.plot(date_nums, values, 'lime', linewidth=2, drawstyle='steps-post')
            self.investment_ax.fill_between(date_nums, values, alpha=0.3, color='lime', step='post')

            # Configure x-axis as date axis
            self.investment_ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m-%d'))
            self.investment_ax.xaxis.set_major_locator(mdates.AutoDateLocator())
            self.investment_fig.autofmt_xdate(rotation=30)

            # Add reference line for initial value
            if initial_value > 0:
                self.investment_ax.axhline(y=initial_value, color='white', linestyle='--', linewidth=1,
                                           label=f'Initial: ${initial_value:,.0f}', alpha=0.5)
                self.investment_ax.legend(facecolor='#2e2e2e', edgecolor='wheat', labelcolor='wheat', fontsize=8)

            # Styling
            self.investment_ax.set_title(title, fontsize=11, fontweight='bold', color='wheat')
            self.investment_ax.set_xlabel("Date", color='wheat', fontsize=9)
            self.investment_ax.set_ylabel("Value ($)", color='wheat', fontsize=9)
            self.investment_ax.tick_params(colors='wheat', labelsize=8)
            self.investment_ax.grid(True, alpha=0.3, color='gray')
            for spine in self.investment_ax.spines.values():
                spine.set_color('wheat')

            self.investment_fig.tight_layout()
            self.investment_canvas.draw()
        except Exception as e:
            self.logger.error(f"Error updating investment chart: {e}")
            self.investment_chart_data = {'dates': [], 'values': [], 'contributions': []}
            self._show_no_data_message(self.investment_ax, self.investment_canvas)

    def _update_savings_chart(self):
        """Update savings balance chart based on selection"""
        self.savings_ax.clear()
        self.savings_ax.set_facecolor("#1e1e1e")

        # Recreate tooltip annotation after clear
        self.savings_tooltip = self.savings_ax.annotate(
            "", xy=(0, 0), xytext=(15, 15), textcoords="offset points",
            bbox=dict(boxstyle="round,pad=0.5", facecolor="#2b2b2b", edgecolor="gray", alpha=0.9),
            fontsize=9, color="white", visible=False, zorder=100
        )

        selected = self.savings_history_var.get()
        savings_df = self.data_manager.get_savings_accounts_df()

        try:
            if selected == 'All Savings':
                df = self.data_manager.get_all_assets_history('savings')
                title = "All Savings - Balance Over Time"
                value_col = 'total_value'
                # Get total current balance and earliest opened date
                current_balance = savings_df['balance'].sum() if not savings_df.empty else 0
                if not savings_df.empty and savings_df['opened_date'].notna().any():
                    parsed_dates = self._safe_parse_dates(savings_df['opened_date'])
                    valid_dates = parsed_dates.dropna()
                    start_date = valid_dates.min() if not valid_dates.empty else None
                else:
                    start_date = None
            else:
                assets = self.data_manager.get_asset_names_for_type('savings')
                asset_id = next((a['id'] for a in assets if a['name'] == selected), None)
                if asset_id is None:
                    self.savings_chart_data = {'dates': [], 'values': [], 'contributions': []}
                    self._show_no_data_message(self.savings_ax, self.savings_canvas)
                    return
                df = self.data_manager.get_asset_history('savings', asset_id)
                title = f"{selected} - Balance Over Time"
                value_col = 'value'
                # Get current balance and opened date for this specific account
                sav_row = savings_df[savings_df['id'] == asset_id]
                current_balance = sav_row['balance'].iloc[0] if not sav_row.empty else 0
                if not sav_row.empty and pd.notna(sav_row['opened_date'].iloc[0]):
                    parsed_date = self._safe_parse_dates(pd.Series([sav_row['opened_date'].iloc[0]]))
                    start_date = parsed_date.iloc[0] if pd.notna(parsed_date.iloc[0]) else None
                else:
                    start_date = None

            # Build date/value/contribution series
            all_dates = []
            all_values = []
            all_contributions = []

            # Calculate starting balance (current balance minus all contributions)
            total_contributions = df[value_col].sum() if not df.empty else 0
            initial_balance = max(0, current_balance - total_contributions)

            if start_date is not None:
                all_dates.append(start_date)
                all_values.append(initial_balance)
                all_contributions.append(initial_balance)  # Initial deposit

            if not df.empty:
                # Parse transaction dates and sort by date
                df = df.copy()
                df['parsed_date'] = self._safe_parse_dates(df['record_date'])
                df = df.dropna(subset=['parsed_date']).sort_values('parsed_date')

                if not df.empty:
                    tx_dates = df['parsed_date'].tolist()
                    tx_values = df[value_col].tolist()
                    # Calculate cumulative values starting from initial balance
                    cumulative = initial_balance
                    for i, val in enumerate(tx_values):
                        cumulative += val
                        all_dates.append(tx_dates[i])
                        all_values.append(cumulative)
                        all_contributions.append(val)

            if not all_dates:
                # No transaction history - show current balance
                if current_balance > 0:
                    all_dates = [datetime.now()]
                    all_values = [current_balance]
                    all_contributions = [current_balance]
                else:
                    self.savings_chart_data = {'dates': [], 'values': [], 'contributions': []}
                    self._show_no_data_message(self.savings_ax, self.savings_canvas)
                    return

            # Store chart data for tooltip
            self.savings_chart_data = {
                'dates': all_dates,
                'values': all_values,
                'contributions': all_contributions
            }

            # Convert dates to matplotlib date numbers for proper time axis
            import matplotlib.dates as mdates
            dates = pd.Series(all_dates)
            values = pd.Series(all_values)
            date_nums = mdates.date2num(pd.to_datetime(dates))

            self.savings_ax.plot(date_nums, values, '#00F5D4', linewidth=2, drawstyle='steps-post')
            self.savings_ax.fill_between(date_nums, values, alpha=0.3, color='#00F5D4', step='post')

            # Configure x-axis as date axis
            self.savings_ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m-%d'))
            self.savings_ax.xaxis.set_major_locator(mdates.AutoDateLocator())
            self.savings_fig.autofmt_xdate(rotation=30)

            # Add reference line for initial balance if we have one
            if initial_balance > 0 and len(all_values) > 1:
                self.savings_ax.axhline(y=initial_balance, color='white', linestyle='--', linewidth=1,
                                        label=f'Initial: ${initial_balance:,.0f}', alpha=0.5)
                self.savings_ax.legend(facecolor='#2e2e2e', edgecolor='wheat', labelcolor='wheat', fontsize=8)

            self.savings_ax.set_title(title, fontsize=11, fontweight='bold', color='wheat')
            self.savings_ax.set_xlabel("Date", color='wheat', fontsize=9)
            self.savings_ax.set_ylabel("Balance ($)", color='wheat', fontsize=9)
            self.savings_ax.tick_params(colors='wheat', labelsize=8)
            self.savings_ax.grid(True, alpha=0.3, color='gray')
            for spine in self.savings_ax.spines.values():
                spine.set_color('wheat')

            self.savings_fig.tight_layout()
            self.savings_canvas.draw()
        except Exception as e:
            self.logger.error(f"Error updating savings chart: {e}")
            self.savings_chart_data = {'dates': [], 'values': [], 'contributions': []}
            self._show_no_data_message(self.savings_ax, self.savings_canvas)

    def _update_loan_chart(self):
        """Update loan payoff progress chart based on selection"""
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
                # Get total original amount and earliest origination date for all loans
                original_amount = loans_df['original_amount'].sum() if not loans_df.empty else 0
                if not loans_df.empty and loans_df['origination_date'].notna().any():
                    parsed_dates = self._safe_parse_dates(loans_df['origination_date'])
                    valid_dates = parsed_dates.dropna()
                    origination_date = valid_dates.min() if not valid_dates.empty else None
                else:
                    origination_date = None
            else:
                assets = self.data_manager.get_asset_names_for_type('loan')
                asset_id = next((a['id'] for a in assets if a['name'] == selected), None)
                if asset_id is None:
                    self.loan_chart_data = {'dates': [], 'values': [], 'payments': []}
                    self._show_no_data_message(self.loan_ax, self.loan_canvas)
                    return
                df = self.data_manager.get_asset_history('loan', asset_id)
                title = f"{selected} - Payoff Progress"
                value_col = 'value'
                # Get original amount and origination date for this specific loan
                loan_row = loans_df[loans_df['id'] == asset_id]
                original_amount = loan_row['original_amount'].iloc[0] if not loan_row.empty else 0
                if not loan_row.empty and pd.notna(loan_row['origination_date'].iloc[0]):
                    parsed_date = self._safe_parse_dates(pd.Series([loan_row['origination_date'].iloc[0]]))
                    origination_date = parsed_date.iloc[0] if pd.notna(parsed_date.iloc[0]) else None
                else:
                    origination_date = None

            # Build date/balance/payment series starting from origination date
            # Account for interest accrual between payments
            all_dates = []
            all_balances = []
            all_payments = []

            # Get interest rate for calculating accrual between payments
            if selected == 'All Loans':
                # For all loans, use weighted average interest rate or 0 if not available
                if not loans_df.empty and 'interest_rate' in loans_df.columns:
                    total_amount = loans_df['original_amount'].sum()
                    if total_amount > 0:
                        interest_rate = (loans_df['original_amount'] * loans_df['interest_rate'].fillna(0)).sum() / total_amount
                    else:
                        interest_rate = 0
                else:
                    interest_rate = 0
            else:
                # Get interest rate for this specific loan
                loan_row = loans_df[loans_df['id'] == asset_id]
                interest_rate = loan_row['interest_rate'].iloc[0] if not loan_row.empty and 'interest_rate' in loan_row.columns else 0
                interest_rate = interest_rate if pd.notna(interest_rate) else 0

            # Calculate monthly interest rate
            monthly_rate = (interest_rate / 100) / 12 if interest_rate > 0 else 0

            if origination_date is not None:
                # Start with origination date at original amount
                all_dates.append(origination_date)
                all_balances.append(original_amount)
                all_payments.append(0)  # No payment at origination

                if not df.empty:
                    # Parse and sort by date
                    df = df.copy()
                    df['parsed_date'] = self._safe_parse_dates(df['record_date'])
                    df = df.dropna(subset=['parsed_date']).sort_values('parsed_date')

                    if not df.empty:
                        tx_dates = df['parsed_date'].tolist()
                        tx_values = df[value_col].tolist()

                        # Track balance with interest accrual between payments
                        current_balance = original_amount
                        last_date = origination_date

                        for i, val in enumerate(tx_values):
                            payment_date = tx_dates[i]

                            # Calculate interest accrued since last date
                            if monthly_rate > 0 and last_date is not None:
                                # Calculate months between dates (can be fractional)
                                days_elapsed = (payment_date - last_date).days
                                months_elapsed = days_elapsed / 30.44  # Average days per month

                                # Compound interest for elapsed period
                                if months_elapsed > 0:
                                    accrued_interest = current_balance * ((1 + monthly_rate) ** months_elapsed - 1)
                                    current_balance += accrued_interest

                            # Apply payment to balance
                            current_balance = max(0, current_balance - val)

                            all_dates.append(payment_date)
                            all_balances.append(current_balance)
                            all_payments.append(val)

                            last_date = payment_date

                # Add "today" point with interest accrued since last payment
                from datetime import datetime
                today = datetime.now()
                if all_dates and current_balance > 0 and monthly_rate > 0:
                    days_elapsed = (today - last_date).days
                    if days_elapsed > 0:
                        months_elapsed = days_elapsed / 30.44
                        accrued_interest = current_balance * ((1 + monthly_rate) ** months_elapsed - 1)
                        current_balance += accrued_interest
                        all_dates.append(today)
                        all_balances.append(current_balance)
                        all_payments.append(0)

                dates = pd.Series(all_dates)
                remaining_balance = pd.Series(all_balances)
            elif not df.empty:
                # No origination date, just show payments with interest
                df = df.copy()
                df['parsed_date'] = self._safe_parse_dates(df['record_date'])
                df = df.dropna(subset=['parsed_date']).sort_values('parsed_date')

                if df.empty:
                    self.loan_chart_data = {'dates': [], 'values': [], 'payments': []}
                    self._show_no_data_message(self.loan_ax, self.loan_canvas)
                    return

                tx_dates = df['parsed_date'].tolist()
                tx_values = df[value_col].tolist()

                # Track balance with interest accrual between payments
                current_balance = original_amount
                last_date = tx_dates[0] if tx_dates else None

                for i, val in enumerate(tx_values):
                    payment_date = tx_dates[i]

                    # Calculate interest accrued since last date (skip for first payment)
                    if monthly_rate > 0 and last_date is not None and i > 0:
                        days_elapsed = (payment_date - last_date).days
                        months_elapsed = days_elapsed / 30.44

                        if months_elapsed > 0:
                            accrued_interest = current_balance * ((1 + monthly_rate) ** months_elapsed - 1)
                            current_balance += accrued_interest

                    # Apply payment to balance
                    current_balance = max(0, current_balance - val)

                    all_dates.append(payment_date)
                    all_balances.append(current_balance)
                    all_payments.append(val)

                    last_date = payment_date

                # Add "today" point with interest accrued since last payment
                from datetime import datetime
                today = datetime.now()
                if all_dates and current_balance > 0 and monthly_rate > 0:
                    days_elapsed = (today - last_date).days
                    if days_elapsed > 0:
                        months_elapsed = days_elapsed / 30.44
                        accrued_interest = current_balance * ((1 + monthly_rate) ** months_elapsed - 1)
                        current_balance += accrued_interest
                        all_dates.append(today)
                        all_balances.append(current_balance)
                        all_payments.append(0)

                dates = pd.Series(all_dates)
                remaining_balance = pd.Series(all_balances)
            else:
                self.loan_chart_data = {'dates': [], 'values': [], 'payments': []}
                self._show_no_data_message(self.loan_ax, self.loan_canvas)
                return

            # Store chart data for tooltip
            self.loan_chart_data = {
                'dates': all_dates,
                'values': all_balances,
                'payments': all_payments
            }

            # Convert dates to matplotlib date numbers for proper time axis
            import matplotlib.dates as mdates
            # Ensure dates are proper datetime objects for matplotlib
            date_nums = mdates.date2num(pd.to_datetime(dates))

            # Plot remaining balance using numeric dates
            self.loan_ax.plot(date_nums, remaining_balance, 'cyan', linewidth=2, drawstyle='steps-post', label='Remaining Balance')
            self.loan_ax.fill_between(date_nums, remaining_balance, alpha=0.3, color='cyan', step='post')

            # Configure x-axis as date axis
            self.loan_ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m-%d'))
            self.loan_ax.xaxis.set_major_locator(mdates.AutoDateLocator())
            self.loan_fig.autofmt_xdate(rotation=30)

            # Add original amount reference line
            if original_amount > 0:
                self.loan_ax.axhline(y=original_amount, color='red', linestyle='--', linewidth=1.5,
                                     label=f'Original: ${original_amount:,.0f}', alpha=0.7)
                # Add $0 target line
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
            self._show_no_data_message(self.loan_ax, self.loan_canvas)

    def _safe_parse_dates(self, date_series):
        """Safely parse dates from various formats with error handling"""
        try:
            # Try standard parsing first (format='mixed' handles multiple formats)
            dates = pd.to_datetime(date_series, errors='coerce', format='mixed')

            # If all dates failed to parse, try common formats manually
            if dates.isna().all():
                for fmt in ['%Y-%m-%d', '%m/%d/%Y', '%d/%m/%Y', '%Y/%m/%d',
                           '%Y-%m-%d %H:%M:%S', '%m/%d/%Y %H:%M:%S']:
                    try:
                        dates = pd.to_datetime(date_series, format=fmt, errors='coerce')
                        if not dates.isna().all():
                            break
                    except:
                        continue

            # Drop any rows with NaT (failed parsing) and return valid dates
            return dates
        except Exception as e:
            self.logger.error(f"Error parsing dates: {e}")
            # Try without format parameter as fallback
            try:
                return pd.to_datetime(date_series, errors='coerce')
            except:
                return date_series

    def _update_possessions_chart(self):
        """Update possessions value chart based on selection"""
        self.possession_ax.clear()
        self.possession_ax.set_facecolor("#1e1e1e")

        selected = self.possession_history_var.get()
        possessions_df = self.data_manager.get_possessions_df()

        if possessions_df.empty:
            self._show_no_data_message(self.possession_ax, self.possession_canvas)
            return

        try:
            if selected == 'All Possessions':
                df = self.data_manager.get_all_assets_history('possession')
                title = "All Possessions - Value Over Time"
                if df.empty:
                    self._show_no_data_message(self.possession_ax, self.possession_canvas)
                    return
                dates = self._safe_parse_dates(df['record_date'])
                values = df['total_value']
            else:
                # Find asset ID by name
                assets = self.data_manager.get_asset_names_for_type('possession')
                asset_id = next((a['id'] for a in assets if a['name'] == selected), None)
                if asset_id is None:
                    self._show_no_data_message(self.possession_ax, self.possession_canvas)
                    return
                df = self.data_manager.get_asset_history('possession', asset_id)
                title = f"{selected} - Value Over Time"
                if df.empty:
                    self._show_no_data_message(self.possession_ax, self.possession_canvas)
                    return
                dates = self._safe_parse_dates(df['record_date'])
                values = df['value']

            # Filter out any rows where date parsing failed
            valid_mask = pd.notna(dates)
            if not valid_mask.any():
                self._show_no_data_message(self.possession_ax, self.possession_canvas)
                return
            dates = dates[valid_mask]
            values = values[valid_mask]

            # Determine color based on appreciation/depreciation
            if len(values) >= 2:
                appreciated = values.iloc[-1] >= values.iloc[0]
            else:
                appreciated = True
            line_color = 'lime' if appreciated else '#FF6B6B'

            self.possession_ax.plot(dates, values, line_color, linewidth=2, marker='o', markersize=6)
            self.possession_ax.fill_between(dates, values, alpha=0.3, color=line_color)

            # Add reference line for initial value
            if len(values) >= 2:
                initial_val = values.iloc[0]
                self.possession_ax.axhline(y=initial_val, color='white', linestyle='--', linewidth=1,
                                           label=f'Purchase: ${initial_val:,.0f}', alpha=0.5)
                self.possession_ax.legend(facecolor='#2e2e2e', edgecolor='wheat', labelcolor='wheat', fontsize=8)

            self.possession_ax.set_title(title, fontsize=11, fontweight='bold', color='wheat')
            self.possession_ax.set_xlabel("Date", color='wheat', fontsize=9)
            self.possession_ax.set_ylabel("Value ($)", color='wheat', fontsize=9)
            self.possession_ax.tick_params(colors='wheat', labelsize=8)
            self.possession_ax.grid(True, alpha=0.3, color='gray')
            for spine in self.possession_ax.spines.values():
                spine.set_color('wheat')

            self.possession_fig.tight_layout()
            self.possession_canvas.draw()
        except Exception as e:
            self.logger.error(f"Error updating possessions chart: {e}")
            self._show_no_data_message(self.possession_ax, self.possession_canvas)

    def _show_no_data_message(self, ax, canvas):
        """Show 'no data' message on chart"""
        ax.text(0.5, 0.5, "No history data available",
                ha='center', va='center', fontsize=12, color='wheat',
                transform=ax.transAxes)
        ax.set_xticks([])
        ax.set_yticks([])
        for spine in ax.spines.values():
            spine.set_color('wheat')
        canvas.draw()

    def _on_asset_chart_hover(self, event, ax, canvas, tooltip, chart_data, asset_type):
        """Handle mouse hover over asset chart to show tooltip"""
        import matplotlib.dates as mdates

        if event.inaxes != ax or not chart_data['dates'] or not chart_data['values']:
            tooltip.set_visible(False)
            canvas.draw_idle()
            return

        try:
            # Find closest date point
            min_dist = float('inf')
            closest_idx = 0
            for i, date in enumerate(chart_data['dates']):
                if hasattr(date, 'timestamp'):
                    date_num = mdates.date2num(date)
                else:
                    date_num = mdates.date2num(pd.to_datetime(date))
                dist = abs(date_num - event.xdata)
                if dist < min_dist:
                    min_dist = dist
                    closest_idx = i

            # Only show tooltip if reasonably close to data
            if min_dist < 5:  # Within ~5 days
                date = chart_data['dates'][closest_idx]
                value = chart_data['values'][closest_idx]

                # Format date
                if hasattr(date, 'strftime'):
                    date_str = date.strftime('%Y-%m-%d')
                else:
                    date_str = str(date)[:10]

                # Build tooltip text based on asset type
                if asset_type == 'Loan':
                    payment = chart_data.get('payments', [0] * len(chart_data['dates']))[closest_idx]
                    tooltip_text = f"{date_str}\nBalance: ${value:,.2f}"
                    if payment > 0:
                        tooltip_text += f"\nPayment: ${payment:,.2f}"
                else:
                    contrib = chart_data.get('contributions', [0] * len(chart_data['dates']))[closest_idx]
                    tooltip_text = f"{date_str}\nValue: ${value:,.2f}"
                    if contrib > 0:
                        tooltip_text += f"\nContribution: ${contrib:,.2f}"

                # Get figure size to determine offset direction for keeping tooltip in bounds
                fig = ax.get_figure()
                fig_width, fig_height = fig.get_size_inches() * fig.dpi

                # Calculate offset to keep tooltip inside figure
                x_pixel = event.x
                y_pixel = event.y
                x_offset = 15 if x_pixel < fig_width * 0.7 else -120

                # Position tooltip at exact cursor location using figure pixels
                # Keep y at same level as cursor, only offset x
                tooltip.xy = (x_pixel, y_pixel)
                tooltip.xycoords = 'figure pixels'
                tooltip.xyann = (x_offset, 0)
                tooltip.set_text(tooltip_text)
                tooltip.set_visible(True)
            else:
                tooltip.set_visible(False)

            canvas.draw_idle()
        except Exception as e:
            self.logger.error(f"Error in asset chart hover: {e}")
            tooltip.set_visible(False)
            canvas.draw_idle()