"""
Helper functions for fetching historical price data and building chart markers
"""
import yfinance as yf
from datetime import datetime, timedelta
from django.utils import timezone
import json
from decimal import Decimal


# Map trading symbols to Yahoo Finance futures symbols
SYMBOL_MAP = {
    'ES': 'ES=F',  # E-mini S&P 500
    'NQ': 'NQ=F',  # E-mini Nasdaq
    'CL': 'CL=F',  # Crude Oil
    'GC': 'GC=F',  # Gold
    'ZN': 'ZN=F',  # 10-Year Treasury Note
}


def get_historical_prices(symbol, start_date, end_date, interval='15m'):
    """
    Fetch historical price data from Yahoo Finance

    Args:
        symbol: Trading symbol (e.g., 'ES')
        start_date: Start date (datetime or string)
        end_date: End date (datetime or string)
        interval: Data interval ('1m', '5m', '15m', '1h', '1d', etc.)

    Returns:
        List of dicts in Lightweight Charts format
    """
    # Map to Yahoo Finance symbol
    yahoo_symbol = SYMBOL_MAP.get(symbol, symbol)

    try:
        # Create ticker object
        ticker = yf.Ticker(yahoo_symbol)

        # Fetch historical data
        hist = ticker.history(start=start_date, end=end_date, interval=interval)

        # Convert to Lightweight Charts candlestick format
        data = []
        for index, row in hist.iterrows():
            # Convert timezone-aware datetime to Unix timestamp
            timestamp = int(index.timestamp())

            data.append({
                'time': timestamp,
                'open': float(row['Open']),
                'high': float(row['High']),
                'low': float(row['Low']),
                'close': float(row['Close']),
            })

        return data

    except Exception as e:
        print(f"Error fetching price data for {yahoo_symbol}: {e}")
        return []


def build_trade_markers(trades):
    """
    Build marker objects for Lightweight Charts from Trade queryset

    Args:
        trades: Django queryset of Trade objects

    Returns:
        List of marker dicts in Lightweight Charts format
    """
    markers = []

    for trade in trades:
        # Determine marker properties based on trade type
        if trade.trade_type == 'BUY':
            color = '#26a69a'  # Green for buy
            position = 'belowBar'
            shape = 'arrowUp'
            text_prefix = '▲ BUY'
        else:  # SELL
            color = '#ef5350'  # Red for sell
            position = 'aboveBar'
            shape = 'arrowDown'
            text_prefix = '▼ SELL'

        # Convert trade date to Unix timestamp
        timestamp = int(trade.trade_date.timestamp())

        # Format price
        price = float(trade.price) if isinstance(trade.price, Decimal) else trade.price

        markers.append({
            'time': timestamp,
            'position': position,
            'color': color,
            'shape': shape,
            'text': f'{text_prefix} {trade.quantity} @ ${price:.2f}'
        })

    return markers


def get_date_range_for_trades(trades):
    """
    Get appropriate date range for fetching price data based on trades

    Args:
        trades: Django queryset of Trade objects

    Returns:
        Tuple of (start_date, end_date) as datetime objects
    """
    if not trades.exists():
        # Default to last 7 days if no trades
        end_date = timezone.now()
        start_date = end_date - timedelta(days=7)
        return start_date, end_date

    # Get earliest and latest trade dates
    first_trade = trades.order_by('trade_date').first()
    last_trade = trades.order_by('-trade_date').first()

    # Add padding (1 day before first trade, 1 day after last trade)
    start_date = first_trade.trade_date - timedelta(days=1)
    end_date = last_trade.trade_date + timedelta(days=1)

    # Ensure end date is not in the future
    now = timezone.now()
    if end_date > now:
        end_date = now

    return start_date, end_date


class DecimalEncoder(json.JSONEncoder):
    """Custom JSON encoder for Decimal objects"""
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        return super().default(obj)


def serialize_for_json(data):
    """
    Serialize data to JSON string, handling Decimal objects

    Args:
        data: Python object (list, dict, etc.)

    Returns:
        JSON string
    """
    return json.dumps(data, cls=DecimalEncoder)


