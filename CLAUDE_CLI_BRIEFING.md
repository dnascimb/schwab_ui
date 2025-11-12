# Claude CLI Agent Briefing - Schwab Futures Dashboard

## 🎯 Project Overview

You are working on a Django web application that displays financial information from Charles Schwab futures trading statements and performance data. This is a fully functional dashboard with **7 main pages**, complete data models, professional UI, **advanced FIFO position tracking**, **comprehensive performance reports**, and **Schwab API integration**.

## 📁 Project Structure

```
schwab_dashboard/                    # Django project root
├── manage.py                        # Django CLI entry point
├── db.sqlite3                       # SQLite database (with sample data)
├── requirements.txt                 # Dependencies: Django>=5.2.0
│
├── schwab_dashboard/                # Project configuration
│   ├── settings.py                  # Django settings (trading app in INSTALLED_APPS)
│   ├── urls.py                      # Main URL config (includes trading.urls)
│   └── wsgi.py                      # WSGI configuration
│
└── trading/                         # Main application
    ├── models.py                    # 4 data models (see below)
    ├── views.py                     # 5 view functions (see below)
    ├── urls.py                      # App URL routing
    ├── admin.py                     # Admin panel configuration
    │
    ├── templates/trading/           # HTML templates
    │   ├── base.html               # Base template with nav & CSS
    │   ├── dashboard.html          # Main dashboard
    │   ├── statements.html         # Statements list
    │   ├── trades.html             # Trade journal with FIFO tracking
    │   ├── positions.html          # Current positions
    │   ├── performance.html        # Performance metrics with Chart.js
    │   ├── performance_reports.html # Daily/Weekly/Monthly/Quarterly/Yearly reports
    │   └── schwab_*.html           # Schwab API integration pages
    │
    ├── management/commands/
    │   └── populate_sample_data.py # Generate sample data
    │
    └── migrations/
        └── 0001_initial.py         # Database schema
```

## 🗄️ Data Models (trading/models.py)

### 1. FuturesStatement
Stores account statement snapshots over time.

**Fields:**
- `statement_date` (DateField) - Statement date
- `account_number` (CharField, max_length=50)
- `beginning_balance` (DecimalField, 12,2)
- `ending_balance` (DecimalField, 12,2)
- `net_liquidating_value` (DecimalField, 12,2)
- `cash_balance` (DecimalField, 12,2)
- `open_trade_equity` (DecimalField, 12,2, default=0)
- `total_profit_loss` (DecimalField, 12,2, default=0)
- `created_at` (DateTimeField, auto_now_add=True)

**Meta:**
- Ordered by `-statement_date`
- Unique together: `statement_date`, `account_number`

### 2. Trade
Individual buy/sell transactions.

**Fields:**
- `trade_date` (DateTimeField)
- `account_number` (CharField, max_length=50)
- `symbol` (CharField, max_length=20) - e.g., "ES", "NQ"
- `description` (CharField, max_length=200)
- `trade_type` (CharField, choices: BUY/SELL)
- `position_type` (CharField, choices: LONG/SHORT)
- `quantity` (IntegerField)
- `price` (DecimalField, 10,2)
- `commission` (DecimalField, 8,2, default=0)
- `fees` (DecimalField, 8,2, default=0)
- `net_amount` (DecimalField, 12,2)
- `created_at` (DateTimeField, auto_now_add=True)

**Meta:**
- Ordered by `-trade_date`

### 3. Position
Current open positions.

**Fields:**
- `account_number` (CharField, max_length=50)
- `symbol` (CharField, max_length=20)
- `description` (CharField, max_length=200)
- `quantity` (IntegerField)
- `average_price` (DecimalField, 10,2)
- `current_price` (DecimalField, 10,2)
- `market_value` (DecimalField, 12,2)
- `unrealized_pl` (DecimalField, 12,2)
- `unrealized_pl_percent` (DecimalField, 6,2)
- `updated_at` (DateTimeField, auto_now=True)

**Meta:**
- Ordered by `symbol`
- Unique together: `account_number`, `symbol`

### 4. PerformanceMetric
Calculated performance statistics over time.

