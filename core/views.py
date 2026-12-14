# core/views.py

import logging
from datetime import datetime
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login
from django.utils import timezone
from django.contrib.auth import login, authenticate
from django.core.management import call_command
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.views.decorators.http import require_POST
# --- MODELE I FORMY ---
from .models import Portfolio, Transaction, Asset, AssetSector, AssetType
from .forms import UploadFileForm, CustomUserCreationForm, PortfolioSettingsForm, UserProfileForm

# --- WARSTWA USŁUG (SERVICES & SELECTORS) ---
from .services.db_selectors import get_active_portfolio, get_user_portfolios, get_all_assets, get_transactions
from .services.market import get_market_summary
from .services import (
    process_xtb_file, get_dashboard_context, get_dividend_context,
    get_asset_details_context, get_taxes_context,
    fetch_asset_metadata, get_asset_news, add_manual_transaction
)
# Importujemy nowe akcje bulkowe
from .services.options import parse_contract
from .services.ike_limit import ike_limit_status
from .services.actions import update_assets_bulk, sync_all_assets_metadata
from .services.dashboard import get_dashboard_stats_context, get_holdings_view_context

logger = logging.getLogger('core')


# --- WIDOKI ---

@login_required
def dashboard_view(request):
    """Główny widok Dashboardu."""
    active_portfolio = get_active_portfolio(request)
    range_mode = request.GET.get('range', 'all')

    context = {}
    context['all_portfolios'] = get_user_portfolios(request.user)
    context['active_portfolio'] = active_portfolio if active_portfolio else {'name': 'No Portfolio'}
    context['current_range'] = range_mode
    context['consolidated_portfolio_ids'] = request.session.get('consolidated_portfolio_ids', [])

    # Fetch market summary fast for the ticker
    market_data = get_market_summary()
    context['market_summary'] = market_data['summary']

    # Fast transaction check to decide if we show welcome screen or skeleton dashboard
    if active_portfolio.portfolio_type == 'CONSOLIDATED':
        context['has_transactions'] = True
    else:
        transactions = get_transactions(request.user, active_portfolio.id)
        context['has_transactions'] = transactions.exists()
        context['ike_limit'] = ike_limit_status(active_portfolio)

    return render(request, 'dashboard.html', context)


@login_required
def dashboard_data_api(request):
    active_portfolio = get_active_portfolio(request)
    range_mode = request.GET.get('range', 'all')

    context = get_dashboard_context(request.user, portfolio_id=active_portfolio.id)
    stats_context = get_dashboard_stats_context(active_portfolio, range_mode)
    context.update(stats_context)

    # Format last_transactions to JSON
    tx_list = []
    for t in context.get('last_transactions', []):
        no_asset_name = parse_contract(t.comment).name if t.type == 'OPTION' else '--'
        tx_list.append({
            'date': t.date.isoformat(),
            'type': t.type,
            'asset_symbol': t.asset.symbol if t.asset else None,
            'asset_display_name': t.asset.display_name if t.asset else no_asset_name,
            'amount': float(t.amount)
        })

    serializable = {'last_transactions': tx_list}
    
    allowed_keys = [
        'tile_value_raw', 'tile_value_str',
        'tile_total_profit_raw', 'tile_total_profit_str',
        'tile_return_pct_raw', 'tile_return_pct_str',
        'tile_twr', 'tile_mwr',
        'tile_current_profit_raw', 'tile_current_profit_str',
        'tile_realized_raw', 'tile_realized_str',
        'tile_dividends_raw', 'tile_dividends_str',
        'tile_day_pct_raw', 'tile_day_pct_str',
        'tile_day_pln_raw', 'tile_day_pln_str',
        'tile_gainers', 'tile_losers',
        'tile_gainers_list', 'tile_losers_list',
        'tile_ath_str',
        'perf_total_closed',
        'perf_win_rate', 'perf_win_count', 'perf_loss_count',
        'perf_total_realized', 'perf_total_realized_raw',
        'perf_best_trade', 'perf_worst_trade',
        'chart_labels', 'chart_allocation', 'chart_colors',
        'chart_sector_labels', 'chart_sector_values', 'chart_sector_colors',
        'chart_type_labels', 'chart_type_values', 'chart_type_colors',
        'chart_profit_labels', 'chart_profit_values',
        'timeline_dates', 'timeline_total_value', 'timeline_invested', 'timeline_deposit_points',
        'timeline_val_wig', 'timeline_val_sp500', 'timeline_val_acwi',
        'timeline_pct_user', 'timeline_pct_wig', 'timeline_pct_sp500', 'timeline_pct_acwi', 'timeline_pct_inflation',
        'last_market_date', 'holdings_map'
    ]

    for k in allowed_keys:
        if k in context:
            serializable[k] = context[k]

    from django.core.serializers.json import DjangoJSONEncoder
    return JsonResponse(serializable, encoder=DjangoJSONEncoder)


