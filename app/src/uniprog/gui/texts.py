"""All user-facing texts (Polish, WN-02)."""

APP_NAME = "Uniprog"


def window_title(version: str, simulated: bool, preset: str = "", modified: bool = False) -> str:
    parts = [f"{APP_NAME} {version}"]
    if preset:
        parts.append(f"{preset}{' *' if modified else ''}")
    if simulated:
        parts.append("symulacja")
    return " — ".join(parts)


# --- menus ----------------------------------------------------------------------
MENU_FILE = "&Plik"
MENU_PROGRAMMER = "P&rogramator"
MENU_TOOLS = "&Narzędzia"
MENU_HELP = "Pomo&c"
ACTION_NEW_PRESET = "&Nowy preset"
ACTION_OPEN_PRESET = "&Otwórz preset…"
ACTION_SAVE_PRESET = "&Zapisz preset"
ACTION_SAVE_PRESET_AS = "Zapisz preset &jako…"
MENU_RECENT = "&Ostatnie presety"
RECENT_EMPTY = "(brak)"
ACTION_QUIT = "Za&kończ"
ACTION_ABOUT = "&O programie"
PRESET_FILTER = "Preset Uniprog (*.uniprog.toml)"
PRESET_NAME_PROMPT = "Nazwa presetu:"
PRESET_UNSAVED = "Preset ma niezapisane zmiany. Zapisać?"
PRESET_LOAD_FAILED = "Nie można wczytać presetu"
PRESET_UNKNOWN_PROFILE = "Preset wskazuje nieznany profil „{profile}”."
ABOUT_TEXT = (
    "<b>Uniprog {version}</b><br>Program konfiguracyjny programatora Uniprog "
    "(FT232H, JTAG/SWD/SPI/I2C).<br>Autor: Bartosz (bartkepl)<br>Licencja MIT<br>"
    '<a href="https://github.com/bartkepl/UniProg">github.com/bartkepl/UniProg</a>'
)

# --- device bar -----------------------------------------------------------------
DEVICE_NONE = "Programator: brak"
INDICATOR_VREF = "VREF"
INDICATOR_I2C_VCC = "I2C VCC"
INDICATOR_UNKNOWN = "nieznane"
MODE_LABEL = "Tryb: {mode} (przy operacji)"
MODE_NAMES = {"swd": "SWD", "jtag": "JTAG", "spi": "SPI", "i2c": "I2C"}

# --- target panel ---------------------------------------------------------------
PANEL_TARGET = "Cel"
PRESET_LABEL = "Preset: {name}"
PRESET_NONE = "Preset: —"
FAMILY_LABEL = "Rodzina:"
FAMILY_NONE = "—"
CONNECTOR_LABEL = "Złącze:"
PROFILES_FAILED = "Pominięto błędne profile: {count} (szczegóły w logu)."

# --- tabs -----------------------------------------------------------------------
TAB_CONNECTION = "Podłączenie"
TAB_OPERATIONS = "Operacje"
TAB_LOG = "Log"

# --- connection page ------------------------------------------------------------
NO_TARGET = "Wybierz cel z listy po lewej."
STEP_CABLE = "<b>1.</b> Kabel <b>{cable}</b> → złącze <b>{ref}</b> „{title}” programatora."
STEP_CABLE_KEY = " Klucz wtyku do wycięcia obudowy złącza."
STEP_DRAWINGS = "<b>2.</b> Rozmieszczenie sygnałów (widok od strony elementów):"
HEADER_CAPTION = "Programator {ref} (widok z góry)"
FOOTPRINT_CAPTION_TAG = "Płytka targetu — stopka {title}"
FOOTPRINT_CAPTION_SOIC = "Pamięć w obudowie SOIC-8 (widok z góry)"
STEP_REQUIREMENTS = (
    "<b>3.</b> Lista kontrolna płytki targetu — warunki, które płytka musi spełniać, "
    "aby programowanie działało. Zaznaczenie służy tylko do odhaczenia sprawdzonych "
    "punktów (pamiętane do zamknięcia programu) i nie blokuje operacji."
)
REQUIREMENTS_NONE = "brak"
WARNING_PREFIX = "⚠ "
TABLE_HEADERS = ("Pin", "Sygnał", "Net", "Funkcja")
PIN_TOOLTIP = "Pin {pin}: {signal}\nNet: {net}\nFunkcja: {role}"

ROLE_NAMES = {
    "vref": "zasilanie / napięcie odniesienia",
    "gnd": "masa",
    "clock": "zegar",
    "out": "dane do celu",
    "in": "dane z celu",
    "io": "dane dwukierunkowe",
    "reset": "reset (open-drain)",
    "aux": "linia pomocnicza AUX",
    "addr": "adres układu (10 kΩ do GND w programatorze)",
    "nc": "nieużywany",
}

