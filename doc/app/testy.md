# Testy programu

Strategia: ADR 0013. Większość logiki jest testowana bez sprzętu; testy sprzętowe obejmują to, czego nie da się zasymulować (USB, sterownik, napięcia, czasy, zachowanie narzędzi na prawdziwych układach).

---

## 1. Poziomy

| Poziom | Zakres | Narzędzie | Uruchamianie |
|---|---|---|---|
| jednostkowe | `hw/pins`, `targets`, `storage`, `memories`, `tools` (generatory, parsery), `core` (zadania, blokady, automat stanów) | pytest | lokalnie i CI |
| symulacja | zadania od początku do końca na symulowanym programatorze (`hw/sim.py`) z modelami pamięci 24Cxx i SPI NOR | pytest | lokalnie i CI |
| narzędzia (atrapy) | `tools/process.py` i parsery na atrapach programów (skrypty Pythona odtwarzające zapisane wyjście OpenOCD, openFPGALoadera, flashroma, w tym błędy) | pytest | lokalnie i CI |
| GUI | uruchomienie okna, wybór profilu, rysunek złącza, przebieg operacji na symulatorze | pytest-qt (platforma `offscreen`) | lokalnie i CI |
| zgodność z dokumentacją | model złączy i stanów GPIO kontra tabele w `doc/uniprog.md` (rozdz. 2, 13, 14) i pliki `fw/` | pytest (parser tabel Markdown) | lokalnie i CI |
| sprzętowe | procedury TS-xx (rozdz. 3) | program (dialog „Test płytki”) + lista kontrolna | ręcznie, na zmontowanej płytce |

## 2. Symulator (`hw/sim.py`)

| Element | Zachowanie |
|---|---|
| `SimBoard` | implementuje `Board`; stan 16 linii, wejścia `VREF_OK`/`I2C_VCC_OK` ustawiane z testu; rejestr historii zapisów GPIO (do sprawdzania kolejności przejść z sprzet.md, rozdz. 3) |
| `Sim24Cxx` | pamięć o zadanym typie; zawijanie w obrębie strony; NACK przez czas cyklu zapisu (konfigurowalny); WP |
| `SimSpiNor` | JEDEC ID, SFDP (z pliku wzorcowego), WIP z czasami, ochrona BP, kasowanie do 0xFF, zapis tylko 1→0 |
| błędy wstrzykiwane | utrata urządzenia, brak ACK, zły odczyt (bit flip), zwarcie zasilania I2C (`I2C_VCC_OK` nie rośnie) |

Symulator jest też trybem demonstracyjnym programu (`--sim`, menu Programator → Symulacja).

## 3. Testy sprzętowe

Wykonywane na zmontowanej płytce według [instrukcji testów](instrukcje-testow.md) (testy bez programu prowadzącego); wynik zapisywany w logu programu i w `doc/app/testy-sprzetowe.md` (protokół z datą, rewizją płytki, wersją programu).

