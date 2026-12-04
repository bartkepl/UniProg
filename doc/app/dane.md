# Model danych i formaty plików

Profile celów (wbudowane), presety projektów (użytkownika), ustawienia, log operacji. Format: TOML (ADR 0010). Odczyt: `tomllib` (biblioteka standardowa), zapis: `tomli-w`.

---

## 1. Złącza i pinouty (`targets/connectors.py`)

Model w kodzie (nie w TOML), bo wynika ze sprzętu i zmienia się tylko z rewizją płytki.

```python
@dataclass(frozen=True)
class PinDef:
    number: int
    net: str            # schematic net, e.g. "TGT_DIO"
    role: PinRole       # VREF, GND, CLOCK, OUT, IN, IO, RESET, AUX, ADDR, NC

@dataclass(frozen=True)
class Connector:
    id: str             # "tc2030", "tc2050", "soic8"
    ref: str            # "J1", "J2", "J4"
    title: str          # "TC2030 (6-pin)"
    cable: str          # "TC2030-IDC-NL"
    pins: tuple[PinDef, ...]
    header_layout: Grid       # programmer header, top view (IDC numbering)
    footprint_layout: Grid    # target footprint, top view (Tag-Connect numbering)
```

Nazwy sygnałów na pinach zależą od interfejsu (`swd`, `jtag`, `spi`, `i2c`, `uart`) — tabela `SIGNALS[interface][connector][pin]` odwzorowuje rozdz. 2 specyfikacji. Profil może nadpisać etykiety (`labels`). Test jednostkowy porównuje model z tabelami w `doc/uniprog.md`.

Geometria stopek (widok od strony płytki, rysunki Tag-Connect):
- TC2030: górny rząd 2-4-6, dolny 1-3-5, pojedynczy otwór ustalający z lewej,
- TC2050: górny rząd 10…6, dolny 1…5, pojedynczy otwór ustalający z lewej,
- SOIC-8: piny 1–4 po lewej od góry, 5–8 po prawej od dołu, kropka przy pinie 1.

## 2. Profile celów (`targets/profiles/*.toml`)

### 2.1 Schemat

| Klucz | Typ | Wymagany | Znaczenie |
|---|---|---|---|
| `schema` | int | tak | wersja formatu (1) |
| `id` | str | tak | identyfikator unikalny |
| `name` | str | tak | nazwa na liście |
| `category` | str | tak | grupa na liście (`ARM`, `FPGA`, `Pamięci`) |
| `order` | int | nie | kolejność w grupie (domyślnie 100) |
| `interface` | str | tak | `swd`, `jtag`, `spi`, `i2c`, `uart` |
| `connectors` | list[str] | tak | dozwolone złącza |
| `engines` | list[str] | tak | `openocd`, `openfpgaloader`, `spi-builtin`, `flashrom`, `i2c-builtin`, `stm32-uart`, `esptool`, `updi`, `msp430-bsl`; pierwszy = domyślny |
| `operations` | list[str] | tak | `identify`, `program`, `verify`, `erase`, `read`, `reset`, `scan`, `load-sram`, `program-flash`, `unprotect` (SPI NOR), `rdp-unlock`, `option-bytes` (STM32, WF-23) |
| `notes` | list[str] | nie | wymagania wobec płytki (lista kontrolna w instrukcji) |
| `warnings` | list[str] | nie | ostrzeżenia wyróżnione w instrukcji i przed pierwszą operacją (WF-14) |
| `labels` | table | nie | `"{złącze}.{pin}" = "etykieta"` |
| `host_reset` | bool | nie | opcja trzymania hosta w resecie (pin 10) |
| `aux` | string | nie | rola pinu 7 TC2050 sterowanego przez program: `boot0` (WF-22), `jtagsel` (Gowin, kabel `uniprog`, WF-31) |
| `speed` | table | nie | `default`, `max` (kHz) |
| `uart` | table | nie | profile `uart`: `baud` (prędkość domyślna, bit/s), `format` (`8N1`, `8E1`, `8E2`, `8O1`), `entry` (sekwencja wejścia na złączu 10-pin: `stm32-boot0`, `esp-download`, `msp430-bsl`, `reset`; `core/uart_entry.py`) |
| `[[family]]` | array of tables | nie | warianty: `id`, `name`, pola specyficzne dla silnika |

Pola specyficzne:
- OpenOCD: `target_cfg` (pusty = plik wskazywany w presecie), `flash_driver` (sterownik flash OpenOCD rodziny: `mass_erase`, `unlock`, option bytes), `erase_cmd` (gdy brak `flash_driver`), `flash_base`, `option_reg` (rejestr odczytu option bytes dla sterowników `stm32l4x`/`stm32h7x`),
- I2C: `size`, `page`, `addr_bytes`, `block_bits`,
- openFPGALoader: `fpga_part` (informacyjnie), `flash_kind` (`external`, `embedded`),
- bootloader STM32 (`stm32-uart`): `flash_base`, `flash_size_reg` (adres rejestru rozmiaru flash w KiB, odczyt poleceniem READ MEMORY), `pids` (identyfikatory GET ID rodziny; inny PID — ostrzeżenie w logu),
- UPDI (`updi`): `flash_base` (początek flash w przestrzeni danych), `flash_size`, `page_size` (B), `signature` (opcjonalnie; inna sygnatura — ostrzeżenie w logu),
- BSL MSP430 (`msp430-bsl`): `fram_base` (początek głównej pamięci FRAM; obszar kończy się na 0xFFFF).

