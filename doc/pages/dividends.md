# Dividends

- **Adres:** `/dividends/` (kotwica `#calendar` dla kalendarza)
- **Widoki:** `dividends_view`, `dividend_calendar_api` → `/api/dividends/calendar/`
- **Szablon:** `dividends.html` + `includes/dividend_calendar.html`
- **CSS:** `pages/dividends.css` (kalendarz), `components.css` (kafelki)
- **JS:** `charts_dividends.js` (wykresy per rok i miesiąc), `dividend_calendar.js` (kalendarz), `tables.js` (sortowanie)
- **Serwisy:** `dividends.get_dividend_context` (otrzymane), `dividend_calendar.build_calendar` + `dividend_data` (nadchodzące, Yahoo)

## Po co

Ile dywidend już wpłynęło (i ile podatku pobrano), oraz czego spodziewać się w najbliższych 12 miesiącach z akcji, które masz dziś.

## Co jest na stronie (od góry)

1. **Nagłówek:** „Dividends — Payouts from your holdings. Values in PLN.”
2. **Kafelki:** Net dividends (bursztyn; po podatku u źródła), Gross total, Tax withheld, Top payer (spółka i kwota).
3. **Upcoming dividends** (kalendarz, ładowany przez API, do tego czasu szkielety):
   - Po prawej „Expected in 12 months ≈ suma”.
   - **12 słupków miesięcy** od bieżącego (rok przy pierwszym miesiącu i przy styczniu); wysokość proporcjonalna do kwoty, pusty miesiąc bez słupka i z „–”; dymek „June 2027: ≈ 167.45 PLN, 3 payouts”. Na telefonie 2 rzędy po 6.
   - **Lista:** data (ex-date; pod nią data wypłaty, jeśli znana), spółka (link do strony aktywa) z nazwą, status (`Announced` / `Payout pending` bursztynowe, `Expected` neutralne, z dymkiem), na akcję, liczba akcji, kwota „≈”. Na telefonie bez kolumn status/na akcję/akcje (status pod datą).
   - **Przypis:** podatek (konto zwykłe: po 19%; IKE/IKZE: brutto, zagraniczne mogą mieć podatek u źródła; widok zbiorczy: brutto), co znaczy „Expected”, że trzeba mieć akcje przed ex-date, źródło Yahoo.
4. **By year** (słupki netto per rok) i **By month** (12 miesięcy wybranego roku, wybór roku). Gdy nie ma żadnych dywidend: pusty stan „No dividends yet”.
5. **By company:** tabela sum otrzymanych per spółka (sortowalna).

## Skąd liczby

- Otrzymane: transakcje `DIVIDEND` i `TAX` z importu XTB, przeliczone na walutę portfela. Szczegóły: [architecture.md → Dywidendy](../architecture.md#dywidendy--dividendspy-dividend_datapy-dividend_calendarpy).
- Kalendarz: `DividendEvent` (Yahoo, raz na dobę na spółkę) × akcje posiadane dziś. Statusy `announced` / `pending` / `expected`; „expected” = zeszłoroczna dywidenda + 1 rok, dopóki spółka nie ogłosi nowej (okno ±60 dni).

## Styl

Bursztyn (`--dividend`) dla wszystkich kwot dywidend i słupków; reszta neutralna. Kwoty w kalendarzu zawsze z „≈” (to szacunek).

## Przypadki brzegowe

- Brak akcji w portfelu → „There are no shares in this portfolio yet.”
- Akcje są, ale nic nie płacą → „None of your holdings has announced a dividend or paid one in the last 12 months.”
- Yahoo niedostępne → komunikat w kalendarzu, reszta strony działa.
- Pierwsze wejście danego dnia: kilka sekund (10 spółek ≈ 3 s), potem z bazy.

## Testy

`DividendDataTests`, `DividendCalendarTests` w `core/tests.py`.
