# Decyzje projektowe

[064 — Wspólny krok logowania ADEO](064-logowanie-adeo-sod.md) opisuje obsługę drugiej karty, widoczność okna i pierwszeństwo odzyskiwania sesji ServiceNow.

[063 — Raport SOD w drugiej karcie](063-raport-sod.md) opisuje zakres współdzielenia sesji przez moduł sprzętu.

Krótkie uzasadnienia rozwiązań wpływających na wiele funkcji. Dokumentują ustalenia; nie zastępują kodu, testów ani polecenia wdrożenia.

| ID | Decyzja |
| --- | --- |
| [001](001-watki-i-kolejki.md) | Jeden właściciel Playwright; Tk i zadania w tle komunikują się kolejkami. |
| [002](002-harmonogram-zagrozen.md) | Zastąpiona przez 018; zachowuje pierwotne uzasadnienie priorytetu zagrożeń. |
| [003](003-poprawnosc-i-aktualnosc.md) | Brak danych i błąd nie oznaczają zera ani świeżego sukcesu. |
| [004](004-bezpieczna-diagnostyka.md) | Wspólna, ograniczona diagnostyka bez danych wrażliwych. |
| [005](005-kompletny-odczyt-listy.md) | Pełna walidacja listy przed zapisem. Mechanizm DOM zastąpiły 034 i 035. |
| [006](006-odczyt-sekcji-dashboardu.md) | Niezależna aktualność sekcji. Czytnik zastąpiła 033. |
| [007](007-ukryty-dashboard.md) | Historyczne renderowanie ukrytej analityki, zastąpione przez 033. |
| [008](008-obserwacja-logowania.md) | Wspólne stany logowania; konflikt i nieudana obserwacja wykluczają potwierdzenie sesji. |
| [009](009-renderowanie-ukrytego-logowania.md) | Przyjęte i wdrożone ograniczone renderowanie 1×1 ukrytego logowania, z odrębną granicą zaufania i obsługą ręczną. |
| [010](010-cykl-zycia-zadania-dashboardu.md) | Zamrożony okres i blokada kontrolek przez cały cykl żądania dashboardu; zakończenie i wyniki powiązane z ID. |
| [011](011-transakcyjny-stan-filtrow.md) | Historia i obecność w jednej transakcji SQLite. |
| [012](012-usuniecie-stanu-przeczytania.md) | Zgodność historii i konfiguracji po usunięciu lokalnego stanu przeczytania. |
| [013](013-reset-danych-aplikacji.md) | Wznawialny reset lokalnych danych pod blokadą instancji. |
| [014](014-linki-dashboardu-na-zadanie.md) | Zastąpiona przez 024. Uzasadnienie wcześniejszego otwierania list z kafelków. |
| [015](015-rownowaznosc-dat-filtrow.md) | Ścisłe porównywanie filtrów z potwierdzoną równoważnością siedmiodniowej daty. |
| [016](016-normalizacja-adresow-list.md) | Rozpakowanie długich adresów list bez utraty kodowania i parametrów. |
| [017](017-odpornosc-lokalnego-io.md) | Odporne logowanie, obserwowana kolejka alertów, kompletny podział wiadomości i walidacja przed startem. |
| [018](018-kolejnosc-aktualizacji.md) | Dashboard → zagrożenia → filtry. Zasady cyklu dashboardu zastąpiono przez [047](047-cykliczne-odswiezanie-dashboardu.md). |
| [040](040-startowy-zakres-dashboardu.md) | Startowe pobranie brakujących list agentów i lokalizacji w kolejce sesji. |

| [019](019-odzyskiwanie-sesji-sekcji.md) | Niezależne ponowienie odczytu i odzyskanie logowania, wspólny budżet 60 s. |

| [020](020-spojne-statusy-dashboardu.md) | Ochrona statusów dashboardu cyklem żądania. Prezentację zastępuje [039](039-statusy-widokow-i-kolejki.md). |

## Format i utrzymanie

[062 — Skanery w filtrze Urządzenia](062-skanery-w-filtrze-urzadzenia.md) opisuje podział między dwa przełączniki.

