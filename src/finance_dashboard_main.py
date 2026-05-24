#!/usr/bin/env python3
"""
Personal Finance Dashboard - Main Application
Entry point for the finance dashboard application.
"""
import sys
import os

# Set up import path for PyInstaller bundled executable
# This MUST happen before importing local modules like dashboard
if getattr(sys, 'frozen', False):
    # Running as compiled executable - add the bundle directory to path
    bundle_dir = sys._MEIPASS
    if bundle_dir not in sys.path:
        sys.path.insert(0, bundle_dir)
else:
    # Running in development - add the script's directory to path
    script_dir = os.path.dirname(os.path.abspath(__file__))
    if script_dir not in sys.path:
        sys.path.insert(0, script_dir)

# Import and initialize logging
from Logger import Logger, LogLevel

# Determine log level based on execution context
# Use DEBUG in development, INFO in production
if getattr(sys, 'frozen', False):
    log_level = LogLevel.INFO
    console_output = False
else:
    log_level = LogLevel.DEBUG
    console_output = True

# Initialize the global logger
logger = Logger.initialize(level=log_level, console_output=console_output)
logger.info("Finance Dashboard starting...")

# Now import other modules after path and logging are set up
import tkinter as tk
from tkinter import ttk
import ttkbootstrap as tb
from loading_screen import LoadingScreen
from scaling import ScalingManager


def get_resource_path(relative_path):
    """Get absolute path to resource, works for dev and for PyInstaller"""
    if hasattr(sys, '_MEIPASS'):
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    else:
        base_path = os.path.abspath(os.path.dirname(__file__))
    return os.path.join(base_path, relative_path)


import threading
import queue


