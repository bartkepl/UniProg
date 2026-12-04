# Instrukcje testów sprzętowych

Procedury testów TS dla funkcji wydanych bez sprawdzenia na sprzęcie ([plan](plan.md), rozdz. 2.3; [instrukcja użytkownika](uzytkownik.md), rozdz. 10). Każda instrukcja podaje potrzebny sprzęt, połączenie, kroki, oczekiwane wyniki i wpis do [protokołu](testy-sprzetowe.md). Lista testów: [testy.md](testy.md), rozdz. 3.

---

## 0. Zasady wspólne

- Programator: płytka rev. A z zapisanym EEPROM (TS-02) i zaliczonym testem płytki (TS-03); program w wersji wydania, numer wersji do wpisu protokołu.
- Przed każdym testem: log programu wyczyszczony albo zapamiętana godzina rozpoczęcia; po teście — Pomoc → Zapisz raport diagnostyczny (plik poza repozytorium, w protokole tylko wynik i wnioski).
- Pomiary napięć względem GND złączy, nie obudowy USB (J3).
- Płytka targetu zasilana z własnego źródła; VREF (pin 1) z szyny I/O programowanego układu.
- Wynik: **OK** — zgodnie z oczekiwaniem; **ODCH** — działa z odchyleniem (opis); **BŁĄD** — niezgodne (opis, raport diagnostyczny, log).
- Po teście zaliczonym bez odchyleń: usunięcie oznaczenia „niesprawdzone na sprzęcie” w [instrukcji użytkownika](uzytkownik.md), rozdz. 10, w kolejnym wydaniu.

### 0.1 Złącza programatora (skrót specyfikacji rozdz. 2)

| Pin | J1 TC2030 (6-pin) | J2 TC2050 (10-pin) |
|---|---|---|
| 1 | VREF | VREF |
| 2 | SWDIO / TMS / CS# | SWDIO / TMS / CS# |
| 3 | nRESET / TDI / MOSI | GND |
| 4 | SWO / TDO / MISO / UART RXD | SWCLK / TCK / SCK / UART TXD |
| 5 | GND | GND |
| 6 | SWCLK / TCK / SCK / UART TXD | SWO / TDO / MISO / UART RXD |
| 7 | – | AUX |
| 8 | – | TDI / MOSI |
| 9 | – | GND |
| 10 | – | nRESET (open-drain) |

---

## TS-06 — FPGA przez openFPGALoader (WF-30, WF-31)

**Sprzęt:** płytka z Gowin GW1N-9 (GW1N-9C/GW1NR-9C) z pinami JTAG, RECONFIG_N i JTAGSEL_N dostępnymi na stopce TC2050 albo na pinach do przewodów; płytka z FPGA innego producenta z JTAG (np. Lattice ECP5/MachXO2 albo Xilinx Artix-7); bitstreamy testowe (miganie diodą) dla obu układów; openFPGALoader z menedżera narzędzi (build Uniprog).

**Połączenie (GW1N-9, TC2050):** pin 1 VREF ← VCCIO banku JTAG, pin 2 TMS, pin 4 TCK, pin 6 TDO, pin 8 TDI, pin 10 → RECONFIG_N, pin 7 → JTAGSEL_N (na płytce przez 1 kΩ), GND na pinach 3, 5, 9. Drugi układ: TC2030 (pin 3 = TDI) albo TC2050 z pinem 10 do PROGRAM_B / nCONFIG / PROGRAMN.

**Kroki:**

1. Profil *Gowin GW1N / GW1NR*, rodzina GW1N-9C, złącze TC2050; VREF wykryte.
2. *Wykryj* — oczekiwane: IDCODE układu w logu (GW1N-9C: 0x1100481B), nazwa układu.
3. *Ładuj SRAM* bitstreamem testowym — dioda miga; po wyłączeniu zasilania płytki konfiguracja znika.
4. *Zapisz flash* z weryfikacją — po zakończeniu i ponownym włączeniu zasilania płytki dioda miga.
5. Projekt z pinami JTAG użytymi jako GPIO (bitstream z opcją „JTAG as regular IO”): załadowanie do flash, zasilenie płytki, *Wykryj* bez opcji JTAGSEL_N — oczekiwany brak odpowiedzi; z opcją „Utrzymuj JTAGSEL_N = 0” — wykrycie poprawne i możliwy zapis innego bitstreamu.
6. Drugi układ: profil *FPGA (JTAG)*, *Wykryj*, *Ładuj SRAM*, *Zapisz flash* (jeżeli płytka ma flash konfiguracyjny).
7. Pomiar na pinie 10 w kroku 4: stan niski impulsu RECONFIG_N po zapisie (oscyloskop lub analizator).

