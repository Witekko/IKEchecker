"""Opcje z konta XTB (operacje "Option BTO / STC raw premium").

Eksport XTB podaje przy opcji tylko premię (kupno: minus, sprzedaż: plus) i nazwę kontraktu
w komentarzu, np. "option_instrument: MSFT.US_261218_C_500.0"; liczby kontraktów ani ceny tam nie ma.
Dlatego opcje nie są aktywem w tabeli Asset i nie mają wyceny z Yahoo:

- otwarta opcja liczy się po koszcie, czyli jej premia nie zmienia wartości portfela,
- wynik (zysk albo strata) pojawia się w dniu sprzedaży, a gdy sprzedaży nie ma, w dniu wygaśnięcia.
"""
import re
from dataclasses import dataclass, field
from datetime import date, datetime, time, timezone as dt_timezone

from django.utils import timezone

_CONTRACT = re.compile(r'([A-Z0-9][A-Z0-9.\-]*)_(\d{6})_([CP])_(\d+(?:\.\d+)?)', re.IGNORECASE)


@dataclass(frozen=True)
class OptionContract:
    underlying: str = ''
    expiry: date | None = None
    right: str = ''            # 'C' (call) albo 'P' (put)
    strike: float = 0.0

    @property
    def kind(self):
        return {'C': 'Call', 'P': 'Put'}.get(self.right, 'Option')

    @property
    def symbol(self):
        """Krótko: 'MSFT C500'."""
        return f"{self.underlying} {self.right}{self.strike:g}" if self.underlying else 'Option'

    @property
    def name(self):
        """Pełniej: 'MSFT call 500, 18 Dec 2026'."""
        if not self.underlying:
            return 'Option'
        return f"{self.underlying} {self.kind.lower()} {self.strike:g}, {self.expiry.day} {self.expiry:%b %Y}"


def parse_contract(comment):
    """Kontrakt z komentarza XTB; pusty OptionContract, gdy komentarz ma inną postać."""
    match = _CONTRACT.search(comment or '')
    if not match:
        return OptionContract()
    ticker, expiry, right, strike = match.groups()
    try:
        expires = datetime.strptime(expiry, '%y%m%d').date()
    except ValueError:
        return OptionContract()
    return OptionContract(ticker.upper().removesuffix('.US'), expires, right.upper(), float(strike))


@dataclass
class OptionResult:
    """Rozliczona opcja: zapłacona premia, otrzymana premia i dzień rozliczenia."""
    date: datetime
    cost: float
    revenue: float

    @property
    def profit(self):
        return self.revenue - self.cost


@dataclass
class OptionPosition:
    contract: OptionContract
    results: list = field(default_factory=list)
    open_rows: list = field(default_factory=list)    # (data, kwota) jeszcze nierozliczone

    @property
    def open_cost(self):
        return -sum(amount for _, amount in self.open_rows)

    @property
    def opened_at(self):
        return self.open_rows[0][0] if self.open_rows else None

    def _add(self, when, amount):
        self.open_rows.append((when, amount))
        buys = sum(1 for _, a in self.open_rows if a < 0)
        if len(self.open_rows) - buys >= buys:
            self._settle(when)

    def _settle(self, when):
        self.results.append(OptionResult(
            date=when,
            cost=-sum(a for _, a in self.open_rows if a < 0),
            revenue=sum(a for _, a in self.open_rows if a > 0),
        ))
        self.open_rows = []

    def _settle_expired(self, today):
        """Opcja, która wygasła bez sprzedaży, nie ma w eksporcie osobnego wiersza."""
        if self.open_rows and self.contract.expiry and self.contract.expiry < today:
            expired = datetime.combine(self.contract.expiry, time(22, 0), tzinfo=dt_timezone.utc)
            self._settle(max(expired, self.open_rows[-1][0]))


def option_positions(rows, today=None):
    """Składa operacje na opcjach w pozycje, po jednej na kontrakt.

    rows: (data, kwota, komentarz). Kupno i sprzedaż łączymy liczbą operacji, bo eksport nie podaje
    liczby kontraktów: dwa kupna sprzedane jednym zleceniem rozliczą się dopiero w dniu wygaśnięcia.
    """
    today = today or timezone.localdate()
    positions = {}
    for when, amount, comment in sorted(rows, key=lambda r: (r[0], r[1] >= 0)):
        contract = parse_contract(comment)
        positions.setdefault(contract, OptionPosition(contract))._add(when, float(amount))
    for position in positions.values():
        position._settle_expired(today)
    return list(positions.values())
