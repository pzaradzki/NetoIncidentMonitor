# Zarządzanie sprzętem. Pierwszy widok

**Status.** Zakończono. Wdrożono w źródłach i zweryfikowano na Windows.

## Układ panelu

W panelu bocznym pod **Incydentami zagrożonymi** znajduje się przycisk **Zarządzanie sprzętem** z wyśrodkowanym napisem, bursztynową ramką i ikoną sprzętu. Wszystkie trzy przyciski nawigacji mają wysokość 40 px i odstępy 8 px. W stanie neutralnym i zielonym „Incydenty zagrożone” mają ikonę zegara i strzałkę. Kliknięcie przycisku sprzętu otwiera osobne okno lub przywołuje już otwarte. [Panel boczny](../../../neto_incident_monitor/ui.py) · [Komponent przycisku](../../../neto_incident_monitor/widgets.py)

Na górze okna znajdują się **Importuj plik Excel** i lista **Sklep**. Lista uwzględnia wszystkie różne wartości z `lokalizacja_fiz` oraz opcję **Puste** dla pozycji bez lokalizacji. Wybór ogranicza oba wiersze kafelków i tabelę do tego samego zbioru pozycji. [Analiza eksportu](../../analizy/eksport-sprzetu.md)

Obok listy sklepu działają przełączniki **Urządzenia** i **Telefony**. Włączony przełącznik ma podświetloną diodę i czerwone obramowanie, a wyłączony ma szarą diodę i grafitowe obramowanie. Po otwarciu okna oba są włączone. [Reguły podziału](../../decyzje/062-skanery-w-filtrze-urzadzenia.md) · [Pasek i przeliczanie widoku](../../../neto_incident_monitor/equipment_ui.py)

Przycisk **Wykluczone kategorie** za przełącznikiem **Telefony** pozwala zaznaczyć kategorie sprzętu pomijane w licznikach kafelków i w tabeli. Pole **Szukaj w dostępnych** zawęża lewą listę. Prawa pokazuje wszystkie wykluczenia. Wybór działa we wszystkich lokalizacjach i jest odtwarzany z SQLite. [Zakres i zapis filtra](../../decyzje/056-wykluczone-kategorie-sprzetu.md)

Pod listą są dwa rzędy kafelków. Kliknięcie kafelka wybiera w tabeli odpowiadającą mu grupę. Tabela pozwala dalej zawęzić wynik filtrami kolumn. [Zakres liczników i zasady dla każdego kafelka](../../kontrakty/zarzadzanie-sprzetem.md)

Kafelek z zerową liczbą pozycji w wybranym sklepie pozostaje widoczny. Przy wąskim oknie kafelki używają mniejszych odstępów i dopasowują rozmiar liczników. Minimalny obszar okna wynosi 875 × 650 px. Przy skali 125% próba potwierdziła, że w tym obszarze mieszczą się kafelki, pierwszy wiersz tabeli i przyciski zmiany strony.

### Zatwierdzony wzorzec wyglądu

Poniższa makieta jest wzorcem odbioru wyglądu nowego okna przy pełnej szerokości. Wdrożenie odwzorowuje układ, proporcje, odstępy, hierarchię tekstu i sposób wyróżnienia aktywnego kafelka.

![Zatwierdzona makieta okna Zarządzanie sprzętem z filtrem sklepu, ośmioma kafelkami i tabelą](../materialy/zarzadzanie-sprzetem-wzorzec.png)

- Na górze lista wyboru sklepu i pomarańczowy przycisk **Importuj plik Excel** zajmują jeden wspólny wiersz. Stała stopka pod tabelą pokazuje komunikat o stanie importu wyrównany do prawej.
- Obecny układ obejmuje siedem kafelków w pierwszym rzędzie i pięć w drugim. Etykiety i liczby są wyrównane do lewej, a wybrany kafelek jest wyróżniony pomarańczową obwódką i lekko cieplejszym tłem.
- Po otwarciu widoku z danymi aktywny jest kafelek **Statusy do zmiany**. Tabela pod kafelkami zaczyna się od nagłówków kolumn. Zaznaczony kafelek pokazuje nazwę grupy i liczbę rekordów. Makieta pokazuje pierwotny pasek nad tabelą i dawny zestaw kolumn.