**Oczekiwane:** wszystkie operacje kończą się komunikatem „zakończono pomyślnie”; po każdej operacji linie programatora w stanie domyślnym (pin 7 i pin 10 zwolnione).

**Wpis do protokołu:** `TS-06 FPGA | wynik | GW1N-9C: IDCODE, SRAM, flash, JTAGSEL_N; <drugi układ>: …`.

---

## TS-07 — SPI NOR i iCE40 (WF-40, WF-41, WF-42, WF-43)

**Sprzęt:** pamięć W25Qxx (np. W25Q32/W25Q128) na płytce z TC2030 albo na płytce stykowej (SOIC-8 w adapterze); płytka z iCE40 i pamięcią flash na stopce TC2050 (CRESET_B, CDONE); plik testowy 1 MiB losowych danych; flashrom z menedżera narzędzi (build Uniprog).

**Połączenie pamięci (TC2030):** pin 1 VREF ← VCC pamięci, pin 2 → CS# (pin 1 SOIC-8), pin 3 → DI/MOSI (pin 5), pin 4 ← DO/MISO (pin 2), pin 6 → CLK (pin 6), GND; WP# (pin 3) i HOLD# (pin 7) podciągnięte do VCC przez 10 kΩ.

**Kroki (silnik wbudowany, potem flashrom):**

1. Profil *Pamięć SPI NOR*, złącze TC2030, silnik *wbudowany*; *Identyfikuj* — JEDEC ID (Winbond 0xEF), rozmiar z SFDP zgodny z oznaczeniem.
2. *Kasuj* (całość), *Zapisz* pliku 1 MiB z weryfikacją, *Odczytaj* do pliku — plik odczytu zgodny z plikiem testowym (porównanie w podglądzie hex: 0 różnic).
3. Ustawienie bitów ochrony (BP) innym narzędziem albo przez rejestr statusu, *Zapisz* — oczekiwany komunikat o ochronie; *Zdejmij ochronę*, ponowny zapis — sukces.
4. Powtórzenie kroków 1–2 silnikiem *flashrom*.
5. Prędkości: 1, 6 i 30 MHz (silnik wbudowany) — zapis i weryfikacja przy każdej; najwyższa poprawna prędkość do protokołu.
6. iCE40, TC2050: profil *Lattice iCE40 (flash SPI)*; *Identyfikuj*, *Zapisz* bitstreamu do flash — po zakończeniu CRESET_B zwolniony, FPGA uruchamia projekt (CDONE wysoki).
7. iCE40 *Ładuj SRAM* (płytka z przełączonymi SI/SO, notatka profilu) — projekt działa, CDONE wysoki, log potwierdza odczyt CDONE.
8. Reset hosta (WF-42): pamięć współdzielona z MCU/FPGA na TC2050, opcja „Trzymaj host w resecie” — pin 10 w stanie niskim przez cały czas operacji (pomiar), zapis poprawny.

**Oczekiwane:** zgodność odczytu z plikiem, poprawne rozpoznanie układu i rozmiaru, ochrona zgłaszana komunikatem, stan domyślny po każdej operacji.

**Wpis do protokołu:** `TS-07 SPI NOR | wynik | W25Qxx: ID, SFDP, zapis 1 MiB (wbudowany, flashrom), BP, f_max; iCE40: flash, SRAM, CDONE; reset hosta`.

---

## TS-08 — I2C EEPROM 24Cxx (WF-50 do WF-52)

**Sprzęt:** pamięć 24C02 w klipsie SOIC-8 albo podstawce; płytka z 24C256 zasilaną z 1,8 V i 3,3 V (zasilacz regulowany); kabel do złącza J4.

