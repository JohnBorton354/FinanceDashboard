"""
Stock Management Tab
Allows users to add, edit, and delete stock holdings and manage portfolios.
"""

import tkinter as tk
from tkinter import ttk
import ttkbootstrap as tb
from ttkbootstrap.widgets import DateEntry
from datetime import datetime, timedelta
import pandas as pd
from typing import Callable, Dict, List
from Logger import Logger
from utils import center_dialog, show_info, show_error, show_warning, ask_yes_no, bind_date_autoformat
from stock_cache import rate_limited_ticker
from scaling import FontSizes, get_scaled_font
# get_stock_data imported late in _update_holdings_table to avoid circular import


class StockManagementTab:
    """Tab for managing stock holdings and portfolios"""

    def __init__(self, notebook, data_manager, refresh_callback: Callable):
        self.initialized = False
        self._ui_created = False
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

        # Currently selected portfolio (None = show all)
        self.selected_portfolio_id = None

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
        """Create the tab layout"""
        # Main container with padding
        self.main_frame = ttk.Frame(self.frame, padding=10)
        self.main_frame.pack(fill='both', expand=True)

        # Top section - Portfolio management
        self._create_portfolio_section(self.main_frame)
        self._yield_to_event_loop()

        # Separator
        ttk.Separator(self.main_frame, orient='horizontal').pack(fill='x', pady=10)

        # Middle section - Add new holding form
        self._create_add_form(self.main_frame)
        self._yield_to_event_loop()

        # Separator
        ttk.Separator(self.main_frame, orient='horizontal').pack(fill='x', pady=10)

        # Bottom section - Holdings table / Portfolio details (switchable)
        self._create_holdings_section(self.main_frame)
        self._yield_to_event_loop()

    def _create_portfolio_section(self, parent):
        """Create portfolio management section with summary cards"""
        portfolio_frame = ttk.LabelFrame(parent, text="Portfolios", padding=10)
        portfolio_frame.pack(fill='x', pady=(0, 5))

        # Top row: portfolio management buttons
        btn_row = ttk.Frame(portfolio_frame)
        btn_row.pack(fill='x', pady=(0, 10))

        tb.Button(btn_row, text="+ New Portfolio", command=self._create_portfolio_dialog,
                  bootstyle="success-outline").pack(side='left', padx=2)
        tb.Button(btn_row, text="Edit Portfolio", command=self._edit_portfolio_dialog,
                  bootstyle="warning-outline").pack(side='left', padx=2)
        tb.Button(btn_row, text="Delete Portfolio", command=self._delete_portfolio_dialog,
                  bootstyle="danger-outline").pack(side='left', padx=2)

        # Scrollable container for portfolio cards
        cards_container = ttk.Frame(portfolio_frame)
        cards_container.pack(fill='x')

        # Canvas for horizontal scrolling
        self.portfolio_canvas = tk.Canvas(cards_container, height=100, highlightthickness=0,
                                          bg='#2b3e50')
        self.portfolio_canvas.pack(side='left', fill='x', expand=True)

        # Scrollbar (hidden unless needed)
        self.portfolio_scrollbar = ttk.Scrollbar(cards_container, orient='horizontal',
                                                  command=self.portfolio_canvas.xview)
        self.portfolio_canvas.configure(xscrollcommand=self.portfolio_scrollbar.set)

        # Frame inside canvas to hold cards
        self.portfolio_cards_frame = ttk.Frame(self.portfolio_canvas)
        self.portfolio_canvas.create_window((0, 0), window=self.portfolio_cards_frame, anchor='nw')

        # Bind resize event
        self.portfolio_cards_frame.bind('<Configure>',
            lambda e: self.portfolio_canvas.configure(scrollregion=self.portfolio_canvas.bbox('all')))

        # Mouse wheel scrolling
        self.portfolio_canvas.bind('<MouseWheel>',
            lambda e: self.portfolio_canvas.xview_scroll(int(-1*(e.delta/120)), "units"))

    def _update_portfolio_cards(self):
        """Update the portfolio summary cards"""
        # Clear existing cards
        for widget in self.portfolio_cards_frame.winfo_children():
            widget.destroy()

        portfolios = self.data_manager.get_portfolios()

        # "All Holdings" card
        self._create_portfolio_card(
            self.portfolio_cards_frame,
            portfolio_id=None,
            name="All Holdings",
            is_selected=(self.selected_portfolio_id is None)
        )

        # "Unassigned" card
        self._create_portfolio_card(
            self.portfolio_cards_frame,
            portfolio_id=-1,  # Special ID for unassigned
            name="Unassigned",
            is_selected=(self.selected_portfolio_id == -1)
        )

        # Portfolio cards
        for portfolio in portfolios:
            self._create_portfolio_card(
                self.portfolio_cards_frame,
                portfolio_id=portfolio['id'],
                name=portfolio['name'],
                description=portfolio.get('description', ''),
                is_selected=(self.selected_portfolio_id == portfolio['id'])
            )

    def _create_portfolio_card(self, parent, portfolio_id, name, description='', is_selected=False):
        """Create a single portfolio summary card"""
        # Get holdings for this portfolio
        if portfolio_id is None:
            # All holdings
            holdings_df = self.data_manager.get_stock_holdings_df()
        elif portfolio_id == -1:
            # Unassigned holdings
            holdings_df = self.data_manager.get_portfolio_holdings(None)
        else:
            holdings_df = self.data_manager.get_portfolio_holdings(portfolio_id)

        # Calculate totals
        total_value = 0.0
        total_cost = 0.0

        for _, row in holdings_df.iterrows():
            symbol = row['symbol']
            shares = row['shares']
            purchase_price = row['purchase_price']

            current_price = self._get_current_price(symbol)
            total_value += shares * current_price
            total_cost += shares * purchase_price

        gain_loss = total_value - total_cost
        gain_loss_pct = (gain_loss / total_cost * 100) if total_cost > 0 else 0

        # Card styling
        style = 'info' if is_selected else 'secondary'
        border_color = '#4a90e2' if is_selected else '#3d5a73'

        card = ttk.Frame(parent, padding=8, style='Card.TFrame')
        card.pack(side='left', padx=5, pady=5)

        # Make clickable
        card.bind('<Button-1>', lambda e, pid=portfolio_id: self._select_portfolio(pid))

        # Card border effect using a container
        card.configure(borderwidth=2, relief='raised' if is_selected else 'flat')

        # Portfolio name
        name_label = ttk.Label(card, text=name, font=get_scaled_font('Segoe UI', FontSizes.NORMAL, 'bold'),
                               foreground='#4a90e2' if is_selected else 'wheat')
        name_label.pack(anchor='w')
        name_label.bind('<Button-1>', lambda e, pid=portfolio_id: self._select_portfolio(pid))

        # Holdings count
        count_label = ttk.Label(card, text=f"{len(holdings_df)} holdings",
                                font=get_scaled_font('Segoe UI', FontSizes.TINY), foreground='gray')
        count_label.pack(anchor='w')
        count_label.bind('<Button-1>', lambda e, pid=portfolio_id: self._select_portfolio(pid))

        # Value
        value_label = ttk.Label(card, text=f"${total_value:,.2f}",
                                font=get_scaled_font('Segoe UI', FontSizes.MEDIUM, 'bold'), foreground='wheat')
        value_label.pack(anchor='w', pady=(5, 0))
        value_label.bind('<Button-1>', lambda e, pid=portfolio_id: self._select_portfolio(pid))

        # Gain/Loss
        gain_color = '#6bcf7f' if gain_loss >= 0 else '#ff6b6b'
        gain_text = f"${gain_loss:+,.2f} ({gain_loss_pct:+.1f}%)"
        gain_label = ttk.Label(card, text=gain_text, font=get_scaled_font('Segoe UI', FontSizes.SMALL), foreground=gain_color)
        gain_label.pack(anchor='w')
        gain_label.bind('<Button-1>', lambda e, pid=portfolio_id: self._select_portfolio(pid))

        # Cash balance (named portfolios only)
        if portfolio_id and portfolio_id != -1:
            cash = self.data_manager.get_portfolio_cash(portfolio_id)
            if cash > 0:
                cash_label = ttk.Label(card, text=f"Cash: ${cash:,.2f}",
                                       font=get_scaled_font('Segoe UI', FontSizes.SMALL),
                                       foreground='#87ceeb')
                cash_label.pack(anchor='w')
                cash_label.bind('<Button-1>', lambda e, pid=portfolio_id: self._select_portfolio(pid))

    def _select_portfolio(self, portfolio_id):
        """Select a portfolio to filter holdings and show detail section"""
        self.logger.debug(f"Portfolio selected: id={portfolio_id}")
        self.selected_portfolio_id = portfolio_id
        self._update_portfolio_cards()
        self._update_portfolio_combo()
        self._update_holdings_table()
        self._update_portfolio_detail()

    def _create_portfolio_dialog(self):
        """Show dialog to create a new portfolio"""
        dialog = tk.Toplevel(self.frame)
        dialog.withdraw()
        dialog.title("Create Portfolio")
        dialog.transient(self.frame)
        dialog.configure(bg='#2b3e50')

        main_frame = ttk.Frame(dialog, padding=20)
        main_frame.pack(fill='both', expand=True)

        ttk.Label(main_frame, text="Portfolio Name:").pack(anchor='w', pady=(0, 5))
        name_var = tk.StringVar()
        name_entry = ttk.Entry(main_frame, textvariable=name_var, width=30)
        name_entry.pack(fill='x', pady=(0, 10))
        name_entry.focus()

        ttk.Label(main_frame, text="Description (optional):").pack(anchor='w', pady=(0, 5))
        desc_var = tk.StringVar()
        desc_entry = ttk.Entry(main_frame, textvariable=desc_var, width=30)
        desc_entry.pack(fill='x', pady=(0, 10))

        networth_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(main_frame, text="Count towards Net Worth",
                        variable=networth_var).pack(anchor='w', pady=(0, 20))

        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(pady=(0, 5))

        def create():
            name = name_var.get().strip()
            if not name:
                show_warning(dialog, "Please enter a portfolio name.")
                return
            result = self.data_manager.create_portfolio(
                name, desc_var.get().strip() or None, networth_var.get()
            )
            if result:
                dialog.destroy()
                self.update_display()
                self.refresh_callback()
                show_info(self.frame, f"Portfolio '{name}' created.")
            else:
                show_error(dialog, "Failed to create portfolio. Name may already exist.")

        tb.Button(btn_frame, text="Create", command=create, bootstyle="success").pack(side='left', padx=10)
        tb.Button(btn_frame, text="Cancel", command=dialog.destroy, bootstyle="secondary").pack(side='left', padx=10)

        center_dialog(dialog, self.frame)
        dialog.deiconify()
        dialog.grab_set()

    def _edit_portfolio_dialog(self):
        """Show dialog to edit selected portfolio"""
        if self.selected_portfolio_id is None or self.selected_portfolio_id == -1:
            show_warning(self.frame, "Please select a portfolio to edit (not 'All Holdings' or 'Unassigned').")
            return

        portfolio = self.data_manager.get_portfolio(self.selected_portfolio_id)
        if not portfolio:
            show_error(self.frame, "Could not find portfolio.")
            return

        dialog = tk.Toplevel(self.frame)
        dialog.withdraw()
        dialog.title("Edit Portfolio")
        dialog.transient(self.frame)
        dialog.configure(bg='#2b3e50')

        main_frame = ttk.Frame(dialog, padding=20)
        main_frame.pack(fill='both', expand=True)

        ttk.Label(main_frame, text="Portfolio Name:").pack(anchor='w', pady=(0, 5))
        name_var = tk.StringVar(value=portfolio['name'])
        name_entry = ttk.Entry(main_frame, textvariable=name_var, width=30)
        name_entry.pack(fill='x', pady=(0, 10))
        name_entry.focus()

        ttk.Label(main_frame, text="Description:").pack(anchor='w', pady=(0, 5))
        desc_var = tk.StringVar(value=portfolio.get('description', '') or '')
        ttk.Entry(main_frame, textvariable=desc_var, width=30).pack(fill='x', pady=(0, 10))

        networth_var = tk.BooleanVar(value=portfolio.get('count_in_networth', 1) == 1)
        ttk.Checkbutton(main_frame, text="Count towards Net Worth",
                        variable=networth_var).pack(anchor='w', pady=(0, 20))

        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(pady=(0, 5))

        def save():
            name = name_var.get().strip()
            if not name:
                show_warning(dialog, "Please enter a portfolio name.")
                return
            result = self.data_manager.update_portfolio(
                self.selected_portfolio_id, name, desc_var.get().strip() or None,
                networth_var.get()
            )
            if result:
                dialog.destroy()
                self.update_display()
                self.refresh_callback()
            else:
                show_error(dialog, "Failed to update portfolio.")

        tb.Button(btn_frame, text="Save", command=save, bootstyle="success").pack(side='left', padx=10)
        tb.Button(btn_frame, text="Cancel", command=dialog.destroy, bootstyle="secondary").pack(side='left', padx=10)

        center_dialog(dialog, self.frame)
        dialog.deiconify()
        dialog.grab_set()

    def _delete_portfolio_dialog(self):
        """Show dialog to delete selected portfolio"""
        if self.selected_portfolio_id is None or self.selected_portfolio_id == -1:
            show_warning(self.frame, "Please select a portfolio to delete (not 'All Holdings' or 'Unassigned').")
            return

        portfolio = self.data_manager.get_portfolio(self.selected_portfolio_id)
        if not portfolio:
            show_error(self.frame, "Could not find portfolio.")
            return

        dialog = tk.Toplevel(self.frame)
        dialog.withdraw()
        dialog.title("Delete Portfolio")
        dialog.transient(self.frame)
        dialog.configure(bg='#2b3e50')

        main_frame = ttk.Frame(dialog, padding=20)
        main_frame.pack(fill='both', expand=True)

        ttk.Label(main_frame, text=f"Delete portfolio '{portfolio['name']}'?",
                  font=get_scaled_font('Segoe UI', FontSizes.MEDIUM, 'bold')).pack(pady=(0, 15))
        ttk.Label(main_frame, text="What should happen to the holdings in this portfolio?").pack(pady=(0, 10))

        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(pady=10)

        def delete_keep():
            self.data_manager.delete_portfolio(self.selected_portfolio_id, delete_holdings=False)
            self.selected_portfolio_id = None
            dialog.destroy()
            self.update_display()
            show_info(self.frame, "Portfolio deleted. Holdings moved to Unassigned.")

        def delete_all():
            if ask_yes_no(dialog, "Delete all holdings?", "This will permanently delete all stock holdings in this portfolio."):
                self.data_manager.delete_portfolio(self.selected_portfolio_id, delete_holdings=True)
                self.selected_portfolio_id = None
                dialog.destroy()
                self.update_display()
                self.refresh_callback()
                show_info(self.frame, "Portfolio and all holdings deleted.")

        tb.Button(btn_frame, text="Keep Holdings", command=delete_keep,
                  bootstyle="warning").pack(side='left', padx=5)
        tb.Button(btn_frame, text="Delete All", command=delete_all,
                  bootstyle="danger").pack(side='left', padx=5)
        tb.Button(btn_frame, text="Cancel", command=dialog.destroy,
                  bootstyle="secondary").pack(side='left', padx=5)

        center_dialog(dialog, self.frame)
        dialog.deiconify()
        dialog.grab_set()

    def _create_add_form(self, parent):
        """Create combined form to add new holdings or transactions"""
        form_frame = ttk.LabelFrame(parent, text="Add Stock / Transaction", padding=10)
        form_frame.pack(fill='x', pady=(0, 5))

        # Form fields in a grid
        fields_frame = ttk.Frame(form_frame)
        fields_frame.pack(fill='x')

        # Row 1: Type, Symbol, Shares, Price
        ttk.Label(fields_frame, text="Type:").grid(row=0, column=0, padx=5, pady=5, sticky='e')
        self.tx_type_var = tk.StringVar(value="BUY")
        self.tx_type_combo = ttk.Combobox(fields_frame, textvariable=self.tx_type_var,
                                          values=['BUY', 'SELL'], state='readonly', width=6)
        self.tx_type_combo.grid(row=0, column=1, padx=5, pady=5, sticky='w')

        ttk.Label(fields_frame, text="Symbol:").grid(row=0, column=2, padx=5, pady=5, sticky='e')
        self.symbol_var = tk.StringVar()
        self.symbol_entry = ttk.Entry(fields_frame, textvariable=self.symbol_var, width=10)
        self.symbol_entry.grid(row=0, column=3, padx=5, pady=5, sticky='w')
        self.symbol_entry.bind('<FocusOut>', self._on_add_form_symbol_changed)

        ttk.Label(fields_frame, text="Shares:").grid(row=0, column=4, padx=5, pady=5, sticky='e')
        self.shares_var = tk.StringVar()
        self.shares_entry = ttk.Entry(fields_frame, textvariable=self.shares_var, width=10)
        self.shares_entry.grid(row=0, column=5, padx=5, pady=5, sticky='w')

        ttk.Label(fields_frame, text="Price:").grid(row=0, column=6, padx=5, pady=5, sticky='e')
        self.price_var = tk.StringVar()
        self.price_entry = ttk.Entry(fields_frame, textvariable=self.price_var, width=10)
        self.price_entry.grid(row=0, column=7, padx=5, pady=5, sticky='w')

        # Lookup button to get current price
        lookup_btn = tb.Button(fields_frame, text="Lookup", command=self._lookup_price,
                               bootstyle="info-outline", width=7)
        lookup_btn.grid(row=0, column=8, padx=5, pady=5)

        # Row 2: Date, Portfolio, Notes, Add button
        ttk.Label(fields_frame, text="Date:").grid(row=1, column=0, padx=5, pady=5, sticky='e')
        self.date_entry = DateEntry(fields_frame, width=12, dateformat='%Y-%m-%d')
        self.date_entry.grid(row=1, column=1, padx=5, pady=5, sticky='w')
        self.date_entry.bind('<<DateEntrySelected>>', self._on_add_form_date_changed)
        self.date_entry.entry.bind('<FocusOut>', self._on_add_form_date_changed)
        bind_date_autoformat(self.date_entry.entry)

        ttk.Label(fields_frame, text="Portfolio:").grid(row=1, column=2, padx=5, pady=5, sticky='e')
        self.portfolio_var = tk.StringVar(value="(None)")
        self.portfolio_combo = ttk.Combobox(fields_frame, textvariable=self.portfolio_var,
                                            state='readonly', width=15)
        self.portfolio_combo.grid(row=1, column=3, padx=5, pady=5, sticky='w')

        ttk.Label(fields_frame, text="Notes:").grid(row=1, column=4, padx=5, pady=5, sticky='e')
        self.notes_var = tk.StringVar()
        self.notes_entry = ttk.Entry(fields_frame, textvariable=self.notes_var, width=18)
        self.notes_entry.grid(row=1, column=5, columnspan=2, padx=5, pady=5, sticky='w')

        # Add button
        add_btn = tb.Button(fields_frame, text="Add", command=self._add_holding,
                            bootstyle="success", width=7)
        add_btn.grid(row=1, column=8, padx=5, pady=5)

    def _update_portfolio_combo(self):
        """Update the portfolio dropdown with current portfolios"""
        portfolios = self.data_manager.get_portfolios()
        values = ["(None)"] + [p['name'] for p in portfolios]
        self.portfolio_combo['values'] = values
        self._portfolio_map = {p['name']: p['id'] for p in portfolios}
        self._portfolio_map["(None)"] = None

        # Default add-form portfolio to the currently selected portfolio
        if self.selected_portfolio_id and self.selected_portfolio_id != -1:
            for p in portfolios:
                if p['id'] == self.selected_portfolio_id:
                    self.portfolio_var.set(p['name'])
                    return
        self.portfolio_var.set("(None)")

    def _create_holdings_section(self, parent):
        """Create holdings section that switches between table view and portfolio detail view"""
        # Main container frame
        self.table_frame = ttk.LabelFrame(parent, text="Your Stock Holdings", padding=10)
        self.table_frame.pack(fill='both', expand=True)

        # ========== Regular Holdings Table View ==========
        self.holdings_table_frame = ttk.Frame(self.table_frame)

        columns = ('symbol', 'name', 'shares', 'purchase_price', 'cost_basis', 'current_price', 'total_value', 'gain_loss', 'portfolio', 'purchase_date')
        self.tree = ttk.Treeview(self.holdings_table_frame, columns=columns, show='headings', height=12)

        self.tree.heading('symbol', text='Symbol')
        self.tree.heading('name', text='Name')
        self.tree.heading('shares', text='Shares')
        self.tree.heading('purchase_price', text='Avg Cost')
        self.tree.heading('cost_basis', text='Cost Basis')
        self.tree.heading('current_price', text='Current Price')
        self.tree.heading('total_value', text='Total Value')
        self.tree.heading('gain_loss', text='Unrealized')
        self.tree.heading('portfolio', text='Portfolio')
        self.tree.heading('purchase_date', text='Purchase Date')

        self.tree.column('symbol', width=70, anchor='center')
        self.tree.column('name', width=130, anchor='w')
        self.tree.column('shares', width=65, anchor='e')
        self.tree.column('purchase_price', width=80, anchor='e')
        self.tree.column('cost_basis', width=85, anchor='e')
        self.tree.column('current_price', width=80, anchor='e')
        self.tree.column('total_value', width=85, anchor='e')
        self.tree.column('gain_loss', width=105, anchor='e')
        self.tree.column('portfolio', width=90, anchor='center')
        self.tree.column('purchase_date', width=85, anchor='center')

        scrollbar = ttk.Scrollbar(self.holdings_table_frame, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')

        self.tree.tag_configure('gain', foreground='#6bcf7f')
        self.tree.tag_configure('loss', foreground='#ff6b6b')
        self.tree.tag_configure('neutral', foreground='wheat')

        self._create_holdings_context_menu()
        self.tree.bind('<Button-3>', self._on_holding_right_click)

        # ========== Portfolio Detail View ==========
        self.portfolio_detail_frame = ttk.Frame(self.table_frame)

        # Summary row
        self.detail_summary_frame = ttk.Frame(self.portfolio_detail_frame)
        self.detail_summary_frame.pack(fill='x', pady=(0, 10))

        self.detail_value_label = ttk.Label(self.detail_summary_frame, text="", font=('Segoe UI', 10, 'bold'))
        self.detail_cost_label = ttk.Label(self.detail_summary_frame, text="", font=('Segoe UI', 10, 'bold'))
        self.detail_gain_label = ttk.Label(self.detail_summary_frame, text="", font=('Segoe UI', 10, 'bold'))
        self.detail_cash_label = ttk.Label(self.detail_summary_frame, text="", font=('Segoe UI', 10, 'bold'))

        ttk.Label(self.detail_summary_frame, text="Total Value:", font=('Segoe UI', 10)).pack(side='left', padx=(0, 5))
        self.detail_value_label.pack(side='left', padx=(0, 20))
        ttk.Label(self.detail_summary_frame, text="Cost Basis:", font=('Segoe UI', 10)).pack(side='left', padx=(0, 5))
        self.detail_cost_label.pack(side='left', padx=(0, 20))
        ttk.Label(self.detail_summary_frame, text="Gain/Loss:", font=('Segoe UI', 10)).pack(side='left', padx=(0, 5))
        self.detail_gain_label.pack(side='left', padx=(0, 20))
        ttk.Label(self.detail_summary_frame, text="Cash:", font=('Segoe UI', 10)).pack(side='left', padx=(0, 5))
        self.detail_cash_label.pack(side='left')

        # Paned window for holdings and transactions
        self.detail_paned = ttk.PanedWindow(self.portfolio_detail_frame, orient='horizontal')
        self.detail_paned.pack(fill='both', expand=True, pady=(0, 10))

        # LEFT: Holdings in this portfolio
        holdings_container = ttk.LabelFrame(self.detail_paned, text="Holdings", padding=5)
        self.detail_paned.add(holdings_container, weight=1)

        self.detail_holdings_tree = ttk.Treeview(holdings_container, columns=(
            'symbol', 'name', 'shares', 'avg_cost', 'current', 'value', 'gain_loss'
        ), show='headings', height=8)

        for col, text, width, anchor in [
            ('symbol', 'Symbol', 60, 'w'),
            ('name', 'Name', 100, 'w'),
            ('shares', 'Shares', 60, 'e'),
            ('avg_cost', 'Avg Cost', 70, 'e'),
            ('current', 'Current', 70, 'e'),
            ('value', 'Value', 80, 'e'),
            ('gain_loss', 'Gain/Loss', 100, 'e')
        ]:
            self.detail_holdings_tree.heading(col, text=text)
            self.detail_holdings_tree.column(col, width=width, anchor=anchor)

        self.detail_holdings_tree.tag_configure('gain', foreground='#3fb950')
        self.detail_holdings_tree.tag_configure('loss', foreground='#f85149')

        detail_holdings_scroll = ttk.Scrollbar(holdings_container, orient='vertical',
                                                command=self.detail_holdings_tree.yview)
        self.detail_holdings_tree.configure(yscrollcommand=detail_holdings_scroll.set)
        self.detail_holdings_tree.pack(side='left', fill='both', expand=True)
        detail_holdings_scroll.pack(side='right', fill='y')

        self.detail_holdings_tree.bind('<<TreeviewSelect>>', self._on_detail_holding_select)
        self.detail_holdings_tree.bind('<Button-3>', self._on_detail_holding_right_click)

        # RIGHT: Transaction history
        self.detail_trans_container = ttk.LabelFrame(self.detail_paned, text="Transaction History", padding=5)
        self.detail_paned.add(self.detail_trans_container, weight=1)

        self.detail_trans_tree = ttk.Treeview(self.detail_trans_container, columns=(
            'date', 'type', 'shares', 'price', 'total', 'cost_basis', 'avg_cost', 'unrealized', 'notes'
        ), show='headings', height=8)

        for col, text, width, anchor in [
            ('date', 'Date', 85, 'w'),
            ('type', 'Type', 45, 'center'),
            ('shares', 'Shares', 60, 'e'),
            ('price', 'Price', 70, 'e'),
            ('total', 'Total', 80, 'e'),
            ('cost_basis', 'Cost Basis', 85, 'e'),
            ('avg_cost', 'Avg Cost', 75, 'e'),
            ('unrealized', 'Unrealized', 85, 'e'),
            ('notes', 'Notes', 100, 'w')
        ]:
            self.detail_trans_tree.heading(col, text=text)
            self.detail_trans_tree.column(col, width=width, anchor=anchor)

        self.detail_trans_tree.tag_configure('buy', foreground='#3fb950')
        self.detail_trans_tree.tag_configure('sell', foreground='#f85149')

        detail_trans_scroll = ttk.Scrollbar(self.detail_trans_container, orient='vertical',
                                             command=self.detail_trans_tree.yview)
        self.detail_trans_tree.configure(yscrollcommand=detail_trans_scroll.set)
        self.detail_trans_tree.pack(side='left', fill='both', expand=True)
        detail_trans_scroll.pack(side='right', fill='y')

        # Store holdings data for reference
        self._detail_holdings_data = []
        self._detail_holdings_df = None

        # Show table view by default
        self.holdings_table_frame.pack(fill='both', expand=True)

        # ========== Button frame (shared by both views) ==========
        btn_frame = ttk.Frame(parent)
        btn_frame.pack(fill='x', pady=(10, 0))

        tb.Button(btn_frame, text="Edit Selected", command=self._edit_selected,
                  bootstyle="warning").pack(side='left', padx=5)
        tb.Button(btn_frame, text="Sell Selected", command=self._sell_selected,
                  bootstyle="danger-outline").pack(side='left', padx=5)
        tb.Button(btn_frame, text="Delete Selected", command=self._delete_selected,
                  bootstyle="danger").pack(side='left', padx=5)
        tb.Button(btn_frame, text="Move to Portfolio...", command=self._move_to_portfolio_dialog,
                  bootstyle="info-outline").pack(side='left', padx=5)
        tb.Button(btn_frame, text="Refresh Prices", command=self._refresh_prices,
                  bootstyle="info").pack(side='right', padx=5)

    def _create_holdings_context_menu(self):
        """Create right-click context menu for holdings table"""
        self.holdings_menu = tk.Menu(self.frame, tearoff=0)
        self.holdings_menu.add_command(label="Edit", command=self._edit_selected)
        self.holdings_menu.add_command(label="Sell...", command=self._sell_selected)
        self.holdings_menu.add_command(label="Delete", command=self._delete_selected)
        self.holdings_menu.add_separator()
        self.holdings_menu.add_command(label="Move to Portfolio...", command=self._move_to_portfolio_dialog)

    def _on_holding_right_click(self, event):
        """Handle right-click on holdings table"""
        item = self.tree.identify_row(event.y)
        if item:
            self.tree.selection_set(item)
            try:
                self.holdings_menu.tk_popup(event.x_root, event.y_root)
            finally:
                self.holdings_menu.grab_release()

    def _move_to_portfolio_dialog(self):
        """Show dialog to move selected holdings to a portfolio"""
        selection = self.tree.selection()
        if not selection:
            show_warning(self.frame, "Please select holdings to move.")
            return

        portfolios = self.data_manager.get_portfolios()
        if not portfolios:
            show_warning(self.frame, "No portfolios exist. Create a portfolio first.")
            return

        dialog = tk.Toplevel(self.frame)
        dialog.withdraw()
        dialog.title("Move to Portfolio")
        dialog.transient(self.frame)
        dialog.configure(bg='#2b3e50')

        main_frame = ttk.Frame(dialog, padding=20)
        main_frame.pack(fill='both', expand=True)

        ttk.Label(main_frame, text=f"Move {len(selection)} holding(s) to:").pack(pady=(0, 10))

        portfolio_var = tk.StringVar()
        values = ["(Unassigned)"] + [p['name'] for p in portfolios]
        combo = ttk.Combobox(main_frame, textvariable=portfolio_var, values=values,
                            state='readonly', width=25)
        combo.pack(pady=(0, 20))
        combo.current(0)

        portfolio_map = {p['name']: p['id'] for p in portfolios}
        portfolio_map["(Unassigned)"] = None

        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(pady=(0, 5))

        def move():
            selected_name = portfolio_var.get()
            portfolio_id = portfolio_map.get(selected_name)
            holding_ids = [int(item.replace('holding_', '')) for item in selection]
            self.data_manager.move_holdings_to_portfolio(holding_ids, portfolio_id)
            dialog.destroy()
            self.update_display()

        tb.Button(btn_frame, text="Move", command=move, bootstyle="success").pack(side='left', padx=10)
        tb.Button(btn_frame, text="Cancel", command=dialog.destroy, bootstyle="secondary").pack(side='left', padx=10)

        center_dialog(dialog, self.frame)
        dialog.deiconify()
        dialog.grab_set()

    def _lookup_historical_price(self, symbol: str, date_str: str) -> float | None:
        """Return closing price for symbol on or before the given YYYY-MM-DD date."""
        try:
            target = datetime.strptime(date_str, '%Y-%m-%d').date()
            start = target - timedelta(days=7)
            end = target + timedelta(days=1)
            ticker = rate_limited_ticker(symbol)
            hist = ticker.history(start=str(start), end=str(end))
            if hist.empty:
                return None
            if hist.index.tz is not None:
                hist.index = hist.index.tz_localize(None)
            target_ts = pd.Timestamp(target)
            available = hist.index[hist.index <= target_ts]
            if available.empty:
                return None
            return float(hist.loc[available[-1], 'Close'])
        except Exception as e:
            self.logger.error(f"Historical price lookup failed for {symbol} on {date_str}: {e}")
            return None

    def _on_add_form_date_changed(self, event=None):
        """Auto-populate purchase price from history when date changes in the add form."""
        symbol = self.symbol_var.get().strip().upper()
        date_str = self.date_entry.entry.get().strip()
        if not symbol or not date_str:
            return
        try:
            target = datetime.strptime(date_str, '%Y-%m-%d').date()
            if target >= datetime.today().date():
                return
        except ValueError:
            return
        self.logger.debug(f"Date changed in add form: {symbol} on {date_str} — looking up historical price")
        price = self._lookup_historical_price(symbol, date_str)
        if price:
            self.logger.debug(f"Historical price for {symbol} on {date_str}: ${price:.2f}")
            self.price_var.set(f"{price:.2f}")

    def _on_add_form_symbol_changed(self, event=None):
        """Auto-populate price when symbol changes (if date is already set)."""
        # Reuse the date change handler - it checks both symbol and date
        self._on_add_form_date_changed(event)

    def _lookup_price(self):
        """Look up price for entered symbol, using purchase date history when available."""
        symbol = self.symbol_var.get().strip().upper()
        if not symbol:
            show_warning(self.frame, "Please enter a stock symbol first.")
            return

        date_str = self.date_entry.entry.get().strip()
        self.logger.debug(f"Lookup price: {symbol}, date={date_str or '(none)'}")
        try:
            if date_str:
                target = datetime.strptime(date_str, '%Y-%m-%d').date()
                if target < datetime.today().date():
                    price = self._lookup_historical_price(symbol, date_str)
                    if price:
                        self.logger.info(f"Historical price lookup: {symbol} on {date_str} = ${price:.2f}")
                        self.price_var.set(f"{price:.2f}")
                        show_info(self.frame, f"{symbol} on {date_str}: ${price:.2f} (historical)")
                        return
        except ValueError:
            pass

        try:
            ticker = rate_limited_ticker(symbol)
            info = ticker.info
            current_price = info.get('currentPrice') or info.get('regularMarketPrice')
            if current_price:
                self.logger.info(f"Current price lookup: {symbol} = ${current_price:.2f}")
                self.price_var.set(f"{current_price:.2f}")
                show_info(self.frame, f"{symbol}: ${current_price:.2f}")
            else:
                self.logger.warning(f"No price returned for {symbol}")
                show_warning(self.frame, f"Could not find price for {symbol}")
        except Exception as e:
            self.logger.error(f"Error looking up price for {symbol}: {e}")
            show_error(self.frame, f"Error looking up {symbol}: {str(e)}")

    def _add_holding(self):
        """Add a new stock holding or record a transaction"""
        tx_type = self.tx_type_var.get() if hasattr(self, 'tx_type_var') else 'BUY'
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
            price = float(price_str) if price_str else 0
        except ValueError:
            show_warning(self.frame, "Invalid price.")
            return

        # Get date
        tx_date = self.date_entry.entry.get()

        # Get portfolio
        portfolio_name = self.portfolio_var.get()
        portfolio_id = self._portfolio_map.get(portfolio_name) if hasattr(self, '_portfolio_map') else None

        if tx_type == 'SELL':
            # SELL: Find existing holding and sell from it
            holdings_df = self.data_manager.get_stock_holdings_df(portfolio_id)
            matching = holdings_df[holdings_df['symbol'] == symbol]

            if matching.empty:
                show_warning(self.frame, f"You don't own any {symbol}" +
                           (f" in {portfolio_name}" if portfolio_name != "(None)" else "") + ".")
                return

            holding = matching.iloc[0]
            if shares > holding['shares']:
                show_warning(self.frame, f"You only have {holding['shares']:.4f} shares of {symbol}.")
                return

            # Sell the shares
            success = self.data_manager.sell_stock_holding(
                holding_id=int(holding['id']),
                shares_to_sell=shares,
                price_per_share=price,
                sell_date=tx_date
            )

            if success:
                self.logger.info(f"Sold {shares}x {symbol} @ ${price:.2f}")
                self._clear_add_form()
                self.update_display()
                self.refresh_callback()
                proceeds = shares * price
                show_info(self.frame, f"Sold {shares} shares of {symbol} for ${proceeds:,.2f}")
            else:
                show_error(self.frame, "Failed to record sale.")
        else:
            # BUY: Add new holding or update existing
            # Check for existing holding in the same portfolio
            holdings_df = self.data_manager.get_stock_holdings_df(portfolio_id)
            matching = holdings_df[holdings_df['symbol'] == symbol]

            if not matching.empty:
                # Update existing holding with averaged cost
                existing = matching.iloc[0]
                new_shares = existing['shares'] + shares
                new_cost = ((existing['shares'] * existing['purchase_price']) + (shares * price)) / new_shares

                # Keep original purchase date - the new transaction date is recorded separately
                original_purchase_date = existing.get('purchase_date')

                self.data_manager.update_stock_holding(
                    holding_id=int(existing['id']),
                    symbol=symbol,
                    shares=new_shares,
                    purchase_price=new_cost,
                    purchase_date=original_purchase_date,
                    notes=notes or existing.get('notes')
                )
                # Record the transaction with its own date
                self.data_manager.add_stock_transaction(
                    holding_id=int(existing['id']),
                    symbol=symbol,
                    transaction_type='BUY',
                    shares=shares,
                    price_per_share=price,
                    transaction_date=tx_date,
                    portfolio_id=portfolio_id,
                    notes=notes
                )
                self.logger.info(f"Added {shares}x {symbol} @ ${price:.2f} to existing holding")
            else:
                # Create new holding
                holding_id = self.data_manager.add_stock_holding(
                    symbol=symbol,
                    shares=shares,
                    purchase_price=price,
                    purchase_date=tx_date,
                    notes=notes,
                    portfolio_id=portfolio_id
                )
                if holding_id:
                    # Record the transaction
                    self.data_manager.add_stock_transaction(
                        holding_id=holding_id,
                        symbol=symbol,
                        transaction_type='BUY',
                        shares=shares,
                        price_per_share=price,
                        transaction_date=tx_date,
                        portfolio_id=portfolio_id,
                        notes=notes
                    )
                    self.logger.info(f"Created new holding: {shares}x {symbol} @ ${price:.2f}")

            self._clear_add_form()
            self.update_display()
            self.refresh_callback()
            show_info(self.frame, f"Bought {shares} shares of {symbol} at ${price:.2f}")

    def _clear_add_form(self):
        """Clear the add holding form"""
        self.symbol_var.set("")
        self.shares_var.set("")
        self.price_var.set("")
        self.notes_var.set("")

    def _get_selected_holding(self):
        """Get the selected holding from either the regular tree or detail view"""
        # Check if we're in portfolio detail view
        if self.selected_portfolio_id is not None and self.selected_portfolio_id != -1:
            # Try detail holdings tree
            selection = self.detail_holdings_tree.selection()
            if selection:
                item_id = selection[0]
                holding_id = int(item_id.replace('dh_', ''))
                return self.data_manager.get_stock_holding(holding_id)

        # Otherwise try regular tree
        selection = self.tree.selection()
        if selection:
            item_id = selection[0]
            holding_id = int(item_id.replace('holding_', ''))
            return self.data_manager.get_stock_holding(holding_id)

        return None

    def _on_detail_holding_right_click(self, event):
        """Handle right-click on detail holdings tree"""
        item = self.detail_holdings_tree.identify_row(event.y)
        if item:
            self.detail_holdings_tree.selection_set(item)
            try:
                self.holdings_menu.tk_popup(event.x_root, event.y_root)
            finally:
                self.holdings_menu.grab_release()

    def _edit_selected(self):
        """Edit the selected holding"""
        holding = self._get_selected_holding()
        if not holding:
            show_warning(self.frame, "Please select a holding to edit.")
            return

        self._show_edit_dialog(holding)

    def _show_edit_dialog(self, holding):
        """Show dialog to edit a holding"""
        dialog = tk.Toplevel(self.frame)
        dialog.withdraw()
        dialog.title(f"Edit {holding['symbol']} Holding")
        dialog.transient(self.frame)
        dialog.configure(bg='#2b3e50')

        main_frame = ttk.Frame(dialog, padding=20)
        main_frame.pack(fill='both', expand=True)

        ttk.Label(main_frame, text="Symbol:").grid(row=0, column=0, padx=5, pady=8, sticky='e')
        ttk.Label(main_frame, text=holding['symbol'],
                  font=get_scaled_font('Segoe UI', FontSizes.MEDIUM, 'bold')).grid(
                  row=0, column=1, padx=5, pady=8, sticky='w')

        ttk.Label(main_frame, text="Shares:").grid(row=1, column=0, padx=5, pady=8, sticky='e')
        shares_var = tk.StringVar(value=str(holding['shares']))
        ttk.Entry(main_frame, textvariable=shares_var, width=18).grid(row=1, column=1, padx=5, pady=8, sticky='w')

        ttk.Label(main_frame, text="Avg Cost:").grid(row=2, column=0, padx=5, pady=8, sticky='e')
        price_var = tk.StringVar(value=str(holding['purchase_price']))
        price_row = ttk.Frame(main_frame)
        price_row.grid(row=2, column=1, padx=5, pady=8, sticky='w')
        ttk.Entry(price_row, textvariable=price_var, width=14).pack(side='left')

        ttk.Label(main_frame, text="Purchase Date:").grid(row=3, column=0, padx=5, pady=8, sticky='e')
        date_entry = DateEntry(main_frame, width=15, dateformat='%Y-%m-%d')
        if holding.get('purchase_date'):
            try:
                date_entry.entry.delete(0, 'end')
                date_entry.entry.insert(0, holding['purchase_date'])
            except Exception:
                pass
        date_entry.grid(row=3, column=1, padx=5, pady=8, sticky='w')

        def _fill_historical_price(event=None):
            date_str = date_entry.entry.get().strip()
            if not date_str:
                return
            try:
                target = datetime.strptime(date_str, '%Y-%m-%d').date()
                if target >= datetime.today().date():
                    return
            except ValueError:
                return
            price = self._lookup_historical_price(holding['symbol'], date_str)
            if price:
                price_var.set(f"{price:.2f}")

        date_entry.bind('<<DateEntrySelected>>', _fill_historical_price)
        date_entry.entry.bind('<FocusOut>', _fill_historical_price)
        bind_date_autoformat(date_entry.entry)
        tb.Button(price_row, text="↺", command=_fill_historical_price,
                  bootstyle="info-outline", width=3).pack(side='left', padx=(4, 0))

        ttk.Label(main_frame, text="Notes:").grid(row=4, column=0, padx=5, pady=8, sticky='e')
        notes_var = tk.StringVar(value=holding.get('notes', '') or '')
        ttk.Entry(main_frame, textvariable=notes_var, width=28).grid(row=4, column=1, padx=5, pady=8, sticky='w')

        btn_frame = ttk.Frame(main_frame)
        btn_frame.grid(row=5, column=0, columnspan=2, pady=12)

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

        center_dialog(dialog, self.frame)
        dialog.deiconify()
        dialog.grab_set()

    def _sell_selected(self):
        """Sell shares from the selected holding"""
        holding = self._get_selected_holding()
        if not holding:
            show_warning(self.frame, "Please select a holding to sell.")
            return
        self._show_sell_dialog(holding)

    def _show_sell_dialog(self, holding):
        """Show dialog to sell shares from a holding"""
        dialog = tk.Toplevel(self.frame)
        dialog.withdraw()
        dialog.title(f"Sell {holding['symbol']}")
        dialog.transient(self.frame)
        dialog.configure(bg='#2b3e50')

        main_frame = ttk.Frame(dialog, padding=20)
        main_frame.pack(fill='both', expand=True)

        # Symbol
        ttk.Label(main_frame, text="Symbol:").grid(row=0, column=0, padx=5, pady=8, sticky='e')
        ttk.Label(main_frame, text=holding['symbol'],
                  font=get_scaled_font('Segoe UI', FontSizes.MEDIUM, 'bold')).grid(
                  row=0, column=1, padx=5, pady=8, sticky='w')

        # Shares owned
        ttk.Label(main_frame, text="Shares Owned:").grid(row=1, column=0, padx=5, pady=8, sticky='e')
        ttk.Label(main_frame, text=f"{holding['shares']:,.4f}").grid(
                  row=1, column=1, padx=5, pady=8, sticky='w')

        # Shares to sell
        ttk.Label(main_frame, text="Shares to Sell:").grid(row=2, column=0, padx=5, pady=8, sticky='e')
        sell_shares_var = tk.StringVar(value=str(holding['shares']))
        sell_shares_entry = ttk.Entry(main_frame, textvariable=sell_shares_var, width=15)
        sell_shares_entry.grid(row=2, column=1, padx=5, pady=8, sticky='w')

        # Sell price
        ttk.Label(main_frame, text="Sell Price / Share:").grid(row=3, column=0, padx=5, pady=8, sticky='e')
        current_price = self._get_current_price(holding['symbol'])
        sell_price_var = tk.StringVar(value=f"{current_price:.2f}" if current_price else "")
        sell_price_entry = ttk.Entry(main_frame, textvariable=sell_price_var, width=15)
        sell_price_entry.grid(row=3, column=1, padx=5, pady=8, sticky='w')

        # Sell date
        ttk.Label(main_frame, text="Sell Date:").grid(row=4, column=0, padx=5, pady=8, sticky='e')
        sell_date_entry = DateEntry(main_frame, width=15, dateformat='%Y-%m-%d')
        sell_date_entry.grid(row=4, column=1, padx=5, pady=8, sticky='w')
        bind_date_autoformat(sell_date_entry.entry)

        # Portfolio cash note
        portfolio_id = holding.get('portfolio_id')
        if portfolio_id:
            cash = self.data_manager.get_portfolio_cash(portfolio_id)
            portfolio = self.data_manager.get_portfolio(portfolio_id)
            pname = portfolio['name'] if portfolio else "portfolio"
            note_text = f"Proceeds added to '{pname}' cash (current: ${cash:,.2f})"
        else:
            note_text = "Proceeds will not be tracked (no portfolio assigned)"
        ttk.Label(main_frame, text=note_text, foreground='gray',
                  font=get_scaled_font('Segoe UI', FontSizes.TINY),
                  wraplength=300).grid(row=5, column=0, columnspan=2, pady=(4, 0))

        btn_frame = ttk.Frame(main_frame)
        btn_frame.grid(row=6, column=0, columnspan=2, pady=15)

        def confirm_sell():
            try:
                shares_to_sell = float(sell_shares_var.get())
                price = float(sell_price_var.get())
            except ValueError:
                show_warning(dialog, "Invalid shares or price value.")
                return
            if shares_to_sell <= 0:
                show_warning(dialog, "Shares to sell must be greater than 0.")
                return
            if shares_to_sell > holding['shares'] + 1e-9:
                show_warning(dialog, f"Cannot sell more than {holding['shares']:,.4f} shares.")
                return
            sell_date = sell_date_entry.entry.get()
            ok = self.data_manager.sell_stock_holding(
                holding_id=holding['id'],
                shares_to_sell=shares_to_sell,
                price_per_share=price,
                sell_date=sell_date
            )
            if ok:
                proceeds = shares_to_sell * price
                dialog.destroy()
                self.update_display()
                self.refresh_callback()
                show_info(self.frame,
                          f"Sold {shares_to_sell:,.4f} shares of {holding['symbol']} "
                          f"for ${proceeds:,.2f}.")
            else:
                show_error(dialog, "Failed to record sell transaction.")

        tb.Button(btn_frame, text="Sell", command=confirm_sell, bootstyle="danger").pack(side='left', padx=10)
        tb.Button(btn_frame, text="Cancel", command=dialog.destroy, bootstyle="secondary").pack(side='left', padx=10)

        center_dialog(dialog, self.frame)
        dialog.deiconify()
        dialog.grab_set()

    def _delete_selected(self):
        """Delete the selected holding"""
        holding = self._get_selected_holding()
        if not holding:
            show_warning(self.frame, "Please select a holding to delete.")
            return

        symbol = holding['symbol']
        holding_id = holding['id']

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
            ticker = rate_limited_ticker(symbol)
            info = ticker.info
            price = info.get('currentPrice') or info.get('regularMarketPrice') or 0
            self.price_cache[symbol] = price
            return price
        except Exception as e:
            self.logger.error(f"Error getting price for {symbol}: {e}")
            return 0

    def update_display(self):
        """Refresh all displays"""
        self.logger.debug("Entered")
        self._ensure_ui_created()

        # Update portfolio dropdown
        self._update_portfolio_combo()

        # Update portfolio cards
        self._update_portfolio_cards()

        # Update holdings table
        self._update_holdings_table()

    def _update_holdings_table(self):
        """Refresh the holdings table based on selected portfolio"""
        # Update table frame title
        if self.selected_portfolio_id is None:
            title = "All Stock Holdings"
        elif self.selected_portfolio_id == -1:
            title = "Unassigned Holdings"
        else:
            portfolio = self.data_manager.get_portfolio(self.selected_portfolio_id)
            title = f"Holdings - {portfolio['name']}" if portfolio else "Holdings"
        self.table_frame.config(text=title)

        # Clear existing items
        for item in self.tree.get_children():
            self.tree.delete(item)

        # Get holdings based on filter
        if self.selected_portfolio_id is None:
            holdings_df = self.data_manager.get_stock_holdings_df()
        elif self.selected_portfolio_id == -1:
            holdings_df = self.data_manager.get_portfolio_holdings(None)
        else:
            holdings_df = self.data_manager.get_portfolio_holdings(self.selected_portfolio_id)

        if holdings_df.empty:
            return

        # Build symbol-to-name mapping (late import to avoid circular)
        from tabs import get_stock_data
        symbol_to_name = {s[0]: s[1] for s in get_stock_data()}

        # Populate table
        for _, row in holdings_df.iterrows():
            symbol = row['symbol']
            shares = row['shares']
            purchase_price = row['purchase_price']
            purchase_date = row.get('purchase_date', '')
            portfolio_name = row.get('portfolio_name', '') or '(Unassigned)'
            stock_name = symbol_to_name.get(symbol, '')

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
                stock_name,
                f"{shares:,.4f}".rstrip('0').rstrip('.'),
                f"${purchase_price:,.2f}",
                f"${cost_basis:,.2f}",
                f"${current_price:,.2f}",
                f"${total_value:,.2f}",
                gain_loss_str,
                portfolio_name,
                purchase_date or ''
            ), tags=(tag,))

    def _on_detail_holding_select(self, event):
        """Show transaction history for selected holding in detail section"""
        selection = self.detail_holdings_tree.selection()
        if not selection:
            return

        # Clear transaction tree
        for item in self.detail_trans_tree.get_children():
            self.detail_trans_tree.delete(item)

        holding_id = int(selection[0].replace('dh_', ''))
        holding = next((h for h in self._detail_holdings_data if h['id'] == holding_id), None)
        if not holding:
            return

        symbol = holding['symbol']
        portfolio_id = self.selected_portfolio_id
        self.detail_trans_container.config(text=f"Transaction History - {symbol}")

        # Get transactions for this symbol in this portfolio
        transactions_df = self.data_manager.get_stock_transactions(
            symbol=symbol, portfolio_id=portfolio_id)

        # Get current price for unrealized calculation
        current_price = holding.get('current_price', 0)

        if transactions_df.empty:
            # No explicit transactions - show the original purchase as a BUY
            purchase_date = 'N/A'
            if self._detail_holdings_df is not None and holding_id in self._detail_holdings_df['id'].values:
                row = self._detail_holdings_df[self._detail_holdings_df['id'] == holding_id].iloc[0]
                purchase_date = row.get('purchase_date', 'N/A')

            cost_basis = holding['cost_basis']
            avg_cost = holding['avg_cost']
            unrealized = (holding['shares'] * current_price) - cost_basis if current_price > 0 else 0

            self.detail_trans_tree.insert('', 'end', values=(
                purchase_date,
                'BUY',
                f"{holding['shares']:,.4f}".rstrip('0').rstrip('.'),
                f"${avg_cost:,.2f}",
                f"${cost_basis:,.2f}",
                f"${cost_basis:,.2f}",
                f"${avg_cost:,.2f}",
                f"${unrealized:,.2f}",
                '(Initial purchase)'
            ), tags=('buy',))
        else:
            # Calculate running totals for each transaction
            running_shares = 0.0
            running_cost = 0.0

            for _, tx in transactions_df.iterrows():
                tx_type = str(tx.get('transaction_type', 'BUY')).upper()
                shares = tx['shares']
                price = tx['price_per_share']
                total = shares * price
                tag = 'buy' if tx_type == 'BUY' else 'sell'

                # Update running totals
                if tx_type == 'BUY':
                    running_shares += shares
                    running_cost += total
                else:  # SELL
                    if running_shares > 0:
                        # Reduce cost basis proportionally
                        avg_at_sale = running_cost / running_shares
                        running_cost -= shares * avg_at_sale
                    running_shares -= shares

                # Calculate current values after this transaction
                cost_basis = running_cost
                avg_cost = running_cost / running_shares if running_shares > 0 else 0
                unrealized = (running_shares * current_price) - cost_basis if current_price > 0 and running_shares > 0 else 0

                self.detail_trans_tree.insert('', 'end', values=(
                    tx.get('transaction_date', ''),
                    tx_type,
                    f"{shares:,.4f}".rstrip('0').rstrip('.'),
                    f"${price:,.2f}",
                    f"${total:,.2f}",
                    f"${cost_basis:,.2f}",
                    f"${avg_cost:,.2f}",
                    f"${unrealized:,.2f}",
                    tx.get('notes', '') or ''
                ), tags=(tag,))

        # Calculate cost basis summary
        total_bought = 0.0
        total_bought_cost = 0.0
        total_sold = 0.0
        total_sold_proceeds = 0.0

        if not transactions_df.empty:
            for _, tx in transactions_df.iterrows():
                tx_type = str(tx.get('transaction_type', 'BUY')).upper()
                if tx_type == 'BUY':
                    total_bought += tx['shares']
                    total_bought_cost += tx['shares'] * tx['price_per_share']
                else:
                    total_sold += tx['shares']
                    total_sold_proceeds += tx['shares'] * tx['price_per_share']
        else:
            total_bought = holding['shares']
            total_bought_cost = holding['cost_basis']

        current_shares = holding['shares']
        current_value = holding['value']
        avg_cost = total_bought_cost / total_bought if total_bought > 0 else 0
        unrealized_gain = current_value - (current_shares * avg_cost)
        realized_gain = total_sold_proceeds - (total_sold * avg_cost) if total_sold > 0 else 0

    def _update_portfolio_detail(self):
        """Update the holdings section - show table or portfolio detail view"""
        portfolio_id = self.selected_portfolio_id

        # Show regular table for "All Holdings" or "Unassigned"
        if portfolio_id is None or portfolio_id == -1:
            self.portfolio_detail_frame.pack_forget()
            self.holdings_table_frame.pack(fill='both', expand=True)
            return

        portfolio = self.data_manager.get_portfolio(portfolio_id)
        if not portfolio:
            self.portfolio_detail_frame.pack_forget()
            self.holdings_table_frame.pack(fill='both', expand=True)
            return

        # Show portfolio detail view
        self.holdings_table_frame.pack_forget()
        self.portfolio_detail_frame.pack(fill='both', expand=True)
        self.table_frame.config(text=f"Portfolio: {portfolio['name']}")

        # Get holdings and calculate totals
        holdings_df = self.data_manager.get_portfolio_holdings(portfolio_id)
        self._detail_holdings_df = holdings_df
        total_value = 0.0
        total_cost_basis = 0.0

        self._detail_holdings_data = []
        from tabs import get_stock_data
        symbol_to_name = {s[0]: s[1] for s in get_stock_data()}

        for _, row in holdings_df.iterrows():
            symbol = row['symbol']
            shares = row['shares']
            purchase_price = row['purchase_price']
            current_price = self._get_current_price(symbol)
            value = shares * current_price
            cost = shares * purchase_price
            total_value += value
            total_cost_basis += cost
            self._detail_holdings_data.append({
                'id': row['id'],
                'symbol': symbol,
                'name': symbol_to_name.get(symbol, ''),
                'shares': shares,
                'avg_cost': purchase_price,
                'current_price': current_price,
                'value': value,
                'cost_basis': cost,
                'gain_loss': value - cost,
                'gain_loss_pct': ((value - cost) / cost * 100) if cost > 0 else 0
            })

        cash_balance = self.data_manager.get_portfolio_cash(portfolio_id)
        total_gain = total_value - total_cost_basis
        total_gain_pct = (total_gain / total_cost_basis * 100) if total_cost_basis > 0 else 0

        # Update summary labels
        self.detail_value_label.config(text=f"${total_value:,.2f}")
        self.detail_cost_label.config(text=f"${total_cost_basis:,.2f}")
        self.detail_gain_label.config(text=f"${total_gain:+,.2f} ({total_gain_pct:+.1f}%)")
        self.detail_gain_label.config(foreground='#3fb950' if total_gain >= 0 else '#f85149')
        self.detail_cash_label.config(text=f"${cash_balance:,.2f}")

        # Update holdings tree
        for item in self.detail_holdings_tree.get_children():
            self.detail_holdings_tree.delete(item)

        for h in self._detail_holdings_data:
            tag = 'gain' if h['gain_loss'] >= 0 else 'loss'
            gain_str = f"${h['gain_loss']:+,.2f} ({h['gain_loss_pct']:+.1f}%)"
            self.detail_holdings_tree.insert('', 'end', iid=f"dh_{h['id']}", values=(
                h['symbol'],
                h['name'],
                f"{h['shares']:,.4f}".rstrip('0').rstrip('.'),
                f"${h['avg_cost']:,.2f}",
                f"${h['current_price']:,.2f}",
                f"${h['value']:,.2f}",
                gain_str
            ), tags=(tag,))

        # Update symbol combo for add form
        self.detail_symbol_combo['values'] = [h['symbol'] for h in self._detail_holdings_data] + ['[New Symbol]']

        # Clear transaction tree and reset label
        for item in self.detail_trans_tree.get_children():
            self.detail_trans_tree.delete(item)
        self.detail_trans_container.config(text="Transaction History")
