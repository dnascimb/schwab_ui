from django.shortcuts import render, redirect
from django.db.models import Sum, Avg, Count
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from .models import FuturesStatement, Trade, Position, PerformanceMetric, SchwabCredentials
from .schwab_service import SchwabAPIService
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)


def dashboard(request):
    """Main dashboard view"""
    # Get latest statement
    latest_statement = FuturesStatement.objects.first()
    
    # Get current positions
    positions = Position.objects.all()
    
    # Get recent trades (last 30 days)
    thirty_days_ago = datetime.now() - timedelta(days=30)
    recent_trades = Trade.objects.filter(trade_date__gte=thirty_days_ago)
    
    # Get latest performance metrics
    latest_performance = PerformanceMetric.objects.first()
    
    # Calculate summary statistics
    total_positions = positions.count()
    total_unrealized_pl = positions.aggregate(Sum('unrealized_pl'))['unrealized_pl__sum'] or 0
    
    context = {
        'latest_statement': latest_statement,
        'positions': positions,
        'recent_trades': recent_trades[:10],
        'latest_performance': latest_performance,
        'total_positions': total_positions,
        'total_unrealized_pl': total_unrealized_pl,
    }
    
    return render(request, 'trading/dashboard.html', context)


def statements(request):
    """View for all statements"""
    statements = FuturesStatement.objects.all()
    
    context = {
        'statements': statements,
    }
    
    return render(request, 'trading/statements.html', context)


