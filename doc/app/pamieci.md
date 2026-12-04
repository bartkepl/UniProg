# Wbudowane sterowniki pamięci

Sterowniki I2C EEPROM i SPI NOR działające bezpośrednio przez MPSSE (pyftdi). Implementacja: `memories/`, na protokołach `I2cBus` / `SpiBus` (architektura.md, rozdz. 4), testowana na modelach z `hw/sim.py`.

---

## 1. I2C EEPROM 24Cxx (`memories/i2c_eeprom.py`)

### 1.1 Typy

| Typ | Rozmiar | Strona | Adres | Bity bloku w adresie urządzenia |
|---|---|---|---|---|
| 24C01 | 128 B | 8 B | 1 B | – |
| 24C02 | 256 B | 8 B | 1 B | – |
| 24C04 | 512 B | 16 B | 1 B | A8 |
| 24C08 | 1 KiB | 16 B | 1 B | A8–A9 |
| 24C16 | 2 KiB | 16 B | 1 B | A8–A10 |
| 24C32 | 4 KiB | 32 B | 2 B | – |
| 24C64 | 8 KiB | 32 B | 2 B | – |
| 24C128 | 16 KiB | 64 B | 2 B | – |
| 24C256 | 32 KiB | 64 B | 2 B | – |
| 24C512 | 64 KiB | 128 B | 2 B | – |
| 24CM01 | 128 KiB | 256 B | 2 B | A16 |

Typ wybiera użytkownik (nie da się go wykryć jednoznacznie). Adres bazowy domyślnie 0x50 (A0–A2 = 0 przez R1–R3); dla pamięci w układzie konfigurowalny 0x50–0x57.

### 1.2 Operacje

| Operacja | Algorytm |
|---|---|
| skan | `probe()` adresów 0x08–0x77; wynik: lista adresów z ACK |
| odczyt | zapis adresu, odczyt sekwencyjny w blokach ≤ 256 B (granice bloków A8–A10/A16) |
| zapis | dzielenie danych na fragmenty nieprzekraczające granicy strony; po każdym fragmencie polling ACK (`probe()` co 0.5 ms, limit 20 ms) |
| weryfikacja | odczyt i porównanie; `VerifyError` z adresem pierwszej różnicy i liczbą różnic |
| kasowanie | zapis 0xFF na całym obszarze |

Częstotliwość: 100 kHz (domyślnie), 400 kHz (opcja); 1 MHz tylko po weryfikacji na sprzęcie. Zapis tylko z `I2C_WP_LO = 1` (BL-7).

## 2. SPI NOR (`memories/spi_nor.py`, `memories/sfdp.py`)

### 2.1 Identyfikacja

