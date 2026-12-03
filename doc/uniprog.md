# Uniprog

**Uniwersalny programator FT232H na Tag-Connect: JTAG, SWD, SPI i I2C.**

Specyfikacja sprzętu Uniprog (płytka rev A): wymagania, połączenia pin po pinie, mapa GPIO, tryby pracy, BOM, wytyczne PCB i konfiguracje narzędzi. Schemat i PCB w `pcb/` są z nią zgodne; pliki produkcyjne w `prod/`. Programator JTAG / SWD / SPI na bazie FT232H (MPSSE), z wyjściem na Tag-Connect TC2030 (6 pin) i TC2050 (10 pin), oraz osobny port I2C do pamięci EEPROM. Na złączach Tag-Connect pin VREF nie zasila targetu, tylko ustala poziomy logiczne (1.1–5.5 V). Port I2C może zasilać pamięć z programatora; zasilanie, podciągnięcia i linia WP są sterowane programowo, płytka nie ma przełączników ani zworek. Bez portu szeregowego, bez SWO.

Obsługa odbywa się przez program konfiguracyjny (rozdz. 17.7): użytkownik wybiera rodzaj układu docelowego, program ustawia tryb programatora, wskazuje złącze i pinout, uruchamia właściwe narzędzie.

> Konwencja w dokumencie: `[HW]` oznacza wartość do potwierdzenia na zmontowanej płytce; wartości z datasheetów mają podane źródło (DS z numerem tabeli lub rozdziału). Nazwy netów są pisane `MONOSPACE` i obowiązują w schemacie. Dokumentacja producentów (datasheety, rysunki kabli): rozdz. 21. Decyzje projektowe z uzasadnieniem: `doc/adr/`.
>
> Ten sam element może występować w kilku rozdziałach (np. rezystor na pinie FT232H w rozdz. 5.4 i 13). Tabele połączeń pin po pinie (rozdz. 5, 7, 8, 9, 10) są kompletne dla swojego układu; gdy szczegół lub uzasadnienie znajduje się w innym rozdziale, tabela podaje odsyłacz. Przy rozbieżności obowiązuje tabela pin po pinie, a rozbieżność jest błędem dokumentu.

---

## Spis treści

1. Cele i zakres
2. Pinouty złączy targetu
3. Architektura i schemat blokowy
4. Zasilanie
5. FT232H: połączenia pin po pinie
6. EEPROM konfiguracyjny FT232H
7. Mux trybu (SN74CBTLV3257)
8. Translatory poziomów (SN74LXC1T45)
9. Port I2C (TCA9617A)
10. Detekcja napięć i LED
11. Złącza i ochrona ESD
12. Lista netów
13. Mapa GPIO i stany domyślne
14. Tryby pracy (stany sterujące)
15. BOM
16. Wytyczne PCB
17. Oprogramowanie i konfiguracje
18. Uruchomienie i testy
19. Wymagania dla płytek targetu
20. Otwarte punkty
21. Dokumentacja producentów

---

## 1. Cele i zakres

| Wymaganie | Rozwiązanie |
|---|---|
| Wsteczna kompatybilność z pinoutem ST-LINK V3 na TC2030 | Pinout 6-pin w trybie SWD identyczny z obecnym (przetestowana płytka) |
| ARM (SWD, JTAG) | OpenOCD, sterownik `ftdi` |
| FPGA (JTAG) | openFPGALoader, kabel `ft232` |
| Pamięci SPI NOR | implementacja wbudowana (pyftdi); flashrom od v1.x we własnym buildzie z `type=uniprog` (ADR 0014) |
| Pamięci I2C EEPROM (24Cxx) | pyftdi (MPSSE I2C), osobne złącze J4 |
| Wielonapięciowość Tag-Connect 1.1–5.5 V | Translatory z VCCB = VREF z targetu |
| Wielonapięciowość I2C 0.8–3.3 V | Bufor TCA9617A, VCCA = zasilanie pamięci |
| Zasilanie pamięci I2C | klucz sterowany programowo, blokowany przy obecnym zasilaniu z targetu |
| Przypadki, w których 6 pinów nie wystarcza | Wariant TC2050 (10 pin) |
| Zasilanie programatora | USB-C, bus powered |
| Obsługa | program konfiguracyjny: wybór celu, ustawienie trybu, instrukcja podłączenia, uruchomienie narzędzia |
| Brak elementów konfigurowanych ręcznie | wszystkie ustawienia przez GPIO FT232H; brak przełączników i zworek |

UART (bootloadery ESP, STM32, AVR UPDI, MSP430 BSL, terminal): od v1.x, tor odbioru przez R59 i transport programowy na MPSSE (ADR 0015).

Poza zakresem: SWO, zasilanie targetu przez Tag-Connect, I2C 5 V.

---

## 2. Pinouty złączy targetu

Kable Tag-Connect TC2030-IDC-NL i TC2050-IDC-NL mają mapowanie 1:1: pin n stopki Tag-Connect = pin n wtyku IDC (rysunki producenta TC2030-IDC-NL i TC2050-IDC-NL, rozdz. 21). Numery pinów w tabelach poniżej obowiązują więc jednocześnie na złączu programatora i na stopce Tag-Connect płytki targetu.

### 2.1 6-pin (TC2030), pinout z przetestowanej płytki ST-LINK V3

| Pin | SWD | JTAG | SPI | UART | Net (strona programatora) |
|---|---|---|---|---|---|
| 1 | VREF | VREF | VREF | VREF | `VREF_IN` |
| 2 | SWDIO | TMS | CS# | – | `TGT_DIO` |
| 3 | nRESET | TDI | MOSI | – | `TGT_P3` |
| 4 | SWO (nieużywany) | TDO | MISO | RXD | `TGT_TDO` |
| 5 | GND | GND | GND | GND | `GND` |
| 6 | SWCLK | TCK | SCK | TXD | `TGT_CLK` |

- Pary SWDIO/TMS, SWCLK/TCK i SWO/TDO pokrywają się z ARM SWJ-DP.
- JTAG i SPI mają identyczne mapowanie MPSSE (TCK=SCK, TDI=MOSI, TDO=MISO, TMS=CS). Programator przełącza tylko tryb SWD ↔ (JTAG/SPI).
- UART (ADR 0015, ADR 0016): TXD — wyjście programatora do wejścia RX targetu, RXD — wejście programatora z wyjścia TX targetu. Podłączenie przewodami do listwy J1/J2 (Custom), nie kablem Tag-Connect. Na złączu 6-pin brak linii sterujących: wejście do bootloadera targetu ręcznie. W transporcie sprzętowym (R59) odbierane dane pojawiają się także na pinie 3 (echo RX, ADR 0016) — pin pozostaje niepodłączony.
- **Pin 3 decyduje się na etapie projektu PCB targetu:** na płytkach SWD jest nRESET, na płytkach JTAG/SPI jest TDI/MOSI.
- Stopka TC2030 (widok od strony elementów, rysunek TC2030-IDC-NL-FP): górny rząd 2-4-6, dolny 1-3-5, pin 1 naprzeciw pinu 2; jeden otwór ustalający z lewej, dwa z prawej.

### 2.2 10-pin (TC2050), układ sygnałów ARM Cortex Debug 10-pin

| Pin | SWD | JTAG | SPI | UART | Net |
|---|---|---|---|---|---|
| 1 | VREF | VREF | VREF | VREF | `VREF_IN` |
| 2 | SWDIO | TMS | CS# | – | `TGT_DIO` |
| 3 | GND | GND | GND | GND | `GND` |
| 4 | SWCLK | TCK | SCK | TXD | `TGT_CLK` |
| 5 | GND | GND | GND | GND | `GND` |
| 6 | SWO (nieużywany) | TDO | MISO | RXD | `TGT_TDO` |
| 7 | AUX | AUX | AUX | AUX | `TGT_AUX` |
| 8 | – | TDI | MOSI | – | `TGT_TDI` |
| 9 | GND | GND | GND | GND | `GND` |
| 10 | nRESET | nRESET | RST hosta | nRESET | `TGT_RST` |

- **Pin 10** jest uniwersalnym resetem open-drain: NRST MCU, PROGRAM_B (Xilinx), CRESET_B (Lattice), nCONFIG (Altera), RECONFIG_N (Gowin).
- **Pin 7 (AUX)** jest push-pull, kierunek konfigurowalny: BOOT0, WP#, CDONE (odczyt), JTAGSEL_N (Gowin). W standardzie ARM to KEY; kabel TC2050-IDC-NL wyprowadza go normalnie.
- UART na złączu 10-pin: pin 7 (AUX) i pin 10 (nRESET) wykonują sekwencje wejścia do bootloadera (BOOT0, GPIO0, TEST — `app/src/uniprog/core/uart_entry.py`); w transporcie sprzętowym echo RX pojawia się na pinie 8 (ADR 0016) — pin pozostaje niepodłączony.
- Stopka TC2050: piny 1–5 w jednym rzędzie, 6–10 w drugim w kolejności odwrotnej (pin 1 naprzeciw pinu 10). Numeracja różni się od numeracji złącza IDC (nieparzyste/parzyste), ale kabel mapuje numery 1:1.

### 2.3 Kiedy potrzebny jest 10-pin

| Przypadek | Brakuje w 6-pin |
|---|---|
| JTAG z resetem | nRESET |
| SPI flash współdzielony z FPGA/MCU | reset hosta |
| iCE40 (brak JTAG) | CRESET_B |
| STM32 z wymuszeniem BOOT0 | BOOT0 |

### 2.4 Port I2C (J4), pinout pamięci 24Cxx w SOIC-8

Złącze 2×4, 2.54 mm z numeracją pinów taką jak w obudowie SOIC-8 pamięci 24Cxx. Pasuje do typowych kabli klipsów SOIC-8 i adapterów z podstawką.

