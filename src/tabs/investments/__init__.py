"""Investments section tabs."""
from tabs.investments.stock_summary_tab import StockSummaryTab
from tabs.investments.stock_discovery_tab import StockDiscoveryTab, get_stock_data, load_stock_data, SECTORS
from tabs.investments.stock_holdings_tab import StockHoldingsTab
from tabs.investments.stock_management_tab import StockManagementTab
from tabs.investments.crypto_discovery_tab import CryptoDiscoveryTab
from tabs.investments.portfolio_data_tab import PortfolioDataTab

__all__ = [
    'StockSummaryTab',
    'StockDiscoveryTab',
    'StockHoldingsTab',
    'StockManagementTab',
    'CryptoDiscoveryTab',
    'PortfolioDataTab',
    'get_stock_data',
    'load_stock_data',
    'SECTORS',
]