def trades(request):
    """View for all trades with trade journal analysis"""
    from decimal import Decimal
    from collections import defaultdict
    from datetime import datetime, timedelta
    import calendar as cal

    all_trades = Trade.objects.all().order_by('trade_date')

    # Get filter parameters
    from django.utils import timezone

    symbol_filter = request.GET.get('symbol', 'ES')  # Default to ES
    outcome_filter = request.GET.get('outcome')  # 'win', 'loss', or 'all'
    date_filter = request.GET.get('date')  # Single date YYYY-MM-DD
    start_date = request.GET.get('start_date')  # Date range start
    end_date = request.GET.get('end_date')  # Date range end

    # If no date filter is provided, default to today
    if not date_filter and not start_date and not end_date:
        date_filter = timezone.now().date().strftime('%Y-%m-%d')

    # Get all symbols for dropdown
    symbols = Trade.objects.values_list('symbol', flat=True).distinct().order_by('symbol')

    # Build trade journal entries (completed round-trip trades)
    trade_journal = []
    positions_by_symbol = defaultdict(list)  # Track open positions per symbol

    for trade in all_trades:
        sym = trade.symbol

        if trade.trade_type == 'BUY':
            # Check if closing short positions
            remaining_qty = trade.quantity

            while remaining_qty > 0 and positions_by_symbol[sym]:
                open_pos = positions_by_symbol[sym][0]

                if open_pos['type'] == 'SELL':
                    # Closing short position
                    close_qty = min(remaining_qty, open_pos['remaining_qty'])

                    # Calculate metrics
                    entry_price = open_pos['trade'].price
                    exit_price = trade.price

                    # Calculate P&L with ES multiplier and fees
                    points = float(entry_price - exit_price)
                    ES_MULTIPLIER = 50.0
                    pl = Decimal(str(points * close_qty * ES_MULTIPLIER))
                    pl -= (open_pos['trade'].commission + open_pos['trade'].fees +
                           trade.commission + trade.fees)

                    pl_percent = ((entry_price - exit_price) / entry_price * 100) if entry_price > 0 else Decimal('0')
                    duration = trade.trade_date - open_pos['trade'].trade_date

                    trade_journal.append({
                        'entry_trade': open_pos['trade'],
                        'exit_trade': trade,
                        'symbol': sym,
                        'type': 'SHORT',
                        'quantity': close_qty,
                        'entry_price': entry_price,
                        'exit_price': exit_price,
                        'entry_date': open_pos['trade'].trade_date,
                        'exit_date': trade.trade_date,
                        'duration': duration,
                        'duration_hours': duration.total_seconds() / 3600,
                        'pl': pl,
                        'pl_percent': pl_percent,
                        'outcome': 'WIN' if pl > 0 else ('LOSS' if pl < 0 else 'BREAKEVEN'),
                        'pl_per_contract': pl / close_qty if close_qty > 0 else Decimal('0'),
                        'points_captured': entry_price - exit_price,
                    })

                    open_pos['remaining_qty'] -= close_qty
                    remaining_qty -= close_qty

                    if open_pos['remaining_qty'] == 0:
                        positions_by_symbol[sym].pop(0)
                else:
                    break

            # Any remaining quantity opens new long position
            if remaining_qty > 0:
                positions_by_symbol[sym].append({
                    'trade': trade,
                    'type': 'BUY',
                    'remaining_qty': remaining_qty
                })

        else:  # SELL
            # Check if closing long positions
            remaining_qty = trade.quantity

            while remaining_qty > 0 and positions_by_symbol[sym]:
                open_pos = positions_by_symbol[sym][0]

                if open_pos['type'] == 'BUY':
                    # Closing long position
                    close_qty = min(remaining_qty, open_pos['remaining_qty'])

                    # Calculate metrics
                    entry_price = open_pos['trade'].price
                    exit_price = trade.price

                    # Calculate P&L with ES multiplier and fees
                    points = float(exit_price - entry_price)
                    ES_MULTIPLIER = 50.0
                    pl = Decimal(str(points * close_qty * ES_MULTIPLIER))
                    pl -= (open_pos['trade'].commission + open_pos['trade'].fees +
                           trade.commission + trade.fees)

                    pl_percent = ((exit_price - entry_price) / entry_price * 100) if entry_price > 0 else Decimal('0')
                    duration = trade.trade_date - open_pos['trade'].trade_date

                    trade_journal.append({
                        'entry_trade': open_pos['trade'],
                        'exit_trade': trade,
                        'symbol': sym,
                        'type': 'LONG',
                        'quantity': close_qty,
                        'entry_price': entry_price,
                        'exit_price': exit_price,
                        'entry_date': open_pos['trade'].trade_date,
                        'exit_date': trade.trade_date,
                        'duration': duration,
                        'duration_hours': duration.total_seconds() / 3600,
                        'pl': pl,
                        'pl_percent': pl_percent,
                        'outcome': 'WIN' if pl > 0 else ('LOSS' if pl < 0 else 'BREAKEVEN'),
                        'pl_per_contract': pl / close_qty if close_qty > 0 else Decimal('0'),
                        'points_captured': exit_price - entry_price,
                    })

                    open_pos['remaining_qty'] -= close_qty
                    remaining_qty -= close_qty

                    if open_pos['remaining_qty'] == 0:
                        positions_by_symbol[sym].pop(0)
                else:
                    break

            # Any remaining quantity opens new short position
            if remaining_qty > 0:
                positions_by_symbol[sym].append({
                    'trade': trade,
                    'type': 'SELL',
                    'remaining_qty': remaining_qty
                })

    # Sort journal by most recent exit date
    trade_journal.sort(key=lambda x: x['exit_date'], reverse=True)

    # Apply filters
    if symbol_filter:
        trade_journal = [t for t in trade_journal if t['symbol'] == symbol_filter]

    if outcome_filter and outcome_filter != 'all':
        trade_journal = [t for t in trade_journal if t['outcome'] == outcome_filter.upper()]

    # Apply date filters
    if date_filter:
        # Single date filter
        try:
            filter_date = datetime.strptime(date_filter, '%Y-%m-%d').date()
            trade_journal = [t for t in trade_journal if t['exit_date'].date() == filter_date]
        except ValueError:
            pass
    elif start_date and end_date:
        # Date range filter
        try:
            start = datetime.strptime(start_date, '%Y-%m-%d').date()
            end = datetime.strptime(end_date, '%Y-%m-%d').date()
            trade_journal = [t for t in trade_journal if start <= t['exit_date'].date() <= end]
        except ValueError:
            pass

    # Calculate daily P&L for calendar (before applying outcome filter)
    # Use all trades for the symbol to show daily totals
    daily_pnl = defaultdict(Decimal)
    all_journal_for_symbol = []

    # Rebuild journal for selected symbol only (for calendar)
    if symbol_filter:
        temp_positions = defaultdict(list)
        ES_MULTIPLIER = 50.0

        for trade in all_trades.filter(symbol=symbol_filter):
            sym = trade.symbol

            if trade.trade_type == 'BUY':
                remaining_qty = trade.quantity
                while remaining_qty > 0 and temp_positions[sym]:
                    open_pos = temp_positions[sym][0]
                    if open_pos['type'] == 'SELL':
                        close_qty = min(remaining_qty, open_pos['remaining_qty'])
                        points = float(open_pos['trade'].price - trade.price)
                        pl = Decimal(str(points * close_qty * ES_MULTIPLIER))
                        pl -= (open_pos['trade'].commission + open_pos['trade'].fees + trade.commission + trade.fees)

                        daily_pnl[trade.trade_date.date()] += pl

                        open_pos['remaining_qty'] -= close_qty
                        remaining_qty -= close_qty
                        if open_pos['remaining_qty'] == 0:
                            temp_positions[sym].pop(0)
                    else:
                        break

                if remaining_qty > 0:
                    temp_positions[sym].append({'trade': trade, 'type': 'BUY', 'remaining_qty': remaining_qty})

            else:  # SELL
                remaining_qty = trade.quantity
                while remaining_qty > 0 and temp_positions[sym]:
                    open_pos = temp_positions[sym][0]
                    if open_pos['type'] == 'BUY':
                        close_qty = min(remaining_qty, open_pos['remaining_qty'])
                        points = float(trade.price - open_pos['trade'].price)
                        pl = Decimal(str(points * close_qty * ES_MULTIPLIER))
                        pl -= (open_pos['trade'].commission + open_pos['trade'].fees + trade.commission + trade.fees)

                        daily_pnl[trade.trade_date.date()] += pl

                        open_pos['remaining_qty'] -= close_qty
                        remaining_qty -= close_qty
                        if open_pos['remaining_qty'] == 0:
                            temp_positions[sym].pop(0)
                    else:
                        break

                if remaining_qty > 0:
                    temp_positions[sym].append({'trade': trade, 'type': 'SELL', 'remaining_qty': remaining_qty})

    # Calculate summary statistics
    total_trades = len(trade_journal)
    winning_trades = len([t for t in trade_journal if t['outcome'] == 'WIN'])
    losing_trades = len([t for t in trade_journal if t['outcome'] == 'LOSS'])
    win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0
    total_pl = sum(t['pl'] for t in trade_journal)
    avg_win = sum(t['pl'] for t in trade_journal if t['outcome'] == 'WIN') / winning_trades if winning_trades > 0 else Decimal('0')
    avg_loss = sum(abs(t['pl']) for t in trade_journal if t['outcome'] == 'LOSS') / losing_trades if losing_trades > 0 else Decimal('0')

    # Fetch intraday price data for each trade (only for ES symbol)
    if symbol_filter == 'ES':
        from .utils.price_data import (
            get_intraday_data_for_date,
            build_trade_entry_exit_markers,
            serialize_for_json
        )
        from collections import defaultdict

        # Group trades by exit date to minimize API calls
        trades_by_date = defaultdict(list)
        for trade in trade_journal:
            trade_date = trade['exit_date'].date()
            trades_by_date[trade_date].append(trade)

        # Fetch price data once per unique date
        price_data_cache = {}
        for trade_date in trades_by_date.keys():
            price_data = get_intraday_data_for_date('ES', trade_date, interval='5m')
            if price_data:
                price_data_cache[trade_date] = price_data

        # Attach price data and markers to each trade
        for trade in trade_journal:
            trade_date = trade['exit_date'].date()
            if trade_date in price_data_cache:
                trade['chart_data'] = serialize_for_json(price_data_cache[trade_date])
                markers = build_trade_entry_exit_markers(trade['entry_trade'], trade['exit_trade'])
                trade['chart_markers'] = serialize_for_json(markers)
                trade['has_chart'] = True
            else:
                trade['has_chart'] = False

    # Generate calendar data for current month
    from django.utils import timezone
    from datetime import date
    today = timezone.now().date()

    # Get month and year from request parameters, default to current month/year
    try:
        current_year = int(request.GET.get('year', today.year))
        current_month = int(request.GET.get('month', today.month))
        # Validate month is in range 1-12
        if not (1 <= current_month <= 12):
            current_month = today.month
            current_year = today.year
    except (ValueError, TypeError):
        current_year = today.year
        current_month = today.month

    # Calculate previous and next month/year
    if current_month == 1:
        prev_month = 12
        prev_year = current_year - 1
    else:
        prev_month = current_month - 1
        prev_year = current_year

    if current_month == 12:
        next_month = 1
        next_year = current_year + 1
    else:
        next_month = current_month + 1
        next_year = current_year

    # Parse selected date if provided
    selected_date_obj = None
    if date_filter:
        try:
            selected_date_obj = datetime.strptime(date_filter, '%Y-%m-%d').date()
        except:
            pass

    # Parse date range if provided
    start_date_obj = None
    end_date_obj = None
    if start_date:
        try:
            start_date_obj = datetime.strptime(start_date, '%Y-%m-%d').date()
        except:
            pass
    if end_date:
        try:
            end_date_obj = datetime.strptime(end_date, '%Y-%m-%d').date()
        except:
            pass

    # Set Sunday as first day of week
    cal.setfirstweekday(cal.SUNDAY)

    # Generate calendar weeks
    month_calendar = cal.monthcalendar(current_year, current_month)
    calendar_data = []

    for week in month_calendar:
        week_data = []
        for day in week:
            if day == 0:
                week_data.append(None)
            else:
                date_obj = datetime(current_year, current_month, day).date()
                day_pnl = daily_pnl.get(date_obj, Decimal('0'))

                # weekday(): Monday=0, Tuesday=1, ..., Saturday=5, Sunday=6
                weekday_num = date_obj.weekday()
                is_weekend = weekday_num in [5, 6]  # Saturday and Sunday

                # Check if date is in selected range
                is_in_range = False
                if start_date_obj and end_date_obj:
                    is_in_range = start_date_obj <= date_obj <= end_date_obj

                # Determine if this date should be highlighted
                # Priority: single date > date range
                is_selected = selected_date_obj and date_obj == selected_date_obj
                if not is_selected and is_in_range:
                    is_selected = True

                week_data.append({
                    'day': day,
                    'date': date_obj,
                    'pnl': day_pnl,
                    'has_trades': day_pnl != 0,
                    'is_today': date_obj == today,
                    'is_selected': is_selected,
                    'is_in_range': is_in_range,
                    'is_weekend': is_weekend,
                    'weekday_name': date_obj.strftime('%A'),  # For debugging
                })
        calendar_data.append(week_data)

    month_name = cal.month_name[current_month]

    context = {
        'trade_journal': trade_journal[:50],  # Show 50 most recent completed trades
        'symbols': symbols,
        'selected_symbol': symbol_filter,
        'selected_outcome': outcome_filter or 'all',
        'selected_date': date_filter,
        'selected_start_date': start_date,
        'selected_end_date': end_date,

        # Calendar data
        'calendar_data': calendar_data,
        'month_name': month_name,
        'current_month': current_month,
        'current_year': current_year,
        'prev_month': prev_month,
        'prev_year': prev_year,
        'next_month': next_month,
        'next_year': next_year,
        'today': today,

        # Summary stats
        'total_completed_trades': total_trades,
        'winning_trades': winning_trades,
        'losing_trades': losing_trades,
        'win_rate': win_rate,
        'total_pl': total_pl,
        'avg_win': avg_win,
        'avg_loss': avg_loss,

        # All trades table (keep for reference)
        'all_trades': all_trades[:100],
    }

    return render(request, 'trading/trades.html', context)


