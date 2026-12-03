# 0019. Option bytes STM32: odczyt, mapy pól, zapis z weryfikacją

**Stan:** przyjęta · **Data:** 2026-12-03
**Dotyczy:** app

## Kontekst

- WF-23 wymaga odczytu i zapisu option bytes STM32 poleceniami sterownika rodziny w OpenOCD, z odczytem i porównaniem przed zapisem. Odczyt (etap M2) wypisywał wynik wyłącznie do logu.
- Sterowniki flash OpenOCD 0.12.0 udostępniają różne polecenia (źródła `src/flash/nor/stm32f1x.c`, `stm32f2x.c`, `stm32l4x.c`, `stm32h7x.c`):
  - `stm32f1x options_write <bank> (SWWDG|HWWDG) (RSTSTOP|NORSTSTOP) (RSTSTNDBY|NORSTSTNDBY) [USEROPT <16 bit>]` — zaczyna od bieżących opcji, zmienia wymienione bity; odczyt (`options_read`) podaje stan watchdoga, trybów STOP/STANDBY, dane użytkownika i RDP z rejestru OBR, przeładowywanego resetem systemu;
  - `stm32f2x options_write <bank> <user_options> [<boot_add0> <boot_add1>]` — `user_options` to bity 2–7 FLASH_OPTCR (oraz 8–11 w układach z opcjami dodatkowymi); adresy startu obowiązkowe w STM32F7; odczyt: `stm32f2x user_options 0x…[, boot_add0 …, boot_add1 …]`;
  - `stm32l4x option_write <bank> <offset> <wartość> [maska]` / `option_read` — rejestr FLASH_OPTR (offset 0x20; 0x40 w STM32U5/L5), RDP w bitach 7:0;
  - `stm32h7x option_write` / `option_read` — odczyt FLASH_OPTSR_CUR (0x1C), zapis przez FLASH_OPTSR_PRG (0x20), RDP w bitach 15:8.
- Błędne option bytes mogą utrudnić dalszą pracę z układem (watchdog sprzętowy, wybór startu), a RDP poziomu 2 blokuje układ trwale.
- Program nie ma map pól dla wszystkich rodzin zweryfikowanych z podręcznikami ST; dostępny sprzęt (STM32 użytkownika) pozwala sprawdzić tylko jedną rodzinę (plan, H4).

## Rozważane warianty

1. **Mapy pól w programie dla sterowników o stałym znaczeniu bitów i rodzin z opisem; dla pozostałych — edycja wartości rejestru**; bity RDP zawsze poza zapisem.
2. Edycja wyłącznie wartości rejestru we wszystkich rodzinach — bez opisu pól, większe ryzyko pomyłki.
3. Pełne mapy wszystkich rodzin przed udostępnieniem zapisu — wymaga weryfikacji każdej rodziny na sprzęcie, niedostępnym w projekcie.

## Decyzja

Wariant 1 (`tools/stm32_options.py`, okno *Option bytes*).

- Stan option bytes: jedna wartość na sterownik — `stm32f1x`: bit 0 WDG_SW, 1 nRST_STOP, 2 nRST_STDBY, bity 16–31 dane użytkownika; `stm32f2x`: `user_options` (adresy startu przepisywane bez zmian); `stm32l4x`, `stm32h7x`: wartość rejestru opcji.
- Mapy pól: `stm32f1x` (WDG_SW, nRST_STOP, nRST_STDBY, DATA) i `stm32f2x` (BOR_LEV, WDG_SW, nRST_STOP, nRST_STDBY) — znaczenie ustalone przez polecenia OpenOCD; rodziny STM32L4 i STM32G4 — FLASH_OPTR (pozycje bitów z nagłówków CMSIS ST `stm32l476xx.h`, `stm32g474xx.h`; znaczenie wg RM0351, RM0440). Pozostałe rodziny (G0, WB, U5, H7): edycja wartości rejestru z listą zmienionych bitów.
- Zapis zablokowany, gdy zmienia bity spoza pól zapisywalnych: RDP (`stm32l4x` bity 7:0, `stm32h7x` bity 15:8) oraz bity, których polecenie `options_write` nie zmienia (`stm32f1x`, `stm32f2x`); RDP zmienia wyłącznie operacja „Zdejmij RDP”, poziom 2 nie jest osiągalny z programu.
- Przebieg: operacja *Option bytes* (odczyt) → okno z polami → zapis z potwierdzeniem i listą zmian (pole: stara → nowa) → zadanie OpenOCD z zapisem i odczytem w jednej sesji (`stm32f1x`: odczyt po `reset halt`) → porównanie bitów zapisywalnych; niezgodność kończy operację błędem weryfikacji. Wpis w logu operacji z zapisaną wartością.
- Zapis maskowany (`stm32l4x`, `stm32h7x`): maska obejmuje wyłącznie zmienione bity zapisywalne.
- Okno oznacza zapis jako niesprawdzony na sprzęcie do czasu testu H4.

## Konsekwencje

- Nowa rodzina z mapą pól — wpis w `FAMILY_FIELDS` z odwołaniem do podręcznika ST; rodzina bez mapy działa od razu w trybie wartości rejestru.
- Część ustawień obowiązuje dopiero po resecie lub odłączeniu zasilania (komunikat OpenOCD i ostrzeżenie w oknie); weryfikacja porównuje zawartość rejestru opcji odczytaną w tej samej sesji.
- Test H4 na układzie użytkownika potwierdza przebieg dla jednej rodziny; pozostałe rodziny pozostają oznaczone jako niesprawdzone na sprzęcie (plan, rozdz. 2.3).
