#!/usr/bin/env python
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'schwab_dashboard.settings')
django.setup()

from trading.models import Trade
from django.utils import timezone
from datetime import timedelta

trades = Trade.objects.all().order_by('-trade_date')
print(f'Total trades: {trades.count()}')

if trades.exists():
    print(f'\nDate range:')
    print(f'  Earliest: {trades.last().trade_date}')
    print(f'  Latest: {trades.first().trade_date}')

    # Check how many days ago the latest trade was
    now = timezone.now()
    latest_trade = trades.first()
    days_ago = (now - latest_trade.trade_date).days
    print(f'  Latest trade was {days_ago} days ago')
    print(f'  Within 60-day limit: {days_ago <= 60}')

    print(f'\nLatest 5 trades:')
    for t in trades[:5]:
        print(f'  {t.trade_date} - {t.symbol} {t.trade_type} {t.quantity}@${t.price}')
else:
    print('No trades found in database')
