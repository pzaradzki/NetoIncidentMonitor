# Zarządzanie sprzętem

Zasady działania w bieżących źródłach Neto Incident Monitor. Numer i stan dostępnych paczek opisuje [indeks wersji](../wersje/README.md).

## Rozmiar okna

Aplikacja zapamiętuje szerokość, wysokość i maksymalizację okna sprzętu niezależnie od okna monitora. Przy kolejnym otwarciu przywraca ostatni rozmiar i centruje okno. Ustawienie działa także po restarcie aplikacji. Minimalizacja nie nadpisuje zapisanego rozmiaru. Po zmianie rozdzielczości wymiary są ograniczane do rozmiaru ekranu z zachowaniem minimum 875 × 650 pikseli.

## Pasek narzędzi i tabela

Po lewej wybierasz lokalizację, typy sprzętu i **Wykluczenia**. Miętowy kolor oznacza aktywny typ, a liczba przy wykluczeniach pokazuje liczbę wybranych kategorii. Pole wyszukiwania zajmuje wolne miejsce przed przyciskami **Kolumny**, **Eksportuj widok**, **Pobierz z SOD** i **Importuj Excel**.

Kolor etykiety statusu odpowiada kafelkowi. Rekordy **Released** zachowują własny napis w kolorze **Installed**. Ikony kategorii i etykiety są elementami widoku. Kopiowanie, sortowanie, wyszukiwanie i eksport korzystają z tych samych wartości co wcześniej. Po lewej stronie stopki widać nazwę kafelka i liczbę rekordów lub wynik filtrowania, po prawej komunikat o stanie operacji.

Tabela, rozwijana lista lokalizacji i menu tabeli mają zaokrąglone narożniki. Bursztynowe podświetlenie wskazuje wybraną lokalizację lub aktywną pozycję menu. Gwiazdka po prawej stronie lokalizacji służy do przypinania. Kliknięcie komórki prawym przyciskiem otwiera menu **Kopiuj** z ikoną dwóch kartek.

## Pobieranie raportu z SOD

### Pobranie w aplikacji

1. Po połączeniu z ServiceNow wybierz **Pobierz z SOD**. Monitoring może być zatrzymany. Aplikacja otworzy drugą kartę w tej samej sesji Chromium. Po przekierowaniu na stronę główną SOD aplikacja ponownie otworzy raport nr 6 jeden raz.
2. Poczekaj na podsumowanie lub wybierz **Anuluj**. Raport obejmuje wszystkie lokalizacje, niezależnie od filtrów widoku. Aplikacja wysyła formularz bez ograniczeń i pobiera Excel z wyniku. Sprawdza kolumny, unikalność ID oraz zgodność liczby rekordów z dodatnim licznikiem SOD. Pusty, niepełny lub błędny raport pozostawia dotychczasowe dane.
3. Porównaj liczbę dodanych, usuniętych i zaktualizowanych rekordów. **Zatwierdź import** zastępuje cały zestaw. Anulowanie pozostawia poprzedni zapis. Po zmianie rewizji aplikacja ponownie wyświetli przeliczone podsumowanie.

**Logowanie do ADEO** zależy od wspólnej opcji **Ustawienia → Przeglądarka i logowanie → Automatyczne logowanie**. Jeśli sesja działa, SOD otworzy się bez dodatkowych czynności. Przy włączonej opcji aplikacja może wybrać jedno zapamiętane konto i zatwierdzić hasło uzupełnione przez Chromium. Samo zapamiętanie konta nie wystarcza.

Jeśli pojawi się kilka kont, zabraknie hasła, ADEO poprosi o dodatkowe potwierdzenie lub opcja jest wyłączona, dokończ logowanie w Chromium. Po przejęciu formularza przez użytkownika aplikacja czeka na zakończenie logowania. Stopka wskazuje aktualny krok. Możesz anulować pobranie. [Zasady logowania](../decyzje/064-logowanie-adeo-sod.md)

