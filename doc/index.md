# Uniprog

Uniwersalny programator **JTAG / SWD / SPI / I2C** na bazie FTDI FT232H (MPSSE), z wyjściem na złącza Tag-Connect TC2030 (6 pin) i TC2050 (10 pin) oraz osobnym portem I2C do pamięci EEPROM 24Cxx. Poziomy logiczne na złączach Tag-Connect: 1.1–5.5 V (VREF z targetu), na porcie I2C: 0.8–3.3 V.

## Dokumentacja

| Część | Zawartość |
|---|---|
| [Specyfikacja](uniprog.md) | pinouty, architektura, zasilanie, połączenia FT232H, mux, translatory, port I2C, mapa GPIO, tryby pracy, BOM, wytyczne PCB, konfiguracje narzędzi, plan uruchomienia |
| [Decyzje (ADR)](adr/README.md) | rejestr decyzji projektowych z uzasadnieniem |

## Budowa dokumentacji

```
python -m mkdocs serve     # podgląd: http://127.0.0.1:8000
python -m mkdocs build     # statyczny serwis w site/
```

Wymagania: `mkdocs` 1.6 i `mkdocs-material` 9.x.