**Połączenie:** J4 ma numerację pinów SOIC-8 (1 A0, 2 A1, 3 A2, 4 GND, 5 SDA, 6 SCL, 7 WP, 8 VCC) — klips łączony 1:1. Kabel Tag-Connect odłączony.

**Kroki:**

1. 24C02 w klipsie, bez zasilania zewnętrznego: profil *I2C EEPROM 24Cxx*, typ 24C02; opcja zasilania z programatora; *Skanuj* — adres 0x50; pomiar J4.8 ≈ 3,0 V.
2. *Zapisz* pliku 256 B z weryfikacją, *Odczytaj* — zgodność; *Kasuj* — same 0xFF.
3. Blokada BL-3: zasilanie z programatora włączone, podanie napięcia zewnętrznego na J4.8 — program wyłącza zasilanie i zgłasza konflikt; bez opcji zasilania i bez napięcia na J4.8 — przyciski nieaktywne z przyczyną.
4. Blokada BL-1/BL-2: podłączenie płytki z VREF na złączu Tag-Connect — operacje I2C zablokowane z przyczyną.
5. 24C256 w układzie, zasilanie płytki 3,3 V: typ 24C256, *Skanuj*, zapis pliku 32 KiB z weryfikacją, odczyt.
6. To samo przy zasilaniu płytki 1,8 V.
7. WP podciągnięty na płytce rezystorem do VCC: zapis poprawny (WP wymuszany w stan niski na czas zapisu); pomiar J4.7 podczas zapisu ≈ 0 V.

**Oczekiwane:** zgodność danych, blokady działają zgodnie z [sprzet.md](sprzet.md), rozdz. 5; po operacji zasilanie z programatora wyłączone.

**Wpis do protokołu:** `TS-08 I2C EEPROM | wynik | 24C02 klips (zasilanie z programatora), 24C256 przy 1,8 i 3,3 V, BL-3, WP`.

---

## TS-10 — dwa programatory jednocześnie (WF-07)

**Sprzęt:** dwie płytki Uniprog z różnymi numerami seryjnymi (zapis EEPROM z numerem seryjnym, Programator → EEPROM programatora); dwie płytki targetu (np. dwie pamięci 24C02 albo dwie płytki STM32).

**Kroki:**

1. Oba programatory podłączone — lista programatorów pokazuje oba numery seryjne; zmiana wyboru zmienia wskaźniki VREF/I2C VCC.
2. Dwa okna programu (drugie uruchomienie `uniprog.exe`), w każdym inny programator — operacja zapisu z weryfikacją uruchomiona równocześnie w obu.
3. W trakcie operacji na programatorze A odłączenie USB programatora B — operacja na A kończy się poprawnie; B zgłasza utratę urządzenia, po ponownym podłączeniu wraca na listę.
4. Wybór w drugim oknie programatora używanego przez pierwsze i uruchomienie operacji — zachowanie do opisu w protokole (oczekiwane: błąd otwarcia urządzenia w logu drugiego okna, bez wpływu na operację w pierwszym).
5. Narzędzie zewnętrzne (OpenOCD) dla programatora B — w logu numer seryjny B w poleceniu (`adapter serial`).

**Oczekiwane:** operacje niezależne, brak pomyłki urządzeń (numer seryjny w logu każdej operacji), poprawna obsługa odłączenia.

**Wpis do protokołu:** `TS-10 dwa programatory | wynik | SN A, SN B, równoczesny zapis, odłączenie B w trakcie operacji A`.

---

## TS-14 — UART programowy (ADR 0016)

**Sprzęt:** płytka programatora; zworka TC2030 pin 6 ↔ pin 4 (J1.6 ↔ J1.4) albo przewód; zasilacz 3,3 V na VREF (J1.1).

**Kroki:** Programator → Wariant płytki → *bez R59* (wymuszenie transportu programowego); Terminal UART z zaznaczonym transportem programowym; test pętli przy 9600, 19 200, 57 600, 115 200 i 230 400 bit/s, trzy próby na prędkość. Prędkość maksymalna = najwyższa bez błędów we wszystkich trzech próbach. Na koniec przywrócenie wariantu *automatycznie*.

