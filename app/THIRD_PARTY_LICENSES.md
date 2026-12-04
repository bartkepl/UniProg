# Licencje komponentów

Program konfiguracyjny Uniprog jest udostępniany na licencji MIT (`src/uniprog/licenses/MIT-Uniprog.txt`). Paczka instalacyjna zawiera poniższe komponenty; pełne teksty licencji znajdują się w katalogu `licenses` instalacji oraz w programie (Pomoc → O programie).

| Komponent | Licencja | Sposób użycia | Tekst licencji |
|---|---|---|---|
| Qt for Python (PySide6, Shiboken6) i biblioteki Qt | LGPL-3.0 | biblioteki dynamiczne (DLL) w katalogu programu, wymienialne przez użytkownika | `LGPL-3.0.txt`, `GPL-3.0.txt` |
| pyftdi | BSD-3-Clause | moduł Pythona | `BSD-3-Clause-pyftdi.txt` |
| pySerial | BSD-3-Clause | moduł Pythona (most RFC 2217) | `BSD-3-Clause-pyserial.txt` |
| PyUSB | BSD-3-Clause | moduł Pythona | `BSD-3-Clause-pyusb.txt` |
| libusb-package | Apache-2.0 | moduł Pythona | `Apache-2.0-libusb-package.txt` |
| libusb-1.0 (z libusb-package) | LGPL-2.1 | biblioteka dynamiczna `libusb-1.0.dll` | `LGPL-2.1.txt` |
| tomli-w | MIT | moduł Pythona | `MIT-tomli-w.txt` |
| libwdi — program `wdi-simple.exe` (instalator sterownika WinUSB) | LGPL-3.0 | osobny program w katalogu `bin`, uruchamiany przez program; budowany z wydania v1.5.1 (https://github.com/pbatard/libwdi) przepływem `.github/workflows/wdi-simple.yml` | `LGPL-3.0.txt` |
| WinUSB i WDF co-installery (WDK 8 redistributable, Microsoft) | warunki redystrybucji WDK (pliki „redistributable” zestawu WDK 8) | pliki osadzone w `wdi-simple.exe`, instalowane razem ze sterownikiem | warunki licencji WDK 8 (Microsoft) |
| Velopack | MIT | moduł Pythona, instalator i aktualizacje (https://github.com/velopack/velopack) | `MIT-velopack.txt` |
| Python | PSF-2.0 (oraz licencje komponentów wymienione w tekście) | interpreter dołączony przez PyInstaller | `PSF-2.0-Python.txt` |

## Biblioteki LGPL

Program `wdi-simple.exe` (libwdi) jest osobnym plikiem wykonywalnym zbudowanym bez zmian w źródłach; kod źródłowy: https://github.com/pbatard/libwdi (tag v1.5.1), sposób budowania: przepływ `.github/workflows/wdi-simple.yml` tego repozytorium. Biblioteki Qt i libusb są dołączone jako osobne pliki DLL w katalogu instalacji (PyInstaller w trybie `--onedir`), więc użytkownik może je zastąpić własnymi wersjami zgodnymi binarnie. Kod źródłowy: https://download.qt.io/official_releases/QtForPython/ oraz https://github.com/libusb/libusb.

## Narzędzia zewnętrzne

OpenOCD (GPL-2.0), openFPGALoader (Apache-2.0), flashrom (GPL-2.0) i esptool (GPL-2.0) nie są częścią paczki. Program uruchamia je jako osobne procesy; menedżer narzędzi pobiera je na żądanie użytkownika (OpenOCD z wydań xPack, openFPGALoader i flashrom z wydań repozytorium Uniprog, esptool z wydań Espressif) razem z ich licencjami.

Wydania `tools-flashrom-v*` i `tools-openfpgaloader-v*` tego repozytorium zawierają obok pliku wykonywalnego archiwum `*-win64-source.zip`: drzewo źródeł wydania narzędzia, łatki Uniprog (`tools/*/patches`) i pakiety źródłowe MSYS2 bibliotek linkowanych statycznie (libftdi, libusb — LGPL-2.1; hidapi, zlib). Łatki podlegają licencji narzędzia, które zmieniają (flashrom — GPL-2.0, openFPGALoader — Apache-2.0).

## Narzędzia budowania (poza paczką)

PyInstaller (GPL-2.0 z wyjątkiem dla budowanych aplikacji), pytest, pytest-qt, ruff, mypy (MIT).
