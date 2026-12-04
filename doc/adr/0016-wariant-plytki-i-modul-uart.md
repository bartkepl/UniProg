# 0016. Wariant płytki (R59) w programie i plan modułu UART

**Stan:** przyjęta · **Data:** 2026-12-02
**Dotyczy:** app, doc

## Kontekst

- ADR 0015 wprowadza R59 4,7 kΩ (`TDO_A` ↔ `MP_TDI`) jako tor odbioru UART sprzętowego oraz transport programowy na MPSSE dla płytek bez R59. Płytki rev. A występują w dwóch konfiguracjach: bez R59 (stan z produkcji) i z R59 dolutowanym (UP000001 od 2026-12-02). Kolejna rewizja PCB ma R59 na stałe.
- Od obecności R59 zależą: dostępność transportu sprzętowego, maksymalna prędkość UART (sprzętowy do 1–2 Mbit/s, programowy szacunkowo do 115 200 bit/s), kroki testu płytki i regresji (specyfikacja rozdz. 18 pkt 14).
- EEPROM FT232H nie przechowuje informacji o wariancie: obszar użytkownika nie jest opisany przez producenta w sposób gwarantujący brak wpływu na pracę układu (bajty nieopisane, specyfikacja rozdz. 6), a modyfikacja płytki nie wymaga ponownego zapisu EEPROM.
- Obecność R59 jest wykrywalna bez targetu. Przy VREF = 0 translator U8 jest w Hi-Z, `TDO_A` obciąża wyłącznie R59. Przy `MODE_SWD = 0` mux ch2 łączy `TDO_A` z `TDO_MUX`, a R9 330 Ω prowadzi do ADBUS2 (`MP_TDO`, wejście z pull-upem FT232H 40–190 kΩ, DS_FT232H tab. 5.3):
  - z R59 i `MP_TDI = 0`: dzielnik 5,03 kΩ / ≥ 40 kΩ daje ≤ 0,37 V na ADBUS2, odczyt 0; przy `MP_TDI = 1` odczyt 1;
  - bez R59: `TDO_A` niesterowany, ADBUS2 podciągnięty, odczyt 1 niezależnie od `MP_TDI`.
  Przy obecnym VREF `TDO_A` steruje U8 (stan spoczynkowy z R58), więc wykrycie jest możliwe tylko przy VREF_OK = 0.
