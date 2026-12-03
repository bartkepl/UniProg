# 0018. Instalator WinUSB: build wdi-simple w CI i wywołanie z programu

**Stan:** przyjęta · **Data:** 2026-12-03
**Dotyczy:** app, CI

## Kontekst

- ADR 0011 przyjmuje instalację WinUSB przez `wdi-simple` (libwdi) z podniesieniem uprawnień, z Zadig jako ścieżką zastępczą; sposób dostarczenia programu i składnię wywołania pozostawia do ustalenia.
- libwdi nie publikuje plików wykonywalnych `wdi-simple` (wydania zawierają wyłącznie Zadig). Projekt nie korzysta z plików budowanych przez osoby trzecie bez kontroli źródła i nie zgłasza zmian do innych projektów.
- libwdi osadza w `wdi-simple.exe` instalatory 32- i 64-bitowe oraz pliki redystrybucyjne WinUSB z WDK 8 (`winusbcoinstaller2.dll`, `WdfCoInstaller01011.dll`); obsługa libusb-win32 i libusbK zależy od zdefiniowania katalogów w `msvc/config.h`. Projekt CI libwdi pobiera WDK 8 redistributable z serwera Microsoft i buduje rozwiązanie MSBuild dla Win32 i x64.
- Projekty MSVC libwdi v1.5.1 wymagają toolsetu Visual Studio 2022 (v143).
- `wdi-simple` w konfiguracji Release ma manifest `requireAdministrator`; wyjście procesu uruchomionego z podniesieniem uprawnień nie jest dostępne przez potok procesu nadrzędnego. Kod wyjścia jest wynikiem libwdi (0 — sukces, wartości ujemne — błędy `WDI_ERROR_*`).

## Rozważane warianty

1. **Build w CI repozytorium z oznaczonego wydania libwdi, plik w paczce programu** — kontrola źródła i wersji, brak pobierania w czasie pracy programu, działanie bez dostępu do sieci.
2. Pobieranie przez menedżer narzędzi z wydań repozytorium — wymaga publicznego repozytorium (ADR 0008) i dostępu do sieci przy pierwszym uruchomieniu.
3. Wywołanie libwdi przez `ctypes` z biblioteki DLL — wymaga podniesienia uprawnień całego programu.

## Decyzja

Wariant 1.

- Przepływ `.github/workflows/wdi-simple.yml` (ręcznie, wywoływany z `app-release.yml`): libwdi z tagu v1.5.1, WDK 8 redistributable (jak w CI libwdi), `msvc/config.h` z wyłączonymi katalogami libusb-win32 i libusbK (wyłącznie WinUSB), MSBuild Release Win32 i x64 na obrazie `windows-2022`. Artefakt `wdi-simple`: `wdi-simple.exe` (x64), tekst licencji LGPL-3.0, opis źródła.
- Paczka programu: katalog `bin` (`wdi-simple.exe`), licencja w katalogu `licenses`. Build lokalny: artefakt pobierany do `app/packaging/bin` (`gh run download -n wdi-simple`); bez niego paczka nie zawiera instalatora, a program pokazuje instrukcję Zadig.
- Wywołanie (`tools/wdi.py`): `ShellExecuteEx` z czasownikiem `runas` dla `cmd.exe /s /c "wdi-simple.exe … > log 2>&1"` w katalogu tymczasowym; parametry: `--vid 0x1209 --pid 0x0001 --type 0 --name Uniprog --manufacturer Uniprog --inf uniprog.inf --dest <katalog> --timeout 120000 --log 1`. Wynik: kod wyjścia jako liczba ze znakiem z opisem błędu libwdi, log `wdi-simple` w logu programu; odmowa w oknie UAC (błąd 1223) — „anulowane”.
- Interfejs: Programator → Sterownik USB — stan sterownika bieżącego programatora, przycisk instalacji (ponownej instalacji), wynik i log, instrukcja Zadig jako ścieżka zastępcza. Instalacja zablokowana dla urządzenia 0403:6014 (sterownik wyłącznie dla pary Uniprog, ADR 0014); dozwolona bez podłączonego programatora. Po zakończeniu — ponowne skanowanie urządzeń.
- Tryb demonstracyjny: instalacja symulowana, bez zmian w systemie.

## Konsekwencje

- libwdi podpisuje pakiet sterownika certyfikatem generowanym lokalnie i instaluje go w magazynie zaufanych wydawców komputera; zachowanie przy włączonym Secure Boot i zasadach integralności sterowników — do sprawdzenia na sprzęcie (plan, test H2). Ścieżka zastępcza: Zadig.
- Zmiana wersji libwdi — zmiana `LIBWDI_REF` w przepływie i wpisu w `THIRD_PARTY_LICENSES.md`.
- `wdi-simple.exe` jest osobnym programem na licencji LGPL-3.0, wymienialnym przez użytkownika; źródło i sposób budowania wskazane w `THIRD_PARTY_LICENSES.md`.
- Pliki WinUSB i WDF z WDK 8 są osadzone zgodnie z licencją redystrybucji WDK; w systemach Windows 8 i nowszych WinUSB jest składnikiem systemu.