# --- device bar and simulation ---------------------------------------------
DEVICE_STATES = {
    "BRAK": "Programator: brak — podłącz Uniprog do USB",
    "WYKRYTE": "Programator {serial}: otwieranie…",
    "BŁĄD_STEROWNIKA": "Programator {serial}: brak sterownika WinUSB",
    "BEZCZYNNE": "Programator {serial}: gotowy",
    "ZAJĘTE_WEWN": "Programator {serial}: operacja w toku",
    "ZWOLNIONE": "Programator {serial}: używany przez narzędzie",
}
SIM_SUFFIX = " (symulacja)"
INDICATOR_ON = "●"
INDICATOR_OFF = "○"
INDICATOR_PRESENT = "wykryte"
INDICATOR_ABSENT = "brak"
ACTION_REFRESH = "&Odśwież listę programatorów"
ACTION_SIM_VREF = "Symulacja: napięcie VREF z płytki"
ACTION_SIM_I2C = "Symulacja: napięcie na J4.8 (I2C VCC)"
ACTION_SIM_SCENARIO = "Symulacja: wynik narzędzi"
SIM_SCENARIOS = (
    ("ok", "sukces"),
    ("verify-fail", "błąd weryfikacji"),
    ("error", "błąd połączenia"),
    ("slow", "wolna operacja (do testu przerwania)"),
)
ACTION_TOOL_PATH = "Wskaż położenie: {tool}…"
ACTION_TOOLS_INFO = "&Wykryte narzędzia"
TOOLS_INFO_LINE = "{tool}: {state}"
TOOL_NOT_FOUND = "nie znaleziono"
TOOL_FOUND = "{version} ({source}) — {path}"
TOOL_SOURCES = {"user": "wskazany", "manager": "menedżer", "path": "PATH", "sim": "symulacja"}
TOOL_FILTER = "Program (*.exe)"

# --- status bar -----------------------------------------------------------------
READY = "Gotowy"
CANCEL = "Przerwij"
JOB_RUNNING = "{title}…"
JOB_OK = "{title}: zakończono pomyślnie ({duration:.1f} s)"
JOB_FAILED = "{title}: błąd — {message}"
JOB_CANCELLED = "{title}: przerwano"
JOB_REJECTED = "Trwa inna operacja."

# --- operations page ------------------------------------------------------------
OP_INFO = "Operacje wykonuje {tool} dla celu „{profile}”."
OP_ENGINE_LATER = "Silnik „{engine}” nie jest dostępny w tej wersji programu."
OP_FILE = "Plik:"
OP_FILE_HINT = "ELF, HEX, BIN lub bitstream FPGA"
OP_FILE_FILTER = (
    "Pliki obrazu (*.elf *.hex *.txt *.bin *.bit *.fs *.jed *.svf);;Wszystkie pliki (*)"
)
OP_BROWSE = "Wybierz…"
OP_ADDRESS = "Adres (plik BIN):"
OP_TARGET_CFG = "Konfiguracja celu OpenOCD:"
OP_TARGET_CFG_HINT = "plik target/*.cfg (bez pliku: tylko skan łańcucha JTAG)"
OP_SPEED = "Prędkość:"
OP_VERIFY = "Weryfikuj po zapisie"
OP_READ_TO = "Zapisz odczyt jako"
OP_NOT_READY = "Programator nie jest gotowy."
OP_BUSY = "Trwa operacja."
OP_UNSUPPORTED = "Operacja niedostępna dla wybranej rodziny."
OP_ERROR_TITLE = "Nie można uruchomić operacji"
OP_WARNING_TITLE = "Sprawdź płytkę targetu"
OP_WARNING_CONFIRM = "Płytka spełnia ten warunek? (pytanie pojawia się raz w sesji)"
OP_CONFIRM_TITLE = "Potwierdzenie"
OP_CONFIRM_DEFAULT = "Ta operacja zmienia zawartość pamięci targetu. Kontynuować?"
OP_CONFIRM = {
    "erase": "Skasować całą pamięć flash targetu?",
    "rdp-unlock": (
        "Zdjęcie zabezpieczenia odczytu (RDP poziom 1 → 0) KASUJE CAŁY FLASH. "
        "Po operacji odłącz i podłącz zasilanie płytki. Kontynuować?"
    ),
    "program-flash": (
        "Zapisać flash konfiguracyjny FPGA? Poprzednia konfiguracja zostanie zastąpiona."
    ),
}
OP_BUTTONS = {
    "identify": "Identyfikuj",
    "program": "Zapisz",
    "verify": "Weryfikuj",
    "erase": "Kasuj",
    "read": "Odczytaj",
    "reset": "Reset",
    "rdp-unlock": "Zdejmij RDP",
    "option-bytes": "Option bytes",
    "load-sram": "Ładuj SRAM",
    "program-flash": "Zapisz flash",
    "scan": "Skanuj",
    "unprotect": "Zdejmij ochronę",
}

