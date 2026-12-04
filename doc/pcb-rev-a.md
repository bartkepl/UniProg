# Płytka rev. A — weryfikacja projektu

Raport z weryfikacji schematu i PCB rev. A przed wykonaniem prototypu. Zakres: reguły projektowe (DRC, ERC), zgodność połączeń ze specyfikacją, para USB, zasilanie i płaszczyzny, symulacje obwodów analogowych, wykonalność produkcyjna i komplet plików produkcyjnych. Odstępstwa od wytycznych PCB (specyfikacja, rozdz. 16) są wymienione wraz z oceną.

## 1 Opis płytki

| Parametr | Wartość |
|---|---|
| Wymiary | 88,0 × 32,0 mm, 3 otwory montażowe M2,5 (metalizowane, ⌀ 2,7 mm) |
| Stos | 4 warstwy, 1,6 mm, JLC04161H-7628: L1 sygnały i para USB, L2 GND (ciągła), L3 płaszczyzna `3V3`, ścieżki `3V3_FT` i `VREF_IN`, L4 sygnały i wylewka GND |
| Schemat | 7 arkuszy: główny, `USB`, `FT232H`, `TARGET_IF`, `EXT_CONN`, `I2C`, `STATUS` |
| Elementy | 139 footprintów, wszystkie SMD po stronie górnej; złącza J1, J2, J4 przewlekane (box header 2,54 mm), J3 USB-C SMD |
| Zasilanie | 5 V z USB-C (bus powered): PTC F1 500 mA, ferryt FB1, LDO U2 → `3V3`; wewnętrzny regulator FT232H → `3V3_FT` (ADR 0001) |
| Montaż | ręczny, pojedynczy egzemplarz; bez punktów testowych; 2 znaczniki pozycjonujące (FID1, FID2) |

## 2 Reguły projektowe

**DRC** (KiCad 10.0.7, z ponownym wypełnieniem stref i kontrolą zgodności ze schematem): 0 błędów, 0 niepołączonych elementów, 0 rozbieżności schemat–PCB.

| Zgłoszenie | Liczba | Ocena |
|---|---|---|
| `silk_edge_clearance` — obrys J3 przycięty krawędzią płytki | 2 (wykluczone) | zamierzone: front gniazda USB-C wysunięty ok. 1 mm poza krawędź pod ściankę obudowy |

Wyłączone kategorie kontroli: brak courtyardu, koniec ścieżki poza środkiem przelotki, filtry footprintów symboli, typ footprintu, zgodność footprintu z biblioteką — nie dotyczą poprawności elektrycznej.

**ERC:** 0 błędów; 2 wykluczenia `pin_not_driven` na EECS i EECLK FT232H (wyjścia układu oznaczone w symbolu jako wejścia, połączenie z U4 zgodne z rozdz. 6 specyfikacji).

Reguły własne (`pcb/UniProg.kicad_dru`): ograniczenia najtańszej klasy JLCPCB (otwór przelotki ≥ 0,3 mm, średnica ≥ 0,45 mm, miedź–krawędź ≥ 0,3 mm, otwór–otwór ≥ 0,25 mm). Klasa sieci `USB` (`*USB_D*`): para 0,30 / 0,20 mm.

## 3 Połączenia

Netlista schematu została porównana ze specyfikacją pin po pinie: FT232H (rozdz. 5), EEPROM (6), mux (7), translatory (8), bufor I2C (9), komparator i LED (10), złącza i ESD (11). Nazwy sieci są zgodne z listą netów (rozdz. 12), a rezystory podciągające linii GPIO — z mapą GPIO (rozdz. 13). Program konfiguracyjny i pliki `fw/` korzystają z tej samej mapy (`app/src/uniprog/hw/pins.py`, testy zgodności z dokumentacją).