- **Skutek R59 nieopisany w ADR 0015 — echo RX na złączach.** W trybie UART sprzętowym sygnał RX (ADBUS1 = `MP_TDI`) trafia także:
  - przez mux ch3 (S = `MODE_SWD` = 0 z R22) na `P3_A` → U12, którego DIR (`J1P3_DIR`, ADBUS5 = wejście DSR#) utrzymują pull-upy R19 i FT232H w kierunku A→B → **TC2030 pin 3 (`TGT_P3`)**; na płytkach SWD jest to nRESET — dane odbierane z targetu resetowałyby target,
  - przez U9 (kierunek stały do targetu) na **TC2050 pin 8 (`TGT_TDI`)**.
  Transport programowy nie ma tego skutku: w MPSSE i bitbangu `J1P3_DIR` jest sterowany (0 = U12 w Hi-Z po stronie targetu). Ocena wymaga pomiaru na płytce (pin 3 TC2030 podczas pętli zwrotnej).
- UART jest podłączeniem typu *Custom*: przewody do listew 2,54 mm J1/J2 (TX, RX, VREF, GND), nie kabel Tag-Connect. Piny J1.3 i J2.8 pozostają w takim podłączeniu wolne, więc echo RX nie dociera do targetu, o ile użytkownik ich nie podłączy.

## Rozważane warianty

**Wybór wariantu płytki**

1. **Tylko ręczny przełącznik** — prosty, ale błędne ustawienie (R59 zgłoszony, a nieobecny) daje brak odbioru bez wskazania przyczyny.
2. **Tylko wykrywanie automatyczne** — wymaga stanu bez VREF; programator podłączony od razu do targetu pozostaje nieokreślony.
3. **Przełącznik z pozycją „automatycznie” i wynikiem wykrycia zapamiętanym dla numeru seryjnego** — wykrycie przy każdym otwarciu programatora bez VREF; ręczne ustawienie ma pierwszeństwo; niezgodność ustawienia ręcznego z wykryciem zgłaszana ostrzeżeniem.
4. **Wariant w EEPROM** (pole tekstowe lub obszar użytkownika) — odrzucony: zapis EEPROM przy modyfikacji płytki, ryzyko bajtów nieopisanych (rozdz. 6).

**Transport programowy**

5. **MPSSE: nadawanie poleceniami zegara/danych, odbiór przez odczyty GPIO** — opóźnienie każdej próbki przez USB, nieciągłe próbkowanie.
6. **Synchroniczny bitbang FT232H (8 linii ADBUS)** — każdy wysłany bajt próbek daje bajt odczytu linii w tym samym takcie; ciągły strumień próbek o stałej częstotliwości (TX kształtowany próbkami na `MP_TCK`, RX odczytywany z `MP_TDO`). Linie ADBUS4–7 (`DIO_DIR`, `J1P3_DIR`, `RST10_DIR`, `I2C_EN`) są częścią każdej próbki i pozostają w ustalonym stanie; linie ACBUS wracają do funkcji z EEPROM (TriSt-PU), stan określają rezystory (rozdz. 13 — stan spoczynkowy).

## Decyzja

### Wariant płytki

Wariant 3. Ustawienie dla numeru seryjnego programatora (`settings.toml`, tabela `programmers.<SN>`):

| Ustawienie | Działanie |
|---|---|
| `auto` (domyślne) | wynik ostatniego wykrycia; przed pierwszym wykryciem — „nieznany” (dostępny tylko transport programowy) |
| `r59` | płytka z R59 (rev. A zmodyfikowana, kolejne rewizje) |
| `base` | płytka bez R59 |

- Wykrywanie (`hw/variant.py`): przy otwarciu programatora, gdy `VREF_OK = 0`, w sesji GPIO: `MODE_SWD = 0`, `MP_TDI` kolejno 0, 1, 0 i odczyt `MP_TDO`; wynik `r59`, gdy odczyt podąża za `MP_TDI`, `base`, gdy stale 1, w pozostałych przypadkach „niejednoznaczny” (zapis do logu). Czas < 50 ms, po wykryciu stan domyślny. Wynik z datą zapisywany w ustawieniach.
- Interfejs: menu Programator → *Wariant płytki…* (pole wyboru: automatycznie / z R59 / bez R59, wynik ostatniego wykrycia, przycisk *Wykryj teraz* aktywny bez VREF); pasek urządzenia — oznaczenie `R59` przy numerze seryjnym; raport diagnostyczny — ustawienie i wynik wykrycia.
- Ostrzeżenie przy niezgodności ustawienia ręcznego z wykryciem; ustawienie ręczne obowiązuje.
- Test płytki: grupa **E „R59”** (kroki E1: `MP_TDI` = 0 → `MP_TDO` = 0, E2: `MP_TDI` = 1 → `MP_TDO` = 1; bez multimetru, płytka bez R59 — kroki pominięte); dla wariantu `r59` regresja wg specyfikacji rozdz. 18 pkt 14.

### Moduł UART

| Element | Rozwiązanie |
|---|---|
| Interfejs transportu | `hw/uart/transport.py`: `open(baudrate, bits, parity, stop)`, `write`, `read(n, timeout)`, `flush`, `close`; zdarzenia błędów ramki |
| Transport sprzętowy | `hw/uart/hardware.py`: pyftdi `Ftdi` w trybie UART na tym samym uchwycie (`set_bitmode(0, RESET)`, `set_baudrate`, `set_line_property`), DTR# i RTS# ustawiane jawnie po otwarciu (ADBUS4 = `DIO_DIR`, ADBUS2 przez R9 na `TDO_A`) — bez domyślnego przełączania linii modemowych przez pyserial |
| Transport programowy | `hw/uart/soft.py`: synchroniczny bitbang (wariant 6), próbkowanie 8× prędkość, dekodowanie ramek z wykrywaniem zbocza startu; maksymalna prędkość z pomiaru (TS) zapisana jako limit w kodzie |
| Wybór transportu | sprzętowy, gdy obowiązuje wariant `r59`; programowy, gdy `base`; przy wariancie nieznanym — sprzętowy z ostrzeżeniem; użytkownik może wymusić programowy. Podłączenie Custom (listwa 2,54 mm) z ostrzeżeniem o echu RX na J1.3 i J2.8 w oknie UART |
| Sekwencje wejścia | `core/uart_entry.py`: reset (`RST10_DIR`, pin 10 TC2050), AUX = 0 / 1 (BOOT0, GPIO0, TEST) w MPSSE, następnie przełączenie trybu na tym samym uchwycie; parametry czasowe w profilu |
| Sesja | wyłączna sesja `DeviceService` (jak test płytki i operacje pamięci), blokada BL-1 (VREF), zamknięcie = stan domyślny |
| Most RFC 2217 | `core/uart_bridge.py`: pyserial (`rfc2217.PortManager`), wyłącznie `127.0.0.1`; RTS → reset, DTR → AUX = 0 (konwencja esptool) przez krótkie przejście do MPSSE |
| Narzędzia zewnętrzne | esptool jako osobny program z menedżera narzędzi (GPL-2, ADR 0007/0008), `--port rfc2217://127.0.0.1:<port>` |
| Sterowniki wbudowane | terminal; bootloader STM32 (AN3155, implementacja własna); AVR UPDI i MSP430 BSL — implementacja własna albo biblioteka na licencji zgodnej z MIT (pymcuprog — MIT, do potwierdzenia przy wyborze) |
| Profile | interfejs `uart`; profile `uart-terminal`, `esp-rom`, `stm32-uart`, `avr-updi`, `msp430-bsl`; złącze Custom (listwa 2,54 mm J1/J2) z przypisaniem linii z ADR 0015 |
| Symulacja | symulator UART w `SimProvider` (pętla zwrotna, echo, odpowiedzi bootloadera STM32), atrapa esptool; testy bez sprzętu jak w M2–M3 |
| Zależności | pyserial (BSD-3) — dopisanie do ADR 0010 |

### Etapy

Etap **M8 (v1.x, UART)** w `plan.md`, z wydzieleniem części potrzebnej do testów rev. A:

| Krok | Zakres | Sprzęt | Kiedy |
|---|---|---|---|
| U-0 | wariant płytki: ustawienie, wykrywanie, kroki E1–E2 testu płytki, raport diagnostyczny | tak (wykrycie na UP000001) | w ramach M5 — potrzebne do regresji po R59 |
| U-1 | transport sprzętowy, terminal diagnostyczny, test pętli zwrotnej (TS-13), pomiar echa RX na J1.3 | tak | w ramach M5 (test R59) |
| U-2 | transport programowy (bitbang), pomiar prędkości maksymalnej obu transportów | tak | po U-1 |
| U-3 | sekwencje wejścia, bootloader STM32 (AN3155) | tak (STM32) | v1.x |
| U-4 | most RFC 2217, esptool w menedżerze narzędzi, profil `esp-rom` | tak (ESP32) | v1.x |
| U-5 | AVR UPDI, MSP430 BSL | tak | v1.x |
| U-6 | opcjonalnie wirtualny port COM (com0com), ADR 0015 wariant 6 | tak | v1.x, po teście instalacji sterownika |

## Konsekwencje

- Jeden program obsługuje płytki z R59 i bez R59; brak R59 ogranicza UART do transportu programowego, a wszystkie pozostałe funkcje działają tak samo.
- Wariant płytki nie wymaga zapisu EEPROM; przeniesienie programatora na inny komputer wymaga ponownego wykrycia (automatycznie przy pierwszym otwarciu bez VREF).
- Echo RX na J1.3 i J2.8 w trybie UART sprzętowym nie ogranicza transportu przy podłączeniu Custom (piny wolne); okno UART pokazuje ostrzeżenie. Po pomiarze na płytce — uzupełnienie tabeli wpływu R59 w ADR 0015 i specyfikacji rozdz. 13; dla kolejnej rewizji PCB do rozważenia osobny tor RX bez echa (ADR 0015, wariant 5).
- Kroki U-0 i U-1 wyprzedzają wydanie v1 (etap M6) — dotyczą sprawdzenia modyfikacji sprzętu, nie funkcji dla użytkownika; terminal i transport w v1 pozostają ukryte (opcja diagnostyczna) do czasu ukończenia U-2.
- Zmiany dokumentacji po przyjęciu: `plan.md` (M8, U-0 i U-1 w M5), `wymagania.md` (WF dla wariantu płytki i UART), `testy.md` (TS-13 pętla zwrotna, TS-14 prędkość UART, TS-15 wykrycie R59), `sprzet.md` (wykrywanie wariantu), `architektura.md` (moduł `hw/uart/`), ADR 0010 (pyserial).
- Weryfikacja na płytce UP000001 (sesja regresji po R59): wykrycie R59 (krok E1), pętla zwrotna TC2030 pin 6 ↔ pin 4 przy VREF 1,8 / 3,3 / 5,0 V, pomiar napięcia na pinie 3 TC2030 i pinie 8 TC2050 podczas odbioru.
- Realizacja U-2 (2026-12-04): `hw/uart/soft.py` — 8 próbek na bit, dwa bloki po 384 próbki w drodze, `J1P3_DIR = 0` w każdej próbce; limit terminala 115 200 bit/s (szacunek) obowiązuje do pomiaru TS-14 (plan, H6).
- Realizacja U-3, część STM32 (2026-12-04): format ramki (`hw/uart/LineFormat`) w obu transportach i symulatorze, sekwencje wejścia i `UartLink` (`core/uart_entry.py`), zadania w sesji UART (`Job.bus = "uart"`), silnik `stm32-uart` (AN3155, `memories/stm32_boot.py`) z profilem `stm32-uart` (rodziny F0, F1, F4, G0, G4, L4), interfejs `uart` w modelu złączy (spec. rozdz. 2). Bez obsługi READOUT PROTECT i kasowania stronami.
- Realizacja U-4 (2026-12-04): most RFC 2217 (`core/uart_bridge.py`, pyserial `PortManager`, wyłącznie 127.0.0.1, wyłączne użycie portu) z odwzorowaniem obwodu automatycznego resetu ESP i czasem ustalenia 80 ms; silnik `esptool` (wersja ≥ 5.0 z menedżera narzędzi, SHA-256 z pola `digest` API GitHub) z profilem `esp-rom`; sesja mostu w menu Programator dla programów zewnętrznych.
- Realizacja U-5 (2026-12-04): silnik `updi` (`memories/updi.py`; tinyAVR 0/1/2, megaAVR 0, kontroler NVM w wersji 0, kasowanie układu zablokowanego) z profilem `avr-updi` oraz silnik `msp430-bsl` (`memories/msp430_bsl.py`; bootloader FRAM według SLAU550, sekwencja wejścia TEST/RST, hasło wysyłane wyłącznie znane — po własnym kasowaniu albo z wektorów pliku) z profilem `msp430-bsl`; obsługa plików TI-TXT. Bez odczytu MSP430 (nieznane hasło grozi kasowaniem FRAM) i bez EEPROM/bezpieczników AVR.
- U-6 (wirtualny port COM przez com0com) odłożony poza v1.x: most RFC 2217 (U-4) obsługuje narzędzia z obsługą adresów `rfc2217://` (esptool, pyserial, terminale), a com0com wymaga sterownika jądra, uprawnień administratora i testu podpisu na Windows 11 (ADR 0015, wariant 6). Powrót do kroku po zgłoszeniu narzędzia bez obsługi RFC 2217 i po teście instalacji sterownika.