# --- log page -------------------------------------------------------------------
LOG_FILTERS = (
    ("Wszystko (z diagnostyką)", "debug"),
    ("Komunikaty", "info"),
    ("Ostrzeżenia i błędy", "warning"),
)
LOG_COPY = "Kopiuj"
LOG_SAVE = "Zapisz…"
LOG_CLEAR = "Wyczyść"
LOG_FOLDER = "Katalog logów"

# --- memories --------------------------------------------------------------
OP_INFO_MEMORY = "Operacje wykonuje wbudowany sterownik pamięci ({bus}) dla celu „{profile}”."
OP_I2C_ADDRESS = "Adres pamięci:"
OP_I2C_POWER = "Zasilaj pamięć z programatora, gdy na J4.8 nie ma napięcia (ok. 3.0 V)"
OP_HOST_RESET = "Trzymaj host w resecie na czas operacji (pin 10 złącza TC2050)"
OP_MEMORY_FILE_HINT = "BIN lub Intel HEX (zapis i weryfikacja)"
OP_UART_FILE_HINT = "Intel HEX lub BIN"
OP_MSP430_FILE_HINT = "TI-TXT lub Intel HEX (adresy bezwzględne)"
OPTIONS_TITLE = "Option bytes"
OPTIONS_HEADER = "Sterownik OpenOCD {driver}, odczyt: {value}"
OPTIONS_UNTESTED = (
    "Zapis option bytes nie został jeszcze sprawdzony na sprzęcie. Bity RDP nie są "
    "zapisywane (zabezpieczenie odczytu zmienia wyłącznie operacja „Zdejmij RDP”). "
    "Nowe ustawienia mogą wymagać resetu lub odłączenia zasilania układu."
)
OPTIONS_COLUMNS = ("Pole", "Wartość", "Opis")
OPTIONS_RAW = "Wartość rejestru (brak mapy pól dla tej rodziny):"
OPTIONS_RAW_MAPPED = "Wartość rejestru:"
OPTIONS_VALUE = "Do zapisu: {value} — zmienione pola: {count}"
OPTIONS_BAD_VALUE = "Nieprawidłowa wartość rejestru."
OPTIONS_WRITE = "Zapisz option bytes…"
OPTIONS_WRITE_TITLE = "Zapis option bytes"
OPTIONS_CONFIRM = (
    "<p>Zmieniane pola:</p><ul>{changes}</ul>"
    "<p>Po zapisie program odczyta option bytes i porówna je z żądaną wartością. "
    "Błędne ustawienia (np. watchdog sprzętowy, BOOT) mogą utrudnić dalszą pracę "
    "z układem. Kontynuować?</p>"
)
SCAN_TITLE = "Skanowanie magistrali I2C"
SCAN_RESULT = "Urządzenia, które odpowiedziały: {found}"
SCAN_NONE = "Żadne urządzenie nie odpowiedziało. Sprawdź zasilanie pamięci i klips."

# --- hex view -------------------------------------------------------------------
HEX_TITLE = "Podgląd danych — {title}"
HEX_INFO = "Odczytano {size} B. Podgląd tylko do odczytu."
HEX_COMPARED = "Porównanie z plikiem {file} ({size} B): {count} B różnicy w {ranges} obszarach."
HEX_COMPARE = "Porównaj z plikiem…"
HEX_PREV = "◀ Poprzednia różnica"
HEX_NEXT = "Następna różnica ▶"
HEX_SAVE = "Zapisz jako…"
HEX_CLOSE = "Zamknij"
HEX_FILTER = "Plik binarny (*.bin);;Intel HEX (*.hex);;Wszystkie pliki (*)"

