# Automatyczne logowanie ADEO przy pobieraniu raportu SOD

**Status** — plan z 18 grudnia 2026 r. Zakończono w źródłach. Punktem odniesienia jest lokalna wersja 1.13.10 i [odbiór pobierania raportu](pobieranie-raportu-sod.md).

## Oczekiwane działanie

Po wybraniu **Pobierz z SOD** aplikacja używa drugiej karty tej samej sesji Chromium. Jeżeli SSO od razu udostępni raport, pobieranie przebiega jak dotąd. Gdy ADEO wymaga interakcji, obowiązuje istniejące ustawienie **Przeglądarka i logowanie → Automatyczne logowanie**. Przy jednym zapamiętanym koncie i potwierdzonym autouzupełnieniu przez Chromium użytkownik powinien otrzymać podsumowanie importu bez otwierania okna logowania. Zapis danych nadal wymaga zatwierdzenia.

| Sytuacja | Oczekiwany wynik |
| --- | --- |
| Raport jest już dostępny, także przy wyłączonej automatyzacji | Przejść do walidacji formularza bez klikania konta. |
| Jedno jednoznaczne konto ADEO | Użyć obecnego wyboru konta. Sam kafelek konta nie potwierdza zapisanego hasła. |
| Chromium uzupełniło hasło | Zastosować istniejące kontrole gotowości i jednokrotnego wysłania. |
| Brak autouzupełnienia, kilka kont, MFA, odmowa logowania, ręczna interakcja lub wyłączona opcja | Przekazać kartę użytkownikowi. Nie zgadywać konta, nie ponawiać wysłanego formularza. |
| Po logowaniu otwiera się strona główna SOD | Zachować jednokrotny powrót do raportu nr 6. |
| Brak dostępu, przekroczony limit, anulowanie lub utrata sesji | Zakończyć z właściwym komunikatem i zachować poprzedni zestaw sprzętu. |

## Zasady realizacji

Aktualizować checkboxy po sprawdzeniu danego kroku. W dzienniku zapisywać datę, dowód, wynik i ograniczenia. Niewykonane próby zostawić otwarte. Oddzielić testy lokalne od odbioru na ADEO. Plan obejmuje źródła i testy. Nowa paczka, commit i publikacja są osobnymi zadaniami.

### 0. Rozpoznanie w kodzie

- [x] Potwierdzono, że [SodRequest.form](../../../neto_incident_monitor/sod_report.py) po około 2 s na stronie ADEO pokazuje Chromium i czeka na użytkownika. Limit etapu logowania wynosi 180 s.
- [x] Zlokalizowano [ustawienie auto_login](../../../neto_incident_monitor/settings_ui.py), [AutomaticLogin.step](../../../neto_incident_monitor/automatic_login.py) i koordynację w [wait_for_login](../../../neto_incident_monitor/browser_login.py).
- [x] Sprawdzono [ochronę ręcznej obsługi](../../../neto_incident_monitor/authentication.py). Informacja o ręcznym wpisaniu hasła i część sprzątania obejmują cały kontekst Chromium.
- [x] Sprawdzono [politykę okna](../../../neto_incident_monitor/browser_policy.py) i [własność sesji](../../../neto_incident_monitor/shared_session.py). Okno jest wspólne, a pobranie SOD wykonuje kolejne kroki między pracami ServiceNow.
- [x] Uwzględniono decyzje [008](../../decyzje/008-obserwacja-logowania.md), [009](../../decyzje/009-renderowanie-ukrytego-logowania.md), [026](../../decyzje/026-potwierdzenie-zapisu-poswiadczen.md) i [063](../../decyzje/063-raport-sod.md).

### 1. Potwierdzenie przebiegu przed zmianą integracji

