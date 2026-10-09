# Program konfiguracyjny Uniprog

**Stan:** projekt (propozycja). Implementacja rozpoczyna się po przeglądzie schematu, równolegle z projektem PCB, ponieważ mapa GPIO i stany trybów (`hw/pins.py`) wynikają bezpośrednio ze schematu.

Program z graficznym interfejsem do obsługi programatora Uniprog: wybór rodzaju celu, ustawienie trybu programatora, instrukcja fizycznego podłączenia z pinoutem, uruchomienie operacji. Technologia i licencje: ADR 0007. Kod: katalog `app/`.

---

## 1. Zakres

| Funkcja | Realizacja |
|---|---|
| Wykrycie programatora | enumeracja USB 0403:6014, opis `Uniprog`, numer seryjny; diagnoza sterownika |
| Stan na żywo | `VREF_OK`, `I2C_VCC_OK`, tryb programatora |
| Wybór celu | profile celów (rozdz. 4): kategoria, rodzina, złącze |
| Instrukcja podłączenia | złącze programatora, kabel, rysunek stopki Tag-Connect / pamięci SOIC-8 z nazwami sygnałów, wymagania wobec płytki |
| ARM (SWD, JTAG) | OpenOCD z generowaną konfiguracją adaptera |
| FPGA (JTAG) | openFPGALoader, kabel `ft232` |
| SPI NOR | implementacja wbudowana (pyftdi) lub flashrom |
| I2C EEPROM 24Cxx | implementacja wbudowana (pyftdi) |
| Pierwsze uruchomienie płytki | zapis EEPROM FT232H (rozdz. 6 specyfikacji), test GPIO i LED |
| Praca bez sprzętu | symulowany programator (tryb demonstracyjny, testy) |

Platforma: Windows 10/11, 64-bit. Sterownik USB: WinUSB (instalacja przez Zadig, instrukcja w programie).

---

## 2. Architektura

```
app/src/uniprog/
  hw/        pins.py       mapa GPIO i stany trybów (jedno źródło prawdy, rozdz. 13–14 specyfikacji)
             usb.py        backend libusb, enumeracja, diagnoza sterownika
             board.py      sesje MPSSE: GPIO / I2C / SPI, odczyt stanu, ustawienie trybu
             ft_eeprom.py  konfiguracja EEPROM FT232H
             i2c_eeprom.py sterownik pamięci 24Cxx
             spi_flash.py  sterownik pamięci SPI NOR
             sim.py        symulowany programator i modele pamięci
  tools/     locate.py     wyszukiwanie programów zewnętrznych i ich wersji
             openocd.py    konfiguracja adaptera, polecenia operacji
             fpga.py       openFPGALoader
             flashrom.py   flashrom
  targets/   model.py      profile celów, złącza, pinouty
             targets.toml  definicje profili
  gui/       okno główne, rysunki złączy, strony operacji
```

Warstwy `hw`, `tools` i `targets` nie zależą od Qt; są testowane jednostkowo (`app/tests/`). Warstwa `gui` korzysta z nich i uruchamia procesy narzędzi przez `QProcess`.

### 2.1 Dostęp do programatora

Jednocześnie urządzenie może otworzyć tylko jeden proces. Program:

1. w stanie bezczynnym utrzymuje sesję GPIO (MPSSE) i co 0.5 s odczytuje `VREF_OK` i `I2C_VCC_OK`,
2. przed uruchomieniem narzędzia zewnętrznego ustawia stan domyślny i zwalnia urządzenie,
3. po zakończeniu narzędzia otwiera urządzenie ponownie i przywraca stan domyślny,
4. operacje I2C i SPI wykonuje w sesji I2C/SPI, sterując liniami trybu przez GPIO tej sesji.

Stan domyślny (rozdz. 13 specyfikacji): JTAG/SPI, `I2C_EN = 0`, `I2C_PWR_EN = 0`, `I2C_WP_LO = 0`.

### 2.2 Blokady bezpieczeństwa

