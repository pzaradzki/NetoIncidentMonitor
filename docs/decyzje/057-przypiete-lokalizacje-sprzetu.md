# 057 — Przypięte lokalizacje sprzętu

**Status.** Przyjęta i wdrożona w źródłach. Uzupełnia [zapamiętywanie lokalizacji sprzętu](055-komentarze-i-lokalizacja-sprzetu.md).

**Decyzja.** Gwiazdka przy każdej pozycji zmienia jej przypięcie. Przypięte pozycje są na początku listy i mają wypełnioną złotą gwiazdkę. Przy pozostałych pozycjach widać jasny kontur gwiazdki. Obie grupy są uporządkowane alfabetycznie, a nieprzypięta opcja **Puste** jest na końcu. Nazwa wybiera lokalizację. Klawiatura pozwala przypinać spacją i wybierać klawiszem Enter.

**Powód.** Często używane lokalizacje mają być dostępne na początku listy, a wybór sklepu i przypięcia to osobne decyzje użytkownika.

**Realizacja.** Moduł zapisuje przypięcia według klucza lokalizacji w SQLite. Wersja 4 schematu dodaje tabelę przypięć. Moduł odczytuje poprzednie wersje i migruje je transakcyjnie przy zapisie. Po zatwierdzeniu zapisu lista zmienia kolejność, zachowując aktualnie wybraną lokalizację. Diagnostyka zapisuje stan przypięcia i wynik operacji bez nazw lokalizacji. [Lista](../../neto_incident_monitor/equipment_location_picker.py) · [Zapis](../../neto_incident_monitor/equipment_store.py#L219)

**Ograniczenia.** Lista pokazuje lokalizacje z bieżącego zestawu i opcję **Puste**. Przypięcia do brakujących lokalizacji zostają w bazie i wracają, gdy dany klucz znów wystąpi w imporcie. Pełny reset usuwa bazę wraz z przypięciami.
