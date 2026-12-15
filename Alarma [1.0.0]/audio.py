# Alarma - aplicación de alarma para Linux
# Copyright (C) 2026 Santiago [smt09]
#
# Este programa es software libre: puedes redistribuirlo y/o modificarlo
# bajo los términos de la Licencia Pública General de GNU publicada por la
# Free Software Foundation, ya sea la versión 3 de la Licencia o (a tu
# elección) cualquier versión posterior.
#
# Se distribuye con la esperanza de que sea útil, pero SIN NINGUNA GARANTÍA;
# incluso sin la garantía implícita de COMERCIABILIDAD o IDONEIDAD PARA UN
# PROPÓSITO PARTICULAR. Consulta la Licencia Pública General de GNU para más
# detalles: <https://www.gnu.org/licenses/>.
"""Sonidos de la alarma.

Usa pygame si está instalado (python3-pygame); si no, busca un reproductor
del sistema: paplay, aplay o ffplay. Prueba rápida: python3 audio.py
"""

import os
import shutil
import subprocess
import threading
import time
from pathlib import Path

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
try:
    import pygame
except ImportError:
    pygame = None

SONIDO_BASE = Path(__file__).resolve().parent / "assets" / "sonidos" / "alarma_base.wav"
REPRODUCTORES = (["paplay"], ["aplay", "-q"],
                 ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"])


class Sonido:
    """Reproduce un archivo de audio en bucle hasta que se llame a detener()."""

    def __init__(self, ruta=SONIDO_BASE):
        self.ruta = Path(ruta)
        self.activo = False  # True mientras haya un sonido en marcha
        self._sonido = None
        self._proceso = None
        self._parar = threading.Event()

    def reproducir(self, repetir=True):
        """Empieza a sonar. Devuelve False si no se pudo (archivo o reproductor)."""
        self.detener()
        if not self.ruta.exists():
            return False
        self.activo = self._con_pygame(repetir) or self._con_sistema(repetir)
        return self.activo

    def detener(self):
        self.activo = False
        self._parar.set()
        if self._sonido is not None:
            self._sonido.stop()
            self._sonido = None
        proceso, self._proceso = self._proceso, None
        if proceso and proceso.poll() is None:
            proceso.terminate()

    def _con_pygame(self, repetir):
        if not pygame:
            return False
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            self._sonido = pygame.mixer.Sound(str(self.ruta))
            self._sonido.play(loops=-1 if repetir else 0)
            return True
        except pygame.error:
            self._sonido = None
            return False

    def _con_sistema(self, repetir):
        for comando in REPRODUCTORES:
            if shutil.which(comando[0]):
                self._parar = parar = threading.Event()  # uno por reproducción
                threading.Thread(target=self._bucle, args=(comando, repetir, parar),
                                 daemon=True).start()
                return True
        return False

    def _bucle(self, comando, repetir, parar):
        while not parar.is_set():
            try:
                self._proceso = proceso = subprocess.Popen(
                    comando + [str(self.ruta)],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError:
                return
            if proceso.wait() != 0 or not repetir:
                return


if __name__ == "__main__":
    s = Sonido()
    if s.reproducir():
        print("Sonando 5 segundos...")
        time.sleep(5)
        s.detener()
    else:
        print("No se pudo reproducir. Revisa assets/sonidos/alarma_base.wav y que "
              "tengas python3-pygame o paplay/aplay instalados.")
