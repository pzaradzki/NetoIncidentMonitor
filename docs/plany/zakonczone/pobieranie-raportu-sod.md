# Pobieranie raportu z SOD w sesji ServiceNow

**Status.** Zakończono 18 grudnia 2026 r. Plan z 17 grudnia 2026 r. Wdrożono w źródłach. Przeprowadzono odczyt na ADEO podczas pobierania. Wyniki i ograniczenia są w dzienniku poniżej.

## Cel i granice

W oknie **Zarządzanie sprzętem** użytkownik wybiera **Pobierz z SOD**. Aplikacja pobiera pełny raport urządzeń nr 6, sprawdza jego kompletność i wyświetla obecne **Podsumowanie importu**. Dopiero **Zatwierdź import** zastępuje cały zapisany zestaw. Lokalizacja, typ sprzętu, wykluczenia, kafelek i wyszukiwanie dotyczą widoku, nie ograniczają raportu. **Importuj Excel** i instrukcja pod F1 pozostają dostępne.

**Uzgodnienie z 17.12.2026 po rozpoczęciu prac.** Dopuszczalne jest opóźnienie odczytu przez operację na drugiej karcie tej samej sesji. Zachowujemy terminy i dotychczasowe priorytety. Progi i wymaganie identycznych czasów poniżej stanowią cele porównawcze. W razie przekroczeń wyjaśniamy przyczyny. To ustalenie zastępuje wcześniejszy wymóg całkowitego braku opóźnień i automatycznego odrzucenia wspólnej sesji.

**Pierwszeństwo ma monitoring.** SOD może czekać na zasoby lub zakończyć się błędem. Odczyty ServiceNow, alerty, polecenia użytkownika i zamykanie aplikacji nie mogą czekać na raport, decyzję o imporcie ani logowanie do SOD. Nie dodajemy automatycznego pobierania w tle przy starcie, nowego harmonogramu ani automatycznego zapisu.

## 0. Co już sprawdzono

