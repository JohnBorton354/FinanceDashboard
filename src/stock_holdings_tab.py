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
from datetime import datetime, timedelta
from typing import Callable
from Logger import Logger
from stock_cache import rate_limited_ticker
from scaling import FontSizes, get_scaled_font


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

        # Price cache
        self.price_cache = {}
        self.history_cache = {}

        # Period for charts
        self.period_var = tk.StringVar(value="3mo")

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

        # Period selector
        period_frame = ttk.Frame(summary_frame)
        period_frame.pack(fill='x', pady=(10, 0))

        ttk.Label(period_frame, text="Chart Period:").pack(side='left', padx=(0, 10))
        periods = [("1 Week", "5d"), ("1 Month", "1mo"), ("3 Months", "3mo"),
                  ("6 Months", "6mo"), ("1 Year", "1y"), ("5 Years", "5y")]
        for label, value in periods:
            ttk.Radiobutton(period_frame, text=label, variable=self.period_var, value=value,
                           command=self._on_period_change).pack(side='left', padx=5)

    def _create_charts_section(self, parent):
        """Create charts area"""
        # Paned window for charts
        paned = ttk.PanedWindow(parent, orient='horizontal')
        paned.pack(fill='both', expand=True)

        # Left - Portfolio pie chart
        pie_frame = ttk.LabelFrame(paned, text="Portfolio Allocation", padding=5)
        paned.add(pie_frame, weight=1)

        self.pie_fig, self.pie_ax = plt.subplots(figsize=(5, 4))
        self.pie_fig.patch.set_facecolor("#1e1e1e")
        self.pie_ax.set_facecolor("#1e1e1e")
        self.pie_canvas = FigureCanvasTkAgg(self.pie_fig, pie_frame)
        self.pie_canvas.get_tk_widget().pack(fill='both', expand=True)

        # Right - Portfolio trend chart
        trend_frame = ttk.LabelFrame(paned, text="Portfolio Value Trend", padding=5)
        paned.add(trend_frame, weight=2)

        self.trend_fig, self.trend_ax = plt.subplots(figsize=(8, 4))
        self.trend_fig.patch.set_facecolor("#1e1e1e")
        self.trend_ax.set_facecolor("#1e1e1e")
        self.trend_canvas = FigureCanvasTkAgg(self.trend_fig, trend_frame)
        self.trend_canvas.get_tk_widget().pack(fill='both', expand=True)

    def _on_period_change(self):
        """Handle period selection change"""
        self.history_cache.clear()
        self.update_display()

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

    def _get_current_price(self, symbol: str) -> float:
        """Get current price for a symbol"""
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

    def _get_price_history(self, symbol: str) -> pd.DataFrame:
        """Get historical prices for a symbol"""
        cache_key = f"{symbol}_{self.period_var.get()}"
        if cache_key in self.history_cache:
            return self.history_cache[cache_key]

        try:
            ticker = rate_limited_ticker(symbol)
            hist = ticker.history(period=self.period_var.get())
            self.history_cache[cache_key] = hist
            return hist
        except Exception as e:
            self.logger.error(f"Error getting history for {symbol}: {e}")
            return pd.DataFrame()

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

        # Update labels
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

    def _update_pie_chart(self, holdings_df):
        """Update portfolio allocation pie chart"""
        self.pie_ax.clear()
        self.pie_ax.set_facecolor("#1e1e1e")

        if holdings_df.empty:
            self.pie_ax.text(0.5, 0.5, "No holdings", ha='center', va='center',
                            color='wheat', fontsize=12, transform=self.pie_ax.transAxes)
            self.pie_canvas.draw()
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
            return

        # Create pie chart
        colors = plt.cm.tab10(np.linspace(0, 1, len(symbols)))
        wedges, texts, autotexts = self.pie_ax.pie(
            values, labels=symbols, autopct='%1.1f%%',
            colors=colors, textprops={'color': 'wheat', 'fontsize': 9}
        )

        for autotext in autotexts:
            autotext.set_color('white')
            autotext.set_fontsize(8)

        self.pie_fig.tight_layout()
        self.pie_canvas.draw()

    def _update_trend_chart(self, holdings_df):
        """Update portfolio trend chart"""
        self.trend_ax.clear()
        self.trend_ax.set_facecolor("#1e1e1e")

        if holdings_df.empty:
            self.trend_ax.text(0.5, 0.5, "No holdings", ha='center', va='center',
                              color='wheat', fontsize=12, transform=self.trend_ax.transAxes)
            self.trend_canvas.draw()
            return

        # Get historical data for each holding
        all_dates = set()
        stock_histories = {}

        for _, row in holdings_df.iterrows():
            symbol = row['symbol']
            shares = row['shares']
            hist = self._get_price_history(symbol)

            if not hist.empty:
                stock_histories[symbol] = (hist, shares)
                all_dates.update(hist.index.tolist())

        if not all_dates:
            self.trend_ax.text(0.5, 0.5, "No historical data", ha='center', va='center',
                              color='wheat', fontsize=12, transform=self.trend_ax.transAxes)
            self.trend_canvas.draw()
            return

        # Create combined portfolio value series
        all_dates = sorted(all_dates)
        portfolio_values = []

        for date in all_dates:
            total = 0
            for symbol, (hist, shares) in stock_histories.items():
                if date in hist.index:
                    total += hist.loc[date, 'Close'] * shares
                else:
                    # Use nearest available price
                    available_dates = hist.index[hist.index <= date]
                    if len(available_dates) > 0:
                        nearest_date = available_dates[-1]
                        total += hist.loc[nearest_date, 'Close'] * shares
            portfolio_values.append(total)

        # Plot portfolio trend
        self.trend_ax.fill_between(all_dates, portfolio_values, alpha=0.3, color='#4a90e2')
        self.trend_ax.plot(all_dates, portfolio_values, linewidth=2, color='#4a90e2', label='Portfolio')

        # Plot individual stock trends
        colors = plt.cm.tab10(np.linspace(0, 1, len(stock_histories)))
        for i, (symbol, (hist, shares)) in enumerate(stock_histories.items()):
            stock_values = hist['Close'] * shares
            self.trend_ax.plot(hist.index, stock_values, linewidth=1.5, alpha=0.7,
                              color=colors[i], label=symbol, linestyle='--')

        # Styling
        self.trend_ax.set_xlabel("Date", fontsize=10, color='wheat')
        self.trend_ax.set_ylabel("Value ($)", fontsize=10, color='wheat')
        self.trend_ax.tick_params(colors='wheat', labelsize=9)
        for spine in self.trend_ax.spines.values():
            spine.set_color('wheat')

        # Legend
        legend = self.trend_ax.legend(loc='upper left', fontsize=8, framealpha=0.9)
        for text in legend.get_texts():
            text.set_color('wheat')

        # Format y-axis as currency
        self.trend_ax.yaxis.set_major_formatter(
            plt.FuncFormatter(lambda x, p: f'${x:,.0f}')
        )

        self.trend_fig.autofmt_xdate()
        self.trend_fig.tight_layout()
        self.trend_canvas.draw()

    def update_display(self):
        """Refresh all displays"""
        self.logger.debug("Entered")

        # Update portfolio dropdown
        self._update_portfolio_combo()

        # Get holdings based on selected portfolio
        if self.selected_portfolio_id is None:
            # All holdings
            holdings_df = self.data_manager.get_stock_holdings_df()
        elif self.selected_portfolio_id == -1:
            # Unassigned holdings
            holdings_df = self.data_manager.get_portfolio_holdings(None)
        else:
            # Specific portfolio
            holdings_df = self.data_manager.get_portfolio_holdings(self.selected_portfolio_id)

        # Update all components
        self._update_summary(holdings_df)
        self._update_pie_chart(holdings_df)
        self._update_trend_chart(holdings_df)
