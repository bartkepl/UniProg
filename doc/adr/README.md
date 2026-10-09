# Rejestr decyzji projektowych

Decyzje, których uzasadnienie przestałoby być oczywiste po kilku miesiącach — w szczególności wynikające z ograniczeń FT232H (MPSSE, mapa GPIO), translatorów poziomów, zgodności pinoutów Tag-Connect lub obsługi w narzędziach (OpenOCD, flashrom, openFPGALoader, pyftdi).

Zapis obejmuje **kontekst i konsekwencje**, nie samą treść decyzji. Decyzja bez zapisanego powodu bywa odwracana przez kogoś, kto nie zna ograniczenia, które ją wymusiło.

## Format

Plik `NNNN-krotki-opis.md`, numeracja od `0001`:

```
# NNNN. Tytuł decyzji

**Stan:** proponowana | przyjęta | zastąpiona przez NNNN · **Data:** RRRR-MM-DD
**Dotyczy:** pcb | fw | doc

## Kontekst
## Rozważane warianty
## Decyzja
## Konsekwencje
```

## Indeks

| Nr | Decyzja | Stan |
|---|---|---|
