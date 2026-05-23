"""
Main Dashboard Controller
Handles the primary application window and sidebar navigation with sectioned tabs.
"""

import tkinter as tk
from tkinter import ttk
import matplotlib.pyplot as plt
import seaborn as sns
import sys
import os
from Logger import *
import threading

from data_manager import DataManager

def get_app_base_path() -> str:
    """Get the base path for app data folders.

    For executables: directory containing the executable
    For development: current working directory
    """
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    else:
        return os.getcwd()


def get_data_path(filename: str) -> str:
    """Get path for data files (database) in the Database subfolder.

    Creates the Database folder if it doesn't exist.
    """
    base_path = get_app_base_path()
    db_folder = os.path.join(base_path, "Database")

    # Create Database folder if it doesn't exist
    if not os.path.exists(db_folder):
        os.makedirs(db_folder)

    return os.path.join(db_folder, filename)


def get_logs_path(filename: str) -> str:
    """Get path for log files in the Logs subfolder.

    Creates the Logs folder if it doesn't exist.
    """
    base_path = get_app_base_path()
    logs_folder = os.path.join(base_path, "Logs")

    # Create Logs folder if it doesn't exist
    if not os.path.exists(logs_folder):
        os.makedirs(logs_folder)

    return os.path.join(logs_folder, filename)


def get_cache_path() -> str:
    """Get path for stock cache in the StockCache subfolder.

    Creates the StockCache folder if it doesn't exist.
    """
    base_path = get_app_base_path()
    cache_folder = os.path.join(base_path, "StockCache")

    # Create StockCache folder if it doesn't exist
    if not os.path.exists(cache_folder):
        os.makedirs(cache_folder)

    return cache_folder


def get_crypto_cache_path() -> str:
    """Get path for crypto cache in the CryptoCache subfolder.

    Creates the CryptoCache folder if it doesn't exist.
    """
    base_path = get_app_base_path()
    cache_folder = os.path.join(base_path, "CryptoCache")

    # Create CryptoCache folder if it doesn't exist
    if not os.path.exists(cache_folder):
        os.makedirs(cache_folder)

    return cache_folder

from input_tab import InputTab
from import_tab import ImportTab
from portfolio_data_tab import PortfolioDataTab
from settings_tab import SettingsTab
from home_tab import HomeTab
from budget_tab import BudgetTab
from forecast_tab import ForecastTab
from profile_tab import ProfileTab
from categories_tab import CategoriesTab
from spending_tab import SpendingTab
from taxes_tab import TaxesTab
from stock_discovery_tab import StockDiscoveryTab
from stock_holdings_tab import StockHoldingsTab
from stock_management_tab import StockManagementTab
from stock_summary_tab import StockSummaryTab
from stock_cache import StockCache, set_api_queries_disabled
from crypto_discovery_tab import CryptoDiscoveryTab
from crypto_cache import CryptoCache, set_crypto_api_disabled
from savings_tab import SavingsTab
from loans_tab import LoansTab
from tutorial import run_tutorial_if_needed, show_tutorial
from scaling import (ScalingManager, FontSizes, Dimensions,
                     get_scaled_font, get_scaled_dimension, configure_widget_scaling)


