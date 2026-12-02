# Plan realizacji programu

Etapy, zakres, kryteria ukończenia i ustalenia obowiązujące przy realizacji. Kolejność prac w projekcie: schemat → równolegle PCB i program. Etapy M0–M4 nie wymagają płytki; od M5 wymagana jest zmontowana płytka. Stan etapów: [index.md](index.md).

---

## 1. Etapy

| Etap | Zakres | Wymagania | Kryterium ukończenia | Sprzęt | Stan |
|---|---|---|---|---|---|
| **M0** szkielet | struktura `app/`, `pyproject.toml`, ruff, mypy, pytest, pytest-qt, CI `app-ci.yml`, pusty start okna | – | CI zielone; `python -m uniprog --sim` otwiera okno | nie | ukończony |
| **M1** model i podłączenie | `hw/pins.py`, `targets/` (złącza, profile, loader), `storage/` (ścieżki, ustawienia, presety), okno główne z panelem celu, zakładka „Podłączenie” (`ConnectorView`), presety | WF-10–WF-14, WF-70–WF-73 | wszystkie profile z koncepcji rozdz. 9 wyświetlane z poprawnymi rysunkami; test zgodności z dokumentacją | nie | ukończony |
| **M2** rdzeń i narzędzia | `core/` (DeviceService na symulatorze, zadania, blokady, zdarzenia), `tools/` (procesy, OpenOCD, openFPGALoader, wykrywanie), zakładki „Operacje” i „Log” dla ARM/FPGA | WF-20, WF-21, WF-23, WF-30, WF-60, WF-61, WN-03–WN-05 | operacje na atrapach narzędzi przechodzą pełny przebieg z postępem i logiem; generator `fw/openocd/*.cfg` | nie | ukończony |
| **M3** pamięci wbudowane | `memories/` (24Cxx, SPI NOR, SFDP, porównanie, BIN/HEX), symulatory pamięci, podgląd hex z porównaniem | WF-40, WF-42, WF-50–WF-52, WF-55 | operacje na symulatorze, pokrycie ≥ 80 % | nie | ukończony |
| **M4** menedżer narzędzi i instalator | `tools/manager.py`, dialog „Narzędzia”, `update/velopack.py`, PyInstaller `--onedir`, `vpk pack`, CI `app-release.yml`, `THIRD_PARTY_LICENSES.md`, ikona programu (SVG + ICO) | WF-90–WF-93, WN-07 | paczka budowana lokalnie i w CI; instalator na czystym Windows (TS-11) po pierwszym wydaniu | nie | ukończony (TS-11 po pierwszym wydaniu) |
| **M5** sprzęt | `hw/usb.py`, `hw/ftdi_board.py` (pyftdi), sterownik (`wdi-simple`), EEPROM FT232H, test płytki, zapis option bytes STM32 (WF-23, mapy pól rodzin), dialog pierwszego uruchomienia; testy TS-01…TS-10 | WF-01–WF-07, WN-04, WN-05 | protokół testów sprzętowych bez błędów krytycznych | **tak** | w toku ([index.md](index.md)) |
| **M6** wydanie v1 | poprawki z M5, prędkości maksymalne do profili (TS-12), statyczny openFPGALoader w CI, dokumentacja użytkownika | wszystkie v1 | wydanie `app-v1.0.0` | tak | – |
| **M7** v1.x | tryb seryjny, BOOT0 przez AUX, kabel `uniprog` w openFPGALoaderze, iCE40 SRAM, flashrom we własnym buildzie (`type=uniprog`) | WF-22, WF-31, WF-41, WF-43, WF-80 | – | tak | – |
| **M8** v1.x UART | moduł UART wg ADR 0016: U-2 transport programowy, U-3 bootloader STM32, U-4 most RFC 2217 i esptool, U-5 AVR UPDI i MSP430 BSL, U-6 opcjonalnie com0com (U-0 wariant płytki i U-1 transport sprzętowy z terminalem — w M5) | – | – | tak | – |

## 2. Kroki poza kodem programu

| Krok | Moment | Opis |
|---|---|---|
| montaż płytki i pierwsze zasilenie | przed M5 | spec. rozdz. 18 pkt 1–2, [karta uruchomienia](../uruchomienie-rev-a.md) U1 |
| pierwszy zapis EEPROM FT232H | przed M5 | FT_PROG, wartości z tabeli w spec. rozdz. 6 (ADR 0014) |
| upublicznienie repozytorium | przed pierwszym wydaniem | warunek aktualizacji programu i pobierania openFPGALoadera z wydań (ADR 0008) |
| pierwsze wydanie `app-v0.1.0` | po upublicznieniu | tag uruchamia `app-release.yml`; następnie TS-11 na czystym systemie |
| testy sprzętowe TS-01…TS-12 | M5–M6 | płytki docelowe: STM32, GW1N-9, W25Qxx, 24Cxx; program prowadzi przez kroki, wyniki w logu i w protokole `doc/app/testy-sprzetowe.md` |

