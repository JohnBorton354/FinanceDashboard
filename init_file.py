"""
Personal Finance Dashboard Package
A comprehensive financial management application with data input, analysis, and visualization.
"""

__version__ = "1.0.0"
__author__ = "Finance Dashboard Team"
__description__ = "Personal Finance Dashboard - Track, analyze, and visualize your financial data"

from .dashboard_main import FinanceDashboard
from .data_manager import DataManager

__all__ = ['FinanceDashboard', 'DataManager']
