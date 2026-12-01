# Protokół testów sprzętowych

Wyniki testów TS-01…TS-12 ([testy.md](testy.md), rozdz. 3) na zmontowanych płytkach. Jeden wpis na sesję testów; procedura uruchomienia płytki: [uruchomienie-rev-a.md](../uruchomienie-rev-a.md). Szczegółowe dane (log programu, raport diagnostyczny, wyniki testu płytki) są przechowywane poza repozytorium; protokół zawiera wynik, odchylenia i wnioski.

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

Odchylenia i działania:
```

## Wpisy

Brak wpisów.
