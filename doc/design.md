# Styl: Ledger Night

Ciemny, „księgowy” wygląd: dużo powietrza, liczby w kroju monospace, kolor tylko tam, gdzie coś znaczy. Kierunek jest **zamknięty**: dopracowujemy szczegóły, nie wymyślamy nowego stylu. Nowe elementy składamy z istniejących tokenów i komponentów.

## Zasady kolorów (najważniejsze)

| Kolor | Token | Znaczy | Nigdy |
|---|---|---|---|
| Zielony | `--gain` | zysk, wzrost, główny przycisk (CTA), aktywny element menu | dekoracja, tło „dla ozdoby” |
| Czerwony | `--loss` | strata, spadek | ostrzeżenia niezwiązane z wynikiem |
| Bursztyn | `--dividend` | **wszystko, co dotyczy dywidend** (kwoty, słupki, plakietka DIV) | inne rzeczy (np. gwiazdka watchlisty jest biała, nie bursztynowa) |
| Niebieski | `--info` | kupno (plakietka BUY), porównanie z S&P 500 | |
| Szarości | `--text`, `--text-2`, `--muted`, `--line`, `--line-strong` | reszta: opisy, etykiety, ramki, wartości neutralne | |

- **Nie sam kolor:** zmiana zawsze ma strzałkę ▲/▼ i znak `+`/`−` (filtry `arrow`, `signed`, `tone` w `ui_format.py`; klasy `.delta.is-up / .is-down / .is-flat`). Zero jest szare.
- Przepływy gotówki (kupno = minus) są neutralne, nie czerwone. Podatki neutralne.
- Dymki i poświata pod kursorem są szare, bo zieleń znaczy zysk.

## Tokeny (`static/css/tokens.css`)

- **Tła:** `--bg` (strona), `--surface` (karty), `--surface-2` (elementy w kartach, dymki), `--surface-3` (tory wykresów, pola), `--bg-raised` (sidebar).
- **Tekst:** `--text`, `--text-2` (opisy), `--muted` (etykiety; kontrast 6,8:1 na `--surface`).
- **Akcenty:** `--gain`, `--loss`, `--dividend`, `--info` + warianty `-soft`, `-line`, `-rgb` (do `rgba(var(--x-rgb), a)`).
- **Wykresy:** `--chart-invested` (linia wpłat, przerywana), `--chart-sp500`, `--chart-acwi`, `--chart-inflation`; kategorie alokacji `--cat-1..4` + `--cat-other` (paleta sprawdzona walidatorem: bez zieleni, czerwieni i bursztynu mieszczą się 4 odcienie, reszta jako „Other”).
- **Mapa cieplna:** `--heat-up-2`, `--heat-up-1`, `--heat-0`, `--heat-down-1`, `--heat-down-2`.
- **Kształty:** `--radius-sm` 10 px (przyciski, pola), `--radius-md` 14 px (kafelki), `--radius-lg` 20 px (karty), `--radius-pill`.
- **Odstępy:** siatka 4 px.
- Bootstrap jest zmapowany na tokeny w `bootstrap-theme.css` (zmienne `--bs-*`), więc `btn-success`, `text-success` itd. dają kolory Ledger Night.

## Typografia

- **Inter** — interfejs (`--font-ui`), bazowo 14 px.
- **Space Grotesk** — tytuły stron i sekcji (`--font-display`, `.page-header__title`, `.section-title`).
- **JetBrains Mono** — **każda liczba** (`.num`, `--font-num`, cyfry tabelaryczne). Kwoty: część całkowita jasna, grosze i waluta w `--muted` (`money_int`, `money_frac`, `.money-cur`).
- Fonty z Fontsource przez jsDelivr (ten sam CDN co Bootstrap), z polskimi znakami. Pola formularzy 16 px na telefonie (iOS nie powiększa strony).

## Układ

- **Komputer ≥ 1200 px:** pasek boczny rozwinięty (ikony + etykiety), treść obok.
- **768–1199 px:** pasek boczny tylko z ikonami.
- **Telefon < 768 px:** górny pasek (logo, przełącznik portfela, lupa wyszukiwarki, konto) i dolna nawigacja (Dashboard, Assets, Import — zielony przycisk na środku, Dividends, Taxes); safe-area dla notcha.
- Strony nie mogą przewijać się w bok przy 390 px.
- Nagłówek strony: `.page-header` (data / tytuł / meta + akcje po prawej, np. przełącznik okresów).

