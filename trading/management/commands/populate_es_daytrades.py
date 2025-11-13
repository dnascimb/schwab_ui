from django.core.management.base import BaseCommand
from django.utils import timezone
from trading.models import Trade
from datetime import datetime, timedelta
from decimal import Decimal
import random


class Command(BaseCommand):
    help = 'Populate database with realistic ES day trading data for the past week'

    def add_arguments(self, parser):
        parser.add_argument(
            '--days',
            type=int,
            default=7,
            help='Number of trading days to generate (default: 7)'
        )
        parser.add_argument(
            '--clear-es',
            action='store_true',
            help='Clear existing ES trades before generating new data'
        )

    def handle(self, *args, **kwargs):
        days = kwargs['days']
        clear_es = kwargs['clear_es']

        self.stdout.write(f'Generating ES day trading data for {days} trading days...')

        account_number = "XXXX1234"

        if clear_es:
            self.stdout.write('Clearing existing ES trades...')
            Trade.objects.filter(symbol='ES').delete()

        # ES trading parameters
        es_base_price = 6000  # Approximate current ES price
        es_volatility = 50    # Typical daily range

        trades_created = 0
        total_pnl = Decimal('0.00')

        # Generate trades for past N trading days (skip weekends)
        current_date = timezone.now()
        days_generated = 0

        while days_generated < days:
            trade_date = current_date - timedelta(days=days_generated)

            # Skip weekends (Saturday=5, Sunday=6)
            if trade_date.weekday() >= 5:
                days_generated += 1
                continue

            # Generate 1-5 round-trip trades per day
            num_trades = random.randint(1, 5)

            # Starting price for the day (add some drift over days)
            day_offset = days_generated * random.uniform(-10, 10)
            day_base_price = es_base_price + day_offset

            for trade_num in range(num_trades):
                # Entry time: between 9:30 AM and 3:00 PM ET
                entry_hour = random.randint(9, 14)
                entry_minute = random.randint(0, 59) if entry_hour > 9 else random.randint(30, 59)

                # Exit time: 5-120 minutes after entry
                minutes_held = random.randint(5, 120)
                entry_dt = trade_date.replace(hour=entry_hour, minute=entry_minute, second=0, microsecond=0)
                exit_dt = entry_dt + timedelta(minutes=minutes_held)

                # Ensure exit is before market close (4:00 PM)
                if exit_dt.hour >= 16:
                    exit_dt = exit_dt.replace(hour=15, minute=random.randint(30, 59))

                # Trade direction (slightly favor longs in uptrend)
                is_long = random.random() < 0.55

                # Entry price (add intraday volatility)
                entry_price = Decimal(str(round(
                    day_base_price + random.uniform(-es_volatility/2, es_volatility/2),
                    2
                )))

                # Win/loss determination (60% win rate for profitable trader)
                is_winner = random.random() < 0.60

                # Price movement
                if is_winner:
                    # Winners: 2-12 points
                    points_move = random.uniform(2, 12)
                else:
                    # Losers: -1 to -8 points (smaller losses, risk management)
                    points_move = random.uniform(-8, -1)

                # Apply direction
                if is_long:
                    exit_price = entry_price + Decimal(str(round(points_move, 2)))
                else:
                    # For shorts, inverse the move
                    exit_price = entry_price - Decimal(str(round(points_move, 2)))

                # Quantity (1-3 contracts)
                quantity = random.randint(1, 3)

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

                Trade.objects.create(
                    trade_date=entry_dt,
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

                Trade.objects.create(
                    trade_date=exit_dt,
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

                # Calculate P&L for this round trip
                trade_pnl = entry_net + exit_net
                total_pnl += trade_pnl

                # Log the trade
                direction = "LONG" if is_long else "SHORT"
                result = "WIN" if is_winner else "LOSS"
                self.stdout.write(
                    f'  {trade_date.date()} {entry_dt.strftime("%H:%M")}-{exit_dt.strftime("%H:%M")} '
                    f'{direction} {quantity}x @ ${entry_price:.2f} → ${exit_price:.2f} '
                    f'P&L: ${trade_pnl:+,.2f} [{result}]'
                )

            days_generated += 1

        # Summary
        avg_pnl = total_pnl / Decimal(trades_created / 2) if trades_created > 0 else Decimal('0')

        self.stdout.write(self.style.SUCCESS(f'\nSuccessfully generated ES day trading data!'))
        self.stdout.write(self.style.SUCCESS(f'Created {trades_created} trades ({trades_created // 2} round trips)'))
        self.stdout.write(f'Total P&L: ${total_pnl:+,.2f}')
        self.stdout.write(f'Average P&L per trade: ${avg_pnl:+,.2f}')
