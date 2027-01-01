# Tankuj na umbrelOS

## Instalacja (przez własny sklep społecznościowy)
1. Załóż na GitHubie publiczne repozytorium, np. `umbrel-moje`.
2. Wgraj do niego zawartość tej paczki (`umbrel-app-store.yml` i folder `moje-tankuj` w głównym katalogu).
3. W umbrelOS: App Store → menu „⋯” → Community App Stores → wklej adres repozytorium.
4. Otwórz sklep „Moje aplikacje” i zainstaluj „Tankuj”.
5. Na telefonie otwórz aplikację i wybierz „Dodaj do ekranu głównego”.

W publicznym repozytorium jest tylko kod. Twoje tankowania zostają na Raspberry Pi.

## Import z Fuelio
W Fuelio zrób kopię/eksport do CSV (km i litry), potem w Tankuj: „Importuj z Fuelio”.
Jeśli masz już dodane auto, import jest w zakładce „Dane”.

## Kopia zapasowa
Zakładka „Dane” → pobierz CSV (tankowania i koszty, bez terminów).
Cała baza to plik `data/tankuj.db` w katalogu danych aplikacji.

## Poza domem
Najprościej przez Tailscale z App Store Umbrela.

## Aktualizacje
Po zmianie kodu w repozytorium podbij `version` w `moje-tankuj/umbrel-app.yml`, a umbrelOS pokaże aktualizację.
Kod musi zostać w `hooks/tankuj/`: przy aktualizacji umbrelOS kopiuje tylko wybrane pliki i foldery.
Odinstalowanie aplikacji kasuje dane, więc najpierw pobierz kopię CSV.