def positions_view(request):
    """View for current positions"""
    positions = Position.objects.all()
    
    # Calculate totals
    total_market_value = positions.aggregate(Sum('market_value'))['market_value__sum'] or 0
    total_unrealized_pl = positions.aggregate(Sum('unrealized_pl'))['unrealized_pl__sum'] or 0
    
    context = {
        'positions': positions,
        'total_market_value': total_market_value,
        'total_unrealized_pl': total_unrealized_pl,
    }
    
    return render(request, 'trading/positions.html', context)


def performance_reports(request):
    """Performance reports aggregated by time periods (daily, weekly, monthly, quarterly, yearly)"""
    from decimal import Decimal
    from collections import defaultdict
    from datetime import datetime, timedelta
    import calendar

    # Get all trades
    all_trades = Trade.objects.all().order_by('trade_date')

    if not all_trades:
        context = {
            'has_data': False,
        }
        return render(request, 'trading/performance_reports.html', context)

    # Build completed trades using same logic as trade journal
    completed_trades = []
    positions_by_symbol = defaultdict(list)

    for trade in all_trades:
        sym = trade.symbol

        if trade.trade_type == 'BUY':
            remaining_qty = trade.quantity
            while remaining_qty > 0 and positions_by_symbol[sym]:
                open_pos = positions_by_symbol[sym][0]
                if open_pos['type'] == 'SELL':
                    close_qty = min(remaining_qty, open_pos['remaining_qty'])
                    pl = (open_pos['trade'].price - trade.price) * close_qty
                    completed_trades.append({
                        'exit_date': trade.trade_date,
                        'entry_date': open_pos['trade'].trade_date,
                        'symbol': sym,
                        'type': 'SHORT',
                        'pl': pl,
                        'duration': trade.trade_date - open_pos['trade'].trade_date,
                    })
                    open_pos['remaining_qty'] -= close_qty
                    remaining_qty -= close_qty
                    if open_pos['remaining_qty'] == 0:
                        positions_by_symbol[sym].pop(0)
                else:
                    break
            if remaining_qty > 0:
                positions_by_symbol[sym].append({
                    'trade': trade,
                    'type': 'BUY',
                    'remaining_qty': remaining_qty
                })
        else:  # SELL
            remaining_qty = trade.quantity
            while remaining_qty > 0 and positions_by_symbol[sym]:
                open_pos = positions_by_symbol[sym][0]
                if open_pos['type'] == 'BUY':
                    close_qty = min(remaining_qty, open_pos['remaining_qty'])
                    pl = (trade.price - open_pos['trade'].price) * close_qty
                    completed_trades.append({
                        'exit_date': trade.trade_date,
                        'entry_date': open_pos['trade'].trade_date,
                        'symbol': sym,
                        'type': 'LONG',
                        'pl': pl,
                        'duration': trade.trade_date - open_pos['trade'].trade_date,
                    })
                    open_pos['remaining_qty'] -= close_qty
                    remaining_qty -= close_qty
                    if open_pos['remaining_qty'] == 0:
                        positions_by_symbol[sym].pop(0)
                else:
                    break
            if remaining_qty > 0:
                positions_by_symbol[sym].append({
                    'trade': trade,
                    'type': 'SELL',
                    'remaining_qty': remaining_qty
                })

    # Helper function to calculate period stats
    def calculate_period_stats(trades_in_period):
        if not trades_in_period:
            return {
                'total_trades': 0,
                'winning_trades': 0,
                'losing_trades': 0,
                'win_rate': 0,
                'total_pl': Decimal('0'),
                'avg_win': Decimal('0'),
                'avg_loss': Decimal('0'),
                'profit_factor': Decimal('0'),
                'largest_win': Decimal('0'),
                'largest_loss': Decimal('0'),
                'avg_duration_hours': 0,
                'top_winners': [],
                'top_losers': [],
            }

        winning_trades = [t for t in trades_in_period if t['pl'] > 0]
        losing_trades = [t for t in trades_in_period if t['pl'] < 0]

        total_wins = sum(t['pl'] for t in winning_trades)
        total_losses = sum(abs(t['pl']) for t in losing_trades)

        # Get top 5 winners and losers
        top_winners = sorted(winning_trades, key=lambda x: x['pl'], reverse=True)[:5]
        top_losers = sorted(losing_trades, key=lambda x: x['pl'])[:5]

        return {
            'total_trades': len(trades_in_period),
            'winning_trades': len(winning_trades),
            'losing_trades': len(losing_trades),
            'win_rate': (len(winning_trades) / len(trades_in_period) * 100) if trades_in_period else 0,
            'total_pl': sum(t['pl'] for t in trades_in_period),
            'avg_win': total_wins / len(winning_trades) if winning_trades else Decimal('0'),
            'avg_loss': total_losses / len(losing_trades) if losing_trades else Decimal('0'),
            'profit_factor': (total_wins / total_losses) if total_losses > 0 else Decimal('0'),
            'largest_win': max((t['pl'] for t in winning_trades), default=Decimal('0')),
            'largest_loss': min((t['pl'] for t in losing_trades), default=Decimal('0')),
            'avg_duration_hours': sum(t['duration'].total_seconds() for t in trades_in_period) / len(trades_in_period) / 3600 if trades_in_period else 0,
            'top_winners': top_winners,
            'top_losers': top_losers,
        }

    # Aggregate by Daily
    daily_reports = defaultdict(list)
    for trade in completed_trades:
        date_key = trade['exit_date'].date()
        daily_reports[date_key].append(trade)

    daily_stats = []
    for date, trades in sorted(daily_reports.items(), reverse=True)[:90]:  # Last 90 days
        stats = calculate_period_stats(trades)
        stats['period'] = date
        stats['period_label'] = date.strftime('%b %d, %Y')
        daily_stats.append(stats)

    # Aggregate by Weekly
    weekly_reports = defaultdict(list)
    for trade in completed_trades:
        # Get week number and year
        year, week, _ = trade['exit_date'].isocalendar()
        week_key = (year, week)
        weekly_reports[week_key].append(trade)

    weekly_stats = []
    for (year, week), trades in sorted(weekly_reports.items(), reverse=True)[:52]:  # Last 52 weeks
        stats = calculate_period_stats(trades)
        stats['period'] = f"{year}-W{week}"
        stats['period_label'] = f"Week {week}, {year}"
        weekly_stats.append(stats)

    # Aggregate by Monthly
    monthly_reports = defaultdict(list)
    for trade in completed_trades:
        month_key = (trade['exit_date'].year, trade['exit_date'].month)
        monthly_reports[month_key].append(trade)

    monthly_stats = []
    for (year, month), trades in sorted(monthly_reports.items(), reverse=True)[:24]:  # Last 24 months
        stats = calculate_period_stats(trades)
        stats['period'] = f"{year}-{month:02d}"
        stats['period_label'] = f"{calendar.month_name[month]} {year}"
        monthly_stats.append(stats)

    # Aggregate by Quarterly
    quarterly_reports = defaultdict(list)
    for trade in completed_trades:
        quarter = (trade['exit_date'].month - 1) // 3 + 1
        quarter_key = (trade['exit_date'].year, quarter)
        quarterly_reports[quarter_key].append(trade)

    quarterly_stats = []
    for (year, quarter), trades in sorted(quarterly_reports.items(), reverse=True)[:12]:  # Last 12 quarters
        stats = calculate_period_stats(trades)
        stats['period'] = f"{year}-Q{quarter}"
        stats['period_label'] = f"Q{quarter} {year}"
        quarterly_stats.append(stats)

    # Aggregate by Yearly
    yearly_reports = defaultdict(list)
    for trade in completed_trades:
        year_key = trade['exit_date'].year
        yearly_reports[year_key].append(trade)

    yearly_stats = []
    for year, trades in sorted(yearly_reports.items(), reverse=True)[:10]:  # Last 10 years
        stats = calculate_period_stats(trades)
        stats['period'] = str(year)
        stats['period_label'] = str(year)
        yearly_stats.append(stats)

    context = {
        'has_data': True,
        'daily_stats': daily_stats,
        'weekly_stats': weekly_stats,
        'monthly_stats': monthly_stats,
        'quarterly_stats': quarterly_stats,
        'yearly_stats': yearly_stats,
    }

    return render(request, 'trading/performance_reports.html', context)


