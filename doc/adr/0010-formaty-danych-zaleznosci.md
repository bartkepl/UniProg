# 0010. Formaty danych (TOML) i lista zależności programu

**Stan:** przyjęta · **Data:** 2026-10-12
**Dotyczy:** app

## Kontekst

Program przechowuje: profile celów (wbudowane, edytowane przez autora projektu), presety projektów (użytkownika, często w repozytorium projektu płytki), ustawienia i log operacji. Pliki profili i presetów mają być czytelne i edytowalne ręcznie, porównywalne w git i komentowalne. Wszystkie zależności muszą mieć licencje zgodne z dystrybucją programu na MIT (ADR 0007).

## Rozważane warianty

1. JSON — brak komentarzy, mniej czytelny przy ręcznej edycji.
2. YAML — komentarze, ale niejednoznaczności typów i dodatkowa zależność do odczytu.
3. **TOML** — komentarze, jednoznaczne typy, odczyt w bibliotece standardowej (`tomllib`), zapis przez `tomli-w`.

## Decyzja

TOML dla profili, presetów (`*.uniprog.toml`), ustawień i rejestru narzędzi; JSON Lines dla logu operacji. Schematy: `doc/app/dane.md`.

Zależności programu:

| Pakiet | Licencja | Zastosowanie |
|---|---|---|
| PySide6 | LGPL-3.0 | interfejs |
| pyftdi | BSD-3-Clause | MPSSE, EEPROM FTDI |
| pyserial | BSD-3-Clause | most RFC 2217 (`serial.rfc2217.PortManager`, ADR 0016); zależność pyftdi |
| pyusb | BSD-3-Clause | dostęp USB |
| libusb-package | Apache-2.0 (biblioteka libusb: LGPL-2.1) | biblioteka libusb dla Windows |
| tomli-w | MIT | zapis TOML |
| velopack | MIT | instalator, aktualizacje |

Narzędzia deweloperskie (poza paczką): pytest (MIT), pytest-qt (MIT), ruff (MIT), mypy (MIT), PyInstaller (GPL-2.0 z wyjątkiem dla budowanych aplikacji).

## Konsekwencje

- Formaty mają pole `schema` (wersja); program odczytuje wersje starsze i zachowuje nieznane klucze.
- Nowa zależność wymaga wpisu do tabeli i sprawdzenia licencji.
- Format Intel HEX obsługiwany własnym modułem (`memories/hexfile.py`), bez dodatkowej zależności.
