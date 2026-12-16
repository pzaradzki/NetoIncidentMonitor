# Trwały import sprzętu i podsumowanie zmian

**Status.** Wdrożony w źródłach i odebrany na Windows.

## Cel i ustalenia

Po zatwierdzeniu importu zawartość pliku `.xlsx` staje się całym bieżącym zestawem w **Zarządzaniu sprzętem**. Plik może zawierać eksport całej bazy SOD, jednego sklepu lub jednego urządzenia. Każdy z tych plików przechodzi ten sam przebieg. Po restarcie i ponownym otwarciu okna moduł wczytuje ostatni zapisany zestaw z lokalnej bazy SQLite.

Przed zapisem aplikacja porównuje plik z zestawem zapisanym wcześniej i pokazuje dialog **Podsumowanie importu**. Dialog podaje liczbę pozycji w aktualnym zestawie i w pliku, trzy liczniki zmian oraz przyciski **Zatwierdź import** i **Anuluj**. Komunikat w dialogu wyjaśnia, że zatwierdzenie zastąpi cały zestaw używany przez moduł.

| Etykieta | Zasada porównania |
| --- | --- |
| **Dodane rekordy** | ID SOD występuje w nowym pliku i jest nowy względem bieżącego zestawu. |
| **Usunięte z zestawu** | ID SOD występuje w bieżącym zestawie, a plik go nie zawiera. |
| **Zaktualizowane rekordy** | ID SOD występuje w obu zestawach i zmieniło się co najmniej jedno porównywane pole. |

