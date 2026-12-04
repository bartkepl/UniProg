# Zmiany w programie Uniprog

## 1.0.0

Pierwsze wydanie programu konfiguracyjnego dla płytki Uniprog rev. A. Funkcje bez testu na sprzęcie są oznaczone w instrukcji użytkownika (rozdz. 10).

**Programator**

- Wykrywanie programatorów po numerze seryjnym, praca kilku programatorów jednocześnie.
- Okno *Pierwsze uruchomienie*: sterownik WinUSB (instalacja z programu), EEPROM FT232H (porównanie ze wzorcem, zapis z kopią zapasową i weryfikacją), test płytki, wariant płytki (R59).
- Blokady bezpieczeństwa (VREF, zasilanie pamięci I2C, kabel Tag-Connect przy pracy z J4); stan domyślny po każdej operacji.
- Raport diagnostyczny.

**Cele**

- ARM przez OpenOCD: STM32 (F0…WB), nRF52, RP2040, SAM D, urządzenia JTAG; zdjęcie RDP i option bytes STM32; BOOT0 przez AUX.
- FPGA przez openFPGALoader: wykrywanie, SRAM, flash; Gowin GW1N z JTAGSEL_N (kabel `uniprog`).
- SPI NOR: sterownik wbudowany (JEDEC, SFDP, ochrona bloków) i flashrom `type=uniprog`; iCE40: flash i ładowanie SRAM.
- I2C EEPROM 24C01…24CM01 (złącze J4), zasilanie pamięci z programatora.
- UART: bootloader STM32 (AN3155), ESP32 przez esptool i most RFC 2217, AVR UPDI, MSP430 FRAM BSL; transport sprzętowy (R59) i programowy; terminal UART.

**Praca**

- Presety projektów (`*.uniprog.toml`), tryb seryjny dla serii płytek, podgląd hex z porównaniem, pliki ELF, Intel HEX, BIN, TI-TXT i bitstreamy FPGA.
- Menedżer narzędzi (OpenOCD, openFPGALoader, flashrom, esptool) z kontrolą SHA-256; aktualizacje programu z GitHub Releases.