**Fields:**
- `date` (DateField)
- `account_number` (CharField, max_length=50)
- `total_trades` (IntegerField, default=0)
- `winning_trades` (IntegerField, default=0)
- `losing_trades` (IntegerField, default=0)
- `win_rate` (DecimalField, 5,2, default=0) - Percentage
- `total_profit` (DecimalField, 12,2, default=0)
- `total_loss` (DecimalField, 12,2, default=0)
- `net_profit_loss` (DecimalField, 12,2, default=0)
- `average_win` (DecimalField, 12,2, default=0)
- `average_loss` (DecimalField, 12,2, default=0)
- `profit_factor` (DecimalField, 6,2, default=0) - Total profit / Total loss
- `largest_win` (DecimalField, 12,2, default=0)
- `largest_loss` (DecimalField, 12,2, default=0)
- `created_at` (DateTimeField, auto_now_add=True)

**Meta:**
- Ordered by `-date`
- Unique together: `date`, `account_number`

## 🎨 Views & URLs (trading/views.py)

### 1. dashboard(request) - URL: `/`
Main overview page showing:
- Latest statement (ending balance, net liquidating value, etc.)
- Latest performance metrics (win rate, net P&L, etc.)
- Current positions summary
- Last 10 trades

**Context variables:**
- `latest_statement` - Most recent FuturesStatement
- `positions` - All Position objects
- `recent_trades` - Last 30 days of trades (limited to 10)
- `latest_performance` - Most recent PerformanceMetric
- `total_positions` - Count of positions
- `total_unrealized_pl` - Sum of unrealized P&L

### 2. statements(request) - URL: `/statements/`
Lists all historical statements.

**Context variables:**
- `statements` - All FuturesStatement objects (ordered by date desc)

### 3. trades(request) - URL: `/trades/` ⭐ **TRADE JOURNAL**
**Advanced trade journal with FIFO position tracking.** Pairs entry/exit trades to show completed round-trip positions.

**FIFO Logic (Lines 56-221):**
- Tracks open positions per symbol in a queue (FIFO - First In, First Out)
- Handles LONG positions (BUY to open, SELL to close)
- Handles SHORT positions (SELL to open, BUY to close)
- Supports partial fills (trade can close multiple positions or only part of one)
- Maintains running average price for open positions
- Only shows completed (closed) trades in the journal

**Context variables:**
- `trade_journal` - List of completed round-trip trades with calculated metrics:
  - `entry_trade`, `exit_trade` - Original Trade objects
  - `symbol`, `type` (LONG/SHORT), `quantity`
  - `entry_price`, `exit_price`, `entry_date`, `exit_date`
  - `duration` - timedelta object
  - `duration_hours` - Float hours
  - `pl` - Profit/Loss in dollars (Decimal)
  - `pl_percent` - P&L percentage (Decimal)
  - `outcome` - 'WIN', 'LOSS', or 'BREAKEVEN'
  - `pl_per_contract` - P&L divided by quantity
  - `points_captured` - Price movement (Decimal)
- `symbols` - Distinct symbols for filtering
- `outcomes` - ['WIN', 'LOSS', 'BREAKEVEN'] for filtering
- `all_trades` - Raw trades for collapsible table
- Performance summary stats (total_trades, winners, losers, win_rate, etc.)

**Query params:**
- `?symbol=ES` - Filter by symbol
- `?outcome=WIN` - Filter by outcome

**UI Features:**
- Performance summary dashboard at top
- Symbol and outcome filters
- Detailed trade cards with color-coded borders (green=win, red=loss)
- Entry/Exit details with visual icons
- Duration and timing analysis
- Risk metrics (P&L per contract, points captured)
- Price movement visualization with gradient bar
- Collapsible raw trades table

### 4. positions_view(request) - URL: `/positions/`
Displays current open positions.

**Context variables:**
- `positions` - All Position objects
- `total_market_value` - Sum of market values
- `total_unrealized_pl` - Sum of unrealized P&L

### 5. performance(request) - URL: `/performance/` ⭐ **CHART.JS INTEGRATION**
Shows performance metrics with **interactive Chart.js visualizations and dynamic KPI filtering**.

