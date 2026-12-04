# Architektura programu

Decyzje bazowe: ADR 0007 (Python + PySide6 + pyftdi), ADR 0009 (warstwy, wątek urządzenia, model zadań), ADR 0010 (formaty danych). Wymagania: [wymagania.md](wymagania.md).

---

## 1. Warstwy i pakiety

```
app/src/uniprog/
├── hw/          dostęp do programatora (pyftdi), bez logiki operacji
│   ├── pins.py        mapa GPIO, stany trybów — jedyne źródło prawdy w kodzie (sprzet.md)
│   ├── usb.py         backend libusb, enumeracja (pyusb), diagnoza sterownika
│   ├── board.py       interfejsy: Board, Session, ControlPort, I2cBus, SpiBus, UartPort, DeviceInfo
│   ├── ftdi_board.py  implementacja pyftdi: sesje GPIO / I2C / SPI / UART, strumień bitbang, EEPROM, FtdiProvider
│   ├── variant.py     wariant płytki (R59): wykrywanie bez targetu, ustawienie (ADR 0016)
│   ├── uart/soft.py   UART programowy: synchroniczny bitbang, koder/dekoder ramek, wątek próbek (ADR 0016)
│   ├── ft_eeprom.py   obraz EEPROM FT232H: dekodowanie, porównanie ze wzorcem, budowa
│   ├── sim.py         symulowany programator (ControlPort, magistrale I2C/SPI, UART, R59)
│   └── sim_memories.py  modele 24Cxx i SPI NOR, generator SFDP, bootloadery UART (STM32, ESP, UPDI, BSL MSP430)
├── memories/    sterowniki pamięci na abstrakcyjnej magistrali
│   ├── i2c_eeprom.py  24C01…24CM01
│   ├── spi_nor.py     SPI NOR (JEDEC, SFDP, odczyt, kasowanie, zapis)
│   ├── sfdp.py        parser tablic SFDP
│   ├── stm32_boot.py  bootloader systemowy STM32 przez UART (AN3155)
│   ├── updi.py        AVR UPDI (tinyAVR 0/1/2, megaAVR 0)
│   ├── msp430_bsl.py  bootloader MSP430 FRAM (SLAU550)
│   ├── compare.py     porównanie danych, zakresy różnic
│   └── hexfile.py     odczyt BIN, Intel HEX i TI-TXT, zapis BIN i Intel HEX
├── targets/     model celów
│   ├── connectors.py  geometria i pinouty J1/J2/J4, stopki TC2030/TC2050, SOIC-8
│   ├── model.py       Profile, Family, Operation, Preset (dataclasses)
│   ├── loader.py      wczytanie i walidacja profili TOML
│   └── profiles/      *.toml — profile wbudowane
├── tools/       programy zewnętrzne
│   ├── locate.py      wyszukiwanie i wersje
│   ├── process.py     uruchamianie procesu, strumień linii, przerwanie, timeout
│   ├── openocd.py     generator konfiguracji adaptera, polecenia, parser postępu
│   ├── fpga.py        openFPGALoader: polecenia, parser postępu
│   ├── stm32_options.py option bytes STM32: parser odczytu, mapy pól, polecenia zapisu (ADR 0019)
│   ├── wdi.py         instalacja WinUSB przez wdi-simple z podniesieniem uprawnień (ADR 0018)
│   ├── flashrom.py    flashrom: polecenia, parser (v1.x)
│   ├── fakes/         atrapy OpenOCD, openFPGALoadera, flashroma i esptoola (testy, tryb --sim)
│   └── manager.py     menedżer narzędzi: wydania, pobieranie, SHA-256, instalacja
├── errors.py    hierarchia wyjątków — wspólna dla wszystkich warstw
├── core/        logika operacji, niezależna od GUI
│   ├── events.py      typy zdarzeń
│   ├── board_test.py  test płytki: kroki spec. rozdz. 18, ocena, zapis wyników
│   ├── uart.py        test pętli zwrotnej UART, prędkości terminala (ADR 0016)
│   ├── uart_entry.py  sekwencje wejścia (reset, AUX), UartLink: port UART z liniami sterującymi
│   ├── uart_bridge.py most RFC 2217 na 127.0.0.1 (pyserial PortManager, RTS/DTR → reset/AUX)
│   ├── uart_ops.py    zadania silników UART: bootloader STM32, esptool przez most, UPDI, BSL MSP430
│   ├── diagnostics.py raport diagnostyczny (wersje, USB, linie, EEPROM, test, log)
│   ├── device.py      DeviceService: właściciel urządzenia, automat stanów, odpytywanie
│   ├── interlocks.py  blokady bezpieczeństwa (sprzet.md, rozdz. 5)
│   ├── modes.py       przejścia trybów I2C/SPI (sprzet.md, rozdz. 3), BL-3…BL-5, BL-7
│   ├── memory_ops.py  zadania silników wbudowanych (I2C EEPROM, SPI NOR)
│   ├── jobs.py        Job, Step, JobRunner, JobResult
│   ├── operations.py  fabryka zadań: profil + preset + operacja → Job
│   └── serial.py      tryb seryjny: SerialRunner (VREF → sekwencja → wynik → odłączenie), log płytek (WF-80)
├── storage/     pliki użytkownika
│   ├── paths.py       katalogi %LocalAppData%\Uniprog
│   ├── settings.py    ustawienia programu (TOML)
│   ├── presets.py     presety projektów (.uniprog.toml)
│   ├── joblog.py      log operacji
│   └── applog.py      log programu: plik dzienny, 30 dni
├── update/      aktualizacje programu
│   └── velopack.py    App().run(), UpdateManager, źródło GitHub
└── gui/         PySide6 — jedyna warstwa importująca Qt
    ├── app.py         QApplication, start, motyw
    ├── bridge.py      adapter zdarzeń core → sygnał Qt `received`
    ├── texts.py       wszystkie teksty interfejsu (PL)
    ├── main_window.py
    ├── pages/         connection.py (Podłączenie), operations.py (Operacje), log_page.py (Log)
    ├── widgets/       connector_view.py, target_panel.py, hex_view.py
    └── dialogs/       hex_dialog, tools_dialog, about_dialog, update_dialog, eeprom_dialog,
                       board_test_dialog; pierwsze uruchomienie (M5)
```

