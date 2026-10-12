# 0009. Architektura programu: rdzeń bez Qt, wątek urządzenia, model zadań

**Stan:** proponowana · **Data:** 2026-10-12
**Dotyczy:** app

## Kontekst

Program steruje jednym zasobem fizycznym (FT232H), który w danej chwili może być otwarty tylko przez jeden proces, a przed uruchomieniem narzędzia zewnętrznego musi zostać zwolniony. Operacje trwają od ułamka sekundy do minut, interfejs nie może się blokować, a programator musi wracać do stanu domyślnego po każdej operacji, także po błędzie. W kolejnej wersji przewidziany jest tryb seryjny (powtarzanie sekwencji operacji dla wielu płytek). Większość logiki ma być testowana bez sprzętu i bez interfejsu.

## Rozważane warianty

1. Logika w klasach Qt (`QThread`, `QProcess`, sygnały w całym kodzie) — prostsze połączenie z GUI, ale testy wymagają Qt, a tryb seryjny i skrypty testowe są związane z interfejsem.
2. **Rdzeń w czystym Pythonie** (`hw`, `memories`, `targets`, `tools`, `storage`, `core`), jeden wątek urządzenia z kolejką poleceń, operacje jako zadania złożone z kroków, adapter zdarzeń do sygnałów Qt w `gui/bridge.py`.
3. Asynchroniczny rdzeń (`asyncio`) — pyftdi i pyusb są synchroniczne; korzyść niewielka przy jednym urządzeniu.

## Decyzja

Wariant 2. Szczegóły: `doc/app/architektura.md`.

- Wszystkie wywołania pyftdi wykonuje jeden wątek `DeviceService`.
- Automat stanów urządzenia: BRAK, WYKRYTE, BŁĄD_STEROWNIKA, BEZCZYNNE, ZAJĘTE_WEWN, ZWOLNIONE.
- Operacja = `Job` (lista kroków); `JobRunner` gwarantuje przywrócenie stanu domyślnego w bloku `finally`.
- Interfejs `Board` z implementacją sprzętową (pyftdi) i symulacyjną.

## Konsekwencje

- Rdzeń testowalny w pytest bez Qt i bez sprzętu; symulator służy też jako tryb demonstracyjny.
- Tryb seryjny (v1.x) to pętla nad tym samym `Job`, bez zmian w warstwach rdzenia.
- Procesy narzędzi uruchamiane przez `subprocess` w rdzeniu, nie przez `QProcess`.
- Wymagana dyscyplina importów (żadnego Qt poza `gui/`), sprawdzana testem.
