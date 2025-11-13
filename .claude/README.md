# Claude Code Context

## Quick Start
This is a Django futures trading dashboard with advanced features.

**Read this first:** `/Users/danielnascimbeni/workspace/schwab_dashboard/CLAUDE_CLI_BRIEFING.md`

## TL;DR
- **Framework:** Django 5.2.8
- **Database:** SQLite (db.sqlite3) with sample data
- **Pages:** 7 (Dashboard, Statements, Trades, Positions, Performance, Reports, Schwab Sync)
- **Key Feature:** FIFO position tracking for accurate P&L calculations

## Running the Project
```bash
cd /Users/danielnascimbeni/workspace/schwab_dashboard
python manage.py runserver
# Visit: http://127.0.0.1:8000/
```

## Most Important Files
- `trading/views.py` - All view logic (lines 56-221: FIFO algorithm, 241-433: reports)
- `trading/models.py` - 4 data models (FuturesStatement, Trade, Position, PerformanceMetric)
- `trading/templates/trading/base.html` - CSS and navigation
- `trading/templates/trading/trades.html` - Trade journal with FIFO tracking
- `trading/templates/trading/performance_reports.html` - Daily/Weekly/Monthly/Quarterly/Yearly reports
- `trading/templates/trading/performance.html` - Chart.js visualizations with KPI filtering

## Critical Implementation Details
1. **FIFO Tracking:** `trades()` view pairs entry/exit trades using FIFO queue
2. **No `multiply` filter:** Django templates lack this - do calculations in views
3. **Decimal precision:** Always use Decimal for money, never float
4. **Time periods:** Weekly uses `isocalendar()`, Quarterly uses `(month-1)//3+1`
5. **Chart.js:** Version 4.4.0 loaded from CDN
6. **Top trades:** Sorted winners (highest P&L) and losers (lowest P&L)

## When Making Changes
- Run server: `python manage.py runserver`
- Make migrations: `python manage.py makemigrations && python manage.py migrate`
- Access admin: http://127.0.0.1:8000/admin/
- Sample data: `python manage.py populate_sample_data`

## Recent Work Completed
✅ Trade journal with detailed cards and FIFO pairing
✅ Performance reports (Daily/Weekly/Monthly/Quarterly/Yearly)
✅ Top 5 winners/losers per period
✅ Chart.js integration with dynamic KPI filtering
✅ Schwab API OAuth integration

---
**For complete documentation, read:** `CLAUDE_CLI_BRIEFING.md` in project root
