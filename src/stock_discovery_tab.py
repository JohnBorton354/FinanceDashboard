"""
Stock Discovery Tab
Allows users to search for stocks, view price history, and add to holdings.
"""

import tkinter as tk
from tkinter import ttk
import ttkbootstrap as tb
from ttkbootstrap.widgets import DateEntry
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Callable, Dict, List, Optional
import threading
import requests

from Logger import Logger
from utils import show_info, show_warning, show_error
from stock_cache import get_cache, rate_limited_ticker, rate_limited_download, get_rate_limiter
from scaling import FontSizes, get_scaled_font

# GICS Sector mapping
GICS_SECTOR_MAP = {
    'Information Technology': 'Technology',
    'Health Care': 'Healthcare',
    'Financials': 'Finance',
    'Consumer Discretionary': 'Consumer',
    'Consumer Staples': 'Consumer',
    'Energy': 'Energy',
    'Industrials': 'Industrial',
    'Communication Services': 'Communication',
    'Materials': 'Materials',
    'Utilities': 'Utilities',
    'Real Estate': 'Real Estate',
}

# ETF data (static - these are useful for comparison)
ETF_DATA = [
    # ETFs - Index
    ('SPY', 'SPDR S&P 500 ETF', 'Index', 'ETF', False),
    ('VOO', 'Vanguard S&P 500 ETF', 'Index', 'ETF', False),
    ('VTI', 'Vanguard Total Stock Market', 'Index', 'ETF', False),
    ('QQQ', 'Invesco Nasdaq 100 ETF', 'Index', 'ETF', False),
    ('IWM', 'iShares Russell 2000 ETF', 'Index', 'ETF', False),
    ('DIA', 'SPDR Dow Jones ETF', 'Index', 'ETF', False),
    ('IVV', 'iShares Core S&P 500 ETF', 'Index', 'ETF', False),
    # ETFs - Sector
    ('XLK', 'Technology Select Sector', 'Technology', 'ETF', False),
    ('XLF', 'Financial Select Sector', 'Finance', 'ETF', False),
    ('XLV', 'Health Care Select Sector', 'Healthcare', 'ETF', False),
    ('XLE', 'Energy Select Sector', 'Energy', 'ETF', False),
    ('XLY', 'Consumer Discretionary Sector', 'Consumer', 'ETF', False),
    ('XLP', 'Consumer Staples Sector', 'Consumer', 'ETF', False),
    ('XLI', 'Industrial Select Sector', 'Industrial', 'ETF', False),
    ('XLU', 'Utilities Select Sector', 'Utilities', 'ETF', False),
    ('XLRE', 'Real Estate Select Sector', 'Real Estate', 'ETF', False),
    # ETFs - Bond/Fixed Income
    ('BND', 'Vanguard Total Bond Market', 'Bonds', 'ETF', False),
    ('AGG', 'iShares Core US Aggregate Bond', 'Bonds', 'ETF', False),
    ('TLT', 'iShares 20+ Year Treasury', 'Bonds', 'ETF', False),
    ('LQD', 'iShares Investment Grade Corp', 'Bonds', 'ETF', False),
    # ETFs - International
    ('VEA', 'Vanguard FTSE Developed Markets', 'International', 'ETF', False),
    ('VWO', 'Vanguard FTSE Emerging Markets', 'International', 'ETF', False),
    ('EFA', 'iShares MSCI EAFE ETF', 'International', 'ETF', False),
    # ETFs - Thematic
    ('ARKK', 'ARK Innovation ETF', 'Thematic', 'ETF', False),
    ('SCHD', 'Schwab US Dividend Equity', 'Dividend', 'ETF', False),
    ('VIG', 'Vanguard Dividend Appreciation', 'Dividend', 'ETF', False),
    ('GLD', 'SPDR Gold Shares', 'Commodities', 'ETF', False),
    ('SLV', 'iShares Silver Trust', 'Commodities', 'ETF', False),
]

# Cache for fetched stock data
_stock_data_cache: List[tuple] = []
_stock_data_loaded = False


def fetch_sp500_stocks() -> List[tuple]:
    """Fetch S&P 500 components with offline cache"""
    cache = get_cache()
    logger = Logger.get_instance()

    # Try cache first
    cached = cache.get_stock_list('sp500')
    if cached:
        return cached

    try:
        url = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"

        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120 Safari/537.36"
            )
        }

        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()

        # Use StringIO to suppress any potential output
        from io import StringIO
        tables = pd.read_html(StringIO(response.text))

        if not tables:
            logger.error("No tables found on S&P 500 Wikipedia page")
            return _get_fallback_sp500(cache)

        df = tables[0]

        # Find column names dynamically (Wikipedia may change them)
        cols_lower = {c.lower(): c for c in df.columns}

        symbol_col = None
        for name in ['symbol', 'ticker', 'stock symbol']:
            if name in cols_lower:
                symbol_col = cols_lower[name]
                break

        security_col = None
        for name in ['security', 'company', 'name']:
            if name in cols_lower:
                security_col = cols_lower[name]
                break

        sector_col = None
        for name in ['gics sector', 'sector', 'industry']:
            if name in cols_lower:
                sector_col = cols_lower[name]
                break

        if not symbol_col:
            logger.error(f"Could not find symbol column. Columns: {list(df.columns)}")
            return _get_fallback_sp500(cache)

        stocks = []
        for _, row in df.iterrows():
            try:
                symbol = str(row[symbol_col]).replace('.', '-').strip()
                if not symbol or len(symbol) > 6:
                    continue

                name = str(row[security_col]) if security_col else symbol
                gics_sector = str(row[sector_col]) if sector_col else 'Other'
                sector = GICS_SECTOR_MAP.get(gics_sector, 'Other')

                stocks.append((symbol, name, sector, 'Stock', True))
            except Exception:
                continue

        if stocks:
            cache.save_stock_list('sp500', stocks)
            logger.info(f"Fetched {len(stocks)} S&P 500 stocks")
            return stocks

        return _get_fallback_sp500(cache)

    except Exception as e:
        logger.error(f"Error fetching S&P 500: {e}")
        return _get_fallback_sp500(cache)


def _get_fallback_sp500(cache) -> List[tuple]:
    """Get fallback S&P 500 data"""
    stale = cache.get_stale_stock_list('sp500')
    if stale:
        return stale
    # Return minimal fallback list of major stocks
    return [
        ('AAPL', 'Apple Inc.', 'Technology', 'Stock', True),
        ('MSFT', 'Microsoft Corporation', 'Technology', 'Stock', True),
        ('GOOGL', 'Alphabet Inc.', 'Technology', 'Stock', True),
        ('AMZN', 'Amazon.com Inc.', 'Consumer', 'Stock', True),
        ('NVDA', 'NVIDIA Corporation', 'Technology', 'Stock', True),
        ('META', 'Meta Platforms Inc.', 'Technology', 'Stock', True),
        ('TSLA', 'Tesla Inc.', 'Consumer', 'Stock', True),
        ('JPM', 'JPMorgan Chase', 'Finance', 'Stock', True),
        ('V', 'Visa Inc.', 'Finance', 'Stock', True),
        ('JNJ', 'Johnson & Johnson', 'Healthcare', 'Stock', True),
    ]


def fetch_nasdaq100_stocks() -> List[tuple]:
    """Fetch Nasdaq 100 components with offline cache"""
    cache = get_cache()
    logger = Logger.get_instance()

    # Try cache first
    cached = cache.get_stock_list('nasdaq100')
    if cached:
        return cached

    try:
        # Direct HTML fetch (more reliable than API)
        url = "https://en.wikipedia.org/wiki/Nasdaq-100"

        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120 Safari/537.36"
            )
        }

        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()

        from io import StringIO
        tables = pd.read_html(StringIO(response.text))

        if not tables:
            logger.error("No tables found in Nasdaq-100 page")
            return _get_fallback_nasdaq(cache)

        # Find table with ticker/symbol column
        df = None
        for table in tables:
            cols_lower = [str(c).lower() for c in table.columns]
            if any('ticker' in c or 'symbol' in c for c in cols_lower):
                df = table
                break

        if df is None:
            logger.error("Could not find ticker table in Nasdaq-100 page")
            return _get_fallback_nasdaq(cache)

        # Find columns dynamically
        cols_lower = {str(c).lower(): c for c in df.columns}

        ticker_col = None
        for name in ['ticker', 'symbol', 'stock']:
            if name in cols_lower:
                ticker_col = cols_lower[name]
                break

        company_col = None
        for name in ['company', 'name', 'security']:
            if name in cols_lower:
                company_col = cols_lower[name]
                break

        if not ticker_col:
            logger.error(f"Could not find ticker column. Columns: {list(df.columns)}")
            return _get_fallback_nasdaq(cache)

        stocks = []
        for _, row in df.iterrows():
            try:
                symbol = str(row[ticker_col]).replace('.', '-').strip()
                # Skip invalid symbols
                if not symbol or len(symbol) > 6 or not symbol[0].isalpha():
                    continue

                name = str(row[company_col]) if company_col else symbol
                stocks.append((symbol, name, 'Technology', 'Stock', False))
            except Exception:
                continue

        if stocks:
            cache.save_stock_list('nasdaq100', stocks)
            logger.info(f"Fetched {len(stocks)} Nasdaq 100 stocks")
            return stocks

        return _get_fallback_nasdaq(cache)

    except Exception as e:
        logger.error(f"Error fetching Nasdaq 100: {e}")
        return _get_fallback_nasdaq(cache)


def _get_fallback_nasdaq(cache) -> List[tuple]:
    """Get fallback Nasdaq 100 data"""
    stale = cache.get_stale_stock_list('nasdaq100')
    if stale:
        return stale
    # Return empty - S&P 500 already covers most major tech stocks
    return []


