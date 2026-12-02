# Obsługa programatora

Zasady sterowania programatorem w programie. Źródło: specyfikacja sprzętu `doc/uniprog.md` (rozdz. 5.4, 6, 13, 14) i schemat w `pcb/`. Implementacja: `hw/pins.py`, `hw/board.py`, `hw/ft_eeprom.py`, `core/interlocks.py`.

---

## 1. Mapa bitów (`hw/pins.py`)

Słowo 16-bitowe: bity 0–7 = ADBUS0–7, bity 8–15 = ACBUS0–7.

| Bit | Maska | Nazwa | Kierunek w sesji GPIO | Uwagi |
|---|---|---|---|---|
| 0 | 0x0001 | `MP_TCK` | wejście (sesja GPIO) / MPSSE | |
| 1 | 0x0002 | `MP_TDI` | wejście / MPSSE | |
| 2 | 0x0004 | `MP_TDO` | wejście | |
| 3 | 0x0008 | `MP_TMS` | wejście / MPSSE | CS w SPI |
| 4 | 0x0010 | `DIO_DIR` | wyjście | R18 pull-up |
| 5 | 0x0020 | `J1P3_DIR` | wyjście | R19 pull-up |
| 6 | 0x0040 | `RST10_DIR` | wyjście | R20 pull-down |
| 7 | 0x0080 | `I2C_EN` | wyjście | R21 pull-down |
| 8 | 0x0100 | `MODE_SWD` | wyjście | R22 pull-down |
| 9 | 0x0200 | `AUX_DATA` | wejście (wyjście tylko przy użyciu AUX) | R23 pull-down, R11 1 kΩ |
| 10 | 0x0400 | `AUX_DIR` | wyjście | R24 pull-down |
| 11 | 0x0800 | `LED_ACT` | wyjście | |
| 12 | 0x1000 | `VREF_OK` | wejście | IC2A |
| 13 | 0x2000 | `I2C_VCC_OK` | wejście | IC2B |
| 14 | 0x4000 | `I2C_PWR_EN` | wyjście | R25 pull-down |
| 15 | 0x8000 | `I2C_WP_LO` | wyjście | R26 pull-down |

Maska wyjść sterujących w sesji GPIO: `CONTROL_OUT = 0xCDF0`. Z użyciem AUX jako wyjścia: `0xCFF0`.

## 2. Stany trybów

| Stan | Wartość | Opis |
|---|---|---|
| `DEFAULT` | 0x0030 | JTAG/SPI, translatory U7 i U12 jako wyjścia, I2C wyłączone, zasilanie I2C wyłączone; równy stanowi z rezystorów (rozdz. 13 specyfikacji) |
| `SPI_HOST_RESET` | 0x0070 | `DEFAULT` + `RST10_DIR` — host na złączu 10-pin w resecie |
| `I2C_IDLE` | 0x0910 | `MODE_SWD`, `DIO_DIR`, `LED_ACT`; `J1P3_DIR = 0` |
| `I2C_ACTIVE` | 0x0990 | `I2C_IDLE` + `I2C_EN` |
| `+ I2C_PWR_EN` | +0x4000 | zasilanie pamięci z programatora |
| `+ I2C_WP_LO` | +0x8000 | wymuszenie WP = 0 (tylko w trakcie zapisu) |
| SWD (OpenOCD) | `layout_init 0x0110` | ustawiane przez OpenOCD; program nie trzyma urządzenia |
| JTAG (OpenOCD) | `layout_init 0x0038` | jw. |

Sesja GPIO w stanie bezczynnym utrzymuje `DEFAULT`, niezależnie od wybranego profilu: tryby SWD, JTAG i SPI ustawia narzędzie albo zadanie w chwili operacji. Wybór profilu (WF-13) zmienia stan programatora tylko dla profili I2C, i to dopiero przy starcie zadania. Stan `DEFAULT` w bezczynności jest bezpieczny dla każdego podłączonego targetu i nie wymusza stanów na pinach poza tymi, które daje sam układ rezystorów.

## 3. Przejścia

Kolejność zapisów ma znaczenie: mux musi zostać przełączony, zanim translator U12 zacznie sterować stroną A.

**Wejście w I2C** (z `DEFAULT`):

1. odczyt stanu: `VREF_OK = 0` (inaczej `InterlockError`),
2. zapis bajtu ACBUS: `MODE_SWD = 1`, `LED_ACT = 1`,
3. zapis bajtu ADBUS: `J1P3_DIR = 0`, `DIO_DIR = 1`,
4. zasilanie (opcjonalnie, rozdz. 5): odczyt `I2C_VCC_OK = 0` → `I2C_PWR_EN = 1` → odczekanie 10 ms → odczyt `I2C_VCC_OK = 1` (inaczej wyłączenie i błąd „brak napięcia na J4.8 — zwarcie lub przeciążenie”),
5. `I2C_EN = 1` przy bezczynnej magistrali.

**Wyjście z I2C** (także w `finally`):

1. `I2C_EN = 0`,
2. `I2C_WP_LO = 0`, `I2C_PWR_EN = 0`,
3. zapis bajtu ADBUS: `J1P3_DIR = 1`, `DIO_DIR = 1`,
4. zapis bajtu ACBUS: `MODE_SWD = 0`, `LED_ACT = 0`.

