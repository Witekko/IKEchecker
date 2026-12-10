"""Wyszukiwarka tickera (plan 7.2 pkt 8): indeks spółek użytkownika i karta jednej spółki.

Zakres to wyłącznie spółki użytkownika: te, które ma albo miał w dowolnym portfelu, oraz jego
watchlista. Tabela Asset jest wspólna dla wszystkich kont, więc jej pełna lista zdradzałaby,
co importowali inni.
"""
from django.db.models import Sum
from django.urls import reverse

from ..models import Asset, Transaction, Watchlist
from .analytics import analyze_holdings
from .db_selectors import get_transactions
from .dividend_data import dividend_summary, refresh_dividends
from .market import get_current_currency_rates


def user_assets(user):
    """Spółki z transakcji użytkownika (wszystkie portfele) i z jego watchlisty, bez gotówki."""
    traded = Transaction.objects.filter(portfolio__user=user, asset__isnull=False).values_list('asset_id', flat=True)
    watched = Watchlist.objects.filter(user=user).values_list('asset_id', flat=True)
    return Asset.objects.filter(id__in=set(traded) | set(watched)).exclude(symbol='CASH')


def _day_change_pct(asset):
    price, prev = float(asset.last_price or 0), float(asset.previous_close or 0)
    return round((price - prev) / prev * 100, 2) if price > 0 and prev > 0 else 0.0


def open_positions(user, portfolio):
    """Otwarte pozycje aktywnego portfela: symbol -> liczby (karta wyszukiwarki, kalendarz dywidend)."""
    transactions = get_transactions(user, portfolio.id)
    if not transactions.exists():
        return {}
    stats = analyze_holdings(transactions, get_current_currency_rates(), portfolio_currency=portfolio.currency)
    positions = {}
    for a in stats['assets']:
        if a.get('is_closed') or a.get('is_option') or a.get('value_pln', 0) <= 0:
            continue
        first_buy = min((t['date'] for t in a.get('trades', []) if t.get('type') == 'BUY'), default=None)
        positions[a['symbol']] = {
            'qty': round(a['quantity'], 4),
            'avg': round(a['avg_price'], 2),        # średni koszt w walucie portfela
            'value': round(a['value_pln'], 2),      # w walucie portfela
            'share': round(a['share_pct'], 2),
            'gain': round(a['gain_pln'], 2),
            'gain_pct': round(a['gain_percent'], 2),
            'first_buy': first_buy.date().isoformat() if first_buy else None,
        }
    return positions


def build_search_index(user, portfolio):
    """Lista do wyszukiwania po stronie przeglądarki: najpierw posiadane (od największej), potem reszta."""
    positions = open_positions(user, portfolio)
    watched = set(Watchlist.objects.filter(user=user).values_list('asset__symbol', flat=True))
    items = []
    for asset in user_assets(user):
        items.append({
            's': asset.symbol,
            'n': (asset.name or asset.symbol).replace('_', ' '),
            'type': asset.get_asset_type_display(),
            'sector': asset.get_sector_display(),
            'cur': asset.currency,
            'price': round(float(asset.last_price or 0), 4),
            'd': _day_change_pct(asset),
            'watch': asset.symbol in watched,
            'pos': positions.get(asset.symbol),
        })
    items.sort(key=lambda it: (it['pos'] is None, -(it['pos'] or {}).get('value', 0), it['s']))
    return {'currency': portfolio.currency, 'items': items}


def asset_brief(user, portfolio, symbol):
    """Dywidendy spółki do karty wyszukiwarki; None, gdy spółka nie należy do zakresu użytkownika."""
    asset = user_assets(user).filter(symbol=symbol).first()
    if asset is None:
        return None
    refresh_dividends(asset)  # najwyżej raz na dobę na spółkę, potem z bazy
    received = (get_transactions(user, portfolio.id)
                .filter(asset=asset, type='DIVIDEND').aggregate(total=Sum('amount'))['total'])
    return {
        's': asset.symbol,
        'url': reverse('asset_details', args=[asset.symbol]),
        'dividends': dividend_summary(asset),
        'received': round(float(received or 0), 2),  # w walucie portfela, z aktywnego portfela
    }


def toggle_watchlist(user, symbol):
    """Dodaje spółkę do watchlisty albo z niej usuwa. None, gdy spółka spoza zakresu użytkownika."""
    asset = user_assets(user).filter(symbol=symbol).first()
    if asset is None:
        return None
    entry, created = Watchlist.objects.get_or_create(user=user, asset=asset)
    if not created:
        entry.delete()
    return created