**Features:**
- Chart.js 4.4.0 for line charts
- Global time range filters (1D, 1W, 1M, 1Y, ALL)
- Custom date range picker
- JavaScript-based KPI recalculation on filter change
- Color-coded performance indicators

**Context variables:**
- `metrics` - Last 30 PerformanceMetric records
- `metrics_json` - JSON serialized for Chart.js
- `trades_data` - JSON serialized trades for KPI calculations

**JavaScript Functions:**
- `calculateKPIs(startDate, endDate)` - Recalculates metrics from trades
- `updateKPIs(kpis, rangeLabel)` - Updates DOM with new KPI values

### 6. performance_reports(request) - URL: `/reports/` ⭐ **COMPREHENSIVE REPORTS**
**Daily, weekly, monthly, quarterly, and yearly performance reports with top winners/losers.**

**Implementation (Lines 241-433):**
- Aggregates trades by time period using FIFO tracking
- Daily: Groups by `exit_date.date()`
- Weekly: Uses `exit_date.isocalendar()` for ISO week numbers
- Monthly: Groups by `(year, month)` tuple
- Quarterly: Calculates quarter as `(month - 1) // 3 + 1`
- Yearly: Groups by `exit_date.year`

**Helper function:** `calculate_period_stats(trades_in_period)` (Lines 319-362)
Calculates comprehensive statistics for any list of trades:
- Total trades, winning/losing counts, win rate
- Total P&L, average win/loss, profit factor
- Largest win/loss, average duration
- **Top 5 winners** - Sorted by highest P&L
- **Top 5 losers** - Sorted by lowest P&L

**Context variables for each period:**
- `daily_stats`, `weekly_stats`, `monthly_stats`, `quarterly_stats`, `yearly_stats`
- Each stat dict contains:
  - `period_label` - Human-readable period name
  - All metrics from calculate_period_stats()
  - `top_winners` - List of trade dicts (max 5)
  - `top_losers` - List of trade dicts (max 5)

**UI Features:**
- Tabbed interface (Daily/Weekly/Monthly/Quarterly/Yearly)
- Card-based layout for each period
- Color-coded borders (green=profit, red=loss, gray=neutral)
- Metrics grid showing win rate, profit factor, avg win/loss, etc.
- Two-column layout for top winners (green) and top losers (red)
- Each top trade shows: symbol, entry/exit timestamps, P&L, trade type
- JavaScript tab switching (no page reload)

### 7. Schwab API Integration - URLs: `/schwab/*`
OAuth integration with Charles Schwab API for automated data syncing.

**Endpoints:**
- `schwab_setup(request)` - URL: `/schwab/setup/` - Initial setup page
- `schwab_status(request)` - URL: `/schwab/status/` - Connection status
- `schwab_callback(request)` - URL: `/schwab/callback/` - OAuth callback
- `schwab_sync(request)` - URL: `/schwab/sync/` - Trigger data sync
- `schwab_test_connection(request)` - URL: `/schwab/test/` - Test API connection
- `schwab_delete_credentials(request)` - URL: `/schwab/delete/` - Remove stored credentials

## 🎨 Frontend (templates/trading/base.html)

### CSS Architecture
All CSS is embedded in `base.html` within `<style>` tags. No external CSS files.

