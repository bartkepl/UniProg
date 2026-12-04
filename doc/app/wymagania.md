# Wymagania programu konfiguracyjnego

Wymagania mają identyfikatory: **WF** — funkcjonalne, **WN** — niefunkcjonalne. Priorytet:

- **v1** — wymagane w pierwszej wersji wydanej użytkownikom,
- **v1.x** — kolejne wersje; architektura v1 musi je umożliwiać bez przebudowy,
- **później** — poza planem; zapisane, aby nie zablokować ich decyzjami v1.

Każde wymaganie v1 ma kryterium akceptacji; testy z [testy.md](testy.md) odwołują się do identyfikatorów.

---

## 1. Programator

| Id | Wymaganie | Priorytet | Kryterium akceptacji |
|---|---|---|---|
| WF-01 | Program wykrywa podłączone programatory po parze VID/PID Uniprog (ADR 0014) oraz urządzenia FT232H 0403:6014 jako programatory bez konfiguracji EEPROM. | v1 | Lista urządzeń pokazuje numer seryjny i opis; podłączenie/odłączenie odświeża listę w ≤ 2 s. |
| WF-02 | Program rozpoznaje urządzenie z niewłaściwym sterownikiem (inny niż WinUSB) i prowadzi do instalacji WinUSB (ADR 0011). | v1 | Przy sterowniku FTDI VCP/D2XX program pokazuje komunikat i przycisk instalacji; po instalacji urządzenie jest dostępne bez restartu programu. |
| WF-03 | Program odczytuje na żywo `VREF_OK` i `I2C_VCC_OK`, gdy urządzenie jest bezczynne. | v1 | Zmiana stanu napięcia widoczna w pasku stanu w ≤ 1 s. |
| WF-04 | Program zapisuje i weryfikuje EEPROM FT232H zgodnie z rozdz. 6 specyfikacji (opis, numer seryjny, tryb UART, ACBUS TriSt-PU, opcje wyłączone). | v1 | Po zapisie i ponownej enumeracji odczyt EEPROM zgadza się z wzorcem bajt po bajcie (z wyjątkiem pól tekstowych). |
| WF-05 | Program ostrzega, gdy EEPROM nie ma konfiguracji Uniprog: dla urządzenia 0403:6014 prowadzi przez pierwszy zapis w FT_PROG (wartości z rozdz. 6 specyfikacji), dla urządzenia Uniprog z niezgodną konfiguracją proponuje zapis przez program. | v1 | Ostrzeżenie przy urządzeniu z pustym EEPROM lub innym opisem. |
| WF-06 | Test płytki: przełączanie linii sterujących, LED ACT, odczyt komparatorów (procedura rozdz. 18 pkt 3–4 specyfikacji). | v1 | Kreator testu prowadzi przez kroki i zapisuje wynik do logu. |
| WF-07 | Obsługa kilku programatorów podłączonych jednocześnie (wybór po numerze seryjnym). | v1 | Operacja trafia do urządzenia wybranego w pasku; narzędzia zewnętrzne dostają numer seryjny. |
| WF-08 | Wariant płytki (R59, ADR 0015) ustawiany dla numeru seryjnego: automatycznie (wykrywanie bez targetu), z R59, bez R59; ustawienie ręczne ma pierwszeństwo (ADR 0016). | v1 | Płytka z R59 i bez R59 rozpoznana poprawnie (TS-15); wariant widoczny w pasku urządzenia i w raporcie diagnostycznym. |
| WF-09 | Terminal UART (diagnostyka) z testem pętli zwrotnej na płytce z R59; podłączenie Custom (listwa 2,54 mm) z ostrzeżeniem o echu RX na J1.3 i J2.8 (ADR 0016). | v1 | Pętla zwrotna bez błędów do 1 Mbit/s (TS-13); zamknięcie sesji przywraca stan domyślny. |

## 2. Cele i podłączenie

| Id | Wymaganie | Priorytet | Kryterium akceptacji |
|---|---|---|---|
| WF-10 | Lista celów pogrupowana w kategorie, z profili w plikach danych (dane.md). | v1 | Profile z rozdz. 9 koncepcji dostępne; dodanie profilu nie wymaga zmian w kodzie. |
| WF-11 | Wybór rodziny/wariantu i złącza (TC2030, TC2050, SOIC-8) zgodnie z profilem. | v1 | Niedozwolone złącza są niedostępne. |
| WF-12 | Instrukcja podłączenia: złącze programatora, kabel, rysunek stopki od strony płytki targetu z nazwami sygnałów, lista wymagań wobec płytki, pozycja „ustawienia ręczne: brak”. | v1 | Rysunki zgodne z rozdz. 2 specyfikacji; testy porównują model pinoutu z tabelami. |
| WF-13 | Wybór profilu określa tryb programatora; tryb jest ustawiany na czas operacji, a w bezczynności programator pozostaje w stanie domyślnym (sprzet.md, rozdz. 2). Pasek stanu pokazuje tryb wybrany i tryb aktualny. | v1 | Stan GPIO w bezczynności = `DEFAULT`; w trakcie operacji zgodny z tabelą trybów. |
| WF-14 | Ostrzeżenia profilowe (np. pin 3 = nRESET na płytce SWD). | v1 | Wyświetlane w instrukcji i przed pierwszą operacją w sesji. |