1. `0x9F` RDID → producent, typ, pojemność (3 B),
2. `0x5A` SFDP: nagłówek `SFDP`, tablica podstawowa (BFPT) → gęstość, rozmiary kasowania i opkody, obsługa adresu 4-bajtowego,
3. przy braku SFDP: pojemność z trzeciego bajtu JEDEC (2^n), kasowanie 4 KiB (0x20) i 64 KiB (0xD8),
4. RDID = `FF FF FF` lub `00 00 00` → błąd „brak odpowiedzi pamięci (sprawdź VREF, CS#, zasilanie)”.

### 2.2 Operacje

| Operacja | Komendy |
|---|---|
| odczyt | `0x03` (≤ 16 MiB) lub `0x13` (adres 4 B); bloki 64 KiB na transakcję |
| zapis | `0x06` WREN, `0x02` PP (strona 256 B, bez przekraczania granicy strony), polling `0x05` RDSR bit WIP |
| kasowanie sektora / bloku | `0x06`, `0x20` (4 KiB) / `0xD8` (64 KiB) lub opkody z SFDP; polling WIP |
| kasowanie całości | `0x06`, `0xC7`; polling WIP z limitem z SFDP lub 200 s |
| zdjęcie ochrony | odczyt SR1; jeśli bity BP ≠ 0: `0x06`, `0x01` z BP = 0; ponowny odczyt i porównanie |
| adres 4-bajtowy | dla > 16 MiB: komendy 4-bajtowe z SFDP (`0x13`, `0x12`, `0x21`, `0xDC`) lub `0xB7`/`0xE9` |
| weryfikacja | odczyt i porównanie (jak I2C) |

Zapis pliku: kasowanie bloków obejmujących obszar pliku (największe wyrównane typy kasowania z SFDP), zapis stronami z pominięciem stron 0xFF, weryfikacja (opcja). Zapis i kasowanie przy włączonych bitach BP kończą się komunikatem z zaleceniem „Zdejmij ochronę”. Opcja „szybki zapis” (kasowanie tylko obszarów różniących się od pliku) — v1.x.

Plik HEX jest zapisywany od adresu z pliku; plik BIN od adresu 0.

Częstotliwość SCK z presetu, domyślnie 6 MHz; maksymalna zależna od pomiaru na sprzęcie (otwarty punkt 2 specyfikacji).

### 2.3 Ładowanie SRAM iCE40 (WF-43, `core/memory_ops.py`)

Profil `ice40-spi`, złącze TC2050, operacja *Ładuj SRAM* (plik `.bin` bitstreamu). Układ pracuje jako SPI slave (konfiguracja bez pamięci flash, sekwencja zgodna z Lattice FPGA-TN-02001 i iceprog `-S`):

1. tryb SPI z `RST10_DIR = 1` — CRESET_B (pin 10) w stanie niskim,
2. CS# (SS_B) w stanie niskim (ramka otwarta jednym bajtem 0x00), 1 ms,
3. zwolnienie CRESET_B przy niskim SS_B — wybór trybu slave; 2 ms na skasowanie pamięci konfiguracji (wymagane ≥ 1200 µs),
4. bitstream w tej samej ramce CS#, bloki po 4 KiB z postępem i możliwością przerwania,
5. 13 bajtów 0x00 (104 takty, wymagane ≥ 49) i zamknięcie ramki,
6. odczyt CDONE na pinie 7 (AUX, U11 w kierunku programatora — stan domyślny `AUX_DIR = 0`); brak stanu wysokiego w 50 ms kończy operację błędem.

Stan końcowy `DEFAULT` pozostawia CRESET_B zwolniony, więc załadowany projekt działa. Warunek sprzętowy: w trybie slave układ odbiera dane na SPI_SI, a na płytce z pamięcią flash linia MOSI złącza prowadzi do wejścia SI pamięci, czyli do wyjścia SPI_SO układu; ładowanie SRAM wymaga płytki z przełączeniem SI/SO (zworki, jak w iCEstick) albo złącza okablowanego dla trybu slave. Programator nie zamienia kierunków linii (translatory o stałym kierunku).

## 3. Bootloader STM32 przez UART (`memories/stm32_boot.py`, `core/uart_ops.py`)

Silnik `stm32-uart` (ADR 0016, krok U-3) obsługuje bootloader systemowy STM32 według ST AN3155: ramka 8E1, synchronizacja bajtem 0x7F (automatyczne wykrycie prędkości), odpowiedzi ACK 0x79 / NACK 0x1F, suma XOR w blokach adresu i danych.

| Operacja | Polecenia AN3155 |
|---|---|
| identyfikacja | GET (wersja, lista poleceń), GET ID (PID), READ MEMORY rejestru rozmiaru flash (`flash_size_reg`) |
| odczyt | READ MEMORY w blokach 256 B od `flash_base` przez cały rozmiar flash |
| kasowanie | EXTENDED ERASE 0xFFFF (kasowanie całości) albo ERASE 0xFF, zależnie od listy poleceń z GET |
| zapis | kasowanie całości, WRITE MEMORY w blokach 256 B (dopełnienie do słowa 0xFF), weryfikacja odczytem, reset |
| weryfikacja | READ MEMORY i porównanie; komunikat podaje pierwszy różniący się adres |
| reset | sekwencja `reset` (pin 10) na złączu 10-pin; na złączu 6-pin polecenie GO na `flash_base` |

- Zadanie działa w sesji UART (`Job.bus = "uart"`); transport sprzętowy na płytce z R59, programowy (do 115 200 bit/s) na płytce bez R59 — wybór z wariantu płytki (ADR 0016).
- Złącze 10-pin: przed operacją sekwencja `stm32-boot0` — reset (pin 10) przy BOOT0 = 1 (AUX, pin 7), po zwolnieniu resetu AUX przestaje być sterowany. Linie sterujące ustawia krótka sesja GPIO między zamknięciem a ponownym otwarciem portu UART (`core/uart_entry.py`, `UartLink`). Opcję można wyłączyć w zakładce „Operacje” (bootloader uruchomiony inaczej).
- Złącze 6-pin: brak linii sterujących — użytkownik ustawia BOOT0 i resetuje target przed operacją.
- Plik HEX z adresem bazowym w obszarze flash zapisywany pod tym adresem; plik BIN od adresu z pola „Adres” albo od `flash_base`.
- Brak odpowiedzi na 0x7F (trzy próby): komunikat o BOOT0, resecie, połączeniu TX/RX i VREF.
- Ograniczenia: bez obsługi zabezpieczenia odczytu (READOUT PROTECT/UNPROTECT) i kasowania stronami; układy z RDP poziomu 1 odpowiadają NACK na READ MEMORY.

## 4. AVR UPDI (`memories/updi.py`, `core/uart_ops.py`)

Silnik `updi` (ADR 0016, krok U-5) obsługuje interfejs UPDI układów tinyAVR 0/1/2 i megaAVR 0 według kart katalogowych Microchip (rozdziały „UPDI” i „NVMCTRL”, kontroler NVM w wersji 0).

- Warstwa fizyczna: UART 8E2, linia jednoprzewodowa — TXD przez rezystor 1 kΩ do pinu UPDI, RXD wprost na pinie UPDI. Każdy wysłany bajt wraca jako echo; sterownik odczytuje echo i porównuje je z danymi (brak lub różnica echa — komunikat o połączeniu).
- Inicjalizacja: dwa znaki BREAK (bajt 0x00 przy 300 bit/s, stan niski 30 ms), wyłączenie detekcji kolizji (CTRLB.CCDETDIS), opóźnienie międzybajtowe (CTRLA.IBDLY), odczyt STATUSA i SIB (16 B, rodzina i wersja NVM).
- Tryb programowania: klucz `NVMProg `, żądanie resetu (ASI_RESET_REQ), oczekiwanie na ASI_SYS_STATUS.NVMPROG. Układ zablokowany (LOCKSTATUS) — komunikat; odczyt i zapis wymagają kasowania całości.

| Operacja | Realizacja |
|---|---|
| identyfikacja | SIB, wejście w tryb programowania, sygnatura (3 B od 0x1100) z tabelą nazw układów |
| odczyt | LD przez wskaźnik z autoinkrementacją i REPEAT, bloki 256 B od `flash_base` przez `flash_size` |
| kasowanie | klucz `NVMErase` i reset — flash, EEPROM (bez bezpiecznika EESAVE) i bity blokady; działa także na układzie zablokowanym |
| zapis | kasowanie całości, dla każdej strony (`page_size`) z danymi innymi niż 0xFF: PBC (czyszczenie bufora), zapis bufora, ERWP; weryfikacja odczytem |
| weryfikacja | odczyt i porównanie; komunikat podaje pierwszy różniący się adres |
| reset | żądanie resetu przez UPDI |

- Po każdej operacji: reset przez UPDI i wyłączenie interfejsu (CTRLB.UPDIDIS) — pin wraca do funkcji, aplikacja startuje.
- Plik HEX z adresami od 0 (wyjście avr-gcc) i plik BIN zapisywane od `flash_base` (flash odwzorowany w przestrzeni danych).
- Linie sterujące (reset, AUX) nie są używane — interfejs działa na obu złączach.
- Ograniczenia: bez zapisu EEPROM, bezpieczników i pamięci USERROW; kontroler NVM w wersji 0 (bez rodzin AVR Dx/Ex); bez programowania wysokim napięciem (pin UPDI skonfigurowany jako GPIO lub RESET).

## 5. MSP430 FRAM — bootloader BSL (`memories/msp430_bsl.py`, `core/uart_ops.py`)

Silnik `msp430-bsl` (ADR 0016, krok U-5) obsługuje bootloader układów MSP430 FRAM według TI SLAU550 (MSP430 FRAM Devices Bootloader).

- Warstwa fizyczna: UART 9600 bit/s 8E1 (SLAU550 3.1.1), półdupleks z potwierdzeniem bajtem.
- Pakiet: `0x80 NL NH <polecenie> CKL CKH`, suma CRC-CCITT (wielomian 0x1021, wartość początkowa 0xFFFF) liczona z polecenia; potwierdzenie 0x00 albo kod błędu 0x51–0x57; odpowiedź 0x3A (dane) albo 0x3B (komunikat: 0x00 sukces, 0x04 BSL zablokowany, 0x05 błędne hasło, 0x07 nieznane polecenie) — SLAU550 4.1.
- Wejście do BSL na złączu 10-pin: sekwencja `msp430-bsl` — dwa zbocza narastające TEST (AUX, pin 7) przy RST/NMI = 0 (pin 10), zwolnienie RST przy TEST = 1 (SLAU550 3.3.2, rys. 3-2). Na złączu 6-pin BSL uruchamia aplikacja (skok do 0x1000) albo pusty układ FR2xx (wektor resetu 0xFFFF, SLAU550 3.3.3).
- Hasło: 32 B tablicy wektorów 0xFFE0–0xFFFF. Błędne hasło powoduje kasowanie FRAM (SLAU550 4.1.5.2), dlatego sterownik wysyła hasło tylko znane: same 0xFF po własnym kasowaniu albo wektory pliku przy weryfikacji.

| Operacja | Realizacja |
|---|---|
| identyfikacja | TX BSL Version bez hasła: wersja (otwarty BSL) albo komunikat „zablokowany” — obecność BSL bez ryzyka kasowania |
| kasowanie | Mass Erase (0x15); FR4xx/FR2xx bez tego polecenia — hasło spoza układu (SLAU550 4.1.5.3); po kasowaniu ponowne wejście do BSL na złączu 10-pin |
| zapis | kasowanie, hasło 0xFF, RX Data Block w blokach 240 B (bloki samych 0xFF pominięte), weryfikacja odczytem TX Data Block; start aplikacji resetem (złącze 10-pin) albo poleceniem Load PC na wektor resetu z pliku |
| weryfikacja | hasło z wektorów pliku, odczyt i porównanie bloków z danymi; inny plik niż zawartość układu — kasowanie FRAM przez BSL (ostrzeżenie w profilu i w logu) |
| reset | sekwencja `reset` na złączu 10-pin; na złączu 6-pin niedostępny (Load PC wymaga hasła) |

- Pliki TI-TXT (`.txt`) i Intel HEX z adresami bezwzględnymi; plik BIN od adresu z pola „Adres” albo od `fram_base`.
- Odczyt niedostępny: hasło układu z nieznanym programem nie jest znane, a próba z niewłaściwym hasłem kasuje FRAM.
- Ograniczenia: bez zmiany prędkości (Change Baud Rate), bez pamięci informacyjnej (FR5xx/FR6xx), bez układów z flash (MSP430F5xx — inny BSL).

## 6. Podgląd hex (WF-55)

- widok 16 B na wiersz, adres, hex, ASCII; tylko odczyt,
- porównanie z plikiem: różnice podświetlone, licznik różnic, „następna/poprzednia różnica”,
- dane z ostatniego odczytu trzymane w pamięci; zapis do pliku BIN lub Intel HEX,
- model danych niezależny od widżetu (`gui/widgets/hex_view.py` korzysta z `bytes` i listy zakresów różnic z `memories/compare.py`); widżet rysuje tylko widoczne wiersze,
- porównanie obejmuje obszar pliku (od adresu bazowego pliku HEX lub od 0 dla BIN).

## 7. Opcje w presecie

| Klucz `[options]` | Znaczenie |
|---|---|
| `i2c_address` | adres pamięci 0x50–0x57 |
| `allow_power` | zasilanie pamięci z programatora przy braku napięcia na J4.8 (BL-5) |
| `host_reset` | SPI na TC2050: host w resecie (WF-42) |
| `speed_khz`, `verify` | prędkość magistrali, weryfikacja po zapisie |
| `baudrate`, `entry` | silniki UART: prędkość, sekwencja wejścia i reset po zapisie (złącze 10-pin) |
