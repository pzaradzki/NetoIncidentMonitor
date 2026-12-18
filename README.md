# Neto Incident Monitor

Aplikacja dla Windows do monitorowania zgłoszeń w ServiceNow. Dashboard, Incydenty zagrożone SLA, filtry użytkownika i import Ulubionych korzystają z REST w zalogowanej sesji Chromium. Osobny odczyt zakresu agentów i lokalizacji korzysta z interfejsu dashboardu. [Mapa architektury](docs/architektura.md)

## Funkcje

- Monitorowanie wielu list z niezależnymi ustawieniami.
- Powiadomienia Windows, Microsoft Teams i Google Chat.
- Oddzielne interwały odczytu dla incydentów, zgłoszeń katalogowych, Dashboardu SLA i Incydentów zagrożonych.
- Historia zgłoszeń oraz konfiguracja kolumn dla każdej listy.
- Praca w zasobniku systemowym i obsługa zapamiętanej sesji logowania.
- Sprawdzanie dostępności aktualizacji.
- [Zarządzanie sprzętem](docs/kontrakty/zarzadzanie-sprzetem.md) w osobnym oknie z pobieraniem raportu przez **Pobierz z SOD** lub importem pliku Excel, terminami leasingu, komentarzami i eksportem widoku do Excela.
- Osobny widok incydentów zagrożonych SLA. Odstęp między odczytami jest liczony od zakończenia poprzedniej próby i domyślnie wynosi 60 sekund.
- Pierwszy poprawny odczyt nowego filtra zapisuje stan początkowy bez powiadomień o istniejących zgłoszeniach.

Najnowsza stabilna paczka to [1.13.11](docs/wersje/v1.13.11.md). Historię paczek opisuje [indeks wersji](docs/wersje/README.md).

## Uruchomienie

1. Pobierz ZIP z [najnowszego wydania](https://github.com/pzaradzki/NetoIncidentMonitor/releases/latest).
2. Rozpakuj całe archiwum.
3. Uruchom `Neto Incident Monitor.exe`.
4. Dokończ logowanie w Chromium, jeśli aplikacja tego wymaga. Po zalogowaniu otworzy się główne okno.
5. Dodaj adres listy ServiceNow i wybierz **Uruchom monitoring**, jeśli monitoring nie wystartował automatycznie.

Katalog `_internal` musi pozostać obok pliku EXE. Pakiet zawiera Chromium i wymagane biblioteki; instalacja Pythona nie jest potrzebna.

**Wymagania:** Windows 10/11 (64-bit), dostęp do ServiceNow oraz uprawnienia do monitorowanych list. Powiadomienia Teams i Google Chat wymagają konfiguracji webhooka.

Ta konfiguracja aplikacji obsługuje listy z instancji `adeo.service-now.com`.

## Aktualizacja i dane

Aby zaktualizować aplikację, zamknij ją i zastąp katalog aplikacji zawartością nowego pakietu.

W wersji EXE ustawienia, historia, logi i profil przeglądarki są przechowywane w poniższym katalogu. Uruchomienie ze źródeł używa katalogu projektu `data/`.

```text
%LOCALAPPDATA%\NetoIncidentMonitor
```

Aktualizacja zachowuje dane użytkownika. Nie udostępniaj katalogu danych, ponieważ zawiera konfigurację webhooków i sesję przeglądarki.

## Kod źródłowy

Wymagany Python 3.12. Uruchom `start.bat`, aby przygotować środowisko i uruchomić aplikację.

Konfigurację odczytów REST i sposób uruchomienia źródeł opisuje [dokument ServiceNow API](docs/servicenow-api-sesja-przegladarki.md). Pozostałe materiały znajdziesz w [indeksie dokumentacji projektu](docs/README.md).

## Weryfikacja źródeł

W istniejącym środowisku uruchom:

```powershell
.venv\Scripts\python.exe -B -m tools.run_regression --output build/regression.json
```

Runner używa osobnego procesu i tymczasowych danych dla każdego modułu. Moduły z próbami natywnego fokusu, w tym `tests.test_shared_session`, działają pojedynczo także przy wyborze konkretnej metody. Uruchamiaj je w interaktywnej sesji Windows z zainstalowanym Chromium Playwright. Pozostałe moduły działają w najwyżej trzech procesach (`--jobs 1` wyłącza równoległość). Błędy callbacków Tk powodują niezaliczenie modułu. Wynik JSON ogranicza się do liczników, identyfikatorów testów, klas błędów callbacków i przyczyn pominięć. Domyślny limit modułu to 180 s (`--timeout`).

`.venv\Scripts\python.exe -B -m tools.preview_ui` tworzy podgląd z danych syntetycznych w `build/ui-preview.png`, bez użycia danych i sesji monitora. Test regresyjny narzędzia sprawdza przepływ z atrapą przechwytywania obrazu, nie stanowi odbioru wizualnego zrzutu.

Naprawy audytu wchodzące do 1.9.1 i granice weryfikacji opisuje [AUDIT.md](docs/archiwum/AUDIT.md). Testy lokalne i offline nie zastępują nowego odbioru rzeczywistego ServiceNow.
