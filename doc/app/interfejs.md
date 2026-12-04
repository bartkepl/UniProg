# Interfejs użytkownika

Ekrany, przepływy i zasady prezentacji. Teksty w języku polskim, w jednym module `gui/texts.py` (WN-02).

---

## 1. Okno główne

```
┌ Plik  Programator  Narzędzia  Pomoc ──────────────────────────────────────────────┐
│ [Uniprog UP000001 ▼]  VREF ● wykryte   I2C VCC ○ brak   Tryb: SWD (przy operacji) │
├────────────────────────┬──────────────────────────────────────────────────────────┤
│ Preset: Demo – FPGA ✎  │ [Podłączenie] [Operacje] [Log]                           │
│ ─────────────────────  │                                                          │
│ ▾ ARM                  │   (zawartość zakładki)                                   │
│   STM32 (SWD)          │                                                          │
│   ARM Cortex-M (SWD)   │                                                          │
│   Urządzenie JTAG      │                                                          │
│ ▾ FPGA                 │                                                          │
│   FPGA (JTAG)          │                                                          │
│   Gowin GW1N           │                                                          │
│   Lattice iCE40        │                                                          │
│ ▾ Pamięci              │                                                          │
│   SPI NOR              │                                                          │
│   I2C EEPROM 24Cxx     │                                                          │
│ ─────────────────────  │                                                          │
│ Rodzina: [STM32F4 ▼]   │                                                          │
│ Złącze:  ● TC2030      │                                                          │
│          ○ TC2050      │                                                          │
├────────────────────────┴──────────────────────────────────────────────────────────┤
│ Gotowy                                                         ▓▓▓▓▓▓▓░░░  70 %   │
└───────────────────────────────────────────────────────────────────────────────────┘
```

- **Pasek urządzenia:** wybór programatora (numer seryjny, opis), wskaźniki `VREF` i `I2C VCC` (zielony — obecne, szary — brak), tryb wybrany i aktualny. Przy błędzie sterownika: czerwony komunikat z przyciskiem „Zainstaluj sterownik”.
- **Panel celu:** preset (nazwa, przycisk edycji), drzewo profili, rodzina, złącze. Zmiana wyboru po wczytaniu presetu oznacza preset jako zmieniony (`*`).
- **Pasek stanu:** komunikat, postęp operacji, przycisk „Przerwij” w trakcie operacji.

## 2. Zakładka „Podłączenie”

```
 1. Kabel TC2030-IDC-NL → złącze J1 „TC2030 6-pin” programatora (klucz wtyku do wycięcia obudowy).
 2. Stopka Tag-Connect na płytce (widok od strony elementów):

        Programator J1 (góra)              Płytka targetu (TC2030)
        ┌──────┬──┬──────┐                 2 SWDIO  4 SWO   6 SWCLK
        │ 1 VREF   2 SWDIO│                 ●        ●       ●
        │ 3 nRESET 4 SWO  │         ◯                                 ◯
        │ 5 GND    6 SWCLK│                 ●        ●       ●        ◯
        └─────────────────┘                 1 VREF   3 nRESET 5 GND

 3. Lista kontrolna płytki targetu (zaznaczenie nie blokuje operacji):
    ☐ VREF z szyny I/O mikrokontrolera (1.1–5.5 V)
```

- Rysunki rysowane przez `ConnectorView` (QPainter) z modelu `targets/connectors.py`; kolory ról pinów jak w koncepcji (rozdz. 3).
- Najechanie na pin: net, funkcja, kierunek.
- Lista kontrolna z `notes` profilu: warunki, które płytka targetu musi spełniać; zaznaczenie służy do odhaczenia sprawdzonych punktów (pamiętane w sesji) i nie blokuje operacji. Ostrzeżenia (`warnings`) są wyróżnione nad rysunkami.
- Płytka programatora nie ma zworek (ADR 0005), więc instrukcja nie zawiera ustawień ręcznych.

## 3. Zakładka „Operacje”

Zawartość zależy od interfejsu profilu.

| Interfejs | Pola | Przyciski |
|---|---|---|
| SWD/JTAG (OpenOCD) | plik (ELF/HEX/BIN), adres (dla BIN), prędkość | Identyfikuj, Zapisz, Weryfikuj, Kasuj, Odczytaj, Reset |
| FPGA (openFPGALoader) | plik bitstreamu, prędkość, weryfikacja | Wykryj, Ładuj SRAM, Zapisz flash |
| SPI NOR | silnik (wbudowany / flashrom z buildu Uniprog), plik, prędkość, reset hosta (10-pin), zakres | Identyfikuj, Odczytaj, Kasuj, Zapisz, Weryfikuj, Zdejmij ochronę |
| UART (bootloader STM32, ESP ROM, AVR UPDI, MSP430 BSL) | plik, adres (esptool), prędkość UART, sekwencja wejścia i reset po zapisie (10-pin) | Identyfikuj, Odczytaj, Kasuj, Zapisz, Weryfikuj, Reset |
| I2C 24Cxx | typ, adres urządzenia, zasilanie z programatora, prędkość | Skanuj, Odczytaj, Zapisz, Weryfikuj, Kasuj |

- Operacje z `[[sequence]]` presetu wykonuje okno *Tryb seryjny* (rozdz. 5); zakładka „Operacje” wykonuje pojedyncze operacje.
- Po odczycie (SPI, I2C) otwiera się podgląd hex; przycisk „Porównaj z plikiem…”.
- Przyciski nieaktywne z podpowiedzią przyczyny, gdy blokada (sprzet.md, rozdz. 5) uniemożliwia operację.

