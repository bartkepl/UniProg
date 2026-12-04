# Protokół testów sprzętowych

Wyniki testów TS ([testy.md](testy.md), rozdz. 3; procedury: [instrukcje-testow.md](instrukcje-testow.md)) na zmontowanych płytkach. Jeden wpis na sesję testów; procedura uruchomienia płytki: [uruchomienie-rev-a.md](../uruchomienie-rev-a.md). Szczegółowe dane (log programu, raport diagnostyczny, wyniki testu płytki) są przechowywane poza repozytorium; protokół zawiera wynik, odchylenia i wnioski.

Oznaczenia wyniku: **OK** — zgodnie z oczekiwaniem, **ODCH** — działa z odchyleniem (opis w uwagach), **BŁĄD** — niezgodne, **–** — nie wykonano.

## Wzór wpisu

```
## RRRR-MM-DD — płytka rev. A, SN UPxxxxxx, program x.y.z

| Id | Wynik | Uwagi |
|---|---|---|
| U1 zasilanie | | |
| U2 EEPROM (FT_PROG) | | |
| U3 WinUSB | | |
| TS-01 enumeracja, sterownik | | |
| TS-02 EEPROM, ponowna enumeracja | | |
| TS-03 test płytki | | |
| TS-04 stan domyślny | | |
| TS-05 STM32 SWD | | |
| TS-06 FPGA | | |
| TS-07 SPI NOR | | |
| TS-08 I2C EEPROM | | |
| TS-09 blokady | | |
| TS-10 dwa programatory | | |
| TS-11 instalacja | | |
| TS-12 częstotliwości maksymalne | | |
| TS-13 UART sprzętowy (pętla zwrotna) | | |
| TS-14 UART programowy | | |
| TS-15 wykrywanie R59 | | |
| TS-16 bootloader STM32 UART | | |
| TS-17 ESP32 esptool | | |
| TS-18 AVR UPDI | | |
| TS-19 MSP430 BSL | | |

Odchylenia i działania:
```

## Wpisy

## 2026-12-03 — płytka rev. A z R59, SN UP000001, program 0.0.1

Regresja po montażu R59 (specyfikacja rozdz. 18 pkt 14).

| Id | Wynik | Uwagi |
|---|---|---|
| TS-03 test płytki | OK | 27 kroków OK, w tym C33Z (0,000 V) oraz E1–E2 (`MP_TDO` podąża za `MP_TDI`); A1: U7.5 3,257 V, U12.5 3,258 V; C33H 3,310 V; C50H 4,992 V |
| TS-13 UART sprzętowy (pętla zwrotna) | OK | zworka J1.6 ↔ J1.4: 9600, 115200 (rzeczywista 115246), 460800 (461538), 1 M, 2 M, 3 Mbit/s przy VREF 3,3 V — 256/256 bajtów, 0 błędów; `DIO_DIR` (U7.5) w sesji UART w stanie wysokim; VREF 1,8 V i 5,0 V oraz echo RX na J1.3 — niesprawdzone |
| TS-05 STM32 SWD | ODCH | zamiennie nRF52, tylko odczyt: *Identyfikuj* i *Reset* kończą się błędem „Układ zablokowany” z DPIDR 0x2BA01477 i przyczyną (UICR APPROTECT) — zgodnie z poprawką z 2026-12-02 |
| TS-15 wykrywanie R59 | OK | wykrycie przy otwarciu programatora bez VREF: R59; ustawienie „automatycznie” → obowiązuje wariant z R59 |

Odchylenia i działania:

- Utrata połączenia z programatorem (`Input/Output Error` pyftdi) wskutek odłączenia kabla USB; po ponownym podłączeniu wykrycie i ponowne rozpoznanie wariantu poprawne.
- Do wykonania: pętla zwrotna przy VREF 1,8 V i 5,0 V, echo RX na J1.3 w sesji UART.

## 2026-12-02 — płytka rev. A, SN UP000001, program 0.0.1

| Id | Wynik | Uwagi |
|---|---|---|
| U1 zasilanie | OK | [uruchomienie-rev-a.md](../uruchomienie-rev-a.md), U1 |
| U2 EEPROM (FT_PROG) | ODCH | obraz bez bajtów 0x5C, 0x5D, 0x8A podnosił VCCD do 3,64 V i VCORE do 2,01 V; po zapisie obrazu FT_PROG 3,24 V i 1,80 V; wzorzec programu poprawiony (specyfikacja rozdz. 6) |
| U3 WinUSB | OK | |
| TS-01 enumeracja, sterownik | OK | `Uniprog UP000001: gotowy`, sterownik WinUSB |
| TS-02 EEPROM, ponowna enumeracja | OK | odczyt zgodny ze wzorcem, suma kontrolna poprawna |
| TS-03 test płytki | OK | 24 kroki OK, C33Z pominięty (brak rezystora) |
| TS-04 stan domyślny | – | |
| TS-05 STM32 SWD | ODCH | zamiennie nRF52 (Cortex-M4), tylko odczyt: połączenie SWD przez TC2030 poprawne — `SWD DPIDR 0x2ba01477` przy 1 MHz w trzech kolejnych zadaniach; dostęp do rdzenia zablokowany (UICR APPROTECT), odczyt pamięci niemożliwy bez kasowania układu — przerwano; zapis, weryfikacja i option bytes STM32 niesprawdzone |
| TS-06 FPGA | – | |
| TS-07 SPI NOR | – | |
| TS-08 I2C EEPROM | – | |
| TS-09 blokady | – | B3 w teście płytki: odmowa stanu BL-3 |
| TS-10 dwa programatory | – | |
| TS-11 instalacja | – | |
| TS-12 częstotliwości maksymalne | – | |

Odchylenia i działania:

- Po sesji: R59 4,7 kΩ dolutowany (U5 pin 5 `TDO_A` ↔ pin 11 `MP_TDI`, ADR 0015). Kolejne sesje dotyczą konfiguracji z R59; regresja: specyfikacja rozdz. 18 pkt 14.
- U2: przyczyna i zasada w specyfikacji rozdz. 6 (bajty nieopisane, zachowywane z obrazu FT_PROG).
- TS-05: operacje *Identyfikuj* i *Reset* zgłosiły wynik OK mimo komunikatu OpenOCD `Examination failed` (blokada APPROTECT); *Odczyt* zakończony błędem z komunikatem OpenOCD bez wyjaśnienia przyczyny. Poprawione: niezbadany rdzeń i blokada dostępu kończą operację błędem z podaniem DPIDR i przyczyny ([narzedzia.md](narzedzia.md), rozdz. 2.3).
