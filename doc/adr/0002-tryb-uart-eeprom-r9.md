# 0002. Tryb UART w EEPROM FT232H i rezystor szeregowy w linii TDO

**Stan:** przyjęta · **Data:** 2026-10-09
**Dotyczy:** pcb, fw

## Kontekst

Tryb MPSSE jest włączany programowo przez narzędzie (OpenOCD, flashrom, openFPGALoader, pyftdi). Między sesjami, po zamknięciu urządzenia przez libftdi/pyftdi, FT232H wraca do trybu zapisanego w EEPROM. W żadnym z tych trybów wszystkie piny nie są wejściami (DS_FT232H tab. 3.4–3.8):

- UART: ADBUS0 (TXD), ADBUS2 (RTS#) i ADBUS4 (DTR#) są wyjściami,
- 245 FIFO: ACBUS0 (RXF#) i ACBUS1 (TXE#) są wyjściami, a przy niskim RD# (ACBUS2) układ steruje całą szyną ADBUS.

ADBUS2 jest połączony przez mux z wyjściem translatora T3 (TDO/MISO). Przy podłączonym VREF oba wyjścia pracowałyby przeciwko sobie bez ograniczenia prądu.

## Rozważane warianty

1. **245 FIFO.** ACBUS0 sterowałby `MODE_SWD`, a pull-down na ACBUS2 (`AUX_DIR`) aktywowałby RD#; kolizje na wielu liniach.
2. **UART bez zmian w układzie.** Kolizja ADBUS2 z T3 bez ograniczenia prądu.
3. **UART i rezystor szeregowy 330 Ω między ADBUS2 a mux ch2.A.**

## Decyzja

Wariant 3. EEPROM w trybie UART, ACBUS0–6 i 8–9 jako TriSt-PU, VCP wyłączony (D2XX), opcje „Suspend on ACBUS7 low”, „pull-down in suspend” i „remote wakeup” wyłączone. R9 = 330 Ω w linii `MP_TDO` → `TDO_MUX`.

## Konsekwencje

- Prąd kolizji ADBUS2 z T3 ograniczony do ok. 10 mA przy 3.3 V.
- ADBUS2 jest wejściem w MPSSE, więc R9 tworzy jedynie filtr RC z pojemnością wejścia i muxa (ok. 15 pF, τ ≈ 5 ns), pomijalny przy zegarze do 30 MHz.
- ADBUS0 (TXD = 1) ustawia TCK w stanie wysokim; ADBUS4 (DTR# nieaktywny = 1) pokrywa się ze stanem pull-upu `DIO_DIR`.
- EEPROM jest obowiązkowy. Bez niego obowiązują ustawienia fabryczne (UART, ACBUS0–6 TriSt-PU, ACBUS7 TriSt-PD), zgodne z tą decyzją, ale bez opisu urządzenia.
