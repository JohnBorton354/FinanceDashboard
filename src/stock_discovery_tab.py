"""
Stock Discovery Tab
Allows users to search for stocks, view price history, and add to holdings.
"""

import tkinter as tk
from tkinter import ttk
import ttkbootstrap as tb
from ttkbootstrap.widgets import DateEntry
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import pandas as pd
from datetime import datetime
from typing import Callable
import yfinance as yf

from Logger import Logger
from utils import show_info, show_warning, show_error


# Popular stocks for quick browsing
POPULAR_STOCKS = [
    ('AAPL', 'Apple Inc.'),
    ('MSFT', 'Microsoft Corporation'),
    ('GOOGL', 'Alphabet Inc.'),
    ('AMZN', 'Amazon.com Inc.'),
    ('NVDA', 'NVIDIA Corporation'),
    ('META', 'Meta Platforms Inc.'),
    ('TSLA', 'Tesla Inc.'),
    ('BRK-B', 'Berkshire Hathaway'),
    ('JPM', 'JPMorgan Chase'),
    ('V', 'Visa Inc.'),
    ('JNJ', 'Johnson & Johnson'),
    ('WMT', 'Walmart Inc.'),
    ('PG', 'Procter & Gamble'),
    ('MA', 'Mastercard Inc.'),
    ('HD', 'Home Depot Inc.'),
    ('DIS', 'Walt Disney Co.'),
    ('NFLX', 'Netflix Inc.'),
    ('PYPL', 'PayPal Holdings'),
    ('INTC', 'Intel Corporation'),
    ('AMD', 'Advanced Micro Devices'),
    ('CRM', 'Salesforce Inc.'),
    ('CSCO', 'Cisco Systems'),
    ('PEP', 'PepsiCo Inc.'),
    ('KO', 'Coca-Cola Co.'),
    ('MRK', 'Merck & Co.'),
    ('VZ', 'Verizon Communications'),
    ('T', 'AT&T Inc.'),
    ('BA', 'Boeing Co.'),
    ('NKE', 'Nike Inc.'),
    ('SBUX', 'Starbucks Corp.'),
    ('SPY', 'S&P 500 ETF'),
    ('QQQ', 'Nasdaq 100 ETF'),
    ('VOO', 'Vanguard S&P 500 ETF'),
    ('VTI', 'Vanguard Total Stock Market ETF'),
    ('IWM', 'iShares Russell 2000 ETF'),
]


