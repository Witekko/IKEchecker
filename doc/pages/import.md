# Import XTB

- **Adres:** `/upload/` (w dolnej nawigacji na telefonie: zielony przycisk „+” pośrodku)
- **Widok:** `upload_view`
- **Szablon:** `upload.html`
- **Formularz:** `forms.UploadFileForm` (limit 5 MB, `MAX_UPLOAD_SIZE_MB`)
- **Serwis:** `services.process_xtb_file` → `importers/runner.process_import` → `XtbExcelNewImporter` / `XtbExcelOldImporter` / `XtbCsvImporter` + `XtbParser`

## Po co

Jedyna droga, którą większość danych trafia do aplikacji: raport „Cash operations” z XTB.

## Co jest na stronie

- Nagłówek „Import XTB”, informacja, do którego portfela trafi import („Into …”).
- Karta „Cash operations report”: opis („Upload the .xlsx or .csv export… Transactions that are already in the portfolio are recognised and not added twice.”), pole pliku (`.xlsx, .xls, .csv`), opcja „Remove manually added transactions in the date range of this file”, przycisk „Import file”.

## Co się dzieje po wysłaniu

1. Wybór importera po rozszerzeniu (xlsx: najpierw nowy format XTB, potem stary; csv).
2. Każdy wiersz: typ operacji → `Transaction.type`, data (UTC, dzień-pierwszy), kwota, ilość z komentarza (`OPEN BUY 1/1.3183 @ 194.00`), `xtb_id`, `Position ID`, symbol → `Asset` (nowe aktywa tworzone z metadanymi z Yahoo).
3. Duplikaty rozpoznawane po `xtb_id` (plus obejście różnicy ±1 między CSV a Excelem, ale nie w obrębie jednego pliku). Ponowny import tego samego pliku niczego nie dubluje.
4. Akcje przeniesione od innego brokera (tylko nowy format xlsx): nie mają zakupu w „Cash Operations”, więc importer czyta jeszcze arkusze „Open Positions” i „Closed Positions”. Pozycja akcji albo ETF-u z kosztem większym od zera, której zakupu (po `Position ID`) nie ma w portfelu, dostaje kupno `TRANSFER-<id>` i wpłatę `TRANSFER-IN-<id>` na tę samą kwotę. Gotówka się nie zmienia, akcje liczą się jako wniesiony kapitał. Koszt jest w walucie konta, tak jak w XTB (open positions: `Value − Gross Profit`; closed positions: `Purchase Value`). Data to „Open time (UTC)”. Moduł: `importers/transfers.py`.
5. Komunikat: „Success! Added: N transactions, already imported: M.” i ostrzeżenie z liczbą i powodami pominiętych wierszy (pierwsze 3). Po dopisaniu przeniesionych pozycji dochodzi zdanie „Shares transferred from another broker: N position(s)…”. Przekierowanie na dashboard.
6. Błąd w pliku (np. zły format) → czerwony komunikat z treścią dla użytkownika; nieoczekiwany wyjątek → ogólny komunikat, szczegóły w logu.

Szczegóły formatu i mapowania: [architecture.md → Import XTB](../architecture.md#import-xtb--servicesimporters).

## Przypadki brzegowe

- Wiersz „Total” na końcu eksportu i puste wiersze są pomijane bez ostrzeżenia.
- XTB dzieli jedno zlecenie na identyczne części (np. 1 + 1 + 0,2644 szt.) — każda jest osobną transakcją.
- Plik większy niż 5 MB → błąd formularza.
- Spółka, której Yahoo już nie zna (np. Virtus, `RAE.PL`, zdjęta z giełdy): aktywo powstaje z danymi z pliku, wiersze wchodzą normalnie; ceny z Yahoo dla niej nie będzie.
- Akcje z wydzielenia spółki (np. S2B.PL z podziału Synektika) mają w arkuszach pozycji koszt 0, więc nie są przeniesieniem; dochodzą z wiersza „spin-off” jak dotąd. Opcje w arkuszach pozycji też są pomijane.
- Akcje przeniesione, które ktoś wcześniej dodał ręcznie (kupno bez `xtb_id` albo `MAN-…`): import ich nie dubluje, tylko zgłasza wiersz w pominiętych.
- Gdy później wejdzie starszy raport z prawdziwym zakupem tej samej pozycji (ten sam `Position ID`), kupno i wpłata `TRANSFER-…` są usuwane, a zostaje prawdziwy zakup. Pozycje otwarte przed początkiem raportu z niepełną historią też zostaną uznane za przeniesione, dopóki nie wejdzie raport z ich zakupem.
- Opcje (`Option BTO / STC raw premium`) → typ `OPTION`, bez przypisanej spółki; kontrakt zostaje w komentarzu. Metoda: [architecture.md → Opcje](../architecture.md#opcje--optionspy).

## Testy

`XtbParserTests`, `XtbImportMatchingTests`, `XtbDateParsingTests`, `OptionImportTests`, `UnknownTickerImportTests`, `TransferredPositionsTests`, `UploadErrorMessageTests`, `UploadSizeLimitTests`, `UploadMessagesTests`.

## Do dopracowania

- Pomysł: „Data to: 1 Dec, 12:31” przy nazwie portfela — widać, że ostatni import nie objął najnowszych operacji.
