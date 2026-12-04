# Uniprog

Uniwersalny programator **JTAG / SWD / SPI / I2C** na bazie FTDI FT232H (MPSSE), z wyjściem na złącza Tag-Connect TC2030 (6 pin) i TC2050 (10 pin) oraz osobnym portem I2C do pamięci EEPROM 24Cxx. Poziomy logiczne na złączach Tag-Connect: 1.1–5.5 V (VREF z targetu), na porcie I2C: 0.8–3.3 V. Obsługa przez program konfiguracyjny dla Windows; płytka nie ma przełączników ani zworek.

## Dokumentacja

| Część | Zawartość |
|---|---|
| [Specyfikacja sprzętu](uniprog.md) | pinouty, architektura, zasilanie, połączenia FT232H, mux, translatory, port I2C, mapa GPIO, tryby pracy, BOM, wytyczne PCB, konfiguracje narzędzi, uruchomienie |
| [Weryfikacja płytki rev. A](pcb-rev-a.md) | reguły projektowe, zgodność połączeń, para USB, zasilanie, symulacje, pliki produkcyjne |
| [Uruchomienie płytki rev. A](uruchomienie-rev-a.md) | zasilanie, EEPROM FT232H, sterownik WinUSB, test płytki — wartości oczekiwane |
| [Instrukcja użytkownika](app/uzytkownik.md) | instalacja, pierwsze uruchomienie, podłączenie, operacje dla ARM, FPGA, pamięci i bootloaderów UART, diagnostyka, stan sprawdzenia funkcji na sprzęcie |
| [Program konfiguracyjny](app/index.md) | koncepcja, wymagania, architektura, obsługa programatora, narzędzia zewnętrzne, pamięci, model danych, interfejs, testy, plan |
| [Decyzje (ADR)](adr/README.md) | rejestr decyzji projektowych z uzasadnieniem |

Dokumentacja producentów, na którą powołuje się specyfikacja: [rozdz. 21](uniprog.md#21-dokumentacja-producentow).

## Budowa dokumentacji

```
pip install mkdocs mkdocs-material
python -m mkdocs serve     # podgląd: http://127.0.0.1:8000
python -m mkdocs build     # statyczny serwis w site/
```

Wymagania: `mkdocs` 1.6 i `mkdocs-material` 9.x.
