"""
Stock Management Tab
Allows users to add, edit, and delete stock holdings.
"""

import tkinter as tk
from tkinter import ttk
import ttkbootstrap as tb
from ttkbootstrap.widgets import DateEntry
from datetime import datetime
from typing import Callable
import yfinance as yf

from Logger import Logger
from utils import center_dialog, show_info, show_error, show_warning, ask_yes_no


class StockManagementTab:
    """Tab for managing stock holdings - add, edit, delete shares"""

    def __init__(self, notebook, data_manager, refresh_callback: Callable):
        self.notebook = notebook
        self.data_manager = data_manager
        self.refresh_callback = refresh_callback
        self.logger = Logger.get_instance()
        self.logger.debug("Entered")

        # Create main frame
        self.frame = ttk.Frame(notebook)
        self.notebook.add(self.frame, text="Manage")

        # Stock price cache
        self.price_cache = {}

        # Create UI
        self._create_layout()

        # Initial load
        self.update_display()

    def _create_layout(self):
        """Create the tab layout"""
        # Main container with padding
        main_frame = ttk.Frame(self.frame, padding=10)
        main_frame.pack(fill='both', expand=True)

        # Top section - Add new holding form
        self._create_add_form(main_frame)

        # Separator
        ttk.Separator(main_frame, orient='horizontal').pack(fill='x', pady=10)

        # Bottom section - Holdings table
        self._create_holdings_table(main_frame)

    def _create_add_form(self, parent):
        """Create form to add new stock holding"""
        form_frame = ttk.LabelFrame(parent, text="Add New Stock Holding", padding=10)
        form_frame.pack(fill='x', pady=(0, 5))

        # Form fields in a grid
        fields_frame = ttk.Frame(form_frame)
        fields_frame.pack(fill='x')

        # Row 1: Symbol, Shares, Purchase Price
        ttk.Label(fields_frame, text="Symbol:").grid(row=0, column=0, padx=5, pady=5, sticky='e')
        self.symbol_var = tk.StringVar()
        self.symbol_entry = ttk.Entry(fields_frame, textvariable=self.symbol_var, width=10)
        self.symbol_entry.grid(row=0, column=1, padx=5, pady=5, sticky='w')

        ttk.Label(fields_frame, text="Shares:").grid(row=0, column=2, padx=5, pady=5, sticky='e')
        self.shares_var = tk.StringVar()
        self.shares_entry = ttk.Entry(fields_frame, textvariable=self.shares_var, width=12)
        self.shares_entry.grid(row=0, column=3, padx=5, pady=5, sticky='w')

        ttk.Label(fields_frame, text="Purchase Price:").grid(row=0, column=4, padx=5, pady=5, sticky='e')
        self.price_var = tk.StringVar()
        self.price_entry = ttk.Entry(fields_frame, textvariable=self.price_var, width=12)
        self.price_entry.grid(row=0, column=5, padx=5, pady=5, sticky='w')

        # Row 2: Purchase Date, Notes, Add Button
        ttk.Label(fields_frame, text="Purchase Date:").grid(row=1, column=0, padx=5, pady=5, sticky='e')
        self.date_entry = DateEntry(fields_frame, width=12)
        self.date_entry.grid(row=1, column=1, padx=5, pady=5, sticky='w')

        ttk.Label(fields_frame, text="Notes:").grid(row=1, column=2, padx=5, pady=5, sticky='e')
        self.notes_var = tk.StringVar()
        self.notes_entry = ttk.Entry(fields_frame, textvariable=self.notes_var, width=25)
        self.notes_entry.grid(row=1, column=3, columnspan=2, padx=5, pady=5, sticky='w')

        # Add button
        add_btn = tb.Button(fields_frame, text="Add Holding", command=self._add_holding,
                            bootstyle="success")
        add_btn.grid(row=1, column=5, padx=5, pady=5)

        # Lookup button to get current price
        lookup_btn = tb.Button(fields_frame, text="Lookup Price", command=self._lookup_price,
                               bootstyle="info")
        lookup_btn.grid(row=0, column=6, padx=5, pady=5)

    def _create_holdings_table(self, parent):
        """Create table showing all holdings"""
        table_frame = ttk.LabelFrame(parent, text="Your Stock Holdings", padding=10)
        table_frame.pack(fill='both', expand=True)

        # Treeview with scrollbar
        columns = ('symbol', 'shares', 'purchase_price', 'current_price', 'total_value', 'gain_loss', 'purchase_date', 'notes')
        self.tree = ttk.Treeview(table_frame, columns=columns, show='headings', height=15)

        # Define column headings
        self.tree.heading('symbol', text='Symbol')
        self.tree.heading('shares', text='Shares')
        self.tree.heading('purchase_price', text='Avg Cost')
        self.tree.heading('current_price', text='Current Price')
        self.tree.heading('total_value', text='Total Value')
        self.tree.heading('gain_loss', text='Gain/Loss')
        self.tree.heading('purchase_date', text='Purchase Date')
        self.tree.heading('notes', text='Notes')

        # Column widths
        self.tree.column('symbol', width=80, anchor='center')
        self.tree.column('shares', width=80, anchor='e')
        self.tree.column('purchase_price', width=100, anchor='e')
        self.tree.column('current_price', width=100, anchor='e')
        self.tree.column('total_value', width=100, anchor='e')
        self.tree.column('gain_loss', width=100, anchor='e')
        self.tree.column('purchase_date', width=100, anchor='center')
        self.tree.column('notes', width=150, anchor='w')

        # Scrollbar
        scrollbar = ttk.Scrollbar(table_frame, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)

        # Pack
        self.tree.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')

        # Configure tags for gain/loss coloring
        self.tree.tag_configure('gain', foreground='#6bcf7f')
        self.tree.tag_configure('loss', foreground='#ff6b6b')
        self.tree.tag_configure('neutral', foreground='wheat')

        # Button frame
        btn_frame = ttk.Frame(parent)
        btn_frame.pack(fill='x', pady=(10, 0))

        tb.Button(btn_frame, text="Edit Selected", command=self._edit_selected,
                  bootstyle="warning").pack(side='left', padx=5)
        tb.Button(btn_frame, text="Delete Selected", command=self._delete_selected,
                  bootstyle="danger").pack(side='left', padx=5)
        tb.Button(btn_frame, text="Refresh Prices", command=self._refresh_prices,
                  bootstyle="info").pack(side='right', padx=5)

    def _lookup_price(self):
        """Look up current price for entered symbol"""
        symbol = self.symbol_var.get().strip().upper()
        if not symbol:
            show_warning(self.frame, "Please enter a stock symbol first.")
            return

        try:
            ticker = yf.Ticker(symbol)
            info = ticker.info
            current_price = info.get('currentPrice') or info.get('regularMarketPrice')
            if current_price:
                self.price_var.set(f"{current_price:.2f}")
                show_info(self.frame, f"{symbol}: ${current_price:.2f}")
            else:
                show_warning(self.frame, f"Could not find price for {symbol}")
        except Exception as e:
            self.logger.error(f"Error looking up price for {symbol}: {e}")
            show_error(self.frame, f"Error looking up {symbol}: {str(e)}")

    def _add_holding(self):
        """Add a new stock holding"""
        symbol = self.symbol_var.get().strip().upper()
        shares_str = self.shares_var.get().strip()
        price_str = self.price_var.get().strip()
        notes = self.notes_var.get().strip()

        # Validation
        if not symbol:
            show_warning(self.frame, "Please enter a stock symbol.")
            return

        try:
            shares = float(shares_str) if shares_str else 0
        except ValueError:
            show_warning(self.frame, "Invalid shares value.")
            return

        if shares <= 0:
            show_warning(self.frame, "Shares must be greater than 0.")
            return

        try:
            purchase_price = float(price_str) if price_str else 0
        except ValueError:
            show_warning(self.frame, "Invalid purchase price.")
            return

        # Get date
        purchase_date = self.date_entry.entry.get()

        # Add to database
        result = self.data_manager.add_stock_holding(
            symbol=symbol,
            shares=shares,
            purchase_price=purchase_price,
            purchase_date=purchase_date,
            notes=notes
        )

        if result:
            # Clear form
            self.symbol_var.set("")
            self.shares_var.set("")
            self.price_var.set("")
            self.notes_var.set("")

            # Refresh display
            self.update_display()
            self.refresh_callback()
            show_info(self.frame, f"Added {shares} shares of {symbol}.")
        else:
            show_error(self.frame, "Failed to add stock holding.")

    def _edit_selected(self):
        """Edit the selected holding"""
        selection = self.tree.selection()
        if not selection:
            show_warning(self.frame, "Please select a holding to edit.")
            return

        item_id = selection[0]
        # Extract holding ID from the item iid (format: holding_123)
        holding_id = int(item_id.replace('holding_', ''))
        holding = self.data_manager.get_stock_holding(holding_id)

        if not holding:
            show_error(self.frame, "Could not find holding data.")
            return

        self._show_edit_dialog(holding)

    def _show_edit_dialog(self, holding):
        """Show dialog to edit a holding"""
        dialog = tk.Toplevel(self.frame)
        dialog.withdraw()
        dialog.title(f"Edit {holding['symbol']} Holding")
        dialog.geometry("400x350")
        dialog.transient(self.frame)
        dialog.configure(bg='#2b3e50')
        center_dialog(dialog, self.frame)
        dialog.deiconify()
        dialog.grab_set()

        main_frame = ttk.Frame(dialog, padding=20)
        main_frame.pack(fill='both', expand=True)

        # Symbol (read-only)
        ttk.Label(main_frame, text="Symbol:").grid(row=0, column=0, padx=5, pady=10, sticky='e')
        ttk.Label(main_frame, text=holding['symbol'], font=('Segoe UI', 11, 'bold')).grid(
            row=0, column=1, padx=5, pady=10, sticky='w')

        # Shares
        ttk.Label(main_frame, text="Shares:").grid(row=1, column=0, padx=5, pady=10, sticky='e')
        shares_var = tk.StringVar(value=str(holding['shares']))
        shares_entry = ttk.Entry(main_frame, textvariable=shares_var, width=15)
        shares_entry.grid(row=1, column=1, padx=5, pady=10, sticky='w')

        # Purchase Price
        ttk.Label(main_frame, text="Avg Cost:").grid(row=2, column=0, padx=5, pady=10, sticky='e')
        price_var = tk.StringVar(value=str(holding['purchase_price']))
        price_entry = ttk.Entry(main_frame, textvariable=price_var, width=15)
        price_entry.grid(row=2, column=1, padx=5, pady=10, sticky='w')

        # Purchase Date
        ttk.Label(main_frame, text="Purchase Date:").grid(row=3, column=0, padx=5, pady=10, sticky='e')
        date_entry = DateEntry(main_frame, width=15)
        if holding.get('purchase_date'):
            try:
                date_entry.entry.delete(0, 'end')
                date_entry.entry.insert(0, holding['purchase_date'])
            except:
                pass
        date_entry.grid(row=3, column=1, padx=5, pady=10, sticky='w')

        # Notes
        ttk.Label(main_frame, text="Notes:").grid(row=4, column=0, padx=5, pady=10, sticky='e')
        notes_var = tk.StringVar(value=holding.get('notes', '') or '')
        notes_entry = ttk.Entry(main_frame, textvariable=notes_var, width=30)
        notes_entry.grid(row=4, column=1, padx=5, pady=10, sticky='w')

        # Buttons
        btn_frame = ttk.Frame(main_frame)
        btn_frame.grid(row=5, column=0, columnspan=2, pady=20)

        def save_changes():
            try:
                new_shares = float(shares_var.get())
                new_price = float(price_var.get())
            except ValueError:
                show_warning(dialog, "Invalid number format.")
                return

            self.data_manager.update_stock_holding(
                holding_id=holding['id'],
                shares=new_shares,
                purchase_price=new_price,
                purchase_date=date_entry.entry.get(),
                notes=notes_var.get()
            )
            dialog.destroy()
            self.update_display()
            self.refresh_callback()

        tb.Button(btn_frame, text="Save", command=save_changes, bootstyle="success").pack(side='left', padx=10)
        tb.Button(btn_frame, text="Cancel", command=dialog.destroy, bootstyle="secondary").pack(side='left', padx=10)

    def _delete_selected(self):
        """Delete the selected holding"""
        selection = self.tree.selection()
        if not selection:
            show_warning(self.frame, "Please select a holding to delete.")
            return

        item_id = selection[0]
        holding_id = int(item_id.replace('holding_', ''))
        symbol = self.tree.set(item_id, 'symbol')

        if ask_yes_no(self.frame, f"Delete holding for {symbol}?",
                     "This action cannot be undone."):
            if self.data_manager.delete_stock_holding(holding_id):
                self.update_display()
                self.refresh_callback()
            else:
                show_error(self.frame, "Failed to delete holding.")

    def _refresh_prices(self):
        """Refresh current prices for all holdings"""
        self.price_cache.clear()
        self.update_display()
        show_info(self.frame, "Prices refreshed.")

    def _get_current_price(self, symbol: str) -> float:
        """Get current price for a symbol (cached)"""
        if symbol in self.price_cache:
            return self.price_cache[symbol]

        try:
            ticker = yf.Ticker(symbol)
            info = ticker.info
            price = info.get('currentPrice') or info.get('regularMarketPrice') or 0
            self.price_cache[symbol] = price
            return price
        except Exception as e:
            self.logger.error(f"Error getting price for {symbol}: {e}")
            return 0

    def update_display(self):
        """Refresh the holdings table"""
        self.logger.debug("Entered")

        # Clear existing items
        for item in self.tree.get_children():
            self.tree.delete(item)

        # Get holdings
        holdings_df = self.data_manager.get_stock_holdings_df()

        if holdings_df.empty:
            return

        # Populate table
        for _, row in holdings_df.iterrows():
            symbol = row['symbol']
            shares = row['shares']
            purchase_price = row['purchase_price']
            purchase_date = row.get('purchase_date', '')
            notes = row.get('notes', '') or ''

            # Get current price
            current_price = self._get_current_price(symbol)
            total_value = shares * current_price
            cost_basis = shares * purchase_price
            gain_loss = total_value - cost_basis
            gain_loss_pct = (gain_loss / cost_basis * 100) if cost_basis > 0 else 0

            # Format strings
            gain_loss_str = f"${gain_loss:+,.2f} ({gain_loss_pct:+.1f}%)"

            # Determine tag
            if gain_loss > 0:
                tag = 'gain'
            elif gain_loss < 0:
                tag = 'loss'
            else:
                tag = 'neutral'

            # Insert row
            self.tree.insert('', 'end', iid=f"holding_{row['id']}", values=(
                symbol,
                f"{shares:,.4f}".rstrip('0').rstrip('.'),
                f"${purchase_price:,.2f}",
                f"${current_price:,.2f}",
                f"${total_value:,.2f}",
                gain_loss_str,
                purchase_date or '',
                notes
            ), tags=(tag,))