@login_required
@require_POST
def dashboard_force_refresh_api(request):
    """API dla admina do wymuszenia odświeżenia cen i czyszczenia cache."""
    if not request.user.is_staff:
        return JsonResponse({'success': False, 'error': 'Unauthorized'}, status=403)

    from django.core.cache import cache
    from core.services.market import update_prices_bulk

    # 1. Czyszczenie całego cache Django
    cache.clear()

    # 2. Pobranie wszystkich aktywnych aktywów z bazy i wymuszenie ich pobrania z yfinance
    assets = Asset.objects.exclude(yahoo_ticker__isnull=True).exclude(yahoo_ticker='')
    updated_count = update_prices_bulk(assets, force=True)

    return JsonResponse({'success': True, 'updated_assets_count': updated_count})


@login_required
def assets_list_view(request):
    """Widok tabeli aktywów (Holdings)."""
    active_portfolio = get_active_portfolio(request)
    range_mode = request.GET.get('range', 'all')

    context = get_holdings_view_context(request.user, active_portfolio, range_mode)

    context['all_portfolios'] = get_user_portfolios(request.user)
    context['active_portfolio'] = active_portfolio
    context['current_range'] = range_mode
    context['consolidated_portfolio_ids'] = request.session.get('consolidated_portfolio_ids', [])

    if 'error' in context:
        return render(request, 'dashboard.html', {'error': context['error']})

    return render(request, 'assets_list.html', context)


@login_required
def dividends_view(request):
    active_portfolio = get_active_portfolio(request)
    context = get_dividend_context(request.user, portfolio_id=active_portfolio.id)
    context['all_portfolios'] = get_user_portfolios(request.user)
    context['active_portfolio'] = active_portfolio
    context['consolidated_portfolio_ids'] = request.session.get('consolidated_portfolio_ids', [])
    return render(request, 'dividends.html', context)


@login_required
def asset_details_view(request, symbol):
    active_portfolio = get_active_portfolio(request)
    context = get_asset_details_context(request.user, symbol, portfolio_id=active_portfolio.id)

    if 'error' in context:
        return render(request, 'dashboard.html',
                      {'error': context['error'],
                       'all_portfolios': get_user_portfolios(request.user),
                       'active_portfolio': active_portfolio,
                       'consolidated_portfolio_ids': request.session.get('consolidated_portfolio_ids', [])})

    asset_name = context.get('asset_name', '')
    context['news'] = get_asset_news(symbol, asset_name)
    context['all_portfolios'] = get_user_portfolios(request.user)
    context['active_portfolio'] = active_portfolio
    context['consolidated_portfolio_ids'] = request.session.get('consolidated_portfolio_ids', [])

    return render(request, 'asset_details.html', context)


@login_required
def upload_view(request):
    active_portfolio = get_active_portfolio(request)
    if request.method == 'POST':
        form = UploadFileForm(request.POST, request.FILES)
        if form.is_valid():
            try:
                overwrite = request.POST.get('overwrite_manual') == 'on'
                stats = process_xtb_file(request.FILES['file'], active_portfolio, overwrite_manual=overwrite)
                msg = f"Success! Added: {stats.get('added', 0)} transactions, already imported: {stats.get('updated', 0)}."
                if overwrite: msg += " (Cleaned manual entries)."
                if stats.get('transferred'):
                    msg += (f" Shares transferred from another broker: {stats['transferred']} position(s),"
                            " added from the position sheets with a matching deposit.")
                messages.success(request, msg)
                if stats.get('skipped'):
                    details = "; ".join(stats.get('skipped_details', [])[:3])
                    more = " …" if stats['skipped'] > 3 else ""
                    messages.warning(request, f"{stats['skipped']} row(s) could not be imported: {details}{more}")
                return redirect('dashboard')
            except ValueError as e:
                # Importers raise ValueError with messages meant for the user
                messages.error(request, str(e))
            except Exception:
                logger.exception("XTB import failed for portfolio %s", active_portfolio.id)
                messages.error(request, "Import failed due to an unexpected error. Please check the file and try again.")
        else:
            # upload.html renders the input by hand, so form errors go through messages
            for error in form.errors.get('file', []):
                messages.error(request, error)
    else:
        form = UploadFileForm()

    return render(request, 'upload.html', {
        'form': form,
        'all_portfolios': get_user_portfolios(request.user),
        'active_portfolio': active_portfolio
    })


