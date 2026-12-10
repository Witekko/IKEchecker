# Assets (Portfolio Holdings) i watchlista

- **Adres:** `/assets/` (parametr `?range=` jak na dashboardzie)
- **Widoki:** `assets_list_view`; watchlista: `add_to_watchlist_view` (POST `/watchlist/add/`), `remove_from_watchlist_view` (POST `/watchlist/remove/<symbol>/`)
- **Szablon:** `assets_list.html` + `includes/time_filters.html`, `consolidated_selector.html`, `summary_tiles.html`, `asset_table.html` (×6)
- **CSS:** `pages/assets.css`
- **JS:** `assets_list.js` (klikalne wiersze, paski udziału, sortowanie), `tables.js`, `movers.js`
- **Serwisy:** `dashboard.get_holdings_view_context` → `analytics.analyze_holdings`, `portfolio.enrich_assets_context`

## Po co

Pełna lista pozycji z wynikami, pogrupowana według rynku i typu, plus obserwowane spółki.

## Co jest na stronie (od góry)

1. **Nagłówek** „Portfolio Holdings” z przełącznikiem okresów (wyniki w tabelach liczą się dla wybranego okresu).
2. **Wybór portfeli** (tylko w widoku „All portfolios”).
3. **Karta wartości i kafelki** — ten sam `summary_tiles.html` co na dashboardzie, ale renderowany przez serwer (bez API i bez linijki „Next:” dywidend).
4. **Tabele pozycji** (`asset_table.html`), każda z wierszem sumy:
   - GPW Stocks, GPW ETFs, Global Stocks, Global ETFs — kolumny: Asset, Units, Avg Price, Cur. Price, Date (pierwszy zakup), Days, Value, Share (pasek udziału), Return %, Profit.
   - Options — otwarte opcje, pokazane po zapłaconej premii (bez wyceny rynkowej; ilość i cena to „–”, bo XTB ich nie podaje); sekcji nie ma, gdy nie ma otwartych opcji.
   - Closed Positions — sprzedane w całości, z datą zamknięcia i wynikiem; także rozliczone opcje, np. „MSFT call 500, 18 Dec 2026”.
   - Kliknięcie wiersza otwiera stronę aktywa (zaznaczenie tekstu nie nawiguje); opcje nie mają swojej strony, więc ich wiersze nie są klikalne. Nagłówki sortują.
   - Na telefonie zamiast tabeli lista kart (`.asset-mobile-list`).
5. **Watchlist:** formularz dodania symbolu (np. `CDR.PL`; jeśli aktywa nie ma w bazie, jest tworzone z metadanymi z Yahoo na podstawie sufiksu, `config.SUFFIX_MAP`), tabela: Symbol, Name, Sector / Type, Cur. Price, Actions (usuń). Gwiazdką w wyszukiwarce (`/`) też dodaje się i usuwa spółki z tej listy.

## Skąd liczby

`analyze_holdings` (FIFO, wartości w walucie portfela, zwrot pozycji **ze zrealizowanym zyskiem z tej spółki**). Metody: [architecture.md](../architecture.md#pozycje-koszt-i-zrealizowany-zysk--calculatorpy).

## Styl

Liczby w `.num` do prawej; zysk/strata ze znakiem i kolorem (`delta` + `tone`), zero szare. Pasek udziału neutralny.

## Testy

`ToggleConsolidatedPortfoliosTests`, testy kalkulatora (`PortfolioCalculatorTests`), `OptionImportTests`.

## Znane problemy

- Portfel w USD pokazuje spółki z USA pod nagłówkiem „GPW Stocks” (B9 w [roadmap.md](../roadmap.md)).
- Dodanie do watchlisty symbolu z literówką tworzy globalne `Asset` z domyślnymi danymi (tabela `Asset` jest wspólna dla wszystkich kont).