[061 — Podział kategorii Smartphone na telefony i skanery](061-telefony-i-skanery.md) opisuje sprawdzanie IMEI w polach SN i wcześniejszy układ przełączników.

[060 — Eksport widoku sprzętu w formacie SOD](060-eksport-widoku-sprzetu.md) opisuje zakres wyników i zapis arkusza.

[059 — Kolejność kolumn tabeli sprzętu](059-kolejnosc-kolumn-sprzetu.md) opisuje wspólny gest przeciągania i zapis układu sprzętu.

[058 — Widoczne kolumny tabeli sprzętu](058-kolumny-tabeli-sprzetu.md) opisuje domyślny układ i zapis wyboru kolumn.

[057 — Przypięte lokalizacje sprzętu](057-przypiete-lokalizacje-sprzetu.md) opisuje kolejność listy i trwały zapis przypięć.

[056 — Trwałe wykluczenia kategorii sprzętu](056-wykluczone-kategorie-sprzetu.md) opisuje zakres filtra, zapis wyboru i jego zachowanie przy imporcie.

[055 — Komentarze i zapamiętywanie lokalizacji sprzętu](055-komentarze-i-lokalizacja-sprzetu.md) opisuje dane użytkownika przechowywane obok importu Excel.

[054 — Trwały zapis zestawu sprzętu](054-trwaly-zapis-sprzetu.md) opisuje zastępowanie całego zestawu po potwierdzeniu, porównanie po ID SOD i ochronę transakcji rewizją.

[053 — Reguły typów i operatorów zmiennych katalogowych](053-reguly-zmiennych-katalogowych.md) opisuje warunki rozszerzania walidacji i równość dla zmiennych odwołania na SCTASK i RITM.

[052 — Izolacja modułu Zarządzanie sprzętem](052-izolacja-modulu-sprzetowego.md) opisuje granicę względem monitoringu. Zasady trwałości podaje decyzja 054.

[051 — Cichy wynik sprawdzenia przy starcie](051-cichy-wynik-sprawdzenia-przy-starcie.md) opisuje prezentację wyniku o aktualnej wersji po ręcznym sprawdzeniu.

[050 — Sprawdzanie aktualizacji przy starcie](050-aktualizacje-przy-starcie.md) opisuje wspólne sprawdzenie z przyciskiem i widoczność monitu przy ukrytym oknie.

[049 — Puste przypisanie w filtrach INC](049-puste-przypisanie-w-inc.md) opisuje zakres zgodności z klasyczną listą ADEO.

[048 — Wyłączenie filtra po błędach odczytu](048-wylaczenie-filtra-po-bledach.md) opisuje próg błędów, trwały zapis i ręczne ponowienie.

[047 — Cykliczne odświeżanie dashboardu](047-cykliczne-odswiezanie-dashboardu.md) opisuje interwał, kolejność i wspólny termin po odświeżeniu ręcznym.

[046 — Liczniki bieżących i niewyświetlonych zgłoszeń](046-liczniki-zgloszen-w-filtrach.md) opisuje liczby na kartach filtrów i moment zaliczenia wyświetlenia.

[045 — Logi uruchomień ze źródeł](045-logi-uruchomien-ze-zrodel.md) opisuje lokalizację plików i ich obsługę podczas resetu.

[044 — Odtwarzalna budowa EXE](044-odtwarzalna-budowa-exe.md) opisuje wersjonowane wejścia paczki i weryfikację narzędzi.

[043 — Płynność Tk](043-plynnosc-tk.md) opisuje zasady zapisu migawek dashboardu i porcjowania dopasowania kolumn.

[042 — Granice App i wspólnej sesji](042-granice-app-i-sesji.md) zapisuje podział konfiguracji, logowania i zleceń analitycznych między modułami.

[041 — Retencja kolejki powiadomień](041-retencja-kolejki-alertow.md) opisuje okresy 30 i 90 dni, zachowanie starszych wpisów i zgodność lokalnej bazy.

[039 — Statusy widoków, sesji i kolejki](039-statusy-widokow-i-kolejki.md) określa rolę obu belek, zakres metadanych odczytu i pomiar czasu REST.

