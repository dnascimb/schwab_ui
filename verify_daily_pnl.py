import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'schwab_dashboard.settings')
django.setup()

from trading.models import Trade
from collections import defaultdict
from decimal import Decimal
from datetime import datetime, timedelta

# Get ES trades for last 30 days
symbol = 'ES'
end_date = datetime.now()
start_date = end_date - timedelta(days=30)

trades = Trade.objects.filter(
    symbol=symbol,
    trade_date__gte=start_date,
    trade_date__lte=end_date
).order_by('trade_date')

print(f"Analyzing {trades.count()} ES trades from last 30 days\n")

# Calculate daily P&L using FIFO matching
daily_pnl = defaultdict(Decimal)
temp_positions = defaultdict(list)
ES_MULTIPLIER = 50.0

print("=" * 80)
print("FIFO Matching Analysis")
print("=" * 80)

for trade in trades:
    sym = trade.symbol
    trade_date = trade.trade_date.date()

    if trade.trade_type == 'BUY':
        remaining_qty = trade.quantity

        # Try to close SELL positions
        while remaining_qty > 0 and temp_positions[sym]:
            open_pos = temp_positions[sym][0]
            if open_pos['type'] == 'SELL':
                close_qty = min(remaining_qty, open_pos['remaining_qty'])
                points = float(open_pos['trade'].price - trade.price)
                pl = Decimal(str(points * close_qty * ES_MULTIPLIER))

                # Subtract commissions and fees for both trades
                total_fees = (open_pos['trade'].commission + open_pos['trade'].fees +
                             trade.commission + trade.fees)
                pl -= total_fees

                daily_pnl[trade_date] += pl

                print(f"\n{trade_date} - SHORT CLOSED")
                print(f"  Entry: {open_pos['trade'].trade_date.date()} SELL {close_qty}x @ ${open_pos['trade'].price}")
                print(f"  Exit:  {trade_date} BUY {close_qty}x @ ${trade.price}")
                print(f"  Points: {points:+.2f} pts")
                print(f"  P&L before fees: ${points * close_qty * ES_MULTIPLIER:+.2f}")
                print(f"  Fees: ${total_fees:.2f}")
                print(f"  P&L after fees: ${pl:+.2f}")

                open_pos['remaining_qty'] -= close_qty
                remaining_qty -= close_qty
                if open_pos['remaining_qty'] == 0:
                    temp_positions[sym].pop(0)
            else:
                break

        # If quantity remains, open new LONG position
        if remaining_qty > 0:
            temp_positions[sym].append({
                'trade': trade,
                'type': 'BUY',
                'remaining_qty': remaining_qty
            })
            print(f"\n{trade_date} - LONG OPENED: {remaining_qty}x @ ${trade.price}")

    else:  # SELL
        remaining_qty = trade.quantity

        # Try to close BUY positions
        while remaining_qty > 0 and temp_positions[sym]:
            open_pos = temp_positions[sym][0]
            if open_pos['type'] == 'BUY':
                close_qty = min(remaining_qty, open_pos['remaining_qty'])
                points = float(trade.price - open_pos['trade'].price)
                pl = Decimal(str(points * close_qty * ES_MULTIPLIER))

                # Subtract commissions and fees for both trades
                total_fees = (open_pos['trade'].commission + open_pos['trade'].fees +
                             trade.commission + trade.fees)
                pl -= total_fees

                daily_pnl[trade_date] += pl

                print(f"\n{trade_date} - LONG CLOSED")
                print(f"  Entry: {open_pos['trade'].trade_date.date()} BUY {close_qty}x @ ${open_pos['trade'].price}")
                print(f"  Exit:  {trade_date} SELL {close_qty}x @ ${trade.price}")
                print(f"  Points: {points:+.2f} pts")
                print(f"  P&L before fees: ${points * close_qty * ES_MULTIPLIER:+.2f}")
                print(f"  Fees: ${total_fees:.2f}")
                print(f"  P&L after fees: ${pl:+.2f}")

                open_pos['remaining_qty'] -= close_qty
                remaining_qty -= close_qty
                if open_pos['remaining_qty'] == 0:
                    temp_positions[sym].pop(0)
            else:
                break

        # If quantity remains, open new SHORT position
        if remaining_qty > 0:
            temp_positions[sym].append({
                'trade': trade,
                'type': 'SELL',
                'remaining_qty': remaining_qty
            })
            print(f"\n{trade_date} - SHORT OPENED: {remaining_qty}x @ ${trade.price}")

print("\n" + "=" * 80)
print("DAILY P&L SUMMARY")
print("=" * 80)

sorted_dates = sorted(daily_pnl.keys())
total = Decimal('0')

for date in sorted_dates:
    pnl = daily_pnl[date]
    total += pnl
    print(f"{date}: ${pnl:+10.2f}")

print("-" * 40)
print(f"Total P&L: ${total:+10.2f}")

# Check for outstanding positions
print("\n" + "=" * 80)
print("OUTSTANDING POSITIONS")
print("=" * 80)

if temp_positions[symbol]:
    print(f"\n{len(temp_positions[symbol])} outstanding position(s):")
    for pos in temp_positions[symbol]:
        print(f"  {pos['type']} {pos['remaining_qty']}x @ ${pos['trade'].price} (opened {pos['trade'].trade_date.date()})")
else:
    print("\nNo outstanding positions - all trades closed!")