**Przed narzędziem zewnętrznym:** `DEFAULT`, zamknięcie sesji. **Po narzędziu:** otwarcie sesji GPIO, `DEFAULT`, odczyt stanu.

**SPI wbudowane:** sesja SPI (pyftdi `SpiController`, CS0 = ADBUS3), `DEFAULT` lub `SPI_HOST_RESET` przez porty GPIO sesji; po operacji `DEFAULT`.

## 4. Sesje pyftdi

| Sesja | Klasa pyftdi | Piny protokołu | GPIO dostępne przez |
|---|---|---|---|
| GPIO | `GpioMpsseController` (szerokość 16) | – | `read()` / `write()` |
| I2C | `I2cController` (drive-zero włączane przez pyftdi) | ADBUS0–2 | `get_gpio()` — bity 3–15 |
| SPI | `SpiController(cs_count=1)` | ADBUS0–3 | `get_gpio()` — bity 4–15 |
| UART | `Ftdi` w trybie UART (`set_bitmode(0, RESET)`), 8N1, bez kontroli przepływu | ADBUS0 (TXD), ADBUS1 (RXD przez R59) | brak — linie określają rezystory (stan spoczynkowy, spec. rozdz. 13) |

Adres urządzenia: `ftdi://0x1209:0x0001:<numer seryjny>/1` po zarejestrowaniu pary Uniprog w pyftdi (`Ftdi.add_custom_vendor`, `Ftdi.add_custom_product`, ADR 0014); urządzenie bez numeru seryjnego (pusty EEPROM): `ftdi://0x0403:0x6014:<magistrala>:<adres>/1` (wartości szesnastkowo). Częstotliwość odpytywania stanu w sesji GPIO: 2 Hz.

Zasady implementacji (`hw/ftdi_board.py`):

- Każda sesja otwiera silnik MPSSE od razu ze stanem docelowym linii (parametr `initial` pyftdi) i kierunkiem `CONTROL_OUT` — otwarcie nie daje szpilki na liniach DIR i EN.
- Sesja I2C: `I2cController.configure()` wyznacza zbiór linii GPIO z wartości `initial`, dlatego po otwarciu sesja deklaruje wszystkie linie 3–15 (`set_gpio_direction`) i natychmiast zapisuje `DEFAULT`. Bez tego zapisu pyftdi używa w poleceniach magistrali młodszego bajtu równego 0, co zerowałoby `DIO_DIR` i `J1P3_DIR` przy pierwszej transakcji.
- Test płytki rozszerza zbiór wyjść sesji GPIO do `TEST_OUTPUTS` = 0xCDFB (kierunek jak w OpenOCD); ADBUS2 (`MP_TDO`) pozostaje wejściem, bo steruje nim mux. Koniec testu zeruje te linie i przywraca `CONTROL_OUT`.
- Sesja UART (ADR 0015, 0016): otwierana po sprawdzeniu BL-1 w sesji GPIO i jej zamknięciu; DTR# (ADBUS4 = `DIO_DIR`) i RTS# (ADBUS2, przez R9 na `TDO_A`) ustawiane jawnie na poziom nieaktywny (pin w stanie wysokim) — `DIO_DIR` zachowuje stan domyślny, a RTS# odpowiada poziomowi spoczynkowemu RX. Zamknięcie sesji otwiera sesję GPIO ze stanem `DEFAULT`.
- Wykrywanie wariantu płytki (`hw/variant.py`): przy otwarciu programatora bez VREF sesja GPIO steruje `MP_TDI` (0, 1, 0) przy `MODE_SWD = 0` i odczytuje `MP_TDO`; odczyt podążający za `MP_TDI` oznacza R59, stały stan wysoki — brak R59. Wynik zapisywany w ustawieniach dla numeru seryjnego; ustawienie ręczne (Programator → Wariant płytki) ma pierwszeństwo.
- Wyjątki pyftdi, pyusb i błędy wyszukiwania urządzenia (`UsbToolsError`) są zamieniane na `DeviceError`; brak potwierdzenia I2C na `NackError`.

## 5. Blokady (`core/interlocks.py`)

| Id | Warunek | Działanie |
|---|---|---|
| BL-1 | operacja SWD/JTAG/SPI przy `VREF_OK = 0` | odmowa: „brak napięcia VREF z płytki targetu” |
| BL-2 | operacja I2C przy `VREF_OK = 1` | odmowa: „odłącz kabel Tag-Connect” |
| BL-3 | włączenie `I2C_PWR_EN` przy `I2C_VCC_OK = 1` | odmowa włączenia; pamięć zasilana z płytki |
| BL-4 | `I2C_VCC_OK = 0` po 10 ms od włączenia zasilania | wyłączenie zasilania, błąd |
| BL-5 | operacja I2C bez zasilania (`I2C_VCC_OK = 0` i zasilanie z programatora niedozwolone w presecie) | odmowa: „brak zasilania pamięci” |
| BL-6 | zmiana `I2C_EN` w trakcie transmisji | niedozwolona w kodzie (asercja w `I2cSession`) |
| BL-7 | `I2C_WP_LO = 1` poza krokiem zapisu | niedozwolone; krok zapisu ustawia i zdejmuje w `finally` |
| BL-8 | profil 6-pin SWD/JTAG/SPI | potwierdzenie ostrzeżenia o funkcji pinu 3 raz na sesję |

