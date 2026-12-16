# 056 — Trwałe wykluczenia kategorii sprzętu

**Status.** Przyjęta i wdrożona w źródłach. Uzupełnia [decyzję o trwałości importu](054-trwaly-zapis-sprzetu.md) i [zapis preferencji sprzętu](055-komentarze-i-lokalizacja-sprzetu.md).

**Decyzja.** Przycisk **Wykluczone kategorie** jest dostępny po wczytaniu co najmniej jednego rekordu. Zaznaczenie w oknie oznacza wykluczenie kategorii sprzętu `kat_sprzetu_sl`. **Zastosuj** zapisuje wybór i przelicza widok, a **Anuluj** odrzuca zmiany z okna.

**Powód.** Wykluczenia dotyczą wszystkich lokalizacji, kafelków i tabeli. Import dla jednego sklepu lub urządzenia może chwilowo ominąć wykluczone kategorie, dlatego lista wyboru obejmuje zarówno kategorie z bieżącego zestawu, jak i zapisane wykluczenia. Pozycja **Brak kategorii** dotyczy rekordów z pustym polem.

**Realizacja.** W wersji 3 schematu `equipment.sqlite3` osobna tabela przechowuje wykluczone kategorie. Dla wersji 1 i 2 moduł odczytuje domyślne wykluczenia Switch i Access Point, a następny zapis aktualizuje schemat transakcyjnie. Nowa tabela jest inicjalizowana tymi samymi kategoriami. Istniejąca tabela zachowuje wybór użytkownika, w tym pusty zestaw. Wątek sprzętu zapisuje cały wybór przed zmianą widoku. W razie błędu okno zachowuje zaznaczenia do ponownej próby. Przeliczenie łączy wykluczenia z lokalizacją oraz przełącznikami **Urządzenia** i **Telefony**. Filtry kolumn zawężają wynik wybranego kafelka. [Baza](../../neto_incident_monitor/equipment_store.py) · [Grupy sklepu](../../neto_incident_monitor/equipment_data.py) · [Okno](../../neto_incident_monitor/equipment_ui.py)

**Ograniczenia.** Zapis wykluczeń jest lokalny dla bazy sprzętu. Import zachowuje preferencję, a pełny reset ją usuwa. Porównanie importów obejmuje wszystkie rekordy w zapisanym i nowym zestawie. Diagnostyka zapisuje liczbę wykluczeń oraz przyczynę błędu technicznego. [Testy bazy](../../tests/test_equipment_store.py) · [Testy okna](../../tests/test_equipment.py)

**Weryfikacja.** Przywrócenie wyboru sprawdzono w nowym procesie oraz po ponownym otwarciu okna sprzętu. Natywna próba przy skali 125% potwierdziła położenie przycisku i działanie dialogu. W powtórzeniu zakresowym zaliczono 61 testów, dwa pominięto z powodu ograniczeń środowiska. Test podpowiedzi nagłówka, który raz nie przeszedł w pełnej regresji, zaliczył odrębną próbę i powtórzenie zakresowe.
