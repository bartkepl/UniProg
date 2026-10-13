# 0007. Program konfiguracyjny: Python 3 + PySide6 + pyftdi, Windows

**Stan:** przyjęta · **Data:** 2026-10-09
**Dotyczy:** app

## Kontekst

Programator nie ma przełączników (ADR 0005); tryb pracy, zasilanie I2C i WP ustawia oprogramowanie hosta. Obsługa ma się sprowadzać do wyboru rodzaju celu w programie, który ustawia programator, pokazuje złącze i pinout, a następnie uruchamia właściwe narzędzie. Projekt ma być udostępniony na licencji MIT, więc zależności nie mogą narzucać licencji copyleft na kod programu.

Wymagania wobec technologii:

- bezpośredni dostęp do MPSSE FT232H (GPIO, I2C, SPI) bez pisania sterownika,
- graficzny interfejs z rysunkami pinoutów,
- uruchamianie zewnętrznych narzędzi (OpenOCD, openFPGALoader, flashrom) z przechwyceniem wyjścia,
- dystrybucja jako samodzielna paczka dla Windows.

## Rozważane warianty

1. **Python + PySide6 + pyftdi.** pyftdi (BSD-3) obsługuje MPSSE FT232H: GPIO, I2C z trybem drive-zero, SPI, EEPROM FTDI. PySide6 (LGPLv3) daje natywny interfejs Qt.
2. Python + interfejs webowy (lokalny serwer + przeglądarka). Dwie warstwy, uruchamianie przez przeglądarkę.
3. C# / .NET (WPF) + D2XX. Natywny Windows, ale obsługę I2C/SPI na MPSSE trzeba napisać od zera; biblioteka D2XX ma licencję własnościową FTDI.
4. PyQt6 zamiast PySide6. Licencja GPLv3 lub komercyjna, niezgodna z dystrybucją na MIT.

## Decyzja

Wariant 1. Platforma docelowa: Windows 10/11 (64-bit). Dostęp do USB przez libusb z WinUSB (instalacja sterownika: ADR 0011); ten sam sterownik obsługują OpenOCD, openFPGALoader i flashrom.

Licencje zależności:

| Komponent | Licencja | Sposób użycia |
|---|---|---|
| PySide6 / Qt 6 | LGPLv3 | biblioteki dynamiczne, w paczce jako osobne pliki DLL (PyInstaller w trybie katalogu) |
| pyftdi | BSD-3-Clause | moduł Pythona |
| pyusb | BSD-3-Clause | moduł Pythona |
| libusb-1.0 | LGPL-2.1 | biblioteka dynamiczna |
| Velopack (`velopack`, `vpk`) | MIT | instalator i aktualizacje |
| libwdi (`wdi-simple`) | LGPL-3.0 | osobny program do instalacji sterownika WinUSB |
| OpenOCD, flashrom | GPL-2.0 | osobne programy uruchamiane jako procesy, poza paczką |
| openFPGALoader | Apache-2.0 | osobny program uruchamiany jako proces; statyczny build z CI repozytorium Uniprog pobierany przez menedżer narzędzi (z tekstem licencji) |

## Konsekwencje

- Kod programu pozostaje na licencji MIT. Paczka binarna zawiera teksty licencji LGPL (Qt, PySide6, libusb) i informację o źródłach; biblioteki LGPL pozostają wymienialne (tryb katalogu PyInstallera, bez łączenia w jeden plik).
- Zależności GPL nie są importowane ani linkowane. Narzędzia zewnętrzne instaluje użytkownik; program wskazuje ich położenie i wersję.
- Wsparcie Linuksa nie jest celem; kod nie używa API specyficznego dla Windows poza wykrywaniem sterownika i ścieżek narzędzi, więc przeniesienie pozostaje możliwe.
