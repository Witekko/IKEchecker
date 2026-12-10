# Portfolio settings

- **Adres:** `/portfolio/settings/` (pasek boczny: „Settings”; na telefonie menu konta w górnym pasku)
- **Widoki:** `portfolio_settings_view` (kilka akcji POST rozróżnianych nazwą przycisku), `delete_transaction_view` (`/settings/delete-transaction/<id>/`, tylko POST), `corporate_action_spinoff_view` (`/settings/corporate-action/spinoff/`)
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

Listy transakcji na stronie nie ma, więc nie ma też przycisku usuwania pojedynczej transakcji: widok `delete_transaction_view` działa, ale nic do niego nie prowadzi. Widok przekazuje do szablonu `recent_transactions` (20 najnowszych), których szablon dziś nie pokazuje.

## Styl

Strona w dużej części w starym wyglądzie: kafelki `operation-card` z ikonami Font Awesome i klasami `bg-dark`, `border-secondary`. Przy przeróbce: `.card`, `.section-title`, ikony z `icons.svg`.

## Znane problemy

- Spin-off działa (`SmallFixesTests`), ale kafelek jest nadal ukryty; przed odkryciem trzeba dodać nowej spółce ticker Yahoo i typ z metadanych (dziś zawsze `STOCK`, bez tickera, więc bez ceny).
- „Clear Data” i „Delete portfolio” działają od razu po `confirm()`, bez cofnięcia.