def performance(request):
    """Enhanced performance metrics view with comprehensive analysis"""
    from decimal import Decimal
    from collections import defaultdict

    # Get all statements for equity curve
    statements = FuturesStatement.objects.all().order_by('statement_date')

    # Get all trades for analysis
    trades = Trade.objects.all().order_by('trade_date')

    # Get performance metrics
    metrics = PerformanceMetric.objects.all()[:90]  # Last 90 days
    latest_metric = metrics.first() if metrics else None

    # Calculate equity curve data
    equity_dates = [stmt.statement_date.strftime('%Y-%m-%d') for stmt in statements]
    equity_values = [float(stmt.ending_balance) for stmt in statements]

    # Calculate cumulative P&L over time
    cumulative_pl = []
    running_total = Decimal('0')
    for stmt in statements:
        running_total += stmt.total_profit_loss
        cumulative_pl.append(float(running_total))

    # Calculate P&L by symbol
    symbol_pl = defaultdict(lambda: Decimal('0'))
    symbol_trades = defaultdict(int)

    # Track positions for P&L calculation
    positions_tracker = defaultdict(lambda: {'quantity': 0, 'avg_price': Decimal('0'), 'realized_pl': Decimal('0')})

    for trade in trades:
        symbol_trades[trade.symbol] += 1

        pos = positions_tracker[trade.symbol]

        if trade.trade_type == 'BUY':
            if pos['quantity'] >= 0:  # Opening or adding to long
                pos['avg_price'] = ((pos['avg_price'] * pos['quantity']) + (trade.price * trade.quantity)) / (pos['quantity'] + trade.quantity) if (pos['quantity'] + trade.quantity) > 0 else trade.price
                pos['quantity'] += trade.quantity
            else:  # Closing short
                closed_qty = min(trade.quantity, abs(pos['quantity']))
                pnl = (pos['avg_price'] - trade.price) * closed_qty
                symbol_pl[trade.symbol] += pnl
                pos['realized_pl'] += pnl
                pos['quantity'] += trade.quantity
                if pos['quantity'] > 0:
                    pos['avg_price'] = trade.price
        else:  # SELL
            if pos['quantity'] > 0:  # Closing long
                closed_qty = min(trade.quantity, pos['quantity'])
                pnl = (trade.price - pos['avg_price']) * closed_qty
                symbol_pl[trade.symbol] += pnl
                pos['realized_pl'] += pnl
                pos['quantity'] -= trade.quantity
                if pos['quantity'] < 0:
                    pos['avg_price'] = trade.price
            else:  # Opening short
                pos['avg_price'] = ((pos['avg_price'] * abs(pos['quantity'])) + (trade.price * trade.quantity)) / (abs(pos['quantity']) + trade.quantity) if (abs(pos['quantity']) + trade.quantity) > 0 else trade.price
                pos['quantity'] -= trade.quantity

    # Sort symbols by P&L
    symbol_pl_sorted = sorted(symbol_pl.items(), key=lambda x: x[1], reverse=True)

    # Calculate daily P&L
    daily_pl = defaultdict(lambda: Decimal('0'))
    for i in range(len(statements) - 1):
        date = statements[i+1].statement_date
        pl = statements[i+1].total_profit_loss
        daily_pl[date.strftime('%Y-%m-%d')] = pl

    # Get best and worst trading days
    daily_pl_sorted = sorted(daily_pl.items(), key=lambda x: x[1], reverse=True)
    best_days = daily_pl_sorted[:10] if len(daily_pl_sorted) >= 10 else daily_pl_sorted
    worst_days = daily_pl_sorted[-10:] if len(daily_pl_sorted) >= 10 else []
    worst_days.reverse()

    # Calculate win rate trend (weekly)
    win_rate_dates = []
    win_rate_values = []
    for metric in reversed(list(metrics)):
        win_rate_dates.append(metric.date.strftime('%Y-%m-%d'))
        win_rate_values.append(float(metric.win_rate))

    # Calculate drawdown
    peak = Decimal('0')
    max_drawdown = Decimal('0')
    drawdown_data = []

    for stmt in statements:
        if stmt.ending_balance > peak:
            peak = stmt.ending_balance
        drawdown = ((peak - stmt.ending_balance) / peak * 100) if peak > 0 else Decimal('0')
        max_drawdown = max(max_drawdown, drawdown)
        drawdown_data.append(float(drawdown))

    # Calculate win/loss distribution
    winning_trades = 0
    losing_trades = 0
    total_wins = Decimal('0')
    total_losses = Decimal('0')

    for symbol, pos_data in positions_tracker.items():
        if pos_data['realized_pl'] > 0:
            winning_trades += 1
            total_wins += pos_data['realized_pl']
        elif pos_data['realized_pl'] < 0:
            losing_trades += 1
            total_losses += abs(pos_data['realized_pl'])

    # Calculate additional metrics
    total_completed_trades = winning_trades + losing_trades
    overall_win_rate = (winning_trades / total_completed_trades * 100) if total_completed_trades > 0 else 0
    avg_win = (total_wins / winning_trades) if winning_trades > 0 else Decimal('0')
    avg_loss = (total_losses / losing_trades) if losing_trades > 0 else Decimal('0')
    profit_factor = (total_wins / total_losses) if total_losses > 0 else Decimal('0')
    expectancy = avg_win - avg_loss if total_completed_trades > 0 else Decimal('0')

    # Calculate monthly returns
    monthly_returns = defaultdict(lambda: Decimal('0'))
    for stmt in statements:
        month_key = stmt.statement_date.strftime('%Y-%m')
        monthly_returns[month_key] += stmt.total_profit_loss

    monthly_returns_sorted = sorted(monthly_returns.items())

    # Serialize trades for JavaScript KPI calculations
    trades_data = []
    for trade in trades:
        trades_data.append({
            'date': trade.trade_date.strftime('%Y-%m-%d'),
            'symbol': trade.symbol,
            'type': trade.trade_type,
            'position_type': trade.position_type,
            'quantity': trade.quantity,
            'price': float(trade.price),
            'net_amount': float(trade.net_amount)
        })

    context = {
        'metrics': metrics,
        'latest_metric': latest_metric,

        # Summary statistics
        'total_trades': trades.count(),
        'winning_trades': winning_trades,
        'losing_trades': losing_trades,
        'overall_win_rate': round(overall_win_rate, 2),
        'total_wins': total_wins,
        'total_losses': total_losses,
        'avg_win': avg_win,
        'avg_loss': avg_loss,
        'profit_factor': profit_factor,
        'expectancy': expectancy,
        'max_drawdown': max_drawdown,

        # Raw data for JavaScript calculations
        'trades_data': trades_data,

        # Chart data (as JSON)
        'equity_dates': equity_dates,
        'equity_values': equity_values,
        'cumulative_pl': cumulative_pl,
        'symbol_pl_labels': [sym for sym, _ in symbol_pl_sorted[:10]],
        'symbol_pl_values': [float(pl) for _, pl in symbol_pl_sorted[:10]],
        'symbol_trade_counts': [symbol_trades[sym] for sym, _ in symbol_pl_sorted[:10]],
        'win_rate_dates': win_rate_dates,
        'win_rate_values': win_rate_values,
        'drawdown_dates': equity_dates,
        'drawdown_values': drawdown_data,
        'monthly_return_labels': [month for month, _ in monthly_returns_sorted],
        'monthly_return_values': [float(ret) for _, ret in monthly_returns_sorted],

        # Best/worst days
        'best_days': [(date, float(pl)) for date, pl in best_days],
        'worst_days': [(date, float(pl)) for date, pl in worst_days],

        # Current positions
        'positions': Position.objects.all(),
    }

    return render(request, 'trading/performance.html', context)