class AppLauncher:
    """Manages the application startup with loading screen.

    Uses a background thread for heavy data loading while keeping
    the loading animation smooth on the main thread.
    """

    def __init__(self, root):
        self.root = root
        self.loading_screen = None
        self.dashboard = None
        self.data_manager = None
        self._progress_queue = queue.Queue()
        self._init_complete = False
        self._init_error = None

    def start(self):
        """Start the application with loading screen"""
        # Create loading screen as Frame overlay within the main window
        # Dashboard will be created behind it and revealed on launch
        self.loading_screen = LoadingScreen(self.root, on_complete=self._on_launch_clicked)
        logger.info("Loading screen displayed")

        init_thread = threading.Thread(target=self._background_init, daemon=True)
        init_thread.start()

        self._poll_progress()

    def _background_init(self):
        """Run all initialization in background thread"""
        import time

        try:
            # Step 1: Initialize scaling (must be done on main thread)
            self._update_progress(10, "Initializing scaling...")
            self._schedule_on_main(lambda: ScalingManager.initialize(self.root))
            time.sleep(0.5)

            # Step 2: Connect to database
            self._update_progress(20, "Connecting to database...")
            self._init_database()
            time.sleep(0.5)

            # Step 3: Load transactions (pre-cache)
            self._update_progress(30, "Loading transactions...")
            self._load_transactions()
            time.sleep(0.5)

            # Step 4: Initialize stock cache directory
            self._update_progress(40, "Initializing stock cache...")
            self._load_stock_cache()
            time.sleep(0.5)

            # Step 5: Load stock data from cache (no API calls)
            self._update_progress(50, "Loading stock data from cache...")
            self._preload_cached_stocks()
            time.sleep(0.5)

            # Step 6: Initialize crypto cache directory
            self._update_progress(55, "Initializing crypto cache...")
            self._load_crypto_cache()
            time.sleep(0.5)

            # Step 7: Load crypto data from cache (no API calls)
            self._update_progress(60, "Loading crypto data from cache...")
            self._preload_cached_crypto()
            time.sleep(0.5)

            # Step 8: Pre-load assets and budgets
            self._update_progress(80, "Loading assets...")
            self._load_assets_budgets()
            time.sleep(0.5)

            # Step 9: Build dashboard UI on the main thread
            self._update_progress(90, "Building interface...")
            dashboard_ready = threading.Event()

            def _build_dashboard():
                self._create_dashboard_on_main()
                dashboard_ready.set()

            # Switch spinner to static indicator first so it doesn't look frozen,
            # then immediately build the dashboard (blocks the event loop).
            self._schedule_on_main(
                lambda: self.loading_screen.set_building_state() if self.loading_screen else None
            )
            self._schedule_on_main(_build_dashboard)
            dashboard_ready.wait(timeout=60)
            time.sleep(0.3)

            # Step 10: Refresh all tabs to render charts while loading screen is visible
            self._update_progress(95, "Preparing charts...")
            refresh_ready = threading.Event()

            def _refresh_dashboard():
                if self.dashboard:
                    self.dashboard.refresh_all_tabs()
                refresh_ready.set()

            self._schedule_on_main(_refresh_dashboard)
            refresh_ready.wait(timeout=60)
            time.sleep(0.2)

            self._update_progress(100, "Ready to launch!")
            self._init_complete = True

        except Exception as e:
            logger.exception("Error during initialization", e)
            self._init_error = e
            self._update_progress(0, f"Error: {str(e)}")

    def _update_progress(self, progress, status):
        """Thread-safe progress update"""
        self._progress_queue.put(('progress', progress, status))

    def _schedule_on_main(self, func):
        """Schedule a function to run on main thread"""
        self._progress_queue.put(('run', func, None))

    def _poll_progress(self):
        """Poll for progress updates on main thread"""
        try:
            while True:
                try:
                    msg_type, arg1, arg2 = self._progress_queue.get_nowait()
                    if msg_type == 'progress':
                        if self.loading_screen:
                            self.loading_screen.update_progress(arg1, arg2)
                    elif msg_type == 'run':
                        # Run function on main thread with periodic event processing
                        try:
                            arg1()
                        except Exception as e:
                            logger.exception("Error running on main thread", e)
                            self._init_error = e
                    # Keep UI responsive after each queue item
                    self.root.update_idletasks()
                except queue.Empty:
                    break

            # Keep UI responsive during polling
            self.root.update_idletasks()

            # Check if initialization is complete
            if self._init_complete:
                self._finish_loading()
                return
            elif self._init_error:
                # Show error but don't transition
                return

            # Continue polling
            self.root.after(30, self._poll_progress)

        except Exception as e:
            logger.exception("Error in poll_progress", e)

    def _init_database(self):
        """Initialize database connection and data manager"""
        from dashboard import get_data_path
        from data_manager import DataManager
        db_path = get_data_path("finance_data.db")
        self.data_manager = DataManager(db_path)
        logger.info(f"Database initialized: {db_path}")

    def _load_transactions(self):
        """Pre-load transaction data into memory"""
        if self.data_manager:
            _ = self.data_manager.get_transactions_df()
            logger.info("Transactions loaded to memory")

    def _load_stock_cache(self):
        """Initialize stock cache (from disk only, no API calls)"""
        from stock_cache import StockCache, get_cache
        from dashboard import get_cache_path
        StockCache.set_cache_dir(get_cache_path())
        cache = get_cache()
        stats = cache.get_cache_stats()
        logger.info(f"Stock cache initialized: {stats}")

    def _preload_cached_stocks(self):
        """Pre-load stock data from cache into memory (no API calls)"""
        from stock_cache import get_cache
        from tabs import load_stock_data
        cache = get_cache()

        # Load stock list data (S&P 500, Nasdaq 100, etc.) - this may fetch from web if not cached
        try:
            stock_data = load_stock_data()
            logger.info(f"Loaded {len(stock_data)} stocks into memory")
        except Exception as e:
            logger.warning(f"Could not load stock data: {e}")

        # Load cached stock lists from disk cache
        sp500 = cache.get_stale_stock_list('sp500')
        nasdaq100 = cache.get_stale_stock_list('nasdaq100')
        logger.info(f"Loaded stock lists from cache: S&P500={len(sp500) if sp500 else 0}, Nasdaq100={len(nasdaq100) if nasdaq100 else 0}")

        # Load cached market caps (for sorting/display)
        market_caps = cache.get_bulk_market_caps()
        logger.info(f"Loaded {len(market_caps)} market caps from cache")

        # Load cached fundamentals
        fundamentals = cache.get_bulk_fundamentals()
        logger.info(f"Loaded {len(fundamentals)} stock fundamentals from cache")

        # Load cached price history for user's holdings
        if self.data_manager:
            investments_df = self.data_manager.get_investments_df()
            if investments_df is not None and not investments_df.empty and 'symbol' in investments_df.columns:
                symbols = investments_df['symbol'].unique().tolist()
                price_history = cache.get_bulk_price_history(symbols)
                logger.info(f"Loaded price history for {len(price_history)}/{len(symbols)} holdings from cache")

    def _load_crypto_cache(self):
        """Initialize crypto cache (from disk only, no API calls)"""
        from crypto_cache import CryptoCache, get_cache
        from dashboard import get_crypto_cache_path
        CryptoCache.set_cache_dir(get_crypto_cache_path())
        cache = get_cache()
        stats = cache.get_cache_stats()
        logger.info(f"Crypto cache initialized: {stats}")

    def _preload_cached_crypto(self):
        """Pre-load crypto data from cache into memory (no API calls)"""
        from crypto_cache import get_cache
        cache = get_cache()

        # Load cached coin list
        coins = cache.get_stale_coin_list()
        logger.info(f"Loaded crypto coin list from cache: {len(coins) if coins else 0} coins")

        # Load cached market caps
        market_caps = cache.get_bulk_market_caps()
        logger.info(f"Loaded {len(market_caps)} crypto market caps from cache")

        # Load cached price history for user's crypto holdings
        if self.data_manager:
            try:
                crypto_df = self.data_manager.get_crypto_holdings_df()
                if crypto_df is not None and not crypto_df.empty and 'coin_id' in crypto_df.columns:
                    coin_ids = crypto_df['coin_id'].unique().tolist()
                    price_history = cache.get_bulk_price_history(coin_ids)
                    logger.info(f"Loaded price history for {len(price_history)}/{len(coin_ids)} crypto holdings from cache")
            except Exception as e:
                logger.debug(f"No crypto holdings to preload: {e}")

    def _load_assets_budgets(self):
        """Pre-load assets and budget data"""
        if self.data_manager:
            _ = self.data_manager.get_possessions_df()
            _ = self.data_manager.get_investments_df()
            _ = self.data_manager.get_budgets()
            logger.info("Assets and budgets loaded to memory")

    def _create_dashboard_on_main(self):
        """Create dashboard on main thread."""
        try:
            from dashboard import FinanceDashboard
            logger.info("Creating Finance Dashboard...")
            self.dashboard = FinanceDashboard(
                self.root,
                data_manager=self.data_manager,
                skip_initial_refresh=True
            )
            logger.info("Finance Dashboard created successfully")

            # Ensure loading screen stays on top after dashboard widgets are created
            if self.loading_screen:
                self.loading_screen.ensure_on_top()

        except Exception as e:
            logger.exception("Error creating dashboard", e)
            self._init_error = e

    def _finish_loading(self):
        """Complete loading and show Launch button."""
        if self.loading_screen:
            # Ensure loading screen is on top before showing Launch button
            self.loading_screen.ensure_on_top()
            self.loading_screen.complete()
        logger.info("Loading complete, waiting for user to click Launch")

    def _on_launch_clicked(self):
        """Called when user clicks Launch — loading frame is destroyed, dashboard revealed."""
        logger.info("Launch clicked — showing dashboard")

        # Focus the window
        self.root.focus_force()

        # Charts are already rendered during loading, just start background updates
        if self.dashboard:
            self.root.after(100, self._start_background_updates)

    def _start_background_updates(self):
        """Start background updates for stock data"""
        logger.info("Starting background stock data updates...")
        if self.dashboard and hasattr(self.dashboard, 'trigger_background_stock_update'):
            self.dashboard.trigger_background_stock_update()


