"""
Analysis Tab
Provides financial summary and category breakdown analysis.
"""

import tkinter as tk
from tkinter import ttk
import pandas as pd
from typing import Dict

from .constants import DATE_RANGES
from .utils import format_currency


class AnalysisTab:
    """Handles financial analysis interface"""
    
    def __init__(self, parent_notebook, data_manager):
        self.parent_notebook = parent_notebook
        self.data_manager = data_manager
        
        # Create the tab frame
        self.frame = ttk.Frame(parent_notebook)
        parent_notebook.add(self.frame, text="Analysis")
        
        # Initialize variables
        self.date_range_var = tk.StringVar(value="All Time")
        self.summary_labels = {}
        
        # Create the interface
        self.create_controls()
        self.create_summary_section()
        self.create_breakdown_section()
        
        # Update display
        self.update_display()
    
    def create_controls(self):
        """Create analysis controls"""
        control_frame = ttk.LabelFrame(self.frame, text="Analysis Controls", padding="10")
        control_frame.pack(fill='x', padx=10, pady=5)
        
        # Date range selector
        ttk.Label(control_frame, text="Date Range:").pack(side='left', padx=5)
        date_combo = ttk.Combobox(control_frame, textvariable=self.date_range_var,
                                 values=DATE_RANGES, width=15, state="readonly")
        date_combo.pack(side='left', padx=5)
        date_combo.bind('<<ComboboxSelected>>', lambda e: self.update_display())
        
        # Refresh button
        ttk.Button(control_frame, text="Refresh Analysis", 
                  command=self.update_display).pack(side='right', padx=5)
    
    def create_summary_section(self):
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
            row = i // 2
            col = (i % 2) * 2
            
            ttk.Label(summary_frame, text=f"{label}:", 
                     font=('Arial', 10, 'bold')).grid(row=row, column=col, sticky='w', pady=2)
            
            self.summary_labels[key] = ttk.Label(summary_frame, text="$0.00", font=('Arial', 10))
            self.summary_labels[key].grid(row=row, column=col+1, sticky='w', padx=(10, 30))
    
    def create_breakdown_section(self):
        """Create category breakdown section"""
        breakdown_frame = ttk.LabelFrame(self.frame, text="Category Breakdown", padding="10")
        breakdown_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        # Create notebook for income/expense breakdown
        breakdown_notebook = ttk.Notebook(breakdown_frame)
        breakdown_notebook.pack(fill='both', expand=True)
        
        # Income breakdown
        income_frame = ttk.Frame(breakdown_notebook)
        breakdown_notebook.add(income_frame, text="Income Categories")
        
        self.income_tree = ttk.Treeview(income_frame, columns=('Category', 'Amount', 'Percentage'), 
                                       show='headings', height=10)
        self.income_tree.heading('Category', text='Category')
        self.income_tree.heading('Amount', text='Amount')
        self.income_tree.heading('Percentage', text='Percentage')
        self.income_tree.column('Amount', anchor='e')
        self.income_tree.column('Percentage', anchor='e')
        
        income_scrollbar = ttk.Scrollbar(income_frame, orient='vertical', command=self.income_tree.yview)
        self.income_tree.configure(yscrollcommand=income_scrollbar.set)
        self.income_tree.pack(side='left', fill='both', expand=True)
        income_scrollbar.pack(side='right', fill='y')
        
        # Expense breakdown
        expense_frame = ttk.Frame(breakdown_notebook)
        breakdown_notebook.add(expense_frame, text="Expense Categories")
        
        self.expense_tree = ttk.Treeview(expense_frame, columns=('Category', 'Amount', 'Percentage'), 
                                        show='headings', height=10)
        self.expense_tree.heading('Category', text='Category')
        self.expense_tree.heading('Amount', text='Amount')
        self.expense_tree.heading('Percentage', text='Percentage')
        self.expense_tree.column('Amount', anchor='e')
        self.expense_tree.column('Percentage', anchor='e')
        
        expense_scrollbar = ttk.Scrollbar(expense_frame, orient='vertical', command=self.expense_tree.yview)
        self.expense_tree.configure(yscrollcommand=expense_scrollbar.set)
        self.expense_tree.pack(side='left', fill='both', expand=True)
        expense_scrollbar.pack(side='right', fill='y')
        
        # Subtype breakdown (if subtypes exist)
        subtype_frame = ttk.Frame(breakdown_notebook)
        breakdown_notebook.add(subtype_frame, text="Subtype Analysis")
        
        self.subtype_tree = ttk.Treeview(subtype_frame, columns=('Type', 'Category', 'Subtype', 'Amount', 'Count'), 
                                        show='headings', height=10)
        self.subtype_tree.heading('Type', text='Type')
        self.subtype_tree.heading('Category', text='Category')
        self.subtype_tree.heading('Subtype', text='Subtype')
        self.subtype_tree.heading('Amount', text='Total Amount')
        self.subtype_tree.heading('Count', text='Count')
        self.subtype_tree.column('Amount', anchor='e')
        self.subtype_tree.column('Count', anchor='e')
        
        subtype_scrollbar = ttk.Scrollbar(subtype_frame, orient='vertical', command=self.subtype_tree.yview)
        self.subtype_tree.configure(yscrollcommand=subtype_scrollbar.set)
        self.subtype_tree.pack(side='left', fill='both', expand=True)
        subtype_scrollbar.pack(side='right', fill='y')
    
    def update_display(self):
        """Update the analysis display"""
        try:
            # Get filtered data
            df = self.data_manager.get_transactions_df()
            if df.empty:
                self._clear_display()
                return
            
            # Apply date filter
            filtered_df = self.data_manager.filter_by_date_range(df, self.date_range_var.get())
            if filtered_df.empty:
                self._clear_display()
                return
            
            # Update summary
            self._update_summary(filtered_df)
            
            # Update category breakdowns
            self._update_category_breakdown(filtered_df, 'Income', self.income_tree)
            self._update_category_breakdown(filtered_df, 'Expense', self.expense_tree)
            self._update_subtype_breakdown(filtered_df)
            
        except Exception as e:
            print(f"Error updating analysis: {e}")
            self._clear_display()
    
    def _clear_display(self):
        """Clear all displays when no data"""
        # Clear summary
        for key in self.summary_labels:
            if key == 'savings_rate':
                self.summary_labels[key].config(text="0.0%", foreground='black')
            else:
                self.summary_labels[key].config(text="$0.00", foreground='black')
        
        # Clear trees
        for tree in [self.income_tree, self.expense_tree, self.subtype_tree]:
            for item in tree.get_children():
                tree.delete(item)
    
    def _update_summary(self, df: pd.DataFrame):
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
            text=format_currency(summary['avg_monthly_income']), foreground='black')
        
        self.summary_labels['avg_monthly_expenses'].config(
            text=format_currency(summary['avg_monthly_expenses']), foreground='black')
        
        # Calculate and display savings rate
        savings_rate = 0
        if summary['total_income'] > 0:
            savings_rate = (summary['net_income'] / summary['total_income']) * 100
        
        rate_color = 'green' if savings_rate >= 0 else 'red'
        self.summary_labels['savings_rate'].config(
            text=f"{savings_rate:.1f}%", foreground=rate_color)
    
    def _update_category_breakdown(self, df: pd.DataFrame, transaction_type: str, tree: ttk.Treeview):
        """Update category breakdown for income or expenses"""
        # Clear existing items
        for item in tree.get_children():
            tree.delete(item)
        
        # Get category breakdown
        category_breakdown = self.data_manager.get_category_breakdown(transaction_type, df)
        if category_breakdown.empty:
            return
        
        total_amount = category_breakdown.sum()
        
        for category, amount in category_breakdown.items():
            percentage = (amount / total_amount * 100) if total_amount > 0 else 0
            tree.insert('', 'end', values=(
                category,
                format_currency(amount),
                f"{percentage:.1f}%"
            ))
    
    def _update_subtype_breakdown(self, df: pd.DataFrame):
        """Update subtype breakdown"""
        # Clear existing items
        for item in self.subtype_tree.get_children():
            self.subtype_tree.delete(item)
        
        # Check if subtypes exist
        if 'subtype' not in df.columns:
            return
        
        # Get subtype breakdown
        subtype_data = df[df['subtype'] != ''].groupby(['type', 'category', 'subtype']).agg({
            'amount': ['sum', 'count']
        }).round(2)
        
        if subtype_data.empty:
            return
        
        # Flatten column names
        subtype_data.columns = ['total_amount', 'count']
        subtype_data = subtype_data.reset_index()
        
        # Sort by total amount descending
        subtype_data = subtype_data.sort_values('total_amount', ascending=False)
        
        for _, row in subtype_data.iterrows():
            self.subtype_tree.insert('', 'end', values=(
                row['type'],
                row['category'],
                row['subtype'],
                format_currency(row['total_amount']),
                int(row['count'])
            ))
