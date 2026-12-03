# Kolejne kroki, znane błędy, pomysły

Stan: 3 grudnia 2026, po wdrożeniu mapy spółek, wyszukiwarki i kalendarza dywidend (`main` = `9b217ea`). Po zrobieniu punktu przenieś go do „Zrobione” albo usuń i zaktualizuj opis strony w `pages/`.

## 1. Zaraz po wdrożeniu

- Sprawdzić log builda na Render: migracja `0016_dividend_events` i `collectstatic` bez błędów.
- Otworzyć `/dividends/` na produkcji: czy Yahoo odpowiada z serwera Render (jeśli nie, kalendarz pokaże „Dividend data from Yahoo is unavailable right now”).
- Ponownie zaimportować swoje pliki XTB: naprawa importu (B1) doda części zleceń, które wcześniej zostały uznane za duplikaty; niczego nie zdubluje.

## 2. Szybkie poprawki (małe, razem ok. pół sesji)

| # | Problem | Poprawka |
|---|---|---|
| B7 | Komunikaty błędów mają klasę `alert-error`, której Bootstrap nie zna — bez czerwonego tła | `MESSAGE_TAGS = {messages.ERROR: 'danger'}` w `settings.py` |
| B4 | `/assets/manage/` dla nie-admina: pętla przekierowań zamiast 403 | zamiast `user_passes_test` zwracać 403 (np. `PermissionDenied`) |
| B5 | Django 6 ignoruje `STATICFILES_STORAGE`, więc WhiteNoise nie kompresuje i nie hashuje plików | `STORAGES = {"staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"}, "default": ...}` + sprawdzić `collectstatic` (manifest nie wybacza brakujących plików); potem można zrezygnować z ręcznego `?v=N` |
| B8 | `/accounts/signup/` (allauth) wysyła formularz bez username do `/register/` → błąd | przekierować `/accounts/signup/` na `/register/` albo ujednolicić pola |
| — | `delete_transaction_view` usuwa przy GET | `@require_POST` + formularz z CSRF w szablonie (z `PLAN_POPRAWKI.md`, krok 1 — zostawione do zrobienia samodzielnie) |
| — | Spin-off tworzy `Asset(type=...)`, a pole to `asset_type` | poprawić przed odkryciem kafelka „Corporate Action” |

## 3. Funkcje z planu odświeżenia (kolejność proponowana)

1. **#1 Pierścień limitu IKE** (wysoki priorytet, mało pracy) — na dashboardzie: wpłaty netto w roku (DEPOSIT − WITHDRAWAL, tylko portfele IKE) / limit roku. Limity w `core/config.py` (`IKE_LIMITS = {2025: 26019, 2026: 28260}`), nie na sztywno w kodzie. Tekst: „zostało X zł, Y dni, ≈ Z zł tygodniowo”. Demo ma 21 500 zł (76%), więc od razu widać efekt.
2. **#4 Tryb prywatności** — przycisk w górnym pasku / pasku bocznym, klasa `body.privacy` rozmywa `.num`, stan w `localStorage`. Przydatne przy nagrywaniu i pokazywaniu ekranu.
3. **#7 Kamienie milowe** — model `Achievement(user, code, unlocked_at)`; sprawdzanie po imporcie i przy wejściu na dashboard; pierwsza pula: pierwsza transakcja, pierwsza dywidenda, 1 000 zł dywidend, 10 000 zł wartości, 1 / 3 / 5 lat inwestowania, 100% limitu IKE. Toast + lista na profilu.
4. **#3 Wycieczka po demo** (na końcu, bo opisuje gotowe ekrany) — po `/demo-login/` flaga `?tour=1`, 4 kroki (wartość → limit IKE → dywidendy → PIT-38), maskotka jako przewodnik, „Skip” zawsze widoczne.
5. **#9 Mozaika dashboardu** — użytkownik sam układa karty (SortableJS albo GridStack.js, bez Reacta), układ zapisany per użytkownik; wymaga zamiany kart w samodzielne widgety i przerysowania wykresów po przesunięciu. 1–2 sesje.
6. **#10 Wrapped („Year in review”)** — odłożone (przy dwóch użytkownikach mało sensu); `PerformanceCalculator.calculate_metrics` już przyjmuje zakres dat.

Drobne dodatki:
- „Data to: 1 Dec, 12:31” przy nazwie portfela — widać, że ostatni import nie objął najnowszych operacji.

## 4. Później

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
