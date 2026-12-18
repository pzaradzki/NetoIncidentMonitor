# Wydanie 1.13.12

Zakończono 18 grudnia 2026. [Opis wersji](../../wersje/v1.13.12.md)

- [x] Zapisać źródła wersji 1.13.12. Commit `aacb361b92f0329f43fc5571015e21ed65ce01b9` obejmuje widok wszystkich lokalizacji, zmianę układu kolumn i przycisków sprzętu.
- [x] Uruchomić regresję Windows na czystej kopii. Przeszło 691 testów bez pominięć. W tej wersji usunięto dwie zależne od środowiska próby dotyczące fokusu okna i dowiązań symbolicznych. Raport `build/r1312/tests-publication.json`.
- [x] Porównać dwie niezależne budowy. Potwierdzono identyczne ZIP-y, CRC, sumy 1443 plików i zgodność 94 modułów oraz launchera ze źródłami.
- [x] Uruchomić oba EXE offline na świeżym profilu i z konfiguracją testową. Cztery próby z Chromium 153.0.8010.12 przeszły. Raport `build/r1312/acceptance.json`.
- [x] Wypchnąć commit i adnotowany tag `v1.13.12`. Przesłać `Neto.Incident.Monitor.zip` do szkicu i sprawdzić rozmiar oraz SHA-256.
- [x] Potwierdzić status Latest i porównać ponownie pobrany załącznik z archiwum z czystej budowy. Rozmiar i SHA-256 są zgodne. Raport `build/r1312/verified.json`.

Wcześniejsza lokalna paczka w `dist/1.13.12` powstała przed zapisem commitu. W rozpakowanych plikach różnią się tylko znaczniki czasu i suma kontrolna PE w EXE oraz końce linii w manifeście motywu Chromium.
