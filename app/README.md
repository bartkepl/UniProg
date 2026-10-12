# Uniprog — program konfiguracyjny

Program z graficznym interfejsem do obsługi programatora Uniprog. Dokumentacja: [`doc/app/`](../doc/app/index.md).

## Środowisko deweloperskie (Windows)

```
cd app
python -m venv .venv
.venv\Scripts\python -m pip install -e .[dev]
```

## Uruchamianie

```
.venv\Scripts\python -m uniprog          # programator sprzętowy
.venv\Scripts\python -m uniprog --sim    # symulowany programator
```

## Kontrola jakości

```
.venv\Scripts\python -m ruff check .
.venv\Scripts\python -m ruff format --check .
.venv\Scripts\python -m mypy
.venv\Scripts\python -m pytest --cov
```

Te same kroki wykonuje CI (`.github/workflows/app-ci.yml`).

## Struktura

Pakiety i zależności między warstwami: [`doc/app/architektura.md`](../doc/app/architektura.md). Tylko `uniprog.gui` importuje Qt (test `test_core_layers_do_not_import_qt`).

## Paczka instalacyjna

```
.venv\Scripts\python -m pip install -e .[build]
.venv\Scripts\python packaging\build.py            # dist\uniprog (PyInstaller --onedir)
vpk pack --packId Uniprog --packVersion 0.0.1 --packDir dist\uniprog --mainExe uniprog.exe --icon packaging\uniprog.ico
```

Wydanie: tag `app-vX.Y.Z` (zgodny z wersją w `pyproject.toml`) uruchamia `.github/workflows/app-release.yml`: testy, build, `vpk pack`, publikacja w GitHub Releases. Ikona: `packaging/make_icon.py` generuje `uniprog.ico` z `src/uniprog/gui/resources/uniprog.svg`.
