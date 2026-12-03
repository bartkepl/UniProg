# Program konfiguracyjny

Program z graficznym interfejsem do obsługi programatora Uniprog (Windows, Python + PySide6 + pyftdi). Kod: katalog `app/`.

## Dokumentacja

| Dokument | Zawartość |
|---|---|
| [Koncepcja](koncepcja.md) | cel, zakres, profile, instalacja i aktualizacje — opis ogólny |
| [Wymagania](wymagania.md) | wymagania funkcjonalne (WF) i niefunkcjonalne (WN) z priorytetami i kryteriami akceptacji |
| [Architektura](architektura.md) | warstwy i pakiety, wątki, automat stanów urządzenia, interfejsy, model zadań, błędy, logowanie |
| [Obsługa programatora](sprzet.md) | mapa bitów GPIO, stany trybów, kolejność przejść, blokady, EEPROM FT232H, sterownik USB |
| [Narzędzia zewnętrzne](narzedzia.md) | OpenOCD, openFPGALoader, flashrom: konfiguracje, polecenia, parsowanie; menedżer narzędzi |
| [Pamięci](pamieci.md) | wbudowane sterowniki I2C EEPROM i SPI NOR, bootloader STM32 przez UART, podgląd hex |
| [Model danych](dane.md) | złącza, profile celów, presety projektów, ustawienia, log operacji |
| [Interfejs](interfejs.md) | okno główne, zakładki, dialogi, zasady prezentacji |
| [Testy](testy.md) | poziomy testów, symulator, testy sprzętowe, CI |
| [Protokół testów sprzętowych](testy-sprzetowe.md) | wyniki TS-01…TS-12 na zmontowanych płytkach |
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
| M5 sprzęt | w toku: sterownik pyftdi (sesje GPIO/I2C/SPI/UART, enumeracja z rozpoznaniem sterownika i konfiguracji), odczyt i porównanie EEPROM, test płytki, raport diagnostyczny, wariant płytki (R59) i terminal UART, blokada nRF52 zgłaszana z przyczyną — sprawdzone na płytce UP000001 (TS-01…TS-03, TS-13, TS-15, [protokół](testy-sprzetowe.md)); zapis EEPROM z kopią i weryfikacją (S1), instalacja WinUSB przez `wdi-simple` budowany w CI (S2), okno pierwszego uruchomienia (S3), odczyt i zapis option bytes STM32 z weryfikacją (S4) — symulator i atrapy; do zrobienia: testy H1–H5 ([plan](plan.md), rozdz. 2) |
| M6 wydanie v1 | – |
| M7 v1.x | – |
| M8 v1.x UART | U-0 wariant płytki i U-1 UART sprzętowy z terminalem — wykonane w M5; U-2…U-6 — S6, S8 |