### 2.2 Przykłady

```toml
schema = 1
id = "stm32-swd"
name = "STM32 (SWD)"
category = "ARM"
interface = "swd"
connectors = ["tc2030", "tc2050"]
engines = ["openocd"]
operations = ["identify", "program", "verify", "erase", "read", "reset"]
notes = [
  "TC2030: pin 3 płytki musi być nRESET (pinout zgodny z adapterem ST-LINK).",
  "VREF z szyny zasilania I/O mikrokontrolera.",
]
labels = { "tc2050.7" = "BOOT0 (opcjonalnie)" }
speed = { default = 4000, max = 10000 }

[[family]]
id = "f4"
name = "STM32F4"
target_cfg = "target/stm32f4x.cfg"
flash_driver = "stm32f2x"
flash_base = 0x08000000
```

```toml
schema = 1
id = "gowin-gw1n"
name = "Gowin GW1N / GW1NR"
category = "FPGA"
interface = "jtag"
connectors = ["tc2050"]
engines = ["openfpgaloader"]
operations = ["identify", "load-sram", "program-flash"]
notes = [
  "Pin 10 = RECONFIG_N, pin 7 = JTAGSEL_N (przez 1 kΩ na płytce).",
  "JTAGSEL_N potrzebny tylko, gdy piny JTAG są użyte jako GPIO.",
]
labels = { "tc2050.10" = "RECONFIG_N", "tc2050.7" = "JTAGSEL_N" }

[[family]]
id = "gw1n-9c"
name = "GW1N-9C / GW1NR-9C"
flash_kind = "embedded"
```

```toml
schema = 1
id = "i2c-24cxx"
name = "I2C EEPROM 24Cxx"
category = "Pamięci"
interface = "i2c"
connectors = ["soic8"]
engines = ["i2c-builtin"]
operations = ["scan", "read", "program", "verify", "erase"]

[[family]]
id = "24c02"
name = "24C02 (256 B)"
size = 256
page = 8
addr_bytes = 1
block_bits = 0
```

### 2.3 Walidacja (`targets/loader.py`)

Notatka lub ostrzeżenie zaczynające się od nazwy złącza (`TC2030:`, `TC2050:`) jest wyświetlane tylko przy tym złączu.

Profile użytkownika: `%LocalAppData%\Uniprog\profiles\*.toml`; profil o tym samym `id` zastępuje wbudowany.

Sprawdzane przy wczytaniu: wersja schematu, unikalność `id`, zgodność `connectors` z `interface` (np. `soic8` tylko z `i2c`), istnienie złączy i pinów w `labels`, dozwolone `engines` i `operations`, typy pól. Błędny profil jest pomijany z ostrzeżeniem w logu (`ProfileError`).

## 3. Presety projektów (`*.uniprog.toml`)

```toml
schema = 1
name = "Płytka demo — FPGA"
profile = "gowin-gw1n"
family = "gw1n-9c"
connector = "tc2050"
engine = "openfpgaloader"
programmer_serial = ""          # empty = any Uniprog

[files]
bitstream = "../fpga/impl/pnr/demo.fs"   # relative to this file

[options]
speed_khz = 6000
verify = true
host_reset = false
boot0 = ""                      # "" not driven, 0 or 1 (WF-22)

[[sequence]]                    # operations run by "Wykonaj" and by serial mode (v1.x)
operation = "program-flash"
file = "bitstream"
```

- Ścieżki względne do katalogu pliku presetu (WF-71); w GUI wyświetlane jako absolutne.
- `[[sequence]]` — lista operacji wykonywanych jednym przyciskiem; podstawa trybu seryjnego.
- Nieznane klucze są zachowywane przy zapisie (zgodność w przód).

## 4. Ustawienia (`%LocalAppData%\Uniprog\settings.toml`)

| Klucz | Znaczenie |
|---|---|
| `ui.geometry`, `ui.last_profile`, `ui.last_connector` | stan okna i wybór |
| `ui.show_first_run` | okno „Pierwsze uruchomienie” przy starcie (domyślnie tak; wyłączane polem wyboru w oknie) |
| `presets.recent` | 10 ostatnich presetów (ścieżki) |
| `tools.*` | ścieżki użytkownika do narzędzi |
| `eeprom.next_serial` | kolejny numer seryjny programatora |
| `updates.check_on_start` | sprawdzanie aktualizacji przy starcie |
| `log.level_file` | poziom logu do pliku |

Program nie przechowuje poświadczeń; aktualizacje korzystają z publicznych wydań GitHub.

## 5. Log operacji (`%LocalAppData%\Uniprog\logs\jobs.jsonl`)

Tryb seryjny zapisuje dodatkowo jeden wpis na płytkę w `logs\serial.jsonl`: `time`, `programmer`, `profile`, `serial_mode: true`, `board` (numer w sesji), `result`, `message` (operacja i przyczyna błędu), `duration_s`, `operations` (tytuły sekwencji). Wpisy poszczególnych operacji trafiają jak zwykle do `jobs.jsonl`.

Jeden obiekt JSON na linię:

```json
{"time": "2026-10-12T14:03:11+02:00", "programmer": "UP000001", "preset": "C:/.../fpga.uniprog.toml",
 "profile": "gowin-gw1n", "family": "gw1n-9c", "connector": "tc2050", "operation": "program-flash",
 "file": "demo.fs", "sha256": "…", "result": "ok", "duration_s": 12.4, "message": ""}
```
