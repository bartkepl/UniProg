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

- Workflow `tools-openfpgaloader.yml`: kompilacja skrośna wskazanego wydania, plik ZIP z `openFPGALoader.exe`, licencją Apache-2.0 i sumą SHA-256, publikacja z tagiem `tools-openfpgaloader-v{wersja}`.
- Definicja kabla `uniprog`: VID/PID Uniprog (ADR 0014), dolny bajt 0x08/0x0B, górny bajt z `AUX_DIR = 1`, `AUX_DATA = 0` (wartości ustalane z `hw/pins.py`). Łatka utrzymywana w repozytorium Uniprog i nakładana w buildzie CI; projekt nie zgłasza zmian do openFPGALoadera (zmiana 2026-10-12).

## Konsekwencje

- Menedżer narzędzi pobiera jeden samodzielny plik.
- Łatka utrzymywana bezterminowo i dostosowywana przy aktualizacji wersji openFPGALoadera.
- Kabel `ft232` używany z opcjami `--vid` i `--pid` (ADR 0014).
- Do v1 używany kabel `ft232` (bez sterowania JTAGSEL_N); `uniprog` od v1.x (WF-31).