# --- tools manager, about, updates -------------------------------------------
ACTION_TOOLS_MANAGER = "&Menedżer narzędzi…"
TOOLS_TITLE = "Narzędzia zewnętrzne"
TOOLS_INFO = (
    "OpenOCD i openFPGALoader są pobierane z oficjalnych wydań (OpenOCD: xPack, "
    "openFPGALoader: wydania repozytorium Uniprog) i sprawdzane sumą SHA-256. "
    "Można też wskazać własną instalację."
)
TOOLS_COLUMNS = ("Narzędzie", "Zainstalowana", "Najnowsza", "Źródło", "Akcje")
TOOLS_CHECK = "Sprawdź najnowsze wersje"
TOOLS_CHECKING = "Sprawdzanie wydań na GitHub…"
TOOLS_CHECKED = "Sprawdzono najnowsze wersje."
TOOLS_NO_RELEASE = "Brak wydań dla: {tools} (repozytorium prywatne lub brak publikacji)."
TOOLS_INSTALL = "Zainstaluj"
TOOLS_UPDATE = "Aktualizuj do"
TOOLS_INSTALL_VERSION = "{action} {version}"
TOOLS_CHOOSE = "Wskaż…"
TOOLS_CLEAR = "Użyj domyślnego"
TOOLS_REMOVE_OLD = "Usuń stare wersje"
TOOLS_REMOVED = "Usunięto wersje: {versions}."
TOOLS_INSTALLING = "Instalacja: {tool}…"
TOOLS_INSTALLED = "Zainstalowano {tool} {version}."
TOOLS_FAILED = "Błąd: {message}"
TOOLS_TOO_OLD = " (za stara)"
ABOUT_TAB_PROGRAM = "Program"
ABOUT_TAB_COMPONENTS = "Komponenty i licencje"
ABOUT_TAB_TOOLS = "Narzędzia"
ABOUT_COLUMNS = ("Komponent", "Wersja", "Licencja")
ACTION_CHECK_UPDATES = "Sprawdź &aktualizacje…"
UPDATE_TITLE = "Aktualizacja programu"
UPDATE_TEXT = "Dostępna jest nowa wersja programu: {available} (zainstalowana: {current})."
UPDATE_NO_NOTES = "Brak opisu zmian."
UPDATE_INSTALL = "Zainstaluj i uruchom ponownie"
UPDATE_LATER = "Później"
UPDATE_NONE = "Program jest aktualny."
UPDATE_UNSUPPORTED = (
    "Aktualizacje działają w programie zainstalowanym instalatorem (Setup.exe) "
    "i wymagają publicznego repozytorium."
)
UPDATE_FAILED = "Nie udało się sprawdzić aktualizacji: {message}"
UPDATE_AVAILABLE_BUTTON = "Dostępna aktualizacja {version}"
NONE_MARK = "\u2013"