def batch_fetch_performance(symbols: List[str], period: str) -> Dict[str, float]:
    """Fetch performance data for multiple symbols at once to avoid rate limiting"""
    logger = Logger.get_instance()
    results = {}

    if not symbols:
        return results

    try:
        # Use rate-limited download for batch fetching (much more efficient)
        fetch_period = '2d' if period == '1d' else period

        # Download all at once with rate limiting
        data = rate_limited_download(
            symbols,
            period=fetch_period,
            group_by='ticker',
            progress=False,
            threads=True
        )

        if data.empty:
            return results

        # Handle single vs multiple symbols (yfinance returns different structures)
        if len(symbols) == 1:
            symbol = symbols[0]
            if 'Close' in data.columns and len(data) >= 2:
                start_price = data['Close'].iloc[0]
                end_price = data['Close'].iloc[-1]
                if pd.notna(start_price) and pd.notna(end_price) and start_price > 0:
                    change = ((end_price - start_price) / start_price) * 100
                    results[symbol] = change
        else:
            # Multiple symbols - data is multi-indexed
            for symbol in symbols:
                try:
                    if symbol in data.columns.get_level_values(0):
                        symbol_data = data[symbol]
                        if 'Close' in symbol_data.columns and len(symbol_data) >= 2:
                            closes = symbol_data['Close'].dropna()
                            if len(closes) >= 2:
                                start_price = closes.iloc[0]
                                end_price = closes.iloc[-1]
                                if start_price > 0:
                                    change = ((end_price - start_price) / start_price) * 100
                                    results[symbol] = change
                except Exception:
                    continue

    except Exception as e:
        logger.error(f"Error in batch fetch for period {period}: {e}")

    return results


def batch_fetch_price_history(symbols: List[str], years: int = 5) -> Dict[str, Dict[str, float]]:
    """
    Fetch 5-year historical closing prices for multiple symbols at once.
    Returns: {symbol: {date_str: closing_price}}
    """
    logger = Logger.get_instance()
    results = {}

    if not symbols:
        return results

    try:
        # Download 5 years of data for all symbols at once with rate limiting
        data = rate_limited_download(
            symbols,
            period=f'{years}y',
            group_by='ticker',
            progress=False,
            threads=True
        )

        if data.empty:
            return results

        # Handle single vs multiple symbols
        if len(symbols) == 1:
            symbol = symbols[0]
            if 'Close' in data.columns:
                prices = {}
                for date, price in data['Close'].items():
                    if pd.notna(price):
                        date_str = date.strftime('%Y-%m-%d')
                        prices[date_str] = float(price)
                if prices:
                    results[symbol] = prices
        else:
            # Multiple symbols - data is multi-indexed
            for symbol in symbols:
                try:
                    if symbol in data.columns.get_level_values(0):
                        symbol_data = data[symbol]
                        if 'Close' in symbol_data.columns:
                            prices = {}
                            for date, price in symbol_data['Close'].items():
                                if pd.notna(price):
                                    date_str = date.strftime('%Y-%m-%d')
                                    prices[date_str] = float(price)
                            if prices:
                                results[symbol] = prices
                except Exception as e:
                    logger.error(f"Error processing {symbol} history: {e}")
                    continue

        logger.info(f"Batch fetched price history for {len(results)} symbols")

    except Exception as e:
        logger.error(f"Error in batch price history fetch: {e}")

    return results


def fetch_russell1000_stocks() -> List[tuple]:
    """Fetch Russell 1000 components - largest 1000 US stocks"""
    try:
        # Russell 1000 from Wikipedia
        url = 'https://en.wikipedia.org/wiki/Russell_1000_Index'
        tables = pd.read_html(url)

        stocks = []
        for table in tables:
            # Look for table with ticker/symbol column
            cols = [c.lower() for c in table.columns]
            if any('ticker' in c or 'symbol' in c for c in cols):
                ticker_col = next((c for c in table.columns if 'ticker' in c.lower() or 'symbol' in c.lower()), None)
                company_col = next((c for c in table.columns if 'company' in c.lower() or 'name' in c.lower()), None)

                if ticker_col:
                    for _, row in table.iterrows():
                        symbol = str(row[ticker_col]).replace('.', '-').strip()
                        if symbol and len(symbol) <= 5 and symbol.isalpha():
                            name = row[company_col] if company_col else symbol
                            stocks.append((symbol, str(name), 'Other', 'Stock', False))
        return stocks
    except Exception as e:
        Logger.get_instance().error(f"Error fetching Russell 1000: {e}")
        return []


def fetch_additional_large_caps() -> List[tuple]:
    """Fetch additional large cap stocks to reach ~2000 coverage"""
    # Major companies often in Fortune 2000 but may not be in indices
    additional = [
        # Additional large tech
        ('PLTR', 'Palantir Technologies', 'Technology', 'Stock', False),
        ('SNOW', 'Snowflake Inc.', 'Technology', 'Stock', False),
        ('UBER', 'Uber Technologies', 'Technology', 'Stock', False),
        ('LYFT', 'Lyft Inc.', 'Technology', 'Stock', False),
        ('DASH', 'DoorDash Inc.', 'Technology', 'Stock', False),
        ('COIN', 'Coinbase Global', 'Finance', 'Stock', False),
        ('HOOD', 'Robinhood Markets', 'Finance', 'Stock', False),
        ('SHOP', 'Shopify Inc.', 'Technology', 'Stock', False),
        ('SPOT', 'Spotify Technology', 'Communication', 'Stock', False),
        ('ZM', 'Zoom Video', 'Technology', 'Stock', False),
        ('DOCU', 'DocuSign Inc.', 'Technology', 'Stock', False),
        ('CRWD', 'CrowdStrike Holdings', 'Technology', 'Stock', False),
        ('ZS', 'Zscaler Inc.', 'Technology', 'Stock', False),
        ('OKTA', 'Okta Inc.', 'Technology', 'Stock', False),
        ('DDOG', 'Datadog Inc.', 'Technology', 'Stock', False),
        ('NET', 'Cloudflare Inc.', 'Technology', 'Stock', False),
        ('MDB', 'MongoDB Inc.', 'Technology', 'Stock', False),
        ('TTD', 'Trade Desk Inc.', 'Technology', 'Stock', False),
        ('ROKU', 'Roku Inc.', 'Communication', 'Stock', False),
        # Additional consumer
        ('ABNB', 'Airbnb Inc.', 'Consumer', 'Stock', False),
        ('BKNG', 'Booking Holdings', 'Consumer', 'Stock', False),
        ('EXPE', 'Expedia Group', 'Consumer', 'Stock', False),
        ('MAR', 'Marriott International', 'Consumer', 'Stock', False),
        ('HLT', 'Hilton Worldwide', 'Consumer', 'Stock', False),
        ('CMG', 'Chipotle Mexican Grill', 'Consumer', 'Stock', False),
        ('YUM', 'Yum! Brands', 'Consumer', 'Stock', False),
        ('DPZ', 'Domino\'s Pizza', 'Consumer', 'Stock', False),
        ('LULU', 'Lululemon Athletica', 'Consumer', 'Stock', False),
        ('ROST', 'Ross Stores', 'Consumer', 'Stock', False),
        ('TJX', 'TJX Companies', 'Consumer', 'Stock', False),
        ('DLTR', 'Dollar Tree', 'Consumer', 'Stock', False),
        ('DG', 'Dollar General', 'Consumer', 'Stock', False),
        # Additional healthcare
        ('MRNA', 'Moderna Inc.', 'Healthcare', 'Stock', False),
        ('REGN', 'Regeneron Pharmaceuticals', 'Healthcare', 'Stock', False),
        ('VRTX', 'Vertex Pharmaceuticals', 'Healthcare', 'Stock', False),
        ('GILD', 'Gilead Sciences', 'Healthcare', 'Stock', False),
        ('BIIB', 'Biogen Inc.', 'Healthcare', 'Stock', False),
        ('ILMN', 'Illumina Inc.', 'Healthcare', 'Stock', False),
        ('DXCM', 'DexCom Inc.', 'Healthcare', 'Stock', False),
        ('ISRG', 'Intuitive Surgical', 'Healthcare', 'Stock', False),
        ('ZTS', 'Zoetis Inc.', 'Healthcare', 'Stock', False),
        ('IDXX', 'IDEXX Laboratories', 'Healthcare', 'Stock', False),
        # Additional finance
        ('SCHW', 'Charles Schwab', 'Finance', 'Stock', False),
        ('CME', 'CME Group', 'Finance', 'Stock', False),
        ('ICE', 'Intercontinental Exchange', 'Finance', 'Stock', False),
        ('MCO', 'Moody\'s Corporation', 'Finance', 'Stock', False),
        ('SPGI', 'S&P Global', 'Finance', 'Stock', False),
        ('MSCI', 'MSCI Inc.', 'Finance', 'Stock', False),
        ('CB', 'Chubb Limited', 'Finance', 'Stock', False),
        ('AON', 'Aon PLC', 'Finance', 'Stock', False),
        ('TRV', 'Travelers Companies', 'Finance', 'Stock', False),
        # Additional industrial
        ('FDX', 'FedEx Corporation', 'Industrial', 'Stock', False),
        ('CSX', 'CSX Corporation', 'Industrial', 'Stock', False),
        ('UNP', 'Union Pacific', 'Industrial', 'Stock', False),
        ('NSC', 'Norfolk Southern', 'Industrial', 'Stock', False),
        ('WM', 'Waste Management', 'Industrial', 'Stock', False),
        ('RSG', 'Republic Services', 'Industrial', 'Stock', False),
        ('EMR', 'Emerson Electric', 'Industrial', 'Stock', False),
        ('ETN', 'Eaton Corporation', 'Industrial', 'Stock', False),
        ('ROK', 'Rockwell Automation', 'Industrial', 'Stock', False),
        ('PCAR', 'PACCAR Inc.', 'Industrial', 'Stock', False),
        # Additional energy
        ('OXY', 'Occidental Petroleum', 'Energy', 'Stock', False),
        ('PSX', 'Phillips 66', 'Energy', 'Stock', False),
        ('VLO', 'Valero Energy', 'Energy', 'Stock', False),
        ('MPC', 'Marathon Petroleum', 'Energy', 'Stock', False),
        ('HAL', 'Halliburton Company', 'Energy', 'Stock', False),
        ('BKR', 'Baker Hughes', 'Energy', 'Stock', False),
        ('DVN', 'Devon Energy', 'Energy', 'Stock', False),
        ('FANG', 'Diamondback Energy', 'Energy', 'Stock', False),
        # Additional materials
        ('FCX', 'Freeport-McMoRan', 'Materials', 'Stock', False),
        ('NEM', 'Newmont Corporation', 'Materials', 'Stock', False),
        ('NUE', 'Nucor Corporation', 'Materials', 'Stock', False),
        ('DOW', 'Dow Inc.', 'Materials', 'Stock', False),
        ('DD', 'DuPont de Nemours', 'Materials', 'Stock', False),
        ('PPG', 'PPG Industries', 'Materials', 'Stock', False),
        ('SHW', 'Sherwin-Williams', 'Materials', 'Stock', False),
        ('ECL', 'Ecolab Inc.', 'Materials', 'Stock', False),
        # Additional utilities
        ('AEP', 'American Electric Power', 'Utilities', 'Stock', False),
        ('D', 'Dominion Energy', 'Utilities', 'Stock', False),
        ('EXC', 'Exelon Corporation', 'Utilities', 'Stock', False),
        ('XEL', 'Xcel Energy', 'Utilities', 'Stock', False),
        ('WEC', 'WEC Energy Group', 'Utilities', 'Stock', False),
        ('ES', 'Eversource Energy', 'Utilities', 'Stock', False),
        ('ED', 'Consolidated Edison', 'Utilities', 'Stock', False),
        # Additional real estate
        ('EQIX', 'Equinix Inc.', 'Real Estate', 'Stock', False),
        ('DLR', 'Digital Realty Trust', 'Real Estate', 'Stock', False),
        ('PSA', 'Public Storage', 'Real Estate', 'Stock', False),
        ('SPG', 'Simon Property Group', 'Real Estate', 'Stock', False),
        ('O', 'Realty Income Corp.', 'Real Estate', 'Stock', False),
        ('WELL', 'Welltower Inc.', 'Real Estate', 'Stock', False),
        ('AVB', 'AvalonBay Communities', 'Real Estate', 'Stock', False),
        ('EQR', 'Equity Residential', 'Real Estate', 'Stock', False),
    ]
    return additional


