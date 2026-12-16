# Rozszerzenie walidacji zmiennych katalogowych

**Status.** Zakończono. Wdrożono w źródłach, potwierdzono na ADEO i zweryfikowano w regresji Windows.

## Cel

Obsłużyć potwierdzone warunki w filtrze SCTASK i uporządkować dodawanie kolejnych kombinacji tabeli, typu zmiennej i operatora. Każda kombinacja ma mieć w jednym miejscu regułę wartości, wymagane metadane oraz test zgodności wyników. Reguła ma działać dla dowolnej zmiennej o potwierdzonym typie w danej tabeli.

## Ustalenia z analizy

| Ustalenie | Dowód |
| --- | --- |
| Adres otacza klasyczną listę SCTASK. Pusty parametr widoku oznacza widok domyślny. | Próba lokalna z syntetycznym adresem o tej samej strukturze przeszła rozpoznanie tabeli, widoku i czterech warunków. [Parser adresu](../../../neto_incident_monitor/filter_metadata.py) |
| Warunek **Jest** na drugiej zmiennej katalogowej blokuje walidację, gdy wykonanie do niego dochodzi. | `catalog_condition()` odrzuca operator `=` przed odczytem definicji tej zmiennej. [Walidator](../../../neto_incident_monitor/filter_conditions.py) |
| Warunek **Nie jest puste** na pierwszej zmiennej może zatrzymać odczyt wcześniej. | Próba lokalna przepuściła go dla typu Single Line Text i odrzuciła dla typu Date. Typ rzeczywistej zmiennej pozostaje do potwierdzenia na ADEO. [Testy warunków](../../../tests/test_filter_metadata.py) |
| Rozpoznanie składni oraz HTTP 200 dają za mało danych do dopuszczenia reguły. | Table API może pominąć nieprawidłowy fragment zapytania. Wymagane jest porównanie zestawów rekordów z klasyczną listą. [Decyzja 038](../../decyzje/038-walidacja-warunkow-filtrow.md) · [ServiceNow Table API](https://www.servicenow.com/docs/r/api-reference/rest-apis/c_TableAPI.html) |

## Kroki wdrożenia

### 1. Potwierdzenie przypadku na ADEO

- [x] Uruchomić odczytową próbę w osobnym środowisku testowym na koncie zwykłego użytkownika. Logowanie pozostawić użytkownikowi. Porównanie klasycznej listy ograniczyć do próby odbiorowej.
- [x] Odczytać obie aktywne definicje istniejącą ścieżką `item_option_new`. Potwierdzić typ, powiązanie katalogowe i to, jak drugi typ przechowuje wartość. Format 32 znaków szesnastkowych stanowi wskazówkę, a typ pozostaje do potwierdzenia w metadanych. [Odczyt definicji](../../../neto_incident_monitor/analytics_api.py)
- [x] Przygotować ograniczoną próbkę z rekordami pasującymi i odpadającymi osobno przez każdy warunek katalogowy. Porównać w pamięci zestawy identyfikatorów klasycznej listy i Table API dla filtra kompletnego i wariantów kontrolnych. Zachować w raporcie tylko liczebności, typy i wyniki porównania.
- [x] Potwierdzić zachowanie SCTASK. Włączyć nowe kombinacje dla RITM dopiero po odrębnej zgodnej próbie na tej tabeli. Przy nierozstrzygającym porównaniu uzupełnić próbkę i zapisać precyzyjnie, co nadal wymaga potwierdzenia.

### 2. Jedna reguła dla każdej potwierdzonej kombinacji

- [x] Uporządkować istniejącą walidację w `filter_conditions.py`. Z jednego zestawu reguł dla tabeli, typu i operatora wyprowadzić kwalifikację warunku i sprawdzenie argumentu. Przenieść do niej dotychczasowe reguły daty względnej oraz pustej i niepustej wartości tekstowej.
- [x] Dodać **Jest** dla potwierdzonego typu drugiej zmiennej na SCTASK. Dla pierwszej zmiennej dodać **Nie jest puste** tylko wtedy, gdy jej typ wymaga nowej reguły i próba potwierdzi wynik.
- [x] Sprawdzać argument zgodnie ze sposobem zapisu wartości. Dla potwierdzonego odwołania sprawdzić format identyfikatora oraz wymagany kontekst odwołania. Dla wartości opcji wyboru stosować jej techniczną wartość i jawnie ustalić, jakie metadane potwierdzają jej poprawność.
- [x] Zachować walidację tabeli, aktywności definicji, powiązań z pozycją katalogową i zestawem zmiennych oraz kontrolę każdego wystąpienia w `AND`, `OR` i `NQ`. Zachować dotychczasowe ograniczenia dla dyrektyw i sortowania po zmiennej.
- [x] Przekazać komplet warunków do istniejącego czytnika Table API, z dotychczasowym przygotowaniem sortowania. Użyć `SharedSession`, aktualnych budżetów i anulowania. Po potwierdzeniu definicji zachować jedno żądanie po rekordy na odczyt. [Czytnik](../../../neto_incident_monitor/filter_api.py) · [Kontrakt list](../../kontrakty/kontrakt-odczytu-list.md)

### 3. Zapis, błędy i diagnostyka

- [x] Sprawdzić zgodność istniejących zapisów i pamięci metadanych z nową regułą. Jeśli zmieni się znaczenie potwierdzenia, wykorzystać istniejące wersjonowanie walidacji i ponownie zweryfikować definicje przy odczycie. Zachować dostęp do ostatniego zatwierdzonego podglądu podczas ponownej walidacji. [Zapis definicji](../../../neto_incident_monitor/filter_metadata.py)
- [x] Rozróżnić w istniejącej belce kombinację spoza zakresu obsługi, błędną wartość i odmowę odczytu metadanych. Użyć etykiety, gdy jest już dostępna i bezpieczna do pokazania. W pozostałych przypadkach podać komunikat ogólny dla zmiennej katalogowej. [Belka](../../../neto_incident_monitor/app.py)
- [x] Rejestrować wynik walidacji, bezpieczną kategorię typu, operator, tabelę, etap, czas i korelację próby. Wykorzystać obecne mechanizmy dopuszczania pól, odroczenia ponowień i odzyskiwania sesji. Logi i raporty mają zawierać wyłącznie kategorie i liczebności. [Diagnostyka](../../../neto_incident_monitor/login_diagnostics.py)
- [x] Przy odrzuceniu warunku przerwać odczyt przed pobraniem zgłoszeń. Zachować ostatnią pełną migawkę, historię oraz stan alertów. Sprawdzić ręczny odczyt naprawionego filtra i jego powrót do harmonogramu przez istniejący przełącznik, jeśli wcześniej został wyłączony.

### 4. Weryfikacja i zakończenie

- [x] Dodać próbę pełnego zagnieżdżonego adresu z dwiema zmiennymi i pustym widokiem. Użyć danych syntetycznych. Potwierdzić przekazanie wszystkich warunków i poprawne działanie tej samej reguły dla innego identyfikatora zmiennej tego samego typu.
- [x] Sprawdzić przypadki negatywne. Uwzględnić zły typ lub operator, brak i błędny format wartości, niedostępną albo nieaktywną zmienną, inną pozycję katalogową, odmowę dostępu i niepełną odpowiedź. Zweryfikować bezpieczną diagnostykę bez wartości danych.
- [x] Sprawdzić zapis i restart, wygasłe potwierdzenie, ręczne ponowienie, anulowanie, ponowne logowanie oraz zachowanie pełnej migawki po błędzie. Uruchomić regresję istniejących filtrów SCTASK, RITM, INC i REQ oraz dashboardu Wnioski L1. [Testy metadanych](../../../tests/test_filter_metadata.py) · [Testy odczytu](../../../tests/test_filter_api.py)
- [x] Na ADEO powtórzyć porównanie zestawów zgłoszeń przez aplikacyjny czytnik. Potwierdzić, że każdy z dwóch warunków rzeczywiście zawęża odpowiednią próbkę. Osobno odnotować wyniki lokalne i rzeczywisty odbiór.
- [x] Zapisać obsługiwane kombinacje, warunki sprawdzania wartości i wzór próby dla nowych typów w kontrakcie list. Jeśli zmieni się decyzja architektoniczna, powiązać nową decyzję z decyzją 038. Po odbiorze uzupełnić wyniki, odhaczyć kroki i przenieść plan do `zakonczone/`.

**Kryterium odbioru.** Podany filtr przechodzi z kompletem warunków, a Table API i klasyczna lista zwracają ten sam zestaw zgłoszeń w próbie rozstrzygającej. Kolejną potwierdzoną kombinację można dodać przez regułę, test argumentu i zapis porównania na właściwej tabeli. Kombinacja spoza zakresu obsługi kończy się czytelnym komunikatem i zachowuje ostatni udany wynik.

## Odbiór na ADEO

Obie zmienne są aktywne i należą bezpośrednio do tej samej pozycji katalogowej. Pierwsza ma typ Single Line Text (`6`), a druga Reference (`8`) z potwierdzoną tabelą odwołania. Aplikacyjna ścieżka rozpoznania zagnieżdżonego adresu, pobrania domyślnego układu i odczytu listy zachowała wszystkie cztery warunki i zwróciła te same trzy zgłoszenia co klasyczna lista. Przy gotowej definicji czytnik wykonał jedno żądanie po rekordy.

Na ograniczonej próbce SCTASK równość odwołania zmniejszyła wynik z ośmiu do trzech zgłoszeń. W obrębie wskazanej pozycji katalogowej próba SCTASK znalazła 166 zadań z niepustą pierwszą zmienną i zero dla operatora `ISEMPTY`. Działanie **Nie jest puste** potwierdzono osobno, dodając do próbki pięć aktywnych zadań z innych pozycji katalogowych. Warunek zmniejszył wynik z ośmiu do trzech. Na odrębnej próbce RITM równość odwołania zmniejszyła wynik z sześciu do trzech. W tych porównaniach klasyczna lista i Table API zwróciły identyczne zestawy. [Potwierdzone reguły](../../decyzje/053-reguly-zmiennych-katalogowych.md)

## Regresja Windows

Zaliczono 623 z 625 testów. Dwie próby pominięto z powodu ograniczeń środowiska dotyczących przyznawania pierwszego planu Chromium i tworzenia dowiązań symbolicznych. Regresja objęła m.in. oba nowe testy reguły odwołania, komunikaty, gotową definicję po ponownym wczytaniu, powrót wyłączonego filtra do harmonogramu i ochronę ostatniej migawki. Pełny raport jest w `build/catalog-variable-adeo/regression.json`.
