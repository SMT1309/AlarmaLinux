# AlarmaLinux 2.0.0
# Copyright (C) 2026 AlarmaLinux
#
# Este programa es software libre: puedes redistribuirlo y/o modificarlo
# bajo los terminos de la Licencia Publica General GNU publicada por la
# Free Software Foundation, ya sea la version 3 de la Licencia o (a tu
# eleccion) cualquier version posterior. Se distribuye SIN NINGUNA GARANTIA.
# Consulta el archivo LICENSE o <https://www.gnu.org/licenses/>.
"""Sonidos y alertas de AlarmaLinux."""
import math
import os
import shutil
import struct
import subprocess
import threading
import time
import wave

RUTA_BASE = os.path.dirname(os.path.abspath(__file__))
CARPETA_SONIDOS = os.path.join(RUTA_BASE, "assets", "sonidos")
SONIDO_BASE = os.path.join(CARPETA_SONIDOS, "alarma_base.wav")
TASA = 44100


def _tono(frecuencia, segundos, volumen=0.6):
    n = int(TASA * segundos)
    rampa = TASA * 0.01
    datos = []
    for i in range(n):
        envolvente = min(1.0, i / rampa, (n - i) / rampa)
        valor = math.sin(2 * math.pi * frecuencia * i / TASA)
        datos.append(int(32767 * volumen * envolvente * valor))
    return datos


def _silencio(segundos):
    return [0] * int(TASA * segundos)


def _guardar(ruta, muestras):
    with wave.open(ruta, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(TASA)
        w.writeframes(struct.pack("<%dh" % len(muestras), *muestras))


def asegurar_sonidos():
    """Crea los sonidos de ejemplo solo la primera vez; nunca los repone."""
    os.makedirs(CARPETA_SONIDOS, exist_ok=True)
    marca = os.path.join(CARPETA_SONIDOS, ".inicializado")
    if os.path.exists(marca):
        return
    exts = (".wav", ".ogg", ".oga", ".flac", ".mp3")
    if not any(f.lower().endswith(exts) for f in os.listdir(CARPETA_SONIDOS)):
        _crear_sonidos()
    open(marca, "w").close()


def _crear_sonidos():
    """Genera los tres sonidos de ejemplo."""
    os.makedirs(CARPETA_SONIDOS, exist_ok=True)

    if not os.path.exists(SONIDO_BASE):
        m = []
        for _ in range(3):
            for _ in range(3):
                m += _tono(988, 0.10) + _silencio(0.07)
            m += _silencio(0.35)
        _guardar(SONIDO_BASE, m)

    suave = os.path.join(CARPETA_SONIDOS, "alarma_suave.wav")
    if not os.path.exists(suave):
        m = []
        for f in (523, 659, 784, 659):
            m += _tono(f, 0.28, 0.5) + _silencio(0.06)
        m += _silencio(0.5)
        _guardar(suave, m)

    digital = os.path.join(CARPETA_SONIDOS, "alarma_digital.wav")
    if not os.path.exists(digital):
        m = []
        for _ in range(6):
            m += _tono(1400, 0.06) + _silencio(0.05)
        m += _silencio(0.4)
        _guardar(digital, m)


class Reproductor:
    """Reproduce un archivo de audio (en bucle) usando el reproductor del sistema."""

    def __init__(self):
        self._proc = None
        self._activo = False
        self._cmd = self._buscar()

    @staticmethod
    def _buscar():
        opciones = (
            ("paplay", []),
            ("pw-play", []),
            ("aplay", ["-q"]),
            ("ffplay", ["-nodisp", "-autoexit", "-loglevel", "quiet"]),
        )
        for nombre, args in opciones:
            ruta = shutil.which(nombre)
            if ruta:
                return [ruta] + args
        return None

    def reproducir(self, ruta, repetir=True):
        self.detener()
        if not self._cmd or not ruta or not os.path.exists(ruta):
            return False
        self._activo = True

        def bucle():
            while self._activo:
                try:
                    self._proc = subprocess.Popen(
                        self._cmd + [ruta],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                    self._proc.wait()
                except OSError:
                    break
                if not repetir:
                    break
                time.sleep(0.4)
            self._activo = False

        threading.Thread(target=bucle, daemon=True).start()
        return True

    def detener(self):
        self._activo = False
        proc = self._proc
        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
            except OSError:
                pass