def schwab_setup(request):
    """View for setting up Schwab API credentials"""
    credentials = SchwabCredentials.objects.first()

    if request.method == 'POST':
        account_number = request.POST.get('account_number')
        app_key = request.POST.get('app_key')
        app_secret = request.POST.get('app_secret')

        if not all([account_number, app_key, app_secret]):
            messages.error(request, 'All fields are required')
        else:
            try:
                # Create or update credentials
                if credentials:
                    credentials.account_number = account_number
                    credentials.set_app_key(app_key)
                    credentials.set_app_secret(app_secret)
                    credentials.save()
                    messages.success(request, 'Credentials updated successfully')
                else:
                    credentials = SchwabCredentials(account_number=account_number)
                    credentials.set_app_key(app_key)
                    credentials.set_app_secret(app_secret)
                    credentials.save()
                    messages.success(request, 'Credentials saved successfully')

                # Initiate OAuth flow
                service = SchwabAPIService(credentials)
                auth_url = service.initiate_oauth_flow()

                messages.info(request, f'Please visit the authorization URL to complete OAuth setup')
                return redirect('trading:schwab_status')

            except Exception as e:
                logger.error(f"Failed to save credentials: {str(e)}")
                messages.error(request, f'Error saving credentials: {str(e)}')

    context = {
        'credentials': credentials,
    }

    return render(request, 'trading/schwab_setup.html', context)


