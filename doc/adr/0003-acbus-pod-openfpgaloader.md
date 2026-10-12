# 0003. Przydział ACBUS zgodny z kablem `ft232` openFPGALoadera

**Stan:** przyjęta · **Data:** 2026-10-09
**Dotyczy:** pcb, fw

## Kontekst

openFPGALoader z kablem `-c ft232` (`src/cable.hpp`: `FTDI_SER(0x0403, 0x6014, FTDI_INTF_A, 0x08, 0x0B, 0x08, 0x0B)`) ustawia na górnym bajcie (ACBUS) kierunek 0x0B i wartość 0x08: ACBUS0 = 0, ACBUS1 = 0, ACBUS3 = 1 jako wyjścia. Wstępny przydział umieszczał na ACBUS3 wyjście komparatora `VREF_OK`, co przy braku VREF dawało zwarcie dwóch wyjść.

Program pracuje bez wiedzy o płytce, a definicji kabla nie da się zmienić z linii poleceń.

## Rozważane warianty

1. Rezystor szeregowy w linii `VREF_OK` przy zachowaniu przydziału. Ogranicza prąd, ale ACBUS3 nadal nie odczytuje komparatora w czasie pracy openFPGALoadera.
2. Własna definicja kabla w openFPGALoaderze. Wymaga zmian w projekcie zewnętrznym.
3. **Przydział ACBUS, w którym stany narzucone przez kabel `ft232` są nieszkodliwe.**

## Decyzja

Wariant 3:

| Pin | Stan z `ft232` | Funkcja |
|---|---|---|
| ACBUS0 | 0 | `MODE_SWD` = 0, tryb JTAG (pożądany) |
| ACBUS1 | 0 | `AUX_DATA`, połączony przez 1 kΩ |
| ACBUS2 | wejście | `AUX_DIR` z pull-downem, U11 jako wejście |
| ACBUS3 | 1 | `LED_ACT`, dioda ACT świeci w czasie pracy |
| ACBUS4, ACBUS5 | wejście | `VREF_OK`, `I2C_VCC_OK` (przez 1 kΩ) |
| ACBUS6, ACBUS7 | wejście | `I2C_PWR_EN`, `I2C_WP_LO` z pull-downem, wyłączone |

## Konsekwencje

- openFPGALoader i flashrom (który nie używa ACBUS przy `type=232H`) działają z płytką bez konfiguracji.
- Wyjścia komparatora mają rezystory 1 kΩ na wypadek narzędzia ustawiającego ACBUS4/5 jako wyjścia.
- Zmiana mapy GPIO wymaga aktualizacji konfiguracji w `fw/` i w programie konfiguracyjnym.
