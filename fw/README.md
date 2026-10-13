# fw — konfiguracje narzędzi hosta

Uniprog nie ma własnego mikrokontrolera ani firmware'u. Katalog zawiera pliki dla narzędzi hosta obsługujących FT232H w trybie MPSSE.

| Plik / katalog | Zawartość |
|---|---|
| `openocd/uniprog-swd.cfg` | konfiguracja adaptera OpenOCD, transport SWD (złącza TC2030 i TC2050) |
| `openocd/uniprog-jtag.cfg` | konfiguracja adaptera OpenOCD, transport JTAG |

Pliki są generowane z mapy GPIO programu (`app/src/uniprog/hw/pins.py`, funkcja `uniprog.tools.openocd.write_fw_configs`); test programu porównuje je z generatorem. Ręczne zmiany są niedozwolone — zmiana mapy GPIO wymaga aktualizacji `hw/pins.py`, specyfikacji ([`doc/uniprog.md`](../doc/uniprog.md), rozdz. 5.4, 13, 14, 17) i ponownego wygenerowania plików.

Użycie bez programu konfiguracyjnego:

```
openocd -f fw/openocd/uniprog-swd.cfg -f target/stm32f4x.cfg
```

Pozostałe narzędzia nie wymagają plików konfiguracyjnych:

| Narzędzie | Sposób użycia |
|---|---|
| openFPGALoader | kabel `ft232` z parą VID/PID Uniprog: `openFPGALoader -c ft232 --vid 0x1209 --pid 0x0001 …` (spec. rozdz. 17.3) |
| flashrom | od v1.x, własny build z `type=uniprog` (ADR 0014, spec. rozdz. 17.4) |
| EEPROM FT232H | pierwszy zapis w FT_PROG według tabeli w spec. rozdz. 6; kolejne zmiany przez program konfiguracyjny |
| I2C EEPROM 24Cxx | program konfiguracyjny (pyftdi); szkic użycia biblioteki w spec. rozdz. 17.6 |