class StockDiscoveryTab:
    """Tab for discovering and researching stocks"""

    def __init__(self, notebook, data_manager, refresh_callback: Callable):
        self.notebook = notebook
        self.data_manager = data_manager
        self.refresh_callback = refresh_callback
        self.logger = Logger.get_instance()
        self.logger.debug("Entered")

        # Create main frame
        self.frame = ttk.Frame(notebook)
        self.notebook.add(self.frame, text="Discovery")

        # Cache
        self.info_cache = {}
        self.history_cache = {}

        # Selected stock
        self.selected_symbol = None

        # Period for chart
        self.period_var = tk.StringVar(value="3mo")

        # Create UI
        self._create_layout()

    def _create_layout(self):
        """Create the tab layout"""
        # Main container
        main_frame = ttk.Frame(self.frame, padding=10)
        main_frame.pack(fill='both', expand=True)

        # Left panel - Stock list
        left_panel = ttk.Frame(main_frame, width=300)
        left_panel.pack(side='left', fill='y', padx=(0, 10))
        left_panel.pack_propagate(False)

        self._create_search_section(left_panel)
        self._create_stock_list(left_panel)

        # Right panel - Stock details and chart
        right_panel = ttk.Frame(main_frame)
        right_panel.pack(side='left', fill='both', expand=True)

        self._create_details_section(right_panel)
        self._create_chart_section(right_panel)

    def _create_search_section(self, parent):
        """Create search input"""
        search_frame = ttk.LabelFrame(parent, text="Search Stock", padding=10)
        search_frame.pack(fill='x', pady=(0, 10))

        # Search entry
        self.search_var = tk.StringVar()
        self.search_var.trace('w', self._on_search_change)

        search_entry = ttk.Entry(search_frame, textvariable=self.search_var, width=25)
        search_entry.pack(side='left', fill='x', expand=True, padx=(0, 5))

        search_btn = tb.Button(search_frame, text="Search", command=self._search_stock,
                               bootstyle="info")
        search_btn.pack(side='right')

        # Bind Enter key
        search_entry.bind('<Return>', lambda e: self._search_stock())

    def _create_stock_list(self, parent):
        """Create list of popular stocks"""
        list_frame = ttk.LabelFrame(parent, text="Popular Stocks", padding=5)
        list_frame.pack(fill='both', expand=True)

        # Treeview
        columns = ('symbol', 'name')
        self.stock_list = ttk.Treeview(list_frame, columns=columns, show='headings', height=20)

        self.stock_list.heading('symbol', text='Symbol')
        self.stock_list.heading('name', text='Company')
        self.stock_list.column('symbol', width=60, anchor='center')
        self.stock_list.column('name', width=180, anchor='w')

        # Scrollbar
        scrollbar = ttk.Scrollbar(list_frame, orient='vertical', command=self.stock_list.yview)
        self.stock_list.configure(yscrollcommand=scrollbar.set)

        self.stock_list.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')

        # Populate with popular stocks
        for symbol, name in POPULAR_STOCKS:
            self.stock_list.insert('', 'end', iid=symbol, values=(symbol, name))

        # Bind selection
        self.stock_list.bind('<<TreeviewSelect>>', self._on_stock_select)

    def _create_details_section(self, parent):
        """Create stock details display"""
        details_frame = ttk.LabelFrame(parent, text="Stock Details", padding=10)
        details_frame.pack(fill='x', pady=(0, 10))

        # Info grid
        info_frame = ttk.Frame(details_frame)
        info_frame.pack(fill='x')

        # Row 1
        ttk.Label(info_frame, text="Symbol:", font=('Segoe UI', 10, 'bold')).grid(
            row=0, column=0, padx=5, pady=3, sticky='e')
        self.symbol_label = ttk.Label(info_frame, text="-", font=('Segoe UI', 12, 'bold'),
                                      foreground='#4a90e2')
        self.symbol_label.grid(row=0, column=1, padx=5, pady=3, sticky='w')

        ttk.Label(info_frame, text="Price:", font=('Segoe UI', 10, 'bold')).grid(
            row=0, column=2, padx=5, pady=3, sticky='e')
        self.price_label = ttk.Label(info_frame, text="-", font=('Segoe UI', 12, 'bold'),
                                     foreground='#6bcf7f')
        self.price_label.grid(row=0, column=3, padx=5, pady=3, sticky='w')

        ttk.Label(info_frame, text="Change:", font=('Segoe UI', 10, 'bold')).grid(
            row=0, column=4, padx=5, pady=3, sticky='e')
        self.change_label = ttk.Label(info_frame, text="-", font=('Segoe UI', 12, 'bold'))
        self.change_label.grid(row=0, column=5, padx=5, pady=3, sticky='w')

        # Row 2
        ttk.Label(info_frame, text="Name:").grid(row=1, column=0, padx=5, pady=3, sticky='e')
        self.name_label = ttk.Label(info_frame, text="-", wraplength=200)
        self.name_label.grid(row=1, column=1, columnspan=2, padx=5, pady=3, sticky='w')

        ttk.Label(info_frame, text="Market Cap:").grid(row=1, column=3, padx=5, pady=3, sticky='e')
        self.mcap_label = ttk.Label(info_frame, text="-")
        self.mcap_label.grid(row=1, column=4, columnspan=2, padx=5, pady=3, sticky='w')

        # Row 3
        ttk.Label(info_frame, text="52W High:").grid(row=2, column=0, padx=5, pady=3, sticky='e')
        self.high_label = ttk.Label(info_frame, text="-")
        self.high_label.grid(row=2, column=1, padx=5, pady=3, sticky='w')

        ttk.Label(info_frame, text="52W Low:").grid(row=2, column=2, padx=5, pady=3, sticky='e')
        self.low_label = ttk.Label(info_frame, text="-")
        self.low_label.grid(row=2, column=3, padx=5, pady=3, sticky='w')

        ttk.Label(info_frame, text="Volume:").grid(row=2, column=4, padx=5, pady=3, sticky='e')
        self.volume_label = ttk.Label(info_frame, text="-")
        self.volume_label.grid(row=2, column=5, padx=5, pady=3, sticky='w')

        # Add to holdings button
        btn_frame = ttk.Frame(details_frame)
        btn_frame.pack(fill='x', pady=(10, 0))

        self.add_btn = tb.Button(btn_frame, text="Add to Holdings", command=self._add_to_holdings,
                                 bootstyle="success", state='disabled')
        self.add_btn.pack(side='left')

        # Period selector
        ttk.Label(btn_frame, text="Chart Period:").pack(side='left', padx=(20, 5))
        periods = [("1M", "1mo"), ("3M", "3mo"), ("6M", "6mo"), ("1Y", "1y"), ("5Y", "5y")]
        for label, value in periods:
            ttk.Radiobutton(btn_frame, text=label, variable=self.period_var, value=value,
                           command=self._update_chart).pack(side='left', padx=3)

    def _create_chart_section(self, parent):
        """Create price chart"""
        chart_frame = ttk.LabelFrame(parent, text="Price History", padding=5)
        chart_frame.pack(fill='both', expand=True)

        self.fig, self.ax = plt.subplots(figsize=(10, 5))
        self.fig.patch.set_facecolor("#1e1e1e")
        self.ax.set_facecolor("#1e1e1e")

        self.canvas = FigureCanvasTkAgg(self.fig, chart_frame)
        self.canvas.get_tk_widget().pack(fill='both', expand=True)

        # Initial empty state
        self._show_empty_chart("Select a stock to view price history")

    def _on_search_change(self, *args):
        """Filter stock list based on search input"""
        search_term = self.search_var.get().upper()

        # Clear and repopulate
        for item in self.stock_list.get_children():
            self.stock_list.delete(item)

        for symbol, name in POPULAR_STOCKS:
            if search_term in symbol or search_term in name.upper():
                self.stock_list.insert('', 'end', iid=symbol, values=(symbol, name))

    def _search_stock(self):
        """Search for a specific stock symbol"""
        symbol = self.search_var.get().strip().upper()
        if not symbol:
            return

        # Try to load the stock
        self._load_stock_details(symbol)

    def _on_stock_select(self, event):
        """Handle stock selection from list"""
        selection = self.stock_list.selection()
        if selection:
            symbol = selection[0]
            self._load_stock_details(symbol)

    def _load_stock_details(self, symbol: str):
        """Load and display details for a stock"""
        self.selected_symbol = symbol

        try:
            # Get stock info
            if symbol in self.info_cache:
                info = self.info_cache[symbol]
            else:
                ticker = yf.Ticker(symbol)
                info = ticker.info
                self.info_cache[symbol] = info

            # Update labels
            self.symbol_label.config(text=symbol)

            current_price = info.get('currentPrice') or info.get('regularMarketPrice') or 0
            self.price_label.config(text=f"${current_price:,.2f}")

            prev_close = info.get('previousClose') or info.get('regularMarketPreviousClose') or current_price
            change = current_price - prev_close
            change_pct = (change / prev_close * 100) if prev_close else 0

            if change >= 0:
                self.change_label.config(text=f"+${change:.2f} (+{change_pct:.2f}%)",
                                        foreground='#6bcf7f')
            else:
                self.change_label.config(text=f"-${abs(change):.2f} ({change_pct:.2f}%)",
                                        foreground='#ff6b6b')

            self.name_label.config(text=info.get('longName') or info.get('shortName') or symbol)

            market_cap = info.get('marketCap') or 0
            if market_cap >= 1e12:
                mcap_str = f"${market_cap/1e12:.2f}T"
            elif market_cap >= 1e9:
                mcap_str = f"${market_cap/1e9:.2f}B"
            elif market_cap >= 1e6:
                mcap_str = f"${market_cap/1e6:.2f}M"
            else:
                mcap_str = f"${market_cap:,.0f}"
            self.mcap_label.config(text=mcap_str)

            self.high_label.config(text=f"${info.get('fiftyTwoWeekHigh', 0):,.2f}")
            self.low_label.config(text=f"${info.get('fiftyTwoWeekLow', 0):,.2f}")

            volume = info.get('volume') or info.get('regularMarketVolume') or 0
            if volume >= 1e6:
                vol_str = f"{volume/1e6:.2f}M"
            elif volume >= 1e3:
                vol_str = f"{volume/1e3:.1f}K"
            else:
                vol_str = f"{volume:,.0f}"
            self.volume_label.config(text=vol_str)

            # Enable add button
            self.add_btn.config(state='normal')

            # Update chart
            self._update_chart()

        except Exception as e:
            self.logger.error(f"Error loading stock {symbol}: {e}")
            show_error(self.frame, f"Could not load data for {symbol}")

    def _update_chart(self):
        """Update the price chart"""
        if not self.selected_symbol:
            return

        symbol = self.selected_symbol
        period = self.period_var.get()
        cache_key = f"{symbol}_{period}"

        try:
            # Get historical data
            if cache_key in self.history_cache:
                hist = self.history_cache[cache_key]
            else:
                ticker = yf.Ticker(symbol)
                hist = ticker.history(period=period)
                self.history_cache[cache_key] = hist

            if hist.empty:
                self._show_empty_chart("No historical data available")
                return

            # Clear and plot
            self.ax.clear()
            self.ax.set_facecolor("#1e1e1e")

            # Determine color based on overall trend
            start_price = hist['Close'].iloc[0]
            end_price = hist['Close'].iloc[-1]
            color = '#6bcf7f' if end_price >= start_price else '#ff6b6b'

            # Plot
            self.ax.fill_between(hist.index, hist['Close'], alpha=0.3, color=color)
            self.ax.plot(hist.index, hist['Close'], linewidth=2, color=color)

            # Styling
            self.ax.set_xlabel("Date", fontsize=10, color='wheat')
            self.ax.set_ylabel("Price ($)", fontsize=10, color='wheat')
            self.ax.tick_params(colors='wheat', labelsize=9)
            for spine in self.ax.spines.values():
                spine.set_color('wheat')

            # Add current price line
            self.ax.axhline(y=end_price, color='#ffd93d', linestyle='--', linewidth=1, alpha=0.7)
            self.ax.text(hist.index[-1], end_price, f' ${end_price:.2f}',
                        color='#ffd93d', fontsize=9, va='center')

            # Format y-axis
            self.ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'${x:,.2f}'))

            self.fig.autofmt_xdate()
            self.fig.tight_layout()
            self.canvas.draw()

        except Exception as e:
            self.logger.error(f"Error updating chart for {symbol}: {e}")
            self._show_empty_chart("Error loading chart data")

    def _show_empty_chart(self, message: str):
        """Show empty state for chart"""
        self.ax.clear()
        self.ax.set_facecolor("#1e1e1e")
        self.ax.text(0.5, 0.5, message, ha='center', va='center',
                    color='wheat', fontsize=12, transform=self.ax.transAxes)
        self.ax.set_xticks([])
        self.ax.set_yticks([])
        for spine in self.ax.spines.values():
            spine.set_visible(False)
        self.canvas.draw()

    def _add_to_holdings(self):
        """Add selected stock to holdings"""
        if not self.selected_symbol:
            return

        symbol = self.selected_symbol
        info = self.info_cache.get(symbol, {})
        current_price = info.get('currentPrice') or info.get('regularMarketPrice') or 0

        # Show dialog to enter shares
        self._show_add_dialog(symbol, current_price)

    def _show_add_dialog(self, symbol: str, current_price: float):
        """Show dialog to add holding"""
        from utils import center_dialog

        dialog = tk.Toplevel(self.frame)
        dialog.withdraw()
        dialog.title(f"Add {symbol} to Holdings")
        dialog.geometry("380x320")
        dialog.transient(self.frame)
        dialog.configure(bg='#2b3e50')
        center_dialog(dialog, self.frame)
        dialog.deiconify()
        dialog.grab_set()

        main_frame = ttk.Frame(dialog, padding=20)
        main_frame.pack(fill='both', expand=True)

        # Symbol display
        ttk.Label(main_frame, text=f"Adding: {symbol}", font=('Segoe UI', 14, 'bold'),
                 foreground='#4a90e2').pack(pady=(0, 15))

        # Current price
        ttk.Label(main_frame, text=f"Current Price: ${current_price:.2f}").pack()

        # Shares input
        shares_frame = ttk.Frame(main_frame)
        shares_frame.pack(pady=10)

        ttk.Label(shares_frame, text="Number of Shares:").pack(side='left', padx=(0, 10))
        shares_var = tk.StringVar(value="1")
        shares_entry = ttk.Entry(shares_frame, textvariable=shares_var, width=15)
        shares_entry.pack(side='left')

        # Purchase price input
        price_frame = ttk.Frame(main_frame)
        price_frame.pack(pady=5)

        ttk.Label(price_frame, text="Purchase Price:").pack(side='left', padx=(0, 10))
        price_var = tk.StringVar(value=f"{current_price:.2f}")
        price_entry = ttk.Entry(price_frame, textvariable=price_var, width=15)
        price_entry.pack(side='left')

        # Purchase date input
        date_frame = ttk.Frame(main_frame)
        date_frame.pack(pady=10)

        ttk.Label(date_frame, text="Purchase Date:").pack(side='left', padx=(0, 10))
        date_entry = DateEntry(date_frame, width=15)
        date_entry.pack(side='left')

        # Buttons
        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(pady=20)

        def add_holding():
            try:
                shares = float(shares_var.get())
                price = float(price_var.get())
            except ValueError:
                show_warning(dialog, "Please enter valid numbers.")
                return

            if shares <= 0:
                show_warning(dialog, "Shares must be greater than 0.")
                return

            result = self.data_manager.add_stock_holding(
                symbol=symbol,
                shares=shares,
                purchase_price=price,
                purchase_date=date_entry.entry.get()
            )

            if result:
                dialog.destroy()
                self.refresh_callback()
                show_info(self.frame, f"Added {shares} shares of {symbol} to holdings.")
            else:
                show_error(dialog, "Failed to add holding.")

        tb.Button(btn_frame, text="Add", command=add_holding, bootstyle="success").pack(side='left', padx=10)
        tb.Button(btn_frame, text="Cancel", command=dialog.destroy, bootstyle="secondary").pack(side='left', padx=10)

    def update_display(self):
        """Refresh display - called when tab is shown"""
        self.logger.debug("Entered")
        # Nothing to refresh on initial load
        pass