def schwab_status(request):
    """View for displaying Schwab integration status"""
    credentials = SchwabCredentials.objects.first()

    context = {
        'credentials': credentials,
        'has_credentials': credentials is not None,
        'has_tokens': credentials.access_token_encrypted if credentials else False,
        'token_valid': credentials.is_token_valid() if credentials else False,
        'last_sync': credentials.last_sync_at if credentials else None,
    }

    return render(request, 'trading/schwab_status.html', context)


def schwab_callback(request):
    """OAuth callback handler"""
    # This is a placeholder - OAuth flow with schwab-py requires
    # manual intervention to get the authorization code
    # The user will need to manually paste the callback URL

    code = request.GET.get('code')

    if not code:
        messages.error(request, 'No authorization code provided')
        return redirect('trading:schwab_status')

    credentials = SchwabCredentials.objects.first()

    if not credentials:
        messages.error(request, 'No credentials found. Please set up your API credentials first.')
        return redirect('trading:schwab_setup')

    try:
        # This would need to be implemented with the actual OAuth token exchange
        # For now, we'll show a message
        messages.info(request, 'OAuth callback received. Token exchange needs to be completed manually.')
        return redirect('trading:schwab_status')

    except Exception as e:
        logger.error(f"OAuth callback failed: {str(e)}")
        messages.error(request, f'OAuth callback failed: {str(e)}')
        return redirect('trading:schwab_status')


