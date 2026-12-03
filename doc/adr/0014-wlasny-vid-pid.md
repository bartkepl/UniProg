# 0014. Własna para VID/PID w EEPROM FT232H (PID testowy pid.codes); flashrom od v1.x we własnym buildzie

**Stan:** przyjęta · **Data:** 2026-10-12
**Dotyczy:** app, fw, doc

## Kontekst

- Windows przypisuje sterownik do pary VID/PID. WinUSB zainstalowany dla 0403:6014 (ADR 0011) obejmuje każdy FT232H podłączany do komputera, w tym przejściówki USB-UART korzystające ze sterownika FTDI VCP; po instalacji przestają one tworzyć port COM.
- FT232H odczytuje VID i PID z EEPROM (bajty 0x02–0x05). Pusta pamięć lub jej brak daje 0403:6014.
- Identyfikatorów VID nie wolno dobierać samodzielnie: każdy VID jest przydzielony przez USB-IF konkretnemu producentowi.
- Projekt nie zgłasza zmian do innych projektów (pull requesty) i nie występuje o przydział identyfikatorów do zewnętrznych organizacji.
- pid.codes (VID 0x1209, identyfikatory dla projektów open source) rezerwuje PID 0x0001–0x0010 jako PID testowe, dostępne bez rejestracji.
- Obsługa niestandardowej pary VID/PID w narzędziach:
  - pyftdi — rejestracja własnego VID/PID (`Ftdi.add_custom_vendor`, `Ftdi.add_custom_product`),
  - OpenOCD — `ftdi vid_pid` przyjmuje dowolną parę,
  - openFPGALoader — opcje `--vid` i `--pid` nadpisują VID/PID wybranego kabla (`src/main.cpp`),
  - flashrom — programator `ft2232_spi` bierze VID/PID wyłącznie ze stałej tabeli wybieranej parametrem `type=` (`programmers/ft2232_spi.c`); parametry `serial`, `description`, `usbpath` wybierają urządzenie spośród już dopasowanych.

## Rozważane warianty

1. Pozostawienie 0403:6014 — WinUSB obejmuje wszystkie FT232H na komputerze; program jedynie ostrzega.
2. Własny PID pod VID 0x1209 zarejestrowany w pid.codes — wymaga pull requesta do rejestru.
3. Blok PID od FTDI pod VID 0x0403 — wymaga wniosku do FTDI.
4. **PID testowy pid.codes 0x1209:0x0001** — bez rejestracji i bez kontaktu z zewnętrznymi organizacjami.
5. Dowolny „wolny” VID — niedopuszczalne (VID należy do innego producenta).

## Decyzja

Wariant 4.

- EEPROM zawiera VID 0x1209 i PID 0x0001. Para jest zdefiniowana w jednym miejscu (`hw/pins.py`, stałe `UNIPROG_VID`, `UNIPROG_PID`), z którego generowane są konfiguracje; zmiana pary wymaga wyłącznie zmiany stałych, specyfikacji (rozdz. 6, 17) i `fw/`.
- Pierwszy zapis EEPROM (pusta pamięć, 0403:6014 ze sterownikiem FTDI) wykonuje FT_PROG; kolejne zmiany (numer seryjny, korekty) — program konfiguracyjny przez pyftdi.
- WinUSB jest instalowany wyłącznie dla pary Uniprog (ADR 0011).
- flashrom nie jest obsługiwany w v1. Pamięci SPI NOR obsługuje implementacja wbudowana (WF-40). W v1.x flashrom jest budowany w CI repozytorium Uniprog z lokalną łatką dodającą `type=uniprog` do tabeli `ft2232_spi` (wariant analogiczny do ADR 0012).
- openFPGALoader w v1: kabel `ft232` z `--vid` i `--pid`.

## Konsekwencje

- Inne urządzenia FT232H na komputerze użytkownika zachowują swoje sterowniki.
- PID testowy nie jest unikalny: inne urządzenie testowe z parą 0x1209:0x0001 podłączone do tego samego komputera dostanie WinUSB, a program może je uznać za Uniprog. Program rozróżnia urządzenia dodatkowo po opisie `Uniprog` w EEPROM.
- Programator z pustym lub obcym EEPROM (0403:6014) jest rozpoznawany jako „programator bez konfiguracji”; program prowadzi przez zapis EEPROM w FT_PROG (WF-05). Po zapisie pary Uniprog FT_PROG przestaje obsługiwać urządzenie — sterownik FTDI (D2XX/VCP) obejmuje wyłącznie VID 0x0403. Korekty i odzyskanie konfiguracji (zapis albo wymazanie EEPROM, powrót do 0403:6014) wykonuje się przez pyftdi przy sterowniku WinUSB; przed pierwszym zapisem w FT_PROG obraz EEPROM zapisuje się do pliku (zmiana 2026-12-01).
- WF-41 (flashrom) przechodzi z v1 do v1.x. Silnik wbudowany nie obejmuje bazy układów flashroma (układy bez SFDP, nietypowe sekwencje kasowania i ochrony).
- Realizacja (2026-12-04): workflow `tools-flashrom.yml` (flashrom 1.8.0, tylko `ft2232_spi`, MSYS2 UCRT64, łączenie statyczne), łatka `tools/flashrom/patches/0001-ft2232-spi-type-uniprog.patch`, silnik „flashrom” wybierany w zakładce „Operacje”. Bez zainstalowanego buildu operacje tego silnika kończą się komunikatem o braku programu.
