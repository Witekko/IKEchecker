# Szczegóły aktywa

- **Adres:** `/asset/<symbol>/` (symbol w formacie XTB, np. `PKN.PL`, `SXR8.DE`)
- **Widoki:** `asset_details_view`; zgłoszenie błędu danych: `submit_asset_feedback_view` (POST `/asset/<symbol>/feedback/`)
- **Szablon:** `asset_details.html`
- **CSS:** `pages/asset-details.css`
- **JS:** `charts_details.js` (wykres ceny, zakresy, znaczniki transakcji, linie ATH/ATL, dynamiczne kafelki)
- **Serwisy:** `portfolio.get_asset_details_context`, `news.get_asset_news`, `market.get_cached_price`

## Po co

Wszystko o jednej spółce/ETF-ie: Twoja pozycja, cena w czasie z Twoimi zakupami i sprzedażami, historia transakcji, wiadomości.

## Co jest na stronie (od góry)

1. **Nagłówek:** „← Assets”, nazwa, symbol; przycisk „Report a data issue” otwiera okno, w którym użytkownik opisuje błędny typ/sektor/cenę (zapis do `AssetFeedback`, przegląda admin).
2. **Kafelki** — dwa warianty:
   - **posiadane** (`is_owned`): Current Value, Avg. Buy Price, Current Price, My Position ROI, Period Change (zmienia się z zakresem wykresu);
   - **obserwowane / sprzedane**: Current Price, Period High, Period Low, Period Change.
3. **Price** — wykres ceny z przełącznikiem zakresu: Since buy (domyślnie, od pierwszego zakupu minus kilka dni), 1M, 3M, YTD, 1Y. Znaczniki kupna/sprzedaży na linii, przerywane linie najwyższej i najniższej ceny w zakresie.
4. **Your transactions** — tabela transakcji tej spółki w aktywnym portfelu (plakietki typów, kwoty).
5. **News** — wiadomości z Google News RSS (nazwa/ticker spółki, filtr źródeł).

## Skąd liczby

- Pozycja: `analyze_holdings` dla tego aktywa (FIFO, waluta portfela).
- Wykres: historia cen z Yahoo; dane przekazane do JS przez `json_script` („data islands”).
- Kolory znaczników przychodzą z backendu jako stare wartości i są mapowane na tokeny w `charts_details.js`.

## Przypadki brzegowe

- Symbolu nie ma w tabeli `Asset` → dashboard z komunikatem „Asset not found.”
- Strona nie sprawdza, czy użytkownik ma lub obserwuje dane aktywo: da się otworzyć każde aktywo ze wspólnej tabeli `Asset` (pokazuje wtedy kafelki „obserwowanego”). Zdradza to tylko, że ktoś kiedyś zaimportował dany symbol.
- Brak wiadomości → pusta sekcja News. Spółki spoza GPW szukane są po nazwie z dopiskiem „stock” (do grudnia 2026 sekcja była dla nich zawsze pusta przez błąd w `news.py`, test: `ForeignNewsTests`).

## Do dopracowania

Kafelki używają jeszcze starego układu (`row` + `h4`) zamiast `.stat-tile`; okno zgłoszenia ma stare klasy (`bg-dark`, `border-secondary`).
