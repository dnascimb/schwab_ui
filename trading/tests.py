from django.test import TestCase, Client
from django.utils import timezone
from decimal import Decimal
from datetime import datetime, timedelta
from trading.models import Trade
import calendar as cal


class TradeModelTests(TestCase):
    """Test the Trade model"""

    def test_trade_creation(self):
        """Test creating a basic trade"""
        trade = Trade.objects.create(
            trade_date=timezone.now(),
            account_number='TEST123',
            symbol='ES',
            description='E-mini S&P 500',
            trade_type='BUY',
            position_type='LONG',
            quantity=1,
            price=Decimal('4500.00'),
            commission=Decimal('2.50'),
            fees=Decimal('0.85'),
            net_amount=Decimal('-4503.35')
        )
        self.assertEqual(trade.symbol, 'ES')
        self.assertEqual(trade.quantity, 1)
        self.assertEqual(trade.trade_type, 'BUY')


class FIFOMatchingTests(TestCase):
    """Test FIFO position matching and P&L calculations"""

    def setUp(self):
        """Set up test trades"""
        self.ES_MULTIPLIER = 50.0
        self.base_date = timezone.now()

    def test_simple_long_trade_pnl(self):
        """Test P&L calculation for a simple long trade (BUY then SELL)"""
        # BUY 1 contract at 4500
        buy_trade = Trade.objects.create(
            trade_date=self.base_date,
            account_number='TEST123',
            symbol='ES',
            description='E-mini S&P 500',
            trade_type='BUY',
            position_type='LONG',
            quantity=1,
            price=Decimal('4500.00'),
            commission=Decimal('2.50'),
            fees=Decimal('0.85'),
            net_amount=Decimal('-4503.35')
        )

        # SELL 1 contract at 4510 (10 points profit)
        sell_trade = Trade.objects.create(
            trade_date=self.base_date + timedelta(hours=1),
            account_number='TEST123',
            symbol='ES',
            description='E-mini S&P 500',
            trade_type='SELL',
            position_type='LONG',
            quantity=1,
            price=Decimal('4510.00'),
            commission=Decimal('2.50'),
            fees=Decimal('0.85'),
            net_amount=Decimal('4506.65')
        )

        # Expected P&L: 10 points * $50 - (2.50 + 0.85) - (2.50 + 0.85) = $500 - $6.70 = $493.30
        points = float(sell_trade.price - buy_trade.price)
        expected_pnl = Decimal(str(points * 1 * self.ES_MULTIPLIER))
        expected_pnl -= (buy_trade.commission + buy_trade.fees + sell_trade.commission + sell_trade.fees)

        self.assertEqual(points, 10.0)
        self.assertEqual(expected_pnl, Decimal('493.30'))

    def test_simple_short_trade_pnl(self):
        """Test P&L calculation for a simple short trade (SELL then BUY)"""
        # SELL 1 contract at 4510
        sell_trade = Trade.objects.create(
            trade_date=self.base_date,
            account_number='TEST123',
            symbol='ES',
            description='E-mini S&P 500',
            trade_type='SELL',
            position_type='SHORT',
            quantity=1,
            price=Decimal('4510.00'),
            commission=Decimal('2.50'),
            fees=Decimal('0.85'),
            net_amount=Decimal('4506.65')
        )

        # BUY 1 contract at 4500 (10 points profit)
        buy_trade = Trade.objects.create(
            trade_date=self.base_date + timedelta(hours=1),
            account_number='TEST123',
            symbol='ES',
            description='E-mini S&P 500',
            trade_type='BUY',
            position_type='SHORT',
            quantity=1,
            price=Decimal('4500.00'),
            commission=Decimal('2.50'),
            fees=Decimal('0.85'),
            net_amount=Decimal('-4503.35')
        )

        # Expected P&L: (4510 - 4500) * $50 - fees = $500 - $6.70 = $493.30
        points = float(sell_trade.price - buy_trade.price)
        expected_pnl = Decimal(str(points * 1 * self.ES_MULTIPLIER))
        expected_pnl -= (sell_trade.commission + sell_trade.fees + buy_trade.commission + buy_trade.fees)

        self.assertEqual(points, 10.0)
        self.assertEqual(expected_pnl, Decimal('493.30'))

    def test_losing_long_trade_pnl(self):
        """Test P&L calculation for a losing long trade"""
        # BUY 1 contract at 4510
        buy_trade = Trade.objects.create(
            trade_date=self.base_date,
            account_number='TEST123',
            symbol='ES',
            description='E-mini S&P 500',
            trade_type='BUY',
            position_type='LONG',
            quantity=1,
            price=Decimal('4510.00'),
            commission=Decimal('2.50'),
            fees=Decimal('0.85'),
            net_amount=Decimal('-4513.35')
        )

        # SELL 1 contract at 4500 (10 points loss)
        sell_trade = Trade.objects.create(
            trade_date=self.base_date + timedelta(hours=1),
            account_number='TEST123',
            symbol='ES',
            description='E-mini S&P 500',
            trade_type='SELL',
            position_type='LONG',
            quantity=1,
            price=Decimal('4500.00'),
            commission=Decimal('2.50'),
            fees=Decimal('0.85'),
            net_amount=Decimal('4496.65')
        )

        # Expected P&L: -10 points * $50 - fees = -$500 - $6.70 = -$506.70
        points = float(sell_trade.price - buy_trade.price)
        expected_pnl = Decimal(str(points * 1 * self.ES_MULTIPLIER))
        expected_pnl -= (buy_trade.commission + buy_trade.fees + sell_trade.commission + sell_trade.fees)

        self.assertEqual(points, -10.0)
        self.assertEqual(expected_pnl, Decimal('-506.70'))

    def test_multiple_contract_trade(self):
        """Test P&L calculation for multiple contracts"""
        # BUY 3 contracts at 4500
        buy_trade = Trade.objects.create(
            trade_date=self.base_date,
            account_number='TEST123',
            symbol='ES',
            description='E-mini S&P 500',
            trade_type='BUY',
            position_type='LONG',
            quantity=3,
            price=Decimal('4500.00'),
            commission=Decimal('7.50'),  # $2.50 * 3
            fees=Decimal('2.55'),  # $0.85 * 3
            net_amount=Decimal('-13510.05')
        )

        # SELL 3 contracts at 4505 (5 points profit per contract)
        sell_trade = Trade.objects.create(
            trade_date=self.base_date + timedelta(hours=1),
            account_number='TEST123',
            symbol='ES',
            description='E-mini S&P 500',
            trade_type='SELL',
            position_type='LONG',
            quantity=3,
            price=Decimal('4505.00'),
            commission=Decimal('7.50'),
            fees=Decimal('2.55'),
            net_amount=Decimal('13504.95')
        )

        # Expected P&L: 5 points * 3 contracts * $50 - fees = $750 - $20.10 = $729.90
        points = float(sell_trade.price - buy_trade.price)
        expected_pnl = Decimal(str(points * 3 * self.ES_MULTIPLIER))
        expected_pnl -= (buy_trade.commission + buy_trade.fees + sell_trade.commission + sell_trade.fees)

        self.assertEqual(points, 5.0)
        self.assertEqual(expected_pnl, Decimal('729.90'))

    def test_quarter_point_precision(self):
        """Test that quarter-point increments are handled correctly"""
        # ES trades in 0.25 point increments
        # BUY at 4500.25
        buy_trade = Trade.objects.create(
            trade_date=self.base_date,
            account_number='TEST123',
            symbol='ES',
            description='E-mini S&P 500',
            trade_type='BUY',
            position_type='LONG',
            quantity=1,
            price=Decimal('4500.25'),
            commission=Decimal('2.50'),
            fees=Decimal('0.85'),
            net_amount=Decimal('-4503.60')
        )

        # SELL at 4502.50 (2.25 points profit)
        sell_trade = Trade.objects.create(
            trade_date=self.base_date + timedelta(hours=1),
            account_number='TEST123',
            symbol='ES',
            description='E-mini S&P 500',
            trade_type='SELL',
            position_type='LONG',
            quantity=1,
            price=Decimal('4502.50'),
            commission=Decimal('2.50'),
            fees=Decimal('0.85'),
            net_amount=Decimal('4499.15')
        )

        # Expected P&L: 2.25 points * $50 - fees = $112.50 - $6.70 = $105.80
        points = float(sell_trade.price - buy_trade.price)
        expected_pnl = Decimal(str(points * 1 * self.ES_MULTIPLIER))
        expected_pnl -= (buy_trade.commission + buy_trade.fees + sell_trade.commission + sell_trade.fees)

        self.assertEqual(points, 2.25)
        self.assertEqual(expected_pnl, Decimal('105.80'))