Zależności między warstwami (strzałka = „importuje”):

```
gui ──► core ──► hw ──► (pyftdi, pyusb)
 │       │  ├──► memories ──► hw (tylko interfejsy magistral)
 │       │  ├──► tools
 │       │  ├──► targets
 │       │  └──► storage
 ├──► targets, storage, update
```

Zasady:
- `hw`, `memories`, `targets`, `tools`, `storage`, `core` nie importują Qt (WN-06).
- `memories` nie zna pyftdi; korzysta z protokołów `I2cBus` / `SpiBus` (rozdz. 4).
- Wartości bitów GPIO występują tylko w `hw/pins.py`; generator konfiguracji OpenOCD i dokumentacja `fw/` korzystają z tego modułu.

## 2. Wątki

| Wątek | Zadania |
|---|---|
| główny (Qt) | interfejs, rysowanie, dialogi |
| urządzenia (`DeviceService`) | jedyny wątek wykonujący wywołania pyftdi; kolejka poleceń; odpytywanie stanu co 0.5 s w stanie bezczynnym; uruchamianie zadań |
| procesu narzędzia | odczyt stdout/stderr procesu zewnętrznego linia po linii (tworzony przez `tools/process.py` na czas procesu) |
| mostu RFC 2217 | serwer TCP 127.0.0.1 i przekazywanie danych między klientem a portem UART; na czas mostu jedyny użytkownik programatora (wątek urządzenia czeka w zadaniu esptool albo w sesji mostu) |
| aktualizacji | sprawdzanie i pobieranie aktualizacji programu i narzędzi |

Komunikacja: GUI wysyła polecenia do `DeviceService` przez kolejkę (`submit(command)`); `DeviceService` publikuje zdarzenia przez funkcję zwrotną; `gui/bridge.py` zamienia je na sygnały Qt dostarczane do wątku głównego (połączenie kolejkowane). Żaden obiekt Qt nie jest używany poza wątkiem głównym.

## 3. Automat stanów urządzenia

```
                 podłączenie                 otwarcie OK
  [BRAK] ───────────────────► [WYKRYTE] ─────────────────► [BEZCZYNNE]
     ▲                            │  błąd sterownika             │  ▲
     │ odłączenie                 ▼                              │  │ zadanie zakończone
     │                     [BŁĄD_STEROWNIKA]                     │  │ (stan domyślny GPIO)
     │                                                           ▼  │
     └──────────────────────────────────────────────────── [ZAJĘTE_WEWN] (sesja I2C/SPI)
                                                                 │  ▲
                                                 narzędzie zewn. ▼  │ proces zakończony,
                                                          [ZWOLNIONE] ponowne otwarcie
```

| Stan | Urządzenie | Odpytywanie GPIO | Dozwolone polecenia |
|---|---|---|---|
| BRAK | – | – | odśwież listę |
| WYKRYTE | widoczne, nieotwarte | – | otwórz |
| BŁĄD_STEROWNIKA | widoczne, nie da się otworzyć | – | instalacja WinUSB, odśwież |
| BEZCZYNNE | otwarta sesja GPIO, stan trybu z profilu | tak, 2 Hz | zmiana trybu, start zadania, EEPROM, test płytki |
| ZAJĘTE_WEWN | sesja I2C lub SPI | nie (stan czytany w krokach zadania) | przerwij |
| ZWOLNIONE | zamknięte, używa go proces narzędzia | nie | przerwij (zakończenie procesu) |

Każde wyjście ze stanów ZAJĘTE_WEWN i ZWOLNIONE — także po błędzie i przerwaniu — przechodzi przez ustawienie stanu domyślnego GPIO (WN-04). Utrata urządzenia w dowolnym stanie prowadzi do BRAK z komunikatem.

