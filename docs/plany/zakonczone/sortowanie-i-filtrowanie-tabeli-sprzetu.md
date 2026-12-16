# Sortowanie i filtrowanie tabeli sprzętu

**Status.** Zakończono. Wdrożono w źródłach i zweryfikowano na Windows.

## Cel i stan wyjściowy

Każdy nagłówek tabeli w oknie **Zarządzanie sprzętem** ma przycisk **▾** z menu dla danej kolumny. Tabela korzysta z `ttk.Treeview`, podpowiedzi z pełną nazwą pól dat i paginacji po 100 pozycji. Wybrany sklep i kafelek wyznaczają zbiór wejściowy dla sortowania i filtrowania. Klawisze **Shift+F10** w tabeli otwierają menu wyboru kolumny. [Tabela i paginacja](../../../neto_incident_monitor/equipment_ui.py) · [Podpowiedzi](../../../neto_incident_monitor/widgets.py) · [Obecne kolumny](zarzadzanie-sprzetem-pierwszy-widok.md#kolumny-tabeli)

| Kolumny | Opcje sortowania | Opcja **Filtruj** |
| --- | --- | --- |
| **Status**, **Kategoria szczegółowa**, **Kategoria sprzętu** | **Sortuj A–Z**, **Sortuj Z–A** | Okno z polami wyboru dla wartości w kolumnie |
| **Numer seryjny (SOD)** | **Sortuj A–Z**, **Sortuj Z–A** | — |
| **Koniec leasingu**, **Pierwotna data**, **Przedłużona data** | **Od najstarszych**, **Od najnowszych** | Okno z datami **Od** i **Do** wybieranymi z kalendarza |

Filtry kilku kolumn działają łącznie. Okna filtrów mają przyciski **Zastosuj**, **Anuluj** i **Wyczyść filtr**. Liczniki na kafelkach pokazują pełną liczbę pozycji w grupie dla wybranego sklepu. Stopka pokazuje wynik aktywnych filtrów tabeli, np. **Po filtrach: 25 z 120 rekordów**, obok komunikatu o imporcie.

Menu kolumn korzysta ze wspólnego ciemnego menu aplikacji. Polecenie **Wyczyść sortowanie** przywraca domyślną kolejność wybranego sklepu i kafelka, przechodzi do pierwszej strony i zachowuje filtry kolumn. Przy braku aktywnego sortowania pozycja jest przygaszona i pomijana podczas nawigacji klawiaturą. [Wspólny komponent menu](../../../neto_incident_monitor/widgets.py)

### Założenia do wdrożenia

- Jedna aktywna kolumna sortowania. Tekst porównujemy bez rozróżniania wielkości liter, numery seryjne zachowujemy jako tekst z zerami wiodącymi, a daty porównujemy jako wartości kalendarzowe. Puste wartości są na końcu w obu kierunkach. Rekordy z równymi wartościami zachowują kolejność w bieżącej grupie.
- Okno kategorii pokazuje unikalne wartości ze wszystkich stron wybranego sklepu i kafelka. Używa zbioru sprzed filtrów tabeli, aby ukryte pozycje można było ponownie zaznaczyć. Puste pole ma osobną pozycję **Brak wartości**. Przy pierwszym otwarciu wszystko jest zaznaczone.
- Zakres dat obejmuje obie granice. Można ustawić sam początek albo sam koniec. Aktywny zakres obejmuje rekordy z poprawną datą w danej kolumnie. Przy braku obu granic filtr daty jest wyczyszczony. Filtr każdej daty korzysta z osobnego pola pokazanego w tabeli.
- Wybranie dnia dla daty **Od** przełącza kalendarz na datę **Do**. Ustawiony koniec zakresu można następnie wybrać ponownie lub wyczyścić.
- Ustawienia sortowania i filtrów dotyczą bieżącego okna. Pozostają aktywne przy zmianie sklepu, kafelka i ponownym imporcie. Nowe wartości kategorii pojawiają się zaznaczone. Zamknięcie okna kończy tę sesję ustawień.
- Dialog filtra pozwala równolegle obsługiwać główne okno monitoringu. Ponowny wybór sklepu lub kafelka, udany import i zmiana dnia zamykają otwarte okno filtra. Zatwierdzone ustawienia pozostają aktywne.

## Kroki wdrożenia

### 1. Dane i wynik tabeli

- [x] Rozszerzyć istniejącą definicję kolumn o rodzaj danych i dostępne akcje. Użyć tych samych definicji do nagłówków, menu i wyboru wartości do porównania.
- [x] Dodać do widoku jeden stan sortowania oraz filtry poszczególnych kolumn. Przechowywać odznaczone wartości kategorii i granice przedziałów dat.
- [x] Zastosować filtry i sortowanie do pełnego zbioru rekordów sklepu i kafelka. Przekazać wynik do istniejącej paginacji.
- [x] Resetować numer strony po zatwierdzeniu sortowania, zmianie filtra lub zmianie grupy. Zachować stan przy przechodzeniu między stronami.
- [x] Przeliczać wynik po udanym imporcie i zmianie dnia. Po anulowaniu lub błędzie importu zachować poprzednią migawkę z działającymi filtrami. [Model sprzętu](../../../neto_incident_monitor/equipment_data.py) · [Wynik tabeli](../../../neto_incident_monitor/equipment_table.py)

### 2. Menu w nagłówkach

- [x] Dodać przycisk **▾** do sześciu nagłówków i wspólne menu otwierane dla wskazanej kolumny. Dopasować dostępne opcje do rodzaju pola.
- [x] Powiązać położenie przycisku z bieżącym nagłówkiem podczas przewijania poziomego i zmiany szerokości kolumn. Zapewnić obsługę klawiaturą i zamknięcie menu klawiszem Escape.
- [x] Pokazać kierunek sortowania i oznaczenie aktywnego filtra przy właściwym nagłówku. Pełne nazwy pól dat nadal mają się pojawiać po najechaniu na nazwę kolumny.

### 3. Okno filtrowania kategorii

- [x] Zbudować wspólne okno wyboru wartości dla obu kolumn kategorii. Wykorzystać wzorzec listy z polami wyboru i zaznaczania grupowego zastosowany w imporcie Ulubionych. [Dialogi filtrów](../../../neto_incident_monitor/equipment_filter_dialogs.py) · [Import Ulubionych](../../../neto_incident_monitor/favorites_ui.py)
- [x] Zapewnić przewijanie listy, obsługę klawiaturą i akcje **Zaznacz wszystkie** oraz **Odznacz wszystkie**. Dopuścić pusty wynik po odznaczeniu wszystkich opcji.
- [x] Wczytać do okna aktualne zaznaczenia. **Zastosuj** zapisuje wybór, **Anuluj** i Escape wracają do poprzedniego stanu, a **Wyczyść filtr** przywraca wszystkie wartości tej kolumny.

### 4. Okno zakresu dat

- [x] Zbudować jeden dialog zakresu dla wszystkich trzech dat. Użyć małego kalendarza z wyborem dnia oraz zmianą miesiąca i roku. Wyświetlać daty w formacie `dd.mm.rrrr`.
- [x] Udostępnić wybór i wyczyszczenie każdej granicy osobno. Zakres oceniać na danych datowych z odpowiedniego pola eksportu.
- [x] Przy początku późniejszym od końca pokazać komunikat w dialogu i zachować poprzedni filtr. Sprawdzić zastosowanie, anulowanie i wyczyszczenie filtra.

### 5. Stopka i diagnostyka

- [x] Pokazać wynik filtrowania w stałej stopce okna. Użyć istniejącego komunikatu o imporcie i uzupełnić go o liczbę widocznych pozycji oraz pełną liczebność grupy.
- [x] Wyświetlić czytelny stan, gdy filtry ukryły wszystkie rekordy z niepustej grupy. Umożliwić powrót do pełnej listy przez wyczyszczenie filtrów kolumn.
- [x] W istniejącej diagnostyce zapisać zastosowanie i wyczyszczenie filtra oraz nowe sortowanie. Logować identyfikator operacji, rodzaj kolumny, wynik, liczebności i czas bez numerów seryjnych, nazw kategorii, wybranych dat ani ścieżki importu. Zdarzenia powiązać z uruchomieniem aplikacji. [Wspólna diagnostyka](../../../neto_incident_monitor/login_diagnostics.py)

### 6. Odbiór

- [x] Sprawdzić kolejność tekstu, numerów z zerami wiodącymi i dat w obu kierunkach. Objąć puste wartości, remisy, dwa sklepy i klikanie różnych kafelków.
- [x] Sprawdzić unikalne opcje wyboru, wykluczenie kategorii i brakującej wartości, odznaczenie wszystkiego, ponowne otwarcie okna, anulowanie i czyszczenie.
- [x] Sprawdzić obie granice zakresu, przedziały jednostronne, odwrócone granice, przejście między miesiącami i latami oraz niezależność trzech pól dat.
- [x] Sprawdzić łączne filtrowanie i sortowanie przy ponad 100 wynikach. Potwierdzić zgodność licznika i paginacji tabeli oraz pełnych liczników na kafelkach.
- [x] Sprawdzić menu, podpowiedzi, oznaczenia i dialogi na Windows przy skali 100% i 125%, z minimalną szerokością i przewijaniem poziomym.
- [x] Zweryfikować wydajność na danych o skali eksportu i niezależność monitoringu. Sprawdzić istniejącą próbę równoległego importu i monitoringu oraz brak wartości danych w logach. [Testy tabeli](../../../tests/test_equipment_table.py) · [Testy sprzętu](../../../tests/test_equipment.py) · [Testy kolejności monitoringu](../../../tests/test_update_order.py)
- [x] Uzupełnić dokumentację o potwierdzone zachowanie, zapisać wynik testów i przenieść plan po odbiorze do `zakonczone/`.

## Weryfikacja

Na lokalnym eksporcie przeanalizowano 58 023 pozycje ze 107 lokalizacji. Dla 30 największych grup wynik filtrowania zakresu i sortowania dat był zgodny z niezależnym przeliczeniem. Największa grupa liczyła 5 119 pozycji. Mediana czasu samego przeliczenia wyniosła 0,39 ms, a maksimum 4,32 ms.

Pełna regresja Windows zaliczyła 620 testów. Dwa pominięto z powodu ograniczeń środowiska dotyczących przyznawania pierwszego planu Chromium i tworzenia dowiązań symbolicznych. Po dopracowaniu okna filtrów i dodaniu próby zmiany dnia końcowa regresja zakresowa zaliczyła 31 testów, w tym równoległy import i cykl monitoringu z syntetycznymi odpowiedziami ServiceNow. Raporty znajdują się w `build/equipment-module/table-filter-regression.json` i `build/equipment-module/table-filter-final-scope.json`.