def main():
    """Main function to start the finance dashboard application"""
    logger.info("Initializing main window...")

    # Tell Windows this is its own app, not just python.exe — required for the
    # taskbar to show our icon instead of the Python icon.
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            'FinanceDashboard.App.1'
        )
    except Exception:
        pass

    root = tb.Window(themename="darkly")
    root.title("Finance Dashboard")

    # Set initial window size for loading screen
    window_width = 1280
    window_height = 960

    # Center window on screen
    screen_width = root.winfo_screenwidth()
    screen_height = root.winfo_screenheight()
    x = (screen_width - window_width) // 2
    y = (screen_height - window_height) // 2
    root.geometry(f"{window_width}x{window_height}+{x}+{y}")

    # Set icon — must be called after geometry is applied so Windows picks it up
    try:
        icon_path = get_resource_path("dashImage.ico")
        if os.path.exists(icon_path):
            root.iconbitmap(default=icon_path)
            logger.debug(f"Icon loaded from: {icon_path}")
    except Exception as e:
        logger.warning(f"Could not load icon: {e}")

    # Set window properties
    root.resizable(True, True)

    def _on_close():
        import time, os
        from stock_cache import signal_shutdown as stock_shutdown
        from crypto_cache import signal_shutdown as crypto_shutdown
        stock_shutdown()
        crypto_shutdown()
        root.quit()
        # Force-exit after 3 s in case non-daemon threads are still running
        threading.Thread(
            target=lambda: (time.sleep(3), os._exit(0)),
            daemon=True
        ).start()

    root.protocol("WM_DELETE_WINDOW", _on_close)

    # Hide the root window while loading screen is showing
    root.withdraw()

    # Create launcher and start with loading screen
    launcher = AppLauncher(root)
    launcher.start()

    try:
        logger.info("Starting main event loop...")
        root.mainloop()
    except KeyboardInterrupt:
        logger.info("Application closed by user (KeyboardInterrupt)")
    except Exception as e:
        logger.exception("Application error", e)
    finally:
        logger.info("Application shutting down...")
        root.quit()
        logger.close()


if __name__ == "__main__":
    main()
