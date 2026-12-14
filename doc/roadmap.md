# Kolejne kroki, znane błędy, pomysły

Stan: 10 grudnia 2026, po szybkich poprawkach, imporcie opcji i pierścieniu limitu IKE (na `main`). Po zrobieniu punktu przenieś go do „Zrobione” albo usuń i zaktualizuj opis strony w `pages/`.

## 1. Zaraz po wdrożeniu

- Sprawdzić log builda na Render: migracje `0016_dividend_events`, `0017_option_transactions` i `collectstatic` bez błędów.
- Po wdrożeniu B5: w źródle strony pliki CSS mają w nazwie skrót (np. `tokens.fcf355226652.css`). Jeśli tak, ręczne `?v=N` można przestać podbijać i usunąć regułę z `CLAUDE.md`.
- Otworzyć `/dividends/` na produkcji: czy Yahoo odpowiada z serwera Render (jeśli nie, kalendarz pokaże „Dividend data from Yahoo is unavailable right now”).
- Ponownie zaimportować swoje pliki XTB: naprawa importu (B1) doda części zleceń, które wcześniej zostały uznane za duplikaty; niczego nie zdubluje.

## 2. Szybkie poprawki

Wszystkie zrobione 10 grudnia 2026 (patrz „Zrobione”).

## 3. Funkcje z planu odświeżenia (kolejność proponowana)

1. **#4 Tryb prywatności** — przycisk w górnym pasku / pasku bocznym, klasa `body.privacy` rozmywa `.num`, stan w `localStorage`. Przydatne przy nagrywaniu i pokazywaniu ekranu.
2. **#7 Kamienie milowe** — model `Achievement(user, code, unlocked_at)`; sprawdzanie po imporcie i przy wejściu na dashboard; pierwsza pula: pierwsza transakcja, pierwsza dywidenda, 1 000 zł dywidend, 10 000 zł wartości, 1 / 3 / 5 lat inwestowania, 100% limitu IKE. Toast + lista na profilu.
3. **#3 Wycieczka po demo** (na końcu, bo opisuje gotowe ekrany) — po `/demo-login/` flaga `?tour=1`, 4 kroki (wartość → limit IKE → dywidendy → PIT-38), maskotka jako przewodnik, „Skip” zawsze widoczne.
4. **#9 Mozaika dashboardu** — użytkownik sam układa karty (SortableJS albo GridStack.js, bez Reacta), układ zapisany per użytkownik; wymaga zamiany kart w samodzielne widgety i przerysowania wykresów po przesunięciu. 1–2 sesje.
5. **#10 Wrapped („Year in review”)** — odłożone (przy dwóch użytkownikach mało sensu); `PerformanceCalculator.calculate_metrics` już przyjmuje zakres dat.

Drobne dodatki:
- „Data to: 1 Dec, 12:31” przy nazwie portfela — widać, że ostatni import nie objął najnowszych operacji.

## 4. Później

- **Opcje:** wycena otwartych opcji z Yahoo (dziś po koszcie) i dokładne łączenie kupna ze sprzedażą na podstawie arkusza „Closed Positions”, który podaje wolumen. Ma sens dopiero, gdy opcje będą trzymane dłużej niż kilka dni.
- **Pro mode (Etap 5):** wybór spółek oparty na metodologii naukowej, nie tylko gęstszy widok. Najpierw zbieranie danych o spółkach, sprawdzenie strony prawnej (rekomendacje — KNF/MAR). Widok: przełącznik Standard / Pro w profilu (zapis w modelu użytkownika), gęsta tabela w JetBrains Mono, skróty klawiszowe; te same tokeny Ledger Night.
- **Porządki techniczne** (z `PLAN_POPRAWKI.md`): osobne konto demo dla odwiedzającego (dziś wspólne), liczenie cen w tle (pierwsze wejście w demo ~7,5 s), `UniqueConstraint` i `transaction.atomic` w imporcie, konkretne wyjątki zamiast `except:`, CI (GitHub Actions + ruff), README z linkiem do demo i zrzutami, podział `views.py`.
- **Dokończenie wyglądu na starych ekranach:** Portfolio settings, Profile, Manage assets, kafelki na stronie aktywa i okno zgłoszenia (dziś `bg-dark`, `h4/h5`, Font Awesome) → `.card`, `.section-title`, `.stat-tile`, ikony z `icons.svg`; potem można usunąć Font Awesome.
- **Strona startowa:** lżejsza (mniej klatek `.webp`) i klatki w nowym wyglądzie.
- **Bootstrap 5.3.0 → nowsza 5.3.x** (m.in. naprawiony `selector` w dymkach) — po sprawdzeniu, że nic się nie rozjeżdża.

## Poza zakresem (decyzje)

- Nowe kierunki wyglądu — Ledger Night zostaje.
- Persony w demo (#2), skrót Ctrl+K (#8 — jest `/`), przewijanie po wykresie (#9 z pierwotnej listy).

## Zrobione (grudzień 2026)

- Odświeżenie wyglądu Ledger Night (kroki 0–8).
- Naprawa importu XTB: B1 (gubione części zleceń), B2 (licznik pominiętych wierszy), B3 (daty dzień-pierwszy).
- Dane demo 2026, mapa spółek (#5), wyszukiwarka tickera z dywidendami i watchlistą, dane dywidend z Yahoo (`DividendEvent`), kalendarz dywidend (#6), tło z wykresami w aplikacji, poświata pod kursorem, dymki w stylu aplikacji.
- Szybkie poprawki: B4 (403 na `/assets/manage/`), B5 (WhiteNoise: kompresja i skrót treści w nazwie pliku), B7 (czerwone komunikaty błędów), B8 (jedna rejestracja), usuwanie transakcji tylko przez POST, spin-off zapisuje `asset_type`, B9 (w portfelu USD spółki z USA są w „Global Stocks”, nie „GPW Stocks”).
- Import opcji z XTB (typ `OPTION`, wynik w zrealizowanym zysku i PIT-38) i mały pierścień limitu IKE (#1).
- Import spółek, których Yahoo nie zna albo gdy Yahoo nie odpowiada (wcześniej błąd `NOT NULL constraint failed: core_asset.name` i pominięte wiersze); „Auto-fill from Yahoo” nie zmienia już typów spółek na „Other” przy awarii Yahoo.
- Dymek wykresu alokacji na dashboardzie: waluta portfela (nie zawsze PLN) i dymek nad wszystkim, nieucinany.
- Akcje przeniesione od innego brokera: import dopisuje je z arkuszy „Open Positions” / „Closed Positions” (kupno + wpłata tej samej kwoty, bez wpływu na limit IKE).
- Wiadomości dla spółek spoza GPW (wcześniej zawsze pusta sekcja News przez błąd w `news.py`).