[038 — Walidacja złożonych warunków filtrów](038-walidacja-warunkow-filtrow.md) opisuje metadane zmiennych katalogowych, porównania pól i ważność potwierdzenia.

[037 — Definicje filtrów bez klasycznej listy](037-definicje-filtrow-bez-dom.md) rozdziela zapytanie filtra i układ konta oraz określa obsługiwane adresy i walidację zakresu.

[036 — Import Ulubionych przez API nawigatora](036-import-ulubionych-przez-rest.md) opisuje odczyt drzewa z bieżącej sesji i wycofanie czytnika menu.

[035 — Limit 1000 rekordów w odczycie filtra](035-limit-odczytu-filtrow.md) opisuje pojedyncze żądanie i obsługę filtrów przekraczających limit.

[034 — Filtry użytkownika przez Table API](034-odczyt-filtrow-przez-rest.md) opisuje trwałą definicję filtra, wspólną kartę i warunki zatwierdzania pełnego wyniku.

[033 — Dashboard i zagrożenia SLA przez REST API](033-odczyty-analityki-przez-api.md) opisuje wspólny transport oraz weryfikację kompletnej listy zagrożeń.

[032 — Podgląd Chromium](032-podglad-chromium.md) opisuje skrót diagnostyczny i jego wpływ na widoczność sesji.

[031 — Automatyczny zapis interwałów](031-automatyczny-zapis-odstepow.md) określa czas zapisu po edycji i przy zamykaniu ustawień.

[030 — Odstępy odczytów podczas monitoringu](030-odstepy-podczas-monitoringu.md) opisuje zapis i przeliczenie następnego terminu bez przerywania rozpoczętej partii.

[029 — Powiadomienia Windows podczas monitoringu](029-powiadomienia-windows-podczas-monitoringu.md) opisuje zapis przełącznika i rewizję oczekujących alertów Windows.

[028 — Odsłonięcie głównego okna](028-odsloniecie-glownego-okna.md) rozdziela aktywację, fokus i odsłonięcie głównego okna po logowaniu.

[027 — Zmiany filtrów podczas monitoringu](027-zmiany-filtrow-podczas-monitoringu.md) opisuje zakres partii, unieważnianie odczytów oraz rewizje powiadomień.

[026 — Potwierdzenie zapisu poświadczeń](026-potwierdzenie-zapisu-poswiadczen.md) utrzymuje Chromium widoczne po ręcznym wpisaniu hasła przy włączonym autologowaniu.

[025 — Wspólna sesja ServiceNow](025-wspolna-sesja-servicenow.md) określa właściciela karty, start po logowaniu i kolejkę odczytów oraz importu.

[024 — Kafelki informacyjne](024-kafelki-informacyjne.md) usuwa nawigację z kafelków dashboardu i zagrożeń SLA, zachowując animację najechania.

[023 — Naturalny rozmiar logowania importu](023-naturalne-logowanie-importu.md) zachowuje motywację dawnego viewportu. Własność karty opisuje 025, a migrację odczytu 036.

[022 — Import ulubionych w sesji na żądanie](022-import-ulubionych-na-zadanie.md) opisuje pierwotną realizację oraz zachowane zasady podglądu i zapisu.

[021 — Gotowość i potwierdzenie kontekstu dashboardu](021-zatwierdzanie-kontekstu-dashboardu.md): oczekiwanie na Zastosuj i wspólna obserwacja stanu kategorii bez ponawiania kliknięć.

Nowy plik: kolejny numer i krótka nazwa. Wystarczą: **data/status → decyzja → powód → realizacja i ograniczenia**. Kilkanaście wierszy zwykle wystarczy.

Statusy: **proponowana**, **przyjęta**, **zastąpiona**. Przyjęta zasada może być wdrożona częściowo — zawsze wskazuj zakres realizacji. Nie wpisuj propozycji z planu jako obowiązującego zachowania kodu.

Zmiana decyzji: dodaj nowy zapis, połącz oba odnośnikami, a poprzedni oznacz jako zastąpiony. Bieżącą mapę modułów aktualizuj w [architekturze](../architektura.md), a postęp wdrażania w [planach](../plany/README.md). Nie kopiuj całych planów do decyzji.
