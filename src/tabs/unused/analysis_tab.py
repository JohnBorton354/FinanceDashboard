"""
Analysis Tab
Provides financial summary and category breakdown analysis.
"""

import tkinter as tk
from tkinter import ttk
import pandas as pd

from constants import DATE_RANGES
from utils import format_currency
from typing import Callable
from Logger import *
from scaling import FontSizes, get_scaled_font

class AnalysisTab:
    """Handles financial analysis interface"""
    
    def __init__(self, parent_notebook, data_manager, refresh_callback: Callable):
        self.parent_notebook = parent_notebook
        self.data_manager = data_manager
        self.refresh_callback = refresh_callback
        self.logger = Logger.get_instance()
        self.logger.debug("Entered")
        self.initialized = False

        # Create the tab frame
        self.frame = ttk.Frame(parent_notebook)
        parent_notebook.add(self.frame, text="Analysis")
        
        # Initialize variables
        self.date_range_var = tk.StringVar(value="All Time")
        self.type_filter_var = tk.StringVar(value="All")
        self.category_filter_var = tk.StringVar(value="All")
        self.subcategory_filter_var = tk.StringVar(value="All")
        self.summary_labels = {}
        
        # Create the interface
        self.create_controls()
        self.create_summary_section()
        self.create_breakdown_section()
        
        # Initialize filter options
        self._initialize_filters()
        
        # Update display
        self.update_display()
        self.initialized = True
    
    def create_controls(self):
        self.logger.debug("Entered")
        """Create analysis controls"""
        control_frame = ttk.LabelFrame(self.frame, text="Analysis Filters", padding="10")
        control_frame.pack(fill='x', padx=10, pady=5)
        
        # Date range selector
        date_frame = ttk.Frame(control_frame)
        date_frame.pack(side='left', padx=5)
        ttk.Label(date_frame, text="Date Range:").pack(side='top')
        date_combo = ttk.Combobox(date_frame, textvariable=self.date_range_var,
                                 values=DATE_RANGES, width=12, state="readonly")
        date_combo.pack(side='top')
        date_combo.bind('<<ComboboxSelected>>', lambda e: self.update_display())
        
        # Transaction type filter
        type_frame = ttk.Frame(control_frame)
        type_frame.pack(side='left', padx=15)
        ttk.Label(type_frame, text="Transaction Type:").pack(side='top')
        self.type_filter_var = tk.StringVar(value="All")
        type_combo = ttk.Combobox(type_frame, textvariable=self.type_filter_var,
                                 values=["All", "Income", "Expense"], width=12, state="readonly")
        type_combo.pack(side='top')
        type_combo.bind('<<ComboboxSelected>>', lambda e: self._update_category_filter())
        
        # Category filter
        category_frame = ttk.Frame(control_frame)
        category_frame.pack(side='left', padx=15)
        ttk.Label(category_frame, text="Category:").pack(side='top')
        self.category_filter_var = tk.StringVar(value="All")
        self.category_combo = ttk.Combobox(category_frame, textvariable=self.category_filter_var,
                                          width=15, state="readonly")
        self.category_combo.pack(side='top')
        self.category_combo.bind('<<ComboboxSelected>>', lambda e: self._update_subcategory_filter())
        
        # Subcategory filter
        subcategory_frame = ttk.Frame(control_frame)
        subcategory_frame.pack(side='left', padx=15)
        ttk.Label(subcategory_frame, text="Subcategory:").pack(side='top')
        self.subcategory_filter_var = tk.StringVar(value="All")
        self.subcategory_combo = ttk.Combobox(subcategory_frame, textvariable=self.subcategory_filter_var,
                                         width=15, state="readonly")
        self.subcategory_combo.pack(side='top')
        self.subcategory_combo.bind('<<ComboboxSelected>>', lambda e: self.update_display())
        
        # Reset and refresh buttons
        button_frame = ttk.Frame(control_frame)
        button_frame.pack(side='right', padx=5)
        ttk.Button(button_frame, text="Reset Filters", 
                  command=self.reset_filters).pack(side='top', pady=2)
        ttk.Button(button_frame, text="Refresh", 
                  command=self.update_display).pack(side='top', pady=2)
    
    def create_summary_section(self):
        self.logger.debug("Entered")
        """Create financial summary section"""
        summary_frame = ttk.LabelFrame(self.frame, text="Financial Summary", padding="10")
        summary_frame.pack(fill='x', padx=10, pady=5)
        
        # Create summary labels
        summary_items = [
            ("Total Income", "total_income"),
            ("Total Expenses", "total_expenses"),
            ("Net Income", "net_income"),
            ("Average Monthly Income", "avg_monthly_income"),
            ("Average Monthly Expenses", "avg_monthly_expenses"),
            ("Savings Rate", "savings_rate")
        ]
        
        for i, (label, key) in enumerate(summary_items):
            row = i // 3
            col = (i % 3) * 3
            
            ttk.Label(summary_frame, text=f"{label}:",
                     font=get_scaled_font('Arial', FontSizes.LARGE, 'bold')).grid(row=row, column=col, sticky='w', pady=2)

            self.summary_labels[key] = ttk.Label(summary_frame, text="$0.00", font=get_scaled_font('Arial', FontSizes.LARGE))
            self.summary_labels[key].grid(row=row, column=col+1, sticky='w', padx=(10, 30))
    
    def create_breakdown_section(self):
        self.logger.debug("Entered")
        """Create category breakdown section"""
        breakdown_frame = ttk.LabelFrame(self.frame, text="Category Breakdown", padding="10")
        breakdown_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        # Remove the subcategory breakdown tab for simplicity
        # Create notebook for income/expense breakdown
        breakdown_notebook = ttk.Notebook(breakdown_frame)
        breakdown_notebook.pack(fill='both', expand=True)
        
        # Income breakdown
        income_frame = ttk.Frame(breakdown_notebook)
        breakdown_notebook.add(income_frame, text="Income Analysis")
        
        style = ttk.Style()
        style.configure("Treeview.Heading", font=get_scaled_font('Arial', FontSizes.LARGE, 'underline'))
        style.configure("Treeview.Column", font=get_scaled_font('Arial', FontSizes.NORMAL))

        self.income_tree = ttk.Treeview(income_frame, columns=('Category', 'Subcategory', 'Amount', 'Count', 'Percentage'), 
                                       show='headings', height=12)
        self.income_tree.heading('Category', text='Category')
        self.income_tree.heading('Subcategory', text='Subcategory')
        self.income_tree.heading('Amount', text='Amount')
        self.income_tree.heading('Count', text='Count')
        self.income_tree.heading('Percentage', text='Percentage')
        self.income_tree.column('Amount', anchor='e')
        self.income_tree.column('Count', anchor='e')
        self.income_tree.column('Percentage', anchor='e')
        
        income_scrollbar = ttk.Scrollbar(income_frame, orient='vertical', command=self.income_tree.yview)
        self.income_tree.configure(yscrollcommand=income_scrollbar.set)
        self.income_tree.pack(side='left', fill='both', expand=True)
        income_scrollbar.pack(side='right', fill='y')
        
        # Expense breakdown
        expense_frame = ttk.Frame(breakdown_notebook)
        breakdown_notebook.add(expense_frame, text="Expense Analysis")
        
        self.expense_tree = ttk.Treeview(expense_frame, columns=('Category', 'Subcategory', 'Amount', 'Count', 'Percentage'), 
                                        show='headings', height=12)
        self.expense_tree.heading('Category', text='Category')
        self.expense_tree.heading('Subcategory', text='Subcategory')
        self.expense_tree.heading('Amount', text='Amount')
        self.expense_tree.heading('Count', text='Count')
        self.expense_tree.heading('Percentage', text='Percentage')
        self.expense_tree.column('Amount', anchor='e')
        self.expense_tree.column('Count', anchor='e')
        self.expense_tree.column('Percentage', anchor='e')
        
        expense_scrollbar = ttk.Scrollbar(expense_frame, orient='vertical', command=self.expense_tree.yview)
        self.expense_tree.configure(yscrollcommand=expense_scrollbar.set)
        self.expense_tree.pack(side='left', fill='both', expand=True)
        expense_scrollbar.pack(side='right', fill='y')
    
    def _initialize_filters(self):
        self.logger.debug("Entered")
        """Initialize filter dropdowns with available options"""
        try:
            df = self.data_manager.get_transactions_df()
            if df.empty:
                return
            
            # Initialize category filter
            self._update_category_filter()
            
        except Exception as e:
            self.logger.error(f"Error initializing filters: {e}")
    
    def _update_category_filter(self):
        self.logger.debug("Entered")
        """Update category filter based on transaction type"""
        try:
            df = self.data_manager.get_transactions_df()
            if df.empty:
                return
            
            transaction_type = self.type_filter_var.get()
            
            if transaction_type == "All":
                categories = ["All"] + sorted(df['category'].unique().tolist())
            else:
                filtered_df = df[df['type'] == transaction_type]
                categories = ["All"] + sorted(filtered_df['category'].unique().tolist())
            
            self.category_combo['values'] = categories
            self.category_filter_var.set("All")
            self._update_subcategory_filter()
            self.update_display()
            
        except Exception as e:
            self.logger.error(f"Error updating category filter: {e}")
    
    def _update_subcategory_filter(self):
        self.logger.debug("Entered")
        """Update subcategory filter based on category"""
        try:
            df = self.data_manager.get_transactions_df()
            if df.empty or 'subcategory' not in df.columns:
                self.subcategory_combo['values'] = ["All"]
                self.subcategory_filter_var.set("All")
                return
            
            category = self.category_filter_var.get()
            transaction_type = self.type_filter_var.get()
            
            # Filter dataframe
            filtered_df = df.copy()
            if transaction_type != "All":
                filtered_df = filtered_df[filtered_df['type'] == transaction_type]
            if category != "All":
                filtered_df = filtered_df[filtered_df['category'] == category]
            
            # Get subcategories (excluding empty ones)
            subcategories = ["All"] + sorted([st for st in filtered_df['subcategory'].unique() if st.strip()])
            
            self.subcategory_combo['values'] = subcategories
            self.subcategory_filter_var.set("All")
            self.update_display()
            
        except Exception as e:
            self.logger.error(f"Error updating subcategory filter: {e}")
    
    def reset_filters(self):
        self.logger.debug("Entered")
        """Reset all filters to default values"""
        self.date_range_var.set("All Time")
        self.type_filter_var.set("All")
        self.category_filter_var.set("All")
        self.subcategory_filter_var.set("All")
        self._update_category_filter()
    
    def _apply_filters(self, df):
        self.logger.debug("Entered")
        """Apply all current filters to the dataframe"""
        if df.empty:
            return df
        
        # Apply date filter
        filtered_df = self.data_manager.get_transactions_df(self.date_range_var.get())

        # Apply type filter
        if self.type_filter_var.get() != "All":
            filtered_df = filtered_df.loc[filtered_df.loc['type'] == self.type_filter_var.get()]
        
        # Apply category filter
        if self.category_filter_var.get() != "All":
            filtered_df = filtered_df.loc[filtered_df.loc['category'] == self.category_filter_var.get()]
        
        # Apply subcategory filter
        if (self.subcategory_filter_var.get() != "All" and 
            'subcategory' in filtered_df.columns and 
            not filtered_df.empty):
            filtered_df = filtered_df.loc[filtered_df.loc['subcategory'] == self.subcategory_filter_var.get()]
 
        return filtered_df
    
    def update_display(self):
        self.logger.debug("Entered")
        """Update the analysis display"""
        try:
            # Get and filter data
            df = self.data_manager.get_transactions_df()
            if df.empty:
                self._clear_display()
                return
            
            # Apply all filters
            filtered_df = self._apply_filters(df)
            if filtered_df.empty:
                self._clear_display()
                return
            
            # Update summary
            self._update_summary(filtered_df)
            
            # Update detailed breakdowns
            self._update_detailed_breakdown(filtered_df, 'Income', self.income_tree)
            self._update_detailed_breakdown(filtered_df, 'Expense', self.expense_tree)
            
        except Exception as e:
            self.logger.error(f"Error updating analysis: {e}")
            self._clear_display()
    
    def _clear_display(self):
        self.logger.debug("Entered")
        """Clear all displays when no data"""
        # Clear summary
        for key in self.summary_labels:
            if key == 'savings_rate':
                self.summary_labels[key].config(text="0.0%", foreground='black')
            else:
                self.summary_labels[key].config(text="$0.00", foreground='black')
        
        # Clear trees
        for tree in [self.income_tree, self.expense_tree]:
            for item in tree.get_children():
                tree.delete(item)
    
    def _update_summary(self, df: pd.DataFrame):
        self.logger.debug("Entered")
        """Update financial summary"""
        summary = self.data_manager.get_financial_summary(df)
        
        # Update labels with colors
        self.summary_labels['total_income'].config(
            text=format_currency(summary['total_income']), foreground='green')
        
        self.summary_labels['total_expenses'].config(
            text=format_currency(summary['total_expenses']), foreground='red')
        
        net_color = 'green' if summary['net_income'] >= 0 else 'red'
        self.summary_labels['net_income'].config(
            text=format_currency(summary['net_income'], show_sign=True), foreground=net_color)
        
        self.summary_labels['avg_monthly_income'].config(
            text=format_currency(summary['avg_monthly_income']), foreground='green')
        
        self.summary_labels['avg_monthly_expenses'].config(
            text=format_currency(summary['avg_monthly_expenses']), foreground='red')
        
        # Calculate and display savings rate
        savings_rate = 0
        if summary['total_income'] > 0:
            savings_rate = (summary['net_income'] / summary['total_income']) * 100
        
        rate_color = 'green' if savings_rate >= 0 else 'red'
        self.summary_labels['savings_rate'].config(
            text=f"{savings_rate:.1f}%", foreground=rate_color)
    
    def _update_detailed_breakdown(self, df: pd.DataFrame, transaction_type: str, tree: ttk.Treeview):
        self.logger.debug("Entered")
        """Update detailed breakdown showing categories with expandable subcategories"""
        # Clear existing items
        for item in tree.get_children():
            tree.delete(item)
        
        # Filter by transaction type
        type_df = df[df['type'] == transaction_type]
        if type_df.empty:
            return
        
        total_amount = type_df['amount'].sum()
        
        # Group by category first
        category_grouped = type_df.groupby('category').agg({
            'amount': ['sum', 'count']
        }).round(2)
        category_grouped.columns = ['total_amount', 'count']
        category_grouped = category_grouped.reset_index()
        category_grouped['percentage'] = (category_grouped['total_amount'] / total_amount * 100).round(1)
        category_grouped = category_grouped.sort_values('total_amount', ascending=False)
        
        # Insert categories and their subcategories
        if 'subcategory' in df.columns:
            for _, cat_row in category_grouped.iterrows():
                category = cat_row['category']
                
                # Insert category as parent
                parent_id = tree.insert('', 'end', values=(
                    category,
                    '',  # No subcategory for parent
                    format_currency(cat_row['total_amount']),
                    int(cat_row['count']),
                    f"{cat_row['percentage']:.1f}%"
                ), tags=('category',))
                
                # Get subcategories for this category
                cat_df = type_df[type_df['category'] == category].copy()
                cat_df['subcategory_display'] = cat_df['subcategory'].apply(lambda x: x if x.strip() else "No Subcategory")
                
                subcategory_grouped = cat_df.groupby('subcategory_display').agg({
                    'amount': ['sum', 'count']
                }).round(2)
                subcategory_grouped.columns = ['total_amount', 'count']
                subcategory_grouped = subcategory_grouped.reset_index()
                subcategory_grouped['percentage'] = (subcategory_grouped['total_amount'] / cat_row['total_amount'] * 100).round(1)
                subcategory_grouped = subcategory_grouped.sort_values('total_amount', ascending=False)
                
                # Insert subcategories as children
                for _, sub_row in subcategory_grouped.iterrows():
                    tree.insert(parent_id, 'end', values=(
                        '',  # No category for child
                        sub_row['subcategory_display'],
                        format_currency(sub_row['total_amount']),
                        int(sub_row['count']),
                        f"{sub_row['percentage']:.1f}%"
                    ), tags=('subcategory',))
        else:
            # No subcategories available, just show categories
            for _, cat_row in category_grouped.iterrows():
                tree.insert('', 'end', values=(
                    cat_row['category'],
                    'N/A',
                    format_currency(cat_row['total_amount']),
                    int(cat_row['count']),
                    f"{cat_row['percentage']:.1f}%"
                ))