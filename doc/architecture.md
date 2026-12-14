# Architektura i metody

Jak dane wchodzą do aplikacji, gdzie są liczone i skąd biorą się liczby na ekranach. Opisy stron w [pages/](pages/) odsyłają tutaj zamiast powtarzać metody.

## Zasada podziału

- **`core/views.py`** — cienkie widoki: biorą aktywny portfel z sesji, wołają serwis, renderują szablon albo zwracają JSON.
- **`core/services/`** — cała logika: obliczenia, Yahoo, import. Serwisy nie znają `request` (wyjątek: `db_selectors.get_active_portfolio`).
- **Szablony** renderują to, co serwis przygotował; liczby formatują filtry z `templatetags/ui_format.py`.
- **JS** jest per strona/funkcja; ciężkie dane (dashboard, kalendarz dywidend, wyszukiwarka) przychodzą przez API JSON, a strona pokazuje szkielety do czasu odpowiedzi.

## Modele (`core/models.py`)

| Model | Co trzyma | Uwagi |
|---|---|---|
| `Portfolio` | portfel użytkownika: nazwa, waluta, typ `STANDARD` / `IKE` / `IKZE` | typ decyduje o podatkach (strona Taxes, kwoty w kalendarzu dywidend) |
| `Asset` | **wspólna dla wszystkich kont** tabela instrumentów: symbol (format XTB, np. `PKN.PL`), `yahoo_ticker`, waluta, nazwa, typ, sektor, `last_price`, `previous_close`, `last_updated`, `dividends_checked_at` | Ponieważ tabela jest wspólna, nigdy nie pokazujemy jej całej zwykłemu użytkownikowi (patrz wyszukiwarka) |
| `Transaction` | operacja w portfelu: typ (`BUY`, `SELL`, `CLOSE`, `DEPOSIT`, `WITHDRAWAL`, `DIVIDEND`, `TAX`, `FEE`, `OPTION`, `OTHER`), data, kwota w walucie konta, ilość, cena, `xtb_id`, `position_id`, komentarz | `amount` to przepływ gotówki: kupno ujemne, sprzedaż/dywidenda dodatnie |
| `PriceHistory` | historyczne ceny zamknięcia | |
| `DividendEvent` | dywidendy spółki z Yahoo: `ex_date`, kwota brutto na akcję, `pay_date` | migracja 0016; unikalne (asset, ex_date) |
| `Watchlist` | obserwowane aktywa użytkownika | |
| `AssetFeedback` | zgłoszenie „dane tej spółki są błędne” ze strony aktywa | przegląda admin |
| `Announcement`, `UserAnnouncementRead` | ogłoszenia w dymku maskotki i to, kto je zamknął | |

## Aktywny portfel i widok zbiorczy

`db_selectors.get_active_portfolio(request)` czyta `active_portfolio_id` z sesji:
- brak portfeli → tworzy „My IKE” (typ IKE),
- `'consolidated'` → zwraca `VirtualPortfolio` (typ `CONSOLIDATED`, waluta PLN, `id` = lista ID wybranych portfeli). `get_transactions(user, id)` przyjmuje zarówno jedno ID, jak i listę.
- Strony Taxes i Portfolio settings nie działają w widoku zbiorczym (przekierowanie na dashboard z komunikatem).

## Przepływ danych

```
plik XTB ──> importers ──> Transaction
                              │
Yahoo (ceny, kursy) ──> Asset.last_price / previous_close (odświeżane gdy nieaktualne)
                              │
PortfolioCalculator (calculator.py)  ── pozycje, gotówka, koszt FIFO, zrealizowany zysk
        │
analyze_holdings (analytics.py)      ── wartości w walucie portfela, udziały, zmiana dzienna, movers
analyze_history  (analytics.py)      ── oś czasu wartości portfela + benchmarki (cache 15 min)
PerformanceCalculator (performance.py) ── TWR, MWR/XIRR, zysk w okresie
        │
portfolio.py / dashboard.py / dividends.py / taxes.py / search.py / dividend_calendar.py ── kontekst stron i API
```

## Metody liczenia

