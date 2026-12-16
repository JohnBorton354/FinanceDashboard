"""
Technical Indicators
Pure functions for computing technical analysis indicators from price/volume series.
No database or I/O - shared by stock and crypto price caches.
"""

from typing import List, Optional


def calculate_sma(prices: List[float], period: int) -> Optional[float]:
    """Calculate Simple Moving Average for a list of prices.

    Args:
        prices: List of prices in chronological order (oldest first)
        period: Number of periods for the SMA (e.g., 50, 200)

    Returns:
        SMA value or None if not enough data
    """
    if len(prices) < period:
        return None
    return sum(prices[-period:]) / period


def calculate_rsi(prices: List[float], period: int = 14) -> Optional[float]:
    """Calculate Relative Strength Index.

    RSI = 100 - (100 / (1 + RS))
    RS = Average Gain / Average Loss over the period

    Args:
        prices: List of prices in chronological order (oldest first)
        period: Number of periods for RSI (default 14)

    Returns:
        RSI value (0-100) or None if not enough data
    """
    if len(prices) < period + 1:
        return None

    # Calculate price changes
    changes = [prices[i] - prices[i-1] for i in range(1, len(prices))]

    # Get the most recent 'period' changes
    recent_changes = changes[-period:]

    # Separate gains and losses
    gains = [c if c > 0 else 0 for c in recent_changes]
    losses = [-c if c < 0 else 0 for c in recent_changes]

    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period

    if avg_loss == 0:
        return 100.0  # No losses means RSI is 100

    rs = avg_gain / avg_loss
    rsi = 100 - (100 / (1 + rs))
    return round(rsi, 2)


def calculate_avg_volume(volumes: List[int], period: int = 10) -> Optional[int]:
    """Calculate average volume over a period.

    Args:
        volumes: List of volumes in chronological order
        period: Number of periods to average (default 10)

    Returns:
        Average volume or None if not enough data
    """
    if len(volumes) < period:
        return None
    return int(sum(volumes[-period:]) / period)
