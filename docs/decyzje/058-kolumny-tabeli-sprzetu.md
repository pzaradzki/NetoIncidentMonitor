# 058 — Widoczne kolumny tabeli sprzętu

**Status.** Przyjęta i wdrożona w źródłach. Ograniczenie stałej kolejności zastąpiła [decyzja 059](059-kolejnosc-kolumn-sprzetu.md). Pozostałe zasady opisuje też [kontrakt modułu sprzętu](../kontrakty/zarzadzanie-sprzetem.md).

**Decyzja.** Przycisk **Kolumny tabeli** udostępnia wybór pól prezentowanych w tabeli sprzętu. Domyślny układ obejmuje dziewięć kolumn z lokalizacją na pierwszym miejscu. Można włączyć dodatkowe pola i ukryć dowolne z dotychczasowych. Widok wymaga co najmniej jednej widocznej kolumny.

**Powód.** Rozbudowany zestaw danych jest przydatny przy przeglądaniu urządzeń, a indywidualny wybór pozwala zmieścić potrzebne pola w widoku użytkownika.

**Realizacja.** Moduł zapisuje klucze wybranych kolumn w osobnej tabeli w SQLite. Wersja 5 schematu tworzy ją przy najbliższym zapisie. Wczytanie starszego zestawu daje układ domyślny. Po zatwierdzeniu zapisu Treeview aktualizuje widoczne kolumny. **Przywróć domyślne** zaznacza domyślny zestaw w oknie ustawień, a **Zastosuj** zapisuje wybór. [Definicje kolumn](../../neto_incident_monitor/equipment_table.py) · [Zapis ustawień](../../neto_incident_monitor/equipment_store.py) · [Okno wyboru](../../neto_incident_monitor/equipment_filter_dialogs.py)

**Ograniczenia.** Kolumny mają ustaloną kolejność. Lista obejmuje pola przechowywane lub obliczane przez moduł. Pełny reset usuwa bazę wraz z ustawieniami widoczności.
