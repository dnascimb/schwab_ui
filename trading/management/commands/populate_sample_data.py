from django.core.management.base import BaseCommand
from django.utils import timezone
from trading.models import FuturesStatement, Trade, Position, PerformanceMetric
from datetime import datetime, timedelta
from decimal import Decimal
import random


class Command(BaseCommand):
    help = 'Populate database with sample futures trading data'

    def add_arguments(self, parser):
        parser.add_argument(
            '--days',
            type=int,
            default=365,
            help='Number of days of historical data to generate (default: 365)'
        )
        parser.add_argument(
            '--clear',
            action='store_true',
            help='Clear existing data before generating new data'
        )

    def handle(self, *args, **kwargs):
        days = kwargs['days']
        clear_data = kwargs['clear']

        self.stdout.write(f'Populating sample data for {days} days...')

        account_number = "XXXX1234"

        if clear_data:
            self.stdout.write('Clearing existing data...')
            FuturesStatement.objects.all().delete()
            Trade.objects.all().delete()
            Position.objects.all().delete()
            PerformanceMetric.objects.all().delete()

        # Create sample statements with realistic growth pattern
        self.stdout.write('Creating statements...')
        starting_balance = Decimal('50000.00')
        current_balance = starting_balance

        for i in range(days, -1, -1):
            date = datetime.now().date() - timedelta(days=i)

            # Add some volatility but trending upward overall
            daily_return_pct = random.gauss(0.001, 0.015)  # 0.1% avg daily return, 1.5% std dev
            daily_pl = current_balance * Decimal(str(daily_return_pct))

            # Occasional larger moves
            if random.random() < 0.05:  # 5% chance of big move
                daily_pl *= Decimal(random.choice([2.5, -2.5]))

            beginning_balance = current_balance
            ending_balance = current_balance + daily_pl
            current_balance = ending_balance

            FuturesStatement.objects.get_or_create(
                statement_date=date,
                account_number=account_number,
                defaults={
                    'beginning_balance': beginning_balance,
                    'ending_balance': ending_balance,
                    'net_liquidating_value': ending_balance + Decimal(random.uniform(-500, 500)),
                    'cash_balance': ending_balance * Decimal('0.7'),
                    'open_trade_equity': Decimal(random.uniform(-1000, 1000)),
                    'total_profit_loss': daily_pl,
                }
            )

        # Create sample trades with realistic patterns
        self.stdout.write('Creating trades...')
        symbols = {
            'ES': {'price_base': 4500, 'volatility': 50, 'name': 'E-mini S&P 500'},
            'NQ': {'price_base': 15000, 'volatility': 150, 'name': 'E-mini NASDAQ-100'},
            'CL': {'price_base': 75, 'volatility': 5, 'name': 'Crude Oil'},
            'GC': {'price_base': 2000, 'volatility': 30, 'name': 'Gold'},
            'ZN': {'price_base': 110, 'volatility': 2, 'name': '10-Year T-Note'},
        }

        # Generate 3-5 trades per day on average
        num_trades = int(days * random.uniform(3, 5))

        for i in range(num_trades):
            symbol = random.choice(list(symbols.keys()))
            symbol_info = symbols[symbol]

            trade_type = random.choice(['BUY', 'SELL'])
            position_type = random.choice(['LONG', 'SHORT'])
            quantity = random.randint(1, 3)

            # Price varies around base
            price = Decimal(symbol_info['price_base'] + random.uniform(-symbol_info['volatility'], symbol_info['volatility']))
            commission = Decimal('2.50')
            fees = Decimal('0.85')

            # Calculate net amount
            if trade_type == 'BUY':
                net_amount = -(price * quantity + commission + fees)
            else:
                net_amount = (price * quantity) - commission - fees

            Trade.objects.create(
                trade_date=timezone.now() - timedelta(days=random.randint(0, days), hours=random.randint(6, 20)),
                account_number=account_number,
                symbol=symbol,
                description=symbol_info['name'],
                trade_type=trade_type,
                position_type=position_type,
                quantity=quantity,
                price=price,
                commission=commission,
                fees=fees,
                net_amount=net_amount
            )

        # Create sample positions
        self.stdout.write('Creating positions...')
        current_symbols = random.sample(list(symbols.keys()), k=random.randint(2, 4))

        for symbol in current_symbols:
            symbol_info = symbols[symbol]
            avg_price = Decimal(symbol_info['price_base'] + random.uniform(-symbol_info['volatility']/2, symbol_info['volatility']/2))
            current_price = avg_price + Decimal(random.uniform(-symbol_info['volatility']/3, symbol_info['volatility']/3))
            quantity = random.randint(1, 4)
            market_value = current_price * quantity
            unrealized = (current_price - avg_price) * quantity

            Position.objects.update_or_create(
                account_number=account_number,
                symbol=symbol,
                defaults={
                    'description': symbol_info['name'],
                    'quantity': quantity,
                    'average_price': avg_price,
                    'current_price': current_price,
                    'market_value': market_value,
                    'unrealized_pl': unrealized,
                    'unrealized_pl_percent': (unrealized / (avg_price * quantity)) * 100,
                }
            )

        # Create performance metrics
        self.stdout.write('Creating performance metrics...')
        for i in range(days, -1, -1):
            date = datetime.now().date() - timedelta(days=i)

            # Simulate realistic trading stats
            total = random.randint(3, 12)
            # Win rate around 55-60% (profitable trader)
            winning = int(total * random.uniform(0.50, 0.65))
            losing = total - winning

            avg_win = Decimal(random.uniform(300, 800))
            avg_loss = Decimal(random.uniform(-600, -200))
            total_profit = avg_win * winning
            total_loss = abs(avg_loss) * losing

            PerformanceMetric.objects.get_or_create(
                date=date,
                account_number=account_number,
                defaults={
                    'total_trades': total,
                    'winning_trades': winning,
                    'losing_trades': losing,
                    'win_rate': (winning / total) * 100 if total > 0 else 0,
                    'total_profit': total_profit,
                    'total_loss': total_loss,
                    'net_profit_loss': total_profit - total_loss,
                    'average_win': avg_win,
                    'average_loss': avg_loss,
                    'profit_factor': total_profit / total_loss if total_loss > 0 else 0,
                    'largest_win': avg_win * Decimal(random.uniform(1.3, 2.0)),
                    'largest_loss': avg_loss * Decimal(random.uniform(1.3, 2.0)),
                }
            )

        final_balance = FuturesStatement.objects.first().ending_balance
        total_pl = final_balance - starting_balance
        pct_return = (total_pl / starting_balance) * 100

        self.stdout.write(self.style.SUCCESS(f'Successfully populated sample data!'))
        self.stdout.write(self.style.SUCCESS(f'Generated:'))
        self.stdout.write(f'  - {FuturesStatement.objects.count()} statements')
        self.stdout.write(f'  - {Trade.objects.count()} trades')
        self.stdout.write(f'  - {Position.objects.count()} positions')
        self.stdout.write(f'  - {PerformanceMetric.objects.count()} performance metrics')
        self.stdout.write(f'')
        self.stdout.write(f'Account Performance:')
        self.stdout.write(f'  Starting Balance: ${starting_balance:,.2f}')
        self.stdout.write(f'  Ending Balance: ${final_balance:,.2f}')
        self.stdout.write(f'  Total P&L: ${total_pl:,.2f} ({pct_return:+.2f}%)')
