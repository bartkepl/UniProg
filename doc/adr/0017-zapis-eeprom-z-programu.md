# 0017. Zapis EEPROM FT232H z programu: cały obraz ze wzorca

**Stan:** przyjęta · **Data:** 2026-12-03
**Dotyczy:** app, doc

## Kontekst

- WF-04 wymaga zapisu i weryfikacji EEPROM FT232H przez program. Pierwotny opis (`doc/app/sprzet.md`, rozdz. 6) zakładał obraz budowany na bazie odczytu: `FtdiEeprom.sync()`, zmiana wybranych pól przez `set_property`, modyfikacja bajtów 0x00–0x01, suma kontrolna i zapis.
- Uruchomienie płytki UP000001 wykazało, że obraz zawiera bajty nieopisane przez producenta (0x5C, 0x5D, 0x8A), od których zależą napięcia wewnętrznych regulatorów FT232H (specyfikacja rozdz. 6, karta uruchomienia U2). Obraz z wartościami 0x00 w tych miejscach podnosi VCORE do granicy wartości maksymalnej.
- Wzorzec programu (`ft_eeprom.build_image`) jest identyczny bajt w bajt z obrazem zapisanym przez FT_PROG dla ustawień ze specyfikacji (porównanie z kopią EEPROM płytki UP000001, 2026-12-03).
- pyftdi udostępnia zapis całego obrazu (`Ftdi.overwrite_eeprom`, 93C56 — 256 B, 128 słów) oraz zapis z uzupełnieniem sumy kontrolnej (`Ftdi.write_eeprom`), który zapisuje także słowo sumy kontrolnej na podstawie bieżącej zawartości.
- FT232H wczytuje EEPROM wyłącznie przy enumeracji. Reset urządzenia przez libusb z WinUSB nie wywołuje ponownej enumeracji.

## Rozważane warianty

1. **Obraz na bazie odczytu z modyfikacją pól** (pierwotny opis) — zachowuje zawartość spoza pól wzorca, w tym błędne bajty nieopisane, jeśli pamięć była zapisana innym narzędziem; nie naprawia stanu z kroku U2.
2. **Cały obraz ze wzorca** z numerem seryjnym podanym przez użytkownika — wynik deterministyczny, równy obrazowi FT_PROG; bajty nieopisane zawsze poprawne.
3. **Zapis wybranych pól przez `FtdiEeprom`** — zależny od obsługi pól FT232H w pyftdi (0x00–0x01 niedostępne), bez kontroli bajtów nieopisanych.

## Decyzja

Wariant 2.

- Zapis: `ft_eeprom.build_image(numer)` → `Ftdi.overwrite_eeprom(obraz, dry_run=False)` w sesji GPIO (transfery sterujące, niezależne od trybu MPSSE) → odczyt i porównanie bajt po bajcie. Niezgodność podaje adresy różniących się bajtów.
- Przed zapisem program odczytuje bieżącą zawartość i zapisuje ją jako kopię `%LocalAppData%\Uniprog\eeprom-backup\eeprom-<numer>-<data>-<czas>.bin`; błąd zapisu kopii przerywa operację.
- Zapis obrazu z pliku (przywrócenie kopii): dopuszczony tylko dla obrazu 256 B, niepustego, z poprawną sumą kontrolną i bajtami 0x5C, 0x5D, 0x8A zgodnymi z obrazem FT_PROG (`ft_eeprom.file_refusal`).
- Numer seryjny: domyślnie bieżący, gdy ma format `UP` + 6 cyfr; w przeciwnym razie kolejny wolny na podstawie numerów znanych z ustawień i listy urządzeń. Ustawienia płytki (wariant, ADR 0016) przechodzą na nowy numer.
- Potwierdzenie przed zapisem z listą zmienianych pól wzorca. Zapis zablokowany w trakcie testu płytki, operacji i sesji UART; stan urządzenia w trakcie zapisu — zajęty (wewnętrznie).
- Nowa konfiguracja obowiązuje po odłączeniu i ponownym podłączeniu programatora; program podaje to w wyniku zapisu. Wpis w logu operacji (`eeprom-write`, ścieżka kopii).

## Konsekwencje

- Pola wzorca i bajty nieopisane są zawsze zgodne z obrazem FT_PROG; zmiana wzorca wymaga zmiany `build_image` i specyfikacji rozdz. 6.
- Zawartość EEPROM spoza wzorca nie jest zachowywana (FT232H nie przechowuje tam danych użytkownika w konfiguracji Uniprog); poprzednia zawartość pozostaje w kopii.
- Urządzenie 0403:6014 (pusty EEPROM) może być zapisane przez program, jeśli ma sterownik WinUSB; ścieżka podstawowa dla nowej płytki pozostaje FT_PROG (sterownik FTDI), do czasu instalacji sterownika z programu (plan, S2).
- Po każdym zapisie obowiązuje pomiar `3V3_FT` i VCORE po ponownym podłączeniu (specyfikacja rozdz. 6) — test H1 w planie programu.