def get_intraday_data_for_date(symbol, date, interval='5m'):
    """
    Fetch intraday price data for a specific date

    Args:
        symbol: Trading symbol (e.g., 'ES')
        date: Python date object for the trading day
        interval: Data interval ('1m', '5m', '15m', '30m', '60m', '1h')

    Returns:
        List of dicts in Lightweight Charts format, or None if data not available
    """
    from datetime import datetime, timedelta

    # Map to Yahoo Finance symbol
    yahoo_symbol = SYMBOL_MAP.get(symbol, symbol)

    # Check if date is within last 60 days (5m data limit)
    now = datetime.now()
    date_datetime = datetime.combine(date, datetime.min.time())
    days_ago = (now - date_datetime).days

    if days_ago > 60:
        print(f"Date {date} is {days_ago} days ago, beyond 60-day limit for {interval} data")
        return None

    try:
        # Fetch data for the full day
        start = date_datetime
        end = date_datetime + timedelta(days=1)

        ticker = yf.Ticker(yahoo_symbol)
        hist = ticker.history(start=start, end=end, interval=interval)

        if hist.empty:
            print(f"No data returned for {yahoo_symbol} on {date}")
            return None

        # Convert to Lightweight Charts format
        data = []
        for index, row in hist.iterrows():
            timestamp = int(index.timestamp())
            data.append({
                'time': timestamp,
                'open': float(row['Open']),
                'high': float(row['High']),
                'low': float(row['Low']),
                'close': float(row['Close']),
            })

        return data

    except Exception as e:
        print(f"Error fetching intraday data for {yahoo_symbol} on {date}: {e}")
        return None


def build_trade_entry_exit_markers(entry_trade, exit_trade):
    """
    Build markers for a single trade's entry and exit points

    Args:
        entry_trade: Trade object for entry
        exit_trade: Trade object for exit

    Returns:
        List of two marker dicts (entry and exit)
    """
    markers = []

    # Calculate P&L and points
    entry_price = float(entry_trade.price) if isinstance(entry_trade.price, Decimal) else entry_trade.price
    exit_price = float(exit_trade.price) if isinstance(exit_trade.price, Decimal) else exit_trade.price
    quantity = entry_trade.quantity

    # ES multiplier: $50 per point ($12.50 per quarter point)
    ES_MULTIPLIER = 50.0

    # Calculate points and P&L based on position type
    if entry_trade.trade_type == 'BUY':  # LONG position
        points = exit_price - entry_price
        pnl = (exit_price - entry_price) * quantity * ES_MULTIPLIER
    else:  # SHORT position
        points = entry_price - exit_price
        pnl = (entry_price - exit_price) * quantity * ES_MULTIPLIER

    # Subtract commissions and fees
    total_commissions = (entry_trade.commission + entry_trade.fees +
                        exit_trade.commission + exit_trade.fees)
    pnl -= float(total_commissions)

    # Entry marker
    if entry_trade.trade_type == 'BUY':
        entry_color = '#2196F3'  # Blue for long entry
        entry_position = 'belowBar'
        entry_shape = 'arrowUp'
        direction = 'LONG'
    else:  # SELL
        entry_color = '#FF9800'  # Orange for short entry
        entry_position = 'aboveBar'
        entry_shape = 'arrowDown'
        direction = 'SHORT'

    markers.append({
        'time': int(entry_trade.trade_date.timestamp()),
        'position': entry_position,
        'color': entry_color,
        'shape': entry_shape,
        'text': f'🔵 {direction} ENTRY {quantity}x @ ${entry_price:.2f}'
    })

    # Exit marker - color based on P&L
    if pnl >= 0:
        exit_color = '#4CAF50'  # Green for winner
        pnl_symbol = '✅'
    else:
        exit_color = '#F44336'  # Red for loser
        pnl_symbol = '❌'

    if exit_trade.trade_type == 'BUY':
        exit_position = 'belowBar'
        exit_shape = 'arrowUp'
    else:
        exit_position = 'aboveBar'
        exit_shape = 'arrowDown'

    markers.append({
        'time': int(exit_trade.trade_date.timestamp()),
        'position': exit_position,
        'color': exit_color,
        'shape': exit_shape,
        'text': f'{pnl_symbol} EXIT @ ${exit_price:.2f} | {points:+.2f}pts | ${pnl:+.2f}'
    })

    return markers
