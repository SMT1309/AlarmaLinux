#!/usr/bin/env bash
# AlarmaLinux 2.0.0 - instalador
# Sirve para Debian y derivadas (Ubuntu, Mint...), Arch y Fedora.
# Instala en la carpeta del usuario que lo ejecuta: funciona con cualquier
# nombre de usuario y no necesita permisos de administrador (solo para
# instalar dependencias que falten).
#
# Licencia: GPLv3 (consulta el archivo LICENSE).
#
# Uso:  ./AlarmaLinuxinstaller.sh [--sin-dependencias]

# Si se ejecuta con "sh" (dash en Debian), se relanza con bash automaticamente.
if [ -z "${BASH_VERSION:-}" ]; then
    exec bash "$0" "$@"
fi

set -u

VERSION="2.0.0"
NOMBRE="AlarmaLinux"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ORIGEN="$SCRIPT_DIR/Alarma [$VERSION]"
DESTINO="$HOME/.local/share/$NOMBRE"
BIN_DIR="$HOME/.local/bin"
LANZADOR="$BIN_DIR/alarmalinux"
APPS_DIR="$HOME/.local/share/applications"
AUTOSTART_DIR="$HOME/.config/autostart"
CONFIG_DIR="$HOME/.config/$NOMBRE"
RESPALDO="$CONFIG_DIR/sonidos-guardados"

SIN_DEPS=0
[ "${1:-}" = "--sin-dependencias" ] && SIN_DEPS=1

info()  { printf '\033[1;34m==>\033[0m %s\n' "$*"; }
aviso() { printf '\033[1;33m!!\033[0m %s\n' "$*"; }
fallo() { printf '\033[1;31mxx\033[0m %s\n' "$*" >&2; exit 1; }

# ------------------------------------------------------------ comprobaciones
if [ "$(id -u)" -eq 0 ]; then
    fallo "No lo ejecutes como root ni con sudo. Hazlo con tu usuario normal; pedirá sudo solo si faltan dependencias."
fi
[ -f "$ORIGEN/main.py" ] || fallo "No encuentro la carpeta «Alarma [$VERSION]» junto al instalador."

echo "== Instalador de $NOMBRE $VERSION =="

# ------------------------------------------------------------- dependencias
gestor_de_paquetes() {
    local id like
    id="$( . /etc/os-release 2>/dev/null; echo "${ID:-}" )"
    like="$( . /etc/os-release 2>/dev/null; echo "${ID_LIKE:-}" )"
    case " $id $like " in
        *" debian "*|*" ubuntu "*)   echo apt ;;
        *" arch "*)                  echo pacman ;;
        *" fedora "*|*" rhel "*)     echo dnf ;;
        *)                           echo "" ;;
    esac
}

hay_reproductor() {
    local p
    for p in paplay pw-play aplay ffplay; do
        command -v "$p" >/dev/null 2>&1 && return 0
    done
    return 1
}

instalar_dependencias() {
    local faltan=() paquetes=() gestor
    command -v python3 >/dev/null 2>&1 || faltan+=(python)
    python3 -c 'import tkinter' >/dev/null 2>&1 || faltan+=(tk)
    hay_reproductor || faltan+=(audio)

    if [ "${#faltan[@]}" -eq 0 ]; then
        info "Dependencias: todo en orden."
        return 0
    fi

    gestor="$(gestor_de_paquetes)"
    local f
    for f in "${faltan[@]}"; do
        case "$gestor:$f" in
            apt:python)    paquetes+=(python3) ;;
            apt:tk)        paquetes+=(python3-tk) ;;
            apt:audio)     paquetes+=(pulseaudio-utils) ;;
            pacman:python) paquetes+=(python) ;;
            pacman:tk)     paquetes+=(tk) ;;
            pacman:audio)  paquetes+=(libpulse) ;;
            dnf:python)    paquetes+=(python3) ;;
            dnf:tk)        paquetes+=(python3-tkinter) ;;
            dnf:audio)     paquetes+=(pulseaudio-utils) ;;
        esac
    done

    if [ -z "$gestor" ]; then
        aviso "No reconozco tu distribución. Instala a mano: Python 3, Tkinter y un reproductor (paplay, aplay o ffplay)."
        return 0
    fi
    command -v sudo >/dev/null 2>&1 || fallo "Faltan paquetes (${paquetes[*]}) y no encuentro sudo. Instálalos como administrador y vuelve a ejecutar el instalador."

    info "Instalando dependencias: ${paquetes[*]}"
    case "$gestor" in
        apt)    sudo apt-get update && sudo apt-get install -y "${paquetes[@]}" ;;
        pacman) sudo pacman -S --needed --noconfirm "${paquetes[@]}" ;;
        dnf)    sudo dnf install -y "${paquetes[@]}" ;;
    esac || fallo "No se pudieron instalar las dependencias."
}

