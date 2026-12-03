# Portfolio settings

- **Adres:** `/portfolio/settings/` (pasek boczny: „Settings”; na telefonie menu konta w górnym pasku)
- **Widoki:** `portfolio_settings_view` (kilka akcji POST rozróżnianych nazwą przycisku), `delete_transaction_view` (`/settings/delete-transaction/<id>/`), `corporate_action_spinoff_view` (`/settings/corporate-action/spinoff/`)
- **Szablon:** `portfolio_settings.html`
- **JS:** `forms.js` (pola okna „Add transaction” zależne od typu)
- **Serwisy:** `actions.add_manual_transaction`, `forms.PortfolioSettingsForm`
- Niedostępne w widoku „All portfolios” (przekierowanie z komunikatem).

## Po co

Zarządzanie jednym portfelem: ręczne transakcje, nazwa/waluta/typ, czyszczenie i usuwanie.

## Co jest na stronie

1. **Kafelki akcji:**
   - **Add Transaction** — okno: typ (kupno, sprzedaż, wpłata, dywidenda…), data i godzina, symbol, ilość, cena, kwota, „auto deposit” (od razu dopisuje wpłatę na zakup). POST `manual_add`.
   - **Health Check** — „Coming Soon” (wyszarzony).
   - **Clear Data** — usuwa wszystkie transakcje portfela (potwierdzenie `confirm`). POST `clear_transactions`.
   - **Corporate Action (spin-off)** — kafelek jest zakomentowany w szablonie; okno i widok istnieją (wydzielenie spółki: parytet, podział kosztu %, data graniczna).
2. **General Settings** — formularz portfela (nazwa, waluta, typ STANDARD/IKE/IKZE). POST `save_settings`.
3. **Danger Zone** — usunięcie portfela (podwójne ostrzeżenie). POST `delete_portfolio`.
4. **Ostatnie transakcje** — 20 najnowszych.

## Styl

Strona w dużej części w starym wyglądzie: kafelki `operation-card` z ikonami Font Awesome i klasami `bg-dark`, `border-secondary`. Przy przeróbce: `.card`, `.section-title`, ikony z `icons.svg`.

## Znane problemy

- `delete_transaction_view` usuwa transakcję także przy żądaniu GET (powinno być tylko POST, jak inne akcje zmieniające dane) — zadanie z `PLAN_POPRAWKI.md`, krok 1.
- `corporate_action_spinoff_view` tworzy `Asset` z polem `type`, którego model nie ma (pole nazywa się `asset_type`) — przy nowym symbolu skończy się błędem. Dlatego kafelek jest ukryty; przed odkryciem trzeba to poprawić.
- „Clear Data” i „Delete portfolio” działają od razu po `confirm()`, bez cofnięcia.
