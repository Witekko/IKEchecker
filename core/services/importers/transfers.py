"""Akcje przeniesione od innego brokera.

Raport XTB opiera się na operacjach gotówkowych („Cash Operations”), a przeniesione akcje nie mają
tam zakupu. Widać je tylko w arkuszach „Open Positions” (wciąż posiadane) i „Closed Positions”
(już sprzedane): z numerem pozycji, ilością, ceną i datą otwarcia.

Dla takiej pozycji dopisujemy kupno (z numerem pozycji, więc późniejsza sprzedaż się z nim łączy)
i wpłatę tej samej kwoty: gotówka się nie zmienia, a przeniesione akcje liczą się jako wniesiony kapitał.
Pozycja bez kosztu (np. akcje z wydzielenia spółki) to nie przeniesienie i jest pomijana.
"""
import datetime
import math

import pandas as pd
from django.utils import timezone

from core.models import Transaction, TransactionType
from .parsers import parse_xtb_datetime

TRANSFER_BUY_PREFIX = 'TRANSFER-'
TRANSFER_DEPOSIT_PREFIX = 'TRANSFER-IN-'
SECURITIES = {'STOCK', 'ETF'}


def _text(value):
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ''
    return str(value).strip()


def _number(value):
    if isinstance(value, (int, float)):
        return None if math.isnan(value) else float(value)
    try:
        return float(_text(value).replace('\xa0', '').replace(' ', '').replace(',', '.'))
    except ValueError:
        return None


def _position_id(value):
    number = _number(value)
    return str(int(number)) if number is not None and number == int(number) else _text(value)


def _utc(value):
    """Kolumny „Open time (UTC)” są w UTC, a nie w strefie aplikacji."""
    if isinstance(value, pd.Timestamp) and not pd.isna(value) and value.tzinfo is None:
        return value.to_pydatetime().replace(tzinfo=datetime.timezone.utc)
    return parse_xtb_datetime(value)


def _read_sheet(xls, name, required):
    """Arkusz z nagłówkiem w jednym z pierwszych 30 wierszy (XTB wstawia nad tabelą dane konta)."""
    if name not in xls.sheet_names:
        return None
    raw = pd.read_excel(xls, sheet_name=name, header=None, nrows=30)
    for index, row in raw.iterrows():
        if required <= {_text(v) for v in row.values}:
            df = pd.read_excel(xls, sheet_name=name, header=index)
            df.columns = [_text(c) for c in df.columns]
            return df
    return None


def collect_lots(xls):
    """Kupione pozycje akcji i ETF-ów z obu arkuszy pozycji, po numerze pozycji.
    Koszt jest w walucie konta, tak jak liczy go XTB (po kursie z dnia otwarcia)."""
    lots = {}

    def add(position_id, ticker, name, category, opened, price, volume, cost):
        if not position_id or not ticker or opened is None or not price or not volume or not cost or cost <= 0:
            return
        lot = lots.setdefault(position_id, {
            'ticker': ticker, 'name': name, 'category': category, 'opened': opened, 'price': price,
            'volume': 0.0, 'cost': 0.0,
        })
        lot['volume'] += volume
        lot['cost'] += cost

    open_sheet = _read_sheet(xls, 'Open Positions', {'Volume', 'Open price'})
    if open_sheet is not None:
        name = category = ''
        for _, row in open_sheet.iterrows():
            kind = _text(row.get('Type')).upper()
            if kind not in ('BUY', 'SELL'):
                # wiersz zbiorczy spółki: nazwa i kategoria dla następnych wierszy pozycji
                name, category = _text(row.get('Instrument/Position')), _text(row.get('Category')).upper()
                continue
            if kind != 'BUY' or category not in SECURITIES:
                continue
            price, volume = _number(row.get('Open price')), _number(row.get('Volume'))
            value, profit = _number(row.get('Value')), _number(row.get('Gross Profit'))
            cost = value - profit if value is not None and profit is not None else None
            add(_position_id(row.get('Instrument/Position')), _text(row.get('Ticker')), name, category,
                _utc(row.get('Open time (UTC)')), price, volume, cost)

    closed_sheet = _read_sheet(xls, 'Closed Positions', {'Volume', 'Position ID'})
    if closed_sheet is not None:
        for _, row in closed_sheet.iterrows():
            category = _text(row.get('Category')).upper()
            if _text(row.get('Type')).upper() != 'BUY' or category not in SECURITIES:
                continue
            add(_position_id(row.get('Position ID')), _text(row.get('Ticker')), _text(row.get('Instrument')),
                category, _utc(row.get('Open Time (UTC)')), _number(row.get('Open Price')),
                _number(row.get('Volume')), _number(row.get('Purchase Value')))
    return lots


