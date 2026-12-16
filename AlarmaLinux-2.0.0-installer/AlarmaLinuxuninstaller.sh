#!/usr/bin/env bash
# AlarmaLinux 2.0.0 - desinstalador
# Quita la app, el acceso del menú y el inicio automático del usuario actual.
# Licencia: GPLv3 (consulta el archivo LICENSE).

# Si se ejecuta con "sh" (dash en Debian), se relanza con bash automaticamente.
if [ -z "${BASH_VERSION:-}" ]; then
    exec bash "$0" "$@"
fi

set -u

NOMBRE="AlarmaLinux"
DESTINO="$HOME/.local/share/$NOMBRE"
LANZADOR="$HOME/.local/bin/alarmalinux"
APPS_DIR="$HOME/.local/share/applications"
AUTOSTART_DIR="$HOME/.config/autostart"
CONFIG_DIR="$HOME/.config/$NOMBRE"
RESPALDO="$CONFIG_DIR/sonidos-guardados"

info()  { printf '\033[1;34m==>\033[0m %s\n' "$*"; }
fallo() { printf '\033[1;31mxx\033[0m %s\n' "$*" >&2; exit 1; }

if [ "$(id -u)" -eq 0 ]; then
    fallo "No lo ejecutes como root ni con sudo; usa tu usuario normal."
fi

if [ ! -d "$DESTINO" ] && [ ! -f "$APPS_DIR/$NOMBRE.desktop" ] && [ ! -f "$LANZADOR" ]; then
    echo "$NOMBRE no parece estar instalado."
    exit 0
fi

echo "== Desinstalador de $NOMBRE =="

preguntar() {  # preguntar "texto"  -> 0 si la respuesta es sí (por defecto no)
    local r="n"
    read -r -p "$1 [s/N] " r || r="n"
    case "$r" in s|S|si|SI|Si|sí|Sí) return 0 ;; *) return 1 ;; esac
}

borrar_datos=0
borrar_sonidos=0
preguntar "¿Borrar también tus alarmas y ajustes?" && borrar_datos=1
preguntar "¿Borrar también tus sonidos?" && borrar_sonidos=1

pkill -f "$DESTINO/main.py" >/dev/null 2>&1 || true

# si conservas tus sonidos, se guardan para recuperarlos al reinstalar
if [ "$borrar_sonidos" -eq 0 ] && [ -d "$DESTINO/assets/sonidos" ]; then
    mkdir -p "$CONFIG_DIR"
    rm -rf "$RESPALDO"
    mv "$DESTINO/assets/sonidos" "$RESPALDO"
    info "Tus sonidos se guardaron en $RESPALDO"
fi

info "Quitando la aplicación"
rm -rf "$DESTINO"
rm -f "$LANZADOR"
rm -f "$APPS_DIR/$NOMBRE.desktop"
rm -f "$AUTOSTART_DIR/$NOMBRE.desktop"
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true

if [ "$borrar_datos" -eq 1 ]; then
    rm -f "$CONFIG_DIR/datos.json"
    info "Alarmas y ajustes borrados."
fi
if [ "$borrar_sonidos" -eq 1 ]; then
    rm -rf "$RESPALDO"
fi
rmdir --ignore-fail-on-non-empty "$CONFIG_DIR" >/dev/null 2>&1 || true

echo
info "$NOMBRE se desinstaló. (Python, Tk y el reproductor de audio no se tocan.)"
