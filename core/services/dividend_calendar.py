"""Kalendarz dywidend (plan, pkt 6): wypłaty z akcji, które użytkownik ma dziś w aktywnym portfelu.

Źródło: DividendEvent (Yahoo, dividend_data.py), odświeżane najwyżej raz na dobę na spółkę.
Trzy rodzaje pozycji:
- announced: spółka ogłosiła dywidendę z ex-date w przyszłości (Yahoo podaje tylko najbliższą),
- pending:   ex-date już minęła, ale wypłata (pay date) jeszcze przed nami,
- expected:  rok temu spółka wypłaciła dywidendę w tym okresie, a nowej jeszcze nie ogłosiła;
             data = zeszłoroczna ex-date + 1 rok, kwota = zeszłoroczna kwota na akcję.

Kwota = dywidenda na akcję * liczba akcji dziś, przeliczona na walutę portfela kursem z wyceny
pozycji (wartość / (liczba * cena)), więc działa dla PLN, USD, EUR i GBX bez osobnej tabeli kursów.
Zakres: od dziś do końca 11. miesiąca po bieżącym (12 pełnych kolumn miesięcy).
"""
import calendar
from datetime import date, timedelta

from django.urls import reverse
from django.utils import timezone

from ..models import Asset, DividendEvent
from .dividend_data import refresh_many
from .search import open_positions

MATCH_WINDOW_DAYS = 60   # ogłoszona dywidenda w tym oknie zastępuje przewidywaną
STANDARD_TAX = 0.19      # konto zwykłe: podatek Belki od dywidend


def _plus_year(d):
    try:
        return d.replace(year=d.year + 1)
    except ValueError:  # 29 lutego
        return d.replace(year=d.year + 1, day=28)


def _month_keys(today):
    keys, y, m = [], today.year, today.month
    for _ in range(12):
        keys.append(f'{y}-{m:02d}')
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return keys


def _horizon_end(today):
    y, m = today.year + (today.month + 10) // 12, (today.month + 10) % 12 + 1
    return date(y, m, calendar.monthrange(y, m)[1])


def upcoming_events(events, today, horizon_end):
    """(ex_date, kwota na akcję, pay_date, status) dla jednej spółki; events w dowolnej kolejności."""
    future = [e for e in events if today < e.ex_date <= horizon_end]
    out = [(e.ex_date, e.amount, e.pay_date, 'announced') for e in future]
    out += [(e.ex_date, e.amount, e.pay_date, 'pending')
            for e in events if e.ex_date <= today and e.pay_date and e.pay_date >= today]
    year_ago = today - timedelta(days=365)
    for e in events:
        if not (year_ago < e.ex_date <= today):
            continue
        projected = _plus_year(e.ex_date)
        if projected > horizon_end:
            continue
        if any(abs((f.ex_date - projected).days) <= MATCH_WINDOW_DAYS for f in future):
            continue
        out.append((projected, e.amount, None, 'expected'))
    return out


def _tax(portfolio):
    """('standard' | 'tax_free' | 'mixed', stawka odejmowana od kwoty brutto)."""
    kind = getattr(portfolio, 'portfolio_type', 'STANDARD')
    if kind == 'STANDARD':
        return 'standard', STANDARD_TAX
    if kind in ('IKE', 'IKZE'):
        return 'tax_free', 0.0
    return 'mixed', 0.0  # widok kilku portfeli naraz: nie wiemy, który podatek dotyczy której akcji


def build_calendar(user, portfolio, today=None, refresh=True):
    today = today or timezone.localdate()
    horizon_end = _horizon_end(today)
    tax_kind, tax_rate = _tax(portfolio)
    positions = open_positions(user, portfolio)
    assets = list(Asset.objects.filter(symbol__in=positions.keys()).exclude(symbol='CASH'))
    if refresh:
        refresh_many(assets)

    by_asset = {}
    for e in DividendEvent.objects.filter(asset__in=assets):
        by_asset.setdefault(e.asset_id, []).append(e)

    rows = []
    for asset in assets:
        pos = positions[asset.symbol]
        price, qty = float(asset.last_price or 0), pos['qty']
        if price <= 0 or qty <= 0:
            continue
        rate = pos['value'] / (qty * price)  # waluta spółki -> waluta portfela (z wyceny pozycji)
        for ex_date, dps, pay_date, status in upcoming_events(by_asset.get(asset.id, []), today, horizon_end):
            gross = round(float(dps) * qty * rate, 2)
            rows.append({
                's': asset.symbol,
                'n': (asset.name or asset.symbol).replace('_', ' '),
                'url': reverse('asset_details', args=[asset.symbol]),
                'ex_date': ex_date.isoformat(),
                'pay_date': pay_date.isoformat() if pay_date else None,
                'status': status,
                'dps': float(dps),
                'cur': asset.currency,
                'qty': qty,
                'amount': gross,
                'net': round(gross * (1 - tax_rate), 2),
            })
    rows.sort(key=lambda r: (r['pay_date'] or r['ex_date'] if r['status'] == 'pending' else r['ex_date'], r['s']))

    months = {key: {'key': key, 'amount': 0.0, 'count': 0} for key in _month_keys(today)}
    for r in rows:
        month = months.get((r['pay_date'] if r['status'] == 'pending' else r['ex_date'])[:7])
        if month:
            month['amount'] = round(month['amount'] + r['net'], 2)
            month['count'] += 1

    return {
        'currency': portfolio.currency,
        'tax': tax_kind,
        'tax_rate': tax_rate,
        'holdings': len(assets),
        'checked': any(a.dividends_checked_at for a in assets),
        'total': round(sum(r['amount'] for r in rows), 2),
        'total_net': round(sum(r['net'] for r in rows), 2),
        'months': list(months.values()),
        'events': rows,
    }