def _drop_superseded(portfolio):
    """Kupno dopisane z arkusza pozycji ustępuje prawdziwemu, gdy później zaimportowano starszy
    raport z tym zakupem (numer pozycji ten sam): inaczej akcje liczyłyby się podwójnie."""
    real = (Transaction.objects.filter(portfolio=portfolio, type=TransactionType.BUY)
            .exclude(xtb_id__startswith=TRANSFER_BUY_PREFIX).exclude(position_id=None)
            .values_list('position_id', flat=True))
    stale = Transaction.objects.filter(portfolio=portfolio, type=TransactionType.BUY,
                                       xtb_id__startswith=TRANSFER_BUY_PREFIX, position_id__in=list(real))
    for position_id in list(stale.values_list('position_id', flat=True)):
        Transaction.objects.filter(portfolio=portfolio, xtb_id__in=[
            f"{TRANSFER_BUY_PREFIX}{position_id}", f"{TRANSFER_DEPOSIT_PREFIX}{position_id}"]).delete()


def add_transferred_positions(importer, xls):
    """Dopisuje kupno i wpłatę dla pozycji, których zakupu nie ma w portfelu. Zwraca liczbę pozycji."""
    portfolio = importer.portfolio
    _drop_superseded(portfolio)
    bought = set(Transaction.objects.filter(portfolio=portfolio, type=TransactionType.BUY)
                 .exclude(position_id=None).values_list('position_id', flat=True))
    added = 0
    for position_id, lot in sorted(collect_lots(xls).items(), key=lambda item: item[1]['opened']):
        if position_id in bought:
            continue
        asset = importer._resolve_asset(lot['ticker'], name_hint=lot['name'], category_hint=lot['category'])
        if asset is None:
            continue
        manual = Transaction.objects.filter(portfolio=portfolio, asset=asset, type=TransactionType.BUY).filter(
            xtb_id=None) | Transaction.objects.filter(
            portfolio=portfolio, asset=asset, type=TransactionType.BUY, xtb_id__startswith='MAN-')
        if manual.exists():
            # Te akcje dodano już ręcznie; drugi zakup zdublowałby pozycję.
            importer.stats['skipped'] += 1
            importer.stats['skipped_details'].append(
                f"{lot['ticker']}: transferred position not added, the asset has manually added buys")
            continue

        cost = round(lot['cost'], 2)
        note = f"Transferred from another broker: {lot['ticker']} {lot['volume']:g} @ {lot['price']:g}"
        Transaction.objects.create(
            portfolio=portfolio, type=TransactionType.DEPOSIT, date=lot['opened'], amount=cost,
            xtb_id=f"{TRANSFER_DEPOSIT_PREFIX}{position_id}", comment=note)
        Transaction.objects.create(
            portfolio=portfolio, asset=asset, type=TransactionType.BUY, date=lot['opened'], amount=-cost,
            quantity=round(lot['volume'], 4), price=lot['price'], position_id=position_id,
            xtb_id=f"{TRANSFER_BUY_PREFIX}{position_id}", comment=note)
        added += 1
    return added
