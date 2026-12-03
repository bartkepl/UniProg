# openFPGALoader — własny build

Przepływ `.github/workflows/tools-openfpgaloader.yml` buduje samodzielny `openFPGALoader.exe` (MSYS2 UCRT64, linkowanie statyczne) ze wskazanego wydania openFPGALoadera i publikuje go w wydaniu `tools-openfpgaloader-v<wersja>` tego repozytorium (ADR 0012). Menedżer narzędzi programu pobiera stamtąd plik `openFPGALoader-win64.zip` i sprawdza sumę SHA-256.

Łatki w katalogu `patches/` (`*.patch`, format `git diff` względem drzewa źródeł openFPGALoadera) są nakładane w kolejności nazw przed kompilacją. Projekt nie zgłasza zmian do openFPGALoadera; łatki istnieją wyłącznie w tym repozytorium.
