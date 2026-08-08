"""
Crypto Discovery Tab
Allows users to search for cryptocurrencies, view price history, and add to holdings.
"""

import tkinter as tk
from tkinter import ttk
import ttkbootstrap as tb
from ttkbootstrap.widgets import DateEntry
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Callable, Dict, List, Optional
import threading

from Logger import Logger
from utils import show_info, show_warning, show_error, bind_date_autoformat
from crypto_cache import (
    get_cache, fetch_top_cryptos, fetch_price_history,
    calculate_period_change, is_shutting_down, batch_fetch_price_history,
    is_crypto_api_disabled
)
from scaling import FontSizes, get_scaled_font, scaled_dialog_size
# SettingsTab imported late in _start_preload to avoid circular import


# Crypto categories for filtering
CRYPTO_CATEGORIES = [
    'All', 'Layer 1', 'DeFi', 'Gaming', 'Meme', 'Stablecoin',
    'NFT', 'Exchange', 'Privacy', 'Storage', 'Oracle', 'Other'
]

# Market cap ranges for filtering
MCAP_RANGES = [
    'All',
    'Large (>$10B)',
    'Mid ($1B-$10B)',
    'Small ($100M-$1B)',
    'Micro (<$100M)'
]

# Map CoinGecko categories to simplified categories
CATEGORY_KEYWORDS = {
    'Layer 1': ['layer-1', 'smart-contract', 'ethereum', 'solana', 'cardano', 'avalanche'],
    'DeFi': ['defi', 'decentralized-finance', 'lending', 'dex', 'yield', 'amm'],
    'Gaming': ['gaming', 'play-to-earn', 'metaverse', 'virtual-world'],
    'Meme': ['meme', 'doge', 'shiba', 'pepe'],
    'Stablecoin': ['stablecoin', 'usd-coin', 'tether', 'dai'],
    'NFT': ['nft', 'non-fungible'],
    'Exchange': ['exchange', 'cex', 'binance', 'ftx'],
    'Privacy': ['privacy', 'monero', 'zcash'],
    'Storage': ['storage', 'filecoin', 'arweave'],
    'Oracle': ['oracle', 'chainlink'],
}


def _format_mcap(value) -> str:
    """Format a raw market cap number into a compact string like '2.5T' or '850B'."""
    try:
        v = float(value)
    except (TypeError, ValueError):
        return '-'
    if v <= 0:
        return '-'
    if v >= 1e12:
        return f'{v/1e12:.1f}T'
    if v >= 1e9:
        return f'{v/1e9:.1f}B'
    if v >= 1e6:
        return f'{v/1e6:.0f}M'
    return f'{v:,.0f}'


def _format_price(value) -> str:
    """Format a price value appropriately."""
    try:
        v = float(value)
    except (TypeError, ValueError):
        return '-'
    if v <= 0:
        return '-'
    if v >= 1000:
        return f'${v:,.0f}'
    if v >= 1:
        return f'${v:,.2f}'
    if v >= 0.01:
        return f'${v:.4f}'
    return f'${v:.6f}'


def _categorize_coin(coin: Dict) -> str:
    """Determine category of a coin based on its metadata."""
    coin_id = coin.get('id', '').lower()
    name = coin.get('name', '').lower()

    for category, keywords in CATEGORY_KEYWORDS.items():
        for keyword in keywords:
            if keyword in coin_id or keyword in name:
                return category

    return 'Other'


def _get_mcap_range(mcap: float) -> str:
    """Determine market cap range for filtering."""
    if mcap >= 10e9:
        return 'Large (>$10B)'
    elif mcap >= 1e9:
        return 'Mid ($1B-$10B)'
    elif mcap >= 100e6:
        return 'Small ($100M-$1B)'
    else:
        return 'Micro (<$100M)'


