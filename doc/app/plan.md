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
| **M5** sprzęt | `hw/usb.py`, `hw/ftdi_board.py` (pyftdi), sterownik (`wdi-simple`), EEPROM FT232H, test płytki, zapis option bytes STM32 (WF-23, mapy pól rodzin), dialog pierwszego uruchomienia; testy TS-01…TS-10 w zakresie dostępnego sprzętu (rozdz. 2) | WF-01–WF-07, WN-04, WN-05 | zadania S1–S4 i H1–H5 z rozdz. 2 wykonane; protokół testów sprzętowych bez błędów krytycznych | **tak** | w toku ([index.md](index.md)) |
| **M6** wydanie v1 | poprawki z M5, prędkości maksymalne do profili (TS-12), statyczny openFPGALoader w CI, dokumentacja użytkownika, instrukcje testów dla niedostępnego sprzętu | wszystkie v1 | wydanie `app-v1.0.0` po upublicznieniu repozytorium; funkcje bez testu sprzętowego oznaczone jako niesprawdzone (rozdz. 2.3) | tak | – |
| **M7** v1.x | tryb seryjny, BOOT0 przez AUX, kabel `uniprog` w openFPGALoaderze, iCE40 SRAM, flashrom we własnym buildzie (`type=uniprog`) | WF-22, WF-31, WF-41, WF-43, WF-80 | – | tak | – |
| **M8** v1.x UART | moduł UART wg ADR 0016: U-2 transport programowy, U-3 bootloader STM32, U-4 most RFC 2217 i esptool, U-5 AVR UPDI i MSP430 BSL, U-6 opcjonalnie com0com (U-0 wariant płytki i U-1 transport sprzętowy z terminalem — w M5) | – | – | tak | – |

## 2. Tory realizacji od M5

Realizacja od M5 przebiega w dwóch torach: **S** — program, sprawdzany na symulatorze, atrapach i w CI; **H** — testy na dostępnym sprzęcie. Dostępny sprzęt: płytka Uniprog rev. A z R59 (SN UP000001), układ STM32, nRF52 (wyłącznie odczyt, układ zablokowany). Brak: FPGA, pamięci SPI NOR i I2C EEPROM, drugiej płytki Uniprog.

### 2.1. Tor S — program

Zadania realizowane kolejno.

| # | Zadanie | Etap | Sprawdzenie | Stan |
|---|---|---|---|---|
| S1 | zapis EEPROM FT232H z programu: kopia zapasowa, obraz ze wzorca z zachowaniem bajtów nieopisanych (spec. rozdz. 6), numer seryjny, odczyt i porównanie po zapisie, ponowna enumeracja | M5 | symulator, atrapa pyftdi | wykonane (ADR 0017) |
| S2 | instalacja sterownika z programu (`wdi-simple` z własnego buildu w CI, ADR 0011), Zadig jako ścieżka zastępcza | M5 | atrapa, CI | wykonane (ADR 0018) |
| S3 | dialog pierwszego uruchomienia: sterownik → EEPROM → test płytki → wariant płytki, kroki pomijalne | M5 | pytest-qt | wykonane |
| S4 | zapis option bytes STM32 (WF-23): mapy pól rodzin wg dokumentacji ST, oznaczenie „niesprawdzone na sprzęcie” do czasu H4 | M5 | testy jednostkowe, atrapa OpenOCD | wykonane (ADR 0019) |
| S5 | samodzielny plik openFPGALoadera z buildu w CI | M6 | CI | wykonane (ADR 0012); publikacja wydania po upublicznieniu repozytorium |
| S6 | UART programowy (ADR 0016, U-2) | M8 | symulator | wykonane; prędkość maksymalna z TS-14 (H6) |
| S7 | M7: tryb seryjny, BOOT0 przez AUX, kabel `uniprog` w openFPGALoaderze, iCE40 SRAM, flashrom `type=uniprog` (łatki we własnych buildach) | M7 | symulator, atrapy | wykonane; wydania narzędzi po upublicznieniu repozytorium |
| S8 | M8: bootloader STM32 przez UART, most RFC 2217 i esptool, AVR UPDI, MSP430 BSL, opcjonalnie com0com (ADR 0016, U-3…U-6) | M8 | symulator | wykonane (2026-12-04): bootloader STM32, most RFC 2217 i esptool, AVR UPDI, MSP430 BSL; com0com odłożony (ADR 0016) |
| S9 | dokumentacja użytkownika, tabela stanu w [index.md](index.md), oznaczenie funkcji niesprawdzonych na sprzęcie | M6 | – | wykonane: [uzytkownik.md](uzytkownik.md) |
| S10 | instrukcje testów TS-06…TS-08 i TS-10 dla sprzętu niedostępnego: potrzebny sprzęt, połączenie, kroki, oczekiwane wyniki, wpis do protokołu | M6 | – | wykonane: [instrukcje-testow.md](instrukcje-testow.md), także TS-14, TS-16…TS-19 |