# --- hardware bring-up: driver, EEPROM, board test, diagnostics ----------------------
ACTION_EEPROM = "&EEPROM programatora…"
ACTION_BOARD_TEST = "&Test płytki…"
ACTION_DRIVER_HELP = "&Sterownik USB…"
ACTION_DIAG_REPORT = "Zapisz &raport diagnostyczny…"
ACTION_FIRST_RUN = "&Pierwsze uruchomienie…"
FIRST_RUN_TITLE = "Pierwsze uruchomienie"
FIRST_RUN_INTRO = (
    "Przygotowanie programatora do pracy. Każdy krok otwiera właściwe okno i można go "
    "pominąć; stan kroków odświeża się na bieżąco. Okno jest dostępne także w menu Pomoc."
)
FIRST_RUN_SHOW_ON_START = "Pokazuj to okno przy uruchomieniu programu"
FIRST_RUN_OPEN = "Otwórz…"
FIRST_RUN_NO_DEVICE = "nie wykryto programatora"
FIRST_RUN_DRIVER = ("Sterownik USB", "WinUSB dla programatora Uniprog (instalacja z programu).")
FIRST_RUN_DRIVER_OK = "WinUSB działa ({serial})"
FIRST_RUN_DRIVER_MISSING = "brak sterownika WinUSB"
FIRST_RUN_UNCONFIGURED = "EEPROM pusty (0403:6014) — najpierw FT_PROG"
FIRST_RUN_EEPROM = ("EEPROM programatora", "Konfiguracja FT232H zgodna ze wzorcem, numer seryjny.")
FIRST_RUN_EEPROM_OK = "zgodny ze wzorcem"
FIRST_RUN_EEPROM_BAD = "niezgodny ze wzorcem: {fields}"
FIRST_RUN_EEPROM_UNREAD = "jeszcze nie odczytany"
FIRST_RUN_TEST = ("Test płytki", "Nowa lub naprawiana płytka: test według specyfikacji, rozdz. 18.")
FIRST_RUN_TEST_DONE = "wykonany ({date})"
FIRST_RUN_TEST_NONE = "brak zapisanego testu (krok opcjonalny)"
FIRST_RUN_VARIANT = ("Wariant płytki", "Z R59 lub bez R59 — wykrywany bez podłączonego układu.")
FIRST_RUN_VARIANT_STATE = "obowiązuje: {value}"
FIRST_RUN_VARIANT_UNKNOWN = "nieznany — odłącz układ docelowy (bez VREF) lub ustaw ręcznie"
FIRST_RUN_TOOLS = ("Narzędzia", "OpenOCD (ARM) i openFPGALoader (FPGA).")
FIRST_RUN_TOOLS_STATE = "OpenOCD: {openocd}, openFPGALoader: {fpga}"
FIRST_RUN_TOOL_MISSING = "brak"
DRIVER_TITLE = "Sterownik USB"
DRIVER_STATE_OK = "Programator {serial}: sterownik WinUSB działa."
DRIVER_STATE_MISSING = (
    "Programator jest widoczny, ale nie ma sterownika <b>WinUSB</b> — program, OpenOCD "
    "i openFPGALoader korzystają z libusb."
)
DRIVER_STATE_NONE = (
    "Nie wykryto programatora Uniprog. Instalacja jest możliwa także bez podłączonego "
    "programatora (sterownik zostanie użyty po podłączeniu)."
)
DRIVER_INSTALL = "Zainstaluj sterownik WinUSB"
DRIVER_REINSTALL = "Zainstaluj ponownie"
DRIVER_INSTALL_INFO = (
    "Instalacja dotyczy tylko pary 1209:0001 i wymaga uprawnień administratora (okno "
    "Kontroli konta użytkownika). Inne urządzenia FTDI zachowują swoje sterowniki."
)
DRIVER_NO_WDI = (
    "Brak instalatora wdi-simple w tej instalacji programu — skorzystaj z instrukcji Zadig poniżej."
)
DRIVER_UNCONFIGURED_BLOCK = (
    "Instalacja z programu dotyczy pary 1209:0001 — najpierw zapisz EEPROM (FT_PROG)."
)
DRIVER_INSTALLING = "Instalacja sterownika… (może potrwać do kilku minut)"
DRIVER_LOG = "Sterownik USB: {message}"
DRIVER_ZADIG_TITLE = "Ścieżka zastępcza — Zadig"
DRIVER_HELP = (
    "<ol>"
    "<li>Pobierz Zadig (zadig.akeo.ie) i uruchom go.</li>"
    "<li>Options → <i>List All Devices</i>.</li>"
    "<li>Wybierz „Uniprog” i sprawdź USB ID: <b>1209 0001</b>.</li>"
    "<li>Sterownik docelowy: <b>WinUSB</b>, przycisk <i>Install Driver</i>.</li>"
    "<li>Po instalacji: Programator → Odśwież listę programatorów.</li>"
    "</ol>"
)
UNCONFIGURED_HELP = (
    "<p>Wykryto FT232H z fabrycznym identyfikatorem <b>0403:6014</b> — programator bez "
    "konfiguracji EEPROM (pusty EEPROM, port COM w systemie).</p>"
    "<p>Zapisz EEPROM w FT_PROG według karty uruchomienia (doc/uruchomienie-rev-a.md, "
    "krok U2), odłącz i podłącz płytkę, a następnie zainstaluj WinUSB dla pary "
    "1209:0001 (krok U3).</p>"
)
DRIVER_STATUS = "Programator bez sterownika WinUSB — Programator → Sterownik USB"
UNCONFIGURED_STATUS = (
    "Programator bez konfiguracji EEPROM (0403:6014) — Programator → Sterownik USB"
)
NO_DEVICE_FOR_ACTION = "Programator nie jest gotowy."