## 3. Operacje

| Id | Wymaganie | Priorytet | Kryterium akceptacji |
|---|---|---|---|
| WF-20 | ARM SWD/JTAG przez OpenOCD: zapis (+ weryfikacja), weryfikacja, kasowanie, odczyt flash do pliku, reset, odczyt identyfikatora. | v1 | Na płytce STM32 z pinoutem ST-LINK operacje kończą się sukcesem; log zawiera wyjście OpenOCD. |
| WF-21 | Formaty plików ARM: ELF, HEX, BIN (z adresem bazowym). | v1 | BIN bez adresu jest odrzucany z komunikatem. |
| WF-22 | BOOT0 przez AUX na złączu 10-pin (wymuszenie stanu na czas operacji). | v1.x | Opcja w profilu STM32 przy TC2050. |
| WF-23 | Zdejmowanie zabezpieczenia odczytu (RDP poziom 1 → 0) oraz odczyt i zapis option bytes STM32 poleceniami sterownika rodziny w OpenOCD. | v1 | Przed zdjęciem RDP potwierdzenie z ostrzeżeniem o skasowaniu całego flash; RDP poziomu 2 rozpoznany i zgłoszony jako nieodwracalny; zapis option bytes poprzedzony odczytem i porównaniem. |
| WF-24 | Bootloader systemowy STM32 przez UART (AN3155): identyfikacja, zapis z weryfikacją, weryfikacja, kasowanie, odczyt, reset; na złączu 10-pin wejście do bootloadera przez BOOT0 (AUX) i reset (pin 10). | v1.x | Na płytce z R59 i bez R59 (transport programowy do 115 200 bit/s) operacje kończą się sukcesem (TS-16). |
| WF-25 | ESP przez bootloader ROM: esptool z menedżera narzędzi przez most RFC 2217 programu (RTS → reset, DTR → GPIO0); most RFC 2217 również jako sesja dla programów zewnętrznych. | v1.x | Na płytce ESP32 z linią EN na pinie 10 i GPIO0 na pinie 7 identyfikacja i zapis kończą się sukcesem bez przycisków (TS-17). |
| WF-26 | AVR przez UPDI (tinyAVR 0/1/2, megaAVR 0): identyfikacja (SIB, sygnatura), zapis z weryfikacją, weryfikacja, kasowanie całości (także układu zablokowanego), odczyt flash; linia jednoprzewodowa TXD przez rezystor 1 kΩ i RXD na pinie UPDI. | v1.x | Na płytce z ATtiny serii 0/1 operacje kończą się sukcesem na obu złączach (TS-18). |
| WF-27 | MSP430 FRAM przez bootloader BSL (SLAU550): identyfikacja bez hasła, zapis z weryfikacją, weryfikacja z hasłem z wektorów pliku, kasowanie, reset; wejście do BSL przez TEST (AUX) i RST (pin 10) na złączu 10-pin; pliki TI-TXT. | v1.x | Na płytce MSP430FR z TEST na pinie 7 i RST na pinie 10 operacje kończą się sukcesem bez przycisków (TS-19). |
| WF-30 | FPGA przez openFPGALoader: wykrycie układu, ładowanie SRAM, zapis flash konfiguracyjnego, weryfikacja. | v1 | Na GW1N-9 (TC2050) i jednym układzie innego producenta. |
| WF-31 | Gowin z JTAG użytym jako GPIO: JTAGSEL_N utrzymywany przez kabel `uniprog` (ADR 0012). | v1.x | Zależne od builda openFPGALoadera z CI. |
| WF-40 | SPI NOR wbudowane: JEDEC ID, rozmiar z SFDP, odczyt, kasowanie (sektor/całość), zapis, weryfikacja, zdjęcie ochrony bloków. | v1 | Na W25Qxx: zapis i weryfikacja pliku 1 MiB. |
| WF-41 | SPI NOR przez flashrom we własnym buildzie z `type=uniprog` (ADR 0014), z tymi samymi operacjami. | v1.x | Wybór silnika w zakładce „Operacje” i presecie. |
| WF-42 | Trzymanie hosta w resecie (pin 10) przy SPI na złączu 10-pin. | v1 | `RST10_DIR = 1` przez czas operacji. |
| WF-43 | Ładowanie SRAM iCE40 bez flasha (CRESET_B, CDONE). | v1.x | – |
| WF-50 | I2C EEPROM 24C01…24CM01: skan magistrali, odczyt, zapis, weryfikacja, kasowanie (0xFF). | v1 | Na 24C02 i 24C256 w klipsie i w układzie. |
| WF-51 | Zasilanie pamięci I2C z programatora tylko przy `I2C_VCC_OK = 0` (blokada). | v1 | Przy zasilonym targecie przycisk zasilania jest nieaktywny z wyjaśnieniem. |
| WF-52 | Wymuszenie WP = 0 na czas zapisu. | v1 | `I2C_WP_LO = 1` tylko w trakcie zapisu. |
| WF-55 | Podgląd hex danych odczytanych z pamięci I2C/SPI (tylko odczyt), porównanie z plikiem z zaznaczeniem różnic, zapis do pliku. | v1 | Różnice zaznaczone; nawigacja „następna różnica”. |
| WF-56 | Edycja bajtów w podglądzie hex i zapis zmian. | później | – |
| WF-60 | Postęp operacji (procent, etap), możliwość przerwania tam, gdzie narzędzie na to pozwala. | v1 | Przerwanie operacji wbudowanej zostawia programator w stanie domyślnym. |
| WF-61 | Log sesji: komunikaty programu i wyjście narzędzi, zapis do pliku. | v1 | Log każdej operacji zawiera czas, profil, plik (nazwa + SHA-256), wynik. |