def load_stock_data() -> List[tuple]:
    """Load comprehensive stock data from multiple sources"""
    global _stock_data_cache, _stock_data_loaded

    if _stock_data_loaded and _stock_data_cache:
        return _stock_data_cache

    logger = Logger.get_instance()
    logger.info("Fetching stock data from online sources...")

    all_stocks = {}  # Use dict to deduplicate by symbol

    # Fetch from multiple sources
    sp500 = fetch_sp500_stocks()
    logger.info(f"Fetched {len(sp500)} S&P 500 stocks")
    for stock in sp500:
        all_stocks[stock[0]] = stock

    nasdaq100 = fetch_nasdaq100_stocks()
    logger.info(f"Fetched {len(nasdaq100)} Nasdaq 100 stocks")
    for stock in nasdaq100:
        if stock[0] not in all_stocks:
            all_stocks[stock[0]] = stock

    # Add additional large caps
    additional = fetch_additional_large_caps()
    for stock in additional:
        if stock[0] not in all_stocks:
            all_stocks[stock[0]] = stock

    # Add ETFs
    for etf in ETF_DATA:
        all_stocks[etf[0]] = etf

    _stock_data_cache = list(all_stocks.values())
    _stock_data_loaded = True

    logger.info(f"Total stocks loaded: {len(_stock_data_cache)}")
    return _stock_data_cache


def get_stock_data() -> List[tuple]:
    """Get stock data, loading if necessary"""
    global _stock_data_cache, _stock_data_loaded
    if not _stock_data_loaded:
        return load_stock_data()
    return _stock_data_cache


# Available sectors for filtering
SECTORS = ['All', 'Technology', 'Healthcare', 'Finance', 'Consumer', 'Energy',
           'Industrial', 'Communication', 'Materials', 'Utilities', 'Real Estate',
           'Index', 'Bonds', 'International', 'Dividend', 'Thematic', 'Commodities', 'Other']

# Asset types for filtering
ASSET_TYPES = ['All', 'Stocks', 'ETFs', 'S&P 500']


