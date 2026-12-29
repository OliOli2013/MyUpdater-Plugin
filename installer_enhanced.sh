#!/bin/sh
# Instalator/aktualizator MyUpdater Enhanced V5
# Kompletna przebudowa z pełną kompatybilnością OpenATV/OpenPLI
# Poprawka: Usunięto zbędne zależności python-json/python-core

# --- Konfiguracja ---
PLUGIN_DIR="/usr/lib/enigma2/python/Plugins/Extensions/MyUpdater"
GITHUB_RAW_URL="https://raw.githubusercontent.com/OliOli2013/MyUpdater-Plugin/main/usr/lib/enigma2/python/Plugins/Extensions/MyUpdater"
# *** POPRAWKA: Usunięto python-json i python-core z listy ***
REQUIRED_PKGS="wget tar unzip bash"

# Pliki do pobrania
FILES_TO_DOWNLOAD="
plugin_enhanced.py
aio_bouquets.py
logo.png
myupdater.png
__init__.py
install_archive_script.sh
"

# Funkcje pomocnicze
log() {
    echo "$(date '+%Y-%m-%d %H:%M:%S') - $1" | tee -a /tmp/MyUpdater_install.log
}

detect_distribution() {
    if [ -f /etc/openatv-release ]; then
        echo "openatv"
    elif [ -f /etc/openpli-release ]; then
        echo "openpli"
    elif [ -f /etc/vti-version-info ]; then
        echo "vix"
    else
        echo "unknown"
    fi
}

# --- Sprawdzenie uprawnień ---
if [ "$(id -u)" -ne 0 ]; then
    echo "------------------------------------------"
    echo "!!! BŁĄD: Skrypt wymaga uprawnień root!"
    echo "Użyj: sudo $0 lub zaloguj się jako root"
    echo "------------------------------------------"
    exit 1
fi

echo "------------------------------------------"
echo ">>> Rozpoczynam instalację/aktualizację MyUpdater Enhanced..."
echo ">>> Detekcja systemu: $(detect_distribution)"
echo "------------------------------------------"

# --- Sprawdzanie i instalacja zależności ---
echo ""
echo ">>> Sprawdzanie zależności..."
MISSING_PKGS=""

# Sprawdź podstawowe narzędzia
for PKG in $REQUIRED_PKGS; do
    if ! command -v $PKG >/dev/null 2>&1; then
        echo "  > Brak pakietu: $PKG"
        MISSING_PKGS="$MISSING_PKGS $PKG"
    else
        echo "  > OK: $PKG"
    fi
done

# *** NOWA POPRAWKA: Sprawdź tylko czy jest Python (2 lub 3) ***
if command -v python3 >/dev/null 2>&1; then
    echo "  > OK: python3"
elif command -v python >/dev/null 2>&1; then
    echo "  > OK: python"
else
    echo "  > Brak pakietu: python (lub python3)"
    MISSING_PKGS="$MISSING_PKGS python" # Dodajemy tylko 'python' do próby instalacji
fi


if [ -n "$MISSING_PKGS" ]; then
    echo ""
    echo ">>> Próba instalacji brakujących pakietów:$MISSING_PKGS"
    log "Instalacja pakietów: $MISSING_PKGS"
    
    echo "> Aktualizacja listy pakietów..."
    opkg update >/dev/null 2>&1
    
    echo "> Instalowanie pakietów..."
    # Spróbuj zainstalować, ignorując błędy dla 'python', bo może być już python3
    for PKG in $MISSING_PKGS; do
        echo "  > Instalacja $PKG..."
        opkg install $PKG >/dev/null 2>&1 || echo "    ! Ostrzeżenie: Nie udało się zainstalować $PKG (może już istnieje alternatywa?)"
    done
    
    # Sprawdzenie czy się udało (tylko podstawowe narzędzia)
    RECHECK_MISSING=""
    for PKG in $REQUIRED_PKGS; do # Sprawdzamy tylko wget, curl etc.
        if ! command -v $PKG >/dev/null 2>&1; then
            RECHECK_MISSING="$RECHECK_MISSING $PKG"
        fi
    done
    
    if [ -n "$RECHECK_MISSING" ]; then
        echo ""
        echo "!!! BŁĄD: Nie udało się zainstalować podstawowych narzędzi:$RECHECK_MISSING"
        echo "!!! Instalacja przerwana. Spróbuj zainstalować je ręcznie."
        log "Błąd instalacji pakietów: $RECHECK_MISSING"
        echo "------------------------------------------"
        exit 1
    # Sprawdzenie Pythona osobno
    elif ! command -v python3 >/dev/null 2>&1 && ! command -v python >/dev/null 2>&1; then
         echo ""
         echo "!!! BŁĄD: Nie znaleziono interpretera Python (python lub python3) po próbie instalacji."
         echo "!!! Zainstaluj go ręcznie i spróbuj ponownie."
         log "Błąd: Brak Pythona"
         echo "------------------------------------------"
         exit 1
    else
        echo "> Podstawowe zależności wyglądają na zainstalowane."
        log "Pakiety zainstalowane pomyślnie lub istniały"
    fi
else
    echo "> Wszystkie wymagane zależności są już zainstalowane."
fi

set -eu
parent=$(dirname "$PLUGIN_DIR")
mkdir -p "$parent"
work=$(mktemp -d "$parent/.myupdater.XXXXXX")
stage="$work/new"
backup="$work/previous"
cleanup() {
    if [ -d "$backup" ] && [ ! -e "$PLUGIN_DIR" ]; then
        mv "$backup" "$PLUGIN_DIR" || return 1
    fi
    rm -rf "$work"
}
trap cleanup EXIT
trap 'exit 1' INT TERM HUP
mkdir -m 755 "$stage"
for src in $FILES_TO_DOWNLOAD diagnostic.sh; do
    url="$GITHUB_RAW_URL/$src"
    dest="$src"
    case "$src" in
      plugin_enhanced.py) dest=plugin.py ;;
      diagnostic.sh) url="https://raw.githubusercontent.com/OliOli2013/MyUpdater-Plugin/main/diagnostic.sh" ;;
    esac
    wget -q -T 30 -O "$stage/$dest" "$url" && test -s "$stage/$dest" || {
        echo "Błąd pobierania HTTPS ($src). Sprawdź zegar i certyfikaty CA."
        exit 1
    }
done
PY=$(command -v python3 || command -v python)
"$PY" - "$stage" <<'PY'
import os,sys
for name in ('__init__.py','plugin.py','aio_bouquets.py'):
    with open(os.path.join(sys.argv[1],name),'rb') as f:
        compile(f.read(),name,'exec')
for name in ('logo.png','myupdater.png'):
    with open(os.path.join(sys.argv[1],name),'rb') as f:
        if f.read(8)!=b'\x89PNG\r\n\x1a\n':
            raise SystemExit('Invalid PNG')
PY
for file in "$stage"/*.sh; do sh -n "$file"; chmod 755 "$file"; done
chmod 644 "$stage"/*.py "$stage"/*.png
if [ -d "$PLUGIN_DIR" ]; then mv "$PLUGIN_DIR" "$backup"; fi
mv "$stage" "$PLUGIN_DIR"
echo "MyUpdater jest gotowy. Uruchom ponownie GUI Enigma2."
if [ "$#" -gt 0 ] && [ "$1" = "--restart" ]; then
    systemctl restart enigma2
fi