| Warunek | Działanie programu |
|---|---|
| Operacja SWD/JTAG/SPI przy `VREF_OK = 0` | blokada z komunikatem „brak napięcia VREF z płytki” |
| Operacja I2C przy `VREF_OK = 1` | blokada: kabel Tag-Connect musi być odłączony |
| Włączenie zasilania I2C przy `I2C_VCC_OK = 1` | zasilanie z programatora nie jest włączane; pamięć zasilana z płytki |
| Brak opisu `Uniprog` w EEPROM FT232H | ostrzeżenie i propozycja konfiguracji (rozdz. 6) |
| Profil 6-pin SWD | przypomnienie: pin 3 płytki musi być nRESET |
| Profil 6-pin JTAG/SPI | przypomnienie: pin 3 płytki musi być TDI/MOSI |

---

## 3. Interfejs użytkownika

Okno główne:

- **pasek urządzenia** (u góry): wybór programatora, numer seryjny, wskaźniki `VREF` i `I2C VCC`, aktualny tryb, przycisk odświeżenia,
- **panel celu** (z lewej): lista profili pogrupowana w kategorie, wybór rodziny i złącza; wybór profilu ustawia tryb programatora,
- **zakładka „Podłączenie”**: złącze programatora z podświetleniem, kabel, rysunek stopki Tag-Connect lub pamięci SOIC-8 widziany od strony płytki, tabela pinów z nazwami sygnałów i kolorami funkcji, lista kontrolna wymagań wobec płytki,
- **zakładka „Operacje”**: plik, adres, przyciski operacji (zapis, weryfikacja, kasowanie, odczyt, reset, identyfikacja), pasek postępu,
- **zakładka „Log”**: wyjście narzędzi i komunikaty programu,
- **menu „Programator”**: konfiguracja EEPROM FT232H, test GPIO, ścieżki narzędzi, instrukcja sterownika, tryb symulacji.

Kolory funkcji pinów: zasilanie VREF — czerwony, GND — szary ciemny, zegar — niebieski, dane do celu — zielony, dane z celu — pomarańczowy, reset — fioletowy, AUX — brązowy, nieużywany — szary jasny.

