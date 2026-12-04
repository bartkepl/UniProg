# Instrukcja użytkownika

Obsługa programu konfiguracyjnego Uniprog: instalacja, pierwsze uruchomienie, podłączenie płytki targetu, operacje dla poszczególnych rodzajów układów, funkcje UART, presety i diagnostyka. Szczegóły techniczne: [Obsługa programatora](sprzet.md), [Narzędzia zewnętrzne](narzedzia.md), [Pamięci](pamieci.md), [Model danych](dane.md).

!!! warning "Funkcje niesprawdzone na sprzęcie"
    Funkcje oznaczone w tabeli w rozdz. 10 jako **niesprawdzone na sprzęcie** działają w symulatorze programatora i z atrapami narzędzi, ale nie przeszły jeszcze testu na płytce targetu. Wynik pierwszego użycia warto porównać z odczytem i zgłosić odchylenia razem z raportem diagnostycznym (rozdz. 9).

---

## 1. Wymagania

| Element | Wymaganie |
|---|---|
| system | Windows 10 lub 11, 64-bit |
| programator | płytka Uniprog rev. A z EEPROM FT232H zapisanym konfiguracją Uniprog (VID/PID 0x1209:0x0001, opis `Uniprog`) |
| sterownik USB | WinUSB dla pary 0x1209:0x0001 — instalowany z programu (rozdz. 3) |
| kable | TC2030-IDC-NL (6-pin), TC2050-IDC-NL (10-pin); klips SOIC-8 lub podstawka dla pamięci I2C; przewody do listwy 2,54 mm dla UART |
| narzędzia zewnętrzne | OpenOCD (ARM), openFPGALoader (FPGA), opcjonalnie flashrom (SPI) i esptool (ESP) — instalowane menedżerem narzędzi (rozdz. 8) |

## 2. Instalacja

- Wydania instalowane są instalatorem Velopack z wydań GitHub (`Uniprog-win-Setup.exe`); program instaluje się w profilu użytkownika bez uprawnień administratora i sam sprawdza aktualizacje (Pomoc → Sprawdź aktualizacje).
- Do czasu pierwszego publicznego wydania program jest budowany lokalnie: `app/packaging/build.py`, wynik w `app/dist/uniprog/uniprog.exe`.
- Ustawienia: `%LocalAppData%\Uniprog\settings.toml`; logi: `%LocalAppData%\Uniprog\logs`.
- Tryb demonstracyjny bez programatora: `uniprog.exe --sim` (symulowany programator, menu Programator → Symulacja).

## 3. Pierwsze uruchomienie

Okno *Pierwsze uruchomienie* (pokazywane przy starcie, później Pomoc → Pierwsze uruchomienie) prowadzi przez kroki; każdy krok pokazuje stan bieżącego programatora (✓ wykonany, • do wykonania) i można go pominąć.

1. **Sterownik USB** — przycisk otwiera okno *Sterownik USB*; instalacja WinUSB wymaga potwierdzenia w oknie UAC. Ścieżka zastępcza: Zadig (instrukcja w oknie).
2. **EEPROM programatora** — porównanie zawartości EEPROM FT232H ze wzorcem. Płytka z nowym układem (0403:6014, opis domyślny FTDI) wymaga zapisu konfiguracji; program zapisuje kopię zapasową przed każdym zapisem i weryfikuje wynik odczytem (ADR 0017). Po zapisie programator łączy się ponownie z nowym opisem.
3. **Test płytki** (opcjonalnie) — kroki uruchomienia ze specyfikacji rozdz. 18: linie sterujące, detekcja napięć, translatory; wymaga multimetru i zasilacza laboratoryjnego.
4. **Wariant płytki** — rozpoznanie rezystora R59 (UART sprzętowy). Ustawienie *automatycznie* wykrywa wariant przy otwarciu programatora bez napięcia VREF.
5. **Narzędzia** — instalacja OpenOCD i openFPGALoadera z menedżera narzędzi.

## 4. Okno główne

- **Pasek urządzenia:** wybór programatora (numer seryjny), wskaźniki `VREF` (napięcie z płytki targetu) i `I2C VCC` (napięcie na J4.8), tryb pracy.
- **Panel celu:** preset, drzewo profili (ARM, FPGA, Pamięci, MCU (UART)), rodzina układu, złącze.
- **Zakładka „Podłączenie”:** rysunek złącza programatora i stopki Tag-Connect z rolami pinów dla wybranego profilu, lista kontrolna płytki targetu (punkty do odhaczenia) i ostrzeżenia profilu.
- **Zakładka „Operacje”:** pola i przyciski operacji zależne od profilu (rozdz. 5).
- **Zakładka „Log”:** komunikaty programu i wyjście narzędzi, filtr poziomu, zapis do pliku.
- **Pasek stanu:** komunikat, postęp, *Przerwij* (Esc).

