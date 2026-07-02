"""
Portfolio Data Tab
Handles export and import of stock portfolio data including holdings and transactions.
"""

import tkinter as tk
from tkinter import ttk, filedialog
import ttkbootstrap as tb
import csv
import json
import os
from datetime import datetime
from typing import Callable
import pandas as pd
from Logger import Logger
from utils import center_dialog, show_info, show_error, show_warning, ask_yes_no
from scaling import FontSizes, get_scaled_font


class PortfolioDataTab:
    """Tab for exporting and importing stock portfolio data"""

    def __init__(self, parent_notebook, data_manager, refresh_callback: Callable):
        self.initialized = False
        self._ui_created = False
        self.parent_notebook = parent_notebook
        self.data_manager = data_manager
        self.refresh_callback = refresh_callback
        self.logger = Logger.get_instance()
        self.logger.debug("Entered")

        # Create the tab frame
        self.frame = ttk.Frame(parent_notebook)
        parent_notebook.add(self.frame, text="Portfolio Data")

        # Import preview data
        self.preview_data = []
        self.import_file_path = None
        self.import_type = None  # 'holdings' or 'transactions'

        # Mark as initialized - UI will be created lazily
        self.initialized = True

    def _ensure_ui_created(self):
        """Create UI if not already created (lazy initialization)"""
        if self._ui_created:
            return

        self._ui_created = True
        self._create_layout()

    def _yield_to_event_loop(self):
        """Yield to the event loop to keep loading screen responsive"""
        try:
            self.frame.winfo_toplevel().update()
        except Exception:
            pass

    def _create_layout(self):
        """Create the main layout"""
        main_frame = ttk.Frame(self.frame, padding=10)
        main_frame.pack(fill='both', expand=True)

        # Create notebook for Export/Import tabs
        self.notebook = ttk.Notebook(main_frame)
        self.notebook.pack(fill='both', expand=True)

        # Export tab
        export_frame = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(export_frame, text="Export")
        self._create_export_section(export_frame)
        self._yield_to_event_loop()

        # Import tab
        import_frame = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(import_frame, text="Import")
        self._create_import_section(import_frame)
        self._yield_to_event_loop()

    def _create_export_section(self, parent):
        """Create the export section"""
        # Instructions
        instructions_frame = ttk.LabelFrame(parent, text="Export Instructions", padding=10)
        instructions_frame.pack(fill='x', pady=(0, 10))

        instructions = """Export your stock portfolio data to CSV files for backup or transfer.

Available exports:
• Holdings: Current stock positions with symbol, shares, purchase price, date, portfolio, and notes
• Transactions: Full buy/sell history with dates, prices, and amounts
• Portfolios: Portfolio names, descriptions, and settings

The exported files can be imported back into this application or used in other tools."""

        ttk.Label(instructions_frame, text=instructions, justify='left',
                  wraplength=600).pack(anchor='w')

        # Export options
        options_frame = ttk.LabelFrame(parent, text="Export Options", padding=10)
        options_frame.pack(fill='x', pady=(0, 10))

        # Portfolio filter
        filter_frame = ttk.Frame(options_frame)
        filter_frame.pack(fill='x', pady=5)

        ttk.Label(filter_frame, text="Portfolio:").pack(side='left', padx=(0, 10))
        self.export_portfolio_var = tk.StringVar(value="All Portfolios")
        self.export_portfolio_combo = ttk.Combobox(filter_frame, textvariable=self.export_portfolio_var,
                                                    state='readonly', width=30)
        self.export_portfolio_combo.pack(side='left')
        self._update_portfolio_list()

        # Export buttons
        btn_frame = ttk.Frame(options_frame)
        btn_frame.pack(fill='x', pady=(15, 5))

        tb.Button(btn_frame, text="Export Holdings to CSV",
                  command=self._export_holdings,
                  bootstyle="success", width=25).pack(side='left', padx=5)

        tb.Button(btn_frame, text="Export Transactions to CSV",
                  command=self._export_transactions,
                  bootstyle="success", width=25).pack(side='left', padx=5)

        tb.Button(btn_frame, text="Export Portfolios to CSV",
                  command=self._export_portfolios,
                  bootstyle="info", width=25).pack(side='left', padx=5)

        # Export all button
        btn_frame2 = ttk.Frame(options_frame)
        btn_frame2.pack(fill='x', pady=5)

        tb.Button(btn_frame2, text="Export All (ZIP)",
                  command=self._export_all,
                  bootstyle="primary", width=25).pack(side='left', padx=5)

        # Status label
        self.export_status_var = tk.StringVar(value="")
        ttk.Label(options_frame, textvariable=self.export_status_var,
                  foreground='#6bcf7f').pack(anchor='w', pady=(10, 0))

    def _create_import_section(self, parent):
        """Create the import section"""
        # Instructions
        instructions_frame = ttk.LabelFrame(parent, text="Import Instructions", padding=10)
        instructions_frame.pack(fill='x', pady=(0, 10))

        instructions = """Import stock portfolio data from CSV files.

Holdings CSV format (required columns):
• symbol - Stock ticker symbol (e.g., AAPL, MSFT)
• shares - Number of shares
• purchase_price - Price per share at purchase

Optional columns: purchase_date, portfolio, notes

Transactions CSV format (required columns):
• symbol - Stock ticker symbol
• transaction_type - BUY or SELL
• shares - Number of shares
• price_per_share - Price per share

Optional columns: transaction_date, portfolio, notes"""

        ttk.Label(instructions_frame, text=instructions, justify='left',
                  wraplength=600).pack(anchor='w')

        # File selection
        file_frame = ttk.LabelFrame(parent, text="Select File", padding=10)
        file_frame.pack(fill='x', pady=(0, 10))

        select_frame = ttk.Frame(file_frame)
        select_frame.pack(fill='x')

        self.import_file_var = tk.StringVar(value="No file selected")
        ttk.Label(select_frame, textvariable=self.import_file_var, width=60).pack(side='left', padx=(0, 10))

        tb.Button(select_frame, text="Browse Holdings CSV",
                  command=lambda: self._browse_import_file('holdings'),
                  bootstyle="info-outline").pack(side='left', padx=5)

        tb.Button(select_frame, text="Browse Transactions CSV",
                  command=lambda: self._browse_import_file('transactions'),
                  bootstyle="info-outline").pack(side='left', padx=5)

        # Preview section
        preview_frame = ttk.LabelFrame(parent, text="Preview", padding=10)
        preview_frame.pack(fill='both', expand=True, pady=(0, 10))

        # Treeview for preview
        self.preview_tree = ttk.Treeview(preview_frame, show='headings', height=12)
        preview_scroll = ttk.Scrollbar(preview_frame, orient='vertical', command=self.preview_tree.yview)
        self.preview_tree.configure(yscrollcommand=preview_scroll.set)
        self.preview_tree.pack(side='left', fill='both', expand=True)
        preview_scroll.pack(side='right', fill='y')

        # Import controls
        control_frame = ttk.Frame(parent)
        control_frame.pack(fill='x')

        # Portfolio assignment for import
        portfolio_frame = ttk.Frame(control_frame)
        portfolio_frame.pack(side='left')

        ttk.Label(portfolio_frame, text="Assign to Portfolio:").pack(side='left', padx=(0, 5))
        self.import_portfolio_var = tk.StringVar(value="(None - Unassigned)")
        self.import_portfolio_combo = ttk.Combobox(portfolio_frame, textvariable=self.import_portfolio_var,
                                                    state='readonly', width=25)
        self.import_portfolio_combo.pack(side='left')
        self._update_import_portfolio_list()

        # Import button
        self.import_btn = tb.Button(control_frame, text="Import Data",
                                     command=self._import_data,
                                     bootstyle="success", state='disabled')
        self.import_btn.pack(side='right', padx=5)

        tb.Button(control_frame, text="Clear Preview",
                  command=self._clear_preview,
                  bootstyle="secondary-outline").pack(side='right', padx=5)

        # Status
        self.import_status_var = tk.StringVar(value="")
        ttk.Label(parent, textvariable=self.import_status_var,
                  foreground='#ffd93d').pack(anchor='w', pady=(5, 0))

    def _update_portfolio_list(self):
        """Update the export portfolio dropdown"""
        portfolios = self.data_manager.get_portfolios()
        options = ["All Portfolios", "Unassigned Only"]
        options.extend([p['name'] for p in portfolios])
        self.export_portfolio_combo['values'] = options

    def _update_import_portfolio_list(self):
        """Update the import portfolio dropdown"""
        portfolios = self.data_manager.get_portfolios()
        options = ["(None - Unassigned)", "(Create from CSV)"]
        options.extend([p['name'] for p in portfolios])
        self.import_portfolio_combo['values'] = options

    def _get_selected_portfolio_id(self):
        """Get the portfolio ID based on export selection"""
        selection = self.export_portfolio_var.get()
        if selection == "All Portfolios":
            return None
        elif selection == "Unassigned Only":
            return -1  # Special value for unassigned
        else:
            portfolios = self.data_manager.get_portfolios()
            for p in portfolios:
                if p['name'] == selection:
                    return p['id']
        return None

    def _export_holdings(self):
        """Export holdings to CSV"""
        portfolio_id = self._get_selected_portfolio_id()

        # Get holdings
        if portfolio_id is None:
            holdings_df = self.data_manager.get_stock_holdings_df()
        elif portfolio_id == -1:
            holdings_df = self.data_manager.get_portfolio_holdings(None)
        else:
            holdings_df = self.data_manager.get_portfolio_holdings(portfolio_id)

        if holdings_df.empty:
            show_warning(self.frame, "No holdings to export.")
            return

        # Ask for save location
        filename = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
            initialfile=f"stock_holdings_{datetime.now().strftime('%Y%m%d')}.csv"
        )

        if not filename:
            return

        try:
            # Select and rename columns for export
            export_cols = ['symbol', 'shares', 'purchase_price', 'purchase_date', 'portfolio_name', 'notes']
            export_df = holdings_df[[c for c in export_cols if c in holdings_df.columns]].copy()
            export_df.rename(columns={'portfolio_name': 'portfolio'}, inplace=True)

            export_df.to_csv(filename, index=False)
            self.export_status_var.set(f"Exported {len(export_df)} holdings to {os.path.basename(filename)}")
            show_info(self.frame, f"Successfully exported {len(export_df)} holdings.")
        except Exception as e:
            show_error(self.frame, f"Export failed: {str(e)}")

    def _export_transactions(self):
        """Export transactions to CSV"""
        portfolio_id = self._get_selected_portfolio_id()

        # Get all transactions
        try:
            transactions_df = self.data_manager.get_all_stock_transactions(portfolio_id)

            if transactions_df.empty:
                show_warning(self.frame, "No transactions to export.")
                return

            # Ask for save location
            filename = filedialog.asksaveasfilename(
                defaultextension=".csv",
                filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
                initialfile=f"stock_transactions_{datetime.now().strftime('%Y%m%d')}.csv"
            )

            if not filename:
                return

            # Select columns for export
            export_cols = ['symbol', 'transaction_type', 'shares', 'price_per_share',
                           'transaction_date', 'portfolio_name', 'notes']
            export_df = transactions_df[[c for c in export_cols if c in transactions_df.columns]].copy()
            export_df.rename(columns={'portfolio_name': 'portfolio'}, inplace=True)

            export_df.to_csv(filename, index=False)
            self.export_status_var.set(f"Exported {len(export_df)} transactions to {os.path.basename(filename)}")
            show_info(self.frame, f"Successfully exported {len(export_df)} transactions.")
        except Exception as e:
            show_error(self.frame, f"Export failed: {str(e)}")

    def _export_portfolios(self):
        """Export portfolios to CSV"""
        portfolios = self.data_manager.get_portfolios()

        if not portfolios:
            show_warning(self.frame, "No portfolios to export.")
            return

        # Ask for save location
        filename = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
            initialfile=f"portfolios_{datetime.now().strftime('%Y%m%d')}.csv"
        )

        if not filename:
            return

        try:
            df = pd.DataFrame(portfolios)
            export_cols = ['name', 'description', 'count_in_networth', 'cash_balance']
            export_df = df[[c for c in export_cols if c in df.columns]]
            export_df.to_csv(filename, index=False)
            self.export_status_var.set(f"Exported {len(export_df)} portfolios to {os.path.basename(filename)}")
            show_info(self.frame, f"Successfully exported {len(export_df)} portfolios.")
        except Exception as e:
            show_error(self.frame, f"Export failed: {str(e)}")

    def _export_all(self):
        """Export all data to a ZIP file"""
        import zipfile
        from io import StringIO

        # Ask for save location
        filename = filedialog.asksaveasfilename(
            defaultextension=".zip",
            filetypes=[("ZIP files", "*.zip"), ("All files", "*.*")],
            initialfile=f"portfolio_backup_{datetime.now().strftime('%Y%m%d')}.zip"
        )

        if not filename:
            return

        try:
            with zipfile.ZipFile(filename, 'w', zipfile.ZIP_DEFLATED) as zf:
                # Export holdings
                holdings_df = self.data_manager.get_stock_holdings_df()
                if not holdings_df.empty:
                    holdings_csv = StringIO()
                    export_cols = ['symbol', 'shares', 'purchase_price', 'purchase_date', 'portfolio_name', 'notes']
                    export_df = holdings_df[[c for c in export_cols if c in holdings_df.columns]].copy()
                    export_df.rename(columns={'portfolio_name': 'portfolio'}, inplace=True)
                    export_df.to_csv(holdings_csv, index=False)
                    zf.writestr('holdings.csv', holdings_csv.getvalue())

                # Export transactions
                transactions_df = self.data_manager.get_all_stock_transactions(None)
                if not transactions_df.empty:
                    trans_csv = StringIO()
                    export_cols = ['symbol', 'transaction_type', 'shares', 'price_per_share',
                                   'transaction_date', 'portfolio_name', 'notes']
                    export_df = transactions_df[[c for c in export_cols if c in transactions_df.columns]].copy()
                    export_df.rename(columns={'portfolio_name': 'portfolio'}, inplace=True)
                    export_df.to_csv(trans_csv, index=False)
                    zf.writestr('transactions.csv', trans_csv.getvalue())

                # Export portfolios
                portfolios = self.data_manager.get_portfolios()
                if portfolios:
                    port_csv = StringIO()
                    df = pd.DataFrame(portfolios)
                    export_cols = ['name', 'description', 'count_in_networth', 'cash_balance']
                    export_df = df[[c for c in export_cols if c in df.columns]]
                    export_df.to_csv(port_csv, index=False)
                    zf.writestr('portfolios.csv', port_csv.getvalue())

            self.export_status_var.set(f"Exported all data to {os.path.basename(filename)}")
            show_info(self.frame, f"Successfully exported all portfolio data to ZIP file.")
        except Exception as e:
            show_error(self.frame, f"Export failed: {str(e)}")

    def _browse_import_file(self, import_type):
        """Browse for a CSV file to import"""
        filename = filedialog.askopenfilename(
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
        )

        if not filename:
            return

        self.import_file_path = filename
        self.import_type = import_type
        self.import_file_var.set(os.path.basename(filename))

        # Load and preview the file
        self._load_preview(filename, import_type)

    def _load_preview(self, filepath, import_type):
        """Load CSV file and show preview"""
        try:
            df = pd.read_csv(filepath)

            if df.empty:
                self.import_status_var.set("File is empty")
                return

            # Validate columns
            if import_type == 'holdings':
                required = ['symbol', 'shares', 'purchase_price']
                missing = [c for c in required if c.lower() not in [col.lower() for col in df.columns]]
                if missing:
                    self.import_status_var.set(f"Missing required columns: {', '.join(missing)}")
                    return
            elif import_type == 'transactions':
                required = ['symbol', 'transaction_type', 'shares', 'price_per_share']
                missing = [c for c in required if c.lower() not in [col.lower() for col in df.columns]]
                if missing:
                    self.import_status_var.set(f"Missing required columns: {', '.join(missing)}")
                    return

            # Normalize column names to lowercase
            df.columns = df.columns.str.lower()

            # Store preview data
            self.preview_data = df

            # Update treeview
            self._update_preview_tree(df)

            self.import_status_var.set(f"Loaded {len(df)} rows. Review and click 'Import Data' to proceed.")
            self.import_btn.config(state='normal')

        except Exception as e:
            self.import_status_var.set(f"Error loading file: {str(e)}")
            self.logger.error(f"Error loading import file: {e}")

    def _update_preview_tree(self, df):
        """Update the preview treeview with dataframe contents"""
        # Clear existing
        self.preview_tree.delete(*self.preview_tree.get_children())

        # Configure columns
        columns = list(df.columns)
        self.preview_tree['columns'] = columns

        for col in columns:
            self.preview_tree.heading(col, text=col.title())
            self.preview_tree.column(col, width=100, anchor='center')

        # Add rows (limit to 100 for preview)
        for _, row in df.head(100).iterrows():
            values = [str(v) if pd.notna(v) else '' for v in row.values]
            self.preview_tree.insert('', 'end', values=values)

        if len(df) > 100:
            self.import_status_var.set(f"Showing first 100 of {len(df)} rows. All rows will be imported.")

    def _clear_preview(self):
        """Clear the preview"""
        self.preview_tree.delete(*self.preview_tree.get_children())
        self.preview_tree['columns'] = []
        self.preview_data = []
        self.import_file_path = None
        self.import_type = None
        self.import_file_var.set("No file selected")
        self.import_status_var.set("")
        self.import_btn.config(state='disabled')

    def _import_data(self):
        """Import the previewed data"""
        if self.preview_data is None or len(self.preview_data) == 0:
            show_warning(self.frame, "No data to import.")
            return

        # Confirm import
        if not ask_yes_no(self.frame, f"Import {len(self.preview_data)} {self.import_type}?",
                         "Confirm Import"):
            return

        # Get portfolio assignment
        portfolio_id = None
        portfolio_selection = self.import_portfolio_var.get()
        if portfolio_selection not in ["(None - Unassigned)", "(Create from CSV)"]:
            portfolios = self.data_manager.get_portfolios()
            for p in portfolios:
                if p['name'] == portfolio_selection:
                    portfolio_id = p['id']
                    break

        use_csv_portfolio = portfolio_selection == "(Create from CSV)"

        try:
            imported = 0
            errors = 0

            if self.import_type == 'holdings':
                imported, errors = self._import_holdings(portfolio_id, use_csv_portfolio)
            elif self.import_type == 'transactions':
                imported, errors = self._import_transactions(portfolio_id, use_csv_portfolio)

            # Refresh
            if self.refresh_callback:
                self.refresh_callback()

            self._update_portfolio_list()
            self._update_import_portfolio_list()

            self.import_status_var.set(f"Imported {imported} records. {errors} errors.")
            if errors == 0:
                show_info(self.frame, f"Successfully imported {imported} {self.import_type}.")
            else:
                show_warning(self.frame, f"Imported {imported} records with {errors} errors.")

            self._clear_preview()

        except Exception as e:
            show_error(self.frame, f"Import failed: {str(e)}")
            self.logger.error(f"Import failed: {e}")

    def _import_holdings(self, portfolio_id, use_csv_portfolio):
        """Import holdings from preview data"""
        imported = 0
        errors = 0
        df = self.preview_data

        for _, row in df.iterrows():
            try:
                symbol = str(row['symbol']).upper().strip()
                shares = float(row['shares'])
                purchase_price = float(row['purchase_price'])
                purchase_date = row.get('purchase_date', '') or None
                notes = row.get('notes', '') or None

                # Handle portfolio
                pid = portfolio_id
                if use_csv_portfolio and 'portfolio' in row and pd.notna(row['portfolio']):
                    portfolio_name = str(row['portfolio']).strip()
                    if portfolio_name:
                        pid = self._get_or_create_portfolio(portfolio_name)

                # Add holding
                result = self.data_manager.add_stock_holding(
                    symbol=symbol,
                    shares=shares,
                    purchase_price=purchase_price,
                    purchase_date=purchase_date,
                    notes=notes,
                    portfolio_id=pid
                )

                if result:
                    imported += 1
                else:
                    errors += 1

            except Exception as e:
                self.logger.error(f"Error importing holding: {e}")
                errors += 1

        return imported, errors

    def _import_transactions(self, portfolio_id, use_csv_portfolio):
        """Import transactions from preview data"""
        imported = 0
        errors = 0
        df = self.preview_data

        for _, row in df.iterrows():
            try:
                symbol = str(row['symbol']).upper().strip()
                transaction_type = str(row['transaction_type']).upper().strip()
                shares = float(row['shares'])
                price_per_share = float(row['price_per_share'])
                transaction_date = row.get('transaction_date', '') or None
                notes = row.get('notes', '') or None

                # Validate transaction type
                if transaction_type not in ['BUY', 'SELL']:
                    errors += 1
                    continue

                # Handle portfolio
                pid = portfolio_id
                if use_csv_portfolio and 'portfolio' in row and pd.notna(row['portfolio']):
                    portfolio_name = str(row['portfolio']).strip()
                    if portfolio_name:
                        pid = self._get_or_create_portfolio(portfolio_name)

                # Add transaction (holding_id=None for imported transactions)
                result = self.data_manager.add_stock_transaction(
                    holding_id=None,
                    symbol=symbol,
                    transaction_type=transaction_type,
                    shares=shares,
                    price_per_share=price_per_share,
                    transaction_date=transaction_date,
                    portfolio_id=pid,
                    notes=notes
                )

                if result:
                    imported += 1
                else:
                    errors += 1

            except Exception as e:
                self.logger.error(f"Error importing transaction: {e}")
                errors += 1

        return imported, errors

    def _get_or_create_portfolio(self, name):
        """Get existing portfolio ID or create new one"""
        portfolios = self.data_manager.get_portfolios()
        for p in portfolios:
            if p['name'].lower() == name.lower():
                return p['id']

        # Create new portfolio
        result = self.data_manager.add_portfolio(name, f"Imported from CSV")
        return result if result else None

    def update_display(self):
        """Refresh the display"""
        self._ensure_ui_created()
        self._update_portfolio_list()
        self._update_import_portfolio_list()