class StockDiscoveryTab:
    """Tab for discovering and researching stocks"""

    def __init__(self, notebook, data_manager, refresh_callback: Callable):
        self.initialized = False
        self.notebook = notebook
        self.data_manager = data_manager
        self.refresh_callback = refresh_callback
        self.logger = Logger.get_instance()
        self.logger.debug("Entered")

        # Create main frame
        self.frame = ttk.Frame(notebook)
        self.notebook.add(self.frame, text="Discovery")

        # Cache
        self.info_cache = {}
        self.history_cache = {}
        self.performance_cache = {}  # {symbol: {period: change_pct}}
        self.price_history_cache = {}  # {symbol: DataFrame}

        # Loading state
        self.is_loading = False
        self.loading_progress = 0
        self.loading_total = 0
        self.preload_complete = False

        # Selected stock
        self.selected_symbol = None

        # Period for chart
        self.period_var = tk.StringVar(value="3mo")
        self.period_var.trace('w', self._on_period_change)

        # Chart view mode: 'line' or 'bars'
        self.chart_view_var = tk.StringVar(value="line")
        self._bars_data = None
        self._bars = None
        self._hover_annotation = None

        # Filter variables
        self.sector_var = tk.StringVar(value="All")
        self.type_var = tk.StringVar(value="All")
        self.performance_period = None  # None, '1d', '5d', '1mo', '3mo'
        self.performance_sort = None  # None, 'top', 'bottom'

        # Industry view mode
        self.industry_view_mode = False

        # Create UI
        self._create_layout()

        # Start background preloading
        self._start_preload()
        self.initialized = True

    def _create_layout(self):
        """Create the tab layout"""
        # Main container
        main_frame = ttk.Frame(self.frame, padding=10)
        main_frame.pack(fill='both', expand=True)

        # Left panel - Stock list with filters
        left_panel = ttk.Frame(main_frame, width=340)
        left_panel.pack(side='left', fill='y', padx=(0, 10))
        left_panel.pack_propagate(False)

        # Loading indicator at top
        self._create_loading_indicator(left_panel)

        self._create_search_section(left_panel)
        self._create_filter_section(left_panel)
        self._create_performance_section(left_panel)
        self._create_stock_list(left_panel)

        # Right panel - Stock details and chart
        right_panel = ttk.Frame(main_frame)
        right_panel.pack(side='left', fill='both', expand=True)

        self._create_details_section(right_panel)
        self._create_chart_section(right_panel)

    def _create_loading_indicator(self, parent):
        """Create loading indicator"""
        self.loading_frame = ttk.Frame(parent)
        self.loading_frame.pack(fill='x', pady=(0, 5))

        self.loading_label = ttk.Label(self.loading_frame, text="", foreground='#ffd93d')
        self.loading_label.pack(side='left')

        self.progress_bar = ttk.Progressbar(self.loading_frame, mode='determinate', length=200)
        self.progress_bar.pack(side='left', padx=(10, 0), fill='x', expand=True)

        # Hide initially
        self.loading_frame.pack_forget()

    def _create_search_section(self, parent):
        """Create search input"""
        search_frame = ttk.LabelFrame(parent, text="Search Stock", padding=10)
        search_frame.pack(fill='x', pady=(0, 10))

        # Search entry
        self.search_var = tk.StringVar()
        self.search_var.trace('w', self._on_search_change)

        search_entry = ttk.Entry(search_frame, textvariable=self.search_var, width=25)
        search_entry.pack(side='left', fill='x', expand=True, padx=(0, 5))

        search_btn = tb.Button(search_frame, text="Search", command=self._search_stock,
                               bootstyle="info")
        search_btn.pack(side='right')

        # Bind Enter key
        search_entry.bind('<Return>', lambda e: self._search_stock())

    def _create_filter_section(self, parent):
        """Create filter dropdowns for sector and type"""
        filter_frame = ttk.LabelFrame(parent, text="Filters", padding=5)
        filter_frame.pack(fill='x', pady=(0, 5))

        # Type filter (Stocks/ETFs/S&P 500)
        type_frame = ttk.Frame(filter_frame)
        type_frame.pack(fill='x', pady=2)

        ttk.Label(type_frame, text="Type:").pack(side='left', padx=(0, 5))
        type_combo = ttk.Combobox(type_frame, textvariable=self.type_var,
                                  values=ASSET_TYPES, state='readonly', width=15)
        type_combo.pack(side='left', fill='x', expand=True)
        type_combo.bind('<<ComboboxSelected>>', lambda e: self._apply_filters())

        # Sector filter
        sector_frame = ttk.Frame(filter_frame)
        sector_frame.pack(fill='x', pady=2)

        ttk.Label(sector_frame, text="Sector:").pack(side='left', padx=(0, 5))
        self.sector_combo = ttk.Combobox(sector_frame, textvariable=self.sector_var,
                                    values=SECTORS, state='readonly', width=15)
        self.sector_combo.pack(side='left', fill='x', expand=True)
        self.sector_combo.bind('<<ComboboxSelected>>', lambda e: self._apply_filters())

        # Button row
        btn_row = ttk.Frame(filter_frame)
        btn_row.pack(fill='x', pady=(5, 0))

        # Reset button
        tb.Button(btn_row, text="Reset", command=self._reset_filters,
                  bootstyle="secondary-outline", width=8).pack(side='left', padx=2)

        # Industry chart button
        self.industry_btn = tb.Button(btn_row, text="Industry Chart", command=self._show_industry_chart,
                  bootstyle="info-outline", width=14)
        self.industry_btn.pack(side='left', padx=2)

    def _create_performance_section(self, parent):
        """Create performance sorting buttons"""
        perf_frame = ttk.LabelFrame(parent, text="Performance", padding=5)
        perf_frame.pack(fill='x', pady=(0, 5))

        # Top performers row
        top_frame = ttk.Frame(perf_frame)
        top_frame.pack(fill='x', pady=2)

        ttk.Label(top_frame, text="Top:", foreground='#6bcf7f').pack(side='left', padx=(0, 5))
        for label, period in [("2D", "2d"), ("1W", "5d"), ("1M", "1mo"), ("3M", "3mo"), ("6M", "6mo"), ("1Y", "1y")]:
            btn = tb.Button(top_frame, text=label, width=3, 
                           command=lambda p=period: self._show_performers('top', p),
                           bootstyle="success-outline")
            btn.pack(side='left', padx=2)

        # Bottom performers row
        bottom_frame = ttk.Frame(perf_frame)
        bottom_frame.pack(fill='x', pady=2)

        ttk.Label(bottom_frame, text="Worst:", foreground='#ff6b6b').pack(side='left', padx=(0, 5))
        for label, period in [("2D", "2d"), ("1W", "5d"), ("1M", "1mo"), ("3M", "3mo"), ("6M", "6mo"), ("1Y", "1y")]:
            btn = tb.Button(bottom_frame, text=label, width=3,
                           command=lambda p=period: self._show_performers('bottom', p),
                           bootstyle="danger-outline")
            btn.pack(side='left', padx=2)

        # Clear performance filter
        tb.Button(perf_frame, text="Clear Performance Sort", command=self._clear_performance,
                  bootstyle="secondary-outline", width=20).pack(pady=(5, 0))

    def _create_stock_list(self, parent):
        """Create list of stocks"""
        self.list_frame = ttk.LabelFrame(parent, text="Stocks", padding=5)
        self.list_frame.pack(fill='both', expand=True)

        # Treeview with additional columns for performance view
        columns = ('symbol', 'name', 'change')
        self.stock_list = ttk.Treeview(self.list_frame, columns=columns, show='headings', height=15)

        # Track sort state
        self._sort_column = None
        self._sort_reverse = False

        # Configure column headings with sort commands
        self.stock_list.heading('symbol', text='Symbol', command=lambda: self._sort_stock_list('symbol'))
        self.stock_list.heading('name', text='Name', command=lambda: self._sort_stock_list('name'))
        self.stock_list.heading('change', text='Change', command=lambda: self._sort_stock_list('change'))
        self.stock_list.column('symbol', width=60, anchor='center')
        self.stock_list.column('name', width=160, anchor='w')
        self.stock_list.column('change', width=70, anchor='e')

        # Configure tags for coloring
        self.stock_list.tag_configure('gain', foreground='#6bcf7f')
        self.stock_list.tag_configure('loss', foreground='#ff6b6b')

        # Scrollbar
        scrollbar = ttk.Scrollbar(self.list_frame, orient='vertical', command=self.stock_list.yview)
        self.stock_list.configure(yscrollcommand=scrollbar.set)

        self.stock_list.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')

        # Populate with all stocks initially
        self._populate_stock_list()

        # Bind selection
        self.stock_list.bind('<<TreeviewSelect>>', self._on_stock_select)

    def _sort_stock_list(self, column: str):
        """Sort the stock list by the given column"""
        # Toggle sort direction if same column clicked again
        if self._sort_column == column:
            self._sort_reverse = not self._sort_reverse
        else:
            self._sort_column = column
            self._sort_reverse = False

        # Get all items with their values
        items = []
        for item_id in self.stock_list.get_children():
            values = self.stock_list.item(item_id, 'values')
            tags = self.stock_list.item(item_id, 'tags')
            items.append((item_id, values, tags))

        # Define sort key based on column
        def get_sort_key(item):
            values = item[1]
            if column == 'symbol':
                return values[0].lower()
            elif column == 'name':
                return values[1].lower()
            elif column == 'change':
                # Parse change value (e.g., "+12.5%" or "-3.2%")
                change_str = values[2] if len(values) > 2 else ''
                if not change_str or change_str == '':
                    return float('-inf') if not self._sort_reverse else float('inf')
                try:
                    # Remove % and parse as float
                    return float(change_str.replace('%', '').replace('+', ''))
                except ValueError:
                    return float('-inf') if not self._sort_reverse else float('inf')
            return ''

        # Sort items
        items.sort(key=get_sort_key, reverse=self._sort_reverse)

        # Reorder items in treeview
        for index, (item_id, values, tags) in enumerate(items):
            self.stock_list.move(item_id, '', index)

        # Update column heading to show sort direction
        sort_indicator = ' ▼' if self._sort_reverse else ' ▲'
        for col in ('symbol', 'name', 'change'):
            base_text = {'symbol': 'Symbol', 'name': 'Name', 'change': 'Change'}[col]
            if col == column:
                self.stock_list.heading(col, text=base_text + sort_indicator)
            else:
                self.stock_list.heading(col, text=base_text)

    def _populate_stock_list(self, stocks=None, show_change=False):
        """Populate the stock list with optional performance data"""
        # Clear existing items
        for item in self.stock_list.get_children():
            self.stock_list.delete(item)

        if stocks is None:
            # Use filtered stock data
            stocks = self._get_filtered_stocks()

        period = self.period_var.get()

        for stock_info in stocks:
            if len(stock_info) >= 5:
                symbol, name, sector, stype, is_sp500 = stock_info[:5]
                change = stock_info[5] if len(stock_info) > 5 else None
            else:
                symbol, name = stock_info[0], stock_info[1]
                change = None

            if show_change and change is not None:
                # Use provided change value (for performance sort)
                change_str = f"{change:+.1f}%"
                tag = 'gain' if change >= 0 else 'loss'
                self.stock_list.insert('', 'end', iid=symbol, values=(symbol, name, change_str), tags=(tag,))
            elif self.preload_complete and not show_change:
                # Show change based on current chart period
                cached_change = self._get_cached_performance(symbol, period)
                if cached_change is not None:
                    change_str = f"{cached_change:+.1f}%"
                    tag = 'gain' if cached_change >= 0 else 'loss'
                    self.stock_list.insert('', 'end', iid=symbol, values=(symbol, name, change_str), tags=(tag,))
                else:
                    self.stock_list.insert('', 'end', iid=symbol, values=(symbol, name, ''))
            else:
                self.stock_list.insert('', 'end', iid=symbol, values=(symbol, name, ''))

    def _get_filtered_stocks(self):
        """Get stocks filtered by current settings"""
        filtered = []
        type_filter = self.type_var.get()
        sector_filter = self.sector_var.get()

        for symbol, name, sector, stype, is_sp500 in get_stock_data():
            # Type filter
            if type_filter == 'Stocks' and stype != 'Stock':
                continue
            elif type_filter == 'ETFs' and stype != 'ETF':
                continue
            elif type_filter == 'S&P 500' and not is_sp500:
                continue

            # Sector filter
            if sector_filter != 'All' and sector != sector_filter:
                continue

            filtered.append((symbol, name, sector, stype, is_sp500))

        return filtered

    def _apply_filters(self):
        """Apply current filters to the stock list"""
        self.performance_period = None
        self.performance_sort = None
        self.list_frame.config(text="Stocks")
        self._populate_stock_list()

    def _reset_filters(self):
        """Reset all filters to default"""
        self.type_var.set('All')
        self.sector_var.set('All')
        self.performance_period = None
        self.performance_sort = None
        self.list_frame.config(text="Stocks")
        self._populate_stock_list()

    def _show_performers(self, sort_type: str, period: str):
        """Show top or bottom performers for the given period"""
        self.performance_sort = sort_type
        self.performance_period = period
        self.industry_view_mode = False

        # Get filtered stocks
        stocks = self._get_filtered_stocks()

        # Update label
        period_labels = {'1d': '1 Day', '5d': '1 Week', '1mo': '1 Month', '3mo': '3 Month', '6mo': '6 Month', '1y': '1 Year'}
        sort_label = 'Top' if sort_type == 'top' else 'Worst'
        self.list_frame.config(text=f"{sort_label} Performers - {period_labels.get(period, period)}")

        # Check if data is preloaded
        if not self.preload_complete:
            # Show loading and fetch in background
            self._show_loading(f"Loading {period_labels.get(period, period)} data...")
            threading.Thread(target=self._load_performers_async,
                           args=(stocks, sort_type, period), daemon=True).start()
            return

        # Use cached data
        stocks_with_perf = []
        for symbol, name, sector, stype, is_sp500 in stocks:
            change = self._get_cached_performance(symbol, period)
            if change is not None:
                # Filter: top performers only positive, worst performers only negative
                if sort_type == 'top' and change <= 0:
                    continue
                if sort_type == 'bottom' and change >= 0:
                    continue
                stocks_with_perf.append((symbol, name, sector, stype, is_sp500, change))

        # Sort by performance
        if sort_type == 'top':
            stocks_with_perf.sort(key=lambda x: x[5], reverse=True)
        else:
            stocks_with_perf.sort(key=lambda x: x[5])

        # Show top/bottom 20
        self._populate_stock_list(stocks_with_perf[:20], show_change=True)

    def _load_performers_async(self, stocks, sort_type, period):
        """Load performer data asynchronously"""
        stocks_with_perf = []
        total = len(stocks)

        for i, (symbol, name, sector, stype, is_sp500) in enumerate(stocks):
            change = self._get_performance(symbol, period)
            if change is not None:
                # Filter: top performers only positive, worst performers only negative
                if sort_type == 'top' and change <= 0:
                    pass  # Skip negative for top performers
                elif sort_type == 'bottom' and change >= 0:
                    pass  # Skip positive for worst performers
                else:
                    stocks_with_perf.append((symbol, name, sector, stype, is_sp500, change))

            # Update progress
            self.frame.after(0, lambda p=i+1, t=total: self._update_loading_progress(p, t))

        # Sort by performance
        if sort_type == 'top':
            stocks_with_perf.sort(key=lambda x: x[5], reverse=True)
        else:
            stocks_with_perf.sort(key=lambda x: x[5])

        # Update UI on main thread
        self.frame.after(0, lambda: self._finish_loading_performers(stocks_with_perf[:20]))

    def _finish_loading_performers(self, stocks_with_perf):
        """Finish loading performers on main thread"""
        self._hide_loading()
        self._populate_stock_list(stocks_with_perf, show_change=True)

    def _get_cached_performance(self, symbol: str, period: str) -> float:
        """Get cached performance percentage based on the time interval.

        Calculates % change from the start of the interval to the most recent price.
        """
        # Check local cache first (faster)
        cache_key = f"{symbol}_{period}"
        if cache_key in self.performance_cache:
            return self.performance_cache[cache_key]

        # Try to calculate from cached price history for more accurate interval-based change
        cache = get_cache()
        cached_prices = cache.get_price_history(symbol)
        if cached_prices:
            change = self._calculate_change_from_prices(cached_prices, period)
            if change is not None:
                self.performance_cache[cache_key] = change
                return change

        # Fall back to centralized file cache
        return cache.get_single_performance(symbol, period)

    def _calculate_change_from_prices(self, prices: Dict[str, float], period: str) -> Optional[float]:
        """Calculate % change from cached price history based on period.

        Returns the % change from the start of the interval to the most recent price.
        """
        if not prices:
            return None

        # Map period to number of days
        period_days = {
            '1d': 1,
            '5d': 5,
            '1mo': 30,
            '3mo': 90,
            '6mo': 180,
            '1y': 365,
            '5y': 1825,
        }

        days = period_days.get(period)
        if days is None:
            return None

        # Sort dates and find the prices
        sorted_dates = sorted(prices.keys())
        if len(sorted_dates) < 2:
            return None

        # Get most recent price (end of interval)
        end_date_str = sorted_dates[-1]
        end_price = prices[end_date_str]

        # Find the price at the start of the interval
        target_start_date = datetime.now() - timedelta(days=days)
        start_price = None

        # Find the closest date at or before the target start date
        for date_str in sorted_dates:
            try:
                date = datetime.strptime(date_str, '%Y-%m-%d')
                if date <= target_start_date:
                    start_price = prices[date_str]
                else:
                    # Passed the target date, use the previous valid price
                    break
            except Exception:
                continue

        # If no price found before target, use the earliest available
        if start_price is None and sorted_dates:
            start_price = prices[sorted_dates[0]]

        if start_price is None or start_price <= 0:
            return None

        # Calculate percentage change
        return ((end_price - start_price) / start_price) * 100

    def _get_performance(self, symbol: str, period: str) -> float:
        """Get performance percentage for a symbol over a period"""
        # Check local memory cache first
        cache_key = f"{symbol}_{period}"
        if cache_key in self.performance_cache:
            return self.performance_cache[cache_key]

        # Check centralized file cache
        cached = get_cache().get_single_performance(symbol, period)
        if cached is not None:
            self.performance_cache[cache_key] = cached
            return cached

        try:
            ticker = rate_limited_ticker(symbol)
            # For 1d period, use 2d to ensure we have previous day's close
            fetch_period = '2d' if period == '1d' else period
            hist = ticker.history(period=fetch_period)

            if len(hist) >= 2:
                start_price = hist['Close'].iloc[0]
                end_price = hist['Close'].iloc[-1]
                change = ((end_price - start_price) / start_price) * 100
                self.performance_cache[cache_key] = change
                # Update centralized cache
                get_cache().update_performance(symbol, period, change)
                return change
            elif len(hist) == 1 and period == '1d':
                # Fallback: use previous close from ticker info
                info = ticker.info
                prev_close = info.get('previousClose') or info.get('regularMarketPreviousClose')
                current = info.get('currentPrice') or info.get('regularMarketPrice')
                if prev_close and current:
                    change = ((current - prev_close) / prev_close) * 100
                    self.performance_cache[cache_key] = change
                    get_cache().update_performance(symbol, period, change)
                    return change
        except Exception as e:
            self.logger.error(f"Error getting performance for {symbol}: {e}")

        return None

    def _clear_performance(self):
        """Clear performance sorting"""
        self.performance_period = None
        self.performance_sort = None
        self.industry_view_mode = False
        self.list_frame.config(text="Stocks")
        self._apply_filters()

    def _on_period_change(self, *args):
        """Handle chart period change - update stock list and chart"""
        # Update chart if a stock is selected
        if self.selected_symbol and not self.industry_view_mode:
            self._update_chart()
        elif self.industry_view_mode:
            # Refresh industry chart with new period
            sector = self.sector_var.get()
            if sector != 'All':
                sector_stocks = [(s[0], s[1]) for s in get_stock_data() if s[2] == sector]
                if sector_stocks:
                    self._plot_industry_chart(sector, sector_stocks)

        # Update stock list change % if not in performance sort mode
        if self.performance_sort is None and self.preload_complete:
            self._refresh_stock_list_change()

    def _refresh_stock_list_change(self):
        """Refresh the change % column in stock list based on current period"""
        period = self.period_var.get()

        # Update each item in the treeview
        for item_id in self.stock_list.get_children():
            symbol = self.stock_list.set(item_id, 'symbol')
            change = self._get_cached_performance(symbol, period)

            if change is not None:
                change_str = f"{change:+.1f}%"
                tag = 'gain' if change >= 0 else 'loss'
                self.stock_list.set(item_id, 'change', change_str)
                self.stock_list.item(item_id, tags=(tag,))
            else:
                self.stock_list.set(item_id, 'change', '')

    # ============================================================
    # PRELOADING METHODS
    # ============================================================

    def _start_preload(self):
        """Start background preloading of stock data"""
        self._show_loading("Fetching stock list...")
        threading.Thread(target=self._preload_all_data, daemon=True).start()

    def _safe_after(self, func):
        if self.frame:
            try:
                self.frame.after(0, func)
            except Exception as e:
                self.logger.error(f"after() failed: {e}")

    def _preload_all_data(self):
        """Preload performance and price history data using batch fetching"""
        stock_data = get_stock_data()
        symbols = [s[0] for s in stock_data]

        self._safe_after(self._populate_stock_list)
        self._safe_after(lambda: self.loading_label.config(text="Loading performance data..."))

        periods = ['1d', '5d', '1mo', '3mo']
        cache = get_cache()

        # Step 1: Batch fetch performance data for each period
        for i, period in enumerate(periods):
            try:
                self._safe_after(lambda p=period, idx=i: self.loading_label.config(
                    text=f"Fetching {p} performance... ({idx+1}/{len(periods)})"
                ))

                # Check which symbols need fetching (not in cache)
                symbols_to_fetch = cache.get_missing_symbols(symbols, period)

                if symbols_to_fetch:
                    # Batch fetch performance data
                    batch_results = batch_fetch_performance(symbols_to_fetch, period)

                    # Store results in cache
                    for symbol, change in batch_results.items():
                        self.performance_cache[f"{symbol}_{period}"] = change
                        cache.update_performance(symbol, period, change)

                # Update progress (first 40% for performance data)
                progress = ((i + 1) / len(periods)) * 40
                self._safe_after(lambda p=progress: self._update_loading_progress(int(p), 100))

            except Exception as e:
                self.logger.error(f"Error batch fetching {period} data: {e}")

        # Step 2: Batch fetch 5-year price history
        self._safe_after(lambda: self.loading_label.config(text="Fetching 5-year price history..."))

        try:
            # Check which symbols need price history
            symbols_needing_history = cache.get_symbols_needing_price_history(symbols)

            if symbols_needing_history:
                self.logger.info(f"Fetching price history for {len(symbols_needing_history)} symbols")

                # Batch in chunks to avoid memory issues (100 symbols at a time)
                chunk_size = 100
                total_chunks = (len(symbols_needing_history) + chunk_size - 1) // chunk_size

                for chunk_idx in range(total_chunks):
                    start_idx = chunk_idx * chunk_size
                    end_idx = min(start_idx + chunk_size, len(symbols_needing_history))
                    chunk_symbols = symbols_needing_history[start_idx:end_idx]

                    self._safe_after(lambda c=chunk_idx+1, t=total_chunks: self.loading_label.config(
                        text=f"Fetching price history... (batch {c}/{t})"
                    ))

                    # Batch fetch this chunk
                    history_results = batch_fetch_price_history(chunk_symbols)

                    # Store in cache
                    for symbol, prices in history_results.items():
                        cache.update_price_history(symbol, prices)

                    # Update progress (40-100% for price history)
                    progress = 40 + ((chunk_idx + 1) / total_chunks) * 60
                    self._safe_after(lambda p=progress: self._update_loading_progress(int(p), 100))

            else:
                self.logger.info("Price history cache is up to date")
                self._safe_after(lambda: self._update_loading_progress(100, 100))

        except Exception as e:
            self.logger.error(f"Error batch fetching price history: {e}")

        # Mark complete
        self._safe_after(self._finish_preload)

    def _finish_preload(self):
        """Finish preloading on main thread"""
        self.preload_complete = True
        self._on_preload_complete()
        

    def _on_preload_complete(self):
        """Called when preload finishes - update UI and save cache"""
        self._hide_loading()
        self._refresh_stock_list_change()

        # Flush performance data to disk cache
        cache = get_cache()
        for period in ['1d', '5d', '1mo', '3mo']:
            cache.flush_performance_cache(period)

    def _show_loading(self, message: str):
        """Show loading indicator"""
        self.is_loading = True
        self.loading_label.config(text=message)
        self.progress_bar['value'] = 0
        self.loading_frame.pack(fill='x', pady=(0, 5), before=self.loading_frame.master.winfo_children()[1])

    def _update_loading_progress(self, current: int, total: int):
        """Update loading progress"""
        if total > 0:
            progress = (current / total) * 100
            self.progress_bar['value'] = progress
            self.loading_label.config(text=f"Loading... {current}/{total}")

    def _hide_loading(self):
        """Hide loading indicator"""
        self.is_loading = False
        self.loading_frame.pack_forget()

    # ============================================================
    # INDUSTRY CHART METHODS
    # ============================================================

    def _show_industry_chart(self):
        """Show chart comparing stocks in selected industry/sector"""
        sector = self.sector_var.get()
        if sector == 'All':
            show_warning(self.frame, "Please select a specific sector to view industry chart.")
            return

        self.industry_view_mode = True
        self.selected_symbol = None

        # Get stocks in this sector
        sector_stocks = [(s[0], s[1]) for s in get_stock_data() if s[2] == sector]

        if not sector_stocks:
            show_warning(self.frame, f"No stocks found in {sector} sector.")
            return

        # Update list frame title
        self.list_frame.config(text=f"{sector} Stocks")
        self._populate_stock_list([(s[0], s[1], sector, 'Stock', True) for s in sector_stocks])

        # Plot industry chart
        self._plot_industry_chart(sector, sector_stocks)

    def _create_details_section(self, parent):
        """Create stock details display"""
        details_frame = ttk.LabelFrame(parent, text="Stock Details", padding=10)
        details_frame.pack(fill='x', pady=(0, 10))

        # Info grid
        info_frame = ttk.Frame(details_frame)
        info_frame.pack(fill='x')

        # Row 1
        ttk.Label(info_frame, text="Symbol:", font=get_scaled_font('Segoe UI', FontSizes.NORMAL, 'bold')).grid(
            row=0, column=0, padx=5, pady=3, sticky='e')
        self.symbol_label = ttk.Label(info_frame, text="-", font=get_scaled_font('Segoe UI', FontSizes.LARGE, 'bold'),
                                      foreground='#4a90e2')
        self.symbol_label.grid(row=0, column=1, padx=5, pady=3, sticky='w')

        ttk.Label(info_frame, text="Price:", font=get_scaled_font('Segoe UI', FontSizes.NORMAL, 'bold')).grid(
            row=0, column=2, padx=5, pady=3, sticky='e')
        self.price_label = ttk.Label(info_frame, text="-", font=get_scaled_font('Segoe UI', FontSizes.LARGE, 'bold'),
                                     foreground='#6bcf7f')
        self.price_label.grid(row=0, column=3, padx=5, pady=3, sticky='w')

        ttk.Label(info_frame, text="Change:", font=get_scaled_font('Segoe UI', FontSizes.NORMAL, 'bold')).grid(
            row=0, column=4, padx=5, pady=3, sticky='e')
        self.change_label = ttk.Label(info_frame, text="-", font=get_scaled_font('Segoe UI', FontSizes.LARGE, 'bold'))
        self.change_label.grid(row=0, column=5, padx=5, pady=3, sticky='w')

        # Row 2
        ttk.Label(info_frame, text="Name:").grid(row=1, column=0, padx=5, pady=3, sticky='e')
        self.name_label = ttk.Label(info_frame, text="-", wraplength=200)
        self.name_label.grid(row=1, column=1, columnspan=2, padx=5, pady=3, sticky='w')

        ttk.Label(info_frame, text="Market Cap:").grid(row=1, column=3, padx=5, pady=3, sticky='e')
        self.mcap_label = ttk.Label(info_frame, text="-")
        self.mcap_label.grid(row=1, column=4, columnspan=2, padx=5, pady=3, sticky='w')

        # Row 3
        ttk.Label(info_frame, text="52W High:").grid(row=2, column=0, padx=5, pady=3, sticky='e')
        self.high_label = ttk.Label(info_frame, text="-")
        self.high_label.grid(row=2, column=1, padx=5, pady=3, sticky='w')

        ttk.Label(info_frame, text="52W Low:").grid(row=2, column=2, padx=5, pady=3, sticky='e')
        self.low_label = ttk.Label(info_frame, text="-")
        self.low_label.grid(row=2, column=3, padx=5, pady=3, sticky='w')

        ttk.Label(info_frame, text="Volume:").grid(row=2, column=4, padx=5, pady=3, sticky='e')
        self.volume_label = ttk.Label(info_frame, text="-")
        self.volume_label.grid(row=2, column=5, padx=5, pady=3, sticky='w')

        # Add to holdings button
        btn_frame = ttk.Frame(details_frame)
        btn_frame.pack(fill='x', pady=(10, 0))

        self.add_btn = tb.Button(btn_frame, text="Add to Holdings", command=self._add_to_holdings,
                                 bootstyle="success", state='disabled')
        self.add_btn.pack(side='left')

        # Period selector
        ttk.Label(btn_frame, text="Chart Period:").pack(side='left', padx=(20, 5))
        periods = [("1M", "1mo"), ("3M", "3mo"), ("6M", "6mo"), ("1Y", "1y"), ("5Y", "5y")]
        for label, value in periods:
            ttk.Radiobutton(btn_frame, text=label, variable=self.period_var, value=value,
                           command=self._update_chart).pack(side='left', padx=3)

        # Chart view toggle (line vs daily bars)
        ttk.Separator(btn_frame, orient='vertical').pack(side='left', fill='y', padx=10)
        ttk.Label(btn_frame, text="View:").pack(side='left', padx=(0, 5))
        self.line_btn = tb.Button(btn_frame, text="Line", width=6,
                                  command=lambda: self._set_chart_view('line'),
                                  bootstyle="info")
        self.line_btn.pack(side='left', padx=2)
        self.bars_btn = tb.Button(btn_frame, text="Daily ±", width=7,
                                  command=lambda: self._set_chart_view('bars'),
                                  bootstyle="info-outline")
        self.bars_btn.pack(side='left', padx=2)

    def _create_chart_section(self, parent):
        """Create price chart"""
        chart_frame = ttk.LabelFrame(parent, text="Price History", padding=5)
        chart_frame.pack(fill='both', expand=True)

        self.fig, self.ax = plt.subplots(figsize=(10, 5))
        self.fig.patch.set_facecolor("#1e1e1e")
        self.ax.set_facecolor("#1e1e1e")

        self.canvas = FigureCanvasTkAgg(self.fig, chart_frame)
        self.canvas.get_tk_widget().pack(fill='both', expand=True)

        # Initial empty state
        self._show_empty_chart("Select a stock to view price history")

    def _on_search_change(self, *args):
        """Filter stock list based on search input"""
        search_term = self.search_var.get().upper()
        self.industry_view_mode = False

        # Clear and repopulate
        for item in self.stock_list.get_children():
            self.stock_list.delete(item)

        # Get change for current chart period
        period = self.period_var.get()

        for symbol, name, sector, stype, is_sp500 in get_stock_data():
            if search_term in symbol or search_term in name.upper():
                change = self._get_cached_performance(symbol, period)
                if change is not None:
                    change_str = f"{change:+.1f}%"
                    tag = 'gain' if change >= 0 else 'loss'
                    self.stock_list.insert('', 'end', iid=symbol, values=(symbol, name, change_str), tags=(tag,))
                else:
                    self.stock_list.insert('', 'end', iid=symbol, values=(symbol, name, ''))

    def _search_stock(self):
        """Search for a specific stock symbol"""
        symbol = self.search_var.get().strip().upper()
        if not symbol:
            return

        # Try to load the stock
        self._load_stock_details(symbol)

    def _on_stock_select(self, event):
        """Handle stock selection from list"""
        selection = self.stock_list.selection()
        if selection:
            symbol = selection[0]
            self._load_stock_details(symbol)

    def _load_stock_details(self, symbol: str):
        """Load and display details for a stock"""
        self.selected_symbol = symbol

        try:
            # Get stock info
            if symbol in self.info_cache:
                info = self.info_cache[symbol]
            else:
                ticker = rate_limited_ticker(symbol)
                info = ticker.info
                self.info_cache[symbol] = info

            # Update labels
            self.symbol_label.config(text=symbol)

            current_price = info.get('currentPrice') or info.get('regularMarketPrice') or 0
            self.price_label.config(text=f"${current_price:,.2f}")

            # Store current price for interval change calculation
            self._current_stock_price = current_price

            # Update the change label based on selected period
            self._update_change_display()

            self.name_label.config(text=info.get('longName') or info.get('shortName') or symbol)

            market_cap = info.get('marketCap') or 0
            if market_cap >= 1e12:
                mcap_str = f"${market_cap/1e12:.2f}T"
            elif market_cap >= 1e9:
                mcap_str = f"${market_cap/1e9:.2f}B"
            elif market_cap >= 1e6:
                mcap_str = f"${market_cap/1e6:.2f}M"
            else:
                mcap_str = f"${market_cap:,.0f}"
            self.mcap_label.config(text=mcap_str)

            self.high_label.config(text=f"${info.get('fiftyTwoWeekHigh', 0):,.2f}")
            self.low_label.config(text=f"${info.get('fiftyTwoWeekLow', 0):,.2f}")

            volume = info.get('volume') or info.get('regularMarketVolume') or 0
            if volume >= 1e6:
                vol_str = f"{volume/1e6:.2f}M"
            elif volume >= 1e3:
                vol_str = f"{volume/1e3:.1f}K"
            else:
                vol_str = f"{volume:,.0f}"
            self.volume_label.config(text=vol_str)

            # Enable add button
            self.add_btn.config(state='normal')

            # Update chart
            self._update_chart()

        except Exception as e:
            self.logger.error(f"Error loading stock {symbol}: {e}")
            show_error(self.frame, f"Could not load data for {symbol}")

    def _update_change_display(self):
        """Update the change label based on selected period interval"""
        if not self.selected_symbol:
            return

        period = self.period_var.get()
        current_price = getattr(self, '_current_stock_price', 0)

        if current_price <= 0:
            self.change_label.config(text="-", foreground='gray')
            return

        # Get period-based change percentage
        change_pct = self._get_cached_performance(self.selected_symbol, period)

        if change_pct is not None:
            # Calculate dollar amount change from percentage
            # If price went up by X%, then start_price * (1 + X/100) = current_price
            # So start_price = current_price / (1 + X/100)
            start_price = current_price / (1 + change_pct / 100)
            change_amount = current_price - start_price

            # Format period label
            period_labels = {'1mo': '1M', '3mo': '3M', '6mo': '6M', '1y': '1Y', '5y': '5Y'}
            period_label = period_labels.get(period, period)

            if change_pct >= 0:
                self.change_label.config(
                    text=f"+${change_amount:,.2f} (+{change_pct:.2f}%) {period_label}",
                    foreground='#6bcf7f')
            else:
                self.change_label.config(
                    text=f"-${abs(change_amount):,.2f} ({change_pct:.2f}%) {period_label}",
                    foreground='#ff6b6b')
        else:
            self.change_label.config(text="-", foreground='gray')

    def _set_chart_view(self, view: str):
        """Set the chart view mode and update button styles"""
        self.chart_view_var.set(view)

        # Update button styles to indicate selection
        if view == 'line':
            self.line_btn.config(bootstyle="info")
            self.bars_btn.config(bootstyle="info-outline")
        else:
            self.line_btn.config(bootstyle="info-outline")
            self.bars_btn.config(bootstyle="info")

        # Update chart display
        if self.selected_symbol and not self.industry_view_mode:
            self._update_chart()

    def _update_chart(self):
        """Update the price chart using cached data when available"""
        if not self.selected_symbol:
            return

        # Also update the change display when period changes
        self._update_change_display()

        symbol = self.selected_symbol
        period = self.period_var.get()
        cache_key = f"{symbol}_{period}"

        try:
            hist = None

            # Check memory cache first
            if cache_key in self.history_cache:
                hist = self.history_cache[cache_key]
            else:
                # Try to use file-cached price history
                cache = get_cache()
                cached_prices = cache.get_price_history(symbol)

                if cached_prices:
                    # Convert cached data to DataFrame
                    hist = self._convert_cached_prices_to_df(cached_prices, period)

                if hist is None or hist.empty:
                    # Fallback to yfinance with rate limiting
                    ticker = rate_limited_ticker(symbol)
                    hist = ticker.history(period=period)

                if hist is not None and not hist.empty:
                    self.history_cache[cache_key] = hist

            if hist is None or hist.empty:
                self._show_empty_chart("No historical data available")
                return

            # Check which chart view to display
            if self.chart_view_var.get() == 'bars':
                self._plot_daily_bars_chart(hist, symbol)
            else:
                self._plot_line_chart(hist)

        except Exception as e:
            self.logger.error(f"Error updating chart for {symbol}: {e}")
            self._show_empty_chart("Error loading chart data")

    def _plot_line_chart(self, hist):
        """Plot the standard line chart"""
        # Clear bars chart state
        self._bars_data = None
        self._bars = None
        self._hover_annotation = None

        # Clear and plot
        self.ax.clear()
        self.ax.set_facecolor("#1e1e1e")

        # Determine color based on overall trend
        start_price = hist['Close'].iloc[0]
        end_price = hist['Close'].iloc[-1]
        color = '#6bcf7f' if end_price >= start_price else '#ff6b6b'

        # Plot
        self.ax.fill_between(hist.index, hist['Close'], alpha=0.3, color=color)
        self.ax.plot(hist.index, hist['Close'], linewidth=2, color=color)

        # Styling
        self.ax.set_xlabel("Date", fontsize=10, color='wheat')
        self.ax.set_ylabel("Price ($)", fontsize=10, color='wheat')
        self.ax.tick_params(colors='wheat', labelsize=9)
        for spine in self.ax.spines.values():
            spine.set_color('wheat')

        # Add current price line
        self.ax.axhline(y=end_price, color='#ffd93d', linestyle='--', linewidth=1, alpha=0.7)
        self.ax.text(hist.index[-1], end_price, f' ${end_price:.2f}',
                    color='#ffd93d', fontsize=9, va='center')

        # Format y-axis
        self.ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'${x:,.2f}'))

        self.fig.autofmt_xdate()
        self.fig.tight_layout()
        self.canvas.draw()

    def _plot_daily_bars_chart(self, hist, symbol: str):
        """Plot daily gain/loss bars with red/green colors and hover tooltips"""
        self.ax.clear()
        self.ax.set_facecolor("#1e1e1e")

        # Calculate daily changes
        hist = hist.copy()
        hist['PrevClose'] = hist['Close'].shift(1)
        hist['Change'] = hist['Close'] - hist['PrevClose']
        hist['ChangePct'] = (hist['Change'] / hist['PrevClose']) * 100

        # Remove first row (no previous close)
        hist = hist.dropna(subset=['PrevClose'])

        if hist.empty:
            self._show_empty_chart("Insufficient data for daily bars view")
            return

        # Prepare bar colors
        colors = ['#6bcf7f' if c >= 0 else '#ff6b6b' for c in hist['ChangePct']]

        # Create bar positions
        x_positions = range(len(hist))
        bar_width = 0.8

        # Plot bars
        bars = self.ax.bar(x_positions, hist['ChangePct'], width=bar_width, color=colors, alpha=0.85)

        # Add zero line
        self.ax.axhline(y=0, color='wheat', linestyle='-', linewidth=1, alpha=0.5)

        # Set x-axis labels (show subset of dates to avoid crowding)
        dates = hist.index.tolist()
        if len(dates) > 20:
            # Show every nth label
            step = max(1, len(dates) // 10)
            tick_positions = list(range(0, len(dates), step))
            tick_labels = [dates[i].strftime('%m/%d') for i in tick_positions]
        else:
            tick_positions = list(range(len(dates)))
            tick_labels = [d.strftime('%m/%d') for d in dates]

        self.ax.set_xticks(tick_positions)
        self.ax.set_xticklabels(tick_labels, rotation=45, ha='right')

        # Styling
        self.ax.set_xlabel("Date", fontsize=10, color='wheat')
        self.ax.set_ylabel("Daily Change (%)", fontsize=10, color='wheat')
        self.ax.set_title(f"{symbol} Daily Changes", fontsize=12, color='wheat', fontweight='bold')
        self.ax.tick_params(colors='wheat', labelsize=9)
        for spine in self.ax.spines.values():
            spine.set_color('wheat')

        # Format y-axis as percentage
        self.ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'{x:+.1f}%'))

        # Store data for hover functionality
        self._bars_data = hist.reset_index()
        self._bars_x_positions = x_positions
        self._bars = bars
        self._hover_annotation = None

        # Connect hover event
        self.canvas.mpl_connect('motion_notify_event', self._on_bar_hover)

        self.fig.tight_layout()
        self.canvas.draw()

    def _on_bar_hover(self, event):
        """Handle mouse hover over daily bars to show tooltip"""
        if not hasattr(self, '_bars_data') or self._bars_data is None:
            return

        if event.inaxes != self.ax:
            # Mouse left the axes, hide annotation
            if self._hover_annotation:
                self._hover_annotation.set_visible(False)
                self.canvas.draw_idle()
            return

        # Find which bar we're hovering over
        bar_idx = None
        for i, bar in enumerate(self._bars):
            if bar.contains(event)[0]:
                bar_idx = i
                break

        if bar_idx is None:
            # Check if we're close to a bar by x position
            if event.xdata is not None:
                closest_idx = int(round(event.xdata))
                if 0 <= closest_idx < len(self._bars_data):
                    bar_idx = closest_idx

        if bar_idx is not None and 0 <= bar_idx < len(self._bars_data):
            row = self._bars_data.iloc[bar_idx]
            date = row.iloc[0]  # First column is the date index
            change = row['Change']
            change_pct = row['ChangePct']
            close_price = row['Close']

            # Generate trading strategy suggestion
            strategy = self._get_trading_strategy(change_pct, bar_idx)

            # Format tooltip text
            date_str = date.strftime('%Y-%m-%d') if hasattr(date, 'strftime') else str(date)
            tooltip_text = (
                f"Date: {date_str}\n"
                f"Close: ${close_price:.2f}\n"
                f"Change: ${change:+.2f} ({change_pct:+.2f}%)\n"
                f"Strategy: {strategy}"
            )

            # Determine tooltip position - wrap to left near right border
            total_bars = len(self._bars_data)
            near_right_edge = bar_idx > total_bars * 0.75

            if near_right_edge:
                x_offset = -10
                h_align = 'right'
            else:
                x_offset = 10
                h_align = 'left'

            # Create or update annotation
            if self._hover_annotation is None:
                self._hover_annotation = self.ax.annotate(
                    tooltip_text,
                    xy=(bar_idx, change_pct),
                    xytext=(x_offset, 10),
                    textcoords='offset points',
                    fontsize=9,
                    color='white',
                    bbox=dict(boxstyle='round,pad=0.5', facecolor='#333333', edgecolor='#666666', alpha=0.95),
                    ha=h_align,
                    va='bottom'
                )
            else:
                self._hover_annotation.set_text(tooltip_text)
                self._hover_annotation.xy = (bar_idx, change_pct)
                self._hover_annotation.set_ha(h_align)
                self._hover_annotation.xyann = (x_offset, 10)
                self._hover_annotation.set_visible(True)

            self.canvas.draw_idle()
        else:
            if self._hover_annotation:
                self._hover_annotation.set_visible(False)
                self.canvas.draw_idle()

    def _get_trading_strategy(self, change_pct: float, bar_idx: int) -> str:
        """Get trading strategy suggestion based on daily change pattern"""
        # Check recent pattern if we have enough data
        if not hasattr(self, '_bars_data') or bar_idx < 2:
            # Simple strategy based on magnitude
            if change_pct > 3:
                return "Large gain - consider taking profits"
            elif change_pct > 1:
                return "Steady gain - momentum continues"
            elif change_pct < -3:
                return "Large drop - watch for support levels"
            elif change_pct < -1:
                return "Pullback - potential buying opportunity"
            else:
                return "Consolidation - watch for breakout"

        # Look at recent pattern (last 3 days)
        recent_data = self._bars_data.iloc[max(0, bar_idx-2):bar_idx+1]
        recent_changes = recent_data['ChangePct'].tolist()

        # Calculate average and trend
        avg_change = sum(recent_changes) / len(recent_changes)
        consecutive_up = all(c > 0 for c in recent_changes)
        consecutive_down = all(c < 0 for c in recent_changes)

        if consecutive_up:
            if change_pct > 2:
                return "Strong rally - consider trailing stop"
            else:
                return "Uptrend building - hold position"
        elif consecutive_down:
            if change_pct < -2:
                return "Downtrend - wait for reversal signal"
            else:
                return "Weakness - monitor support levels"
        elif change_pct > 2 and recent_changes[-2] < 0:
            return "Gap up reversal - momentum shift possible"
        elif change_pct < -2 and recent_changes[-2] > 0:
            return "Gap down reversal - watch for bounce"
        elif abs(avg_change) < 0.5:
            return "Range-bound - wait for direction"
        elif change_pct > 0:
            return "Green day - trend uncertain"
        else:
            return "Red day - assess risk tolerance"

    def _convert_cached_prices_to_df(self, cached_prices: Dict[str, float], period: str) -> pd.DataFrame:
        """Convert cached price dict to DataFrame filtered by period"""
        if not cached_prices:
            return pd.DataFrame()

        # Calculate cutoff date based on period
        period_days = {
            '1mo': 30,
            '3mo': 90,
            '6mo': 180,
            '1y': 365,
            '5y': 1825,
        }

        days = period_days.get(period, 90)
        cutoff_date = datetime.now() - timedelta(days=days)

        # Filter and convert to DataFrame
        filtered_data = []
        for date_str, price in cached_prices.items():
            try:
                date = datetime.strptime(date_str, '%Y-%m-%d')
                if date >= cutoff_date:
                    filtered_data.append({'Date': date, 'Close': price})
            except Exception:
                continue

        if not filtered_data:
            return pd.DataFrame()

        df = pd.DataFrame(filtered_data)
        df.set_index('Date', inplace=True)
        df.sort_index(inplace=True)
        return df

    def _show_empty_chart(self, message: str):
        """Show empty state for chart"""
        self.ax.clear()
        self.ax.set_facecolor("#1e1e1e")
        self.ax.text(0.5, 0.5, message, ha='center', va='center',
                    color='wheat', fontsize=12, transform=self.ax.transAxes)
        self.ax.set_xticks([])
        self.ax.set_yticks([])
        for spine in self.ax.spines.values():
            spine.set_visible(False)
        self.canvas.draw()

    def _plot_industry_chart(self, sector: str, sector_stocks: List[tuple]):
        """Plot industry chart showing individual stocks and sector average using cached data"""
        period = self.period_var.get()

        self.ax.clear()
        self.ax.set_facecolor("#1e1e1e")

        # Collect price history for all stocks in sector
        all_histories = {}
        common_dates = None
        cache = get_cache()

        for symbol, name in sector_stocks:
            try:
                hist = None

                # Try cached data first
                cached_prices = cache.get_price_history(symbol)
                if cached_prices:
                    hist = self._convert_cached_prices_to_df(cached_prices, period)

                # Fallback to yfinance if needed with rate limiting
                if hist is None or hist.empty:
                    ticker = rate_limited_ticker(symbol)
                    hist = ticker.history(period=period)

                if hist is not None and not hist.empty:
                    # Normalize to percentage change from start
                    start_price = hist['Close'].iloc[0]
                    hist['Normalized'] = ((hist['Close'] - start_price) / start_price) * 100
                    all_histories[symbol] = hist

                    if common_dates is None:
                        common_dates = set(hist.index)
                    else:
                        common_dates = common_dates.intersection(set(hist.index))
            except Exception as e:
                self.logger.error(f"Error fetching {symbol} for industry chart: {e}")

        if not all_histories:
            self._show_empty_chart(f"No data available for {sector} sector")
            return

        # Convert to sorted list
        common_dates = sorted(list(common_dates))

        if len(common_dates) < 2:
            self._show_empty_chart(f"Insufficient data for {sector} sector")
            return

        # Plot individual stocks with transparency
        colors = plt.cm.tab10(np.linspace(0, 1, len(all_histories)))

        for i, (symbol, hist) in enumerate(all_histories.items()):
            # Filter to common dates
            hist_filtered = hist[hist.index.isin(common_dates)]
            self.ax.plot(hist_filtered.index, hist_filtered['Normalized'],
                        linewidth=1.5, alpha=0.5, color=colors[i], label=symbol)

        # Calculate and plot sector average
        avg_values = []
        for date in common_dates:
            daily_values = []
            for symbol, hist in all_histories.items():
                if date in hist.index:
                    daily_values.append(hist.loc[date, 'Normalized'])
            if daily_values:
                avg_values.append(np.mean(daily_values))
            else:
                avg_values.append(0)

        # Plot average line (thicker, more prominent)
        self.ax.plot(common_dates, avg_values, linewidth=3, color='#ffd93d',
                    label=f'{sector} Average', linestyle='-', alpha=1.0)

        # Add horizontal line at 0%
        self.ax.axhline(y=0, color='wheat', linestyle='--', linewidth=1, alpha=0.5)

        # Styling
        self.ax.set_xlabel("Date", fontsize=10, color='wheat')
        self.ax.set_ylabel("% Change", fontsize=10, color='wheat')
        self.ax.set_title(f"{sector} Sector Performance", fontsize=12, color='wheat', fontweight='bold')
        self.ax.tick_params(colors='wheat', labelsize=9)
        for spine in self.ax.spines.values():
            spine.set_color('wheat')

        # Legend
        legend = self.ax.legend(loc='upper left', fontsize=8, framealpha=0.9, ncol=2)
        for text in legend.get_texts():
            text.set_color('wheat')

        # Format y-axis as percentage
        self.ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'{x:+.1f}%'))

        self.fig.autofmt_xdate()
        self.fig.tight_layout()
        self.canvas.draw()

    def _add_to_holdings(self):
        """Add selected stock to holdings"""
        if not self.selected_symbol:
            return

        symbol = self.selected_symbol
        info = self.info_cache.get(symbol, {})
        current_price = info.get('currentPrice') or info.get('regularMarketPrice') or 0

        # Show dialog to enter shares
        self._show_add_dialog(symbol, current_price)

    def _show_add_dialog(self, symbol: str, current_price: float):
        """Show dialog to add holding"""
        from utils import center_dialog

        dialog = tk.Toplevel(self.frame)
        dialog.withdraw()
        dialog.title(f"Add {symbol} to Holdings")
        dialog.geometry("380x320")
        dialog.transient(self.frame)
        dialog.configure(bg='#2b3e50')
        center_dialog(dialog, self.frame)
        dialog.deiconify()
        dialog.grab_set()

        main_frame = ttk.Frame(dialog, padding=20)
        main_frame.pack(fill='both', expand=True)

        # Symbol display
        ttk.Label(main_frame, text=f"Adding: {symbol}", font=get_scaled_font('Segoe UI', FontSizes.XLARGE, 'bold'),
                 foreground='#4a90e2').pack(pady=(0, 15))

        # Current price
        ttk.Label(main_frame, text=f"Current Price: ${current_price:.2f}").pack()

        # Shares input
        shares_frame = ttk.Frame(main_frame)
        shares_frame.pack(pady=10)

        ttk.Label(shares_frame, text="Number of Shares:").pack(side='left', padx=(0, 10))
        shares_var = tk.StringVar(value="1")
        shares_entry = ttk.Entry(shares_frame, textvariable=shares_var, width=15)
        shares_entry.pack(side='left')

        # Purchase price input
        price_frame = ttk.Frame(main_frame)
        price_frame.pack(pady=5)

        ttk.Label(price_frame, text="Purchase Price:").pack(side='left', padx=(0, 10))
        price_var = tk.StringVar(value=f"{current_price:.2f}")
        price_entry = ttk.Entry(price_frame, textvariable=price_var, width=15)
        price_entry.pack(side='left')

        # Purchase date input
        date_frame = ttk.Frame(main_frame)
        date_frame.pack(pady=10)

        ttk.Label(date_frame, text="Purchase Date:").pack(side='left', padx=(0, 10))
        date_entry = DateEntry(date_frame, width=15)
        date_entry.pack(side='left')

        # Buttons
        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(pady=20)

        def add_holding():
            try:
                shares = float(shares_var.get())
                price = float(price_var.get())
            except ValueError:
                show_warning(dialog, "Please enter valid numbers.")
                return

            if shares <= 0:
                show_warning(dialog, "Shares must be greater than 0.")
                return

            result = self.data_manager.add_stock_holding(
                symbol=symbol,
                shares=shares,
                purchase_price=price,
                purchase_date=date_entry.entry.get()
            )

            if result:
                dialog.destroy()
                self.refresh_callback()
                show_info(self.frame, f"Added {shares} shares of {symbol} to holdings.")
            else:
                show_error(dialog, "Failed to add holding.")

        tb.Button(btn_frame, text="Add", command=add_holding, bootstyle="success").pack(side='left', padx=10)
        tb.Button(btn_frame, text="Cancel", command=dialog.destroy, bootstyle="secondary").pack(side='left', padx=10)

    def update_display(self):
        """Refresh display - called when tab is shown"""
        self.logger.debug("Entered")
        # Nothing to refresh on initial load
        pass
