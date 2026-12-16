#!/usr/bin/env python3
# AlarmaLinux 2.0.0
# Copyright (C) 2026 AlarmaLinux
#
# Este programa es software libre: puedes redistribuirlo y/o modificarlo
# bajo los terminos de la Licencia Publica General GNU publicada por la
# Free Software Foundation, ya sea la version 3 de la Licencia o (a tu
# eleccion) cualquier version posterior. Se distribuye SIN NINGUNA GARANTIA.
# Consulta el archivo LICENSE o <https://www.gnu.org/licenses/>.
"""AlarmaLinux 2.0.0 - punto de entrada y controlador."""
import json
import os
import shutil
import sys
import time
import uuid
from datetime import date, datetime, time as dtime, timedelta

import audio
from alarmas import (ChipSegundoPlano, PantallaApagada, PantallaSonando,
                     VentanaPrincipal)

VERSION = "2.0.0"
CARPETA_CONFIG = os.path.join(os.path.expanduser("~"), ".config",
                              "AlarmaLinux")
ARCHIVO_DATOS = os.path.join(CARPETA_CONFIG, "datos.json")
EXTENSIONES = (".wav", ".ogg", ".oga", ".flac", ".mp3")


def ajustes_base():
    return {"snooze_min": 5, "max_repeticiones": 5,
            "sonido": audio.SONIDO_BASE}