### 2.2. Tor H — testy na dostępnym sprzęcie

Wykonywane niezależnie od toru S, po zadaniu wskazanym w kolumnie „Po”; wyniki w [protokole](testy-sprzetowe.md).

| # | Test | Po | Stan |
|---|---|---|---|
| H1 | ponowny zapis EEPROM na UP000001 tym samym obrazem; VCCD i VCORE bez zmian | S1 | – |
| H2 | instalacja sterownika z programu po odinstalowaniu WinUSB | S2 | – |
| H3 | TS-04 stan domyślny, TS-09 blokady | – | – |
| H4 | TS-05 STM32 SWD: odczyt, zapis, weryfikacja, option bytes, zdjęcie RDP | S4 (option bytes) | – |
| H5 | TS-12 prędkości maksymalne SWD przy 1,8 V i 3,3 V | H4 | – |
| H6 | TS-13 pętla zwrotna UART przy VREF 1,8 V i 5,0 V, echo RX na J1.3; TS-14 | S6 (TS-14) | 3,3 V wykonane 2026-12-03 |
| H7 | bootloader STM32 przez UART (TS-16) | S8 | – |

### 2.3. Funkcje bez testu sprzętowego

FPGA (TS-06), SPI NOR (TS-07), I2C EEPROM (TS-08), praca dwóch programatorów (TS-10) oraz bootloadery ESP32, AVR UPDI i MSP430 (TS-17…TS-19) wchodzą do `app-v1.0.0` sprawdzone na symulatorze i atrapach, oznaczone w dokumentacji użytkownika jako niesprawdzone na sprzęcie. Test według instrukcji z S10 po uzyskaniu sprzętu; wynik w protokole i usunięcie oznaczenia w kolejnym wydaniu v1.x.

## 3. Kroki poza kodem programu

| Krok | Moment | Opis |
|---|---|---|
| montaż płytki i pierwsze zasilenie | przed M5 | spec. rozdz. 18 pkt 1–2, [karta uruchomienia](../uruchomienie-rev-a.md) U1 |
| pierwszy zapis EEPROM FT232H | przed M5 | FT_PROG, wartości z tabeli w spec. rozdz. 6 (ADR 0014) |
| upublicznienie repozytorium | przed pierwszym wydaniem | warunek aktualizacji programu i pobierania openFPGALoadera z wydań (ADR 0008); wymaga wcześniejszego uporządkowania repozytorium i historii; do tego czasu program budowany lokalnie |
| pierwsze wydanie `app-v1.0.0` | po upublicznieniu | tag uruchamia `app-release.yml`; następnie TS-11 na czystym systemie |
| testy sprzętowe TS-01…TS-12 | M5–M6 | płytki docelowe: STM32, GW1N-9, W25Qxx, 24Cxx; program prowadzi przez kroki, wyniki w logu i w protokole `doc/app/testy-sprzetowe.md` |

## 4. Ustalenia