## Komponenty (CSS)

| Klasa | Gdzie | Uwagi |
|---|---|---|
| `.value-card` | dashboard, assets | wartość portfela (52 px, 38 px na telefonie), pigułka zmiany dnia, KPI (`.kpi`) |
| `.stat-tiles` / `.stat-tile` (+ `__label`, `__value`, `__sub`, `__link`) | dashboard, assets, dividends | rząd 4 kafelków (2 na węższych) |
| `.card`, `.chart-card` | wszędzie | karty sekcji; tytuł `.section-title`, podtytuł `.section-sub` |
| `.segmented` / `.segmented__item` | przełączniki (okresy, PLN/%, Today/Total return, Asset/Sector/Type) | aktywny = zielone tło |
| `.chip` | neutralna etykieta (np. „Tax-free account (IKE)”, typ i sektor w wyszukiwarce) | |
| `.tx-badge` (`--buy`, `--div`) | typ transakcji, status dywidendy | BUY niebieski, DIV bursztyn, reszta neutralna |
| `.delta` + `.is-up/.is-down/.is-flat`, `.delta-pill` | zmiany | zawsze ze znakiem i strzałką |
| `.text-dividend` | kwoty dywidend | |
| `.skeleton` (+ `sk-w-*`, `sk-h-*`) | szkielety do czasu danych z API | |
| `.empty-state` | pusty stan zamiast pustych wykresów i tabel | |
| `.market-strip` / `.market-chip` | pasek indeksów na dashboardzie | |

## Wykresy

- Chart.js; kolory, font i dymki z tokenów przez `static/js/theme.js` (`Theme.color('--gain')`, `Theme.rgba('--gain-rgb', a)`).
- Linia wartości `--gain` z gradientem, wpłaty przerywaną `--chart-invested`, siatka `--line`, oś Y po prawej w JetBrains Mono, legenda w HTML pod wykresem.
- Mapa spółek (treemap) i kalendarz dywidend to czysty JS/CSS, nie Chart.js.
- `prefers-reduced-motion`: bez animacji wykresów.

## Dymki, poświata, tło

- **Dymki:** każdy atrybut `title` w treści strony (`.content-wrapper`) pokazuje dymek Bootstrapa w stylu aplikacji (tło `--surface-2`, szara ramka, 12 px). Tworzone przy pierwszym najechaniu (`core.js`); opcji `selector` Bootstrapa 5.3.0 nie używamy, bo jej dymki nie chowają się. Pasek boczny i górny pasek mają zwykłe podpowiedzi przeglądarki.
- **Poświata:** karty (`.card`, `.chart-card`, `.value-card`, `.stat-tile`) lekko się rozjaśniają pod kursorem (szara, tylko mysz; `core.js` + `.has-glow` w `components.css`).
- **Tło:** animowane, bardzo delikatne linie „wykresów” na canvasie `#bg-chart-canvas` (`core.js`), na stronie startowej i w aplikacji; przy „ogranicz ruch” jedna nieruchoma klatka.

## Dostępność

- Kontrast tekstu ≥ 4,5:1 (pary tekstowe 5,8–16,5:1).
- Kolor nigdy jako jedyny nośnik informacji (▲/▼, znak, etykieta).
- Elementy z dymkiem, na które warto wejść klawiaturą, mają `tabindex="0"` i `:focus-visible` (zielony obrys 2 px).
- Szkielety mają `aria-busy`; okna to natywny `<dialog>`; listy wyników mają role ARIA (combobox/listbox).
- `prefers-reduced-motion` respektowane w animacjach.

## Zasady pracy z CSS/JS

- **Bez stylów inline w szablonach** (`style="..."`) i bez bloków `<style>`. Wyjątek: geometria ustawiana z JS (`el.style.height = ...`) i snippet GTM.
- Kolejność CSS: `tokens.css` → `bootstrap-theme.css` → `main.css` → `components.css` → `layout.css` → `pages/<strona>.css` (przez `{% block extra_css %}`) / `partials/<element>.css`.
- Kolory tylko z tokenów, nie literały.
- JS: jeden plik na stronę/funkcję w `static/js/`, IIFE lub `DOMContentLoaded`, bez bundlera; dane z serwera przez `json_script` („data islands”) albo API.
- Po zmianie pliku statycznego podbij `?v=N` tam, gdzie jest dołączany.
- Pliki w repo mają końce linii CRLF.
