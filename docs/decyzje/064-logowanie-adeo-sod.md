# 064 — Wspólny krok logowania ADEO dla ServiceNow i SOD

**Status** — przyjęta 18 grudnia 2026 r. Uzupełnia [063](063-raport-sod.md) i [026](026-potwierdzenie-zapisu-poswiadczen.md). Dotyczy źródeł po lokalnej kompilacji 1.13.10.

## Decyzja

Obie karty korzystają z jednego ustawienia automatycznego logowania, z [login_step](../../neto_incident_monitor/browser_login.py) i z [AutomaticLogin](../../neto_incident_monitor/automatic_login.py). Każda próba ma własny stan dostarczenia kliknięcia i ręcznej obsługi. Wspólna jest polityka okna Chromium.

## Powód

Pętla ServiceNow czeka na potwierdzenie sesji tej usługi. Użycie całej pętli na karcie SOD wstrzymałoby wybór odczytów i zastosowało niewłaściwe kryterium powodzenia. Przypisanie ręcznego hasła do całego kontekstu groziło też pokazaniem monitu na niewłaściwej karcie.

## Realizacja

- [Ochrona formularza](../../neto_incident_monitor/authentication.py) przypisuje sygnał ręcznego wpisania hasła do karty i jej okien potomnych. Sygnał pozostaje dostępny po zamknięciu okna potomnego. Aplikacja nie pobiera wartości hasła.
- [BrowserRuntime](../../neto_incident_monitor/browser_policy.py) kieruje widoczność i wsparcie renderowania na kartę wymagającą uwierzytelnienia zgodnie z [009](009-renderowanie-ukrytego-logowania.md). Karta monitora pozostaje dostępna.
- [SodRequest](../../neto_incident_monitor/sod_report.py) oddaje sterowanie między krokami. Gdy potrzebne jest potwierdzenie zapisu hasła, [SharedSession](../../neto_incident_monitor/shared_session.py) używa tego samego monitu Tk co przy logowaniu do ServiceNow. Utrata sesji monitora zamyka oczekujące pobranie przed odzyskiwaniem połączenia.
- SOD potwierdza gotowość na podstawie formularza raportu. Sprawdzenie schematu i aktywacja przycisku Filtruj odbywają się w jednym zadaniu DOM. Pozwala to uniknąć oczekiwania na fizyczne kliknięcie w ukrytym oknie. Przed sprawdzeniem odnośnika Excel sesja czeka na zmianę adresu, obsługując w międzyczasie odczyty. Wysłanie raportu nie jest ponawiane.

## Ograniczenia

Po przekazaniu karty SOD użytkownikowi automatyzacja nie wznawia się w tej próbie. Wspólny wątek może nadal powodować opóźnienia podczas operacji synchronicznych. Powtarzalny pomiar lokalny udostępnia [narzędzie testowe](../../tools/check_sod_session.py). [Kontrakt logowania](../kontrakty/diagnostyka-logowania.md) · [Kontrakt sprzętu](../kontrakty/zarzadzanie-sprzetem.md)