| Id | Test | Odpowiada |
|---|---|---|
| TS-01 | enumeracja, sterownik WinUSB, instalacja przez `wdi-simple` | WF-01, WF-02 |
| TS-02 | zapis i weryfikacja EEPROM FT232H, ponowna enumeracja z opisem `Uniprog` | WF-04 |
| TS-03 | test płytki: LED ACT, linie sterujące (pomiar na stronie A), komparatory (zasilacz na VREF i J4.8) | WF-06, spec. rozdz. 18 pkt 3–4 |
| TS-04 | stan domyślny po starcie, po każdej operacji, po przerwaniu i po odłączeniu USB | WN-04 |
| TS-05 | STM32 SWD na TC2030 i TC2050: identyfikacja, zapis, weryfikacja, kasowanie, odczyt, reset, zdjęcie RDP (poziom 1 → 0), odczyt i zapis option bytes | WF-20, WF-21, WF-23 |
| TS-06 | FPGA: GW1N-9 na TC2050 (SRAM, flash) i układ innego producenta | WF-30 |
| TS-07 | SPI NOR (W25Qxx) silnikiem wbudowanym; reset hosta (flashrom od v1.x) | WF-40, WF-42 |
| TS-08 | I2C 24C02 w klipsie (zasilanie z programatora) i 24C256 w układzie (zasilanie z płytki 1.8 V i 3.3 V); blokada BL-3 | WF-50–WF-52 |
| TS-09 | blokady BL-1, BL-2 (kabel Tag-Connect podłączony przy I2C) | WN-05 |
| TS-10 | dwa programatory jednocześnie | WF-07 |
| TS-11 | instalacja Velopack na czystym systemie, menedżer narzędzi, aktualizacja | WF-90–WF-92 |
| TS-12 | maksymalne stabilne częstotliwości (SWD, JTAG, SPI) przy 1.8 V i 3.3 V — wynik do profili (`speed.max`) | spec. otwarty punkt 2 |
| TS-13 | UART sprzętowy: pętla zwrotna J1.6 ↔ J1.4 przy VREF 1.8 / 3.3 / 5.0 V, prędkości 9600 bit/s … 3 Mbit/s; poziom `DIO_DIR` (U7.5) w sesji UART; echo RX na J1.3 i J2.8 | ADR 0015, 0016 |
| TS-14 | UART programowy: pętla zwrotna (zworka TC2030 pin 6 ↔ pin 4, VREF 3,3 V), test 9600…230 400 bit/s w oknie *Terminal UART* z zaznaczonym transportem programowym; prędkość maksymalna = najwyższa bez błędów w trzech kolejnych próbach; brak napięcia odbieranych danych na J1.3 | ADR 0016 |
| TS-15 | wykrywanie R59: płytka z R59 i bez R59, wynik przy VREF obecnym (niemożliwe) | ADR 0016 |
| TS-16 | bootloader STM32 przez UART (płytka L4 lub G4: USART1 PA9 → J2.6, PA10 ← J2.4, BOOT0 przez rezystor do GND i na J2.7, NRST na J2.10): identyfikacja, zapis z weryfikacją, odczyt, kasowanie, reset — transport sprzętowy 115 200 bit/s i programowy 57 600 bit/s | WF-24 |
| TS-17 | ESP32 przez esptool i most RFC 2217 (U0TXD → J2.6, U0RXD ← J2.4, EN na J2.10, GPIO0 na J2.7): identyfikacja, zapis, weryfikacja, odczyt; most jako sesja z `idf.py monitor` lub terminalem; pomiar przebiegu EN i GPIO0 w sekwencji `default-reset` | WF-25 |
| TS-18 | AVR UPDI (ATtiny serii 0/1 lub ATmega4809: TXD J2.4 przez 1 kΩ i RXD J2.6 na pinie UPDI): identyfikacja, zapis z weryfikacją, odczyt, kasowanie układu zablokowanego; transport sprzętowy 115 200 bit/s i programowy 57 600 bit/s; oscylogram znaków BREAK i echa | WF-26 |
| TS-19 | MSP430 FRAM przez BSL (np. MSP430FR2433 lub FR5969: BSLTX → J2.6, BSLRX ← J2.4, TEST na J2.7, RST na J2.10): identyfikacja, zapis pliku TI-TXT z weryfikacją, weryfikacja, kasowanie, reset; pomiar sekwencji TEST/RST (min. 250 ns na stan, SLAU550 rys. 3-2) | WF-27 |

## 4. CI (GitHub Actions)

| Workflow | Wyzwalacz | Kroki |
|---|---|---|
| `app-ci.yml` | push/PR dotyczący `app/` | Windows, Python 3.13: `ruff check`, `ruff format --check`, `mypy`, `pytest` (z pytest-qt offscreen), raport pokrycia |
| `app-release.yml` | tag `app-v*`; ręcznie (bez publikacji, artefakt) | testy, PyInstaller (`--onedir`, `packaging/build.py` z testem uruchomienia), `vpk pack`, `vpk upload github` |
| `tools-openfpgaloader.yml` | ręcznie / tag `tools-openfpgaloader-v*` | kompilacja skrośna statycznego `openFPGALoader.exe`, SHA-256, publikacja (etap M6) |

Workflow `app-ci.yml` uruchamia się przy zmianach w `app/`, `doc/uniprog.md`, `doc/app/` i `fw/` (testy zgodności z dokumentacją).
