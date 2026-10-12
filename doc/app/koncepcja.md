# Program konfiguracyjny Uniprog

**Stan:** koncepcja — opis ogólny. Wymagania szczegółowe, architektura i plan: [index.md](index.md).

Program z graficznym interfejsem do obsługi programatora Uniprog: wybór rodzaju celu, ustawienie trybu programatora, instrukcja fizycznego podłączenia z pinoutem, uruchomienie operacji. Technologia i licencje: ADR 0007. Kod: katalog `app/`; szczegóły w dokumentach tego rozdziału.

---

## 1. Zakres

| Funkcja | Realizacja |
|---|---|
| Wykrycie programatora | enumeracja USB po parze VID/PID Uniprog (ADR 0014), opis `Uniprog`, numer seryjny; 0403:6014 = programator bez konfiguracji; diagnoza sterownika |
| Stan na żywo | `VREF_OK`, `I2C_VCC_OK`, tryb programatora |
| Wybór celu | profile celów (rozdz. 4): kategoria, rodzina, złącze |
| Instrukcja podłączenia | złącze programatora, kabel, rysunek stopki Tag-Connect / pamięci SOIC-8 z nazwami sygnałów, wymagania wobec płytki |
| ARM (SWD, JTAG) | OpenOCD z generowaną konfiguracją adaptera |
| FPGA (JTAG) | openFPGALoader, kabel `ft232` |
| SPI NOR | implementacja wbudowana (pyftdi); flashrom od v1.x (własny build) |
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
- **menu „Programator”**: konfiguracja EEPROM FT232H, test GPIO, narzędzia (instalacja, aktualizacja, ścieżki), sterownik USB, tryb symulacji,
- **menu „Pomoc”**: aktualizacje programu, licencje, wersje narzędzi.

Język interfejsu: polski. Teksty interfejsu są zebrane w jednym module, bez mechanizmu tłumaczeń.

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
| openFPGALoader | 1.0 lub nowszy | `openFPGALoader -c <kabel> --usb-serial-num <SN> ...` |
| flashrom (v1.x, własny build) | 1.3 lub nowszy + łatka `type=uniprog` | `flashrom -p ft2232_spi:type=uniprog,serial=<SN>,divisor=<n>[,gpiol2=H] ...` |

Konfiguracja adaptera OpenOCD jest generowana z mapy GPIO (`hw/pins.py`) do katalogu tymczasowego; wzorcowe pliki w `fw/openocd/` powstają z tego samego generatora.

### 5.1 Menedżer narzędzi

Program sprawdza przy starcie (i na żądanie) obecność i wersje narzędzi oraz dostępność nowszych wydań. Dla każdego narzędzia użytkownik wybiera: zainstaluj, zaktualizuj, pomiń albo wskaż własną instalację. Narzędzia instalowane przez program trafiają do `%LocalAppData%\Uniprog\tools\<narzędzie>\<wersja>`; poprzednia wersja pozostaje do czasu poprawnego uruchomienia nowej.

| Narzędzie | Źródło | Uwagi |
|---|---|---|
| OpenOCD | oficjalne wydania xPack (`xpack-openocd-<wersja>-win32-x64.zip`, GitHub) | archiwum ZIP z sumą SHA-256 publikowaną obok; samodzielne |
| openFPGALoader | wydania repozytorium Uniprog (statyczny `openFPGALoader.exe`) | projekt publikuje dla Windows tylko pakiety MSYS2 zależne od bibliotek MSYS2; samodzielny plik powstaje w CI repozytorium Uniprog przez kompilację skrośną opisaną w dokumentacji openFPGALoadera |
| flashrom (v1.x) | wydania repozytorium Uniprog (własny build z `type=uniprog`) | oficjalny flashrom nie obsługuje pary VID/PID Uniprog (ADR 0014); w v1 SPI NOR obsługuje implementacja wbudowana |

Pobrane archiwa są weryfikowane sumą SHA-256 przed rozpakowaniem. Wersje i adresy wydań pochodzą z API GitHub Releases.

### 5.2 Sterownik USB

Program i narzędzia korzystają z libusb, więc FT232H wymaga sterownika WinUSB. Program wykrywa urządzenie z innym sterownikiem (otwarcie kończy się `LIBUSB_ERROR_NOT_SUPPORTED`) i proponuje instalację przez `wdi-simple` (libwdi, LGPL-3.0, osobny plik wykonywalny, wymaga zgody UAC). Sterownik jest przypisywany wyłącznie do pary VID/PID Uniprog zapisanej w EEPROM (ADR 0014), więc inne adaptery FT232H zachowują sterownik FTDI.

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

## 7. Instalacja i aktualizacje programu

Instalator i automatyczne aktualizacje: **Velopack** (MIT; pakiet Pythona `velopack`, narzędzie `vpk` do budowy paczek).

