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


from input_tab import InputTab
from import_tab import ImportTab
from analysis_tab import AnalysisTab
from visualization_tab import VisualizationTab
from timeline_tab import TimelineTab
from home_tab import HomeTab
from asset_tab import AssetTab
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
from stock_cache import StockCache
from tutorial import run_tutorial_if_needed, show_tutorial


class FinanceDashboard:
    """Main dashboard application class with sidebar navigation"""

    def __init__(self, root):
        self.root = root
        self.root.title("Personal Finance Dashboard")
        self.root.geometry("1400x960")

        self.logger = Logger.get_instance()
        self.logger.debug("Entered")

        # Initialize stock cache directory
        StockCache.set_cache_dir(get_cache_path())

        # Set seaborn style
        sns.set_style("darkgrid")
        sns.set_palette("husl")
        plt.style.use('seaborn-v0_8')

        # Initialize data manager with proper database path
        db_path = get_data_path("finance_data.db")
        self.data_manager = DataManager(db_path)

        # Configure styling
        self._configure_styles()

        # Create main layout with sidebar
        self._create_layout()

        # Initialize all tabs
        self._initialize_tabs()

        # Initial refresh of all tabs
        self.refresh_all_tabs()

        # Select Home section by default
        self._select_section("Home")

        # Run tutorial for first-time users
        run_tutorial_if_needed(root, self.section_notebooks["Home"], self.data_manager, dashboard=self, force_check=True)

        # Schedule a delayed refresh to ensure charts render after window is visible
        self.root.after(200, self._delayed_initial_refresh)

    def _delayed_initial_refresh(self):
        """Refresh home tab after window is fully visible to ensure charts render properly"""
        try:
            self.home_tab.update_dashboard()
        except Exception as e:
            self.logger.error(f"Error in delayed refresh: {e}")

    def _configure_styles(self):
        """Configure consistent styling for the application"""
        style = ttk.Style()

        # Sidebar button styling
        style.configure("Sidebar.TButton",
                font=("Segoe UI", 11),
                padding=(15, 12))

        style.map("Sidebar.TButton",
                background=[("active", "#457b9d"), ("selected", "#1d3557")],
                foreground=[("active", "#f1faee")])

        # Selected sidebar button
        style.configure("SidebarSelected.TButton",
                font=("Segoe UI", 11, "bold"),
                padding=(15, 12),
                background="#1d3557")

        # Tab styling - cleaner, more modern look
        style.configure("TNotebook.Tab",
                background="#3d5a80",
                foreground="#e0e1dd",
                font=("Segoe UI", 11),
                padding=(12, 8))

        style.map("TNotebook.Tab",
          background=[("selected", "#1d3557"), ("active", "#457b9d")],
          foreground=[("selected", "#f1faee"), ("active", "#f1faee")])

        # Treeview styling - better readability
        style.configure("Treeview",
                background="#2b3e50",
                foreground="#e0e1dd",
                fieldbackground="#2b3e50",
                rowheight=28,
                font=("Segoe UI", 10))

        style.configure("Treeview.Heading",
                background="#1d3557",
                foreground="#f1faee",
                font=("Segoe UI", 10, "bold"))

        style.map("Treeview",
                background=[("selected", "#457b9d")],
                foreground=[("selected", "#ffffff")])

        # LabelFrame styling
        style.configure("TLabelframe",
                background="#2b3e50")

        style.configure("TLabelframe.Label",
                font=("Segoe UI", 10, "bold"),
                foreground="#a8dadc")

    def _create_layout(self):
        """Create the main layout with sidebar and content area"""
        # Main container
        self.main_container = ttk.Frame(self.root)
        self.main_container.pack(fill='both', expand=True)

        # Left sidebar
        self.sidebar = ttk.Frame(self.main_container, width=180)
        self.sidebar.pack(side='left', fill='y', padx=(10, 0), pady=10)
        self.sidebar.pack_propagate(False)  # Prevent sidebar from shrinking

        # Sidebar header
        header_label = ttk.Label(self.sidebar, text="Finance Dashboard",
                                font=("Segoe UI", 14, "bold"),
                                foreground="#a8dadc")
        header_label.pack(pady=(10, 20))

        # Section buttons
        self.section_buttons = {}
        self.sections = ["Home", "Investments", "Profile", "Forecast", "Taxes", "Data"]

        section_icons = {
            "Home": "🏠",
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
                width=16
            )
            btn.pack(fill='x', pady=2)
            self.section_buttons[section] = btn

        # Tutorial button at bottom
        ttk.Separator(self.sidebar, orient='horizontal').pack(fill='x', pady=20)
        tutorial_btn = ttk.Button(
            self.sidebar,
            text="📖  Tutorial",
            command=self._show_tutorial,
            style="Sidebar.TButton",
            width=16
        )
        tutorial_btn.pack(fill='x', pady=2)

        # Right content area
        self.content_area = ttk.Frame(self.main_container)
        self.content_area.pack(side='left', fill='both', expand=True, padx=10, pady=10)

        # Create notebooks for each section
        self.section_notebooks = {}
        for section in self.sections:
            notebook = ttk.Notebook(self.content_area)
            self.section_notebooks[section] = notebook

    def _initialize_tabs(self):
        """Initialize all tabs and add them to their respective section notebooks"""
        # Home section tabs
        home_notebook = self.section_notebooks["Home"]
        self.home_tab = HomeTab(home_notebook, self.data_manager, self.refresh_all_tabs,
                                tutorial_callback=self._show_tutorial)
        self.budget_tab = BudgetTab(home_notebook, self.data_manager, self.refresh_all_tabs)
        self.spending_tab = SpendingTab(home_notebook, self.data_manager, self.refresh_all_tabs)
        #self.visualization_tab = VisualizationTab(home_notebook, self.data_manager, self.refresh_all_tabs)
        #self.analysis_tab = AnalysisTab(home_notebook, self.data_manager, self.refresh_all_tabs)
        self.asset_tab = AssetTab(home_notebook, self.data_manager, self.refresh_all_tabs)

        # Investments section tabs
        investments_notebook = self.section_notebooks["Investments"]
        self.stock_summary_tab = StockSummaryTab(investments_notebook, self.data_manager, self.refresh_in_background)
        self.stock_discovery_tab = StockDiscoveryTab(investments_notebook, self.data_manager, self.refresh_in_background)
        self.stock_holdings_tab = StockHoldingsTab(investments_notebook, self.data_manager, self.refresh_in_background)
        self.stock_management_tab = StockManagementTab(investments_notebook, self.data_manager, self.refresh_in_background)

        # Connect summary tab to discovery tab for navigation
        self.stock_summary_tab.set_discovery_tab(self.stock_discovery_tab)

        # Profile section tabs
        profile_notebook = self.section_notebooks["Profile"]
        self.profile_tab = ProfileTab(profile_notebook, self.data_manager, self.refresh_in_background)
        self.categories_tab = CategoriesTab(profile_notebook, self.data_manager, self.refresh_in_background)

        # Forecast section tabs
        forecast_notebook = self.section_notebooks["Forecast"]
        self.forecast_tab = ForecastTab(forecast_notebook, self.data_manager, self.refresh_in_background)

        # Taxes section tabs
        taxes_notebook = self.section_notebooks["Taxes"]
        self.taxes_tab = TaxesTab(taxes_notebook, self.data_manager, self.refresh_in_background)

        # Data Management section tabs
        data_notebook = self.section_notebooks["Data"]
        self.input_tab = InputTab(data_notebook, self.data_manager, self.refresh_in_background,
                                  self.refresh_tabs_except_input)
        self.import_tab = ImportTab(data_notebook, self.data_manager, self.refresh_in_background)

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
                self.timeline_tab.frame: f"{prefix}Timeline" if prefix else "Timeline",
                self.asset_tab.frame: f"{prefix}Assets" if prefix else "Assets",
            }

            for tab_frame, title in tab_titles.items():
                try:
                    home_notebook.tab(tab_frame, text=title)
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

        try:
            self.timeline_tab._update_timeline()
        except Exception as e:
            self.logger.error(f"Error refreshing timeline_tab: {e}")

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
            self.asset_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing asset_tab: {e}")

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

    def refresh_all_tabs(self):
        self.logger.debug("Entered")
        """Refresh all tabs with updated data"""
        # Update tab titles with user's name
        self._update_tab_titles_with_name()

        # Refresh each tab individually to prevent one failure from stopping others
        try:
            self.input_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing input_tab: {e}")

        try:
            self.timeline_tab._update_timeline()
        except Exception as e:
            self.logger.error(f"Error refreshing timeline_tab: {e}")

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
            self.asset_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing asset_tab: {e}")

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