Przyciski operacji pozostają nieaktywne, gdy blokada bezpieczeństwa uniemożliwia operację (np. brak VREF przy złączu Tag-Connect, kabel Tag-Connect podłączony przy pracy z J4); podpowiedź przycisku podaje przyczynę.

## 5. Operacje według rodzaju układu

### 5.1 Zasady wspólne

- **VREF:** pin 1 złącza Tag-Connect podłączony do szyny I/O programowanego układu; poziomy logiczne 1,1–5,5 V dopasowują się do tego napięcia. Programator nie zasila płytki targetu przez złącza Tag-Connect.
- **Złącze:** TC2030 (6-pin) wystarcza dla SWD, JTAG bez resetu i SPI; TC2050 (10-pin) daje reset (pin 10) i linię AUX (pin 7): BOOT0, JTAGSEL_N, CDONE, GPIO0, TEST (specyfikacja rozdz. 2.3).
- **Pin 3 TC2030** ma na płytce targetu jedną funkcję: nRESET (płytki SWD) albo TDI/MOSI (JTAG/SPI). Profil ostrzega, którą funkcję zakłada.
- Operacje zmieniające zawartość pamięci wymagają potwierdzenia; ostrzeżenia profilu (np. o BOOT0) są potwierdzane raz w sesji.
- **Pliki:** ELF, Intel HEX, BIN (z adresem w polu „Adres”), TI-TXT (MSP430), bitstreamy FPGA (`.bit`, `.fs`, `.jed`, `.svf`).
- Po zakończeniu każdej operacji, po przerwaniu i po błędzie programator wraca do stanu domyślnego (linie targetu w wysokiej impedancji).

### 5.2 ARM: STM32, Cortex-M, urządzenia JTAG (OpenOCD)

- Profile: *STM32 (SWD)* z rodzinami F0…WB, *ARM Cortex-M (SWD)* (nRF52, RP2040, SAM D, własny plik konfiguracji), *Urządzenie JTAG (OpenOCD)*.
- Operacje: Identyfikuj, Zapisz (z weryfikacją), Weryfikuj, Kasuj, Odczytaj do pliku, Reset; dla STM32 dodatkowo zdjęcie zabezpieczenia odczytu RDP 1 → 0 (kasuje cały flash) i okno *Option bytes*.
- **BOOT0 przez AUX** (TC2050): opcja w zakładce „Operacje” wymusza stan BOOT0 na czas operacji; na płytce BOOT0 musi być podłączony przez rezystor.
- **Option bytes:** odczyt, edycja pól z mapą rodziny (F1, F2/F4, L4, G4) albo wartość rejestru, zapis po potwierdzeniu listy zmian, weryfikacja odczytem. RDP nie jest nigdy zapisywany z tego okna (ADR 0019).
- Układ zabezpieczony (np. nRF52 z APPROTECT, STM32 z RDP 1) — komunikat „Układ zablokowany” z przyczyną; odczyt nie jest możliwy bez skasowania.

### 5.3 FPGA (openFPGALoader)

- Profile: *FPGA (JTAG)* — wykrywanie układu automatyczne; *Gowin GW1N / GW1NR* (TC2050: pin 10 RECONFIG_N, pin 7 JTAGSEL_N).
- Operacje: Wykryj, Ładuj SRAM (do wyłączenia zasilania), Zapisz flash konfiguracyjny (z weryfikacją).
- Gowin z pinami JTAG użytymi jako GPIO: opcja „Utrzymuj JTAGSEL_N = 0” korzysta z kabla `uniprog` w openFPGALoaderze z builda Uniprog (menedżer narzędzi).

### 5.4 Lattice iCE40 i pamięci SPI NOR

