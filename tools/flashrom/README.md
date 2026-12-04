# flashrom — własny build

Przepływ `.github/workflows/tools-flashrom.yml` buduje samodzielny `flashrom.exe` (MSYS2 UCRT64, wyłącznie programator `ft2232_spi`, linkowanie statyczne) ze wskazanego wydania flashroma i publikuje go w wydaniu `tools-flashrom-v<wersja>` tego repozytorium (ADR 0014, WF-41). Menedżer narzędzi programu pobiera stamtąd plik `flashrom-win64.zip` i sprawdza sumę SHA-256.

Łatki w katalogu `patches/` (`*.patch`, format `git diff` względem drzewa źródeł flashroma) są nakładane w kolejności nazw przed kompilacją; archiwum zawiera je razem z licencją GPL-2.0 i plikiem `SOURCE.txt` (wydanie źródłowe, wersje bibliotek). Projekt nie zgłasza zmian do flashroma; łatki istnieją wyłącznie w tym repozytorium.

**Licencja:** łatki są zmianami kodu flashroma i podlegają jego licencji (GPL-2.0), nie licencji MIT repozytorium. Wydanie zawiera archiwum `flashrom-win64-source.zip` z kompletnym źródłem pliku wykonywalnego (drzewo wydania flashroma, łatki, pakiety źródłowe MSYS2 bibliotek libftdi i libusb).

- `0001-ft2232-spi-type-uniprog.patch` — typ `type=uniprog` programatora `ft2232_spi`: VID/PID 0x1209:0x0001, `DIO_DIR = J1P3_DIR = 1`, `I2C_EN = 0`, GPIOL2 (`RST10_DIR`) wolny dla `gpiol2=H`, ACBUS: `MODE_SWD = 0`, `LED_ACT = 1`, pozostałe wyjścia 0 (wartości z `hw/pins.py`, test zgodności w `app/tests`).
