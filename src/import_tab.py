"""
Import Tab
Handles CSV import functionality with date parsing, validation, and intelligent category mapping.
Now includes inline editing of categories and subtypes, column sorting, and filtering.
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import csv
import os
from datetime import datetime
from typing import List, Dict, Callable, Optional
import json

from utils import DateParser


class CategoryMapper:
    """Learns and applies category/subtype mappings based on transaction descriptions"""
    
    def __init__(self, mapping_file='category_mappings.json'):
        self.mapping_file = mapping_file
        self.mappings = self.load_mappings()
    
    def load_mappings(self) -> Dict:
        """Load saved category mappings from file"""
        if os.path.exists(self.mapping_file):
            try:
                with open(self.mapping_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                print(f"Error loading mappings: {e}")
                return {}
        return {}
    
    def save_mappings(self):
        """Save category mappings to file"""
        try:
            with open(self.mapping_file, 'w', encoding='utf-8') as f:
                json.dump(self.mappings, indent=2, fp=f)
        except Exception as e:
            print(f"Error saving mappings: {e}")
    
    def learn_from_transaction(self, description: str, category: str, subtype: str, transaction_type: str, single = True):
        """Learn category/subtype mapping from a transaction"""
        if not description:
            return
        
        # Create a normalized key from description
        key = self._normalize_description(description)
        
        # Check if this description already exists with different category/subtype
        # if key in self.mappings:
        #     existing = self.mappings[key]
        #     # If mapping conflict detected, mark as ambiguous and don't use for prediction
        #     print("prev: {}, {}, {}".format(existing['category'], existing['subtype'], existing['type']))
        #     print("post: {}, {}, {}".format(category, subtype, transaction_type))
        #     if (existing['category'] != category or 
        #         existing['subtype'] != subtype or 
        #         existing['type'] != transaction_type):
        #         self.mappings[key] = {
        #             'category': None,
        #             'subtype': None,
        #             'type': None,
        #             'ambiguous': True,
        #             'original_description': description
        #         }
        #         return
        
        # Store the mapping
        self.mappings[key] = {
            'category': category,
            'subtype': subtype,
            'type': transaction_type,
            'original_description': description
        }
        if single:
            self.save_mappings()
    
    def learn_from_transactions(self, transactions: List[Dict], single = False):
        """Learn from multiple transactions"""
        for txn in transactions:
            if txn.get('description') and txn.get('category'):
                self.learn_from_transaction(
                    txn['description'],
                    txn['category'],
                    txn.get('subtype', ''),
                    txn['type']
                )
        self.save_mappings()
    
    def predict_category(self, description: str, transaction_type: str) -> Optional[Dict]:
        """Predict category/subtype based on description"""
        if not description:
            return None
        
        key = self._normalize_description(description)
        
        # Exact match
        if key in self.mappings:
            mapping = self.mappings[key]
            # Don't predict if marked as ambiguous
            if mapping.get('ambiguous'):
                return None
            if mapping['type'] == transaction_type:
                return {
                    'category': mapping['category'],
                    'subtype': mapping['subtype']
                }
        
        # Don't do partial matching - only use exact matches to avoid ambiguity
        return None
    
    def _normalize_description(self, description: str) -> str:
        """Normalize description for matching"""
        # Convert to lowercase, remove extra whitespace
        normalized = ' '.join(description.lower().split())
        # Remove common punctuation
        for char in '.,!?;:':
            normalized = normalized.replace(char, '')
        return normalized


class ImportTab:
    """Handles CSV import interface with intelligent category mapping and inline editing"""
    
    def __init__(self, parent_notebook, data_manager, refresh_callback: Callable):
        self.parent_notebook = parent_notebook
        self.data_manager = data_manager
        self.refresh_callback = refresh_callback
        
        # Create the tab frame
        self.frame = ttk.Frame(parent_notebook)
        parent_notebook.add(self.frame, text="Import CSV")
        
        # Initialize variables
        self.csv_file_var = tk.StringVar()
        self.import_status_var = tk.StringVar(value="Select a CSV file to preview")
        self.csv_preview_data = []
        self.unidentified_rows = []
        self.show_needs_review_only = tk.BooleanVar(value=False)
        
        # Initialize category mapper
        self.category_mapper = CategoryMapper()
        
        # Create the interface
        self.create_instructions()
        self.create_file_selection()
        self.create_preview_section()
        self.create_control_buttons()
        
        # Learn from existing data
        self.learn_from_existing_data()
    
    def learn_from_existing_data(self):
        """Learn categories from existing transactions in the data manager"""
        try:
            existing_transactions = self.data_manager.load_data()
            if existing_transactions:
                self.category_mapper.learn_from_transactions(existing_transactions)
        except Exception as e:
            print(f"Error learning from existing data: {e}")
    
    def create_instructions(self):
        """Create the instructions section"""
        instructions_frame = ttk.LabelFrame(self.frame, text="CSV Import Instructions", padding="10")
        instructions_frame.pack(fill='x', padx=10, pady=5)
        
        instructions = """CSV File Format Requirements:
• Required columns: date, type, amount, description
• Optional columns: category, subtype
• Smart Import: If category/subtype are missing, the system will try to identify them based on learned patterns
• Date formats supported: YYYY-MM-DD or MM/DD/YYYY (e.g., 2024-01-15 or 01/15/2024)
• Type: "Income" or "Expense"
• Amount: Positive numbers only
• Double-click any transaction to edit category/subtype before importing
• Click column headers to sort
• Unidentified transactions will be exported to a separate CSV for manual review"""
        
        ttk.Label(instructions_frame, text=instructions, justify='left', font=('Courier', 9)).pack(anchor='w')
    
    def create_file_selection(self):
        """Create the file selection section"""
        file_frame = ttk.LabelFrame(self.frame, text="Select CSV File", padding="10")
        file_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Entry(file_frame, textvariable=self.csv_file_var, width=60).pack(side='left', padx=(0, 10))
        ttk.Button(file_frame, text="Browse", command=self.browse_csv_file).pack(side='left', padx=5)
        ttk.Button(file_frame, text="Preview", command=self.preview_csv).pack(side='left', padx=5)
    
    def create_preview_section(self):
        """Create the preview section"""
        preview_frame = ttk.LabelFrame(self.frame, text="CSV Preview (Double-click to edit, Click headers to sort)", padding="10")
        preview_frame.pack(fill='both', expand=True, padx=5, pady=2)
        
        # Create preview treeview
        self.preview_columns = ('date', 'type', 'category', 'subtype', 'amount', 'description', 'status')
        self.preview_tree = ttk.Treeview(preview_frame, columns=self.preview_columns, show='headings', height=12)
        
        # Track sort state for each column
        self.sort_reverse = {col: False for col in self.preview_columns}
        
        column_widths = {
            'date': 100,
            'type': 80,
            'category': 120,
            'subtype': 100,
            'amount': 100,
            'description': 200,
            'status': 100
        }
        
        # Setup columns with sorting
        for col in self.preview_columns:
            self.preview_tree.heading(col, text=col.title(), 
                                     command=lambda c=col: self._sort_column(c))
            width = column_widths.get(col, 120)
            anchor = 'e' if col == 'amount' else 'w'
            self.preview_tree.column(col, width=width, anchor=anchor)
        
        # Preview scrollbar
        preview_scrollbar = ttk.Scrollbar(preview_frame, orient='vertical', command=self.preview_tree.yview)
        self.preview_tree.configure(yscrollcommand=preview_scrollbar.set)
        
        self.preview_tree.pack(side='left', fill='both', expand=True)
        preview_scrollbar.pack(side='right', fill='y')
        
        # Add tags for color coding
        self.preview_tree.tag_configure('identified', background="#03310e")
        self.preview_tree.tag_configure('unidentified', background="#530b0b")
        self.preview_tree.tag_configure('edited', background="#1a3a52")
        
        # Bind double-click event
        self.preview_tree.bind('<Double-1>', self._on_double_click)
    
    def _sort_column(self, col):
        """Sort treeview by column"""
        # Get all items as list of (values, item_id)
        items = [(self.preview_tree.set(item, col), item) for item in self.preview_tree.get_children('')]
        
        # Determine sort function based on column
        if col == 'amount':
            # Sort numerically for amount
            items.sort(key=lambda x: float(x[0]) if x[0] else 0, reverse=self.sort_reverse[col])
        elif col == 'date':
            # Sort by date
            items.sort(key=lambda x: x[0], reverse=self.sort_reverse[col])
        else:
            # Sort alphabetically for other columns
            items.sort(key=lambda x: x[0].lower(), reverse=self.sort_reverse[col])
        
        # Rearrange items in sorted positions
        for index, (val, item) in enumerate(items):
            self.preview_tree.move(item, '', index)
        
        # Toggle sort direction for next click
        self.sort_reverse[col] = not self.sort_reverse[col]
        
        # Update column heading to show sort direction
        direction = '▼' if self.sort_reverse[col] else '▲'
        self.preview_tree.heading(col, text=f"{col.title()} {direction}")
        
        # Reset other column headings
        for other_col in self.preview_columns:
            if other_col != col:
                self.preview_tree.heading(other_col, text=other_col.title())
    
    def _toggle_needs_review_filter(self):
        """Toggle filter to show only transactions needing review"""
        self.show_needs_review_only.set(not self.show_needs_review_only.get())
        self._refresh_preview_display()
        
        # Update button text
        if self.show_needs_review_only.get():
            self.filter_button.config(text="Show All")
        else:
            self.filter_button.config(text="Show Needs Review Only")
    
    def _refresh_preview_display(self):
        """Refresh the preview tree display based on current filter"""
        # Clear tree
        for item in self.preview_tree.get_children():
            self.preview_tree.delete(item)
        
        # Determine which rows to display
        if self.show_needs_review_only.get():
            rows_to_display = [row for row in self.csv_preview_data if row['needs_review']]
        else:
            rows_to_display = self.csv_preview_data[:1000]  # Show first 1000 rows
        
        # Display rows
        for row in rows_to_display:
            self.preview_tree.insert('', 'end', 
                values=(
                    row['date'],
                    row['type'],
                    row['category'],
                    row['subtype'],
                    row['amount'],
                    row['description'],
                    row['status']
                ),
                tags=(row['tag'],)
            )
    
    def create_control_buttons(self):
        """Create the control buttons"""
        control_frame = ttk.Frame(self.frame)
        control_frame.pack(fill='x', pady=10)
        
        ttk.Label(control_frame, textvariable=self.import_status_var).pack(side='left', padx=10)
        
        button_frame = ttk.Frame(control_frame)
        button_frame.pack(side='right', padx=10)
        
        # Add filter button
        self.filter_button = ttk.Button(button_frame, text="Show Needs Review Only", 
                                       command=self._toggle_needs_review_filter)
        self.filter_button.pack(side='left', padx=5)
        
        ttk.Button(button_frame, text="Save Mappings", command=self.save_mappings).pack(side='left', padx=5)
        ttk.Button(button_frame, text="Import All", command=self.import_csv_data).pack(side='left', padx=5)
        ttk.Button(button_frame, text="Export Unidentified", command=self.export_unidentified).pack(side='left', padx=5)
        ttk.Button(button_frame, text="Clear Preview", command=self.clear_preview).pack(side='left', padx=5)
        ttk.Button(button_frame, text="Clear All Data", command = self.delete_transactions).pack(side='left', padx=5)
       # ttk.Button(button_frame, text="Export Template", command=self.data_manager.export_csv_template).pack(side='left', padx=5)
    
    def delete_transactions(self):
        if not messagebox.askyesno("Confirm Deletion", "This cannot be undone"):
            return
    
        self.data_manager.delete_transactions()
        self.refresh_callback()

    def _on_double_click(self, event):
        """Handle double-click to edit category/subtype"""
        item = self.preview_tree.selection()
        if not item:
            return
        
        item_id = item[0]
        values = self.preview_tree.item(item_id, 'values')
        
        # Find corresponding data row
        for row in self.csv_preview_data:
            if (row['date'] == values[0] and 
                row['description'] == values[5] and 
                row['amount'] == values[4]):
                self._show_edit_dialog(item_id, row)
                break
    
    def _show_edit_dialog(self, item_id, row_data):
        """Updated dialog with Retirement/Savings type support"""
        dialog = tk.Toplevel(self.frame)
        dialog.title("Edit Transaction Category")
        dialog.geometry("450x300")
        dialog.transient(self.frame)
        dialog.grab_set()

        # Description (read-only)
        ttk.Label(dialog, text="Description:").grid(row=0, column=0, sticky='w', padx=10, pady=5)
        desc_label = ttk.Label(dialog, text=row_data['description'], wraplength=320)
        desc_label.grid(row=0, column=1, sticky='w', padx=10, pady=5)
        
        # Amount (read-only)
        ttk.Label(dialog, text="Amount:").grid(row=1, column=0, sticky='w', padx=10, pady=5)
        ttk.Label(dialog, text=f"${row_data['amount']}").grid(row=1, column=1, sticky='w', padx=10, pady=5)
        
        # Type - NOW INCLUDING RETIREMENT/SAVINGS
        ttk.Label(dialog, text="Type:").grid(row=2, column=0, sticky='w', padx=10, pady=5)
        type_var = tk.StringVar(value=row_data['type'])
        type_combo = ttk.Combobox(dialog, textvariable=type_var, 
                                values=['Income', 'Expense', 'Retirement/Savings'], 
                                state='readonly', width=28)
        type_combo.grid(row=2, column=1, sticky='w', padx=10, pady=5)
        
        # Category
        ttk.Label(dialog, text="Category:").grid(row=3, column=0, sticky='w', padx=10, pady=5)
        category_var = tk.StringVar(value=row_data['category'] if row_data['category'] != '???' else '')
        
        # Get existing categories
        existing_categories = self.data_manager.getCategories(type_var.get())
        
        category_combo = ttk.Combobox(dialog, textvariable=category_var, 
                                    values=existing_categories, width=28)
        category_combo.grid(row=3, column=1, sticky='w', padx=10, pady=5)
        
        # Subtype
        ttk.Label(dialog, text="Subtype:").grid(row=4, column=0, sticky='w', padx=10, pady=5)
        subtype_var = tk.StringVar(value=row_data['subtype'])

        if category_var.get() != "":
            subtype_options = self.data_manager.getSubtypes(type_var.get(), category_var.get())
        else:
            subtype_options = []

        subtype_combo = ttk.Combobox(dialog, textvariable=subtype_var, values=subtype_options, width=31)
        subtype_combo.grid(row=4, column=1, sticky='w', padx=10, pady=5)

        def updateCategoryOptions(event):
            category_combo.config(values=self.data_manager.getCategories(type_combo.get()))
            category_combo.set('')  # Clear category
            subtype_combo.set('')   # Clear subtype
            
        def updateSubTypeOptions(event): 
            subtype_combo.config(values=self.data_manager.getSubtypes(type_combo.get(), category_combo.get()))
            subtype_combo.set('')  # Clear subtype

        type_combo.bind("<<ComboboxSelected>>", updateCategoryOptions)
        category_combo.bind("<<ComboboxSelected>>", updateSubTypeOptions)
        
        # Save mapping checkbox
        save_mapping_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(dialog, text="Remember this mapping for similar transactions",
                    variable=save_mapping_var).grid(row=5, column=0, columnspan=2, 
                                                    padx=10, pady=10)
        
        # Buttons
        button_frame = ttk.Frame(dialog)
        button_frame.grid(row=6, column=0, columnspan=2, pady=10)
        def save_edit():
            new_type = type_var.get()
            new_category = category_var.get().strip()
            new_subtype = subtype_var.get().strip()
            
            if not new_category:
                messagebox.showwarning("Missing Category", "Please enter a category.")
                return
            
            # Update row data
            row_data['type'] = new_type
            row_data['category'] = new_category
            row_data['subtype'] = new_subtype
            row_data['status'] = 'Edited'
            row_data['tag'] = 'edited'
            row_data['needs_review'] = False
            
            # Update tree view
            self.preview_tree.item(item_id, values=(
                row_data['date'],
                row_data['type'],
                row_data['category'],
                row_data['subtype'],
                row_data['amount'],
                row_data['description'],
                row_data['status']
            ), tags=(row_data['tag'],))
            
            # Save mapping if requested
            if save_mapping_var.get():
                self.category_mapper.learn_from_transaction(
                    row_data['description'],
                    new_category,
                    new_subtype,
                    new_type
                )
            
            # Update counters
            self._update_status_counts()
            
            dialog.destroy()
        ttk.Button(button_frame, text="Save", command=save_edit).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Cancel", command=dialog.destroy).pack(side=tk.LEFT, padx=5)
        
        # Center dialog
        dialog.update_idletasks()
        x = (dialog.winfo_screenwidth() // 2) - (dialog.winfo_width() // 2)
        y = (dialog.winfo_screenheight() // 2) - (dialog.winfo_height() // 2)
        dialog.geometry(f"+{x}+{y}")

    def _update_status_counts(self):
        """Update status bar with current counts"""
        total = len(self.csv_preview_data)
        needs_review = sum(1 for row in self.csv_preview_data if row['needs_review'])
        auto_id = sum(1 for row in self.csv_preview_data if row['status'] == 'Auto-Identified')
        edited = sum(1 for row in self.csv_preview_data if row['status'] == 'Edited')
        
        status_msg = f"Total: {total} | Auto-ID: {auto_id} | Edited: {edited} | Review: {needs_review}"
        self.import_status_var.set(status_msg)
        
        # Update unidentified rows list
        self.unidentified_rows = [row for row in self.csv_preview_data if row['needs_review']]
    
    def save_mappings(self):
        """Save current category mappings"""
        self.category_mapper.save_mappings()
        messagebox.showinfo("Mappings Saved", "Category mappings have been saved successfully!")
    
    def browse_csv_file(self):
        """Browse for CSV file"""
        filename = filedialog.askopenfilename(
            title="Select CSV File",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
        )
        if filename:
            self.csv_file_var.set(filename)
            self.preview_csv()
    
    def preview_csv(self, alert = True):
        """Preview the selected CSV file with intelligent category mapping"""
        csv_file = self.csv_file_var.get().strip()
        if not csv_file:
            messagebox.showwarning("Warning", "Please select a CSV file first")
            return
        
        if not os.path.exists(csv_file):
            messagebox.showerror("Error", "Selected file does not exist")
            return
        
        try:
            # Clear existing preview
            self.clear_preview()
            
            # Read CSV file
            with open(csv_file, 'r', newline='', encoding='utf-8') as file:
                # Try to detect delimiter
                sniffer = csv.Sniffer()
                sample = file.read(1024)
                file.seek(0)
                try:
                    delimiter = sniffer.sniff(sample).delimiter
                except:
                    delimiter = ','
                
                reader = csv.DictReader(file, delimiter=delimiter)
                rows = list(reader)
            
            if not rows:
                self.import_status_var.set("CSV file is empty")
                return
            
            # Validate required columns
            required_columns = {'date', 'type', 'amount', 'description'}
            available_columns = set(rows[0].keys())
            missing_columns = required_columns - available_columns
            
            if missing_columns:
                messagebox.showerror("Error", f"Missing required columns: {', '.join(missing_columns)}")
                self.import_status_var.set(f"Error: Missing columns - {', '.join(missing_columns)}")
                return
            
            # Check if category/subtype columns exist
            has_category = 'category' in available_columns
            has_subtype = 'subtype' in available_columns
            
            # Validate and preview data
            valid_rows = []
            invalid_rows = []
            identified_count = 0
            unidentified_count = 0
            
            date_parser = DateParser()
            
            for i, row in enumerate(rows):
                try:
                    # Validate and parse date
                    date_str = row['date'].strip()
                    if date_str == '':
                        continue
                    parsed_date = date_parser.parse_date(date_str)
                    
                    # Validate type
                    transaction_type = row['type'].strip()
                    if transaction_type not in ['Income', 'Expense']:
                        raise ValueError(f"Invalid type: {transaction_type}")
                    
                    # Validate amount
                    try:
                        amount = float(row['amount'])
                    except:
                        continue
                    
                    if amount <= 0:
                        raise ValueError(f"Amount must be positive: {amount}")
                    
                    # Get or predict category/subtype
                    category = row.get('category', '').strip() if has_category else ''
                    subtype = row.get('subtype', '').strip() if has_subtype else ''
                    description = row['description'].strip()
                    
                    status = 'Identified'
                    tag = 'identified'
                    
                    # If category is missing, try to predict it
                    if not category:
                        prediction = self.category_mapper.predict_category(description, transaction_type)
                        if prediction:
                            category = prediction['category']
                            subtype = prediction['subtype']
                            status = 'Auto-Identified'
                            tag = 'identified'
                            identified_count += 1
                        else:
                            status = 'NEEDS REVIEW'
                            tag = 'unidentified'
                            unidentified_count += 1
                            category = '???'
                    else:
                        identified_count += 1
                    
                    # Clean up data
                    clean_row = {
                        'date': parsed_date,
                        'type': transaction_type,
                        'category': category,
                        'subtype': subtype,
                        'amount': f"{amount:.2f}",
                        'description': description,
                        'status': status,
                        'tag': tag,
                        'needs_review': status == 'NEEDS REVIEW'
                    }
                    valid_rows.append(clean_row)
                    
                except Exception as e:
                    invalid_rows.append(f"Row {i+2}: {str(e)}")
            
            # Store valid rows for import
            self.csv_preview_data = valid_rows
            self.unidentified_rows = [row for row in valid_rows if row['needs_review']]
            
            # Display preview
            self._refresh_preview_display()
            
            # Update status
            self._update_status_counts()
            
            # Show errors if any
            if invalid_rows:
                error_msg = "Errors found:\n" + "\n".join(invalid_rows[:10])
                if len(invalid_rows) > 10:
                    error_msg += f"\n... and {len(invalid_rows) - 10} more errors"
                messagebox.showwarning("Data Validation Warnings", error_msg)
            
            # Notify about unidentified transactions
            if unidentified_count > 0 and alert:
                messagebox.showinfo("Review Required", 
                    f"{unidentified_count} transactions need manual category assignment.\n\n"
                    f"Double-click any row to edit, or click 'Export Unidentified' to save for review.")
        
        except Exception as e:
            messagebox.showerror("Error", f"Failed to read CSV file: {str(e)}")
            self.import_status_var.set(f"Error: {str(e)}")
    
    def clear_preview(self):
        """Clear the CSV preview"""
        for item in self.preview_tree.get_children():
            self.preview_tree.delete(item)
        self.csv_preview_data = []
        self.unidentified_rows = []
        self.show_needs_review_only.set(False)
        self.filter_button.config(text="Show Needs Review Only")
        self.import_status_var.set("Preview cleared")
    
    def import_csv_data(self):
        """Import the previewed CSV data"""
        if not self.csv_preview_data:
            messagebox.showwarning("Warning", "No data to import. Please preview a CSV file first.")
            return
        
        # Count transactions needing review
        needs_review = sum(1 for row in self.csv_preview_data if row['needs_review'])
        
        confirm_msg = f"Import {len(self.csv_preview_data)} transactions?"
        if needs_review > 0:
            confirm_msg += f"\n\nNote: {needs_review} transactions have '???' as category and need review."
            confirm_msg += "\n\nUnidentified transactions will not be imported."
        
        if not messagebox.askyesno("Confirm Import", confirm_msg):
            return
        
        try:
            # Convert preview data to transaction format
            transactions_to_import = []
            for row in self.csv_preview_data:
                if row['category'] == "???": 
                    continue
                try:
                    row['amount'] = float(row['amount'])
                except:
                    continue
                transaction = {
                    "date": row['date'],
                    "type": row['type'],
                    "category": row['category'],
                    "subtype": row['subtype'],
                    "amount": float(row['amount']),
                    "description": row['description']
                }
                transactions_to_import.append(transaction)
            
            # Import transactions
            if self.data_manager.import_transactions(transactions_to_import):
                # Learn from newly imported transactions (only those with valid categories)
                valid_transactions = [txn for txn in transactions_to_import if txn['category'] != '???']
                if valid_transactions:
                    self.category_mapper.learn_from_transactions(valid_transactions)
                
                # Clear preview
                self.clear_preview()
                self.csv_file_var.set("")
                
                # Refresh all tabs
                self.refresh_callback()
                
                success_msg = f"Successfully imported {len(transactions_to_import)} transactions!"
                if needs_review > 0:
                    success_msg += f"\n\n{needs_review} transactions with '???' category were skipped."
                messagebox.showinfo("Import Complete", success_msg)
            else:
                messagebox.showerror("Import Error", "Failed to import data")
            
        except Exception as e:
            messagebox.showerror("Import Error", f"Failed to import data: {str(e)}")
    
    def export_unidentified(self):
        """Export unidentified transactions to a CSV file"""
        if not self.unidentified_rows:
            messagebox.showinfo("No Unidentified Transactions", 
                "All transactions have been identified!\nNo export needed.")
            return
        
        csv_file = self.csv_file_var.get().strip()
        default_name = os.path.basename(csv_file) if csv_file else "transactions"
        default_name = f"{os.path.splitext(default_name)[0]}_unidentified.csv"
        
        filename = filedialog.asksaveasfilename(
            title="Save Unidentified Transactions",
            defaultextension=".csv",
            initialfile=default_name,
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
        )
        
        if not filename:
            return
        
        try:
            # Write CSV file with unidentified transactions
            with open(filename, 'w', newline='', encoding='utf-8') as file:
                fieldnames = ['date', 'type', 'category', 'subtype', 'amount', 'description']
                writer = csv.DictWriter(file, fieldnames=fieldnames)
                writer.writeheader()
                
                for row in self.unidentified_rows:
                    writer.writerow({
                        'date': row['date'],
                        'type': row['type'],
                        'category': '',  # Leave empty for manual entry
                        'subtype': '',
                        'amount': row['amount'],
                        'description': row['description']
                    })
            
            messagebox.showinfo("Unidentified Exported", 
                f"{len(self.unidentified_rows)} unidentified transactions saved to:\n{filename}\n\n"
                f"Fill in categories and re-import when ready!")
            
        except Exception as e:
            messagebox.showerror("Export Error", f"Failed to export unidentified: {str(e)}")