- [x] Przed zalogowaniem oba systemy przekierowały do uwierzytelniania ADEO. Po zalogowaniu do ServiceNow druga karta tej samej przeglądarki Codex otworzyła SOD bez kolejnego logowania.
- [x] Otworzono [raport nr 6](https://sod.leroymerlin.pl/PlusWorkflow/CreateSavedReport.do?reportId=6) z pustymi ograniczeniami. Potwierdzono formularz POST, jeden przycisk **Filtruj** i jeden odnośnik **Excel** po otrzymaniu wyników. Pierwsza strona pokazała 20 z 58 110 pozycji.
- [x] Pobrano XLSX i uruchomiono istniejący `load_equipment` bez zapisu. Zgadzały się wszystkie 58 110 rekordów, importer utworzył 106 grup lokalizacji. Raport miał 19 kolumn.
- [x] Zmierzono pojedynczą próbę. Otwarcie zajęło 3,30 s, filtrowanie 3,50 s, pobieranie 33,73 s, odczyt i indeksowanie 4,53 s. To punkt odniesienia, nie limity ani stałe oczekiwane liczby.

Otwarta karta ServiceNow nie dowodzi ciągłości monitoringu. Nie sprawdzono jeszcze profilu Chromium aplikacji, bezpośredniego HTTP, wygaśnięcia SSO ani działania harmonogramu pod obciążeniem. Link do eksportu pochodził z wyniku formularza. Nie zakładamy, że sam adres ścieżki wystarcza do pobrania pliku.

## 1. Ustalić granice integracji i pomiar bazowy

- [x] Przeczytać [architekturę](../../architektura.md), [kontrakt kolejki](../../kontrakty/kolejka-i-trwalosc.md) i [kontrakt sprzętu](../../kontrakty/zarzadzanie-sprzetem.md). Zweryfikować aktualne źródła przed wdrożeniem.
- [x] Zachować reguły [001](../../decyzje/001-watki-i-kolejki.md), [025](../../decyzje/025-wspolna-sesja-servicenow.md), [052](../../decyzje/052-izolacja-modulu-sprzetowego.md) i [054](../../decyzje/054-trwaly-zapis-sprzetu.md). Wielokartowość wymaga osobnej decyzji architektonicznej przed wdrożeniem.
- [x] Prześledzić `open_and_serve`, `serve`, `next_part` i zamykanie w [shared_session.py](../../../neto_incident_monitor/shared_session.py). Zaznaczyć miejsca, w których synchroniczne wywołanie uniemożliwia wybór następnego zadania.
- [x] Sprawdzić budzenie i terminy w [monitoring.py](../../../neto_incident_monitor/monitoring.py) oraz `wait_for_browser_cycle` w [browser_actions.py](../../../neto_incident_monitor/browser_actions.py). Nie zużywać sygnałów ręcznego odświeżenia na potrzeby SOD.
- [x] Przygotować odizolowany profil, testową bazę i syntetyczne odpowiedzi. Nie uruchamiać drugiego procesu na profilu monitora. Wyłączyć rzeczywistą wysyłkę powiadomień w próbie, rejestrować ich zlecenia.
- [x] Zmierzyć przebieg bez SOD według sekcji 2. Zapisać konfigurację testu, obciążenie i zagregowane wyniki. Ustalić tolerancje przed porównaniem.

## 2. Warunki odbioru izolacji

Porównywać ten sam scenariusz bez SOD i z SOD. W testach deterministycznych użyć kontrolowanego zegara i tych samych czasów odpowiedzi ServiceNow. Na Windows wykonać co najmniej trzy pary prób z takim samym zestawem filtrów, interwałami i operacjami ręcznymi. Krótkie interwały i sztuczne zwłoki stosować lokalnie. Pomiary rzeczywiste wykonać przy zwykłych ustawieniach konta.

| Obszar | Kryterium zaliczenia |
| --- | --- |
| INC, katalog, dashboard, zagrożenia SLA | W symulacji identyczne terminy, kolejność i liczby odczytów. Zero pominięć, dodatkowych prób i przesunięć terminów przypisanych SOD. Zachowane liczenie odstępów od końca operacji. |
| Długi raport | Przy zatrzymanej odpowiedzi SOD przez co najmniej dwa okresy każdego testowanego rodzaju odczytu wszystkie należne operacje nadal ruszają. Wybrane ręczne odświeżenie kończy się przed odblokowaniem raportu. |
| Opóźnienia na Windows | Mierzyć zegarem monotonicznym różnicę między terminem a startem oraz czas od ręcznego zlecenia do startu. Porównać p95 i maksimum osobno dla każdego rodzaju pracy. Przy małej próbie podać także wszystkie spóźnienia i liczebność. |
| Stan i błędy | Zero zmian stanu połączenia, liczników błędów filtrów, historii, alertów, aktywnej karty roboczej i widoczności monitora wywołanych przez SOD. |
| Interfejs i zasoby | Tk obsługuje kliknięcia i aktualizacje w trakcie pobierania, indeksowania i porównania. Po kolejnych próbach liczba kart, wątków i plików tymczasowych wraca do poziomu bazowego. |

- [x] Jako początkowe progi regresji w kontrolowanym teście Windows przyjąć wzrost p95 do 100 ms i maksimum do 250 ms względem bazowego przebiegu. Są to proponowane progi pomiaru, a nie zgoda na dodawanie oczekiwania do harmonogramu. Każde blokowanie przez SOD dyskwalifikuje wariant niezależnie od średniej.
- [x] Osobno zmierzyć opóźnienia Tk, czas zajęcia wątku sesji przez każdy etap SOD, czas odbioru wyniku i przekazania alertu. Odróżnić oczekiwanie na poprzedni odczyt ServiceNow od oczekiwania na SOD.
- [x] Przy rozbieżności powtórzyć próbę bez SOD i wskazać przyczynę. Nie uznawać zmienności sieci za dowód izolacji. Niewyjaśniona regresja pozostawia odbiór otwarty.

## 3. Prototyp techniczny przed pracą nad przyciskiem

- [x] W osobnej instancji testowej odtworzyć sposób startu z [browser_session.py](../../../neto_incident_monitor/browser_session.py) i obsługę okna z [browser_policy.py](../../../neto_incident_monitor/browser_policy.py). Logowanie powierzyć użytkownikowi. Sprawdzić SSO, widoczność okna, aktywną kartę, obsługę nowych kart i powrót z logowania.
- [x] Sprawdzić na bieżącej stronie formularz, ramki, role, ograniczenia i eksport. Zweryfikować, że ponowne otwarcie raportu nie przywraca ograniczeń po poprzednim wyszukiwaniu. Nie zmieniać definicji zapisanego raportu.
- [x] W pierwszej kolejności sprawdzić osobną kartę w kontekście `SharedSession`. Tylko właściciel sesji może wykonywać wywołania Playwright. Okno sprzętu przekazuje żądanie i odbiera wynik przez kolejkę. Nie przekazywać obiektów strony, kontekstu ani pobrania do Tk czy wątku importu.
- [x] Zmierzyć oddzielnie otwieranie karty, nawigację, wysłanie formularza, oczekiwanie na wyniki, kliknięcie eksportu, rozpoczęcie i koniec pobierania, dostarczenie pliku i zamknięcie karty. Sprawdzić, które wywołania same czekają na sieć lub zakończenie pobierania.
- [x] Sprawdzić możliwość rozpoczęcia operacji i późniejszego odebrania zdarzenia zakończenia bez oczekiwania w `serve`. W czasie oczekiwania sterowanie wraca do wyboru pracy monitoringu. Obsługa zdarzenia ma tylko przekazać stan. Nie uruchamiać z niej zagnieżdżonej pętli odczytów.
- [x] Przetestować opóźnienie przed pierwszym bajtem oraz przerwanie transferu w połowie. Samo zdarzenie rozpoczęcia pobierania nie potwierdza kompletności. Wywołania oczekujące na plik, np. `download.path()` lub `save_as()`, nie mogą blokować wątku sesji.
- [x] Jeżeli potrzebne, zweryfikować odczyt HTTP wewnątrz uwierzytelnionej karty SOD na podstawie rzeczywistego formularza i linku. Sprawdzić zgodność liczby i tożsamości rekordów z eksportem przez UI w pamięci. Nie kopiować cookies, profilu, tokenów ani nagłówków autoryzacji do osobnego klienta.
- [x] Przeprowadzić próbę z sekcji 2 **przed** podłączeniem rozwiązania do UI. Jeśli współdzielenie kontekstu blokuje monitoring, odrzucić ten wariant. Nie maskować problemu wydłużaniem interwałów, niższym priorytetem w kolejce lub czekaniem na bezczynność.
- [x] Wariant warunkowy pominięty po uzgodnieniu dwóch kart. Jeśli wspólna sesja nie spełnia wymagań, ocenić osobny proces z własnym profilem SOD i niezależnym właścicielem Playwright. Zmierzyć wpływ na CPU, pamięć i sieć. Przed zmianą założenia o wspólnym logowaniu uzgodnić z użytkownikiem ewentualne dodatkowe logowanie. Do tego czasu zachować ręczny import.
- [x] Udokumentować wynik, odrzucone warianty, zasady posiadania zasobów, anulowania i izolacji w nowej decyzji w [indeksie decyzji](../../decyzje/README.md). Jeżeli decyzja zmienia zakres 001 lub 052, powiązać dokumenty zgodnie z zasadami projektu.

## 4. Pobranie i ochrona danych

- [x] Użyć jednego `REPORT_URL` z [equipment_import_guide.py](../../../neto_incident_monitor/equipment_import_guide.py). W razie potrzeby przenieść stałą do wspólnego modułu sprzętu i podłączyć oba miejsca.
- [x] Przyjąć tylko jedno aktywne pobranie. Powiązać żądanie z instancją okna i identyfikatorem operacji. Wynik starego zlecenia po anulowaniu, utracie sesji lub ponownym otwarciu okna odrzucić i posprzątać.
- [x] Rozróżnić gotowy formularz, oczekiwanie na użytkownika, brak uprawnień, błąd połączenia i zmienioną stronę. Przy braku sesji dać możliwość zalogowania lub anulowania. Nie uruchamiać monitoringu, nie wymuszać ponownego logowania ServiceNow ani nie wylogowywać użytkownika.
- [x] Sprawdzić puste ograniczenia i domyślny zestaw pól. Uruchomić **Filtruj** tylko raz. Poczekać na świeży wynik tego żądania, odróżniając go od poprzedniego widoku i stanu ładowania.
- [x] Odczytać całkowitą liczebność z podsumowania stronicowania, uwzględniając separatory tysięcy. Nie używać liczby wierszy pierwszej strony. Nie kontynuować przy niejednoznacznym wyniku.
- [x] Sprawdzić unikalność odnośnika **Excel** i pochodzenie z oczekiwanego serwisu SOD. Powiązać pobranie z tym żądaniem i kartą. Nie przechwytywać innych pobrań.
- [x] Pobierać wyłącznie do prywatnego bufora operacji w pamięci. Ograniczyć rozmiar, sprawdzić zakończenie transferu i odrzucić stronę logowania, HTML, uszkodzony ZIP lub częściowy plik. Zachować limity [czytnika XLSX](../../../neto_incident_monitor/xlsx_rows.py).
- [x] Dobrać limity dla etapów na podstawie prób, osobno dla oczekiwania na użytkownika. Przy błędzie dać możliwość ręcznego ponowienia. Nie ponawiać automatycznie formularza ani eksportu o nieznanym wyniku.
- [x] Zwalniać bufor po odczycie, anulowaniu i błędzie. Nie tworzyć plików roboczych ani nie dotykać katalogu Pobrane.

## 5. Wspólny import i interfejs

- [x] Podłączyć wynik do `start_job` i `run_equipment_job` w [equipment_ui.py](../../../neto_incident_monitor/equipment_ui.py). Zachować jeden przebieg przygotowania, porównania, potwierdzenia, zapisu i odświeżenia. Zamknąć bufor dopiero po zakończeniu pracy czytnika.
- [x] Po `load_equipment` z [equipment_data.py](../../../neto_incident_monitor/equipment_data.py), przed porównaniem, sprawdzić liczebność względem SOD. Przy różnicy, braku potwierdzonej liczby lub zerowym automatycznym eksporcie zatrzymać operację i pokazać przyczynę. To proponowane zabezpieczenie dotyczy tylko pobierania z SOD. Ręczny import pustego arkusza zachowuje obecne zasady.
- [x] Użyć `EquipmentStore.compare` i `save` z [equipment_store.py](../../../neto_incident_monitor/equipment_store.py). Zachować kontrolę rewizji, ponowne potwierdzenie po konflikcie i ochronę komentarzy oraz preferencji.
- [x] Dodać **Pobierz z SOD** obok **Importuj Excel**, korzystając z [kontrolek paska](../../../neto_incident_monitor/equipment_controls.py). Sprawdzić szerokość wyszukiwarki i zawijanie przy 875 × 650, 125% i Full HD. Instrukcję ręczną pozostawić przy wyborze pliku.
- [x] Pokazywać w stopce kolejne etapy połączenia, generowania, pobierania, odczytu i porównania. Wyświetlać osobno prośbę o logowanie, błąd i anulowanie. Nie zmieniać komunikatów monitora.
- [x] Podczas pobierania udostępnić **Anuluj**. Użyć obecnego mechanizmu blokowania kolidujących operacji. Zachować przeglądanie poprzedniego zestawu i możliwość pracy w głównym oknie także podczas podsumowania.
- [x] Sprawdzić zatrzymanie i ponowne uruchomienie monitoringu, zamknięcie okna sprzętu, reset danych oraz wyjście z [App](../../../neto_incident_monitor/app.py). SOD zwalnia tylko własne zasoby. Nie czekać w Tk na zakończenie sieci. Po zatwierdzeniu transakcji zachować rzeczywisty wynik zapisu.

## 6. Diagnostyka i testy

- [x] Rozszerzyć [wspólną diagnostykę](../../../neto_incident_monitor/login_diagnostics.py) i listy dozwolonych wartości. Powiązać pobieranie z importem przez identyfikator operacji i uruchomienia. Zapisać źródło, etap, czas, limit, wynik, przyczynę, oczekiwaną i uzyskaną liczebność oraz rezultat sprzątania.
- [x] Testować rzeczywiście zapisane pola, awarię diagnostyki i brak syntetycznych sekretów. Nie logować treści stron, danych sprzętu, ścieżek użytkownika, adresów SSO, parametrów eksportu ani surowych wyjątków. Nie zapisywać każdego sprawdzenia gotowości.
- [x] Przygotować syntetyczne testy formularza, opóźnionej listy, starego wyniku, brakującego lub podwójnego linku, braku uprawnień, utraty sesji i zerwanego transferu. Sprawdzić anulowanie na każdym etapie i spóźnione zdarzenia.
- [x] Rozszerzyć [testy sprzętu](../../../tests/test_equipment.py) i [zapisu](../../../tests/test_equipment_store.py) o zgodność liczników, odrzucenie niepełnego eksportu, odmowę zapisu, konflikt rewizji, restart i ręczny import po błędzie SOD.
- [x] Rozszerzyć [testy sesji](../../../tests/test_shared_session.py) i [harmonogramu](../../../tests/test_refresh_requests.py) o długie pobieranie, równoczesne terminy, zmianę interwałów, **Sprawdź teraz**, utratę połączenia i zamknięcie. Osobno przetestować działanie bez uruchomionego monitoringu.
- [x] Uruchomić regresję przez [tools/run_regression.py](../../../tools/run_regression.py). Wyjaśnić błędy i pominięcia. Zweryfikować w Windows działanie spakowanej aplikacji na danych syntetycznych przed wydaniem.

## 7. Odbiór i aktualizacja planu

- [x] Po pełnej integracji powtórzyć pomiary z sekcji 2 z dużym raportem, uwzględniając indeksowanie, otwarte podsumowanie, anulowanie i zapis w testowej bazie. Porównać wyniki z bazą pomiarową.
- [x] Na zwykłym koncie ADEO potwierdzić logowanie, rzeczywiste pobranie przy aktywnym monitoringu oraz zgodność liczebności. Użytkownik wykonuje logowanie. Próbę na bazie użytkownika zakończyć przed zatwierdzeniem zastąpienia danych.
- [x] Udokumentować wyniki lokalne i rzeczywiste oddzielnie, w tym ograniczenia SSO i wpływ na monitoring. Jeśli kryteria izolacji nie są spełnione, nie udostępniać funkcji jako gotowej.
- [x] Zaktualizować architekturę, kontrakt sprzętu, instrukcję i odnośniki. W razie zmiany pracy sesji zaktualizować również kontrakt kolejki.
- [x] Po odbiorze przenieść plan do katalogu zakończonych, poprawić odnośniki i podać dowody w indeksie. Budowa wydania publicznego i publikacja wymagają osobnego zlecenia.

Przy realizacji odznaczać każdy krok dopiero po sprawdzeniu wyniku. Dopisywać datę, rodzaj próby, dowód oraz niewyjaśnione ograniczenia. Dla niewybranego wariantu zapisać powód pominięcia. Nie oznaczać nieprzeprowadzonej próby jako zaliczonej.

## Dziennik realizacji

- 17.12.2026. Zweryfikowano pętlę sesji, budzenie, kontrakty i formularz w przeglądarce Codex. Po ponownym otwarciu widocznych było 18 pól bez ograniczeń, jeden przycisk i zero linków Excel. Po POST pojawił się jeden link i 58 110 wyników. Bez ramek.
- 17.12.2026. Lokalny test dwóch kart, tymczasowy profil, odpowiedź opóźniona dwukrotnie o 1,3 s. Synchroniczne oczekiwanie na plik przekroczyło termin kontrolny 250 ms o 2,81 s. Odrzucono blokujące oczekiwanie. Użytkownik dopuścił opóźnienia i potwierdził dwie karty. Nie przechodzimy na osobny profil SOD.
- 17.12.2026. Przyjęto [063](../../decyzje/063-raport-sod.md). Prototyp przez ReadQueue, odczyt same-origin z linku SOD, przyrostowe przekazanie do bufora i pomiar kontrolny w [tools/check_sod_session.py](../../../tools/check_sod_session.py). Pominięto wariant z dodatkowym profilem zgodnie z wyborem dwóch kart.
- 17.12.2026. Trzy pary prób lokalnych przed UI. Pierwszy wariant zaczynał pobranie przed pierwszą partią filtrów. Po nadaniu należnym filtrom pierwszeństwa w każdej próbie 3,5 s uzyskano po 13 pomiarów INC, katalogu i SLA oraz 14 dashboardu (okres 250 ms). Maksymalne spóźnienie do 31 ms, ręczna praca podczas opóźnionego transferu do 47 ms. Kontrola bez SOD do 204 ms. To próba harmonogramu z syntetycznym wykonawcą, nie pomiar produkcji.
- 17.12.2026. Zamiast pliku na dysku zastosowano bufor do 32 MiB i porcje 256 KiB. Zamknięcie karty odcina transfer, bufor jest zwalniany po odczycie, brak ścieżki do sprzątania po awarii. Wspólny import sprawdza dodatkowo kolumny i liczebność dla SOD. Podłączono przycisk i statusy.
- 18.12.2026. Powtórzenie odbioru po powrocie z logowania na stronę główną SOD. W tymczasowym profilu aplikacji włączono harmonogram SLA co 60 s z pierwszym terminem po 12 s. Filtr po 5,95 s, transfer od 10,66 s, rzeczywisty odczyt SLA po 12,02 s zakończony sukcesem, odczyt arkusza od 50,33 s. Po 59,78 s podsumowanie dla 58 124 pozycji, zgodne z licznikiem strony. Jedna pozostała karta ServiceNow. Bez zapisu, alertów i zmian w bazie użytkownika. Próba dotyczyła właściciela sesji, czytnika SLA i importera, nie całego interfejsu.
- 18.12.2026. Test Windows z Tk, dwiema kartami Chromium i tymczasową bazą. Dwa pobrania syntetycznego arkusza po 58 124 pozycje, porównanie pełnego zbioru ID z odczytem tego samego pliku, sekunda z otwartym podsumowaniem, anulowanie, następnie zatwierdzenie. Zgodność ID potwierdzono lokalnie. Na ADEO porównano liczebność, bez ponownego pobrania i porównania ID z dwóch żywych eksportów.
- Pomiar p95/maksimum w ms przy syntetycznym SLA co 250 ms. Bez SOD, przy anulowaniu i przy zapisie odpowiednio odstępy pętli Tk 16/218, 47/125, 47/125, spóźnienia SLA 16/16, 94/109, 79/94 oraz dostarczenie sygnału testowego przez kolejkę 16/16, 32/47, 31/78. To symulacja przekazania zdarzenia, bez wysyłki do kanałów. Sesja mierzy otwarcie karty, nawigację w ramach otwarcia, wysłanie formularza, filtrowanie, transfer wraz z kopiowaniem i zamknięcie. Nie ma osobnego kliknięcia ani pliku na dysku.
- Regresja Windows obejmowała 677 testów, 675 zaliczonych, dwa pominięcia z powodu braku przejęcia fokusu i utworzenia dowiązania. Tymczasowa paczka EXE przeszła test offline, w tym przycisk SOD, podsumowanie i rezygnację z importu syntetycznego. Bez publikacji.
- 18.12.2026. Końcowa regresja zakresowa, 95/95. [Testy SOD](../../../tests/test_sod_report.py) obejmują powrót ze strony głównej, błąd diagnostyki, przerwanie, utratę połączenia i usunięcie oczekującej pracy. Zamknięcie i reset weryfikowano testami poszczególnych mechanizmów, w tym [resetu danych](../../../tests/test_data_reset.py), bez resetowania instalacji użytkownika.
- W końcowej próbie Chromium pobieranie ruszyło przy zatrzymanym cyklu. Podczas transferu działał cykl 200 ms, po zmianie 100 ms i po zatrzymaniu oraz restarcie 150 ms. Trzy kolejne pary pomiarów dały identyczne liczby odczytów jak przed UI. Z SOD maksymalne spóźnienie wyniosło 32 ms, oczekiwanie zlecenia ręcznego do 93 ms. Próby lokalne używały odpowiedzi syntetycznych.
