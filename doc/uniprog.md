# Uniprog

**Uniwersalny programator FT232H na Tag-Connect: JTAG, SWD, SPI i I2C.**

Specyfikacja projektowa do narysowania schematu i PCB. Programator JTAG / SWD / SPI na bazie FT232H (MPSSE), z wyjściem na Tag-Connect TC2030 (6 pin) i TC2050 (10 pin), oraz osobny port I2C do pamięci EEPROM. Na złączach Tag-Connect pin VREF nie zasila targetu, tylko ustala poziomy logiczne (1.1–5.5 V). Port I2C może zasilać pamięć z programatora (wybór przełącznikiem DIP). Bez portu szeregowego, bez SWO.

> Konwencja w dokumencie: `[DS]` oznacza wartość do potwierdzenia w datasheecie przy rysowaniu. Nazwy netów są pisane `MONOSPACE` i obowiązują w schemacie.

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
10. Detekcja VREF i LED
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

---

## 1. Cele i zakres

| Wymaganie | Rozwiązanie |
|---|---|
| Wsteczna kompatybilność z pinoutem ST-LINK V3 na TC2030 | Pinout 6-pin w trybie SWD identyczny z obecnym (przetestowana płytka) |
| ARM (SWD, JTAG) | OpenOCD, sterownik `ftdi` |
| FPGA (JTAG) | openFPGALoader, kabel `ft232` |
| Pamięci SPI NOR | flashrom, `ft2232_spi:type=232H` |
| Pamięci I2C EEPROM (24Cxx) | pyftdi (MPSSE I2C), osobne złącze J4 |
| Wielonapięciowość Tag-Connect 1.1–5.5 V | Translatory z VCCB = VREF z targetu |
| Wielonapięciowość I2C 0.8–3.3 V | Bufor TCA9617A, VCCA = zasilanie pamięci |
| Zasilanie pamięci I2C | DIP: z targetu albo 3.3 V z programatora |
| Przypadki, w których 6 pinów nie wystarcza | Wariant TC2050 (10 pin) |
| Zasilanie programatora | USB-C, bus powered, jedna szyna 3.3 V |

Poza zakresem: UART, SWO, zasilanie targetu przez Tag-Connect, I2C 5 V.

---

## 2. Pinouty złączy targetu

### 2.1 6-pin (TC2030), pinout z przetestowanej płytki ST-LINK V3

| Pin | SWD | JTAG | SPI | Net (strona programatora) |
|---|---|---|---|---|
| 1 | VREF | VREF | VREF | `VREF_IN` |
| 2 | SWDIO | TMS | CS# | `TGT_DIO` |
| 3 | nRESET | TDI | MOSI | `TGT_P3` |
| 4 | SWO (nieużywany) | TDO | MISO | `TGT_TDO` |
| 5 | GND | GND | GND | `GND` |
| 6 | SWCLK | TCK | SCK | `TGT_CLK` |

- Pary SWDIO/TMS, SWCLK/TCK i SWO/TDO pokrywają się z ARM SWJ-DP.
- JTAG i SPI mają identyczne mapowanie MPSSE (TCK=SCK, TDI=MOSI, TDO=MISO, TMS=CS). Programator przełącza tylko tryb SWD ↔ (JTAG/SPI).
- **Pin 3 decyduje się na etapie projektu PCB targetu:** na płytkach SWD jest nRESET, na płytkach JTAG/SPI jest TDI/MOSI.

### 2.2 10-pin (TC2050), standard ARM Cortex Debug 10-pin

| Pin | SWD | JTAG | SPI | Net |
|---|---|---|---|---|
| 1 | VREF | VREF | VREF | `VREF_IN` |
| 2 | SWDIO | TMS | CS# | `TGT_DIO` |
| 3 | GND | GND | GND | `GND` |
| 4 | SWCLK | TCK | SCK | `TGT_CLK` |
| 5 | GND | GND | GND | `GND` |
| 6 | SWO (nieużywany) | TDO | MISO | `TGT_TDO` |
| 7 | AUX | AUX | AUX | `TGT_AUX` |
| 8 | – | TDI | MOSI | `TGT_TDI` |
| 9 | GND | GND | GND | `GND` |
| 10 | nRESET | nRESET | RST hosta | `TGT_RST` |

- **Pin 10** jest uniwersalnym resetem open-drain: NRST MCU, PROGRAM_B (Xilinx), CRESET_B (Lattice), nCONFIG (Altera).
- **Pin 7 (AUX)** jest push-pull, kierunek konfigurowalny: BOOT0, WP#, CDONE (odczyt). W standardzie ARM to KEY, w sondach NC.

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
| 5 | SDA | `I2C_SDA` | TCA9617A SDAA |
| 6 | SCL | `I2C_SCL` | TCA9617A SCLA |
| 7 | WP | `I2C_WP` | do GND przez DIP SW1-3 |
| 8 | VCC | `I2C_VCC` | zasilanie pamięci, wybierane DIP SW1-1 |

Rezystory 10 kΩ na A0–A2 dają adres 0x50 dla pamięci w klipsie lub podstawce. Przy programowaniu w układzie adresy wymusza płytka targetu, a 10 kΩ tylko ją lekko obciąża.

---

## 3. Architektura i schemat blokowy

