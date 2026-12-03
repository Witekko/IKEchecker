# Manage assets (admin)

- **Adres:** `/assets/manage/` (link w pasku bocznym tylko dla `is_staff`)
- **Widok:** `manage_assets_view` (`@user_passes_test(is_staff)`)
- **Szablon:** `manage_assets.html`
- **Serwisy:** `actions.update_assets_bulk`, `actions.sync_all_assets_metadata`, `db_selectors.get_all_assets`

## Po co

Poprawianie wspólnej tabeli `Asset`, z której korzystają wszyscy użytkownicy: ticker Yahoo, nazwa, typ, sektor, waluta. Tu trafiają poprawki po zgłoszeniach „Report a data issue” (`AssetFeedback`, przeglądane w panelu admina Django).

## Co jest na stronie

- „Manage Assets” + przycisk automatycznego uzupełnienia z Yahoo (POST `sync_yahoo`: dla każdego aktywa pobiera metadane).
- Tabela wszystkich aktywów z polami do edycji (typ i sektor z list `AssetType` / `AssetSector`), zapis zbiorczy (POST `save_changes`).

## Znane problemy

- Zwykły zalogowany użytkownik dostaje pętlę przekierowań (`ERR_TOO_MANY_REDIRECTS`) zamiast błędu 403 (B4 w [roadmap.md](../roadmap.md)).
- Stary wygląd (`h2.fw-bold`, `bg-dark`).
