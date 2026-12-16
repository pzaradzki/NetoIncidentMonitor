# Analiza eksportu dla modułu Zarządzanie sprzętem

Analiza z 27 listopada 2026 obejmuje lokalną próbkę `raporty-sprzetu/eksport.xlsx`. Wyniki odnoszą się do jednego eksportu. Dokument zawiera liczebności, nazwy pól i kategorie, które pomagają zaprojektować import. Plik źródłowy jest przechowywany w katalogu ignorowanym przez Git.

## Struktura pliku

Skoroszyt zawiera jeden widoczny arkusz `-`. Zakres `A1:S58024` obejmuje wiersz nagłówków i **58 023 wiersze danych**. Sprawdzono wszystkie wiersze. Kolumna `Lp.` to kolejna numeracja od 1 do 58 023. W danych nie ma pustych wierszy, dokładnych duplikatów po pominięciu `Lp.`, komórek z formułami ani błędów zapisanych przez Excel. W arkuszu nie ma ukrytych wierszy ani zakresu automatycznego filtrowania. Skoroszyt ma około 6,6 MB, a XML arkusza po rozpakowaniu około 60,4 MB.

| Kolumna | Pole | Wypełnione | Puste | Różne wartości |
| --- | --- | ---: | ---: | ---: |
| A | `Lp.` | 58 023 | 0 | 58 023 |
| B | `lokalizacja_fiz` | 58 010 | 13 | 106 |
| C | `id_urządzenia_sod` | 58 023 | 0 | 58 023 |
| D | `asset_id_sl` | 57 902 | 121 | 57 869 |
| E | `asset_status` | 58 023 | 0 | 8 |
| F | `kat_sprzetu_sl` | 58 023 | 0 | 47 |
| G | `kat_szczeg_sl` | 58 000 | 23 | 606 |
| H | `nr_seryjny_sl` | 53 063 | 4 960 | 53 030 |
| I | `nr_seryjny_sod` | 53 025 | 4 998 | 52 999 |
| J | `nr_seryjny_skanowany` | 53 050 | 4 973 | 53 013 |
| K | `koniec_leasingu` | 49 695 | 8 328 | 33 |
| L | `poczatek_leasingu` | 49 695 | 8 328 | 39 |
| M | `data_zakonczenia_podstawowego_okresu_leasingu` | 41 011 | 17 012 | 46 |
| N | `data_zakonczenia_przedluzonego_okresu_leasingu` | 17 545 | 40 478 | 33 |
| O | `pracownik_login` | 14 391 | 43 632 | 11 852 |
| P | `pracownik_ldap` | 14 391 | 43 632 | 11 834 |
| Q | `lokalizacja_szczegolowa` | 18 685 | 39 338 | 2 816 |
| R | `nr_zamowienia` | 58 023 | 0 | 5 497 |
| S | `wlasciciel_sprzetu` | 58 023 | 0 | 3 |

Liczebności w tabeli dotyczą wartości po usunięciu białych znaków z brzegów. Wartości tekstowe `brak` i `-` są tu liczone jako wypełnione. W testach dopasowania identyfikatorów i numerów seryjnych traktowano je jako znaczniki braku. Porównania tekstu zachowują wielkość liter, chyba że wskazano inaczej.

## Tożsamość rekordu i dane do wyszukania

- `id_urządzenia_sod` jest kompletny i unikalny w tej próbce. Może służyć jako klucz wczytanej migawki. Trwałość identyfikatora przy zmianie sprzętu lub między eksportami wymaga potwierdzenia. `Lp.` pozwala odszukać wiersz źródłowy.
- `asset_id_sl` występuje podwójnie dla 33 wartości, łącznie w 66 wierszach. W każdej parze identyfikatory SOD są różne. W 11 parach różni się lokalizacja fizyczna, a w 6 status. Wszystkie 121 pustych wartości SL ma status `Installed`. Import powinien zachować te wiersze i umożliwić wyszukanie wielu pozycji pod tym samym numerem SL. [Zakres źródłowy `B2:E58024`]
- `nr_zamowienia` opisuje relację wielu pozycji do jednego numeru. W 941 przypadkach ten sam numer występuje w więcej niż jednej lokalizacji fizycznej. W 35 wierszach wpisano tekstowy znacznik `brak` albo `-`. Dotyczy to m.in. 29 wierszy ze statusem `Ordered`. [Zakresy źródłowe `B2:B58024`, `E2:E58024`, `R2:R58024`]
- Dwa pola pracownika są wypełnione razem w 14 391 wierszach. Cztery wartości logowania odpowiadają więcej niż jednej wartości LDAP. Zestawienia per osoba wymagają ustalenia właściwego identyfikatora. Liczniki sprzętu można oprzeć na innych polach. [Zakres źródłowy `O2:P58024`]

