"""
Main Dashboard Controller
Handles the primary application window and tab management.
"""

import tkinter as tk
from tkinter import ttk
import matplotlib.pyplot as plt
import seaborn as sns

from .data_manager import DataManager
from .input_tab import InputTab
from .import_tab import ImportTab
from .analysis_tab import AnalysisTab
from .visualization_tab import VisualizationTab


class FinanceDashboard:
    """Main dashboard application class"""
    
    def __init__(self, root):
        self.root = root
        self.root.title("Personal Finance Dashboard")
        self.root.geometry("1200x800")
        
        # Set seaborn style
        sns.set_style("whitegrid")
        sns.set_palette("husl")
        plt.style.use('seaborn-v0_8')
        
        # Initialize data manager
        self.data_manager = DataManager()
        
        # Create main notebook for tabs
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill='both', expand=True, padx=10, pady=10)
        
        # Initialize tabs
        self.input_tab = InputTab(self.notebook, self.data_manager, self.refresh_all_tabs)
        self.import_tab = ImportTab(self.notebook, self.data_manager, self.refresh_all_tabs)
        self.analysis_tab = AnalysisTab(self.notebook, self.data_manager)
        self.visualization_tab = VisualizationTab(self.notebook, self.data_manager)
        
        # Initial refresh of all tabs
        self.refresh_all_tabs()
    
    def refresh_all_tabs(self):
        """Refresh all tabs with updated data"""
        try:
            self.input_tab.update_display()
            self.analysis_tab.update_display()
            self.visualization_tab.update_display()
        except Exception as e:
            print(f"Error refreshing tabs: {e}")
