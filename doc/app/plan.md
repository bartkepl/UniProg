# Plan realizacji programu

Etapy, zakres, kryteria ukończenia i podział pracy. Kolejność prac w projekcie: schemat (gotowy) → równolegle PCB i program. Etapy M1–M4 nie wymagają płytki; M5 wymaga zmontowanej płytki.

---

## 1. Etapy

| Etap | Zakres | Wymagania | Kryterium ukończenia | Sprzęt |
|---|---|---|---|---|
| **M0** szkielet | struktura `app/`, `pyproject.toml`, ruff, mypy, pytest, pytest-qt, CI `app-ci.yml`, pusty start okna | – | CI zielone; `python -m uniprog --sim` otwiera puste okno | nie |
| **M1** model i podłączenie | `hw/pins.py`, `targets/` (złącza, profile, loader), `storage/` (ścieżki, ustawienia, presety), okno główne z panelem celu, zakładka „Podłączenie” (`ConnectorView`), presety | WF-10–WF-14, WF-70–WF-73 | wszystkie profile z koncepcji rozdz. 9 wyświetlane z poprawnymi rysunkami; test zgodności z dokumentacją | nie |
| **M2** rdzeń i narzędzia | `core/` (DeviceService na symulatorze, zadania, blokady, zdarzenia), `tools/` (procesy, OpenOCD, openFPGALoader, flashrom, wykrywanie), zakładki „Operacje” i „Log” dla ARM/FPGA | WF-20, WF-21, WF-30, WF-41, WF-60, WF-61, WN-03–WN-05 | operacje na atrapach narzędzi przechodzą pełny przebieg z postępem i logiem; generator `fw/openocd/*.cfg` | nie |
| **M3** pamięci wbudowane | `memories/` (24Cxx, SPI NOR, SFDP, porównanie, BIN/HEX), symulatory pamięci, podgląd hex z porównaniem | WF-40, WF-42, WF-50–WF-52, WF-55 | operacje na symulatorze, pokrycie ≥ 80 % | nie |
| **M4** menedżer narzędzi i instalator | `tools/manager.py`, dialog „Narzędzia”, `update/velopack.py`, PyInstaller `--onedir`, `vpk pack`, CI `app-release.yml`, `THIRD_PARTY_LICENSES.md` | WF-90–WF-93, WN-07 | instalator na czystym Windows; instalacja OpenOCD z xPack działa | nie |
| **M5** sprzęt | `hw/usb.py`, `hw/board.py` (pyftdi), sterownik (`wdi-simple`), EEPROM FT232H, test płytki, dialog pierwszego uruchomienia; testy TS-01…TS-10 | WF-01–WF-07, WN-04, WN-05 | protokół testów sprzętowych bez błędów krytycznych | **tak** |
| **M6** wydanie v1 | poprawki z M5, prędkości maksymalne do profili (TS-12), statyczny openFPGALoader w CI, dokumentacja użytkownika | wszystkie v1 | wydanie `app-v1.0.0` | tak |
| **M7** v1.x | tryb seryjny, BOOT0 przez AUX, kabel `uniprog` w openFPGALoaderze, iCE40 SRAM | WF-22, WF-31, WF-43, WF-80 | – | tak |

Etapy M1–M3 można realizować w trakcie projektowania i produkcji PCB. M4 może przebiegać równolegle z M3.

## 2. Podział pracy

| Zadanie | Wykonuje | Uwagi |
|---|---|---|
| kod programu, testy, symulatory, atrapy narzędzi | autor | etapami M0–M6, commit + push po każdym etapie |
| dokumentacja `doc/app/`, aktualizacja specyfikacji przy zmianach | autor | |
| decyzje projektowe programu i ich zapis w ADR (kontekst, warianty, uzasadnienie) | autor | decyzje zapisywane w ADR w dowolnym momencie |
| CI (GitHub Actions), skrypty budowania, `vpk pack` | autor | |
| przegląd interfejsu po M1 i M2 (zrzuty ekranu / uruchomienie `--sim`) | autor | uwagi do ergonomii przed M3 |
| włączenie GitHub Actions dla repozytorium prywatnego, kontrola zużycia minut | autor | ustawienia konta GitHub |
| token GitHub (fine-grained, odczyt `bartkepl/UniProg`) do aktualizacji w okresie prywatnym | autor | wpisywany w programie, nie trafia do repozytorium |
| zgłoszenie definicji kabla `uniprog` do openFPGALoadera (fork + PR z konta GitHub) | autor | M7; licencja Apache-2.0 |
| montaż płytki, pierwsze uruchomienie zasilania (spec. rozdz. 18 pkt 1–2) | autor | przed M5 |
| testy sprzętowe TS-01…TS-12: podłączenia, pomiary, płytki docelowe (STM32, GW1N-9, W25Qxx, 24Cxx) | autor, program prowadzi przez kroki | wyniki z logu przekazywane do analizy |
| decyzja o podpisie kodu (certyfikat Authenticode) | autor | bez podpisu Windows SmartScreen ostrzega przy instalacji |
| ikona / logo programu | autor (opcjonalnie) | w przeciwnym razie prosta ikona generyczna |

## 3. Zasady pracy nad programem

- Każdy etap zaczyna się od listy zadań w czacie i kończy commitem `app: …` z aktualizacją tabeli stanu w `doc/app/index.md`.
- Decyzje projektowe (wybór biblioteki, zmiana formatu danych, zmiana architektury) — ADR w `doc/adr/`.
- Zmiana mapy GPIO lub stanów trybów wymaga jednoczesnej zmiany: `hw/pins.py`, `doc/uniprog.md` (rozdz. 5.4, 13, 14, 17), `doc/app/sprzet.md`, `fw/`; test zgodności pilnuje spójności.
- Kod: angielskie identyfikatory i komentarze, typowanie, `ruff`, `mypy --strict` dla warstw bez GUI; teksty UI wyłącznie w `gui/texts.py`.
- Zależności tylko z licencjami zgodnymi z MIT (ADR 0007, tabela w ADR 0010); nowa zależność = wpis do tabeli.

## 4. Ryzyka

| Ryzyko | Skutek | Działanie |
|---|---|---|
| zapis bajtów 0x00–0x01 EEPROM przez pyftdi niezgodny z oczekiwaniem | błędna konfiguracja FT232H | odczyt i porównanie po zapisie; awaryjnie FT_PROG (instrukcja) |
| `wdi-simple` wymaga innej składni / podpisu sterownika | brak instalacji jednym kliknięciem | instrukcja Zadig jako ścieżka zastępcza |
| kompilacja skrośna openFPGALoadera w CI | brak samodzielnego pliku | tymczasowo pakiet MSYS2 + biblioteki zebrane skryptem |
| SmartScreen dla niepodpisanego instalatora | ostrzeżenie przy instalacji | dokumentacja; decyzja o certyfikacie |
| zachowanie TCA9617A / drive-zero przy 400 kHz | ograniczenie prędkości I2C | domyślnie 100 kHz, wyższe po TS-08 |
