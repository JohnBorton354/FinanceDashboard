"""
Stock Summary Tab
Shows industry performance metrics and identifies potentially undervalued/overvalued stocks.
"""

import tkinter as tk
from tkinter import ttk
import ttkbootstrap as tb
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import numpy as np
import pandas as pd
from typing import Callable, Dict, List, Tuple
from concurrent.futures import ThreadPoolExecutor
import threading
import queue

from Logger import Logger
from utils import show_info, show_warning
from stock_discovery_tab import get_stock_data, SECTORS, batch_fetch_performance
from stock_cache import get_cache, rate_limited_ticker
from scaling import FontSizes, get_scaled_font


class StockSummaryTab:
    """Tab showing market summary, sector performance, and stock valuations"""

    def __init__(self, notebook, data_manager, refresh_callback: Callable):
        self.initialized = False
        self.notebook = notebook
        self.data_manager = data_manager
        self.refresh_callback = refresh_callback
        self.logger = Logger.get_instance()
        self.logger.debug("Entered")

        # Create main frame
        self.frame = ttk.Frame(notebook)
        self.notebook.add(self.frame, text="Summary")

        # Data caches
        self.sector_performance = {}  # {sector: avg_change}
        self.stock_metrics = {}  # {symbol: {metrics}}
        self.undervalued_stocks = []
        self.overvalued_stocks = []

        # Loading state
        self.is_loading = False
        self.data_loaded = False

        # Period for analysis
        self.period_var = tk.StringVar(value="1mo")

        # Reference to discovery tab (set after creation)
        self.discovery_tab = None

        # Create UI
        self._create_layout()

        # Load data in background
        self._start_analysis()
        self.initialized = True

    def set_discovery_tab(self, discovery_tab):
        """Set reference to discovery tab for navigation"""
        self.discovery_tab = discovery_tab

    def _create_layout(self):
        """Create the tab layout"""
        # Main container with scrolling
        main_frame = ttk.Frame(self.frame, padding=10)
        main_frame.pack(fill='both', expand=True)

        # Top controls
        self._create_controls(main_frame)

        # Create paned window for two columns
        paned = ttk.PanedWindow(main_frame, orient='horizontal')
        paned.pack(fill='both', expand=True, pady=(10, 0))

        # Left side - Sector performance
        left_frame = ttk.Frame(paned)
        paned.add(left_frame, weight=1)
        self._create_sector_section(left_frame)

        # Right side - Valuation analysis
        right_frame = ttk.Frame(paned)
        paned.add(right_frame, weight=1)
        self._create_valuation_section(right_frame)

    def _create_controls(self, parent):
        """Create control panel"""
        control_frame = ttk.Frame(parent)
        control_frame.pack(fill='x')

        # Title
        ttk.Label(control_frame, text="S&P 500 Market Summary",
                  font=get_scaled_font('Segoe UI', FontSizes.TITLE, 'bold')).pack(side='left')

        # Period selector
        period_frame = ttk.Frame(control_frame)
        period_frame.pack(side='right')

        ttk.Label(period_frame, text="Analysis Period:").pack(side='left', padx=(0, 5))
        periods = [("2 Day", "2d"), ("1 Week", "5d"), ("1 Month", "1mo"), ("3 Months", "3mo"), ("1 Year", "1y")]
        for label, value in periods:
            ttk.Radiobutton(period_frame, text=label, variable=self.period_var,
                           value=value, command=self._on_period_change).pack(side='left', padx=3)

        # Refresh button
        self.refresh_btn = tb.Button(period_frame, text="Refresh", command=self._start_analysis,
                                     bootstyle="info-outline")
        self.refresh_btn.pack(side='left', padx=(15, 0))

        # Loading indicator
        self.loading_label = ttk.Label(control_frame, text="", foreground='#ffd93d')
        self.loading_label.pack(side='right', padx=10)

    def _create_sector_section(self, parent):
        """Create sector performance section"""
        # Sector performance chart
        chart_frame = ttk.LabelFrame(parent, text="Sector Performance", padding=5)
        chart_frame.pack(fill='both', expand=True)

        self.sector_fig, self.sector_ax = plt.subplots(figsize=(6, 5))
        self.sector_fig.patch.set_facecolor("#1e1e1e")
        self.sector_ax.set_facecolor("#1e1e1e")

        self.sector_canvas = FigureCanvasTkAgg(self.sector_fig, chart_frame)
        self.sector_canvas.get_tk_widget().pack(fill='both', expand=True)

        # Sector metrics table
        metrics_frame = ttk.LabelFrame(parent, text="Sector Metrics", padding=5)
        metrics_frame.pack(fill='x', pady=(10, 0))

        columns = ('sector', 'change', 'stocks', 'best', 'worst')
        self.sector_tree = ttk.Treeview(metrics_frame, columns=columns, show='headings', height=6)

        self.sector_tree.heading('sector', text='Sector')
        self.sector_tree.heading('change', text='Avg Change')
        self.sector_tree.heading('stocks', text='# Stocks')
        self.sector_tree.heading('best', text='Best Performer')
        self.sector_tree.heading('worst', text='Worst Performer')

        self.sector_tree.column('sector', width=100, anchor='w')
        self.sector_tree.column('change', width=80, anchor='e')
        self.sector_tree.column('stocks', width=60, anchor='center')
        self.sector_tree.column('best', width=100, anchor='w')
        self.sector_tree.column('worst', width=100, anchor='w')

        self.sector_tree.tag_configure('gain', foreground='#6bcf7f')
        self.sector_tree.tag_configure('loss', foreground='#ff6b6b')

        scrollbar = ttk.Scrollbar(metrics_frame, orient='vertical', command=self.sector_tree.yview)
        self.sector_tree.configure(yscrollcommand=scrollbar.set)

        self.sector_tree.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')

    def _create_valuation_section(self, parent):
        """Create valuation analysis section"""
        # Undervalued stocks
        undervalued_frame = ttk.LabelFrame(parent, text="Potentially Undervalued Stocks", padding=5)
        undervalued_frame.pack(fill='both', expand=True)

        ttk.Label(undervalued_frame, text="Stocks performing below sector average with favorable metrics",
                  font=get_scaled_font('Segoe UI', FontSizes.SMALL), foreground='gray').pack(anchor='w')

        columns = ('symbol', 'name', 'diff', 'pe', 'pb', 'peg', 'yield', 'reason')
        self.undervalued_tree = ttk.Treeview(undervalued_frame, columns=columns, show='headings', height=8)

        self.undervalued_tree.heading('symbol', text='Symbol')
        self.undervalued_tree.heading('name', text='Name')
        self.undervalued_tree.heading('diff', text='vs Sector')
        self.undervalued_tree.heading('pe', text='P/E')
        self.undervalued_tree.heading('pb', text='P/B')
        self.undervalued_tree.heading('peg', text='PEG')
        self.undervalued_tree.heading('yield', text='Div %')
        self.undervalued_tree.heading('reason', text='Why')

        self.undervalued_tree.column('symbol', width=55, anchor='center')
        self.undervalued_tree.column('name', width=110, anchor='w')
        self.undervalued_tree.column('diff', width=65, anchor='e')
        self.undervalued_tree.column('pe', width=45, anchor='e')
        self.undervalued_tree.column('pb', width=45, anchor='e')
        self.undervalued_tree.column('peg', width=45, anchor='e')
        self.undervalued_tree.column('yield', width=45, anchor='e')
        self.undervalued_tree.column('reason', width=140, anchor='w')

        self.undervalued_tree.tag_configure('strong', foreground='#6bcf7f')
        self.undervalued_tree.tag_configure('moderate', foreground='#ffd93d')

        scrollbar1 = ttk.Scrollbar(undervalued_frame, orient='vertical', command=self.undervalued_tree.yview)
        self.undervalued_tree.configure(yscrollcommand=scrollbar1.set)

        self.undervalued_tree.pack(side='left', fill='both', expand=True)
        scrollbar1.pack(side='right', fill='y')

        # Bind right-click for context menu
        self.undervalued_tree.bind('<Button-3>', self._on_tree_right_click)

        # Overvalued stocks
        overvalued_frame = ttk.LabelFrame(parent, text="Potentially Overvalued Stocks", padding=5)
        overvalued_frame.pack(fill='both', expand=True, pady=(10, 0))

        ttk.Label(overvalued_frame, text="Stocks significantly outperforming sector with stretched valuations",
                  font=get_scaled_font('Segoe UI', FontSizes.SMALL), foreground='gray').pack(anchor='w')

        overvalued_columns = ('symbol', 'name', 'diff', 'pe', 'pb', 'peg', 'yield', 'reason')
        self.overvalued_tree = ttk.Treeview(overvalued_frame, columns=overvalued_columns, show='headings', height=8)

        self.overvalued_tree.heading('symbol', text='Symbol')
        self.overvalued_tree.heading('name', text='Name')
        self.overvalued_tree.heading('diff', text='vs Sector')
        self.overvalued_tree.heading('pe', text='P/E')
        self.overvalued_tree.heading('pb', text='P/B')
        self.overvalued_tree.heading('peg', text='PEG')
        self.overvalued_tree.heading('yield', text='Div %')
        self.overvalued_tree.heading('reason', text='Why')

        self.overvalued_tree.column('symbol', width=55, anchor='center')
        self.overvalued_tree.column('name', width=110, anchor='w')
        self.overvalued_tree.column('diff', width=65, anchor='e')
        self.overvalued_tree.column('pe', width=45, anchor='e')
        self.overvalued_tree.column('pb', width=45, anchor='e')
        self.overvalued_tree.column('peg', width=45, anchor='e')
        self.overvalued_tree.column('yield', width=45, anchor='e')
        self.overvalued_tree.column('reason', width=140, anchor='w')

        self.overvalued_tree.tag_configure('strong', foreground='#ff6b6b')
        self.overvalued_tree.tag_configure('moderate', foreground='#ffd93d')

        scrollbar2 = ttk.Scrollbar(overvalued_frame, orient='vertical', command=self.overvalued_tree.yview)
        self.overvalued_tree.configure(yscrollcommand=scrollbar2.set)

        self.overvalued_tree.pack(side='left', fill='both', expand=True)
        scrollbar2.pack(side='right', fill='y')

        # Bind right-click for context menu
        self.overvalued_tree.bind('<Button-3>', self._on_tree_right_click)

        # Create context menu
        self._create_context_menu()

    def _create_context_menu(self):
        """Create right-click context menu for stock tables"""
        self.context_menu = tk.Menu(self.frame, tearoff=0)
        self.context_menu.add_command(label="View in Discovery", command=self._view_in_discovery)
        self.context_menu.add_separator()
        self.context_menu.add_command(label="Copy Symbol", command=self._copy_symbol)

    def _on_tree_right_click(self, event):
        """Handle right-click on treeview"""
        # Identify which tree was clicked
        tree = event.widget

        # Select the item under cursor
        item = tree.identify_row(event.y)
        if item:
            tree.selection_set(item)
            self._selected_tree = tree
            self._selected_item = item

            # Show context menu
            try:
                self.context_menu.tk_popup(event.x_root, event.y_root)
            finally:
                self.context_menu.grab_release()

    def _view_in_discovery(self):
        """Navigate to discovery tab and load the selected stock"""
        if not hasattr(self, '_selected_tree') or not hasattr(self, '_selected_item'):
            return

        # Get the symbol from the selected row
        values = self._selected_tree.item(self._selected_item, 'values')
        if not values:
            return

        symbol = values[0]  # Symbol is the first column

        if self.discovery_tab:
            # Switch to Discovery tab
            for i in range(self.notebook.index('end')):
                if self.notebook.tab(i, 'text') == 'Discovery':
                    self.notebook.select(i)
                    break

            # Reset filters to show all stocks so the symbol is visible
            self.discovery_tab._reset_filters()

            # Load the stock in discovery tab
            self.discovery_tab._load_stock_details(symbol)

            # Select it in the stock list (now it should be present after reset)
            if symbol in self.discovery_tab.stock_list.get_children():
                self.discovery_tab.stock_list.selection_set(symbol)
                self.discovery_tab.stock_list.see(symbol)

    def _copy_symbol(self):
        """Copy the selected stock symbol to clipboard"""
        if not hasattr(self, '_selected_tree') or not hasattr(self, '_selected_item'):
            return

        values = self._selected_tree.item(self._selected_item, 'values')
        if values:
            symbol = values[0]
            self.frame.clipboard_clear()
            self.frame.clipboard_append(symbol)

    def _on_period_change(self):
        """Handle period change"""
        self._start_analysis()

    def _start_analysis(self):
        """Start background analysis"""
        if self.is_loading:
            return

        self.is_loading = True
        self.loading_label.config(text="Analyzing market data...")
        self.refresh_btn.config(state='disabled')
        # ✅ SAFE: read tkinter state here
        period = self.period_var.get()

        # ✅ SAFE: UI update
        self.loading_label.config(text="Fetching stock data...")

        threading.Thread(target=self._analyze_market(period), daemon=True).start()

    def _analyze_market(self, period):
        """Entry point (must run on main thread)"""

        # Start worker thread
        import threading
        threading.Thread(
            target=self._analyze_market_worker,
            args=(period,),
            daemon=True
        ).start()

    def _safe_after(self, func):
        if self.frame:
            try:
                self.frame.after(0, func)
            except Exception as e:
                self.logger.error(f"after() failed: {e}")

    def _analyze_market_worker(self, period):
        """Background thread - NO tkinter calls"""

        stock_data = get_stock_data()
        sp500_stocks = [s for s in stock_data if s[4] and s[3] == 'Stock']

        # Group by sector
        sector_stocks = {}
        for symbol, name, sector, stype, is_sp500 in sp500_stocks:
            sector_stocks.setdefault(sector, []).append((symbol, name))

        all_symbols = [s[0] for s in sp500_stocks]
        cache = get_cache()

        # Step 1: Batch fetch performance data (efficient - single API call)
        self._safe_after(lambda: self.loading_label.config(text="Fetching performance data..."))

        symbols_needing_perf = cache.get_missing_symbols(all_symbols, period)
        if symbols_needing_perf:
            batch_perf = batch_fetch_performance(symbols_needing_perf, period)
            for symbol, change in batch_perf.items():
                cache.update_performance(symbol, period, change)

        # Step 2: Fetch fundamentals only for stocks that need them (individual calls necessary)
        self._safe_after(lambda: self.loading_label.config(text="Fetching fundamental data..."))

        symbols_needing_fund = cache.get_stale_fundamentals(all_symbols)

        # Shared state for queue processing
        self._market_queue = queue.Queue()
        self._market_completed = 0
        self._market_total = len(all_symbols)

        def fetch_fundamentals(symbol):
            """Fetch fundamentals for a single symbol"""
            try:
                ticker = rate_limited_ticker(symbol)
                info = ticker.info
                fund_data = {
                    'pe_ratio': info.get('trailingPE') or info.get('forwardPE'),
                    'pb_ratio': info.get('priceToBook'),
                    'peg_ratio': info.get('pegRatio'),
                    'dividend_yield': info.get('dividendYield'),
                    'forward_pe': info.get('forwardPE'),
                    'profit_margin': info.get('profitMargins'),
                    'fiftyTwoWeekHigh': info.get('fiftyTwoWeekHigh', 0),
                    'fiftyTwoWeekLow': info.get('fiftyTwoWeekLow', 0),
                    'currentPrice': info.get('currentPrice') or info.get('regularMarketPrice') or 0
                }
                cache.save_fundamentals(symbol, fund_data)
                return fund_data
            except Exception as e:
                self.logger.error(f"Error fetching fundamentals for {symbol}: {e}")
                return None

        # Fetch missing fundamentals with limited concurrency
        if symbols_needing_fund:
            with ThreadPoolExecutor(max_workers=10) as executor:
                executor.map(fetch_fundamentals, symbols_needing_fund)

        # Step 3: Build results from cache
        self._safe_after(lambda: self.loading_label.config(text="Processing data..."))

        for symbol in all_symbols:
            try:
                change = cache.get_single_performance(symbol, period)
                cached_fund = cache.get_fundamentals(symbol) or {}

                pe_ratio = cached_fund.get('pe_ratio')
                pb_ratio = cached_fund.get('pb_ratio')
                peg_ratio = cached_fund.get('peg_ratio')
                dividend_yield = cached_fund.get('dividend_yield')
                forward_pe = cached_fund.get('forward_pe')
                profit_margin = cached_fund.get('profit_margin')
                high = cached_fund.get('fiftyTwoWeekHigh', 0)
                low = cached_fund.get('fiftyTwoWeekLow', 0)
                price = cached_fund.get('currentPrice', 0)

                week_52_position = None
                if high and low and price:
                    r = high - low
                    if r > 0:
                        week_52_position = ((price - low) / r) * 100

                self._market_queue.put({
                    'symbol': symbol,
                    'change': change,
                    'pe_ratio': pe_ratio,
                    'pb_ratio': pb_ratio,
                    'peg_ratio': peg_ratio,
                    'dividend_yield': dividend_yield,
                    'forward_pe': forward_pe,
                    'profit_margin': profit_margin,
                    'week_52_position': week_52_position,
                    'current_price': price,
                    'error': None
                })

            except Exception as e:
                self._market_queue.put({
                    'symbol': symbol,
                    'change': None,
                    'error': e
                })

        # Hand control back to main thread for queue processing
        self._safe_after(lambda: self._process_market_queue(sector_stocks, sp500_stocks))

    def _process_market_queue(self, sector_stocks, sp500_stocks):
        stock_changes = getattr(self, "_stock_changes", {})
        stock_info = getattr(self, "_stock_info", {})

        try:
            while not self._market_queue.empty():
                result = self._market_queue.get()

                if result['error']:
                    self.logger.error(f"Error fetching data for {result['symbol']}: {result['error']}")
                elif result['change'] is not None:
                    symbol = result['symbol']
                    stock_changes[symbol] = result['change']
                    stock_info[symbol] = result

                self._market_completed += 1

            # Save partial state
            self._stock_changes = stock_changes
            self._stock_info = stock_info

            # Throttled UI update
            self.loading_label.config(
                text=f"Fetching... {self._market_completed}/{self._market_total}"
            )

            if self._market_completed < self._market_total:
                self._safe_after(lambda: self._process_market_queue(sector_stocks, sp500_stocks))
                return

            # ✅ DONE FETCHING → now compute (still main thread, safe)
            self._finalize_market_analysis(sector_stocks, sp500_stocks)

        except Exception as e:
            self.logger.error(f"Queue processing error: {e}")

    def _finalize_market_analysis(self, sector_stocks, sp500_stocks):
        self.loading_label.config(text="Calculating sector metrics...")

        stock_changes = self._stock_changes
        stock_info = self._stock_info

        sector_metrics = {}

        for sector, stocks in sector_stocks.items():
            changes = []
            best = (None, float('-inf'))
            worst = (None, float('inf'))

            for symbol, _ in stocks:
                if symbol in stock_changes:
                    c = stock_changes[symbol]
                    changes.append(c)

                    if c > best[1]:
                        best = (symbol, c)
                    if c < worst[1]:
                        worst = (symbol, c)

            if changes:
                sector_metrics[sector] = {
                    'avg_change': np.mean(changes),
                    'num_stocks': len(changes),
                    'best': best,
                    'worst': worst,
                    'std_dev': np.std(changes) if len(changes) > 1 else 0
                }

        self.sector_performance = sector_metrics

        self.loading_label.config(text="Identifying opportunities...")

        undervalued, overvalued = self._find_opportunities(
            sp500_stocks, stock_changes, stock_info, sector_metrics
        )

        self.undervalued_stocks = undervalued[:15]
        self.overvalued_stocks = overvalued[:15]
        self.stock_metrics = stock_info

        # Flush performance cache to disk
        cache = get_cache()
        cache.flush_performance_cache(self.period_var.get())

        self.data_loaded = True
        self._update_display()

    def _find_opportunities(self, sp500_stocks, stock_changes, stock_info, sector_metrics):
        """Identify potentially undervalued and overvalued stocks using multiple metrics"""
        undervalued = []
        overvalued = []

        # Create lookup for stock names
        stock_names = {s[0]: s[1] for s in sp500_stocks}
        stock_sectors = {s[0]: s[2] for s in sp500_stocks}

        for symbol, change in stock_changes.items():
            sector = stock_sectors.get(symbol)
            if not sector or sector not in sector_metrics:
                continue

            sector_avg = sector_metrics[sector]['avg_change']
            diff = change - sector_avg

            info = stock_info.get(symbol, {})
            pe_ratio = info.get('pe_ratio')
            pb_ratio = info.get('pb_ratio')
            peg_ratio = info.get('peg_ratio')
            dividend_yield = info.get('dividend_yield')
            week_52_pos = info.get('week_52_position')

            # Calculate value score (higher = more undervalued, lower = more overvalued)
            value_score = 0
            factors = []

            # P/E Ratio scoring (lower is better for value)
            if pe_ratio:
                if pe_ratio < 10:
                    value_score += 2
                    factors.append("Very low P/E")
                elif pe_ratio < 15:
                    value_score += 1
                    factors.append("Low P/E")
                elif pe_ratio > 40:
                    value_score -= 2
                    factors.append("High P/E")
                elif pe_ratio > 25:
                    value_score -= 1

            # P/B Ratio scoring (lower is better for value)
            if pb_ratio:
                if pb_ratio < 1:
                    value_score += 2
                    factors.append("Below book value")
                elif pb_ratio < 2:
                    value_score += 1
                    factors.append("Low P/B")
                elif pb_ratio > 5:
                    value_score -= 1

            # PEG Ratio scoring (< 1 is undervalued, > 2 is overvalued)
            if peg_ratio:
                if peg_ratio < 0.5:
                    value_score += 2
                    factors.append("Very low PEG")
                elif peg_ratio < 1:
                    value_score += 1
                    factors.append("Low PEG")
                elif peg_ratio > 2:
                    value_score -= 1
                elif peg_ratio > 3:
                    value_score -= 2
                    factors.append("High PEG")

            # Dividend yield (higher is better for value stocks)
            if dividend_yield:
                yield_pct = dividend_yield * 100
                if yield_pct > 4:
                    value_score += 2
                    factors.append(f"High yield ({yield_pct:.1f}%)")
                elif yield_pct > 2:
                    value_score += 1
                    factors.append(f"Dividend ({yield_pct:.1f}%)")

            # 52-week position scoring
            if week_52_pos is not None:
                if week_52_pos < 20:
                    value_score += 1
                    factors.append("Near 52w low")
                elif week_52_pos > 90:
                    value_score -= 1
                    factors.append("Near 52w high")

            # Build reason string
            reason = ", ".join(factors[:3]) if factors else ""

            # Undervalued: significantly below sector average with good value metrics
            if diff < -5:  # At least 5% below sector
                # Base signal on performance diff
                if diff < -15:
                    signal = 'Strong'
                elif diff < -10:
                    signal = 'Strong' if value_score >= 2 else 'Moderate'
                else:
                    signal = 'Strong' if value_score >= 3 else 'Moderate'

                # Upgrade signal if multiple positive value factors
                if value_score >= 4:
                    signal = 'Strong'

                undervalued.append({
                    'symbol': symbol,
                    'name': stock_names.get(symbol, symbol),
                    'change': change,
                    'sector_avg': sector_avg,
                    'diff': diff,
                    'pe_ratio': pe_ratio,
                    'pb_ratio': pb_ratio,
                    'peg_ratio': peg_ratio,
                    'dividend_yield': dividend_yield,
                    'value_score': value_score,
                    'reason': reason,
                    'signal': signal
                })

            # Overvalued: significantly above sector average with stretched valuations
            elif diff > 10:  # At least 10% above sector
                # Base signal on performance diff
                if diff > 25:
                    signal = 'Strong'
                elif diff > 15:
                    signal = 'Strong' if value_score <= -2 else 'Moderate'
                else:
                    signal = 'Strong' if value_score <= -3 else 'Moderate'

                # Upgrade signal if multiple negative value factors
                if value_score <= -3:
                    signal = 'Strong'

                overvalued.append({
                    'symbol': symbol,
                    'name': stock_names.get(symbol, symbol),
                    'change': change,
                    'sector_avg': sector_avg,
                    'diff': diff,
                    'pe_ratio': pe_ratio,
                    'pb_ratio': pb_ratio,
                    'peg_ratio': peg_ratio,
                    'dividend_yield': dividend_yield,
                    'value_score': value_score,
                    'reason': reason,
                    'signal': signal
                })

        # Sort undervalued by value score (highest first), then by diff
        undervalued.sort(key=lambda x: (-x['value_score'], x['diff']))
        # Sort overvalued by value score (lowest first), then by diff
        overvalued.sort(key=lambda x: (x['value_score'], -x['diff']))

        return undervalued, overvalued

    def _update_display(self):
        """Update all displays with analysis results"""
        self.is_loading = False
        self.loading_label.config(text="")
        self.refresh_btn.config(state='normal')

        self._update_sector_chart()
        self._update_sector_table()
        self._update_valuation_tables()

    def _update_sector_chart(self):
        """Update sector performance bar chart"""
        self.sector_ax.clear()
        self.sector_ax.set_facecolor("#1e1e1e")

        if not self.sector_performance:
            self.sector_ax.text(0.5, 0.5, "No data available", ha='center', va='center',
                               color='wheat', fontsize=12, transform=self.sector_ax.transAxes)
            self.sector_canvas.draw()
            return

        # Prepare data
        sectors = []
        changes = []
        colors = []

        # Sort by performance
        sorted_sectors = sorted(self.sector_performance.items(),
                               key=lambda x: x[1]['avg_change'], reverse=True)

        for sector, metrics in sorted_sectors:
            if sector in ['Index', 'Bonds', 'International', 'Dividend', 'Thematic', 'Commodities', 'Other']:
                continue  # Skip non-stock sectors

            sectors.append(sector)
            change = metrics['avg_change']
            changes.append(change)
            colors.append('#6bcf7f' if change >= 0 else '#ff6b6b')

        if not sectors:
            self.sector_ax.text(0.5, 0.5, "No sector data", ha='center', va='center',
                               color='wheat', fontsize=12, transform=self.sector_ax.transAxes)
            self.sector_canvas.draw()
            return

        # Create horizontal bar chart
        y_pos = np.arange(len(sectors))
        bars = self.sector_ax.barh(y_pos, changes, color=colors, alpha=0.8)

        # Add value labels
        for i, (bar, change) in enumerate(zip(bars, changes)):
            x_pos = bar.get_width()
            ha = 'left' if x_pos >= 0 else 'right'
            offset = 0.5 if x_pos >= 0 else -0.5
            self.sector_ax.text(x_pos + offset, bar.get_y() + bar.get_height()/2,
                               f'{change:+.1f}%', va='center', ha=ha, color='wheat', fontsize=9)

        # Styling
        self.sector_ax.set_yticks(y_pos)
        self.sector_ax.set_yticklabels(sectors, fontsize=9, color='wheat')
        self.sector_ax.set_xlabel('Average Change %', fontsize=10, color='wheat')
        self.sector_ax.axvline(x=0, color='wheat', linewidth=0.5, alpha=0.5)
        self.sector_ax.tick_params(colors='wheat', labelsize=9)

        for spine in self.sector_ax.spines.values():
            spine.set_color('wheat')
            spine.set_alpha(0.3)

        period_labels = {'2d': '2 Days', '5d': '1 Week', '1mo': '1 Month', '3mo': '3 Months', '1y': '1 Year'}
        self.sector_ax.set_title(f"S&P 500 Sector Performance ({period_labels.get(self.period_var.get(), '')})",
                                fontsize=11, color='wheat', fontweight='bold')

        self.sector_fig.tight_layout()
        self.sector_canvas.draw()

    def _update_sector_table(self):
        """Update sector metrics table"""
        # Clear existing items
        for item in self.sector_tree.get_children():
            self.sector_tree.delete(item)

        # Sort by performance
        sorted_sectors = sorted(self.sector_performance.items(),
                               key=lambda x: x[1]['avg_change'], reverse=True)

        for sector, metrics in sorted_sectors:
            if sector in ['Index', 'Bonds', 'International', 'Dividend', 'Thematic', 'Commodities', 'Other']:
                continue

            change = metrics['avg_change']
            num_stocks = metrics['num_stocks']
            best = f"{metrics['best'][0]} ({metrics['best'][1]:+.1f}%)" if metrics['best'][0] else "-"
            worst = f"{metrics['worst'][0]} ({metrics['worst'][1]:+.1f}%)" if metrics['worst'][0] else "-"

            tag = 'gain' if change >= 0 else 'loss'

            self.sector_tree.insert('', 'end', values=(
                sector,
                f"{change:+.1f}%",
                num_stocks,
                best,
                worst
            ), tags=(tag,))

    def _update_valuation_tables(self):
        """Update undervalued and overvalued tables"""
        # Clear existing
        for item in self.undervalued_tree.get_children():
            self.undervalued_tree.delete(item)
        for item in self.overvalued_tree.get_children():
            self.overvalued_tree.delete(item)

        # Populate undervalued
        for stock in self.undervalued_stocks:
            pe_str = f"{stock['pe_ratio']:.1f}" if stock.get('pe_ratio') else "-"
            pb_str = f"{stock['pb_ratio']:.1f}" if stock.get('pb_ratio') else "-"
            peg_str = f"{stock['peg_ratio']:.1f}" if stock.get('peg_ratio') else "-"
            div_yield = stock.get('dividend_yield')
            yield_str = f"{div_yield*100:.1f}" if div_yield else "-"
            reason = stock.get('reason', '')[:25]
            tag = 'strong' if stock['signal'] == 'Strong' else 'moderate'

            self.undervalued_tree.insert('', 'end', values=(
                stock['symbol'],
                stock['name'][:18],
                f"{stock['diff']:+.1f}%",
                pe_str,
                pb_str,
                peg_str,
                yield_str,
                reason
            ), tags=(tag,))

        # Populate overvalued
        for stock in self.overvalued_stocks:
            pe_str = f"{stock['pe_ratio']:.1f}" if stock.get('pe_ratio') else "-"
            pb_str = f"{stock['pb_ratio']:.1f}" if stock.get('pb_ratio') else "-"
            peg_str = f"{stock['peg_ratio']:.1f}" if stock.get('peg_ratio') else "-"
            div_yield = stock.get('dividend_yield')
            yield_str = f"{div_yield*100:.1f}" if div_yield else "-"
            reason = stock.get('reason', '')[:25]
            tag = 'strong' if stock['signal'] == 'Strong' else 'moderate'

            self.overvalued_tree.insert('', 'end', values=(
                stock['symbol'],
                stock['name'][:18],
                f"{stock['diff']:+.1f}%",
                pe_str,
                pb_str,
                peg_str,
                yield_str,
                reason
            ), tags=(tag,))

    def update_display(self):
        """Refresh display - called when tab is shown"""
        self.logger.debug("Entered")
        # Refresh if data is stale (not loaded)
        if not self.data_loaded and not self.is_loading:
            self._start_analysis()
