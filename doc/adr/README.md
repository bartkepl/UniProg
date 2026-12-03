# Rejestr decyzji projektowych

Decyzje, których uzasadnienie przestałoby być oczywiste po kilku miesiącach — w szczególności wynikające z ograniczeń FT232H (MPSSE, mapa GPIO), translatorów poziomów, zgodności pinoutów Tag-Connect lub obsługi w narzędziach (OpenOCD, flashrom, openFPGALoader, pyftdi).

Zapis obejmuje **kontekst i konsekwencje**, nie samą treść decyzji. Decyzja bez zapisanego powodu bywa odwracana przez kogoś, kto nie zna ograniczenia, które ją wymusiło.

## Format

Plik `NNNN-krotki-opis.md`, numeracja od `0001`:

```
# NNNN. Tytuł decyzji

**Stan:** proponowana | przyjęta | zastąpiona przez NNNN · **Data:** RRRR-MM-DD
**Dotyczy:** pcb | fw | app | doc

## Kontekst
## Rozważane warianty
## Decyzja
## Konsekwencje
```

## Indeks

| Nr | Decyzja | Stan |
|---|---|---|
| [0001](0001-zasilanie-ft232h-5v.md) | Zasilanie FT232H: VREGIN 5 V, osobne szyny 3V3_FT i 3V3 | przyjęta |
| [0002](0002-tryb-uart-eeprom-r9.md) | Tryb UART w EEPROM FT232H i rezystor szeregowy w linii TDO | przyjęta |
| [0003](0003-acbus-pod-openfpgaloader.md) | Przydział ACBUS zgodny z kablem ft232 openFPGALoadera | przyjęta |
| [0004](0004-pin3-tc2030-domyslnie-tdi.md) | Pin 3 złącza 6-pin: domyślnie TDI, rezystor szeregowy 220 Ω | przyjęta |
| [0005](0005-brak-przelacznikow-i2c.md) | Port I2C bez przełączników: programowe zasilanie i WP, stałe pull-upy | przyjęta |
| [0006](0006-zlacza-2-54-box-header.md) | Złącza Tag-Connect: obudowane 2.54 mm pod kable TC20x0-IDC-NL | przyjęta |
| [0007](0007-program-konfiguracyjny-python-pyside6.md) | Program konfiguracyjny: Python 3 + PySide6 + pyftdi, Windows | przyjęta |
| [0008](0008-instalator-velopack-menedzer-narzedzi.md) | Instalator i aktualizacje: Velopack; menedżer narzędzi zewnętrznych | przyjęta |
| [0009](0009-architektura-programu.md) | Architektura programu: rdzeń bez Qt, wątek urządzenia, model zadań | przyjęta |
| [0010](0010-formaty-danych-zaleznosci.md) | Formaty danych (TOML) i lista zależności programu | przyjęta |
| [0011](0011-sterownik-winusb-libwdi.md) | Sterownik USB: WinUSB instalowany przez libwdi | przyjęta |
| [0012](0012-openfpgaloader-build-i-kabel.md) | openFPGALoader: statyczny build w CI i definicja kabla uniprog | przyjęta |
| [0013](0013-strategia-testow-programu.md) | Strategia testów programu: symulator, atrapy narzędzi, testy sprzętowe | przyjęta |
| [0014](0014-wlasny-vid-pid.md) | Własna para VID/PID w EEPROM FT232H; flashrom od v1.x we własnym buildzie | przyjęta |
| [0015](0015-uart-sprzetowy-i-programowy.md) | UART: rezystor R59 na płytce i transport programowy na MPSSE | przyjęta |
| [0016](0016-wariant-plytki-i-modul-uart.md) | Wariant płytki (R59) w programie i plan modułu UART | przyjęta |
| [0017](0017-zapis-eeprom-z-programu.md) | Zapis EEPROM FT232H z programu: cały obraz ze wzorca | przyjęta |
| [0018](0018-wdi-simple-build-i-wywolanie.md) | Instalator WinUSB: build wdi-simple w CI i wywołanie z programu | przyjęta |
| [0019](0019-option-bytes-stm32.md) | Option bytes STM32: odczyt, mapy pól, zapis z weryfikacją | przyjęta |
