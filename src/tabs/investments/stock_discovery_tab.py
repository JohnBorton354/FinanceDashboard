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
from utils import show_info, show_warning, show_error, bind_date_autoformat
from stock_cache import get_cache, rate_limited_ticker, rate_limited_download, get_rate_limiter, calculate_period_change, is_api_queries_disabled
from scaling import FontSizes, get_scaled_font, scaled_dialog_size
# SettingsTab imported late in _start_preload to avoid circular import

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
    # ── Vanguard: Broad Market ───────────────────────────────────────────────
    ('VOO',  'Vanguard S&P 500 ETF',                    'Index',         'ETF', False),
    ('VTI',  'Vanguard Total Stock Market ETF',          'Index',         'ETF', False),
    ('VT',   'Vanguard Total World Stock ETF',           'International', 'ETF', False),
    ('VXUS', 'Vanguard Total International Stock ETF',   'International', 'ETF', False),
    ('VV',   'Vanguard Large-Cap ETF',                   'Index',         'ETF', False),
    ('VO',   'Vanguard Mid-Cap ETF',                     'Index',         'ETF', False),
    ('VB',   'Vanguard Small-Cap ETF',                   'Index',         'ETF', False),
    # ── Vanguard: Style ─────────────────────────────────────────────────────
    ('VUG',  'Vanguard Growth ETF',                      'Index',         'ETF', False),
    ('VTV',  'Vanguard Value ETF',                       'Index',         'ETF', False),
    ('VBK',  'Vanguard Small-Cap Growth ETF',            'Index',         'ETF', False),
    ('VBR',  'Vanguard Small-Cap Value ETF',             'Index',         'ETF', False),
    ('VOT',  'Vanguard Mid-Cap Growth ETF',              'Index',         'ETF', False),
    ('VOE',  'Vanguard Mid-Cap Value ETF',               'Index',         'ETF', False),
    # ── Vanguard: Sector ────────────────────────────────────────────────────
    ('VGT',  'Vanguard Information Technology ETF',      'Technology',    'ETF', False),
    ('VHT',  'Vanguard Health Care ETF',                 'Healthcare',    'ETF', False),
    ('VFH',  'Vanguard Financials ETF',                  'Finance',       'ETF', False),
    ('VNQ',  'Vanguard Real Estate ETF',                 'Real Estate',   'ETF', False),
    ('VDE',  'Vanguard Energy ETF',                      'Energy',        'ETF', False),
    ('VIS',  'Vanguard Industrials ETF',                 'Industrial',    'ETF', False),
    ('VCR',  'Vanguard Consumer Discretionary ETF',      'Consumer',      'ETF', False),
    ('VDC',  'Vanguard Consumer Staples ETF',            'Consumer',      'ETF', False),
    ('VOX',  'Vanguard Communication Services ETF',      'Communication', 'ETF', False),
    ('VAW',  'Vanguard Materials ETF',                   'Materials',     'ETF', False),
    ('VPU',  'Vanguard Utilities ETF',                   'Utilities',     'ETF', False),
    # ── Vanguard: International ─────────────────────────────────────────────
    ('VEA',  'Vanguard FTSE Developed Markets ETF',      'International', 'ETF', False),
    ('VWO',  'Vanguard FTSE Emerging Markets ETF',       'International', 'ETF', False),
    ('VGK',  'Vanguard FTSE Europe ETF',                 'International', 'ETF', False),
    ('VPL',  'Vanguard FTSE Pacific ETF',                'International', 'ETF', False),
    ('VNQI', 'Vanguard Global ex-US Real Estate ETF',    'Real Estate',   'ETF', False),
    # ── Vanguard: Dividend ──────────────────────────────────────────────────
    ('VIG',  'Vanguard Dividend Appreciation ETF',       'Dividend',      'ETF', False),
    ('VYM',  'Vanguard High Dividend Yield ETF',         'Dividend',      'ETF', False),
    ('VYMI', 'Vanguard International High Dividend ETF', 'Dividend',      'ETF', False),
    # ── Vanguard: Fixed Income ──────────────────────────────────────────────
    ('BND',  'Vanguard Total Bond Market ETF',           'Bonds',         'ETF', False),
    ('BNDX', 'Vanguard Total International Bond ETF',    'Bonds',         'ETF', False),
    ('BSV',  'Vanguard Short-Term Bond ETF',             'Bonds',         'ETF', False),
    ('BIV',  'Vanguard Intermediate-Term Bond ETF',      'Bonds',         'ETF', False),
    ('BLV',  'Vanguard Long-Term Bond ETF',              'Bonds',         'ETF', False),
    ('VCSH', 'Vanguard Short-Term Corp Bond ETF',        'Bonds',         'ETF', False),
    ('VCIT', 'Vanguard Intermediate-Term Corp Bond ETF', 'Bonds',         'ETF', False),
    ('VCLT', 'Vanguard Long-Term Corp Bond ETF',         'Bonds',         'ETF', False),
    ('VGSH', 'Vanguard Short-Term Treasury ETF',         'Bonds',         'ETF', False),
    ('VGIT', 'Vanguard Intermediate-Term Treasury ETF',  'Bonds',         'ETF', False),
    ('VGLT', 'Vanguard Long-Term Treasury ETF',          'Bonds',         'ETF', False),
    ('VTIP', 'Vanguard Short-Term Inflation-Protected',  'Bonds',         'ETF', False),
    ('VMBS', 'Vanguard Mortgage-Backed Securities ETF',  'Bonds',         'ETF', False),
    ('EDV',  'Vanguard Extended Duration Treasury ETF',  'Bonds',         'ETF', False),
    # ── Schwab: Broad Market ────────────────────────────────────────────────
    ('SCHB', 'Schwab U.S. Broad Market ETF',             'Index',         'ETF', False),
    ('SCHX', 'Schwab U.S. Large-Cap ETF',                'Index',         'ETF', False),
    ('SCHM', 'Schwab U.S. Mid-Cap ETF',                  'Index',         'ETF', False),
    ('SCHA', 'Schwab U.S. Small-Cap ETF',                'Index',         'ETF', False),
    # ── Schwab: Style ───────────────────────────────────────────────────────
    ('SCHG', 'Schwab U.S. Large-Cap Growth ETF',         'Index',         'ETF', False),
    ('SCHV', 'Schwab U.S. Large-Cap Value ETF',          'Index',         'ETF', False),
    # ── Schwab: International ───────────────────────────────────────────────
    ('SCHF', 'Schwab International Equity ETF',          'International', 'ETF', False),
    ('SCHE', 'Schwab Emerging Markets Equity ETF',       'International', 'ETF', False),
    ('SCHC', 'Schwab International Small-Cap ETF',       'International', 'ETF', False),
    # ── Schwab: Dividend & Real Estate ──────────────────────────────────────
    ('SCHD', 'Schwab U.S. Dividend Equity ETF',          'Dividend',      'ETF', False),
    ('SCHH', 'Schwab U.S. REIT ETF',                     'Real Estate',   'ETF', False),
    # ── Schwab: Fixed Income ────────────────────────────────────────────────
    ('SCHZ', 'Schwab U.S. Aggregate Bond ETF',           'Bonds',         'ETF', False),
    ('SCHP', 'Schwab U.S. TIPS ETF',                     'Bonds',         'ETF', False),
    ('SCHO', 'Schwab Short-Term U.S. Treasury ETF',      'Bonds',         'ETF', False),
    ('SCHR', 'Schwab Intermediate-Term Treasury ETF',    'Bonds',         'ETF', False),
    ('SCHQ', 'Schwab Long-Term U.S. Treasury ETF',       'Bonds',         'ETF', False),
    # ── SPDR: Index & Sector ────────────────────────────────────────────────
    ('SPY',  'SPDR S&P 500 ETF',                         'Index',         'ETF', False),
    ('IVV',  'iShares Core S&P 500 ETF',                 'Index',         'ETF', False),
    ('DIA',  'SPDR Dow Jones Industrial Average ETF',    'Index',         'ETF', False),
    ('MDY',  'SPDR S&P MidCap 400 ETF',                  'Index',         'ETF', False),
    # ('SLY',  'SPDR S&P 600 Small Cap ETF',               'Index',         'ETF', False),
    ('XLK',  'SPDR Technology Select Sector ETF',        'Technology',    'ETF', False),
    ('XLF',  'SPDR Financial Select Sector ETF',         'Finance',       'ETF', False),
    ('XLV',  'SPDR Health Care Select Sector ETF',       'Healthcare',    'ETF', False),
    ('XLE',  'SPDR Energy Select Sector ETF',            'Energy',        'ETF', False),
    ('XLY',  'SPDR Consumer Discretionary ETF',          'Consumer',      'ETF', False),
    ('XLP',  'SPDR Consumer Staples Select Sector ETF',  'Consumer',      'ETF', False),
    ('XLI',  'SPDR Industrial Select Sector ETF',        'Industrial',    'ETF', False),
    ('XLU',  'SPDR Utilities Select Sector ETF',         'Utilities',     'ETF', False),
    ('XLRE', 'SPDR Real Estate Select Sector ETF',       'Real Estate',   'ETF', False),
    ('XLB',  'SPDR Materials Select Sector ETF',         'Materials',     'ETF', False),
    ('XLC',  'SPDR Communication Services ETF',          'Communication', 'ETF', False),
    ('GLD',  'SPDR Gold Shares',                         'Commodities',   'ETF', False),
    ('GLDM', 'SPDR Gold MiniShares',                     'Commodities',   'ETF', False),
    # ── iShares: Index & Sector ─────────────────────────────────────────────
    ('IWM',  'iShares Russell 2000 ETF',                 'Index',         'ETF', False),
    ('IWB',  'iShares Russell 1000 ETF',                 'Index',         'ETF', False),
    ('IWV',  'iShares Russell 3000 ETF',                 'Index',         'ETF', False),
    ('IJH',  'iShares Core S&P Mid-Cap ETF',             'Index',         'ETF', False),
    ('IJR',  'iShares Core S&P Small-Cap ETF',           'Index',         'ETF', False),
    ('AGG',  'iShares Core U.S. Aggregate Bond ETF',     'Bonds',         'ETF', False),
    ('TLT',  'iShares 20+ Year Treasury Bond ETF',       'Bonds',         'ETF', False),
    ('SHY',  'iShares 1-3 Year Treasury Bond ETF',       'Bonds',         'ETF', False),
    ('IEF',  'iShares 7-10 Year Treasury Bond ETF',      'Bonds',         'ETF', False),
    ('LQD',  'iShares Investment Grade Corporate Bond',  'Bonds',         'ETF', False),
    ('HYG',  'iShares High Yield Corporate Bond ETF',    'Bonds',         'ETF', False),
    ('TIP',  'iShares TIPS Bond ETF',                    'Bonds',         'ETF', False),
    ('MBB',  'iShares MBS ETF',                          'Bonds',         'ETF', False),
    ('EFA',  'iShares MSCI EAFE ETF',                    'International', 'ETF', False),
    ('EEM',  'iShares MSCI Emerging Markets ETF',        'International', 'ETF', False),
    ('IEFA', 'iShares Core MSCI EAFE ETF',               'International', 'ETF', False),
    ('IEMG', 'iShares Core MSCI Emerging Markets ETF',   'International', 'ETF', False),
    ('IAU',  'iShares Gold Trust',                       'Commodities',   'ETF', False),
    ('SLV',  'iShares Silver Trust',                     'Commodities',   'ETF', False),
    # ── Invesco ─────────────────────────────────────────────────────────────
    ('QQQ',  'Invesco Nasdaq 100 ETF',                   'Index',         'ETF', False),
    ('QQQM', 'Invesco Nasdaq 100 ETF (smaller shares)',  'Index',         'ETF', False),
    ('RSP',  'Invesco S&P 500 Equal Weight ETF',         'Index',         'ETF', False),
    ('QQEW', 'First Trust Nasdaq 100 Equal Weight ETF',  'Index',         'ETF', False),
    # ── ARK / Thematic ──────────────────────────────────────────────────────
    ('ARKK', 'ARK Innovation ETF',                       'Thematic',      'ETF', False),
    ('ARKW', 'ARK Next Generation Internet ETF',         'Thematic',      'ETF', False),
    ('ARKG', 'ARK Genomic Revolution ETF',               'Thematic',      'ETF', False),
    ('ARKF', 'ARK Fintech Innovation ETF',               'Thematic',      'ETF', False),
    ('ARKQ', 'ARK Autonomous Tech & Robotics ETF',       'Thematic',      'ETF', False),
    ('BOTZ', 'Global X Robotics & AI ETF',               'Thematic',      'ETF', False),
    ('ROBO', 'ROBO Global Robotics & Automation ETF',    'Thematic',      'ETF', False),
    ('WCLD', 'WisdomTree Cloud Computing ETF',           'Thematic',      'ETF', False),
    ('CLOU', 'Global X Cloud Computing ETF',             'Thematic',      'ETF', False),
    ('CIBR', 'First Trust Cybersecurity ETF',            'Thematic',      'ETF', False),
    ('BUG',  'Global X Cybersecurity ETF',               'Thematic',      'ETF', False),
    ('ICLN', 'iShares Global Clean Energy ETF',          'Thematic',      'ETF', False),
    ('QCLN', 'First Trust NASDAQ Clean Edge Green ETF',  'Thematic',      'ETF', False),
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


