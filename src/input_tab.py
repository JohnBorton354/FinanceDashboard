"""
Input Tab
Handles manual transaction input and display.
"""

import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime
from typing import Callable

from constants import INCOME_CATEGORIES, EXPENSE_CATEGORIES, INCOME_SUBTYPES, EXPENSE_SUBTYPES


class InputTab:
    """Handles transaction input interface"""
    
    def __init__(self, parent_notebook, data_manager, refresh_callback: Callable):
        self.parent_notebook = parent_notebook
        self.data_manager = data_manager
        self.refresh_callback = refresh_callback
        
        # Create the tab frame
        self.frame = ttk.Frame(parent_notebook)
        parent_notebook.add(self.frame, text="Input Transactions")
        
        # Initialize variables
        self.init_variables()
        
        # Create the interface
        self.create_input_form()
        self.create_transaction_list()
        
        # Update display
        self.update_display()
    
    def init_variables(self):
        """Initialize tkinter variables"""
        self.date_var = tk.StringVar(value=datetime.now().strftime("%Y-%m-%d"))
        self.type_var = tk.StringVar()
        self.category_var = tk.StringVar()
        self.subtype_var = tk.StringVar()
        self.amount_var = tk.StringVar()
        self.description_var = tk.StringVar()
    
    def create_input_form(self):
        """Create the transaction input form"""
        form_frame = ttk.LabelFrame(self.frame, text="Add New Transaction", padding="10")
        form_frame.pack(fill='x', padx=10, pady=5)
        
        # Date
        ttk.Label(form_frame, text="Date:").grid(row=0, column=0, sticky='w', pady=2)
        ttk.Entry(form_frame, textvariable=self.date_var, width=15).grid(row=0, column=1, sticky='w', padx=5)
        
        # Type
        ttk.Label(form_frame, text="Type:").grid(row=0, column=2, sticky='w', pady=2, padx=(20,0))
        type_combo = ttk.Combobox(form_frame, textvariable=self.type_var, values=["Income", "Expense"], width=12)
        type_combo.grid(row=0, column=3, sticky='w', padx=5)
        type_combo.bind('<<ComboboxSelected>>', self.update_categories)
        
        # Category
        ttk.Label(form_frame, text="Category:").grid(row=1, column=0, sticky='w', pady=2)
        self.category_combo = ttk.Combobox(form_frame, textvariable=self.category_var, width=15)
        self.category_combo.grid(row=1, column=1, sticky='w', padx=5)
        self.category_combo.bind('<<ComboboxSelected>>', self.update_subtypes)
        
        # Subtype
        ttk.Label(form_frame, text="Subtype:").grid(row=1, column=2, sticky='w', pady=2, padx=(20,0))
        self.subtype_combo = ttk.Combobox(form_frame, textvariable=self.subtype_var, width=12)
        self.subtype_combo.grid(row=1, column=3, sticky='w', padx=5)
        
        # Amount
        ttk.Label(form_frame, text="Amount:").grid(row=2, column=0, sticky='w', pady=2)
        ttk.Entry(form_frame, textvariable=self.amount_var, width=12).grid(row=2, column=1, sticky='w', padx=5)
        
        # Description
        ttk.Label(form_frame, text="Description:").grid(row=2, column=2, sticky='w', pady=2, padx=(20,0))
        ttk.Entry(form_frame, textvariable=self.description_var, width=30).grid(row=2, column=3, sticky='w', padx=5)
        
        # Buttons
        button_frame = ttk.Frame(form_frame)
        button_frame.grid(row=3, column=0, columnspan=4, pady=10)
        
        ttk.Button(button_frame, text="Add Transaction", command=self.add_transaction).pack(side='left', padx=5)
        ttk.Button(button_frame, text="Clear Form", command=self.clear_form).pack(side='left', padx=5)
    
    def create_transaction_list(self):
        """Create the transaction list display"""
        list_frame = ttk.LabelFrame(self.frame, text="Recent Transactions", padding="10")
        list_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        # Create treeview
        columns = ('Date', 'Type', 'Category', 'Subtype', 'Amount', 'Description')
        self.transaction_tree = ttk.Treeview(list_frame, columns=columns, show='headings', height=15)
        
        # Configure columns
        for col in columns:
            self.transaction_tree.heading(col, text=col)
            if col == 'Amount':
                self.transaction_tree.column(col, width=100, anchor='center')
            elif col in ['Date', 'Subtype']:
                self.transaction_tree.column(col, width=100, anchor = 'center')
            else:
                self.transaction_tree.column(col, width=120, anchor = 'center')
        
        # Scrollbar
        scrollbar = ttk.Scrollbar(list_frame, orient='vertical', command=self.transaction_tree.yview)
        self.transaction_tree.configure(yscrollcommand=scrollbar.set)
        
        self.transaction_tree.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')
        
        # Delete button
        ttk.Button(list_frame, text="Delete Selected", command=self.delete_transaction).pack(pady=5)
    
    def update_categories(self, event=None):
        """Update category dropdown based on transaction type"""
        transaction_type = self.type_var.get()
        
        if transaction_type == "Income":
            categories = INCOME_CATEGORIES
        elif transaction_type == "Expense":
            categories = EXPENSE_CATEGORIES
        else:
            categories = []
        
        self.category_combo['values'] = categories
        self.category_var.set("")
        self.subtype_var.set("")
        self.subtype_combo['values'] = []
    
    def update_subtypes(self, event=None):
        """Update subtype dropdown based on category"""
        category = self.category_var.get()
        transaction_type = self.type_var.get()
        
        if transaction_type == "Income":
            subtypes = INCOME_SUBTYPES.get(category, [])
        else:
            subtypes = EXPENSE_SUBTYPES.get(category, [])
        
        self.subtype_combo['values'] = subtypes
        self.subtype_var.set("")
    
    def add_transaction(self):
        """Add a new transaction"""
        try:
            # Validate inputs
            if not all([self.date_var.get(), self.type_var.get(), self.category_var.get(), self.amount_var.get()]):
                messagebox.showerror("Error", "Please fill in all required fields")
                return
            
            # Validate date format
            datetime.strptime(self.date_var.get(), "%Y-%m-%d")
            
            # Validate amount
            amount = float(self.amount_var.get())
            if amount <= 0:
                messagebox.showerror("Error", "Amount must be positive")
                return
            
            # Create transaction
            transaction = {
                "date": self.date_var.get(),
                "type": self.type_var.get(),
                "category": self.category_var.get(),
                "subtype": self.subtype_var.get(),
                "amount": amount,
                "description": self.description_var.get()
            }
            
            # Add to data manager
            if self.data_manager.add_transaction(transaction):
                self.clear_form()
                self.refresh_callback()
                messagebox.showinfo("Success", "Transaction added successfully!")
            else:
                messagebox.showerror("Error", "Failed to save transaction")
                
        except ValueError as e:
            messagebox.showerror("Error", f"Invalid input: {str(e)}")
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {str(e)}")
    
    def clear_form(self):
        """Clear the input form"""
        self.date_var.set(datetime.now().strftime("%Y-%m-%d"))
        self.type_var.set("")
        self.category_var.set("")
        self.subtype_var.set("")
        self.amount_var.set("")
        self.description_var.set("")
    
    def delete_transaction(self):
        """Delete selected transaction"""
        selected = self.transaction_tree.selection()
        if not selected:
            messagebox.showwarning("Warning", "Please select a transaction to delete")
            return
        
        if messagebox.askyesno("Confirm", "Are you sure you want to delete this transaction?"):
            try:
                # Get the first selected item (assuming single selection)
                item_values = self.transaction_tree.item(selected[0])['values']
                if not item_values:
                    return
                
                # Find transaction by matching date, type, category, amount
                date_str = item_values[0]
                transaction_type = item_values[1]
                category = item_values[2]
                amount_str = item_values[4].replace('$', '').replace('-', '').replace(',', '')
                amount = float(amount_str)
                
                # Find matching transaction
                for transaction in self.data_manager.transactions:
                    if (transaction['date'] == date_str and 
                        transaction['type'] == transaction_type and
                        transaction['category'] == category and
                        abs(transaction['amount'] - amount) < 0.01):  # Handle floating point comparison
                        
                        if self.data_manager.delete_transaction(transaction['id']):
                            self.refresh_callback()
                            messagebox.showinfo("Success", "Transaction deleted successfully!")
                        else:
                            messagebox.showerror("Error", "Failed to delete transaction")
                        break
                        
            except Exception as e:
                messagebox.showerror("Error", f"Error deleting transaction: {str(e)}")
    
    def update_display(self):
        """Update the transaction list display"""
        # Clear existing items
        for item in self.transaction_tree.get_children():
            self.transaction_tree.delete(item)
        
        # Add transactions (most recent first)
        for transaction in sorted(self.data_manager.transactions, key=lambda x: x['date'], reverse=True):
            amount_str = f"${transaction['amount']:.2f}"
            tag = "Income"
            if transaction['type'] == 'Expense':
                amount_str = f"-{amount_str}"
                tag = "Expense"
            
            self.transaction_tree.insert('', 'end', values=(
                transaction['date'],
                transaction['type'],
                transaction['category'],
                transaction.get('subtype', ''),
                amount_str,
                transaction['description'],
                tag
            ))
        
        self.transaction_tree.tag_configure('Income', background="#03310e")
        self.transaction_tree.tag_configure('Expense', background="#530b0b")