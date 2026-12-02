# 0015. UART: rezystor R59 na płytce i transport programowy na MPSSE

**Stan:** przyjęta · **Data:** 2026-12-02
**Dotyczy:** pcb, app, doc

## Kontekst

- Specyfikacja (rozdz. 1) wyłącza UART z zakresu. Część układów programuje się wyłącznie albo najwygodniej przez UART: bootloader ROM ESP32 i ESP8266, AVR UPDI (jednoprzewodowy UART półdupleks), MSP430 BSL, bootloader systemowy STM32 i STM8 (AN3155), NXP LPC ISP, Renesas RL78 (TOOL0). Dla MSP430 i AVR UPDI jest to jedyna droga dostępna dla Uniprog — JTAG/SBW MSP430 i PDI nie mają obsługi w narzędziach dla FTDI.
- FT232H w trybie UART ma piny ustalone w krzemie: TXD = ADBUS0, RXD = ADBUS1, RTS# = ADBUS2, CTS# = ADBUS3, DTR# = ADBUS4, DSR# = ADBUS5, DCD# = ADBUS6, RI# = ADBUS7. Tryb (UART albo MPSSE) obowiązuje dla całego kanału; pyftdi przełącza go na otwartym uchwycie (`set_bitmode`), bez ponownej enumeracji.
- Okablowanie rev A w trybie UART:
  - TXD (`MP_TCK`) → U6 (kierunek na stałe do targetu) → `TGT_CLK` — nadawanie działa,
  - RXD (`MP_TDI`) nie ma toru od targetu: U9 ma kierunek na stałe do targetu, U12 jest utrzymywany w kierunku do targetu przez R19 (ADBUS5 jest w trybie UART wejściem DSR#),
  - tor od targetu (`TGT_TDO` → U8 → `TDO_A` → mux ch2 → R9) kończy się na ADBUS2 — w trybie UART wyjściu RTS# (ADR 0002),
  - linie sterujące (`MODE_SWD`, DIR, `RST10_DIR`, `AUX_DIR`) są w trybie UART niedostępne; programowo sterowalne są wyłącznie ACBUS5, 6, 8, 9 (CBUS bitbang), z czego ACBUS8 i ACBUS9 są niepodłączone.
- W trybie MPSSE wszystkie linie ADBUS i ACBUS są sterowalne; UART da się realizować programowo (nadawanie przez silnik MPSSE, odbiór przez próbkowanie).
- Sterownik WinUSB (ADR 0011, 0014) nie tworzy portu COM, a sterownik FTDI VCP nie obsługuje VID 0x1209. Dostęp do UART — sprzętowego i programowego — jest możliwy wyłącznie przez program konfiguracyjny.
- Część narzędzi przyjmuje wyłącznie nazwę portu COM (Arduino IDE, terminale typu PuTTY, STM32CubeProgrammer w trybie UART, BSL Scripter TI). Port COM w Windows jest obiektem sterownika jądra — program w przestrzeni użytkownika nie może go utworzyć bez sterownika wirtualnego portu.
- Wymagania wobec zmiany: brak utraty istniejących funkcji (SWD, JTAG, SPI, I2C, stan domyślny), minimalna ingerencja w płytkę rev A, integracja z narzędziami zewnętrznymi bez zmian w ich kodzie (zasada samowystarczalności projektu).

## Rozważane warianty

1. **Bez UART** (stan obecny) — brak dostępu do układów z bootloaderem UART, MSP430 i AVR UPDI.
2. **UART programowy na MPSSE** — nadawanie przez silnik MPSSE lub zapisy GPIO z opóźnieniami MPSSE, odbiór przez ciągłe próbkowanie `MP_TDO`. Bez zmian w płytce, pełna kontrola resetu i AUX w trakcie transmisji. Prędkość ograniczona próbkowaniem przez USB (szacunkowo do 115 200 bit/s, wartość do pomiaru), obciążenie hosta.
3. **Rezystor R59 4,7 kΩ między `TDO_A` a `MP_TDI`** — odbiór RXD w trybie UART sprzętowym (tor `TGT_TDO` → U8 → `TDO_A` → R59 → ADBUS1). Na rev A dolutowany, w kolejnej rewizji footprint 0603. Prędkość 1–2 Mbit/s (stała RC ok. 70 ns). Reset i AUX niedostępne w trybie UART bez przejścia do MPSSE.
4. **Wariant 3 oraz połączenia ACBUS8 → `RST10_DIR` i ACBUS9 → `AUX_DIR`**, funkcje C8/C9 w EEPROM „I/O Mode” — reset i wymuszenie AUX = 0 w trybie UART; AUX = 1 (BOOT0 STM32, TEST MSP430) pozostaje niedostępne. Wymaga potwierdzenia zachowania ACBUS8/9 w trybie MPSSE `[DS]`.
5. **Pełny UART w nowej rewizji** — osobny translator RX na ADBUS1, linie RTS/CTS, sterowanie kierunkiem z linii aktywnych w trybie UART. Największe możliwości, zmiana schematu i nowa produkcja.
6. **Wirtualny port COM przez com0com** (uzupełnienie wariantów 2–4) — sterownik com0com (GPL-2, osobny program) tworzy parę połączonych portów (np. COM10 ↔ CNCB0); program konfiguracyjny otwiera jeden koniec i przekazuje dane do UART Uniprog, narzędzie użytkownika korzysta z drugiego jako ze zwykłego portu COM.
7. **Własny sterownik wirtualnego portu COM** — wymaga podpisu przez Microsoft (certyfikat EV, rejestracja w programie dla dostawców sprzętu); sprzeczne z zasadą samowystarczalności i ADR 0008.
8. **Sterownik FTDI VCP dla pary 1209:0001** — modyfikacja INF unieważnia podpis pakietu, a powrót do 0403:6014 odbiera WinUSB narzędziom programującym (ADR 0014).

## Decyzja

Wariant 3 razem z wariantem 2 (rozwiązanie mieszane), uzupełniony opcjonalnie wariantem 6 (wirtualny port COM). Wariant 4 odłożony do potwierdzenia potrzeby automatycznego resetu bez przełączania trybów i rozstrzygnięcia `[DS]`. Warianty 7 i 8 odrzucone.

### Sprzęt

- **R59**, 4,7 kΩ, 0603, między netami `TDO_A` i `MP_TDI`. Rev A: dolutowany po zakończeniu testów płytki w konfiguracji oryginalnej (specyfikacja, rozdz. 18). Kolejna rewizja: footprint na PCB, element montowany.
- Brak innych zmian. Wpływ R59 na tryby:

| Tryb | Wpływ R59 |
|---|---|
| UART (sprzętowy) | jedyne źródło sygnału RXD: U9 i U12 mają stronę A jako wejście, mux ch3 łączy `MP_TDI` z niesterowanym `P3_A`, R10 prowadzi do niewybranego wejścia muxa |
| JTAG / SPI | ADBUS1 jest wyjściem FT232H; obciążenie ≤ 0,7 mA; U8 (±50 mA) utrzymuje poziom `TDO_A` — odczyt TDO bez zmian |
| SWD | jak wyżej (ADBUS1 jest wyjściem SWDIO) |
| I2C | VREF = 0 → U8 w Hi-Z, `TDO_A` nieobciążony |
| VREF = 0 | TDI przenika na `TDO_A`; bez znaczenia — operacje SWD/JTAG/SPI wymagają VREF (BL-1); wykorzystane do wykrywania R59 (ADR 0016) |
| UART — echo RX | sygnał RX (`MP_TDI`) przechodzi przez mux ch3 i U12 (DIR z R19) na J1.3 (`TGT_P3`) oraz przez U9 na J2.8 (`TGT_TDI`); przy podłączeniu Custom piny wolne (ADR 0016), pomiar w regresji |

### Przypisanie linii

Wspólne dla obu transportów, tak aby jeden kabel lub przejściówka służyła obu:

| Sygnał | Net | TC2030 (J1) | TC2050 (J2) |
|---|---|---|---|
| TX (programator → płytka) | `TGT_CLK` | 6 | 4 |
| RX (płytka → programator) | `TGT_TDO` | 4 | 6 |
| RESET (open-drain) | `TGT_RST` | – | 10 |
| AUX (BOOT0 / GPIO0 / TEST / ISP) | `TGT_AUX` | – | 7 |
| linia półdupleks (UPDI, TOOL0) | przejściówka: TX → 4,7 kΩ → linia ← RX | 6 + 4 | 4 + 6 |
| VREF / GND | `VREF_IN` / `GND` | 1 / 5 | 1 / 3, 5, 9 |

Transport programowy nadaje na `MP_TCK` (zapisy GPIO z opóźnieniami MPSSE) — do weryfikacji na płytce; ścieżka zastępcza: TX na `MP_TDI` (TC2050 pin 8).

### Program

- **Moduł UART z dwoma transportami:** sprzętowy (FT232H w trybie UART, pyftdi: `set_baudrate`, odczyt i zapis danych) i programowy (MPSSE / bitbang). Wybór automatyczny: sprzętowy, gdy test pętli zwrotnej potwierdzi obecność R59; w przeciwnym razie programowy.
- **Sekwencje wejścia** (reset, BOOT0, GPIO0, TEST/RST dla MSP430 BSL) w trybie MPSSE, następnie przełączenie na tryb UART na tym samym uchwycie — po spróbkowaniu linii startowych przez target.
- **Most RFC 2217** (pyserial, BSD-3), nasłuch wyłącznie na `127.0.0.1`: zmiana prędkości z protokołu, RTS → reset (pin 10), DTR → AUX = 0 (konwencja automatycznego resetu esptool) przez krótkie przejście do MPSSE. Narzędzia: esptool (`--port rfc2217://localhost:<port>`), avrdude (`net:`), inne oparte na pyserial.
- **Wbudowane sterowniki**, w kolejności: bootloader ESP przez most RFC 2217 i esptool, AVR UPDI, MSP430 BSL, bootloader STM32 (AN3155), terminal.
- **Blokady:** praca z UART wymaga VREF (jak BL-1); w trybie UART sprzętowym program nie wystawia DTR# (ADBUS4 = `DIO_DIR`), aby nie zmieniać kierunku U7.
- **Profile:** interfejs `uart`, złącza TC2030 i TC2050 (oraz przejściówka na listwę 2,54 mm), silniki `uart-builtin` i `esptool`.

### Wirtualny port COM (opcja)

```
narzędzie użytkownika ── COMn ══ [com0com: para portów, sterownik jądra] ══ CNCBn ── program Uniprog ── UART Uniprog ── płytka
```

- **Sterownik:** com0com instalowany przez użytkownika lub przez menedżer narzędzi (ADR 0008) jako osobny program; program konfiguracyjny nie łączy się z jego kodem (GPL-2, zgodnie z ADR 0007). Nazwa portu po stronie użytkownika ustawiana w programie (np. `COM10`).
- **Dane:** program przepisuje bajty między końcem `CNCBn` (pyserial) a transportem UART (sprzętowym lub programowym).
- **Linie modemowe:** com0com przenosi DTR i RTS strony użytkownika na linie wejściowe drugiej strony (DTR → DSR/DCD, RTS → CTS); program odczytuje je i wykonuje reset (pin 10) oraz AUX = 0 / AUX = 1 według profilu — automatyczny reset jak w esptool i Arduino.
- **Prędkość i format ramki:** program musi poznać ustawienia nadane przez narzędzie po stronie `COMn`. com0com udostępnia przekazywanie zmian ustawień portu drugiej stronie (wykorzystywane przez hub4com); mechanizm i jego obsługa z poziomu pyserial do weryfikacji. Ścieżka zastępcza: prędkość ustawiana w programie (profil, preset).
- Port działa wyłącznie przy uruchomionym programie konfiguracyjnym; zamknięcie programu zamyka most i przywraca stan domyślny programatora.

## Konsekwencje

- Dostęp do ESP32/ESP8266 bez JTAG, AVR UPDI, MSP430 (BSL), bootloaderów STM32, STM8, LPC i RL78 oraz terminal — bez utraty istniejących funkcji i bez zmian w narzędziach zewnętrznych.
- Ograniczenia: bez wariantu 6 brak portu COM w systemie (UART wyłącznie przez program i most RFC 2217), brak sprzętowego RTS/CTS, automatyczny reset wymaga krótkiego przejścia do MPSSE (milisekundy) albo wariantu 4. Pin 4 TC2030 jest na płytkach STM32 linią SWO (PB3) — UART wymaga wyprowadzenia na te piny lub przejściówki.
- Wirtualny port COM (wariant 6) — wymagania i skutki:
  - instalacja sterownika com0com wymaga uprawnień administratora (jednorazowo),
  - starsze wydanie com0com (2.2.2.0) jest podpisane; nowsze wydania bez podpisu instalują się tylko przy wyłączonym wymuszaniu podpisów sterowników (tryb testowy Windows `bcdedit /set testsigning on` — wymaga wyłączonego Secure Boot, na pulpicie pojawia się znak wodny trybu testowego). Użycie niepodpisanego sterownika jest dopuszczalne; dokumentacja użytkownika opisuje wymagania i skutki, a menedżer narzędzi domyślnie wybiera wydanie podpisane,
  - port istnieje w systemie także bez programu, ale bez programu nie przenosi danych,
  - opóźnienie toru narzędzie → com0com → program → USB rzędu milisekund; narzędzia z krótkimi limitami czasu odpowiedzi (sekwencje synchronizacji bootloaderów) wymagają sprawdzenia.
- W trybie UART sprzętowym ADBUS2 (RTS#) pozostaje wyjściem połączonym przez R9 z `TDO_A`: przy zmianach stanu RX płyną impulsy prądu ≤ 10 mA (przypadek opisany w ADR 0002); program utrzymuje RTS# w stanie spoczynkowym, poziom RX utrzymuje wyjście U8.
- Zmiany dokumentacji po przyjęciu:
  - specyfikacja: rozdz. 1 (zakres), 2 (kolumna UART w pinoutach), 5.4, 12, 13 (R59, nety), 14 (tryb UART), 15 (BOM), 16, 17 (konfiguracja), 18 (testy), 20,
  - `doc/app/`: `sprzet.md`, `narzedzia.md`, `wymagania.md` (nowe WF), `testy.md` (nowe TS), `plan.md` (v1.x),
  - ADR 0010: pyserial w tabeli zależności; ADR 0008: com0com w menedżerze narzędzi (opcjonalnie); ADR 0002: tryb UART pozostaje stanem spoczynkowym i staje się też trybem pracy.
- Weryfikacja na płytce:
  1. przed modyfikacją — TS-01…TS-12 w konfiguracji oryginalnej,
  2. po dolutowaniu R59 — powtórzenie TS-03…TS-09 (regresja SWD, JTAG, SPI, I2C, stanu domyślnego),
  3. pętla zwrotna: zworka pin 6 ↔ pin 4 TC2030 przy VREF z zasilacza 1,8 / 3,3 / 5,0 V, prędkości 9600 bit/s … 3 Mbit/s, oba transporty, pomiar maksymalnej prędkości transportu programowego,
  4. targety: ESP32 (esptool przez RFC 2217), AVR UPDI, MSP430 BSL.
- Ryzyka:

| Ryzyko | Działanie |
|---|---|
| niestabilny odbiór transportu programowego | ograniczenie prędkości do zmierzonej; R59 jako droga docelowa |
| zachowanie ACBUS8/9 w trybie MPSSE (wariant 4) | rozstrzygnięcie w datasheecie przed decyzją o wariancie 4 |
| czas przełączania UART ↔ MPSSE przy automatycznym resecie esptool | pomiar; ewentualnie wariant 4 |
| brak przekazywania prędkości przez com0com do programu | prędkość z profilu lub presetu; narzędzia z RFC 2217 bez com0com |
| podpis sterownika com0com na Windows 11 z Secure Boot | wydanie podpisane; w przeciwnym razie tryb testowy (opisany w dokumentacji użytkownika) |

- Wykonanie na rev. A: płytka UP000001 — R59 4,7 kΩ dolutowany 2026-12-02 nad U5, między pinem 5 (2B1, `TDO_A`) a pinem 11 (3B1, `MP_TDI`). Przed modyfikacją wykonano U1–U4, TS-01…TS-03 i TS-05 w zakresie połączenia SWD ([testy-sprzetowe.md](../app/testy-sprzetowe.md)); pozostałe testy etapu 1 przechodzą do regresji po R59 (etap 2), której wyniki dotyczą konfiguracji z R59.
- Etapy (v1.x, po wydaniu v1): 1) testy rev A bez zmian, 2) R59 i regresja, 3) moduł UART — transport sprzętowy, pętla zwrotna, terminal, 4) most RFC 2217 i ESP, 5) UPDI, MSP430 BSL, bootloader STM32, 6) transport programowy jako ścieżka bez R59, 7) opcjonalnie wirtualny port COM przez com0com — po teście instalacji sterownika na Windows 11 i sprawdzeniu przekazywania prędkości.