class Controlador:
    def __init__(self):
        audio.asegurar_sonidos()
        self.version = VERSION
        self.repro = audio.Reproductor()
        self.datos = self._cargar()
        self.temporizadores = []
        self.cola = []
        self.reposiciones = []
        self.sonando = None
        self.pantalla = None
        self.pantalla_apagada = None
        self.chip = None
        self.cron = {"corriendo": False, "inicio": 0.0,
                     "acumulado": 0.0, "vueltas": []}
        self.ventana = VentanaPrincipal(self)
        self.ventana.after(1000, self._tick)

    # ------------------------------------------------ persistencia
    def _cargar(self):
        datos = {"alarmas": [], "ajustes": ajustes_base()}
        try:
            with open(ARCHIVO_DATOS, encoding="utf-8") as f:
                guardado = json.load(f)
            datos["alarmas"] = guardado.get("alarmas", [])
            datos["ajustes"].update(guardado.get("ajustes", {}))
        except (OSError, ValueError):
            pass
        return datos

    def guardar(self):
        try:
            os.makedirs(CARPETA_CONFIG, exist_ok=True)
            with open(ARCHIVO_DATOS, "w", encoding="utf-8") as f:
                json.dump(self.datos, f, ensure_ascii=False, indent=2)
        except OSError as e:
            print("No se pudo guardar:", e)

    # ------------------------------------------------------ alarmas
    @staticmethod
    def momento(a):
        return datetime.combine(date.fromisoformat(a["fecha"]),
                                dtime(a["hora"], a["minuto"]))

    @staticmethod
    def ajustar_futuro(fecha, hora, minuto):
        """Si la hora ya paso, pasa la alarma a mañana automaticamente."""
        ahora = datetime.now()
        fecha = max(fecha, date.today())
        while datetime.combine(fecha, dtime(hora, minuto)) <= ahora:
            fecha += timedelta(days=1)
        return fecha

    def proxima_alarma(self):
        activas = [(self.momento(a), a) for a in self.datos["alarmas"]
                   if a["activa"]]
        if not activas:
            return None
        cuando, alarma = min(activas, key=lambda x: x[0])
        return alarma, (cuando - datetime.now()).total_seconds()

    def guardar_alarma(self, id_alarma, nombre, hora, minuto, fecha, sonido):
        fecha = self.ajustar_futuro(fecha, hora, minuto)
        for a in self.datos["alarmas"]:
            if a["id"] == id_alarma:
                a.update(nombre=nombre, hora=hora, minuto=minuto,
                         fecha=fecha.isoformat(), sonido=sonido, activa=True)
                break
        else:
            self.datos["alarmas"].append({
                "id": uuid.uuid4().hex, "nombre": nombre, "hora": hora,
                "minuto": minuto, "fecha": fecha.isoformat(),
                "sonido": sonido, "activa": True})
        self.guardar()

    def activar(self, id_alarma, valor):
        for a in self.datos["alarmas"]:
            if a["id"] == id_alarma:
                if valor:
                    a["fecha"] = self.ajustar_futuro(
                        date.fromisoformat(a["fecha"]), a["hora"],
                        a["minuto"]).isoformat()
                a["activa"] = bool(valor)
        self.guardar()

    def eliminar_alarma(self, id_alarma):
        self.datos["alarmas"] = [a for a in self.datos["alarmas"]
                                 if a["id"] != id_alarma]
        self.guardar()

    # ------------------------------------------------------ sonidos
    def sonidos(self):
        lista = []
        carpeta = audio.CARPETA_SONIDOS
        if os.path.isdir(carpeta):
            for archivo in sorted(os.listdir(carpeta)):
                if archivo.lower().endswith(EXTENSIONES):
                    nombre = os.path.splitext(archivo)[0].replace("_", " ")
                    lista.append((nombre.capitalize(),
                                  os.path.join(carpeta, archivo)))
        return lista

    def nombre_sonido(self, ruta):
        for nombre, r in self.sonidos():
            if r == ruta:
                return nombre
        return "Sin sonido"

    def sonido_actual(self):
        """Sonido elegido; si ya no existe, el primero disponible."""
        ruta = self.datos["ajustes"].get("sonido")
        if ruta and os.path.exists(ruta):
            return ruta
        lista = self.sonidos()
        return lista[0][1] if lista else None

    def eliminar_sonido(self, ruta):
        try:
            os.remove(ruta)
        except OSError as e:
            print("No se pudo eliminar el sonido:", e)
        if self.datos["ajustes"].get("sonido") == ruta:
            self.datos["ajustes"]["sonido"] = self.sonido_actual()
            self.guardar()

    def fijar_sonido(self, ruta):
        self.datos["ajustes"]["sonido"] = ruta
        self.guardar()

    def agregar_sonido(self, origen):
        os.makedirs(audio.CARPETA_SONIDOS, exist_ok=True)
        destino = os.path.join(audio.CARPETA_SONIDOS,
                               os.path.basename(origen))
        try:
            if os.path.abspath(origen) != os.path.abspath(destino):
                shutil.copy(origen, destino)
        except OSError as e:
            print("No se pudo añadir el sonido:", e)

    def previsualizar(self, ruta):
        if self.sonando:
            return
        self.repro.reproducir(ruta, repetir=False)

    def cambiar_snooze(self, delta):
        aj = self.datos["ajustes"]
        aj["snooze_min"] = min(30, max(1, aj["snooze_min"] + delta))
        self.guardar()

    # ------------------------------------------------ temporizadores
    def crear_temporizador(self, total, nombre=""):
        self.temporizadores.append({
            "id": uuid.uuid4().hex, "nombre": nombre, "total": total,
            "restante": total, "corriendo": True, "fin": time.time() + total})

    def restante(self, t):
        if t["corriendo"]:
            return max(0.0, t["fin"] - time.time())
        return t["restante"]

    def alternar_temporizador(self, id_temp):
        for t in self.temporizadores:
            if t["id"] == id_temp:
                if t["corriendo"]:
                    t["restante"] = self.restante(t)
                    t["corriendo"] = False
                else:
                    t["fin"] = time.time() + t["restante"]
                    t["corriendo"] = True

    def eliminar_temporizador(self, id_temp):
        self.temporizadores = [t for t in self.temporizadores
                               if t["id"] != id_temp]

    # ------------------------------------------------- cronometro
    def cron_tiempo(self):
        c = self.cron
        return c["acumulado"] + (time.time() - c["inicio"]
                                 if c["corriendo"] else 0.0)

    def cron_alternar(self):
        c = self.cron
        if c["corriendo"]:
            c["acumulado"] = self.cron_tiempo()
            c["corriendo"] = False
        else:
            c["inicio"] = time.time()
            c["corriendo"] = True

    def cron_vuelta(self):
        if self.cron["corriendo"]:
            self.cron["vueltas"].append(self.cron_tiempo())

    def cron_reiniciar(self):
        self.cron.update(corriendo=False, inicio=0.0, acumulado=0.0,
                         vueltas=[])

    # ------------------------------------------------ bucle principal
    def _tick(self):
        try:
            self._revisar()
            self.ventana.refrescar_vivo()
        except Exception as e:  # el reloj nunca debe detenerse
            print("Error en el ciclo:", e)
        finally:
            self.ventana.after(1000, self._tick)

    def _estado(self, tipo, titulo, hora, sonido, n=0):
        return {"tipo": tipo, "titulo": titulo, "hora": hora,
                "sonido": sonido, "n": n}

    def _revisar(self):
        ahora = datetime.now()
        marca = time.time()

        for a in self.datos["alarmas"]:
            if a["activa"] and self.momento(a) <= ahora:
                # apenas suena: pasa a mañana y queda desactivada
                a["activa"] = False
                a["fecha"] = (date.today() + timedelta(days=1)).isoformat()
                self.guardar()
                sonido = a["sonido"] if a["sonido"] and os.path.exists(a["sonido"]) \
                    else self.sonido_actual()
                self.cola.append(self._estado(
                    "alarma", a["nombre"] or "Alarma",
                    f"{a['hora']:02d}:{a['minuto']:02d}", sonido))
                self.ventana.refrescar_lista()

        for t in list(self.temporizadores):
            if t["corriendo"] and t["fin"] <= marca:
                self.temporizadores.remove(t)
                self.cola.append(self._estado(
                    "temporizador", t["nombre"] or "Temporizador",
                    ahora.strftime("%H:%M"),
                    self.sonido_actual()))

        for r in list(self.reposiciones):
            if r["cuando"] <= ahora:
                self.reposiciones.remove(r)
                self.cola.append(r["estado"])

        if not self.sonando and self.cola:
            self._sonar(self.cola.pop(0))

    # ------------------------------------------------ alarma sonando
    def permite_reponer(self, estado):
        return (estado["tipo"] == "alarma" and
                estado["n"] < self.datos["ajustes"]["max_repeticiones"])

    def _sonar(self, estado):
        self.sonando = estado
        self.repro.reproducir(estado["sonido"])
        self.pantalla = PantallaSonando(
            self, estado, completa=self.pantalla_apagada is not None)

    def _cerrar_sonido(self):
        self.repro.detener()
        if self.pantalla is not None:
            self.pantalla.destroy()
            self.pantalla = None
        self.sonando = None

    def apagar(self):
        if self.sonando:
            self._cerrar_sonido()

    def reponer(self):
        if not self.sonando or not self.permite_reponer(self.sonando):
            return
        estado = dict(self.sonando)
        estado["n"] += 1
        minutos = self.datos["ajustes"]["snooze_min"]
        self.reposiciones.append({
            "cuando": datetime.now() + timedelta(minutes=minutos),
            "estado": estado})
        self._cerrar_sonido()

    # --------------------------------------- pantalla apagada / fondo
    def activar_pantalla_apagada(self):
        if self.pantalla_apagada is None:
            self.pantalla_apagada = PantallaApagada(self)

    def cerrar_pantalla_apagada(self):
        if self.pantalla_apagada is not None:
            self.pantalla_apagada.destroy()
            self.pantalla_apagada = None

    def a_segundo_plano(self):
        self.ventana.withdraw()
        if self.chip is None:
            self.chip = ChipSegundoPlano(self)

    def restaurar(self):
        if self.chip is not None:
            self.chip.destroy()
            self.chip = None
        self.cron = {"corriendo": False, "inicio": 0.0,
                     "acumulado": 0.0, "vueltas": []}
        self.ventana.deiconify()
        self.ventana.lift()
        self.ventana.focus_force()

    def salir(self):
        self.repro.detener()
        self.ventana.destroy()


def main():
    ctrl = Controlador()
    if "--segundo-plano" in sys.argv:
        ctrl.ventana.after(100, ctrl.a_segundo_plano)
    ctrl.ventana.mainloop()


if __name__ == "__main__":
    main()
