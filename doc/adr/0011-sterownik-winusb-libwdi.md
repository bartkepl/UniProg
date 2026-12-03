# 0011. Sterownik USB: WinUSB instalowany przez libwdi

**Stan:** przyjęta · **Data:** 2026-10-12
**Dotyczy:** app

## Kontekst

pyftdi, OpenOCD, openFPGALoader i flashrom używają libusb, która na Windows wymaga sterownika WinUSB (lub libusbK) dla urządzenia. Windows domyślnie przypisuje FT232H sterownik FTDI (VCP/D2XX), z którym libusb nie otworzy urządzenia. Instalacja sterownika wymaga uprawnień administratora.

## Rozważane warianty

1. Instrukcja instalacji przez Zadig — ręczna, kilka kroków, łatwo wybrać niewłaściwe urządzenie.
2. **libwdi (`wdi-simple`, LGPL-3.0) wywoływany z programu** dla pary VID/PID programatora z podniesieniem uprawnień (UAC).
3. Sterownik FTDI D2XX zamiast libusb — wymagałby innych wersji narzędzi i biblioteki własnościowej.

## Decyzja

Wariant 2, z wariantem 1 jako ścieżką zastępczą (instrukcja Zadig w programie). Program rozpoznaje brak WinUSB po błędzie otwarcia i proponuje instalację.

## Konsekwencje

- WinUSB zostaje przypisany wyłącznie parze VID/PID Uniprog zapisanej w EEPROM (ADR 0014, zmiana 2026-10-12); inne adaptery FT232H zachowują sterownik FTDI.
- `wdi-simple.exe` jest dołączony do paczki jako osobny program z tekstem licencji LGPL.
- Składnia wywołania, sposób dostarczenia `wdi-simple.exe` i obsługa wyniku: ADR 0018; zachowanie przy podpisie sterownika — test na sprzęcie (plan, H2).
