# 059 — Kolejność kolumn tabeli sprzętu

**Status.** Przyjęta i wdrożona w źródłach. Zastępuje ograniczenie stałej kolejności z [decyzji 058](058-kolumny-tabeli-sprzetu.md).

**Decyzja.** W tabeli sprzętu przeciąganie nagłówka ustala kolejność kolumn dla całego okna. Kliknięcie otwiera menu nagłówka. Ukryte kolumny zachowują miejsca w pełnym układzie. Przycisk **Przywróć domyślne**, zatwierdzony przez **Zastosuj**, przywraca domyślną kolejność i widoczność.

**Powód.** Układ sprzętu można dostosować tym samym gestem co w monitorowanych filtrach. Rozdzielenie kolejności i widoczności pozwala ukryć kolumnę i później przywrócić ją na zapamiętane miejsce.

**Realizacja.** Oba widoki korzystają ze wspólnej obsługi przeciągania nagłówka. Monitoring używa swojego profilu filtra. Moduł sprzętu zapisuje kolejność i widoczność w jednej transakcji SQLite w lokalnym wątku. Wersja 7 schematu dodaje tabelę kolejności przy najbliższym zapisie. Wersje 5 i 6 dają domyślną kolejność z dotychczasową widocznością. Nieudany zapis zachowuje ostatni zatwierdzony układ. [Obsługa nagłówka](../../neto_incident_monitor/tree_column_drag.py) · [Zapis ustawień](../../neto_incident_monitor/equipment_store.py) · [Kontrakt modułu sprzętu](../kontrakty/zarzadzanie-sprzetem.md#kolumny-tabeli)

**Ograniczenia.** Przeciągać można widoczne nagłówki po załadowaniu zestawu. Ustawienie dotyczy wszystkich lokalizacji i kafelków. Diagnostyka zapisuje akcję, liczbę widocznych kolumn, wynik oraz czas zapisu.
