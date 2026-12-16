# 060 — Eksport widoku sprzętu w formacie SOD

**Status.** Przyjęta i wdrożona w źródłach.

**Decyzja.** Przy eksporcie moduł pobiera pełny przefiltrowany i posortowany wynik bieżącej tabeli. Zapisuje go w skoroszycie Excel z 19 źródłowymi polami w kolejności eksportu SOD. Widoczność kolumn wpływa na wyszukiwanie i tym samym na dobór rekordów. Układ zapisanego arkusza wynika z formatu SOD.

**Powód.** Fragment zestawu odpowiadający widokowi można otworzyć w Excelu i wczytać przez istniejący import aplikacji. Format zapisu musi dawać ten sam układ kolumn niezależnie od preferencji widoku.

**Realizacja.** Okno wyboru pliku potwierdza nadpisanie. Wynik wyszukiwania zostaje zastosowany przed pobraniem rekordów do eksportu. Lokalny wątek sprzętu zapisuje plik tymczasowy w folderze docelowym i podmienia plik dopiero po zapisaniu całego skoroszytu. Diagnostyka rejestruje etapy, wynik, czasy i liczbę rekordów. [Okno sprzętu](../../neto_incident_monitor/equipment_ui.py) · [Zapis arkusza](../../neto_incident_monitor/equipment_export.py)

**Ograniczenia.** Zapis korzysta ze znormalizowanej migawki. Brakujące wartości, w tym pola niedostępne w starszych migawkach, pozostają puste. Komentarze lokalne i pola wyliczane przez aplikację nie należą do struktury SOD. Pusty widok daje arkusz z samym nagłówkiem. [Struktura pliku SOD](../analizy/eksport-sprzetu.md#struktura-pliku)