```
USB-C ─ PTC ─ FB ─ 5V_USB ─ LDO 3V3 ─┬─ FT232H (VREGIN, VCCD, VCCIO, VPHY, VPLL)
  │                                  ├─ 93LC56B
  └─ USBLC6 ─ DP/DM ─ FT232H         ├─ SN74CBTLV3257
                                     ├─ VCCA translatorów, VCCB TCA9617A
                                     ├─ komparator VREF, LED
                                     └─ SW1-1 ─ PTC ─ Schottky ─ I2C_VCC (opcjonalnie)

FT232H                          MUX (S=MODE_SWD)          TRANSLATORY (VCCB=VREF)
ADBUS0 MP_TCK ──┬────────────────────────────────────────► T1 ──► TGT_CLK  (J1.6, J2.4)
                └──────────────────────────► U9.SCLB  (I2C, SCL)
ADBUS1 MP_TDI ──┬────────────────────────────────────────► T4 ──► TGT_TDI  (J2.8)
                ├──► ch3.B1 ─┐
                │            └─ ch3.A = P3_A ────────────► T7 ◄─► TGT_P3   (J1.3)
RST_A6 ─────────┼──► ch3.B2 ─┘
                └─ 330Ω ─ SWDIO_OUT ─► ch1.B2 ─┐
ADBUS3 MP_TMS ───────────────────────► ch1.B1 ─┴─ ch1.A = DIO_A ─► T2 ◄─► TGT_DIO (J1.2, J2.2)
                                                      └──────► U9.SDAB  (I2C, SDA)
ADBUS2 MP_TDO ◄── ch2.A ── ch2.B1 = TDO_A ◄──────────────── T3 ◄── TGT_TDO  (J1.4, J2.6)
                       └── ch2.B2 = DIO_A
RST_A10 ─────────────────────────────────────────────────► T5 ◄─► TGT_RST  (J2.10)
ACBUS1 AUX_DATA ─ 1k ─ AUX_A ────────────────────────────► T6 ◄─► TGT_AUX  (J2.7)
ADBUS7 I2C_EN ───────────────────────────► U9.EN
U9 (TCA9617A): SCLA/SDAA ◄─► I2C_SCL / I2C_SDA (J4), VCCA = I2C_VCC, VCCB = 3V3
```

**Jak działa I2C na wspólnych pinach MPSSE:** silnik I2C w FT232H wymaga SCL na ADBUS0 oraz SDA na zwartych ADBUS1 (wyjście) i ADBUS2 (wejście). Ustawienie `MODE_SWD = 1` robi to samo co w SWD: ADBUS1 przez 330 Ω trafia na węzeł `DIO_A`, a ADBUS2 czyta `DIO_A` przez mux. Do tego węzła podłączony jest SDAB bufora TCA9617A. Bufor jest aktywny tylko przy `I2C_EN = 1`. W pozostałych trybach jego wyprowadzenia B są w Hi-Z.

---

## 4. Zasilanie

### 4.1 Koncepcja

Jedna szyna `3V3` z zewnętrznego LDO zasila wszystko po stronie programatora. FT232H pracuje z VREGIN = 3.3 V. Wtedy VCCD staje się wejściem i musi być podłączony do szyny 3.3 V. Zasilanie VREGIN napięciem 3.3 V wymaga rewizji krzemu C lub nowszej (kod daty z literą „C”). Obecnie dostępne układy powinny to spełniać `[DS]`.

### 4.2 Tor zasilania

| Element | Ref | Wartość / część | Uwagi |
|---|---|---|---|
| Złącze USB | J3 | USB-C 16-pin (USB 2.0) | |
| Rezystory CC | R1, R2 | 5.1 kΩ do GND | CC1, CC2 |
| Bezpiecznik | F1 | PTC 500 mA, 1206 | VBUS → `VBUS_F` |
| Ferryt | FB1 | 600 Ω @100 MHz, 0603 | `VBUS_F` → `5V_USB` |
| Bulk 5 V | C1, C2 | 10 µF + 100 nF | przy LDO |
| LDO | U4 | TLV75533PDBV (500 mA) lub AP2112K-3.3 | `5V_USB` → `3V3` |
| Wyjście LDO | C3, C4 | 10 µF + 100 nF | |
| Ekran USB | R3, C5 | 1 MΩ ‖ 4.7 nF do GND | SHIELD |

### 4.3 Zasilanie pamięci I2C (`I2C_VCC`)

| SW1-1 | Źródło `I2C_VCC` | Zastosowanie |
|---|---|---|
| OFF | target (płytka zasila się sama) | programowanie w układzie |
| ON | `3V3` → F2 PTC 200 mA → D11 Schottky → `I2C_VCC` | pamięć w klipsie lub podstawce, albo płytka bez własnego zasilania |

- **D11** (np. PMEG2010, BAT54) blokuje przepływ prądu z targetu do szyny `3V3`, gdy SW1-1 zostanie włączony przy zasilonym targecie. Na wyjściu jest ok. 3.0–3.1 V, co wystarcza pamięciom 24Cxx (zwykle 1.7–5.5 V).
- **F2** ogranicza prąd przy zwarciu na klipsie lub przy zasilaniu całej płytki targetu.
- **D4** (LED „I2C VCC”) przez 2.2 kΩ z `I2C_VCC` pokazuje obecność zasilania pamięci.
- Odsprzęganie: C40 1 µF + C41 100 nF na `I2C_VCC` przy U9.

### 4.4 Budżet prądowy (orientacyjnie)

| Odbiornik | Prąd |
|---|---|
| FT232H (aktywny MPSSE) | ok. 60–70 mA `[DS]` |
| EEPROM, mux, komparator, TCA9617A | < 5 mA |
| VCCA 7× LXC1T45 | µA (statycznie) |
| LED ×4 | ok. 8 mA |
| Pamięć I2C zasilana z programatora | do 200 mA (limit F2) |
| **Razem** | **< 300 mA** |

