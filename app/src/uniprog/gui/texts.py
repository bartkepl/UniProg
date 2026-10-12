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
    "(FT232H, JTAG/SWD/SPI/I2C).<br>Autor: bartkepl<br>Licencja MIT<br>"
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

# --- device bar and simulation (M2) ---------------------------------------------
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
OP_ENGINE_LATER = "Silnik „{engine}” (pamięci SPI/I2C) powstaje w etapie M3."
OP_FILE = "Plik:"
OP_FILE_HINT = "ELF, HEX, BIN lub bitstream FPGA"
OP_FILE_FILTER = "Pliki obrazu (*.elf *.hex *.bin *.bit *.fs *.jed *.svf);;Wszystkie pliki (*)"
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

# --- memories (M3) --------------------------------------------------------------
OP_INFO_MEMORY = "Operacje wykonuje wbudowany sterownik pamięci ({bus}) dla celu „{profile}”."
OP_I2C_ADDRESS = "Adres pamięci:"
OP_I2C_POWER = "Zasilaj pamięć z programatora, gdy na J4.8 nie ma napięcia (ok. 3.0 V)"
OP_HOST_RESET = "Trzymaj host w resecie na czas operacji (pin 10 złącza TC2050)"
OP_MEMORY_FILE_HINT = "BIN lub Intel HEX (zapis i weryfikacja)"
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

# --- tools manager, about, updates (M4) -------------------------------------------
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