class CryptoDiscoveryTab:
    """Tab for discovering and researching cryptocurrencies"""

    def __init__(self, notebook, data_manager, refresh_callback: Callable):
        self.initialized = False
        self._ui_created = False
        self.notebook = notebook
        self.data_manager = data_manager
        self.refresh_callback = refresh_callback
        self.logger = Logger.get_instance()
        self.logger.debug("CryptoDiscoveryTab: Entered")

        # Create main frame with placeholder
        self.frame = ttk.Frame(notebook)
        self.notebook.add(self.frame, text="Crypto")

        # Cache
        self.coin_cache: Dict[str, Dict] = {}  # {coin_id: coin_data}
        self.price_history_cache: Dict[str, Dict] = {}  # {coin_id: {date: price}}
        self.performance_cache: Dict[str, float] = {}  # {coin_id_period: change_pct}
        self._market_caps: Dict[str, float] = {}

        # All coins data
        self._all_coins: List[Dict] = []

        # Loading state
        self.is_loading = False
        self.preload_complete = False

        # Selected crypto
        self.selected_coin_id = None
        self.selected_symbol = None

        # Period for chart (in days)
        self.period_var = tk.StringVar(value="30")

        # Chart view mode
        self.chart_view_var = tk.StringVar(value="line")

        # Filter variables
        self.category_var = tk.StringVar(value="All")
        self.mcap_range_var = tk.StringVar(value="All")
        self.performance_period = None  # '24h', '7d', '30d'
        self.performance_sort = None  # 'top', 'bottom'

        # Sort state
        self._sort_column = 'mcap'
        self._sort_reverse = True

        # Load market caps from memory cache (fast - already in memory from preload)
        cache = get_cache()
        self._market_caps = cache.get_bulk_market_caps()
        self._all_coins = cache.get_stale_coin_list() or []

        # Mark as initialized - UI will be created lazily
        self.initialized = True

    def _ensure_ui_created(self):
        """Create UI if not already created (lazy initialization)"""
        if self._ui_created:
            return

        self._ui_created = True
        self.period_var.trace('w', self._on_period_change)

        # Create UI
        self._create_layout()

        # Load cached data to populate the list initially
        self._load_from_cache()

        # Mark preload as complete (no auto-preloading)
        self.preload_complete = True

    def _load_from_cache(self):
        """Load crypto data from cache to populate the list initially"""
        cache = get_cache()

        # Load cached coin list
        cached_coins = cache.get_stale_coin_list()
        if cached_coins:
            self._all_coins = cached_coins
            for coin in cached_coins:
                coin_id = coin.get('id')
                if coin_id:
                    self.coin_cache[coin_id] = coin
                    mcap = coin.get('market_cap', 0)
                    if mcap:
                        self._market_caps[coin_id] = float(mcap)

            # Populate the list
            self._populate_crypto_list()
            self.logger.info(f"Loaded {len(cached_coins)} coins from cache on init")

    def _yield_to_event_loop(self):
        """Yield to the event loop to keep loading screen responsive"""
        try:
            self.frame.winfo_toplevel().update()
        except Exception:
            pass

    def _create_layout(self):
        """Create the tab layout"""
        main_frame = ttk.Frame(self.frame, padding=10)
        main_frame.pack(fill='both', expand=True)

        # Left panel - Crypto list with filters
        left_panel = ttk.Frame(main_frame, width=510)
        left_panel.pack(side='left', fill='y', padx=(0, 10))
        left_panel.pack_propagate(False)

        # Loading indicator at top
        self._create_loading_indicator(left_panel)
        self._yield_to_event_loop()

        self._create_search_section(left_panel)
        self._yield_to_event_loop()

        self._create_filter_section(left_panel)
        self._yield_to_event_loop()

        self._create_performance_section(left_panel)
        self._yield_to_event_loop()

        self._create_crypto_list(left_panel)
        self._yield_to_event_loop()

        # Right panel - Crypto details and chart
        right_panel = ttk.Frame(main_frame)
        right_panel.pack(side='left', fill='both', expand=True)

        self._create_details_section(right_panel)
        self._yield_to_event_loop()

        self._create_chart_section(right_panel)
        self._yield_to_event_loop()

    def _create_loading_indicator(self, parent):
        """Create loading indicator with refresh button"""
        # Refresh controls row
        refresh_frame = ttk.Frame(parent)
        refresh_frame.pack(fill='x', pady=(0, 5))

        self._last_refresh_label = ttk.Label(
            refresh_frame, text="Last refresh: Never",
            font=get_scaled_font('Segoe UI', FontSizes.SMALL),
            foreground='#888888'
        )
        self._last_refresh_label.pack(side='left')

        # Refresh button with spinner
        self._refresh_btn_frame = ttk.Frame(refresh_frame)
        self._refresh_btn_frame.pack(side='right')

        self._spinner_chars = ['◐', '◓', '◑', '◒']
        self._spinner_index = 0
        self._spinner_running = False
        self._refresh_spinner = ttk.Label(self._refresh_btn_frame, text="◐", foreground='#58a6ff',
                                          font=get_scaled_font('Segoe UI', FontSizes.MEDIUM))
        self._refresh_spinner.pack(side='left', padx=(0, 5))
        self._refresh_spinner.pack_forget()  # Hidden initially

        self._refresh_btn = tb.Button(
            self._refresh_btn_frame, text="Refresh Data",
            command=self._on_refresh_clicked,
            bootstyle="info-outline"
        )
        self._refresh_btn.pack(side='left')

        # Loading indicator
        self.loading_frame = ttk.Frame(parent)
        self.loading_frame.pack(fill='x', pady=(0, 5))

        self.loading_label = ttk.Label(self.loading_frame, text="", foreground='#ffd93d')
        self.loading_label.pack(side='left')

        self.progress_bar = ttk.Progressbar(self.loading_frame, mode='determinate', length=200)
        self.progress_bar.pack(side='left', padx=(10, 0), fill='x', expand=True)

        # Hide loading indicator initially
        self.loading_frame.pack_forget()

    def _create_search_section(self, parent):
        """Create search input"""
        search_frame = ttk.LabelFrame(parent, text="Search Crypto", padding=10)
        search_frame.pack(fill='x', pady=(0, 10))

        self.search_var = tk.StringVar()
        self.search_var.trace('w', self._on_search_change)

        search_entry = ttk.Entry(search_frame, textvariable=self.search_var, width=25)
        search_entry.pack(side='left', fill='x', expand=True, padx=(0, 5))

        search_btn = tb.Button(search_frame, text="Search", command=self._apply_filters,
                               bootstyle="info")
        search_btn.pack(side='right')

        search_entry.bind('<Return>', lambda e: self._apply_filters())

    def _create_filter_section(self, parent):
        """Create filter dropdowns"""
        filter_frame = ttk.LabelFrame(parent, text="Filters", padding=5)
        filter_frame.pack(fill='x', pady=(0, 5))

        # Category filter
        cat_frame = ttk.Frame(filter_frame)
        cat_frame.pack(fill='x', pady=2)

        ttk.Label(cat_frame, text="Category:").pack(side='left', padx=(0, 5))
        cat_combo = ttk.Combobox(cat_frame, textvariable=self.category_var,
                                 values=CRYPTO_CATEGORIES, state='readonly', width=15)
        cat_combo.pack(side='left', fill='x', expand=True)
        cat_combo.bind('<<ComboboxSelected>>', lambda e: self._apply_filters())

        # Market cap range filter
        mcap_frame = ttk.Frame(filter_frame)
        mcap_frame.pack(fill='x', pady=2)

        ttk.Label(mcap_frame, text="Market Cap:").pack(side='left', padx=(0, 5))
        mcap_combo = ttk.Combobox(mcap_frame, textvariable=self.mcap_range_var,
                                  values=MCAP_RANGES, state='readonly', width=15)
        mcap_combo.pack(side='left', fill='x', expand=True)
        mcap_combo.bind('<<ComboboxSelected>>', lambda e: self._apply_filters())

        # Reset button
        btn_row = ttk.Frame(filter_frame)
        btn_row.pack(fill='x', pady=(5, 0))

        tb.Button(btn_row, text="Reset Filters", command=self._reset_filters,
                  bootstyle="secondary-outline", width=12).pack(side='left', padx=2)

    def _create_performance_section(self, parent):
        """Create performance sorting buttons"""
        perf_frame = ttk.LabelFrame(parent, text="Performance", padding=5)
        perf_frame.pack(fill='x', pady=(0, 5))

        # Top performers row
        top_frame = ttk.Frame(perf_frame)
        top_frame.pack(fill='x', pady=2)

        ttk.Label(top_frame, text="Top:", foreground='#6bcf7f').pack(side='left', padx=(0, 5))
        for label, period in [("24h", "24h"), ("7d", "7d"), ("30d", "30d"), ("1Y", "1y"), ("5Y", "5y")]:
            btn = tb.Button(top_frame, text=label, width=4,
                            command=lambda p=period: self._show_performers('top', p),
                            bootstyle="success-outline")
            btn.pack(side='left', padx=2)

        # Bottom performers row
        bottom_frame = ttk.Frame(perf_frame)
        bottom_frame.pack(fill='x', pady=2)

        ttk.Label(bottom_frame, text="Worst:", foreground='#ff6b6b').pack(side='left', padx=(0, 5))
        for label, period in [("24h", "24h"), ("7d", "7d"), ("30d", "30d"), ("1Y", "1y"), ("5Y", "5y")]:
            btn = tb.Button(bottom_frame, text=label, width=4,
                            command=lambda p=period: self._show_performers('bottom', p),
                            bootstyle="danger-outline")
            btn.pack(side='left', padx=2)

        # Clear button
        tb.Button(perf_frame, text="Clear Sort", command=self._clear_performance,
                  bootstyle="secondary-outline", width=12).pack(pady=(5, 0))

    def _create_crypto_list(self, parent):
        """Create list of cryptocurrencies"""
        self.list_frame = ttk.LabelFrame(parent, text="Cryptocurrencies", padding=5)
        self.list_frame.pack(fill='both', expand=True)

        # Count label
        self.count_label = ttk.Label(self.list_frame, text="", foreground='#888888',
                                     font=get_scaled_font('Segoe UI', FontSizes.SMALL))
        self.count_label.pack(anchor='w', pady=(0, 3))

        # Treeview
        columns = ('symbol', 'name', 'mcap', 'change')
        self.crypto_list = ttk.Treeview(self.list_frame, columns=columns, show='headings', height=20)

        # Configure columns
        self.crypto_list.heading('symbol', text='Symbol', command=lambda: self._sort_list('symbol'))
        self.crypto_list.heading('name', text='Name', command=lambda: self._sort_list('name'))
        self.crypto_list.heading('mcap', text='Market Cap', command=lambda: self._sort_list('mcap'))
        self.crypto_list.heading('change', text='Change', command=lambda: self._sort_list('change'))

        self.crypto_list.column('symbol', width=70, anchor='center')
        self.crypto_list.column('name', width=180, anchor='w')
        self.crypto_list.column('mcap', width=100, anchor='e')
        self.crypto_list.column('change', width=80, anchor='e')

        # Color tags
        self.crypto_list.tag_configure('gain', foreground='#6bcf7f')
        self.crypto_list.tag_configure('loss', foreground='#ff6b6b')

        # Scrollbar
        scrollbar = ttk.Scrollbar(self.list_frame, orient='vertical', command=self.crypto_list.yview)
        self.crypto_list.configure(yscrollcommand=scrollbar.set)

        self.crypto_list.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')

        # Bind selection
        self.crypto_list.bind('<<TreeviewSelect>>', self._on_crypto_select)

    def _create_details_section(self, parent):
        """Create crypto details display"""
        details_frame = ttk.LabelFrame(parent, text="Crypto Details", padding=10)
        details_frame.pack(fill='x', pady=(0, 10))

        # Top row: Symbol and Name
        top_row = ttk.Frame(details_frame)
        top_row.pack(fill='x', pady=(0, 10))

        self.symbol_label = ttk.Label(top_row, text="-",
                                      font=get_scaled_font('Segoe UI', FontSizes.XLARGE, 'bold'))
        self.symbol_label.pack(side='left')

        self.name_label = ttk.Label(top_row, text="",
                                    font=get_scaled_font('Segoe UI', FontSizes.LARGE),
                                    foreground='#888888')
        self.name_label.pack(side='left', padx=(10, 0))

        # Price row
        price_row = ttk.Frame(details_frame)
        price_row.pack(fill='x', pady=5)

        ttk.Label(price_row, text="Price:", width=12).pack(side='left')
        self.price_label = ttk.Label(price_row, text="-",
                                     font=get_scaled_font('Segoe UI', FontSizes.LARGE, 'bold'))
        self.price_label.pack(side='left')

        self.change_label = ttk.Label(price_row, text="",
                                      font=get_scaled_font('Segoe UI', FontSizes.MEDIUM))
        self.change_label.pack(side='left', padx=(15, 0))

        # Stats grid
        stats_frame = ttk.Frame(details_frame)
        stats_frame.pack(fill='x', pady=5)

        # Market Cap
        mc_frame = ttk.Frame(stats_frame)
        mc_frame.pack(side='left', padx=(0, 20))
        ttk.Label(mc_frame, text="Market Cap:", foreground='#888888').pack(anchor='w')
        self.mcap_label = ttk.Label(mc_frame, text="-",
                                    font=get_scaled_font('Segoe UI', FontSizes.MEDIUM))
        self.mcap_label.pack(anchor='w')

        # Volume
        vol_frame = ttk.Frame(stats_frame)
        vol_frame.pack(side='left', padx=(0, 20))
        ttk.Label(vol_frame, text="24h Volume:", foreground='#888888').pack(anchor='w')
        self.volume_label = ttk.Label(vol_frame, text="-",
                                      font=get_scaled_font('Segoe UI', FontSizes.MEDIUM))
        self.volume_label.pack(anchor='w')

        # 24h High/Low
        hl_frame = ttk.Frame(stats_frame)
        hl_frame.pack(side='left', padx=(0, 20))
        ttk.Label(hl_frame, text="24h High/Low:", foreground='#888888').pack(anchor='w')
        self.high_low_label = ttk.Label(hl_frame, text="-",
                                        font=get_scaled_font('Segoe UI', FontSizes.MEDIUM))
        self.high_low_label.pack(anchor='w')

        # Add to Holdings button
        btn_frame = ttk.Frame(details_frame)
        btn_frame.pack(fill='x', pady=(10, 0))

        self.add_btn = tb.Button(btn_frame, text="Add to Holdings",
                                 command=self._add_to_holdings, bootstyle="success",
                                 state='disabled')
        self.add_btn.pack(side='right')

    def _create_chart_section(self, parent):
        """Create price/market cap chart with type toggle"""
        self.chart_frame_label = ttk.LabelFrame(parent, text="Price History", padding=10)
        self.chart_frame_label.pack(fill='both', expand=True)

        # Chart type toggle and period selector row
        controls_frame = ttk.Frame(self.chart_frame_label)
        controls_frame.pack(fill='x', pady=(0, 10))

        # Chart type toggle
        ttk.Label(controls_frame, text="Chart:").pack(side='left', padx=(0, 5))
        self.chart_type_var = tk.StringVar(value="price")
        self.price_chart_btn = tb.Button(controls_frame, text="Price", width=8,
                                         command=lambda: self._set_chart_type("price"),
                                         bootstyle="info")
        self.price_chart_btn.pack(side='left', padx=2)
        self.mcap_chart_btn = tb.Button(controls_frame, text="Market Cap", width=10,
                                        command=lambda: self._set_chart_type("mcap"),
                                        bootstyle="info-outline")
        self.mcap_chart_btn.pack(side='left', padx=2)

        # Period selector
        ttk.Label(controls_frame, text="Period:").pack(side='left', padx=(20, 10))
        for label, days in [("7D", "7"), ("30D", "30"), ("90D", "90"), ("1Y", "365")]:
            rb = ttk.Radiobutton(controls_frame, text=label, value=days,
                                 variable=self.period_var)
            rb.pack(side='left', padx=5)

        # Chart canvas
        self.fig, self.ax = plt.subplots(figsize=(8, 5))
        self.fig.patch.set_facecolor("#1e1e1e")
        self.ax.set_facecolor("#1e1e1e")

        self.canvas = FigureCanvasTkAgg(self.fig, self.chart_frame_label)
        self.canvas.get_tk_widget().pack(fill='both', expand=True)

        # Initial empty chart
        self._clear_chart()

    def _set_chart_type(self, chart_type: str):
        """Set the chart type (price or mcap) and update display"""
        self.chart_type_var.set(chart_type)
        if chart_type == "price":
            self.price_chart_btn.config(bootstyle="info")
            self.mcap_chart_btn.config(bootstyle="info-outline")
            self.chart_frame_label.config(text="Price History")
        else:
            self.price_chart_btn.config(bootstyle="info-outline")
            self.mcap_chart_btn.config(bootstyle="info")
            self.chart_frame_label.config(text="Market Cap History")

        # Update chart if a coin is selected
        if self.selected_coin_id:
            self._update_chart()

    def _clear_chart(self):
        """Clear the chart display"""
        self.ax.clear()
        self.ax.set_facecolor("#1e1e1e")
        self.ax.text(0.5, 0.5, 'Select a cryptocurrency to view chart',
                     ha='center', va='center', color='wheat',
                     transform=self.ax.transAxes, fontsize=12)
        self.ax.set_xticks([])
        self.ax.set_yticks([])
        for spine in self.ax.spines.values():
            spine.set_visible(False)
        self.canvas.draw()

    # ------------------------------------------------------------------
    # Data Loading
    # ------------------------------------------------------------------

    def _on_refresh_clicked(self):
        """Handle refresh button click - fetch live data from API"""
        if is_crypto_api_disabled():
            self.logger.info("Crypto API queries disabled (offline mode)")
            return

        self._refresh_btn.config(state='disabled')
        self._show_spinner()
        self.logger.info("Starting crypto data refresh")
        self._show_loading("Loading cryptocurrencies...")
        threading.Thread(target=self._preload_all_data, daemon=True).start()

    def _show_spinner(self):
        """Show and start the spinner animation"""
        self._spinner_running = True
        self._refresh_spinner.pack(side='left', padx=(0, 5))
        self._animate_spinner()

    def _hide_spinner(self):
        """Stop and hide the spinner animation"""
        self._spinner_running = False
        try:
            self._refresh_spinner.pack_forget()
        except Exception:
            pass

    def _animate_spinner(self):
        """Animate the spinner character"""
        if not self._spinner_running:
            return
        self._spinner_index = (self._spinner_index + 1) % len(self._spinner_chars)
        try:
            self._refresh_spinner.config(text=self._spinner_chars[self._spinner_index])
            self.frame.after(100, self._animate_spinner)
        except Exception:
            pass

    def _update_last_refresh_label(self):
        """Update the last refresh label with timestamp from profile"""
        last_refresh = self.data_manager.get_profile_value('crypto_discovery_last_refresh')
        if last_refresh:
            try:
                dt = datetime.fromisoformat(last_refresh)
                formatted = dt.strftime('%Y-%m-%d %H:%M')
                self._last_refresh_label.config(text=f"Last refresh: {formatted}")
            except Exception:
                self._last_refresh_label.config(text="Last refresh: Unknown")
        else:
            self._last_refresh_label.config(text="Last refresh: Never")

    def _start_preload(self):
        """Start background preloading - only called from refresh button now"""
        self.logger.info("Starting crypto data preload")
        self._show_loading("Loading cryptocurrencies...")
        threading.Thread(target=self._preload_all_data, daemon=True).start()

    def _preload_all_data(self):
        """Preload coin list only (NOT price history - fetched on selection)."""
        cache = get_cache()

        try:
            # Step 0: Load from stale cache immediately so UI isn't empty
            self._safe_after(lambda: self._update_loading_progress(10, 100, "Loading cached data..."))
            stale_coins = cache.get_stale_coin_list()
            if stale_coins:
                self._all_coins = stale_coins
                for coin in stale_coins:
                    coin_id = coin.get('id')
                    if coin_id:
                        self.coin_cache[coin_id] = coin
                        mcap = coin.get('market_cap', 0)
                        if mcap:
                            self._market_caps[coin_id] = float(mcap)
                # Populate list immediately with cached data
                self._safe_after(self._populate_crypto_list)
                self.logger.info(f"Loaded {len(stale_coins)} coins from cache")

            # Step 1: Fetch fresh coin list from API (may be slow if rate-limited)
            self._safe_after(lambda: self._update_loading_progress(30, 100, "Fetching coin list..."))
            coins = fetch_top_cryptos(250)

            # Update if we got fresh data
            if coins and coins != stale_coins:
                self._all_coins = coins
                total_coins = len(coins)
                for idx, coin in enumerate(coins):
                    coin_id = coin.get('id')
                    if coin_id:
                        self.coin_cache[coin_id] = coin
                        mcap = coin.get('market_cap', 0)
                        if mcap:
                            self._market_caps[coin_id] = float(mcap)
                        # Save market data to database immediately
                        cache.save_market_data(coin_id, coin)
                    # Update progress every 10 coins
                    if idx % 10 == 0:
                        pct = 30 + int((idx / total_coins) * 60)  # 30-90%
                        self._safe_after(lambda p=pct, c=idx, t=total_coins:
                            self._update_loading_progress(p, 100, f"Saving {c}/{t} coins..."))
                # Re-populate with fresh data
                self._safe_after(self._populate_crypto_list)

            self._safe_after(lambda: self._update_loading_progress(100, 100, "Coin list loaded"))

            # Price history is NOT bulk-loaded anymore - it's fetched on-demand when
            # a cryptocurrency is selected. This significantly reduces startup time and API calls.
            self.logger.info("Preload complete - price history will be fetched on crypto selection")

            # Complete
            self._safe_after(self._finish_preload)

        except Exception as e:
            self.logger.error(f"Error in crypto preload: {e}")
            self._safe_after(self._hide_loading)

    def _finish_preload(self):
        """Finish preload on main thread"""
        self.preload_complete = True
        self._hide_loading()
        self._populate_crypto_list()
        self.logger.info(f"Crypto preload complete: {len(self._all_coins)} coins loaded")

        # Save last refresh timestamp and update label
        self.data_manager.save_user_profile({'crypto_discovery_last_refresh': datetime.now().isoformat()})
        self._update_last_refresh_label()

        # Re-enable refresh button
        self._refresh_btn.config(state='normal')

    def _safe_after(self, func):
        """Schedule function on main thread safely"""
        if self.frame:
            try:
                self.frame.after(0, func)
            except Exception as e:
                self.logger.error(f"after() failed: {e}")

    def _show_loading(self, message: str):
        """Show loading indicator"""
        self.is_loading = True
        self.loading_label.config(text=message)
        self.progress_bar.config(mode='determinate', maximum=100)
        self.progress_bar['value'] = 0
        self.loading_frame.pack(fill='x', pady=(0, 5))

    def _update_loading_progress(self, current: int, total: int, message: str = None):
        """Update loading progress bar and message."""
        if total > 0:
            progress = (current / total) * 100
            self.progress_bar['value'] = progress
        if message:
            self.loading_label.config(text=message)

    def _hide_loading(self):
        """Hide loading indicator"""
        self.is_loading = False
        self.progress_bar['value'] = 0
        self.loading_frame.pack_forget()
        self._hide_spinner()

    # ------------------------------------------------------------------
    # List Population and Filtering
    # ------------------------------------------------------------------

    def _populate_crypto_list(self, coins: List[Dict] = None, show_change: bool = False,
                              change_key: str = 'price_change_percentage_24h'):
        """Populate the crypto list"""
        for item in self.crypto_list.get_children():
            self.crypto_list.delete(item)

        if coins is None:
            coins = self._get_filtered_coins()

        for coin in coins:
            coin_id = coin.get('id', '')
            symbol = coin.get('symbol', '').upper()
            name = coin.get('name', '')
            mcap = coin.get('market_cap', 0)
            mcap_str = _format_mcap(mcap)

            change = coin.get(change_key, 0) or 0
            change_str = f"{change:+.1f}%" if change else ""
            tag = 'gain' if change >= 0 else 'loss'

            self.crypto_list.insert('', 'end', iid=coin_id,
                                    values=(symbol, name, mcap_str, change_str),
                                    tags=(tag,))

        count = len(self.crypto_list.get_children())
        self.count_label.config(text=f"{count:,} cryptocurrencies")

    def _get_filtered_coins(self) -> List[Dict]:
        """Get coins filtered by current settings"""
        filtered = []
        category_filter = self.category_var.get()
        mcap_filter = self.mcap_range_var.get()
        search_text = self.search_var.get().lower().strip()

        for coin in self._all_coins:
            # Search filter
            if search_text:
                symbol = coin.get('symbol', '').lower()
                name = coin.get('name', '').lower()
                if search_text not in symbol and search_text not in name:
                    continue

            # Category filter
            if category_filter != 'All':
                coin_category = _categorize_coin(coin)
                if coin_category != category_filter:
                    continue

            # Market cap range filter
            if mcap_filter != 'All':
                mcap = coin.get('market_cap', 0) or 0
                coin_range = _get_mcap_range(mcap)
                if coin_range != mcap_filter:
                    continue

            filtered.append(coin)

        return filtered

    def _apply_filters(self):
        """Apply current filters"""
        self.performance_period = None
        self.performance_sort = None
        self.list_frame.config(text="Cryptocurrencies")
        self._populate_crypto_list()

    def _reset_filters(self):
        """Reset all filters"""
        self.search_var.set('')
        self.category_var.set('All')
        self.mcap_range_var.set('All')
        self.performance_period = None
        self.performance_sort = None
        self.list_frame.config(text="Cryptocurrencies")
        self._populate_crypto_list()

    def _on_search_change(self, *args):
        """Handle search text change"""
        # Debounce: only filter after user stops typing
        if hasattr(self, '_search_after_id'):
            self.frame.after_cancel(self._search_after_id)
        self._search_after_id = self.frame.after(300, self._apply_filters)

    # ------------------------------------------------------------------
    # Performance Sorting
    # ------------------------------------------------------------------

    def _show_performers(self, sort_type: str, period: str):
        """Show top or bottom performers"""
        self.performance_sort = sort_type
        self.performance_period = period

        # Map period to CoinGecko field (for API-provided values)
        period_map = {
            '24h': 'price_change_percentage_24h',
            '7d': 'price_change_percentage_7d_in_currency',
            '30d': 'price_change_percentage_30d_in_currency'
        }

        # Period labels for display
        period_labels = {
            '24h': '24 Hours', '7d': '7 Days', '30d': '30 Days',
            '1y': '1 Year', '5y': '5 Years'
        }

        # Get filtered coins
        coins = self._get_filtered_coins()

        # For 1Y and 5Y, calculate from price history
        if period in ('1y', '5y'):
            days = 365 if period == '1y' else 1825  # 5 years
            coins_with_change = []

            for coin in coins:
                coin_id = coin.get('id')
                if not coin_id:
                    continue

                # Get price history from cache
                prices = self.price_history_cache.get(coin_id, {})
                if not prices:
                    # Try to get from disk cache
                    from crypto_cache import get_cache
                    prices = get_cache().get_price_history(coin_id) or {}
                    if prices:
                        self.price_history_cache[coin_id] = prices

                change = self._calculate_period_change(prices, days)
                coin_copy = coin.copy()
                coin_copy['_calculated_change'] = change
                coins_with_change.append(coin_copy)

            # Sort by calculated change
            reverse = (sort_type == 'top')
            coins_sorted = sorted(
                coins_with_change,
                key=lambda c: c.get('_calculated_change') if c.get('_calculated_change') is not None else (-999 if reverse else 999),
                reverse=reverse
            )

            change_key = '_calculated_change'
        else:
            # Use API-provided change values
            change_key = period_map.get(period, 'price_change_percentage_24h')
            reverse = (sort_type == 'top')
            coins_sorted = sorted(
                coins,
                key=lambda c: c.get(change_key) or 0,
                reverse=reverse
            )

        # Update label
        sort_label = 'Top' if sort_type == 'top' else 'Worst'
        self.list_frame.config(text=f"{sort_label} Performers - {period_labels.get(period, period)}")

        self._populate_crypto_list(coins_sorted, show_change=True, change_key=change_key)

    def _calculate_period_change(self, prices: Dict[str, float], days: int) -> Optional[float]:
        """Calculate percentage change over a period from price history.

        Uses all available history if the coin hasn't existed for the full period.
        """
        if not prices:
            return None

        sorted_dates = sorted(prices.keys())
        if len(sorted_dates) < 2:
            return None

        # Get latest price
        latest_date = sorted_dates[-1]
        latest_price = prices[latest_date]

        # Find the earliest date within the target period (or use oldest available)
        target_date = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')

        # Find the closest date to target (or oldest if target is before history starts)
        start_date = sorted_dates[0]  # Default to oldest
        for d in sorted_dates:
            if d >= target_date:
                # Find the date just before or at target
                idx = sorted_dates.index(d)
                if idx > 0:
                    start_date = sorted_dates[idx - 1]
                else:
                    start_date = d
                break

        start_price = prices.get(start_date, 0)
        if start_price <= 0:
            return None

        return ((latest_price - start_price) / start_price) * 100

    def _clear_performance(self):
        """Clear performance sort"""
        self.performance_period = None
        self.performance_sort = None
        self.list_frame.config(text="Cryptocurrencies")
        self._populate_crypto_list()

    # ------------------------------------------------------------------
    # Column Sorting
    # ------------------------------------------------------------------

    def _sort_list(self, column: str):
        """Sort the list by column"""
        if self._sort_column == column:
            self._sort_reverse = not self._sort_reverse
        else:
            self._sort_column = column
            self._sort_reverse = column == 'mcap'  # Default descending for mcap

        items = []
        for item_id in self.crypto_list.get_children():
            values = self.crypto_list.item(item_id, 'values')
            tags = self.crypto_list.item(item_id, 'tags')
            items.append((item_id, values, tags))

        # Sort key
        col_idx = {'symbol': 0, 'name': 1, 'mcap': 2, 'change': 3}.get(column, 0)

        def sort_key(item):
            val = item[1][col_idx] if len(item[1]) > col_idx else ''
            if column == 'mcap':
                # Parse market cap
                v = val.strip()
                if not v or v == '-':
                    return -1 if self._sort_reverse else float('inf')
                try:
                    if v.endswith('T'):
                        return float(v[:-1]) * 1e12
                    if v.endswith('B'):
                        return float(v[:-1]) * 1e9
                    if v.endswith('M'):
                        return float(v[:-1]) * 1e6
                    return float(v.replace(',', ''))
                except ValueError:
                    return -1 if self._sort_reverse else float('inf')
            elif column == 'change':
                v = val.strip().rstrip('%').replace('+', '')
                if not v:
                    return -999 if self._sort_reverse else 999
                try:
                    return float(v)
                except ValueError:
                    return -999 if self._sort_reverse else 999
            return val.lower()

        items.sort(key=sort_key, reverse=self._sort_reverse)

        # Reinsert
        for item in items:
            self.crypto_list.move(item[0], '', 'end')

    # ------------------------------------------------------------------
    # Selection and Details
    # ------------------------------------------------------------------

    def _on_crypto_select(self, event):
        """Handle crypto selection"""
        selection = self.crypto_list.selection()
        if not selection:
            return

        coin_id = selection[0]
        self.selected_coin_id = coin_id
        coin = self.coin_cache.get(coin_id, {})
        self.selected_symbol = coin.get('symbol', '').upper()

        self._display_crypto_details(coin)
        self._update_chart()
        self.add_btn.config(state='normal')

    def _display_crypto_details(self, coin: Dict):
        """Display crypto details"""
        symbol = coin.get('symbol', '-').upper()
        name = coin.get('name', '')
        price = coin.get('current_price', 0)
        change_24h = coin.get('price_change_percentage_24h', 0) or 0
        mcap = coin.get('market_cap', 0)
        volume = coin.get('total_volume', 0)
        high_24h = coin.get('high_24h', 0)
        low_24h = coin.get('low_24h', 0)

        self.symbol_label.config(text=symbol)
        self.name_label.config(text=name)
        self.price_label.config(text=_format_price(price))

        change_str = f"{change_24h:+.2f}% (24h)"
        change_color = '#6bcf7f' if change_24h >= 0 else '#ff6b6b'
        self.change_label.config(text=change_str, foreground=change_color)

        self.mcap_label.config(text=_format_mcap(mcap))
        self.volume_label.config(text=_format_mcap(volume))
        self.high_low_label.config(text=f"{_format_price(high_24h)} / {_format_price(low_24h)}")

    def _on_period_change(self, *args):
        """Handle period change"""
        if self.selected_coin_id:
            self._update_chart()

    def _update_chart(self):
        """Update the price or market cap chart"""
        if not self.selected_coin_id:
            return

        coin_id = self.selected_coin_id
        days = int(self.period_var.get())
        chart_type = self.chart_type_var.get() if hasattr(self, 'chart_type_var') else 'price'

        # Fetch data in background
        threading.Thread(target=self._fetch_and_plot_chart,
                         args=(coin_id, days, chart_type), daemon=True).start()

    def _fetch_and_plot_chart(self, coin_id: str, days: int, chart_type: str = 'price'):
        """Fetch price/market cap history and plot chart"""
        if is_shutting_down():
            return

        cache = get_cache()

        if chart_type == 'mcap':
            # Try to get cached market cap history
            mcaps = cache.get_market_cap_history(coin_id)
            if mcaps:
                self._safe_after(lambda: self._plot_market_cap_chart(mcaps, days))
            else:
                # Fetch market cap from coin info
                coin_info = self.coin_cache.get(coin_id, {})
                current_mcap = coin_info.get('market_cap', 0)
                if current_mcap:
                    # We only have current market cap, show it as a single point
                    today = datetime.now().strftime('%Y-%m-%d')
                    mcaps = {today: current_mcap}
                    self._safe_after(lambda: self._plot_market_cap_chart(mcaps, days))
                else:
                    self._safe_after(lambda: self._show_empty_chart("No market cap data available"))
        else:
            # Price chart
            prices = fetch_price_history(coin_id, days)
            if prices:
                # Also try to save market cap history if available
                coin_info = self.coin_cache.get(coin_id, {})
                current_price = coin_info.get('current_price', 0)
                current_mcap = coin_info.get('market_cap', 0)
                if current_price and current_mcap and prices:
                    # Calculate implied circulating supply
                    circulating_supply = current_mcap / current_price if current_price else 0
                    if circulating_supply > 0:
                        # Calculate historical market caps
                        market_caps = {date: price * circulating_supply for date, price in prices.items()}
                        cache.save_market_cap_history(coin_id, market_caps)

                self._safe_after(lambda: self._plot_chart(prices, days))
            else:
                self._safe_after(self._clear_chart)

    def _show_empty_chart(self, message: str):
        """Show an empty chart with a message"""
        self.ax.clear()
        self.ax.set_facecolor("#1e1e1e")
        self.ax.text(0.5, 0.5, message,
                     ha='center', va='center', color='#888888',
                     transform=self.ax.transAxes, fontsize=12)
        self.ax.set_xticks([])
        self.ax.set_yticks([])
        for spine in self.ax.spines.values():
            spine.set_visible(False)
        self.canvas.draw()

    def _plot_market_cap_chart(self, mcaps: Dict[str, float], days: int):
        """Plot the market cap chart"""
        self.ax.clear()
        self.ax.set_facecolor("#1e1e1e")

        if not mcaps:
            self._clear_chart()
            return

        # Convert to sorted lists
        sorted_dates = sorted(mcaps.keys())

        # Filter to requested days
        cutoff = datetime.now() - timedelta(days=days)
        filtered = [(d, mcaps[d]) for d in sorted_dates
                    if datetime.strptime(d, '%Y-%m-%d') >= cutoff]

        if not filtered:
            self._clear_chart()
            return

        dates = [datetime.strptime(d, '%Y-%m-%d') for d, _ in filtered]
        values = [v for _, v in filtered]

        # Determine color based on overall trend
        start_mcap = values[0]
        end_mcap = values[-1]
        color = '#6bcf7f' if end_mcap >= start_mcap else '#ff6b6b'

        # Plot
        self.ax.fill_between(dates, values, alpha=0.3, color=color)
        self.ax.plot(dates, values, linewidth=2, color=color)

        # Styling
        self.ax.set_xlabel("Date", fontsize=10, color='wheat')
        self.ax.set_ylabel("Market Cap", fontsize=10, color='wheat')
        self.ax.tick_params(colors='wheat', labelsize=9)
        for spine in self.ax.spines.values():
            spine.set_color('wheat')

        # Format y-axis for market cap
        def format_mcap(x, p):
            if x >= 1e12:
                return f'${x/1e12:.1f}T'
            elif x >= 1e9:
                return f'${x/1e9:.1f}B'
            elif x >= 1e6:
                return f'${x/1e6:.0f}M'
            return f'${x:,.0f}'

        self.ax.yaxis.set_major_formatter(plt.FuncFormatter(format_mcap))

        # Add current market cap line
        self.ax.axhline(y=end_mcap, color='#ffd93d', linestyle='--', linewidth=1, alpha=0.7)
        self.ax.text(dates[-1], end_mcap, f' {format_mcap(end_mcap, None)}',
                     color='#ffd93d', fontsize=9, va='center')

        self.fig.autofmt_xdate()
        self.fig.subplots_adjust(left=0.12, right=0.95, top=0.95, bottom=0.12)
        self.canvas.draw()

    def _plot_chart(self, prices: Dict[str, float], days: int):
        """Plot the price chart"""
        self.ax.clear()
        self.ax.set_facecolor("#1e1e1e")

        if not prices:
            self._clear_chart()
            return

        # Convert to sorted lists
        sorted_dates = sorted(prices.keys())

        # Filter to requested days
        cutoff = datetime.now() - timedelta(days=days)
        filtered = [(d, prices[d]) for d in sorted_dates
                    if datetime.strptime(d, '%Y-%m-%d') >= cutoff]

        if not filtered:
            self._clear_chart()
            return

        dates = [datetime.strptime(d, '%Y-%m-%d') for d, _ in filtered]
        values = [v for _, v in filtered]

        # Store data for hover functionality
        self._chart_dates = dates
        self._chart_values = values
        self._hover_annotation = None

        # Determine color based on overall trend
        start_price = values[0]
        end_price = values[-1]
        color = '#6bcf7f' if end_price >= start_price else '#ff6b6b'

        # Update change label with % change over the displayed period
        if start_price and start_price != 0:
            period_change = ((end_price - start_price) / start_price) * 100
            _period_labels = {"7": "7D", "30": "30D", "90": "90D", "365": "1Y"}
            period_label = _period_labels.get(str(days), f"{days}D")
            change_str = f"{period_change:+.2f}% ({period_label})"
            change_color = '#6bcf7f' if period_change >= 0 else '#ff6b6b'
            if hasattr(self, 'change_label'):
                self.change_label.config(text=change_str, foreground=change_color)

        # Plot
        self.ax.fill_between(dates, values, alpha=0.3, color=color)
        self._line, = self.ax.plot(dates, values, linewidth=2, color=color)

        # Styling
        self.ax.set_xlabel("Date", fontsize=10, color='wheat')
        self.ax.set_ylabel("Price ($)", fontsize=10, color='wheat')
        self.ax.tick_params(colors='wheat', labelsize=9)
        for spine in self.ax.spines.values():
            spine.set_color('wheat')

        # Add current price line
        self.ax.axhline(y=end_price, color='#ffd93d', linestyle='--', linewidth=1, alpha=0.7)
        self.ax.text(dates[-1], end_price, f' {_format_price(end_price)}',
                     color='#ffd93d', fontsize=9, va='center')

        # Format y-axis
        self.ax.yaxis.set_major_formatter(
            plt.FuncFormatter(lambda x, _: _format_price(x))
        )

        # Connect hover event
        self.canvas.mpl_connect('motion_notify_event', self._on_chart_hover)

        self.fig.autofmt_xdate()
        self.canvas.draw()

    def _on_chart_hover(self, event):
        """Handle mouse hover over chart to show tooltip"""
        if not hasattr(self, '_chart_dates') or self._chart_dates is None:
            return

        if event.inaxes != self.ax:
            # Mouse left the axes, hide annotation
            if hasattr(self, '_hover_annotation') and self._hover_annotation:
                self._hover_annotation.set_visible(False)
                self.canvas.draw_idle()
            return

        if event.xdata is None:
            return

        # Convert x position to date and find closest data point
        try:
            from matplotlib.dates import num2date
            hover_date = num2date(event.xdata).replace(tzinfo=None)

            # Find closest date
            closest_idx = None
            min_diff = float('inf')
            for i, d in enumerate(self._chart_dates):
                diff = abs((d - hover_date).total_seconds())
                if diff < min_diff:
                    min_diff = diff
                    closest_idx = i

            if closest_idx is not None and min_diff < 86400:  # Within 1 day
                date = self._chart_dates[closest_idx]
                price = self._chart_values[closest_idx]

                # Format tooltip text
                date_str = date.strftime('%Y-%m-%d')
                symbol = self.selected_symbol or ''
                tooltip_text = f"{symbol}\nDate: {date_str}\nPrice: {_format_price(price)}"

                # Determine tooltip position - wrap to left near right border
                total_points = len(self._chart_dates)
                near_right_edge = closest_idx > total_points * 0.75

                if near_right_edge:
                    x_offset = -10
                    h_align = 'right'
                else:
                    x_offset = 10
                    h_align = 'left'

                # Create or update annotation
                if not hasattr(self, '_hover_annotation') or self._hover_annotation is None:
                    self._hover_annotation = self.ax.annotate(
                        tooltip_text,
                        xy=(date, price),
                        xytext=(x_offset, 10),
                        textcoords='offset points',
                        fontsize=9,
                        color='white',
                        bbox=dict(boxstyle='round,pad=0.5', facecolor='#333333',
                                  edgecolor='#666666', alpha=0.95),
                        ha=h_align,
                        va='bottom'
                    )
                else:
                    self._hover_annotation.set_text(tooltip_text)
                    self._hover_annotation.xy = (date, price)
                    self._hover_annotation.set_ha(h_align)
                    self._hover_annotation.xyann = (x_offset, 10)
                    self._hover_annotation.set_visible(True)

                self.canvas.draw_idle()
            else:
                if hasattr(self, '_hover_annotation') and self._hover_annotation:
                    self._hover_annotation.set_visible(False)
                    self.canvas.draw_idle()
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Add to Holdings
    # ------------------------------------------------------------------

    def _add_to_holdings(self):
        """Show dialog to add crypto to holdings"""
        if not self.selected_coin_id:
            return

        coin_id = self.selected_coin_id
        coin = self.coin_cache.get(coin_id, {})
        symbol = coin.get('symbol', '').upper()
        current_price = coin.get('current_price', 0)

        # Create dialog
        dialog = tk.Toplevel(self.frame)
        dialog.title(f"Add {symbol} to Holdings")
        dialog.transient(self.frame.winfo_toplevel())
        dialog.grab_set()

        width, height = scaled_dialog_size(400, 280)
        dialog.geometry(f"{width}x{height}")

        # Center dialog
        dialog.update_idletasks()
        x = self.frame.winfo_rootx() + (self.frame.winfo_width() - width) // 2
        y = self.frame.winfo_rooty() + (self.frame.winfo_height() - height) // 2
        dialog.geometry(f"+{x}+{y}")

        # Content
        content = ttk.Frame(dialog, padding=20)
        content.pack(fill='both', expand=True)

        # Symbol display
        ttk.Label(content, text=f"Adding {symbol} ({coin.get('name', '')})",
                  font=get_scaled_font('Segoe UI', FontSizes.LARGE, 'bold')).pack(pady=(0, 15))

        # Form
        form = ttk.Frame(content)
        form.pack(fill='x')

        # Amount
        ttk.Label(form, text="Amount:").grid(row=0, column=0, sticky='w', pady=5)
        amount_var = tk.StringVar(value="0")
        amount_entry = ttk.Entry(form, textvariable=amount_var, width=20)
        amount_entry.grid(row=0, column=1, sticky='w', pady=5, padx=(10, 0))

        # Purchase price
        ttk.Label(form, text="Purchase Price ($):").grid(row=1, column=0, sticky='w', pady=5)
        price_var = tk.StringVar(value=f"{current_price:.6f}" if current_price < 1 else f"{current_price:.2f}")
        price_entry = ttk.Entry(form, textvariable=price_var, width=20)
        price_entry.grid(row=1, column=1, sticky='w', pady=5, padx=(10, 0))

        # Purchase date
        ttk.Label(form, text="Purchase Date:").grid(row=2, column=0, sticky='w', pady=5)
        date_entry = DateEntry(form, width=18)
        date_entry.grid(row=2, column=1, sticky='w', pady=5, padx=(10, 0))
        bind_date_autoformat(date_entry.entry)

        # Buttons
        btn_frame = ttk.Frame(content)
        btn_frame.pack(fill='x', pady=(20, 0))

        def add_holding():
            try:
                amount = float(amount_var.get())
                price = float(price_var.get())

                if amount <= 0:
                    show_warning(dialog, "Amount must be greater than 0")
                    return

                result = self.data_manager.add_crypto_holding(
                    coin_id=coin_id,
                    symbol=symbol,
                    amount=amount,
                    purchase_price=price,
                    purchase_date=date_entry.entry.get()
                )

                if result:
                    dialog.destroy()
                    self.refresh_callback()
                    show_info(self.frame, f"Added {amount} {symbol} to holdings")
                else:
                    show_error(dialog, "Failed to add holding")

            except ValueError:
                show_warning(dialog, "Please enter valid numbers")

        tb.Button(btn_frame, text="Add", command=add_holding,
                  bootstyle="success", width=10).pack(side='right', padx=5)
        tb.Button(btn_frame, text="Cancel", command=dialog.destroy,
                  bootstyle="secondary", width=10).pack(side='right')

        amount_entry.focus_set()
        amount_entry.select_range(0, 'end')

    # ------------------------------------------------------------------
    # Public Methods
    # ------------------------------------------------------------------

    def update_display(self):
        """Called during refresh cycles"""
        self._ensure_ui_created()
        self._update_last_refresh_label()
        # Refresh the list if preload is complete
        if self.preload_complete:
            self._populate_crypto_list()

    def refresh_data(self):
        """Force refresh of crypto data"""
        self._start_preload()
