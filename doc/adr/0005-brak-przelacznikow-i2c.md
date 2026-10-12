# 0005. Port I2C bez przełączników: programowe zasilanie i WP, stałe pull-upy

**Stan:** przyjęta · **Data:** 2026-10-09
**Dotyczy:** pcb, fw

## Kontekst

Wstępny projekt przewidywał czteropozycyjny przełącznik DIP: zasilanie pamięci z programatora, pull-upy SDA/SCL, WP do GND, rezerwa. Taki układ ma wady:

- włączenie zasilania z programatora przy zasilonym targecie 1.8 V wymusza ok. 3.0 V na jego szynie (dioda D4 chroni tylko szynę programatora),
- jeden styk dla dwóch pull-upów łączy SDA i SCL przez 9.4 kΩ w pozycji OFF,
- WP zwierany bezpośrednio do GND zwiera zasilanie płytki, która ma WP podłączony do VCC,
- każde ustawienie ręczne wymaga instrukcji i jest źródłem pomyłek.

Program konfiguracyjny steruje programatorem i może sprawdzić stan napięć przed włączeniem zasilania.

## Rozważane warianty

1. DIP z poprawkami (dwa styki pull-upów, rezystor w WP, ostrzeżenie na sitodruku).
2. **Sterowanie programowe:** klucz zasilania, detekcja napięcia `I2C_VCC`, tranzystor wymuszający WP = 0, pull-upy na stałe.

## Decyzja

Wariant 2:

- klucz Q1 (P-MOSFET) sterowany `I2C_PWR_EN` (ACBUS6) przez Q2, domyślnie wyłączony,
- komparator IC2B wykrywa `I2C_VCC` powyżej ok. 0.57 V (`I2C_VCC_OK`, ACBUS5); program włącza Q1 tylko przy braku napięcia z targetu,
- pull-upy 4.7 kΩ do `I2C_VCC` zamontowane na stałe,
- WP: 100 kΩ do GND oraz Q3 (2N7002) z rezystorem 1 kΩ, sterowany `I2C_WP_LO` (ACBUS7).

## Konsekwencje

- Płytka nie ma elementów konfigurowanych ręcznie; instrukcja podłączenia ogranicza się do wyboru złącza i kabla.
- Stałe pull-upy równolegle z pull-upami płytki dają wypadkowo co najmniej ok. 1.5 kΩ (≤ 2.2 mA przy 3.3 V).
- Włączenie zasilania targetu po włączeniu Q1 nie jest wykrywane (napięcie podtrzymuje programator); program ostrzega o tym w instrukcji.
- ACBUS7 musi pozostać GPIO: opcja EEPROM „Suspend on ACBUS7 low” wyłączona (ADR 0002).
- Wszystkie linie ACBUS0–7 są zajęte.
