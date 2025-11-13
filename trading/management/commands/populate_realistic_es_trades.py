from django.core.management.base import BaseCommand
from django.utils import timezone
from trading.models import Trade
from datetime import datetime, timedelta, time
from decimal import Decimal
import yfinance as yf
import random


def round_to_quarter_point(price):
    """Round price to nearest quarter point (0.25) for ES futures"""
    return round(price * 4) / 4


class Command(BaseCommand):
    help = 'Populate database with realistic ES day trades based on actual market data'

    def add_arguments(self, parser):
        parser.add_argument(
            '--days',
            type=int,
            default=20,
            help='Number of trading days to generate (default: 20)'
        )
        parser.add_argument(
            '--clear-es',
            action='store_true',
            help='Clear existing ES trades before generating new data'
        )

    def handle(self, *args, **kwargs):
        days = kwargs['days']
        clear_es = kwargs['clear_es']

        self.stdout.write(f'Generating realistic ES trades based on actual market data...')

        account_number = "XXXX1234"

        if clear_es:
            self.stdout.write('Clearing existing ES trades...')
            Trade.objects.filter(symbol='ES').delete()

        # Fetch actual ES price data for the period
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days + 10)  # Extra days to account for weekends

        self.stdout.write(f'Fetching ES price data from {start_date.date()} to {end_date.date()}...')

        try:
            ticker = yf.Ticker('ES=F')
            # Fetch 5-minute data
            hist = ticker.history(start=start_date, end=end_date, interval='5m')

            if hist.empty:
                self.stdout.write(self.style.ERROR('No price data available!'))
                return

            self.stdout.write(f'Retrieved {len(hist)} price bars')

        except Exception as e:
            self.stdout.write(self.style.ERROR(f'Error fetching data: {e}'))
            return

        # Group data by date
        hist_by_date = {}
        for index, row in hist.iterrows():
            date = index.date()
            if date not in hist_by_date:
                hist_by_date[date] = []
            hist_by_date[date].append({
                'datetime': index,
                'open': float(row['Open']),
                'high': float(row['High']),
                'low': float(row['Low']),
                'close': float(row['Close']),
            })

        # Sort dates
        trading_dates = sorted(hist_by_date.keys(), reverse=True)[:days]

        trades_created = 0
        total_pnl = Decimal('0.00')
        winners = 0
        losers = 0

        # Generate trades for each trading day
        for trade_date in sorted(trading_dates):
            day_data = hist_by_date[trade_date]

            if len(day_data) < 10:  # Skip days with insufficient data
                continue

            # 0-2 trades per day (weighted toward 1-2 trades)
            num_trades = random.choices([0, 1, 2], weights=[20, 40, 40])[0]

            if num_trades == 0:
                continue

            for trade_num in range(num_trades):
                # 80% long, 20% short
                is_long = random.random() < 0.80

                # Get market hours data (9:30 AM - 4:00 PM ET)
                # Filter for trading session
                session_data = [
                    bar for bar in day_data
                    if 9 <= bar['datetime'].hour < 16
                ]

                if len(session_data) < 20:  # Need enough data
                    continue

                # Entry in first hour (9:30-10:30) or last hour (3:00-4:00)
                first_hour = random.random() < 0.60  # 60% chance of first hour entry

                if first_hour:
                    # First hour: 9:30-10:30 (bars with hour 9 or early hour 10)
                    entry_candidates = [
                        bar for bar in session_data
                        if bar['datetime'].hour == 9 or
                           (bar['datetime'].hour == 10 and bar['datetime'].minute <= 30)
                    ]
                else:
                    # Last hour: 3:00-4:00 PM
                    entry_candidates = [
                        bar for bar in session_data
                        if bar['datetime'].hour >= 15
                    ]

                if not entry_candidates:
                    continue

                # Pick random entry bar
                entry_bar = random.choice(entry_candidates)
                entry_dt = entry_bar['datetime']

                # Entry price: random between open and close of the bar, rounded to quarter point
                raw_entry = random.uniform(min(entry_bar['open'], entry_bar['close']),
                                         max(entry_bar['open'], entry_bar['close']))
                entry_price = Decimal(str(round_to_quarter_point(raw_entry)))

                # Find exit candidates (bars after entry, same day)
                exit_candidates = [
                    bar for bar in session_data
                    if bar['datetime'] > entry_dt
                ]

                if len(exit_candidates) < 3:  # Need at least a few bars for exit
                    continue

                # Hold for 10-60 minutes typically
                min_bars = 2   # 10 minutes
                max_bars = min(12, len(exit_candidates))  # 60 minutes or less
                bars_held = random.randint(min_bars, max_bars)
                exit_bar = exit_candidates[min(bars_held - 1, len(exit_candidates) - 1)]
                exit_dt = exit_bar['datetime']

                # Determine if winner or loser (60% win rate for profitable trader)
                is_winner = random.random() < 0.60

                # Calculate realistic exit based on price movement
                if is_long:
                    # For longs, we need price to go up for winners
                    if is_winner:
                        # Exit near the high of the exit bar
                        target_exit = max(exit_bar['high'], float(entry_price) + random.uniform(2, 8))
                        raw_exit = min(target_exit, exit_bar['high'])
                        exit_price = Decimal(str(round_to_quarter_point(raw_exit)))
                    else:
                        # Exit near the low of the exit bar
                        target_exit = min(exit_bar['low'], float(entry_price) - random.uniform(1, 5))
                        raw_exit = max(target_exit, exit_bar['low'])
                        exit_price = Decimal(str(round_to_quarter_point(raw_exit)))
                else:
                    # For shorts, we need price to go down for winners
                    if is_winner:
                        # Exit near the low of the exit bar
                        target_exit = min(exit_bar['low'], float(entry_price) - random.uniform(2, 8))
                        raw_exit = max(target_exit, exit_bar['low'])
                        exit_price = Decimal(str(round_to_quarter_point(raw_exit)))
                    else:
                        # Exit near the high of the exit bar
                        target_exit = max(exit_bar['high'], float(entry_price) + random.uniform(1, 5))
                        raw_exit = min(target_exit, exit_bar['high'])
                        exit_price = Decimal(str(round_to_quarter_point(raw_exit)))

                # Quantity (1-2 contracts, mostly 1)
                quantity = random.choices([1, 2], weights=[70, 30])[0]

                # Commissions and fees
                commission = Decimal('2.50')
                fees = Decimal('0.85')

                # Create ENTRY trade
                if is_long:
                    entry_trade_type = 'BUY'
                    entry_position = 'LONG'
                    entry_net = -(entry_price * quantity + commission + fees)
                else:
                    entry_trade_type = 'SELL'
                    entry_position = 'SHORT'
                    entry_net = (entry_price * quantity) - commission - fees

                # Ensure datetime is timezone-aware
                if timezone.is_naive(entry_dt):
                    entry_dt_aware = timezone.make_aware(entry_dt)
                else:
                    entry_dt_aware = entry_dt

                Trade.objects.create(
                    trade_date=entry_dt_aware,
                    account_number=account_number,
                    symbol='ES',
                    description='E-mini S&P 500',
                    trade_type=entry_trade_type,
                    position_type=entry_position,
                    quantity=quantity,
                    price=entry_price,
                    commission=commission,
                    fees=fees,
                    net_amount=entry_net
                )
                trades_created += 1

                # Create EXIT trade
                if is_long:
                    exit_trade_type = 'SELL'
                    exit_position = 'LONG'
                    exit_net = (exit_price * quantity) - commission - fees
                else:
                    exit_trade_type = 'BUY'
                    exit_position = 'SHORT'
                    exit_net = -(exit_price * quantity + commission + fees)

                # Ensure datetime is timezone-aware
                if timezone.is_naive(exit_dt):
                    exit_dt_aware = timezone.make_aware(exit_dt)
                else:
                    exit_dt_aware = exit_dt

                Trade.objects.create(
                    trade_date=exit_dt_aware,
                    account_number=account_number,
                    symbol='ES',
                    description='E-mini S&P 500',
                    trade_type=exit_trade_type,
                    position_type=exit_position,
                    quantity=quantity,
                    price=exit_price,
                    commission=commission,
                    fees=fees,
                    net_amount=exit_net
                )
                trades_created += 1

                # Calculate points
                if is_long:
                    points = float(exit_price - entry_price)
                else:
                    points = float(entry_price - exit_price)

                # Calculate P&L with ES multiplier ($50 per point)
                ES_MULTIPLIER = 50.0
                trade_pnl = Decimal(str(points * quantity * ES_MULTIPLIER))
                # Subtract commissions and fees
                total_commissions = commission + fees + commission + fees
                trade_pnl -= total_commissions
                total_pnl += trade_pnl

                if trade_pnl >= 0:
                    winners += 1
                    result = "WIN ✅"
                else:
                    losers += 1
                    result = "LOSS ❌"

                # Log the trade
                direction = "LONG" if is_long else "SHORT"
                self.stdout.write(
                    f'  {trade_date} {entry_dt.strftime("%H:%M")}-{exit_dt.strftime("%H:%M")} '
                    f'{direction} {quantity}x @ ${entry_price:.2f} → ${exit_price:.2f} '
                    f'({points:+.2f}pts) P&L: ${trade_pnl:+.2f} [{result}]'
                )

        # Summary
        total_trades = winners + losers
        win_rate = (winners / total_trades * 100) if total_trades > 0 else 0
        avg_pnl = total_pnl / total_trades if total_trades > 0 else Decimal('0')

        self.stdout.write(self.style.SUCCESS(f'\n✅ Successfully generated realistic ES trades!'))
        self.stdout.write(self.style.SUCCESS(f'Created {trades_created} trades ({total_trades} round trips)'))
        self.stdout.write(f'Win Rate: {win_rate:.1f}% ({winners}W / {losers}L)')
        self.stdout.write(f'Total P&L: ${total_pnl:+,.2f}')
        self.stdout.write(f'Average P&L per trade: ${avg_pnl:+,.2f}')
