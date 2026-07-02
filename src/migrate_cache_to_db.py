"""
Migration Script: File Cache to SQLite Database

This script migrates existing cached data from StockCache/ and CryptoCache/
directories into the SQLite database tables.

Run this once to import historical data:
    python migrate_cache_to_db.py

The script is safe to run multiple times - it uses INSERT OR REPLACE
to handle duplicates.
"""

import os
import json
import sys
from datetime import datetime
from typing import Dict, List, Optional

# Add src directory to path
src_dir = os.path.dirname(os.path.abspath(__file__))
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

from data_manager import DataManager
from Logger import Logger


def migrate_stock_price_history(dm: DataManager, cache_dir: str) -> int:
    """Migrate stock price history from JSON files to database.

    Args:
        dm: DataManager instance
        cache_dir: Path to StockCache directory

    Returns:
        Number of stocks migrated
    """
    logger = Logger.get_instance()
    price_dir = os.path.join(cache_dir, 'price_history')
    migrated = 0
    total_prices = 0

    if not os.path.exists(price_dir):
        print(f"  Price history directory not found: {price_dir}")
        logger.info(f"Price history directory not found: {price_dir}")
        return 0

    files = [f for f in os.listdir(price_dir) if f.endswith('.json')]
    print(f"  Found {len(files)} price history files")

    for filename in files:
        symbol = filename.replace('.json', '')
        file_path = os.path.join(price_dir, filename)

        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            prices = data.get('prices', {})
            if prices:
                success = dm.save_stock_prices_bulk(symbol, prices)
                if success:
                    migrated += 1
                    total_prices += len(prices)
                    if migrated % 50 == 0:
                        print(f"  Progress: {migrated}/{len(files)} stocks...")
                else:
                    print(f"  FAILED to save prices for {symbol}")
                logger.info(f"Migrated {len(prices)} price points for {symbol}")

        except Exception as e:
            print(f"  ERROR migrating {symbol}: {e}")
            logger.error(f"Error migrating price history for {symbol}: {e}")

    print(f"  Total: {total_prices} price records across {migrated} stocks")
    return migrated


def migrate_stock_fundamentals(dm: DataManager, cache_dir: str) -> int:
    """Migrate stock fundamentals from JSON files to database.

    Args:
        dm: DataManager instance
        cache_dir: Path to StockCache directory

    Returns:
        Number of fundamentals records migrated
    """
    logger = Logger.get_instance()
    fund_dir = os.path.join(cache_dir, 'fundamentals')
    migrated = 0

    if not os.path.exists(fund_dir):
        logger.info(f"Fundamentals directory not found: {fund_dir}")
        return 0

    for symbol in os.listdir(fund_dir):
        symbol_dir = os.path.join(fund_dir, symbol)
        if not os.path.isdir(symbol_dir):
            continue

        for filename in os.listdir(symbol_dir):
            if not filename.endswith('.json'):
                continue

            date_str = filename.replace('.json', '')
            file_path = os.path.join(symbol_dir, filename)

            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                # Save daily metrics
                dm.save_stock_daily_metrics(symbol, date_str, data)

                # Save market cap to history if present
                market_cap = data.get('marketCap')
                if market_cap and float(market_cap) > 0:
                    dm.save_stock_market_cap(symbol, date_str, float(market_cap))

                migrated += 1

            except Exception as e:
                logger.error(f"Error migrating fundamentals for {symbol}/{date_str}: {e}")

    logger.info(f"Migrated {migrated} fundamentals records")
    return migrated


def migrate_crypto_price_history(dm: DataManager, cache_dir: str) -> int:
    """Migrate crypto price history from JSON files to database.

    Args:
        dm: DataManager instance
        cache_dir: Path to CryptoCache directory

    Returns:
        Number of cryptos migrated
    """
    logger = Logger.get_instance()
    price_dir = os.path.join(cache_dir, 'price_history')
    migrated = 0
    total_prices = 0

    if not os.path.exists(price_dir):
        print(f"  Crypto price history directory not found: {price_dir}")
        logger.info(f"Crypto price history directory not found: {price_dir}")
        return 0

    files = [f for f in os.listdir(price_dir) if f.endswith('.json')]
    print(f"  Found {len(files)} crypto price history files")

    for filename in files:
        coin_id = filename.replace('.json', '')
        file_path = os.path.join(price_dir, filename)

        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            prices = data.get('prices', {})
            if prices:
                success = dm.save_crypto_prices_bulk(coin_id, prices)
                if success:
                    migrated += 1
                    total_prices += len(prices)
                    if migrated % 50 == 0:
                        print(f"  Progress: {migrated}/{len(files)} cryptos...")
                else:
                    print(f"  FAILED to save prices for {coin_id}")
                logger.info(f"Migrated {len(prices)} price points for {coin_id}")

        except Exception as e:
            print(f"  ERROR migrating {coin_id}: {e}")
            logger.error(f"Error migrating crypto price history for {coin_id}: {e}")

    print(f"  Total: {total_prices} price records across {migrated} cryptos")
    return migrated


