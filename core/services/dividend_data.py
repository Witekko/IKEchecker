"""Dywidendy spółek z Yahoo (yfinance), zapisywane w DividendEvent.

Historia wypłat: Ticker.dividends (dzień ex-dividend + kwota brutto na akcję).
Ogłoszona, jeszcze nie wypłacona: Ticker.info (exDividendDate, lastDividendValue, dividendDate).
Gotowych pól ze stopą (dividendYield, trailingAnnualDividendYield) nie używamy, bo bywają
błędne (np. SNT.WA: 0 mimo wypłaty 10,75 zł w styczniu 2026); stopę liczymy z historii.

Każda spółka jest odświeżana najwyżej raz na dobę (Asset.dividends_checked_at). Po błędzie
sieci kolejna próba najwcześniej za godzinę, żeby nie zasypywać Yahoo zapytaniami.
"""
import logging
from datetime import date, datetime, timedelta, timezone as dt_timezone
from decimal import Decimal, InvalidOperation

import yfinance as yf
from django.core.cache import cache
from django.utils import timezone

from ..models import DividendEvent

logger = logging.getLogger('core')

REFRESH_AFTER = timedelta(hours=24)
RETRY_AFTER_ERROR = 60 * 60  # sekundy
HISTORY_DAYS = 365 * 5


def _to_date(value):
    if value is None:
        return None
    if hasattr(value, 'date') and callable(value.date):  # datetime, pandas.Timestamp
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return datetime.fromtimestamp(int(value), tz=dt_timezone.utc).date()
    except (TypeError, ValueError, OSError, OverflowError):
        return None


def _to_amount(value):
    try:
        amount = Decimal(str(value)).quantize(Decimal('0.0001'))
    except (InvalidOperation, TypeError, ValueError):
        return None
    return amount if amount > 0 else None


def fetch_dividend_events(yahoo_ticker, today=None):
    """Lista (ex_date, kwota, pay_date) z Yahoo, rosnąco po dacie. Wyjątek = brak połączenia."""
    today = today or timezone.localdate()
    since = today - timedelta(days=HISTORY_DAYS)
    ticker = yf.Ticker(yahoo_ticker)

    events = {}
    for index, value in ticker.dividends.items():
        ex_date, amount = _to_date(index), _to_amount(value)
        if ex_date and amount and ex_date >= since:
            events[ex_date] = [amount, None]

    # ETF-y akumulujące i część rynków nie mają "fundamentals" (Yahoo zwraca 404): wtedy sama historia.
    try:
        info = ticker.info or {}
    except Exception as exc:  # noqa: BLE001 - yfinance rzuca różne typy
        logger.info("Yahoo info unavailable for %s: %s", yahoo_ticker, exc)
        info = {}

    ex_date = _to_date(info.get('exDividendDate'))
    amount = _to_amount(info.get('lastDividendValue'))
    if ex_date and amount and _to_date(info.get('lastDividendDate')) == ex_date:
        events.setdefault(ex_date, [amount, None])
    pay_date = _to_date(info.get('dividendDate'))
    if ex_date in events and pay_date and pay_date >= ex_date:
        events[ex_date][1] = pay_date

    return [(ex, amt, pay) for ex, (amt, pay) in sorted(events.items())]


def refresh_dividends(asset, force=False):
    """Pobiera dywidendy aktywa z Yahoo, jeśli ostatnie sprawdzenie jest starsze niż doba.

    Zwraca True, gdy dane zostały pobrane. Błąd sieci nie przerywa strony: zostają stare dane.
    """
    if not asset.yahoo_ticker or asset.symbol == 'CASH':
        return False
    now = timezone.now()
    if not force and asset.dividends_checked_at and now - asset.dividends_checked_at < REFRESH_AFTER:
        return False
    backoff_key = f'dividends_backoff:{asset.pk}'
    if not force and cache.get(backoff_key):
        return False

    today = timezone.localdate()
    try:
        events = fetch_dividend_events(asset.yahoo_ticker, today=today)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Dividend fetch failed for %s: %s", asset.symbol, exc)
        cache.set(backoff_key, True, RETRY_AFTER_ERROR)
        return False

    for ex_date, amount, pay_date in events:
        DividendEvent.objects.update_or_create(
            asset=asset, ex_date=ex_date, defaults={'amount': amount, 'pay_date': pay_date})
    # Ogłoszenie, którego Yahoo już nie podaje (odwołane albo przesunięte), usuwamy.
    DividendEvent.objects.filter(asset=asset, ex_date__gt=today).exclude(
        ex_date__in=[ex for ex, _, _ in events]).delete()

    asset.dividends_checked_at = now
    asset.save(update_fields=['dividends_checked_at'])
    return True


def dividend_summary(asset, today=None):
    """Stopa z 12 miesięcy, ostatnia i najbliższa dywidenda; tylko z bazy, bez zapytań do Yahoo.

    yield_pct = suma dywidend na akcję z ex-date w ostatnich 365 dniach / aktualna cena * 100
    (obie wartości z Yahoo, w tej samej jednostce). None, gdy nie znamy ceny albo jeszcze nie sprawdzaliśmy.
    """
    today = today or timezone.localdate()
    events = list(asset.dividend_events.all())  # malejąco po ex_date
    past = [e for e in events if e.ex_date <= today]
    upcoming = [e for e in events if e.ex_date > today]

    ttm = sum((e.amount for e in past if e.ex_date > today - timedelta(days=365)), Decimal('0'))
    price = Decimal(str(asset.last_price or 0))
    checked = asset.dividends_checked_at is not None
    yield_pct = round(float(ttm / price * 100), 2) if checked and price > 0 else None

    def event(e):
        return {
            'ex_date': e.ex_date.isoformat(),
            'amount': float(e.amount),
            'pay_date': e.pay_date.isoformat() if e.pay_date else None,
        }

    return {
        'checked': checked,
        'currency': asset.currency,
        'ttm_dps': float(ttm),
        'yield_pct': yield_pct,
        'last': event(past[0]) if past else None,
        'next': event(upcoming[-1]) if upcoming else None,
    }
