# MyUpdater Enhanced V5.3

Wtyczka do aktualizacji list kanałów i oprogramowania dla dekoderów Enigma2.
Jest to wersja V5.3, przebudowana przez **Paweł Pawełek** na bazie popularnej wtyczki Sancho.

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