| Obszar | Podstawa | Wynik |
|---|---|---|
| Numery pinów FT232H (LQFP-48), zasilanie VREGIN / VCCD / VCCIO / VPHY / VPLL | DS FT232H, rys. 3.1, tab. 3.1–3.4, rys. 6.1 | zgodne |
| TC2030 w trybie SWD — pinout adaptera ST-LINK V3 | rozdz. 2.1, ADR 0004 | zgodne |
| TC2050 — układ ARM Cortex Debug 10-pin, AUX i reset open-drain | rozdz. 2.2 | zgodne |
| J4 — numeracja pinów pamięci 24Cxx w SOIC-8 | rozdz. 2.4 | zgodne |
| Mux SN74CBTLV3257: kanały ch1–ch3, OE# do GND, S = `MODE_SWD` | DS SN74CBTLV3257, tab. 7-1 | zgodne |
| Translatory SN74LXC1T45: VCCA = `3V3`, VCCB = `VREF`, DIR wg rozdz. 8 | DS SN74LXC1T45, tab. 5-1 | zgodne |
| TCA9617A: VCCA = `I2C_VCC`, VCCB = `3V3`, EN = `I2C_EN` | DS TCA9617A | zgodne |
| ESD TPD4E05U06: prowadzenie przelotowe przez pady (NC 6, 7, 9, 10) | DS TPD4E05U06, tab. 4-2 | zgodne |
| USBLC6-2SC6 przed odgałęzieniem do FT232H, pin 5 do `VBUS_F` | rozdz. 5.2 | zgodne |

## 4 Para USB

| Para | Długość D+ / D− | Różnica | Szerokość / odstęp | Warstwa |
|---|---|---|---|---|
| `USB_DP` / `USB_DM` (J3 → U3 → FT232H) | 12,25 / 12,25 mm | 0 mm | 0,30 / 0,20 mm | L1, bez przelotek |

Impedancja różnicowa ok. 90 Ω z obliczenia polowego 2D dla JLC04161H-7628 (prepreg 7628 0,2104 mm, εr 4,4, miedź 35 µm, maska 15 µm). Para przebiega w całości nad ciągłą płaszczyzną GND (L2); USBLC6-2SC6 jest wpięty przelotowo przez pady (D+ pin 1 → 6, D− pin 3 → 4), bez odgałęzień.

## 5 Zasilanie i płaszczyzny

- `5V_USB` prowadzone wyłącznie na warstwach zewnętrznych (F.Cu 12,8 mm, B.Cu 14,3 mm), aby nie dzielić płaszczyzny `3V3` pod FT232H.
- Płaszczyzna `3V3` (L3) pod FT232H ciągła. Ścieżka `VREF_IN` (0,8 mm, 20,3 mm na L3) od J2.1 do J1.1 tworzy szczelinę pod złączami J1/J2, przecinaną przez sygnały `TGT_*` na L4. Przy zegarach JTAG/SWD do kilkunastu MHz i wylewce GND na L4 ocena: akceptowalne (spec. rozdz. 16).
- Przelotki: 339 × 0,6 / 0,3 mm, w tym 229 GND — zszycie wylewek L1/L4 z płaszczyzną L2.
- Szerokości ścieżek: 0,2–0,8 mm; zasilanie 0,5–0,8 mm.

Odstępstwa od rozdz. 16 specyfikacji, przyjęte ze względu na miejsce na prowadzenie ścieżek (ocena przy uruchomieniu, rozdz. 18):

| Wytyczna | Rev. A |
|---|---|
| kwarc tuż przy XCSI/XCSO | ok. 5 mm od pinów (ścieżki 6,9 / 7,8 mm) |
| kondensatory odsprzęgające przy pinach FT232H | VPLL, VPHY, VCCD, VREGIN: 3,5–5 mm od pinów |
| translatory przy złączach | U6 (`TCK`) i U9 (`TDI`) przy FT232H |

## 6 Symulacje

Symulacje ngspice obwodów wydzielonych ze schematu: dzielnik progów komparatora (`VTH_A` ≈ 0,43 V, `VTH_B` ≈ 0,29 V), dzielniki wejść komparatora z `VREF` i `I2C_VCC`, klucze Q2/Q3 (`I2C_PWR_EN`, `I2C_WP_LO`), impedancja odsprzęgania szyn (`5V_USB` 0,021 Ω, `3V3_FT` 0,049 Ω, `3V3` 0,030 Ω, `VREF` 0,104 Ω przy 1 MHz), prąd rozruchowy szyny `3V3`. Wynik: 14 obwodów zgodnych z oczekiwaniami, 1 pominięty (dzielnik R31/R30 linii WP — brak punktu pracy przy wyłączonym Q3, obwód poprawny), 0 niezgodnych. Analiza termiczna: brak zgłoszeń (pobór < 350 mA, rozdz. 4.4).