EEPROM_TITLE = "EEPROM programatora"
EEPROM_READING = "Odczyt EEPROM…"
EEPROM_ALL_OK = "Konfiguracja zgodna ze wzorcem (specyfikacja, rozdz. 6)."
EEPROM_MISMATCH = "Konfiguracja niezgodna ze wzorcem — pola oznaczone ✗."
EEPROM_BLANK = "EEPROM jest pusty."
EEPROM_READ_FAILED = "Odczyt EEPROM nie powiódł się: {message}"
EEPROM_COLUMNS = ("Pole", "Miejsce w FT_PROG", "Wzorzec", "Odczyt", "")
EEPROM_MARK_OK = "✓"
EEPROM_MARK_FAIL = "✗"
EEPROM_MARK_WARN = "!"
EEPROM_REREAD = "Odczytaj ponownie"
EEPROM_SAVE = "Zapisz obraz…"
EEPROM_FILTER = "Obraz EEPROM (*.bin)"
EEPROM_WARNING_LOG = "EEPROM programatora {serial}: konfiguracja niezgodna ze wzorcem ({fields})."
EEPROM_OK_LOG = "EEPROM programatora {serial}: konfiguracja zgodna ze wzorcem."
EEPROM_SERIAL = "Numer seryjny:"
EEPROM_WRITE = "Zapisz konfigurację Uniprog…"
EEPROM_WRITE_FILE = "Zapisz z pliku…"
EEPROM_WRITE_TITLE = "Zapis EEPROM programatora"
EEPROM_SERIAL_INVALID = "Numer seryjny: „UP” i 6 cyfr, np. UP000002."
EEPROM_WRITE_CONFIRM = (
    "<p>Zapis całego EEPROM programatora <b>{serial}</b>.</p>"
    "<p>Zmieniane pola: {fields}.</p>"
    "<p>Przed zapisem program zachowuje kopię obecnej zawartości. Nowa konfiguracja "
    "obowiązuje po odłączeniu i ponownym podłączeniu programatora; zmiana numeru "
    "seryjnego lub VID/PID może wymagać ponownej instalacji sterownika WinUSB.</p>"
    "<p>Nie odłączaj programatora w trakcie zapisu. Kontynuować?</p>"
)
EEPROM_NO_CHANGE = "brak (ponowny zapis tej samej konfiguracji)"
EEPROM_FILE_REFUSED = "Obraz z pliku nie zostanie zapisany: {reason}"
EEPROM_WRITING = "Zapis EEPROM…"
EEPROM_WRITE_OK = (
    "Zapis zgodny z obrazem (odczyt po zapisie). Odłącz i podłącz programator, aby "
    "FT232H wczytał nową konfigurację. Kopia poprzedniej zawartości: {backup}"
)
EEPROM_WRITE_FAILED = "Zapis EEPROM nie powiódł się: {message}"
EEPROM_WRITE_FAILED_BACKUP = (
    "Zapis EEPROM nie powiódł się: {message} Kopia poprzedniej zawartości: {backup} — "
    "do przywrócenia przyciskiem „Zapisz z pliku…”."
)
EEPROM_WRITE_LOG = (
    "EEPROM programatora {serial}: zapisany, numer seryjny {serial_new}, kopia: {backup}."
)
CLOSE = "Zamknij"

TEST_TITLE = "Test płytki"
TEST_INTRO = (
    "Kroki ze specyfikacji (rozdz. 18 pkt 3\u20136). Program ustawia linie po wybraniu kroku; "
    "wartości oczekiwane podane przy polach. Wejścia VREF_OK, I2C_VCC_OK i MP_TDO są "
    "sprawdzane automatycznie przy zatwierdzeniu."
)
TEST_INPUTS = "Wejścia (na żywo):"
TEST_INPUT_EXPECTED = "{name} = {value} (oczekiwane {expected})"
TEST_INPUT_MISMATCH = '<span style="color:#c62828"><b>{text}</b></span>'
TEST_INPUT_FREE = "{name} = {value}"
TEST_CONFIRM_CHOICES = ("—", "tak", "nie")
TEST_EXPECTED = "oczekiwane {range}"
TEST_ACCEPT = "Zatwierdź krok"
TEST_SKIP = "Pomiń"
TEST_NEXT = "Dalej"
TEST_FINISH = "Zakończ i zapisz"
TEST_SAVE_REPORT = "Zapisz raport diagnostyczny…"
TEST_DONE = "Ostatni krok zatwierdzony. Raport z wynikami: „Zapisz raport diagnostyczny…”."
TEST_EMPTY_LOG = "Test płytki {serial} zamknięty bez wyników — poprzednie wyniki zachowane."
TEST_NOTE = "Uwagi:"
TEST_APPLIED = "Stan ustawiony: 0x{value:04X} (wyjścia 0x{outputs:04X})."
TEST_REFUSED = "Program odmówił ustawienia stanu: {message}"
TEST_REFUSED_EXPECTED = "Program odmówił ustawienia stanu — zgodnie z oczekiwaniem."
TEST_BAD_NUMBER = "Nieprawidłowa liczba: {text}"
TEST_SAVED = "Wyniki testu płytki zapisane: {path}"
TEST_SUMMARY_LOG = "Test płytki {serial}: {summary}"

DIAG_TITLE = "Raport diagnostyczny"
DIAG_FILTER = "Raport tekstowy (*.txt)"
DIAG_SAVED = "Raport zapisany: {path}"