class FinanceDashboard:
    """Main dashboard application class with sidebar navigation"""

    def __init__(self, root, data_manager=None, skip_initial_refresh=False):
        self.root = root
        self.root.title("Personal Finance Dashboard")
        self.root.geometry("1400x960")

        self.logger = Logger.get_instance()
        self.logger.debug("Entered")
        self.initialized = False
        self.allTabs = []
        self.skip_initial_refresh = skip_initial_refresh

        # Initialize scaling based on screen size (may already be done by launcher)
        ScalingManager.initialize(root)
        configure_widget_scaling(root)

        # Fullscreen state tracking
        self._is_fullscreen = False
        self._windowed_geometry = None

        # Bind fullscreen keys
        self.root.bind('<F11>', self._toggle_fullscreen)
        self.root.bind('<Escape>', self._exit_fullscreen)

        # Initialize stock cache directory (may already be done by launcher)
        StockCache.set_cache_dir(get_cache_path())

        # Initialize crypto cache directory
        CryptoCache.set_cache_dir(get_crypto_cache_path())

        # Set seaborn style
        sns.set_style("darkgrid")
        sns.set_palette("husl")
        plt.style.use('seaborn-v0_8')

        # Use provided data manager or create new one
        if data_manager is not None:
            self.data_manager = data_manager
        else:
            db_path = get_data_path("finance_data.db")
            self.data_manager = DataManager(db_path)

        # Load and apply settings
        self._apply_settings()

        # Configure styling
        self._configure_styles()

        # Create main layout with sidebar
        self._create_layout()

        # Initialize all tabs
        self._initialize_tabs()

        # Initial refresh of all tabs (skip if launcher will do it)
        if not skip_initial_refresh:
            self.refresh_all_tabs()

        # All tabs set initialized = True synchronously in their __init__
        self.initialized = True

        # Select Home section by default
        self._select_section("Home")

        # Run tutorial for first-time users (skip during loading screen)
        if not skip_initial_refresh:
            run_tutorial_if_needed(root, self.section_notebooks["Home"], self.data_manager, dashboard=self, force_check=True)

        # Schedule a delayed refresh to ensure charts render after window is visible
        if not skip_initial_refresh:
            self.root.after(200, self._delayed_initial_refresh)

    def _delayed_initial_refresh(self):
        """Refresh home tab after window is fully visible to ensure charts render properly"""
        try:
            self.home_tab.update_dashboard()
        except Exception as e:
            self.logger.error(f"Error in delayed refresh: {e}")

    def _configure_styles(self):
        """Configure consistent styling for the application with scaled fonts"""
        style = ttk.Style()

        # Get scaled padding values
        btn_pad_x = get_scaled_dimension(Dimensions.BUTTON_PADDING_X)
        btn_pad_y = get_scaled_dimension(Dimensions.BUTTON_PADDING_Y)
        tab_pad_x = get_scaled_dimension(12)
        tab_pad_y = get_scaled_dimension(8)
        row_height = get_scaled_dimension(Dimensions.TREEVIEW_ROW_HEIGHT)

        # Sidebar button styling
        style.configure("Sidebar.TButton",
                font=get_scaled_font("Segoe UI", FontSizes.MEDIUM),
                padding=(btn_pad_x, btn_pad_y))

        style.map("Sidebar.TButton",
                background=[("active", "#457b9d"), ("selected", "#1d3557")],
                foreground=[("active", "#f1faee")])

        # Selected sidebar button
        style.configure("SidebarSelected.TButton",
                font=get_scaled_font("Segoe UI", FontSizes.MEDIUM, "bold"),
                padding=(btn_pad_x, btn_pad_y),
                background="#1d3557")

        # Tab styling - cleaner, more modern look
        style.configure("TNotebook.Tab",
                background="#3d5a80",
                foreground="#e0e1dd",
                font=get_scaled_font("Segoe UI", FontSizes.MEDIUM),
                padding=(tab_pad_x, tab_pad_y))

        style.map("TNotebook.Tab",
          background=[("selected", "#1d3557"), ("active", "#457b9d")],
          foreground=[("selected", "#f1faee"), ("active", "#f1faee")])

        # Treeview styling - better readability
        style.configure("Treeview",
                background="#2b3e50",
                foreground="#e0e1dd",
                fieldbackground="#2b3e50",
                rowheight=row_height,
                font=get_scaled_font("Segoe UI", FontSizes.NORMAL))

        style.configure("Treeview.Heading",
                background="#1d3557",
                foreground="#f1faee",
                font=get_scaled_font("Segoe UI", FontSizes.NORMAL, "bold"))

        style.map("Treeview",
                background=[("selected", "#457b9d")],
                foreground=[("selected", "#ffffff")])

        # LabelFrame styling
        style.configure("TLabelframe",
                background="#2b3e50")

        style.configure("TLabelframe.Label",
                font=get_scaled_font("Segoe UI", FontSizes.NORMAL, "bold"),
                foreground="#a8dadc")

    def _create_layout(self):
        """Create the main layout with sidebar and content area"""
        # Get scaled dimensions — sidebar has a floor of 190px so "Finance Dashboard"
        # label is never clipped on small/lower-DPI screens
        sidebar_width = max(190, get_scaled_dimension(Dimensions.SIDEBAR_WIDTH))
        frame_padding = get_scaled_dimension(Dimensions.FRAME_PADDING)
        btn_width = max(14, int(16 * ScalingManager.get_scale_factor()))

        # Main container
        self.main_container = ttk.Frame(self.root)
        self.main_container.pack(fill='both', expand=True)

        # Left sidebar
        self.sidebar = ttk.Frame(self.main_container, width=sidebar_width)
        self.sidebar.pack(side='left', fill='y', padx=(frame_padding, 0), pady=frame_padding)
        self.sidebar.pack_propagate(False)  # Prevent sidebar from shrinking

        # Sidebar header
        header_label = ttk.Label(self.sidebar, text="Finance Dashboard",
                                font=get_scaled_font("Segoe UI", FontSizes.XLARGE, "bold"),
                                foreground="#a8dadc", wraplength=sidebar_width - 10,
                                justify='center')
        header_label.pack(pady=(frame_padding, frame_padding * 2))

        # Section buttons
        self.section_buttons = {}
        self.sections = ["Home", "Savings", "Loans", "Investments", "Profile", "Forecast", "Taxes", "Data"]

        section_icons = {
            "Home": "🏠",
            "Savings": "🏦",
            "Loans": "💳",
            "Investments": "💹",
            "Profile": "👤",
            "Forecast": "📈",
            "Taxes": "💰",
            "Data": "📊"
        }

        for section in self.sections:
            icon = section_icons.get(section, "")
            btn = ttk.Button(
                self.sidebar,
                text=f"{icon}  {section}",
                command=lambda s=section: self._select_section(s),
                style="Sidebar.TButton",
                width=btn_width
            )
            btn.pack(fill='x', pady=2)
            self.section_buttons[section] = btn

        # Separator before bottom buttons
        ttk.Separator(self.sidebar, orient='horizontal').pack(fill='x', pady=get_scaled_dimension(20))

        # Tutorial button at bottom
        tutorial_btn = ttk.Button(
            self.sidebar,
            text="📖  Tutorial",
            command=self._show_tutorial,
            style="Sidebar.TButton",
            width=btn_width
        )
        tutorial_btn.pack(fill='x', pady=2)

        # Right content area
        self.content_area = ttk.Frame(self.main_container)
        self.content_area.pack(side='left', fill='both', expand=True, padx=frame_padding, pady=frame_padding)

        # Create notebooks for each section
        self.section_notebooks = {}
        for section in self.sections:
            notebook = ttk.Notebook(self.content_area)
            self.section_notebooks[section] = notebook

    def _initialize_tabs(self):
        """Initialize all tabs and add them to their respective section notebooks"""
        # Process pending animation frames queued by loading screen's background thread.
        # Safe to call update() here because loading screen disables Configure handlers
        # during building state.
        def yield_to_event_loop():
            try:
                self.root.update()
            except Exception:
                pass

        # Home section tabs
        home_notebook = self.section_notebooks["Home"]
        self.home_tab = HomeTab(home_notebook, self.data_manager, self.refresh_all_tabs,
                                tutorial_callback=self._show_tutorial,
                                skip_initial_refresh=self.skip_initial_refresh)
        yield_to_event_loop()
        self.budget_tab = BudgetTab(home_notebook, self.data_manager, self.refresh_all_tabs,
                                    skip_initial_refresh=self.skip_initial_refresh)
        yield_to_event_loop()
        self.spending_tab = SpendingTab(home_notebook, self.data_manager, self.refresh_all_tabs,
                                        skip_initial_refresh=self.skip_initial_refresh)
        yield_to_event_loop()

        # Savings section tabs
        savings_notebook = self.section_notebooks["Savings"]
        self.savings_tab = SavingsTab(savings_notebook, self.data_manager, self.refresh_in_background,
                                      skip_initial_refresh=self.skip_initial_refresh)
        yield_to_event_loop()

        # Loans section tabs
        loans_notebook = self.section_notebooks["Loans"]
        self.loans_tab = LoansTab(loans_notebook, self.data_manager, self.refresh_in_background,
                                  skip_initial_refresh=self.skip_initial_refresh)
        yield_to_event_loop()

        # Investments section tabs
        investments_notebook = self.section_notebooks["Investments"]

        # Check if cache loading is disabled - if so, only show Manage Portfolios tab
        cache_disabled = self.data_manager.get_profile_value('disable_auto_load_cache', 'false').lower() == 'true'

        if not cache_disabled:
            self.stock_summary_tab = StockSummaryTab(investments_notebook, self.data_manager, self.refresh_in_background)
            yield_to_event_loop()
            self.stock_discovery_tab = StockDiscoveryTab(investments_notebook, self.data_manager, self.refresh_in_background)
            yield_to_event_loop()
            self.crypto_discovery_tab = CryptoDiscoveryTab(investments_notebook, self.data_manager, self.refresh_in_background)
            yield_to_event_loop()
            self.stock_holdings_tab = StockHoldingsTab(investments_notebook, self.data_manager, self.refresh_in_background)
            yield_to_event_loop()
        else:
            self.stock_summary_tab = None
            self.stock_discovery_tab = None
            self.crypto_discovery_tab = None
            self.stock_holdings_tab = None

        self.stock_management_tab = StockManagementTab(investments_notebook, self.data_manager, self.refresh_in_background)
        yield_to_event_loop()

        # Connect summary tab to discovery tab for navigation
        if self.stock_summary_tab and self.stock_discovery_tab:
            self.stock_summary_tab.set_discovery_tab(self.stock_discovery_tab)

        # Profile section tabs
        profile_notebook = self.section_notebooks["Profile"]
        self.profile_tab = ProfileTab(profile_notebook, self.data_manager, self.refresh_in_background)
        yield_to_event_loop()
        self.categories_tab = CategoriesTab(profile_notebook, self.data_manager, self.refresh_in_background)
        yield_to_event_loop()

        # Forecast section tabs
        forecast_notebook = self.section_notebooks["Forecast"]
        self.forecast_tab = ForecastTab(forecast_notebook, self.data_manager, self.refresh_in_background)
        yield_to_event_loop()

        # Taxes section tabs
        taxes_notebook = self.section_notebooks["Taxes"]
        self.taxes_tab = TaxesTab(taxes_notebook, self.data_manager, self.refresh_in_background)
        yield_to_event_loop()

        # Data Management section tabs
        data_notebook = self.section_notebooks["Data"]
        self.input_tab = InputTab(data_notebook, self.data_manager, self.refresh_in_background,
                                  self.refresh_tabs_except_input)
        yield_to_event_loop()
        self.import_tab = ImportTab(data_notebook, self.data_manager, self.refresh_in_background)
        yield_to_event_loop()
        self.portfolio_data_tab = PortfolioDataTab(data_notebook, self.data_manager, self.refresh_in_background)
        yield_to_event_loop()
        self.settings_tab = SettingsTab(profile_notebook, self.data_manager, self.refresh_in_background, dashboard=self)
        yield_to_event_loop()

        # Filter out None tabs (some may be disabled by settings)
        self.allTabs = [tab for tab in [
            self.home_tab, self.budget_tab, self.spending_tab,
            self.savings_tab, self.loans_tab,
            self.stock_summary_tab, self.stock_discovery_tab, self.stock_holdings_tab, self.stock_management_tab,
            self.crypto_discovery_tab,
            self.profile_tab, self.categories_tab, self.forecast_tab, self.taxes_tab,
            self.input_tab, self.import_tab, self.portfolio_data_tab, self.settings_tab
        ] if tab is not None]

    def _select_section(self, section: str):
        """Switch to a different section"""
        # Hide all notebooks
        for notebook in self.section_notebooks.values():
            notebook.pack_forget()

        # Show selected notebook
        self.section_notebooks[section].pack(fill='both', expand=True)

        # Update button styles
        for name, btn in self.section_buttons.items():
            if name == section:
                btn.configure(style="SidebarSelected.TButton")
            else:
                btn.configure(style="Sidebar.TButton")

        # Store current section
        self.current_section = section

    def _show_tutorial(self):
        """Show the tutorial on demand."""
        show_tutorial(self.root, self.section_notebooks["Home"], self.data_manager, dashboard=self)

    def _show_settings_menu(self):
        """Show settings popup menu"""
        menu = tk.Menu(self.root, tearoff=0)

        # Fullscreen toggle option
        if self._is_fullscreen:
            menu.add_command(label="Exit Fullscreen (F11/Esc)", command=self._exit_fullscreen)
        else:
            menu.add_command(label="Enter Fullscreen (F11)", command=lambda: self._toggle_fullscreen(None))

        # Position menu near the settings button
        try:
            x = self.settings_btn.winfo_rootx()
            y = self.settings_btn.winfo_rooty() + self.settings_btn.winfo_height()
            menu.tk_popup(x, y)
        except Exception:
            pass
        finally:
            menu.grab_release()

    def _apply_settings(self):
        """Load and apply settings from database"""
        try:
            # Apply offline mode setting (disables stock and crypto API queries)
            offline_mode = self.data_manager.get_profile_value('offline_mode', 'false')
            is_offline = offline_mode.lower() == 'true'
            set_api_queries_disabled(is_offline)
            set_crypto_api_disabled(is_offline)

            # Apply fullscreen on start setting
            fullscreen_start = self.data_manager.get_profile_value('fullscreen_on_start', 'false')
            if fullscreen_start.lower() == 'true':
                self.root.after(100, self._enter_fullscreen)

        except Exception as e:
            self.logger.error(f"Error applying settings: {e}")

    def _toggle_fullscreen(self, event=None):
        """Toggle fullscreen mode"""
        if self._is_fullscreen:
            self._exit_fullscreen(event)
        else:
            self._enter_fullscreen()
        return "break"

    def _enter_fullscreen(self):
        """Enter fullscreen mode"""
        if not self._is_fullscreen:
            # Save current geometry for restoration
            self._windowed_geometry = self.root.geometry()
            self._is_fullscreen = True
            self.root.attributes('-fullscreen', True)
            self.logger.debug("Entered fullscreen mode")

    def _exit_fullscreen(self, event=None):
        """Exit fullscreen mode"""
        if self._is_fullscreen:
            self._is_fullscreen = False
            self.root.attributes('-fullscreen', False)
            # Restore previous window geometry
            if self._windowed_geometry:
                self.root.geometry(self._windowed_geometry)
            self.logger.debug("Exited fullscreen mode")
        return "break"

    def _update_tab_titles_with_name(self):
        """Update tab titles to include the user's name from profile"""
        try:
            profile = self.data_manager.get_user_profile()
            name = profile.get('name', '').strip() if profile else ''

            # Define tab titles - use possessive form if name exists
            if name:
                prefix = f"{name}'s "
            else:
                prefix = ""

            # Update Home section tabs
            home_notebook = self.section_notebooks["Home"]
            tab_titles = {
                self.home_tab.frame: f"{prefix}Home" if prefix else "Home",
                self.budget_tab.frame: f"{prefix}Budget" if prefix else "Budget",
                self.spending_tab.frame: f"{prefix}Spending" if prefix else "Spending",
            }

            for tab_frame, title in tab_titles.items():
                try:
                    home_notebook.tab(tab_frame, text=title)
                except Exception:
                    pass

            # Update Savings section
            savings_notebook = self.section_notebooks["Savings"]
            try:
                savings_notebook.tab(self.savings_tab.frame, text=f"{prefix}Savings & Assets" if prefix else "Savings & Assets")
            except Exception:
                pass

            # Update Loans section
            loans_notebook = self.section_notebooks["Loans"]
            try:
                loans_notebook.tab(self.loans_tab.frame, text=f"{prefix}Loans & Debt" if prefix else "Loans & Debt")
            except Exception:
                pass

            # Update Forecast section
            forecast_notebook = self.section_notebooks["Forecast"]
            try:
                forecast_notebook.tab(self.forecast_tab.frame, text=f"{prefix}Forecast" if prefix else "Forecast")
            except Exception:
                pass

            # Update Taxes section
            taxes_notebook = self.section_notebooks["Taxes"]
            try:
                taxes_notebook.tab(self.taxes_tab.frame, text=f"{prefix}Taxes" if prefix else "Taxes")
            except Exception:
                pass

            # Profile section
            profile_notebook = self.section_notebooks["Profile"]
            try:
                profile_notebook.tab(self.profile_tab.frame, text="Your Profile")
                profile_notebook.tab(self.categories_tab.frame, text="Categories")
            except Exception:
                pass

            # Data section
            data_notebook = self.section_notebooks["Data"]
            try:
                data_notebook.tab(self.input_tab.frame, text="Manage Transactions")
                data_notebook.tab(self.import_tab.frame, text="Import Transactions")
            except Exception:
                pass

        except Exception as e:
            self.logger.error(f"Error updating tab titles: {e}")

    def refresh_in_background(self):
        """Run refresh callback in a background thread to avoid interrupting user entry"""
        thread = threading.Thread(target=self.refresh_all_tabs, daemon=True)
        thread.start()

    def refresh_tabs_except_input(self):
        """Refresh all tabs except input_tab (used when editing transactions to avoid losing selection)"""
        thread = threading.Thread(target=self._refresh_all_except_input, daemon=True)
        thread.start()

    def _refresh_all_except_input(self):
        """Refresh all tabs except input_tab"""
        self.logger.debug("Entered")
        self._update_tab_titles_with_name()

        # try:
        #     self.timeline_tab._update_timeline()
        # except Exception as e:
        #     self.logger.error(f"Error refreshing timeline_tab: {e}")

        try:
            self.budget_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing budget_tab: {e}")

        try:
            self.spending_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing spending_tab: {e}")

        try:
            self.home_tab.update_dashboard()
        except Exception as e:
            self.logger.error(f"Error refreshing home_tab: {e}")

        try:
            self.savings_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing savings_tab: {e}")

        try:
            self.loans_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing loans_tab: {e}")

        try:
            self.stock_discovery_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing stock_discovery_tab: {e}")

        try:
            self.stock_holdings_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing stock_holdings_tab: {e}")

        try:
            self.stock_management_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing stock_management_tab: {e}")

        try:
            self.forecast_tab.refresh_data()
        except Exception as e:
            self.logger.error(f"Error refreshing forecast_tab: {e}")

        try:
            self.taxes_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing taxes_tab: {e}")

        try:
            self.profile_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing profile_tab: {e}")

        try:
            self.categories_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing categories_tab: {e}")

        # try:
        #     self.visualization_tab.update_all_visualizations()
        # except Exception as e:
        #     self.logger.error(f"Error refreshing visualization_tab: {e}")

    def refresh_all_tabs(self, cache_only=False):
        """Refresh all tabs with updated data.

        Args:
            cache_only: If True, stock tabs will only use cached data (no API calls)
        """
        self.logger.debug(f"Entered, cache_only={cache_only}")

        # Store cache_only flag for stock tabs to check
        self._cache_only_mode = cache_only

        # Update tab titles with user's name
        self._update_tab_titles_with_name()

        # Refresh each tab individually to prevent one failure from stopping others
        try:
            self.input_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing input_tab: {e}")

        try:
            self.budget_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing budget_tab: {e}")

        try:
            self.spending_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing spending_tab: {e}")

        try:
            self.home_tab.update_dashboard()
        except Exception as e:
            self.logger.error(f"Error refreshing home_tab: {e}")

        try:
            self.savings_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing savings_tab: {e}")

        try:
            self.loans_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing loans_tab: {e}")

        try:
            self.stock_discovery_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing stock_discovery_tab: {e}")

        try:
            self.stock_holdings_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing stock_holdings_tab: {e}")

        try:
            self.stock_management_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing stock_management_tab: {e}")

        try:
            self.forecast_tab.refresh_data()
        except Exception as e:
            self.logger.error(f"Error refreshing forecast_tab: {e}")

        try:
            self.taxes_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing taxes_tab: {e}")

        try:
            self.profile_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing profile_tab: {e}")

        try:
            self.categories_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing categories_tab: {e}")

        try:
            self.visualization_tab.update_all_visualizations()
        except Exception as e:
            self.logger.error(f"Error refreshing visualization_tab: {e}")

        # Clear cache_only flag after refresh completes
        self._cache_only_mode = False

    def trigger_background_stock_update(self):
        """Trigger background updates for stock data after initial load.

        This is called after the loading screen completes to fetch fresh
        stock data from the API in the background.
        """
        self.logger.info("Triggering background stock data updates")

        def do_update():
            try:
                self._safe_stock_update()
            except Exception as e:
                self.logger.error(f"Error in background stock update: {e}")

        # Schedule update on main thread after a short delay
        self.root.after(500, do_update)

    def _safe_stock_update(self):
        """Safely update stock tabs on the main thread"""
        try:
            self.logger.info("Refreshing stock tabs with fresh data...")
            # Refresh stock tabs with fresh data (not cache-only)
            self._cache_only_mode = False
            if hasattr(self, 'stock_discovery_tab'):
                self.stock_discovery_tab.update_display()
            if hasattr(self, 'stock_holdings_tab'):
                self.stock_holdings_tab.update_display()
            self.logger.info("Stock tabs refreshed")
        except Exception as e:
            self.logger.error(f"Error in safe stock update: {e}")
