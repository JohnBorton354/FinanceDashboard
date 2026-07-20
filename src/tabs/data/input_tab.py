"""
Input Tab
Handles manual transaction input and display.
Now includes column sorting, inline editing, and CSV export of existing transactions.
"""

import tkinter as tk
import ttkbootstrap as ttk
from ttkbootstrap.widgets import DateEntry
from datetime import datetime
from typing import Callable
import re
import numpy as np
import pandas as pd
from Logger import *
from utils import center_dialog, show_info, show_warning, show_error, ask_yes_no
from scaling import FontSizes, get_scaled_font, ScalingManager

from constants import *


class InputTab:
    """Handles transaction input interface"""

    def __init__(self, parent_notebook, data_manager, refresh_callback: Callable,
                 refresh_other_tabs_callback: Callable = None):
        self.initialized = False
        self.logger = Logger.get_instance()
        self.logger.debug("Entered")

        self.parent_notebook = parent_notebook
        self.data_manager = data_manager
        self.refresh_callback = refresh_callback
        self.refresh_other_tabs_callback = refresh_other_tabs_callback or refresh_callback

        
        # Create the tab frame
        self.frame = ttk.Frame(parent_notebook)
        parent_notebook.add(self.frame, text="Manage Transactions")
        
        # Initialize variables
        self.init_variables()
        
        # Track sort state for each column
        self.sort_reverse = {}
        
        # Create the interface
        self.create_input_form()
        self.create_transaction_list()

        # Learn from existing data
        self.data_manager.learn_from_existing_data()

        # Set filter defaults from data
        self._set_filter_defaults()

        # Update display
        self.update_display()
        self.initialized = True
    
    def init_variables(self):
        self.logger.debug("Entered")
        """Initialize tkinter variables"""
        self.date_var = tk.StringVar(value=datetime.now().strftime("%m/%d/%y"))
        self.type_var = tk.StringVar()
        self.category_var = tk.StringVar()
        self.subcategory_var = tk.StringVar()
        self.amount_var = tk.StringVar()
        self.description_var = tk.StringVar()

        # Filter variables
        self.filter_type_var = tk.StringVar()
        self.filter_category_var = tk.StringVar()
        self.filter_subcategory_var = tk.StringVar()
        self.filter_amount_min_var = tk.StringVar()
        self.filter_amount_max_var = tk.StringVar()
        self.filter_description_var = tk.StringVar()

        # Transaction count variables
        self.total_count_var = tk.StringVar(value="Total: 0")
        self.filtered_count_var = tk.StringVar(value="Showing: 0")
        self.filtered_sum_var = tk.StringVar(value="Sum: $0.00")

        # Transaction view toggle (All, Cash Flow, Net Worth)
        self.tx_view_var = tk.StringVar(value="All")

        # Asset selection for Contribution transactions
        self.asset_list = []
        self.selected_asset = None
    
    def create_input_form(self):
        self.logger.debug("Entered")

        """Create the transaction input form and filter section"""
        # Top container frame to hold both input form and filters side by side
        top_container = ttk.Frame(self.frame)
        top_container.pack(fill='x', padx=10, pady=5)

        # Configure grid weights for equal sizing
        top_container.columnconfigure(0, weight=1)
        top_container.columnconfigure(1, weight=1)

        # Left side: Input form
        form_frame = ttk.LabelFrame(top_container, text="Add New Transaction")
        form_frame.grid(row=0, column=0, sticky='nsew', padx=(0, 5))

        # Date
        ttk.Label(form_frame, text="Date:").grid(row=0, column=0, sticky='w', pady=2)
        self.date_entry = DateEntry(form_frame, width=12, dateformat='%Y-%m-%d')
        self.date_entry.grid(row=0, column=1, sticky='w', padx=5)

        # Type
        ttk.Label(form_frame, text="Type:").grid(row=0, column=2, sticky='w', pady=2, padx=(20,0))
        type_combo = ttk.Combobox(form_frame, textvariable=self.type_var, values=VALID_TRANSACTION_TYPES, width=12)
        type_combo.grid(row=0, column=3, sticky='w', padx=5)
        type_combo.bind('<<ComboboxSelected>>', self.update_categories)

        # Category
        ttk.Label(form_frame, text="Category:").grid(row=1, column=0, sticky='w', pady=2)
        self.category_combo = ttk.Combobox(form_frame, textvariable=self.category_var, width=15)
        self.category_combo.grid(row=1, column=1, sticky='w', padx=5)
        self.category_combo.bind('<<ComboboxSelected>>', self.update_subcategories)

        # Subcategory
        ttk.Label(form_frame, text="Subcategory:").grid(row=1, column=2, sticky='w', pady=2, padx=(20,0))
        self.subcategory_combo = ttk.Combobox(form_frame, textvariable=self.subcategory_var, width=12)
        self.subcategory_combo.grid(row=1, column=3, sticky='w', padx=5)
        self.subcategory_combo.bind('<<ComboboxSelected>>', self._on_subcategory_selected)

        # Amount
        ttk.Label(form_frame, text="Amount:").grid(row=2, column=0, sticky='w', pady=2)
        ttk.Entry(form_frame, textvariable=self.amount_var, width=12).grid(row=2, column=1, sticky='w', padx=5)

        # Description / Name (switches based on transaction type)
        self.description_label = ttk.Label(form_frame, text="Description:")
        self.description_label.grid(row=2, column=2, sticky='w', pady=2, padx=(20,0))

        # Entry for regular transactions (Income/Expense)
        self.description_entry = ttk.Entry(form_frame, textvariable=self.description_var, width=30)
        self.description_entry.grid(row=2, column=3, sticky='w', padx=5)

        # Combobox for Contributions (hidden initially)
        self.name_combo = ttk.Combobox(form_frame, textvariable=self.description_var, width=28)
        self.name_combo.bind('<<ComboboxSelected>>', self._on_asset_selected)

        # Buttons
        button_frame = ttk.Frame(form_frame)
        button_frame.grid(row=3, column=0, columnspan=4, pady=10)

        ttk.Button(button_frame, text="Add Transaction", command=self.add_transaction).pack(side='left', padx=5)
        ttk.Button(button_frame, text="Clear Form", command=self.clear_form).pack(side='left', padx=5)

        # Right side: Filters (takes half the width)
        filter_frame = ttk.LabelFrame(top_container, text="Filters")
        filter_frame.grid(row=0, column=1, sticky='nsew', padx=(5, 0))

        # Date range filter with calendar selectors
        ttk.Label(filter_frame, text="Date From:").grid(row=0, column=0, sticky='w', pady=2)
        self.filter_date_start = DateEntry(filter_frame, width=12, dateformat='%Y-%m-%d')
        self.filter_date_start.grid(row=0, column=1, sticky='w', padx=5)
        self.filter_date_start.bind('<<DateEntrySelected>>', lambda e: self.apply_filters())
        self.filter_date_start.bind('<KeyRelease>', lambda e: self.apply_filters())

        ttk.Label(filter_frame, text="Date To:").grid(row=0, column=2, sticky='w', pady=2, padx=(10, 0))
        self.filter_date_end = DateEntry(filter_frame, width=12, dateformat='%Y-%m-%d')
        self.filter_date_end.grid(row=0, column=3, sticky='w', padx=5)
        self.filter_date_end.bind('<<DateEntrySelected>>', lambda e: self.apply_filters())
        self.filter_date_end.bind('<KeyRelease>', lambda e: self.apply_filters())

        # Type filter
        ttk.Label(filter_frame, text="Type:").grid(row=1, column=0, sticky='w', pady=2)
        self.filter_type_combo = ttk.Combobox(filter_frame, textvariable=self.filter_type_var,
                                         values=["", "Income", "Expense", "Contribution"], width=12)
        self.filter_type_combo.grid(row=1, column=1, sticky='w', padx=5)
        self.filter_type_combo.bind('<<ComboboxSelected>>', self._on_filter_type_changed)

        # Category filter
        ttk.Label(filter_frame, text="Category:").grid(row=1, column=2, sticky='w', pady=2, padx=(10, 0))
        self.filter_category_combo = ttk.Combobox(filter_frame, textvariable=self.filter_category_var, width=12)
        self.filter_category_combo.grid(row=1, column=3, sticky='w', padx=5)
        self.filter_category_combo.bind('<<ComboboxSelected>>', self._on_filter_category_changed)
        self.filter_category_combo.bind('<KeyRelease>', lambda e: self.apply_filters())

        # Subcategory filter
        ttk.Label(filter_frame, text="Subcategory:").grid(row=2, column=0, sticky='w', pady=2)
        self.filter_subcategory_combo = ttk.Combobox(filter_frame, textvariable=self.filter_subcategory_var, width=12)
        self.filter_subcategory_combo.grid(row=2, column=1, sticky='w', padx=5)
        self.filter_subcategory_combo.bind('<<ComboboxSelected>>', lambda e: self.apply_filters())
        self.filter_subcategory_combo.bind('<KeyRelease>', lambda e: self.apply_filters())

        # Description filter (regex-based)
        ttk.Label(filter_frame, text="Description:").grid(row=2, column=2, sticky='w', pady=2, padx=(10, 0))
        description_filter_entry = ttk.Entry(filter_frame, textvariable=self.filter_description_var, width=14)
        description_filter_entry.grid(row=2, column=3, sticky='w', padx=5)
        description_filter_entry.bind('<KeyRelease>', lambda e: self.apply_filters())

        # Amount range filter
        ttk.Label(filter_frame, text="Amount Min:").grid(row=3, column=0, sticky='w', pady=2)
        amount_min_entry = ttk.Entry(filter_frame, textvariable=self.filter_amount_min_var, width=10)
        amount_min_entry.grid(row=3, column=1, sticky='w', padx=5)
        amount_min_entry.bind('<KeyRelease>', lambda e: self.apply_filters())

        ttk.Label(filter_frame, text="Amount Max:").grid(row=3, column=2, sticky='w', pady=2, padx=(10, 0))
        amount_max_entry = ttk.Entry(filter_frame, textvariable=self.filter_amount_max_var, width=10)
        amount_max_entry.grid(row=3, column=3, sticky='w', padx=5)
        amount_max_entry.bind('<KeyRelease>', lambda e: self.apply_filters())

        # Clear filters button and counts
        filter_button_frame = ttk.Frame(filter_frame)
        filter_button_frame.grid(row=4, column=0, columnspan=4, pady=5)

        ttk.Button(filter_button_frame, text="Clear Filters", command=self.clear_filters).pack(side='left', padx=5)
        ttk.Label(filter_button_frame, textvariable=self.total_count_var).pack(side='left', padx=10)
        ttk.Label(filter_button_frame, textvariable=self.filtered_count_var).pack(side='left', padx=5)
        ttk.Label(filter_button_frame, textvariable=self.filtered_sum_var).pack(side='left', padx=10)

    def _select_tx_view(self, view_type):
        """Handle transaction view button selection"""
        self.tx_view_var.set(view_type)
        self._update_tx_toggle_buttons()
        self.update_display()

    def _update_tx_toggle_buttons(self):
        """Update toggle button appearance based on selection"""
        selected = self.tx_view_var.get()
        # Active style: sunken, highlighted background
        # Inactive style: raised, normal background
        if selected == "All":
            self.btn_all_tx.config(relief=tk.SUNKEN, bg="#4a90d9", fg="white")
            self.btn_cash_flow.config(relief=tk.RAISED, bg="#3d3d3d", fg="white")
            self.btn_net_worth_tx.config(relief=tk.RAISED, bg="#3d3d3d", fg="white")
        elif selected == "Cash Flow":
            self.btn_all_tx.config(relief=tk.RAISED, bg="#3d3d3d", fg="white")
            self.btn_cash_flow.config(relief=tk.SUNKEN, bg="#4a90d9", fg="white")
            self.btn_net_worth_tx.config(relief=tk.RAISED, bg="#3d3d3d", fg="white")
        else:  # Net Worth
            self.btn_all_tx.config(relief=tk.RAISED, bg="#3d3d3d", fg="white")
            self.btn_cash_flow.config(relief=tk.RAISED, bg="#3d3d3d", fg="white")
            self.btn_net_worth_tx.config(relief=tk.SUNKEN, bg="#4a90d9", fg="white")

    def _on_filter_type_changed(self, event=None):
        """Handle filter type change - update category dropdown"""
        self.logger.debug("Filter type changed")
        filter_type = self.filter_type_var.get().strip()

        if filter_type:
            # Get categories for the selected type
            categories = self.data_manager.get_all_categories(filter_type)
            self.filter_category_combo['values'] = [""] + list(categories)
        else:
            # Show all categories from transaction data
            all_transactions = self.data_manager.get_transactions_df()
            categories = sorted(all_transactions['category'].dropna().unique().tolist())
            self.filter_category_combo['values'] = [""] + categories

        # Clear category and subcategory selections
        self.filter_category_var.set("")
        self.filter_subcategory_var.set("")
        self._update_filter_subcategories()
        self.apply_filters()

    def _on_filter_category_changed(self, event=None):
        """Handle filter category change - update subcategory dropdown"""
        self.logger.debug("Filter category changed")
        self._update_filter_subcategories()
        self.apply_filters()

    def _update_filter_subcategories(self):
        """Update filter subcategory dropdown based on type and category"""
        filter_type = self.filter_type_var.get().strip()
        filter_category = self.filter_category_var.get().strip()

        if filter_type and filter_category:
            # Get subcategories for the selected type and category
            subcategories = self.data_manager.get_all_subcategories(filter_type, filter_category)
            self.filter_subcategory_combo['values'] = [""] + list(subcategories)
        elif filter_category:
            # Category selected but no type - get subcategories from all types for this category
            all_subcats = set()
            for tx_type in VALID_TRANSACTION_TYPES:
                subcats = self.data_manager.get_all_subcategories(tx_type, filter_category)
                all_subcats.update(subcats)
            self.filter_subcategory_combo['values'] = [""] + sorted(list(all_subcats))
        else:
            # No category selected - show all subcategories from transaction data
            all_transactions = self.data_manager.get_transactions_df()
            subcategories = sorted(all_transactions['subcategory'].dropna().unique().tolist())
            self.filter_subcategory_combo['values'] = [""] + subcategories

        # Clear subcategory selection if it's no longer valid
        current_subcat = self.filter_subcategory_var.get()
        if current_subcat and current_subcat not in self.filter_subcategory_combo['values']:
            self.filter_subcategory_var.set("")

    def clear_filters(self):
        self.logger.debug("Entered")

        """Clear all filter fields and reset to min/max from data"""
        self._set_filter_defaults()
        self.filter_type_var.set("")
        self.filter_category_var.set("")
        self.filter_subcategory_var.set("")
        self.filter_description_var.set("")
        # Reset dropdown options to show all
        self._on_filter_type_changed()
        self.apply_filters()

    def _set_filter_defaults(self):
        self.logger.debug("Entered")

        """Set date and amount filters to min/max values from transaction data"""
        all_transactions = self.data_manager.get_transactions_df()
        if len(all_transactions) > 0:
            # Get min/max dates
            min_date = all_transactions['date'].min()

            max_date = all_transactions['date'].max()
            if not isinstance(min_date, type(pd.NaT)) and not pd.isna(min_date):
                self.filter_date_start.set_date(min_date)
            if not isinstance(max_date, type(pd.NaT)) and not pd.isna(max_date):
                self.filter_date_end.set_date(max_date)

            # Get min/max amounts
            min_amount = all_transactions['amount'].min()
            max_amount = all_transactions['amount'].max()
            if not np.isnan(min_amount):
                self.filter_amount_min_var.set(f"{min_amount:.2f}")
            if not np.isnan(max_amount):
                self.filter_amount_max_var.set(f"{max_amount:.2f}")

    def apply_filters(self):
        self.logger.debug("Entered")
        """Apply filters and update the display"""
        self.update_display()
    
    def create_transaction_list(self):
        self.logger.debug("Entered")
        """Create the transaction list display"""
        list_frame = ttk.LabelFrame(self.frame, text="Recent Transactions (Double-click to edit, Click headers to sort)")
        list_frame.pack(fill='both', expand=True, padx=10, pady=5)

        # Transaction view toggle buttons
        toggle_frame = tk.Frame(list_frame)
        toggle_frame.pack(fill='x', padx=5, pady=5)

        self.tx_view_var = tk.StringVar(value="All")

        btn_width = max(10, int(12 * ScalingManager.get_scale_factor()))
        self.btn_all_tx = tk.Button(
            toggle_frame, text="All", font=get_scaled_font("Arial", FontSizes.NORMAL, "bold"),
            width=btn_width, height=1, relief=tk.RAISED, cursor="hand2",
            command=lambda: self._select_tx_view("All")
        )
        self.btn_all_tx.pack(side=tk.LEFT, padx=(0, 2))

        self.btn_cash_flow = tk.Button(
            toggle_frame, text="Cash Flow", font=get_scaled_font("Arial", FontSizes.NORMAL, "bold"),
            width=btn_width, height=1, relief=tk.RAISED, cursor="hand2",
            command=lambda: self._select_tx_view("Cash Flow")
        )
        self.btn_cash_flow.pack(side=tk.LEFT, padx=(0, 2))

        self.btn_net_worth_tx = tk.Button(
            toggle_frame, text="Net Worth", font=get_scaled_font("Arial", FontSizes.NORMAL, "bold"),
            width=btn_width, height=1, relief=tk.RAISED, cursor="hand2",
            command=lambda: self._select_tx_view("Net Worth")
        )
        self.btn_net_worth_tx.pack(side=tk.LEFT)

        # Set initial button states
        self._update_tx_toggle_buttons()
        
        # Create treeview
        columns = ('Date', 'Type', 'Category', 'Subcategory', 'Amount', 'Description')
        self.transaction_tree = ttk.Treeview(list_frame, columns=columns, show='headings', height=15)
        
        # Initialize sort state
        self.sort_reverse = {col: False for col in columns}
        
        # Configure columns with sorting
        for col in columns:
            self.transaction_tree.heading(col, text=col, 
                                         command=lambda c=col: self._sort_column(c))
            if col == 'Amount':
                self.transaction_tree.column(col, width=100, anchor='center')
            elif col in ['Date', 'Subcategory']:
                self.transaction_tree.column(col, width=100, anchor='center')
            else:
                self.transaction_tree.column(col, width=120, anchor='center')
        
        # Scrollbar
        scrollbar = ttk.Scrollbar(list_frame, orient='vertical', command=self.transaction_tree.yview)
        self.transaction_tree.configure(yscrollcommand=scrollbar.set)
        
        self.transaction_tree.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')
        
        # Bind double-click event
        self.transaction_tree.bind('<Double-1>', self._on_double_click)
        
        # Button frame for actions
        action_button_frame = ttk.Frame(list_frame)
        action_button_frame.pack(pady=5)
        
        ttk.Button(action_button_frame, text="Clone Selected", command=self.clone_transaction).pack(side='left', padx=5)
        ttk.Button(action_button_frame, text="Delete Selected", command=self.delete_transaction).pack(side='left', padx=5)

    def _sort_column(self, col):
        self.logger.debug("Entered")
        """Sort treeview by column"""
        # Get all items as list of (values, item_id)
        items = [(self.transaction_tree.set(item, col), item) for item in self.transaction_tree.get_children('')]
        
        # Determine sort function based on column
        if col == 'Amount':
            # Sort numerically for amount (handle negative amounts)
            def amount_key(x):
                val = x[0].replace('$', '').replace(',', '').replace('-', '')
                try:
                    return float(val) * (-1 if '-' in x[0] else 1)
                except:
                    return 0
            items.sort(key=amount_key, reverse=self.sort_reverse[col])
        elif col == 'Date':
            # Sort by date
            items.sort(key=lambda x: x[0], reverse=self.sort_reverse[col])
        else:
            # Sort alphabetically for other columns
            items.sort(key=lambda x: x[0].lower(), reverse=self.sort_reverse[col])
        
        # Rearrange items in sorted positions
        for index, (val, item) in enumerate(items):
            self.transaction_tree.move(item, '', index)
        
        # Toggle sort direction for next click
        self.sort_reverse[col] = not self.sort_reverse[col]
        
        # Update column heading to show sort direction
        direction = '▼' if self.sort_reverse[col] else '▲'
        self.transaction_tree.heading(col, text=f"{col} {direction}")
        
        # Reset other column headings
        for other_col in self.sort_reverse.keys():
            if other_col != col:
                self.transaction_tree.heading(other_col, text=other_col)
    
    def _on_double_click(self, event):
        self.logger.debug("Entered")
        """Handle double-click to edit category/subcategory"""
        item = self.transaction_tree.selection()
        if not item:
            return
        
        item_id = item[0]
        values = self.transaction_tree.item(item_id, 'values')
        amount_str = values[4].replace('$', '').replace('-', '').replace(',', '')
        # Find matching transaction
        transaction = self.data_manager.get_transaction(values[0], values[5],amount_str)
        try:
            if (str(transaction.loc[0,'date'].date()) == str(values[0]) and 
                transaction.loc[0,'description'] == values[5]):
                self._show_edit_dialog(item_id, transaction)
            else:
                self.logger.error("Failed to match date: ({}) Tree - '{}', DB - '{}' or".format(values[0]==transaction.loc[0,'date'].date(), values[0], transaction.loc[0,'date'].date()))
                self.logger.error("Failed to match description ({}): Tree - '{}', DB - '{}'".format(values[5]==transaction.loc[0,'description'], values[5], transaction.loc[0,'description']))

        except Exception as e:
            show_error(self.frame, "Error", f"Error accessing transaction: {str(e)}")
            pass
    
    def _show_edit_dialog(self, item_id, transaction):
        self.logger.debug("Entered")
        """Show dialog to edit transaction"""
        dialog = tk.Toplevel(self.frame)
        dialog.withdraw()
        dialog.title("Edit Transaction")
        dialog.transient(self.frame)
        
        # Date
        ttk.Label(dialog, text="Date:").grid(row=0, column=0, sticky='w', padx=10, pady=5)
        date_var = tk.StringVar(value=transaction.loc[0,'date'].date())
        ttk.Entry(dialog, textvariable=date_var, width=30).grid(row=0, column=1, sticky='w', padx=10, pady=5)
        
        # Type
        ttk.Label(dialog, text="Type:").grid(row=1, column=0, sticky='w', padx=10, pady=5)
        type_var = tk.StringVar(value=transaction.loc[0,'type'])
        type_combo = ttk.Combobox(dialog, textvariable=type_var, 
                                values=['Income', 'Expense', 'Contribution'], 
                                state='readonly', width=28)
        type_combo.grid(row=1, column=1, sticky='w', padx=10, pady=5)
        
        # Category
        ttk.Label(dialog, text="Category:").grid(row=2, column=0, sticky='w', padx=10, pady=5)
        category_var = tk.StringVar(value=transaction.loc[0,'category'])
        
        # Get existing categories
        existing_categories = self.data_manager.get_categories(type_var.get())
        
        category_combo = ttk.Combobox(dialog, textvariable=category_var, 
                                    values=existing_categories, width=28)
        category_combo.grid(row=2, column=1, sticky='w', padx=10, pady=5)
        
        # Subcategory
        ttk.Label(dialog, text="Subcategory:").grid(row=3, column=0, sticky='w', padx=10, pady=5)
        subcategory_var = tk.StringVar(value=transaction.loc[0,'subcategory'])
        
        if category_var.get() != "":
            subcategory_options = self.data_manager.get_subcategories(type_var.get(), category_var.get())
        else:
            subcategory_options = []
        
        subcategory_combo = ttk.Combobox(dialog, textvariable=subcategory_var, 
                                    values=subcategory_options, width=28)
        subcategory_combo.grid(row=3, column=1, sticky='w', padx=10, pady=5)
        
        # Amount
        ttk.Label(dialog, text="Amount:").grid(row=4, column=0, sticky='w', padx=10, pady=5)
        amount_var = tk.StringVar(value=str(transaction.loc[0,'amount']))
        ttk.Entry(dialog, textvariable=amount_var, width=30).grid(row=4, column=1, sticky='w', padx=10, pady=5)
        
        # Description
        ttk.Label(dialog, text="Description:").grid(row=5, column=0, sticky='w', padx=10, pady=5)
        description_var = tk.StringVar(value=transaction.loc[0,'description'])
        ttk.Entry(dialog, textvariable=description_var, width=30).grid(row=5, column=1, sticky='w', padx=10, pady=5)
        
        # Update category/subcategory options when type changes
        def update_category_options(event):
            self.logger.debug("Entered")
            category_combo.config(values=self.data_manager.get_categories(type_combo.get()))
            category_combo.set('')
            subcategory_combo.set('')
        
        def update_subcategory_options(event):
            self.logger.debug("Entered")
            subcategory_combo.config(values=self.data_manager.get_subcategories(type_combo.get(), category_combo.get()))
            subcategory_combo.set('')
        
        type_combo.bind("<<ComboboxSelected>>", update_category_options)
        category_combo.bind("<<ComboboxSelected>>", update_subcategory_options)
        
        # Buttons
        button_frame = ttk.Frame(dialog)
        button_frame.grid(row=6, column=0, columnspan=2, pady=20)
        
        # Save original transaction values at dialog creation time (before any edits)
        original_id = transaction.loc[0, 'id']
        original_description = transaction.loc[0, 'description']

        def save_edit():
            self.logger.debug("Entered")
            new_date = date_var.get().strip()
            new_type = type_var.get()
            new_category = category_var.get().strip()
            new_subcategory = subcategory_var.get().strip()
            new_amount_str = amount_var.get().strip()
            new_description = description_var.get().strip()

            # Validate inputs
            if not all([new_date, new_type, new_category, new_amount_str]):
                show_warning(dialog, "Missing Fields", "Please fill in all required fields.")
                return

            # Validate date format
            try:
                datetime.strptime(new_date, "%Y-%m-%d")
            except ValueError:
                try:
                    datetime_object = datetime.strptime(new_date, '%m/%d/%Y')
                    new_date = datetime_object.strftime('%Y-%m-%d')
                except:
                    show_warning(dialog, "Invalid Date", "Date must be in YYYY-MM-DD format.")
                    return

            # Validate amount
            try:
                new_amount = float(new_amount_str)
                if new_amount <= 0:
                    show_warning(dialog, "Invalid Amount", "Amount must be positive.")
                    return
            except ValueError:
                show_warning(dialog, "Invalid Amount", "Please enter a valid number for amount.")
                return

            # Use the original transaction ID saved at dialog creation
            if self.data_manager.update_transaction(original_id, new_date, new_amount, new_description, new_type, new_category, new_subcategory):
                # Update all similar transactions with the same original description
                self.data_manager.update_all_similar_transactions(original_description, new_type, new_category, new_subcategory)

                # Update the tree items directly without full refresh
                self._update_tree_items_after_edit(
                    original_id, original_description,
                    new_date, new_type, new_category, new_subcategory, new_amount, new_description
                )

                # Refresh other tabs but not this one to preserve user's place
                self.refresh_other_tabs_callback()
                show_info(dialog, "Success", "Transaction updated successfully!")
                dialog.destroy()
            else:
                show_error(dialog, "Error", "Failed to save changes.")
        
        ttk.Button(button_frame, text="Save", command=save_edit).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Cancel", command=dialog.destroy).pack(side=tk.LEFT, padx=5)

        center_dialog(dialog, self.frame)
        dialog.deiconify()
        dialog.grab_set()

    def _update_tree_items_after_edit(self, edited_id, original_description,
                                       new_date, new_type, new_category, new_subcategory,
                                       new_amount, new_description):
        """Update tree items after editing a transaction without full refresh."""
        self.logger.debug("Entered")

        def get_tag_for_type(tx_type, category, subcategory):
            """Determine the appropriate tag for a transaction."""
            if category == '???' or subcategory == '???':
                return "Orphaned"
            if tx_type == 'Income':
                return "Income"
            elif tx_type == 'Expense':
                return "Expense"
            elif tx_type == 'Contribution':
                return "Contribution"
            return "Income"

        def format_amount(amount, tx_type):
            """Format amount with sign based on type."""
            if tx_type == 'Expense':
                return f"-${amount:.2f}"
            return f"${amount:.2f}"

        # Update the edited transaction's row
        try:
            if self.transaction_tree.exists(edited_id):
                tag = get_tag_for_type(new_type, new_category, new_subcategory)
                amount_str = format_amount(new_amount, new_type)
                self.transaction_tree.item(edited_id, values=(
                    new_date,
                    new_type,
                    new_category,
                    new_subcategory,
                    amount_str,
                    new_description
                ), tags=(tag,))
        except Exception as e:
            self.logger.error(f"Error updating edited item: {e}")

        # Update all similar transactions (same original description) with new type/category/subcategory
        for item_id in self.transaction_tree.get_children():
            if item_id == str(edited_id):
                continue  # Already updated above

            try:
                values = self.transaction_tree.item(item_id, 'values')
                # values = (date, type, category, subcategory, amount, description)
                item_description = values[5] if len(values) > 5 else ""

                if item_description == original_description:
                    # This is a similar transaction - update type, category, subcategory
                    item_date = values[0]
                    item_amount_str = values[4]
                    tag = get_tag_for_type(new_type, new_category, new_subcategory)

                    # Reformat amount if type changed
                    try:
                        # Parse the amount value (remove $ and - signs)
                        amount_val = float(item_amount_str.replace('$', '').replace('-', '').replace(',', ''))
                        item_amount_str = format_amount(amount_val, new_type)
                    except ValueError:
                        pass

                    self.transaction_tree.item(item_id, values=(
                        item_date,
                        new_type,
                        new_category,
                        new_subcategory,
                        item_amount_str,
                        item_description
                    ), tags=(tag,))
            except Exception as e:
                self.logger.error(f"Error updating similar item {item_id}: {e}")

    def update_categories(self, event=None):
        self.logger.debug("Entered")
        """Update category dropdown based on transaction type (includes custom categories)"""
        transaction_type = self.type_var.get()

        if transaction_type == "Income":
            categories = self.data_manager.get_all_categories("Income")
        elif transaction_type == "Expense":
            categories = self.data_manager.get_all_categories("Expense")
        elif transaction_type == "Contribution":
            categories = self.data_manager.get_all_categories("Contribution")
        else:
            categories = []

        self.category_combo['values'] = categories
        self.category_var.set("")
        self.subcategory_var.set("")
        self.subcategory_combo['values'] = []
        self.description_var.set("")
        self.selected_asset = None

        # Switch between Description Entry and Name Combobox
        if transaction_type == "Contribution":
            self.description_label.config(text="Description:")
            self.description_entry.grid_remove()
            self.name_combo.grid(row=2, column=3, sticky='w', padx=5)
            self.name_combo['values'] = []
        else:
            self.description_label.config(text="Description:")
            self.name_combo.grid_remove()
            self.description_entry.grid(row=2, column=3, sticky='w', padx=5)
    
    def update_subcategories(self, event=None):
        self.logger.debug("Entered")
        """Update subcategory dropdown based on category (includes custom subcategories)"""
        category = self.category_var.get()
        transaction_type = self.type_var.get()

        if transaction_type in ["Income", "Expense", "Contribution"]:
            subcategories = self.data_manager.get_all_subcategories(transaction_type, category)
        else:
            subcategories = []

        self.subcategory_combo['values'] = subcategories
        self.subcategory_var.set("")

        # For Contributions, update the asset name dropdown
        if transaction_type == "Contribution":
            self._update_asset_names()

    def _on_subcategory_selected(self, event=None):
        """Handle subcategory selection - update assets for Contributions"""
        if self.type_var.get() == "Contribution":
            self._update_asset_names()

    def _update_asset_names(self, event=None):
        """Update asset name dropdown for Contribution transactions"""
        self.logger.debug("Entered")
        category = self.category_var.get()
        subcategory = self.subcategory_var.get()

        if not category:
            self.name_combo['values'] = []
            return

        # Get matching assets from data manager
        assets = self.data_manager.get_assets_for_contribution(category, subcategory)
        self.asset_list = assets  # Store for lookup when selected

        # Populate combobox with asset names
        asset_names = [asset['name'] for asset in assets]
        self.name_combo['values'] = asset_names

        # Clear current selection
        self.description_var.set("")
        self.selected_asset = None

    def _on_asset_selected(self, event=None):
        """Handle asset selection from the name dropdown"""
        self.logger.debug("Entered")
        selected_name = self.description_var.get()

        if hasattr(self, 'asset_list'):
            for asset in self.asset_list:
                if asset['name'] == selected_name:
                    self.selected_asset = asset
                    return

        self.selected_asset = None
    
    def add_transaction(self):
        self.logger.debug("Entered")
        """Add a new transaction"""
        try:
            # Get date from DateEntry using get_date() which returns a date object
            date_obj = self.date_entry.get_date()
            date_str = date_obj.strftime('%Y-%m-%d')

            # Validate inputs
            if not all([date_str, self.type_var.get(), self.category_var.get(), self.amount_var.get()]):
                show_error(self.frame, "Error", "Please fill in all required fields")
                return

            # Validate amount
            amount = float(self.amount_var.get())
            if amount <= 0:
                show_error(self.frame, "Error", "Amount must be positive")
                return

            # Create transaction
            transaction = {
                "date": date_str,
                "type": self.type_var.get(),
                "category": self.category_var.get(),
                "subcategory": self.subcategory_var.get(),
                "amount": amount,
                "description": self.description_var.get()
            }

            # Check for asset matching if Contribution transaction
            asset_update_info = None
            if self.type_var.get() == "Contribution" and self.description_var.get():
                matched_asset = self.data_manager.find_matching_asset(self.description_var.get())
                if matched_asset:
                    asset_update_info = self._show_asset_match_dialog(matched_asset, amount)

                    # Validate loan payment doesn't exceed remaining balance
                    if (asset_update_info and asset_update_info.get('link') and
                        asset_update_info['asset_type'] == 'loan' and
                        not asset_update_info['is_new_value']):
                        remaining = self.data_manager.get_loan_remaining_balance(asset_update_info['asset_id'])
                        if remaining is not None and amount > remaining:
                            show_error(self.frame, "Error",
                                      f"Payment amount (${amount:,.2f}) exceeds remaining loan balance (${remaining:,.2f})")
                            return
                else:
                    show_error(self.frame, "Error", "Asset does not exist")
                    return

            # Add to data manager
            if self.data_manager.add_transaction(transaction['date'],transaction['amount'],transaction['description'],transaction['type'],transaction['category'],transaction['subcategory']):
                # Update the matched asset if user chose to link
                if asset_update_info and asset_update_info.get('link'):
                    self.data_manager.update_asset_from_transaction(
                        asset_type=asset_update_info['asset_type'],
                        asset_id=asset_update_info['asset_id'],
                        amount=amount,
                        is_new_value=asset_update_info['is_new_value']
                    )

                # Add transaction to tree directly instead of full refresh
                self._add_transaction_to_tree(transaction)

                # Refresh other tabs (Home, Budget, etc.) but not this one
                self.refresh_other_tabs_callback()

                show_info(self.frame, "Success", "Transaction added successfully!")
            else:
                show_error(self.frame, "Error", "Failed to save transaction")

        except ValueError as e:
            show_error(self.frame, "Error", f"Invalid input: {str(e)}")
        except Exception as e:
            show_error(self.frame, "Error", f"An error occurred: {str(e)}")

    def _add_transaction_to_tree(self, transaction: dict):
        """Add a single transaction to the tree without full reload.

        If the transaction doesn't match current filters, it won't be shown.
        If using default filters, extends filter bounds for new min/max values.
        """
        from datetime import datetime as dt

        date_str = transaction['date']
        type_str = transaction['type']
        category_str = transaction['category']
        subcategory_str = transaction['subcategory'] or ''
        amount_val = transaction['amount']
        description_str = transaction['description'] or ''

        # Parse transaction date
        try:
            transaction_date = dt.strptime(date_str, '%Y-%m-%d').date()
        except:
            return

        # Get current filter values
        filter_date_start = self.filter_date_start.get_date()
        filter_date_end = self.filter_date_end.get_date()
        filter_type = self.filter_type_var.get().strip()
        filter_category = self.filter_category_var.get().strip().lower()
        filter_subcategory = self.filter_subcategory_var.get().strip().lower()
        filter_amount_min = self.filter_amount_min_var.get().strip()
        filter_amount_max = self.filter_amount_max_var.get().strip()
        filter_description = self.filter_description_var.get().strip()

        # Parse filter dates
        date_start = None
        date_end = None
        if filter_date_start:
            date_start = filter_date_start.date() if hasattr(filter_date_start, 'date') else filter_date_start
        if filter_date_end:
            date_end = filter_date_end.date() if hasattr(filter_date_end, 'date') else filter_date_end

        # Parse filter amounts
        amount_min = float(filter_amount_min) if filter_amount_min else None
        amount_max = float(filter_amount_max) if filter_amount_max else None

        # Check if we need to extend default filter bounds
        filters_extended = False

        # Extend date range if transaction is outside current bounds
        if date_start and transaction_date < date_start:
            self.filter_date_start.set_date(transaction_date)
            date_start = transaction_date
            filters_extended = True
        if date_end and transaction_date > date_end:
            self.filter_date_end.set_date(transaction_date)
            date_end = transaction_date
            filters_extended = True

        # Extend amount range if transaction is outside current bounds
        if amount_min is not None and amount_val < amount_min:
            self.filter_amount_min_var.set(f"{amount_val:.2f}")
            amount_min = amount_val
            filters_extended = True
        if amount_max is not None and amount_val > amount_max:
            self.filter_amount_max_var.set(f"{amount_val:.2f}")
            amount_max = amount_val
            filters_extended = True

        # Check if transaction passes current filters
        tx_view = self.tx_view_var.get()
        if tx_view == "Cash Flow" and type_str not in ['Income', 'Expense']:
            return
        elif tx_view == "Net Worth" and type_str != 'Contribution':
            return

        if filter_type and filter_type != type_str:
            return
        if filter_category and filter_category not in category_str.lower():
            return
        if filter_subcategory and filter_subcategory not in subcategory_str.lower():
            return
        if amount_min is not None and amount_val < amount_min:
            return
        if amount_max is not None and amount_val > amount_max:
            return
        if filter_description:
            try:
                pattern = re.compile(filter_description, re.IGNORECASE)
                if not pattern.search(description_str):
                    return
            except re.error:
                if filter_description.lower() not in description_str.lower():
                    return

        # Format for display
        amount_str = f"${amount_val:.2f}"
        tag = "Income"
        if type_str == 'Expense':
            amount_str = f"-{amount_str}"
            tag = "Expense"
        elif type_str == 'Contribution':
            tag = "Contribution"

        # Get the latest transaction ID from database
        all_transactions = self.data_manager.get_transactions_df()
        if len(all_transactions) > 0:
            # Find the transaction we just added (most recent with matching data)
            matching = all_transactions[
                (all_transactions['date'].dt.strftime('%Y-%m-%d') == date_str) &
                (all_transactions['amount'] == amount_val) &
                (all_transactions['type'] == type_str)
            ]
            if len(matching) > 0:
                tx_id = matching.iloc[-1]['id']  # Get the most recent match

                # Insert at top of tree (most recent first)
                self.transaction_tree.insert('', 0, iid=tx_id, values=(
                    date_str,
                    type_str,
                    category_str,
                    subcategory_str,
                    amount_str,
                    description_str
                ), tags=(tag,))

                # Update count labels
                current_total = self.total_count_var.get()
                if 'Total:' in current_total:
                    try:
                        total_num = int(current_total.split(':')[1].strip()) + 1
                        self.total_count_var.set(f"Total: {total_num}")
                    except:
                        pass

                current_filtered = self.filtered_count_var.get()
                if 'Showing:' in current_filtered:
                    try:
                        filtered_num = int(current_filtered.split(':')[1].strip()) + 1
                        self.filtered_count_var.set(f"Showing: {filtered_num}")
                    except:
                        pass

                # Update sum
                current_sum = self.filtered_sum_var.get()
                if 'Sum:' in current_sum:
                    try:
                        sum_str = current_sum.split(':')[1].strip().replace('$', '').replace(',', '')
                        current_sum_val = float(sum_str)
                        if type_str == 'Expense':
                            current_sum_val -= amount_val
                        else:
                            current_sum_val += amount_val
                        if current_sum_val >= 0:
                            self.filtered_sum_var.set(f"Sum: ${current_sum_val:,.2f}")
                        else:
                            self.filtered_sum_var.set(f"Sum: -${abs(current_sum_val):,.2f}")
                    except:
                        pass

                # Scroll to show the new transaction
                self.transaction_tree.see(tx_id)
                self.transaction_tree.selection_set(tx_id)

    def _show_asset_match_dialog(self, matched_asset: dict, amount: float) -> dict:
        """Show dialog when transaction matches an asset, asking how to apply the amount."""
        self.logger.debug(f"Showing asset match dialog for {matched_asset['name']}")

        result = {'link': False, 'is_new_value': False, 'asset_type': matched_asset['asset_type'],
                  'asset_id': matched_asset['asset_id']}

        dialog = tk.Toplevel(self.frame)
        dialog.withdraw()
        dialog.title("Asset Match Found")
        dialog.transient(self.frame)
        dialog.resizable(False, False)

        # Main frame
        main_frame = ttk.Frame(dialog, padding=20)
        main_frame.pack(fill=tk.BOTH, expand=True)

        # Message
        asset_type_display = matched_asset['asset_type'].replace('_', ' ').title()
        msg = f"This transaction matches the {asset_type_display}:\n\"{matched_asset['name']}\"\n\nHow should ${amount:,.2f} be applied?"
        ttk.Label(main_frame, text=msg, wraplength=350, justify=tk.CENTER).pack(pady=(0, 15))

        # Radio buttons for choice
        choice_var = tk.StringVar(value="contribution")

        if matched_asset['asset_type'] == 'loan':
            ttk.Radiobutton(main_frame, text="Payment (subtract from balance)",
                           variable=choice_var, value="contribution").pack(anchor=tk.W, pady=2)
            ttk.Radiobutton(main_frame, text="New remaining balance",
                           variable=choice_var, value="new_value").pack(anchor=tk.W, pady=2)
        else:
            ttk.Radiobutton(main_frame, text="Contribution (add to current value)",
                           variable=choice_var, value="contribution").pack(anchor=tk.W, pady=2)
            ttk.Radiobutton(main_frame, text="New total value",
                           variable=choice_var, value="new_value").pack(anchor=tk.W, pady=2)

        ttk.Radiobutton(main_frame, text="Don't link to asset",
                       variable=choice_var, value="no_link").pack(anchor=tk.W, pady=2)

        # Buttons
        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(pady=(15, 0))

        def on_ok():
            choice = choice_var.get()
            if choice != "no_link":
                result['link'] = True
                result['is_new_value'] = (choice == "new_value")
            dialog.destroy()

        ttk.Button(btn_frame, text="OK", command=on_ok, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Cancel", command=dialog.destroy, width=10).pack(side=tk.LEFT, padx=5)

        # Center and show
        dialog.update_idletasks()
        center_dialog(dialog, self.frame)
        dialog.deiconify()
        dialog.grab_set()
        dialog.wait_window()

        return result

    def clear_form(self):
        self.logger.debug("Entered")
        """Clear the input form"""
        self.date_var.set(datetime.now().strftime("%m/%d/%y"))
        self.type_var.set("")
        self.category_var.set("")
        self.subcategory_var.set("")
        self.amount_var.set("")
        self.description_var.set("")
    
    def delete_transaction(self):
        self.logger.debug("Entered")
        """Delete selected transaction(s)"""
        selected = self.transaction_tree.selection()
        if not selected:
            show_warning(self.frame, "Warning", "Please select a transaction to delete")
            return

        count = len(selected)
        confirm_msg = f"Are you sure you want to delete {count} transaction(s)?"

        if ask_yes_no(self.frame, "Confirm", confirm_msg):
            try:
                deleted_count = 0
                failed_count = 0
                deleted_amounts = []  # Track amounts for sum update

                for transaction_id in selected:
                    # Get transaction details before deleting (for reversing asset updates)
                    transaction = self.data_manager.get_transaction_by_id(transaction_id)

                    if self.data_manager.delete_transaction(transaction_id):
                        # If it was a Contribution, reverse the asset update
                        if transaction and transaction['type'] == 'Contribution':
                            matched_asset = self.data_manager.find_matching_asset(transaction['description'])
                            if matched_asset:
                                self.data_manager.reverse_asset_from_transaction(
                                    asset_type=matched_asset['asset_type'],
                                    asset_id=matched_asset['asset_id'],
                                    amount=transaction['amount']
                                )

                        # Track deleted amount for sum update
                        if transaction:
                            deleted_amounts.append((transaction['type'], transaction['amount']))

                        # Remove from tree directly
                        self.transaction_tree.delete(transaction_id)
                        deleted_count += 1
                    else:
                        failed_count += 1

                # Update counts and sum
                self._update_counts_after_delete(deleted_count, deleted_amounts)

                # Refresh other tabs (Home, Budget, etc.) but not this one
                self.refresh_other_tabs_callback()

                if failed_count == 0:
                    show_info(self.frame, "Success", f"{deleted_count} transaction(s) deleted successfully!")
                else:
                    show_warning(self.frame, "Partial Success",
                                f"Deleted {deleted_count} transaction(s), {failed_count} failed.")

            except Exception as e:
                show_error(self.frame, "Error", f"Error deleting transactions: {str(e)}")

    def _update_counts_after_delete(self, deleted_count: int, deleted_amounts: list):
        """Update count and sum labels after deleting transactions."""
        # Update total count
        current_total = self.total_count_var.get()
        if 'Total:' in current_total:
            try:
                total_num = int(current_total.split(':')[1].strip()) - deleted_count
                self.total_count_var.set(f"Total: {total_num}")
            except:
                pass

        # Update filtered count
        current_filtered = self.filtered_count_var.get()
        if 'Showing:' in current_filtered:
            try:
                filtered_num = int(current_filtered.split(':')[1].strip()) - deleted_count
                self.filtered_count_var.set(f"Showing: {filtered_num}")
            except:
                pass

        # Update sum
        current_sum = self.filtered_sum_var.get()
        if 'Sum:' in current_sum:
            try:
                sum_str = current_sum.split(':')[1].strip().replace('$', '').replace(',', '')
                current_sum_val = float(sum_str)

                # Reverse the effect of deleted transactions
                for tx_type, amount in deleted_amounts:
                    if tx_type == 'Expense':
                        current_sum_val += amount  # Was subtracted, so add back
                    else:
                        current_sum_val -= amount  # Was added, so subtract

                if current_sum_val >= 0:
                    self.filtered_sum_var.set(f"Sum: ${current_sum_val:,.2f}")
                else:
                    self.filtered_sum_var.set(f"Sum: -${abs(current_sum_val):,.2f}")
            except:
                pass

    def clone_transaction(self):
        """Clone the selected transaction with today's date"""
        self.logger.debug("Entered")

        selected = self.transaction_tree.selection()
        if not selected:
            show_warning(self.frame, "Warning", "Please select a transaction to clone")
            return

        if len(selected) > 1:
            show_warning(self.frame, "Warning", "Please select only one transaction to clone")
            return

        try:
            transaction_id = selected[0]
            transaction = self.data_manager.get_transaction_by_id(transaction_id)

            if not transaction:
                show_error(self.frame, "Error", "Could not find the selected transaction")
                return

            # Create a new transaction with the same data but today's date
            today = datetime.now().strftime('%Y-%m-%d')

            if self.data_manager.add_transaction(
                today,
                transaction['amount'],
                transaction['description'],
                transaction['type'],
                transaction['category'],
                transaction['subcategory']
            ):
                # Add to tree directly instead of full refresh
                cloned_transaction = {
                    'date': today,
                    'type': transaction['type'],
                    'category': transaction['category'],
                    'subcategory': transaction['subcategory'],
                    'amount': transaction['amount'],
                    'description': transaction['description']
                }
                self._add_transaction_to_tree(cloned_transaction)

                # Refresh other tabs (Home, Budget, etc.) but not this one
                self.refresh_other_tabs_callback()

                show_info(self.frame, "Success", "Transaction cloned successfully!")
            else:
                show_error(self.frame, "Error", "Failed to clone transaction")

        except Exception as e:
            show_error(self.frame, "Error", f"Error cloning transaction: {str(e)}")

    def update_display(self):
        self.logger.debug("Entered")
        """Update the transaction list display with filters applied"""
        # Save current selection before clearing
        selected_ids = list(self.transaction_tree.selection())

        # Clear existing items
        for item in self.transaction_tree.get_children():
            self.transaction_tree.delete(item)

        # Get filter values
        filter_date_start = self.filter_date_start.get_date()
        filter_date_end = self.filter_date_end.get_date()
        filter_type = self.filter_type_var.get().strip()
        filter_category = self.filter_category_var.get().strip().lower()
        filter_subcategory = self.filter_subcategory_var.get().strip().lower()
        filter_amount_min = self.filter_amount_min_var.get().strip()
        filter_amount_max = self.filter_amount_max_var.get().strip()
        filter_description = self.filter_description_var.get().strip()

        # Parse date filters
        date_start = None
        date_end = None
        if filter_date_start:
            try:
                # get_date() returns a datetime object
                if hasattr(filter_date_start, 'date'):
                    date_start = filter_date_start.date()
                else:
                    date_start = filter_date_start
            except (ValueError, AttributeError, Exception):
                pass
        if filter_date_end:
            try:
                if hasattr(filter_date_end, 'date'):
                    date_end = filter_date_end.date()
                else:
                    date_end = filter_date_end
            except (ValueError, AttributeError, Exception):
                pass

        # Parse amount filters
        amount_min = None
        amount_max = None
        if filter_amount_min:
            try:
                amount_min = float(filter_amount_min)
            except ValueError:
                pass
        if filter_amount_max:
            try:
                amount_max = float(filter_amount_max)
            except ValueError:
                pass

        # Compile regex pattern for description (case-insensitive)
        description_pattern = None
        if filter_description:
            try:
                description_pattern = re.compile(filter_description, re.IGNORECASE)
            except re.error:
                # If invalid regex, treat as literal string
                description_pattern = re.compile(re.escape(filter_description), re.IGNORECASE)

        # Get all transactions
        all_transactions = self.data_manager.get_transactions_df().sort_values(by='date', ascending=False)

        # Apply view filter (All, Cash Flow, Net Worth)
        tx_view = self.tx_view_var.get()
        if tx_view == "Cash Flow":
            all_transactions = all_transactions[all_transactions['type'].isin(['Income', 'Expense'])]
        elif tx_view == "Net Worth":
            all_transactions = all_transactions[all_transactions['type'] == 'Contribution']

        total_count = len(all_transactions)
        filtered_count = 0
        filtered_sum = 0.0

        # Note: Filter dropdowns are now updated dynamically based on type/category selection
        # in _on_filter_type_changed and _on_filter_category_changed methods

        # Add transactions (most recent first)
        for index, transaction in all_transactions.iterrows():
            transaction_date = transaction.loc['date'].date()
            date_str = str(transaction_date)
            type_str = transaction.loc['type']
            category_str = transaction.loc['category']
            subcategory_str = transaction.loc['subcategory']
            amount_val = transaction.loc['amount']
            description_str = transaction.loc['description']

            # Apply date range filter
            try:
                if date_start and transaction_date < date_start:
                    continue
                if date_end and transaction_date > date_end:
                    continue
            except:
                continue

            # Apply type filter
            if filter_type and filter_type != type_str:
                continue

            # Apply category filter
            if filter_category and filter_category not in category_str.lower():
                continue

            # Apply subcategory filter
            if filter_subcategory and filter_subcategory not in subcategory_str.lower():
                continue

            # Apply amount range filter
            if amount_min is not None and amount_val < amount_min:
                continue
            if amount_max is not None and amount_val > amount_max:
                continue

            # Apply description regex filter
            if description_pattern and not description_pattern.search(description_str):
                continue

            filtered_count += 1
            # Calculate sum: Income adds, Expense subtracts, Contribution adds
            if type_str == 'Expense':
                filtered_sum -= amount_val
            else:
                filtered_sum += amount_val

            amount_str = f"${amount_val:.2f}"
            tag = "Income"
            if type_str == 'Expense':
                amount_str = f"-{amount_str}"
                tag = "Expense"
            elif type_str == 'Contribution':
                tag = "Contribution"

            # Check for orphaned categories (marked with ???)
            is_orphaned = category_str == '???' or subcategory_str == '???'
            if is_orphaned:
                tag = "Orphaned"
                # Add warning indicator to category/subcategory display
                if category_str == '???':
                    category_str = "⚠️ ???"
                if subcategory_str == '???':
                    subcategory_str = "⚠️ ???"

            self.transaction_tree.insert('', 'end', iid=transaction.loc['id'], values=(
                date_str,
                type_str,
                category_str,
                subcategory_str,
                amount_str,
                description_str
            ), tags=(tag,))

        # Update counts and sum
        self.total_count_var.set(f"Total: {total_count}")
        self.filtered_count_var.set(f"Showing: {filtered_count}")
        # Format sum with sign indicator
        if filtered_sum >= 0:
            self.filtered_sum_var.set(f"Sum: ${filtered_sum:,.2f}")
        else:
            self.filtered_sum_var.set(f"Sum: -${abs(filtered_sum):,.2f}")

        self.transaction_tree.tag_configure('Income', background="#03310e")
        self.transaction_tree.tag_configure('Expense', background="#530b0b")
        self.transaction_tree.tag_configure('Contribution', background="#1a3a52")
        self.transaction_tree.tag_configure('Orphaned', background="#8B4513", foreground="#FFD700")  # Brown bg, gold text

        # Restore selection if items still exist
        if selected_ids:
            existing_items = set(self.transaction_tree.get_children())
            items_to_select = [item_id for item_id in selected_ids if item_id in existing_items]
            if items_to_select:
                self.transaction_tree.selection_set(items_to_select)
                self.transaction_tree.see(items_to_select[0])