Prąd VCCB translatorów pobierany jest z targetu przez VREF: µA statycznie, pojedyncze mA przy taktowaniu.

---

## 5. FT232H: połączenia pin po pinie

Obudowa FT232HL (LQFP-48). Numery pinów potwierdzone: ADBUS0–7 = 13–20, ACBUS0 = 21, ACBUS1–6 = 25–30, VCCA = 37, VCCCORE = 38, VCCD = 39, VREGIN = 40, TEST = 42. Pozostałe numery weź z symbolu lub datasheetu `[DS]`. Połączenia opisano po nazwach pinów.

### 5.1 Zasilanie i masa

| Pin | Nr | Połączenie | Odsprzęganie |
|---|---|---|---|
| VREGIN | 40 | `3V3` | 4.7 µF + 100 nF |
| VCCD | 39 | `3V3` (w trybie 3.3 V jest wejściem) | 4.7 µF + 100 nF |
| VCCIO (×3) | `[DS]` | `3V3` | 100 nF przy każdym pinie |
| VPHY | `[DS]` | `3V3` przez ferryt FB2 (opcjonalnie 0 Ω) | 100 nF + 4.7 µF |
| VPLL | `[DS]` | `3V3` przez ferryt FB3 (opcjonalnie 0 Ω) | 100 nF + 4.7 µF |
| VCCA | 37 | wyjście LDO 1.8 V, nic nie podłączać | 100 nF `[DS]` |
| VCCCORE | 38 | wyjście LDO 1.8 V, nic nie podłączać | 100 nF `[DS]` |
| AGND | `[DS]` | `GND` (wspólna płaszczyzna, przelotka przy pinie) | – |
| GND | `[DS]` | `GND` | – |

### 5.2 USB, zegar, referencja

| Pin | Połączenie | Uwagi |
|---|---|---|
| DM | USB D− (oba piny D− złącza USB-C zwarte) | bez rezystorów szeregowych, różnicowo 90 Ω |
| DP | USB D+ (oba piny D+ zwarte) | jw. |
| REF | 12 kΩ 1 % do AGND (R4) | `[DS]` |
| XCSI | kwarc 12 MHz Y1 + C6 do GND | |
| XCSO | kwarc 12 MHz Y1 + C7 do GND | |
| RESET# | 10 kΩ do `3V3` (R5) + pad testowy | |
| TEST | `GND` bezpośrednio | |

**Kwarc:** 12 MHz, ±30 ppm, SMD 3225. Pojemności C6 = C7 = 2·(CL − Cstray). Dla CL = 18 pF i Cstray ≈ 5 pF wychodzi ok. 27 pF.

**ESD USB:** USBLC6-2SC6 (U5) na DP/DM, zasilanie U5 z `VBUS_F`.

### 5.3 EEPROM (szczegóły w rozdziale 6)

| Pin | Połączenie |
|---|---|
| EECS | U2.CS |
| EECLK | U2.CLK |
| EEDATA | U2.DI bezpośrednio, U2.DO przez 2.2 kΩ (R6) |

### 5.4 Interfejs MPSSE i GPIO

| Pin FT232H | Nr | Net | Kierunek | Dokąd |
|---|---|---|---|---|
| ADBUS0 | 13 | `MP_TCK` | out | T1.A, U9.SCLB; pull-up R16 10 kΩ |
| ADBUS1 | 14 | `MP_TDI` | out | T4.A, MUX ch3.B1, R10 (330 Ω) → `SWDIO_OUT` |
| ADBUS2 | 15 | `MP_TDO` | in | MUX ch2.A |
| ADBUS3 | 16 | `MP_TMS` | out | MUX ch1.B1 |
| ADBUS4 | 17 | `DIO_DIR` | out | T2.DIR |
| ADBUS5 | 18 | `J1P3_DIR` | out | T7.DIR |
| ADBUS6 | 19 | `RST10_DIR` | out | T5.DIR |
| ADBUS7 | 20 | `I2C_EN` | out | U9.EN |
| ACBUS0 | 21 | `MODE_SWD` | out | MUX.S |
| ACBUS1 | 25 | `AUX_DATA` | io | R11 (1 kΩ) → `AUX_A` → T6.A |
| ACBUS2 | 26 | `AUX_DIR` | out | T6.DIR |
| ACBUS3 | 27 | `VREF_OK` | in | wyjście komparatora U6 |
| ACBUS4 | 28 | `LED_ACT` | out | R12 (1 kΩ) → LED D2 → GND |
| ACBUS5, ACBUS6 | 29, 30 | NC | – | pady testowe |
| ACBUS7–9 | `[DS]` | NC | – | – |

---

## 6. EEPROM konfiguracyjny FT232H

93LC56B (2 kbit, organizacja 16-bit, SOT-23-6 lub SOIC-8), zasilanie `3V3`, 100 nF.

| Pin U2 | Połączenie |
|---|---|
| CS | FT232H EECS |
| CLK | FT232H EECLK |
| DI | FT232H EEDATA |
| DO | przez R6 2.2 kΩ do EEDATA, pull-up R7 10 kΩ do `3V3` |
| VCC | `3V3` |
| GND | `GND` |

