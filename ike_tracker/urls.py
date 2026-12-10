
import os
from django.contrib import admin
from django.urls import path, include
from django.contrib.auth import views as auth_views
from django.views.generic import RedirectView
from allauth.account.views import LoginView as AllauthLoginView
from core import views

# Zmieniony URL admina dla bezpieczeństwa - z możliwością nadpisania zmienną środowiskową w produkcji
ADMIN_URL = os.environ.get('DJANGO_ADMIN_URL', 'management-portal-secure/')
if ADMIN_URL and not ADMIN_URL.endswith('/'):
    ADMIN_URL += '/'

urlpatterns = [
    # --- PANEL ADMINA ---
    path(ADMIN_URL, admin.site.urls),

    # --- AUTORYZACJA SSO OAUTH ---
    # Jedna rejestracja: formularz allauth nie ma pola username, które jest u nas wymagane.
    path('accounts/signup/', RedirectView.as_view(pattern_name='register')),
    path('accounts/', include('allauth.urls')),

    # --- APLIKACJA (CORE) ---
    path('', AllauthLoginView.as_view(template_name='login.html'), name='login'),
    path('dashboard/', views.dashboard_view, name='dashboard'),
    path('profile/', views.profile_view, name='profile'),
    path('dashboard/api/data/', views.dashboard_data_api, name='dashboard_data_api'),
    path('dashboard/api/force-refresh/', views.dashboard_force_refresh_api, name='dashboard_force_refresh_api'),
    path('dashboard/api/announcement/<int:announcement_id>/dismiss/', views.dismiss_announcement_api, name='dismiss_announcement'),
    path('assets/', views.assets_list_view, name='assets_list'),
    path('demo-login/', views.demo_login_view, name='demo_login'),

    # --- NOWA ŚCIEŻKA: ZARZĄDZANIE AKTYWAMI ---
    path('assets/manage/', views.manage_assets_view, name='manage_assets'),
    # ------------------------------------------

    path('upload/', views.upload_view, name='upload'),
    path('dividends/', views.dividends_view, name='dividends'),
    path('asset/<str:symbol>/', views.asset_details_view, name='asset_details'),
    path('asset/<str:symbol>/feedback/', views.submit_asset_feedback_view, name='submit_asset_feedback'),
    path('watchlist/add/', views.add_to_watchlist_view, name='add_to_watchlist'),
    path('watchlist/remove/<str:symbol>/', views.remove_from_watchlist_view, name='remove_from_watchlist'),
    path('api/search/', views.search_index_api, name='search_index_api'),
    path('api/dividends/calendar/', views.dividend_calendar_api, name='dividend_calendar_api'),
    path('api/search/<str:symbol>/', views.search_asset_api, name='search_asset_api'),
    path('api/watchlist/<str:symbol>/toggle/', views.watchlist_toggle_api, name='watchlist_toggle_api'),
    path('taxes/', views.taxes_view, name='taxes'),

    # --- PORTFEL ---
    path('portfolio/switch/<int:portfolio_id>/', views.switch_portfolio_view, name='switch_portfolio'),
    path('portfolio/toggle-consolidated/', views.toggle_consolidated_portfolios_view, name='toggle_consolidated_portfolios'),
    path('portfolio/create/', views.create_portfolio_view, name='create_portfolio'),
    path('portfolio/settings/', views.portfolio_settings_view, name='portfolio_settings'),
    path('settings/corporate-action/spinoff/', views.corporate_action_spinoff_view, name='corporate_action_spinoff'),
    path('settings/delete-transaction/<int:transaction_id>/', views.delete_transaction_view, name='delete_transaction'),
    # --- AUTORYZACJA ---
    path('register/', views.register_view, name='register'),
    path('logout/', auth_views.LogoutView.as_view(next_page='/'), name='logout'),
]