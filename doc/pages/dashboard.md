# Dashboard

- **Adres:** `/dashboard/` (parametr `?range=1m|3m|6m|ytd|1y|all`)
- **Widoki:** `dashboard_view` (szkielet strony), `dashboard_data_api` → `/dashboard/api/data/` (wszystkie liczby)
- **Szablon:** `dashboard.html` + `includes/time_filters.html`, `consolidated_selector.html`, `summary_tiles.html` (z `next_dividend=True`), `value_chart.html`, `heatmap.html`
- **CSS:** `pages/dashboard.css`, `components.css` (karta wartości, kafelki)
- **JS:** `charts_dashboard.js` (pobiera API i wypełnia stronę), `heatmap.js`, `movers.js`, `dividend_calendar.js` (linijka „Next:”)
- **Serwisy:** `portfolio.get_dashboard_context`, `dashboard.get_dashboard_stats_context`, `analytics`, `performance`, `market.get_market_summary`

## Po co

Pierwszy ekran po zalogowaniu: ile portfel jest wart, jak zmienił się dziś i w wybranym okresie, jak wypada na tle rynku, co się ostatnio działo.

## Jak się ładuje

1. `dashboard_view` renderuje od razu nagłówek, pasek rynku i szkielety (`.skeleton`). Jeśli portfel nie ma transakcji, zamiast tego pokazuje ekran powitalny z przyciskiem „Import XTB Excel”.
2. `charts_dashboard.js` woła `/dashboard/api/data/` z bieżącym `?range=` i wypełnia kafelki, wykresy, mapę spółek i tabele.
3. `dividend_calendar.js` osobno woła `/api/dividends/calendar/` dla linijki „Next:” (pierwsze wejście danego dnia może trwać kilka sekund).

## Co jest na stronie (od góry)

1. **Nagłówek:** dzisiejsza data, „Dashboard”, nazwa portfela, „Prices updated …” (data ostatnich cen). Po prawej przełącznik okresów (1M 3M 6M YTD 1Y MAX); admin ma dodatkowo „Force Update” (czyści cache i pobiera wszystkie ceny).
2. **Pasek rynku:** S&P 500, Nasdaq, WIG, WIG20, mWIG40, sWIG80 z ceną i zmianą dnia (cache 15 min).
3. **Wybór portfeli** (tylko w widoku „All portfolios”): które portfele wchodzą do sumy.
4. **Karta wartości** (`summary_tiles.html`):
   - Total value (duża liczba, grosze i waluta wyciszone), pigułka zmiany dnia (▲/▼, kwota i %), zysk w wybranym okresie z % („all time”, „year to date”…).
   - KPI z dymkami: **TWR · okres**, **MWR · okres**, **All-time high** (najwyższa wartość z osi czasu). Metody: [architecture.md](../architecture.md#twr--performancecalculatorcalculate_twr).
5. **Kafelki:** Unrealized P/L, Realized P/L, Dividends (otrzymane, bursztyn; pod spodem „Next: SPÓŁKA · data · ≈ kwota” z kalendarza, link do `/dividends/#calendar`), Today's movers (liczba rosnących/spadających, najlepsza i najgorsza pozycja; pełne listy w dymku całego kafelka).
6. **Wykres wartości + mapa spółek** (`.dash-top`): od 1200 px obok siebie (2/3 + 1/3), węziej jeden pod drugim.
   - **Wykres:** tryb waluty (wartość portfela i przerywana linia wpłaconego kapitału, kropki w dni wpłat) albo tryb % (portfel vs S&P 500 (SPY), Global (ACWI), inflacja 6% rocznie). Legenda pod wykresem, kliknięcie ukrywa serię.
   - **Holdings map:** treemap otwartych pozycji, powierzchnia = udział w portfelu, kolor = zmiana (5 stopni `--heat-*`), przełącznik Today / Total return (startuje w Total return, gdy dziś nic się nie ruszyło). Kafelek prowadzi do strony aktywa; dymek: „Nazwa (SYMBOL): ▲ +x% today, y% of portfolio”. Dane: `holdings_snapshot()` → `holdings_map` w API.
7. **Allocation:** wykres kołowy, przełącznik Asset / Sector / Type; paleta `--cat-1..4` + „Other”.
8. **Profit by asset:** słupki zysku/straty per spółka.
9. **Closed positions:** win rate sprzedanych pozycji (rozliczone opcje też się liczą, każdy kontrakt jako jedna pozycja), liczba wygranych/przegranych, zrealizowany wynik, best trade / worst trade (barwione według wyniku).
10. **Recent transactions:** ostatnie 20 transakcji z filtrem All / Buys / Sells / Dividends; plakietki typów (`.tx-badge`).

## Przypadki brzegowe

- **Brak transakcji:** ekran powitalny zamiast dashboardu.
- **Widok „All portfolios”:** suma wybranych portfeli w PLN; dashboard działa, ale Taxes i Settings są wtedy niedostępne.
- **Brak cen z Yahoo:** wartości liczone z ostatnich zapisanych cen; „Prices updated” pokazuje, z kiedy są.
- **Telefon:** karta wartości 38 px, kafelki 2 × 2, mapa pod wykresem, tekst „Next:” może zawinąć się do dwóch linii.

## Testy

`DashboardApiTests`, `HoldingsSnapshotTests`, `MarketCacheAndDailyChangeTests` w `core/tests.py`.

## Pomysły

- Mozaika: użytkownik sam układa karty (SortableJS / GridStack) — [roadmap.md](../roadmap.md).
- Pierścień limitu IKE (#1) i tryb prywatności (#4) mają trafić na ten ekran.