Nie jest konieczny do pracy MPSSE, bo bez EEPROM układ zgłasza się z VID 0403 i PID 6014. Montować go jednak warto, żeby ustawić opis „Uniprog” i numer seryjny. Wtedy OpenOCD może wybrać urządzenie po `device_desc` lub `adapter serial`, gdy podłączonych jest kilka FTDI. Programowanie: `ftdi_eeprom` (libftdi) albo FT_PROG.

Ustawienia EEPROM:
- Product: `Uniprog`, Manufacturer: dowolny, Serial: unikalny.
- Port: tryb 245 FIFO lub UART (MPSSE i tak ustawiane programowo).
- Driver: D2XX (Windows), a dla OpenOCD/libusb na Windows: WinUSB przez Zadig.
- Max power: 300 mA (z uwzględnieniem zasilania pamięci I2C).

---

## 7. Mux trybu (SN74CBTLV3257, U3)

Zasilanie `3V3` + 100 nF. OE# na `GND` (mux zawsze aktywny). S = `MODE_SWD`. S = L łączy A z B1, S = H łączy A z B2.

| Kanał | A (wspólny) | B1 (S=0, JTAG/SPI) | B2 (S=1, SWD / I2C) |
|---|---|---|---|
| ch1 | `DIO_A` (T2.A, U9.SDAB) | `MP_TMS` | `SWDIO_OUT` (ADBUS1 przez 330 Ω) |
| ch2 | `MP_TDO` (ADBUS2) | `TDO_A` (T3.A) | `DIO_A` (SWDIO in / SDA in) |
| ch3 | `P3_A` (T7.A) | `MP_TDI` | `RST_A6` (10 kΩ do GND, R13) |
| ch4 | 10 kΩ do GND | NC | NC |

Rezystor 330 Ω (R10) to klasyczne rozwiązanie SWD na FTDI: gdy T2 jest w kierunku B→A, translator wygrywa z ADBUS1. W trybie I2C ten sam rezystor łączy wyjście SDA (ADBUS1) z węzłem SDA (`DIO_A`).

**Pull-up R15 10 kΩ z `DIO_A` do `3V3`** pełni rolę pull-upu SDA po stronie B bufora TCA9617A. W trybach JTAG/SWD nie przeszkadza, bo węzeł jest zawsze sterowany przeciwsobnie.

---

## 8. Translatory poziomów (SN74LXC1T45, T1–T7)

Pinout SOT-23-6 (DBV): 1 VCCA, 2 GND, 3 A, 4 B, 5 DIR, 6 VCCB. Zweryfikować z datasheetem `[DS]`.
- VCCA = `3V3`, VCCB = `VREF`, 100 nF na każdym zasilaniu.
- DIR = H oznacza kierunek A→B (do targetu). DIR = L oznacza B→A, czyli strona B jest wejściem w Hi-Z, ale strona A jest wtedy sterowana przez translator.
- DIR jest odniesiony do VCCA i ma wewnętrzny pull-down 5 MΩ. Rezystory zewnętrzne z rozdziału 13 mają pierwszeństwo.
- Gdy VREF < ok. 100 mV, wszystkie I/O przechodzą w Hi-Z (VCC isolation).

| Ref | A | B (przez rezystor) | DIR | Funkcja |
|---|---|---|---|---|
| T1 | `MP_TCK` | R20 33 Ω → `TGT_CLK` | `3V3` (stale wyjście) | zegar |
| T2 | `DIO_A` | R21 33 Ω → `TGT_DIO` | `DIO_DIR` | TMS / CS / SWDIO |
| T3 | `TDO_A` | R22 33 Ω ← `TGT_TDO` | `GND` (stale wejście) | TDO / MISO |
| T4 | `MP_TDI` | R23 33 Ω → `TGT_TDI` | `3V3` (stale wyjście) | TDI / MOSI (10-pin) |
| T5 | `RST_A10` (10 kΩ do GND, R14) | R24 33 Ω → `TGT_RST` | `RST10_DIR` | reset open-drain (10-pin) |
| T6 | `AUX_A` | R25 33 Ω → `TGT_AUX` | `AUX_DIR` | AUX (10-pin) |
| T7 | `P3_A` | R26 100 Ω → `TGT_P3` | `J1P3_DIR` | TDI/MOSI lub nRESET (6-pin) |

- **T1 i T4 mają DIR na stałe w stanie wysokim.** Kierunek B→A sterowałby wtedy bezpośrednio wyjścia ADBUS0/ADBUS1 i powodował kolizję. Hi-Z na tych liniach zapewnia brak VREF.
- **Open-drain (T5, T7 w SWD):** strona A jest ściągnięta do GND przez 10 kΩ. DIR = H ciągnie linię do 0, DIR = L zwalnia ją (Hi-Z, pull-up na targecie).
- **Pull-up wejścia:** R27 100 kΩ z `TGT_TDO` do `VREF` (stan spoczynkowy MISO/TDO).
- **R26 = 100 Ω** ogranicza prąd przy krótkiej kolizji na pinie 3 (patrz rozdział 13).

### Zasilanie VREF

| Element | Ref | Wartość |
|---|---|---|
| Rezystor szeregowy | R30 | 10 Ω, `VREF_IN` → `VREF` |
| Bulk | C30 | 1 µF |
| TVS | D10 | standoff 5.5–6 V (np. SMF6.0A) na `VREF_IN` |
| Odsprzęganie VCCB | C31–C37 | 100 nF przy każdym translatorze |

---

## 9. Port I2C (TCA9617A, U9)

