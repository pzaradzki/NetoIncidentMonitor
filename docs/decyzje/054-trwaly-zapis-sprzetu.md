# 054 — Trwały zapis zestawu sprzętu

**Status.** Przyjęta i wdrożona w źródłach. Zastępuje zakres trwałości i cyklu życia zestawu w [decyzji 052](052-izolacja-modulu-sprzetowego.md).

**Decyzja.** Każdy poprawny i zatwierdzony import zastępuje cały zestaw używany przez Zarządzanie sprzętem. Przed zapisem aplikacja pokazuje liczebność obu zestawów oraz liczby dodanych, usuniętych i zaktualizowanych rekordów. Kluczem porównania jest unikalny w całym pliku identyfikator SOD. Aktualizacja oznacza zmianę dowolnej z zapisanych wartości rekordu, w tym sklepu.

**Powód.** Eksport SOD może obejmować wszystkie urządzenia, jeden sklep albo pojedynczą pozycję. Jawne potwierdzenie zastąpienia pozwala użytkownikowi od razu ocenić zakres skutków. Lokalny zapis pozwala wrócić do zatwierdzonych danych po zamknięciu modułu lub aplikacji.

**Realizacja.** Moduł odtwarza dane na żądanie w swoim wątku. Plik `equipment.sqlite3` w katalogu danych aplikacji zawiera bieżące rekordy i metadane zatwierdzonego zestawu. Odczyt przy porównaniu jest spójny transakcyjnie. Przed zapisem osobna transakcja sprawdza rewizję, a po jej zmianie dialog przedstawia ponownie przeliczone podsumowanie. Potwierdzony zapis stanowi jedyne źródło odtworzenia widoku. Anulowanie lub błąd przed zatwierdzeniem transakcji zachowuje ostatni zestaw. Pełny reset usuwa bazę i jej pliki pomocnicze. [Zapis](../../neto_incident_monitor/equipment_store.py) · [Okno](../../neto_incident_monitor/equipment_ui.py) · [Reset](../../neto_incident_monitor/data_reset.py)

**Ograniczenia.** Moduł udostępnia jeden zestaw. Poprawny arkusz z samym nagłówkiem pozwala zapisać pusty zestaw. Dane utrwalane przez moduł obejmują wartości używane do porównania i prezentacji. Daty po normalizacji są zapisywane jako daty lub brak wartości, a terminy statusów i indeksy są odtwarzane podczas wczytywania. Diagnostyka obejmuje etapy, czasy, liczniki i kategorie błędów. [Model](../../neto_incident_monitor/equipment_data.py) · [Diagnostyka](../../neto_incident_monitor/login_diagnostics.py)

Jeżeli system SOD nada urządzeniu inne ID między eksportami, porównanie zaliczy usunięcie pod poprzednim ID i dodanie pod nowym. Unikalność ID potwierdzono w dostarczonym eksporcie i jest sprawdzana przy każdym imporcie. [Analiza klucza](../analizy/eksport-sprzetu.md#tożsamość-rekordu-i-dane-do-wyszukania)

Po rozszerzeniu do wszystkich kolumn eksportu aktualizację liczymy na podstawie wartości dostępnych w obu wersjach schematu. Zmiana liczby porządkowej **Lp.** pomiędzy eksportami nie zmienia rekordu urządzenia na potrzeby podsumowania. Pola pracownika przechowujemy lokalnie w zatwierdzonym zestawie. Diagnostyka odnotowuje liczbę rozpoznanych dodatkowych kolumn bez zapisywania wartości z ich komórek. [Zakres kolumn i pierwszy import po migracji](../kontrakty/zarzadzanie-sprzetem.md#kolumny-tabeli)
