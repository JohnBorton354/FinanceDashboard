"""
Tabs Package
All application tabs organized by section.
Import tabs from this top-level package:
    from tabs import HomeTab, BudgetTab, StockDiscoveryTab, etc.
"""

# Home section
from tabs.home import HomeTab, BudgetTab, SpendingTab, SubscriptionsTab

# Savings section
from tabs.savings import SavingsTab

# Loans section
from tabs.loans import LoansTab

# Investments section
from tabs.investments import (
    StockSummaryTab,
    StockDiscoveryTab,
    StockHoldingsTab,
    StockManagementTab,
    CryptoDiscoveryTab,
    PortfolioDataTab,
    get_stock_data,
    load_stock_data,
    SECTORS,
)

# Profile section
from tabs.profile import ProfileTab, CategoriesTab, SettingsTab

# Forecast section
from tabs.forecast import ForecastTab

# Taxes section
from tabs.taxes import TaxesTab, CostOfLivingTab

# Data section
from tabs.data import InputTab, ImportTab

__all__ = [
    # Home
    'HomeTab',
    'BudgetTab',
    'SpendingTab',
    'SubscriptionsTab',
    # Savings
    'SavingsTab',
    # Loans
    'LoansTab',
    # Investments
    'StockSummaryTab',
    'StockDiscoveryTab',
    'StockHoldingsTab',
    'StockManagementTab',
    'CryptoDiscoveryTab',
    'PortfolioDataTab',
    'get_stock_data',
    'load_stock_data',
    'SECTORS',
    # Profile
    'ProfileTab',
    'CategoriesTab',
    'SettingsTab',
    # Forecast
    'ForecastTab',
    # Taxes
    'TaxesTab',
    'CostOfLivingTab',
    # Data
    'InputTab',
    'ImportTab',
]
