# 0008. Instalator i aktualizacje: Velopack; menedżer narzędzi zewnętrznych

**Stan:** przyjęta · **Data:** 2026-10-12
**Dotyczy:** app

## Kontekst

Program ma być instalowany przez osoby bez środowiska Pythona, aktualizować się samodzielnie i zapewniać obecność narzędzi zewnętrznych (OpenOCD, openFPGALoader), które nie wchodzą w skład paczki z powodów licencyjnych i rozmiaru (ADR 0007). Dla Windows:

- OpenOCD ma oficjalne samodzielne wydania xPack (ZIP z sumą SHA-256),
- openFPGALoader publikuje dla Windows wyłącznie pakiety MSYS2 zależne od bibliotek MSYS2,
- flashrom nie ma oficjalnych binariów dla Windows.

## Rozważane warianty

1. Instalator MSI/Inno Setup bez aktualizacji automatycznych; narzędzia instalowane ręcznie.
2. **Velopack** (MIT): instalator `Setup.exe` w profilu użytkownika, aktualizacje pełne i różnicowe z GitHub Releases, pakiet Pythona `velopack` (`App().run()`, `UpdateManager`, `GithubSource`); osobny menedżer narzędzi w programie.
3. Paczka zawierająca narzędzia zewnętrzne — wymaga dystrybucji binariów GPL razem z programem i ich aktualizacji przy każdym wydaniu programu.

## Decyzja

Wariant 2. Narzędzia zewnętrzne instaluje i aktualizuje menedżer w programie: OpenOCD z wydań xPack, openFPGALoader z wydań repozytorium Uniprog (statyczny build z CI, ADR 0012), flashrom wyłącznie wykrywany. Szczegóły: `doc/app/narzedzia.md`, rozdz. 5.

## Konsekwencje

- Instalacja bez uprawnień administratora; aktualizacja programu po potwierdzeniu użytkownika.
- Aktualizacje programu i pobieranie openFPGALoadera korzystają wyłącznie z publicznych wydań GitHub (bez tokenu). Do czasu upublicznienia repozytorium funkcje te są nieaktywne, a paczki instaluje się ręcznie (zmiana 2026-10-12: repozytorium zostaje upublicznione wkrótce, obsługa tokenu nie uzasadnia dodatkowej zależności i przechowywania poświadczeń).
- Budowa paczek w CI wymaga .NET SDK (narzędzie `vpk`) na maszynie budującej.
- Paczka: PyInstaller `--onedir` (biblioteki Qt i libusb jako wymienialne pliki DLL, wymóg LGPL), teksty licencji w katalogu `licenses` instalacji i w programie; `vpk pack` tworzy `Setup.exe`, wersję przenośną i kanał aktualizacji; workflow `app-release.yml` publikuje je dla tagu `app-v*`.
- Instalator nie jest podpisany (zmiana 2026-10-12). Pierwsza instalacja wywołuje ostrzeżenie SmartScreen „Nieznany wydawca”, opisane w dokumentacji użytkownika; aktualizacje przez Velopack przebiegają bez ostrzeżeń. Podpis wymagałby rocznie opłacanego certyfikatu i weryfikacji tożsamości u wystawcy; certyfikat self-signed nie usuwa ostrzeżenia.