## 4. Presety i ustawienia

| Id | Wymaganie | Priorytet | Kryterium akceptacji |
|---|---|---|---|
| WF-70 | Presety projektów: nazwany zestaw (profil, rodzina, złącze, operacje, pliki, adresy, prędkość, opcje) zapisywany do pliku `.uniprog.toml`. | v1 | Preset zapisany i otwarty odtwarza wszystkie wybory. |
| WF-71 | Ścieżki plików w presecie względne do położenia pliku presetu (preset w repozytorium projektu płytki). | v1 | Preset przeniesiony razem z katalogiem projektu działa. |
| WF-72 | Lista ostatnio używanych presetów. | v1 | 10 ostatnich w menu. |
| WF-73 | Program pamięta ostatni stan okna i wybór (bez presetu). | v1 | – |

## 5. Tryb seryjny

| Id | Wymaganie | Priorytet | Kryterium akceptacji |
|---|---|---|---|
| WF-80 | Tryb seryjny: oczekiwanie na VREF → operacje z presetu → wynik OK/błąd → oczekiwanie na odłączenie → kolejna płytka; licznik i log seryjny. | v1.x | – |
| WF-81 | Architektura v1 umożliwia WF-80 bez zmian w warstwach `hw`, `core`, `tools` (ADR 0009). | v1 | Przegląd architektury; zadanie (job) jest wywoływalne bez GUI. |

## 6. Narzędzia, instalacja, aktualizacje

| Id | Wymaganie | Priorytet | Kryterium akceptacji |
|---|---|---|---|
| WF-90 | Menedżer narzędzi: wykrycie OpenOCD, openFPGALoader, flashrom i esptool (ścieżka, wersja), instalacja/aktualizacja OpenOCD, openFPGALoader, flashrom i esptool, wskazanie własnej instalacji (ADR 0008). | v1 | Instalacja na czystym systemie bez narzędzi kończy się działającymi operacjami ARM i FPGA. |
| WF-91 | Instalator Velopack, instalacja w profilu użytkownika, skrót w menu Start. | v1 | Instalacja bez uprawnień administratora. |
| WF-92 | Sprawdzanie i instalacja aktualizacji programu po potwierdzeniu, z listą zmian. | v1 | Aktualizacja z publicznych GitHub Releases; bez tokenu dostępu. |
| WF-93 | Okno „O programie” z wersją, licencjami zależności i wersjami narzędzi. | v1 | Teksty licencji LGPL dostępne w programie i w katalogu instalacji. |

## 7. Wymagania niefunkcjonalne

| Id | Wymaganie | Priorytet |
|---|---|---|
| WN-01 | Windows 10/11 64-bit; Python 3.13; PySide6 6.10+; pyftdi 0.57+. | v1 |
| WN-02 | Interfejs po polsku; teksty w jednym module (`gui/texts.py`). | v1 |
| WN-03 | Interfejs nie blokuje się w trakcie operacji (operacje w wątku urządzenia, ADR 0009). | v1 |
| WN-04 | Po każdej operacji i przy zamknięciu programu programator wraca do stanu domyślnego (sprzet.md, rozdz. 3). | v1 |
| WN-05 | Żadna operacja nie narusza blokad z sprzet.md, rozdz. 5, także przy błędzie lub przerwaniu. | v1 |
| WN-06 | Warstwy `hw`, `core`, `targets`, `tools`, `storage` nie importują Qt i są testowalne bez sprzętu (symulator). | v1 |
| WN-07 | Licencje zależności zgodne z dystrybucją na MIT (ADR 0007); brak zależności GPL importowanych w procesie programu. | v1 |
| WN-08 | Czas startu programu do okna ≤ 3 s; wykrycie urządzenia ≤ 2 s. | v1 |
| WN-09 | Pliki programu: ustawienia, presety ostatnie, logi i narzędzia w `%LocalAppData%\Uniprog\`; brak zapisów w katalogu instalacji poza mechanizmem Velopack. | v1 |
| WN-10 | Kod: typowanie (`mypy --strict` dla `hw`, `core`, `targets`, `tools`, `storage`), formatowanie i lint `ruff`, pokrycie testami warstw bez GUI ≥ 80 %. | v1 |
