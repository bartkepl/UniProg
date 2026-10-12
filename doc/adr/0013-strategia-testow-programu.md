# 0013. Strategia testów programu: symulator programatora, atrapy narzędzi, testy sprzętowe z protokołem

**Stan:** proponowana · **Data:** 2026-10-12
**Dotyczy:** app

## Kontekst

Program powstaje równolegle z płytką i większość kodu musi być gotowa i sprawdzona przed jej zmontowaniem. Zachowanie, którego nie da się sprawdzić bez sprzętu (USB, sterownik, napięcia, czasy, narzędzia na prawdziwych układach), musi zostać zweryfikowane w powtarzalny sposób po montażu.

## Rozważane warianty

1. Testy wyłącznie na sprzęcie — blokuje rozwój do czasu montażu, trudne do automatyzacji.
2. **Symulator programatora i modeli pamięci, atrapy narzędzi zewnętrznych, testy GUI w trybie offscreen, testy zgodności z dokumentacją; testy sprzętowe prowadzone przez program z protokołem.**

## Decyzja

Wariant 2. Szczegóły: `doc/app/testy.md`.

- pytest dla rdzenia i symulacji, pytest-qt (offscreen) dla GUI,
- atrapy narzędzi odtwarzają zapisane wyjście OpenOCD, openFPGALoadera i flashroma (sukces i błędy),
- testy zgodności porównują model złączy i stany GPIO z tabelami w `doc/uniprog.md`,
- testy sprzętowe TS-01…TS-12 prowadzone przez dialog „Test płytki” i operacje programu; protokół w `doc/app/testy-sprzetowe.md`.

## Konsekwencje

- Symulator musi odwzorowywać zachowanie istotne dla logiki (polling ACK, WIP, ochrona bloków, kolejność zapisów GPIO); rozbieżności wykryte na sprzęcie trafiają do symulatora jako nowe przypadki testowe.
- Wyjścia narzędzi do atrap zbierane z prawdziwych uruchomień w etapie M5 uzupełniają wzorce przygotowane wcześniej.
- CI (Windows) uruchamia całość testów bez sprzętu.
