# 0006. Złącza Tag-Connect: obudowane 2.54 mm pod kable TC20x0-IDC-NL

**Stan:** przyjęta · **Data:** 2026-10-09
**Dotyczy:** pcb

## Kontekst

Wstępny projekt przewidywał J2 jako złącze Cortex Debug 2×5 1.27 mm. Kabel TC2050-IDC-NL kończy się wtykiem IDC 2×5 w rastrze 2.54 mm; do 1.27 mm pasuje inny kabel (wariant -050). W standardzie Cortex pin 7 jest kluczem i bywa zaślepiony we wtykach, a w Uniprogu przenosi sygnał AUX.

Rysunki producenta (TC2030-IDC-NL, TC2050-IDC-NL) potwierdzają mapowanie 1:1: pin n stopki Tag-Connect = pin n wtyku IDC. Wtyki IDC mają występ klucza.

## Rozważane warianty

1. J2 1.27 mm (Cortex) z kablem TC2050-IDC-NL-050.
2. **J1 i J2 jako obudowane złącza 2.54 mm (box header) z wycięciem klucza, kable TC2030-IDC-NL i TC2050-IDC-NL.**

## Decyzja

Wariant 2. J4 (I2C) również jako obudowane złącze 2×4 2.54 mm.

## Konsekwencje

- Obudowa wymusza orientację wtyku; pin 7 jest dostępny.
- Jeden typ kabli dla wszystkich płytek z TC2030 i TC2050.
- Złącza THT; pozostałe elementy SMD po jednej stronie płytki.