**Key CSS Classes:**
- `.header` - Black header bar with title
- `.nav` - Dark blue navigation bar
- `.container` - Main content container (max-width: 1400px)
- `.card` - White cards with shadow for content sections
- `.stats-grid` - Grid layout for stat cards (auto-fit, min 250px)
- `.stat-card` - Individual metric cards
- `.stat-value` - Large numbers in stat cards
- `.positive` - Green color (#27ae60) for profits
- `.negative` - Red color (#e74c3c) for losses
- `.badge` - Small colored labels for trade types
- `.badge-buy` / `.badge-sell` - Buy/sell badges
- `.badge-long` / `.badge-short` - Long/short badges
- `.empty-state` - Centered message for no data

**Color Scheme:**
- Background: #f5f5f5 (light gray)
- Cards: white
- Headers: #34495e (dark gray)
- Nav: #2c3e50 (darker gray)
- Active nav: #3498db (blue)
- Profits: #27ae60 (green)
- Losses: #e74c3c (red)

### Template Structure
All pages extend `base.html` and override the `content` block.

**Base template includes:**
- Navigation bar with 5 links (auto-highlights active page)
- Responsive CSS
- Clean, professional styling
- No JavaScript dependencies

## 💾 Sample Data

The database includes realistic sample data:
- **30 statements** - Last 30 days
- **50 trades** - Across symbols: ES, NQ, CL, GC, ZN
- **3 positions** - ES (2), NQ (1), CL (3)
- **30 performance records** - Daily metrics

**To regenerate sample data:**
```bash
python manage.py populate_sample_data
```

## 🔧 Admin Interface (trading/admin.py)

All models are registered with customized admin:
- List displays with relevant fields
- List filters for dates, symbols, types
- Search functionality
- Proper ordering

**Access:** http://127.0.0.1:8000/admin/
(Need to create superuser first: `python manage.py createsuperuser`)

## 🚀 Common Development Tasks

### Run Development Server
```bash
cd schwab_dashboard
python manage.py runserver
```

### Make Migrations After Model Changes
```bash
python manage.py makemigrations
python manage.py migrate
```

### Access Django Shell
```bash
python manage.py shell
```

### Create Superuser
```bash
python manage.py createsuperuser
```

### Run Tests
```bash
python manage.py test
```

## 🔑 Critical Implementation Details

### FIFO Position Tracking Algorithm
The trade journal uses a sophisticated FIFO (First In, First Out) algorithm to pair entry and exit trades. This is **essential** for accurate P&L calculations.

**How it works:**
1. Maintains a dictionary of open positions per symbol: `positions_by_symbol[symbol] = [list of open positions]`
2. Each open position tracks: original trade, type (LONG/SHORT), remaining quantity
3. When a closing trade occurs:
   - Pop positions from the front of the queue (FIFO)
   - Calculate P&L based on entry/exit prices
   - Handle partial closes (trade might close multiple positions or only part of one)
   - Update remaining quantity or remove fully closed positions

**LONG Position Example:**
```python
BUY 2 ES @ 4500  → Opens LONG position
SELL 1 ES @ 4520 → Closes 1 contract, +$20 realized
SELL 1 ES @ 4510 → Closes remaining 1 contract, +$10 realized
```

**SHORT Position Example:**
```python
SELL 2 NQ @ 15000  → Opens SHORT position
BUY 1 NQ @ 14980   → Closes 1 contract, +$20 realized
BUY 1 NQ @ 15010   → Closes remaining 1 contract, -$10 realized
```

**P&L Calculations:**
- LONG: `(exit_price - entry_price) × quantity`
- SHORT: `(entry_price - exit_price) × quantity`
- Percentage: `(P&L / (entry_price × quantity)) × 100`

**Important:** Django templates don't have a `multiply` filter. All calculations must be done in the view, not the template.

### Chart.js Integration
Performance page uses Chart.js 4.4.0 loaded from CDN:
```html
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
```

**Key patterns:**
- Serialize Python data to JSON using `json.dumps()` in view
- Parse in template with `{{ data|safe }}`
- Use `new Chart(ctx, config)` to create charts
- Responsive with `maintainAspectRatio: false`

### Time Period Aggregation
Used in performance_reports view for grouping trades:

```python
# Weekly (ISO calendar)
year, week, _ = trade.exit_date.isocalendar()
period_key = (year, week)

# Quarterly
quarter = (trade.exit_date.month - 1) // 3 + 1
period_key = (trade.exit_date.year, quarter)

# Monthly
period_key = (trade.exit_date.year, trade.exit_date.month)
```

### Top Winners/Losers Sorting
```python
# Top 5 winners - highest P&L first
top_winners = sorted(winning_trades, key=lambda x: x['pl'], reverse=True)[:5]

# Top 5 losers - lowest P&L first (most negative)
top_losers = sorted(losing_trades, key=lambda x: x['pl'])[:5]
```

## 🎯 Common Enhancement Areas

### 1. CSV Import
Add ability to import Schwab CSV exports.
- Create a new view/form for file upload
- Parse CSV and create Trade/Statement objects
- Handle date/decimal parsing

### 2. Charts & Visualizations
Add interactive charts using Chart.js or Plotly.
- Account balance over time
- Win rate trends
- P&L by symbol
- Daily/weekly/monthly aggregations

### 3. Filtering & Search
Enhance filtering capabilities:
- Date range filters on all pages
- Multi-symbol filtering
- Trade type filtering (buy/sell, long/short)
- Search by description

### 4. Export Functionality
Add export to Excel/PDF:
- Use openpyxl for Excel
- Use ReportLab or WeasyPrint for PDF
- Add export buttons to each page

### 5. Real-time Updates
Add WebSocket support for live price updates:
- Use Django Channels
- Update Position.current_price in real-time
- Recalculate unrealized P&L

### 6. Multi-Account Support
Add support for multiple accounts:
- Account selector in navigation
- Filter all views by selected account
- Account comparison views

### 7. Authentication
Add user authentication:
- Use Django's built-in auth
- Login/logout views
- User-specific accounts
- Permission-based access

### 8. API Endpoints
Create REST API using Django REST Framework:
- Endpoints for all models
- JSON responses
- Authentication/permissions
- API documentation

## 🔍 Code Conventions

### Current Patterns
- **Views:** Function-based views (not class-based)
- **Templates:** Django template language with template inheritance
- **URL naming:** Using `app_name = 'trading'` with named URLs
- **Styling:** All CSS in base template (inline styles)
- **Database:** SQLite (easily switchable to PostgreSQL)
- **Decimal fields:** For all monetary values (no floats)
- **Ordering:** Most recent first for time-based data

### Best Practices to Maintain
- Use `DecimalField` for money (never FloatField)
- Always use timezone-aware datetimes
- Keep views simple, move complex logic to model methods
- Use Django's ORM aggregation functions (Sum, Avg, etc.)
- Maintain template inheritance hierarchy
- Keep CSS organized in base template

## 🐛 Known Limitations

1. **No pagination** - Views limit results (last 100 trades, etc.)
2. **No caching** - All queries hit database
3. **SQLite** - Not ideal for production (switch to PostgreSQL)
4. **No user auth** - Single user assumed (single-user application)
5. **Static prices** - Position prices don't update automatically
6. **No data validation** - Minimal input validation on models
7. **No tests** - Test suite not implemented
8. **Open positions tracking** - Trade journal only shows completed (closed) trades, not currently open positions

## ⚠️ Common Gotchas & Troubleshooting

### Django Template Filters
**Problem:** `TemplateSyntaxError: Invalid filter: 'multiply'`
**Cause:** Django templates don't have a built-in `multiply` filter
**Solution:** Perform all calculations in the view, pass results to template

**Example:**
```python
# ❌ DON'T - This will error
{{ trade.price|multiply:trade.quantity }}

# ✅ DO - Calculate in view
# In views.py:
'total_value': trade.price * trade.quantity

# In template:
{{ trade.total_value }}
```

### FIFO Algorithm Modifications
If modifying the FIFO algorithm in `trades()` view:
1. Remember to handle both LONG and SHORT positions
2. Test with partial fills (closing half a position)
3. Test with multiple positions of the same symbol
4. Ensure `remaining_qty` is properly tracked in the loop
5. Use Decimal for all price/P&L calculations, never float

### JSON Serialization for JavaScript
When passing data to Chart.js or other JavaScript:
```python
# In views.py
import json
from decimal import Decimal

# Custom encoder for Decimal
class DecimalEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        return super().default(obj)

data_json = json.dumps(data, cls=DecimalEncoder)

# In template
const data = {{ data_json|safe }};
```

### Performance Reports - Period Calculations
**Weekly:** Must use `isocalendar()` for correct ISO week numbers
```python
year, week, _ = date.isocalendar()
# Week can be 1-53, year might differ from date.year for early January dates
```

**Quarterly:** Formula is `(month - 1) // 3 + 1`
```python
# January (1) → (0) // 3 + 1 = 1 (Q1)
# April (4) → (3) // 3 + 1 = 2 (Q2)
# October (10) → (9) // 3 + 1 = 4 (Q4)
```

### Tab Switching JavaScript
If adding new tabs to performance_reports.html:
1. Add button with `onclick="showTab('tab-name')"`
2. Add content div with `id="content-tab-name"` and `class="tab-content"`
3. Tab will be hidden by default (CSS: `.tab-content { display: none; }`)
4. First tab shown by default via inline style

### Replace_all vs Regular Edit
When editing templates with repeated patterns:
- Use `replace_all=True` when renaming variables across entire file
- Use regular edit (unique string) for single occurrence changes
- **Danger:** `replace_all` will change EVERY instance, can break unintended code

## 📝 Testing Notes

### Manual Testing Checklist
- [ ] All 5 pages load without errors
- [ ] Navigation highlights active page
- [ ] Data displays correctly formatted
- [ ] Colors (green/red) show for positive/negative values
- [ ] Empty states show when no data
- [ ] Admin interface accessible
- [ ] Can add/edit/delete records via admin
- [ ] Sample data command works

### Database Access
```python
# Django shell quick reference
from trading.models import *
from decimal import Decimal
from django.utils import timezone

# Query examples
FuturesStatement.objects.first()
Trade.objects.filter(symbol='ES').count()
Position.objects.all()
PerformanceMetric.objects.latest('date')

# Create example
Trade.objects.create(
    trade_date=timezone.now(),
    account_number='XXXX1234',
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
```

## 🚨 Important Reminders

1. **Decimal vs Float:** Always use Decimal for money. Import: `from decimal import Decimal`
2. **Timezone awareness:** Use `timezone.now()` not `datetime.now()`
3. **Migrations:** Always run makemigrations + migrate after model changes
4. **CSS location:** All styling in `templates/trading/base.html`
5. **URL reversing:** Use `{% url 'trading:dashboard' %}` in templates
6. **Static files:** Currently none used (all inline CSS)
7. **Sample data:** Account number in sample data is "XXXX1234"

## 🎯 Current State

**Status:** ✅ Fully functional with advanced features
**Version:** Django 5.2.8
**Database:** SQLite with sample data
**Pages:** 7 (Dashboard, Statements, Trades, Positions, Performance, Reports, Schwab Sync)
**Models:** 4 (all migrated)
**Admin:** Configured
**Tests:** None implemented
**API:** Schwab OAuth integration implemented
**Auth:** None implemented (single-user application)
**JavaScript Libraries:** Chart.js 4.4.0 (CDN)

**Recent Enhancements:**
- ✅ FIFO position tracking for accurate P&L
- ✅ Trade journal with detailed cards
- ✅ Performance reports (Daily/Weekly/Monthly/Quarterly/Yearly)
- ✅ Top 5 winners/losers per period
- ✅ Interactive Chart.js visualizations
- ✅ Dynamic KPI filtering with date ranges
- ✅ Schwab API integration

**Navigation Bar Links (base.html line 205-211):**
```html
<li><a href="{% url 'trading:dashboard' %}">Dashboard</a></li>
<li><a href="{% url 'trading:statements' %}">Statements</a></li>
<li><a href="{% url 'trading:trades' %}">Trades</a></li>
<li><a href="{% url 'trading:positions' %}">Positions</a></li>
<li><a href="{% url 'trading:performance' %}">Performance</a></li>
<li><a href="{% url 'trading:performance_reports' %}">Reports</a></li>
<li><a href="{% url 'trading:schwab_status' %}">Schwab Sync</a></li>
```

## 📞 Quick Command Reference

```bash
# Navigate to project
cd schwab_dashboard

# Run server
python manage.py runserver

# Shell
python manage.py shell

# Migrations
python manage.py makemigrations
python manage.py migrate

# Admin user
python manage.py createsuperuser

# Sample data
python manage.py populate_sample_data

# Check for issues
python manage.py check

# Different port
python manage.py runserver 8001
```

## 🎓 Django Resources

- Settings file: `schwab_dashboard/settings.py`
- URL config: `schwab_dashboard/urls.py` → `trading/urls.py`
- Models: `trading/models.py`
- Views: `trading/views.py`
- Templates: `trading/templates/trading/`
- Admin: `trading/admin.py`

---

**You are now ready to work on this codebase!** All models are set up, sample data is loaded, and the application is fully functional. Start by running the server and exploring the interface, then dive into adding your enhancements.