def batch_fetch_price_history(symbols: List[str], years: int = 5,
                              start_date: str = None) -> Dict[str, Dict[str, float]]:
    """Fetch historical closing prices for multiple symbols at once.

    Args:
        symbols:    List of ticker symbols.
        years:      How many years of history to fetch (used when start_date is None).
        start_date: If provided, fetch only from this date (YYYY-MM-DD) to today.
                    Use this for incremental updates on symbols that already have
                    partial history cached.

    Returns:
        {symbol: {date_str: closing_price}}
    """
    logger = Logger.get_instance()
    results = {}

    if not symbols:
        return results

    try:
        if start_date:
            # Incremental: only the missing window
            end_date = (datetime.now() + timedelta(days=1)).strftime('%Y-%m-%d')
            data = rate_limited_download(
                symbols,
                start=start_date,
                end=end_date,
                group_by='ticker',
                progress=False,
                threads=True,
            )
        else:
            # Full history
            data = rate_limited_download(
                symbols,
                period=f'{years}y',
                group_by='ticker',
                progress=False,
                threads=True,
            )

        if data.empty:
            return results

        # Handle single vs multiple symbols (yfinance returns different structures)
        if len(symbols) == 1:
            symbol = symbols[0]
            if 'Close' in data.columns:
                prices = {}
                for date, price in data['Close'].items():
                    if pd.notna(price):
                        prices[date.strftime('%Y-%m-%d')] = float(price)
                if prices:
                    results[symbol] = prices
        else:
            for symbol in symbols:
                try:
                    if symbol in data.columns.get_level_values(0):
                        symbol_data = data[symbol]
                        if 'Close' in symbol_data.columns:
                            prices = {}
                            for date, price in symbol_data['Close'].items():
                                if pd.notna(price):
                                    prices[date.strftime('%Y-%m-%d')] = float(price)
                            if prices:
                                results[symbol] = prices
                except Exception as e:
                    logger.error(f"Error processing {symbol} history: {e}")

        logger.info(f"Batch fetched price history for {len(results)} symbols"
                    + (f" from {start_date}" if start_date else f" ({years}y)"))

    except Exception as e:
        logger.error(f"Error in batch price history fetch: {e}")

    return results


def _fetch_index_from_wikipedia(url: str, list_name: str) -> List[tuple]:
    """Generic Wikipedia table parser used by S&P 400 and S&P 600 fetchers."""
    cache = get_cache()
    logger = Logger.get_instance()

    cached = cache.get_stock_list(list_name)
    if cached:
        return cached

    try:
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
            stale = cache.get_stale_stock_list(list_name)
            return stale or []

        # Find the first table that contains a symbol/ticker column — different
        # Wikipedia pages place the holdings table at different positions.
        df = None
        symbol_col = name_col = sector_col = None
        for table in tables:
            cols_lower = {str(c).lower(): c for c in table.columns}
            sc = next((cols_lower[n] for n in ['symbol', 'ticker', 'stock symbol'] if n in cols_lower), None)
            if sc:
                df = table
                symbol_col = sc
                name_col   = next((cols_lower[n] for n in ['security', 'company', 'name'] if n in cols_lower), None)
                sector_col = next((cols_lower[n] for n in ['gics sector', 'sector', 'industry'] if n in cols_lower), None)
                break

        if df is None:
            stale = cache.get_stale_stock_list(list_name)
            return stale or []

        stocks = []
        for _, row in df.iterrows():
            try:
                symbol = str(row[symbol_col]).replace('.', '-').strip()
                if not symbol or len(symbol) > 6 or not symbol[0].isalpha():
                    continue
                name = str(row[name_col]) if name_col else symbol
                gics_sector = str(row[sector_col]) if sector_col else 'Other'
                sector = GICS_SECTOR_MAP.get(gics_sector, 'Other')
                stocks.append((symbol, name, sector, 'Stock', False))
            except Exception:
                continue

        if stocks:
            cache.save_stock_list(list_name, stocks)
            logger.info(f"Fetched {len(stocks)} stocks for {list_name}")
            return stocks

        stale = cache.get_stale_stock_list(list_name)
        return stale or []

    except Exception as e:
        logger.error(f"Error fetching {list_name}: {e}")
        stale = cache.get_stale_stock_list(list_name)
        return stale or []


def fetch_sp400_stocks() -> List[tuple]:
    """Fetch S&P 400 Mid-Cap components from Wikipedia."""
    return _fetch_index_from_wikipedia(
        'https://en.wikipedia.org/wiki/List_of_S%26P_400_companies',
        'sp400'
    )


def fetch_sp600_stocks() -> List[tuple]:
    """Fetch S&P 600 Small-Cap components from Wikipedia."""
    return _fetch_index_from_wikipedia(
        'https://en.wikipedia.org/wiki/List_of_S%26P_600_companies',
        'sp600'
    )


def fetch_russell1000_stocks() -> List[tuple]:
    """Fetch Russell 1000 components — largest 1000 US stocks by market cap."""
    return _fetch_index_from_wikipedia(
        'https://en.wikipedia.org/wiki/Russell_1000_Index',
        'russell1000'
    )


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
    """Load comprehensive stock data — S&P 1500 + Russell 1000 + ETFs."""
    global _stock_data_cache, _stock_data_loaded

    if _stock_data_loaded and _stock_data_cache:
        return _stock_data_cache

    logger = Logger.get_instance()
    logger.info("Fetching stock data from online sources...")

    all_stocks = {}  # dict keyed by symbol for deduplication

    # S&P 500 — large-cap anchor; keeps is_sp500=True flag
    sp500 = fetch_sp500_stocks()
    logger.info(f"S&P 500: {len(sp500)} stocks")
    for stock in sp500:
        all_stocks[stock[0]] = stock

    # Nasdaq 100 — fills in tech names/sectors where S&P uses generic 'Other'
    nasdaq100 = fetch_nasdaq100_stocks()
    logger.info(f"Nasdaq 100: {len(nasdaq100)} stocks")
    for stock in nasdaq100:
        if stock[0] not in all_stocks:
            all_stocks[stock[0]] = stock

    # S&P 400 Mid-Cap
    sp400 = fetch_sp400_stocks()
    logger.info(f"S&P 400: {len(sp400)} stocks")
    for stock in sp400:
        if stock[0] not in all_stocks:
            all_stocks[stock[0]] = stock

    # S&P 600 Small-Cap
    sp600 = fetch_sp600_stocks()
    logger.info(f"S&P 600: {len(sp600)} stocks")
    for stock in sp600:
        if stock[0] not in all_stocks:
            all_stocks[stock[0]] = stock

    # Russell 1000 — catches large-caps not in S&P indices
    russell1000 = fetch_russell1000_stocks()
    logger.info(f"Russell 1000: {len(russell1000)} stocks")
    for stock in russell1000:
        if stock[0] not in all_stocks:
            all_stocks[stock[0]] = stock

    # Manually curated extras (notable stocks not covered above)
    additional = fetch_additional_large_caps()
    for stock in additional:
        if stock[0] not in all_stocks:
            all_stocks[stock[0]] = stock

    # ETFs always win — overwrite any stock with the same symbol
    for etf in ETF_DATA:
        all_stocks[etf[0]] = etf

    _stock_data_cache = list(all_stocks.values())
    _stock_data_loaded = True

    logger.info(f"Total securities loaded: {len(_stock_data_cache)}")
    return _stock_data_cache