def migrate_crypto_market_data(dm: DataManager, cache_dir: str) -> int:
    """Migrate crypto market data from JSON files to database.

    Args:
        dm: DataManager instance
        cache_dir: Path to CryptoCache directory

    Returns:
        Number of market data records migrated
    """
    logger = Logger.get_instance()
    market_dir = os.path.join(cache_dir, 'market_data')
    migrated = 0

    if not os.path.exists(market_dir):
        logger.info(f"Crypto market data directory not found: {market_dir}")
        return 0

    for filename in os.listdir(market_dir):
        if not filename.endswith('.json'):
            continue

        coin_id = filename.replace('.json', '')
        file_path = os.path.join(market_dir, filename)

        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            # Extract date from _cached_at or use today
            cached_at = data.get('_cached_at')
            if cached_at:
                try:
                    date_str = datetime.fromisoformat(cached_at).strftime('%Y-%m-%d')
                except:
                    date_str = datetime.now().strftime('%Y-%m-%d')
            else:
                date_str = datetime.now().strftime('%Y-%m-%d')

            # Register the crypto
            symbol = data.get('symbol', '').upper()
            name = data.get('name')
            dm.get_or_create_crypto(coin_id, symbol, name)

            # Save metrics
            dm.save_crypto_daily_metrics(coin_id, date_str, data)

            # Save market cap if present
            market_cap = data.get('market_cap')
            if market_cap and float(market_cap) > 0:
                dm.save_crypto_market_cap(coin_id, date_str, float(market_cap))

            migrated += 1

        except Exception as e:
            logger.error(f"Error migrating crypto market data for {coin_id}: {e}")

    logger.info(f"Migrated {migrated} crypto market data records")
    return migrated


def find_cache_dir(base_dir: str, names: list) -> Optional[str]:
    """Find the first existing cache directory from a list of possible names."""
    for name in names:
        path = os.path.join(base_dir, name)
        if os.path.exists(path) and os.path.isdir(path):
            return path
    return None


def main():
    """Run the full migration."""
    Logger.initialize()
    logger = Logger.get_instance()
    logger.info("=" * 60)
    logger.info("Starting cache migration to database")
    logger.info("=" * 60)

    # Determine base directory and database path
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    db_folder = os.path.join(base_dir, 'Database')

    # Create Database folder if it doesn't exist
    if not os.path.exists(db_folder):
        os.makedirs(db_folder)

    db_path = os.path.join(db_folder, 'finance_data.db')
    print(f"Database path: {db_path}")

    # Initialize DataManager with correct path (creates tables if needed)
    dm = DataManager(db_path)

    # Auto-detect cache directories (check multiple possible names)
    stock_cache_dir = find_cache_dir(base_dir, ['StockCache', 'oldstock', 'stock_cache'])
    crypto_cache_dir = find_cache_dir(base_dir, ['CryptoCache', 'oldcrytp', 'crypto_cache'])

    print(f"\nStock cache directory: {stock_cache_dir or 'NOT FOUND'}")
    print(f"Crypto cache directory: {crypto_cache_dir or 'NOT FOUND'}")

    # Migrate stock data
    print("\n--- Migrating Stock Data ---")
    if stock_cache_dir and os.path.exists(stock_cache_dir):
        stocks_price = migrate_stock_price_history(dm, stock_cache_dir)
        stocks_fund = migrate_stock_fundamentals(dm, stock_cache_dir)
        print(f"Migrated {stocks_price} stock price histories")
        print(f"Migrated {stocks_fund} stock fundamentals records")
    else:
        print("Stock cache directory not found - skipping stock migration")

    # Migrate crypto data
    print("\n--- Migrating Crypto Data ---")
    if crypto_cache_dir and os.path.exists(crypto_cache_dir):
        crypto_price = migrate_crypto_price_history(dm, crypto_cache_dir)
        crypto_market = migrate_crypto_market_data(dm, crypto_cache_dir)
        print(f"Migrated {crypto_price} crypto price histories")
        print(f"Migrated {crypto_market} crypto market data records")
    else:
        print("Crypto cache directory not found - skipping crypto migration")

    # Update technical indicators for all migrated stocks
    print("\n--- Calculating Technical Indicators ---")
    stocks = dm.get_all_cached_stocks()
    today_str = datetime.now().strftime('%Y-%m-%d')
    updated_technicals = 0

    for stock in stocks:
        symbol = stock['symbol']
        if dm.update_stock_technicals(symbol, today_str):
            updated_technicals += 1

    print(f"Updated technical indicators for {updated_technicals} stocks")

    # Summary
    print("\n" + "=" * 60)
    print("Migration complete!")
    print("=" * 60)

    # Show final counts
    all_stocks = dm.get_all_cached_stocks()
    all_cryptos = dm.get_all_cached_cryptos()
    print(f"\nDatabase now contains:")
    print(f"  - {len(all_stocks)} tracked stocks")
    print(f"  - {len(all_cryptos)} tracked cryptocurrencies")

    # Verification - show sample data
    print("\n--- Verification ---")
    if all_stocks:
        sample_stock = all_stocks[0]['symbol']
        prices = dm.get_stock_price_history(sample_stock)
        if prices:
            dates = sorted(prices.keys())
            print(f"Sample stock {sample_stock}: {len(prices)} price records")
            print(f"  Date range: {dates[0]} to {dates[-1]}")
            print(f"  Latest price: ${prices[dates[-1]]:.2f}")
        else:
            print(f"WARNING: Stock {sample_stock} has no price history!")

    if all_cryptos:
        sample_crypto = all_cryptos[0]['coin_id']
        prices = dm.get_crypto_price_history(sample_crypto)
        if prices:
            dates = sorted(prices.keys())
            print(f"Sample crypto {sample_crypto}: {len(prices)} price records")
            print(f"  Date range: {dates[0]} to {dates[-1]}")
            print(f"  Latest price: ${prices[dates[-1]]:.2f}")
        else:
            print(f"WARNING: Crypto {sample_crypto} has no price history!")


if __name__ == '__main__':
    main()
