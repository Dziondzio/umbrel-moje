# Moje aplikacje na umbrelOS

| Aplikacja | Co robi | Port |
|---|---|---|
| **Tankuj** | tankowania, spalanie, koszty i terminy auta | 8765 |
| **Domowy sejf** | paragony z OCR, gwarancje, wywóz śmieci, przeglądy i subskrypcje na osi czasu | 8766 |
| **Łowca cen** | historia cen produktów i powiadomienia o obniżkach | 8767 |

Wszystkie działają na `python:3.12-alpine` bez dodatkowych bibliotek, więc na Raspberry Pi zajmują mało pamięci.
W repozytorium jest tylko kod. Dane zostają na Raspberry Pi.

## Instalacja
1. umbrelOS: App Store → menu „⋯” → Community App Stores → wklej `https://github.com/Dziondzio/umbrel-moje`.
2. Otwórz sklep „Moje aplikacje” i zainstaluj wybraną aplikację.
3. Na telefonie otwórz ją i wybierz „Dodaj do ekranu głównego”.

Poza domem najprościej przez Tailscale z App Store Umbrela.

## Powiadomienia
Opcje → Powiadomienia. **ntfy:** wylosuj temat i zasubskrybuj go w aplikacji ntfy. **Telegram:** załóż bota u @BotFather,
wklej token, napisz do bota cokolwiek i kliknij „Napisz do bota, potem kliknij tutaj”. Na końcu wyślij test.

## Domowy sejf
- OCR działa w przeglądarce telefonu. Zdjęcie trafia tylko na Raspberry Pi. Pierwszy odczyt pobiera z niego ok. 6,5 MB.
- Wywóz śmieci: stały rytm albo daty z harmonogramu gminy, np. `12.01, 26.01`. Przypomnienie przychodzi dzień wcześniej wieczorem.
- Przeglądy i zwykłe terminy zostają „po terminie”, aż klikniesz „Zrobione”. Śmieci i subskrypcje przesuwają się same.

## Łowca cen
- Czyta ceny, które sklep publikuje w kodzie strony. W styczniu 2027 działały m.in. x-kom, Morele, Ceneo, MediaMarkt, Amazon.pl,
  Empik, IKEA, Rossmann, al.to, ProLine i Zalando.
- Allegro, Media Expert, Leroy Merlin, Castorama i Decathlon nie wpuszczają programów. Tam cenę można wpisywać ręcznie,
  a część tych produktów śledzić przez Ceneo.

## Tankuj
- Import z Fuelio: w Fuelio eksport CSV (km i litry), potem Opcje → „Importuj z Fuelio”.
- Promocje (Tankowania → „Promocje”): lista jest w `moje-tankuj/hooks/tankuj/promocje.json`. Aplikacja pobiera ją z tego repozytorium co 12 godzin, więc po zmianie pliku na `main` nie trzeba podnosić wersji. Ustaw w nim nową datę `updated` i uruchom `python testy/promo.py`. Oferty po terminie znikają same.
- Zapomniany PIN: w folderze danych aplikacji utwórz pusty plik `data/reset-pin` i zrestartuj aplikację. Usunie to profile, auta i historia zostają.

## Kopie
Opcje → „Pełna kopia” pobiera .zip (bez tokenów powiadomień), „Przywróć z kopii” wgrywa go z powrotem.
**Odinstalowanie aplikacji kasuje dane**, więc najpierw pobierz kopię.

## Zmiany w kodzie
- Wspólny wygląd i rdzeń serwera są w `wspolne/`. Po zmianie uruchom `python wspolne/kopiuj.py`.
- Testy: `python testy/promo.py`, `python testy/sejf.py`, `python testy/lowca.py`, `node testy/paragon.js`.
- Kod aplikacji musi zostać w `hooks/`, bo przy aktualizacji umbrelOS kopiuje tylko wybrane pliki i foldery.
- Po zmianie podbij `version` w `umbrel-app.yml`, inaczej umbrelOS nie pokaże aktualizacji.

OCR: [tesseract.js](https://github.com/naptha/tesseract.js) (Apache 2.0). Mapa: Leaflet.
