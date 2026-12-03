# IKE Tracker — dokumentacja

Ten folder opisuje aplikację tak, żeby osoba (albo Claude) bez wcześniejszego kontekstu mogła zacząć pracę: co jest na każdej stronie, skąd biorą się liczby, w jakim stylu to jest zrobione i co planujemy dalej.

**Zasada:** kiedy zmieniasz stronę, zmień też jej opis w `doc/pages/`. Dokumentacja ma nadążać za kodem; jeśli coś się nie zgadza, wiążący jest kod, a opis trzeba poprawić.

Stan opisu: 3 grudnia 2026 (po scaleniu `feature/refresh-features`, commit `9b217ea`).

## Od czego zacząć

| Plik | Co tam jest |
|---|---|
| [architecture.md](architecture.md) | Modele, przepływ danych, serwisy i metody liczenia (TWR, MWR, FIFO, podatki, dywidendy), API, cache, demo, wdrożenie, testy |
| [design.md](design.md) | Styl „Ledger Night”: tokeny, zasady kolorów, typografia, komponenty CSS, wykresy, dymki, dostępność |
| [roadmap.md](roadmap.md) | Kolejne kroki, znane błędy i pomysły |
| [pages/](pages/) | Jedna strona aplikacji = jeden plik |

## Aplikacja w skrócie

IKE Tracker to aplikacja Django do śledzenia portfela inwestycyjnego, nastawiona na konta IKE/IKZE w XTB. Użytkownik importuje raport „Cash operations” z XTB (xlsx/csv), a aplikacja liczy wartość portfela, zyski, TWR/MWR, dywidendy i podatki, z cenami i kursami walut z Yahoo Finance.

- **Użytkownicy:** kilka osób (na razie 2) i publiczne konto demo (`/demo-login/`, dane resetowane przy każdym wejściu).
- **Język interfejsu:** angielski. Komentarze w kodzie i dokumentacja: polski.
- **Waluta i liczby:** kropka dziesiętna, spacja jako separator tysięcy (`28 908.84 PLN`).

## Technologie

- Python 3.12+, **Django 6.0**, django-allauth (logowanie e-mailem i Google)
- Pandas / NumPy (import, historia portfela), **yfinance 1.0** (ceny, kursy, metadane, dywidendy), feedparser (wiadomości z Google News RSS)
- Frontend bez frameworka: szablony Django, **Bootstrap 5.3.0**, **Chart.js**, czysty JS (bez bundlera), ikony z `static/img/icons.svg` (+ resztki Font Awesome 6 na starszych ekranach)
- Baza: SQLite lokalnie, PostgreSQL na produkcji (`DATABASE_URL`)
- Produkcja: **Render** (`build.sh`: instalacja, `collectstatic`, `migrate`), statyczne pliki przez WhiteNoise

## Mapa stron

| Strona | URL | Widok (`core/views.py`) | Szablon | Opis |
|---|---|---|---|---|
| Strona startowa + logowanie | `/` | allauth `LoginView` | `login.html` w `base_landing.html` | [pages/landing.md](pages/landing.md) |
| Rejestracja | `/register/` | `register_view` | `register.html` | [pages/landing.md](pages/landing.md) |
| Demo | `/demo-login/` | `demo_login_view` | — (przekierowanie) | [pages/landing.md](pages/landing.md) |
| Dashboard | `/dashboard/` | `dashboard_view` + `dashboard_data_api` | `dashboard.html` | [pages/dashboard.md](pages/dashboard.md) |
| Aktywa (Holdings) + watchlista | `/assets/` | `assets_list_view` | `assets_list.html` | [pages/assets.md](pages/assets.md) |
| Szczegóły aktywa | `/asset/<symbol>/` | `asset_details_view` | `asset_details.html` | [pages/asset-details.md](pages/asset-details.md) |
| Dywidendy (+ kalendarz) | `/dividends/` | `dividends_view` + `dividend_calendar_api` | `dividends.html` | [pages/dividends.md](pages/dividends.md) |
| Podatki | `/taxes/` | `taxes_view` | `taxes.html` | [pages/taxes.md](pages/taxes.md) |
| Import XTB | `/upload/` | `upload_view` | `upload.html` | [pages/import.md](pages/import.md) |
| Ustawienia portfela | `/portfolio/settings/` | `portfolio_settings_view` | `portfolio_settings.html` | [pages/portfolio-settings.md](pages/portfolio-settings.md) |
| Profil + konto | `/profile/`, `/accounts/...` | `profile_view`, allauth | `profile.html`, `account/*.html` | [pages/profile.md](pages/profile.md) |
| Zarządzanie aktywami (admin) | `/assets/manage/` | `manage_assets_view` | `manage_assets.html` | [pages/manage-assets.md](pages/manage-assets.md) |
| Elementy wspólne: menu, wyszukiwarka `/`, przełącznik portfela, ogłoszenia, cookies | każda strona | różne | `base.html`, `includes/*` | [pages/global.md](pages/global.md) |

Panel admina Django jest pod adresem z `DJANGO_ADMIN_URL` (domyślnie `management-portal-secure/`); tam dodaje się ogłoszenia (`Announcement`) i przegląda zgłoszenia błędów danych (`AssetFeedback`).

## Gdzie co leży

```
core/
  models.py              modele (Portfolio, Asset, Transaction, DividendEvent, Watchlist, ...)
  views.py               wszystkie widoki i API (cienkie: logika w services/)
  config.py              stałe: benchmarki, indeksy na pasku rynku, waluty, inflacja, reguły tickerów XTB -> Yahoo
  services/              logika biznesowa (opis: architecture.md)
  services/importers/    import plików XTB
  management/commands/   reset_demo (dane konta demo)
  templates/             strony; includes/ = części wspólne
  templatetags/ui_format.py  filtry formatowania liczb (money_int, money_frac, signed, tone, arrow, ...)
  static/css/            tokens.css -> bootstrap-theme.css -> main.css -> components.css -> layout.css, pages/*, partials/*
  static/js/             jeden plik na stronę/funkcję, bez bundlera
  tests.py               testy (python manage.py test core)
ike_tracker/             settings.py, urls.py
build.sh                 build na Render
```

## Uruchomienie lokalne

```
.venv\Scripts\python.exe manage.py migrate
.venv\Scripts\python.exe manage.py runserver
.venv\Scripts\python.exe manage.py test core
```

- Po zmianach w modelach: `makemigrations`, potem `migrate` (Render robi `migrate` sam przy wdrożeniu).
- Do testów na danych demo bez ruszania własnej bazy: ustaw `DATABASE_URL=sqlite:///ścieżka/do/kopii.sqlite3`.
- Konto demo lokalnie: wejdź na `/demo-login/` (tworzy i resetuje `demo_user`).
- Folder `data/` (prywatne eksporty XTB) jest w `.gitignore` i nie może trafić do repozytorium (repo jest publiczne).