**Założenia.** Kluczem porównania jest `id_urządzenia_sod`. W analizowanym pliku było 58 023 różnych, uzupełnionych wartości. Porównujemy zapisane dane modułu, czyli sklep, obie kategorie, status, numery seryjne i trzy źródłowe daty końca leasingu. Kolejność wierszy, format zapisu tej samej daty i upływ czasu przy obliczaniu kafelków nie wpływają na wynik. Przy pierwszym imporcie wszystkie rekordy są dodane. Poprawny arkusz z samym nagłówkiem daje pusty zestaw i w podsumowaniu wskazuje pełną liczbę usuwanych pozycji. [Analiza eksportu](../../analizy/eksport-sprzetu.md#tożsamość-rekordu-i-dane-do-wyszukania)

## Kroki wdrożenia

### 1. Dane i reguły porównania

- [x] Wykorzystać obecny import i model rekordów. Wyodrębnić wspólne przygotowanie wartości do zapisu, porównania i odtworzenia widoku. Zachować źródłowe daty, zera wiodące numerów oraz sklep pusty. [Czytnik i indeks](../../../neto_incident_monitor/equipment_data.py)
- [x] Sprawdzać unikalność i obecność ID SOD w całym pliku, również pomiędzy sklepami. Brak lub duplikat przerwie przygotowanie zestawu z komunikatem o problemie.
- [x] Zbudować porównanie po ID SOD. Wspólne ID z kilkoma zmienionymi polami policzyć raz. Zmianę sklepu dla tego samego ID policzyć jako aktualizację.
- [x] Sprawdzić bilans. Liczebność nowego zestawu ma być równa liczebności bieżącego zestawu po dodaniu nowych i odjęciu usuniętych rekordów.

### 2. Baza sprzętu i wczytanie po restarcie

- [x] Utworzyć osobny plik SQLite w katalogu danych aplikacji. Zapisać wersję schematu, bieżące rekordy i metadane zatwierdzonego importu, w tym datę, liczebność i identyfikator zestawu. [Ścieżki danych](../../../neto_incident_monitor/runtime_paths.py) · [Wzorzec transakcji SQLite](../../../neto_incident_monitor/history.py)
- [x] Odczytywać zapisany zestaw w tle po otwarciu okna sprzętu. Odtworzyć z niego istniejące listy sklepów, indeksy, kafelki, tabelę i paginację tej samej ścieżki prezentacji.
- [x] Rozróżnić pierwszy start, zatwierdzony pusty zestaw i błąd bazy. Błąd odczytu pokazać w oknie sprzętu i zachować plik do diagnostyki.
- [x] Włączyć bazę i jej pliki pomocnicze do istniejącego pełnego resetu danych aplikacji. Zachować dotychczasowe zasady izolacji sprzętu od historii i harmonogramu monitoringu. [Reset danych](../../../neto_incident_monitor/data_reset.py) · [Decyzja o izolacji](../../decyzje/052-izolacja-modulu-sprzetowego.md)

### 3. Podsumowanie i zatwierdzenie

- [x] Rozszerzyć istniejące zadanie importu w tle o pełną walidację, odczyt bieżącego zestawu i obliczenie podsumowania po przygotowaniu pliku. Przekazywać do Tk gotowy wynik przez obecny mechanizm kolejki. [Cykl importu](../../../neto_incident_monitor/equipment_ui.py)
- [x] Wyświetlić dialog **Podsumowanie importu** z liczebnościami obu zestawów, trzema uzgodnionymi etykietami i komunikatem o pełnym zastąpieniu. Pokazać wartości zerowe również dla pierwszego i identycznego importu.
- [x] Po **Anuluj**, Escape lub zamknięciu dialogu odrzucić przygotowany zestaw. W trakcie oczekiwania na decyzję aplikacja pokazuje dane aktualnie zapisane w bazie.
- [x] Po **Zatwierdź import** sprawdzić, czy wersja zapisanego zestawu nadal odpowiada podsumowaniu. Gdy zestaw się zmienił, przeliczyć podsumowanie i przedstawić je do ponownego zatwierdzenia.
- [x] Zapisać rekordy i metadane w jednej transakcji poza wątkiem Tk. Po udanym zapisie odświeżyć widok i stopkę. Przy błędzie wycofać transakcję i zachować ostatni zatwierdzony widok.
- [x] Obsłużyć zamykanie okna przed potwierdzeniem i w trakcie zapisu. Zapewnić spójny wynik transakcji oraz jednokrotne zatwierdzenie danej próby.

### 4. Diagnostyka i ochrona danych

- [x] W istniejącej diagnostyce zapisać skorelowane etapy odczytu bazy, przygotowania pliku, porównania, oczekiwania na decyzję, zapisu i odświeżenia widoku. Rejestrować czasy, liczebności i stałe kategorie wyników. [Diagnostyka](../../../neto_incident_monitor/login_diagnostics.py)
- [x] Zachować dane źródłowe w lokalnym profilu. Do logów przekazywać wyłącznie uzgodnione pola, w tym liczniki zmian i kody błędów. Sprawdzić wykluczenie bazy i arkusza źródłowego z paczki aplikacji. [Kontrola zawartości paczki](../../../tools/build_package.py)
- [x] Korzystać z istniejącej kolejki modułu sprzętu podczas odczytu, porównania i zapisu. Uwzględnić anulowanie, zamknięcie okna, blokadę bazy i nieudany zapis bez wpływu na kolejkę ServiceNow.

### 5. Weryfikacja i zakończenie

- [x] Sprawdzić pierwszy import, identyczny import, zmianę kolejności, kilka modyfikacji jednego rekordu, zmianę sklepu, dodanie i usunięcie. Potwierdzić dokładne liczniki.
- [x] Sprawdzić zastąpienie dużego zestawu plikiem z jednym urządzeniem i poprawnym pustym arkuszem. Zweryfikować komunikat oraz odtworzenie właściwego zestawu po restarcie.
- [x] Sprawdzić anulowanie w podsumowaniu, duplikaty ID, niepełny arkusz i awarię zapisu. Zweryfikować zachowanie poprzedniego widoku i zawartości bazy.
- [x] Sprawdzić zmianę bazy pomiędzy podsumowaniem a zatwierdzeniem, podwójne kliknięcie i zamknięcie w trakcie zapisu. Potwierdzić wycofanie całej operacji przy przerwaniu przed zatwierdzeniem transakcji.
- [x] Uruchomić testy modułu, resetu i równoległej pracy monitoringu. Na danych o skali dotychczasowego eksportu sprawdzić czas wczytania, porównania i zapisu oraz układ podsumowania w Windows. [Testy sprzętu](../../../tests/test_equipment.py) · [Testy monitoringu i importu](../../../tests/test_update_order.py)
- [x] Zaktualizować architekturę i zapisać decyzję, która zastąpi część decyzji 052 dotyczącą przechowywania zestawu. Odnotować wyniki, odhaczyć kroki i przenieść plan po odbiorze do `zakonczone/`.

**Kryterium odbioru.** Każde zatwierdzone podsumowanie odpowiada rzeczywistej zmianie lokalnej bazy. Po ponownym uruchomieniu moduł pokazuje dokładnie ostatni zatwierdzony zestaw. Odrzucony lub nieudany import pozostawia poprzedni zestaw dostępny.

## Weryfikacja

- Regresja Windows objęła 634 testy. Zaliczyła 632. Dwa testy pominięto ze względu na wymagania środowiskowe dotyczące pierwszego planu okien i dowiązań symbolicznych. Próba równoległego cyklu monitoringu korzystała z syntetycznych odpowiedzi ServiceNow. Raport zapisano w `build/equipment-module/persistence-regression`. [Testy bazy](../../../tests/test_equipment_store.py) · [Testy dialogu](../../../tests/test_equipment.py) · [Kolejność monitoringu](../../../tests/test_update_order.py)
- Na dostarczonym eksporcie 58 023 rekordów odczyt arkusza trwał 5,6 s, zapis 0,5 s, a odtworzenie z SQLite 0,7 s. Porównanie już odczytanego pliku z identycznym zestawem w bazie trwało 0,94 s i zwróciło zera. Zastąpienie całego eksportu syntetycznym plikiem z jednym urządzeniem wykazało 1 dodany i 58 023 usunięte rekordy. Potwierdzono ponowny odczyt oraz późniejsze zastąpienie pustym zestawem. Suma kontrolna źródłowego eksportu była zgodna przed i po próbie.
- Odtworzenie syntetycznego zestawu sprawdzono w nowym procesie Pythona. Dialog z licznikami zmian sprawdzono w natywnej sesji Windows przy skali 125%. Zrzut z syntetycznymi danymi zapisano w `build/equipment-module/podsumowanie-importu-125.png`.
- Sprawdzono, że kontrola zawartości przygotowanej paczki odrzuca bazę SQLite i arkusz `.xlsx`. Specyfikacja PyInstaller pobiera wyłącznie określone pliki aplikacji i przeglądarki. [Kontrola paczki](../../../tools/build_package.py) · [Specyfikacja](../../../scripts/Neto%20Incident%20Monitor.spec)