@login_required
@require_POST
def switch_portfolio_view(request, portfolio_id):
    if portfolio_id == 0:
        request.session['active_portfolio_id'] = 'consolidated'
        all_p_ids = list(Portfolio.objects.filter(user=request.user).values_list('id', flat=True))
        request.session['consolidated_portfolio_ids'] = all_p_ids
        request.session.modified = True
        messages.success(request, "Switched to the consolidated view.")
        return redirect('dashboard')

    portfolio = get_object_or_404(Portfolio, id=portfolio_id, user=request.user)
    request.session['active_portfolio_id'] = portfolio.id
    request.session.modified = True
    messages.success(request, f"Switched to: {portfolio.name}")
    return redirect('dashboard')


@login_required
def toggle_consolidated_portfolios_view(request):
    if request.method == 'POST':
        selected_ids = request.POST.getlist('portfolio_ids')
        user_p_ids = set(Portfolio.objects.filter(user=request.user).values_list('id', flat=True))
        validated_ids = [int(pid) for pid in selected_ids if pid.isdigit() and int(pid) in user_p_ids]

        request.session['consolidated_portfolio_ids'] = validated_ids
        request.session['active_portfolio_id'] = 'consolidated'
        request.session.modified = True
        messages.success(request, "Updated the portfolios included in the consolidated view.")
    return redirect(request.META.get('HTTP_REFERER', 'dashboard'))