### Numery seryjne

Kolumny `H:J` przedstawiają trzy zapisane numery seryjne. Po pominięciu znaczników braku oraz różnic ograniczonych do wielkości liter w **645 wierszach** występują co najmniej dwa różne numery. W 52 169 wierszach wszystkie trzy pola są wypełnione i zgodne po takim porównaniu. W 4 726 wierszach wszystkie trzy pola są puste albo zawierają znacznik braku. Powtórzenia występują w każdej z trzech kolumn.

| Porównanie | Zgodne po usunięciu zewnętrznych spacji | Różni się tylko wielkość liter | Różna treść | Brak przynajmniej jednego numeru |
| --- | ---: | ---: | ---: | ---: |
| SL ↔ SOD | 52 497 | 3 | 320 | 5 203 |
| SL ↔ skan | 52 198 | 3 | 611 | 5 211 |
| SOD ↔ skan | 52 656 | 0 | 359 | 5 008 |

W **16 wierszach** wszystkie trzy numery są zapisane liczbowo i mają przypisany format daty. W każdym z tych wierszy trzy surowe wartości są zgodne. We wszystkich 48 komórkach liczba wykracza poza zakres dat Excela. Odczyt automatycznie interpretujący format komórki może zwrócić błąd zamiast numeru. Import powinien odczytywać `H:J` jako identyfikatory tekstowe na podstawie wartości zapisanej w komórce. Dotyczy to także zachowania zer wiodących w numerach zapisanych jako tekst. [Zakres źródłowy `H2:J58024`]

## Statusy i wymiary dashboardu

| `asset_status` | Wiersze |
| --- | ---: |
| `Installed` | 37 857 |
| `Long-term extension` | 13 262 |
| `To order` | 5 639 |
| `Return` | 572 |
| `Exchange & return` | 424 |
| `Ordered` | 229 |
| `No device on site` | 37 |
| `Released` | 3 |
| **Razem** | **58 023** |

Najprostszy wiarygodny licznik pokazuje liczbę pozycji według źródłowego statusu. Szersze grupy typu „w użyciu”, „do zamówienia” i „do zwrotu” wymagają potwierdzenia reguł. W 5 561 pozycjach `To order` jest przynajmniej jeden numer seryjny, więc obecność numeru może współwystępować z tym statusem. W 4 188 pozycjach `Installed` brakuje użytecznego numeru we wszystkich trzech polach. [Zakres źródłowy `E2:J58024`]

W pierwszym widoku można filtrować po `lokalizacja_fiz`, `asset_status`, kategorii sprzętu i właścicielu. W danych jest 637 par kategorii głównej i szczegółowej. 25 wartości kategorii szczegółowej występuje pod więcej niż jedną kategorią główną. Podobnie 646 wartości lokalizacji szczegółowej występuje w więcej niż jednej lokalizacji fizycznej. Filtry zależne powinny korzystać z par **kategoria główna + szczegółowa** oraz **lokalizacja fizyczna + szczegółowa**. Pole lokalizacji szczegółowej zawiera 477 wpisów `-`. [Zakresy źródłowe `B2:B58024`, `F2:G58024`, `Q2:S58024`]

## Terminy leasingu

| Pola dat obecne w wierszu | Wiersze |
| --- | ---: |
| Początek i koniec leasingu, koniec okresu podstawowego i przedłużonego | 17 545 |
| Początek i koniec leasingu oraz koniec okresu podstawowego | 23 466 |
| Początek i koniec leasingu | 8 684 |
| Wszystkie cztery pola puste | 8 328 |

- W wierszach z obiema datami `koniec_leasingu` i końcem okresu podstawowego wartości są równe w 25 689 przypadkach, a `koniec_leasingu` jest późniejszy w 15 322 przypadkach.
- Przy wypełnionym końcu okresu przedłużonego `koniec_leasingu` jest wcześniejszy od przedłużonego w 13 343 przypadkach, równy w 3 152 i późniejszy w 1 050. Jeden wiersz ma koniec okresu przedłużonego wcześniejszy od końca podstawowego.
- W 16 wierszach `poczatek_leasingu` i `koniec_leasingu` mają tę samą datę z grudnia 1899 roku. Wszystkie 32 źródłowe wartości liczbowe są ujemne. Zbiory wierszy z tym problemem i z mylącym formatem numerów seryjnych są rozłączne. W module takie daty traktujemy jak brak wartości.