@require_http_methods(["POST"])
def schwab_sync(request):
    """Trigger manual sync of Schwab data"""
    credentials = SchwabCredentials.objects.first()

    if not credentials:
        messages.error(request, 'No credentials found. Please set up your API credentials first.')
        return redirect('trading:schwab_setup')

    if not credentials.is_token_valid():
        messages.error(request, 'OAuth tokens are expired. Please re-authenticate.')
        return redirect('trading:schwab_status')

    try:
        service = SchwabAPIService(credentials)

        # Get days_back from POST data (default to 30)
        days_back = int(request.POST.get('days_back', 30))

        # Perform sync
        results = service.sync_all_data(days_back=days_back)

        if results['success']:
            messages.success(request,
                f"Sync completed successfully! "
                f"Synced {results['positions']} positions and {results['trades']} new trades."
            )
        else:
            error_msg = '; '.join(results['errors'])
            messages.warning(request, f"Sync completed with errors: {error_msg}")

        return redirect('trading:dashboard')

    except Exception as e:
        logger.error(f"Sync failed: {str(e)}")
        messages.error(request, f'Sync failed: {str(e)}')
        return redirect('trading:schwab_status')


@require_http_methods(["POST"])
def schwab_test_connection(request):
    """Test Schwab API connection"""
    credentials = SchwabCredentials.objects.first()

    if not credentials:
        return JsonResponse({
            'success': False,
            'message': 'No credentials found'
        })

    try:
        service = SchwabAPIService(credentials)

        if service.authenticate():
            return JsonResponse({
                'success': True,
                'message': 'Connection successful',
                'token_valid': credentials.is_token_valid()
            })
        else:
            return JsonResponse({
                'success': False,
                'message': 'Authentication failed - OAuth required'
            })

    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': str(e)
        })


@require_http_methods(["POST"])
def schwab_delete_credentials(request):
    """Delete Schwab credentials"""
    credentials = SchwabCredentials.objects.first()

    if credentials:
        credentials.delete()
        messages.success(request, 'Credentials deleted successfully')
    else:
        messages.info(request, 'No credentials found')

    return redirect('trading:schwab_setup')
