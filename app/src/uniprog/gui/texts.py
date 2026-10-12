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
NOT_IN_M1 = "Funkcja dostępna w kolejnych etapach programu."
ABOUT_TEXT = (
    "<b>Uniprog {version}</b><br>Program konfiguracyjny programatora Uniprog "
    "(FT232H, JTAG/SWD/SPI/I2C).<br>Autor: bartkepl<br>Licencja MIT<br>"
    '<a href="https://github.com/bartkepl/UniProg">github.com/bartkepl/UniProg</a>'
)

# --- device bar -----------------------------------------------------------------
DEVICE_NONE = "Programator: brak"
DEVICE_SIMULATED = "Programator: symulacja (UP000000)"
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
TAB_PLACEHOLDER = "Zakładka „{tab}” powstaje w etapie M2."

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
