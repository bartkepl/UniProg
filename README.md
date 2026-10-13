# Uniprog

[![app-ci](https://github.com/bartkepl/UniProg/actions/workflows/app-ci.yml/badge.svg)](https://github.com/bartkepl/UniProg/actions/workflows/app-ci.yml)
[![Licencja: MIT](https://img.shields.io/badge/licencja-MIT-blue.svg)](LICENSE)

Uniwersalny programator **JTAG / SWD / SPI / I2C** na bazie FTDI FT232H (MPSSE), z wyjściem na złącza Tag-Connect **TC2030** (6 pin) i **TC2050** (10 pin) oraz osobnym portem I2C do pamięci EEPROM 24Cxx. Obsługa przez program konfiguracyjny dla Windows: wybór celu ustawia tryb programatora, program pokazuje sposób podłączenia i uruchamia właściwe narzędzie. Płytka nie ma przełączników ani zworek.

<!-- Render 3D z KiCad: pcb/gen_media.kicad_jobset → media/ -->
![Uniprog rev A — render płytki](media/UniProg_angle.png)

```
USB-C ── FT232H (MPSSE) ──┬── mux SWD ↔ JTAG/SPI ── translatory 1.1–5.5 V ──┬── TC2030 (6 pin)
                          │                                                 └── TC2050 (10 pin)
                          └── bufor I2C TCA9617A 0.8–3.3 V ───────────────────── J4 (SOIC-8 24Cxx)
```

## Cechy

| Element | Rozwiązanie |
|---|---|
| Układ USB | FT232HL (LQFP-48), MPSSE, USB 2.0 HS, złącze USB-C, zasilanie z USB |
| Interfejsy targetu | SWD, JTAG, SPI NOR — wspólne linie MPSSE, przełączanie trybu muxem SN74CBTLV3257 |
| Złącza Tag-Connect | TC2030: pinout zgodny z adapterem ST-LINK V3 (SWD); TC2050: ARM Cortex Debug 10-pin z resetem i linią AUX |
| Poziomy logiczne | 1.1–5.5 V, translatory SN74LXC1T45 zasilane z VREF targetu; VREF **nie** zasila targetu |
| Port I2C | bufor TCA9617A, 0.8–3.3 V; zasilanie pamięci z targetu albo z programatora (klucz sterowany programowo, blokada przy zasilonym targecie) |
| Identyfikacja USB | VID/PID 0x1209:0x0001 w EEPROM FT232H; sterownik WinUSB tylko dla Uniprog |
| PCB | 88 × 32 mm, 4 warstwy (JLCPCB JLC04161H-7628), 3 otwory M2.5 |
| Oprogramowanie | program konfiguracyjny (Python, PySide6, pyftdi); OpenOCD (`ftdi`), openFPGALoader (`ft232`), wbudowane sterowniki SPI NOR i I2C EEPROM |
| Poza zakresem | UART, SWO, zasilanie targetu przez Tag-Connect, I2C 5 V |

## Płytka

<!-- Rendery z KiCad (pcb/gen_media.kicad_jobset): UniProg_front.png, UniProg_back.png. -->
| Strona elementów | Strona spodnia |
|---|---|
| ![Uniprog rev A — strona elementów](media/UniProg_front.png) | ![Uniprog rev A — strona spodnia](media/UniProg_back.png) |

<!-- Miejsce na zdjęcie zmontowanej płytki: media/UniProg_photo.jpg
![Uniprog rev A — zmontowana płytka](media/UniProg_photo.jpg)
-->

| Plik | Zawartość |
|---|---|
| [`prod/sch/UniProg.pdf`](prod/sch/UniProg.pdf) | schemat |
| [`prod/pcb/UniProg.pdf`](prod/pcb/UniProg.pdf) | rysunki warstw PCB |
| [`prod/gerbers/`](prod/gerbers/) | Gerbery i pliki wierceń |
| [`prod/bom/UniProg.csv`](prod/bom/UniProg.csv) | zestawienie elementów (BOM ze schematu); pełny BOM z częściami: spec. rozdz. 15 |

Pliki produkcyjne generują jobsety KiCad: `pcb/gen_gerber.kicad_jobset`, `pcb/gen_prod.kicad_jobset`, `pcb/gen_media.kicad_jobset`.

## Program konfiguracyjny

| Podłączenie | Operacje |
|---|---|
| ![Zakładka Podłączenie — STM32 na TC2030](media/app_connection.png) | ![Zakładka Operacje — pamięć I2C 24C02](media/app_operations.png) |

Program prowadzi przez podłączenie (rysunek złącza programatora i stopki Tag-Connect od strony płytki, lista kontrolna wymagań), wykonuje operacje (OpenOCD, openFPGALoader, wbudowane sterowniki pamięci), pilnuje blokad bezpieczeństwa (VREF, zasilanie I2C, WP), instaluje narzędzia zewnętrzne i aktualizuje się z GitHub Releases. Tryb `--sim` działa bez płytki.

Uruchomienie ze źródeł i budowa paczki: [`app/README.md`](app/README.md). Dokumentacja: [`doc/app/`](doc/app/index.md).

## Dokumentacja

| Dokument | Zawartość |
|---|---|
| [Specyfikacja sprzętu](doc/uniprog.md) | pinouty, schemat blokowy, połączenia pin po pinie, mapa GPIO, tryby pracy, BOM, wytyczne PCB, konfiguracje narzędzi, uruchomienie i testy, wymagania dla płytek targetu |
| [Program konfiguracyjny](doc/app/index.md) | koncepcja, wymagania, architektura, obsługa programatora, narzędzia, pamięci, model danych, interfejs, testy, plan |
| [Decyzje projektowe (ADR)](doc/adr/README.md) | rejestr decyzji z kontekstem i konsekwencjami |

Dokumentacja jako serwis MkDocs:

```
pip install mkdocs mkdocs-material
python -m mkdocs serve     # podgląd: http://127.0.0.1:8000
```

## Struktura repozytorium

```
app/        program konfiguracyjny (Python, PySide6), testy, pakowanie
doc/        specyfikacja, dokumentacja programu, ADR, datasheety (MkDocs)
fw/         konfiguracje narzędzi hosta (OpenOCD), generowane z programu
pcb/        projekt KiCad 10 (schemat, PCB, reguły, jobsety)
prod/       pliki produkcyjne: Gerbery, wiercenia, BOM, PDF schematu i PCB
media/      rendery płytki i zrzuty ekranu programu
mkdocs.yml  konfiguracja serwisu dokumentacji
```

## Status

| Część | Stan |
|---|---|
| Specyfikacja | zgodna ze schematem i PCB rev A; parametry potwierdzone w datasheetach, decyzje w ADR 0001–0014 |
| Schemat | ukończony, ERC bez błędów, netlista zgodna ze specyfikacją |
| PCB | rev A ukończona: routing kompletny, DRC bez błędów, pliki produkcyjne w `prod/`; montaż ręczny |
| Program konfiguracyjny | etapy M0–M4 ukończone (model i podłączenie, OpenOCD/openFPGALoader, pamięci I2C/SPI, menedżer narzędzi, instalator); obsługa sprzętu (M5) po montażu płytki — [plan](doc/app/plan.md) |
| Uruchomienie sprzętu | przed montażem; procedura: spec. rozdz. 18 |

Otwarte punkty: [spec. rozdz. 20](doc/uniprog.md#20-otwarte-punkty).

## Licencja

Projekt (sprzęt, oprogramowanie, dokumentacja) udostępniony na licencji [MIT](LICENSE). Licencje komponentów programu: [`app/THIRD_PARTY_LICENSES.md`](app/THIRD_PARTY_LICENSES.md). Datasheety w `doc/datasheets/` pozostają własnością ich producentów.