| Obszar | Ustalenie | Źródło |
|---|---|---|
| identyfikacja USB | VID/PID 0x1209:0x0001 (PID testowy pid.codes) w EEPROM FT232H; pierwszy zapis w FT_PROG | ADR 0014 |
| sterownik | WinUSB tylko dla pary Uniprog, instalacja przez `wdi-simple`, Zadig jako ścieżka zastępcza | ADR 0011 |
| SPI NOR | implementacja wbudowana; flashrom we własnym buildzie z `type=uniprog` jako drugi silnik | ADR 0014 |
| FPGA | v1: openFPGALoader z kablem `ft232` i `--vid`/`--pid`; kabel `uniprog` (JTAGSEL_N przez AUX) od v1.x we własnym buildzie | ADR 0012 |
| narzędzia zewnętrzne | zmiany w narzędziach wyłącznie jako lokalne łatki we własnych buildach w CI tego repozytorium; projekt nie zgłasza zmian do innych projektów | ADR 0012, 0014 |
| instalator | Velopack, bez podpisu (ostrzeżenie SmartScreen przy pierwszej instalacji) | ADR 0008 |
| aktualizacje | wyłącznie z publicznych GitHub Releases, bez tokenów dostępu | ADR 0008 |
| STM32 | zdjęcie RDP (1 → 0) i option bytes w v1; mapy pól `stm32f1x`, `stm32f2x`, STM32L4, STM32G4, pozostałe rodziny — wartość rejestru; RDP poza zapisem option bytes | WF-23, ADR 0019 |
| interfejs | wyłącznie interfejs graficzny (operacje bez trybu wiersza poleceń), język polski, podgląd hex bez edycji (edycja: „później”) | WF-55, WF-56 |
| UART | v1.x: transport sprzętowy (R59) i programowy (MPSSE), most RFC 2217, opcjonalnie wirtualny COM przez com0com; etapy w ADR 0015 | ADR 0015 |
| wariant płytki | ustawienie dla numeru seryjnego (automatycznie / z R59 / bez R59), wykrywanie R59 bez targetu | ADR 0016 |
| tryb seryjny | v1.x; architektura v1 go umożliwia (zadania wywoływalne bez GUI) | WF-80, WF-81 |

## 5. Zasady realizacji

- Etap kończy się aktualizacją tabeli stanu w [index.md](index.md) i dokumentacji, której dotyczy; commity programu z prefiksem `app:`.
- Decyzje projektowe (wybór biblioteki, zmiana formatu danych, zmiana architektury) — ADR w `doc/adr/`.
- Zmiana mapy GPIO lub stanów trybów wymaga jednoczesnej zmiany: `hw/pins.py`, `doc/uniprog.md` (rozdz. 5.4, 13, 14, 17), `doc/app/sprzet.md`, `fw/`; test zgodności pilnuje spójności.
- Kod: angielskie identyfikatory i komentarze, typowanie, `ruff`, `mypy --strict` dla warstw bez GUI; teksty UI wyłącznie w `gui/texts.py`.
- Zależności tylko z licencjami zgodnymi z MIT (ADR 0007, tabela w ADR 0010); nowa zależność = wpis do tabeli.

## 6. Ryzyka

| Ryzyko | Skutek | Działanie |
|---|---|---|
| zapis EEPROM przez pyftdi niezgodny z oczekiwaniem | błędna konfiguracja FT232H | cały obraz ze wzorca, kopia przed zapisem, odczyt i porównanie po zapisie, pomiar napięć (H1); awaryjnie FT_PROG dla urządzenia 0403:6014 (ADR 0017) |
| podpis sterownika generowany przez libwdi odrzucony przez system (Secure Boot, zasady integralności) | brak instalacji jednym kliknięciem | test H2; instrukcja Zadig jako ścieżka zastępcza (ADR 0018) |
| SmartScreen dla niepodpisanego instalatora | ostrzeżenie przy pierwszej instalacji | instrukcja w dokumentacji użytkownika (ADR 0008) |
| zachowanie TCA9617A / drive-zero przy 400 kHz | ograniczenie prędkości I2C | domyślnie 100 kHz, wyższe po TS-08 |
| PID testowy 0x1209:0x0001 współdzielony z innymi urządzeniami testowymi | inne urządzenie uznane za Uniprog | rozróżnianie po opisie `Uniprog` w EEPROM (ADR 0014) |
