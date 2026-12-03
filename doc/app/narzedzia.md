# Narzędzia zewnętrzne

Integracja z OpenOCD, openFPGALoaderem i flashromem oraz menedżer narzędzi. Implementacja: `tools/`. Decyzje: ADR 0008 (menedżer, Velopack), ADR 0012 (openFPGALoader), ADR 0014 (VID/PID, flashrom od v1.x).

---

## 1. Uruchamianie procesów (`tools/process.py`)

- `subprocess.Popen` z `stdout`/`stderr` połączonymi, odczyt linia po linii w osobnym wątku, kodowanie UTF-8 z zamianą błędnych znaków,
- bez okna konsoli (`CREATE_NO_WINDOW`), katalog roboczy = katalog tymczasowy zadania,
- przerwanie: `terminate()`, po 3 s `kill()`; timeout całkowity z profilu (domyślnie 300 s),
- każda linia trafia do logu (źródło = nazwa narzędzia) i do parsera postępu,
- wynik: kod wyjścia, zebrane linie, wynik parsera (sukces, postęp, komunikat błędu).

Ścieżki plików w argumentach: absolutne; w poleceniach Tcl OpenOCD z ukośnikami `/` w nawiasach klamrowych.

## 2. OpenOCD (`tools/openocd.py`)

### 2.1 Konfiguracja adaptera

Generowana do pliku tymczasowego z `hw/pins.py`:

```tcl
adapter driver ftdi
ftdi vid_pid {VID} {PID}
adapter serial {SERIAL}
ftdi channel 0
ftdi layout_init {INIT} {DIR}
ftdi layout_signal nSRST -oe {NSRST_MASK}
ftdi layout_signal LED -data 0x0800
# SWD only:
ftdi layout_signal SWD_EN -data 0x0100
ftdi layout_signal SWDIO_OE -data 0x0010
# AUX/BOOT0 (WF-22):
ftdi layout_signal AUX -data 0x0200 -oe 0x0400
transport select {swd|jtag}
adapter speed {KHZ}
reset_config srst_only
```

| Parametr | SWD | JTAG |
|---|---|---|
| `INIT` | 0x0110 (BOOT0 = 0: 0x0510, BOOT0 = 1: 0x0710) | 0x0038 |
| `DIR` | 0xCDFB (0xCFFB z AUX) | 0xCDFB |
| `NSRST_MASK` | 0x0060 (piny 3 i 10) | 0x0040 (pin 10) |

BOOT0 przez AUX (WF-22, profil z `aux = "boot0"`, złącze TC2050): opcja *BOOT0 (pin 7)* w zakładce „Operacje” (nie sterowany / 0 / 1, zapisywana w presecie jako `boot0`). Wybrany poziom trafia do `layout_init` razem z `AUX_DIR = 1`, więc AUX jest sterowany od inicjalizacji adaptera do końca sesji OpenOCD — także w czasie resetu targetu (`reset halt`, `reset run`), kiedy BOOT0 jest próbkowany. Po zakończeniu narzędzia program przywraca stan domyślny (U11 jako wejście, AUX niesterowany). Na płytce targetu BOOT0 powinien być połączony z pinem 7 przez rezystor (ok. 1 kΩ), aby stan wymuszony przez programator nie zwierał sterowania z płytki.

Pliki wzorcowe `fw/openocd/uniprog-swd.cfg` i `uniprog-jtag.cfg` powstają z tego generatora (test porównuje treść).

### 2.2 Polecenia operacji

Wywołanie: `openocd -f {adapter.cfg} -f {target_cfg} -c "{polecenia}"`, `target_cfg` z profilu (np. `target/stm32f4x.cfg`).