if [ "$SIN_DEPS" -eq 0 ]; then
    instalar_dependencias
else
    aviso "Saltando la instalación de dependencias (--sin-dependencias)."
fi

if [ "$SIN_DEPS" -eq 0 ]; then
    python3 -c 'import tkinter' >/dev/null 2>&1 || fallo "Python no tiene Tkinter; instala el paquete de Tk de tu distribución."
    python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' || aviso "Se recomienda Python 3.9 o superior (el reloj mundial usa zoneinfo)."
fi

# ----------------------------------------------------------- copiar archivos
info "Instalando en $DESTINO"
pkill -f "$DESTINO/main.py" >/dev/null 2>&1 || true

TMP_SONIDOS=""
if [ -d "$DESTINO/assets/sonidos" ]; then
    TMP_SONIDOS="$(mktemp -d)"
    cp -a "$DESTINO/assets/sonidos/." "$TMP_SONIDOS/"
fi

rm -rf "$DESTINO"
mkdir -p "$DESTINO"
cp -a "$ORIGEN/." "$DESTINO/"
mkdir -p "$DESTINO/assets/sonidos"

# conserva tus sonidos si ya tenías la app instalada (o guardados al desinstalar)
if [ -n "$TMP_SONIDOS" ]; then
    cp -a "$TMP_SONIDOS/." "$DESTINO/assets/sonidos/"
    rm -rf "$TMP_SONIDOS"
fi
if [ -d "$RESPALDO" ]; then
    info "Recuperando tus sonidos guardados."
    cp -a "$RESPALDO/." "$DESTINO/assets/sonidos/"
    rm -rf "$RESPALDO"
fi
chmod +x "$DESTINO/main.py"

# ---------------------------------------------------------------- lanzador
mkdir -p "$BIN_DIR"
cat > "$LANZADOR" <<EOF
#!/bin/sh
cd "$DESTINO" && exec python3 "$DESTINO/main.py" "\$@"
EOF
chmod +x "$LANZADOR"

# ------------------------------------------------------ acceso en el menu
mkdir -p "$APPS_DIR"
cat > "$APPS_DIR/$NOMBRE.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=$NOMBRE
Comment=Alarmas, reloj mundial, cronómetro y temporizador
Exec="$LANZADOR"
Icon=$DESTINO/assets/icono.png
Terminal=false
Categories=Utility;Clock;
StartupNotify=false
EOF
chmod +x "$APPS_DIR/$NOMBRE.desktop"
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true

# -------------------------------------------------- inicio con el sistema
respuesta="n"
read -r -p "¿Iniciar $NOMBRE con el sistema, en segundo plano, para que las alarmas suenen siempre? [s/N] " respuesta || respuesta="n"
case "$respuesta" in
    s|S|si|SI|Si|sí|Sí)
        mkdir -p "$AUTOSTART_DIR"
        cat > "$AUTOSTART_DIR/$NOMBRE.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=$NOMBRE
Exec="$LANZADOR" --segundo-plano
Icon=$DESTINO/assets/icono.png
Terminal=false
X-GNOME-Autostart-enabled=true
EOF
        info "Se iniciará automáticamente al entrar a tu sesión."
        ;;
    *)
        rm -f "$AUTOSTART_DIR/$NOMBRE.desktop"
        ;;
esac

echo
info "¡Listo! $NOMBRE $VERSION instalado."
echo "    Búscalo en el menú de aplicaciones (Accesorios / Utilidades) o ejecuta: alarmalinux"
case ":$PATH:" in
    *":$BIN_DIR:"*) ;;
    *) aviso "$BIN_DIR no está en tu PATH; el comando 'alarmalinux' funcionará al reiniciar la sesión (el menú ya funciona)." ;;
esac
echo "    Para desinstalar: ./AlarmaLinuxuninstaller.sh"
