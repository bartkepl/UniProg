# Uniprog
## Programator JTAG / SWD / SPI / I2C na FT232H ze złączami Tag-Connect

Programator do płytek z punktami programowania Tag-Connect: mikrokontrolery ARM (SWD, JTAG), układy FPGA (JTAG), pamięci SPI NOR oraz pamięci EEPROM 24Cxx przez osobny port I2C. Poziomy logiczne dopasowują się do płytki targetu (1,1–5,5 V). Płytka nie ma przełączników ani zworek — tryb, zasilanie pamięci I2C i linię WP ustawia program konfiguracyjny, który prowadzi też przez podłączenie i uruchamia właściwe narzędzie (OpenOCD, openFPGALoader, wbudowane sterowniki pamięci).

![status](https://img.shields.io/badge/status-pliki%20produkcyjne%20rev.%20A%20gotowe-yellow)
![hw](https://img.shields.io/badge/hardware-rev.%20A-blue)
![chip](https://img.shields.io/badge/USB-FT232H%20MPSSE-brightgreen)
![if](https://img.shields.io/badge/interfejsy-SWD%20%2F%20JTAG%20%2F%20SPI%20%2F%20I2C-informational)
![pcb](https://img.shields.io/badge/PCB-4%20warstwy%2C%2088×32%20mm-lightgrey)
[![app-ci](https://github.com/bartkepl/UniProg/actions/workflows/app-ci.yml/badge.svg)](https://github.com/bartkepl/UniProg/actions/workflows/app-ci.yml)
![license](https://img.shields.io/badge/licencja-MIT-green)

> **Status:** schemat i PCB rev. A zweryfikowane ([raport](doc/pcb-rev-a.md)), pliki produkcyjne wygenerowane — przed montażem prototypu. Program konfiguracyjny gotowy do etapu M4 (praca na symulatorze programatora); obsługa sprzętu po montażu płytki według [planu](doc/app/plan.md). Uruchomienie sprzętowe: [specyfikacja, rozdz. 18](doc/uniprog.md#18-uruchomienie-i-testy).

```
USB-C ══ FT232H (MPSSE) ══╦══ mux SWD ↔ JTAG/SPI ══ translatory 1,1–5,5 V ══╦══ TC2030 (6 pin)
                          ║                                                 ╚══ TC2050 (10 pin)
                          ╚══ bufor I2C TCA9617A 0,8–3,3 V ═════════════════════ J4 (SOIC-8 24Cxx)
```

---

## Płytka

<!-- Rendery generuje pcb/gen_media.kicad_jobset -->

![Uniprog — widok pod kątem](media/UniProg_angle.png)

| Góra (TOP) | Dół (BOTTOM) |
|---|---|
| ![TOP](media/UniProg_front.png) | ![BOTTOM](media/UniProg_back.png) |

<!-- Zdjęcie zmontowanej płytki (po montażu prototypu):
![Uniprog rev. A — zmontowana płytka](media/UniProg_photo.jpg)
-->

Płytka 4-warstwowa (JLC04161H-7628): para USB 90 Ω na warstwie zewnętrznej nad ciągłą masą, płaszczyzna 3,3 V na warstwie wewnętrznej. Na płytce: gniazdo USB-C, złącza TC2030 (J1) i TC2050 (J2) pod kable Tag-Connect TC20x0-IDC-NL, złącze I2C (J4) pod klips SOIC-8, cztery diody LED (PWR, TARGET, ACT, I2C PWR). Zasilanie z USB.

Wygenerowane pliki: [schemat (PDF)](prod/sch/UniProg.pdf) · [PCB (PDF)](prod/pcb/UniProg.pdf) · [Gerbery (ZIP)](prod/UniProg.zip)
<!-- · [interaktywny BOM](prod/ibom/UniProg_ibom.html) -->

---

## Najważniejsze cechy

- **Złącza Tag-Connect** — TC2030 (6 pin) z pinoutem SWD zgodnym z adapterem ST-LINK V3 oraz TC2050 (10 pin, ARM Cortex Debug) z resetem open-drain i konfigurowalną linią AUX (BOOT0, WP#, CDONE, JTAGSEL_N).
- **Poziomy 1,1–5,5 V** — translatory SN74LXC1T45 zasilane z VREF płytki targetu; VREF nie zasila targetu, a bez VREF wszystkie linie są w stanie wysokiej impedancji.
- **Przełączanie trybu bez zworek** — mux SN74CBTLV3257 przełącza linie MPSSE między SWD a JTAG/SPI; kierunek każdej linii ustawia GPIO FT232H.
- **Port I2C dla pamięci 24Cxx** — bufor TCA9617A (0,8–3,3 V), zasilanie pamięci z płytki albo z programatora (klucz blokowany programowo przy zasilonym targecie), programowe wymuszenie WP = 0 na czas zapisu.
- **Bezpieczny stan domyślny** — rezystory ustalają stan JTAG/SPI z wyłączonym I2C, więc openFPGALoader i OpenOCD działają bez wiedzy o płytce, a programator bez oprogramowania niczego nie wymusza.
- **Własna identyfikacja USB** — VID/PID 0x1209:0x0001 w EEPROM FT232H; sterownik WinUSB obejmuje tylko Uniprog, inne urządzenia FTDI zachowują swoje sterowniki.
- **Program konfiguracyjny** — wybór celu z profilu, rysunek złącza i stopki od strony płytki, blokady bezpieczeństwa, OpenOCD i openFPGALoader z generowaną konfiguracją, wbudowane sterowniki SPI NOR (JEDEC, SFDP) i I2C EEPROM, podgląd hex z porównaniem, menedżer narzędzi, instalator z aktualizacjami.

---

## Specyfikacja

| Parametr | Wartość |
|---|---|
| Układ USB | FTDI FT232HL (LQFP-48), USB 2.0 High-Speed, MPSSE, EEPROM 93LC56B |
| Interfejsy targetu | SWD, JTAG, SPI (wspólne linie MPSSE) |
| Złącza targetu | J1 2 × 3, J2 2 × 5 (box header 2,54 mm pod kable TC2030-IDC-NL / TC2050-IDC-NL), J4 2 × 4 (I2C, numeracja SOIC-8) |
| Poziomy logiczne | Tag-Connect: 1,1–5,5 V (VREF z targetu); I2C: 0,8–3,3 V |
| Zasilanie pamięci I2C | z targetu albo z programatora: ok. 3,0 V, do 200 mA (PTC) |
| Detekcja | obecność VREF (próg ok. 0,87 V) i zasilania pamięci I2C (ok. 0,57 V), odczyt przez GPIO |
| Zasilanie | USB-C, bus powered, pobór < 350 mA |
| Identyfikacja USB | VID/PID 0x1209:0x0001, opis `Uniprog`, numer seryjny |
| Narzędzia | OpenOCD (sterownik `ftdi`), openFPGALoader (kabel `ft232`), wbudowane SPI NOR i I2C EEPROM (pyftdi); flashrom od v1.x |
| PCB | 4 warstwy, 88 × 32 mm, 1,6 mm, 3 otwory M2,5 |
| UART | od v1.x: bootloadery (ESP, STM32, AVR UPDI, MSP430 BSL) i terminal; odbiór przez R59, most RFC 2217 (ADR 0015) |
| Poza zakresem | SWO, zasilanie targetu przez Tag-Connect, I2C 5 V |

---

## Architektura

```
                  ADBUS0–3 (MPSSE)            S = MODE_SWD                 VCCB = VREF targetu
  FT232H ═══════════════════════════▶ mux SN74CBTLV3257 ══▶ translatory SN74LXC1T45 ══▶ J1 TC2030 / J2 TC2050
     │  ADBUS4–7, ACBUS0–7 (GPIO)        (SWD ↔ JTAG/SPI)     (DIR z GPIO, open-drain reset)
     │
     ├──▶ DIR translatorów, MODE_SWD, AUX, LED ACT
     ├──▶ I2C_EN ─▶ TCA9617A ══════════════════════════════════════════════════▶ J4 (SDA, SCL)
     ├──▶ I2C_PWR_EN ─▶ klucz zasilania pamięci,  I2C_WP_LO ─▶ wymuszenie WP = 0
     └──◀ VREF_OK, I2C_VCC_OK ◀─ komparator TLV7032

  zasilanie:  USB-C ─▶ PTC ─▶ ferryt ─▶ 5V_USB ─┬─▶ FT232H VREGIN ─▶ 3V3_FT (VCCIO, PHY, PLL, EEPROM)
                                                 └─▶ LDO TLV75533 ─▶ 3V3 (mux, translatory A, I2C, komparator, LED)
```

Decyzje projektowe z uzasadnieniem: [rejestr ADR](doc/adr/README.md). Pełna specyfikacja (pinouty, połączenia pin po pinie, mapa GPIO, tryby pracy, BOM, wytyczne PCB, konfiguracje narzędzi, uruchomienie): [`doc/uniprog.md`](doc/uniprog.md).

### Arkusze schematu

| Arkusz | Plik | Zawartość |
|---|---|---|
| root | [UniProg.kicad_sch](pcb/UniProg.kicad_sch) | połączenia hierarchiczne, otwory montażowe, znaczniki pozycjonujące |
| USB | [usb.kicad_sch](pcb/usb.kicad_sch) | gniazdo USB-C, PTC, ferryt, ESD USBLC6, LDO 3,3 V |
| FT232H | [ft232h.kicad_sch](pcb/ft232h.kicad_sch) | FT232H, kwarc 12 MHz, EEPROM, rezystory podciągające GPIO, LED ACT |
| TARGET_IF | [target_if.kicad_sch](pcb/target_if.kicad_sch) | mux trybu, translatory poziomów |
| EXT_CONN | [ext_conn.kicad_sch](pcb/ext_conn.kicad_sch) | złącza J1, J2, J4, ochrona ESD, TVS na VREF |
| I2C | [i2c.kicad_sch](pcb/i2c.kicad_sch) | bufor TCA9617A, klucz zasilania pamięci, wymuszenie WP, LED I2C PWR |
| STATUS | [status.kicad_sch](pcb/status.kicad_sch) | komparator VREF / I2C VCC, LED PWR i TARGET |

---

## Program konfiguracyjny

| Podłączenie | Operacje |
|---|---|
| ![Zakładka Podłączenie — STM32 na TC2030](media/app_connection.png) | ![Zakładka Operacje — pamięć I2C 24C02](media/app_operations.png) |

Program dla Windows (Python, PySide6, pyftdi): wybór celu z listy profili (STM32, inne Cortex-M, urządzenia JTAG, FPGA, Gowin GW1N, iCE40, SPI NOR, I2C EEPROM), instrukcja podłączenia z rysunkiem złącza programatora i stopki Tag-Connect od strony płytki, operacje z postępem i logiem, presety projektów (`*.uniprog.toml`), menedżer narzędzi zewnętrznych, instalator Velopack z aktualizacjami z GitHub Releases. Tryb `--sim` działa bez płytki.

Uruchomienie ze źródeł, testy i budowa paczki: [`app/README.md`](app/README.md). Dokumentacja: [`doc/app/`](doc/app/index.md).

---

## Dokumentacja

| Dokument | Zawartość |
|---|---|
| [Specyfikacja sprzętu](doc/uniprog.md) | pinouty, schemat blokowy, połączenia pin po pinie, mapa GPIO, tryby pracy, BOM, wytyczne PCB, konfiguracje narzędzi, uruchomienie, wymagania dla płytek targetu |
| [Weryfikacja płytki rev. A](doc/pcb-rev-a.md) | DRC / ERC, zgodność połączeń, para USB, zasilanie, symulacje, wykonalność, pliki produkcyjne |
| [Uruchomienie płytki rev. A](doc/uruchomienie-rev-a.md) | pierwsze uruchomienie: zasilanie, EEPROM FT232H, WinUSB, test płytki |
| [Program konfiguracyjny](doc/app/index.md) | koncepcja, wymagania, architektura, obsługa programatora, narzędzia, pamięci, model danych, interfejs, testy, plan |
| [Decyzje (ADR)](doc/adr/README.md) | kontekst, warianty i konsekwencje decyzji projektowych |
| [Konfiguracje narzędzi](fw/README.md) | konfiguracje OpenOCD generowane z mapy GPIO |

Dokumentacja jako serwis MkDocs (`mkdocs` 1.6, `mkdocs-material` 9.x):

```
python -m mkdocs serve        # podgląd: http://127.0.0.1:8000
```

---

## Szybki start

**Program** — ze źródeł (Windows, Python 3.13):

```
cd app
python -m venv .venv
.venv\Scripts\python -m pip install -e .[dev]
.venv\Scripts\python -m uniprog --sim       # bez płytki
```

**OpenOCD bez programu** — konfiguracje z `fw/openocd/`:

```
openocd -f fw/openocd/uniprog-swd.cfg -f target/stm32f4x.cfg
```

**openFPGALoader** — kabel `ft232` z parą VID/PID Uniprog:

```
openFPGALoader -c ft232 --vid 0x1209 --pid 0x0001 --detect
```

**Pierwsze uruchomienie płytki** — zapis EEPROM FT232H w FT_PROG według [specyfikacji, rozdz. 6](doc/uniprog.md#6-eeprom-konfiguracyjny-ft232h), następnie sterownik WinUSB dla pary 0x1209:0x0001.

---

## Weryfikacja

| Obszar | Zakres | Wynik |
|---|---|---|
| Schemat | ERC, netlista porównana ze specyfikacją pin po pinie | OK |
| PCB | DRC z kontrolą zgodności ze schematem, para USB 90 Ω (12,25 mm, Δ 0), wykonalność JLCPCB | OK |
| Symulacje | ngspice: progi komparatora, klucze, odsprzęganie szyn, rozruch | OK |
| Gerbery | komplet 11 warstw + wiercenia PTH/NPTH, wyrównanie, obrys | OK |
| Program | 168 testów (pytest, pytest-qt offscreen): symulator programatora i pamięci, atrapy narzędzi, zgodność z dokumentacją; ruff, mypy `--strict` | PASS |
| Sprzęt | uruchomienie prototypu rev. A, testy TS-01…TS-12 | do wykonania |

---

## Roadmap

- [x] **Koncepcja i specyfikacja** — architektura, dobór układów, mapa GPIO, tryby pracy
- [x] **Schemat i PCB rev. A** w KiCad 10
- [x] **Weryfikacja płytki i pliki produkcyjne** rev. A
- [x] **Program konfiguracyjny M0–M4** — model i podłączenie, OpenOCD i openFPGALoader, pamięci I2C / SPI, menedżer narzędzi, instalator
- [ ] **Zamówienie i montaż** prototypu
- [ ] **Uruchomienie** — zasilanie, EEPROM FT232H, WinUSB, GPIO, detekcja napięć, translatory
- [ ] **Program M5–M6** — obsługa sprzętu (pyftdi), testy sprzętowe, wydanie v1
- [ ] **v1.x** — tryb seryjny, BOOT0 przez AUX, kabel `uniprog` w openFPGALoaderze, iCE40 SRAM, flashrom z `type=uniprog`

---

## Struktura repozytorium

```
.
├── app/          # program konfiguracyjny (Python, PySide6): źródła, testy, pakowanie
├── doc/          # dokumentacja (MkDocs): specyfikacja, weryfikacja PCB, program, ADR
├── fw/           # konfiguracje narzędzi hosta (OpenOCD), generowane z programu
├── media/        # rendery 3D płytki, zrzuty ekranu programu
├── pcb/          # projekt KiCad 10 (schemat hierarchiczny, PCB, reguły DRC, jobsety)
└── prod/         # pliki produkcyjne: Gerbery (.zip), PDF schematu i PCB
```

Pliki produkcyjne generują jobsety KiCad: [gen_prod.kicad_jobset](pcb/gen_prod.kicad_jobset) (PDF, BOM), [gen_gerber.kicad_jobset](pcb/gen_gerber.kicad_jobset) (Gerbery, wiercenia), [gen_media.kicad_jobset](pcb/gen_media.kicad_jobset) (rendery 3D).

---

## Referencje

- FTDI: FT232H datasheet (FT_000288), AN_108 (polecenia MPSSE)
- Texas Instruments: SN74CBTLV3257, SN74LXC1T45, TCA9617A, TLV7032, TLV755P, TPD4E05U06
- Tag-Connect: TC2030-IDC-NL, TC2050-IDC-NL (kable i stopki)
- ARM: CoreSight / Cortex Debug Connector (10-pin)
- OpenOCD (sterownik `ftdi`), openFPGALoader, flashrom (`ft2232_spi`), pyftdi
- pid.codes — VID 0x1209, PID testowe

Pełna lista dokumentów z oznaczeniami: [specyfikacja, rozdz. 21](doc/uniprog.md#21-dokumentacja-producentów).

---

## Licencja

[MIT](LICENSE) © 2026 Bartosz (bartkepl). Licencje komponentów programu: [`app/THIRD_PARTY_LICENSES.md`](app/THIRD_PARTY_LICENSES.md).