| Pin J4 | Sygnał | Net | Po stronie programatora |
|---|---|---|---|
| 1 | A0 | `I2C_A0` | 10 kΩ do GND |
| 2 | A1 | `I2C_A1` | 10 kΩ do GND |
| 3 | A2 | `I2C_A2` | 10 kΩ do GND |
| 4 | GND | `GND` | – |
| 5 | SDA | `I2C_SDA` | TCA9617A SDAA, pull-up 4.7 kΩ do `I2C_VCC` |
| 6 | SCL | `I2C_SCL` | TCA9617A SCLA, pull-up 4.7 kΩ do `I2C_VCC` |
| 7 | WP | `I2C_WP` | 100 kΩ do GND, programowe wymuszenie stanu niskiego (Q3) |
| 8 | VCC | `I2C_VCC` | zasilanie pamięci: z targetu albo z programatora (Q1) |

Rezystory 10 kΩ na A0–A2 dają adres 0x50 dla pamięci w klipsie lub podstawce. Przy programowaniu w układzie adresy wymusza płytka targetu, a 10 kΩ tylko ją lekko obciąża.

---

## 3. Architektura i schemat blokowy

```
USB-C ─ PTC ─ FB ─ 5V_USB ─┬─ FT232H VREGIN ─ (VCCD) 3V3_FT ─┬─ FT232H VCCIO, VPHY, VPLL
  │                        │                                 └─ 93LC56B
  └─ USBLC6 ─ DP/DM ─ FT   └─ LDO 3V3 ─┬─ SN74CBTLV3257
                                       ├─ VCCA translatorów, VCCB TCA9617A
                                       ├─ komparatory VREF / I2C_VCC, LED
                                       └─ PTC ─ Q1 (I2C_PWR_EN) ─ Schottky ─ I2C_VCC

FT232H                               MUX (S=MODE_SWD)          TRANSLATORY (VCCB=VREF)
ADBUS0 MP_TCK ──┬─────────────────────────────────────────────► U6 ──► TGT_CLK  (J1.6, J2.4)
                └───────────────────────────────► IC1.SCLB  (I2C, SCL)
ADBUS1 MP_TDI ──┬─────────────────────────────────────────────► U9 ──► TGT_TDI  (J2.8)
                ├──► ch3.B1 ─┐
                │            └─ ch3.A = P3_A ─────────────────► U12 ◄─► TGT_P3   (J1.3)
RST_A6 ─────────┼──► ch3.B2 ─┘
                └─ 330Ω ─ SWDIO_OUT ─► ch1.B2 ─┐
ADBUS3 MP_TMS ────────────────────────► ch1.B1 ─┴─ ch1.A = DIO_A ─► U7 ◄─► TGT_DIO (J1.2, J2.2)
                                                       └──────► IC1.SDAB  (I2C, SDA)
ADBUS2 MP_TDO ─ 330Ω ─ TDO_MUX ◄── ch2.A ── ch2.B1 = TDO_A ◄──── U8 ◄── TGT_TDO  (J1.4, J2.6)
                                        └── ch2.B2 = DIO_A
RST_A10 ──────────────────────────────────────────────────────► U10 ◄─► TGT_RST  (J2.10)
ACBUS1 AUX_DATA ─ 1k ─ AUX_A ─────────────────────────────────► U11 ◄─► TGT_AUX  (J2.7)
ADBUS7 I2C_EN ───────────────────────────► IC1.EN
IC1 (TCA9617A): SCLA/SDAA ◄─► I2C_SCL / I2C_SDA (J4), VCCA = I2C_VCC, VCCB = 3V3
ACBUS6 I2C_PWR_EN ─► Q2 ─► Q1 (klucz I2C_VCC)      ACBUS7 I2C_WP_LO ─► Q3 ─► I2C_WP
IC2A: VREF/2 > 0.43 V ─► VREF_OK (ACBUS4)           IC2B: I2C_VCC/2 > 0.29 V ─► I2C_VCC_OK (ACBUS5)
```

**Jak działa I2C na wspólnych pinach MPSSE:** silnik I2C w FT232H wymaga SCL na ADBUS0 oraz SDA na zwartych ADBUS1 (wyjście) i ADBUS2 (wejście). Ustawienie `MODE_SWD = 1` robi to samo co w SWD: ADBUS1 przez 330 Ω trafia na węzeł `DIO_A`, a ADBUS2 czyta `DIO_A` przez mux. Do tego węzła podłączony jest SDAB bufora TCA9617A. Bufor jest aktywny tylko przy `I2C_EN = 1`. W pozostałych trybach jego wyprowadzenia B są w Hi-Z.

---

## 4. Zasilanie

### 4.1 Koncepcja

Konfiguracja zasilania FT232H odpowiada przykładowi „Bus Powered Configuration Example 1” z datasheetu (rys. 6.1): VREGIN = 5 V z USB, wewnętrzny regulator FT232H wytwarza 3.3 V na pinie VCCD (wyjście), które zasila VCCIO, VPHY i VPLL tego układu (szyna `3V3_FT`). Pozostała logika programatora jest zasilana z zewnętrznego LDO (szyna `3V3`). Uzasadnienie: ADR 0001.

Obie szyny mają to samo napięcie nominalne. Piny I/O FT232H tolerują 5 V, więc niewielka różnica napięć i kolejność narastania szyn nie powodują przepływu prądu między nimi.

### 4.2 Tor zasilania

| Element | Ref | Wartość / część | Uwagi |
|---|---|---|---|
| Złącze USB | J3 | USB-C 16-pin (USB 2.0) | |
| Rezystory CC | R4, R5 | 5.1 kΩ do GND | CC1, CC2 |
| SBU1, SBU2 | – | niepodłączone | używane wyłącznie w trybach alternatywnych i akcesoriach USB-C; urządzenie USB 2.0 pozostawia je otwarte |
| Bezpiecznik | F1 | PTC 500 mA, 1206 | VBUS → `VBUS_F` |
| Ferryt | FB1 | 600 Ω @100 MHz, ≥ 1 A, 0603 | `VBUS_F` → `5V_USB` |
| Bulk 5 V | C1, C2 | 10 µF + 100 nF | przy LDO |
| LDO | U2 | TLV75533PDBVR (500 mA) | `5V_USB` → `3V3` |
| Wyjście LDO | C4, C5 | 10 µF + 100 nF | |
| Ekran USB | R6, C3 | 1 MΩ ‖ 4.7 nF do GND | SHIELD |
| VREGIN FT232H | C6, C7 | 4.7 µF + 100 nF | `5V_USB` |
| VCCD FT232H (wyjście 3.3 V) | C8, C9 | 4.7 µF + 100 nF | szyna `3V3_FT` |

### 4.3 Zasilanie pamięci I2C (`I2C_VCC`)

Tor: `3V3` → F2 (PTC 200 mA) → Q1 (P-MOSFET, klucz) → `I2C_PWR_SW` → D4 (Schottky) → `I2C_VCC`.

| Element | Ref | Wartość / część | Funkcja |
|---|---|---|---|
| Bezpiecznik | F2 | PTC 200 mA, 0805/1206 | ograniczenie prądu przy zwarciu na klipsie lub zasilaniu całej płytki |
| Klucz | Q1 | AO3401A (P-MOSFET, SOT-23) | source = wyjście F2, drain = `I2C_PWR_SW` |
| Pull-up bramki | R27 | 100 kΩ, bramka Q1 → source Q1 | Q1 wyłączony domyślnie |
| Sterowanie | Q2 | 2N7002 (SOT-23) | bramka = `I2C_PWR_EN` (ACBUS6), drain → bramka Q1 |
| Dioda | D4 | BAT54WS / PMEG2010 | blokuje prąd z targetu do `3V3` |
| LED | D5 + R15 | 1 kΩ z `I2C_PWR_SW` do GND | świeci, gdy programator zasila pamięć |
| Odsprzęganie | C24, C23 | 1 µF + 100 nF na `I2C_VCC` przy IC1 | |

Zasady:
- `I2C_PWR_EN` ma pull-down R25 4.7 kΩ: bez oprogramowania klucz jest wyłączony.
- Przed włączeniem klucza oprogramowanie sprawdza `I2C_VCC_OK` (rozdz. 10). Stan wysoki oznacza zasilanie z targetu; klucz pozostaje wtedy wyłączony. Wymuszenie 3.0 V na szynie targetu 1.8 V jest w ten sposób blokowane programowo.
- Napięcie wyjściowe ok. 3.0–3.1 V wystarcza pamięciom 24Cxx (zwykle 1.7–5.5 V).
- D5 jest zasilana sprzed D4, więc nie pobiera prądu z targetu i świeci wyłącznie przy zasilaniu z programatora.

### 4.4 Budżet prądowy (orientacyjnie)

| Odbiornik | Prąd |
|---|---|
| FT232H: regulator + PHY (HS) | 52 mA + do 60 mA (DS tab. 5.2, 5.4) |
| EEPROM, mux, komparator, TCA9617A | < 10 mA |
| VCCA 7× LXC1T45 | µA (statycznie) |
| LED ×4 | ok. 6 mA |
| Pamięć I2C zasilana z programatora | do 200 mA (limit F2) |
| **Razem** | **< 350 mA** |

Prąd VCCB translatorów pobierany jest z targetu przez VREF: µA statycznie, pojedyncze mA przy taktowaniu.

---

## 5. FT232H: połączenia pin po pinie

Obudowa FT232HL (LQFP-48). Numery pinów według DS_FT232H v1.81, rys. 3.1 i tab. 3.1–3.4.

### 5.1 Zasilanie i masa

| Pin | Nr | Połączenie | Odsprzęganie |
|---|---|---|---|
| VREGIN | 40 | `5V_USB` | C6 4.7 µF + C7 100 nF (te same co w rozdz. 4.2) |
| VCCD | 39 | wyjście 3.3 V → szyna `3V3_FT` | C8 4.7 µF + C9 100 nF (te same co w rozdz. 4.2) |
| VCCIO | 12, 24, 46 | `3V3_FT` (wszystkie trzy piny obowiązkowo) | 100 nF przy każdym pinie |
| VPHY | 3 | `3V3_FT` przez ferryt FB2 600 Ω | 100 nF (+ 4.7 µF opcjonalnie, DNP) |
| VPLL | 8 | `3V3_FT` przez ferryt FB3 600 Ω | 100 nF (+ 4.7 µF opcjonalnie, DNP) |
| VCCA | 37 | wyjście 1.8 V, bez obciążenia | 100 nF |
| VCORE | 38 | wyjście 1.8 V, bez obciążenia | 100 nF |
| AGND | 4, 9, 41 | `GND` (wspólna płaszczyzna, przelotka przy pinie) | – |
| GND | 10, 11, 22, 23, 35, 36, 47, 48 | `GND` | – |

