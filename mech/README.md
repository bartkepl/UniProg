# Obudowa Uniprog rev. A

Dwuczęściowa obudowa do druku 3D dla płytki rev. A (88 × 32 mm): część górna z oknami na złącza i część dolna (pokrywa) wpuszczana w część górną. Wymiary zewnętrzne 92,2 × 36,2 × 9,3 mm. Geometria jest wyprowadzona z modelu STEP płytki eksportowanego z `pcb/UniProg.kicad_pcb`; zgodność sprawdzono analizą kolizji z modelami elementów.

![Obudowa — widok pod kątem](../media/UniProg_obudowa.png)

## Pliki

| Plik | Zawartość |
|---|---|
| `UniProg_obudowa.step` | model obu części w położeniu montażowym, w układzie współrzędnych płytki (do edycji w CAD) |
| `UniProg_obudowa_gora.stl` | część górna ułożona do druku (wierzchem na stole) |
| `UniProg_obudowa_dol.stl` | pokrywa ułożona do druku (spodem na stole) |
| `UniProg_obudowa.3mf` | obie części ułożone do druku (w slicerze rozsunąć) |

## Część górna

- Ścianki i strop 1,6 mm; luz między ścianką a krawędzią płytki 0,5 mm.
- Strop 0,4 mm nad obudową gniazda USB-C; złącza IDC J1, J2 i J4 wystają ponad strop o ok. 3,8 mm.
- Okna złączy IDC z luzem 0,3 mm wokół obudowy złącza; J1 i J4 we wspólnym oknie (mostek między nimi miałby 0,8 mm).
- Otwór USB-C o zaokrąglonych końcach 9,9 × 4,2 mm, współosiowy z gniazdem (obudowa gniazda 8,94 × 3,26 mm); czoło gniazda 1,1 mm za zewnętrzną powierzchnią ścianki. Część ścianki pod otworem jest wycięta i zastąpiona języczkiem pokrywy.
- Otwory Ø2 mm nad diodami D1, D5, D6 i D7.
- Trzy słupki Ø5 mm nad otworami montażowymi H1–H3 dociskają płytkę w miejscu padów; otwór Ø2,2 mm pod wkręt M2.5 wkręcany w tworzywo, ślepy (0,6 mm materiału pod wierzchem).

## Pokrywa

- Płyta 2,4 mm wpuszczona w część górną z luzem 0,2 mm; spód pokrywy w płaszczyźnie dolnej krawędzi ścianek.
- Płytka leży bezpośrednio na pokrywie (na spodzie PCB brak elementów SMD). Wgłębienia 1,6 mm pod wyprowadzeniami THT złączy J1, J2, J4 (pod wgłębieniem 0,8 mm materiału) i 0,6 mm pod lutami obudowy USB-C.
- Pionowy języczek przy gnieździe USB-C wypełnia wycięcie ścianki (luz boczny 0,15 mm); jego górna krawędź tworzy dolną połowę otworu USB-C.
- Otwory Ø2,8 mm z pogłębieniem stożkowym 90° Ø5,0 mm pod łby wkrętów wpuszczanych.

## Montaż

- Wkręty: 3 × M2.5 × 8 z łbem stożkowym (DIN 965 / ISO 7046), wkręcane od spodu przez pokrywę i otwory H1–H3 płytki w słupki części górnej (wkręcenie ok. 4,5 mm).
- Kolejność: płytka w części górnej (złącza w oknach, gniazdo USB-C w otworze), pokrywa z języczkiem od strony USB-C, wkręty.

## Druk

- Obie części bez podpór; materiał PLA lub PETG, warstwa 0,2 mm.
- Otwór Ø2,2 mm w słupkach przyjęto dla PLA i PETG; dla materiałów twardszych (np. PC) zalecane Ø2,3 mm.
- Wtyki USB-C z obszerną osłoną mogą wymagać sprawdzenia głębokości wejścia (zagłębienie czoła gniazda 1,1 mm).

## Licencja

Jak pliki sprzętu: [MIT](../LICENSE) albo [CERN-OHL-P-2.0](../LICENSE-CERN-OHL-P-2.0.txt), do wyboru.
