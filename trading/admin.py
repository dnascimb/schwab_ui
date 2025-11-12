from django.contrib import admin
from .models import FuturesStatement, Trade, Position, PerformanceMetric, SchwabCredentials


@admin.register(FuturesStatement)
class FuturesStatementAdmin(admin.ModelAdmin):
    list_display = ('statement_date', 'account_number', 'ending_balance', 'net_liquidating_value', 'total_profit_loss')
    list_filter = ('statement_date', 'account_number')
    search_fields = ('account_number',)
    ordering = ('-statement_date',)


@admin.register(Trade)
class TradeAdmin(admin.ModelAdmin):
    list_display = ('trade_date', 'symbol', 'trade_type', 'position_type', 'quantity', 'price', 'net_amount')
    list_filter = ('trade_type', 'position_type', 'symbol', 'trade_date')
    search_fields = ('symbol', 'description', 'account_number')
    ordering = ('-trade_date',)


@admin.register(Position)
class PositionAdmin(admin.ModelAdmin):
    list_display = ('symbol', 'quantity', 'average_price', 'current_price', 'unrealized_pl', 'unrealized_pl_percent', 'updated_at')
    list_filter = ('symbol', 'account_number')
    search_fields = ('symbol', 'description', 'account_number')
    ordering = ('symbol',)


@admin.register(PerformanceMetric)
class PerformanceMetricAdmin(admin.ModelAdmin):
    list_display = ('date', 'account_number', 'total_trades', 'win_rate', 'net_profit_loss', 'profit_factor')
    list_filter = ('date', 'account_number')
    search_fields = ('account_number',)
    ordering = ('-date',)


@admin.register(SchwabCredentials)
class SchwabCredentialsAdmin(admin.ModelAdmin):
    list_display = ('account_number', 'is_active', 'token_expires_at', 'last_sync_at', 'created_at')
    list_filter = ('is_active', 'created_at')
    search_fields = ('account_number',)
    ordering = ('-created_at',)
    readonly_fields = ('created_at', 'updated_at', 'last_sync_at', 'token_expires_at')

    def get_fieldsets(self, request, obj=None):
        """Custom fieldsets to hide sensitive encrypted fields"""
        return (
            ('Account Information', {
                'fields': ('account_number', 'is_active')
            }),
            ('OAuth Status', {
                'fields': ('token_expires_at', 'last_sync_at')
            }),
            ('Timestamps', {
                'fields': ('created_at', 'updated_at')
            }),
        )