## 3. Ustalenia

| Obszar | Ustalenie | Źródło |
|---|---|---|
| identyfikacja USB | VID/PID 0x1209:0x0001 (PID testowy pid.codes) w EEPROM FT232H; pierwszy zapis w FT_PROG | ADR 0014 |
| sterownik | WinUSB tylko dla pary Uniprog, instalacja przez `wdi-simple`, Zadig jako ścieżka zastępcza | ADR 0011 |
| SPI NOR | v1: implementacja wbudowana; flashrom od v1.x we własnym buildzie z `type=uniprog` | ADR 0014 |
| FPGA | v1: openFPGALoader z kablem `ft232` i `--vid`/`--pid`; kabel `uniprog` (JTAGSEL_N przez AUX) od v1.x we własnym buildzie | ADR 0012 |
| narzędzia zewnętrzne | zmiany w narzędziach wyłącznie jako lokalne łatki we własnych buildach w CI tego repozytorium; projekt nie zgłasza zmian do innych projektów | ADR 0012, 0014 |
| instalator | Velopack, bez podpisu (ostrzeżenie SmartScreen przy pierwszej instalacji) | ADR 0008 |
| aktualizacje | wyłącznie z publicznych GitHub Releases, bez tokenów dostępu | ADR 0008 |
| STM32 | zdjęcie RDP (1 → 0) i option bytes w v1; zapis option bytes po weryfikacji map pól na sprzęcie (M5) | WF-23 |
| interfejs | wyłącznie interfejs graficzny (operacje bez trybu wiersza poleceń), język polski, podgląd hex bez edycji (edycja: „później”) | WF-55, WF-56 |
| UART | v1.x: transport sprzętowy (R59) i programowy (MPSSE), most RFC 2217, opcjonalnie wirtualny COM przez com0com; etapy w ADR 0015 | ADR 0015 |
| wariant płytki | ustawienie dla numeru seryjnego (automatycznie / z R59 / bez R59), wykrywanie R59 bez targetu | ADR 0016 |
| tryb seryjny | v1.x; architektura v1 go umożliwia (zadania wywoływalne bez GUI) | WF-80, WF-81 |

## 4. Zasady realizacji

- Etap kończy się aktualizacją tabeli stanu w [index.md](index.md) i dokumentacji, której dotyczy; commity programu z prefiksem `app:`.
- Decyzje projektowe (wybór biblioteki, zmiana formatu danych, zmiana architektury) — ADR w `doc/adr/`.
- Zmiana mapy GPIO lub stanów trybów wymaga jednoczesnej zmiany: `hw/pins.py`, `doc/uniprog.md` (rozdz. 5.4, 13, 14, 17), `doc/app/sprzet.md`, `fw/`; test zgodności pilnuje spójności.
- Kod: angielskie identyfikatory i komentarze, typowanie, `ruff`, `mypy --strict` dla warstw bez GUI; teksty UI wyłącznie w `gui/texts.py`.
- Zależności tylko z licencjami zgodnymi z MIT (ADR 0007, tabela w ADR 0010); nowa zależność = wpis do tabeli.

## 5. Ryzyka

| Ryzyko | Skutek | Działanie |
|---|---|---|
| zapis bajtów 0x00–0x01 EEPROM przez pyftdi niezgodny z oczekiwaniem | błędna konfiguracja FT232H | odczyt i porównanie po zapisie; awaryjnie FT_PROG (instrukcja) |
| `wdi-simple` wymaga innej składni / podpisu sterownika | brak instalacji jednym kliknięciem | instrukcja Zadig jako ścieżka zastępcza |
| kompilacja skrośna openFPGALoadera w CI | brak samodzielnego pliku | tymczasowo pakiet MSYS2 + biblioteki zebrane skryptem |
| SmartScreen dla niepodpisanego instalatora | ostrzeżenie przy pierwszej instalacji | instrukcja w dokumentacji użytkownika (ADR 0008) |
| zachowanie TCA9617A / drive-zero przy 400 kHz | ograniczenie prędkości I2C | domyślnie 100 kHz, wyższe po TS-08 |
| PID testowy 0x1209:0x0001 współdzielony z innymi urządzeniami testowymi | inne urządzenie uznane za Uniprog | rozróżnianie po opisie `Uniprog` w EEPROM (ADR 0014) |
