from django.urls import path
from . import views

app_name = 'trading'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('statements/', views.statements, name='statements'),
    path('trades/', views.trades, name='trades'),
    path('positions/', views.positions_view, name='positions'),
    path('performance/', views.performance, name='performance'),
    path('reports/', views.performance_reports, name='performance_reports'),

    # Schwab API integration endpoints
    path('schwab/setup/', views.schwab_setup, name='schwab_setup'),
    path('schwab/status/', views.schwab_status, name='schwab_status'),
    path('schwab/callback/', views.schwab_callback, name='schwab_callback'),
    path('schwab/sync/', views.schwab_sync, name='schwab_sync'),
    path('schwab/test/', views.schwab_test_connection, name='schwab_test'),
    path('schwab/delete/', views.schwab_delete_credentials, name='schwab_delete'),
]
