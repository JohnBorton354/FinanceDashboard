"""
Import Tab
Handles CSV import functionality with date parsing, validation, and intelligent category mapping.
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
    
    def learn_from_transaction(self, description: str, category: str, subtype: str, transaction_type: str):
        """Learn category/subtype mapping from a transaction"""
        if not description:
            return
        
        # Create a normalized key from description
        key = self._normalize_description(description)
        
        # Store the mapping
        self.mappings[key] = {
            'category': category,
            'subtype': subtype,
            'type': transaction_type,
            'original_description': description
        }
    
    def learn_from_transactions(self, transactions: List[Dict]):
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
            if mapping['type'] == transaction_type:
                return {
                    'category': mapping['category'],
                    'subtype': mapping['subtype']
                }
        
        # Partial match - look for similar descriptions
        for mapped_key, mapping in self.mappings.items():
            if mapping['type'] == transaction_type:
                # Check if key words match
                key_words = set(key.split())
                mapped_words = set(mapped_key.split())
                
                # If significant overlap, use this mapping
                if key_words and mapped_words:
                    overlap = len(key_words & mapped_words)
                    if overlap / len(key_words) > 0.6:  # 60% word overlap
                        return {
                            'category': mapping['category'],
                            'subtype': mapping['subtype'],
                            'confidence': 'partial'
                        }
        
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
    """Handles CSV import interface with intelligent category mapping"""
    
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
        preview_frame = ttk.LabelFrame(self.frame, text="CSV Preview", padding="10")
        preview_frame.pack(fill='both', expand=True, padx=5, pady=2)
        
        # Create preview treeview
        self.preview_columns = ('date', 'type', 'category', 'subtype', 'amount', 'description', 'status')
        self.preview_tree = ttk.Treeview(preview_frame, columns=self.preview_columns, show='headings', height=12)
        
        column_widths = {
            'date': 100,
            'type': 80,
            'category': 120,
            'subtype': 100,
            'amount': 100,
            'description': 200,
            'status': 100
        }
        
        for col in self.preview_columns:
            self.preview_tree.heading(col, text=col.title())
            width = column_widths.get(col, 120)
            anchor = 'e' if col == 'amount' else 'w'
            self.preview_tree.column(col, width=width, anchor=anchor)
        
        # Preview scrollbar
        preview_scrollbar = ttk.Scrollbar(preview_frame, orient='vertical', command=self.preview_tree.yview)
        self.preview_tree.configure(yscrollcommand=preview_scrollbar.set)
        
        self.preview_tree.pack(side='left', fill='both', expand=True)
        preview_scrollbar.pack(side='right', fill='y')
        
        # Add tags for color coding
        self.preview_tree.tag_configure('identified', background="#287c3c")
        self.preview_tree.tag_configure('unidentified', background="#8d1821")
        self.preview_tree.tag_configure('partial', background="#9e9d42")
    
    def create_control_buttons(self):
        """Create the control buttons"""
        control_frame = ttk.Frame(self.frame)
        control_frame.pack(fill='x', pady=10)
        
        ttk.Label(control_frame, textvariable=self.import_status_var).pack(side='left', padx=10)
        
        button_frame = ttk.Frame(control_frame)
        button_frame.pack(side='right', padx=10)
        
        ttk.Button(button_frame, text="Import All", command=self.import_csv_data).pack(side='left', padx=5)
        ttk.Button(button_frame, text="Export Unidentified", command=self.export_unidentified).pack(side='left', padx=5)
        ttk.Button(button_frame, text="Clear Preview", command=self.clear_preview).pack(side='left', padx=5)
        ttk.Button(button_frame, text="Export Template", command=self.export_csv_template).pack(side='left', padx=5)
    
    def browse_csv_file(self):
        """Browse for CSV file"""
        filename = filedialog.askopenfilename(
            title="Select CSV File",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
        )
        if filename:
            self.csv_file_var.set(filename)
            self.preview_csv()
    
    def preview_csv(self):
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

            if len(rows[0].keys()) == 1:
                available_columns = set(str((rows[0].keys())).split(delimiter=delimiter))
            else:
                available_columns = set(rows[0].keys())
            print(available_columns)
            missing_columns = required_columns - available_columns
            
            print(missing_columns)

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
            partial_count = 0
            
            date_parser = DateParser()
            
            for i, row in enumerate(rows):
                try:
                    # Validate and parse date
                    date_str = row['date'].strip()
                    parsed_date = date_parser.parse_date(date_str)
                    
                    # Validate type
                    transaction_type = row['type'].strip()
                    if transaction_type not in ['Income', 'Expense']:
                        raise ValueError(f"Invalid type: {transaction_type}")
                    
                    # Validate amount
                    amount = float(row['amount'])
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
                            if prediction.get('confidence') == 'partial':
                                status = 'Auto (Partial)'
                                tag = 'partial'
                                partial_count += 1
                            else:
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
            
            # Display preview
            for row in valid_rows[:100]:  # Show first 100 rows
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
            
            # Update status
            status_msg = f"Valid: {len(valid_rows)} | Auto-ID: {identified_count} | Review: {unidentified_count}"
            if len(rows) > 100:
                status_msg += f" (showing first 100)"
            if invalid_rows:
                status_msg += f" | Errors: {len(invalid_rows)}"
                
            self.import_status_var.set(status_msg)
            
            # Store valid rows for import
            self.csv_preview_data = valid_rows
            self.unidentified_rows = [row for row in valid_rows if row['needs_review']]
            
            # Show errors if any
            if invalid_rows:
                error_msg = "Errors found:\n" + "\n".join(invalid_rows[:10])
                if len(invalid_rows) > 10:
                    error_msg += f"\n... and {len(invalid_rows) - 10} more errors"
                messagebox.showwarning("Data Validation Warnings", error_msg)
            
            # Notify about unidentified transactions
            if unidentified_count > 0:
                messagebox.showinfo("Review Required", 
                    f"{unidentified_count} transactions need manual category assignment.\n\n"
                    f"Click 'Export Unidentified' to save them for review.")
        
        except Exception as e:
            messagebox.showerror("Error", f"Failed to read CSV file: {str(e)}")
            self.import_status_var.set(f"Error: {str(e)}")
    
    def clear_preview(self):
        """Clear the CSV preview"""
        for item in self.preview_tree.get_children():
            self.preview_tree.delete(item)
        self.csv_preview_data = []
        self.unidentified_rows = []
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
        confirm_msg += "\n\nThis will add to your existing data."
        
        if not messagebox.askyesno("Confirm Import", confirm_msg):
            return
        
        try:
            # Convert preview data to transaction format
            transactions_to_import = []
            for row in self.csv_preview_data:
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
                    success_msg += f"\n\n{needs_review} transactions need category review."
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
        
        filename = filedialog.asksaveasfilename(
            title="Save Unidentified Transactions",
            defaultextension=".csv",
            initialfile=f"unidentified_transactions_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
        )
        
        if not filename:
            return
        
        try:
            # Write CSV file
            with open(filename, 'w', newline='', encoding='utf-8') as file:
                fieldnames = ['date', 'type', 'category', 'subtype', 'amount', 'description']
                writer = csv.DictWriter(file, fieldnames=fieldnames)
                writer.writeheader()
                
                for row in self.unidentified_rows:
                    writer.writerow({
                        'date': row['date'],
                        'type': row['type'],
                        'category': '',  # Leave blank for manual entry
                        'subtype': '',   # Leave blank for manual entry
                        'amount': row['amount'],
                        'description': row['description']
                    })
            
            messagebox.showinfo("Export Complete", 
                f"Exported {len(self.unidentified_rows)} unidentified transactions to:\n{filename}\n\n"
                f"Fill in the category and subtype columns, then re-import the file.")
            
        except Exception as e:
            messagebox.showerror("Export Error", f"Failed to export unidentified transactions: {str(e)}")
    
    def export_csv_template(self):
        """Export a CSV template file"""
        filename = filedialog.asksaveasfilename(
            title="Save CSV Template",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
        )
        
        if not filename:
            return
        
        try:
            # Create sample data
            template_data = [
                {
                    'date': '01/15/2024',
                    'type': 'Income',
                    'category': 'Salary',
                    'subtype': 'Base Pay',
                    'amount': '3000.00',
                    'description': 'Monthly salary'
                },
                {
                    'date': '01/16/2024',
                    'type': 'Expense',
                    'category': 'Food & Dining',
                    'subtype': 'Restaurant',
                    'amount': '45.50',
                    'description': 'Lunch at restaurant'
                },
                {
                    'date': '01/17/2024',
                    'type': 'Expense',
                    'category': '',  # Empty to show smart import works
                    'subtype': '',
                    'amount': '25.00',
                    'description': 'Gas for car'
                },
                {
                    'date': '01/18/2024',
                    'type': 'Income',
                    'category': '',  # Empty to show smart import works
                    'subtype': '',
                    'amount': '500.00',
                    'description': 'Web development project'
                }
            ]
            
            # Write CSV file
            with open(filename, 'w', newline='', encoding='utf-8') as file:
                fieldnames = ['date', 'type', 'category', 'subtype', 'amount', 'description']
                writer = csv.DictWriter(file, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(template_data)
            
            messagebox.showinfo("Template Exported", 
                f"CSV template saved to:\n{filename}\n\n"
                f"Note: Category/subtype can be left empty - the system will try to identify them!")
            
        except Exception as e:
            messagebox.showerror("Export Error", f"Failed to export template: {str(e)}")

    def update_display(self):
        """Update display (placeholder for consistency with other tabs)"""
        pass