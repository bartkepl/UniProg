# 0001. Zasilanie FT232H: VREGIN 5 V, osobne szyny 3V3_FT i 3V3

**Stan:** przyjęta · **Data:** 2026-10-09
**Dotyczy:** pcb

## Kontekst

FT232H ma wewnętrzny regulator 3.3 V / 1.8 V. Datasheet (DS_FT232H v1.81, tab. 5.2, rozdz. 6) dopuszcza dwie konfiguracje:

- VREGIN = 5 V: VCCD jest wyjściem 3.3 V zasilającym VCCIO, VPHY i VPLL (rys. 6.1, przykład bus-powered),
- VREGIN = 3.3 V z zewnętrznego regulatora: VCCD staje się wejściem (rys. 6.3, przykład self-powered).

Dla VREGIN = 3.3 V datasheet podaje zakres 3.3–3.6 V, czyli minimum równe wartości nominalnej typowego LDO 3.3 V. Regulator z tolerancją ±1–2 % może dawać napięcie poniżej tego minimum.

## Rozważane warianty

1. **Jedna szyna 3V3 z zewnętrznego LDO, VREGIN = 3.3 V.** Prostsze rozprowadzenie zasilania, ale praca na dolnej granicy zakresu VREGIN i konfiguracja opisana w datasheecie tylko dla zasilania własnego.
2. **VREGIN = 5 V, VCCD jako źródło `3V3_FT` dla FT232H, zewnętrzne LDO dla reszty logiki.** Konfiguracja referencyjna producenta dla zasilania z magistrali.

## Decyzja

Wariant 2. `3V3_FT` zasila wyłącznie FT232H (VCCIO, VPHY, VPLL) i EEPROM 93LC56B. `3V3` z TLV75533 zasila mux, translatory, bufor I2C, komparator, LED i klucz zasilania I2C.

## Konsekwencje

- Dwie szyny o tym samym napięciu nominalnym. Piny I/O FT232H tolerują 5 V (DS tab. 5.3), więc różnica napięć i kolejność narastania szyn nie powodują przepływu prądu.
- Pull-upy na pinach GPIO FT232H są podłączone do `3V3`; pull-up RESET# i EEPROM do `3V3_FT`.
- Odpada zależność od rewizji krzemu przy zasilaniu VREGIN napięciem 3.3 V.
