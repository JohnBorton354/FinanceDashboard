"""
Main Dashboard Controller
Handles the primary application window and tab management.
"""

from tkinter import ttk
import matplotlib.pyplot as plt
import seaborn as sns
import sys
import os
from Logger import *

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
from taxes_tab import TaxesTab
from tutorial import run_tutorial_if_needed, show_tutorial

class FinanceDashboard:
    """Main dashboard application class"""
    
    def __init__(self, root):
        self.root = root
        self.root.title("Personal Finance Dashboard")
        self.root.geometry("1280x960")
        
        self.logger = Logger.get_instance()
        self.logger.debug("Entered")
        # Set seaborn style
        sns.set_style("darkgrid")
        sns.set_palette("husl")
        plt.style.use('seaborn-v0_8')
        
        # Initialize data manager with proper database path
        db_path = get_data_path("finance_data.db")
        self.data_manager = DataManager(db_path)
        
        # Create main notebook for tabs
        self.sidebook = ttk.Notebook(root)
        self.sidebook.pack(side='left', fill='both', expand=True, padx=10, pady=10)

        # Configure consistent styling
        style = ttk.Style()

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
        
        # Initialize tabs
        self.home_tab = HomeTab(self.sidebook, self.data_manager, self.refresh_all_tabs,
                                tutorial_callback=self._show_tutorial)
        self.profile_tab = ProfileTab(self.sidebook, self.data_manager, self.refresh_all_tabs)
       # self.visualization_tab = VisualizationTab(self.sidebook, self.data_manager, self.refresh_all_tabs)
        self.budget_tab = BudgetTab(self.sidebook, self.data_manager, self.refresh_all_tabs)
        self.timeline_tab = TimelineTab(self.sidebook, self.data_manager, self.refresh_all_tabs)
       # self.analysis_tab = AnalysisTab(self.sidebook, self.data_manager, self.refresh_all_tabs)
        self.asset_tab = AssetTab(self.sidebook, self.data_manager, self.refresh_all_tabs)
        self.forecast_tab = ForecastTab(self.sidebook, self.data_manager, self.refresh_all_tabs)
        self.taxes_tab = TaxesTab(self.sidebook, self.data_manager, self.refresh_all_tabs)
        self.input_tab = InputTab(self.sidebook, self.data_manager, self.refresh_all_tabs)
        self.import_tab = ImportTab(self.sidebook, self.data_manager, self.refresh_all_tabs)

        # Initial refresh of all tabs
        self.refresh_all_tabs()
        self.sidebook.select(0)

        # Run tutorial for first-time users (only in frozen exe mode with no data)
        # Set force_check=True to test tutorial in development mode
        run_tutorial_if_needed(root, self.sidebook, self.data_manager, dashboard=self, force_check=True)

    def _show_tutorial(self):
        """Show the tutorial on demand."""
        show_tutorial(self.root, self.sidebook, self.data_manager, dashboard=self)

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

            # Update each tab's title
            tab_titles = {
                self.home_tab.frame: f"{prefix}Home" if prefix else "Home",
                self.budget_tab.frame: f"{prefix}Budget" if prefix else "Budget",
                self.timeline_tab.frame: f"{prefix}Timeline" if prefix else "Timeline",
                self.asset_tab.frame: f"{prefix}Assets" if prefix else "Assets",
                self.forecast_tab.frame: f"{prefix}Forecast" if prefix else "Forecast",
                self.taxes_tab.frame: f"{prefix}Taxes" if prefix else "Taxes",
                self.input_tab.frame: "Manage Transactions",
                self.import_tab.frame: "Import",
                self.profile_tab.frame: "Your Profile",
            }

            for tab_frame, title in tab_titles.items():
                try:
                    self.sidebook.tab(tab_frame, text=title)
                except Exception:
                    pass  # Tab may not exist yet

        except Exception as e:
            self.logger.error(f"Error updating tab titles: {e}")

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
            self.home_tab.update_dashboard()
        except Exception as e:
            self.logger.error(f"Error refreshing home_tab: {e}")

        try:
            self.asset_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing asset_tab: {e}")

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