| Operacja | Polecenia |
|---|---|
| identyfikacja | `init; shutdown` — z wyjścia: `DPIDR`, `IDCODE`, nazwa układu |
| zapis + weryfikacja | `program {plik} [{adres}] verify reset exit` |
| weryfikacja | `init; reset halt; verify_image {plik} [{adres}]; reset run; shutdown` |
| kasowanie | z profilu, domyślnie `init; reset halt; flash erase_sector 0 0 last; reset run; shutdown`; STM32: `init; reset halt; {rodzina} mass_erase 0; reset run; shutdown` |
| odczyt | `init; reset halt; flash read_bank 0 {plik}; reset run; shutdown` |
| reset | `init; reset run; shutdown` |
| zdjęcie RDP (STM32) | `init; reset halt; {rodzina} unlock 0; reset halt; shutdown` — kasuje cały flash; po operacji wymagane odłączenie zasilania targetu (power cycle) |
| option bytes (STM32) | odczyt i zapis poleceniami sterownika rodziny (`options_read` / `options_write` w `stm32f1x`, `stm32f2x`; `option_read` / `option_write <bank> <offset> <wartość> <maska>` w `stm32l4x`, `stm32h7x` — zapis H7 przez OPTSR_PRG 0x20, odczyt OPTSR_CUR 0x1C); profil rodziny określa sterownik (`flash_driver`) i rejestr odczytu (`option_reg`, domyślnie 0x20 dla `stm32l4x`); odczyt wypełnia okno *Option bytes*, zapis z odczytem w tej samej sesji i porównaniem, bity RDP poza zapisem (ADR 0019); sterownik `stm32lx` (L0) nie udostępnia option bytes — przycisk nieaktywny |

Adres jest wymagany dla plików BIN (WF-21); dla ELF i HEX pomijany. Bez pliku konfiguracji celu (profil „Urządzenie JTAG” bez wskazanego pliku) dostępna jest tylko identyfikacja: `init; scan_chain; shutdown`.

### 2.3 Wynik i postęp

| Wzorzec w wyjściu | Znaczenie |
|---|---|
| `** Programming Started **` | postęp 10 % |
| `** Programming Finished **` | postęp 70 % |
| `** Verify Started **` | postęp 75 % |
| `** Verified OK **` | postęp 100 %, weryfikacja OK |
| `verified \d+ bytes` | weryfikacja OK (polecenie `verify_image`) |
| `Error: ` | komunikat błędu (pierwszy zapamiętany) |
| `checksum mismatch`, `Verify Failed` | `VerifyError` |
| `DPIDR 0x…` | identyfikator portu debugowania, podawany w komunikacie o niedostępnym rdzeniu |
| `Examination failed` | rdzeń niedostępny — błąd operacji |
| `AP lock engaged`, `Debug access is denied` | układ zablokowany (nRF52: UICR APPROTECT) — błąd operacji z informacją, że zdjęcie blokady kasuje cały układ |

Sukces = kod wyjścia 0, brak błędu weryfikacji i rdzeń zbadany. OpenOCD kończy `init` kodem 0 także wtedy, gdy rdzenia nie zbadał (pomiar: nRF52 z APPROTECT, [testy-sprzetowe.md](testy-sprzetowe.md), sesja 2026-12-02); bez tego warunku identyfikacja i reset zablokowanego układu kończyłyby się wynikiem pomyślnym. Wersja minimalna: 0.12.0.

### 2.4 Atrapy narzędzi (`tools/fakes/`)

Moduły `uniprog.tools.fakes.openocd` i `uniprog.tools.fakes.openfpgaloader` odtwarzają zapisane wyjście narzędzi (wersja, połączenie, postęp, wynik). Służą testom (ADR 0013) i trybowi demonstracyjnemu `--sim`; w programie spakowanym uruchamiane jako `uniprog.exe --fake-tool {nazwa}`. Scenariusz wybiera zmienna `UNIPROG_FAKE_SCENARIO`: `ok`, `error`, `verify-fail`, `slow` (w trybie `--sim` także z menu Programator).

## 3. openFPGALoader (`tools/fpga.py`)

