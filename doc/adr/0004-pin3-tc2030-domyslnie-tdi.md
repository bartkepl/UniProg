# 0004. Pin 3 złącza 6-pin: domyślnie TDI, rezystor szeregowy 220 Ω

**Stan:** przyjęta · **Data:** 2026-10-09
**Dotyczy:** pcb

## Kontekst

Pin 3 złącza TC2030 pełni funkcję nRESET (płytki SWD, pinout zgodny z adapterem ST-LINK) albo TDI/MOSI (płytki JTAG/SPI). Translator U12 obsługuje obie funkcje; kierunek ustala `J1P3_DIR`, a źródło strony A — mux ch3 (`MP_TDI` w trybie JTAG/SPI, `RST_A6` = 0 w trybie SWD).

openFPGALoader nie ustawia GPIO (ADR 0003), więc JTAG na złączu 6-pin działa tylko wtedy, gdy stan domyślny to U12 jako wyjście z `MP_TDI`. W tym stanie płytka SWD z podłączonym kablem ma nRESET sterowany stanem wysokim przez bezczynny programator.

## Rozważane warianty

1. **Pull-down na `J1P3_DIR` (pin 3 domyślnie w Hi-Z).** U12 w kierunku B→A steruje `P3_A`, który przez mux ch3 (S = 0) jest połączony z `MP_TDI`; kolizja z wyjściem ADBUS1. JTAG 6-pin w openFPGALoaderze przestaje działać.
2. **Pull-up na `J1P3_DIR`, R54 = 100 Ω.** Prąd kolizji przy wciśniętym przycisku reset ok. 33 mA (3.3 V) i 55 mA (5 V), powyżej dopuszczalnego prądu ciągłego U12 (±50 mA).
3. **Pull-up na `J1P3_DIR`, R54 = 220 Ω.**

## Decyzja

Wariant 3.

## Konsekwencje

- Prąd kolizji ok. 15 mA przy 3.3 V i 25 mA przy 5 V, w granicach U12.
- Stała czasowa z obciążeniem ok. 30 pF wynosi ok. 7 ns; TDI/MOSI do ok. 15 MHz.
- Wewnętrzne źródła resetu MCU (watchdog, reset programowy) nie ściągają pinu nRESET do zera, gdy programator jest bezczynny, a kabel podłączony; reset układu następuje wewnętrznie. Po uruchomieniu OpenOCD w trybie SWD pin 3 pracuje jako open-drain.