Wybór pola istotnie zmienia wynik. Przy porównaniu z 27 listopada 2026 jedna kolumna daje 475 dat wcześniejszych od tej daty (`K`, z pominięciem roku 1899), druga 15 316 (`M`), a trzecia 1 049 (`N`). Są to porównania techniczne, które pokazują skalę różnicy między polami. Klasyfikacja opóźnień wymaga reguły biznesowej i zakresu statusów. [Zakres źródłowy `K2:N58024`]

Użytkownik potwierdził, że dla `Long-term extension` termin wyznacza `data_zakonczenia_przedluzonego_okresu_leasingu` (N). Pole jest uzupełnione w 13 221 z 13 262 pozycji z tym statusem. Pozostałe 41 pozycji jeszcze nie jest do zmiany statusu. [Plan pierwszego widoku](../plany/zakonczone/zarzadzanie-sprzetem-pierwszy-widok.md#kalendarz-zmiany-statusów)

Dla `Installed` i `Released` termin wyznacza K, chyba że poprawna M jest wcześniejsza albo K jest pusta. Pozycja z dwiema pustymi datami pozostaje poza oboma licznikami terminowymi. Wśród pozycji `Installed` 558 ma wcześniejsze M, 22 151 ma daty równe, 6 843 ma tylko K, a 8 305 ma obie daty puste. Wszystkie trzy pozycje `Released` mają obie daty puste. Eksport nie zawiera pozycji z tymi statusami, w których K jest wcześniejsze od wypełnionego M lub wypełniono tylko M.

## Konsekwencje dla pierwszej wersji modułu

1. **Import migawki.** Rozpoznać nagłówki, odczytać identyfikatory jako tekst, rozpoznać daty w dedykowanych kolumnach i podać liczbę wierszy odczytanych oraz wymagających uwagi. Po poprawnym imporcie opublikować całą nową migawkę. Eksport źródłowy służy do odczytu.
2. **Dashboard i tabela.** Zacząć od grupowania według oryginalnych statusów, kategorii i lokalizacji. Kliknięcie liczby ma otwierać odpowiadający jej zestaw wierszy. Wyszukiwarka może używać ID SOD, ID SL, każdego z trzech numerów seryjnych i numeru zamówienia. Widok różnic w numerach seryjnych może pokazywać oba źródła obok siebie.
3. **Terminy leasingu.** Dla `Long-term extension` wyznaczać terminy z N, a dla `Installed` i `Released` z K z uwzględnieniem wcześniejszej M oraz użyciem poprawnej M przy pustym K. Daty z 1899 roku obliczenia traktują jak puste. Pozycje bez daty wynikającej z reguły pozostają poza licznikami terminowymi.
4. **Oddzielenie od monitoringu.** Wczytywać plik i liczyć zestawienia we własnym zadaniu w tle, paginować wyniki w tabeli i przekazywać do Tk gotową migawkę. Sprawdzić czas importu i odświeżanie monitoringu przy pliku o skali co najmniej tej próbki. [Architektura aplikacji](../architektura.md)

## Pytania biznesowe do potwierdzenia

1. Które statusy oznaczają bieżący stan urządzenia, które czynność do wykonania, a które jej zakończenie? Szczególnie `To order`, `Return`, `Exchange & return`, `Released` i `No device on site`.
2. Czy `id_urządzenia_sod` identyfikuje fizyczny egzemplarz w kolejnych eksportach, czy po wymianie może wskazać inne urządzenie? Jaką rolę w identyfikacji i porównywaniu migawek ma `asset_id_sl`?

## Zakres pomiaru

Profil wykonano z odczytu zapisanych wartości w XML skoroszytu, z interpretacją formatów dat w kolumnach leasingu. Liczebności wierszy porównano z zakresem arkusza i numeracją `Lp.`. Kontrole numerów seryjnych wykorzystały ich surową reprezentację. Sprawdzono tylko jeden eksport, więc dokument nie rozstrzyga powtarzalności schematu i kluczy w kolejnych plikach.
