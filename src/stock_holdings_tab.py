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
from stock_cache import rate_limited_ticker, get_cache
from scaling import FontSizes, get_scaled_font, scaled_figsize


class StockHoldingsTab:
    """Tab showing portfolio holdings and performance trends"""

    def __init__(self, notebook, data_manager, refresh_callback: Callable):
        self.initialized = False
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

        # History period derived from holding dates; updated before each chart render
        self.history_period = "2y"

        # Background fetch generation counter — incremented on each update_display()
        # so stale background threads know to abort
        self._fetch_gen = 0

        # Portfolio selection
        self.selected_portfolio_id = None  # None means "All Holdings"
        self.portfolio_var = tk.StringVar(value="All Holdings")

        # Create UI
        self._create_layout()

        # Initial load
        self.update_display()
        self.initialized = True

    def _create_layout(self):
        """Create the tab layout"""
        # Main container
        main_frame = ttk.Frame(self.frame, padding=10)
        main_frame.pack(fill='both', expand=True)

        # Top section - Portfolio summary
        self._create_summary_section(main_frame)

        # Middle section - Charts
        self._create_charts_section(main_frame)

    def _create_summary_section(self, parent):
        """Create portfolio summary cards"""
        summary_frame = ttk.Frame(parent)
        summary_frame.pack(fill='x', pady=(0, 10))

        # Portfolio selector row
        portfolio_select_frame = ttk.Frame(summary_frame)
        portfolio_select_frame.pack(fill='x', pady=(0, 10))

        ttk.Label(portfolio_select_frame, text="Portfolio:", font=get_scaled_font('Segoe UI', FontSizes.NORMAL, 'bold')).pack(side='left', padx=(0, 10))
        self.portfolio_combo = ttk.Combobox(portfolio_select_frame, textvariable=self.portfolio_var,
                                            state='readonly', width=25)
        self.portfolio_combo.pack(side='left', padx=(0, 10))
        self.portfolio_combo.bind('<<ComboboxSelected>>', self._on_portfolio_selected)

        # Summary cards
        cards_frame = ttk.Frame(summary_frame)
        cards_frame.pack(fill='x')

        # Total Value card
        self.total_value_frame = ttk.LabelFrame(cards_frame, text="Total Portfolio Value", padding=10)
        self.total_value_frame.pack(side='left', fill='both', expand=True, padx=(0, 5))
        self.total_value_label = ttk.Label(self.total_value_frame, text="$0.00",
                                           font=get_scaled_font('Segoe UI', FontSizes.HEADER, 'bold'), foreground='#6bcf7f')
        self.total_value_label.pack()

        # Total Cost card
        self.total_cost_frame = ttk.LabelFrame(cards_frame, text="Total Cost Basis", padding=10)
        self.total_cost_frame.pack(side='left', fill='both', expand=True, padx=5)
        self.total_cost_label = ttk.Label(self.total_cost_frame, text="$0.00",
                                          font=get_scaled_font('Segoe UI', FontSizes.HEADER, 'bold'), foreground='wheat')
        self.total_cost_label.pack()

        # Total Gain/Loss card
        self.gain_loss_frame = ttk.LabelFrame(cards_frame, text="Total Gain/Loss", padding=10)
        self.gain_loss_frame.pack(side='left', fill='both', expand=True, padx=5)
        self.gain_loss_label = ttk.Label(self.gain_loss_frame, text="$0.00 (0%)",
                                         font=get_scaled_font('Segoe UI', FontSizes.HEADER, 'bold'), foreground='wheat')
        self.gain_loss_label.pack()

        # Cash Balance card (shown when a portfolio with cash is selected)
        self.cash_frame = ttk.LabelFrame(cards_frame, text="Portfolio Cash", padding=10)
        self.cash_label = ttk.Label(self.cash_frame, text="$0.00",
                                    font=get_scaled_font('Segoe UI', FontSizes.HEADER, 'bold'), foreground='#87ceeb')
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
        """Create charts area"""
        # Paned window for charts
        paned = ttk.PanedWindow(parent, orient='horizontal')
        paned.pack(fill='both', expand=True)

        # Left - Portfolio pie chart
        pie_frame = ttk.LabelFrame(paned, text="Portfolio Allocation", padding=5)
        paned.add(pie_frame, weight=2)

        self.pie_fig, self.pie_ax = plt.subplots(figsize=scaled_figsize(3.5, 3.5))
        self.pie_fig.patch.set_facecolor("#1e1e1e")
        self.pie_ax.set_facecolor("#1e1e1e")
        self.pie_canvas = FigureCanvasTkAgg(self.pie_fig, pie_frame)
        pie_widget = self.pie_canvas.get_tk_widget()
        # Remove default size constraints so widget expands to fill container
        pie_widget.configure(width=0, height=0)
        pie_widget.pack(fill='both', expand=True)
        pie_widget.bind('<Configure>', lambda e: self._on_pie_chart_resize(e))

        # Right - Portfolio trend chart
        trend_frame = ttk.LabelFrame(paned, text="Portfolio Value Trend", padding=5)
        paned.add(trend_frame, weight=3)

        self.trend_fig, self.trend_ax = plt.subplots(figsize=scaled_figsize(8, 4))
        self.trend_fig.patch.set_facecolor("#1e1e1e")
        self.trend_ax.set_facecolor("#1e1e1e")
        self.trend_canvas = FigureCanvasTkAgg(self.trend_fig, trend_frame)
        trend_widget = self.trend_canvas.get_tk_widget()
        # Remove default size constraints so widget expands to fill container
        trend_widget.configure(width=0, height=0)
        trend_widget.pack(fill='both', expand=True)
        trend_widget.bind('<Configure>', lambda e: self._on_trend_chart_resize(e))

    def _on_pie_chart_resize(self, event):
        """Handle pie chart resize to fill container"""
        if event.width > 50 and event.height > 50:
            self.pie_fig.set_size_inches(
                event.width / self.pie_fig.dpi,
                event.height / self.pie_fig.dpi,
                forward=False
            )
            # Pie chart needs room for legend at bottom
            self.pie_fig.subplots_adjust(left=0.05, right=0.95, top=0.95, bottom=0.15)
            self.pie_canvas.draw_idle()

    def _on_trend_chart_resize(self, event):
        """Handle trend chart resize to fill container"""
        if event.width > 50 and event.height > 50:
            self.trend_fig.set_size_inches(
                event.width / self.trend_fig.dpi,
                event.height / self.trend_fig.dpi,
                forward=False
            )
            self.trend_fig.subplots_adjust(left=0.08, right=0.95, top=0.95, bottom=0.12)
            self.trend_canvas.draw_idle()

    def _fit_pie_chart_to_container(self):
        """Ensure pie chart fills its container after drawing"""
        try:
            widget = self.pie_canvas.get_tk_widget()
            w, h = widget.winfo_width(), widget.winfo_height()
            if w > 50 and h > 50:
                self.pie_fig.set_size_inches(w / self.pie_fig.dpi, h / self.pie_fig.dpi, forward=False)
                self.pie_fig.subplots_adjust(left=0.05, right=0.95, top=0.95, bottom=0.15)
                self.pie_canvas.draw_idle()
        except Exception:
            pass

    def _fit_trend_chart_to_container(self):
        """Ensure trend chart fills its container after drawing"""
        try:
            widget = self.trend_canvas.get_tk_widget()
            w, h = widget.winfo_width(), widget.winfo_height()
            if w > 50 and h > 50:
                self.trend_fig.set_size_inches(w / self.trend_fig.dpi, h / self.trend_fig.dpi, forward=False)
                self.trend_fig.subplots_adjust(left=0.08, right=0.95, top=0.95, bottom=0.12)
                self.trend_canvas.draw_idle()
        except Exception:
            pass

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

    def _get_current_price(self, symbol: str) -> float:
        """Return price from memory cache only. Live fetching happens in background."""
        return self.price_cache.get(symbol, 0)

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
            if symbol not in self.price_cache:
                data = cache.get_any_fundamentals(symbol)
                if data:
                    price = data.get('currentPrice') or data.get('regularMarketPrice') or 0
                    if price:
                        self.price_cache[symbol] = float(price)
                        prices_loaded += 1

            cache_key = f"{symbol}_{self.history_period}"
            if cache_key not in self.history_cache:
                prices = cache.get_price_history(symbol)
                if prices:
                    try:
                        df = pd.DataFrame(
                            list(prices.values()),
                            index=pd.to_datetime(list(prices.keys())),
                            columns=['Close']
                        )
                        self.history_cache[cache_key] = df.sort_index()
                        histories_loaded += 1
                    except Exception:
                        pass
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

    def _update_summary(self, holdings_df):
        """Update portfolio summary cards"""
        total_value = 0
        total_cost = 0

        for _, row in holdings_df.iterrows():
            symbol = row['symbol']
            shares = row['shares']
            purchase_price = row['purchase_price']

            current_price = self._get_current_price(symbol)
            total_value += shares * current_price
            total_cost += shares * purchase_price

        gain_loss = total_value - total_cost
        gain_loss_pct = (gain_loss / total_cost * 100) if total_cost > 0 else 0

        self.total_value_label.config(text=f"${total_value:,.2f}")
        self.total_cost_label.config(text=f"${total_cost:,.2f}")

        if gain_loss >= 0:
            self.gain_loss_label.config(
                text=f"+${gain_loss:,.2f} (+{gain_loss_pct:.1f}%)",
                foreground='#6bcf7f'
            )
        else:
            self.gain_loss_label.config(
                text=f"-${abs(gain_loss):,.2f} ({gain_loss_pct:.1f}%)",
                foreground='#ff6b6b'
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
        self.pie_ax.set_facecolor("#1e1e1e")

        if holdings_df.empty:
            self.pie_ax.text(0.5, 0.5, "No holdings", ha='center', va='center',
                            color='wheat', fontsize=12, transform=self.pie_ax.transAxes)
            self.pie_canvas.draw()
            self.frame.after(100, self._fit_pie_chart_to_container)
            return

        # Calculate values
        symbols = []
        values = []

        for _, row in holdings_df.iterrows():
            symbol = row['symbol']
            shares = row['shares']
            current_price = self._get_current_price(symbol)
            value = shares * current_price
            if value > 0:
                symbols.append(symbol)
                values.append(value)

        if not values:
            self.pie_ax.text(0.5, 0.5, "No value data", ha='center', va='center',
                            color='wheat', fontsize=12, transform=self.pie_ax.transAxes)
            self.pie_canvas.draw()
            self.frame.after(100, self._fit_pie_chart_to_container)
            return

        # Create pie chart — legend instead of outer labels to prevent clipping
        colors = plt.cm.tab10(np.linspace(0, 1, len(symbols)))
        wedges, _, autotexts = self.pie_ax.pie(
            values, autopct='%1.1f%%',
            colors=colors, textprops={'color': 'white', 'fontsize': 8},
            pctdistance=0.75
        )
        for autotext in autotexts:
            autotext.set_fontsize(7)

        self.pie_ax.legend(wedges, symbols, loc='lower center',
                           bbox_to_anchor=(0.5, -0.05), ncol=max(1, len(symbols) // 3),
                           fontsize=7, framealpha=0.2,
                           labelcolor='wheat', handlelength=1)
        self.pie_fig.subplots_adjust(left=0.05, right=0.95, top=0.95, bottom=0.15)
        self.pie_canvas.draw()
        self.frame.after(100, self._fit_pie_chart_to_container)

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

    def _update_trend_chart(self, holdings_df):
        """Update portfolio trend chart with buy/sell event markers"""
        self.trend_ax.clear()
        self.trend_ax.set_facecolor("#1e1e1e")

        if holdings_df.empty:
            self.trend_ax.text(0.5, 0.5, "No holdings", ha='center', va='center',
                              color='wheat', fontsize=12, transform=self.trend_ax.transAxes)
            self.trend_canvas.draw()
            self.frame.after(100, self._fit_trend_chart_to_container)
            return

        # Determine history period to cover all purchase dates
        new_period = self._compute_history_period(holdings_df)
        if new_period != self.history_period:
            self.history_cache.clear()
            self.history_period = new_period

        # Gather historical data
        all_dates = set()
        stock_histories = {}

        for _, row in holdings_df.iterrows():
            symbol = row['symbol']
            shares = row['shares']
            hist = self._get_price_history(symbol)
            if not hist.empty:
                # Normalize index to tz-naive to avoid comparison issues
                if hist.index.tz is not None:
                    hist = hist.copy()
                    hist.index = hist.index.tz_localize(None)
                stock_histories[symbol] = (hist, shares)
                all_dates.update(hist.index.tolist())

        if not all_dates:
            self.trend_ax.text(0.5, 0.5, "No historical data", ha='center', va='center',
                              color='wheat', fontsize=12, transform=self.trend_ax.transAxes)
            self.trend_canvas.draw()
            self.frame.after(100, self._fit_trend_chart_to_container)
            return

        # Build portfolio total value series
        all_dates = sorted(all_dates)
        portfolio_values = []
        for date in all_dates:
            total = 0
            for symbol, (hist, shares) in stock_histories.items():
                if date in hist.index:
                    total += hist.loc[date, 'Close'] * shares
                else:
                    available_dates = hist.index[hist.index <= date]
                    if len(available_dates) > 0:
                        total += hist.loc[available_dates[-1], 'Close'] * shares
            portfolio_values.append(total)

        # Plot portfolio total
        self.trend_ax.fill_between(all_dates, portfolio_values, alpha=0.3, color='#4a90e2')
        self.trend_ax.plot(all_dates, portfolio_values, linewidth=2, color='#4a90e2', label='Portfolio')

        # Plot individual stock lines and collect per-symbol value series for markers
        colors = plt.cm.tab10(np.linspace(0, 1, len(stock_histories)))
        stock_value_series = {}
        chart_end = max(all_dates)
        for i, (symbol, (hist, shares)) in enumerate(stock_histories.items()):
            stock_values = hist['Close'] * shares
            stock_value_series[symbol] = stock_values
            color = colors[i]
            self.trend_ax.plot(hist.index, stock_values, linewidth=1.5, alpha=0.7,
                              color=color, label=symbol, linestyle='--')

            # Mark the end of data for any stock whose history ends before the chart edge
            stock_end = hist.index[-1]
            try:
                gap_days = (pd.Timestamp(chart_end).tz_localize(None) - pd.Timestamp(stock_end).tz_localize(None)).days
            except Exception:
                gap_days = 0
            if gap_days > 3:
                end_val = float(stock_values.iloc[-1])
                self.trend_ax.plot([stock_end], [end_val], marker='o', color=color,
                                   markersize=7, zorder=7, linestyle='', alpha=0.9)
                self.trend_ax.annotate(
                    f'{symbol}\nlast data\n{pd.Timestamp(stock_end).strftime("%m/%d/%y")}',
                    xy=(stock_end, end_val),
                    xytext=(6, 0), textcoords='offset points',
                    fontsize=6, color=color, alpha=0.8, va='center'
                )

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
                self.trend_ax.plot([ts], [val], marker='^', color='#6bcf7f',
                                   markersize=10, zorder=6, linestyle='')
                self.trend_ax.annotate(f'Buy\n{symbol}', xy=(ts, val),
                                       xytext=(0, 10), textcoords='offset points',
                                       fontsize=7, color='#6bcf7f', ha='center')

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
                    self.trend_ax.plot([ts], [sell_val], marker='v', color='#ff6b6b',
                                       markersize=10, zorder=6, linestyle='')
                    self.trend_ax.annotate(f'Sell\n{symbol}', xy=(ts, sell_val),
                                           xytext=(0, -18), textcoords='offset points',
                                           fontsize=7, color='#ff6b6b', ha='center')
        except Exception as e:
            self.logger.error(f"Error plotting sell markers: {e}")

        # Styling
        self.trend_ax.set_xlabel("Date", fontsize=10, color='wheat')
        self.trend_ax.set_ylabel("Value ($)", fontsize=10, color='wheat')
        self.trend_ax.tick_params(colors='wheat', labelsize=9)
        for spine in self.trend_ax.spines.values():
            spine.set_color('wheat')

        legend = self.trend_ax.legend(loc='upper left', fontsize=8, framealpha=0.9)
        for text in legend.get_texts():
            text.set_color('wheat')

        self.trend_ax.yaxis.set_major_formatter(
            plt.FuncFormatter(lambda x, p: f'${x:,.0f}')
        )

        self.trend_fig.autofmt_xdate()
        self.trend_fig.subplots_adjust(left=0.08, right=0.95, top=0.95, bottom=0.12)
        self.trend_canvas.draw()
        self.frame.after(100, self._fit_trend_chart_to_container)

    def update_display(self):
        """Refresh all displays. Renders cached data immediately, then fetches live data."""
        self.logger.debug("Entered")

        # Invalidate any in-flight background fetch
        self._fetch_gen += 1
        my_gen = self._fetch_gen

        self._update_portfolio_combo()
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
            # Pre-populate memory caches from disk (fast, no API calls)
            self._prefetch_from_disk(symbols)

        # Render immediately with whatever is already cached
        self._update_summary(holdings_df)
        self._update_pie_chart(holdings_df)
        self._update_trend_chart(holdings_df)

        if not symbols:
            self._hide_progress()
            return

        # Kick off background fetch for live data
        self._show_progress(0, len(symbols) * 2, f"Fetching live data (0/{len(symbols) * 2})...")
        threading.Thread(
            target=self._fetch_live_data_bg,
            args=(holdings_df, symbols, my_gen),
            daemon=True
        ).start()