Układ okna (szkic):

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ Programator: [Uniprog  SN UP000123 ▼]   VREF ● 3.3 V wykryte   I2C VCC ○   ⟳ │
│ Tryb: SWD                                                                    │
├──────────────────────┬───────────────────────────────────────────────────────┤
│ CEL                  │ [Podłączenie] [Operacje] [Log]                        │
│ ▾ ARM                │                                                       │
│   ● STM32 (SWD)      │  1. Podłącz kabel TC2030-IDC-NL do złącza J1          │
│   ○ ARM Cortex (JTAG)│     „TC2030 6-pin” programatora (klucz do góry).      │
│ ▾ FPGA               │                                                       │
│   ○ JTAG (auto)      │   Programator J1 (widok z góry)   Stopka na płytce    │
│   ○ iCE40 (flash)    │    ┌─┬─────┬─┐                     2     4     6      │
│ ▾ Pamięci            │    │1 VREF   │                    SWDIO  –   SWCLK   │
│   ○ SPI NOR          │    │3 nRESET │                     ●     ●     ●      │
│   ○ I2C 24Cxx        │    │5 GND    │  ◄── kabel ──►      ●     ●     ●      │
│                      │    │ …       │                     1     3     5      │
│ Rodzina: [STM32F4 ▼] │    └─────────┘                    VREF nRESET GND     │
│ Złącze:  ● TC2030    │                                                       │
│          ○ TC2050    │  2. Płytka: pin 3 = nRESET, VREF z szyny I/O MCU.     │
│                      │  ⚠ Ustawienia ręczne: brak (płytka bez zworek).       │
└──────────────────────┴───────────────────────────────────────────────────────┘
```

Pozycja „Ustawienia ręczne” jest stałym elementem instrukcji. Dla obecnej konstrukcji zawsze brzmi „brak” (ADR 0005); gdyby kolejna rewizja płytki wprowadziła zworki, profil celu podaje ich wymagane położenie.

---

## 4. Profile celów

Plik `targets.toml`. Każdy profil określa:

| Pole | Znaczenie |
|---|---|
| `id`, `name`, `category` | identyfikator, nazwa, grupa na liście |
| `interface` | `swd`, `jtag`, `spi`, `i2c` |
| `connectors` | dozwolone złącza: `tc2030`, `tc2050`, `soic8` |
| `backend` | `openocd`, `openfpgaloader`, `spi-builtin`, `flashrom`, `i2c-builtin` |
| `families` | warianty (np. rodziny STM32 z plikiem `target/*.cfg` OpenOCD, typy pamięci 24Cxx) |
| `operations` | dostępne operacje |
| `labels` | nadpisanie nazw sygnałów na pinach (np. CRESET_B, CDONE, BOOT0) |
| `notes` | wymagania wobec płytki i uwagi wyświetlane w instrukcji |
| `host_reset` | dla SPI na złączu 10-pin: trzymanie hosta w resecie (pin 10) |

Dodanie celu nie wymaga zmian w kodzie, o ile używa istniejącego interfejsu i narzędzia.

---

## 5. Narzędzia zewnętrzne

| Narzędzie | Wymagana wersja | Wywołanie |
|---|---|---|
| OpenOCD | 0.12 lub nowszy (sterownik `ftdi`) | `openocd -f <adapter.cfg> -f <target.cfg> -c "<polecenia>"` |
| openFPGALoader | 0.12 lub nowszy | `openFPGALoader -c ft232 --ftdi-serial <SN> ...` |
| flashrom | 1.3 lub nowszy | `flashrom -p ft2232_spi:type=232H,serial=<SN>,divisor=<n>[,gpiol2=H] ...` |

Konfiguracja adaptera OpenOCD jest generowana z mapy GPIO (`hw/pins.py`) do katalogu tymczasowego; wzorcowe pliki w `fw/openocd/` powstają z tego samego generatora.

Położenie narzędzi: ustawienia programu, następnie `PATH`, następnie typowe katalogi instalacji. Program wyświetla wersję wykrytego narzędzia.

---

## 6. Sterowniki pamięci wbudowane

### 6.1 I2C EEPROM 24Cxx

| Typ | Rozmiar | Strona | Adres w pamięci |
|---|---|---|---|
| 24C01 | 128 B | 8 B | 1 bajt |
| 24C02 | 256 B | 8 B | 1 bajt |
| 24C04 | 512 B | 16 B | 1 bajt + A8 w adresie urządzenia |
| 24C08 | 1 KiB | 16 B | 1 bajt + A8–A9 |
| 24C16 | 2 KiB | 16 B | 1 bajt + A8–A10 |
| 24C32 | 4 KiB | 32 B | 2 bajty |
| 24C64 | 8 KiB | 32 B | 2 bajty |
| 24C128 | 16 KiB | 64 B | 2 bajty |
| 24C256 | 32 KiB | 64 B | 2 bajty |
| 24C512 | 64 KiB | 128 B | 2 bajty |
| 24CM01 | 128 KiB | 256 B | 2 bajty + A16 |

Zapis stronami nieprzekraczającymi granicy strony, koniec cyklu zapisu wykrywany pollingiem ACK (limit 20 ms na stronę). Operacje: skan magistrali, odczyt, zapis, weryfikacja, kasowanie (wypełnienie 0xFF).

### 6.2 SPI NOR

Identyfikacja JEDEC (0x9F), rozmiar z tablicy SFDP (0x5A), a gdy jej brak — z bajtu pojemności JEDEC. Odczyt 0x03, zapis stron 256 B (0x02), kasowanie sektorów 4 KiB (0x20) lub bloków 64 KiB (0xD8), kasowanie całości (0xC7), status 0x05, zdjęcie ochrony bloków (zapis rejestru statusu 0x01). Pamięci powyżej 16 MiB: tryb adresu 4-bajtowego (0xB7 / 0xE9). Na złączu 10-pin program może trzymać host w resecie (pin 10).

---

## 7. Dystrybucja

PyInstaller w trybie katalogu (`--onedir`): biblioteki Qt i libusb pozostają osobnymi plikami DLL (wymóg LGPL, ADR 0007). Paczka zawiera `LICENSE` (MIT), `THIRD_PARTY_LICENSES.md` i teksty licencji zależności. Narzędzia zewnętrzne nie wchodzą w skład paczki.

---

## 8. Testy

- testy jednostkowe warstw `hw`, `tools`, `targets` na modelach symulowanych (`pytest`),
- tryb symulacji w programie do sprawdzenia interfejsu bez sprzętu,
- testy na sprzęcie według rozdz. 18 specyfikacji.

---

## 9. Profile początkowe

| Profil | Interfejs | Złącza | Narzędzie | Uwagi |
|---|---|---|---|---|
| STM32 | SWD | TC2030, TC2050 | OpenOCD | rodziny F0/F1/F3/F4/F7/G0/G4/H7/L0/L4/U5/WB; BOOT0 przez AUX (10-pin) |
| ARM Cortex-M (inne) | SWD | TC2030, TC2050 | OpenOCD | nRF52, RP2040 (bez multidrop), SAMD; wybór pliku `target/*.cfg` |
| ARM / urządzenie JTAG | JTAG | TC2030, TC2050 | OpenOCD | skan łańcucha, plik konfiguracji użytkownika |
| FPGA (JTAG) | JTAG | TC2030, TC2050 | openFPGALoader | wykrycie układu, ładowanie SRAM, zapis flash konfiguracyjnego |
| Lattice iCE40 | SPI | TC2050 | wbudowany SPI / flashrom | CRESET_B (pin 10) trzymany nisko, CDONE (pin 7) odczytywany |
| SPI NOR | SPI | TC2030, TC2050 | wbudowany SPI / flashrom | 10-pin: opcja resetu hosta |
| I2C EEPROM 24Cxx | I2C | SOIC-8 (J4) | wbudowany I2C | wybór typu 24C01…24CM01, zasilanie z płytki lub programatora |

---

## 10. Etapy realizacji

Kolejność prac w projekcie: najpierw schemat, następnie równolegle program i PCB. Mapa GPIO zostaje zamrożona po przeglądzie schematu i od tego momentu jest wspólnym punktem odniesienia dla programu i płytki.

| Etap | Zakres | Warunek rozpoczęcia |
|---|---|---|
| 1 | model złączy i pinoutów, profile celów, rysunki złączy, okno z panelem celu i instrukcją podłączenia | schemat po przeglądzie |
| 2 | generatory konfiguracji i poleceń narzędzi, wyszukiwanie narzędzi, uruchamianie procesów i log | schemat po przeglądzie |
| 3 | sterowniki 24Cxx i SPI NOR z modelami symulowanymi i testami | schemat po przeglądzie |
| 4 | obsługa programatora: enumeracja, diagnoza sterownika, odczyt stanu, ustawianie trybów, blokady | zmontowana płytka |
| 5 | konfiguracja EEPROM FT232H, test GPIO / LED (pierwsze uruchomienie) | zmontowana płytka |
| 6 | paczka PyInstaller, licencje zależności, instrukcja instalacji | – |

Etapy 1–3 powstają równolegle z projektem PCB; etapy 4–5 po zmontowaniu płytki.

---

## 11. Otwarte punkty

1. Język interfejsu: tylko polski czy polski i angielski (Qt Linguist) — wpływa na sposób zapisu tekstów od etapu 1.
2. Dostarczanie narzędzi zewnętrznych: wyłącznie instalacja przez użytkownika czy pobieranie oficjalnych wydań przez program przy pierwszym uruchomieniu (OpenOCD xPack, openFPGALoader).
3. Zakres profili w pierwszej wersji (tabela w rozdz. 9).
4. Zapis konfiguracji EEPROM FT232H: pyftdi nie udostępnia ustawienia typu portu i sterownika dla FT232H przez `set_property`; program modyfikuje bajty 0x00–0x01 obrazu i przelicza sumę kontrolną (`Ftdi.calc_eeprom_checksum`, `Ftdi.write_eeprom`). Weryfikacja na sprzęcie.