| Operacja | Wywołanie |
|---|---|
| wykrycie | `openFPGALoader -c {kabel} --vid {VID} --pid {PID} --usb-serial-num {SN} --detect` |
| SRAM | `openFPGALoader -c {kabel} --vid {VID} --pid {PID} --usb-serial-num {SN} [--freq {Hz}] {plik}` |
| flash | `openFPGALoader -c {kabel} --vid {VID} --pid {PID} --usb-serial-num {SN} [--freq {Hz}] -f [--verify] {plik}` |

- `{VID}`, `{PID}`: para Uniprog z `hw/pins.py` (ADR 0014).
- `{kabel}`: `ft232`; `uniprog`, gdy w zakładce „Operacje” zaznaczono *Utrzymuj JTAGSEL_N = 0* (profil z `aux = "jtagsel"`, złącze TC2050; WF-31). Kabel `uniprog` istnieje tylko we własnym buildzie (ADR 0012); openFPGALoader bez niego kończy pracę komunikatem `uniprog not found`, który program zamienia na wskazówkę instalacji z menedżera narzędzi. Bajty kabla wylicza `fpga.uniprog_cable_bytes()` z `hw/pins.py`; test porównuje je z łatką.
- Postęp: wzorzec `(\d+(?:\.\d+)?)%` w liniach `Load SRAM`, `Writing`, `Erasing`, `Verifying`.
- Błędy: linie zawierające `Error`, `fail`, kod wyjścia ≠ 0.
- Wersja minimalna: 1.0.0. Detekcja: `openFPGALoader --Version`.

## 4. flashrom (`tools/flashrom.py`)

Oficjalny flashrom nie obsługuje pary VID/PID Uniprog (`ft2232_spi` dobiera VID/PID wyłącznie przez `type=`). Silnik działa z własnym buildem (`tools-flashrom.yml`, łatka `tools/flashrom/patches/0001-ft2232-spi-type-uniprog.patch`, ADR 0014): tylko programator `ft2232_spi`, łączenie statyczne. Typ `uniprog`: VID/PID 0x1209:0x0001, dolny bajt `DIO_DIR = J1P3_DIR = 1`, `I2C_EN = 0` (wyjścia), GPIOL2 (`RST10_DIR`) wolny dla `gpiol2=H`; górny bajt `LED_ACT = 1`, pozostałe wyjścia ACBUS w stanie 0 (`MODE_SWD = 0` — mux na JTAG/SPI). Test porównuje wartości łatki z `hw/pins.py`.

Programator: `ft2232_spi:type=uniprog,serial={SN},divisor={N}[,gpiol2=H]`; `divisor` — najmniejsza liczba parzysta, przy której 60 MHz / `divisor` nie przekracza prędkości z zakładki „Operacje”; `gpiol2=H` przy resecie hosta (WF-42). Wybór silnika: pole *Silnik* w zakładce „Operacje” dla profili z kilkoma silnikami (pamiętany dla profilu, zapisywany w presecie jako `engine`). Nazwa układu przy kilku dopasowaniach: parametr rodziny `flashrom_chip` (`-c`).

| Operacja | Argumenty |
|---|---|
| identyfikacja | `-p {prog} --flash-name` |
| odczyt | `-p {prog} -r {plik}` |
| zapis | `-p {prog} -w {plik}` (flashrom weryfikuje po zapisie; bez weryfikacji `-n`) |
| weryfikacja | `-p {prog} -v {plik}` |
| kasowanie | `-p {prog} -E` |
| zdjęcie ochrony | `-p {prog} --wp-disable --wp-range=0,0` |
| wybór układu | `-c {nazwa}` przy kilku dopasowaniach (lista z wyjścia przekazywana do GUI) |