- [x] W oddzielnym profilu testowym otworzyć ServiceNow i raport nr 6 na drugiej karcie. Nie ingerować w działający monitor. Logowanie i decyzje o zapisaniu hasła pozostawić użytkownikowi.
- [x] W przeglądarce Codex potwierdzić bieżącą strukturę wyboru konta, właściwy element klikany, odrębną akcję usunięcia konta, formularz, ramki, Shadow DOM i ewentualne okno potomne. Nie pobierać wartości pól ani treści identyfikujących konto.
- [x] Porównać obserwacje ze wspólnymi selektorami. Sprawdzić przebudowę formularza, opóźnione autouzupełnienie i przekierowania po uwierzytelnieniu. Udokumentować tylko stany i liczebności. Zrzut ekranu nie potwierdza DOM.
- [x] Odtworzyć przypadki działającego SSO oraz wyboru konta. Jeśli brakuje któregoś wariantu, zaznaczyć lukę w odbiorze. Nie wymuszać błędnego hasła ani wygaszania produkcyjnej sesji.
- [x] Zapisać wynik bazowy testów logowania, pobierania SOD i [pomiaru harmonogramu](../../../tools/check_sod_session.py).

### 2. Wspólna obsługa logowania

- [x] Najpierw zabezpieczyć testami dotychczasowe zachowanie ServiceNow. Ustalić, jakie warunki sprawdza pętla przed i po wywołaniu `AutomaticLogin.step()`.
- [x] W [browser_login.py](../../../neto_incident_monitor/browser_login.py) wydzielić tylko potrzebny obu ścieżkom pojedynczy krok obsługi ADEO. Zachować obecne API `wait_for_login()` i użyć tego samego kroku w obu miejscach. Nie wywoływać całej oczekującej pętli ServiceNow w generatorze SOD.
- [x] Korzystać z [obserwacji logowania](../../../neto_incident_monitor/login_observation.py), `login_surface`, `manual_handoff` i istniejącego mechanizmu ochrony wejścia. Nie tworzyć drugiego zestawu selektorów, liczników prób, obsługi hasła ani własnego klikacza.
- [x] Zachować zakres zaufania akcji z `AutomaticLogin`. Rozpoznanie rodziny stron ADEO nie uprawnia do kliknięcia na każdym hoście. Nie przekazywać adresu SOD jako celu ServiceNow do `origin_kind`, który klasyfikuje host celu jako ServiceNow.
- [x] Utworzyć niezależny stan istniejącego `AutomaticLogin` dla jednej próby SOD. Zachować go między krokami i przekierowaniami. Nie współdzielić flag wysłania formularza ani blokady ręcznej z kartą monitora.
- [x] Pobierać bieżący stan `runtime.options.snapshot()['auto_login']` i sygnały przerwania przed akcją. Po wyłączeniu opcji lub przejęciu formularza przez użytkownika nie wznawiać samoczynnie klikania w tej próbie.
- [x] Zachować wykrywanie potwierdzonego autouzupełnienia, kontrolę dostarczenia kliknięcia i blokadę ponownego wysłania. Aplikacja nie odczytuje hasła, nie symuluje jego wpisywania i nie kopiuje danych profilu.

### 3. Oddzielenie kart i wspólne okno

- [x] Ograniczyć rejestrację, pobranie informacji o ręcznym haśle i sprzątanie w `authentication.py` do właściwej karty oraz jej rozpoznanych okien potomnych. Zachować obsługę zamkniętego popupu. Testować obie kolejności kończenia logowania.
- [x] Zweryfikować, że istniejący mechanizm ręcznego przekazania działa także dla karty otwieranej po starcie kontekstu. Nie instalować ponownie skryptów ochronnych.
- [x] Użyć [HiddenRendering](../../../neto_incident_monitor/browser_rendering.py) i istniejącej polityki okna dla właściwej karty. Sprawdzić gotowość fizycznej akcji w tle, po minimalizacji i przy ukrytym Chromium. Zachować ograniczenia decyzji 009 i sprzątać zasoby przy zmianie strony.
- [x] Przy potrzebie interakcji pokazać właściwą kartę, korzystając ze wspólnego mechanizmu widoczności. Zastąpić sztywne odsłonięcie po 2 s decyzją wynikającą z obserwacji i stanu automatyzacji. Nie ukrywać okna w trakcie ręcznej obsługi.
- [x] Powiązać ręczne wpisanie hasła z dotychczasowym potwierdzeniem zapisu według decyzji 026. W razie potrzeby wydzielić obsługę rozpoczęcia i odbioru wyniku istniejącego monitu Tk, aby oczekiwanie nie zatrzymywało pętli sesji. Zachować działanie **Wyłącz autologowanie**.
- [x] W razie równoczesnej potrzeby logowania ServiceNow przyznać mu pierwszeństwo. Wstrzymać akcje SOD i ponownie ocenić stan po powrocie. Przy utracie całej sesji zakończyć zlecenie zgodnie z obecnym kontraktem. Nie uruchamiać dwóch konkurujących monitów.
- [x] Przy zakończeniu uwzględnić aktualne ustawienia widoczności, podgląd Chromium i działania użytkownika. Nie przywracać bezwarunkowo nieaktualnego `runtime.override` ani nie przejmować fokusu, gdy użytkownik pracuje na innej karcie.

