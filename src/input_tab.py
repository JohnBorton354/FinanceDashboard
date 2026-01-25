"""
Input Tab
Handles manual transaction input and display.
Now includes column sorting, inline editing, and CSV export of existing transactions.
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime
from typing import Callable
import csv

from constants import INCOME_CATEGORIES, EXPENSE_CATEGORIES, INCOME_SUBCATEGORIES, EXPENSE_SUBCATEGORIES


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
        
        # Track sort state for each column
        self.sort_reverse = {}
        
        # Create the interface
        self.create_input_form()
        self.create_transaction_list()

        # Learn from existing data
        self.data_manager.learn_from_existing_data()
        
        # Update display
        self.update_display()
    
    def init_variables(self):
        """Initialize tkinter variables"""
        self.date_var = tk.StringVar(value=datetime.now().strftime("%Y-%m-%d"))
        self.type_var = tk.StringVar()
        self.category_var = tk.StringVar()
        self.subcategory_var = tk.StringVar()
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
        self.category_combo.bind('<<ComboboxSelected>>', self.update_subcategories)
        
        # Subcategory
        ttk.Label(form_frame, text="Subcategory:").grid(row=1, column=2, sticky='w', pady=2, padx=(20,0))
        self.subcategory_combo = ttk.Combobox(form_frame, textvariable=self.subcategory_var, width=12)
        self.subcategory_combo.grid(row=1, column=3, sticky='w', padx=5)
        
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
        list_frame = ttk.LabelFrame(self.frame, text="Recent Transactions (Double-click to edit, Click headers to sort)", padding="10")
        list_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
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
        
        ttk.Button(action_button_frame, text="Delete Selected", command=self.delete_transaction).pack(side='left', padx=5)

    def _sort_column(self, col):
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

            # print(values[0], values[5], abs(transaction.loc['amount'] - float(amount_str)))
            if (str(transaction.loc[0,'date'].date()) == str(values[0]) and 
                transaction.loc[0,'description'] == values[5]):
                self._show_edit_dialog(item_id, transaction)
            else:
                print("Failed to match date: ({}) Tree - '{}', DB - '{}' or".format(values[0]==transaction.loc[0,'date'].date(), values[0], transaction.loc[0,'date'].date()))
                print("Failed to match description ({}): Tree - '{}', DB - '{}'".format(values[5]==transaction.loc[0,'description'], values[5], transaction.loc[0,'description']))

        except Exception as e:
            messagebox.showerror("Error", f"Error accessing transaction: {str(e)}")
            pass
    
    def _show_edit_dialog(self, item_id, transaction):
        """Show dialog to edit transaction"""
        dialog = tk.Toplevel(self.frame)
        dialog.title("Edit Transaction")
        dialog.geometry("450x350")
        dialog.transient(self.frame)
        dialog.grab_set()
        
        # Date
        ttk.Label(dialog, text="Date:").grid(row=0, column=0, sticky='w', padx=10, pady=5)
        date_var = tk.StringVar(value=transaction.loc[0,'date'].date())
        ttk.Entry(dialog, textvariable=date_var, width=30).grid(row=0, column=1, sticky='w', padx=10, pady=5)
        
        # Type
        ttk.Label(dialog, text="Type:").grid(row=1, column=0, sticky='w', padx=10, pady=5)
        type_var = tk.StringVar(value=transaction.loc[0,'type'])
        type_combo = ttk.Combobox(dialog, textvariable=type_var, 
                                values=['Income', 'Expense', 'Retirement/Savings'], 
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
            category_combo.config(values=self.data_manager.get_categories(type_combo.get()))
            category_combo.set('')
            subcategory_combo.set('')
        
        def update_subcategory_options(event):
            subcategory_combo.config(values=self.data_manager.get_subcategories(type_combo.get(), category_combo.get()))
            subcategory_combo.set('')
        
        type_combo.bind("<<ComboboxSelected>>", update_category_options)
        category_combo.bind("<<ComboboxSelected>>", update_subcategory_options)
        
        # Buttons
        button_frame = ttk.Frame(dialog)
        button_frame.grid(row=6, column=0, columnspan=2, pady=20)
        
        def save_edit():
            new_date = date_var.get().strip()
            new_type = type_var.get()
            new_category = category_var.get().strip()
            new_subcategory = subcategory_var.get().strip()
            new_amount_str = amount_var.get().strip()
            new_description = description_var.get().strip()
            
            # Validate inputs
            if not all([new_date, new_type, new_category, new_amount_str]):
                messagebox.showwarning("Missing Fields", "Please fill in all required fields.")
                return
            
            # Validate date format
            try:
                datetime.strptime(new_date, "%Y-%m-%d")
            except ValueError:
                messagebox.showwarning("Invalid Date", "Date must be in YYYY-MM-DD format.")
                return
            
            # Validate amount
            try:
                new_amount = float(new_amount_str)
                if new_amount <= 0:
                    messagebox.showwarning("Invalid Amount", "Amount must be positive.")
                    return
            except ValueError:
                messagebox.showwarning("Invalid Amount", "Please enter a valid number for amount.")
                return
            
            # get id of matching transaction:
            if type(transaction.loc[0,'date']) != str:
                prev_date = transaction.loc[0,'date'].date()
            else:
                prev_date = transaction.loc[0,'date']
            prev_row = self.data_manager.get_transaction(prev_date, 
                                                         transaction.loc[0,'description'],
                                                         transaction.loc[0,'amount'])


            if len(prev_row) == 0:
                messagebox.showerror("Error", "Unable to find transaction in DB.")
                return
            prev_id = prev_row.loc[0, 'id']
            # Update transaction
            transaction['date'] = new_date
            transaction['type'] = new_type
            transaction['category'] = new_category
            transaction['subcategory'] = new_subcategory
            transaction['amount'] = new_amount
            transaction['description'] = new_description
            
    # def update_transaction(self, transaction_id: int, date: str = None, 
    #                       amount: float = None, description: str = None,
    #                       type: str = None, category: str = None, 
    #                       subcategory: str = None, notes: str = None) -> bool:
            

            # Save changes
            if self.data_manager.update_transaction(prev_id,new_date,new_amount,new_description,new_type,new_category,new_subcategory):
                            # Save mapping if requested
                self.data_manager.update_all_similar_transactions(new_description, new_type, new_category, new_subcategory)
                self.refresh_callback()
                messagebox.showinfo("Success", "Transaction updated successfully!")
                dialog.destroy()
            else:
                messagebox.showerror("Error", "Failed to save changes.")
        
        ttk.Button(button_frame, text="Save", command=save_edit).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Cancel", command=dialog.destroy).pack(side=tk.LEFT, padx=5)
        
        # Center dialog
        dialog.update_idletasks()
        x = (dialog.winfo_screenwidth() // 2) - (dialog.winfo_width() // 2)
        y = (dialog.winfo_screenheight() // 2) - (dialog.winfo_height() // 2)
        dialog.geometry(f"+{x}+{y}")
    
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
        self.subcategory_var.set("")
        self.subcategory_combo['values'] = []
    
    def update_subcategories(self, event=None):
        """Update subcategory dropdown based on category"""
        category = self.category_var.get()
        transaction_type = self.type_var.get()
        
        if transaction_type == "Income":
            subcategories = INCOME_SUBCATEGORIES.get(category, [])
        else:
            subcategories = EXPENSE_SUBCATEGORIES.get(category, [])
        
        self.subcategory_combo['values'] = subcategories
        self.subcategory_var.set("")
    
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
                "subcategory": self.subcategory_var.get(),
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
        self.subcategory_var.set("")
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
                for transaction in self.data_manager.get_transactions_df():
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
        for index, transaction in self.data_manager.get_transactions_df().sort_values(by='date', ascending = False).iterrows():
            amount_str = f"${transaction.loc['amount']:.2f}"
            tag = "Income"
            if transaction.loc['type'] == 'Expense':
                amount_str = f"-{amount_str}"
                tag = "Expense"
            elif transaction.loc['type'] == 'Retirement/Savings':
                tag = "Retirement"
            
            self.transaction_tree.insert('', 'end', iid=transaction.loc['id'], values=(
                transaction.loc['date'].date(),
                transaction.loc['type'],
                transaction.loc['category'],
                transaction.loc['subcategory'],
                amount_str,
                transaction.loc['description']
            ), tags=(tag,))
        
        self.transaction_tree.tag_configure('Income', background="#03310e")
        self.transaction_tree.tag_configure('Expense', background="#530b0b")
        self.transaction_tree.tag_configure('Retirement', background="#1a3a52")
