#!/usr/bin/env python3
"""
Personal Finance Dashboard - Main Application
Entry point for the finance dashboard application.
"""
import sys
import os
from data_manager import *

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

            # Step 4: Pre-load assets and budgets
            self._update_progress(40, "Loading assets...")
            self._load_assets_budgets()
            time.sleep(0.3)

            # Step 5: Pre-load stock data from cache
            self._update_progress(50, "Loading stock data...")
            self._load_stock_cache()
            time.sleep(0.3)

            # Step 6: Pre-load crypto data from cache
            self._update_progress(65, "Loading crypto data...")
            self._load_crypto_cache()
            time.sleep(0.3)

            # Step 7: Build dashboard UI on the main thread
            self._update_progress(80, "Building interface...")
            dashboard_ready = threading.Event()

            def _build_dashboard():
                self._create_dashboard_on_main()
                dashboard_ready.set()

            # Switch spinner to thread-based animation for smoother rendering
            self._schedule_on_main(
                lambda: self.loading_screen.set_building_state() if self.loading_screen else None
            )
            self._schedule_on_main(_build_dashboard)
            dashboard_ready.wait(timeout=60)
            time.sleep(0.1)

            # Step 10: Populate tabs asynchronously - uses after() chaining
            # to keep loading screen animations running
            self._update_progress(90, "Populating dashboard...")
            refresh_ready = threading.Event()

            def _start_async_refresh():
                if self.dashboard:
                    # Use async refresh with callback to signal completion
                    self.dashboard.refresh_all_tabs_async(
                        cache_only=True,
                        on_complete=lambda: refresh_ready.set()
                    )
                else:
                    refresh_ready.set()

            self._schedule_on_main(_start_async_refresh)
            refresh_ready.wait(timeout=120)  # Longer timeout for async
            time.sleep(0.1)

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
                    # Process all events including after() callbacks
                    # This is needed for async refresh chain and loading animations
                    self.root.update()
                except queue.Empty:
                    break

            # Process all events including after() callbacks for animations
            self.root.update()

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
        db_path = get_data_path("finance_data.db")
        self.data_manager = DataManager(db_path)
        logger.info(f"Database initialized: {db_path}")

    def _load_transactions(self):
        """Pre-load transaction data into memory"""
        if self.data_manager:
            _ = self.data_manager.get_transactions_df()
            logger.info("Transactions loaded to memory")


    def _load_assets_budgets(self):
        """Pre-load assets and budget data"""
        if self.data_manager:
            _ = self.data_manager.get_possessions_df()
            _ = self.data_manager.get_investments_df()
            _ = self.data_manager.get_budgets()
            logger.info("Assets and budgets loaded to memory")

    def _load_stock_cache(self):
        """Pre-load stock data from cache/database"""
        try:
            from tabs.investments.stock_discovery_tab import load_stock_data_from_cache
            stocks = load_stock_data_from_cache()
            logger.info(f"Stock data loaded: {len(stocks)} securities")
        except Exception as e:
            logger.warning(f"Could not pre-load stock data: {e}")

    def _load_crypto_cache(self):
        """Pre-load crypto data from cache or API"""
        try:
            from crypto_cache import get_cache, fetch_top_cryptos
            cache = get_cache()

            # First check if we have cached coin list in memory
            coins = cache.get_stale_coin_list() or []

            # If no coins in memory cache, fetch from API (or return cached data)
            if not coins:
                coins = fetch_top_cryptos()

            market_caps = cache.get_bulk_market_caps()
            logger.info(f"Crypto data loaded: {len(coins)} coins, {len(market_caps)} market caps")
        except Exception as e:
            logger.warning(f"Could not pre-load crypto data: {e}")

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
        """Called when user clicks Launch — dashboard already populated, just focus window."""
        logger.info("Launch clicked — dashboard ready")
        # Dashboard was already populated during loading, just focus the window
        self.root.focus_force()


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