- Program jest budowany PyInstallerem w trybie katalogu (`--onedir`): biblioteki Qt i libusb pozostają osobnymi plikami DLL (wymóg LGPL, ADR 0007).
- `vpk pack` tworzy instalator `Setup.exe` i paczki aktualizacji (pełne i różnicowe). Instalacja w profilu użytkownika (`%LocalAppData%\Uniprog`), bez uprawnień administratora, ze skrótem w menu Start.
- Pierwszą instrukcją programu jest `velopack.App().run()` (obsługa zdarzeń instalacji i aktualizacji). Program sprawdza aktualizacje przy starcie, pokazuje listę zmian i instaluje nową wersję po potwierdzeniu, z ponownym uruchomieniem.
- Źródło aktualizacji: GitHub Releases repozytorium Uniprog. Dopóki repozytorium jest prywatne, aktualizacje są wyłączone, a paczki instaluje się ręcznie.
- Budowa paczek: GitHub Actions (Windows) — PyInstaller, `vpk pack`, statyczny openFPGALoader, publikacja w Releases. Komputer budujący wymaga .NET SDK (narzędzie `vpk`).
- Paczka zawiera `LICENSE` (MIT), `THIRD_PARTY_LICENSES.md` i teksty licencji zależności. OpenOCD i openFPGALoader nie wchodzą w skład instalatora; instaluje je menedżer narzędzi (rozdz. 5.1).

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
| Gowin GW1N / GW1NR (np. GW1N-9C) | JTAG | TC2050 | openFPGALoader | SRAM i wbudowany flash; pin 10 = RECONFIG_N, pin 7 = JTAGSEL_N (rozdz. 9.1) |
| Lattice iCE40 | SPI | TC2050 | wbudowany SPI (flashrom od v1.x) | CRESET_B (pin 10) trzymany nisko, CDONE (pin 7) odczytywany |
| SPI NOR | SPI | TC2030, TC2050 | wbudowany SPI (flashrom od v1.x) | 10-pin: opcja resetu hosta |
| I2C EEPROM 24Cxx | I2C | SOIC-8 (J4) | wbudowany I2C | wybór typu 24C01…24CM01, zasilanie z płytki lub programatora |

### 9.1 Gowin GW1N na złączu 10-pin

| Pin TC2050 | Sygnał Gowin | Funkcja |
|---|---|---|
| 1 | VCCIO banku z pinami JTAG | VREF |
| 2 / 4 / 6 / 8 | TMS / TCK / TDO / TDI | JTAG |
| 7 | JTAGSEL_N | AUX: stan niski przywraca funkcję JTAG pinom użytym jako GPIO (DS100, UG103); na płytce przez 1 kΩ |
| 10 | RECONFIG_N | reset open-drain: ponowne ładowanie konfiguracji |
| 3, 5, 9 | GND | |

- Gdy projekt FPGA zostawia piny JTAG jako dedykowane (ustawienie domyślne Gowin EDA), pin 7 nie jest potrzebny.
- Gdy piny JTAG są użyte jako GPIO, JTAGSEL_N musi pozostawać w stanie niskim przez cały czas operacji JTAG (działa poziomem). openFPGALoader z kablem `ft232` nie steruje linii ACBUS, więc nie utrzyma AUX w stanie niskim. Rozwiązanie: dodatkowa definicja kabla `uniprog` w openFPGALoaderze z wartościami górnego bajtu `AUX_DIR = 1`, `AUX_DATA = 0`; wbudowana w statyczny build z CI repozytorium Uniprog (łatka lokalna, bez zgłaszania do projektu, ADR 0012).
- Układ sygnałów jest zgodny z płytką SFP-xSPI Bridge (TC2050: nReset → RECONFIG_N, AUX → JTAGSEL_N).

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
| 6 | Velopack (instalator, aktualizacje), menedżer narzędzi, CI z budową openFPGALoadera i paczek, licencje zależności | – |

Etapy 1–3 powstają równolegle z projektem PCB; etapy 4–5 po zmontowaniu płytki.

---

## 11. Otwarte punkty

1. Definicja kabla `uniprog` w openFPGALoaderze (rozdz. 9.1): wartości bajtów po zamrożeniu mapy GPIO.
2. Zapis konfiguracji EEPROM FT232H: pyftdi nie udostępnia ustawienia typu portu i sterownika dla FT232H przez `set_property`; program modyfikuje bajty 0x00–0x01 obrazu i przelicza sumę kontrolną (`Ftdi.calc_eeprom_checksum`, `Ftdi.write_eeprom`). Weryfikacja na sprzęcie.

Rozstrzygnięte 2026-10-12: aktualizacje wyłącznie z publicznych wydań GitHub, bez tokenu (ADR 0008).

Rozstrzygnięte 2026-10-09: język interfejsu polski; instalator i aktualizacje przez Velopack z menedżerem narzędzi (rozdz. 5.1, 7); profile z rozdz. 9 łącznie z Gowin GW1N na złączu 10-pin.