TCA9617A to dwukanałowy bufor I2C z translacją poziomów i wejściem EN. Strona A pracuje od 0.8 do 5.5 V, strona B od 2.2 do 5.5 V, przy ograniczeniu VCCA ≤ VCCB. Obsługuje do 1 MHz (Fm+). Strona B ma static voltage offset (niski poziom wyjścia ok. 0.5 V).

| Pin U9 | Połączenie | Uwagi |
|---|---|---|
| 1 VCCA | `I2C_VCC` | 100 nF |
| 2 SCLA | R60 33 Ω → `I2C_SCL` (J4.6) | pull-up 4.7 kΩ do `I2C_VCC` przez SW1-2 |
| 3 SDAA | R61 33 Ω → `I2C_SDA` (J4.5) | pull-up 4.7 kΩ do `I2C_VCC` przez SW1-2 |
| 4 GND | `GND` | |
| 5 EN | `I2C_EN` (ADBUS7) | pull-down R57 10 kΩ, wewnętrzny pull-up do VCCB `[DS]` |
| 6 SDAB | `DIO_A` | pull-up R15 10 kΩ do `3V3` |
| 7 SCLB | `MP_TCK` | pull-up R16 10 kΩ do `3V3` |
| 8 VCCB | `3V3` | 100 nF |

**Ograniczenia i uwagi:**
- **Zakres napięć I2C: 0.8–3.3 V**, bo VCCA ≤ VCCB i VCCB = 3.3 V. Targety I2C 5 V nie są obsługiwane funkcjonalnie. Wejścia I2C są tolerancyjne do 5.5 V, więc podłączenie ich nie powinno uszkodzić bufora `[DS]`.
- **FT232H musi sterować SDA/SCL w trybie open-drain** (MPSSE „drive zero”), bo strona B bufora też ciągnie linie do niskiego poziomu. pyftdi włącza ten tryb dla FT232H w kontrolerze I2C `[weryfikacja]`.
- **Poziom niski od strony FT:** ADBUS1 przez 330 Ω przy pull-upie 10 kΩ daje ok. 0.1 V, czyli poniżej progu wejścia strony B ze static offset (ok. 0.4 V) `[DS]`.
- Bez `I2C_VCC` (VCCA < 0.8 V) bufor nie steruje linii, nawet przy EN = 1.

### Przełącznik DIP SW1 (4 pozycje)

| Pozycja | Funkcja | ON |
|---|---|---|
| SW1-1 | VCC OUT | `3V3` → F2 → D11 → `I2C_VCC` (programator zasila pamięć) |
| SW1-2 | PULL-UP | 4.7 kΩ z SDA i SCL do `I2C_VCC` (pamięć bez własnych pull-upów) |
| SW1-3 | WP = GND | `I2C_WP` do GND (zapis odblokowany) |
| SW1-4 | rezerwa | – |

Typowe ustawienia:
- **Pamięć w klipsie lub podstawce:** SW1-1 ON, SW1-2 ON, SW1-3 ON.
- **Pamięć na zasilonej płytce:** SW1-1 OFF, SW1-2 OFF (płytka ma pull-upy), SW1-3 według potrzeby.

---

## 10. Detekcja VREF i LED

**Komparator U6:** TLV7031 (push-pull), zasilanie `3V3`.
- IN+: `VREF` przez dzielnik R40/R41 = 100 kΩ/100 kΩ (VREF/2, bo VREF może przekraczać 3.3 V).
- IN−: próg 0.45 V z dzielnika `3V3` (R42 = 100 kΩ, R43 = 15 kΩ). Odpowiada to wykryciu VREF > ok. 0.9 V.
- Opcjonalnie histereza: R44 = 1 MΩ z wyjścia do IN+.
- Wyjście: `VREF_OK` → ACBUS3 oraz R45 1 kΩ → LED D3 „TARGET” → GND.

| LED | Kolor | Sterowanie |
|---|---|---|
| D1 PWR | zielony | `3V3` → R46 1 kΩ |
| D2 ACT | żółty | ACBUS4 (`LED_ACT`) |
| D3 TARGET | niebieski | `VREF_OK` |
| D4 I2C VCC | czerwony | `I2C_VCC` → R47 2.2 kΩ |

---

## 11. Złącza i ochrona ESD

| Ref | Złącze | Uwagi |
|---|---|---|
| J1 | 2×3, 2.54 mm (pod TC2030-IDC-NL) | mapowanie kabla do weryfikacji |
| J2 | 2×5, 1.27 mm SMD, Cortex-10 (pod TC2050-ARM2010 / TC2050-IDC-NL) | |
| J3 | USB-C | |
| J4 | 2×4, 2.54 mm, pinout SOIC-8 24Cxx | kabel klipsa SOIC-8, mapowanie do weryfikacji |
| SW1 | DIP 4-pozycyjny SMD | |

**Połączenia J1 i J2:** `TGT_CLK`, `TGT_DIO` i `TGT_TDO` idą równolegle do obu złączy. W danej chwili używane jest tylko jedno złącze Tag-Connect.

**ESD:**
- 2× TPD4E05U06 (U7, U8) na netach `TGT_CLK`, `TGT_DIO`, `TGT_TDO`, `TGT_TDI`, `TGT_RST`, `TGT_AUX` i `TGT_P3`, przy złączach. Kanał ósmy zostaje wolny.
- Dwukanałowa ochrona (U10, np. PESD5V0S2BT) na `I2C_SDA` i `I2C_SCL` przy J4.

---

## 12. Lista netów