- Profile: *Pamięć SPI NOR* (TC2030 lub TC2050), *Lattice iCE40 (flash SPI)* (TC2050: pin 10 CRESET_B, pin 7 CDONE).
- Silnik do wyboru: **wbudowany** (JEDEC ID, rozmiar z SFDP, ochrona bloków) albo **flashrom** z builda Uniprog (szersza baza układów).
- Operacje: Identyfikuj, Odczytaj, Kasuj (sektory albo całość), Zapisz, Weryfikuj, Zdejmij ochronę; iCE40 dodatkowo Ładuj SRAM (wymaga przełączenia SI/SO na płytce — notatka profilu).
- Pamięć współdzielona z FPGA lub MCU: TC2050 i opcja „Trzymaj host w resecie” (pin 10) na czas operacji.
- Po odczycie otwiera się podgląd hex z porównaniem z plikiem.

### 5.5 Pamięci I2C EEPROM 24Cxx (złącze J4)

- Profil *I2C EEPROM 24Cxx*, typ od 24C01 do 24CM01; pamięć w klipsie SOIC-8, w podstawce albo w układzie.
- Kabel Tag-Connect musi być odłączony (VREF = 0, blokada BL-1/BL-2).
- Zasilanie: z płytki (0,8–3,3 V na J4.8) albo z programatora (ok. 3,0 V) po zaznaczeniu opcji, gdy na J4.8 nie ma napięcia. Program nie włącza zasilania przy obecnym napięciu zewnętrznym.
- Operacje: Skanuj (adresy 0x50–0x57), Odczytaj, Zapisz, Weryfikuj, Kasuj (wypełnienie 0xFF). WP jest wymuszany w stan niski na czas zapisu.

### 5.6 Mikrokontrolery przez UART (bootloadery)

UART łączy się przewodami do listwy 2,54 mm (J1 — 6-pin, J2 — 10-pin; podłączenie *Custom*): TXD programatora do wejścia RX targetu, RXD programatora do wyjścia TX targetu, VREF i GND. Na złączu 10-pin pin 10 (reset) i pin 7 (AUX) wykonują sekwencję wejścia do bootloadera i reset po zapisie — opcja „Sekwencja wejścia i reset po zapisie”. Na złączu 6-pin bootloader uruchamia się ręcznie.

Transport: sprzętowy na płytce z R59 (do 3 Mbit/s), programowy na płytce bez R59 (do 115 200 bit/s). Program wybiera transport z wariantu płytki.

| Profil | Ramka, prędkość | Linie 10-pin | Uwagi |
|---|---|---|---|
| STM32 (bootloader UART) | 8E1, domyślnie 115 200 | AUX → BOOT0, pin 10 → NRST | USART1 PA9/PA10; kasowanie całości przed zapisem |
| ESP32 (bootloader ROM, esptool) | 8N1, 115 200 (ROM) | AUX → GPIO0 (GPIO9 w C3), pin 10 → EN | esptool z menedżera narzędzi przez most RFC 2217; adres zapisu w polu „Adres” |
| AVR (UPDI) | 8E2, 115 200 | nieużywane | TXD przez rezystor 1 kΩ do UPDI, RXD wprost do UPDI; zapis kasuje flash, EEPROM (bez EESAVE) i blokady |
| MSP430 FRAM (BSL UART) | 8E1, 9600 | AUX → TEST, pin 10 → RST/NMI | brak odczytu; weryfikacja wysyła hasło z wektorów pliku — **inny plik niż zawartość układu powoduje skasowanie FRAM** |

### 5.7 Terminal UART i most RFC 2217

- **Programator → Terminal UART (diagnostyka):** podgląd i wysyłanie danych, test pętli zwrotnej (zworka TXD ↔ RXD).
- **Programator → Most RFC 2217:** udostępnia UART programatora programom zewnętrznym pod adresem `rfc2217://127.0.0.1:2217` (tylko lokalnie). Sygnał RTS programu zewnętrznego steruje resetem (pin 10), DTR — linią AUX = 0, jak w obwodzie automatycznego resetu ESP. Przykład: `esptool --port rfc2217://127.0.0.1:2217 flash-id`, `idf.py -p rfc2217://127.0.0.1:2217 monitor`. Zamknięcie okna zatrzymuje most; w trakcie mostu inne operacje programatora są zablokowane.

## 6. Presety

- Preset (`*.uniprog.toml`) zapisuje profil, rodzinę, złącze, pliki (ścieżki względem presetu), opcje operacji i sekwencję operacji `[[sequence]]`. Menu Plik: Nowy, Otwórz, Zapisz, Zapisz jako, Ostatnie.
- Sekwencję wykonuje tryb seryjny (rozdz. 7), także dla pojedynczej płytki; błąd przerywa sekwencję dla danej płytki.
- Skróty: Ctrl+O — otwórz preset, Ctrl+S — zapisz preset, Esc — przerwij operację.

