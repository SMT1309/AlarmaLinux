<img width="830" height="634" alt="Captura de pantalla_2026-12-15_20-58-49" src="https://github.com/user-attachments/assets/e0507118-3b59-4286-8e47-b353d521ced0" />
<img width="830" height="634" alt="Captura de pantalla_2026-12-15_20-58-37" src="https://github.com/user-attachments/assets/6f05fc3e-243f-4e73-9bcd-3bd0c23e3a56" />

# AlarmaLinux

Una app de escritorio para Linux con alarmas, reloj mundial, cronómetro y temporizador. Interfaz limpia, minimalista y en modo oscuro, hecha con Python y Tkinter.

**Versión:** 2.0.0 · **Licencia:** GPLv3

## Características

- **Alarmas**: crea todas las que quieras, con nombre, sonido y fecha. Al sonar, la alarma pasa a mañana y queda desactivada. Si la hora que pones ya pasó, se programa para mañana automáticamente.
- **Reponer**: pospone la alarma 5 minutos (configurable), hasta 5 veces como máximo.
- **Reloj mundial**: la hora actual en decenas de países, con buscador.
- **Cronómetro**: con centésimas y vueltas.
- **Temporizador**: varios a la vez.
- **Sonidos**: lista de sonidos en Ajustes. Puedes probarlos, añadir los tuyos (`.wav`, `.ogg`, `.flac`, `.mp3`) y eliminar los que no quieras.
- **Segundo plano**: la ✕ de la ventana no cierra la app; queda una ventanita con el icono en una esquina para volver a abrirla (clic derecho para salir del todo).
- **Alarma sonando**: ventana pequeña en la esquina de la pantalla, con atajos de teclado.
- **Pantalla apagada**: pantalla negra con el reloj en movimiento; si suena una alarma, aparece a pantalla completa.

## Atajos de teclado

Cuando suena una alarma:

| Atajo | Acción |
| --- | --- |
| `Super + A` | Apagar la alarma |
| `Super + R` | Reponer |

## Requisitos

- Linux (probado en Debian con XFCE)
- Python 3.9 o superior
- Tkinter
- Un reproductor de audio: `paplay`, `pw-play`, `aplay` o `ffplay`

## Instalación

### Con el instalador (recomendado)

Funciona en Debian y derivadas, Arch y Fedora. Instala solo lo que falte (pide `sudo` únicamente para eso) y deja la app en tu carpeta de usuario, sin importar tu nombre de usuario.

```bash
cd AlarmaLinux-2.0.0-installer
sh AlarmaLinuxinstaller.sh
```

El instalador:

- Copia la app a `~/.local/share/AlarmaLinux`
- Crea el comando `alarmalinux` y el acceso en el menú de aplicaciones
- Te pregunta si quieres que inicie con el sistema, en segundo plano
- Conserva tus sonidos si ya tenías la app instalada

### A mano

Instala las dependencias según tu distribución:

```bash
# Debian y derivadas
sudo apt install python3 python3-tk pulseaudio-utils

# Arch
sudo pacman -S python tk libpulse

# Fedora
sudo dnf install python3 python3-tkinter pulseaudio-utils
```

Y ejecuta la app:

```bash
python3 main.py
```

## Desinstalación

```bash
cd AlarmaLinux-2.0.0-installer
sh AlarmaLinuxuninstaller.sh
```

Te pregunta si quieres borrar también tus alarmas y ajustes, y por separado tus sonidos. Por defecto no borra nada: si conservas los sonidos, se guardan y se recuperan al reinstalar. Python, Tk y el reproductor de audio no se tocan.

## Dónde se guardan los datos

| Qué | Dónde |
| --- | --- |
| Alarmas y ajustes | `~/.config/AlarmaLinux/datos.json` |
| Sonidos | `assets/sonidos/` dentro de la carpeta de la app |

## Notas

- Si el equipo se suspende, la alarma no sonará. Desactiva la suspensión si la necesitas a esa hora.
- Los atajos con `Super` funcionan mientras la ventana de la alarma tiene el foco, que ella misma pide al aparecer.
- Los sonidos de ejemplo se crean solo la primera vez que abres la app; si los borras, no vuelven.

## Estructura del proyecto

```
AlarmaLinux/
├── main.py            # punto de entrada y controlador
├── alarmas.py         # interfaz (ventana principal, alarma sonando, pantalla apagada)
├── audio.py           # sonidos y reproducción
├── reloj_mundial.py   # zonas horarias por país
├── LICENSE            # GPLv3
└── assets/
    ├── icono.png
    ├── icono_chip.png
    └── sonidos/
```

## Licencia

AlarmaLinux es software libre y se distribuye bajo la licencia **GNU GPLv3**. Consulta el archivo [LICENSE](LICENSE) para ver el texto completo.