# --- board variant and UART (ADR 0015, ADR 0016) -------------------------------------
ACTION_VARIANT = "&Wariant płytki…"
ACTION_UART = "Terminal &UART (diagnostyka)…"
VARIANT_TITLE = "Wariant płytki"
VARIANT_INTRO = (
    "R59 (4,7 kΩ między TDO_A a MP_TDI) doprowadza sygnał od targetu do wejścia RXD "
    "FT232H — bez niego UART sprzętowy nie odbiera danych (ADR 0015). Wykrywanie działa "
    "bez targetu: VREF musi być odłączony."
)
VARIANT_CHOICES = (
    ("auto", "Automatycznie (wynik wykrywania)"),
    ("r59", "Z R59"),
    ("base", "Bez R59"),
)
VARIANT_DETECT = "Wykryj teraz"
VARIANT_DETECTED = "Ostatnie wykrycie: {result} ({when})"
VARIANT_NEVER = "Ostatnie wykrycie: brak"
VARIANT_RESULTS = {
    "r59": "R59 obecny",
    "base": "brak R59",
    "ambiguous": "niejednoznaczne (sprawdź, czy nic nie jest podłączone do J1/J2)",
    "not_possible": "niemożliwe — VREF obecny, odłącz target",
}
VARIANT_IN_FORCE = "Obowiązuje: {variant}"
VARIANT_NAMES = {"r59": "z R59", "base": "bez R59", None: "nieznany"}
VARIANT_MISMATCH = (
    "Wariant płytki {serial}: ustawiono „{setting}”, wykrywanie wskazuje „{detected}”. "
    "Obowiązuje ustawienie ręczne."
)
VARIANT_LOG = "Wykrywanie R59 ({serial}): {result}"
VARIANT_BAR = {"r59": "R59", "base": "bez R59", None: ""}
UART_TITLE = "Terminal UART"
UART_INTRO = (
    "<b>Podłączenie Custom (listwa 2,54 mm):</b> TX = <code>TGT_CLK</code> (J1.6 / J2.4), "
    "RX = <code>TGT_TDO</code> (J1.4 / J2.6), VREF = J1.1 / J2.1, GND = J1.5 / J2.3. "
    "Pętla zwrotna: zworka J1.6 ↔ J1.4, VREF z zasilacza.<br>"
    "<span style='color:#ef6c00'>W trybie UART odbierane dane pojawiają się też na J1.3 "
    "(<code>TGT_P3</code>) i J2.8 (<code>TGT_TDI</code>) — tych pinów nie podłączać.</span>"
)
UART_OPEN = "Otwórz"
UART_CLOSE = "Zamknij sesję"
UART_SEND = "Wyślij"
UART_LOOPBACK = "Test pętli zwrotnej"
UART_HEX = "Szesnastkowo"
UART_CLEAR = "Wyczyść"
UART_BAUD = "Prędkość [bit/s]:"
UART_ENDINGS = (("", "bez końca linii"), ("\n", "LF"), ("\r\n", "CR LF"), ("\r", "CR"))
UART_OPENED = "Sesja UART otwarta: {baud} bit/s (8N1), transport {transport}."
UART_CLOSED = "Sesja UART zamknięta, programator w stanie domyślnym."
UART_REFUSED = "Sesja UART nie została otwarta: {message}"
UART_SOFTWARE = "Transport programowy (bitbang, bez R59)"
UART_SOFTWARE_TIP = (
    "Synchroniczny bitbang FT232H: TX na MP_TCK, odbiór z MP_TDO przez multiplekser. "
    "Działa bez R59, do {max} bit/s; J1.3 pozostaje w stanie wysokiej impedancji."
)
UART_NO_R59 = (
    "Płytka bez R59: UART sprzętowy nie odbiera danych — obowiązuje transport programowy "
    "(do {max} bit/s)."
)
UART_UNKNOWN_VARIANT = (
    "Wariant płytki nieznany — transport sprzętowy odbiera tylko z R59; bez R59 należy "
    "zaznaczyć transport programowy. Wykrywanie: Programator → Wariant płytki (bez VREF)."
)
UART_TRANSPORT = {False: "sprzętowy", True: "programowy"}
UART_LOOPBACK_RUNNING = "Test pętli zwrotnej w toku…"
UART_LOOPBACK_DONE = "Test pętli zwrotnej: {ok} z {total} prędkości bez błędów."

