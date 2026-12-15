# Alarma

Aplicación de escritorio de código abierto para Linux desarrollada en **Python 3** y **Tkinter**, con ventana de `730x880`, fondo azul con marco negro y soporte para alarmas, reloj mundial, temporizador y ejecución en segundo plano[cite: 2, 4, 5].

Licencia: **GNU GPL v3.0**.

## Estructura del proyecto

* `main.py`: ventana principal (`480x580`), barra superior de navegación, manejo de secciones, botón `+` para añadir alarmas y botón `X` para ocultar en segundo plano[cite: 2, 3, 4, 5].
* `alarmas.py`: gestión de alarmas en tarjetas (`Hora`, día/mes y `On`/`Off`), modal `Configurar` con edición directa de hora, minutos, `am`/`pm` y `Reponer`, cálculo de tiempo restante y guardado en `alarmas.json`[cite: 2, 3, 4, 5].
* `reloj_mundial.py`: vista de `Tiempo Real` con fecha, día del mes actual en vivo y horas de distintas zonas[cite: 2, 4, 5].
* `audio.py`: reproducción y detención de sonidos de alarma (con `pygame` si está disponible o reproductores del sistema como `paplay`, `aplay`, `ffplay`, `mpv` o `cvlc`)[cite: 5, 7].
* `assets/`: recursos de la aplicación, incluyendo `icono.png` y la carpeta `sonidos/` (por ejemplo `alarma_base.wav`)[cite: 5, 7].
* `LICENSE`: texto de la licencia GNU GPL v3.0[cite: 7].

## Requisitos

* **Python 3** con `tkinter` (`python3-tk` en distribuciones basadas en Debian)
* Opcional para audio: `pygame` o utilidades de audio del sistema (`paplay`, `aplay`, `ffplay`, `mpv`, `cvlc`)[cite: 7]

## Instalación y desinstalación

Desde el paquete del instalador en una terminal:

```bash
cd ~/AlarmaLinux-1.0.0-installer && sh instalar.sh
```[cite: 6]

Para desinstalar:

```bash
cd ~/AlarmaLinux-1.0.0-installer && sh desinstalar.sh
```[cite: 6]

## Uso principal

* **Alarma**: muestra tus alarmas en tarjetas con `On`/`Off`, clic en la hora para editarla y `✕` para eliminarla[cite: 2, 3].
* **Botón `+`**: abre `Configurar` para crear o editar una alarma, escribir directamente hora, minutos y minutos de `Reponer`, alternar `am`/`pm`, cambiar tono y ver el tiempo restante[cite: 2, 3].
* **Botón `X`**: minimiza/oculta la ventana en segundo plano mientras siguen revisándose las alarmas; al dispararse una alarma, vuelve al frente con opciones para detener o posponer[cite: 2, 3].
* **Tiempo Real / temporizador / Ajustes**: alterná entre las distintas secciones desde la barra superior[cite: 2].