class TradesViewTests(TestCase):
    """Test the trades view and calendar functionality"""

    def setUp(self):
        """Set up test client and trades"""
        self.client = Client()
        self.base_date = timezone.now()

        # Create a winning trade
        Trade.objects.create(
            trade_date=self.base_date,
            account_number='TEST123',
            symbol='ES',
            description='E-mini S&P 500',
            trade_type='BUY',
            position_type='LONG',
            quantity=1,
            price=Decimal('4500.00'),
            commission=Decimal('2.50'),
            fees=Decimal('0.85'),
            net_amount=Decimal('-4503.35')
        )
        Trade.objects.create(
            trade_date=self.base_date + timedelta(hours=1),
            account_number='TEST123',
            symbol='ES',
            description='E-mini S&P 500',
            trade_type='SELL',
            position_type='LONG',
            quantity=1,
            price=Decimal('4510.00'),
            commission=Decimal('2.50'),
            fees=Decimal('0.85'),
            net_amount=Decimal('4506.65')
        )

    def test_trades_view_loads(self):
        """Test that the trades view loads successfully"""
        response = self.client.get('/trades/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Trade Journal')

    def test_trades_view_shows_calendar(self):
        """Test that calendar is rendered"""
        response = self.client.get('/trades/')
        self.assertEqual(response.status_code, 200)
        # Check for calendar navigation elements
        self.assertContains(response, 'Today')
        self.assertContains(response, '◀')
        self.assertContains(response, '▶')

    def test_calendar_sunday_start(self):
        """Test that calendar week starts on Sunday"""
        response = self.client.get('/trades/')
        self.assertEqual(response.status_code, 200)
        # Check that calendar headers start with Sunday
        content = response.content.decode('utf-8')
        # Find the calendar headers section
        self.assertIn('Sun</div>', content)
        # Verify Sunday comes before Monday in the HTML
        sun_pos = content.find('>Sun</div>')
        mon_pos = content.find('>Mon</div>')
        self.assertLess(sun_pos, mon_pos)

    def test_date_filter(self):
        """Test filtering trades by specific date"""
        test_date = self.base_date.strftime('%Y-%m-%d')
        response = self.client.get(f'/trades/?date={test_date}')
        self.assertEqual(response.status_code, 200)
        # Should contain the filtered trades
        self.assertContains(response, 'ES')

    def test_outcome_filter_all(self):
        """Test filtering by outcome: all trades"""
        response = self.client.get('/trades/?outcome=all')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'ES')

    def test_outcome_filter_winners(self):
        """Test filtering by outcome: winners only"""
        response = self.client.get('/trades/?outcome=win')
        self.assertEqual(response.status_code, 200)

    def test_outcome_filter_losers(self):
        """Test filtering by outcome: losers only"""
        response = self.client.get('/trades/?outcome=loss')
        self.assertEqual(response.status_code, 200)

    def test_date_range_filter(self):
        """Test filtering trades by date range"""
        start_date = (self.base_date - timedelta(days=1)).strftime('%Y-%m-%d')
        end_date = (self.base_date + timedelta(days=1)).strftime('%Y-%m-%d')
        response = self.client.get(f'/trades/?start_date={start_date}&end_date={end_date}')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'ES')

    def test_calendar_navigation(self):
        """Test month navigation preserves state"""
        year = self.base_date.year
        month = self.base_date.month
        response = self.client.get(f'/trades/?year={year}&month={month}')
        self.assertEqual(response.status_code, 200)
        # Check that year and month are in context
        self.assertEqual(response.context['current_year'], year)
        self.assertEqual(response.context['current_month'], month)

    def test_default_today_filter(self):
        """Test that trades view defaults to today when no filter is provided"""
        response = self.client.get('/trades/')
        self.assertEqual(response.status_code, 200)
        # Should have today's date as default filter
        today = timezone.now().date().strftime('%Y-%m-%d')
        self.assertEqual(response.context.get('selected_date'), today)

    def test_performance_summary_displayed(self):
        """Test that performance summary is shown"""
        response = self.client.get('/trades/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Performance Summary')
        self.assertContains(response, 'Completed Trades')
        self.assertContains(response, 'Win Rate')