**Wpis do protokołu:** `TS-14 UART programowy | wynik | prędkość maksymalna …; błędy powyżej`.

---

## TS-16 — bootloader STM32 przez UART (WF-24, H7)

**Sprzęt:** płytka STM32L4 lub STM32G4 z USART1 na PA9/PA10, BOOT0 przez rezystor 10 kΩ do GND, NRST; plik testowy (np. miganie diodą) w HEX i BIN.

**Połączenie (listwa J2, podłączenie Custom):** J2.1 VREF ← 3,3 V płytki, J2.3 GND, J2.4 TXD → PA10 (RX), J2.6 RXD ← PA9 (TX), J2.7 AUX → BOOT0, J2.10 → NRST.

**Kroki:**

1. Profil *STM32 (bootloader UART)*, rodzina L4 lub G4, złącze TC2050, opcja sekwencji wejścia zaznaczona, 115 200 bit/s.
2. *Identyfikuj* — wersja bootloadera, PID zgodny z rodziną (L43x/44x 0x435, G431/441 0x468 itd.), rozmiar flash.
3. *Zapisz* pliku HEX z weryfikacją — po zakończeniu reset i start aplikacji (dioda miga) bez dotykania płytki.
4. *Odczytaj* do pliku, porównanie z plikiem testowym w podglądzie hex (obszar pliku bez różnic).
5. *Weryfikuj* plikiem zmienionym w jednym bajcie — komunikat z adresem różnicy.
6. *Kasuj*, *Reset* — aplikacja nie startuje (flash pusty).
7. Pomiar sekwencji wejścia (oscyloskop, J2.7 i J2.10): BOOT0 wysoki przed zwolnieniem NRST, NRST niski ok. 20 ms.
8. Powtórzenie kroków 2–3 przy 460 800 bit/s (transport sprzętowy) i przy 57 600 bit/s z wariantem *bez R59* (transport programowy).
9. Złącze TC2030 (bez linii sterujących): BOOT0 zworką do 3,3 V, reset przyciskiem, *Identyfikuj* — sukces; *Reset* — start aplikacji poleceniem GO.

**Wpis do protokołu:** `TS-16 bootloader STM32 UART | wynik | rodzina, PID, zapis/odczyt/weryfikacja, sekwencja wejścia (pomiar), 460 800 sprzętowy, 57 600 programowy`.

---

## TS-17 — ESP32 przez esptool i most RFC 2217 (WF-25)

**Sprzęt:** moduł ESP32, ESP32-S3 lub ESP32-C3 z wyprowadzonymi U0TXD, U0RXD, EN i GPIO0 (GPIO9 w C3) — np. płytka deweloperska z odłączonym (wylutowanym albo nieużywanym) mostkiem USB-UART; esptool z menedżera narzędzi; obraz aplikacji (np. przykład `hello_world` ESP-IDF jako obraz scalony).

**Połączenie (J2):** J2.1 VREF ← 3,3 V, GND, J2.4 TXD → U0RXD, J2.6 RXD ← U0TXD, J2.10 → EN, J2.7 AUX → GPIO0 (GPIO9).

**Kroki:**

1. Profil *ESP32 (bootloader ROM, esptool)*, TC2050, sekwencja wejścia zaznaczona; *Identyfikuj* — typ układu, MAC, rozmiar flash w logu, bez naciskania przycisków.
2. *Zapisz* obrazu scalonego od adresu 0x0 — „Hash of data verified”; po zakończeniu aplikacja startuje.
3. *Weryfikuj*, *Odczytaj* (plik o rozmiarze flash), *Kasuj*.
4. Most: Programator → Most RFC 2217, *Uruchom*; w konsoli `esptool --port rfc2217://127.0.0.1:2217 flash-id` — sukces; `idf.py -p rfc2217://127.0.0.1:2217 monitor` — wyjście aplikacji, Ctrl+T Ctrl+R resetuje układ.
5. Pomiar EN i GPIO0 w sekwencji `default-reset` esptool: GPIO0 niski w chwili narastania EN.
6. TC2030: *Identyfikuj* bez przycisków — błąd „Failed to connect” z podpowiedzią; z przytrzymanym BOOT i naciśniętym RESET — sukces.

