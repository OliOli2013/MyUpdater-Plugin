# MyUpdater Enhanced V5.4

Wtyczka do aktualizacji list kanałów i oprogramowania dla dekoderów Enigma2.
Jest to wersja V5.4, przebudowana przez **Paweł Pawełek** na bazie popularnej wtyczki Sancho.

## Zmiany w 5.4

**7. AIO IPTV — dodatkowe bukiety** otwiera dodatkowy katalog. Wybierz kraj lub temat, sprawdź liczbę pozycji przyjętych i pominiętych, a następnie potwierdź. MyUpdater zweryfikuje sumę SHA-256 playlisty i doda albo odświeży wyłącznie wskazany bukiet AIO. Nie podmienia całej listy ani lamedb.

Przy lokalnych zmianach w bukiecie lub konflikcie identyfikatorów import zostanie wstrzymany. Dla zgodnych narzędzi EPG i piconów obok pliku `userbouquet.aio_world_*.tv` powstaje mapa `.tv.aio.json` z sumą SHA-256 bukietu, nazwami, adresami logo, identyfikatorami stacji i referencjami. Katalog jest wspólny z AIO Panel 18.3.0, więc odświeżenie tego samego bukietu w drugim narzędziu nie tworzy duplikatu.

Importer M3U rozpoznaje przecinki w tytułach i atrybutach. Pomija powtórzone adresy i pozycje wymagające dodatkowych nagłówków. Nowy katalog przyjmuje wyłącznie kanały HTTPS. Dotychczasowy import M3U w menu „Listy kanałów” nadal obsługuje stacje HTTP i HTTPS, także z numerem portu. Samą listę wtyczka nadal pobiera przez HTTPS. Weryfikacja pliku nie jest testem odbioru. Dostępność kanałów zależy od regionu i nadawcy.

Pakiety do instalacji ręcznej: [IPK](packages/enigma2-plugin-extensions-myupdater_5.4_all.ipk) i [DEB](packages/enigma2-plugin-extensions-myupdater_5.4_all.deb). Po aktualizacji uruchom ponownie GUI.

## Zmiany w 5.3

- Przywrócono listy Bzyk83 i pozostałe z S4A bez odgórnej blokady autorów.
- Połączenie katalogów: duplikaty URL oraz równoważne warianty JakiTaki są pomijane, z pierwszeństwem dla manifestu AIO. Dostępność list S4A zależy od zewnętrznego źródła HTTPS.

## Zmiany w 5.2

Import M3U przeładowuje listy także po aktualizacji istniejącego bukietu. Adresy z numerem portu są zachowane. Aktualizator porównuje numery wersji i przygotowuje pliki w osobnym katalogu. Pobieranie list i aktualizacji wymaga poprawnych certyfikatów HTTPS.

## Funkcje

* Pobieranie i instalacja list kanałów z repozytorium (AIO Panel Lists) oraz S4aUpdater.
* **Nowość (Logika AIO):** Wsparcie dla instalacji list typu `archive:` (pełne paczki), `m3u:` (jako bukiet) oraz `bouquet:` (np. listy Azman).
* Instalator Softcam (Oscam/nCam) z auto-detekcją systemu.
* Instalator piconów.
* Mechanizm auto-aktualizacji wtyczki.
* Prosta diagnostyka systemu.

## Kompatybilność

Dotychczasowe testy starszych wydań obejmowały m.in.
* OpenATV (6.4 - 7.x)
* OpenPLi

To zakres opisanych dotychczas testów, nie deklaracja zgodności z nowszymi wydaniami OpenATV lub OpenPLi. Nie potwierdzono go dla każdej kombinacji tunera i obrazu.

## Licencja

To oprogramowanie jest wolne, wydane na licencji **GNU General Public License v3.0**. Korzystasz z niego na własną odpowiedzialność.

## Instalacja

Aby zainstalować wtyczkę, połącz się z dekoderem przez terminal (Telnet lub SSH) i wykonaj poniższą komendę:

```bash
wget -q -O - https://raw.githubusercontent.com/OliOli2013/MyUpdater-Plugin/main/installer.sh | sh
```

Po instalacji wymagany jest restart GUI (Interfejsu Graficznego).
