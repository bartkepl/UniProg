# Uniprog

Uniwersalny programator **JTAG / SWD / SPI / I2C** na bazie FTDI FT232H (MPSSE), z wyjściem na złącza Tag-Connect **TC2030** (6 pin) i **TC2050** (10 pin) oraz osobnym portem I2C do pamięci EEPROM 24Cxx.

```
USB-C ── FT232H (MPSSE) ──┬── mux SWD ↔ JTAG/SPI ── translatory 1.1–5.5 V ──┬── TC2030 (6 pin)
                          │                                                 └── TC2050 (10 pin)
                          └── bufor I2C TCA9617A 0.8–3.3 V ───────────────────── J4 (SOIC-8 24Cxx)
```

Projekt open-hardware, tworzony hobbystycznie.

## Założenia

| Element | Wybór |
|---|---|
| Układ USB | FT232HL (LQFP-48), MPSSE, USB 2.0 HS, zasilanie z USB-C (bus powered) |
| Interfejsy targetu | SWD, JTAG, SPI NOR — wspólne linie MPSSE, przełączanie trybu muxem SN74CBTLV3257 |
| Złącza Tag-Connect | TC2030: pinout zgodny z dotychczasowym adapterem ST-LINK V3 (SWD); TC2050: ARM Cortex Debug 10-pin z resetem i linią AUX |
| Poziomy logiczne | 1.1–5.5 V, translatory SN74LXC1T45 zasilane z VREF targetu; VREF **nie** zasila targetu |
| Port I2C | bufor TCA9617A, 0.8–3.3 V; zasilanie pamięci z targetu albo z programatora (klucz sterowany programowo) |
| Obsługa | program konfiguracyjny; płytka bez przełączników i zworek |
| PCB | 4 warstwy, JLCPCB JLC04161H-7628, montaż ręczny |
| Poza zakresem | UART, SWO, zasilanie targetu przez Tag-Connect, I2C 5 V |
| Oprogramowanie | OpenOCD (`ftdi`), openFPGALoader (`ft232`), flashrom (`ft2232_spi`, v1.x), pyftdi (I2C) |
| Narzędzia | KiCad 10 (schemat, PCB), MkDocs (dokumentacja) |

Pełna specyfikacja (pinouty, schemat blokowy, połączenia pin po pinie, mapa GPIO, tryby pracy, BOM, wytyczne PCB, konfiguracje narzędzi, plan uruchomienia): [`doc/uniprog.md`](doc/uniprog.md). Decyzje projektowe: [`doc/adr/`](doc/adr/README.md).

Dokumentacja jako serwis MkDocs:

```
python -m mkdocs serve     # podgląd: http://127.0.0.1:8000
```

## Struktura repozytorium

```
doc/        — specyfikacja projektowa, projekt programu konfiguracyjnego, ADR-y, datasheety (MkDocs)
app/        — program konfiguracyjny (Python, PySide6) — po przeglądzie schematu
pcb/        — projekt płytki (KiCad)
fw/         — konfiguracje i skrypty hosta: OpenOCD, flashrom, openFPGALoader, pyftdi, EEPROM FT232H
mkdocs.yml  — konfiguracja serwisu dokumentacji
```

## Status

| Część | Stan |
|---|---|
| Specyfikacja | zgodna ze schematem i PCB rev A (oznaczenia, BOM, wytyczne PCB); piny i parametry potwierdzone w datasheetach, decyzje w ADR 0001–0014 |
| Schemat | gotowy, netlista sprawdzona ze specyfikacją pin po pinie, ERC bez błędów |
| PCB | rev A gotowa: 88 × 32 mm, 4 warstwy, routing kompletny, DRC bez błędów; Gerbery, BOM i rysunki wygenerowane (montaż ręczny) |
| Konfiguracje i skrypty | `fw/openocd/*.cfg` generowane z programu; wzorce w specyfikacji (rozdz. 17), do weryfikacji na sprzęcie |
| Program konfiguracyjny | etapy M0–M4 gotowe (model i podłączenie, OpenOCD/openFPGALoader, pamięci I2C/SPI, menedżer narzędzi, instalator); M5 wymaga zmontowanej płytki — [`doc/app/`](doc/app/index.md) |

Otwarte punkty: rozdział 20 specyfikacji.

## Licencja

Projekt udostępniony na licencji [MIT](LICENSE).
