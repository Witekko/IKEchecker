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
4. Komunikat: „Success! Added: N transactions, already imported: M.” i ostrzeżenie z liczbą i powodami pominiętych wierszy (pierwsze 3). Przekierowanie na dashboard.
5. Błąd w pliku (np. zły format) → czerwony komunikat z treścią dla użytkownika; nieoczekiwany wyjątek → ogólny komunikat, szczegóły w logu.

Szczegóły formatu i mapowania: [architecture.md → Import XTB](../architecture.md#import-xtb--servicesimporters).

## Przypadki brzegowe

- Wiersz „Total” na końcu eksportu i puste wiersze są pomijane bez ostrzeżenia.
- XTB dzieli jedno zlecenie na identyczne części (np. 1 + 1 + 0,2644 szt.) — każda jest osobną transakcją.
- Plik większy niż 5 MB → błąd formularza.
- Spółka, której Yahoo już nie zna (np. Virtus, `RAE.PL`, zdjęta z giełdy): aktywo powstaje z danymi z pliku, wiersze wchodzą normalnie; ceny z Yahoo dla niej nie będzie.
- Opcje (`Option BTO / STC raw premium`) → typ `OPTION`, bez przypisanej spółki; kontrakt zostaje w komentarzu. Metoda: [architecture.md → Opcje](../architecture.md#opcje--optionspy).

## Testy

`XtbParserTests`, `XtbImportMatchingTests`, `XtbDateParsingTests`, `OptionImportTests`, `UnknownTickerImportTests`, `UploadErrorMessageTests`, `UploadSizeLimitTests`, `UploadMessagesTests`.

## Do dopracowania

- Pomysł: „Data to: 1 Dec, 12:31” przy nazwie portfela — widać, że ostatni import nie objął najnowszych operacji.
