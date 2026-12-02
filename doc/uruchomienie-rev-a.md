# Uruchomienie płytki rev. A

Procedura pierwszego uruchomienia zmontowanej płytki: kroki U1–U3 wykonywane bez programu konfiguracyjnego (zasilanie, EEPROM FT232H, sterownik USB), następnie test płytki w programie (specyfikacja, rozdz. 18 pkt 3–7) i testy sprzętowe programu ([testy.md](app/testy.md), rozdz. 3). Wyniki zapisuje się w kolumnie „Wynik” (wydruk lub kopia pliku) i w protokole [testy-sprzetowe.md](app/testy-sprzetowe.md).

Stan wyjściowy: płytka zmontowana, kable Tag-Connect i kabel I2C odłączone, pusty EEPROM U4. Po podłączeniu do USB urządzenie zgłasza się jako 0403:6014, a sterownik FTDI VCP tworzy port COM — zachowanie oczekiwane dla pustej pamięci (rozdz. 6).

---

## U1. Zasilanie

Pomiary multimetrem względem `GND`: pin 5 J1, pin 4 J4 lub pole masy kondensatora przy punkcie pomiaru. Obudowa J3 nie jest punktem odniesienia — ekran USB łączy się z `GND` przez R6 1 MΩ ‖ C3 4.7 nF (rozdz. 4.2), co z rezystancją wejściową multimetru (10 MΩ) zaniża odczyt o ok. 9 %. Bez kabli do targetu.

| Punkt | Miejsce pomiaru | Oczekiwane | Wynik |
|---|---|---|---|
| `5V_USB` | C1 / C2 (przy U2) | 4,75–5,25 V | 4,962 V |
| `3V3` | C4 / C5 (wyjście U2) | 3,20–3,40 V | 3,304 V |
| `3V3_FT` | C8 / C9 (FT232H VCCD, pin 39) | 3,20–3,40 V | 3,302 V |
| VCCA FT232H | pin 37 (kondensator przy pinie) | ok. 1,8 V | w normie |
| VCORE FT232H | pin 38 (kondensator przy pinie) | ok. 1,8 V | 1,807 V |
| `VREF` | C27 | 0 V (bez targetu) | w normie |
| `I2C_VCC` | J4.8 | 0 V (`I2C_PWR_EN` = 0 przez R25) | w normie |
| Pobór z USB | miernik USB lub zasilacz z ograniczeniem | ok. 50–100 mA (FT232H w trybie High-Speed); > 150 mA — przerwać i sprawdzić zwarcia | pominięty (brak miernika); rezystancje bez zasilania: `3V3`–GND 80 kΩ, `3V3_FT`–GND 53 kΩ, `3V3`–`3V3_FT` 92 kΩ |
| LED | – | PWR (D6) świeci; TARGET (D7) i I2C PWR (D5) zgaszone; ACT (D1) przy pustym EEPROM nieokreślona | w normie |
| Temperatura | dotyk / termometr | żaden układ nie nagrzewa się wyczuwalnie po 1 min | w normie |

## U2. EEPROM FT232H (FT_PROG)

1. FT_PROG → *Scan and Parse*: urządzenie FT232H, VID 0403, PID 6014.
2. *File → Save as Template* — kopia obrazu przed zmianą (plik `.xml`, przechowywany lokalnie).
3. Ustawienia (specyfikacja, rozdz. 6):

| Gałąź FT_PROG | Pole | Wartość | ✓ |
|---|---|---|---|
| USB Device Descriptors | Vendor ID / Product ID | `1209` / `0001` (opcja *Custom*) | |
| USB Config Descriptor | Bus Powered, Max Bus Power | tak, 500 mA | |
| USB Config Descriptor | Remote Wakeup | wyłączone | |
| USB String Descriptors | Manufacturer | `Uniprog` | |
| USB String Descriptors | Product Description | `Uniprog` | |
| USB String Descriptors | Serial Number Enabled / Serial Number | tak / `UP000001` (kolejne płytki: `UP000002`…) | |
| Hardware Specific → Port A → Hardware | typ portu | RS232 UART | |
| Hardware Specific → Port A → Driver | sterownik | D2XX Direct | |
| Hardware Specific | Suspend on ACBus7 Low | wyłączone | |
| Hardware Specific | Pull-down IO Pins in USB Suspend | wyłączone | |
| Hardware Specific → IO Controls | C0–C6, C8, C9 | Tristate-PU | |

4. *Program* (ikona błyskawicy), następnie odłączenie i ponowne podłączenie płytki.

   Zamiennie, bez FT_PROG: zapis obrazu wzorcowego (`ft_eeprom.build_image`, identyczny z obrazem FT_PROG, specyfikacja rozdz. 6) słowami przez bibliotekę D2XX sterownika FTDI (`FT_WriteEE`), weryfikacja odczytem (`FT_ReadEE`) i ponowna enumeracja (`FT_CyclePort`). Wymaga urządzenia 0403:6014 ze sterownikiem FTDI.