## 4. Zakładka „Log”

Wyjście narzędzi i komunikaty programu, filtr poziomu, „Kopiuj”, „Zapisz…”, „Otwórz katalog logów”. Wpis zakończonej operacji: wynik (OK/błąd), czas trwania, plik i skrót SHA-256.

## 5. Dialogi

| Dialog | Zawartość |
|---|---|
| Pierwsze uruchomienie (przy starcie, Pomoc → Pierwsze uruchomienie) | kroki: 1. sterownik USB, 2. EEPROM programatora, 3. test płytki (opcjonalny), 4. wariant płytki, 5. narzędzia (OpenOCD, openFPGALoader; flashrom opcjonalny — menedżer narzędzi). Każdy krok: stan bieżącego programatora odświeżany co 1 s (✓ wykonany, • do wykonania, bez znaku — nie dotyczy), przycisk otwierający właściwe okno. Każdy krok można pominąć; pole „Pokazuj to okno przy uruchomieniu programu” (`ui.show_first_run`). |
| Programator → EEPROM programatora | tabela pól: nazwa, miejsce w FT_PROG, wzorzec, odczyt, zgodność; ponowny odczyt, zapis obrazu do pliku `.bin`; pole numeru seryjnego, zapis konfiguracji Uniprog, zapis obrazu z pliku (przywrócenie kopii), wynik zapisu ze ścieżką kopii (ADR 0017) |
| Programator → Test płytki | kroki z rozdz. 18 pkt 3–6 specyfikacji (linie sterujące, detekcja napięć, blokada BL-3, translatory przy 1,2 / 1,8 / 3,3 / 5,0 V, Hi-Z, ścieżka TDO, VREF = 0): wybór kroku ustawia linie, pola pomiarów z zakresami, wejścia na żywo z oczekiwanym stanem, potwierdzenia obserwacji; wyniki do logu i pliku `logs/board-test-*.json` |
| Option bytes (po operacji *Option bytes*) | sterownik, wartość, stan RDP; tabela pól z edycją (mapy: `stm32f1x`, `stm32f2x`, STM32L4, STM32G4) albo wartość rejestru; liczba zmienionych pól; *Zapisz option bytes…* z potwierdzeniem listy zmian (stara → nowa); ostrzeżenie „niesprawdzone na sprzęcie” (ADR 0019) |
| Programator → Most RFC 2217 | port TCP (domyślnie 2217), prędkość, transport programowy (wymuszony bez R59), Uruchom/Zatrzymaj, adres `rfc2217://127.0.0.1:{port}` do skopiowania; opis odwzorowania RTS → reset, DTR → AUX = 0; zamknięcie okna zatrzymuje most (stan domyślny) |
| Programator → Tryb seryjny | lista operacji: sekwencja `[[sequence]]` z presetu albo operacje profilu do zaznaczenia (bez odczytu do pliku i option bytes) z ustawieniami z zakładki „Operacje”; duże pole stanu: *Podłącz płytkę* → *Operacja n/m: …* → *Płytka #n: OK* / *BŁĄD* z komunikatem → *Odłącz płytkę*; liczniki OK / błędy / razem, historia płytek, Start/Stop (zatrzymanie w trakcie płytki — po jej zakończeniu). Zmiana VREF uznawana po 0,5 s stabilnego stanu; płytka podłączona w chwili startu nie jest programowana do czasu jej odłączenia. Sekwencja sprawdzana w całości przed startem; potwierdzenia operacji niszczących — raz, przy starcie (WF-80) |
| Programator → Sterownik USB | stan sterownika bieżącego programatora, przycisk instalacji WinUSB (`wdi-simple`, okno UAC), wynik i log instalacji, instrukcja Zadig jako ścieżka zastępcza; dla urządzenia 0403:6014 — instrukcja zapisu EEPROM w FT_PROG, instalacja zablokowana (ADR 0018) |
| Pomoc → Zapisz raport diagnostyczny | plik tekstowy: wersje, urządzenia USB i sterowniki, linie sterujące, EEPROM z porównaniem i zrzutem, wyniki testu płytki, narzędzia, końcówka logu |
| Narzędzia | tabela: narzędzie, wersja zainstalowana, najnowsza, źródło, akcje (Zainstaluj/Aktualizuj/Wskaż/Usuń starą) |
| Plik → Presety | Nowy, Otwórz, Zapisz, Zapisz jako, Ostatnie |
| Podgląd hex | dane, porównanie, nawigacja po różnicach, zapis BIN/HEX |
| Pomoc → O programie | wersja, licencje zależności, wersje narzędzi, link do repozytorium |
| Aktualizacja | nowa wersja, lista zmian, „Zainstaluj i uruchom ponownie” / „Później” |

## 6. Zasady

- Komunikaty błędów: co się stało, prawdopodobna przyczyna, co zrobić (np. „Brak napięcia VREF. Sprawdź, czy płytka jest zasilona i kabel dociśnięty.”).
- Operacje niszczące (kasowanie, zapis EEPROM programatora) wymagają potwierdzenia.
- Skróty: Ctrl+O/Ctrl+S — preset, Esc — przerwij.
- Motyw systemowy (jasny/ciemny); kolory ról pinów czytelne w obu.
- Okno minimalne 1100 × 700 px; skalowanie DPI Qt.