# --- serial mode (WF-80) -------------------------------------------------------------
ACTION_SERIAL = "Tryb &seryjny…"
SERIAL_TITLE = "Tryb seryjny"
SERIAL_INTRO = (
    "Kolejne płytki: podłączenie (VREF) uruchamia zaznaczone operacje w kolejności listy, "
    "wynik pozostaje widoczny do odłączenia płytki. Ustawienia operacji (plik, prędkość, "
    "weryfikacja) — z zakładki Operacje."
)
SERIAL_INTRO_PRESET = (
    "Kolejne płytki: podłączenie (VREF) uruchamia sekwencję z presetu ([[sequence]]), "
    "wynik pozostaje widoczny do odłączenia płytki."
)
SERIAL_START = "Start"
SERIAL_STOP = "Stop"
SERIAL_PHASE = {
    "stopped": "Zatrzymany",
    "wait_target": "Podłącz płytkę",
    "running": "",
    "wait_removal": "Odłącz płytkę",
}
SERIAL_RUNNING = "Operacja {n}/{total}: {title}"
SERIAL_RESULT = {
    "ok": "Płytka #{number}: OK\nOdłącz płytkę",
    "failed": "Płytka #{number}: BŁĄD\n{message}\nOdłącz płytkę",
}
SERIAL_STOPPING = "Zatrzymanie po bieżącej płytce"
SERIAL_ERROR = "BŁĄD"
SERIAL_COUNTERS = "OK: {ok}   błędy: {failed}   razem: {total}"
SERIAL_NO_OPERATIONS = "Zaznacz co najmniej jedną operację."
SERIAL_NOT_READY = "Tryb seryjny wymaga gotowego programatora i wybranego celu."
SERIAL_EXCLUDED = {"read", "option-bytes", "scan"}
"""Operations not offered in serial mode (output files, interactive dialogs)."""
SERIAL_LOG = "Tryb seryjny: płytka #{number} — {result}{message}"

# --- BOOT0 through AUX (WF-22) -------------------------------------------------------
OP_BOOT0 = "BOOT0 (pin 7):"
OP_BOOT0_CHOICES = (
    (None, "nie sterowany"),
    (0, "0 — start z pamięci flash"),
    (1, "1 — bootloader systemowy"),
)
OP_JTAGSEL = "Utrzymuj JTAGSEL_N = 0 (pin 7, kabel uniprog)"
OP_JTAGSEL_TIP = (
    "Gowin z pinami JTAG użytymi jako GPIO: pin 7 trzyma JTAGSEL_N w stanie niskim przez cały "
    "czas operacji. Wymaga openFPGALoadera z menedżera narzędzi (build Uniprog)."
)

# --- engines (WF-41) ------------------------------------------------------------------
OP_ENGINE = "Silnik:"
ENGINE_NAMES = {
    "openocd": "OpenOCD",
    "openfpgaloader": "openFPGALoader",
    "flashrom": "flashrom (build Uniprog)",
    "spi-builtin": "wbudowany (SPI)",
    "i2c-builtin": "wbudowany (I2C)",
    "stm32-uart": "wbudowany (bootloader STM32, UART)",
    "esptool": "esptool (most RFC 2217)",
    "updi": "wbudowany (AVR UPDI, UART)",
    "msp430-bsl": "wbudowany (BSL MSP430, UART)",
}

# --- UART engines (ADR 0016, U-3) ---------------------------------------------------------
OP_BAUD = "Prędkość UART:"
OP_UART_ENTRY = "Sekwencja wejścia i reset po zapisie (pin 10 i AUX, złącze TC2050)"
OP_INFO_UART = (
    "Operacje wykonuje wbudowany sterownik bootloadera dla celu „{profile}” (UART {line}). "
    "Podłączenie przewodami do listwy: TXD → RX targetu, RXD ← TX targetu, VREF, GND."
)
OP_INFO_UPDI = (
    "Operacje wykonuje wbudowany sterownik UPDI dla celu „{profile}” (UART {line}, linia "
    "jednoprzewodowa). Podłączenie: TXD przez rezystor 1 kΩ do UPDI, RXD wprost do UPDI, "
    "VREF, GND."
)
OP_INFO_ESPTOOL = (
    "Operacje wykonuje esptool przez most RFC 2217 programu dla celu „{profile}” (UART {line}). "
    "Podłączenie przewodami do listwy: TXD → RX targetu, RXD ← TX targetu, VREF, GND."
)

# --- RFC 2217 bridge (ADR 0016, U-4) -----------------------------------------------------
ACTION_BRIDGE = "Most &RFC 2217 (UART przez sieć)…"
BRIDGE_TITLE = "Most RFC 2217"
BRIDGE_INFO = (
    "UART programatora jako sieciowy port szeregowy na 127.0.0.1 dla programów zewnętrznych "
    "(esptool, terminale). RTS → reset (pin 10), DTR → AUX = 0 (pin 7), jak w obwodzie "
    "automatycznego resetu płytek ESP. Podłączenie przewodami do listwy: TXD → RX targetu, "
    "RXD ← TX targetu."
)
BRIDGE_PORT = "Port TCP:"
BRIDGE_URL = "Adres portu:"
BRIDGE_START = "Uruchom most"
BRIDGE_STOP = "Zatrzymaj most"
BRIDGE_RUNNING = "Most RFC 2217 działa: {url}"
BRIDGE_STOPPED = "Most RFC 2217 zatrzymany."
BRIDGE_REFUSED = "Most RFC 2217: {message}"
