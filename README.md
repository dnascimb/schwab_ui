# Charles Schwab Futures Trading Dashboard

A Django web application for tracking and analyzing futures trading performance from Charles Schwab statements.

## Features

- **Dashboard Overview**: View account balance, net liquidating value, cash balance, and key metrics at a glance
- **Interactive Calendar**:
  - Month-by-month navigation with Sunday-Saturday layout
  - Daily P&L display on calendar days with color-coded profits/losses
  - Click any date to filter trades for that specific day
  - Click weekends to filter by week
  - Custom date range selection
  - Highlights selected dates and date ranges
- **Trade Journal with Charts**:
  - Complete trade history with FIFO position matching
  - TradingView-style candlestick charts for each trade (5-minute intraday data)
  - Entry/exit markers with P&L calculations on charts
  - Full-screen chart viewing
  - Filter by outcome (all trades, winners only, losers only)
  - Accurate ES futures P&L calculations ($50 per point, quarter-point increments)
  - Trade-specific metrics: direction, quantity, entry/exit prices, points captured, hold duration
- **Performance Summary**:
  - Completed trades count
  - Win rate with W/L breakdown
  - Total P&L
  - Average win and average loss statistics
- **Statements**: Track historical account statements with beginning/ending balances and P&L
- **Positions**: Monitor current open positions with unrealized P&L

## Models

### FuturesStatement
Stores account statement data including:
- Statement date
- Account number
- Beginning/ending balances
- Net liquidating value
- Cash balance
- Open trade equity
- Total profit/loss

### Trade
Individual trade records with:
- Trade date and time
- Symbol and description
- Trade type (Buy/Sell)
- Position type (Long/Short)
- Quantity and price
- Commissions and fees
- Net amount

### Position
Current open positions showing:
- Symbol and quantity
- Average and current prices
- Market value
- Unrealized P&L (dollar and percentage)

### PerformanceMetric
Performance analytics including:
- Total trades and win rate
- Winning/losing trade counts
- Total profit/loss
- Average win/loss amounts
- Profit factor
- Largest win/loss

## Installation

1. **Install Dependencies**
```bash
pip install django yfinance
```

2. **Navigate to Project Directory**
```bash
cd schwab_dashboard
```

3. **Run Migrations**
```bash
python manage.py migrate
```

4. **Create Superuser (Optional)**
```bash
python manage.py createsuperuser
```

5. **Generate Sample ES Trading Data (Optional)**
```bash
# Generate realistic ES day trades based on actual market data
python manage.py populate_realistic_es_trades --days 20

# Or use the simpler sample data generator
python manage.py populate_sample_data
```

## Running the Application

Start the development server:
```bash
python manage.py runserver
```

Visit http://127.0.0.1:8000/ in your browser to access the dashboard.

## Admin Interface

Access the Django admin interface at http://127.0.0.1:8000/admin/ to:
- Add/edit/delete statements, trades, positions, and performance metrics
- Import data manually
- View and manage all records

## Navigation

The dashboard includes five main sections:

1. **Dashboard**: Quick overview with latest statements, positions, and recent trades
2. **Statements**: Historical account statements
3. **Trades**: Complete trade history
4. **Positions**: Current open positions
5. **Performance**: Trading performance metrics over time

## Data Import

Currently, data can be imported through:
1. Django admin interface (manual entry)
2. Django shell (programmatic import)
3. Custom management commands

### Example: Import via Django Shell

```python
python manage.py shell

from trading.models import FuturesStatement, Trade
from datetime import date
from decimal import Decimal

# Create a statement
FuturesStatement.objects.create(
    statement_date=date.today(),
    account_number='XXXX1234',
    beginning_balance=Decimal('50000.00'),
    ending_balance=Decimal('51500.00'),
    net_liquidating_value=Decimal('51600.00'),
    cash_balance=Decimal('36000.00'),
    open_trade_equity=Decimal('100.00'),
    total_profit_loss=Decimal('1500.00')
)
```

## Future Enhancements

Potential features to add:
- CSV import functionality for Charles Schwab exports
- PDF statement parsing
- Interactive charts and graphs (using Chart.js or Plotly)
- Trade analysis and strategy backtesting
- Email alerts for position changes
- API integration with Charles Schwab (when available)
- Export reports to PDF/Excel
- Multi-account support
- Advanced filtering and search

## Project Structure

```
schwab_dashboard/
├── schwab_dashboard/          # Project settings
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
├── trading/                   # Main application
│   ├── models.py             # Data models
│   ├── views.py              # View logic
│   ├── urls.py               # URL routing
│   ├── admin.py              # Admin configuration
│   ├── templates/            # HTML templates
│   │   └── trading/
│   │       ├── base.html
│   │       ├── dashboard.html
│   │       ├── statements.html
│   │       ├── trades.html   # Interactive calendar & charts
│   │       ├── positions.html
│   │       └── performance.html
│   ├── utils/                # Utility functions
│   │   └── price_data.py     # Chart data fetching & processing
│   └── management/
│       └── commands/
│           ├── populate_sample_data.py
│           ├── populate_es_daytrades.py
│           └── populate_realistic_es_trades.py
├── check_trades.py           # Trade data verification script
├── verify_daily_pnl.py       # P&L calculation verification
└── manage.py
```

## Database

The application uses SQLite by default. For production use, consider PostgreSQL or MySQL.

## Technology Stack

- **Backend**: Django 5.2.8
- **Database**: SQLite (default)
- **Frontend**: HTML5, CSS3, JavaScript
- **Charting**: TradingView Lightweight Charts v4.1.0
- **Market Data**: yfinance (Yahoo Finance API)
- **Python**: 3.8+

## Notes

- This is a sample/demo application with mock data
- For production use, implement proper authentication and security measures
- Add environment variables for sensitive settings
- Configure proper database backups
- Implement rate limiting and input validation
- Add comprehensive error handling

## License

This is a demonstration project. Use and modify as needed for your requirements.
