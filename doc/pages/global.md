# Elementy wspólne (każda strona po zalogowaniu)

Układ: `base.html` (pasek boczny, główna treść `.main-content` > `.content-wrapper`, skrypty). Strona dziedziczy `{% extends 'base.html' %}`, swój CSS daje w `{% block extra_css %}`, treść w `{% block content %}`.

## Pasek boczny — `includes/sidebar.html`

- Od 1200 px rozwinięty, 768–1199 px same ikony, poniżej 768 px ukryty.
- Kolejno: logo, **Search /**, Dashboard, Assets, Dividends, Taxes, Settings, Import XTB; dla admina sekcja „Admin” z Manage assets.
- Na dole: **karta aktywnego portfela** (`includes/portfolio_menu.html`: przełączanie portfela, „All portfolios”, nowy portfel) i menu konta (profil, wylogowanie).
- Aktywna pozycja: `is-active` + `aria-current="page"` (zmienna `current` = nazwa URL).

## Telefon — `includes/mobile_topbar.html`, `includes/mobile_nav.html`

- Górny pasek: logo, przełącznik portfela, lupa wyszukiwarki, menu konta (ustawienia portfela, profil, wylogowanie).
- Dolna nawigacja: Dashboard, Assets, **Import** (zielony „+” na środku), Dividends, Taxes.

## Portfele i widok zbiorczy

- Przełączanie: POST `/portfolio/switch/<id>/` (`0` = „All portfolios”), zapis w sesji, powrót na dashboard.
- Widok zbiorczy: `includes/consolidated_selector.html` (na dashboardzie i Assets) — które portfele wchodzą do sumy (POST `/portfolio/toggle-consolidated/`). Waluta zawsze PLN.
- Nowy portfel: okno `includes/modals/create_portfolio.html` (nazwa, typ, waluta) → POST `/portfolio/create/`.

## Wyszukiwarka tickera — `includes/search_dialog.html`, `js/search.js`, `css/partials/search.css`

- Otwieranie: klawisz `/` na każdej stronie (poza polami tekstowymi), „Search /” w pasku bocznym, lupa na telefonie. Natywny `<dialog>`; na telefonie pełny ekran.
- **Zakres: tylko spółki użytkownika** (posiadane, sprzedane, z watchlisty), nie cała wspólna tabela `Asset`. Indeks pobierany raz przy pierwszym otwarciu (`/api/search/`), szukanie w przeglądarce (dokładny ticker > początek tickera > początek nazwy > początek słowa > zawiera).
- Lista: posiadane najpierw (wg wartości), przy pozycji wartość, gwiazdka przy obserwowanych, „Sold” przy sprzedanych.
- **Karta spółki:** nazwa, symbol, typ i sektor (`.chip`), gwiazdka watchlisty (POST `/api/watchlist/<symbol>/toggle/`), cena i zmiana dnia; „Your position” (ilość, średni koszt, wartość, udział, zwrot, pierwszy zakup) albo informacja, że jej nie ma w tym portfelu; „Dividends” (bursztynowy tytuł): stopa z 12 miesięcy, ostatnia dywidenda, najbliższy ex-date, otrzymane — z `/api/search/<symbol>/` (Yahoo raz na dobę).
- Klawiatura: strzałki, Enter = strona aktywa, Esc zamyka.

## Ogłoszenia — maskotka

- `Announcement` z panelu admina (`message` przyjmuje bezpieczny HTML, `is_active`). Context processor `active_announcement` daje aktywne, jeszcze niezamknięte przez użytkownika.
- `js/announcements.js` pokazuje je po kolei w dymku maskotki; „zamknij” → POST `/dashboard/api/announcement/<id>/dismiss/` (`UserAnnouncementRead`), każdy widzi ogłoszenie raz.
- Styl: `css/partials/announcement.css`.

## Komunikaty

Django `messages` jako alerty Bootstrapa nad treścią (sukces / ostrzeżenie / błąd). Klasa to `alert-<tag>`; `MESSAGE_TAGS` w `settings.py` zamienia `error` na `danger`, bo tak nazywa się błąd w Bootstrapie.

## Cookies i analityka

`includes/cookie_banner.html` + `js/cookie_banner.js`: zgoda zapisana w `localStorage` (`ike_cookie_consent_v1`), Google Consent Mode; GTM w `includes/gtm_head.html` / `gtm_body.html`.

## Drobne zachowania globalne (`js/core.js`)

- Szkielet strony (`#page-loader`) przy przejściu linkiem.
- Dymki w stylu aplikacji dla każdego `title` w `.content-wrapper`.
- Poświata pod kursorem na kartach (tylko mysz).
- Animowane tło z liniami wykresów (`#bg-chart-canvas`), nieruchome przy „ogranicz ruch”.
- Szczegóły stylu: [design.md](../design.md).