**Wpis do protokołu:** `TS-17 ESP32 esptool | wynik | układ, zapis/weryfikacja/odczyt, most z esptool i idf.py monitor, pomiar EN/GPIO0`.

---

## TS-18 — AVR UPDI (WF-26)

**Sprzęt:** ATtiny serii 0/1/2 (np. ATtiny1614/1616) albo ATmega4809 na płytce z wyprowadzonym pinem UPDI; rezystor 1 kΩ; plik HEX z avr-gcc (miganie diodą).

**Połączenie (J1 lub J2):** VREF ← VCC układu, GND, TXD (J1.6 / J2.4) przez 1 kΩ do pinu UPDI, RXD (J1.4 / J2.6) wprost do pinu UPDI.

**Kroki:**

1. Profil *AVR (UPDI)*, rodzina zgodna z układem, złącze TC2030; *Identyfikuj* — SIB (`tinyAVR` / `megaAVR`), sygnatura i nazwa układu.
2. *Zapisz* pliku HEX z weryfikacją — po zakończeniu UPDI wyłączony, aplikacja działa.
3. *Odczytaj* — plik o rozmiarze flash, obszar programu zgodny z plikiem.
4. Zablokowanie układu (bity LOCK innym narzędziem, np. avrdude z programatorem serialupdi), *Identyfikuj* — komunikat o blokadzie; *Kasuj* — sukces, *Identyfikuj* — sukces.
5. Transport programowy: wariant *bez R59*, 57 600 bit/s — kroki 1–2.
6. Oscylogram pinu UPDI: dwa znaki BREAK (stan niski ok. 30 ms) i ramki 8E2 z echem.
7. Bez rezystora RXD (odłączony przewód RXD): komunikat o braku echa.

**Wpis do protokołu:** `TS-18 AVR UPDI | wynik | układ, sygnatura, zapis/odczyt, kasowanie układu zablokowanego, transport programowy, BREAK`.

---

## TS-19 — MSP430 FRAM przez BSL (WF-27)

**Sprzęt:** płytka z MSP430FR2433 lub MSP430FR5969 (np. LaunchPad z odłączonymi zworkami eZ-FET: TEST, RST, RXD, TXD); plik TI-TXT aplikacji (miganie diodą) z kompletną tablicą wektorów.

**Połączenie (J2):** J2.1 VREF ← 3,3 V, GND, J2.4 TXD → BSLRX, J2.6 RXD ← BSLTX (piny BSL z karty katalogowej: FR2433 P1.5/P1.4, FR5969 P2.1/P2.0), J2.7 AUX → TEST, J2.10 → RST/NMI.

**Kroki:**

1. Profil *MSP430 FRAM (BSL UART)*, rodzina zgodna, TC2050, sekwencja wejścia zaznaczona, 9600 bit/s.
2. *Identyfikuj* na układzie z nieznanym programem — „polecenia chronione hasłem”, zawartość FRAM bez zmian (aplikacja działa po resecie).
3. *Zapisz* pliku TI-TXT z weryfikacją — po zakończeniu reset i start aplikacji.
4. *Weryfikuj* tym samym plikiem — sukces, aplikacja dalej działa.
5. *Weryfikuj* plikiem z innymi wektorami (zmieniony wektor resetu) — komunikat o odrzuconym haśle; FRAM skasowana (aplikacja nie startuje). Zapisane w ostrzeżeniu profilu — test potwierdza zachowanie z SLAU550 4.1.5.2.
6. *Kasuj*, *Reset*.
7. Pomiar sekwencji TEST/RST (oscyloskop): dwa impulsy TEST przy RST niskim, RST narasta przy TEST wysokim; czasy stanów ≥ 250 ns.
8. FR2xx na TC2030 bez linii sterujących: układ pusty (po kroku 6) — *Zapisz* uruchamia BSL bez sekwencji (pusty wektor resetu) i kończy się startem aplikacji poleceniem Load PC.

**Wpis do protokołu:** `TS-19 MSP430 BSL | wynik | układ, wersja BSL, zapis/weryfikacja, kasowanie po błędnym haśle, pomiar TEST/RST, FR2xx bez linii`.
