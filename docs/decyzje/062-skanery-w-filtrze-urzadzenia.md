# 062 — Skanery w filtrze Urządzenia

**Status.** Przyjęta i wdrożona w źródłach. Zastępuje [decyzję 061](061-telefony-i-skanery.md) w zakresie przełączników i przypisania rekordów do grup.

**Decyzja.** **Telefony** obejmują rekordy Smartphone z poprawnym IMEI w co najmniej jednym z trzech pól SN. **Urządzenia** obejmują wszystkie pozostałe rekordy, w tym pozycje Smartphone bez poprawnego IMEI.

**Powód.** Dwa przełączniki pozwalają wybrać telefony oraz wspólną grupę pozostałego sprzętu ze skanerami.

**Realizacja.** Moduł wyznacza przynależność do telefonów na podstawie zapisanych pól, przed zliczeniem kafelków i przygotowaniem tabeli. Diagnostyka uwzględnia stan obu przełączników. [Model sprzętu](../../neto_incident_monitor/equipment_data.py) · [Kontrakt modułu](../kontrakty/zarzadzanie-sprzetem.md#zakres-liczników)

**Ograniczenia.** Tabela, eksport i wykluczenia posługują się źródłową kategorią sprzętu.