## 7 Wykonalność produkcyjna

| Parametr | Wartość | Próg technologii (JLCPCB, 4 warstwy) |
|---|---|---|
| Ścieżka / odstęp min. | 0,20 / 0,20 mm | 0,09 / 0,09 mm |
| Otwór min. | 0,30 mm | 0,30 mm bez dopłaty |
| Przelotka | 0,60 / 0,30 mm | 0,45 / 0,3 mm bez dopłaty |
| Via-in-pad | brak | – |
| Odstęp miedzi od krawędzi | ≥ 0,5 mm | 0,2–0,3 mm |

Wiercenia: 339 przelotek 0,3 mm, 24 × 1,0 mm (złącza J1, J2, J4), 4 × 0,6 mm i 2 × 0,65 mm NPTH (gniazdo USB-C), 3 × 2,7 mm (otwory montażowe). Impedancja kontrolowana nie jest wymagana w zamówieniu — para USB została policzona dla standardowego stosu JLC04161H-7628.

## 8 Pliki produkcyjne

| Plik | Zawartość |
|---|---|
| `prod/UniProg.zip` | Gerbery 4 warstw miedzi, maski, pasty, nadruki, obrys; wiercenia PTH i NPTH (13 plików, wyrównane, obrys 88 × 32 mm) |
| `prod/sch/UniProg.pdf` | schemat |
| `prod/pcb/UniProg.pdf` | rysunek PCB |
| `media/UniProg_{angle,front,back}.png` | rendery 3D |

Pliki generują jobsety KiCad (`pcb/gen_gerber.kicad_jobset`, `gen_prod.kicad_jobset`, `gen_media.kicad_jobset`) z bieżącej wersji schematu i PCB. Zestawienie elementów z numerami części: specyfikacja, rozdz. 15.

## 9 Wynik

Płytka rev. A jest gotowa do wykonania. Połączenia są zgodne ze specyfikacją pin po pinie, para USB spełnia wymagania USB 2.0 HS, DRC i ERC nie zgłaszają błędów.

Uwagi do kolejnej rewizji (nie blokują rev. A):

1. `VREF_IN` na warstwie zewnętrznej — usunięcie szczeliny w płaszczyźnie `3V3` pod J1/J2.
2. Kwarc, kondensatory odsprzęgające FT232H oraz U6/U9 bliżej pinów i złączy, zależnie od wyników uruchomienia.
3. Pady testowe na szynach zasilania i liniach sterujących, numery LCSC w BOM — przy montażu maszynowym.
4. Footprint R59 (0603) między `TDO_A` a `MP_TDI` — rozdz. 10.

## 10 Modyfikacja po wykonaniu: R59 (UART)

Płytki rev. A są modyfikowane po montażu: rezystor **R59 4,7 kΩ** (0603 lub 0402) dolutowany nad U5 (SN74CBTLV3257) między pin 5 (`TDO_A`, 2B1) a pin 11 (`MP_TDI`, 3B1). Rezystor doprowadza dane odbierane od targetu do wejścia RXD FT232H w trybie UART (ADR 0015, specyfikacja rozdz. 7 i 13).

- Pliki KiCad i pliki produkcyjne rev. A **nie zawierają** R59 — odzwierciedlają płytkę w stanie z produkcji; footprint przewiduje kolejna rewizja.
- Płytka bez R59 działa we wszystkich trybach; UART korzysta wtedy z transportu programowego (do 115 200 bit/s). Program rozpoznaje wariant automatycznie (ADR 0016).
- Sprawdzenie po montażu: test płytki, kroki E1–E2 (`MP_TDO` podąża za `MP_TDI`), oraz pętla zwrotna UART (TS-13) — [protokół testów](app/testy-sprzetowe.md).
