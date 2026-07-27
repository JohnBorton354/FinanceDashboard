"""
Import Tab
Handles CSV import functionality with date parsing, validation, and intelligent category mapping.
Now includes inline editing of categories and subcategories, column sorting, and filtering.
"""

import tkinter as tk
from tkinter import ttk, filedialog
import csv
import os
from typing import Callable
from constants import *
from Logger import *
from utils import *
from scaling import FontSizes, get_scaled_font

# Common credit card statement column name mappings
CREDIT_CARD_DATE_COLUMNS = [
    'transaction date', 'trans date', 'post date', 'posted date', 'posting date',
    'trans. date', 'date posted', 'purchase date', 'activity date'
]

CREDIT_CARD_AMOUNT_COLUMNS = [
    'amount', 'transaction amount', 'trans amount', 'charges', 'charge',
    'debit', 'credit', 'payment', 'purchase amount'
]

CREDIT_CARD_DESCRIPTION_COLUMNS = [
    'description', 'merchant', 'name', 'merchant name', 'trans. description',
    'transaction description', 'payee', 'vendor', 'memo', 'details',
    'merchant description', 'purchase description'
]


class ImportTab:
    """Handles CSV import interface with intelligent category mapping and inline editing"""

    def __init__(self, parent_notebook, data_manager, refresh_callback: Callable):
        self.initialized = False
        self.parent_notebook = parent_notebook
        self.data_manager = data_manager
        self.refresh_callback = refresh_callback
        self.logger = Logger.get_instance()
        self.logger.debug("Entered")
        
        # Create the tab frame
        self.frame = ttk.Frame(parent_notebook)
        parent_notebook.add(self.frame, text="Import CSV")
        
        # Initialize variables
        self.csv_file_var = tk.StringVar()
        self.import_status_var = tk.StringVar(value="Select a CSV file to preview")
        self.csv_preview_data = []
        self.unidentified_rows = []
        self.show_needs_review_only = tk.BooleanVar(value=False)

        # Backup file preview mode
        self.is_backup_preview = False
        self.backup_sections = None
        self.backup_filepath = None
        
        # Create the interface
        self.create_instructions()
        self.create_file_selection()
        self.create_preview_section()
        self.create_control_buttons()
        
        # Learn from existing data
        self.data_manager.learn_from_existing_data()
        self.initialized = True
    
    def create_instructions(self):
        self.logger.debug("Entered")
        """Create the instructions section"""
        instructions_frame = ttk.LabelFrame(self.frame, text="CSV Import Instructions", padding="10")
        instructions_frame.pack(fill='x', padx=10, pady=5)
        
        instructions = """CSV File Format Requirements:
• Required columns: date, type, amount, description (or credit card statement format)
• Optional columns: category, subcategory
• Credit Card Statements: Auto-detects columns like 'Transaction Date', 'Merchant', 'Debit', 'Credit', etc.
• Smart Import: If category/subcategory are missing, the system will try to identify them based on learned patterns
• Date formats supported: YYYY-MM-DD or MM/DD/YYYY (e.g., 2024-01-15 or 01/15/2024)
• Type: "Income", "Expense", or "Contribution" (select File Type for credit card imports)
• Amount: Positive numbers only
• Double-click any transaction to edit category/subcategory before importing
• Click column headers to sort
• Unidentified transactions will be exported to a separate CSV for manual review"""
        
        ttk.Label(instructions_frame, text=instructions, justify='left', font=get_scaled_font('Courier', FontSizes.SMALL)).pack(anchor='center')
    
    def create_file_selection(self):
        self.logger.debug("Entered")
        """Create the file selection section"""
        file_frame = ttk.LabelFrame(self.frame, text="Select CSV File", padding="10")
        file_frame.pack(fill='x', padx=10, pady=5)

        ttk.Entry(file_frame, textvariable=self.csv_file_var, width=60).pack(side='left', padx=(0, 10))
        ttk.Button(file_frame, text="Browse", command=self.browse_csv_file).pack(side='left', padx=5)
        ttk.Button(file_frame, text="Preview", command=self.preview_csv).pack(side='left', padx=5)

        # File type classification dropdown
        ttk.Label(file_frame, text="  File Type:").pack(side='left', padx=(20, 5))
        self.file_type_var = tk.StringVar(value="Auto-Detect")
        file_type_combo = ttk.Combobox(file_frame, textvariable=self.file_type_var,
                                       values=['Auto-Detect', 'Expense', 'Income', 'Contribution'],
                                       state='readonly', width=15)
        file_type_combo.pack(side='left', padx=5)
    
    def create_preview_section(self):
        self.logger.debug("Entered")
        """Create the preview section"""
        preview_frame = ttk.LabelFrame(self.frame, text="CSV Preview (Double-click to edit, Click headers to sort)", padding="10")
        preview_frame.pack(fill='both', expand=True, padx=5, pady=2)
        
        # Create preview treeview
        self.preview_columns = ('date', 'type', 'category', 'subcategory', 'amount', 'description', 'status')
        self.preview_tree = ttk.Treeview(preview_frame, columns=self.preview_columns, show='headings', height=12)
        
        # Track sort state for each column
        self.sort_reverse = {col: False for col in self.preview_columns}
        self.current_sort_column = None  # Track which column is currently sorted
        
        column_widths = {
            'date': 100,
            'type': 80,
            'category': 120,
            'subcategory': 100,
            'amount': 100,
            'description': 200,
            'status': 100
        }
        
        # Setup columns with sorting
        for col in self.preview_columns:
            self.preview_tree.heading(col, text=col.title(), 
                                     command=lambda c=col: self._sort_column(c))
            width = column_widths.get(col, 120)
            anchor = 'center' if col == 'amount' else 'center'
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
        self.preview_tree.tag_configure('duplicate', background="#4a3a00", foreground="#ffcc00")
        
        # Bind double-click event
        self.preview_tree.bind('<Double-1>', self._on_double_click)

        # Bind right-click event for context menu
        self.preview_tree.bind('<Button-3>', self._on_right_click)

        # Create context menu
        self.context_menu = tk.Menu(self.preview_tree, tearoff=0)
        self.context_menu.add_command(label="Edit", command=self._edit_selected_item)
        self.context_menu.add_separator()
        self.context_menu.add_command(label="Delete", command=self._delete_selected_items)

    def _on_right_click(self, event):
        """Handle right-click to show context menu"""
        # Select item under cursor
        item = self.preview_tree.identify_row(event.y)
        if item:
            # Add to selection if not already selected
            current_selection = self.preview_tree.selection()
            if item not in current_selection:
                self.preview_tree.selection_set(item)

            # Show context menu
            try:
                self.context_menu.tk_popup(event.x_root, event.y_root)
            finally:
                self.context_menu.grab_release()

    def _delete_selected_items(self):
        """Delete selected items from preview"""
        selected_items = self.preview_tree.selection()
        if not selected_items:
            return

        # Get values for selected items to remove from data
        items_to_remove = []
        for item_id in selected_items:
            values = self.preview_tree.item(item_id, 'values')
            items_to_remove.append({
                'date': values[0],
                'description': values[5],
                'amount': values[4]
            })

        # Remove from csv_preview_data
        self.csv_preview_data = [
            row for row in self.csv_preview_data
            if not any(
                row['date'] == item['date'] and
                row['description'] == item['description'] and
                row['amount'] == item['amount']
                for item in items_to_remove
            )
        ]

        # Remove from tree
        for item_id in selected_items:
            self.preview_tree.delete(item_id)

        # Update status and unidentified rows
        self.unidentified_rows = [row for row in self.csv_preview_data if row['needs_review']]
        self._update_status_counts()

    def _edit_selected_item(self):
        """Edit the first selected item"""
        selected_items = self.preview_tree.selection()
        if not selected_items:
            return

        item_id = selected_items[0]
        values = self.preview_tree.item(item_id, 'values')

        # Find corresponding data row
        for row in self.csv_preview_data:
            if (row['date'] == values[0] and
                row['description'] == values[5] and
                row['amount'] == values[4]):
                self._show_edit_dialog(item_id, row)
                break

    def _remove_auto_identified(self):
        """Remove all auto-identified items from preview, keeping only items needing review"""
        if not self.csv_preview_data:
            return

        # Count items to remove
        identified_count = sum(1 for row in self.csv_preview_data if row['status'] == 'Identified')
        if identified_count == 0:
            show_info(self.frame, "No Items to Remove", "There are no auto-identified items to remove.")
            return

        # Confirm removal
        if not ask_yes_no(self.frame, "Remove Identified Items",
                         f"Remove {identified_count} auto-identified items from preview?\n\n"
                         "Only items needing review will remain."):
            return

        # Keep only items that need review (not auto-identified)
        self.csv_preview_data = [
            row for row in self.csv_preview_data
            if row['status'] != 'Identified'
        ]

        # Update unidentified rows
        self.unidentified_rows = [row for row in self.csv_preview_data if row['needs_review']]

        # Refresh display
        self._refresh_preview_display()
        self._update_status_counts()

    def _sort_column(self, col):
        self.logger.debug("Entered")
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

        # Track current sort column
        self.current_sort_column = col

        # Update column heading to show sort direction
        direction = '▼' if self.sort_reverse[col] else '▲'
        self.preview_tree.heading(col, text=f"{col.title()} {direction}")

        # Reset other column headings
        for other_col in self.preview_columns:
            if other_col != col:
                self.preview_tree.heading(other_col, text=other_col.title())
    
    def _check_duplicate(self, date, amount, description, existing_df):
        """Check if a transaction is a duplicate (same date, amount, description)"""
        if existing_df is None or existing_df.empty:
            return False
        try:
            amt = float(amount)
            matches = existing_df[
                (existing_df['date'].astype(str) == str(date)) &
                (abs(existing_df['amount'] - amt) < 0.01) &
                (existing_df['description'].astype(str).str.strip().str.lower() == str(description).strip().lower())
            ]
            return not matches.empty
        except:
            return False

    def _refresh_preview_display(self):
        self.logger.debug("Entered")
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
            # Use duplicate tag if marked, otherwise use original tag
            tag = 'duplicate' if row.get('is_duplicate') else row['tag']
            status = "DUPLICATE" if row.get('is_duplicate') else row['status']

            self.preview_tree.insert('', 'end',
                values=(
                    row['date'],
                    row['type'],
                    row['category'],
                    row['subcategory'],
                    row['amount'],
                    row['description'],
                    status
                ),
                tags=(tag,)
            )
    
    def create_control_buttons(self):
        self.logger.debug("Entered")
        """Create the control buttons"""
        control_frame = ttk.Frame(self.frame)
        control_frame.pack(fill='x', pady=10)
        
        ttk.Label(control_frame, textvariable=self.import_status_var).pack(side='left', padx=10)
        
        button_frame = ttk.Frame(control_frame)
        button_frame.pack(side='right', padx=10)
        
        ttk.Button(button_frame, text="Import All", command=self.import_csv_data).pack(side='left', padx=5)
        ttk.Button(button_frame, text="Remove Identified", command=self._remove_auto_identified).pack(side='left', padx=5)
        ttk.Button(button_frame, text="Export Unidentified", command=self.export_unidentified).pack(side='left', padx=5)
        ttk.Button(button_frame, text="Clear Preview", command=self.clear_preview).pack(side='left', padx=5)

    def _on_double_click(self, event):
        self.logger.debug("Entered")
        """Handle double-click to edit category/subcategory"""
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
        self.logger.debug("Entered")
        """Updated dialog with Contribution type support"""
        dialog = tk.Toplevel(self.frame)
        dialog.withdraw()
        dialog.title("Edit Transaction Category")
        dialog.transient(self.frame)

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
                                values=['Income', 'Expense', 'Contribution'], 
                                state='readonly', width=28)
        type_combo.grid(row=2, column=1, sticky='w', padx=10, pady=5)
        
        # Category
        ttk.Label(dialog, text="Category:").grid(row=3, column=0, sticky='w', padx=10, pady=5)
        category_var = tk.StringVar(value=row_data['category'] if row_data['category'] != '???' else '')

        # Get all categories for the type from constants
        all_categories = get_all_categories_for_type(type_var.get())

        category_combo = ttk.Combobox(dialog, textvariable=category_var,
                                    values=all_categories, width=28)
        category_combo.grid(row=3, column=1, sticky='w', padx=10, pady=5)

        # Subcategory
        ttk.Label(dialog, text="Subcategory:").grid(row=4, column=0, sticky='w', padx=10, pady=5)
        subcategory_var = tk.StringVar(value=row_data['subcategory'] if row_data['subcategory'] != '???' else '')

        if category_var.get() != "" and category_var.get() != '???':
            subcategory_options = get_all_subcategories_for_category(type_var.get(), category_var.get())
        else:
            subcategory_options = []

        subcategory_combo = ttk.Combobox(dialog, textvariable=subcategory_var, values=subcategory_options, width=31)
        subcategory_combo.grid(row=4, column=1, sticky='w', padx=10, pady=5)

        def updateCategoryOptions(event):
            self.logger.debug("Entered")
            new_type = type_combo.get()
            category_combo.config(values=get_all_categories_for_type(new_type))
            category_combo.set('')  # Clear category
            subcategory_combo.config(values=[])
            subcategory_combo.set('')  # Clear subcategory

        def updateSubCategoryOptions(event):
            self.logger.debug("Entered")
            new_type = type_combo.get()
            new_category = category_combo.get()
            subcategory_combo.config(values=get_all_subcategories_for_category(new_type, new_category))
            subcategory_combo.set('')  # Clear subcategory

        type_combo.bind("<<ComboboxSelected>>", updateCategoryOptions)
        category_combo.bind("<<ComboboxSelected>>", updateSubCategoryOptions)
        
        # Buttons
        button_frame = ttk.Frame(dialog)
        button_frame.grid(row=6, column=0, columnspan=2, pady=10)
        def save_edit():
            self.logger.debug("Entered")
            new_type = type_var.get()
            new_category = category_var.get().strip()
            new_subcategory = subcategory_var.get().strip()
            
            if not new_category or not new_subcategory:
                show_warning(dialog, "Missing Category or Subcategory", "Please enter a category or subcategory.")
                return
            
            # Update row data
            row_data['type'] = new_type
            row_data['category'] = new_category
            row_data['subcategory'] = new_subcategory
            row_data['status'] = 'Edited'
            row_data['tag'] = 'edited'
            row_data['needs_review'] = False
            
            # Update tree view
            self.preview_tree.item(item_id, values=(
                row_data['date'],
                row_data['type'],
                row_data['category'],
                row_data['subcategory'],
                row_data['amount'],
                row_data['description'],
                row_data['status']
            ), tags=(row_data['tag'],))
            
            for row in self.csv_preview_data:
                if (row['description'] == row_data['description']):
                    row['type'] = row_data['type']
                    row['category'] = row_data['category']
                    row['subcategory'] = row_data['subcategory']
                    row['status'] = row_data['status']
                    row['tag'] = row_data['tag']

            # Store identifying info for the edited row
            edited_date = row_data['date']
            edited_desc = row_data['description']
            edited_amount = row_data['amount']

            # Store current sort state
            sort_col = self.current_sort_column
            # Note: sort_reverse has already been toggled, so we need the opposite to re-apply
            sort_direction = not self.sort_reverse.get(sort_col, False) if sort_col else False

            self._refresh_preview_display()

            # Re-apply sort if one was active
            if sort_col:
                # Set reverse to opposite so _sort_column toggles it back
                self.sort_reverse[sort_col] = sort_direction
                self._sort_column(sort_col)

            # Find and select the edited row, then scroll to it
            for child_id in self.preview_tree.get_children(''):
                values = self.preview_tree.item(child_id, 'values')
                if (values[0] == edited_date and
                    values[5] == edited_desc and
                    values[4] == edited_amount):
                    self.preview_tree.selection_set(child_id)
                    self.preview_tree.focus(child_id)
                    self.preview_tree.see(child_id)
                    break

            # Update counters
            self._update_status_counts()

            dialog.destroy()
        ttk.Button(button_frame, text="Save", command=save_edit).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Cancel", command=dialog.destroy).pack(side=tk.LEFT, padx=5)

        center_dialog(dialog, self.frame)
        dialog.deiconify()
        dialog.grab_set()

    def _update_status_counts(self):
        self.logger.debug("Entered")

        """Update status bar with current counts"""
        total = len(self.csv_preview_data)
        needs_review = sum(1 for row in self.csv_preview_data if row['needs_review'])
        id = sum(1 for row in self.csv_preview_data if row['status'] == 'Identified')
        edited = sum(1 for row in self.csv_preview_data if row['status'] == 'Edited')
        duplicates = sum(1 for row in self.csv_preview_data if row.get('is_duplicate'))

        status_msg = f"Total: {total} | Identified: {id} | Edited: {edited} | Review: {needs_review}"
        if duplicates > 0:
            status_msg += f" | Duplicates: {duplicates}"
        self.import_status_var.set(status_msg)
        
        # Update unidentified rows list
        self.unidentified_rows = [row for row in self.csv_preview_data if row['needs_review']]
    
    def browse_csv_file(self):
        self.logger.debug("Entered")

        """Browse for CSV file"""
        filename = filedialog.askopenfilename(
            title="Select CSV File",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
        )
        if filename:
            self.csv_file_var.set(filename)
            self.preview_csv()
    
    def _is_backup_file(self, filepath):
        """Check if the file is a full backup with section markers"""
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                first_line = f.readline().strip()
                return first_line.startswith("# SECTION:")
        except:
            return False

    def _parse_backup_file(self, filepath):
        """Parse a backup file into sections"""
        sections = {
            'TRANSACTIONS': [],
            'INVESTMENTS': [],
            'SAVINGS_ACCOUNTS': [],
            'LOANS': [],
            'POSSESSIONS': [],
            'TRANSACTIONS_INVESTMENTS': [],
            'TRANSACTIONS_SAVINGS': [],
            'TRANSACTIONS_LOANS': [],
            'CUSTOM_CATEGORIES': [],
            'HIDDEN_CATEGORIES': []
        }
        current_section = None
        current_rows = []
        current_headers = None

        with open(filepath, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue

                if line.startswith("# SECTION:") or line.startswith("# TRANSACTIONS:"):
                    # Save previous section
                    if current_section and current_rows:
                        sections[current_section] = sections.get(current_section, []) + current_rows

                    # Start new section
                    if line.startswith("# SECTION:"):
                        section_name = line.replace("# SECTION:", "").strip()
                    else:
                        # Map TRANSACTIONS: X to TRANSACTIONS_X
                        tx_type = line.replace("# TRANSACTIONS:", "").strip()
                        section_name = f"TRANSACTIONS_{tx_type.replace('_ACCOUNTS', '')}"

                    current_section = section_name
                    current_rows = []
                    current_headers = None
                elif current_section:
                    if current_headers is None:
                        # This is the header row
                        current_headers = line.split(',')
                    else:
                        # Data row - parse with csv reader to handle quotes
                        import io
                        reader = csv.DictReader(io.StringIO(line), fieldnames=current_headers)
                        for row in reader:
                            current_rows.append(row)

            # Save the last section
            if current_section and current_rows:
                sections[current_section] = sections.get(current_section, []) + current_rows

        return sections

    def _show_duplicate_dialog(self, asset_type, name, old_value, new_value):
        """Show dialog for duplicate asset and return user choice: 'keep', 'overwrite', or 'skip'"""
        dialog = tk.Toplevel(self.frame)
        dialog.withdraw()
        dialog.title(f"Duplicate {asset_type} Found")
        dialog.transient(self.frame)

        result = {'choice': 'skip'}

        ttk.Label(dialog, text=f"A {asset_type.lower()} named '{name}' already exists.",
                 font=get_scaled_font("Arial", FontSizes.NORMAL, "bold")).pack(pady=(15, 10))

        # Comparison frame
        compare_frame = ttk.Frame(dialog)
        compare_frame.pack(fill='x', padx=20, pady=10)

        ttk.Label(compare_frame, text="Existing:", font=get_scaled_font("Arial", FontSizes.SMALL, "bold")).grid(row=0, column=0, sticky='w')
        ttk.Label(compare_frame, text=f"${old_value:,.2f}", font=get_scaled_font("Arial", FontSizes.NORMAL)).grid(row=0, column=1, sticky='e', padx=(20, 0))

        ttk.Label(compare_frame, text="From Backup:", font=get_scaled_font("Arial", FontSizes.SMALL, "bold")).grid(row=1, column=0, sticky='w', pady=(5, 0))
        ttk.Label(compare_frame, text=f"${new_value:,.2f}", font=get_scaled_font("Arial", FontSizes.NORMAL)).grid(row=1, column=1, sticky='e', padx=(20, 0), pady=(5, 0))

        ttk.Label(dialog, text="What would you like to do?").pack(pady=10)

        button_frame = ttk.Frame(dialog)
        button_frame.pack(pady=10)

        def keep_existing():
            result['choice'] = 'keep'
            dialog.destroy()

        def overwrite():
            result['choice'] = 'overwrite'
            dialog.destroy()

        def skip():
            result['choice'] = 'skip'
            dialog.destroy()

        ttk.Button(button_frame, text="Keep Existing", command=keep_existing).pack(side='left', padx=5)
        ttk.Button(button_frame, text="Overwrite", command=overwrite).pack(side='left', padx=5)
        ttk.Button(button_frame, text="Skip", command=skip).pack(side='left', padx=5)

        center_dialog(dialog, self.frame)
        dialog.deiconify()
        dialog.grab_set()
        dialog.wait_window()
        return result['choice']

    def _create_progress_dialog(self, title, total_items):
        """Create a progress dialog and return (dialog, progress_var, label_var, update_func)"""
        dialog = tk.Toplevel(self.frame)
        dialog.withdraw()
        dialog.title(title)
        dialog.transient(self.frame)
        dialog.resizable(False, False)

        label_var = tk.StringVar(value="Preparing...")
        ttk.Label(dialog, textvariable=label_var, font=get_scaled_font("Arial", FontSizes.NORMAL)).pack(pady=(15, 10))

        progress_var = tk.DoubleVar(value=0)
        progress_bar = ttk.Progressbar(dialog, variable=progress_var, maximum=total_items, length=350)
        progress_bar.pack(padx=20, pady=10)

        center_dialog(dialog, self.frame)
        dialog.deiconify()
        dialog.grab_set()

        def update_progress(current, message):
            progress_var.set(current)
            label_var.set(message)
            dialog.update()

        return dialog, update_progress

    def _show_backup_assets_popup(self, sections):
        """Show a popup with details of all assets in the backup file"""
        dialog = tk.Toplevel(self.frame)
        dialog.withdraw()
        dialog.title("Backup File Contents - Assets")
        dialog.transient(self.frame)

        # Create notebook for tabs
        notebook = ttk.Notebook(dialog)
        notebook.pack(fill='both', expand=True, padx=10, pady=10)

        def create_asset_tab(parent, title, items, columns, value_key):
            """Helper to create an asset tab with a treeview"""
            frame = ttk.Frame(parent)
            parent.add(frame, text=f"{title} ({len(items)})")

            if not items:
                ttk.Label(frame, text=f"No {title.lower()} in backup file",
                         font=get_scaled_font("Arial", FontSizes.NORMAL)).pack(pady=20)
                return

            # Create treeview
            tree = ttk.Treeview(frame, columns=columns, show='headings', height=15)

            # Configure columns
            for col in columns:
                tree.heading(col, text=col.replace('_', ' ').title())
                width = 150 if col == 'name' else 100
                tree.column(col, width=width, anchor='center' if col != 'name' else 'w')

            # Add scrollbar
            scrollbar = ttk.Scrollbar(frame, orient='vertical', command=tree.yview)
            tree.configure(yscrollcommand=scrollbar.set)

            # Insert items
            for item in items:
                values = []
                for col in columns:
                    val = item.get(col, '')
                    if col in ['current_value', 'balance', 'remaining_balance', 'initial_investment',
                              'original_amount', 'purchase_price', 'monthly_payment', 'monthly_contribution']:
                        try:
                            val = f"${float(val or 0):,.2f}"
                        except:
                            val = '$0.00'
                    elif col in ['return_rate', 'interest_rate']:
                        try:
                            val = f"{float(val or 0):.2f}%"
                        except:
                            val = '0.00%'
                    values.append(val)
                tree.insert('', 'end', values=values)

            tree.pack(side='left', fill='both', expand=True)
            scrollbar.pack(side='right', fill='y')

            # Calculate total
            total = sum(float(item.get(value_key, 0) or 0) for item in items)
            ttk.Label(frame, text=f"Total: ${total:,.2f}",
                     font=get_scaled_font("Arial", FontSizes.NORMAL, "bold")).pack(pady=5)

        # Create tabs for each asset type
        create_asset_tab(notebook, "Investments", sections.get('INVESTMENTS', []),
                        ['name', 'type', 'current_value', 'return_rate', 'monthly_contribution'],
                        'current_value')

        create_asset_tab(notebook, "Savings Accounts", sections.get('SAVINGS_ACCOUNTS', []),
                        ['name', 'bank', 'balance', 'interest_rate', 'monthly_contribution'],
                        'balance')

        create_asset_tab(notebook, "Loans", sections.get('LOANS', []),
                        ['name', 'type', 'remaining_balance', 'interest_rate', 'monthly_contribution'],
                        'remaining_balance')

        create_asset_tab(notebook, "Possessions", sections.get('POSSESSIONS', []),
                        ['name', 'category', 'current_value', 'purchase_price'],
                        'current_value')

        # Summary at bottom
        summary_frame = ttk.Frame(dialog)
        summary_frame.pack(fill='x', padx=10, pady=5)

        inv_total = sum(float(i.get('current_value', 0) or 0) for i in sections.get('INVESTMENTS', []))
        sav_total = sum(float(s.get('balance', 0) or 0) for s in sections.get('SAVINGS_ACCOUNTS', []))
        loan_total = sum(float(l.get('remaining_balance', 0) or 0) for l in sections.get('LOANS', []))
        poss_total = sum(float(p.get('current_value', 0) or 0) for p in sections.get('POSSESSIONS', []))
        net_worth = inv_total + sav_total + poss_total - loan_total

        ttk.Label(summary_frame, text=f"Net Worth: ${net_worth:,.2f}",
                 font=get_scaled_font("Arial", FontSizes.MEDIUM, "bold")).pack(side='left')

        ttk.Button(summary_frame, text="Close", command=dialog.destroy).pack(side='right')

        center_dialog(dialog, self.frame)
        dialog.deiconify()

    def _preview_backup_file(self, filepath):
        """Preview a backup file by showing assets popup and transactions in tree"""
        sections = self._parse_backup_file(filepath)

        # Store for later import
        self.is_backup_preview = True
        self.backup_sections = sections
        self.backup_filepath = filepath

        # Show assets popup
        self._show_backup_assets_popup(sections)

        # Populate tree with transactions
        date_parser = DateParser()
        self.csv_preview_data = []

        all_tx_sections = ['TRANSACTIONS', 'TRANSACTIONS_INVESTMENTS',
                          'TRANSACTIONS_SAVINGS', 'TRANSACTIONS_LOANS']

        for section_name in all_tx_sections:
            for tx in sections.get(section_name, []):
                try:
                    parsed_date = date_parser.parse_date(tx.get('date', ''))
                    amount = float(tx.get('amount', 0))
                    if amount > 0:
                        tx_type = tx.get('type', '')
                        category = tx.get('category', '').strip()
                        subcategory = tx.get('subcategory', '').strip()

                        # Check if category or subcategory are missing
                        needs_review = False
                        status = 'Auto Identified'
                        tag = 'identified'

                        if not category or category == '???':
                            needs_review = True
                            category = '???' if not category else category

                        if not subcategory or subcategory == '???':
                            needs_review = True
                            subcategory = '???' if not subcategory else subcategory

                        # Also validate category/subcategory are valid for the type
                        if not needs_review:
                            validation_result = self.validateCategorySubcategory(tx_type, category, subcategory)
                            if validation_result is not None:
                                needs_review = True
                                if validation_result == "Category":
                                    category = '???'
                                elif validation_result == "Subcategory":
                                    subcategory = '???'

                        if needs_review:
                            status = 'Needs Review'
                            tag = 'unidentified'

                        row = {
                            'date': parsed_date,
                            'type': tx_type,
                            'category': category,
                            'subcategory': subcategory,
                            'amount': str(amount),
                            'description': tx.get('description', ''),
                            'status': status,
                            'tag': tag,
                            'needs_review': needs_review
                        }
                        self.csv_preview_data.append(row)
                except Exception as e:
                    self.logger.error(f"Error parsing transaction: {e}")

        # Update tree display
        self._refresh_preview_display()

        # Update unidentified rows list
        self.unidentified_rows = [row for row in self.csv_preview_data if row['needs_review']]

        # Count assets and review items for status
        inv_count = len(sections.get('INVESTMENTS', []))
        sav_count = len(sections.get('SAVINGS_ACCOUNTS', []))
        loan_count = len(sections.get('LOANS', []))
        poss_count = len(sections.get('POSSESSIONS', []))
        tx_count = len(self.csv_preview_data)
        review_count = len(self.unidentified_rows)

        status_msg = (
            f"Backup Preview: {inv_count} investments, {sav_count} savings, "
            f"{loan_count} loans, {poss_count} possessions, {tx_count} transactions"
        )
        if review_count > 0:
            status_msg += f" | {review_count} need review"

        self.import_status_var.set(status_msg)

    def _import_backup_file(self, filepath):
        """Import a full backup file"""
        sections = self._parse_backup_file(filepath)

        results = {
            'transactions': 0,
            'transactions_skipped': 0,
            'investments': 0,
            'savings': 0,
            'loans': 0,
            'possessions': 0,
            'skipped': 0,
            'custom_categories': 0,
            'hidden_categories': 0,
            'errors': []
        }

        # Calculate total items for progress bar
        all_tx_sections = ['TRANSACTIONS', 'TRANSACTIONS_INVESTMENTS',
                          'TRANSACTIONS_SAVINGS', 'TRANSACTIONS_LOANS']
        total_items = (
            len(sections.get('INVESTMENTS', [])) +
            len(sections.get('SAVINGS_ACCOUNTS', [])) +
            len(sections.get('LOANS', [])) +
            len(sections.get('POSSESSIONS', [])) +
            sum(len(sections.get(s, [])) for s in all_tx_sections)
        )

        # Create progress dialog
        progress_dialog, update_progress = self._create_progress_dialog("Importing Backup", total_items)
        current_progress = 0

        def find_duplicate(df, name):
            """Find a duplicate by name in a DataFrame, returns the row or None"""
            if df is None or df.empty:
                return None
            name = str(name).strip()
            # Compare with stripped names
            matches = df[df['name'].astype(str).str.strip() == name]
            if not matches.empty:
                return matches.iloc[0]
            return None

        # Import Investments first (before transactions that may reference them)
        for inv in sections.get('INVESTMENTS', []):
            current_progress += 1
            name = str(inv.get('name', '')).strip()
            update_progress(current_progress, f"Importing investment: {name}")
            try:
                new_value = float(inv.get('current_value', 0) or 0)

                # Check for duplicate - refresh data each time to catch all duplicates
                existing_investments = self.data_manager.get_investments_df()
                existing_row = find_duplicate(existing_investments, name)
                if existing_row is not None:
                    old_value = existing_row['current_value']
                    choice = self._show_duplicate_dialog("Investment", name, old_value, new_value)

                    if choice == 'keep':
                        results['skipped'] += 1
                        continue
                    elif choice == 'overwrite':
                        # Update existing record instead of delete+add
                        self.data_manager.update_investment(
                            investment_id=existing_row['id'],
                            name=name,
                            type=inv.get('type', ''),
                            initial_investment=float(inv.get('initial_investment', 0) or 0),
                            current_value=new_value,
                            return_rate=float(inv.get('return_rate', 0) or 0),
                            acquisition_date=inv.get('acquisition_date') or None,
                            notes=inv.get('notes') or None,
                            monthly_contribution=float(inv.get('monthly_contribution', 0) or 0)
                        )
                        results['investments'] += 1
                        continue
                    else:  # skip
                        results['skipped'] += 1
                        continue

                self.data_manager.add_investment(
                    name=name,
                    type=inv.get('type', ''),
                    initial_investment=float(inv.get('initial_investment', 0) or 0),
                    current_value=new_value,
                    return_rate=float(inv.get('return_rate', 0) or 0),
                    acquisition_date=inv.get('acquisition_date') or None,
                    notes=inv.get('notes') or None
                )
                # Update monthly contribution if present
                if inv.get('monthly_contribution'):
                    investments_df = self.data_manager.get_investments_df()
                    inv_row = find_duplicate(investments_df, name)
                    if inv_row is not None:
                        self.data_manager.update_investment(
                            inv_row['id'],
                            monthly_contribution=float(inv.get('monthly_contribution', 0) or 0)
                        )
                results['investments'] += 1
            except Exception as e:
                results['errors'].append(f"Investment '{inv.get('name', '?')}': {str(e)}")

        # Import Savings Accounts
        for sav in sections.get('SAVINGS_ACCOUNTS', []):
            current_progress += 1
            name = str(sav.get('name', '')).strip()
            update_progress(current_progress, f"Importing savings account: {name}")
            try:
                new_value = float(sav.get('balance', 0) or 0)

                # Check for duplicate - refresh data each time
                existing_savings = self.data_manager.get_savings_accounts_df()
                existing_row = find_duplicate(existing_savings, name)
                if existing_row is not None:
                    old_value = existing_row['balance']
                    choice = self._show_duplicate_dialog("Savings Account", name, old_value, new_value)

                    if choice == 'keep':
                        results['skipped'] += 1
                        continue
                    elif choice == 'overwrite':
                        # Update existing record instead of delete+add
                        self.data_manager.update_savings_account(
                            account_id=existing_row['id'],
                            name=name,
                            bank=sav.get('bank') or None,
                            balance=new_value,
                            interest_rate=float(sav.get('interest_rate', 0) or 0),
                            account_type=sav.get('account_type') or None,
                            opened_date=sav.get('opened_date') or None,
                            notes=sav.get('notes') or None,
                            monthly_contribution=float(sav.get('monthly_contribution', 0) or 0)
                        )
                        results['savings'] += 1
                        continue
                    else:
                        results['skipped'] += 1
                        continue

                self.data_manager.add_savings_account(
                    name=name,
                    bank=sav.get('bank') or None,
                    balance=new_value,
                    interest_rate=float(sav.get('interest_rate', 0) or 0),
                    account_type=sav.get('account_type') or None,
                    opened_date=sav.get('opened_date') or None,
                    notes=sav.get('notes') or None
                )
                # Update monthly contribution if present
                if sav.get('monthly_contribution'):
                    savings_df = self.data_manager.get_savings_accounts_df()
                    sav_row = find_duplicate(savings_df, name)
                    if sav_row is not None:
                        self.data_manager.update_savings_account(
                            sav_row['id'],
                            monthly_contribution=float(sav.get('monthly_contribution', 0) or 0)
                        )
                results['savings'] += 1
            except Exception as e:
                results['errors'].append(f"Savings '{sav.get('name', '?')}': {str(e)}")

        # Import Loans
        for loan in sections.get('LOANS', []):
            current_progress += 1
            name = str(loan.get('name', '')).strip()
            update_progress(current_progress, f"Importing loan: {name}")
            try:
                new_value = float(loan.get('remaining_balance', 0) or 0)

                # Check for duplicate - refresh data each time
                existing_loans = self.data_manager.get_loans_df()
                existing_row = find_duplicate(existing_loans, name)
                if existing_row is not None:
                    old_value = existing_row['remaining_balance']
                    choice = self._show_duplicate_dialog("Loan", name, old_value, new_value)

                    if choice == 'keep':
                        results['skipped'] += 1
                        continue
                    elif choice == 'overwrite':
                        # Update existing record instead of delete+add
                        self.data_manager.update_loan(
                            loan_id=existing_row['id'],
                            name=name,
                            type=loan.get('type', ''),
                            original_amount=float(loan.get('original_amount', 0) or 0),
                            remaining_balance=new_value,
                            interest_rate=float(loan.get('interest_rate', 0) or 0),
                            monthly_payment=float(loan.get('monthly_payment', 0) or 0),
                            monthly_contribution=float(loan.get('monthly_contribution', 0) or 0),
                            origination_date=loan.get('origination_date') or None,
                            notes=loan.get('notes') or None
                        )
                        results['loans'] += 1
                        continue
                    else:
                        results['skipped'] += 1
                        continue

                self.data_manager.add_loan(
                    name=name,
                    type=loan.get('type', ''),
                    original_amount=float(loan.get('original_amount', 0) or 0),
                    remaining_balance=new_value,
                    interest_rate=float(loan.get('interest_rate', 0) or 0),
                    monthly_payment=float(loan.get('monthly_payment', 0) or 0),
                    origination_date=loan.get('origination_date') or None,
                    notes=loan.get('notes') or None
                )
                # Update monthly contribution if present
                if loan.get('monthly_contribution'):
                    loans_df = self.data_manager.get_loans_df()
                    loan_row = find_duplicate(loans_df, name)
                    if loan_row is not None:
                        self.data_manager.update_loan(
                            loan_row['id'],
                            monthly_contribution=float(loan.get('monthly_contribution', 0) or 0)
                        )
                results['loans'] += 1
            except Exception as e:
                results['errors'].append(f"Loan '{loan.get('name', '?')}': {str(e)}")

        # Import Possessions
        for poss in sections.get('POSSESSIONS', []):
            current_progress += 1
            name = str(poss.get('name', '')).strip()
            update_progress(current_progress, f"Importing possession: {name}")
            try:
                new_value = float(poss.get('current_value', 0) or 0)

                # Check for duplicate - refresh data each time
                existing_possessions = self.data_manager.get_possessions_df()
                existing_row = find_duplicate(existing_possessions, name)
                if existing_row is not None:
                    old_value = existing_row['current_value']
                    choice = self._show_duplicate_dialog("Possession", name, old_value, new_value)

                    if choice == 'keep':
                        results['skipped'] += 1
                        continue
                    elif choice == 'overwrite':
                        # Update existing record instead of delete+add
                        self.data_manager.update_possession(
                            possession_id=existing_row['id'],
                            name=name,
                            category=poss.get('category', ''),
                            purchase_date=poss.get('purchase_date') or None,
                            purchase_price=float(poss.get('purchase_price', 0) or 0),
                            current_value=new_value,
                            notes=poss.get('notes') or None
                        )
                        results['possessions'] += 1
                        continue
                    else:
                        results['skipped'] += 1
                        continue

                self.data_manager.add_possession(
                    name=name,
                    category=poss.get('category', ''),
                    purchase_date=poss.get('purchase_date') or None,
                    purchase_price=float(poss.get('purchase_price', 0) or 0),
                    current_value=new_value,
                    notes=poss.get('notes') or None
                )
                results['possessions'] += 1
            except Exception as e:
                results['errors'].append(f"Possession '{poss.get('name', '?')}': {str(e)}")

        # Collect all transactions (from main section + asset-specific sections)
        date_parser = DateParser()
        transactions_to_import = []

        # Get existing transactions for duplicate detection
        update_progress(current_progress, "Loading existing transactions...")
        existing_transactions = self.data_manager.get_transactions_df()

        def is_duplicate_transaction(tx_date, tx_type, tx_category, tx_subcategory, tx_amount, tx_description):
            """Check if a transaction with exact same values already exists"""
            if existing_transactions is None or existing_transactions.empty:
                return False
            # Compare all fields
            matches = existing_transactions[
                (existing_transactions['date'].astype(str) == tx_date) &
                (existing_transactions['type'].astype(str).str.strip() == str(tx_type).strip()) &
                (existing_transactions['category'].astype(str).str.strip() == str(tx_category).strip()) &
                (existing_transactions['subcategory'].astype(str).str.strip() == str(tx_subcategory).strip()) &
                (abs(existing_transactions['amount'] - tx_amount) < 0.01) &
                (existing_transactions['description'].astype(str).str.strip() == str(tx_description).strip())
            ]
            return not matches.empty

        # Get transactions from all transaction sections
        for section_name in all_tx_sections:
            for tx in sections.get(section_name, []):
                current_progress += 1
                update_progress(current_progress, f"Processing transaction {current_progress}/{total_items}...")
                try:
                    parsed_date = date_parser.parse_date(tx.get('date', ''))
                    amount = float(tx.get('amount', 0))
                    tx_type = tx.get('type', '')
                    tx_category = tx.get('category', '')
                    tx_subcategory = tx.get('subcategory', '')
                    tx_description = tx.get('description', '')

                    if amount > 0:
                        # Check for duplicate
                        if is_duplicate_transaction(parsed_date, tx_type, tx_category, tx_subcategory, amount, tx_description):
                            results['transactions_skipped'] += 1
                            continue

                        transactions_to_import.append({
                            'date': parsed_date,
                            'type': tx_type,
                            'category': tx_category,
                            'subcategory': tx_subcategory,
                            'amount': amount,
                            'description': tx_description
                        })
                except Exception as e:
                    results['errors'].append(f"Transaction: {str(e)}")

        if transactions_to_import:
            update_progress(total_items, f"Saving {len(transactions_to_import)} transactions...")
            if self.data_manager.import_transactions(transactions_to_import):
                results['transactions'] = len(transactions_to_import)

        # Import custom categories
        custom_cats = sections.get('CUSTOM_CATEGORIES', [])
        if custom_cats:
            update_progress(total_items, "Importing custom categories...")
            results['custom_categories'] = self.data_manager.import_custom_categories(custom_cats)

        # Import hidden categories
        hidden_cats = sections.get('HIDDEN_CATEGORIES', [])
        if hidden_cats:
            update_progress(total_items, "Importing hidden categories...")
            results['hidden_categories'] = self.data_manager.import_hidden_categories(hidden_cats)

        # Close progress dialog
        progress_dialog.destroy()

        return results

    def preview_csv(self, alert = True):
        self.logger.debug("Entered")

        """Preview the selected CSV file with intelligent category mapping"""
        csv_file = self.csv_file_var.get().strip()
        if not csv_file:
            show_warning(self.frame, "Warning", "Please select a CSV file first")
            return

        if not os.path.exists(csv_file):
            show_error(self.frame, "Error", "Selected file does not exist")
            return

        # Check if this is a backup file
        if self._is_backup_file(csv_file):
            try:
                # Preview the backup file (show assets popup and transactions in tree)
                self._preview_backup_file(csv_file)
                return
            except Exception as e:
                show_error(self.frame, "Preview Error", f"Failed to preview backup: {str(e)}")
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
            
            # Check if file type override is selected
            file_type_override = self.file_type_var.get()
            if file_type_override == "Auto-Detect":
                file_type_override = None

            # Validate required columns (type is optional if file type is specified)
            if file_type_override:
                required_columns = {'date', 'amount', 'description'}
            else:
                required_columns = {'date', 'type', 'amount', 'description'}

            available_columns = set(rows[0].keys())
            missing_columns = required_columns - available_columns

            # If required columns are missing, try to map credit card statement columns
            column_mapping = None
            if missing_columns:
                mapped_rows, column_mapping = self._map_credit_card_columns(rows)
                if mapped_rows:
                    rows = mapped_rows
                    # Show info about column mapping
                    mapping_info = []
                    if 'date' in column_mapping:
                        mapping_info.append(f"Date: '{column_mapping['date']}'")
                    if 'amount' in column_mapping:
                        mapping_info.append(f"Amount: '{column_mapping['amount']}'")
                    elif 'debit' in column_mapping or 'credit' in column_mapping:
                        if column_mapping.get('debit'):
                            mapping_info.append(f"Debit: '{column_mapping['debit']}'")
                        if column_mapping.get('credit'):
                            mapping_info.append(f"Credit: '{column_mapping['credit']}'")
                    if 'description' in column_mapping:
                        mapping_info.append(f"Description: '{column_mapping['description']}'")

                    show_info(self.frame, "Credit Card Format Detected",
                        f"Mapped columns from credit card statement:\n\n" +
                        "\n".join(mapping_info) +
                        "\n\nPlease select a File Type (Expense/Income) if not auto-detected.")

                    # Re-check available columns after mapping
                    available_columns = set(rows[0].keys())
                    missing_columns = required_columns - available_columns
                else:
                    show_error(self.frame, "Error",
                        f"Missing required columns: {', '.join(missing_columns)}\n\n"
                        "Expected columns: date, type, amount, description\n\n"
                        "Or credit card format with columns like:\n"
                        "• Date: 'Transaction Date', 'Post Date', etc.\n"
                        "• Amount: 'Amount', 'Debit', 'Credit', etc.\n"
                        "• Description: 'Description', 'Merchant', 'Name', etc.")
                    self.import_status_var.set(f"Error: Missing columns - {', '.join(missing_columns)}")
                    return

            # If still missing columns after mapping, show error
            if missing_columns:
                show_error(self.frame, "Error", f"Missing required columns: {', '.join(missing_columns)}")
                self.import_status_var.set(f"Error: Missing columns - {', '.join(missing_columns)}")
                return

            # Check if optional columns exist
            has_type = 'type' in available_columns
            has_category = 'category' in available_columns
            has_subcategory = 'subcategory' in available_columns
            
            # Validate and preview data
            valid_rows = []
            invalid_rows = []
            identified_count = 0
            unidentified_count = 0
            duplicate_count = 0

            # Load existing transactions for duplicate detection
            existing_transactions = self.data_manager.get_transactions_df()

            date_parser = DateParser()
            
            for i, row in enumerate(rows):
                try:
                    # Validate and parse date
                    date_str = row['date'].strip()
                    if date_str == '':
                        continue
                    parsed_date = date_parser.parse_date(date_str)

                    # Get transaction type (use override or from file)
                    if file_type_override:
                        transaction_type = file_type_override
                        # For credit card imports with debit/credit columns,
                        # credits (payments/refunds) should be treated as Income
                        if row.get('_is_credit') and file_type_override == 'Expense':
                            transaction_type = 'Income'
                    elif has_type:
                        transaction_type = row['type'].strip()
                        if transaction_type not in VALID_TRANSACTION_TYPES:
                            raise ValueError(f"Invalid type: {transaction_type}")
                    elif column_mapping:
                        # Credit card statement without type - default to Expense
                        # unless it's marked as a credit/payment
                        if row.get('_is_credit'):
                            transaction_type = 'Income'
                        else:
                            transaction_type = 'Expense'
                    else:
                        raise ValueError("No type column and no file type selected")
                    
                    # Validate amount
                    try:
                        amount = float(row['amount'])
                    except:
                        continue
                    
                    if amount <= 0:
                        raise ValueError(f"Amount must be positive: {amount}")
                    
                    # Get or predict category/subcategory
                    category = row.get('category', '').strip() if has_category else ''
                    subcategory = row.get('subcategory', '').strip() if has_subcategory else ''
                    description = row['description'].strip()
                    
                    status = 'Identified'
                    tag = 'identified'
                    
                    # If category is missing, try to predict it
                    if not category:
                        prediction = self.data_manager.predict_transaction_type(description, transaction_type)
                        if prediction:
                            category = prediction['category']
                            subcategory = prediction['subcategory'] or '???'
                            status = 'Identified'
                            tag = 'identified'
                            identified_count += 1
                        else:
                            status = 'NEEDS REVIEW'
                            tag = 'unidentified'
                            unidentified_count += 1
                            category = '???'
                            subcategory = '???'
                    else:
                        # Category exists but subcategory might be missing
                        if not subcategory:
                            subcategory = '???'
                        identified_count += 1
           
                    res = self.validateCategorySubcategory(transaction_type, category, subcategory)
                    if res != None:
                        status = 'NEEDS REVIEW'
                        if tag != 'unidentified':
                            unidentified_count += 1
                        tag = 'unidentified'
                        if res == "Category":
                            category = '???'
                        elif res == "Subcategory":
                            subcategory = '???'
                        # Clean up data
                    # Check for duplicate
                    is_duplicate = self._check_duplicate(parsed_date, amount, description, existing_transactions)
                    if is_duplicate:
                        duplicate_count += 1

                    clean_row = {
                        'date': parsed_date,
                        'type': transaction_type,
                        'category': category,
                        'subcategory': subcategory,
                        'amount': f"{amount:.2f}",
                        'description': description,
                        'status': status,
                        'tag': tag,
                        'needs_review': status == 'NEEDS REVIEW',
                        'is_duplicate': is_duplicate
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
                show_warning(self.frame, "Data Validation Warnings", error_msg)

            # Notify about unidentified transactions
            if unidentified_count > 0 and alert:
                show_info(self.frame, "Review Required",
                    f"{unidentified_count} transactions need manual category assignment.\n\n"
                    f"Double-click any row to edit, or click 'Export Unidentified' to save for review.")

        except Exception as e:
            show_error(self.frame, "Error", f"Failed to read CSV file: {str(e)}")
            self.import_status_var.set(f"Error: {str(e)}")
    
    def clear_preview(self, clear_all = True):
        self.logger.debug("Entered")

        """Clear the CSV preview"""

        if clear_all:
            for item in self.preview_tree.get_children():
                self.preview_tree.delete(item)
            self.csv_preview_data = []
            self.unidentified_rows = []
            self.import_status_var.set("Preview cleared")
            # Reset backup preview mode
            self.is_backup_preview = False
            self.backup_sections = None
            self.backup_filepath = None
        else:
            for item in self.preview_tree.get_children():
                values = self.preview_tree.item(item, 'values')
                if not values[6] == "NEEDS REVIEW":
                    self.preview_tree.delete(item)
            self.csv_preview_data = self.unidentified_rows
            self._update_status_counts()
    
    def _map_credit_card_columns(self, rows):
        """
        Attempt to map credit card statement columns to expected column names.
        Returns (mapped_rows, column_mapping) or (None, None) if mapping fails.
        """
        if not rows:
            return None, None

        available_columns = {col.lower().strip(): col for col in rows[0].keys()}
        column_mapping = {}

        # Try to find date column
        date_col = None
        for candidate in CREDIT_CARD_DATE_COLUMNS:
            if candidate in available_columns:
                date_col = available_columns[candidate]
                column_mapping['date'] = date_col
                break
        # Also check exact 'date' match
        if not date_col and 'date' in available_columns:
            date_col = available_columns['date']
            column_mapping['date'] = date_col

        # Try to find amount column(s)
        amount_col = None
        debit_col = None
        credit_col = None
        for candidate in CREDIT_CARD_AMOUNT_COLUMNS:
            if candidate in available_columns:
                col_name = available_columns[candidate]
                if candidate in ['debit', 'charge', 'charges']:
                    debit_col = col_name
                elif candidate in ['credit', 'payment']:
                    credit_col = col_name
                else:
                    amount_col = col_name
                    column_mapping['amount'] = amount_col
                    break

        # If we found debit/credit but no amount, we'll combine them
        if not amount_col and (debit_col or credit_col):
            column_mapping['debit'] = debit_col
            column_mapping['credit'] = credit_col

        # Try to find description column
        desc_col = None
        for candidate in CREDIT_CARD_DESCRIPTION_COLUMNS:
            if candidate in available_columns:
                desc_col = available_columns[candidate]
                column_mapping['description'] = desc_col
                break

        # Check if we found enough columns
        has_date = 'date' in column_mapping
        has_amount = 'amount' in column_mapping or ('debit' in column_mapping or 'credit' in column_mapping)
        has_description = 'description' in column_mapping

        if not (has_date and has_amount and has_description):
            return None, None

        # Map the rows to standard format
        mapped_rows = []
        for row in rows:
            mapped_row = {}

            # Map date
            mapped_row['date'] = row.get(column_mapping.get('date', ''), '')

            # Map amount - handle debit/credit columns or signed amounts
            if 'amount' in column_mapping:
                amount_str = row.get(column_mapping['amount'], '0')
                # Remove currency symbols and commas
                amount_str = amount_str.replace('$', '').replace(',', '').replace('(', '-').replace(')', '').strip()
                try:
                    amount = float(amount_str) if amount_str else 0
                except ValueError:
                    amount = 0
                # Credit card charges are typically positive expenses
                mapped_row['amount'] = str(abs(amount))
            else:
                # Handle separate debit/credit columns
                debit_str = row.get(column_mapping.get('debit', ''), '0') or '0'
                credit_str = row.get(column_mapping.get('credit', ''), '0') or '0'
                debit_str = debit_str.replace('$', '').replace(',', '').replace('(', '-').replace(')', '').strip()
                credit_str = credit_str.replace('$', '').replace(',', '').replace('(', '-').replace(')', '').strip()
                try:
                    debit = abs(float(debit_str)) if debit_str else 0
                except ValueError:
                    debit = 0
                try:
                    credit = abs(float(credit_str)) if credit_str else 0
                except ValueError:
                    credit = 0
                # Debit is expense, credit is payment/refund
                if debit > 0:
                    mapped_row['amount'] = str(debit)
                    mapped_row['_is_credit'] = False
                elif credit > 0:
                    mapped_row['amount'] = str(credit)
                    mapped_row['_is_credit'] = True  # Mark as credit/payment
                else:
                    mapped_row['amount'] = '0'

            # Map description
            mapped_row['description'] = row.get(column_mapping.get('description', ''), '')

            # Copy any existing type, category, subcategory if present
            for col in ['type', 'category', 'subcategory']:
                if col in row:
                    mapped_row[col] = row[col]

            mapped_rows.append(mapped_row)

        return mapped_rows, column_mapping

    def validateCategorySubcategory(self, transaction_type, category, subcategory):
        self.logger.debug("Entered")
        reason = None
        if transaction_type == "Income":
            if category not in INCOME_CATEGORIES:
                reason = "Category"
            for cat in INCOME_CATEGORIES:
                if category == cat:
                    if subcategory not in INCOME_SUBCATEGORIES[cat]:
                        reason = "Subcategory"
                        break
        elif transaction_type == "Expense":
            if category not in EXPENSE_CATEGORIES:
                reason = "Category"
            for cat in EXPENSE_CATEGORIES:
                if category == cat:
                    if subcategory not in EXPENSE_SUBCATEGORIES[cat]:
                        reason = "Subcategory"
                        break
        elif transaction_type == "Contribution":
            if category not in CONTRIBUTION_CATEGORIES:
                reason = "Category"
            for cat in CONTRIBUTION_CATEGORIES:
                if category == cat:
                    if subcategory not in CONTRIBUTION_SUBCATEGORIES[cat]:
                        reason = "Subcategory"
                        break
        return reason

    def import_csv_data(self):
        self.logger.debug("Entered")
        """Import the previewed CSV data"""
        if not self.csv_preview_data:
            show_warning(self.frame, "Warning", "No data to import. Please preview a CSV file first.")
            return

        # Handle backup file import
        if self.is_backup_preview and self.backup_filepath:
            inv_count = len(self.backup_sections.get('INVESTMENTS', []))
            sav_count = len(self.backup_sections.get('SAVINGS_ACCOUNTS', []))
            loan_count = len(self.backup_sections.get('LOANS', []))
            poss_count = len(self.backup_sections.get('POSSESSIONS', []))
            tx_count = len(self.csv_preview_data)

            confirm_msg = (f"Import backup data?\n\n"
                          f"Investments: {inv_count}\n"
                          f"Savings Accounts: {sav_count}\n"
                          f"Loans: {loan_count}\n"
                          f"Possessions: {poss_count}\n"
                          f"Transactions: {tx_count}")

            if not ask_yes_no(self.frame, "Confirm Backup Import", confirm_msg):
                return

            try:
                results = self._import_backup_file(self.backup_filepath)

                # Build result message
                msg = "Import Complete:\n\n"
                msg += f"Investments: {results['investments']}\n"
                msg += f"Savings Accounts: {results['savings']}\n"
                msg += f"Loans: {results['loans']}\n"
                msg += f"Possessions: {results['possessions']}\n"
                msg += f"Transactions: {results['transactions']}\n"
                if results.get('custom_categories', 0) > 0:
                    msg += f"Custom Categories: {results['custom_categories']}\n"
                if results.get('hidden_categories', 0) > 0:
                    msg += f"Hidden Categories: {results['hidden_categories']}\n"

                total_skipped = results['skipped'] + results.get('transactions_skipped', 0)
                if total_skipped > 0:
                    msg += f"\nSkipped (duplicates): {total_skipped}\n"
                    if results.get('transactions_skipped', 0) > 0:
                        msg += f"  - Transactions: {results['transactions_skipped']}\n"
                    if results['skipped'] > 0:
                        msg += f"  - Assets: {results['skipped']}\n"

                if results['errors']:
                    msg += f"\nErrors ({len(results['errors'])}):\n"
                    msg += "\n".join(results['errors'][:5])
                    if len(results['errors']) > 5:
                        msg += f"\n... and {len(results['errors']) - 5} more"

                show_info(self.frame, "Backup Import Complete", msg)

                # Reset backup preview mode
                self.is_backup_preview = False
                self.backup_sections = None
                self.backup_filepath = None
                self.clear_preview()
                self.refresh_callback()
                return

            except Exception as e:
                show_error(self.frame, "Import Error", f"Failed to import backup: {str(e)}")
                return

        # Count transactions needing review and duplicates
        needs_review = sum(1 for row in self.csv_preview_data if row['needs_review'])
        duplicates = sum(1 for row in self.csv_preview_data if row.get('is_duplicate'))

        confirm_msg = f"Import {len(self.csv_preview_data)} transactions?"
        if needs_review > 0:
            confirm_msg += f"\n\nNote: {needs_review} transactions have '???' as category and need review."
            confirm_msg += "\n\nUnidentified transactions will not be imported."
        if duplicates > 0:
            confirm_msg += f"\n\n⚠️ {duplicates} potential duplicates detected (highlighted in yellow)."
            confirm_msg += "\nYou will be asked to confirm each duplicate."

        if not ask_yes_no(self.frame, "Confirm Import", confirm_msg):
            return

        try:
            # Convert preview data to transaction format
            transactions_to_import = []
            skipped_contibution = 0
            skipped_duplicates = 0
            asset_updates = []  # Track asset updates to apply after import
            for row in self.csv_preview_data:
                if row['category'] == "???":
                    continue
                if self.validateCategorySubcategory(row['type'], row['category'], row['subcategory']) != None:
                    continue
                try:
                    row['amount'] = float(row['amount'])
                except:
                    continue

                # Check for duplicate and ask for confirmation
                if row.get('is_duplicate'):
                    dup_msg = (
                        f"Potential duplicate found:\n\n"
                        f"Date: {row['date']}\n"
                        f"Amount: ${row['amount']:.2f}\n"
                        f"Description: {row['description']}\n\n"
                        f"Import this transaction anyway?"
                    )
                    if not ask_yes_no(self.frame, "Duplicate Transaction", dup_msg):
                        skipped_duplicates += 1
                        continue

                # For Contribution, check if it matches an asset
                matched_asset = None
                if row['type'] == 'Contribution':
                    matched_asset = self.data_manager.find_matching_asset(row['description'])
                    if not matched_asset:
                        skipped_contibution += 1
                        continue
                    # Store asset update info for later
                    asset_updates.append({
                        'asset_type': matched_asset['asset_type'],
                        'asset_id': matched_asset['asset_id'],
                        'amount': float(row['amount']),
                        'date': row['date'],
                        'is_loan': matched_asset['asset_type'] == 'loan'
                    })

                transaction = {
                    "date": row['date'],
                    "type": row['type'],
                    "category": row['category'],
                    "subcategory": row['subcategory'],
                    "amount": float(row['amount']),
                    "description": row['description']
                }
                transactions_to_import.append(transaction)
            
            # Import transactions
            if self.data_manager.import_transactions(transactions_to_import):
                # Apply asset updates for Contribution
                assets_updated = 0
                skipped_loan_payments = 0
                for update in asset_updates:
                    # For loans, validate payment doesn't exceed remaining balance
                    if update['asset_type'] == 'loan':
                        remaining = self.data_manager.get_loan_remaining_balance(update['asset_id'])
                        if remaining is not None and update['amount'] > remaining:
                            skipped_loan_payments += 1
                            continue  # Skip this update

                    # For loans, subtract payment; for investments/savings, add contribution
                    is_new_value = False  # Imported values are treated as contribution
                    success = self.data_manager.update_asset_from_transaction(
                        asset_type=update['asset_type'],
                        asset_id=update['asset_id'],
                        amount=update['amount'],
                        is_new_value=is_new_value
                    )
                    if success:
                        assets_updated += 1

                # Clear preview
                self.clear_preview(False)
                self.csv_file_var.set("")

                # Refresh all tabs
                self.refresh_callback()

                success_msg = f"Successfully imported {len(transactions_to_import)} transactions!"
                if assets_updated > 0:
                    success_msg += f"\n\n{assets_updated} asset values updated."
                if needs_review > 0:
                    success_msg += f"\n\n{needs_review} transactions with '???' category were skipped."
                if skipped_contibution > 0:
                    success_msg += f"\n\n{skipped_contibution} Contribution skipped (no matching asset)."
                if skipped_loan_payments > 0:
                    success_msg += f"\n\n{skipped_loan_payments} loan payment(s) skipped (exceeded remaining balance)."
                if skipped_duplicates > 0:
                    success_msg += f"\n\n{skipped_duplicates} duplicate(s) skipped."
                show_info(self.frame, "Import Complete", success_msg)
            else:
                show_error(self.frame, "Import Error", "Failed to import data")

        except Exception as e:
            show_error(self.frame, "Import Error", f"Failed to import data: {str(e)}")
    
    def export_unidentified(self):
        self.logger.debug("Entered")
        """Export unidentified transactions to a CSV file"""
        if not self.unidentified_rows:
            show_info(self.frame, "No Unidentified Transactions",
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
                fieldnames = ['date', 'type', 'category', 'subcategory', 'amount', 'description']
                writer = csv.DictWriter(file, fieldnames=fieldnames)
                writer.writeheader()
                
                for row in self.unidentified_rows:
                    writer.writerow({
                        'date': row['date'],
                        'type': row['type'],
                        'category': '',  # Leave empty for manual entry
                        'subcategory': '',
                        'amount': row['amount'],
                        'description': row['description']
                    })
            
            show_info(self.frame, "Unidentified Exported",
                f"{len(self.unidentified_rows)} unidentified transactions saved to:\n{filename}\n\n"
                f"Fill in categories and re-import when ready!")

        except Exception as e:
            show_error(self.frame, "Export Error", f"Failed to export unidentified: {str(e)}")