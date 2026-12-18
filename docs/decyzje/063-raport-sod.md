# 063 — Raport SOD w drugiej karcie

**Status.** Przyjęta 17.12.2026 po uzgodnieniu z użytkownikiem. Rozszerza [001](001-watki-i-kolejki.md) i [052](052-izolacja-modulu-sprzetowego.md) wyłącznie o odczyt raportu. Odbiór opisuje [plan](../plany/zakonczone/pobieranie-raportu-sod.md).

**Decyzja.** Jeden właściciel Playwright, wspólny kontekst i druga karta otwierana na żądanie. Monitor zachowuje swoją kartę. Wątek sprzętu dostaje wynik bez obiektów przeglądarki. Dane trafiają do istniejącego importera dopiero po zakończeniu pobierania.

**Powód.** Dwie karty pozwalają wykorzystać SSO bez odtwarzania widoku ServiceNow i kopiowania danych sesji. Użytkownik dopuszcza opóźnienie pracy współdzielonego wątku. Osobny profil wymagałby niezależnego logowania. Test lokalny pokazał, że synchroniczne czekanie na plik zatrzymuje wybór kolejnego odczytu.

**Realizacja.** ReadQueue przyjmuje zlecenie rozpoczęcia. Właściciel sesji wykonuje krótkie kroki między odczytami. W karcie SOD działa ograniczony rozmiarem odczyt odnośnika Excel z tego samego źródła. Transfer sieciowy nie trzyma wątku sesji. Bufor pamięci zastępuje planowany plik tymczasowy. Nie powstają kopie w Pobranych ani osierocone pliki raportu. Porównanie, potwierdzenie i zapis pozostają po stronie sprzętu.

**Ograniczenia.** Operacje na kartach używają tego samego wątku i łącza. Utworzenie karty, odczyt DOM i przekazanie fragmentu pliku mogą opóźnić odczyt. Długa praca ServiceNow może wydłużyć oczekiwanie na SOD. Awaria kontekstu przerywa oba działania. Błąd samego raportu nie jest błędem filtra. Nie odtwarzamy zlecenia po utracie sesji.
