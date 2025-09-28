"""
Import Tab
Handles CSV import functionality with date parsing and validation.
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import csv
import os
from datetime import datetime
from typing import List, Dict, Callable

from .utils import DateParser


class ImportTab:
    """Handles CSV import interface"""
    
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
        
        # Create the interface
        self.create_instructions()
        self.create_file_selection()
        self.create_preview_section()
        self.create_control_buttons()
    
    def create_instructions(self):
        """Create the instructions section"""
        instructions_frame = ttk.LabelFrame(self.frame, text="CSV Import Instructions", padding="10")
        instructions_frame.pack(fill='x', padx=10, pady=5)
        
        instructions = """CSV File Format Requirements:
• Required columns: date, type, category, amount
• Optional columns: subtype, description
• Date formats supported: YYYY-MM-DD or MM/DD/YYYY (e.g., 2024-01-15 or 01/15/2024)
• Type: "Income" or "Expense"
• Amount: Positive numbers only
• Example CSV content:
  date,type,category,subtype,amount,description
  01/15/2024,Income,Salary,Base Pay,3000.00,Monthly salary
  01/16/2024,Expense,Food & Dining,Restaurant,45.50,Lunch at restaurant"""
        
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
        preview_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        # Create preview treeview
        self.preview_columns = ('date', 'type', 'category', 'subtype', 'amount', 'description')
        self.preview_tree = ttk.Treeview(preview_frame, columns=self.preview_columns, show='headings', height=12)
        
        for col in self.preview_columns:
            self.preview_tree.heading(col, text=col.title())
            if col == 'amount':
                self.preview_tree.column(col, width=100, anchor='e')
            elif col in ['date', 'subtype']:
                self.preview_tree.column(col, width=100)
            else:
                self.preview_tree.column(col, width=120)
        
        # Preview scrollbar
        preview_scrollbar = ttk.Scrollbar(preview_frame, orient='vertical', command=self.preview_tree.yview)
        self.preview_tree.configure(yscrollcommand=preview_scrollbar.set)
        
        self.preview_tree.pack(side='left', fill='both', expand=True)
        preview_scrollbar.pack(side='right', fill='y')
    
    def create_control_buttons(self):
        """Create the control buttons"""
        control_frame = ttk.Frame(self.frame)
        control_frame.pack(fill='x', pady=10)
        
        ttk.Label(control_frame, textvariable=self.import_status_var).pack(side='left', padx=10)
        
        button_frame = ttk.Frame(control_frame)
        button_frame.pack(side='right', padx=10)
        
        ttk.Button(button_frame, text="Import All", command=self.import_csv_data).pack(side='left', padx=5)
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
        """Preview the selected CSV file"""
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
                delimiter = sniffer.sniff(sample).delimiter
                
                reader = csv.DictReader(file, delimiter=delimiter)
                rows = list(reader)
            
            if not rows:
                self.import_status_var.set("CSV file is empty")
                return
            
            # Validate required columns
            required_columns = {'date', 'type', 'category', 'amount'}
            available_columns = set(rows[0].keys())
            missing_columns = required_columns - available_columns
            
            if missing_columns:
                messagebox.showerror("Error", f"Missing required columns: {', '.join(missing_columns)}")
                self.import_status_var.set(f"Error: Missing columns - {', '.join(missing_columns)}")
                return
            
            # Validate and preview data
            valid_rows = []
            invalid_rows = []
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
                    
                    # Clean up data
                    clean_row = {
                        'date': parsed_date,
                        'type': transaction_type,
                        'category': row['category'].strip(),
                        'subtype': row.get('subtype', '').strip(),
                        'amount': f"{amount:.2f}",
                        'description': row.get('description', '').strip()
                    }
                    valid_rows.append(clean_row)
                    
                except Exception as e:
                    invalid_rows.append(f"Row {i+2}: {str(e)}")
            
            # Display preview
            for row in valid_rows[:50]:  # Show first 50 rows
                self.preview_tree.insert('', 'end', values=(
                    row['date'],
                    row['type'],
                    row['category'],
                    row['subtype'],
                    row['amount'],
                    row['description']
                ))
            
            # Update status
            status_msg = f"Found {len(valid_rows)} valid transactions"
            if len(rows) > 50:
                status_msg += f" (showing first 50 of {len(rows)})"
            if invalid_rows:
                status_msg += f", {len(invalid_rows)} errors"
                
            self.import_status_var.set(status_msg)
            
            # Store valid rows for import
            self.csv_preview_data = valid_rows
            
            # Show errors if any
            if invalid_rows:
                error_msg = "Errors found:\n" + "\n".join(invalid_rows[:10])
                if len(invalid_rows) > 10:
                    error_msg += f"\n... and {len(invalid_rows) - 10} more errors"
                messagebox.showwarning("Data Validation Warnings", error_msg)
        
        except Exception as e:
            messagebox.showerror("Error", f"Failed to read CSV file: {str(e)}")
            self.import_status_var.set(f"Error: {str(e)}")
    
    def clear_preview(self):
        """Clear the CSV preview"""
        for item in self.preview_tree.get_children():
            self.preview_tree.delete(item)
        self.csv_preview_data = []
        self.import_status_var.set("Preview cleared")
    
    def import_csv_data(self):
        """Import the previewed CSV data"""
        if not self.csv_preview_data:
            messagebox.showwarning("Warning", "No data to import. Please preview a CSV file first.")
            return
        
        if not messagebox.askyesno("Confirm Import", 
                                  f"Import {len(self.csv_preview_data)} transactions?\n\nThis will add to your existing data."):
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
                # Clear preview
                self.clear_preview()
                self.csv_file_var.set("")
                
                # Refresh all tabs
                self.refresh_callback()
                
                messagebox.showinfo("Import Complete", f"Successfully imported {len(transactions_to_import)} transactions!")
            else:
                messagebox.showerror("Import Error", "Failed to import data")
            
        except Exception as e:
            messagebox.showerror("Import Error", f"Failed to import data: {str(e)}")
    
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
                    'category': 'Transportation',
                    'subtype': 'Gas',
                    'amount': '25.00',
                    'description': 'Gas for car'
                },
                {
                    'date': '01/18/2024',
                    'type': 'Income',
                    'category': 'Freelance',
                    'subtype': 'Consulting',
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
            
            messagebox.showinfo("Template Exported", f"CSV template saved to:\n{filename}")
            
        except Exception as e:
            messagebox.showerror("Export Error", f"Failed to export template: {str(e)}")

    def update_display(self):
        """Update display (placeholder for consistency with other tabs)"""
        pass