def get_stock_data(cache_only: bool = False) -> List[tuple]:
    """Get stock data, loading if necessary.

    Args:
        cache_only: If True, only return cached data (no network calls).
                   Returns ETF_DATA only if no cached stock lists exist.
    """
    global _stock_data_cache, _stock_data_loaded

    if _stock_data_loaded and _stock_data_cache:
        return _stock_data_cache

    if cache_only:
        # Only use cached data - no network calls
        return load_stock_data_from_cache()

    return load_stock_data()


def load_stock_data_from_cache() -> List[tuple]:
    """Load stock data from cache/database. If no cached data exists, scrape from Wikipedia.

    Returns cached stock lists + ETF data.
    """
    global _stock_data_cache, _stock_data_loaded

    if _stock_data_loaded and _stock_data_cache:
        return _stock_data_cache

    logger = Logger.get_instance()
    cache = get_cache()
    all_stocks = {}

    # Try to load each cached list (now backed by database)
    for list_name in ['sp500', 'nasdaq100', 'sp400', 'sp600', 'russell1000']:
        cached = cache.get_stock_list(list_name) or cache.get_stale_stock_list(list_name)
        if cached:
            logger.debug(f"Loaded {len(cached)} stocks from cached {list_name}")
            for stock in cached:
                if stock[0] not in all_stocks:
                    all_stocks[stock[0]] = stock

    # If no stock data in cache/database, trigger scraping from Wikipedia
    has_stock_data = any(s[3] == 'Stock' for s in all_stocks.values()) if all_stocks else False
    if not has_stock_data:
        logger.info("No stock data in cache - triggering Wikipedia scrape")
        return load_stock_data()  # This will scrape and save to database

    # ETFs always included (static data, no network needed)
    for etf in ETF_DATA:
        all_stocks[etf[0]] = etf

    _stock_data_cache = list(all_stocks.values())
    _stock_data_loaded = True
    logger.info(f"Loaded {len(_stock_data_cache)} securities from cache")

    return _stock_data_cache


# Available sectors for filtering
SECTORS = ['All', 'Technology', 'Healthcare', 'Finance', 'Consumer', 'Energy',
           'Industrial', 'Communication', 'Materials', 'Utilities', 'Real Estate',
           'Index', 'Bonds', 'International', 'Dividend', 'Thematic', 'Commodities', 'Other']

# Asset types for filtering
ASSET_TYPES = ['All', 'Stocks', 'ETFs', 'S&P 500']


def _format_mcap(value) -> str:
    """Format a raw market cap number into a compact string like '2.5T' or '850B'."""
    try:
        v = float(value)
    except (TypeError, ValueError):
        return '—'
    if v <= 0:
        return '—'
    if v >= 1e12:
        return f'{v/1e12:.1f}T'
    if v >= 1e9:
        return f'{v/1e9:.1f}B'
    if v >= 1e6:
        return f'{v/1e6:.0f}M'
    return f'{v:,.0f}'


def _parse_mcap_sort(text: str, missing) -> float:
    """Parse a compact market cap string back to a float for sorting."""
    t = text.strip()
    if not t or t == '—':
        return missing
    try:
        if t.endswith('T'):
            return float(t[:-1]) * 1e12
        if t.endswith('B'):
            return float(t[:-1]) * 1e9
        if t.endswith('M'):
            return float(t[:-1]) * 1e6
        return float(t.replace(',', ''))
    except ValueError:
        return missing


