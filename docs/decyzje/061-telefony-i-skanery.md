# 061 — Podział kategorii Smartphone na telefony i skanery

**Status.** Zastąpiona przez [decyzję 062](062-skanery-w-filtrze-urzadzenia.md) w zakresie przełączników i przypisania rekordów do grup. Opis sprawdzania IMEI i wyniki analizy próbki pozostają aktualne.

**Decyzja.** Rekord z kategorii Smartphone trafia do **Telefonów**, jeśli co najmniej jedno z trzech pól numeru seryjnego zawiera wyodrębniony numer z 15 cyfr ASCII i poprawną cyfrą kontrolną Luhna. Powtarzające się ciągi jednej cyfry traktujemy jako wartości zastępcze. Pozostałe rekordy Smartphone trafiają do **Skanerów**. **Urządzenia** obejmują pozostałe kategorie.

**Powód.** Eksport SOD przypisuje część skanerów do kategorii Smartphone. Sprawdzenie trzech pól pozwala uwzględnić rozbieżności między źródłami SN. W próbce 14 253 spośród 15 154 rekordów Smartphone przechodzi tę regułę, w tym dwa rozpoznane dzięki polu innemu niż numer SOD. Wśród pozostałych 901 rekordów siedem ma trzy puste pola SN.

**Realizacja.** Moduł wyznacza typ przy tworzeniu rekordu z Excela lub z lokalnej bazy. Przełączniki używają tego typu przed obliczeniem liczników i przygotowaniem tabeli. Stan wszystkich trzech przełączników i liczebności są zapisywane w diagnostyce bez numerów seryjnych. [Model sprzętu](../../neto_incident_monitor/equipment_data.py) · [Pasek i liczniki](../../neto_incident_monitor/equipment_ui.py)

**Ograniczenia.** Podział opiera się na danych wpisanych w SOD i sprawdza poprawność formatu oraz cyfry kontrolnej. Tabela, eksport i wykluczenia posługują się źródłową kategorią sprzętu. [Specyfikacja cyfry kontrolnej GSMA](https://imeidb.gsma.com/imei/resources/documents/TS.06%20v28.1%20IMEI%20Allocation%20and%20Approval%20Process.pdf#page=11)