Jednocześnie można prowadzić jeden import. Arkusz pozostaje w pamięci, z limitem 32 MiB. Druga karta zamyka się po transferze lub przerwaniu operacji. Odczyty monitoringu mogą się opóźnić, szczególnie przy otwieraniu strony. [Obsługa raportu](../../neto_incident_monitor/sod_report.py) · [Wspólna sesja](../decyzje/063-raport-sod.md)

### Ręczny import pliku

Przycisk **Importuj Excel** wyświetla na środku ekranu przypomnienie o pobraniu raportu. **Instrukcja** otwiera cztery kroki w aplikacji. Skrót **F1** w bezczynnym oknie sprzętu przywołuje okno z instrukcją również po wyłączeniu przypomnienia.

1. Otwórz [raport urządzeń w SOD](https://sod.leroymerlin.pl/PlusWorkflow/CreateSavedReport.do?reportId=6).
2. Pozostaw pola **Ograniczenia** puste i kliknij **Filtruj**.
3. Gdy pojawi się lista urządzeń, przewiń stronę na dół. Kliknij **Excel** między **CSV** a **PDF**.
4. W aplikacji kliknij **Importuj** i wskaż pobrany plik `.xlsx`. Sprawdź podsumowanie przed zatwierdzeniem zastąpienia całego zestawu.

W krokach 2 i 3 aplikacja nakłada pomarańczowe ramki na zrzuty [formularza](../../assets/sod-filter.png) i [paska eksportu](../../assets/sod-excel.png). Po wymianie zrzutów sprawdź współrzędne w `SCREENSHOTS` w pliku `equipment_import_guide.py`.

**Importuj** zapamiętuje wybór **Nie pokazuj ponownie** przed otwarciem okna wyboru pliku. Zamknięcie przypomnienia krzyżykiem lub klawiszem Esc anuluje operację bez zapisu. Aby przywrócić przypomnienie, użyj **F1**, odznacz opcję i kliknij **Importuj**. Możesz anulować sam wybór pliku.

Preferencja działa także przed pierwszym importem. Lokalny wątek sprzętu obsługuje pusty plik znacznika `equipment.sqlite3.skip-sod-guide` obok bazy. Pełny reset usuwa znacznik. Link w instrukcji otwiera raport w domyślnej przeglądarce. Wyłączenie przypomnienia nie wpływa na przycisk **Pobierz z SOD**. [Instrukcja](../../neto_incident_monitor/equipment_import_guide.py) · [Okno sprzętu](../../neto_incident_monitor/equipment_ui.py)

## Zakres liczników

Każdy kafelek ma w prawym dolnym rogu [kolorową ikonę](../../neto_incident_monitor/equipment_tile_art.py). Pomarańczowa ramka wskazuje aktualny wybór. Zera na pozostałych kafelkach są przygaszone, a dodatni licznik zaległych zmian statusu jest czerwony. Ikona „i” w prawym górnym rogu pokazuje zasady zliczania.

Każdy kafelek pokazuje liczbę rekordów w swojej grupie dla wybranego zakresu lokalizacji. Jeden rekord odpowiada jednemu identyfikatorowi SOD. Opcja **Puste** obejmuje rekordy bez przypisanej lokalizacji.

Opcja **Wszystkie** znajduje się bezpośrednio pod ulubionymi, a gdy ich brak, otwiera listę. Nie ma gwiazdki. Obejmuje wszystkie lokalizacje, w tym **Puste**. Nadal obowiązują przełączniki typu sprzętu, wykluczenia kategorii i filtry tabeli. Eksport obejmuje wynik widoku. Aplikacja zapamiętuje wybór **Wszystkie** między sesjami. Lokalizacja o takiej samej nazwie w SOD ma etykietę **Wszystkie (lokalizacja)**.

- Gwiazdka przy pozycji przypina ją lub odpina. Przypięte lokalizacje pojawiają się u góry alfabetycznie. Kliknięcie nazwy wybiera lokalizację, a kliknięcie gwiazdki zmienia przypięcie. Kliknięcie poza listą, przesunięcie okna lub zmiana jego rozmiaru zamyka listę. Pozycja przewijania zostaje zachowana przy przypinaniu, odpinaniu i kolejnym rozwinięciu w tym samym oknie. Moduł zapamiętuje przypięcia w SQLite, także przy imporcie, w którym chwilowo brakuje lokalizacji. [Przypięcia lokalizacji](../decyzje/057-przypiete-lokalizacje-sprzetu.md)
- **Telefony** obejmują rekordy `Smartphone` z poprawnym IMEI w co najmniej jednym z trzech pól SN. **Urządzenia** obejmują wszystkie pozostałe rekordy, w tym pozycje `Smartphone` bez poprawnego IMEI. Wyłączenie obu przełączników zeruje liczniki kafelków wczytanego zestawu. [Reguła podziału](../decyzje/062-skanery-w-filtrze-urzadzenia.md)
- **Wykluczone kategorie** odejmują wskazane wartości z pola `kat_sprzetu_sl` we wszystkich lokalizacjach. **Brak kategorii** wyklucza rekordy z pustym polem. Po lewej wybierasz dostępne kategorie, a po prawej odznaczasz wykluczone. Wyszukiwanie zawęża tylko lewą listę. Przy pierwszym utworzeniu listy wykluczeń aplikacja zaznacza **Switch** i **Access Point**. **Przywróć domyślne** wybiera te dwie kategorie. **Zastosuj** zapisuje prawą listę, również pustą. **Anuluj** odrzuca zmiany. [Wykluczenia kategorii](../decyzje/056-wykluczone-kategorie-sprzetu.md)
- Kliknięcie kafelka przekazuje jego grupę do tabeli. Filtry kolumn zawężają wyłącznie zawartość tabeli. Sortowanie ustala kolejność, a paginacja dzieli wynik na strony po 100 pozycji. Komunikat **Po filtrach** porównuje wynik filtrów kolumn z licznikiem wybranego kafelka. [Widok i tabela](../../neto_incident_monitor/equipment_ui.py#L892) · [Filtry kolumn](../../neto_incident_monitor/equipment_table.py)

Kreska **—** oznacza brak wczytanego zestawu. Zero to liczebność pustej grupy, również po wczytaniu poprawnego arkusza zawierającego wyłącznie nagłówki. Stopka **Wczytano … rekordów** podaje rozmiar całego zapisanego zestawu. [Wyświetlanie licznika](../../neto_incident_monitor/equipment_ui.py#L196) · [Odtworzenie zestawu](../../neto_incident_monitor/equipment_ui.py#L831)

## Kafelki

Najechanie na ikonę **i** w prawym górnym rogu kafelka pokazuje jego regułę zliczania i zakres filtrów wspólnych dla liczników. Podpowiedzi trzech kafelków zmiany statusu używają przykładu leasingu kończącego się 20 czerwca.

| Rząd | Kafelek | Reguła zliczania |
| --- | --- | --- |
| 1 | **Installed** | `asset_status` ma wartość `Installed` lub `Released`. W tabeli widać źródłowy status. |
| 1 | **Long-term extension** | `asset_status = Long-term extension`. |
| 1 | **To order** | `asset_status = To order`. |
| 1 | **Ordered** | `asset_status = Ordered`. |
| 1 | **Exchange & return** | `asset_status = Exchange & return`. |
| 1 | **Return** | `asset_status = Return`. |
| 1 | **No device on site** | `asset_status = No device on site`. |
| 2 | **Wszystkie urządzenia** | Obejmuje wszystkie rekordy wybranej lokalizacji po zastosowaniu przełączników typu sprzętu i wykluczeń kategorii. |
| 2 | **Statusy do zmiany** | Status to `Installed` lub `Released`. Termin zmiany mieści się od dziś do ostatniego dnia bieżącego miesiąca włącznie. |
| 2 | **Statusy do zmiany (Long-term)** | Status to `Long-term extension`. Termin wyznaczony z daty przedłużonego leasingu mieści się od dziś do ostatniego dnia bieżącego miesiąca włącznie. |
| 2 | **Zaległe statusy do zmiany** | Status to `Installed`, `Released` lub `Long-term extension`. Termin zmiany jest wcześniejszy niż dziś. |
| 2 | **Urządzenia bez daty końca leasingu** | Reguła doboru daty dla statusu nie daje poprawnej daty końca leasingu. Dotyczy wszystkich statusów. |

Pierwszy rząd porównuje wartości statusu dokładnie i działa również dla rekordów bez daty leasingu. Ten sam rekord może wystąpić na kafelku statusowym, na kafelku związanym z leasingiem i w **Wszystkich urządzeniach**. Import zachowuje także niepusty status spoza listy. Taki rekord widać we **Wszystkich urządzeniach** oraz na kafelku **Urządzenia bez daty końca leasingu**, jeśli brak mu poprawnej daty K. [Definicje kafelków](../../neto_incident_monitor/equipment_ui.py) · [Podział na grupy](../../neto_incident_monitor/equipment_data.py)

## Dobór daty i termin zmiany

| Status | Data używana przez liczniki leasingu |
| --- | --- |
| `Installed`, `Released` | Wcześniejsza z poprawnych dat K (`koniec_leasingu`) i M (`data_zakonczenia_podstawowego_okresu_leasingu`). Jeśli poprawna jest jedna, używana jest właśnie ona. |
| `Long-term extension` | N (`data_zakonczenia_przedluzonego_okresu_leasingu`). Przy braku poprawnej N pozycja trafia na kafelek bez daty, także gdy K albo M ma wartość. |
| Pozostałe statusy | K (`koniec_leasingu`). |

Import traktuje pustą, niepoprawną, pochodzącą z 1899 roku lub zgłoszoną przez Excel jako błąd datę jako brak wartości. Tabela domyślnie pokazuje osobno źródłowe daty K, M i N. Jeśli reguła dla statusu znajduje poprawną datę w innym polu, może wyznaczyć termin mimo pustej komórki widocznej w tabeli. [Dobór daty i termin](../../neto_incident_monitor/equipment_data.py#L58) · [Odczyt daty z Excela](../../neto_incident_monitor/equipment_data.py#L152)

Termin zmiany to ostatni dzień miesiąca poprzedzającego kwartał, w którym wypada używana data końca leasingu. Dla końca leasingu 20 czerwca 2027 termin to 31 marca 2027. Od 1 do 31 marca rekord pojawia się na jednym z dwóch kafelków bieżących zmian, zależnie od statusu. Od 1 kwietnia trafia na wspólny kafelek **Zaległe statusy do zmiany**. Analogicznie dla leasingu kończącego się w I kwartale miesiącem zmiany jest grudzień poprzedniego roku. Widok używa lokalnej daty systemowej i sprawdza zmianę dnia co minutę. [Kwalifikacja terminów](../../neto_incident_monitor/equipment_data.py) · [Sprawdzanie daty](../../neto_incident_monitor/equipment_ui.py)

## Kolumny tabeli

Po wczytaniu zestawu przycisk **Kolumny** otwiera listę 22 pól. Obejmuje wszystkie 19 kolumn udokumentowanego eksportu SOD, komentarz i dwie daty obliczane przez moduł. Domyślnie widoczne są **Lokalizacja**, **Status**, **Kategoria szczegółowa**, **Kategoria sprzętu**, **Numer seryjny (SOD)**, **Koniec leasingu**, **Pierwotna data**, **Przedłużona data** i **Komentarz**. [Nagłówki eksportu SOD](../analizy/eksport-sprzetu.md#struktura-pliku)

Opcjonalnie można włączyć **ID SOD**, **Numer seryjny (SL)**, **Numer seryjny skanowany**, **Datę leasingu do zliczeń**, **Termin zmiany statusu**, **Lp.**, **Asset ID**, **Początek leasingu**, **Login pracownika**, **LDAP pracownika**, **Lokalizację szczegółową**, **Numer zamówienia** i **Właściciela sprzętu**. **Zastosuj** zapisuje wybrany układ w SQLite. [Definicje kolumn](../../neto_incident_monitor/equipment_table.py) · [Ustawienia kolumn](../decyzje/058-kolumny-tabeli-sprzetu.md)

Przeciągnięcie widocznego nagłówka zmienia kolejność kolumn. Znacznik pokazuje miejsce upuszczenia, a **Escape** anuluje ruch. Krótkie kliknięcie otwiera menu kolumny. Kolejność i widoczność są wspólne dla wszystkich lokalizacji i kafelków oraz odtwarzane po ponownym otwarciu okna. **Przywróć domyślne** i **Zastosuj** przywracają domyślną kolejność i zestaw widocznych kolumn. [Kolejność kolumn](../decyzje/059-kolejnosc-kolumn-sprzetu.md)

Kliknięcie obrysowuje pojedynczą komórkę. **Ctrl+C** kopiuje jej wartość, a prawy przycisk otwiera menu **Kopiuj** dla komórki pod kursorem. Pusta komórka nie zmienia schowka. Kopiowane daty zachowują format tabeli, a komentarze pełną treść i podziały na wiersze. Zaznaczenie pozostaje przy tym samym rekordzie i kolumnie, dopóki są na bieżącej stronie tabeli. [Obsługa tabeli](../../neto_incident_monitor/equipment_ui.py)

Pole **Szukaj w tabeli** filtruje podczas wpisywania. Zapytanie wpisane przed importem jest stosowane po wczytaniu danych. W wąskim oknie pole i przyciski akcji przechodzą do drugiego wiersza paska. Wyszukiwanie dopasowuje fragment tekstu bez rozróżniania wielkości liter w aktualnie widocznych kolumnach. Uwzględnia format dat i tekst komentarzy z tabeli. Łączy się z filtrami kolumn przed sortowaniem i paginacją. Liczniki kafelków wciąż odpowiadają pełnym grupom, a stopka **Po filtrach** pokazuje liczebność wyniku tabeli. Wyczyszczenie pola lub naciśnięcie w nim **Escape** pozostawia pozostałe filtry i sortowanie. Diagnostyka zapisuje czas i liczebności bez treści wyszukiwania. [Filtrowanie tabeli](../../neto_incident_monitor/equipment_table.py)

Jeśli zestaw został wczytany przed rozszerzeniem importu, osiem dodatkowych pól uzyska wartości po ponownym imporcie pliku zawierającego te kolumny. Poprawny import akceptuje pliki bez dodatkowych nagłówków. Podsumowanie pierwszego importu po migracji porównuje pola dostępne w poprzednim zestawie. Kolejne importy uwzględniają także dodatkowe pola, z wyjątkiem **Lp.**, która identyfikuje kolejność w eksporcie. [Odczyt eksportu](../../neto_incident_monitor/equipment_data.py) · [Porównanie i zapis](../../neto_incident_monitor/equipment_store.py)

## Eksport widoku

**Eksportuj widok** otwiera okno systemowe wyboru folderu i nazwy pliku Excel. Arkusz obejmuje wszystkie strony bieżącej tabeli, z zachowaniem wyszukiwania, filtrów i sortowania. Pusty widok daje arkusz zawierający nagłówki.

Skoroszyt ma jeden arkusz **-**, oryginalną kolejność 19 kolumn SOD, szerokości kolumn i formaty nagłówka oraz dat. Zachowuje dostępne wartości **Lp.**, a teksty takie jak identyfikatory lub numery seryjne z zerami wiodącymi trafiają do komórek tekstowych. Eksport korzysta z ostatniej migawki wczytanej przez moduł. Starszy zestaw uzyska wartości dodatkowych pól po ponownym imporcie pliku zawierającego te kolumny. [Decyzja 060](../decyzje/060-eksport-widoku-sprzetu.md)

## Import i zapamiętywanie

Import z pliku `.xlsx` porównuje pełne zestawy po identyfikatorze SOD. **Zatwierdź import** zastępuje cały zapisany zestaw i odświeża widok. Poprawny plik z samymi nagłówkami zapisuje pusty zestaw. Moduł po ponownym otwarciu ładuje SQLite, w tym zapamiętaną lokalizację, komentarze po ID SOD i wykluczenia kategorii. Przełączniki **Urządzenia** i **Telefony** są początkowo włączone przy otwieraniu okna. [Trwały import](../decyzje/054-trwaly-zapis-sprzetu.md) · [Lokalizacja i komentarze](../decyzje/055-komentarze-i-lokalizacja-sprzetu.md) · [Wykluczenia](../decyzje/056-wykluczone-kategorie-sprzetu.md)