### Pozycje, koszt i zrealizowany zysk — `calculator.py`
- Transakcje sortowane chronologicznie; przy tej samej dacie wpłata idzie pierwsza.
- **Kupno** dodaje partię (ilość, koszt). **Sprzedaż** zdejmuje partie najpierw po `position_id` (XTB łączy otwarcie i zamknięcie pozycji), potem zwykłym **FIFO**.
- **`CLOSE`** (format XTB): wiersz z zyskiem/stratą zamkniętej pozycji, bez zmiany ilości; przy XTB wiersz `SELL` ma kwotę równą kosztowi FIFO, a wiersz `CLOSE` niesie zysk.
- **Opcje** (`OPTION`) liczone osobno, patrz [Opcje](#opcje--optionspy).
- **Zainwestowany kapitał** = wpłaty − wypłaty, z „podłogą zero”: wypłata zysków nie robi ujemnego kapitału.
- Kwoty w obcych walutach przeliczane kursem z `get_current_currency_rates()`.

### Wartość, udział, zwrot pozycji — `analytics.analyze_holdings`
- Wartość pozycji = ilość × aktualna cena × kurs waluty. Udział = wartość / wartość portfela.
- `gain_percent` pozycji **zawiera zrealizowany zysk z tej spółki** (np. częściowa sprzedaż z zyskiem podnosi zwrot pozostałych akcji). Tak liczą tabela aktywów, wyszukiwarka i mapa „Total return”.
- Zmiana dzienna = (cena − `previous_close`) / `previous_close`; z tego „Today's movers” i mapa „Today”.
- Przed liczeniem woła `update_prices_bulk` dla nieaktualnych cen.

### Opcje — `options.py`
Eksport XTB ma dla opcji tylko premię (`Option BTO raw premium` = kupno, minus; `Option STC raw premium` = sprzedaż, plus) i kontrakt w komentarzu (`option_instrument: MSFT.US_261218_C_500.0` = spółka, data wygaśnięcia, call/put, cena wykonania). Liczby kontraktów w wierszu nie ma.
- Transakcja `OPTION` nie ma przypisanego `Asset`: kolumna „Ticker” w pliku to spółka bazowa, której użytkownik może nie mieć. Dzięki temu premie nie psują kosztu akcji tej spółki, a opcja nie trafia do cen z Yahoo, wyszukiwarki, mapy ani kalendarza dywidend.
- `option_positions()` składa operacje w pozycje, jedną na kontrakt. Wynik = premie otrzymane − zapłacone, zapisany w dniu sprzedaży; opcja bez sprzedaży rozlicza się w dniu wygaśnięcia jako strata całej premii.
- Otwarta opcja jest warta tyle, ile za nią zapłacono (brak wyceny rynkowej), więc do rozliczenia nie zmienia wartości portfela. Tak samo liczą `analyze_holdings` i `analyze_history`.
- Ograniczenie: kupno i sprzedaż łączone są liczbą operacji, więc dwa kupna sprzedane jednym zleceniem rozliczą się dopiero w dniu wygaśnięcia (suma się zgodzi, data wyniku będzie późniejsza).
- Migracja 0017 przepisuje opcje zaimportowane wcześniej jako `OTHER`.

### Historia portfela — `analytics.analyze_history`
- Ceny historyczne z Yahoo (`fetch_historical_data_for_timeline`) dla posiadanych aktywów, kursów USD/EUR/GBP i benchmarków: **S&P 500 (SPY), WIG (WIG.WA), ACWI** (`config.BENCHMARKS`).
- Dzień po dniu: wartość portfela, kapitał wpłacony, punkty wpłat; w trybie % porównanie z benchmarkami i **inflacją przyjętą jako 6% rocznie** (`config.INFLATION_RATE_YEARLY`, stała, nie dane GUS).
- Wynik w cache na 15 minut (klucz zależny od portfela).

### TWR — `PerformanceCalculator.calculate_twr`
Time-weighted return: iloczyn dziennych stóp zwrotu z osi czasu, gdzie przepływy (wpłaty/wypłaty) danego dnia są dodawane do wartości początkowej dnia: `r = (wartość_dziś − (wartość_wczoraj + przepływ)) / (wartość_wczoraj + przepływ)`. Pokazuje, jak radziły sobie inwestycje, niezależnie od tego, kiedy i ile wpłacano.

### MWR / XIRR — `PerformanceCalculator.calculate_metrics`
Money-weighted return: XIRR z przepływów w okresie, gdzie wartość rynkowa na początku okresu (z osi czasu) jest „wpłatą początkową”, a wartość dziś „wypłatą końcową”. Dla okresów krótszych niż rok wynik jest przeskalowany do okresu (nie annualizowany). Ta sama funkcja liczy **zysk w okresie** = wartość końcowa − wartość początkowa − wpłaty netto w okresie.

### Okresy (1M / 3M / 6M / YTD / 1Y / MAX)
Parametr `?range=` (`1m`, `3m`, `6m`, `ytd`, `1y`, `all`); `calculate_range_dates` zamienia go na datę startu. Dotyczy wykresu wartości, zysku w okresie, TWR, MWR i tabel na Assets.

### Podatki — `taxes.py`
- **Konto zwykłe:** dochód ze sprzedaży liczony FIFO per rok, podatek 19%; strata z lat poprzednich odliczana do 5 lat wstecz, maks. 50% pierwotnej straty rocznie; wynik na opcjach wchodzi do tego samego dochodu; dywidendy: 19% brutto minus podatek pobrany u źródła → do dopłaty.
- **IKE:** „tarcza podatkowa” = 19% od bieżącego zysku (podatek, którego nie płacisz, dopóki pieniądze są w IKE) + symulator wcześniejszej wypłaty (wkład bez podatku, zysk z 19%).

### Dywidendy — `dividends.py`, `dividend_data.py`, `dividend_calendar.py`
- **Otrzymane** (`dividends.py`): transakcje `DIVIDEND` i `TAX` przypisane do aktywa, przeliczone na walutę portfela; sumy, per rok, per miesiąc, per spółka. Podatek bez aktywa (np. podatek od wypłaty z IKE) jest pomijany.
- **Dane spółek z Yahoo** (`dividend_data.py`): historia 5 lat z `Ticker.dividends` + ogłoszona dywidenda z `Ticker.info` (`exDividendDate`, `lastDividendValue`, `dividendDate`). Zapis do `DividendEvent`. **Najwyżej raz na dobę na spółkę** (`Asset.dividends_checked_at`), po błędzie sieci blokada na godzinę (cache). `refresh_many` pyta Yahoo równolegle (6 wątków), zapis do bazy w wątku żądania.
- **Stopa dywidendy** = suma dywidend na akcję z ex-date w ostatnich 365 dniach / aktualna cena. Gotowych pól stopy z Yahoo nie używamy, bo bywają błędne.
- **Kalendarz** (`dividend_calendar.py`): akcje posiadane dziś w aktywnym portfelu, 12 miesięcy od bieżącego. Statusy: `announced` (ogłoszona, ex-date w przyszłości), `pending` (ex-date minęła, wypłata przed nami), `expected` (zeszłoroczna dywidenda + 1 rok, jeśli w oknie ±60 dni nie ma ogłoszonej). Kwota = dywidenda na akcję × liczba akcji × kurs wynikający z wyceny pozycji (`wartość / (ilość × cena)`), więc działa dla każdej waluty. Konto zwykłe: kwoty po 19%; IKE/IKZE i widok zbiorczy: brutto.

### Ceny i kursy — `market.py`
- `get_market_summary()` — indeksy na pasku rynku (`config.SUMMARY_INDICES`: S&P 500, Nasdaq, WIG, WIG20, mWIG40, sWIG80) i kursy walut; cache 15 min.
- `update_prices_bulk(assets)` — pobiera ceny jednym zapytaniem dla aktywów, których cena jest nieaktualna: starsza niż 15 min albo sprzed otwarcia sesji w USA (15:30 czasu polskiego). Zapisuje `last_price`, `previous_close`.
- `fetch_asset_metadata` / `validate_ticker_and_price` — nazwa, typ, sektor, waluta; zgadywanie tickera Yahoo z symbolu XTB (`config.SUFFIX_MAP`: `.PL` → `.WA` itd.).
- Admin może wymusić odświeżenie wszystkiego przyciskiem „Force Update” (czyści cały cache).

### Wiadomości — `news.py`
Google News RSS (feedparser) dla nazwy/tickera spółki, z listą źródeł preferowanych i odrzucanych oraz obsługą tickerów będących zwykłymi słowami.

### Import XTB — `services/importers/`
- `runner.process_import` wybiera importer po rozszerzeniu: xlsx (nowy format, potem stary), csv.
- `XtbParser` mapuje typ operacji XTB na `Transaction.type`, wyciąga ilość z komentarza (`OPEN BUY 1/1.3183 @ 194.00`), `Position ID`, datę (dzień-pierwszy, ISO najpierw; czasy XTB są w UTC).
- Wiersze `Option …` → `OPTION` bez aktywa ([Opcje](#opcje--optionspy)).
- `BaseImporter` robi „upsert”: transakcja z tym samym `xtb_id` nie jest dublowana. Wiersze z innego formatu pliku, których ID różni się o 1 (różnica CSV/Excel w XTB), też są rozpoznawane jako duplikaty, ale nie w obrębie jednego importu (XTB dzieli zlecenie na identyczne części). Pominięte wiersze są liczone i pokazywane w komunikacie.
- Opcja „overwrite manual” usuwa ręczne wpisy w zakresie dat importu.
- `transfers.py` (po operacjach gotówkowych, tylko nowy format xlsx): pozycje akcji i ETF-ów z arkuszy „Open Positions” i „Closed Positions”, których zakupu nie ma w portfelu (przeniesione od innego brokera), dostają kupno `TRANSFER-<position id>` i wpłatę `TRANSFER-IN-<position id>` tej samej kwoty w walucie konta. Sprzedaż łączy się z takim kupnem po `position_id`. Pozycje z kosztem 0 (wydzielenia) pomija.
- Nowe aktywa tworzone automatycznie: metadane z Yahoo, a gdy Yahoo nie zna tickera (spółka zdjęta z giełdy) albo nie odpowiada, nazwa z kolumny „Instrument”, typ z „Category” i waluta z sufiksu (`config.SUFFIX_MAP`). `fetch_asset_metadata` uznaje odpowiedź bez nazwy za brak danych.

## API (JSON)

| URL | Widok | Dla |
|---|---|---|
| `/dashboard/api/data/?range=` | `dashboard_data_api` | wszystkie liczby i wykresy dashboardu (lista dozwolonych kluczy w widoku) |
| `/dashboard/api/force-refresh/` (POST, admin) | `dashboard_force_refresh_api` | wymuszenie cen |
| `/dashboard/api/announcement/<id>/dismiss/` (POST) | `dismiss_announcement_api` | zamknięcie ogłoszenia |
| `/api/search/` | `search_index_api` | indeks wyszukiwarki (spółki użytkownika z pozycjami) |
| `/api/search/<symbol>/` | `search_asset_api` | dywidendy spółki do karty wyszukiwarki |
| `/api/watchlist/<symbol>/toggle/` (POST) | `watchlist_toggle_api` | gwiazdka watchlisty |
| `/api/dividends/calendar/` | `dividend_calendar_api` | kalendarz dywidend i kafelek „Next:” |

Wszystkie wymagają zalogowania. Operacje zmieniające stan idą przez POST z CSRF.

## Cache

Domyślny cache Django (LocMem, **osobny w każdym procesie**, znika przy restarcie). Dlatego dane, które mają przetrwać (dywidendy), są w bazie, a cache służy tylko do krótkich rzeczy: pasek rynku i oś czasu (15 min), blokada po błędzie Yahoo (1 h).

## Konto demo — `management/commands/reset_demo.py`

`/demo-login/` woła `reset_demo` i loguje `demo_user` bez hasła. Dane: prawdziwe transakcje z konta XTB (2025) + wygenerowany 2026 (comiesięczne wpłaty do 76% limitu IKE, zakupy po prawdziwych cenach zamknięcia, dwie sprzedaże, 8 dywidend). Konto demo jest wspólne dla wszystkich odwiedzających.

## Wdrożenie

- Render: `build.sh` (pip install, `collectstatic`, `migrate`), start: `gunicorn ike_tracker.wsgi:application --workers 2 --threads 4` (`Procfile`).
- Push na `main` = wdrożenie. Gałęzie robocze: `feature/...`.
- **Cache-busting:** pliki statyczne mają w szablonach `?v=N`; po zmianie pliku CSS/JS podbij numer w miejscu, gdzie jest dołączany. Na produkcji WhiteNoise (`STORAGES` w `settings.py`) dodatkowo kompresuje pliki i dopisuje do nazwy skrót treści; brakujący plik w `{% static %}` daje tam błąd 500, czego pilnuje `StaticFilesTests`. Lokalnie (`DEBUG=True`) działają zwykłe pliki, bez `collectstatic`.
- Zmienne środowiskowe: `DATABASE_URL`, `SECRET_KEY`, `DJANGO_ADMIN_URL`, dane Google OAuth (allauth).

## Testy

`python manage.py test core` (`core/tests.py`). Wywołania Yahoo w testach są mockowane (`yf.Ticker`, `fetch_dividend_events`, `refresh_many`). Nowa funkcja = nowa klasa testów w tym pliku.