### 4. Podłączenie do pobierania i anulowanie

- [x] Włączyć wspólny krok tylko podczas uwierzytelniania w `SodRequest.form`. Zachować `SharedSession.serve`, `advance_sod`, istniejącą kolejkę i kontrolę przerwania. Każdy krok ma oddawać sterowanie sesji bez dodatkowego oczekiwania w Tk.
- [x] Zachować limity etapu i całego zlecenia. Nie rozpoczynać odliczania od nowa przy zmianie formularza, ręcznym przekazaniu czy ponownym wejściu na raport.
- [x] Rozdzielić obsługę tożsamości ADEO od potwierdzenia gotowości SOD. Dopiero istniejąca walidacja strony raportu, pól i pustych ograniczeń pozwala użyć **Filtruj**. Nie wysyłać ponownie POST ani nie odtwarzać formularza SSO.
- [x] Zachować sprawdzenie odnośnika Excel, liczby rekordów i arkusza, podsumowanie zmian oraz zapis po zatwierdzeniu. Pozostawić dostępny import z pliku.
- [x] Sprawdzić anulowanie w kolejce, przy wyborze konta, przed wysłaniem, w oczekiwaniu na użytkownika i po przekierowaniu. Wygasić spóźnione zdarzenia i zwolnić zasoby także przy wyjątku, zamknięciu okna sprzętu, resecie i wyjściu.
- [x] Sprawdzić, że nieudana próba SOD nie zmienia statusu połączenia ServiceNow, liczników błędów filtrów, harmonogramu ani danych SQLite. Ponowne żądanie użytkownika otrzymuje świeży stan.

### 5. Komunikaty i diagnostyka

- [x] Wykorzystać stopkę okna sprzętu i istniejące zdarzenia postępu. Rozróżnić automatyczne logowanie, potrzebę ręcznego działania, powrót do raportu, anulowanie, brak dostępu i przekroczenie czasu.
- [x] Rozszerzyć [wspólną diagnostykę](../../../neto_incident_monitor/login_diagnostics.py) tylko o brakujące dozwolone wartości. Powiązać próbę ADEO z bieżącym uruchomieniem, zleceniem SOD i importem. Odróżnić kartę SOD od karty ServiceNow.
- [x] Zapisać przejścia stanów, czas i limit etapu, numer i powód próby, przyczynę przekazania użytkownikowi, wynik powrotu oraz sprzątania. Unikać wpisu przy każdym odpytaniu.
- [x] Zbadać rzeczywiście zapisane wpisy i reakcję na awarię logowania diagnostycznego. Wykluczyć wartości formularzy, dane konta, adresy SSO, treść DOM, cookies, nagłówki, klatki renderowania i surowe wyjątki.

### 6. Testy lokalne