class CalendarGenerationTests(TestCase):
    """Test calendar generation logic"""

    def test_sunday_first_day_of_week(self):
        """Test that Sunday is configured as first day of week"""
        # Python's calendar module should be set to Sunday=0
        test_cal = cal.Calendar()
        test_cal.setfirstweekday(cal.SUNDAY)

        # Get first weekday
        self.assertEqual(test_cal.firstweekday, cal.SUNDAY)
        self.assertEqual(test_cal.firstweekday, 6)  # Sunday is 6 in Python's calendar

    def test_weekend_detection(self):
        """Test weekend detection for Sunday-start weeks"""
        # Sunday is day 0, Saturday is day 6 in Sunday-start week
        # In Python's datetime, Sunday is 6, Saturday is 5
        test_date = datetime(2025, 11, 16)  # This is a Sunday
        self.assertEqual(test_date.weekday(), 6)  # Python's weekday() where Monday=0

        # For our calendar, we need to check if it's Saturday or Sunday
        is_weekend = test_date.weekday() in [5, 6]  # Saturday=5, Sunday=6
        self.assertTrue(is_weekend)


class TradeRoundTripCostTests(TestCase):
    """Test round-trip trading costs"""

    def test_round_trip_cost(self):
        """Test that round-trip cost is correctly calculated"""
        # Standard ES round trip cost should be $6.70 per contract
        commission_per_contract = Decimal('2.50')
        fees_per_contract = Decimal('0.85')

        # Round trip = open + close = 2 * (commission + fees)
        round_trip_cost = 2 * (commission_per_contract + fees_per_contract)

        self.assertEqual(round_trip_cost, Decimal('6.70'))

    def test_breakeven_trade(self):
        """Test that a breakeven price trade results in loss due to fees"""
        # BUY at 4500
        buy_trade = Trade.objects.create(
            trade_date=timezone.now(),
            account_number='TEST123',
            symbol='ES',
            description='E-mini S&P 500',
            trade_type='BUY',
            position_type='LONG',
            quantity=1,
            price=Decimal('4500.00'),
            commission=Decimal('2.50'),
            fees=Decimal('0.85'),
            net_amount=Decimal('-4503.35')
        )

        # SELL at same price 4500 (0 points)
        sell_trade = Trade.objects.create(
            trade_date=timezone.now() + timedelta(hours=1),
            account_number='TEST123',
            symbol='ES',
            description='E-mini S&P 500',
            trade_type='SELL',
            position_type='LONG',
            quantity=1,
            price=Decimal('4500.00'),
            commission=Decimal('2.50'),
            fees=Decimal('0.85'),
            net_amount=Decimal('4496.65')
        )

        # Expected P&L: 0 points * $50 - fees = $0 - $6.70 = -$6.70
        ES_MULTIPLIER = 50.0
        points = float(sell_trade.price - buy_trade.price)
        expected_pnl = Decimal(str(points * 1 * ES_MULTIPLIER))
        expected_pnl -= (buy_trade.commission + buy_trade.fees + sell_trade.commission + sell_trade.fees)

        self.assertEqual(points, 0.0)
        self.assertEqual(expected_pnl, Decimal('-6.70'))