class StockDiscoveryTab:
    """Tab for discovering and researching stocks"""

    def __init__(self, notebook, data_manager, refresh_callback: Callable):
        self.initialized = False
        self._ui_created = False
        self.notebook = notebook
        self.data_manager = data_manager
        self.refresh_callback = refresh_callback
        self.logger = Logger.get_instance()
        self.logger.debug("Entered")

        # Create main frame with placeholder
        self.frame = ttk.Frame(notebook)
        self.notebook.add(self.frame, text="Discovery")

        # Cache
        self.info_cache = {}
        self.history_cache = {}
        self.performance_cache = {}  # {symbol: {period: change_pct}}
        self.price_history_cache = {}  # {symbol: DataFrame}
        self._market_caps: Dict[str, float] = {}  # loaded once from disk at preload

        # Loading state
        self.is_loading = False
        self.loading_progress = 0
        self.loading_total = 0
        self.preload_complete = False
        self._refresh_cancelled = False

        # Selected stock
        self.selected_symbol = None

        # Period for chart
        self.period_var = tk.StringVar(value="3mo")

        # Zoom level for chart (0-100, where 100 = full range, lower = zoomed in to recent data)
        self.zoom_var = tk.IntVar(value=100)

        # Chart view mode: 'line' or 'bars'
        self.chart_view_var = tk.StringVar(value="line")
        self._bars_data = None
        self._bars = None
        self._hover_annotation = None

        # Filter variables
        self.sector_var = tk.StringVar(value="All")
        self.type_var = tk.StringVar(value="All")

        # Industry view mode
        self.industry_view_mode = False

        # Load market caps from memory cache (fast - already in memory from preload)
        self._market_caps = get_cache().get_bulk_market_caps()

        # Mark as initialized - UI will be created lazily
        self.initialized = True

    def _ensure_ui_created(self):
        """Create UI if not already created (lazy initialization)"""
        if self._ui_created:
            return

        self._ui_created = True
        self.period_var.trace('w', self._on_period_change)

        # Create UI
        self._create_layout()

        # Mark preload as complete (no auto-preloading)
        self.preload_complete = True

    def _yield_to_event_loop(self):
        """Yield to the event loop to keep loading screen responsive"""
        try:
            self.frame.winfo_toplevel().update()
        except Exception:
            pass

    def _create_layout(self):
        """Create the tab layout"""
        # Main container
        main_frame = ttk.Frame(self.frame, padding=10)
        main_frame.pack(fill='both', expand=True)

        # Left panel - Stock list with filters
        left_panel = ttk.Frame(main_frame, width=510)
        left_panel.pack(side='left', fill='y', padx=(0, 10))
        left_panel.pack_propagate(False)

        # Loading indicator at top
        self._create_loading_indicator(left_panel)
        self._yield_to_event_loop()

        self._create_search_section(left_panel)
        self._yield_to_event_loop()

        self._create_filter_section(left_panel)
        self._yield_to_event_loop()

        self._create_stock_list(left_panel)
        self._yield_to_event_loop()

        # Right panel - Stock details and chart
        right_panel = ttk.Frame(main_frame)
        right_panel.pack(side='left', fill='both', expand=True)

        self._create_details_section(right_panel)
        self._yield_to_event_loop()

        self._create_chart_section(right_panel)
        self._yield_to_event_loop()

    def _create_loading_indicator(self, parent):
        """Create loading indicator with refresh button"""
        # Refresh controls row
        refresh_frame = ttk.Frame(parent)
        refresh_frame.pack(fill='x', pady=(0, 5))

        self._last_refresh_label = ttk.Label(
            refresh_frame, text="Last refresh: Never",
            font=get_scaled_font('Segoe UI', FontSizes.SMALL),
            foreground='#888888'
        )
        self._last_refresh_label.pack(side='left')

        # Refresh button with spinner
        self._refresh_btn_frame = ttk.Frame(refresh_frame)
        self._refresh_btn_frame.pack(side='right')

        self._spinner_chars = ['◐', '◓', '◑', '◒']
        self._spinner_index = 0
        self._spinner_running = False
        self._refresh_spinner = ttk.Label(self._refresh_btn_frame, text="◐", foreground='#58a6ff',
                                          font=get_scaled_font('Segoe UI', FontSizes.MEDIUM))
        self._refresh_spinner.pack(side='left', padx=(0, 5))
        self._refresh_spinner.pack_forget()  # Hidden initially

        self._refresh_btn = tb.Button(
            self._refresh_btn_frame, text="Refresh Data",
            command=self._on_refresh_clicked,
            bootstyle="info-outline"
        )
        self._refresh_btn.pack(side='left')

        # Loading indicator
        self.loading_frame = ttk.Frame(parent)
        self.loading_frame.pack(fill='x', pady=(0, 5))

        self.loading_label = ttk.Label(self.loading_frame, text="", foreground='#ffd93d')
        self.loading_label.pack(side='left')

        self.progress_bar = ttk.Progressbar(self.loading_frame, mode='determinate', length=200)
        self.progress_bar.pack(side='left', padx=(10, 0), fill='x', expand=True)

        # Cancel button (hidden initially, shown during refresh)
        self._cancel_btn = tb.Button(
            self.loading_frame, text="Cancel",
            command=self._on_cancel_refresh,
            bootstyle="danger-outline"
        )
        self._cancel_btn.pack(side='right', padx=(10, 0))
        self._cancel_btn.pack_forget()  # Hide initially

        # Hide loading indicator initially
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
        """Create filter with period buttons for list performance display"""
        filter_frame = ttk.LabelFrame(parent, text="Performance Period", padding=5)
        filter_frame.pack(fill='x', pady=(0, 5))

        # Period filter for performance change display in the list
        period_frame = ttk.Frame(filter_frame)
        period_frame.pack(fill='x', pady=2)

        self.list_period_var = tk.StringVar(value="1mo")
        periods = [("2D", "2d"), ("1W", "5d"), ("1M", "1mo"), ("3M", "3mo"),
                   ("6M", "6mo"), ("1Y", "1y"), ("2Y", "2y"), ("5Y", "5y")]
        for label, value in periods:
            rb = ttk.Radiobutton(period_frame, text=label, variable=self.list_period_var,
                                 value=value, command=self._on_list_period_change)
            rb.pack(side='left', padx=2)

        # Button row
        btn_row = ttk.Frame(filter_frame)
        btn_row.pack(fill='x', pady=(5, 0))

        # Reset button
        tb.Button(btn_row, text="Reset", command=self._reset_filters,
                  bootstyle="secondary-outline", width=8).pack(side='left', padx=2)

    def _create_stock_list(self, parent):
        """Create list of stocks"""
        self.list_frame = ttk.LabelFrame(parent, text="Stocks", padding=5)
        self.list_frame.pack(fill='both', expand=True)

        # Count label shown above the treeview
        self.count_label = ttk.Label(self.list_frame, text="", foreground='#888888',
                                     font=get_scaled_font('Segoe UI', FontSizes.SMALL))
        self.count_label.pack(anchor='w', pady=(0, 3))

        # Treeview with additional columns for performance view
        columns = ('symbol', 'name', 'mcap', 'change')
        self.stock_list = ttk.Treeview(self.list_frame, columns=columns, show='headings', height=25)

        # Track sort state
        self._sort_column = None
        self._sort_reverse = False

        # Configure column headings with sort commands
        self.stock_list.heading('symbol', text='Symbol', command=lambda: self._sort_stock_list('symbol'))
        self.stock_list.heading('name',   text='Name',   command=lambda: self._sort_stock_list('name'))
        self.stock_list.heading('mcap',   text='Mkt Cap', command=lambda: self._sort_stock_list('mcap'))
        self.stock_list.heading('change', text='Change',  command=lambda: self._sort_stock_list('change'))
        self.stock_list.column('symbol', width=65,  anchor='center', minwidth=55)
        self.stock_list.column('name',   width=200, anchor='w',      minwidth=100)
        self.stock_list.column('mcap',   width=95,  anchor='e',      minwidth=60)
        self.stock_list.column('change', width=80,  anchor='e',      minwidth=55)

        # Configure tags for coloring
        self.stock_list.tag_configure('gain', foreground='#6bcf7f')
        self.stock_list.tag_configure('loss', foreground='#ff6b6b')

        # Scrollbar
        scrollbar = ttk.Scrollbar(self.list_frame, orient='vertical', command=self.stock_list.yview)
        self.stock_list.configure(yscrollcommand=scrollbar.set)

        self.stock_list.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')

        # Market caps already loaded in __init__ from memory cache
        # Try to populate from cached stock list data (no network calls)
        self._populate_from_cache_or_prompt()

        # Bind selection
        self.stock_list.bind('<<TreeviewSelect>>', self._on_stock_select)

    def _populate_from_cache_or_prompt(self):
        """Populate stock list from cached data, or show refresh prompt if no cache.

        If _defer_population is True, this skips the heavy work and schedules it
        to run after the loading screen is dismissed.
        """
        # Check if we should defer population (during loading screen)
        if getattr(self, '_defer_population', False):
            self._deferred_populate_pending = True
            self.loading_label.config(text="Loading stock data...")
            return

        # Load stock data from cache only (no network calls)
        cached_data = get_stock_data(cache_only=True)

        if cached_data and len(cached_data) > len(ETF_DATA):
            # We have more than just ETFs - populate the list
            self._populate_stock_list()
        elif cached_data:
            # Only ETFs available - still show them
            self._populate_stock_list()
            self.loading_label.config(text="Only ETFs cached. Click Refresh to load stocks.")
        else:
            # No cached data at all - show prompt to click Refresh
            self._show_refresh_prompt()

    def set_deferred_mode(self, deferred: bool):
        """Enable/disable deferred population mode.

        When enabled, heavy operations are skipped during initial load and
        run later via run_deferred_population().
        """
        self._defer_population = deferred
        self._deferred_populate_pending = False

    def run_deferred_population(self):
        """Run any deferred population work in a background thread.

        Called after the loading screen is dismissed to populate the stock list
        without blocking the UI.
        """
        if not getattr(self, '_deferred_populate_pending', False):
            return

        self._deferred_populate_pending = False

        def _populate_in_background():
            """Prepare data in background thread"""
            try:
                # Get filtered stocks and calculate performance in background
                cached_data = get_stock_data(cache_only=True)
                if not cached_data:
                    self.frame.after(0, self._show_refresh_prompt)
                    return

                stocks = self._get_filtered_stocks()
                period = getattr(self, 'list_period_var', self.period_var).get()

                # Pre-calculate all performance data in background
                stock_data = []
                for stock_info in stocks:
                    if len(stock_info) >= 5:
                        symbol, name, sector, stype, is_sp500 = stock_info[:5]
                    else:
                        symbol, name = stock_info[0], stock_info[1]

                    mcap = self._market_caps.get(symbol, 0)
                    cached_change = self._get_cached_performance(symbol, period)
                    stock_data.append((symbol, name, mcap, cached_change))

                # Schedule UI update on main thread
                self.frame.after(0, lambda: self._populate_stock_list_from_data(stock_data))

            except Exception as e:
                self.logger.error(f"Error in deferred population: {e}")
                self.frame.after(0, self._show_refresh_prompt)

        # Run in background thread
        import threading
        thread = threading.Thread(target=_populate_in_background, daemon=True)
        thread.start()

    def _populate_stock_list_from_data(self, stock_data):
        """Populate stock list from pre-calculated data (called on main thread)."""
        for item in self.stock_list.get_children():
            self.stock_list.delete(item)

        for symbol, name, mcap, cached_change in stock_data:
            mcap_str = _format_mcap(mcap)

            if cached_change is not None:
                change_str = f"{cached_change:+.1f}%"
                tag = 'gain' if cached_change >= 0 else 'loss'
                self.stock_list.insert('', 'end', iid=symbol,
                                       values=(symbol, name, mcap_str, change_str), tags=(tag,))
            else:
                self.stock_list.insert('', 'end', iid=symbol,
                                       values=(symbol, name, mcap_str, ''))

        count = len(self.stock_list.get_children())
        self.count_label.config(text=f"{count:,} securities")
        self.loading_label.config(text="")

    def _show_refresh_prompt(self):
        """Show a prompt to click Refresh when no data is loaded"""
        # Clear any existing items
        for item in self.stock_list.get_children():
            self.stock_list.delete(item)
        # Insert a placeholder row
        self.stock_list.insert('', 'end', iid='_prompt',
                               values=('', 'Click Refresh to load stocks', '', ''))
        self.count_label.config(text="0 securities")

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
        def _is_missing(item):
            values = item[1]
            if column == 'mcap':
                v = values[2] if len(values) > 2 else ''
                return not v.strip() or v.strip() == '—'
            elif column == 'change':
                v = values[3] if len(values) > 3 else ''
                return not v.strip()
            return False

        def get_sort_key(item):
            values = item[1]
            if column == 'symbol':
                return values[0].lower()
            elif column == 'name':
                return values[1].lower()
            elif column == 'mcap':
                return _parse_mcap_sort(values[2] if len(values) > 2 else '', 0)
            elif column == 'change':
                change_str = values[3] if len(values) > 3 else ''
                try:
                    return float(change_str.replace('%', '').replace('+', ''))
                except (ValueError, AttributeError):
                    return 0
            return ''

        # Sort: valid items by key, missing items always at the bottom
        valid_items = [item for item in items if not _is_missing(item)]
        missing_items = [item for item in items if _is_missing(item)]
        valid_items.sort(key=get_sort_key, reverse=self._sort_reverse)
        items = valid_items + missing_items

        # Reorder items in treeview
        for index, (item_id, values, tags) in enumerate(items):
            self.stock_list.move(item_id, '', index)

        # Update column heading to show sort direction
        sort_indicator = ' ▼' if self._sort_reverse else ' ▲'
        base_texts = {'symbol': 'Symbol', 'name': 'Name', 'mcap': 'Mkt Cap', 'change': 'Change'}
        for col in base_texts:
            text = base_texts[col] + (sort_indicator if col == column else '')
            self.stock_list.heading(col, text=text)

    def _populate_stock_list(self, stocks=None, show_change=False):
        """Populate the stock list with optional performance data"""
        for item in self.stock_list.get_children():
            self.stock_list.delete(item)

        if stocks is None:
            stocks = self._get_filtered_stocks()

        # Use list period for performance display (not chart period)
        period = getattr(self, 'list_period_var', self.period_var).get()
        bulk = self._market_caps

        for stock_info in stocks:
            if len(stock_info) >= 5:
                symbol, name, sector, stype, is_sp500 = stock_info[:5]
                change = stock_info[5] if len(stock_info) > 5 else None
            else:
                symbol, name = stock_info[0], stock_info[1]
                change = None

            mcap_str = _format_mcap(bulk.get(symbol, 0))

            if show_change and change is not None:
                change_str = f"{change:+.1f}%"
                tag = 'gain' if change >= 0 else 'loss'
                self.stock_list.insert('', 'end', iid=symbol,
                                       values=(symbol, name, mcap_str, change_str), tags=(tag,))
            elif not show_change:
                # Always try to show cached performance from price history
                cached_change = self._get_cached_performance(symbol, period)
                if cached_change is not None:
                    change_str = f"{cached_change:+.1f}%"
                    tag = 'gain' if cached_change >= 0 else 'loss'
                    self.stock_list.insert('', 'end', iid=symbol,
                                           values=(symbol, name, mcap_str, change_str), tags=(tag,))
                else:
                    self.stock_list.insert('', 'end', iid=symbol,
                                           values=(symbol, name, mcap_str, ''))
            else:
                self.stock_list.insert('', 'end', iid=symbol,
                                       values=(symbol, name, mcap_str, ''))

        count = len(self.stock_list.get_children())
        self.count_label.config(text=f"{count:,} securities")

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
        self.logger.debug(f"Filters applied: type={self.type_var.get()}, sector={self.sector_var.get()}")
        self._populate_stock_list()

    def _on_list_period_change(self):
        """Handle period filter change - refresh change column and chart in background"""
        self.logger.debug(f"List period changed to {self.list_period_var.get()}")

        # Show loading indicator
        self._show_loading("Updating period...")

        def _update_in_background():
            """Run period update calculations in background thread"""
            try:
                period = self.list_period_var.get()

                # Collect all updates first (calculations in background)
                updates = []
                for item_id in self.stock_list.get_children():
                    symbol = self.stock_list.set(item_id, 'symbol')
                    change = self._get_cached_performance(symbol, period)
                    updates.append((item_id, change))

                # Apply updates on main thread
                def _apply_updates():
                    for item_id, change in updates:
                        if change is not None:
                            change_str = f"{change:+.1f}%"
                            tag = 'gain' if change >= 0 else 'loss'
                            self.stock_list.set(item_id, 'change', change_str)
                            self.stock_list.item(item_id, tags=(tag,))
                        else:
                            self.stock_list.set(item_id, 'change', '')

                    # Also update the chart if a stock is selected
                    if self.selected_symbol and not self.industry_view_mode:
                        self._update_chart()

                    # Hide loading indicator
                    self._hide_loading()

                self._safe_after(_apply_updates)

            except Exception as e:
                self.logger.error(f"Error updating period: {e}")
                self._safe_after(self._hide_loading)

        # Run in background thread
        thread = threading.Thread(target=_update_in_background, daemon=True)
        thread.start()

    def _reset_filters(self):
        """Reset filters to default"""
        self.search_var.set('')
        if hasattr(self, 'list_period_var'):
            self.list_period_var.set('1mo')
        if hasattr(self, 'zoom_var'):
            self.zoom_var.set(100)
            self.zoom_label.config(text="100%")
        self._populate_stock_list()

    def _get_cached_performance(self, symbol: str, period: str) -> float:
        """Get cached performance percentage based on the time interval.

        Calculates % change from the start of the interval to the most recent price
        using cached price history.
        """
        # Check local cache first (faster)
        cache_key = f"{symbol}_{period}"
        if cache_key in self.performance_cache:
            return self.performance_cache[cache_key]

        # Calculate from cached price history
        cache = get_cache()
        cached_prices = cache.get_price_history(symbol)
        if cached_prices:
            change = self._calculate_change_from_prices(cached_prices, period)
            if change is not None:
                self.performance_cache[cache_key] = change
                return change

        return None

    def _calculate_change_from_prices(self, prices: Dict[str, float], period: str) -> Optional[float]:
        """Calculate % change from cached price history based on period.

        Returns the % change from the start of the interval to the most recent price.
        """
        if not prices:
            return None

        # Map period to number of days
        period_days = {
            '1d': 1,
            '2d': 2,
            '5d': 5,
            '1mo': 30,
            '3mo': 90,
            '6mo': 180,
            '1y': 365,
            '2y': 730,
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
        """Get performance percentage for a symbol over a period.

        Calculates performance from cached price history.
        """
        # Check local memory cache first
        cache_key = f"{symbol}_{period}"
        if cache_key in self.performance_cache:
            return self.performance_cache[cache_key]

        # Calculate from price history cache
        cache = get_cache()
        prices = cache.get_price_history(symbol)
        if prices:
            change = calculate_period_change(prices, period)
            if change is not None:
                self.performance_cache[cache_key] = change
                return change

        return None

    def _on_period_change(self, *args):
        """Handle chart period change - update chart only (list uses list_period_var)"""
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

    def _refresh_stock_list_change(self):
        """Refresh the change % column in stock list based on current list period"""
        # Use list period variable for the stock list (not the chart period)
        period = getattr(self, 'list_period_var', self.period_var).get()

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

    def _on_refresh_clicked(self):
        """Handle refresh button click - fetch live data from API"""
        if is_api_queries_disabled():
            self.logger.info("API queries disabled (offline mode)")
            return

        self._refresh_cancelled = False
        self._refresh_btn.config(state='disabled')
        self._show_spinner()
        self._cancel_btn.pack(side='right', padx=(10, 0))  # Show cancel button
        self.logger.info("Starting stock data refresh")
        self._show_loading("Fetching stock list...")
        threading.Thread(target=self._preload_all_data, daemon=True).start()

    def _show_spinner(self):
        """Show and start the spinner animation"""
        self._spinner_running = True
        self._refresh_spinner.pack(side='left', padx=(0, 5))
        self._animate_spinner()

    def _hide_spinner(self):
        """Stop and hide the spinner animation"""
        self._spinner_running = False
        try:
            self._refresh_spinner.pack_forget()
        except Exception:
            pass

    def _animate_spinner(self):
        """Animate the spinner character"""
        if not self._spinner_running:
            return
        self._spinner_index = (self._spinner_index + 1) % len(self._spinner_chars)
        try:
            self._refresh_spinner.config(text=self._spinner_chars[self._spinner_index])
            self.frame.after(100, self._animate_spinner)
        except Exception:
            pass

    def _on_cancel_refresh(self):
        """Handle cancel button click - stop the refresh operation"""
        self._refresh_cancelled = True
        self.logger.info("Refresh cancelled by user")
        self.loading_label.config(text="Cancelling...")

    def _update_last_refresh_label(self):
        """Update the last refresh label with timestamp from profile"""
        last_refresh = self.data_manager.get_profile_value('stock_discovery_last_refresh')
        if last_refresh:
            try:
                dt = datetime.fromisoformat(last_refresh)
                formatted = dt.strftime('%Y-%m-%d %H:%M')
                self._last_refresh_label.config(text=f"Last refresh: {formatted}")
            except Exception:
                self._last_refresh_label.config(text="Last refresh: Unknown")
        else:
            self._last_refresh_label.config(text="Last refresh: Never")

    def _start_preload(self):
        """Start background preloading - only called from refresh button now"""
        self.logger.info("Starting background preload")
        self._show_loading("Fetching stock list...")
        threading.Thread(target=self._preload_all_data, daemon=True).start()

    def _safe_after(self, func):
        if self.frame:
            try:
                self.frame.after(0, func)
            except Exception as e:
                self.logger.error(f"after() failed: {e}")

    def _preload_info_from_disk(self, stock_data, cache):
        """Read every cached fundamentals file into info_cache (no API calls).

        Runs in the preload background thread so the first click on any stock
        is always instant.  Also updates self._market_caps for any symbol
        whose cached file already contains a marketCap.
        """
        for stock_info in stock_data:
            symbol = stock_info[0]
            if symbol in self.info_cache:
                continue
            try:
                info = cache.get_any_fundamentals(symbol)
                if not info:
                    continue
                self.info_cache[symbol] = info
                mcap = float(info.get('marketCap') or 0)
                if mcap > 0 and symbol not in self._market_caps:
                    self._market_caps[symbol] = mcap
            except Exception:
                continue

    def _fetch_missing_market_caps_bg(self, stock_data, cache):
        """Background thread: run _fetch_live_info for every stock in the tree.

        Performs the same data loading that a treeview click triggers, but for
        every stock up-front so subsequent clicks are instant.  S&P 500 stocks
        are processed first.  Stocks that already have a longName cached are
        skipped (longName is only present after a full ticker.info fetch).
        """
        from stock_cache import is_shutting_down

        # S&P 500 first, then everything else alphabetically
        ordered = sorted(stock_data, key=lambda s: (0 if s[4] else 1, s[0]))

        # Filter to only stocks that need updating
        to_fetch = [s for s in ordered if not self.info_cache.get(s[0], {}).get('longName')]
        total = len(to_fetch)

        if total == 0:
            self._safe_after(lambda: self.loading_label.config(text="All stocks cached"))
            return

        for idx, stock_info in enumerate(to_fetch, 1):
            symbol = stock_info[0]

            # Check for cancellation or shutdown
            if is_shutting_down() or self._refresh_cancelled:
                if self._refresh_cancelled:
                    self._safe_after(lambda i=idx, t=total:
                        self.loading_label.config(text=f"Cancelled at {i}/{t}"))
                return

            # Update progress display with percentage
            if idx % 5 == 0 or idx == total or idx == 1:
                pct = int((idx / total) * 100)
                self._safe_after(lambda i=idx, t=total, p=pct, s=symbol:
                    self._update_refresh_progress(i, t, p, s))

            self._fetch_live_info(symbol)

        if not self._refresh_cancelled:
            self._safe_after(lambda: self.loading_label.config(text=f"Fetched {total} stocks"))

    def _update_refresh_progress(self, current: int, total: int, pct: int, symbol: str):
        """Update progress display during refresh"""
        self.loading_label.config(text=f"Fetching {symbol}... {current}/{total} ({pct}%)")
        self.progress_bar['value'] = pct

    def _load_market_caps_from_cache(self):
        """Load cached market caps into self._market_caps.

        Uses the StockCache's in-memory cached market caps for instant access.
        The cache is populated during app preload so this is just a dict copy.
        """
        cache = get_cache()
        self._market_caps = cache.get_bulk_market_caps()
        self.logger.debug(f"Loaded {len(self._market_caps)} market caps from cache")

    def _preload_all_data(self):
        """Preload stock list and fundamentals (NOT price history - fetched on selection)."""
        stock_data = get_stock_data()
        symbols = [s[0] for s in stock_data]
        self.logger.info(f"Preloading {len(symbols)} securities (price history fetched on selection)")

        cache = get_cache()

        # Step 0: Load all cached fundamentals from disk into info_cache immediately.
        # This must happen before starting _fetch_missing_market_caps_bg so the
        # background thread knows which stocks already have complete data (longName).
        self._safe_after(lambda: self._update_loading_progress(10, 100))
        self._safe_after(lambda: self.loading_label.config(text="Loading cached fundamentals..."))
        self._preload_info_from_disk(stock_data, cache)

        # Refresh the list so any market caps already on disk show up right away.
        self._safe_after(lambda: self._update_loading_progress(50, 100))
        self._safe_after(self._populate_stock_list)

        # Start the background full-info fetch NOW — it runs in its own daemon thread
        # and updates each treeview row individually as results arrive.
        self._safe_after(lambda: self.loading_label.config(text="Fetching fundamentals..."))
        threading.Thread(target=self._fetch_missing_market_caps_bg,
                         args=(stock_data, cache), daemon=True).start()

        # Price history is NOT bulk-loaded anymore - it's fetched on-demand when
        # a stock is selected. This significantly reduces startup time and API calls.
        self._safe_after(lambda: self._update_loading_progress(100, 100))
        self.logger.info("Preload complete - price history will be fetched on stock selection")

        # Mark complete
        self._safe_after(self._finish_preload)

    def _finish_preload(self):
        """Finish preloading on main thread"""
        self.logger.info(f"Preload complete — {len(self.performance_cache)} performance entries, {len(self._market_caps)} market caps, {len(self.info_cache)} fundamentals cached")
        self.preload_complete = True
        self._on_preload_complete()
        

    def _on_preload_complete(self):
        """Called when preload finishes - update UI"""
        self._hide_loading()
        self._refresh_stock_list_change()

        # Hide cancel button
        try:
            self._cancel_btn.pack_forget()
        except Exception:
            pass

        # Save last refresh timestamp and update label (only if not cancelled)
        if not self._refresh_cancelled:
            self.data_manager.save_user_profile({'stock_discovery_last_refresh': datetime.now().isoformat()})
            self._update_last_refresh_label()
        else:
            self.loading_label.config(text="Refresh cancelled")

        # Re-enable refresh button
        self._refresh_btn.config(state='normal')

    def _show_loading(self, message: str):
        """Show loading indicator"""
        self.is_loading = True
        self.loading_label.config(text=message)
        self.progress_bar['value'] = 0
        # Re-pack loading frame after the refresh controls
        try:
            self.loading_frame.pack(fill='x', pady=(0, 5))
        except Exception:
            pass  # Already packed or widget destroyed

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
        # Ensure cancel button is hidden, spinner is hidden, and refresh button is re-enabled
        try:
            self._cancel_btn.pack_forget()
            self._hide_spinner()
            self._refresh_btn.config(state='normal')
        except Exception:
            pass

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

        # Add to Holdings button
        ctrl_row = ttk.Frame(details_frame)
        ctrl_row.pack(fill='x', pady=(10, 0))

        self.add_btn = tb.Button(ctrl_row, text="Add to Holdings", command=self._add_to_holdings,
                                 bootstyle="success", state='disabled')
        self.add_btn.pack(side='left')

    def _create_chart_section(self, parent):
        """Create price/market cap chart with zoom slider and chart type toggle"""
        self.chart_frame_label = ttk.LabelFrame(parent, text="Price History", padding=5)
        self.chart_frame_label.pack(fill='both', expand=True)

        # Chart type toggle row
        toggle_frame = ttk.Frame(self.chart_frame_label)
        toggle_frame.pack(fill='x', pady=(0, 5))

        ttk.Label(toggle_frame, text="Chart:").pack(side='left', padx=(0, 5))
        self.chart_type_var = tk.StringVar(value="price")
        self.price_chart_btn = tb.Button(toggle_frame, text="Price", width=8,
                                         command=lambda: self._set_chart_type("price"),
                                         bootstyle="info")
        self.price_chart_btn.pack(side='left', padx=2)
        self.mcap_chart_btn = tb.Button(toggle_frame, text="Market Cap", width=10,
                                        command=lambda: self._set_chart_type("mcap"),
                                        bootstyle="info-outline")
        self.mcap_chart_btn.pack(side='left', padx=2)

        # Zoom slider row
        zoom_frame = ttk.Frame(self.chart_frame_label)
        zoom_frame.pack(fill='x', pady=(0, 5))

        ttk.Label(zoom_frame, text="Zoom:").pack(side='left', padx=(0, 5))
        ttk.Label(zoom_frame, text="Recent").pack(side='left')
        self.zoom_slider = ttk.Scale(zoom_frame, from_=10, to=100, orient='horizontal',
                                      variable=self.zoom_var, command=self._on_zoom_change)
        self.zoom_slider.pack(side='left', fill='x', expand=True, padx=5)
        ttk.Label(zoom_frame, text="Full Range").pack(side='left')

        # Zoom percentage label
        self.zoom_label = ttk.Label(zoom_frame, text="100%", width=5)
        self.zoom_label.pack(side='left', padx=(5, 0))

        self.fig, self.ax = plt.subplots(figsize=(8, 5))
        self.fig.patch.set_facecolor("#1e1e1e")
        self.ax.set_facecolor("#1e1e1e")

        self.canvas = FigureCanvasTkAgg(self.fig, self.chart_frame_label)
        self.canvas.get_tk_widget().pack(fill='both', expand=True)

        # Initial empty state
        self._show_empty_chart("Select a stock to view price history")

    def _set_chart_type(self, chart_type: str):
        """Set the chart type (price or mcap) and update display"""
        self.chart_type_var.set(chart_type)
        if chart_type == "price":
            self.price_chart_btn.config(bootstyle="info")
            self.mcap_chart_btn.config(bootstyle="info-outline")
            self.chart_frame_label.config(text="Price History")
        else:
            self.price_chart_btn.config(bootstyle="info-outline")
            self.mcap_chart_btn.config(bootstyle="info")
            self.chart_frame_label.config(text="Market Cap History")

        # Update chart if a stock is selected
        if self.selected_symbol and not self.industry_view_mode:
            self._update_chart()

    def _on_zoom_change(self, value):
        """Handle zoom slider change"""
        zoom_pct = int(float(value))
        self.zoom_label.config(text=f"{zoom_pct}%")
        # Update chart if a stock is selected
        if self.selected_symbol and not self.industry_view_mode:
            self._update_chart()

    def _on_search_change(self, *args):
        """Filter stock list based on search input"""
        search_term = self.search_var.get().upper()
        self.industry_view_mode = False

        for item in self.stock_list.get_children():
            self.stock_list.delete(item)

        # Use list period for performance display
        period = getattr(self, 'list_period_var', self.period_var).get()
        bulk = self._market_caps

        for symbol, name, sector, stype, is_sp500 in get_stock_data():
            if search_term in symbol or search_term in name.upper():
                mcap_str = _format_mcap(bulk.get(symbol, 0))
                change = self._get_cached_performance(symbol, period)
                if change is not None:
                    change_str = f"{change:+.1f}%"
                    tag = 'gain' if change >= 0 else 'loss'
                    self.stock_list.insert('', 'end', iid=symbol,
                                           values=(symbol, name, mcap_str, change_str), tags=(tag,))
                else:
                    self.stock_list.insert('', 'end', iid=symbol,
                                           values=(symbol, name, mcap_str, ''))

        count = len(self.stock_list.get_children())
        label = f'{count:,} match{"es" if count != 1 else ""}' if search_term else f'{count:,} securities'
        self.count_label.config(text=label)

    def _search_stock(self):
        """Search for a specific stock symbol"""
        symbol = self.search_var.get().strip().upper()
        if not symbol:
            return

        self.logger.debug(f"Search: '{symbol}'")
        # Try to load the stock
        self._load_stock_details(symbol)

    def _on_stock_select(self, event):
        """Handle stock selection from list"""
        selection = self.stock_list.selection()
        if selection:
            symbol = selection[0]
            self.logger.debug(f"Stock selected: {symbol}")
            self.selected_symbol = symbol
            self._load_stock_details(symbol)
            if symbol in self.info_cache:
                self._apply_stock_info(symbol, self.info_cache[symbol])

    def _load_stock_details(self, symbol: str):
        """Load and display details for a stock — cache only, no live fetch on click."""
        cache = get_cache()

        # Use cached data only - no live fetch on click (only on refresh button)
        in_memory = symbol in self.info_cache
        info = self.info_cache.get(symbol) or cache.get_fundamentals(symbol) or cache.get_any_fundamentals(symbol)

        if info:
            self.info_cache[symbol] = info
            # Apply cached info to UI
            self._apply_stock_info(symbol, info)
        else:
            # No cache at all — show placeholders (user must click Refresh to fetch)
            self.logger.debug(f"Load details: {symbol} — no cache (click Refresh to fetch)")
            self.symbol_label.config(text=symbol)
            self.name_label.config(text=symbol)
            self.price_label.config(text="N/A")
            self.mcap_label.config(text="N/A")
            self.high_label.config(text="N/A")
            self.low_label.config(text="N/A")
            self.volume_label.config(text="N/A")
            self.change_label.config(text="—", foreground='gray')
            self.add_btn.config(state='normal')  # Allow adding even without full info
            self._update_chart()

    def _apply_stock_info(self, symbol: str, info: dict):
        """Apply a stock info dict to the detail labels. Must be called from main thread."""
        self.symbol_label.config(text=symbol)

        current_price = info.get('currentPrice') or info.get('regularMarketPrice') or 0
        self.price_label.config(text=f"${current_price:,.2f}" if current_price else "N/A")
        self._current_stock_price = current_price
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
            mcap_str = f"${market_cap:,.0f}" if market_cap else "N/A"
        self.mcap_label.config(text=mcap_str)

        self.high_label.config(text=f"${info.get('fiftyTwoWeekHigh', 0):,.2f}")
        self.low_label.config(text=f"${info.get('fiftyTwoWeekLow', 0):,.2f}")

        volume = info.get('volume') or info.get('regularMarketVolume') or 0
        if volume >= 1e6:
            vol_str = f"{volume/1e6:.2f}M"
        elif volume >= 1e3:
            vol_str = f"{volume/1e3:.1f}K"
        else:
            vol_str = f"{volume:,.0f}" if volume else "N/A"
        self.volume_label.config(text=vol_str)

        self.add_btn.config(state='normal')
        self._update_chart()

    def _fetch_live_info(self, symbol: str):
        """Background thread: fetch fresh ticker.info and update UI if still selected."""
        self.logger.debug(f"Fetching live info: {symbol}")
        try:
            ticker = rate_limited_ticker(symbol)
            info = ticker.info
            if not info:
                self.logger.warning(f"Empty info returned for {symbol}")
                return
            # Save full info dict to in-memory and disk cache
            self.info_cache[symbol] = info
            cache = get_cache()
            fund_data = {
                'longName':         info.get('longName') or info.get('shortName', ''),
                'marketCap':        info.get('marketCap', 0),
                'volume':           info.get('volume') or info.get('regularMarketVolume', 0),
                'currentPrice':     info.get('currentPrice') or info.get('regularMarketPrice') or 0,
                'fiftyTwoWeekHigh': info.get('fiftyTwoWeekHigh', 0),
                'fiftyTwoWeekLow':  info.get('fiftyTwoWeekLow', 0),
                'pe_ratio':         info.get('trailingPE') or info.get('forwardPE'),
                'pb_ratio':         info.get('priceToBook'),
                'peg_ratio':        info.get('pegRatio'),
                'dividend_yield':   info.get('dividendYield'),
                'forward_pe':       info.get('forwardPE'),
                'profit_margin':    info.get('profitMargins'),
            }
            cache.save_fundamentals(symbol, fund_data)
            price = fund_data.get('currentPrice', 0)
            mcap_raw = fund_data.get('marketCap', 0)
            self.logger.info(f"Live info fetched: {symbol} — price=${price}, mcap={_format_mcap(mcap_raw)}, name='{fund_data.get('longName', '')}'")
            # Keep in-memory market cap dict current and refresh that row in the list
            if mcap_raw:
                mcap = float(mcap_raw)
                self._market_caps[symbol] = mcap
                mcap_str = _format_mcap(mcap)
                self.frame.after(0, lambda s=symbol, m=mcap_str: self._update_list_row_mcap(s, m))
            # Update UI only if this symbol is still selected
            if self.selected_symbol == symbol:
                self.frame.after(0, lambda s=symbol, i=info: self._apply_stock_info(s, i))
        except Exception as e:
            self.logger.error(f"Error fetching live info for {symbol}: {e}")

    def _update_list_row_mcap(self, symbol: str, mcap_str: str):
        """Refresh the mcap cell for a single treeview row. Called on main thread."""
        try:
            self.stock_list.set(symbol, 'mcap', mcap_str)
        except Exception:
            pass  # row may not be visible

    def _update_change_display(self):
        """Update the change label based on selected period interval"""
        if not self.selected_symbol:
            return

        period = self.list_period_var.get() if hasattr(self, 'list_period_var') else self.period_var.get()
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
        """Update the chart (price or market cap) - fetches data on-demand if not cached"""
        if not self.selected_symbol:
            return

        # Also update the change display when period changes
        self._update_change_display()

        symbol = self.selected_symbol
        # Use the left panel's period filter for the chart
        period = self.list_period_var.get() if hasattr(self, 'list_period_var') else self.period_var.get()
        chart_type = self.chart_type_var.get() if hasattr(self, 'chart_type_var') else 'price'
        cache_key = f"{symbol}_{period}_{chart_type}"

        try:
            hist = None
            data_source = None
            cache = get_cache()

            if chart_type == 'mcap':
                # Market Cap Chart
                mcap_cache_key = f"{symbol}_{period}_mcap"
                if mcap_cache_key in self.history_cache:
                    hist = self.history_cache[mcap_cache_key]
                    data_source = 'memory'
                else:
                    cached_mcaps = cache.get_market_cap_history(symbol)
                    if cached_mcaps:
                        hist = self._convert_cached_mcaps_to_df(cached_mcaps, period)
                        if hist is not None and not hist.empty:
                            data_source = 'disk'
                            self.history_cache[mcap_cache_key] = hist

                    if hist is None or hist.empty:
                        # Fetch market cap history on-demand
                        self.logger.info(f"Chart: {symbol} — fetching market cap history on-demand")
                        self._show_chart_loading()
                        threading.Thread(
                            target=self._fetch_and_cache_price_history,
                            args=(symbol, period),
                            daemon=True
                        ).start()
                        return

                if hist is not None and not hist.empty:
                    self._plot_market_cap_chart(hist)
                else:
                    self._show_empty_chart("No market cap data available")
                return
            else:
                # Price Chart (existing logic)
                if cache_key in self.history_cache:
                    hist = self.history_cache[cache_key]
                    data_source = 'memory'
                else:
                    cached_prices = cache.get_price_history(symbol)

                    if cached_prices:
                        hist = self._convert_cached_prices_to_df(cached_prices, period)
                        if hist is not None and not hist.empty:
                            data_source = 'disk'

                    if hist is None or hist.empty:
                        # Fetch price history on-demand for this specific stock
                        self.logger.info(f"Chart: {symbol} — fetching historical data on-demand")
                        self._show_chart_loading()
                        threading.Thread(
                            target=self._fetch_and_cache_price_history,
                            args=(symbol, period),
                            daemon=True
                        ).start()
                        return  # Chart will be updated when fetch completes

                    if hist is not None and not hist.empty:
                        self.history_cache[cache_key] = hist

            if hist is None or hist.empty:
                self.logger.warning(f"Chart: {symbol} {period} — no data available")
                self._show_empty_chart("No historical data available")
                return

            self.logger.debug(f"Chart: {symbol} {period} — {data_source}, {len(hist)} bars")

            # Apply zoom - slice to show only the most recent portion of the data
            zoom_pct = self.zoom_var.get()
            if zoom_pct < 100 and len(hist) > 10:
                total_points = len(hist)
                points_to_show = max(10, int(total_points * zoom_pct / 100))
                hist = hist.iloc[-points_to_show:]

            # Check which chart view to display
            if self.chart_view_var.get() == 'bars':
                self._plot_daily_bars_chart(hist, symbol)
            else:
                self._plot_line_chart(hist)

        except Exception as e:
            self.logger.error(f"Error updating chart for {symbol}: {e}")
            self._show_empty_chart("Error loading chart data")

    def _show_chart_loading(self):
        """Show loading message on the chart while fetching data"""
        self.ax.clear()
        self.ax.set_facecolor("#1e1e1e")
        chart_type = self.chart_type_var.get() if hasattr(self, 'chart_type_var') else 'price'
        msg = 'Loading market cap history...' if chart_type == 'mcap' else 'Loading price history...'
        self.ax.text(0.5, 0.5, msg,
                     ha='center', va='center', color='#ffd93d',
                     transform=self.ax.transAxes, fontsize=12)
        self.ax.set_xticks([])
        self.ax.set_yticks([])
        for spine in self.ax.spines.values():
            spine.set_visible(False)
        self.canvas.draw()

    def _convert_cached_mcaps_to_df(self, mcaps: Dict[str, float], period: str):
        """Convert cached market cap data {date: mcap} to DataFrame filtered by period."""
        if not mcaps:
            return None

        period_days = {
            '1d': 1, '2d': 2, '5d': 5, '1mo': 30, '3mo': 90,
            '6mo': 180, '1y': 365, '2y': 730, '5y': 1825
        }
        days = period_days.get(period, 365)
        cutoff = datetime.now() - timedelta(days=days)

        filtered = {}
        for date_str, mcap in mcaps.items():
            try:
                dt = datetime.strptime(date_str, '%Y-%m-%d')
                if dt >= cutoff:
                    filtered[dt] = mcap
            except Exception:
                continue

        if not filtered:
            return None

        df = pd.DataFrame(list(filtered.items()), columns=['Date', 'MarketCap'])
        df.set_index('Date', inplace=True)
        df.sort_index(inplace=True)
        return df

    def _plot_market_cap_chart(self, hist):
        """Plot market cap history chart"""
        self._bars_data = None
        self._bars = None
        self._hover_annotation = None
        self._line_chart_data = None
        self._line_chart_mode = False

        self.ax.clear()
        self.ax.set_facecolor("#1e1e1e")

        if hist.empty:
            self._show_empty_chart("No market cap data available")
            return

        # Determine color based on overall trend
        start_mcap = hist['MarketCap'].iloc[0]
        end_mcap = hist['MarketCap'].iloc[-1]
        color = '#6bcf7f' if end_mcap >= start_mcap else '#ff6b6b'

        # Plot
        self.ax.fill_between(hist.index, hist['MarketCap'], alpha=0.3, color=color)
        self.ax.plot(hist.index, hist['MarketCap'], linewidth=2, color=color)

        # Styling
        self.ax.set_xlabel("Date", fontsize=10, color='wheat')
        self.ax.set_ylabel("Market Cap", fontsize=10, color='wheat')
        self.ax.tick_params(colors='wheat', labelsize=9)
        for spine in self.ax.spines.values():
            spine.set_color('wheat')

        # Format y-axis for market cap (T/B/M)
        def format_mcap(x, p):
            if x >= 1e12:
                return f'${x/1e12:.1f}T'
            elif x >= 1e9:
                return f'${x/1e9:.1f}B'
            elif x >= 1e6:
                return f'${x/1e6:.0f}M'
            return f'${x:,.0f}'

        self.ax.yaxis.set_major_formatter(plt.FuncFormatter(format_mcap))

        # Add current market cap line
        self.ax.axhline(y=end_mcap, color='#ffd93d', linestyle='--', linewidth=1, alpha=0.7)
        self.ax.text(hist.index[-1], end_mcap, f' {format_mcap(end_mcap, None)}',
                    color='#ffd93d', fontsize=9, va='center')

        self.fig.autofmt_xdate()
        self.fig.subplots_adjust(left=0.12, right=0.95, top=0.95, bottom=0.12)
        self.canvas.draw()

    def _fetch_and_cache_price_history(self, symbol: str, period: str):
        """Fetch price and market cap history for a symbol (background thread)."""
        from stock_cache import is_shutting_down
        if is_shutting_down():
            return

        cache = get_cache()

        try:
            # Fetch historical data using yfinance
            self.logger.info(f"Fetching price/market cap history for {symbol} (on-demand)")
            ticker = rate_limited_ticker(symbol)
            if ticker is None:
                self._safe_after(lambda: self._show_empty_chart("API queries disabled"))
                return

            # Get ticker info for shares outstanding (to calculate market cap history)
            # Also extract name, sector, industry for stock_cache
            info = ticker.info or {}
            shares_outstanding = info.get('sharesOutstanding', 0)
            stock_name = info.get('longName') or info.get('shortName')
            stock_sector = info.get('sector')
            stock_industry = info.get('industry')

            # Fetch 5 years of data to have full history available
            hist = ticker.history(period='5y')

            if hist is not None and not hist.empty:
                # Save price history with OHLCV data
                ohlcv_prices = []
                market_caps = {}
                for date, row in hist.iterrows():
                    date_str = date.strftime('%Y-%m-%d')
                    close_price = float(row['Close'])
                    ohlcv_prices.append({
                        'date': date_str,
                        'close': close_price,
                        'open': float(row['Open']) if 'Open' in row and row['Open'] == row['Open'] else None,
                        'high': float(row['High']) if 'High' in row and row['High'] == row['High'] else None,
                        'low': float(row['Low']) if 'Low' in row and row['Low'] == row['Low'] else None,
                        'volume': int(row['Volume']) if 'Volume' in row and row['Volume'] == row['Volume'] else None
                    })
                    # Calculate historical market cap if we have shares outstanding
                    if shares_outstanding > 0:
                        market_caps[date_str] = close_price * shares_outstanding

                cache.save_price_history_ohlcv(
                    symbol, ohlcv_prices,
                    name=stock_name, sector=stock_sector, industry=stock_industry
                )
                self.logger.info(f"Cached {len(ohlcv_prices)} OHLCV price points for {symbol}")

                # Save market cap history if available
                if market_caps:
                    cache.save_market_cap_history(symbol, market_caps)
                    self.logger.info(f"Cached {len(market_caps)} market cap points for {symbol}")

                # Update the chart on the main thread (if still the selected symbol)
                if self.selected_symbol == symbol:
                    self._safe_after(self._update_chart)
            else:
                self.logger.warning(f"No price history data available for {symbol}")
                self._safe_after(lambda: self._show_empty_chart("No data available"))

        except Exception as e:
            self.logger.error(f"Error fetching price history for {symbol}: {e}")
            self._safe_after(lambda: self._show_empty_chart(f"Error: {str(e)[:50]}"))

    def _plot_line_chart(self, hist):
        """Plot the standard line chart"""
        # Clear bars chart state
        self._bars_data = None
        self._bars = None
        self._hover_annotation = None

        # Store data for hover functionality
        self._line_chart_data = hist.copy()
        self._line_chart_mode = True

        # Clear and plot
        self.ax.clear()
        self.ax.set_facecolor("#1e1e1e")

        # Determine color based on overall trend
        start_price = hist['Close'].iloc[0]
        end_price = hist['Close'].iloc[-1]
        color = '#6bcf7f' if end_price >= start_price else '#ff6b6b'

        # Plot
        self.ax.fill_between(hist.index, hist['Close'], alpha=0.3, color=color)
        self._line, = self.ax.plot(hist.index, hist['Close'], linewidth=2, color=color)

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

        # Connect hover event for line chart
        self.canvas.mpl_connect('motion_notify_event', self._on_line_chart_hover)

        self.fig.autofmt_xdate()
        self.fig.subplots_adjust(left=0.08, right=0.95, top=0.95, bottom=0.12)
        self.canvas.draw()

    def _on_line_chart_hover(self, event):
        """Handle mouse hover over line chart to show tooltip"""
        if not hasattr(self, '_line_chart_data') or self._line_chart_data is None:
            return
        if not hasattr(self, '_line_chart_mode') or not self._line_chart_mode:
            return

        if event.inaxes != self.ax:
            # Mouse left the axes, hide annotation
            if self._hover_annotation:
                self._hover_annotation.set_visible(False)
                self.canvas.draw_idle()
            return

        if event.xdata is None:
            return

        # Convert x position to date and find closest data point
        try:
            from matplotlib.dates import num2date
            hover_date = num2date(event.xdata).replace(tzinfo=None)

            hist = self._line_chart_data
            dates = hist.index.tolist()

            # Normalize dates if they have timezone
            normalized_dates = []
            for d in dates:
                if hasattr(d, 'tz') and d.tz is not None:
                    normalized_dates.append(d.tz_localize(None))
                elif hasattr(d, 'tzinfo') and d.tzinfo is not None:
                    normalized_dates.append(d.replace(tzinfo=None))
                else:
                    normalized_dates.append(d)

            # Find closest date
            closest_idx = None
            min_diff = float('inf')
            for i, d in enumerate(normalized_dates):
                try:
                    diff = abs((d - hover_date).total_seconds())
                    if diff < min_diff:
                        min_diff = diff
                        closest_idx = i
                except Exception:
                    continue

            if closest_idx is not None and min_diff < 86400:  # Within 1 day
                date = dates[closest_idx]
                price = hist['Close'].iloc[closest_idx]

                # Format tooltip text
                date_str = date.strftime('%Y-%m-%d') if hasattr(date, 'strftime') else str(date)
                symbol = self.selected_symbol or ''
                tooltip_text = f"{symbol}\nDate: {date_str}\nPrice: ${price:,.2f}"

                # Determine tooltip position - wrap to left near right border
                total_points = len(dates)
                near_right_edge = closest_idx > total_points * 0.75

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
                        xy=(date, price),
                        xytext=(x_offset, 10),
                        textcoords='offset points',
                        fontsize=9,
                        color='white',
                        bbox=dict(boxstyle='round,pad=0.5', facecolor='#333333',
                                  edgecolor='#666666', alpha=0.95),
                        ha=h_align,
                        va='bottom'
                    )
                else:
                    self._hover_annotation.set_text(tooltip_text)
                    self._hover_annotation.xy = (date, price)
                    self._hover_annotation.set_ha(h_align)
                    self._hover_annotation.xyann = (x_offset, 10)
                    self._hover_annotation.set_visible(True)

                self.canvas.draw_idle()
            else:
                if self._hover_annotation:
                    self._hover_annotation.set_visible(False)
                    self.canvas.draw_idle()
        except Exception:
            pass

    def _plot_daily_bars_chart(self, hist, symbol: str):
        """Plot daily gain/loss bars with red/green colors and hover tooltips"""
        # Clear line chart state
        self._line_chart_data = None
        self._line_chart_mode = False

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

        self.fig.subplots_adjust(left=0.08, right=0.95, top=0.95, bottom=0.12)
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
            '1d': 1,
            '2d': 2,
            '5d': 5,
            '1mo': 30,
            '3mo': 90,
            '6mo': 180,
            '1y': 365,
            '2y': 730,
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
        # Clear all chart state
        self._line_chart_data = None
        self._line_chart_mode = False
        self._bars_data = None
        self._bars = None
        self._hover_annotation = None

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
        period = self.list_period_var.get() if hasattr(self, 'list_period_var') else self.period_var.get()
        self.logger.debug(f"Industry chart: sector={sector}, {len(sector_stocks)} stocks, period={period}")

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
            self.logger.warning(f"Industry chart: no data available for {sector}")
            self._show_empty_chart(f"No data available for {sector} sector")
            return
        self.logger.debug(f"Industry chart: plotting {len(all_histories)} stocks for {sector}")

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
        self.fig.subplots_adjust(left=0.08, right=0.95, top=0.95, bottom=0.12)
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
        dialog = tk.Toplevel(self.frame)
        dialog.title(f"Add {symbol} to Holdings")
        dialog.transient(self.frame.winfo_toplevel())
        dialog.grab_set()

        # Set scaled size
        width, height = scaled_dialog_size(400, 320)
        dialog.geometry(f"{width}x{height}")

        # Center dialog on parent
        dialog.update_idletasks()
        x = self.frame.winfo_rootx() + (self.frame.winfo_width() - width) // 2
        y = self.frame.winfo_rooty() + (self.frame.winfo_height() - height) // 2
        dialog.geometry(f"+{x}+{y}")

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
        bind_date_autoformat(date_entry.entry)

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

            self.logger.info(f"Adding from discovery: {shares}x {symbol} @ ${price:.2f} on {date_entry.entry.get()}")
            result = self.data_manager.add_stock_holding(
                symbol=symbol,
                shares=shares,
                purchase_price=price,
                purchase_date=date_entry.entry.get()
            )

            if result:
                self.logger.info(f"Holding added: {shares}x {symbol}")
                dialog.destroy()
                self.refresh_callback()
                show_info(self.frame, f"Added {shares} shares of {symbol} to holdings.")
            else:
                self.logger.error(f"Failed to add holding: {shares}x {symbol}")
                show_error(dialog, "Failed to add holding.")

        tb.Button(btn_frame, text="Add", command=add_holding, bootstyle="success").pack(side='left', padx=10)
        tb.Button(btn_frame, text="Cancel", command=dialog.destroy, bootstyle="secondary").pack(side='left', padx=10)

    def update_display(self):
        """Refresh display - called when tab is shown"""
        self.logger.debug("Entered")
        # Ensure UI is created (lazy initialization)
        self._ensure_ui_created()
        self._update_last_refresh_label()

        # If not in deferred mode and stock list is empty (or only has prompt),
        # populate it now - this handles the case where user clicks the tab
        if not getattr(self, '_defer_population', False):
            children = self.stock_list.get_children()
            if not children or (len(children) == 1 and '_prompt' in children):
                # Check if deferred population is pending/running
                if not getattr(self, '_deferred_populate_pending', False):
                    self._populate_from_cache_or_prompt()
