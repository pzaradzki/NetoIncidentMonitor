# Wydanie 1.13.9

Zakończono 16 grudnia 2026. [Opis wersji](../../wersje/v1.13.9.md)

- [x] Zapisać źródła wersji 1.13.9. Commit `818fddb6c9945aeef23cf8795d9bd49151c64e98` obejmuje też lokalne zmiany z wersji 1.13.6–1.13.8.
- [x] Uruchomić regresję Windows na czystej kopii. Zaliczone 665 z 667 testów, dwa pominięcia dotyczą fokusu okna i dowiązań symbolicznych. Raport `build/r139/tests-publication.json`.
- [x] Porównać dwie niezależne budowy. Potwierdzono identyczne ZIP-y, CRC, sumy 1443 plików i zgodność 92 modułów oraz launchera ze źródłami.
- [x] Uruchomić oba EXE offline na świeżym profilu i z konfiguracją testową. Cztery próby z Chromium 153.0.8010.12 przeszły, w tym odczyt ikon sprzętu i zrzutów instrukcji SOD. Raport `build/r139/acceptance.json`.
- [x] Wypchnąć commit i adnotowany tag `v1.13.9`. Przesłać `Neto.Incident.Monitor.zip` do szkicu i sprawdzić rozmiar oraz SHA-256.
- [x] Potwierdzić status Latest i porównać ponownie pobrany załącznik z lokalnym `dist/1.13.9/Neto.Incident.Monitor-1.13.9.zip`. Rozmiar i SHA-256 są zgodne. Raport `build/r139/verified.json`.