## 4. Interfejsy wewnętrzne (szkic)

```python
class ControlPort(Protocol):
    """16-bit view of ADBUS/ACBUS control lines available in the current session."""
    def read(self) -> int: ...
    def write(self, value: int, mask: int) -> None: ...

class I2cBus(Protocol):
    def write(self, address: int, data: bytes) -> None: ...
    def write_read(self, address: int, data: bytes, length: int) -> bytes: ...
    def probe(self, address: int) -> bool: ...          # ACK on address byte

class SpiBus(Protocol):
    def exchange(self, out: bytes, read_length: int = 0) -> bytes: ...   # one CS# frame
    def set_frequency(self, hz: float) -> float: ...

class Session(Protocol):
    control: ControlPort
    def close(self) -> None: ...

class Board(Protocol):
    serial: str
    def open_gpio(self) -> Session: ...
    def open_i2c(self, frequency: float) -> tuple[Session, I2cBus]: ...
    def open_spi(self, frequency: float) -> tuple[Session, SpiBus]: ...

class Step(Protocol):
    title: str
    def run(self, ctx: "JobContext") -> None: ...        # raises UniprogError on failure

@dataclass
class Job:
    title: str
    steps: list[Step]
    requires: Requirements        # VREF present / absent, interface, connector

class JobContext(Protocol):
    board: Board
    progress: Callable[[float, str], None]
    log: Callable[[str, str], None]    # (source, line)
    cancelled: Callable[[], bool]
```

Implementacje `Board`: `hw/ftdi_board.py` (pyftdi) i `hw/sim.py` (symulator). Testy i tryb demonstracyjny używają symulatora.

## 5. Model zadań

Zadania z polem `bus` (`i2c`, `spi`) wykonują się w sesji magistrali: `DeviceService` zamyka sesję GPIO (MPSSE obsługuje jeden tryb naraz), otwiera sesję I2C lub SPI i po zadaniu wraca do sesji GPIO ze stanem domyślnym.

Operacja z interfejsu (np. „Zapisz” dla STM32) jest tłumaczona przez `core/operations.py` na `Job` — listę kroków. Przykład dla zapisu STM32 przez OpenOCD:

| Krok | Działanie |
|---|---|
| 1 | sprawdzenie blokad: `VREF_OK = 1`, złącze i interfejs zgodne z profilem |
| 2 | ustawienie stanu domyślnego i zwolnienie urządzenia |
| 3 | wygenerowanie konfiguracji adaptera i uruchomienie OpenOCD (`program … verify reset exit`) |
| 4 | analiza wyjścia: postęp, wynik weryfikacji, kod wyjścia |
| 5 | ponowne otwarcie urządzenia, stan domyślny, odczyt stanu |
| 6 | wpis do logu operacji (plik, SHA-256, wynik, czas) |

`JobRunner` wykonuje kroki w wątku urządzenia, publikuje postęp i log, obsługuje przerwanie i gwarantuje krok końcowy (stan domyślny) w bloku `finally`. Tryb seryjny (v1.x) używa tego samego `Job` w pętli z wyzwalaniem zboczem `VREF_OK` (WF-80, WF-81).

## 6. Błędy

Moduł `uniprog/errors.py` leży poza warstwami, bo wyjątki zgłaszają także `targets` i `storage` (np. `ProfileError`), które nie mogą importować `core`.

```
UniprogError
├── DeviceError          utrata urządzenia, błąd USB
│   └── DriverError      urządzenie bez WinUSB
├── InterlockError       naruszenie blokady (komunikat dla użytkownika)
├── NackError            brak potwierdzenia I2C (pamięć nieobecna, zajęta, zły adres)
├── CancelledError       przerwanie przez użytkownika
├── ToolError            brak narzędzia, kod wyjścia ≠ 0, timeout
├── VerifyError          niezgodność danych (adres pierwszej różnicy)
└── ProfileError         błąd w pliku profilu/presetu
```

Każdy wyjątek ma komunikat dla użytkownika (PL) i szczegóły techniczne do logu.

## 7. Logowanie

- moduł `logging`; poziom INFO do panelu „Log”, DEBUG do pliku,
- plik dzienny `%LocalAppData%\Uniprog\logs\uniprog-RRRR-MM-DD.log`, rotacja 30 dni,
- log operacji (`joblog`) jako JSON Lines: czas, preset, profil, operacja, plik + SHA-256, numer seryjny programatora, wynik, czas trwania — podstawa trybu seryjnego.

## 8. Uruchamianie

1. `velopack.App().run()` — obsługa zdarzeń instalatora (musi być pierwsza),
2. konfiguracja ścieżki libusb (`libusb-package`),
3. wczytanie ustawień i profili (błąd profilu nie blokuje startu, profil zostaje pominięty z ostrzeżeniem),
4. utworzenie `DeviceService` (symulator przy `--sim` lub opcji w menu),
5. okno główne; przy pierwszym uruchomieniu dialog konfiguracji (sterownik, narzędzia).