## 7. Tryb seryjny

Programator → Tryb seryjny programuje kolejne płytki tą samą sekwencją: podłączenie płytki (pojawienie się VREF na 0,5 s) uruchamia sekwencję, wynik OK/BŁĄD jest wyświetlany dużym polem, odłączenie płytki przygotowuje kolejną. Liczniki i historia płytek pozostają do zamknięcia okna; potwierdzenie operacji niszczących — raz, przy starcie.

## 8. Menedżer narzędzi

Narzędzia → Menedżer narzędzi: wykrycie zainstalowanych narzędzi (ścieżka, wersja), instalacja i aktualizacja z wydań GitHub z kontrolą SHA-256, wskazanie własnej instalacji. openFPGALoader i flashrom pochodzą z buildów Uniprog (kabel `uniprog`, programator `ft2232_spi:type=uniprog`); OpenOCD i esptool — z wydań producentów.

## 9. Diagnostyka i rozwiązywanie problemów

| Objaw | Przyczyna i działanie |
|---|---|
| programator niewidoczny | kabel USB; Programator → Odśwież listę; okno *Sterownik USB* |
| „brak sterownika WinUSB” | instalacja z okna *Sterownik USB* (UAC) albo Zadig |
| urządzenie 0403:6014 zamiast Uniprog | EEPROM bez konfiguracji — Programator → EEPROM programatora → zapis konfiguracji |
| przyciski nieaktywne, „Brak napięcia VREF” | płytka targetu niezasilona, kabel Tag-Connect niedociśnięty |
| „Układ zablokowany” | zabezpieczenie odczytu w targecie; dla STM32 zdjęcie RDP (kasuje flash) |
| bootloader UART „nie odpowiada” | BOOT0/GPIO0/TEST i reset, zamienione TX/RX, prędkość, VREF |
| UPDI „brak echa” | rezystor 1 kΩ w linii TXD i połączenie RXD z pinem UPDI |
| utrata połączenia w trakcie operacji | kabel USB; po ponownym podłączeniu program odtwarza stan |

**Pomoc → Zapisz raport diagnostyczny** tworzy plik tekstowy z wersjami programu i narzędzi, stanem USB i sterownika, liniami sterującymi, EEPROM, wynikami testu płytki i końcówką logu — podstawa zgłoszenia problemu.

## 10. Stan sprawdzenia funkcji na sprzęcie

Stan dla wydania v1.0.0 (protokół: [testy-sprzetowe.md](testy-sprzetowe.md), instrukcje testów: [instrukcje-testow.md](instrukcje-testow.md)).

| Funkcja | Test | Stan |
|---|---|---|
| enumeracja, sterownik WinUSB, odczyt EEPROM | TS-01, TS-02 | sprawdzone (UP000001) |
| test płytki, translatory, detekcja napięć | TS-03 | sprawdzone (UP000001) |
| wariant płytki (R59), UART sprzętowy | TS-13, TS-15 | sprawdzone przy VREF 3,3 V |
| zapis EEPROM z programu | H1 | niesprawdzone na sprzęcie |
| instalacja WinUSB z programu | H2 | niesprawdzone na sprzęcie |
| stan domyślny, blokady | TS-04, TS-09 | niesprawdzone na sprzęcie |
| ARM SWD (OpenOCD) | TS-05 | częściowo: identyfikacja układu zablokowanego (nRF52); STM32 — niesprawdzone |
| option bytes STM32, zdjęcie RDP | TS-05 | niesprawdzone na sprzęcie |
| FPGA (openFPGALoader), kabel `uniprog` | TS-06 | niesprawdzone na sprzęcie |
| SPI NOR (wbudowany, flashrom), iCE40 SRAM | TS-07 | niesprawdzone na sprzęcie |
| I2C EEPROM 24Cxx | TS-08 | niesprawdzone na sprzęcie |
| dwa programatory jednocześnie | TS-10 | niesprawdzone na sprzęcie |
| UART programowy | TS-14 | niesprawdzone na sprzęcie |
| bootloader STM32 przez UART | TS-16 | niesprawdzone na sprzęcie |
| ESP32 przez esptool i most RFC 2217 | TS-17 | niesprawdzone na sprzęcie |
| AVR UPDI | TS-18 | niesprawdzone na sprzęcie |
| MSP430 FRAM BSL | TS-19 | niesprawdzone na sprzęcie |
| tryb seryjny | – | niesprawdzone na sprzęcie |
