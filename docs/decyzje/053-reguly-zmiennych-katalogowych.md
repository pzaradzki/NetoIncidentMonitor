# 053 — Reguły typów i operatorów zmiennych katalogowych

**Status.** Przyjęta i wdrożona w źródłach. Rozszerza zakres typów i operatorów z [decyzji 038](038-walidacja-warunkow-filtrow.md).

**Decyzja.** Każda obsługiwana kombinacja tabeli, typu zmiennej i operatora ma jedną regułę argumentu i wymaganych metadanych. Reguła obowiązuje dla wszystkich zmiennych o tym typie na potwierdzonej tabeli. Równość dla typu Reference jest dostępna na SCTASK i RITM.

**Powód.** Filtr SCTASK z poprawną składnią był zatrzymywany przez osobną listę dozwolonych operatorów jeszcze przed sprawdzeniem typu. Próby na ADEO potwierdziły, że dla typu Reference Table API i klasyczna lista stosują równość tak samo na obu tabelach. Test z rekordami pasującymi i odpadającymi odróżnia ten wynik od sytuacji, w której REST pominął warunek.

**Realizacja.** `filter_conditions.py` wyprowadza sprawdzenie dostępności operatora z tych samych reguł, które walidują argument. Dla odwołania sprawdza format `sys_id` oraz nazwę tabeli z tego samego odczytu `item_option_new`. Potwierdzenie istniejących reguł zachowuje wersję i dotychczasową ważność. Po przygotowaniu definicji czytnik wysyła pełny zestaw warunków w jednym żądaniu po rekordy. [Kontrakt list](../kontrakty/kontrakt-odczytu-list.md) · [Reguły](../../neto_incident_monitor/filter_conditions.py)

**Ograniczenia.** Reguła odwołania określa poprawny format argumentu i potwierdzony rodzaj pola. Table API rozstrzyga, czy są rekordy spełniające porównanie. Nowa kombinacja wymaga prób rozstrzygających na każdej tabeli oraz testów argumentu, metadanych i odrzucenia przed odczytem listy.
