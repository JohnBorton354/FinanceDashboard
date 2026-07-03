"""
Stock Holdings Tab
Shows portfolio trends, individual stock performance, and overall portfolio value.
"""

import tkinter as tk
from tkinter import ttk
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import numpy as np
import pandas as pd
import threading
from datetime import datetime, timedelta
from typing import Callable
from Logger import Logger
from stock_cache import rate_limited_ticker, get_cache, is_api_queries_disabled
from scaling import FontSizes, get_scaled_font
import ttkbootstrap as tb


class StockHoldingsTab:
    """Tab showing portfolio holdings and performance trends"""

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
        self.notebook.add(self.frame, text="Holdings")

        # Price cache (populated from disk then live API in background)
        self.price_cache = {}
        self.history_cache = {}

        # Stock name cache (symbol -> company name)
        self.name_cache = {}

        # History period derived from holding dates; updated before each chart render
        self.history_period = "2y"

        # Chart display options
        self.chart_time_scale = tk.StringVar(value="Auto")  # Auto, 1M, 3M, 6M, 1Y, 2Y, 5Y, Max
        self.chart_scale_mode = tk.StringVar(value="actual")  # actual, normalized, percentage
        self.chart_stack_mode = tk.BooleanVar(value=False)  # Stack lines vs overlay

        # Hover tooltip data
        self._hover_annotation = None
        self._hover_data = {}  # Stores data for hover lookups

        # Background fetch generation counter — incremented on each update_display()
        # so stale background threads know to abort
        self._fetch_gen = 0

        # Portfolio selection
        self.selected_portfolio_id = None  # None means "All Holdings"
        self.portfolio_var = tk.StringVar(value="All Holdings")

        # Mark as initialized - UI will be created lazily
        self.initialized = True

    def _ensure_ui_created(self):
        """Create UI if not already created (lazy initialization)"""
        if self._ui_created:
            return

        self._ui_created = True

        # Create UI
        self._create_layout()

    def _yield_to_event_loop(self):
        """Yield to the event loop to keep loading screen responsive"""
        try:
            self.frame.winfo_toplevel().update()
        except Exception:
            pass

    def _create_layout(self):
        """Create the tab layout"""
        # Main container
        main_frame = ttk.Frame(self.frame, padding=10)
        main_frame.pack(fill='both', expand=True)

        # Top section - Portfolio summary
        self._create_summary_section(main_frame)
        self._yield_to_event_loop()

        # Middle section - Charts
        self._create_charts_section(main_frame)
        self._yield_to_event_loop()

    def _create_summary_section(self, parent):
        """Create portfolio summary cards"""
        summary_frame = ttk.Frame(parent)
        summary_frame.pack(fill='x', pady=(0, 10))

        # Portfolio selector row with refresh button
        portfolio_select_frame = ttk.Frame(summary_frame)
        portfolio_select_frame.pack(fill='x', pady=(0, 10))

        ttk.Label(portfolio_select_frame, text="Portfolio:", font=get_scaled_font('Segoe UI', FontSizes.NORMAL, 'bold')).pack(side='left', padx=(0, 10))
        self.portfolio_combo = ttk.Combobox(portfolio_select_frame, textvariable=self.portfolio_var,
                                            state='readonly', width=25)
        self.portfolio_combo.pack(side='left', padx=(0, 10))
        self.portfolio_combo.bind('<<ComboboxSelected>>', self._on_portfolio_selected)

        # Refresh button and last update label on the right
        refresh_frame = ttk.Frame(portfolio_select_frame)
        refresh_frame.pack(side='right')

        self._last_refresh_label = ttk.Label(
            refresh_frame, text="Last refresh: Never",
            font=get_scaled_font('Segoe UI', FontSizes.SMALL),
            foreground='#888888'
        )
        self._last_refresh_label.pack(side='left', padx=(0, 10))

        self._refresh_btn = tb.Button(
            refresh_frame, text="Refresh Data",
            command=self._on_refresh_clicked,
            bootstyle="info-outline"
        )
        self._refresh_btn.pack(side='left')

        # Outdated data warning (hidden by default)
        self._outdated_frame = ttk.Frame(summary_frame)
        self._outdated_label = ttk.Label(
            self._outdated_frame,
            text="⚠ Price data may be outdated. Click 'Refresh Data' to update.",
            font=get_scaled_font('Segoe UI', FontSizes.SMALL),
            foreground='#ffd93d'
        )
        self._outdated_label.pack(side='left')

        # Summary cards
        cards_frame = ttk.Frame(summary_frame)
        cards_frame.pack(fill='x')

        # Modern color palette (matching loading screen)
        colors = {
            'accent_green': '#3fb950',
            'accent_blue': '#58a6ff',
            'accent_cyan': '#79c0ff',
            'accent_purple': '#a371f7',
            'text_primary': '#f0f6fc',
            'text_secondary': '#8b949e',
        }

        # Total Value card
        self.total_value_frame = ttk.LabelFrame(cards_frame, text="Total Portfolio Value", padding=10)
        self.total_value_frame.pack(side='left', fill='both', expand=True, padx=(0, 5))
        self.total_value_label = ttk.Label(self.total_value_frame, text="$0.00",
                                           font=get_scaled_font('Segoe UI', FontSizes.HEADER, 'bold'),
                                           foreground=colors['accent_green'])
        self.total_value_label.pack()

        # Total Cost card
        self.total_cost_frame = ttk.LabelFrame(cards_frame, text="Total Cost Basis", padding=10)
        self.total_cost_frame.pack(side='left', fill='both', expand=True, padx=5)
        self.total_cost_label = ttk.Label(self.total_cost_frame, text="$0.00",
                                          font=get_scaled_font('Segoe UI', FontSizes.HEADER, 'bold'),
                                          foreground=colors['text_primary'])
        self.total_cost_label.pack()

        # Total Gain/Loss card
        self.gain_loss_frame = ttk.LabelFrame(cards_frame, text="Total Gain/Loss", padding=10)
        self.gain_loss_frame.pack(side='left', fill='both', expand=True, padx=5)
        self.gain_loss_label = ttk.Label(self.gain_loss_frame, text="$0.00 (0%)",
                                         font=get_scaled_font('Segoe UI', FontSizes.HEADER, 'bold'),
                                         foreground=colors['text_secondary'])
        self.gain_loss_label.pack()

        # Cash Balance card (shown when a portfolio with cash is selected)
        self.cash_frame = ttk.LabelFrame(cards_frame, text="Portfolio Cash", padding=10)
        self.cash_label = ttk.Label(self.cash_frame, text="$0.00",
                                    font=get_scaled_font('Segoe UI', FontSizes.HEADER, 'bold'),
                                    foreground=colors['accent_cyan'])
        self.cash_label.pack()

        # Loading progress bar (hidden until a background fetch is running)
        self._progress_frame = ttk.Frame(summary_frame)
        self._progress_bar = ttk.Progressbar(self._progress_frame, mode='determinate')
        self._progress_bar.pack(side='left', fill='x', expand=True, padx=(0, 8))
        self._progress_label = ttk.Label(
            self._progress_frame, text='',
            font=get_scaled_font('Segoe UI', FontSizes.SMALL), foreground='#87ceeb')
        self._progress_label.pack(side='left')

    def _create_charts_section(self, parent):
        """Create charts area with modern dark theme"""
        # Modern chart colors (matching loading screen)
        chart_bg = '#0d1117'  # Darker background
        chart_mid = '#161b22'

        # Chart options bar
        self._create_chart_options(parent)

        # Paned window for charts
        paned = ttk.PanedWindow(parent, orient='horizontal')
        paned.pack(fill='both', expand=True)

        # Left - Portfolio pie chart
        pie_frame = ttk.LabelFrame(paned, text="Portfolio Allocation", padding=5)
        paned.add(pie_frame, weight=2)

        self.pie_fig, self.pie_ax = plt.subplots(figsize=(4, 4))
        self.pie_fig.patch.set_facecolor(chart_bg)
        self.pie_ax.set_facecolor(chart_bg)
        self.pie_canvas = FigureCanvasTkAgg(self.pie_fig, pie_frame)
        self.pie_canvas.get_tk_widget().pack(fill='both', expand=True)

        # Right - Portfolio trend chart
        trend_frame = ttk.LabelFrame(paned, text="Portfolio Value Trend", padding=5)
        paned.add(trend_frame, weight=3)

        self.trend_fig, self.trend_ax = plt.subplots(figsize=(8, 4))
        self.trend_fig.patch.set_facecolor(chart_bg)
        self.trend_ax.set_facecolor(chart_mid)
        self.trend_canvas = FigureCanvasTkAgg(self.trend_fig, trend_frame)
        self.trend_canvas.get_tk_widget().pack(fill='both', expand=True)

        # Connect hover event for tooltips
        self.trend_canvas.mpl_connect('motion_notify_event', self._on_chart_hover)

    def _create_chart_options(self, parent):
        """Create chart options bar with time scale, scale mode, and stack toggle"""
        options_frame = ttk.Frame(parent)
        options_frame.pack(fill='x', pady=(0, 8))

        # Time scale selector
        ttk.Label(options_frame, text="Time:", font=get_scaled_font('Segoe UI', FontSizes.SMALL)).pack(side='left', padx=(0, 5))
        time_scales = ["Auto", "Since Purchase", "1M", "3M", "6M", "1Y", "2Y", "5Y", "Max"]
        time_combo = ttk.Combobox(options_frame, textvariable=self.chart_time_scale,
                                  values=time_scales, state='readonly', width=14)
        time_combo.pack(side='left', padx=(0, 15))
        time_combo.bind('<<ComboboxSelected>>', lambda e: self._on_chart_options_changed())

        # Scale mode selector
        ttk.Label(options_frame, text="Scale:", font=get_scaled_font('Segoe UI', FontSizes.SMALL)).pack(side='left', padx=(0, 5))
        scale_modes = [("Actual Value", "actual"), ("Normalized (100=Purchase)", "normalized"), ("% of Portfolio", "percentage")]
        for text, value in scale_modes:
            rb = ttk.Radiobutton(options_frame, text=text, variable=self.chart_scale_mode,
                                 value=value, command=self._on_chart_options_changed)
            rb.pack(side='left', padx=(0, 10))

        # Stack toggle checkbox
        stack_check = ttk.Checkbutton(options_frame, text="Stack Lines",
                                      variable=self.chart_stack_mode,
                                      command=self._on_chart_options_changed)
        stack_check.pack(side='left', padx=(15, 0))

    def _on_chart_options_changed(self):
        """Handle chart options change - reload data if needed and redraw charts"""
        holdings_df = self._get_holdings_df()
        symbols = holdings_df['symbol'].unique().tolist() if not holdings_df.empty else []

        # Check if we need to reload data for new time period
        new_period = self._get_chart_period(holdings_df)
        if new_period != self.history_period:
            self.logger.info(f"Time scale changed: {self.history_period} → {new_period}, reloading cache")
            self.history_cache.clear()
            self.history_period = new_period
            # Reload data from disk cache
            if symbols:
                self._prefetch_from_disk(symbols)

        self._update_trend_chart(holdings_df)

    def _get_stock_name(self, symbol: str) -> str:
        """Get company name for a stock symbol"""
        if symbol in self.name_cache:
            return self.name_cache[symbol]

        # Try to load from stock data cache
        try:
            from tabs import get_stock_data
            stock_data = get_stock_data(cache_only=True)
            for s, name, *_ in stock_data:
                if s == symbol:
                    self.name_cache[symbol] = name
                    return name
        except Exception:
            pass

        # Fall back to fundamentals cache
        try:
            cache = get_cache()
            data = cache.get_any_fundamentals(symbol)
            if data:
                name = data.get('shortName') or data.get('longName') or symbol
                self.name_cache[symbol] = name
                return name
        except Exception:
            pass

        return symbol  # Fall back to symbol

    def _on_portfolio_selected(self, event=None):
        """Handle portfolio selection change"""
        selection = self.portfolio_var.get()
        if selection == "All Holdings":
            self.selected_portfolio_id = None
        elif selection == "Unassigned":
            self.selected_portfolio_id = -1
        else:
            # Find portfolio ID by name
            portfolios = self.data_manager.get_portfolios()
            for p in portfolios:
                if p['name'] == selection:
                    self.selected_portfolio_id = p['id']
                    break
        self.logger.debug(f"Portfolio selected: '{selection}' (id={self.selected_portfolio_id})")
        self.update_display()

    def _update_portfolio_combo(self):
        """Update the portfolio dropdown with current portfolios"""
        portfolios = self.data_manager.get_portfolios()
        values = ["All Holdings", "Unassigned"] + [p['name'] for p in portfolios]
        self.portfolio_combo['values'] = values

        # Keep current selection if valid
        current = self.portfolio_var.get()
        if current not in values:
            self.portfolio_var.set("All Holdings")
            self.selected_portfolio_id = None

    def _show_progress(self, current: int, total: int, msg: str):
        """Show/update the loading progress bar (main thread only)."""
        self._progress_frame.pack(fill='x', pady=(4, 0))
        self._progress_bar.config(maximum=max(total, 1), value=current)
        self._progress_label.config(text=msg)

    def _hide_progress(self):
        """Hide the loading progress bar (main thread only)."""
        self._progress_frame.pack_forget()

    def _get_current_price(self, symbol: str, fallback_price: float = 0) -> float:
        """Return price from memory cache, with optional fallback.

        Args:
            symbol: Stock symbol
            fallback_price: Price to use if not cached (e.g., purchase price)
        """
        cached = self.price_cache.get(symbol)
        if cached and cached > 0:
            return cached
        return fallback_price

    def _compute_history_period(self, holdings_df) -> str:
        """Choose a yfinance period string that reaches back to the earliest purchase date"""
        dates = holdings_df['purchase_date'].dropna() if not holdings_df.empty else pd.Series(dtype=str)
        if dates.empty:
            return "2y"
        try:
            earliest = min(pd.Timestamp(d) for d in dates if d)
            days_back = (pd.Timestamp.now().tz_localize(None) - earliest.tz_localize(None)).days + 30
            if days_back <= 365:
                return "1y"
            elif days_back <= 730:
                return "2y"
            elif days_back <= 1825:
                return "5y"
            else:
                return "max"
        except Exception:
            return "2y"

    def _get_price_history(self, symbol: str) -> pd.DataFrame:
        """Return history from memory cache only. Live fetching happens in background."""
        return self.history_cache.get(f"{symbol}_{self.history_period}", pd.DataFrame())

    def _prefetch_from_disk(self, symbols: list):
        """Pre-populate memory caches from disk without any API calls."""
        self.logger.debug(f"Disk prefetch: {len(symbols)} symbols, period={self.history_period}")
        cache = get_cache()
        prices_loaded = 0
        histories_loaded = 0

        for symbol in symbols:
            # Load price history first (may provide the latest price)
            cache_key = f"{symbol}_{self.history_period}"
            latest_price_from_history = None

            if cache_key not in self.history_cache:
                prices = cache.get_price_history(symbol)
                if prices:
                    try:
                        df = pd.DataFrame(
                            list(prices.values()),
                            index=pd.to_datetime(list(prices.keys())),
                            columns=['Close']
                        )
                        df = df.sort_index()
                        self.history_cache[cache_key] = df
                        histories_loaded += 1

                        # Get the most recent price from history
                        if not df.empty:
                            latest_price_from_history = float(df['Close'].iloc[-1])
                    except Exception:
                        pass

            # Load current price from fundamentals or price history
            if symbol not in self.price_cache:
                price = 0

                # Try fundamentals first
                data = cache.get_any_fundamentals(symbol)
                if data:
                    price = data.get('currentPrice') or data.get('regularMarketPrice') or 0

                # Fall back to latest price from history
                if not price and latest_price_from_history:
                    price = latest_price_from_history

                if price:
                    self.price_cache[symbol] = float(price)
                    prices_loaded += 1

        self.logger.info(f"Disk prefetch complete: {prices_loaded}/{len(symbols)} prices, {histories_loaded}/{len(symbols)} histories")

    def _get_holdings_df(self):
        """Return holdings DataFrame for the currently selected portfolio."""
        if self.selected_portfolio_id is None:
            return self.data_manager.get_stock_holdings_df()
        elif self.selected_portfolio_id == -1:
            return self.data_manager.get_portfolio_holdings(None)
        return self.data_manager.get_portfolio_holdings(self.selected_portfolio_id)

    def _fetch_live_data_bg(self, holdings_df, symbols: list, gen: int):
        """Background thread: fetch live prices then history, driving the progress bar."""
        self.logger.info(f"Background fetch started: gen={gen}, {len(symbols)} symbols, period={self.history_period}")
        total_steps = len(symbols) * 2
        rate_limited = False

        # ── Phase 1: current prices ──────────────────────────────────────────
        for i, symbol in enumerate(symbols):
            if gen != self._fetch_gen:
                return

            if not rate_limited:
                try:
                    ticker = rate_limited_ticker(symbol)
                    info = ticker.info
                    price = info.get('currentPrice') or info.get('regularMarketPrice') or 0
                    if price:
                        self.price_cache[symbol] = float(price)
                except Exception as e:
                    err = str(e) + repr(e)
                    if '429' in err or 'too many' in err.lower():
                        rate_limited = True
                        self.logger.warning(f"Rate limited on {symbol} (prices), using cache")
                    else:
                        self.logger.error(f"Price fetch error {symbol}: {e}")

            step = i + 1
            suffix = " [rate limited — using cache]" if rate_limited else ""
            msg = f"Prices {step}/{len(symbols)}{suffix}"
            self.frame.after(0, lambda s=step, m=msg:
                self._show_progress(s, total_steps, m) if gen == self._fetch_gen else None)

        if gen != self._fetch_gen:
            return

        # Re-render summary + pie on main thread with fresh prices
        self.frame.after(0, lambda: self._on_prices_ready(holdings_df, gen))

        # ── Phase 2: price history ────────────────────────────────────────────
        for i, symbol in enumerate(symbols):
            if gen != self._fetch_gen:
                return

            cache_key = f"{symbol}_{self.history_period}"
            if cache_key not in self.history_cache and not rate_limited:
                try:
                    ticker = rate_limited_ticker(symbol)
                    hist = ticker.history(period=self.history_period)
                    self.history_cache[cache_key] = hist
                except Exception as e:
                    err = str(e) + repr(e)
                    if '429' in err or 'too many' in err.lower():
                        rate_limited = True
                        self.logger.warning(f"Rate limited on {symbol} (history), using cache")
                    else:
                        self.logger.error(f"History fetch error {symbol}: {e}")

            step = len(symbols) + i + 1
            suffix = " [rate limited — using cache]" if rate_limited else ""
            msg = f"History {i+1}/{len(symbols)}{suffix}"
            self.frame.after(0, lambda s=step, m=msg:
                self._show_progress(s, total_steps, m) if gen == self._fetch_gen else None)

        if gen != self._fetch_gen:
            return

        self.frame.after(0, lambda: self._on_history_ready(holdings_df, gen))

    def _on_prices_ready(self, holdings_df, gen: int):
        """Main-thread callback: re-render summary and pie after prices are loaded."""
        if gen != self._fetch_gen:
            self.logger.debug(f"Prices ready: gen={gen} stale (current={self._fetch_gen}), skipping")
            return
        self.logger.debug(f"Prices ready: gen={gen} — refreshing summary and pie chart")
        self._update_summary(holdings_df)
        self._update_pie_chart(holdings_df)

    def _on_history_ready(self, holdings_df, gen: int):
        """Main-thread callback: re-render trend chart then hide progress bar."""
        if gen != self._fetch_gen:
            self.logger.debug(f"History ready: gen={gen} stale (current={self._fetch_gen}), skipping")
            return
        self.logger.debug(f"History ready: gen={gen} — refreshing trend chart")
        self._update_trend_chart(holdings_df)
        self._hide_progress()

        # Save last refresh timestamp and update label
        self.data_manager.save_user_profile({'stock_holdings_last_refresh': datetime.now().isoformat()})
        self._update_last_refresh_label()

        # Re-enable refresh button
        self._refresh_btn.config(state='normal')

    def _update_summary(self, holdings_df):
        """Update portfolio summary cards"""
        total_value = 0
        total_cost = 0
        missing_prices = []

        for _, row in holdings_df.iterrows():
            symbol = row['symbol']
            shares = row['shares']
            purchase_price = row['purchase_price']

            # Use cached price, fall back to purchase price if not available
            current_price = self._get_current_price(symbol, fallback_price=purchase_price)
            if symbol not in self.price_cache or self.price_cache.get(symbol, 0) == 0:
                missing_prices.append(symbol)

            total_value += shares * current_price
            total_cost += shares * purchase_price

        gain_loss = total_value - total_cost
        gain_loss_pct = (gain_loss / total_cost * 100) if total_cost > 0 else 0

        # Update value label - indicate if using fallback prices
        if missing_prices and total_value == total_cost:
            self.total_value_label.config(text=f"${total_value:,.2f}*", foreground='#ffd93d')
        else:
            self.total_value_label.config(text=f"${total_value:,.2f}", foreground='#3fb950')

        self.total_cost_label.config(text=f"${total_cost:,.2f}")

        if gain_loss >= 0:
            self.gain_loss_label.config(
                text=f"+${gain_loss:,.2f} (+{gain_loss_pct:.1f}%)",
                foreground='#3fb950'  # Modern green
            )
        else:
            self.gain_loss_label.config(
                text=f"-${abs(gain_loss):,.2f} ({gain_loss_pct:.1f}%)",
                foreground='#f85149'  # Modern red
            )

        # Show cash card only for a named portfolio
        pid = self.selected_portfolio_id
        if pid and pid != -1:
            cash = self.data_manager.get_portfolio_cash(pid)
            self.cash_label.config(text=f"${cash:,.2f}")
            self.cash_frame.pack(side='left', fill='both', expand=True, padx=5)
        else:
            self.cash_frame.pack_forget()

    def _update_pie_chart(self, holdings_df):
        """Update portfolio allocation pie chart"""
        self.pie_ax.clear()
        self.pie_ax.set_facecolor("#0d1117")

        if holdings_df.empty:
            self.pie_ax.text(0.5, 0.5, "No holdings", ha='center', va='center',
                            color='#8b949e', fontsize=12, transform=self.pie_ax.transAxes)
            self.pie_canvas.draw()
            return

        # Calculate values
        labels = []  # Use names instead of symbols
        values = []

        for _, row in holdings_df.iterrows():
            symbol = row['symbol']
            shares = row['shares']
            purchase_price = row['purchase_price']
            # Use cached price, fall back to purchase price
            current_price = self._get_current_price(symbol, fallback_price=purchase_price)
            value = shares * current_price
            if value > 0:
                # Get stock name, fall back to symbol
                name = self._get_stock_name(symbol)
                # Truncate long names for legend
                display_name = name if len(name) <= 15 else name[:12] + "..."
                labels.append(display_name)
                values.append(value)

        if not values:
            self.pie_ax.text(0.5, 0.5, "No price data cached\nClick 'Refresh Data'", ha='center', va='center',
                            color='#8b949e', fontsize=11, transform=self.pie_ax.transAxes)
            self.pie_canvas.draw()
            return

        # Modern color palette for pie chart
        modern_colors = [
            '#58a6ff',  # Blue
            '#3fb950',  # Green
            '#a371f7',  # Purple
            '#f78166',  # Orange
            '#79c0ff',  # Cyan
            '#d2a8ff',  # Light purple
            '#7ee787',  # Light green
            '#ffa657',  # Light orange
            '#ff7b72',  # Red
            '#a5d6ff',  # Light blue
        ]
        colors = [modern_colors[i % len(modern_colors)] for i in range(len(labels))]

        # Create pie chart — legend instead of outer labels to prevent clipping
        wedges, _, autotexts = self.pie_ax.pie(
            values, autopct='%1.1f%%',
            colors=colors, textprops={'color': '#f0f6fc', 'fontsize': 8},
            pctdistance=0.75
        )
        for autotext in autotexts:
            autotext.set_fontsize(7)

        self.pie_ax.legend(wedges, labels, loc='lower center',
                           bbox_to_anchor=(0.5, -0.05), ncol=max(1, len(labels) // 3),
                           fontsize=7, framealpha=0.2,
                           labelcolor='#f0f6fc', handlelength=1)
        self.pie_canvas.draw()

    def _find_value_at_date(self, stock_values: pd.Series, target_date_str: str):
        """Return the stock value (Close * shares) at the nearest available date"""
        try:
            target = pd.Timestamp(target_date_str)
            # Normalise timezone
            idx = stock_values.index.tz_localize(None) if stock_values.index.tz else stock_values.index
            target = target.tz_localize(None) if target.tz else target
            available = idx[idx <= target]
            if available.empty:
                available = idx[idx >= target]
            if available.empty:
                return None, None
            nearest_naive = available[-1] if not idx[idx <= target].empty else available[0]
            # Map back to the original (possibly tz-aware) index position
            pos = (idx == nearest_naive).argmax()
            orig_ts = stock_values.index[pos]
            return orig_ts, float(stock_values.iloc[pos])
        except Exception:
            return None, None

    def _get_chart_period(self, holdings_df) -> str:
        """Get the chart period based on user selection or auto-compute from purchase dates"""
        time_scale = self.chart_time_scale.get()
        if time_scale == "Auto":
            return self._compute_history_period(holdings_df)
        if time_scale == "Since Purchase":
            # Use max period so we have all data, then filter by purchase date in chart
            return self._compute_history_period(holdings_df)
        # Map UI values to yfinance period strings
        period_map = {
            "1M": "1mo", "3M": "3mo", "6M": "6mo",
            "1Y": "1y", "2Y": "2y", "5Y": "5y", "Max": "max"
        }
        return period_map.get(time_scale, "2y")

    def _get_time_filter_start_date(self) -> pd.Timestamp | None:
        """Get the start date for filtering based on selected time scale"""
        time_scale = self.chart_time_scale.get()
        if time_scale in ("Auto", "Since Purchase", "Max"):
            return None  # No filtering needed

        now = pd.Timestamp.now().tz_localize(None)
        days_map = {
            "1M": 30,
            "3M": 90,
            "6M": 180,
            "1Y": 365,
            "2Y": 730,
            "5Y": 1825,
        }
        days = days_map.get(time_scale)
        if days:
            return now - pd.Timedelta(days=days)
        return None

    def _on_chart_hover(self, event):
        """Handle mouse hover over the trend chart to show tooltips"""
        if event.inaxes != self.trend_ax or not self._hover_data:
            if self._hover_annotation and self._hover_annotation.get_visible():
                self._hover_annotation.set_visible(False)
                self.trend_canvas.draw_idle()
            return

        # Find the nearest date to the mouse x position
        x_data = event.xdata
        if x_data is None:
            return

        # Find the closest date in our data
        all_dates = self._hover_data.get('dates', [])
        if not all_dates:
            return

        # Convert matplotlib date number to timestamp for comparison
        try:
            from matplotlib.dates import num2date
            hover_date = pd.Timestamp(num2date(x_data)).tz_localize(None)
        except Exception:
            return

        # Find nearest date by comparing timestamps
        min_dist = float('inf')
        nearest_idx = 0
        for i, d in enumerate(all_dates):
            try:
                # Ensure both are tz-naive for comparison
                d_naive = d.tz_localize(None) if hasattr(d, 'tz_localize') and d.tzinfo else d
                dist = abs((d_naive - hover_date).total_seconds())
                if dist < min_dist:
                    min_dist = dist
                    nearest_idx = i
            except Exception:
                continue

        # Build tooltip text
        date_str = all_dates[nearest_idx].strftime('%Y-%m-%d')
        lines = [f"Date: {date_str}"]

        scale_mode = self.chart_scale_mode.get()
        stock_values = self._hover_data.get('stock_values', {})
        portfolio_total = self._hover_data.get('portfolio_totals', [])

        # Add portfolio total first (only in actual mode)
        if scale_mode == "actual" and portfolio_total and nearest_idx < len(portfolio_total):
            val = portfolio_total[nearest_idx]
            lines.append(f"Portfolio: ${val:,.2f}")

        # Add individual stocks
        for symbol, (name, values) in stock_values.items():
            if nearest_idx < len(values):
                val = values[nearest_idx]
                # Truncate name for tooltip
                display_name = name if len(name) <= 15 else name[:12] + "..."
                if scale_mode == "actual":
                    lines.append(f"{display_name}: ${val:,.2f}")
                elif scale_mode == "percentage":
                    lines.append(f"{display_name}: {val:.1f}%")
                else:
                    lines.append(f"{display_name}: {val:.1f}")

        tooltip_text = '\n'.join(lines)

        # Get y position for tooltip (use the portfolio total or first stock value)
        if scale_mode == "actual" and portfolio_total and nearest_idx < len(portfolio_total):
            y_pos = portfolio_total[nearest_idx]
        elif stock_values:
            first_stock = list(stock_values.values())[0]
            y_pos = first_stock[1][nearest_idx] if nearest_idx < len(first_stock[1]) else event.ydata
        else:
            y_pos = event.ydata

        # Create or update annotation
        if self._hover_annotation is None:
            self._hover_annotation = self.trend_ax.annotate(
                tooltip_text,
                xy=(all_dates[nearest_idx], y_pos),
                xytext=(15, 15), textcoords='offset points',
                fontsize=8,
                color='#f0f6fc',
                bbox=dict(boxstyle='round,pad=0.5', facecolor='#21262d', edgecolor='#30363d', alpha=0.95),
                zorder=100
            )
        else:
            self._hover_annotation.set_text(tooltip_text)
            self._hover_annotation.xy = (all_dates[nearest_idx], y_pos)
            self._hover_annotation.set_visible(True)

        self.trend_canvas.draw_idle()

    def _update_trend_chart(self, holdings_df):
        """Update portfolio trend chart with buy/sell event markers and chart options"""
        self.trend_ax.clear()
        self.trend_ax.set_facecolor("#161b22")

        if holdings_df.empty:
            self.trend_ax.text(0.5, 0.5, "No holdings", ha='center', va='center',
                              color='#8b949e', fontsize=12, transform=self.trend_ax.transAxes)
            self.trend_canvas.draw()
            return

        # Determine history period based on user selection or auto
        new_period = self._get_chart_period(holdings_df)
        if new_period != self.history_period:
            self.history_cache.clear()
            self.history_period = new_period

        # Get chart options
        scale_mode = self.chart_scale_mode.get()  # actual, normalized, percentage
        stack_mode = self.chart_stack_mode.get()  # True/False
        time_scale = self.chart_time_scale.get()
        since_purchase_mode = (time_scale == "Since Purchase")

        # Get time filter start date for fixed time periods (1M, 3M, etc.)
        time_filter_start = self._get_time_filter_start_date()

        # Gather historical data and purchase info for each stock
        all_dates = set()
        stock_histories = {}  # symbol -> (hist DataFrame, shares, purchase_price, name, purchase_date)

        for _, row in holdings_df.iterrows():
            symbol = row['symbol']
            shares = row['shares']
            purchase_price = row['purchase_price']
            purchase_date_str = row.get('purchase_date', '')
            hist = self._get_price_history(symbol)
            if not hist.empty:
                # Normalize index to tz-naive to avoid comparison issues
                if hist.index.tz is not None:
                    hist = hist.copy()
                    hist.index = hist.index.tz_localize(None)

                # Filter by time period (1M, 3M, 6M, 1Y, 2Y, 5Y)
                if time_filter_start is not None:
                    hist = hist[hist.index >= time_filter_start]

                # Filter by purchase date if "Since Purchase" mode is enabled
                if since_purchase_mode and purchase_date_str:
                    try:
                        purchase_ts = pd.Timestamp(purchase_date_str).tz_localize(None)
                        hist = hist[hist.index >= purchase_ts]
                    except Exception:
                        pass  # Keep all data if date parsing fails

                if not hist.empty:
                    name = self._get_stock_name(symbol)
                    stock_histories[symbol] = (hist, shares, purchase_price, name, purchase_date_str)
                    all_dates.update(hist.index.tolist())

        if not all_dates:
            self.trend_ax.text(0.5, 0.5, "No price history cached\nClick 'Refresh Data'", ha='center', va='center',
                              color='#8b949e', fontsize=11, transform=self.trend_ax.transAxes)
            self.trend_canvas.draw()
            return

        # Build portfolio total value series and individual stock series
        all_dates = sorted(all_dates)

        # Calculate raw values for each stock at each date
        stock_raw_values = {}  # symbol -> list of values aligned with all_dates
        for symbol, (hist, shares, purchase_price, name, _) in stock_histories.items():
            values = []
            for date in all_dates:
                if date in hist.index:
                    values.append(hist.loc[date, 'Close'] * shares)
                else:
                    available_dates = hist.index[hist.index <= date]
                    if len(available_dates) > 0:
                        values.append(hist.loc[available_dates[-1], 'Close'] * shares)
                    else:
                        values.append(0)
            stock_raw_values[symbol] = np.array(values)

        # Calculate portfolio total for percentage mode
        portfolio_totals = np.zeros(len(all_dates))
        for symbol, values in stock_raw_values.items():
            portfolio_totals += values

        # Apply scaling based on mode
        stock_scaled_values = {}
        for symbol, raw_values in stock_raw_values.items():
            _, shares, purchase_price, _, _ = stock_histories[symbol]
            if scale_mode == "normalized":
                # Normalize so first value = 100 (relative to purchase price)
                purchase_value = shares * purchase_price
                if purchase_value > 0:
                    stock_scaled_values[symbol] = (raw_values / purchase_value) * 100
                else:
                    stock_scaled_values[symbol] = raw_values
            elif scale_mode == "percentage":
                # Show as percentage of total portfolio
                with np.errstate(divide='ignore', invalid='ignore'):
                    pct_values = np.where(portfolio_totals > 0, (raw_values / portfolio_totals) * 100, 0)
                stock_scaled_values[symbol] = pct_values
            else:  # actual
                stock_scaled_values[symbol] = raw_values

        # Store data for hover tooltips
        self._hover_data = {
            'dates': all_dates,
            'portfolio_totals': list(portfolio_totals),
            'stock_values': {
                symbol: (stock_histories[symbol][3], list(stock_scaled_values[symbol]))
                for symbol in stock_scaled_values
            }
        }

        # Reset hover annotation for fresh chart
        self._hover_annotation = None

        # Modern color palette for individual stocks
        modern_colors = [
            '#58a6ff',  # Blue (portfolio)
            '#3fb950',  # Green
            '#a371f7',  # Purple
            '#f78166',  # Orange
            '#79c0ff',  # Cyan
            '#d2a8ff',  # Light purple
            '#7ee787',  # Light green
            '#ffa657',  # Light orange
            '#ff7b72',  # Red
            '#a5d6ff',  # Light blue
            '#ffd93d',  # Yellow
        ]

        stock_value_series = {}  # For buy/sell markers
        symbols_ordered = list(stock_histories.keys())

        if stack_mode and scale_mode != "normalized":
            # Stacked area chart
            stacked_data = np.zeros((len(symbols_ordered), len(all_dates)))
            labels = []
            colors_list = []

            for i, symbol in enumerate(symbols_ordered):
                stacked_data[i] = stock_scaled_values[symbol]
                name = stock_histories[symbol][3]
                display_name = name if len(name) <= 20 else name[:17] + "..."
                labels.append(display_name)
                colors_list.append(modern_colors[(i + 1) % len(modern_colors)])

                # Store for buy/sell markers (use raw values for markers)
                hist, shares, _, _, _ = stock_histories[symbol]
                stock_value_series[symbol] = pd.Series(stock_raw_values[symbol], index=all_dates)

            # Create stacked area plot
            self.trend_ax.stackplot(all_dates, stacked_data, labels=labels, colors=colors_list, alpha=0.7)
        else:
            # Overlay mode (lines) - also show portfolio total in actual mode
            if scale_mode == "actual":
                # Plot portfolio total
                portfolio_values = portfolio_totals
                self.trend_ax.fill_between(all_dates, portfolio_values, alpha=0.2, color='#58a6ff')
                self.trend_ax.plot(all_dates, portfolio_values, linewidth=2, color='#58a6ff', label='Portfolio Total')

            # Plot individual stocks
            chart_end = max(all_dates)
            for i, symbol in enumerate(symbols_ordered):
                hist, shares, purchase_price, name, _ = stock_histories[symbol]
                scaled_values = stock_scaled_values[symbol]
                display_name = name if len(name) <= 20 else name[:17] + "..."
                color = modern_colors[(i + 1) % len(modern_colors)]

                self.trend_ax.plot(all_dates, scaled_values, linewidth=1.5, alpha=0.8,
                                  color=color, label=display_name, linestyle='--' if scale_mode == "actual" else '-')

                # Store for buy/sell markers (use raw values)
                stock_value_series[symbol] = pd.Series(stock_raw_values[symbol], index=all_dates)

                # Mark the end of data for any stock whose history ends before the chart edge
                stock_end = hist.index[-1]
                try:
                    gap_days = (pd.Timestamp(chart_end).tz_localize(None) - pd.Timestamp(stock_end).tz_localize(None)).days
                except Exception:
                    gap_days = 0
                if gap_days > 3 and scale_mode == "actual":
                    end_idx = all_dates.index(stock_end) if stock_end in all_dates else -1
                    if end_idx >= 0:
                        end_val = float(scaled_values[end_idx])
                        self.trend_ax.plot([stock_end], [end_val], marker='o', color=color,
                                           markersize=7, zorder=7, linestyle='', alpha=0.9)
                        short_name = name[:8] + "..." if len(name) > 10 else name
                        self.trend_ax.annotate(
                            f'{short_name}\nlast data\n{pd.Timestamp(stock_end).strftime("%m/%d/%y")}',
                            xy=(stock_end, end_val),
                            xytext=(6, 0), textcoords='offset points',
                            fontsize=6, color=color, alpha=0.8, va='center'
                        )

        # Only show buy/sell markers in actual mode (they don't make sense in normalized/percentage)
        if scale_mode == "actual" and not stack_mode:
            # --- Buy markers (▲ green) from holdings purchase dates ---
            buy_plotted = set()
            for _, row in holdings_df.iterrows():
                symbol = row['symbol']
                purchase_date = row.get('purchase_date')
                if not purchase_date or symbol not in stock_value_series:
                    continue
                key = (symbol, str(purchase_date))
                if key in buy_plotted:
                    continue
                buy_plotted.add(key)
                ts, val = self._find_value_at_date(stock_value_series[symbol], str(purchase_date))
                if ts is not None:
                    name = stock_histories[symbol][3]
                    short_name = name[:8] if len(name) > 8 else name
                    self.trend_ax.plot([ts], [val], marker='^', color='#3fb950',
                                       markersize=10, zorder=6, linestyle='')
                    self.trend_ax.annotate(f'Buy\n{short_name}', xy=(ts, val),
                                           xytext=(0, 10), textcoords='offset points',
                                           fontsize=7, color='#3fb950', ha='center')

            # --- Sell markers (▼ red) from stock_transactions ---
            try:
                pid = self.selected_portfolio_id if self.selected_portfolio_id and self.selected_portfolio_id != -1 else None
                sell_df = self.data_manager.get_stock_transactions(
                    portfolio_id=pid, transaction_type='sell'
                )
                for _, txn in sell_df.iterrows():
                    symbol = txn['symbol']
                    sell_date = txn.get('transaction_date')
                    if not sell_date or symbol not in stock_value_series:
                        continue
                    # Use the sell price * shares_sold as the y position
                    shares_sold = txn['shares']
                    price = txn['price_per_share']
                    sell_val = shares_sold * price
                    ts, _ = self._find_value_at_date(stock_value_series[symbol], str(sell_date))
                    if ts is not None:
                        name = stock_histories.get(symbol, (None, None, None, symbol, None))[3]
                        short_name = name[:8] if len(name) > 8 else name
                        self.trend_ax.plot([ts], [sell_val], marker='v', color='#f85149',
                                           markersize=10, zorder=6, linestyle='')
                        self.trend_ax.annotate(f'Sell\n{short_name}', xy=(ts, sell_val),
                                               xytext=(0, -18), textcoords='offset points',
                                               fontsize=7, color='#f85149', ha='center')
            except Exception as e:
                self.logger.error(f"Error plotting sell markers: {e}")

        # Modern styling
        text_color = '#f0f6fc'
        self.trend_ax.set_xlabel("Date", fontsize=10, color=text_color)

        # Set y-axis label based on scale mode
        scale_mode = self.chart_scale_mode.get()
        if scale_mode == "normalized":
            self.trend_ax.set_ylabel("Value (100 = Purchase)", fontsize=10, color=text_color)
            self.trend_ax.yaxis.set_major_formatter(
                plt.FuncFormatter(lambda x, p: f'{x:.0f}')
            )
        elif scale_mode == "percentage":
            self.trend_ax.set_ylabel("% of Portfolio", fontsize=10, color=text_color)
            self.trend_ax.yaxis.set_major_formatter(
                plt.FuncFormatter(lambda x, p: f'{x:.1f}%')
            )
        else:
            self.trend_ax.set_ylabel("Value ($)", fontsize=10, color=text_color)
            self.trend_ax.yaxis.set_major_formatter(
                plt.FuncFormatter(lambda x, p: f'${x:,.0f}')
            )

        self.trend_ax.tick_params(colors=text_color, labelsize=9)
        for spine in self.trend_ax.spines.values():
            spine.set_color('#30363d')

        legend = self.trend_ax.legend(loc='upper left', fontsize=8, framealpha=0.9,
                                      facecolor='#161b22', edgecolor='#30363d')
        for text in legend.get_texts():
            text.set_color(text_color)

        self.trend_fig.autofmt_xdate()
        self.trend_canvas.draw()

    def _on_refresh_clicked(self):
        """Handle refresh button click - fetch live data from API"""
        if is_api_queries_disabled():
            self.logger.info("API queries disabled (offline mode)")
            return

        self._refresh_btn.config(state='disabled')
        holdings_df = self._get_holdings_df()
        symbols = holdings_df['symbol'].unique().tolist() if not holdings_df.empty else []

        if not symbols:
            self._refresh_btn.config(state='normal')
            return

        # Invalidate any in-flight background fetch
        self._fetch_gen += 1
        my_gen = self._fetch_gen

        # Kick off background fetch for live data
        self._show_progress(0, len(symbols) * 2, f"Fetching live data (0/{len(symbols) * 2})...")
        threading.Thread(
            target=self._fetch_live_data_bg,
            args=(holdings_df, symbols, my_gen),
            daemon=True
        ).start()

    def _update_last_refresh_label(self):
        """Update the last refresh label with timestamp from profile and show outdated warning if needed"""
        last_refresh = self.data_manager.get_profile_value('stock_holdings_last_refresh')
        is_outdated = True  # Default to outdated if no refresh timestamp

        if last_refresh:
            try:
                dt = datetime.fromisoformat(last_refresh)
                formatted = dt.strftime('%Y-%m-%d %H:%M')
                self._last_refresh_label.config(text=f"Last refresh: {formatted}")

                # Check if data is more than 24 hours old
                hours_old = (datetime.now() - dt).total_seconds() / 3600
                is_outdated = hours_old > 24

                if hours_old > 24:
                    days = int(hours_old / 24)
                    self._outdated_label.config(
                        text=f"⚠ Prices are {days} day{'s' if days > 1 else ''} old. Click 'Refresh Data' to update."
                    )
            except Exception:
                self._last_refresh_label.config(text="Last refresh: Unknown")
        else:
            self._last_refresh_label.config(text="Last refresh: Never")
            self._outdated_label.config(text="⚠ No price data cached. Click 'Refresh Data' to fetch current prices.")

        # Show/hide outdated warning
        if is_outdated:
            self._outdated_frame.pack(fill='x', pady=(5, 0))
        else:
            self._outdated_frame.pack_forget()

    def update_display(self):
        """Refresh all displays using cached data only. Use Refresh button to fetch live data."""
        self.logger.debug("Entered")
        self._ensure_ui_created()

        # Invalidate any in-flight background fetch
        self._fetch_gen += 1
        my_gen = self._fetch_gen

        self._update_portfolio_combo()
        self._update_last_refresh_label()
        holdings_df = self._get_holdings_df()
        symbols = holdings_df['symbol'].unique().tolist() if not holdings_df.empty else []

        self.logger.info(f"update_display: gen={my_gen}, portfolio_id={self.selected_portfolio_id}, {len(symbols)} symbol(s): {symbols}")

        # Recompute history period and clear stale history if it changed
        if symbols:
            new_period = self._compute_history_period(holdings_df)
            if new_period != self.history_period:
                self.logger.info(f"History period changed: {self.history_period} → {new_period}, clearing history cache")
                self.history_cache.clear()
                self.history_period = new_period
            # Pre-populate memory caches from database (fast, no API calls)
            self._prefetch_from_disk(symbols)

        # Render immediately with whatever is already cached
        self._update_summary(holdings_df)
        self._update_pie_chart(holdings_df)
        self._update_trend_chart(holdings_df)
        self._hide_progress()