| Net | Opis |
|---|---|
| `VBUS`, `VBUS_F`, `5V_USB` | zasilanie USB przed i za PTC/ferrytem |
| `3V3` | szyna logiki programatora |
| `GND` | masa |
| `USB_DP`, `USB_DM` | USB HS |
| `MP_TCK`, `MP_TDI`, `MP_TDO`, `MP_TMS` | MPSSE ADBUS0–3 |
| `DIO_DIR`, `J1P3_DIR`, `RST10_DIR`, `I2C_EN` | sterowanie (ADBUS4–7) |
| `MODE_SWD`, `AUX_DATA`, `AUX_DIR`, `VREF_OK`, `LED_ACT` | ACBUS0–4 |
| `SWDIO_OUT` | ADBUS1 za rezystorem 330 Ω |
| `DIO_A`, `TDO_A`, `P3_A`, `AUX_A`, `RST_A6`, `RST_A10` | strona A translatorów (`DIO_A` = też SDA strony B bufora I2C) |
| `TGT_CLK`, `TGT_DIO`, `TGT_TDO`, `TGT_TDI`, `TGT_RST`, `TGT_AUX`, `TGT_P3` | strona targetu Tag-Connect |
| `VREF_IN`, `VREF` | VREF z targetu, przed i za 10 Ω |
| `I2C_VCC`, `I2C_SDA`, `I2C_SCL`, `I2C_WP`, `I2C_A0..A2` | port I2C (J4) |

---

## 13. Mapa GPIO i stany domyślne

GPIO sterujące są celowo na ADBUS4–7 (GPIOL0–3), bo tylko te linie da się ustawić z flashrom. Stan domyślny (FT232H po resecie, piny jako wejścia) wynika z rezystorów zewnętrznych i odpowiada trybowi JTAG/SPI z aktywnymi wyjściami oraz wyłączonym I2C. Dzięki temu openFPGALoader i flashrom działają bez wiedzy o płytce.

| Pin | Bit | Net | Rezystor | Stan domyślny |
|---|---|---|---|---|
| ADBUS0–3 | 0x000F | MPSSE | R16 pull-up na ADBUS0 | – |
| ADBUS4 | 0x0010 | `DIO_DIR` | R50 10 kΩ pull-up | T2 wyjście (TMS/CS) |
| ADBUS5 | 0x0020 | `J1P3_DIR` | R51 10 kΩ pull-up | T7 wyjście (TDI) |
| ADBUS6 | 0x0040 | `RST10_DIR` | R52 10 kΩ pull-down | reset zwolniony |
| ADBUS7 | 0x0080 | `I2C_EN` | R57 10 kΩ pull-down | bufor I2C wyłączony |
| ACBUS0 | 0x0100 | `MODE_SWD` | R54 4.7 kΩ pull-down | mux JTAG/SPI |
| ACBUS1 | 0x0200 | `AUX_DATA` | R55 10 kΩ pull-down | 0 |
| ACBUS2 | 0x0400 | `AUX_DIR` | R56 10 kΩ pull-down | T6 wejście |
| ACBUS3 | 0x0800 | `VREF_OK` | – | wejście |
| ACBUS4 | 0x1000 | `LED_ACT` | – | – |

Pull-downy muszą przeważyć wewnętrzne podciągnięcia FT232H (rzędu kilkudziesięciu kΩ), a R57 także wewnętrzny pull-up EN bufora, stąd 4.7–10 kΩ `[DS]`.

**Kompromis:** domyślnie na J1.3 jest push-pull high (TDI). Na płytce SWD pin 3 to nRESET, więc do momentu, aż OpenOCD przełączy tryb, programator trzyma reset w stanie wysokim. Kolizję z resetem targetu ograniczają R26 = 100 Ω i fakt, że translatory są w Hi-Z bez VREF. Gdyby to przeszkadzało, odwróć R51 na pull-down i włączaj TDI jawnie: w flashrom przez `gpiol1=H`, w openFPGALoader przez własny wpis kabla.

---

## 14. Tryby pracy (stany sterujące)

| Tryb | MODE_SWD | DIO_DIR | J1P3_DIR | RST10_DIR | I2C_EN | Uwagi |
|---|---|---|---|---|---|---|
| JTAG / SPI (domyślny) | 0 | 1 | 1 | 0 / reset | 0 | stan po resecie bez oprogramowania |
| SWD | 1 | SWDIO_OE | reset (OD) | reset (OD) | 0 | sterowane przez OpenOCD |
| I2C | 1 | 1 | 0 | 0 | 1 | Tag-Connect odłączony (VREF = 0) |

W trybie I2C linie Tag-Connect powtarzają przebiegi SCL i SDA, ale bez VREF translatory są w Hi-Z. Nie podłączać jednocześnie Tag-Connect i J4.

---

## 15. BOM

Numery LCSC podane tylko tam, gdzie zostały sprawdzone. Pozostałe to części ogólnodostępne.