Wynik: `VERIFIED`, `Erase/write done`, kod wyjścia. Postęp według etapów (`Reading flash`, `Erasing and writing`, `Verifying flash`). Błędy: `No EEPROM/flash device found`, `FAILED`, linie zaczynające się od `Error`; przy kilku pasujących definicjach — komunikat z listą nazw. Wersja minimalna: 1.4.0, detekcja `flashrom --version`. flashrom jest opcjonalny: bez narzędzia operacje silnika „flashrom” kończą się komunikatem o braku programu, silnik wbudowany pozostaje.

## 5. Menedżer narzędzi (`tools/manager.py`)

### 5.1 Źródła

| Narzędzie | Źródło wydań | Plik | Weryfikacja |
|---|---|---|---|
| OpenOCD | GitHub `xpack-dev-tools/openocd-xpack`, `releases/latest` | `xpack-openocd-{wersja}-win32-x64.zip` | SHA-256 z pliku `.sha` obok |
| openFPGALoader | GitHub `bartkepl/UniProg`, wydania z tagiem `tools-openfpgaloader-v{wersja}` | `openFPGALoader-win64.zip` | SHA-256 z pliku `.sha256` obok |
| flashrom | GitHub `bartkepl/UniProg`, wydania z tagiem `tools-flashrom-v{wersja}` (workflow `tools-flashrom.yml`) | `flashrom-win64.zip` (z licencjami, łatkami i `SOURCE.txt`) | SHA-256 z pliku `.sha256` obok |

### 5.2 Instalacja

```
%LocalAppData%\Uniprog\tools\
├── openocd\0.12.0-7\bin\openocd.exe
├── openfpgaloader\1.1.1\openFPGALoader.exe
└── tools.toml          aktywne wersje, ścieżki użytkownika
```

1. pobranie do katalogu tymczasowego, weryfikacja SHA-256,
2. rozpakowanie do katalogu wersji,
3. uruchomienie z `--version` (test działania),
4. przełączenie aktywnej wersji w `tools.toml`; poprzednia wersja pozostaje do usunięcia przez użytkownika.

Rejestr aktywnych wersji: `tools.toml` (`[active]`, narzędzie → wersja). Instalacja: pobranie do katalogu tymczasowego, weryfikacja SHA-256 (plik `.sha`/`.sha256` obok archiwum; format `hash  nazwa`, `hash *nazwa` lub sam `hash`), rozpakowanie z pominięciem jednego katalogu głównego archiwum (wydania xPack), odrzucenie ścieżek wychodzących poza katalog docelowy, test uruchomienia (`--version`), przełączenie aktywnej wersji. Nieudany test uruchomienia nie zmienia aktywnej wersji. Ścieżki wskazane przez użytkownika mają pierwszeństwo przed wersją z menedżera.

Wydania openFPGALoadera w repozytorium Uniprog (tag `tools-openfpgaloader-v{wersja}`, plik `openFPGALoader-win64.zip` + `.sha256`) tworzy workflow `tools-openfpgaloader.yml` (ADR 0012): uruchomienie ręczne z numerem wersji i opcją publikacji. Archiwum zawiera `openFPGALoader.exe` (łączony statycznie, bez DLL MSYS2), licencje programu i bibliotek oraz `SOURCE.txt`. Do czasu upublicznienia repozytorium wydania nie są dostępne przez publiczne API; menedżer zgłasza brak wydania, a openFPGALoader można wskazać ręcznie (np. plik z artefaktu buildu).

### 5.3 Wykrywanie

Kolejność: ścieżka wskazana przez użytkownika → wersja aktywna z menedżera → `PATH`. Dla każdego narzędzia: ścieżka, wersja, zgodność z wersją minimalną, źródło (menedżer / użytkownik / PATH).

### 5.4 Dostęp do wydań

Wydania w `bartkepl/UniProg` (openFPGALoader, aktualizacje programu) są pobierane z publicznego API GitHub bez uwierzytelniania; program nie obsługuje tokenów dostępu (ADR 0008). Brak dostępu do wydań (np. brak sieci) menedżer narzędzi i aktualizacje zgłaszają komunikatem; narzędzia można wtedy wskazać ręcznie.