### 5.2 USB, zegar, referencja

| Pin | Nr | Połączenie | Uwagi |
|---|---|---|---|
| DM | 6 | USB D− (oba piny D− złącza USB-C zwarte) | bez rezystorów szeregowych, różnicowo 90 Ω |
| DP | 7 | USB D+ (oba piny D+ zwarte) | jw. |
| REF | 5 | 12 kΩ 1 % do AGND (R13) | DS tab. 3.2 |
| XCSI (OSCI) | 1 | kwarc 12 MHz Y1 + C20 do GND | |
| XCSO (OSCO) | 2 | kwarc 12 MHz Y1 + C21 do GND | |
| RESET# | 34 | 10 kΩ do `3V3_FT` (R14) | |
| TEST | 42 | `GND` bezpośrednio | |

**Kwarc:** YXC X322512MSB4SI (LCSC C9002): 12 MHz, fundamentalny, równoległy, SMD 3225-4P, CL = 20 pF, tolerancja ±10 ppm, stabilność ±20 ppm (łącznie ±30 ppm, wymaganie DS tab. 6.1), ESR ≤ 80 Ω. Pojemności C20 = C21 = 2·(CL − Cstray); dla CL = 20 pF i Cstray ≈ 5 pF wychodzi 30 pF: FH 0402CG300J500NT (C0G, LCSC C1570). Kwarc o CL = 20 pF jest mniej czuły na niepewność pojemności pasożytniczej niż wariant 12 pF, co pozwala zmieścić się w ±30 ppm. Piny 2 i 4 obudowy 3225-4P do GND.

**ESD USB:** USBLC6-2SC6 (U3) na DP/DM, bezpośrednio za punktem zwarcia par pinów D+/D− złącza, przed jakimkolwiek odgałęzieniem do FT232H. Pin 5 (VBUS) U3 do `VBUS_F` (za F1): impuls ESD trwa nanosekundy, więc rezystancja PTC nie ogranicza skuteczności, a uszkodzenie U3 w stanie zwarcia wyzwala F1 zamiast obciążać port hosta. F1 leży tuż przy złączu, więc węzeł `VBUS_F` pozostaje blisko U3. Pin 2 (GND) przelotką bezpośrednio do płaszczyzny GND.

### 5.3 EEPROM (szczegóły w rozdziale 6)

| Pin | Nr | Połączenie |
|---|---|---|
| EECS | 45 | U4.CS |
| EECLK | 44 | U4.CLK |
| EEDATA | 43 | U4.DI bezpośrednio, U4.DO przez 2.2 kΩ (R7) |

### 5.4 Interfejs MPSSE i GPIO

Tabela obejmuje wszystkie elementy dołączone do pinów ADBUS/ACBUS. Mapa bitów i zachowanie narzędzi: rozdz. 13.

| Pin FT232H | Nr | Net | Kierunek | Element szeregowy / dokąd | Rezystor podciągający (stan domyślny, rozdz. 13) |
|---|---|---|---|---|---|
| ADBUS0 | 13 | `MP_TCK` | out | U6.A, IC1.SCLB | R16 10 kΩ do `3V3` (pull-up SCL strony B IC1, rozdz. 9) |
| ADBUS1 | 14 | `MP_TDI` | out | U9.A, MUX ch3.B1; R10 330 Ω → `SWDIO_OUT` → MUX ch1.B2; R59 4.7 kΩ ↔ `TDO_A` (RXD w trybie UART, ADR 0015) | – |
| ADBUS2 | 15 | `MP_TDO` | in | R9 330 Ω → `TDO_MUX` → MUX ch2.A | – |
| ADBUS3 | 16 | `MP_TMS` | out | MUX ch1.B1 | – |
| ADBUS4 | 17 | `DIO_DIR` | out | U7.DIR | R18 10 kΩ do `3V3` |
| ADBUS5 | 18 | `J1P3_DIR` | out | U12.DIR | R19 10 kΩ do `3V3` |
| ADBUS6 | 19 | `RST10_DIR` | out | U10.DIR | R20 4.7 kΩ do GND |
| ADBUS7 | 20 | `I2C_EN` | out | IC1.EN | R21 4.7 kΩ do GND |
| ACBUS0 | 21 | `MODE_SWD` | out | MUX.S | R22 4.7 kΩ do GND |
| ACBUS1 | 25 | `AUX_DATA` | io | R11 1 kΩ → `AUX_A` → U11.A | R23 4.7 kΩ do GND, po stronie FT232H (przed R11) |
| ACBUS2 | 26 | `AUX_DIR` | out | U11.DIR | R24 4.7 kΩ do GND |
| ACBUS3 | 27 | `LED_ACT` | out | R12 1 kΩ → LED D1 → GND | – |
| ACBUS4 | 28 | `VREF_OK` | in | R45 1 kΩ ← `VREF_CMP` (wyjście IC2A, rozdz. 10) | – (sterowany przez komparator) |
| ACBUS5 | 29 | `I2C_VCC_OK` | in | R50 1 kΩ ← `I2C_VCC_CMP` (wyjście IC2B, rozdz. 10) | – (sterowany przez komparator) |
| ACBUS6 | 30 | `I2C_PWR_EN` | out | bramka Q2 (klucz `I2C_VCC`, rozdz. 4.3) | R25 4.7 kΩ do GND |
| ACBUS7 | 31 | `I2C_WP_LO` | out | bramka Q3 (wymuszenie WP = 0, rozdz. 9) | R26 4.7 kΩ do GND |
| ACBUS8, ACBUS9 | 32, 33 | NC | – | nieużywane (poza MPSSE, tylko CBUS bit-bang) | – |

**Szyna rezystorów podciągających:** wszystkie pull-upy linii GPIO są podłączone do `3V3` (wyjście LDO U2), ponieważ ustalają stan wejść układów zasilanych z `3V3` (mux, translatory, TCA9617A). Do `3V3_FT` podłączone są wyłącznie RESET# (R14) i EEPROM z pull-upem R17 (rozdz. 5.2, 6). Uzasadnienie podziału szyn: ADR 0001. Wartości rezystorów podciągających wynikają z wewnętrznych pull-upów FT232H (rozdz. 13).

Przydział ACBUS3 i ACBUS4 wynika z kabla `ft232` w openFPGALoader, który ustawia ACBUS0, ACBUS1 i ACBUS3 jako wyjścia o wartości 0, 0, 1 (rozdz. 13, ADR 0003). R9 ogranicza prąd kolizji ADBUS2 z wyjściem U8, gdy FT232H pracuje w trybie UART między sesjami narzędzi (rozdz. 6, ADR 0002).

---

## 6. EEPROM konfiguracyjny FT232H

93LC56BT-I/OT (2 kbit, organizacja 16-bit, SOT-23-6), zasilanie `3V3_FT`, 100 nF.

| Pin U4 | Połączenie |
|---|---|
| CS | FT232H EECS |
| CLK | FT232H EECLK |
| DI | FT232H EEDATA |
| DO | przez R7 2.2 kΩ do EEDATA, pull-up R17 10 kΩ do `3V3_FT` |
| VCC | `3V3_FT` |
| GND | `GND` |

EEPROM jest montowany obowiązkowo. Bez niego lub przy pustej pamięci układ zgłasza się z VID 0403 i PID 6014 bez opisu, a ustawienia z tabeli poniżej nie obowiązują. Pierwszy zapis: FT_PROG (urządzenie 0403:6014 ma domyślnie sterownik FTDI). Kolejne zmiany i odzyskanie konfiguracji: program konfiguracyjny (zapis całego obrazu wzorca z kopią poprzedniej zawartości i weryfikacją, ADR 0017) po instalacji WinUSB dla pary VID/PID Uniprog (ADR 0011, 0014); FT_PROG nie obsługuje urządzenia z VID 0x1209. Procedura pierwszego uruchomienia: [uruchomienie-rev-a.md](uruchomienie-rev-a.md).

Ustawienia EEPROM:

