# fw — konfiguracje i skrypty hosta

Uniprog nie ma własnego mikrokontrolera. Katalog zawiera pliki dla narzędzi hosta obsługujących FT232H w trybie MPSSE:

| Plik / katalog | Zawartość |
|---|---|
| `openocd/` | konfiguracje adaptera OpenOCD (`uniprog-swd.cfg`, `uniprog-jtag.cfg`) — generowane z `app/src/uniprog/hw/pins.py` (`uniprog.tools.openocd.write_fw_configs`); test programu porównuje je z generatorem |
| `eeprom/` | konfiguracja `ftdi_eeprom` (opis „Uniprog”, numer seryjny) |
| `i2c/` | skrypty pyftdi do odczytu i zapisu pamięci 24Cxx przez port J4 |

Wartości `layout_init`, maski GPIO i stany trybów wynikają z rozdziałów 13, 14 i 17 specyfikacji ([`doc/uniprog.md`](../doc/uniprog.md)); zmiana mapy GPIO wymaga aktualizacji wszystkich plików w tym katalogu.