| Ref | Ilość | Część | Obudowa | LCSC |
|---|---|---|---|---|
| U1 | 1 | FT232HL | LQFP-48 | C51997 |
| U2 | 1 | 93LC56B | SOT-23-6 / SOIC-8 | – |
| U3 | 1 | SN74CBTLV3257PWR | TSSOP-16 | C7637 |
| U4 | 1 | TLV75533PDBVR / AP2112K-3.3 | SOT-23-5 | – |
| U5 | 1 | USBLC6-2SC6 | SOT-23-6 | – |
| U6 | 1 | TLV7031 | SOT-23-5 | – |
| U7, U8 | 2 | TPD4E05U06 | USON-10 | – |
| U9 | 1 | TCA9617ADGKR | VSSOP-8 | C400707 |
| U10 | 1 | PESD5V0S2BT (lub inna dwukanałowa ESD) | SOT-23 | – |
| T1–T7 | 7 | SN74LXC1T45DBVR | SOT-23-6 | C4364198 |
| Y1 | 1 | Kwarc 12 MHz, ±30 ppm | 3225 | – |
| F1 | 1 | PTC 500 mA | 1206 | – |
| F2 | 1 | PTC 200 mA | 0805/1206 | – |
| FB1–FB3 | 3 | Ferryt 600 Ω @100 MHz | 0603 | – |
| D1–D4 | 4 | LED zielony / żółty / niebieski / czerwony | 0603 | – |
| D10 | 1 | TVS standoff 5.5–6 V | SOD-123F | – |
| D11 | 1 | Schottky niskonapięciowy (PMEG2010 / BAT54) | SOD-323 / SOT-23 | – |
| SW1 | 1 | DIP 4-pozycyjny | SMD | – |
| J1 | 1 | Header 2×3, 2.54 mm | THT/SMD | – |
| J2 | 1 | Header 2×5, 1.27 mm, SMD | – | – |
| J3 | 1 | USB-C 16-pin | SMD | – |
| J4 | 1 | Header 2×4, 2.54 mm | THT | – |
| R4 | 1 | 12 kΩ 1 % | 0402/0603 | – |
| R10 | 1 | 330 Ω | 0402 | – |
| R20–R25, R60, R61 | 8 | 33 Ω | 0402 | – |
| R26 | 1 | 100 Ω | 0402 | – |
| R30 | 1 | 10 Ω | 0603 | – |
| pozostałe R | – | 1 k, 2.2 k, 4.7 k, 5.1 k, 10 k, 15 k, 100 k, 1 M | 0402 | – |
| C | – | 27 pF ×2, 100 nF ×~28, 1 µF ×2, 4.7 µF ×~6, 10 µF ×2, 4.7 nF | 0402/0603/0805 | – |

---

## 16. Wytyczne PCB

- **Warstwy:** 4 (Sig / GND / 3V3 / Sig). Na 2 warstwach para USB HS 90 Ω wymaga szerokich ścieżek przy cienkim laminacie.
- **USB:** para DP/DM o impedancji 90 Ω różnicowo, jak najkrótsza, bez przelotek, nad ciągłą masą. USBLC6 przy złączu.
- **Kwarc:** tuż przy XCSI/XCSO, masa pod spodem bez innych ścieżek.
- **Odsprzęganie:** 100 nF przy każdym pinie zasilania FT232H. VCCA i VCCCORE mają własne kondensatory przy pinach.
- **Translatory:** przy złączach. Strona B jak najkrótsza do J1/J2, rezystory szeregowe przy translatorach.
- **ESD:** diody bezpośrednio przy złączach, przed translatorami i buforem I2C (od strony złącza).
- **J1/J2:** linie wspólne (`TGT_CLK`, `TGT_DIO`, `TGT_TDO`) prowadzić w topologii gwiazdy od translatora, możliwie krótkie odgałęzienia.
- **I2C:** U9 przy J4, SW1 dostępny z krawędzi lub od góry. Opis pozycji DIP na sitodruku.
- **Masa:** jedna płaszczyzna, AGND FT232H łączyć z nią przelotkami bezpośrednio przy pinach.

---

## 17. Oprogramowanie i konfiguracje (szkice do weryfikacji na sprzęcie)

### 17.1 OpenOCD: SWD (`uniprog-swd.cfg`)

```tcl
adapter driver ftdi
ftdi vid_pid 0x0403 0x6014
# ftdi device_desc "Uniprog"        ;# po zaprogramowaniu EEPROM
ftdi channel 0
#                 value   direction
ftdi layout_init  0x0110  0x17fb
ftdi layout_signal SWD_EN   -data 0x0100     ;# MODE_SWD -> mux na SWD
ftdi layout_signal SWDIO_OE -data 0x0010     ;# DIR T2
ftdi layout_signal nSRST    -oe   0x0060     ;# DIR T7 + T5, open-drain
ftdi layout_signal LED      -data 0x1000
transport select swd
adapter speed 4000
```

### 17.2 OpenOCD: JTAG (`uniprog-jtag.cfg`)

```tcl
adapter driver ftdi
ftdi vid_pid 0x0403 0x6014
ftdi channel 0
ftdi layout_init  0x0038  0x17fb
ftdi layout_signal nSRST -oe 0x0040          ;# tylko 10-pin (T5)
ftdi layout_signal LED   -data 0x1000
transport select jtag
adapter speed 6000
```

Wyliczenie `layout_init`:
- **JTAG:** TMS=1 (0x08), DIO_DIR=1 (0x10), J1P3_DIR=1 (0x20), I2C_EN=0, czyli 0x0038.
- **SWD:** DIO_DIR=1 (0x10), MODE_SWD=1 (0x0100), czyli 0x0110.
- **Kierunek:** ADBUS0,1,3–7 wyjścia (0xFB), ACBUS0,1,2,4 wyjścia (0x17).

### 17.3 openFPGALoader (JTAG, 6- lub 10-pin)

```sh
openFPGALoader -c ft232 design.bit          # SRAM
openFPGALoader -c ft232 -f design.bit       # flash konfiguracyjny przez JTAG
```

### 17.4 flashrom (SPI)

```sh
# 6-pin, samodzielny flash
flashrom -p ft2232_spi:type=232H,divisor=4 -r dump.bin

# 10-pin, flash przy FPGA/MCU: host trzymany w resecie (GPIOL2 = RST10_DIR)
flashrom -p ft2232_spi:type=232H,divisor=4,gpiol2=H -w image.bin
```