- [x] Rozszerzyć [testy logowania](../../../tests/test_login.py), [obserwacji](../../../tests/test_login_observation.py) i [przejść](../../../tests/test_login_transitions.py) o wspólny krok. Użyć minimalnego, syntetycznego DOM zgodnego z obserwacją.
- [x] Sprawdzić jedno i wiele kont, brak konta, opóźnione autouzupełnienie, pole uzupełnione ręcznie, brak hasła, MFA, błąd, niejednoznaczny przycisk, zmianę dokumentu i niedozwolony host. Potwierdzić brak przypadkowego kliknięcia usuwania konta oraz podwójnego wysłania.
- [x] W [testach SOD](../../../tests/test_sod_report.py) sprawdzić bezpośrednie SSO, powrót przez stronę główną, nieudany powrót, wyłączony przełącznik i jego zmianę podczas operacji. Po sukcesie formularz raportu ma być wysłany dokładnie raz.
- [x] W [testach sesji](../../../tests/test_shared_session.py) sprawdzić niezależność kart, popupy, utratę sesji i przerwanie. Zweryfikować, że ręczna obsługa jednej karty nie wyzwala potwierdzenia zapisu hasła na drugiej.
- [x] W [testach sprzętu](../../../tests/test_equipment.py) sprawdzić komunikaty, anulowanie, ponowną próbę, ręczny import po błędzie i brak zapisu bez potwierdzenia.
- [x] Rozszerzyć [test diagnostyki](../../../tests/test_login_diagnostics.py) o korelację, brak syntetycznych sekretów, przejście ręczne oraz awarię zapisu.
- [x] Powtórzyć pomiar z automatycznym i ręcznym logowaniem SOD, w tym dłuższym oczekiwaniem. Porównać liczbę odczytów, p95 i maksymalne spóźnienie terminów oraz czas reakcji **Sprawdź teraz**. Dopuszczalne opóźnienie pojedynczego kroku nie oznacza oczekiwania monitora do końca logowania.
- [x] Uruchomić testy zakresowe i pełną regresję przez [tools.run_regression](../../../tools/run_regression.py). Udokumentować liczbę zaliczonych, pominiętych i nieudanych testów oraz przyczyny.

### 7. Odbiór na ADEO i zamknięcie

- [x] W oddzielnej sesji Windows potwierdzić rzeczywisty przypadek ze zgłoszenia. Przy jednym koncie i zapisanym haśle dojść do podsumowania bez ręcznego kliknięcia i bez niepotrzebnego odsłonięcia ukrytego okna. Sam dostęp przez SSO nie zalicza tej próby.
- [x] Osobno potwierdzić bezpośrednie SSO i logowanie ręczne z wyłączoną opcją. Sprawdzić przywrócenie widoczności, pozostawienie karty ServiceNow oraz brak powtórnego monitu.
- [x] Wykonać odczyt kontrolny SLA podczas logowania lub oczekiwania na użytkownika. Zweryfikować termin, zgodność liczby pozycji z raportem oraz powrót do monitoringu. Anulować podsumowanie bez zapisu i bez wysyłania alertów.
- [x] Potwierdzić, że zwykłe logowanie i odzyskiwanie sesji ServiceNow nadal działają. Próby niedostępne oznaczyć jako niezweryfikowane i opisać przyczynę.
- [x] Po wdrożeniu uaktualnić [architekturę](../../architektura.md), [kontrakt sprzętu](../../kontrakty/zarzadzanie-sprzetem.md) oraz, jeśli zmieniły się zasady, [kontrakt kolejki](../../kontrakty/kolejka-i-trwalosc.md) i [decyzje](../../decyzje/README.md).
- [x] Po odbiorze przenieść plan do katalogu zakończonych, poprawić odnośniki i wpisać wyniki do indeksu.

## Dziennik realizacji