5. Oczekiwane: Menedżer urządzeń pokazuje „Uniprog” bez sterownika (Inne urządzenia), port COM znika; FT_PROG nie widzi już urządzenia (ADR 0014).
6. Po ponownym podłączeniu: pomiar `3V3_FT` i VCORE jak w U1 (wartości zależą od zawartości EEPROM, specyfikacja rozdz. 6).

| Sprawdzenie | Oczekiwane | Wynik |
|---|---|---|
| Identyfikator sprzętu (Menedżer urządzeń → Właściwości → Szczegóły) | `USB\VID_1209&PID_0001` | `USB\VID_1209&PID_0001\UP000001` |
| `3V3_FT` po zapisie i ponownym podłączeniu | 3,20–3,40 V | 3,24 V (zapis FT_PROG) |
| VCORE po zapisie i ponownym podłączeniu | 1,62–1,98 V | 1,799 V / 1,800 V (zapis FT_PROG) |
| Opis urządzenia | `Uniprog` | `Uniprog` (bez sterownika) |

## U3. Sterownik WinUSB (Zadig)

1. Zadig → *Options → List All Devices*, wybór „Uniprog” — sprawdzić USB ID `1209 0001`.
2. Sterownik docelowy: **WinUSB**, *Install Driver* (wymaga uprawnień administratora).
3. Oczekiwane: Menedżer urządzeń → *Universal Serial Bus devices* → „Uniprog”.

Instalacja dotyczy wyłącznie pary 1209:0001; inne urządzenia FTDI zachowują swoje sterowniki (ADR 0011, 0014).

| Sprawdzenie | Oczekiwane | Wynik |
|---|---|---|
| Program konfiguracyjny, pasek urządzenia | `Uniprog UP000001: gotowy`, `VREF ○ brak`, `I2C VCC ○ brak` | zgodne |
| Programator → EEPROM programatora | wszystkie pola zgodne ze wzorcem | zgodne, suma kontrolna poprawna |

## U4. Test płytki w programie

Programator → *Test płytki*: kroki z rozdziału 18 pkt 3–6 specyfikacji z oczekiwanymi wartościami; program ustawia linie sterujące, odczytuje komparatory i zapisuje wyniki pomiarów do logu i pliku raportu. Potrzebne: multimetr, zasilacz laboratoryjny z ograniczeniem prądu (0–5,5 V, ≤ 20 mA) do VREF (J1.1 / J2.1) i J4.8; do kroku C33Z (Hi-Z przy DIR = L) rezystor 10 kΩ.

| Sprawdzenie | Oczekiwane | Wynik |
|---|---|---|
| Kroki A1–D0 | wszystkie w zakresie | zgodne (UP000001) |
| Krok C33Z (Hi-Z przy DIR = L, 10 kΩ do GND) | J1.2, J1.3 ≤ 0,1 V | pominięty — do wykonania |

## U5. Raport

Pomoc → *Zapisz raport diagnostyczny*: wersje programu i narzędzi, lista urządzeń i sterowników, odczyt EEPROM z porównaniem ze wzorcem, stan linii, wyniki testu płytki, końcówka logu — jeden plik tekstowy dołączany do zgłoszeń i protokołu.

## Problemy

| Objaw | Możliwa przyczyna | Działanie |
|---|---|---|
| `3V3_FT` ≈ 3,6 V i VCORE ≈ 2,0 V po zapisie EEPROM, przy pustej pamięci poprawne | obraz EEPROM bez bajtów 0x5C, 0x5D, 0x8A zapisywanych przez FT_PROG (specyfikacja rozdz. 6) | odłączyć płytkę; zapis obrazu wzorcowego lub FT_PROG, ponowne podłączenie i pomiar |
| brak enumeracji, `3V3_FT` ≈ 0 V | VREGIN / VCCD, zwarcie na `3V3_FT` | pomiar rezystancji `3V3_FT`–GND bez zasilania |
| brak enumeracji, napięcia poprawne | kwarc Y1 / C20, C21, para USB, RESET# (R14) | oscyloskop na XCSO (12 MHz) |
| enumeracja „Unknown device” (błąd deskryptora) | niestabilny zegar, przerwy na D+/D− | kontrola lutowania U1, U3, J3 |
| po FT_PROG nadal 0403:6014 | zapis nieudany lub EEPROM U4 niewidoczny | FT_PROG *Read and Parse*, kontrola U4 i R7, R17 |
| program: „błąd sterownika” | brak WinUSB dla 1209:0001 | U3 |
| konfiguracja EEPROM błędna po FT_PROG | pomyłka w polach | zapis EEPROM przez pyftdi przy WinUSB (funkcja zapisu w programie: etap M5, [plan](app/plan.md)); FT_PROG nie obsługuje VID 0x1209 |