@login_required
def create_portfolio_view(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        p_type = request.POST.get('type')
        currency = request.POST.get('currency', 'PLN')
        if name and p_type:
            p = Portfolio.objects.create(user=request.user, name=name, portfolio_type=p_type, currency=currency)
            request.session['active_portfolio_id'] = p.id
            request.session.modified = True
            messages.success(request, f"Created portfolio: {name}")
            return redirect('dashboard')
    return redirect('dashboard')


def register_view(request):
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            Portfolio.objects.create(user=user, name="My IKE", portfolio_type='IKE')
            login(request, user)
            messages.success(request, "Account created successfully!")
            return redirect('dashboard')
        else:
            messages.error(request, "Registration error.")
    else:
        form = CustomUserCreationForm()
    return render(request, 'register.html', {'form': form})


@login_required
def taxes_view(request):
    active_portfolio = get_active_portfolio(request)
    if active_portfolio.portfolio_type == 'CONSOLIDATED':
        messages.warning(request, "The Tax Center is not available in the consolidated view. Please select a specific portfolio.")
        return redirect('dashboard')
    context = get_taxes_context(request.user, portfolio_id=active_portfolio.id)
    context['all_portfolios'] = get_user_portfolios(request.user)
    context['active_portfolio'] = active_portfolio
    return render(request, 'taxes.html', context)


@login_required
@require_POST
def delete_transaction_view(request, transaction_id):
    transaction = get_object_or_404(Transaction, id=transaction_id, portfolio__user=request.user)
    transaction.delete()
    messages.success(request, "Transaction deleted successfully.")
    return redirect('portfolio_settings')


@login_required
def portfolio_settings_view(request):
    active_portfolio = get_active_portfolio(request)
    if active_portfolio.portfolio_type == 'CONSOLIDATED':
        messages.warning(request, "Settings are not available in the consolidated view. Please select a specific portfolio.")
        return redirect('dashboard')

    if request.method == 'POST':
        if 'manual_add' in request.POST:
            try:
                raw_date = request.POST.get('date')
                dt_obj = datetime.strptime(raw_date, "%Y-%m-%dT%H:%M")
                dt_obj = timezone.make_aware(dt_obj)

                data = {
                    'type': request.POST.get('type'),
                    'date_obj': dt_obj,
                    'symbol': request.POST.get('symbol'),
                    'quantity': request.POST.get('quantity'),
                    'price': request.POST.get('price'),
                    'amount': request.POST.get('amount'),
                    'auto_deposit': request.POST.get('auto_deposit') == 'on'
                }
                msg = add_manual_transaction(active_portfolio, data)
                messages.success(request, msg)
                return redirect('portfolio_settings')

            except ValueError as e:
                messages.error(request, str(e))
                return redirect('portfolio_settings')
            except Exception:
                logger.exception("Manual transaction failed for portfolio %s", active_portfolio.id)
                messages.error(request, "Could not add the transaction due to an unexpected error. Please try again.")
                return redirect('portfolio_settings')

        elif 'save_settings' in request.POST:
            form = PortfolioSettingsForm(request.POST, instance=active_portfolio)
            if form.is_valid():
                form.save()
                messages.success(request, "Portfolio settings updated successfully.")
                return redirect('portfolio_settings')

        elif 'clear_transactions' in request.POST:
            count, _ = Transaction.objects.filter(portfolio=active_portfolio).delete()
            messages.warning(request, f"Cleared {count} transactions.")
            return redirect('dashboard')
        elif 'delete_portfolio' in request.POST:
            active_portfolio.delete()
            if 'active_portfolio_id' in request.session: del request.session['active_portfolio_id']
            messages.error(request, "Portfolio deleted.")
            return redirect('dashboard')
    else:
        form = PortfolioSettingsForm(instance=active_portfolio)

    recent_transactions = Transaction.objects.filter(portfolio=active_portfolio).order_by('-date', '-id')[:20]
    
    # Get all unique assets owned in the current portfolio for the spin-off form dropdown
    owned_assets = Asset.objects.filter(
        transaction__portfolio=active_portfolio,
        transaction__type__in=['BUY', 'OPEN BUY']
    ).distinct().order_by('symbol')

    context = {
        'form': form,
        'active_portfolio': active_portfolio,
        'all_portfolios': get_user_portfolios(request.user),
        'recent_transactions': recent_transactions,
        'owned_assets': owned_assets
    }
    return render(request, 'portfolio_settings.html', context)


@login_required
def corporate_action_spinoff_view(request):
    if request.method != 'POST':
        return redirect('portfolio_settings')
        
    active_portfolio = get_active_portfolio(request)
    original_symbol = request.POST.get('original_asset')
    new_symbol = request.POST.get('new_ticker', '').strip().upper()
    new_name = request.POST.get('new_name', '').strip()
    
    try:
        allocation_ratio = float(request.POST.get('allocation_ratio', 1.0))
        retain_basis_pct = float(request.POST.get('retain_basis', 100.0))
        move_basis_pct = float(request.POST.get('move_basis', 0.0))
        cutoff_date_str = request.POST.get('cutoff_date')
        cutoff_date = datetime.strptime(cutoff_date_str, "%Y-%m-%d")
    except (ValueError, TypeError):
        messages.error(request, "Invalid input: check the ratio, cost split and cutoff date.")
        return redirect('portfolio_settings')
        
    if abs(retain_basis_pct + move_basis_pct - 100.0) > 0.01:
        messages.error(request, "The cost basis split must add up to exactly 100% (e.g. 92.27% and 7.73%).")
        return redirect('portfolio_settings')
        
    original_asset = get_object_or_404(Asset, symbol=original_symbol)
    
    from django.db import transaction
    with transaction.atomic():
        # Get or create the new Asset
        new_asset, created = Asset.objects.get_or_create(
            symbol=new_symbol,
            defaults={
                'name': new_name,
                'asset_type': AssetType.STOCK,
                'currency': original_asset.currency
            }
        )
        
        # Select all eligible buy transactions of the original asset in the active portfolio
        from django.utils import timezone
        cutoff_datetime = timezone.make_aware(datetime(cutoff_date.year, cutoff_date.month, cutoff_date.day, 23, 59, 59))
        
        orig_txs = Transaction.objects.filter(
            portfolio=active_portfolio,
            asset=original_asset,
            type__in=['BUY', 'OPEN BUY'],
            date__lte=cutoff_datetime
        )
        
        if not orig_txs.exists():
            messages.warning(request, f"No buy transactions of {original_symbol} up to {cutoff_date_str}.")
            return redirect('portfolio_settings')
            
        from decimal import Decimal
        allocation_ratio_dec = Decimal(str(allocation_ratio))

        modified_count = 0
        created_count = 0
        
        for t in orig_txs:
            # Check if this transaction has already been split to avoid duplicate runs
            already_split = Transaction.objects.filter(
                portfolio=active_portfolio,
                asset=new_asset,
                date=t.date,
                quantity=t.quantity * allocation_ratio_dec
            ).exists()
            
            if already_split:
                continue
                
            orig_amt = float(t.amount)
            orig_price = float(t.price) if t.price else (abs(orig_amt) / float(t.quantity))
            
            # 1. Update original transaction
            t.amount = round(orig_amt * (retain_basis_pct / 100.0), 2)
            t.price = round(orig_price * (retain_basis_pct / 100.0), 4)
            t.save()
            modified_count += 1
            
            # 2. Create the new spinoff asset transaction
            s2b_tx = Transaction.objects.create(
                portfolio=active_portfolio,
                asset=new_asset,
                type=t.type,
                date=t.date,
                quantity=t.quantity * allocation_ratio_dec,
                price=round((orig_price * (move_basis_pct / 100.0)) / allocation_ratio, 4),
                amount=round(orig_amt * (move_basis_pct / 100.0), 2),
                comment=f"Wydzielenie (Spin-off) z {original_symbol} (parytet {allocation_ratio}, koszt {move_basis_pct}%)"
            )
            created_count += 1
            
        if modified_count > 0:
            messages.success(
                request,
                f"Spin-off completed! Updated {modified_count} {original_symbol} transactions "
                f"and created {created_count} transactions for {new_symbol}."
            )
        else:
            messages.info(request, "All eligible transactions have already been split.")
            
    return redirect('portfolio_settings')


@login_required
def manage_assets_view(request):
    """
    Widok zarządzania aktywami.
    Logika biznesowa (zapis/sync) przeniesiona do 'actions.py'.
    Pobieranie danych przeniesione do 'selectors.py'.
    Restricted to Admins only.
    """
    if not request.user.is_staff:
        raise PermissionDenied

    active_portfolio = get_active_portfolio(request)

    if request.method == 'POST':
        # --- LOGIKA 1: ZAPIS RĘCZNY ---
        if 'save_changes' in request.POST:
            try:
                # Delegacja do serwisu
                updated_count = update_assets_bulk(request.POST)
                messages.success(request, f"Saved changes for {updated_count} assets.")
                return redirect('manage_assets')
            except Exception as e:
                messages.error(request, f"Error saving: {e}")

        # --- LOGIKA 2: AUTO-FILL Z YAHOO ---
        elif 'sync_yahoo' in request.POST:
            try:
                # Delegacja do serwisu
                updated, errors = sync_all_assets_metadata()
                messages.success(request, f"Auto-filled {updated} assets. (Skipped/Errors: {errors})")
                return redirect('manage_assets')
            except Exception as e:
                messages.error(request, f"Yahoo Sync Error: {e}")

    # GET - Pobieranie danych
    assets = get_all_assets()

    context = {
        'assets': assets,
        'sector_choices': AssetSector.choices,
        'type_choices': AssetType.choices,
        'all_portfolios': get_user_portfolios(request.user),
        'active_portfolio': active_portfolio
    }
    return render(request, 'manage_assets.html', context)

@login_required
def submit_asset_feedback_view(request, symbol):
    if request.method == 'POST':
        message = request.POST.get('feedback_message', '').strip()
        if message:
            asset = get_object_or_404(Asset, symbol=symbol)
            from .models import AssetFeedback
            AssetFeedback.objects.create(user=request.user, asset=asset, message=message)
            messages.success(request, "Thank you! Your pricing issue report has been sent. An administrator will review it soon.")
        else:
            messages.error(request, "The report message cannot be empty.")
    return redirect('asset_details', symbol=symbol)


@login_required
def add_to_watchlist_view(request):
    if request.method == 'POST':
        symbol = request.POST.get('symbol', '').strip().upper()
        if symbol:
            from .models import Watchlist, Asset
            from .services.market import fetch_asset_metadata
            from core.config import SUFFIX_MAP
            
            # Helper to create asset if missing in global DB
            asset = Asset.objects.filter(symbol=symbol).first()
            if not asset:
                # Trzeba pobrać metadane
                yahoo_ticker = symbol
                currency = 'PLN'
                name = symbol
                asset_type = 'STOCK'
                sector = 'OTHER'

                # Guess suffix
                for suffix, rule in SUFFIX_MAP.items():
                    if symbol.endswith(suffix):
                        base = symbol.replace(suffix, '')
                        yahoo_suf = rule['yahoo_suffix'] if rule['yahoo_suffix'] is not None else ''
                        yahoo_ticker = f"{base}{yahoo_suf}"
                        currency = rule['default_currency']
                        break
                
                try:
                    meta = fetch_asset_metadata(yahoo_ticker)
                    if meta['success']:
                        name = meta.get('name') or name
                        asset_type = meta.get('asset_type') or asset_type
                        sector = meta.get('sector') or sector
                        currency = meta.get('currency') or currency
                except Exception as e:
                    pass
                
                asset = Asset.objects.create(
                    symbol=symbol,
                    yahoo_ticker=yahoo_ticker,
                    currency=currency,
                    name=name,
                    asset_type=asset_type,
                    sector=sector
                )
            
            # Dodaj do watchlisty
            watchlist_obj, created = Watchlist.objects.get_or_create(user=request.user, asset=asset)
            if created:
                messages.success(request, f"Added {symbol} to your watchlist.")
            else:
                messages.info(request, f"{symbol} is already in your watchlist.")
        else:
            messages.error(request, "Symbol cannot be empty.")
    return redirect('assets_list')


@login_required
def remove_from_watchlist_view(request, symbol):
    if request.method == 'POST':
        from .models import Watchlist, Asset
        asset = get_object_or_404(Asset, symbol=symbol)
        deleted, _ = Watchlist.objects.filter(user=request.user, asset=asset).delete()
        if deleted:
            messages.success(request, f"Removed {symbol} from your watchlist.")
    return redirect('assets_list')


def demo_login_view(request):
    """
    Loguje użytkownika 'demo_user' bez hasła, uprzednio resetując jego dane.
    """
    username = 'demo_user'

    # 1. Reset danych (Clean Slate)
    # To zapewnia, że każdy rekruter widzi świeże dane
    call_command('reset_demo')

    # 2. Pobranie użytkownika (stworzonego przez komendę wyżej)
    try:
        user = User.objects.get(username=username)

        # 3. Wymuszone logowanie (obejście hasła)
        # Backend 'ModelBackend' jest standardem w Django
        login(request, user, backend='django.contrib.auth.backends.ModelBackend')

        messages.success(request, "Logged in to DEMO mode. Sample data has been restored.")
        return redirect('dashboard')

    except User.DoesNotExist:
        messages.error(request, "Demo is misconfigured: the demo user does not exist.")
        return redirect('login')


@login_required
def profile_view(request):
    user = request.user
    active_portfolio = get_active_portfolio(request)
    all_portfolios = get_user_portfolios(user)
    
    if request.method == 'POST':
        form = UserProfileForm(request.POST, instance=user)
        if form.is_valid():
            form.save()
            messages.success(request, "Your profile has been updated successfully.")
            return redirect('profile')
    else:
        form = UserProfileForm(instance=user)
        
    context = {
        'form': form,
        'active_portfolio': active_portfolio,
        'all_portfolios': all_portfolios,
    }
    return render(request, 'profile.html', context)


@login_required
@require_POST
def dismiss_announcement_api(request, announcement_id):
    from .models import Announcement, UserAnnouncementRead
    announcement = get_object_or_404(Announcement, id=announcement_id, is_active=True)
    UserAnnouncementRead.objects.get_or_create(user=request.user, announcement=announcement)
    return JsonResponse({'success': True})


# --- Wyszukiwarka tickera (services/search.py, js/search.js) ---

@login_required
def search_index_api(request):
    """Spółki użytkownika z pozycjami aktywnego portfela; pobierane przy pierwszym otwarciu wyszukiwarki."""
    from .services.search import build_search_index
    return JsonResponse(build_search_index(request.user, get_active_portfolio(request)))


@login_required
def search_asset_api(request, symbol):
    """Dywidendy jednej spółki (z Yahoo najwyżej raz na dobę) i suma otrzymanych z niej wypłat."""
    from .services.search import asset_brief
    data = asset_brief(request.user, get_active_portfolio(request), symbol)
    if data is None:
        return JsonResponse({'error': 'not found'}, status=404)
    return JsonResponse(data)


@login_required
@require_POST
def watchlist_toggle_api(request, symbol):
    from .services.search import toggle_watchlist
    watched = toggle_watchlist(request.user, symbol)
    if watched is None:
        return JsonResponse({'error': 'not found'}, status=404)
    return JsonResponse({'symbol': symbol, 'watched': watched})


# --- Kalendarz dywidend (services/dividend_calendar.py, js/dividend_calendar.js) ---

@login_required
def dividend_calendar_api(request):
    """Nadchodzące dywidendy z akcji aktywnego portfela na 12 miesięcy (strona Dividends i kafelek na dashboardzie)."""
    from .services.dividend_calendar import build_calendar
    return JsonResponse(build_calendar(request.user, get_active_portfolio(request)))
