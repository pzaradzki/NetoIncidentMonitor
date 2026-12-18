# 052 — Izolacja modułu Zarządzanie sprzętem

Granicę dla pobrania raportu rozszerza [decyzja 063](063-raport-sod.md). Lokalny import nadal działa bez połączenia.

**Status.** Granica względem monitoringu pozostaje przyjęta. Zasady przechowywania i zatwierdzania zestawu zastępuje [decyzja 054](054-trwaly-zapis-sprzetu.md).

**Decyzja.** Monitoring i sprzęt współdzielą Tk. `App` zarządza otwieraniem i zamykaniem okna sprzętu. Okno uruchamia własny, odczytowy import lokalnego Excela. Udany import staje się migawką w pamięci okna. Anulowanie i błąd zachowują poprzednią udaną migawkę. Zamknięcie okna anuluje import i odrzuca spóźniony wynik.

**Powód.** Eksport ma 58 023 pozycje, a spreparowanie indeksów i renderowanie całej tabeli w Tk mogłoby opóźniać prezentację wyników monitoringu. Moduł sprzętu korzysta z danych lokalnych. Harmonogram i kolejkowanie ServiceNow mają własnego wykonawcę.

**Realizacja.** `xlsx_rows.py` strumieniowo odczytuje zapisane wartości. Ten sam dekoder komórki obsługuje narzędzie parametrów dashboardu. Moduł sprzętu waliduje nagłówki i przechowuje numery seryjne w formie tekstowej. Indeksy sklepów i terminów powstają w wątku importu, a Tk używa wspólnych grup do kafelków i tabeli. Tabela wyświetla do 100 pozycji na stronie. Import raportuje jedną próbę z korelacją, etapami i bezpiecznym wynikiem. [Czytnik XLSX](../../neto_incident_monitor/xlsx_rows.py) · [Indeks](../../neto_incident_monitor/equipment_data.py) · [Okno](../../neto_incident_monitor/equipment_ui.py)

**Ograniczenia.** Widok opisuje jeden wczytany eksport. Numer SOD służy do prezentacji identyfikatora z tej migawki. Czytnik przyjmuje jeden pasujący arkusz, ze strukturą nagłówków z eksportu. Wczytuje do 256 MiB XML jednego arkusza i 64 MiB XML wspólnych tekstów. Dane raportu nie są zapisywane przez moduł na dysku. [Analiza eksportu](../analizy/eksport-sprzetu.md)