Etykieta **Dane przykładowe**, sklep, daty i wartości widoczne na zrzucie pochodzą z makiety. W działającym oknie liczby i rekordy pochodzą z importu oraz wybranego sklepu.

### Kolumny tabeli

| Nagłówek | Źródło |
| --- | --- |
| Status | `asset_status` (E) |
| Kategoria szczegółowa | `kat_szczeg_sl` (G) |
| Kategoria sprzętu | `kat_sprzetu_sl` (F) |
| Numer seryjny (SOD) | `nr_seryjny_sod` (I) |
| Koniec leasingu | `koniec_leasingu` (K) |
| Pierwotna data | `data_zakonczenia_podstawowego_okresu_leasingu` (M) |
| Przedłużona data | `data_zakonczenia_przedluzonego_okresu_leasingu` (N) |
| Komentarz | Dane użytkownika z [lokalnej bazy sprzętu](../../decyzje/055-komentarze-i-lokalizacja-sprzetu.md) |

Po najechaniu na nagłówek daty pojawia się podpowiedź z pełną nazwą pola. Tabela pokazuje trzy źródłowe daty oddzielnie. Przy braku wartości tabela pokazuje kreskę. Brak opcjonalnego nagłówka kategorii szczegółowej lub numeru seryjnego SOD jest odnotowany w bezpiecznej diagnostyce importu. [Dobór daty dla kafelków](../../kontrakty/zarzadzanie-sprzetem.md#dobór-daty-i-termin-zmiany)

Nagłówki udostępniają sortowanie, wybór kategorii i zakresy dat. Operacje dotyczą pełnego wyniku sklepu i kafelka przed paginacją. [Sortowanie i filtrowanie tabeli sprzętu](sortowanie-i-filtrowanie-tabeli-sprzetu.md)

## Kalendarz zmiany statusów

Zasady wyboru daty, granice miesięcy i kwalifikację do kafelka bez daty opisuje bieżący kontrakt. Wyniki porównania dat z pierwszego eksportu zachowuje analiza. [Dobór daty i termin zmiany](../../kontrakty/zarzadzanie-sprzetem.md#dobór-daty-i-termin-zmiany) · [Porównanie dat w eksporcie](../../analizy/eksport-sprzetu.md#terminy-leasingu)

## Kroki wdrożenia

### 1. Wejście do modułu

- [x] Dodać pomarańczowy przycisk z użyciem `RoundedButton` i sprawdzić górny pasek przy minimalnej szerokości oraz skali 125%.
- [x] Otwierać pojedyncze okno panelu na żądanie. Utrzymać jego dostępność podczas monitoringu i po jego zatrzymaniu. Otwieranie oraz zamykanie panelu ma działać niezależnie od sesji i harmonogramu monitoringu.

### 2. Import i sklep

- [x] Przyciskiem **Importuj plik Excel** otwierać wybór pliku `.xlsx`. Odczytać i zweryfikować nagłówki, statusy, identyfikatory oraz daty. Zabezpieczyć tekstowe numery seryjne przed konwersją na daty wynikającą z formatu komórki.
- [x] Wczytywać plik w osobnym zadaniu w tle. Po udanym imporcie podmienić dane widoku w całości. Po anulowaniu lub błędzie zachować poprzedni udany wynik.
- [x] Potwierdzić zakres listy **Sklep**. Obejmuje wszystkie różne wartości `lokalizacja_fiz` i opcję **Puste** dla pozycji bez lokalizacji.
- [x] Zbudować listę wyboru oraz odświeżanie wszystkich liczników i listy rekordów na wspólnym przefiltrowanym zbiorze.

### 3. Kafelki, terminy i lista rekordów

- [x] Potwierdzić źródło daty dla `Long-term extension`. Stosujemy koniec przedłużonego okresu leasingu (kolumna N). Przy pustym N pozycja jeszcze nie jest do zmiany statusu.
- [x] Potwierdzić źródło daty dla `Installed` i `Released`. Stosujemy K oraz zastępujemy ją datą M, gdy M jest wcześniejsza.
- [x] Potwierdzić, że daty leasingu z 1899 roku traktujemy jak puste.
- [x] Potwierdzić przypadki brakujących dat dla `Installed` i `Released`. Przy pustym K używamy poprawnej M. Przy obu pustych datach pozycja nie trafia do liczników terminowych.
- [x] Zbudować wspólne reguły dla liczników pierwszego i drugiego rzędu. Obliczać liczbę i wiersze z tego samego wyniku filtrowania. Wykorzystać wspólne definicje dla par `Return`, `Exchange & return` i `To order`.
- [x] Odwzorować zatwierdzony układ obu rzędów i tabeli. Po otwarciu widoku z danymi zaznaczyć **Do zmiany statusu**. Pokazywać powiązane rekordy w kolejności kolumn z makiety i czytelny stan pusty.

### 4. Weryfikacja

- [x] Sprawdzić granice miesiąca, przejście grudzień–styczeń, wszystkie trzy kwalifikujące się statusy oraz zmianę statusu po następnym imporcie. Użyć stałych dat odniesienia. Uwzględnić wcześniejsze K, wcześniejsze M także w poprzednim kwartale, daty równe, poprawne M przy pustym K, brak obu dat i wartości z 1899 roku.
- [x] Porównać liczby na kafelkach z listą odpowiadających im rekordów. Sprawdzić równość trzech par kafelków, zmianę sklepu, wybór **Puste** i przełączenie się na sklep bez pasujących rekordów.
- [x] Porównać zrzut gotowego okna ze wzorcem przy porównywalnej szerokości. Zweryfikować nagłówek, rozmieszczenie kontrolek, wysokość i odstępy kafelków, wyróżnienie wyboru oraz kolejność kolumn.
- [x] Sprawdzić poprawny i błędny import, anulowanie, ponowny import oraz zachowanie paska i tabeli na Windows. Na pliku o skali próbki potwierdzić, że import i renderowanie rekordów pozostawiają monitoring responsywny. [Architektura](../../architektura.md)
- [x] Po odbiorze uzupełnić dokumentację zasad i oznaczyć wykonane punkty.

**Odbiór na Windows.** Import rzeczywistego eksportu wczytał 58 023 pozycje i udostępnił 107 wartości filtra, w tym **Puste** dla 13 pozycji. Cykl monitoringu z syntetycznymi odpowiedziami zakończył odczyty dashboardu, zagrożeń i dwóch typów filtrów podczas importu. Najdłuższy zmierzony odstęp w pętli Tk podczas końcowej próby wyniósł 63 ms. Suma kontrolna eksportu była identyczna po próbie. [Granica między modułami](../../decyzje/052-izolacja-modulu-sprzetowego.md)

Natywny zrzut z danymi syntetycznymi porównano z makietą. Okno zachowuje dwa rzędy zaokrąglonych kafelków, pomarańczowe zaznaczenie, kolejność kolumn oraz wybrany domyślnie kafelek **Do zmiany statusu**. Nagłówki tabeli i lista sklepu korzystają z natywnych kontrolek Tk. Przy minimalnej szerokości i skali 125% rząd kafelków powiększa się, żeby podpisy mieściły się nad liczbami. Na głównym pasku przyciski przechodzą do osobnego rzędu, gdy zabraknie miejsca obok tytułu.

Niezależne przeliczenie wszystkich lokalizacji potwierdziło wyniki kafelków na 27 listopada, 31 grudnia i 1 stycznia. Na granicy roku 3 905 pozycji przeszło z grupy **Do zmiany statusu** do **Zaległych zmian statusów**. Importer parametrów dashboardu przygotował 27 definicji o sumie zgodnej z manifestem budowy. Bezpieczne raporty znajdują się w `build/equipment-module/acceptance.json` i `build/equipment-module/counters-cross-check.json`.

Pełna regresja Windows objęła 614 testów. Zaliczyła 612, a dwa pominięto z powodu ograniczeń środowiska. Windows nie przyznał aplikacji testowej pierwszego planu w próbie pasywnego pokazywania Chromium, a próba resetu danych wymagała możliwości utworzenia dowiązania symbolicznego. Wyniki zapisano w `build/equipment-module/regression-final.json`.
