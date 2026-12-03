# 0012. openFPGALoader: statyczny build w CI i definicja kabla `uniprog`

**Stan:** przyjęta · **Data:** 2026-10-12
**Dotyczy:** app

## Kontekst

- openFPGALoader (Apache-2.0) publikuje dla Windows tylko pakiety MSYS2 zależne od bibliotek MSYS2 (libftdi, libusb, hidapi, zlib). Dokumentacja projektu opisuje kompilację skrośną z MinGW-w64, dającą plik wykonywalny zależny wyłącznie od systemowych DLL.
- Kabel `ft232` ustawia górny bajt na wartość 0x08 i kierunek 0x0B (ADR 0003) i nie pozwala sterować linią AUX. Gowin GW1N z pinami JTAG użytymi jako GPIO wymaga stanu niskiego na JTAGSEL_N przez cały czas operacji JTAG (DS100, UG103).
- openFPGALoader nie ma opcji wiersza poleceń do ustawiania GPIO adaptera FTDI.

## Rozważane warianty

1. Pakiet MSYS2 z bibliotekami zebranymi skryptem — wiele plików, zależność od wersji MSYS2.
2. **Statyczny `openFPGALoader.exe` budowany w CI repozytorium Uniprog** z kodu źródłowego wydania, z lokalną łatką dodającą kabel `uniprog`.
3. Własny program ładujący FPGA — duży nakład, utrata obsługi wielu rodzin układów.

## Decyzja

Wariant 2.

- Workflow `tools-openfpgaloader.yml`: build wskazanego wydania w środowisku MSYS2 UCRT64 z łączeniem statycznym (`BUILD_STATIC=ON`, `-static`; zmiana 2026-12-04 — w miejsce kompilacji skrośnej, ten sam wynik przy pakietach bibliotek utrzymywanych przez MSYS2), kontrola braku zależności od DLL MSYS2 (`ldd`), plik ZIP z `openFPGALoader.exe`, licencją Apache-2.0, licencjami bibliotek łączonych statycznie (libftdi i libusb — LGPL-2.1, hidapi, zlib), plikiem `SOURCE.txt` (commit wydania, łatki, wersje pakietów bibliotek) i sumą SHA-256, publikacja z tagiem `tools-openfpgaloader-v{wersja}`.
- Łatki: pliki `tools/openfpgaloader/patches/*.patch` nakładane w kolejności nazw (`git apply`); brak łatek daje build wydania bez zmian.
- Definicja kabla `uniprog`: VID/PID Uniprog (ADR 0014), dolny bajt 0x38/0xFB, górny bajt 0x04/0xCF (`AUX_DIR = 1`, `AUX_DATA = 0`); wartości wyliczane z `hw/pins.py` (`fpga.uniprog_cable_bytes()`), test porównuje je z łatką. Zmiana 2026-12-04: dolny bajt jak `layout_init` JTAG w OpenOCD (0x38/0xFB) zamiast 0x08/0x0B — `DIO_DIR`, `J1P3_DIR`, `RST10_DIR` i `I2C_EN` sterowane jawnie, a nie wyłącznie przez rezystory; obie konfiguracje JTAG programu mają ten sam stan linii. Łatka utrzymywana w repozytorium Uniprog i nakładana w buildzie CI; projekt nie zgłasza zmian do openFPGALoadera (zmiana 2026-10-12).

## Konsekwencje

- Menedżer narzędzi pobiera jeden samodzielny plik (v1.2.0: ok. 9,5 MB).
- Biblioteki LGPL-2.1 łączone statycznie: kod źródłowy openFPGALoadera, przepis buildu (workflow) i wersje pakietów MSYS2 są publiczne, co pozwala odtworzyć i ponownie połączyć program ze zmienioną biblioteką.
- Łatka utrzymywana bezterminowo i dostosowywana przy aktualizacji wersji openFPGALoadera.
- Kabel `ft232` używany z opcjami `--vid` i `--pid` (ADR 0014).
- Kabel `ft232` pozostaje domyślny; `uniprog` wybierany opcją *Utrzymuj JTAGSEL_N = 0* dla profilu z `aux = "jtagsel"` (WF-31). Z openFPGALoaderem spoza menedżera (bez łatki) opcja kończy się komunikatem o braku kabla.
