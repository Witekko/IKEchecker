# Taxes

- **Adres:** `/taxes/`
- **Widok:** `taxes_view` (w widoku „All portfolios” przekierowuje na dashboard z komunikatem)
- **Szablon:** `taxes.html`
- **CSS:** `pages/taxes.css`
- **JS:** `taxes.js` (symulator wypłaty z IKE)
- **Serwis:** `taxes.get_taxes_context` → `_calculate_ike_tax_shield` (IKE/IKZE) albo `_calculate_standard_tax_report` (konto zwykłe)

## Po co

- Konto zwykłe: ile podatku z PIT-38 wychodzi za każdy rok.
- IKE/IKZE: ile podatku oszczędzasz, trzymając pieniądze w IKE, i ile kosztowałaby wcześniejsza wypłata.

Strona ma dwa zupełnie różne warianty zależnie od `Portfolio.portfolio_type`.

## Wariant IKE / IKZE

- Nagłówek: „What leaving the IKE early would cost”, po prawej `.chip` „Tax-free account (IKE)”.
- **Estimated tax shield:** 19% od bieżącego zysku portfela — podatek, którego nie płacisz, dopóki pieniądze są w IKE.
- **Early exit simulator:** pole kwoty + suwak (0 … wartość portfela). Pokazuje: wkład (bez podatku), zysk (opodatkowany), podatek 19%, wypłatę netto. Liczy `taxes.js` proporcjonalnie do udziału zysku w wartości.

## Wariant konto zwykłe (PIT-38)

- Nagłówek: „Capital gains and dividend tax for PIT-38. Values in …” (waluta portfela; konto USD pokazuje USD, do PIT trzeba przeliczyć po kursie NBP)
- **Yearly summary (PIT-38):** per rok: wynik ze sprzedaży, odliczona strata, podstawa, podatek 19%, dywidendy brutto, podatek pobrany u źródła, dopłata (19% brutto − pobrany), razem do zapłaty.
- **Sales (FIFO):** lista sprzedaży z kosztem FIFO i wynikiem. Są tu też rozliczone opcje (np. `MSFT C500`): koszt = zapłacona premia. Wynik opcji łączy się z wynikiem akcji, bo instrumenty pochodne idą do tego samego PIT-38.
- Strata: odliczana do 5 lat wstecz, maks. 50% pierwotnej straty w roku ([architecture.md](../architecture.md#podatki--taxespy)).

## Styl

Podatki neutralnie (nie zielono, nie czerwono); wynik ze sprzedaży ze znakiem i kolorem; dywidendy bursztynem. Symulator: bez czerwieni dla podatku i zieleni dla wypłaty (to nie zysk/strata).

## Uwaga merytoryczna

To szacunek, nie porada podatkowa: nie uwzględnia m.in. różnic kursowych NBP z dnia poprzedzającego transakcję ani zasad wypłaty z IKE po 60. roku życia (wtedy bez podatku).

## Testy

`PortfolioCalculatorTests` (FIFO), `OptionImportTests.test_tax_report_includes_options`, `StateChangingViewsRequirePostTests.test_taxes_requires_login`.