CS w `ft2232_spi` to domyślnie ADBUS3, zgodnie z pinoutem.

### 17.5 iCE40 (10-pin)

- **Flash:** flashrom z `gpiol2=H` (CRESET_B trzymany nisko).
- **Bezpośrednie ładowanie SRAM:** mapowanie pinów jest inne niż w iceprog, więc potrzebny jest własny skrypt (pyftdi). AUX może odczytywać CDONE.

### 17.6 I2C EEPROM (pyftdi, szkic)

```python
from pyftdi.i2c import I2cController

DIO_DIR, J1P3_DIR, RST10_DIR, I2C_EN = 1 << 4, 1 << 5, 1 << 6, 1 << 7
MODE_SWD, LED_ACT = 1 << 8, 1 << 12

i2c = I2cController()
i2c.configure('ftdi://ftdi:232h/1', frequency=100e3)   # ADBUS0..2 zajęte przez I2C

gpio = i2c.get_gpio()
mask = DIO_DIR | J1P3_DIR | RST10_DIR | I2C_EN | MODE_SWD | LED_ACT
gpio.set_direction(mask, mask)
gpio.write(DIO_DIR | I2C_EN | MODE_SWD | LED_ACT)        # tryb I2C, patrz rozdział 14

eep = i2c.get_port(0x50)
# 24C02 (adres 1-bajtowy): odczyt 16 bajtów od 0x00
data = eep.exchange([0x00], 16)
# 24C32 i większe: adres 2-bajtowy
# data = eep.exchange([0x00, 0x00], 16)

gpio.write(0)                                            # wyłączenie bufora I2C
i2c.terminate()
```

Zapis stronami (8–64 B w zależności od pamięci) z odczekaniem tWR ok. 5 ms po każdej stronie albo pollingiem ACK.

---

## 18. Uruchomienie i testy

1. **Zasilanie bez FT232H:** sprawdzić 3.3 V, pobór prądu.
2. **Enumeracja USB:** `lsusb` pokazuje 0403:6014, potem zaprogramować EEPROM (`ftdi_eeprom`).
3. **GPIO bez targetu:** pyftdi, przełączanie MODE_SWD, DIR, I2C_EN i LED, pomiar na stronie A.
4. **Translatory:** zasilacz laboratoryjny na VREF (1.2, 1.8, 3.3, 5.0 V), sprawdzić poziomy na J1/J2 i Hi-Z przy DIR = L.
5. **VREF = 0 V:** potwierdzić brak napięcia na pinach złączy i brak upływu do VREF.
6. **SWD:** płytka STM32 z obecnym pinoutem, OpenOCD `uniprog-swd.cfg`, odczyt IDCODE, reset, zapis flash.
7. **JTAG:** FPGA (np. ECP5 / Artix-7), `openFPGALoader --detect`.
8. **SPI:** samodzielny W25Qxx, flashrom odczyt/zapis/weryfikacja.
9. **I2C, zasilanie z programatora:** SW1-1/2/3 ON, 24C02 w klipsie, napięcie na J4.8, `I2cController` skan adresów, odczyt i zapis.
10. **I2C, zasilanie z targetu:** płytka zasilana 1.8 V i 3.3 V, SW1-1 OFF, odczyt/zapis. Sprawdzić, że przy włączonym SW1-1 i zasilonym targecie prąd nie płynie do `3V3`.
11. **Prędkość:** maksymalny stabilny zegar na kablu Tag-Connect przy 1.8 V.

---

## 19. Wymagania dla płytek targetu

- Pin 1 (VREF) podłączony do szyny I/O tego banku/układu, który jest programowany, a nie do dowolnego 3V3.
- **SWD:** pull-up na nRESET po stronie targetu (zwykle wewnętrzny w MCU).
- **JTAG:** pull-up 10 kΩ na TMS, pull-down na TCK (zalecenia producenta FPGA).
- **SPI:** pull-up na CS#, WP# i HOLD# po stronie targetu. W wariancie 10-pin reset hosta z pull-upem.
- **Pin 3 w 6-pin:** jednoznacznie albo nRESET (płytka SWD), albo TDI/MOSI (płytka JTAG/SPI). Opisać na sitodruku.
- **I2C w układzie:** szyna I2C pamięci zasilana z 0.8–3.3 V. Inne urządzenia master na tej szynie muszą być nieaktywne podczas programowania.

---

## 20. Otwarte punkty

1. Numery pinów FT232H oznaczone `[DS]` oraz wartości odsprzęgania VCCA/VCCCORE.
2. Mapowanie kabli TC2030-IDC-NL i TC2050-ARM2010 na złącza J1/J2 oraz kabla klipsa SOIC-8 na J4.
3. Zachowanie SN74LXC1T45 przy VCCB = 0 (Ioff, upływ do VREF) oraz przy przełączaniu DIR w trakcie SWD.
4. Składnia `layout_signal ... -oe` dla open-drain w używanej wersji OpenOCD.
5. Tryb „drive zero” w pyftdi dla I2C na FT232H oraz margines poziomu niskiego na stronie B TCA9617A (próg VILc).
6. Wartość wewnętrznego pull-upu EN w TCA9617A względem R57.
7. Maksymalny stabilny zegar na kablu Tag-Connect przy 1.8 V (oczekiwane ok. 10–15 MHz JTAG, ok. 4–8 MHz SWD).