- 18.12.2026 — rozpoznanie w kodzie i przygotowanie planu. W tej fazie nie wykonano próby rzeczywistego formularza ADEO ani testów aplikacji.
- 18.12.2026 — przed zmianą 59/59 testów. W trzech parach pomiarów po 13 odczytów INC, katalogu i SLA oraz 14 dashboardu. Maksymalne spóźnienie 16 ms bez SOD i 31 ms z SOD. W przeglądarce Codex potwierdzono ekran ADEO, jedną pozycję konta, osobne elementy nazwy i usuwania w zwykłym DOM, brak ramek. Nie obserwowano jeszcze formularza hasła w tej próbie.
- Wydzielono wspólny krok logowania i przypisano sygnał ręcznego hasła do karty głównej danej próby, również po zamknięciu jej popupu. Po wydzieleniu kroku przeszło 85 testów logowania. Testy izolacji obu kart będą powtórzone po podłączeniu SOD.
- Testy syntetyczne Chromium potwierdziły wybór jednego konta i jednokrotne wysłanie przy symulowanym potwierdzeniu autouzupełnienia. Sprawdzono wiele kont, zmianę opcji, ręczne wpisanie do pola testowego i anulowanie oczekiwania na potwierdzenie. Do symulacji podmiany formularza użyto zmiany DOM, ponieważ zastąpienie całego dokumentu przez set_content usuwało nasłuch zdarzeń testu.
- Odbiór Windows na ADEO. Pierwsza próba z ukrytym oknem dotarła przez SSO do raportu i odczytała SLA, lecz etap filtrowania skończył się limitem. Nie odtworzono tego na zwykłej ani długiej tabeli syntetycznej. Wprowadzono walidację i pojedynczą aktywację przycisku w jednym zadaniu DOM. Bez powtórki POST.
- Powtórzenie w osobnym profilu. Odczyt SLA powiódł się po 8,47 s przy terminie 4 s. Po 54,17 s porównano 58 237 pozycji zgodnych z licznikiem SOD. Zatrzymano próbę przed zapisem. Po ponownym uruchomieniu tego samego tymczasowego profilu sprawdzono oddzielnie logowanie do SOD na drugiej karcie. Zaobserwowano wybór konta, potwierdzenie autouzupełnienia i wysłanie formularza, powrót do raportu po 3,30 s i jeden przycisk Filtruj. Okno pozostało ukryte. Bez ponownego eksportu. Profil testowy zamknięto i usunięto.
- Z logu próby ADEO wynika, że aktywacja formularza zajęła 47 ms, a krok obsługi SOD obejmujący oczekiwanie na nową stronę 4563 ms. Po zmianie sesja oddaje sterowanie po powrocie do raportu i po wysłaniu formularza. Zanim nawigacja opuści stronę formularza, nie odpytuje jej o link Excel.
- Test lokalny 6 s, interwał 250 ms, syntetyczny wybór konta, opóźnienie przejścia 2,1 s. Bez raportu, z automatyką i z ręcznym przekazaniem kolejno po 23/22/23 pomiary INC, katalogu i SLA oraz 24/23/24 dashboardu. Spóźnienie p95/maksimum 16/16, 47/140, 16/16 ms. Oczekiwanie polecenia ręcznego 188, 16 i 78 ms. Przy automatycznym wyborze konta jeden pomiar mniej w stałym oknie. Nie gwarantujemy braku opóźnień.
- Potwierdzono osobno ręczne logowanie z wyłączoną opcją w świeżym profilu. Po logowaniu jedna kontrolka Filtruj, okno ponownie ukryte. Następnie dwukrotnie potwierdzono sesję przez docelową nawigację i wait_for_login dla ServiceNow. Nie wymuszano wygaśnięcia rzeczywistej sesji. Odzyskiwanie po utracie sesji i jednoczesne oczekiwanie obu kart sprawdzano lokalnie.
- Końcowy odczyt przez bezpośrednie SSO po zmianie oczekiwania na POST. Filtrowanie od 0,70 s, transfer od 4,02 s, udany odczyt SLA przy terminie 5 s odnotowany po 5,00 s. Po 46,52 s porównano 58 237 pozycji, pozostała jedna karta. Test wykonywał kod sesji i importera w tymczasowym profilu, bez zapisu zestawu ani powiadomień. Termin przypadł podczas transferu, więc nie jest to pomiar tej samej fazy co poprzednio.
- Pierwsza pełna regresja wykryła dodatkowe odpytanie sygnału zatrzymania w kroku logowania i dwa błędy testów. Przywrócono korzystanie z odczytanej opcji w pętli, zachowując kontrolę anulowania w AutomaticLogin przed akcją. Poprawiono przygotowanie testowego pola i obsługę zdarzeń Playwright między krokami generatora testowego. Ponowienie zakresowe 67/67.
- Końcowa regresja Windows w `build/adeo-final.json` objęła 79 modułów i 692 testy. Zaliczone 690, błędy 0, pominięte 2. Windows nie przyznał oknu pierwszego planu do pomiaru pasywnego fokusu i nie umożliwił utworzenia dowiązania symbolicznego w teście resetu danych. Weryfikowano źródła. Nie budowano nowej paczki.
- Zaktualizowano [kontrakt logowania](../../kontrakty/diagnostyka-logowania.md) i [decyzję 064](../../decyzje/064-logowanie-adeo-sod.md).