Blokady BL-1…BL-5 sprawdzane są bezpośrednio przed operacją (świeży odczyt GPIO), nie na podstawie stanu z odpytywania.

## 6. EEPROM FT232H (`hw/ft_eeprom.py`)

Pierwszy zapis pustej pamięci wykonuje FT_PROG (urządzenie 0403:6014 ze sterownikiem FTDI, ADR 0014; procedura: [uruchomienie-rev-a.md](../uruchomienie-rev-a.md), krok U2). Program odczytuje EEPROM po każdym podłączeniu programatora i porównuje go ze wzorcem (`ft_eeprom.compare`): niezgodność pól krytycznych daje ostrzeżenie w pasku stanu i w logu, a szczegóły pokazuje dialog Programator → EEPROM programatora (pole, miejsce w FT_PROG, wzorzec, odczyt). Suma kontrolna jest sprawdzana informacyjnie — FT232H z błędną sumą ignoruje EEPROM i zgłasza się jako 0403:6014.

Zapis EEPROM przez program (urządzenie z parą Uniprog i sterownikiem WinUSB) następuje po weryfikacji odczytu na sprzęcie. Obraz budowany na bazie odczytu, następnie:

| Adres | Pole | Wartość | Metoda |
|---|---|---|---|
| 0x02–0x05 | VID / PID | para Uniprog (`UNIPROG_VID`, `UNIPROG_PID`, ADR 0014) | `set_property('vendor_id', …)`, `set_property('product_id', …)` |
| 0x00 bity 3:0 | typ portu | 0 (UART/RS232) | modyfikacja obrazu |
| 0x00 bit 4 | sterownik VCP | 0 (D2XX) | modyfikacja obrazu |
| 0x01 bit 7 | suspend on ACBUS7 low | 0 | modyfikacja obrazu |
| 0x08 bit 5 | remote wakeup | 0 | `set_property('remote_wakeup', False)` |
| 0x08 bit 6 | self powered | 0 | `set_property('self_powered', False)` |
| 0x09 | max power / 2 mA | 250 (500 mA) | `set_property('power_max', 500)` |
| 0x0A bit 2 | pull-down in suspend | 0 | `set_property('suspend_pull_down', False)` |
| 0x0A bit 3 | numer seryjny włączony | 1 | `set_property('has_serial', True)` |
| 0x18–0x1C | funkcje ACBUS0–6, 8–9 | TRISTATE | `set_property('cbus_func_N', 'TRISTATE')` |
| łańcuchy | producent / produkt / numer | `Uniprog` / `Uniprog` / `UP` + 6 cyfr | `set_manufacturer_name`, `set_product_name`, `set_serial_number` |

Pola 0x00 i 0x01 nie są dostępne przez `set_property` dla FT232H (pyftdi 0.57). Zapis: `FtdiEeprom.sync()` → kopia `data` → modyfikacja bajtów → suma kontrolna `Ftdi.calc_eeprom_checksum(obraz[:-2])` w dwóch ostatnich bajtach → `Ftdi.write_eeprom(0, obraz, dry_run=False)` → reset USB → ponowne otwarcie → porównanie. Weryfikacja na sprzęcie: etap M5 (plan.md).

Numer seryjny: program proponuje kolejny wolny (`UP000001`, `UP000002`…) na podstawie ustawień; użytkownik może go zmienić.

## 7. Sterownik USB

- Enumeracja przez pyusb (backend libusb z `libusb-package`) widzi urządzenie niezależnie od sterownika.
- Odczyt numeru seryjnego i opisu przy enumeracji (`usb.util.get_string`) kończy się błędem `NotImplementedError` (`LIBUSB_ERROR_NOT_SUPPORTED`) lub `USBError` (brak dostępu), gdy urządzenie ma inny sterownik → `driver_ok = False`, stan BŁĄD_STEROWNIKA, podpowiedź w pasku stanu i instrukcja w Programator → Sterownik USB. Po odczycie uchwyt jest zwalniany (`dispose_resources`) — WinUSB dopuszcza jedno otwarcie urządzenia.
- Urządzenie otwarte przez program nie daje się ponownie odpytać przy enumeracji; dostawca zachowuje dane z poprzedniego skanu.
- Urządzenie 0403:6014 jest pokazywane jako programator bez konfiguracji EEPROM, z instrukcją zapisu w FT_PROG.
- Instalacja WinUSB: `wdi-simple` (libwdi) z parametrami VID/PID Uniprog (ADR 0014), typ WinUSB, nazwa `Uniprog`; uruchomienie z podniesieniem uprawnień (UAC). Składnia wywołania i zachowanie przy podpisie sterownika do weryfikacji na sprzęcie (etap M5); ścieżka zastępcza: instrukcja Zadig w programie. ADR 0011.