| Pole | Wartość | Powód |
|---|---|---|
| VID / PID | 0x1209 / 0x0001 (PID testowy pid.codes, bez rejestracji) | sterownik WinUSB przypisany wyłącznie do Uniprog, bez wpływu na inne urządzenia FT232H na komputerze (ADR 0014) |
| Manufacturer / Product | dowolny / `Uniprog` | wybór urządzenia po opisie (`ftdi device_desc`) |
| Serial | unikalny | wybór urządzenia przy kilku programatorach |
| Port | UART (RS232) | w trybie UART jedynymi wyjściami są ADBUS0 (TXD), ADBUS2 (RTS#), ADBUS4 (DTR#); ich skutki ograniczają R9 i pull-up `DIO_DIR`. Tryby FIFO sterują liniami ACBUS i całą szyną ADBUS (ADR 0002) |
| ACBUS0–6, ACBUS8–9 | TriSt-PU | wejścia; stany wymuszają rezystory zewnętrzne |
| Suspend on ACBUS7 low | wyłączone | ACBUS7 służy jako GPIOH7 (DS rozdz. 6.2) |
| Pull-down in suspend | wyłączone | stany pinów sterujących nie mogą się zmieniać w uśpieniu USB |
| Remote wakeup | wyłączone | ADBUS7 (RI#) jest ściągnięty do GND |
| Power | bus powered, max 500 mA | budżet z rozdz. 4.4 |
| Driver | D2XX (VCP wyłączony) | Windows nie tworzy portu COM, gdyby urządzenie zgłosiło się z PID obsługiwanym przez sterownik FTDI; dla pary Uniprog obowiązuje WinUSB (ADR 0011) |

Obraz zapisywany przez program (`ft_eeprom.build_image`) jest identyczny bajt w bajt z obrazem FT_PROG dla powyższych ustawień. Poza polami z tabeli obejmuje on bajty niewidoczne w FT_PROG i nieopisane w dokumentacji producenta: 0x1E = 0x56 (typ pamięci 93C56), 0x5C–0x5D = 0x02 0x03 i 0x8A = 0x48. Bajty 0x5C, 0x5D i 0x8A są obowiązkowe: obraz z wartościami 0x00 w tych miejscach (przy poprawnej sumie kontrolnej i pozostałych polach) podnosi napięcia wewnętrznych regulatorów FT232H do ok. 3.64 V na VCCD i 2.01 V na VCORE — powyżej zakresu pracy VCCIO (3.63 V) i VCORE (1.98 V), VCORE na granicy wartości maksymalnej 2.0 V (DS tab. 5.1, 5.2). Pomiar: płytka rev. A UP000001, [uruchomienie-rev-a.md](uruchomienie-rev-a.md), krok U2. Porównanie odczytu ze wzorcem obejmuje te bajty jako pole krytyczne.

!!! warning "Bajty 0x5C, 0x5D, 0x8A — znaczenie nieopisane"
    Producent nie opisuje tych bajtów (DS_FT232H, dokumentacja FT_PROG i D2XX), a FT_PROG nie pokazuje ich ani nie zapisuje w pliku XML. Zmiana napięć obu regulatorów o ten sam względny przyrost wskazuje na wspólne napięcie odniesienia, przypisanie wpływu do konkretnego bajtu nie jest jednak ustalone i nie jest badane doświadczalnie (ryzyko przekroczenia wartości maksymalnej VCORE). Obowiązuje zasada: wartości 0x5C–0x5D i 0x8A przepisywane bez zmian z obrazu FT_PROG; każde narzędzie zapisujące EEPROM (pyftdi, `ftdi_eeprom`, D2XX) wymaga sprawdzenia, czy zachowuje te bajty, a po każdym zapisie — pomiaru `3V3_FT` i VCORE po ponownym podłączeniu.

---

## 7. Mux trybu (SN74CBTLV3257, U5)

Zasilanie `3V3` + C28 100 nF. OE# na `GND` (mux zawsze aktywny). S = `MODE_SWD`. S = L łączy A z B1, S = H łączy A z B2 (DS tab. 7-1). Próg wejścia S: VIL = 0.8 V przy VCC 2.7–3.6 V (DS, Recommended Operating Conditions), stąd pull-down R22 4.7 kΩ na `MODE_SWD` wobec wewnętrznego pull-upu FT232H (min. 40 kΩ); element ujęty w rozdz. 5.4 i 13.

Pinout TSSOP-16: 1 S, 2 1B1, 3 1B2, 4 1A, 5 2B1, 6 2B2, 7 2A, 8 GND, 9 3A, 10 3B2, 11 3B1, 12 4A, 13 4B2, 14 4B1, 15 OE#, 16 VCC.

| Kanał | A (wspólny) | B1 (S=0, JTAG/SPI) | B2 (S=1, SWD / I2C) |
|---|---|---|---|
| ch1 | `DIO_A` (U7.A, IC1.SDAB) | `MP_TMS` | `SWDIO_OUT` (ADBUS1 przez 330 Ω) |
| ch2 | `TDO_MUX` (ADBUS2 przez R9) | `TDO_A` (U8.A) | `DIO_A` (SWDIO in / SDA in) |
| ch3 | `P3_A` (U12.A) | `MP_TDI` | `RST_A6` (10 kΩ do GND, R55) |
| ch4 | R43 10 kΩ do GND | NC | NC |

**R59 4.7 kΩ między `TDO_A` (pin 5, 2B1) a `MP_TDI` (pin 11, 3B1)** doprowadza sygnał od targetu (`TGT_TDO` → U8) do ADBUS1, czyli wejścia RXD FT232H w trybie UART. W trybach MPSSE ADBUS1 jest wyjściem, a `TDO_A` utrzymuje U8; obciążenie ≤ 0.7 mA nie zmienia odczytu TDO (ADR 0015). Rev. A: element dolutowany (płytka UP000001), poza schematem i PCB; kolejna rewizja: footprint 0603.

Rezystor 330 Ω (R10) to klasyczne rozwiązanie SWD na FTDI: gdy U7 jest w kierunku B→A, translator wygrywa z ADBUS1. W trybie I2C ten sam rezystor łączy wyjście SDA (ADBUS1) z węzłem SDA (`DIO_A`).

**Pull-up R57 10 kΩ z `DIO_A` do `3V3`** pełni rolę pull-upu SDA po stronie B bufora TCA9617A. W trybach JTAG/SWD nie przeszkadza, bo węzeł jest zawsze sterowany przeciwsobnie.

---

## 8. Translatory poziomów (SN74LXC1T45, U6–U12)

Pinout SOT-23-6 (DBV), DS tab. 5-1: 1 VCCA, 2 GND, 3 A, 4 B, 5 DIR, 6 VCCB.
- VCCA = `3V3`, VCCB = `VREF`, 100 nF na każdym zasilaniu.
- DIR = H oznacza kierunek A→B (do targetu). DIR = L oznacza B→A, czyli strona B jest wejściem w Hi-Z, ale strona A jest wtedy sterowana przez translator.
- DIR jest odniesiony do VCCA i ma wewnętrzny słaby pull-down. Rezystory zewnętrzne na netach DIR mają pierwszeństwo: R18 (`DIO_DIR`), R19 (`J1P3_DIR`), R20 (`RST10_DIR`), R24 (`AUX_DIR`) — rozdz. 5.4 i 13.
- Gdy VREF < 100 mV lub VREF jest odłączony, wszystkie I/O przechodzą w Hi-Z, a obwody Ioff-float nie pobierają prądu z linii (VCC isolation, DS rozdz. 8.3).
- Prąd wyjściowy ciągły: maks. ±50 mA (DS tab. 6.1).

| Ref | A | B (przez rezystor) | DIR | Funkcja |
|---|---|---|---|---|
| U6 | `MP_TCK` | R44 33 Ω → `TGT_CLK` | `3V3` (stale wyjście) | zegar |
| U7 | `DIO_A` | R48 33 Ω → `TGT_DIO` | `DIO_DIR` | TMS / CS / SWDIO |
| U8 | `TDO_A` | R49 33 Ω ← `TGT_TDO` | `GND` (stale wejście) | TDO / MISO |
| U9 | `MP_TDI` | R51 33 Ω → `TGT_TDI` | `3V3` (stale wyjście) | TDI / MOSI (10-pin) |
| U10 | `RST_A10` (10 kΩ do GND, R56) | R52 33 Ω → `TGT_RST` | `RST10_DIR` | reset open-drain (10-pin) |
| U11 | `AUX_A` | R53 33 Ω → `TGT_AUX` | `AUX_DIR` | AUX (10-pin) |
| U12 | `P3_A` | R54 220 Ω → `TGT_P3` | `J1P3_DIR` | TDI/MOSI lub nRESET (6-pin) |

- **U6 i U9 mają DIR na stałe w stanie wysokim.** Kierunek B→A sterowałby wtedy bezpośrednio wyjścia ADBUS0/ADBUS1 i powodował kolizję. Hi-Z na tych liniach zapewnia brak VREF.
- **Open-drain (U10, U12 w SWD):** strona A jest ściągnięta do GND przez 10 kΩ. DIR = H ciągnie linię do 0, DIR = L zwalnia ją (Hi-Z, pull-up na targecie).
- **Pull-up wejścia:** R58 100 kΩ z `TGT_TDO` do `VREF` (stan spoczynkowy MISO/TDO).
- **R54 = 220 Ω** ogranicza prąd kolizji na pinie 3 do ok. 15 mA przy 3.3 V i 25 mA przy 5 V (rozdz. 13, ADR 0004). Przy obciążeniu ok. 30 pF stała czasowa wynosi ok. 7 ns, co wystarcza dla TDI/MOSI do 15 MHz.

### Zasilanie VREF

| Element | Ref | Wartość |
|---|---|---|
| Rezystor szeregowy | R42 | 10 Ω, `VREF_IN` → `VREF` |
| Bulk | C27 | 1 µF |
| TVS | D2 | standoff 6 V (np. SMF6.0A) na `VREF_IN`, arkusz EXT_CONN |
| Odsprzęganie VCCB | C29, C31, C33, C35, C37, C39, C41 | 100 nF przy każdym translatorze |
| Odsprzęganie VCCA | C26, C30, C32, C34, C36, C38, C40 | 100 nF przy każdym translatorze |

---

## 9. Port I2C (TCA9617A, IC1)

TCA9617A to dwukanałowy bufor I2C z translacją poziomów i wejściem EN. Strona A pracuje od 0.8 do 5.5 V, strona B od 2.2 do 5.5 V, przy ograniczeniu VCCA ≤ VCCB. Obsługuje do 1 MHz (Fm+). Strona B ma static voltage offset: niski poziom wyjścia 0.48–0.58 V, a sygnał zewnętrzny jest rozpoznawany jako niski poniżej 0.4 V. Strona A steruje „twardym” zerem, próg wejścia 0.3·VCCA (DS tab. 5.5, rozdz. 6.1).

| Pin IC1 | Połączenie | Uwagi |
|---|---|---|
| 1 VCCA | `I2C_VCC` | 100 nF |
| 2 SCLA | R47 33 Ω → `I2C_SCL` (J4.6) | pull-up R28 4.7 kΩ do `I2C_VCC` |
| 3 SDAA | R46 33 Ω → `I2C_SDA` (J4.5) | pull-up R29 4.7 kΩ do `I2C_VCC` |
| 4 GND | `GND` | |
| 5 EN | `I2C_EN` (ADBUS7) | pull-down R21 4.7 kΩ; wewnętrzny słaby pull-up do VCCB |
| 6 SDAB | `DIO_A` | pull-up R57 10 kΩ do `3V3` |
| 7 SCLB | `MP_TCK` | pull-up R16 10 kΩ do `3V3` |
| 8 VCCB | `3V3` | 100 nF |

**Ograniczenia i uwagi:**
- **Zakres napięć I2C: 0.8–3.3 V**, bo VCCA ≤ VCCB i VCCB = 3.3 V. Targety I2C 5 V nie są obsługiwane funkcjonalnie. Wejścia I2C i EN tolerują 5.5 V (DS rozdz. 1), więc podłączenie takiego targetu nie uszkadza bufora.
- **FT232H steruje SDA/SCL w trybie open-drain** („drive zero”, polecenie MPSSE 0x9E). pyftdi włącza ten tryb dla SCL, SDA_O i SDA_I w `I2cController.configure()`.
- **Poziom niski od strony FT:** ADBUS1 przez 330 Ω przy pull-upie 10 kΩ daje ok. 0.11 V, poniżej progu 0.4 V strony B. Niski poziom wyjścia strony B (maks. 0.58 V) jest poniżej progu wejścia FT232H (VIL 0.8 V).
- Bez `I2C_VCC` (VCCA < 0.8 V) bufor nie steruje linii, nawet przy EN = 1; wyprowadzenia mają wtedy upływ ≤ 10 µA.
- EN zmieniać tylko przy bezczynnej magistrali (DS uwaga 5 do tab. 5.6).

### Podciągnięcia i WP

- **Pull-upy SDA i SCL (R29, R28, 4.7 kΩ do `I2C_VCC`) są zamontowane na stałe.** Równolegle z typowymi pull-upami płytki (2.2–10 kΩ) wypadkowa rezystancja nie schodzi poniżej ok. 1.5 kΩ, co przy 3.3 V daje ok. 2.2 mA, w granicy 3 mA dla Standard/Fast mode.
- **WP:** R30 100 kΩ do GND utrzymuje WP = 0 (zapis odblokowany) dla pamięci w klipsie lub podstawce. Gdy płytka targetu podciąga WP do VCC, oprogramowanie wymusza WP = 0 przez Q3 (2N7002) i R31 1 kΩ (`I2C_WP_LO = 1`). WP podłączony na stałe do VCC na płytce nie może zostać nadpisany; zapis jest wtedy niemożliwy z założenia konstrukcyjnego tej płytki.

---

## 10. Detekcja napięć i LED

**Komparator IC2:** TLV7032DDFR (dwukanałowy, push-pull, SOT-23-8, histereza wewnętrzna ok. 7 mV), zasilanie `3V3`. Pinout: 1 OUTA, 2 INA−, 3 INA+, 4 VEE, 5 INB+, 6 INB−, 7 OUTB, 8 VCC.

Napięcia progowe z dzielnika `3V3` → R33 100 kΩ → `VTH_A` → R35 5.1 kΩ → `VTH_B` → R34 10 kΩ → GND: `VTH_A` ≈ 0.43 V, `VTH_B` ≈ 0.29 V.

| Kanał | IN+ | IN− | Próg | Wyjście |
|---|---|---|---|---|
| IC2A | `VREF` przez R38/R39 = 100 kΩ/100 kΩ | `VTH_A` | VREF > ok. 0.87 V | OUTA = `VREF_CMP` → R45 1 kΩ → `VREF_OK` (ACBUS4); `VREF_CMP` → R40 1 kΩ → D7 → GND |
| IC2B | `I2C_VCC` przez R36/R37 = 100 kΩ/100 kΩ | `VTH_B` | I2C_VCC > ok. 0.57 V | OUTB = `I2C_VCC_CMP` → R50 1 kΩ → `I2C_VCC_OK` (ACBUS5) |

D7 jest zasilana z `VREF_CMP` (wyjście komparatora), a nie z `VREF_OK`, aby rezystor R45 nie ograniczał prądu diody i aby dioda świeciła niezależnie od stanu pinu FT232H.

- Dzielniki 1:2 utrzymują wejścia poniżej napięcia zasilania przy VREF do 5.5 V.
- Opcjonalna dodatkowa histereza IC2A: R41 1 MΩ z OUTA do INA+ (DNP).
- R45 i R50 ograniczają prąd, gdyby narzędzie ustawiło ACBUS4/ACBUS5 jako wyjścia.
- Próg IC2A leży poniżej minimalnego napięcia pracy translatorów (1.1 V); oprogramowanie traktuje `VREF_OK` jako „target podłączony”, a nie jako gwarancję poprawnego zakresu.

| LED | Kolor | Sterowanie |
|---|---|---|
| D6 PWR | czerwony | `3V3` → R32 1 kΩ |
| D1 ACT | żółty | ACBUS3 (`LED_ACT`) → R12 1 kΩ |
| D7 TARGET | żółtozielony (570 nm) | `VREF_CMP` (IC2A OUTA) → R40 1 kΩ |
| D5 I2C PWR | pomarańczowy | `I2C_PWR_SW` → R15 1 kΩ |

Diody AlGaInP o napięciu przewodzenia ok. 2.2–2.4 V; przy 3.3 V i 1 kΩ prąd wynosi ok. 1 mA, wystarczający dla diod sygnalizacyjnych. Diody niebieskie, białe i „szmaragdowo zielone” (InGaN, ok. 525 nm) mają napięcie przewodzenia ok. 3 V i przy 3.3 V świeciłyby słabo lub wcale; kolor zielony realizuje dioda żółtozielona (ok. 570 nm). Wszystkie cztery diody z jednej serii XINGLIGHT XL-1608 (0603), co wyrównuje jasność.

---

## 11. Złącza i ochrona ESD

| Ref | Złącze | Kabel / uwagi |
|---|---|---|
| J1 | 2×3, 2.54 mm, obudowane (box header) z wycięciem klucza | TC2030-IDC-NL, mapowanie 1:1 |
| J2 | 2×5, 2.54 mm, obudowane z wycięciem klucza | TC2050-IDC-NL, mapowanie 1:1 |
| J3 | USB-C 16-pin | |
| J4 | 2×4, 2.54 mm, obudowane | kabel klipsa SOIC-8 / adapter z podstawką; mapowanie kabla `[HW]` |

Obudowy z kluczem wymuszają orientację wtyków IDC. Sitodruk: nazwa złącza, numer pinu 1, skrót pinoutu (J1: „TC2030 6-pin”, J2: „TC2050 10-pin”, J4: „I2C 24Cxx”).

**Połączenia J1 i J2:** `TGT_CLK`, `TGT_DIO` i `TGT_TDO` idą równolegle do obu złączy. W danej chwili używane jest tylko jedno złącze Tag-Connect.

**ESD:**
- 2× TPD4E05U06 (U13, U14) na netach `TGT_CLK`, `TGT_DIO`, `TGT_TDO`, `TGT_TDI`, `TGT_RST`, `TGT_AUX` i `TGT_P3`, przy złączach. Kanał ósmy zostaje wolny.
- Dwukanałowa ochrona (D3, np. PESD5V0S2BT) na `I2C_SDA` i `I2C_SCL` przy J4.

---

## 12. Lista netów

| Net | Opis |
|---|---|
| `VBUS`, `VBUS_F`, `5V_USB` | zasilanie USB przed i za PTC/ferrytem |
| `3V3_FT` | wyjście VCCD FT232H: VCCIO, VPHY, VPLL, EEPROM |
| `3V3` | wyjście LDO U2: logika programatora |
| `GND` | masa |
| `USB_DP`, `USB_DM` | USB HS |
| `MP_TCK`, `MP_TDI`, `MP_TDO`, `MP_TMS` | MPSSE ADBUS0–3 |
| `TDO_MUX` | ADBUS2 za rezystorem R9 330 Ω |
| `DIO_DIR`, `J1P3_DIR`, `RST10_DIR`, `I2C_EN` | sterowanie (ADBUS4–7) |
| `MODE_SWD`, `AUX_DATA`, `AUX_DIR`, `LED_ACT`, `VREF_OK`, `I2C_VCC_OK`, `I2C_PWR_EN`, `I2C_WP_LO` | ACBUS0–7 |
| `SWDIO_OUT` | ADBUS1 za rezystorem 330 Ω |
| `TDO_A` ↔ `MP_TDI` | połączone przez R59 4.7 kΩ (RXD w trybie UART, ADR 0015; rev. A dolutowany) |
| `DIO_A`, `TDO_A`, `P3_A`, `AUX_A`, `RST_A6`, `RST_A10` | strona A translatorów (`DIO_A` = też SDA strony B bufora I2C) |
| `TGT_CLK`, `TGT_DIO`, `TGT_TDO`, `TGT_TDI`, `TGT_RST`, `TGT_AUX`, `TGT_P3` | strona targetu Tag-Connect |
| `VREF_IN`, `VREF` | VREF z targetu, przed i za 10 Ω |
| `VTH_A`, `VTH_B` | napięcia progowe komparatora |
| `VREF_CMP`, `I2C_VCC_CMP` | wyjścia komparatora IC2A / IC2B przed rezystorami R45 / R50 |
| `I2C_VCC`, `I2C_SDA`, `I2C_SCL`, `I2C_WP`, `I2C_A0..A2` | port I2C (J4) |
| `I2C_PWR_SW` | wyjście klucza Q1 przed D4 |

---

## 13. Mapa GPIO i stany domyślne

GPIO sterujące translatorami są celowo na ADBUS4–7 (GPIOL0–3), bo tylko te linie da się ustawić z flashrom. Stan domyślny (FT232H w trybie UART między sesjami, ACBUS jako wejścia z pull-upem) wynika z rezystorów zewnętrznych i odpowiada trybowi JTAG/SPI z aktywnymi wyjściami, wyłączonym I2C i wyłączonym zasilaniem I2C. Dzięki temu openFPGALoader i flashrom działają bez wiedzy o płytce.

Wewnętrzne pull-upy FT232H mają 40–190 kΩ (DS tab. 5.3). Pull-downy 4.7 kΩ dają w najgorszym przypadku ok. 0.35 V, poniżej progów wejść sterowanych (VIL ≥ 0.7 V).

Rezystory z tabeli poniżej są tymi samymi elementami co w kolumnie „Rezystor podciągający” w rozdz. 5.4; pull-upy do `3V3`.

| Pin | Bit | Net | Rezystor | Stan domyślny |
|---|---|---|---|---|
| ADBUS0–3 | 0x000F | MPSSE | R16 pull-up na ADBUS0 | – |
| ADBUS4 | 0x0010 | `DIO_DIR` | R18 10 kΩ pull-up | U7 wyjście (TMS/CS) |
| ADBUS5 | 0x0020 | `J1P3_DIR` | R19 10 kΩ pull-up | U12 wyjście (TDI) |
| ADBUS6 | 0x0040 | `RST10_DIR` | R20 4.7 kΩ pull-down | reset zwolniony |
| ADBUS7 | 0x0080 | `I2C_EN` | R21 4.7 kΩ pull-down | bufor I2C wyłączony |
| ACBUS0 | 0x0100 | `MODE_SWD` | R22 4.7 kΩ pull-down | mux JTAG/SPI |
| ACBUS1 | 0x0200 | `AUX_DATA` | R23 4.7 kΩ pull-down | 0 |
| ACBUS2 | 0x0400 | `AUX_DIR` | R24 4.7 kΩ pull-down | U11 wejście |
| ACBUS3 | 0x0800 | `LED_ACT` | – | LED zgaszona |
| ACBUS4 | 0x1000 | `VREF_OK` | (wyjście IC2A) | wejście |
| ACBUS5 | 0x2000 | `I2C_VCC_OK` | (wyjście IC2B) | wejście |
| ACBUS6 | 0x4000 | `I2C_PWR_EN` | R25 4.7 kΩ pull-down | zasilanie I2C wyłączone |
| ACBUS7 | 0x8000 | `I2C_WP_LO` | R26 4.7 kΩ pull-down (+ wewn. pull-down) | WP niewymuszany |

### Zachowanie narzędzi wobec pinów

| Narzędzie | ADBUS (wartość / kierunek) | ACBUS (wartość / kierunek) | Skutek |
|---|---|---|---|
| openFPGALoader `-c ft232` | 0x08 / 0x0B | 0x08 / 0x0B | ACBUS0 = 0 (JTAG), ACBUS1 = 0 (przez 1 kΩ), ACBUS3 = 1 (LED świeci); ADBUS4–7 i pozostałe ACBUS z rezystorów |
| flashrom (v1.x, `type=uniprog`, ADR 0014) | CS=ADBUS3, kierunek 0x0B + `gpiolX` | nieużywane (wejścia) | stan domyślny + jawnie ustawione GPIOL |
| OpenOCD (rozdz. 17) | pełna kontrola | pełna kontrola | wg konfiguracji |
| pyftdi I2C (program) | ADBUS0–2 I2C, reszta GPIO | GPIO | wg rozdz. 14 |
| FT232H w trybie UART | TXD (ADBUS0) = 1, RTS# (ADBUS2) i DTR# (ADBUS4) = wyjścia | wejścia z pull-upem | R9 ogranicza kolizję ADBUS2 z U8; DTR# nieaktywny = 1 = stan pull-upu `DIO_DIR` |

**Pin 3 złącza 6-pin w stanie domyślnym:** U12 jest wyjściem, a `P3_A` = `MP_TDI` (stan wysoki z pull-upu wejścia RXD w trybie UART). Na płytce SWD pin 3 to nRESET, więc bezczynny programator z podłączonym kablem trzyma nRESET w stanie wysokim przez R54 = 220 Ω. Wciśnięcie przycisku reset na targecie daje prąd kolizji ok. 15 mA (3.3 V), dopuszczalny dla U12 (maks. ±50 mA) i typowego przycisku. OpenOCD po starcie przełącza pin 3 na open-drain. Wariant z pull-downem na `J1P3_DIR` jest wykluczony: U12 w kierunku B→A sterowałby wtedy `MP_TDI` przez mux ch3 przeciw wyjściu ADBUS1 (ADR 0004).

---

## 14. Tryby pracy (stany sterujące)

| Tryb | MODE_SWD | DIO_DIR | J1P3_DIR | RST10_DIR | I2C_EN | I2C_PWR_EN | I2C_WP_LO | Uwagi |
|---|---|---|---|---|---|---|---|---|
| JTAG / SPI (domyślny) | 0 | 1 | 1 | 0 / reset | 0 | 0 | 0 | stan po resecie bez oprogramowania |
| SWD | 1 | SWDIO_OE | reset (OD) | reset (OD) | 0 | 0 | 0 | sterowane przez OpenOCD |
| I2C | 1 | 1 | 0 | 0 | 1 | 0 / 1 | 0 / 1 | Tag-Connect odłączony (VREF = 0) |

- W trybie I2C linie Tag-Connect powtarzają przebiegi SCL i SDA, ale bez VREF translatory są w Hi-Z. Program konfiguracyjny odmawia pracy w trybie I2C przy `VREF_OK = 1`.
- `I2C_PWR_EN = 1` tylko przy `I2C_VCC_OK = 0` przed włączeniem (pamięć bez zasilania).
- `I2C_WP_LO = 1` tylko na czas zapisu.
- Wyjście z trybu I2C: `I2C_EN = 0`, `I2C_PWR_EN = 0`, `I2C_WP_LO = 0`, następnie `MODE_SWD = 0`, `DIO_DIR = 1`, `J1P3_DIR = 1` (stan domyślny), na końcu zwolnienie urządzenia.

---

## 15. BOM

Montaż ręczny. Numery LCSC mają charakter informacyjny (podane tam, gdzie sprawdzono zgodność MPN); dobór dostawców i zakup części odbywa się w ramach zamówienia zbiorczego (projekt Big Order 2026).

| Ref | Ilość | Część | Obudowa | LCSC |
|---|---|---|---|---|
| U1 | 1 | FT232HL | LQFP-48 | C51997 |
| U2 | 1 | TLV75533PDBVR | SOT-23-5 | C404027 |
| U3 | 1 | USBLC6-2SC6 | SOT-23-6 | – |
| U4 | 1 | 93LC56BT-I/OT | SOT-23-6 | C190271 |
| U5 | 1 | SN74CBTLV3257PWR | TSSOP-16 | – |
| U6–U12 | 7 | SN74LXC1T45DBVR | SOT-23-6 | – |
| U13, U14 | 2 | TPD4E05U06DQAR | USON-10 | – |
| IC1 | 1 | TCA9617ADGKR | VSSOP-8 | – |
| IC2 | 1 | TLV7032DDFR | SOT-23-8 | – |
| Q1 | 1 | AO3401A (P-MOSFET) | SOT-23 | – |
| Q2, Q3 | 2 | 2N7002 | SOT-23 | – |
| Y1 | 1 | Kwarc 12 MHz, CL 20 pF, ±10/±20 ppm (YXC X322512MSB4SI) | SMD3225-4P | C9002 |
| F1 | 1 | PTC 500 mA | 1206 | – |
| F2 | 1 | PTC 200 mA | 1206 | – |
| FB1 | 1 | Ferryt 600 Ω @100 MHz, ≥ 1 A | 0603 | – |
| FB2, FB3 | 2 | Ferryt 600 Ω @100 MHz | 0603 | – |
| D1 | 1 | LED żółty 590 nm (ACT), XL-1608UYC-06 | 0603 | C965802 |
| D2 | 1 | TVS jednokierunkowa, standoff 6 V (SMF6.0A) | SOD-123F (SMF) | – |
| D3 | 1 | PESD5V0S2BT (lub inna dwukanałowa ESD) | SOT-23 | – |
| D4 | 1 | Schottky BAT54WS | SOD-323 | – |
| D5 | 1 | LED pomarańczowy 605 nm (I2C PWR), XL-1608UOC-06 | 0603 | C965800 |
| D6 | 1 | LED czerwony 625 nm (PWR), XL-1608SURC-06 | 0603 | C965799 |
| D7 | 1 | LED żółtozielony 575 nm (TARGET), XL-1608SYGC-06 | 0603 | C965805 |
| J1 | 1 | Box header 2×3, 2.54 mm | THT | – |
| J2 | 1 | Box header 2×5, 2.54 mm | THT | – |
| J3 | 1 | USB-C 16-pin (HRO TYPE-C-31-M-12) | SMD | – |
| J4 | 1 | Box header 2×4, 2.54 mm | THT | – |
| R1, R2, R3, R14, R16, R17, R18, R19, R34, R43, R55, R56, R57 | 13 | 10 kΩ | 0603 | – |
| R20–R26, R28, R29 | 9 | 4.7 kΩ | 0603 | – |
| R27, R30, R33, R36, R37, R38, R39, R58 | 8 | 100 kΩ | 0603 | – |
| R59 | 1 | 4.7 kΩ (rev. A: dolutowany między U5.5 a U5.11, poza schematem; ADR 0015) | 0603 | – |
| R11, R12, R15, R31, R32, R40, R45, R50 | 8 | 1 kΩ | 0603 | – |
| R44, R46, R47, R48, R49, R51, R52, R53 | 8 | 33 Ω | 0603 | – |
| R9, R10 | 2 | 330 Ω | 0603 | – |
| R54 | 1 | 220 Ω | 0603 | – |
| R42 | 1 | 10 Ω | 0603 | – |
| R4, R5 | 2 | 5.1 kΩ (CC) | 0603 | – |
| R35 | 1 | 5.1 kΩ 1 % | 0603 | – |
| R13 | 1 | 12 kΩ 1 % | 0603 | – |
| R7 | 1 | 2.2 kΩ | 0603 | – |
| R6 | 1 | 1 MΩ | 1206 | – |
| R41 | 1 | 1 MΩ (DNP) | 0603 | – |
| C2, C5, C7, C9, C11, C13–C19, C22, C23, C25, C26, C28–C41 | 30 | 100 nF | 0603 | – |
| C1, C4 | 2 | 10 µF | 0603 | – |
| C6, C8 | 2 | 4.7 µF | 0603 | – |
| C10, C12 | 2 | 4.7 µF (DNP) | 0603 | – |
| C24, C27 | 2 | 1 µF | 0603 | – |
| C3 | 1 | 4.7 nF | 0603 | – |
| C20, C21 | 2 | 30 pF C0G 50 V (FH 0402CG300J500NT) | 0402 | C1570 |

Oznaczenia elementów odpowiadają schematowi (`pcb/`). Rezystory i kondensatory w obudowie 0603, z wyjątkiem C20/C21 (0402) i R6 (1206).

---

## 16. Wytyczne PCB

- **Stackup:** 4 warstwy, JLCPCB JLC04161H-7628 (1.6 mm): L1 sygnały, L2 GND (ciągła), L3 zasilanie (płaszczyzna `3V3`, ścieżki `3V3_FT` i `VREF_IN`), L4 sygnały z polem GND. `5V_USB` na warstwach zewnętrznych, aby nie dzielić płaszczyzny `3V3` pod FT232H. Rev A: ścieżka `VREF_IN` na L3 tworzy szczelinę w płaszczyźnie `3V3` pod J1/J2, przecinaną przez sygnały `TGT_*` na L4; przy prędkościach JTAG/SWD do kilkunastu MHz i polu GND na L4 akceptowalne. Typ warstw L2/L3 w ustawieniach stackupu: „power”.
- **Wymiary:** z zapasem na rozmieszczenie wszystkich elementów; elementy SMD po jednej stronie (montaż ręczny), złącza THT. Wymiary rev A: 88 × 32 mm, 3 otwory montażowe M2.5 (metalizowane, ⌀ 2.7 mm). Front gniazda USB-C wysunięty ok. 1 mm poza krawędź płytki pod ściankę obudowy.
- **USB:** para DP/DM o impedancji 90 Ω różnicowo na L1 nad L2; szerokość 0.30 mm, odstęp 0.20 mm (ok. 90 Ω z obliczenia polowego 2D dla JLC04161H-7628: prepreg 7628 0.2104 mm, εr 4.4, miedź 35 µm, maska 15 µm), klasa netów `USB`. Jak najkrótsza, bez przelotek. USBLC6 przy złączu, prowadzenie przelotowe przez pady: D+ wchodzi na pin 1 i wychodzi z pinu 6 (I/O1), D− wchodzi na pin 3 i wychodzi z pinu 4 (I/O2) — bez odgałęzień do diod.
- **Kwarc:** jak najbliżej XCSI/XCSO, masa pod spodem bez innych ścieżek. Rev A: ok. 5 mm od pinów (ścieżki 6.9/7.8 mm) ze względu na prowadzenie pozostałych ścieżek.
- **Odsprzęganie:** 100 nF przy każdym pinie zasilania FT232H. VCCA i VCORE mają własne kondensatory przy pinach. Ferryty FB2/FB3 i kondensatory VPHY/VPLL przy układzie. Rev A: kondensatory VPLL, VPHY, VCCD i VREGIN 3.5–5 mm od pinów ze względu na prowadzenie ścieżek; ocena przy uruchomieniu (rozdz. 18).
- **Translatory:** przy złączach (rev A: U6 `TCK` i U9 `TDI` przy FT232H ze względu na prowadzenie ścieżek). Strona B jak najkrótsza do J1/J2, rezystory szeregowe przy translatorach.
- **ESD:** diody bezpośrednio przy złączach, przed translatorami i buforem I2C (od strony złącza).
- **J1/J2:** linie wspólne (`TGT_CLK`, `TGT_DIO`, `TGT_TDO`) prowadzić w topologii gwiazdy od translatora, możliwie krótkie odgałęzienia.
- **I2C:** IC1 przy J4. Q1, F2, D4 przy J4.
- **Masa:** jedna płaszczyzna, AGND FT232H łączyć z nią przelotkami bezpośrednio przy pinach.
- **Sitodruk:** oznaczenia złączy, pin 1, skróty pinoutów, nazwy LED, numer rewizji.
- **Pady testowe:** brak (rev A: pojedynczy egzemplarz montowany ręcznie); pomiary na wyprowadzeniach kondensatorów odsprzęgających i złączy.

---

## 17. Oprogramowanie i konfiguracje

Pliki konfiguracyjne znajdują się w `fw/`; program konfiguracyjny generuje je z tej samej mapy GPIO (rozdz. 13). Konfiguracje poniżej są wzorcowe. VID/PID Uniprog: 0x1209:0x0001 (rozdz. 6, ADR 0014).

### 17.1 OpenOCD: SWD (`uniprog-swd.cfg`)

```tcl
adapter driver ftdi
ftdi vid_pid 0x1209 0x0001          ;# VID/PID Uniprog (ADR 0014)
ftdi device_desc "Uniprog"
ftdi channel 0
#                 value   direction
ftdi layout_init  0x0110  0xcdfb
ftdi layout_signal SWD_EN   -data 0x0100     ;# MODE_SWD -> mux na SWD
ftdi layout_signal SWDIO_OE -data 0x0010     ;# DIR U7
ftdi layout_signal nSRST    -oe   0x0060     ;# DIR U12 + U10, open-drain
ftdi layout_signal LED      -data 0x0800
transport select swd
adapter speed 4000
```

### 17.2 OpenOCD: JTAG (`uniprog-jtag.cfg`)

```tcl
adapter driver ftdi
ftdi vid_pid 0x1209 0x0001          ;# VID/PID Uniprog (ADR 0014)
ftdi device_desc "Uniprog"
ftdi channel 0
ftdi layout_init  0x0038  0xcdfb
ftdi layout_signal nSRST -oe 0x0040          ;# tylko 10-pin (U10)
ftdi layout_signal LED   -data 0x0800
transport select jtag
adapter speed 6000
```

Wyliczenie `layout_init`:
- **JTAG:** TMS=1 (0x08), DIO_DIR=1 (0x10), J1P3_DIR=1 (0x20), I2C_EN=0, czyli 0x0038.
- **SWD:** DIO_DIR=1 (0x10), MODE_SWD=1 (0x0100), czyli 0x0110.
- **Kierunek:** ADBUS0, 1, 3–7 wyjścia (0xFB); ACBUS0, 2, 3, 6, 7 wyjścia (0xCD), ACBUS1 wejście (brak kolizji z U11 w kierunku B→A), ACBUS4 i 5 wejścia.

**Sygnał `nSRST` z samą maską `-oe`:** w sterowniku `ftdi` (funkcja `ftdi_set_signal`) maska `-oe` różna od `-data` działa jak zewnętrzny pin OE: aktywacja resetu ustawia bity 0x0060 na 1 (DIR = H, translator ciągnie linię do 0), zwolnienie ustawia je na 0 (Hi-Z). Kierunek pinów FT232H się nie zmienia. Przy domyślnym `srst_open_drain` zwolnienie odpowiada stanowi `z`.

**AUX (BOOT0) w SWD/JTAG:** konfiguracja z linią AUX ustawia ACBUS1 jako wyjście (kierunek 0xCFFB) i definiuje `ftdi layout_signal AUX -data 0x0200 -oe 0x0400`; `ftdi set_signal AUX 1` wystawia stan wysoki, `z` przełącza U11 na wejście.

### 17.3 openFPGALoader (JTAG, 6- lub 10-pin)

```sh
openFPGALoader -c ft232 --vid 0x1209 --pid 0x0001 design.bit      # SRAM
openFPGALoader -c ft232 --vid 0x1209 --pid 0x0001 -f design.bit   # flash konfiguracyjny przez JTAG
```

Kabel `ft232` (wartości 0x08/0x0B na obu bajtach) z VID/PID nadpisanym opcjami `--vid` i `--pid` nie wymaga zmian w programatorze; stan pinów opisuje rozdz. 13. Kabel `uniprog` istnieje wyłącznie we własnym buildzie openFPGALoadera (ADR 0012, łatka `tools/openfpgaloader/patches/0001-cable-uniprog.patch`): VID/PID Uniprog, dolny bajt 0x38/0xFB (jak `layout_init` JTAG w OpenOCD), górny bajt 0x04/0xCF — `AUX_DIR = 1`, `AUX_DATA = 0`, więc pin 7 TC2050 (JTAGSEL_N w Gowin) pozostaje w stanie niskim przez całą operację.

```sh
openFPGALoader -c uniprog --usb-serial-num UP000001 -f design.fs   # Gowin z JTAGSEL_N = 0
```

### 17.4 flashrom (SPI, v1.x)

flashrom dobiera VID/PID wyłącznie przez parametr `type=` ze stałej tabeli, więc z parą Uniprog działa tylko własny build z łatką dodającą `type=uniprog` (ADR 0014). W v1 operacje SPI wykonuje implementacja wbudowana (pyftdi).

```sh
# 6-pin, samodzielny flash
flashrom -p ft2232_spi:type=uniprog,divisor=4 -r dump.bin

# 10-pin, flash przy FPGA/MCU: host trzymany w resecie (GPIOL2 = RST10_DIR)
flashrom -p ft2232_spi:type=uniprog,divisor=4,gpiol2=H -w image.bin
```

CS w `ft2232_spi` to domyślnie ADBUS3, zgodnie z pinoutem. Po zakończeniu flashrom przestawia wszystkie piny na wejścia, co przywraca stan domyślny.

### 17.5 iCE40 (10-pin)

- **Flash:** implementacja wbudowana SPI z `RST10_DIR = 1` (CRESET_B trzymany nisko); od v1.x także flashrom z `gpiol2=H`.
- **Bezpośrednie ładowanie SRAM:** mapowanie pinów jest inne niż w iceprog, więc ładowanie realizuje program konfiguracyjny (pyftdi): CRESET_B przez `RST10_DIR`, SS_B = CS# (ADBUS3) w stanie niskim przy zwolnieniu CRESET_B, bitstream i takty dodatkowe w jednej ramce, CDONE odczytywany przez AUX (dokumentacja programu, `pamieci.md` 2.3). Układ w trybie slave odbiera dane na SPI_SI — płytka musi prowadzić MOSI złącza na ten pin (przełączenie SI/SO względem okablowania dla pamięci flash).

### 17.6 I2C EEPROM (pyftdi, szkic)

```python
from pyftdi.ftdi import Ftdi
from pyftdi.i2c import I2cController

DIO_DIR, J1P3_DIR, RST10_DIR, I2C_EN = 1 << 4, 1 << 5, 1 << 6, 1 << 7
MODE_SWD, LED_ACT, VREF_OK, I2C_VCC_OK = 1 << 8, 1 << 11, 1 << 12, 1 << 13
I2C_PWR_EN, I2C_WP_LO = 1 << 14, 1 << 15
OUTPUTS = DIO_DIR | J1P3_DIR | RST10_DIR | I2C_EN | MODE_SWD | LED_ACT | I2C_PWR_EN | I2C_WP_LO
DEFAULT = DIO_DIR | J1P3_DIR

Ftdi.add_custom_vendor(0x1209, 'uniprog')                # VID/PID Uniprog (ADR 0014)
Ftdi.add_custom_product(0x1209, 0x0001, 'uniprog')

i2c = I2cController()
i2c.configure('ftdi://0x1209:0x0001/1', frequency=100e3)   # ADBUS0..2 used by I2C
gpio = i2c.get_gpio()
gpio.set_direction(OUTPUTS | VREF_OK | I2C_VCC_OK, OUTPUTS)

state = gpio.read()
if state & VREF_OK:
    raise RuntimeError('Tag-Connect cable attached, disconnect it before using J4')
powered_by_target = bool(state & I2C_VCC_OK)

mode = DIO_DIR | MODE_SWD | LED_ACT
if not powered_by_target:
    mode |= I2C_PWR_EN                                   # supply the memory from the programmer
gpio.write(mode)                                          # I2C_EN still 0
gpio.write(mode | I2C_EN)                                 # bus idle, enable the buffer

eep = i2c.get_port(0x50)
data = eep.exchange([0x00], 16)                           # 24C02: 1-byte address
# 24C32 and larger: eep.exchange([0x00, 0x00], 16)

gpio.write(mode)                                          # disable the buffer
gpio.write(DEFAULT)                                       # back to JTAG/SPI default
i2c.terminate()
```

Zapis stronami (8–64 B w zależności od pamięci) z odczekaniem tWR ok. 5 ms po każdej stronie albo pollingiem ACK; na czas zapisu `I2C_WP_LO = 1`.

### 17.7 Program konfiguracyjny

Program z graficznym interfejsem obsługuje cały programator. Funkcje wymagane:

- wykrycie programatora (opis `Uniprog`, numer seryjny) i odczyt `VREF_OK` / `I2C_VCC_OK`,
- wybór rodzaju celu (np. STM32 przez SWD, FPGA przez JTAG, SPI NOR, I2C EEPROM, iCE40) i wariantu złącza,
- instrukcja fizycznego podłączenia: złącze, rysunek pinoutu z nazwami sygnałów, wymagania wobec płytki targetu (rozdz. 19),
- ustawienie trybu programatora i uruchomienie właściwego narzędzia (OpenOCD, openFPGALoader, flashrom) z wygenerowaną konfiguracją albo obsługa I2C wbudowaną implementacją (pyftdi),
- zapis EEPROM FT232H (rozdz. 6) przy pierwszym uruchomieniu nowej płytki,
- testy uruchomieniowe z rozdz. 18 (GPIO, detekcja napięć).

Dokumentacja programu (wymagania, architektura, obsługa programatora, plan): [`app/index.md`](app/index.md); technologia i licencje: ADR 0007.

---

## 18. Uruchomienie i testy

1. **Zasilanie:** `5V_USB`, `3V3`, `3V3_FT`; pobór prądu bez enumeracji.
2. **Enumeracja USB:** urządzenie zgłasza się jako 0403:6014 (pusty EEPROM); zapis EEPROM w FT_PROG (rozdz. 6), ponowna enumeracja z VID/PID Uniprog i opisem „Uniprog”, instalacja WinUSB dla tej pary.
3. **GPIO bez targetu:** przełączanie `MODE_SWD`, DIR, `I2C_EN`, `I2C_PWR_EN`, `I2C_WP_LO` i LED, pomiar na stronie A i na Q1/Q3; `VREF_OK = 0`, `I2C_VCC_OK = 0`.
4. **Detekcja napięć:** zasilacz laboratoryjny na VREF i na J4.8; progi `VREF_OK` (ok. 0.87 V) i `I2C_VCC_OK` (ok. 0.57 V).
5. **Translatory:** VREF = 1.2, 1.8, 3.3, 5.0 V; poziomy na J1/J2 i Hi-Z przy DIR = L.
6. **VREF = 0 V:** brak napięcia na pinach złączy i brak upływu do VREF.
7. **Tryb UART między sesjami:** przy VREF = 3.3 V i `TGT_TDO` = 0 prąd przez R9 ≤ 10 mA.
8. **SWD:** płytka STM32 z obecnym pinoutem, OpenOCD `uniprog-swd.cfg`, odczyt IDCODE, reset, zapis flash.
9. **JTAG:** FPGA (np. ECP5 / Artix-7), `openFPGALoader -c ft232 --vid 0x1209 --pid 0x0001 --detect`; LED ACT świeci w trakcie pracy.
10. **SPI:** samodzielny W25Qxx, implementacja wbudowana: odczyt/zapis/weryfikacja.
11. **I2C, zasilanie z programatora:** 24C02 w klipsie, `I2C_PWR_EN = 1`, napięcie na J4.8 ok. 3.0 V, LED D5, skan adresów, odczyt i zapis.
12. **I2C, zasilanie z targetu:** płytka zasilana 1.8 V i 3.3 V, `I2C_VCC_OK = 1`, program nie włącza Q1; odczyt/zapis; WP podciągnięty na płytce i wymuszony przez Q3.
13. **Prędkość:** maksymalny stabilny zegar na kablu Tag-Connect przy 1.8 V.
14. **Po montażu R59 (ADR 0015):** powtórzenie pkt 3–12 (regresja), wykrycie R59 i kroki E1–E2 testu płytki, pętla zwrotna UART (zworka J1.6 ↔ J1.4, podłączenie Custom) przy VREF 1.8 / 3.3 / 5.0 V, poziom `DIO_DIR` i echo RX na J1.3 w sesji UART (ADR 0016).

---

## 19. Wymagania dla płytek targetu

- Pin 1 (VREF) podłączony do szyny I/O tego banku/układu, który jest programowany, a nie do dowolnego 3V3.
- **SWD:** pull-up na nRESET po stronie targetu (zwykle wewnętrzny w MCU).
- **JTAG:** pull-up 10 kΩ na TMS, pull-down na TCK (zalecenia producenta FPGA).
- **SPI:** pull-up na CS#, WP# i HOLD# po stronie targetu. W wariancie 10-pin reset hosta z pull-upem.
- **Pin 3 w 6-pin:** jednoznacznie albo nRESET (płytka SWD), albo TDI/MOSI (płytka JTAG/SPI). Opisać na sitodruku.
- **I2C w układzie:** szyna I2C pamięci zasilana z 0.8–3.3 V. Inne urządzenia master na tej szynie muszą być nieaktywne podczas programowania. WP podciągany przez rezystor (≥ 10 kΩ), nie podłączony na stałe, jeśli zapis w układzie ma być możliwy.

---

## 20. Otwarte punkty

1. Mapowanie kabla klipsa SOIC-8 na J4 `[HW]` (zależne od producenta kabla).
2. Maksymalny stabilny zegar na kablu Tag-Connect przy 1.8 V `[HW]` (oczekiwane ok. 10–15 MHz JTAG, ok. 4–8 MHz SWD).
3. Dobór dostawców i zakup części (zamówienie zbiorcze Big Order 2026).
4. Przełączanie DIR U7 w trakcie fazy turnaround SWD przy najwyższych prędkościach `[HW]`.

Rozstrzygnięte (źródła): numery pinów FT232H (DS_FT232H v1.81, rys. 3.1); mapowanie kabli Tag-Connect 1:1 (rysunki TC2030-IDC-NL, TC2050-IDC-NL); zachowanie LXC1T45 przy VCCB = 0 (DS SN74LXC1T45, VCC isolation i Ioff-float); `-oe` w OpenOCD (`src/jtag/drivers/ftdi.c`, `ftdi_set_signal`); drive-zero w pyftdi (`pyftdi/i2c.py`, `configure`); poziomy strony B i EN TCA9617A (DS TCA9617A tab. 5.5, rozdz. 6.1); stany pinów openFPGALoader (`src/cable.hpp`) i flashrom (`programmers/ft2232_spi.c`).

---

## 21. Dokumentacja producentów

Dokumenty, na które powołuje się specyfikacja (oznaczenie „DS” z numerem tabeli lub rozdziału). Repozytorium ich nie zawiera; są dostępne na stronach producentów.

| Układ / element | Dokument |
|---|---|
| FT232H | FTDI, *FT232H Single Channel Hi-Speed USB to Multipurpose UART/FIFO IC*, FT_000288, wersja 1.81 |
| SN74CBTLV3257 | Texas Instruments, SCDS040 |
| SN74LXC1T45 | Texas Instruments, SCES934 |
| TCA9617A | Texas Instruments, SCPS244 |
| TLV7031 / TLV7032 | Texas Instruments, *TLV703x and TLV704x Small-Size, Nanopower, Low-Voltage Comparators* |
| TLV755P | Texas Instruments, SBVS320 |
| TPD4E05U06 | Texas Instruments, SLVSBO7 |
| Kable TC2030-IDC-NL, TC2050-IDC-NL | Tag-Connect, rysunki kabli i stopek (TC2030-IDC-NL-FP, TC2050-IDC-NL-FP) |

Kod źródłowy narzędzi, na który powołują się rozdz. 13, 17 i 20: OpenOCD (`src/jtag/drivers/ftdi.c`), pyftdi (`pyftdi/i2c.py`), openFPGALoader (`src/cable.hpp`, `src/main.cpp`), flashrom (`programmers/ft2232_spi.c`).
