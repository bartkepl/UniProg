# Program konfiguracyjny

Program z graficznym interfejsem do obsługi programatora Uniprog (Windows, Python + PySide6 + pyftdi). Kod: katalog `app/`.

## Dokumentacja

| Dokument | Zawartość |
|---|---|
| [Instrukcja użytkownika](uzytkownik.md) | instalacja, pierwsze uruchomienie, operacje, UART, presety, tryb seryjny, diagnostyka, stan sprawdzenia funkcji na sprzęcie |
| [Koncepcja](koncepcja.md) | cel, zakres, profile, instalacja i aktualizacje — opis ogólny |
| [Wymagania](wymagania.md) | wymagania funkcjonalne (WF) i niefunkcjonalne (WN) z priorytetami i kryteriami akceptacji |
| [Architektura](architektura.md) | warstwy i pakiety, wątki, automat stanów urządzenia, interfejsy, model zadań, błędy, logowanie |
| [Obsługa programatora](sprzet.md) | mapa bitów GPIO, stany trybów, kolejność przejść, blokady, EEPROM FT232H, sterownik USB |
| [Narzędzia zewnętrzne](narzedzia.md) | OpenOCD, openFPGALoader, flashrom, esptool: konfiguracje, polecenia, parsowanie; menedżer narzędzi |
| [Pamięci](pamieci.md) | wbudowane sterowniki I2C EEPROM i SPI NOR, bootloader STM32 przez UART, AVR UPDI, BSL MSP430, podgląd hex |
| [Model danych](dane.md) | złącza, profile celów, presety projektów, ustawienia, log operacji |
| [Interfejs](interfejs.md) | okno główne, zakładki, dialogi, zasady prezentacji |
| [Testy](testy.md) | poziomy testów, symulator, testy sprzętowe, CI |
| [Instrukcje testów sprzętowych](instrukcje-testow.md) | procedury TS-06…TS-08, TS-10, TS-14, TS-16…TS-19: sprzęt, połączenie, kroki, oczekiwane wyniki, wpis do protokołu |
| [Protokół testów sprzętowych](testy-sprzetowe.md) | wyniki testów TS na zmontowanych płytkach |
| [Plan](plan.md) | etapy M0–M8, tory realizacji S (program) i H (testy sprzętowe), kroki poza kodem, ustalenia, zasady, ryzyka |

Decyzje: ADR 0007 (technologia), 0008 (instalator i narzędzia), 0009 (architektura), 0010 (formaty danych i zależności), 0011 (sterownik USB), 0012 (openFPGALoader), 0013 (testy), 0014 (VID/PID, flashrom), 0015 (UART, R59), 0016 (wariant płytki, moduł UART), 0017 (zapis EEPROM), 0018 (instalator WinUSB), 0019 (option bytes STM32).

## Stan

| Etap | Stan |
|---|---|
| M0 szkielet | struktura `app/`, konfiguracja narzędzi deweloperskich, CI |
| M1 model i podłączenie | `hw/pins.py`, model złączy i profili, 8 profili wbudowanych, presety, ustawienia, okno główne z zakładką „Podłączenie”; testy zgodności z dokumentacją |
| M2 rdzeń i narzędzia | `DeviceService` (wątek, automat stanów, odpytywanie 2 Hz), zadania i blokady BL-1/BL-2, symulator programatora, OpenOCD i openFPGALoader (generator konfiguracji, polecenia, parsery), atrapy narzędzi, zakładki „Operacje” i „Log”, log operacji JSON Lines, log programu do pliku; `fw/openocd/*.cfg` z generatora |
| M3 pamięci wbudowane | sterowniki 24Cxx i SPI NOR (JEDEC, SFDP, BP, adres 4-bajtowy), przejścia trybów I2C/SPI z blokadami BL-3…BL-5, BL-7, sesje magistral w `DeviceService`, modele pamięci w symulatorze (błędy wstrzykiwane), BIN/Intel HEX, podgląd hex z porównaniem |
| M4 menedżer narzędzi i instalator | menedżer narzędzi (wydania GitHub, SHA-256, instalacja, rejestr wersji), dialog „Narzędzia”, aktualizacje programu (Velopack, GitHub Releases), „O programie” z licencjami, ikona, PyInstaller `--onedir`, `vpk pack` (sprawdzone lokalnie), workflow `app-release.yml`, `THIRD_PARTY_LICENSES.md`; test instalacji na czystym systemie (TS-11) — po pierwszym wydaniu |
| M5 sprzęt | program wykonany: sterownik pyftdi, odczyt i zapis EEPROM z kopią (ADR 0017), instalacja WinUSB przez `wdi-simple` (ADR 0018), test płytki, raport diagnostyczny, wariant płytki (R59), terminal UART, okno pierwszego uruchomienia, option bytes STM32 (ADR 0019); sprawdzone na płytce UP000001: TS-01…TS-03, TS-13, TS-15 ([protokół](testy-sprzetowe.md)); czekają testy H1–H7 ([plan](plan.md), rozdz. 2.2) |
| M6 wydanie v1 | program i dokumentacja gotowe: [instrukcja użytkownika](uzytkownik.md) ze stanem sprawdzenia funkcji, [instrukcje testów](instrukcje-testow.md) dla sprzętu niedostępnego, openFPGALoader w CI; wydanie `app-v1.0.0` po upublicznieniu repozytorium (plan, rozdz. 3) |
| M7 v1.x | wykonane w symulatorze i z atrapami: tryb seryjny, BOOT0 przez AUX, kabel `uniprog` w openFPGALoaderze, ładowanie SRAM iCE40, flashrom `type=uniprog` |
| M8 v1.x UART | wykonane w symulatorze: U-0…U-5 (wariant płytki, transport sprzętowy i programowy, bootloader STM32, most RFC 2217 i esptool, AVR UPDI, MSP430 BSL); U-6 (com0com) odłożony (ADR 0016) |
