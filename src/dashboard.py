"""
Main Dashboard Controller
Handles the primary application window and tab management.
"""

import tkinter as tk
from tkinter import ttk
import matplotlib.pyplot as plt
import seaborn as sns
import sys
import os

#from tksidebar import Sidebook

from data_manager import DataManager

def get_data_path(filename: str) -> str:
    """Get path for data files (database) that persists across runs.

    For executables: uses the directory containing the executable
    For development: uses the current working directory
    """
    if getattr(sys, 'frozen', False):
        # Running as compiled executable
        # Use the directory containing the executable
        base_path = os.path.dirname(sys.executable)
    else:
        # Running in development
        base_path = os.getcwd()
    return os.path.join(base_path, filename)
from input_tab import InputTab
from import_tab import ImportTab
from analysis_tab import AnalysisTab
from visualization_tab import VisualizationTab
from timeline_tab import TimelineTab
from home_tab import HomeTab
from asset_tab import AssetTab
from budget_tab import BudgetTab

class FinanceDashboard:
    """Main dashboard application class"""
    
    def __init__(self, root):
        self.root = root
        self.root.title("Personal Finance Dashboard")
        self.root.geometry("1280x960")
        
        # Set seaborn style
        sns.set_style("darkgrid")
        sns.set_palette("husl")
        plt.style.use('seaborn-v0_8')
        
        # Initialize data manager with proper database path
        db_path = get_data_path("finance_data.db")
        self.data_manager = DataManager(db_path)
        
        # Create main notebook for tabs
        self.sidebook = ttk.Notebook(root)
        self.sidebook.pack(side = 'left',fill='both', expand=True, padx=10, pady=10)

        style = ttk.Style()
        style.configure("TNotebook.Tab", 
                background="#426CA3",  # Background color of tabs
                foreground="#BABCCF",      # Text color of tabs
                font=("Arial", 12))      # Font for tab text
        
        style.map("TNotebook.Tab", 
          background=[("selected", "#17238F")],  # Background color of the selected tab
          foreground=[("selected", "#c6c9db")]) # Text color of the selected tab
        
        # Initialize tabs
        self.home_tab = HomeTab(self.sidebook, self.data_manager, self.refresh_all_tabs)
       # self.visualization_tab = VisualizationTab(self.sidebook, self.data_manager, self.refresh_all_tabs)
        self.budget_tab = BudgetTab(self.sidebook, self.data_manager, self.refresh_all_tabs)
        self.timeline_tab = TimelineTab(self.sidebook, self.data_manager, self.refresh_all_tabs)
       # self.analysis_tab = AnalysisTab(self.sidebook, self.data_manager, self.refresh_all_tabs)
        self.asset_tab = AssetTab(self.sidebook, self.data_manager, self.refresh_all_tabs)
        self.input_tab = InputTab(self.sidebook, self.data_manager, self.refresh_all_tabs)
        self.import_tab = ImportTab(self.sidebook, self.data_manager, self.refresh_all_tabs)


        # Initial refresh of all tabs
        self.refresh_all_tabs()
        self.sidebook.select(0)
    
    def refresh_all_tabs(self):
        """Refresh all tabs with updated data"""
        try:
            self.input_tab.update_display()
           # self.analysis_tab.update_display()
           # self.visualization_tab.update_all_visualizations()
            self.timeline_tab._update_timeline()
            self.budget_tab.update_display()
            self.home_tab.update_dashboard()
            self.asset_tab.update_display()
        except Exception as e:
            print(f"Error refreshing tabs: {e}")
