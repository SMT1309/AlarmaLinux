#!/usr/bin/env python3
# Alarma - aplicación de alarma para Linux
# Copyright (C) 2026 Santiago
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
"""Interfaz principal: ventana, pestañas, alarmas, ajustes y bandeja del sistema."""

import calendar
import json
import queue
import threading
import tkinter as tk
from datetime import datetime, timedelta
from pathlib import Path
from tkinter import font as tkfont
from uuid import uuid4

from audio import Sonido

try:
    from PIL import Image, ImageDraw, ImageTk
except ImportError:  # sin Pillow: fondo liso y sin bandeja
    Image = ImageDraw = ImageTk = None
try:
    import pystray
except ImportError:
    pystray = None

BASE = Path(__file__).resolve().parent
ICONO = BASE / "assets" / "icono.png"
CONFIG = Path.home() / ".config" / "alarma" / "config.json"

DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
MESES_CORTO = ["ene", "feb", "mar", "abr", "may", "jun",
         "jul", "ago", "sep", "oct", "nov", "dic"]

TEMAS = {
    "claro": {"degradado": ["#00c8ff", "#0040ff", "#3a3aff"], "panel": "#00c8ff",
              "boton": "#0a5cff", "lista": "#0a4ad6", "activo": "#00ffa0",
              "texto": "#000000", "borde": "#000000"},
    "oscuro": {"degradado": ["#02040f", "#0a1a5c", "#1b0a4a"], "panel": "#0b2a66",
               "boton": "#0a1a5c", "lista": "#060d2e", "activo": "#00e08a",
               "texto": "#d9f4ff", "borde": "#00c8ff"},
}


def cargar_config():
    try:
        return json.loads(CONFIG.read_text())
    except (OSError, ValueError):
        return {"tema": "claro"}


def guardar_config(cfg):
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps(cfg, indent=2))


def elegir_fuente(root):
    disponibles = set(tkfont.families(root))
    for nombre in ("Rajdhani", "Chakra Petch", "Orbitron", "DejaVu Sans Mono"):
        if nombre in disponibles:
            return nombre
    return "TkDefaultFont"


def mezclar(colores, t):
    """Color intermedio (0..1) a lo largo de una lista de colores #rrggbb."""
    t *= len(colores) - 1
    i = min(int(t), len(colores) - 2)
    f = t - i
    a = [int(colores[i][k:k + 2], 16) for k in (1, 3, 5)]
    b = [int(colores[i + 1][k:k + 2], 16) for k in (1, 3, 5)]
    return tuple(round(x + (y - x) * f) for x, y in zip(a, b))


def hacer_degradado(ancho, alto, colores):
    img = Image.new("RGB", (ancho, alto))
    dib = ImageDraw.Draw(img)
    n = ancho + alto
    for k in range(n):  # líneas diagonales
        dib.line([(k, 0), (k - alto, alto)], fill=mezclar(colores, k / n), width=2)
    return img


class Bandeja:
    """Icono en la bandeja del sistema (necesita pystray y Pillow)."""

    def __init__(self, abrir, salir):
        self.icono = None
        if pystray and Image and ICONO.exists():
            menu = pystray.Menu(
                pystray.MenuItem("Abrir", lambda *_: abrir(), default=True),
                pystray.MenuItem("Salir", lambda *_: salir()))
            self.icono = pystray.Icon("alarma", Image.open(ICONO), "Alarma", menu)

    @property
    def disponible(self):
        return self.icono is not None

    def iniciar(self):
        threading.Thread(target=self.icono.run, daemon=True).start()

    def detener(self):
        if self.icono:
            self.icono.stop()


class Pendiente(tk.Frame):
    def __init__(self, master, app, nombre):
        t = app.tema
        super().__init__(master, bg=t["lista"])
        tk.Label(self, text=f"{nombre}\nPróximamente", bg=t["lista"], fg=t["texto"],
                 font=(app.fuente, 18, "bold")).pack(expand=True)


class Ajustes(tk.Frame):
    def __init__(self, master, app):
        t = app.tema
        super().__init__(master, bg=t["lista"])
        self.app = app
        oscuro = app.cfg.get("tema") == "oscuro"
        tk.Label(self, text="Modo oscuro", bg=t["lista"], fg=t["texto"],
                 font=(app.fuente, 16, "bold")).pack(side="left", padx=12, pady=12)
        app.hacer_boton(self, "On" if oscuro else "Off", self.alternar, 16,
                        activo=oscuro).pack(side="right", padx=12)

    def alternar(self):
        nuevo = "claro" if self.app.cfg.get("tema") == "oscuro" else "oscuro"
        self.app.after(0, self.app.cambiar_tema, nuevo)


class Aplicacion(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Alarma")
        self.geometry("480x580")
        self.minsize(400, 500)
        self.cfg = cargar_config()
        self.fuente = elegir_fuente(self)
        self.cola = queue.Queue()
        self.pestana = "alarma"
        self.vistas = {}
        self._pend = None
        if ICONO.exists():
            self._icono = tk.PhotoImage(file=str(ICONO))
            self.iconphoto(True, self._icono)
        self.protocol("WM_DELETE_WINDOW", self.ocultar)
        self.bind("<Configure>", self.al_cambiar_tamano)
        self.bandeja = Bandeja(lambda: self.cola.put("abrir"),
                               lambda: self.cola.put("salir"))
        if self.bandeja.disponible:
            self.bandeja.iniciar()
        self.gestor = GestorAlarmas(self)  # vigila las alarmas aunque la ventana esté oculta
        self.construir()
        self.revisar_cola()
        self.tic()

    # ---------- interfaz ----------
    def hacer_boton(self, master, texto, comando, tam=14, activo=False, color=None):
        t = self.tema
        return tk.Button(
            master, text=texto, command=comando, font=(self.fuente, tam, "bold"),
            bg=color or (t["activo"] if activo else t["boton"]), fg=t["texto"],
            activebackground=t["panel"], activeforeground=t["texto"],
            relief="flat", bd=0, highlightthickness=3, cursor="hand2",
            highlightbackground=t["borde"], highlightcolor=t["borde"], padx=8, pady=2)

    def construir(self):
        for w in self.winfo_children():
            w.destroy()
        t = self.tema = TEMAS[self.cfg.get("tema", "claro")]
        f = self.fuente
        self.configure(bg=t["boton"])
        self.fondo = tk.Label(self, bd=0, bg=t["boton"])
        self.fondo.place(relwidth=1, relheight=1)
        for c, peso in enumerate((1, 1, 1, 0, 0)):
            self.columnconfigure(c, weight=peso)
        self.rowconfigure(3, weight=1)

        self.botones = {}
        pestanas = [("alarma", "Alarma", 0, 0), ("tiempo", "Tiempo Real", 0, 1),
                    ("temporizador", "temporizador", 0, 2), ("ajustes", "Ajustes", 1, 0)]
        for clave, texto, fila, col in pestanas:
            b = self.hacer_boton(self, texto, lambda k=clave: self.mostrar(k), 13)
            b.grid(row=fila, column=col, sticky="nsew", padx=(8, 0), pady=(8, 0))
            self.botones[clave] = b
        self.hacer_boton(self, "+", self.agregar, 24).grid(
            row=0, column=3, rowspan=2, sticky="nsew", padx=(8, 0), pady=(8, 0))
        self.hacer_boton(self, "X", self.ocultar, 24, color=t["panel"]).grid(
            row=0, column=4, rowspan=2, sticky="nsew", padx=8, pady=(8, 0))

        panel = tk.Frame(self, bg=t["panel"], highlightthickness=4,
                         highlightbackground=t["borde"])
        panel.grid(row=2, column=0, columnspan=5, sticky="ew", padx=8, pady=10)
        self.lbl_hora = tk.Label(panel, bg=t["panel"], fg=t["texto"], font=(f, 40, "bold"))
        self.lbl_hora.pack(side="left", padx=14, pady=10)
        der = tk.Frame(panel, bg=t["panel"])
        der.pack(side="right", padx=14)
        self.lbl_dia = tk.Label(der, bg=t["panel"], fg=t["texto"], font=(f, 14, "bold"))
        self.lbl_dia.pack(anchor="e")
        self.lbl_fecha = tk.Label(der, bg=t["panel"], fg=t["texto"], font=(f, 30, "bold"))
        self.lbl_fecha.pack(anchor="e")

        self.contenedor = tk.Frame(self, bg=t["lista"], highlightthickness=4,
                                   highlightbackground=t["borde"])
        self.contenedor.grid(row=3, column=0, columnspan=5, sticky="nsew",
                             padx=8, pady=(0, 8))
        self.vistas.clear()
        self.mostrar(self.pestana)
        self.actualizar_reloj()
        self.after(50, self.redibujar_fondo)

    def fabrica(self, nombre):
        """Crea la vista de cada pestaña."""
        if nombre == "alarma":
            return PantallaAlarmas(self.contenedor, self)
        if nombre == "ajustes":
            return Ajustes(self.contenedor, self)
        return Pendiente(self.contenedor, self, nombre.capitalize())

    def mostrar(self, nombre):
        self.pestana = nombre
        for n, b in self.botones.items():
            b.configure(bg=self.tema["panel"] if n == nombre else self.tema["boton"])
        for v in self.vistas.values():
            v.pack_forget()
        if nombre not in self.vistas:
            self.vistas[nombre] = self.fabrica(nombre)
        self.vistas[nombre].pack(fill="both", expand=True)

    def agregar(self):
        vista = self.vistas.get(self.pestana)
        if hasattr(vista, "agregar"):
            vista.agregar()

    def cambiar_tema(self, nombre):
        self.cfg["tema"] = nombre
        guardar_config(self.cfg)
        self.construir()

    # ---------- fondo y reloj ----------
    def al_cambiar_tamano(self, evento):
        if evento.widget is not self:
            return
        if self._pend:
            self.after_cancel(self._pend)
        self._pend = self.after(120, self.redibujar_fondo)

    def redibujar_fondo(self):
        self._pend = None
        w, h = self.winfo_width(), self.winfo_height()
        if not ImageTk or w < 50 or h < 50:
            return
        self._fondo_img = ImageTk.PhotoImage(hacer_degradado(w, h, self.tema["degradado"]))
        self.fondo.configure(image=self._fondo_img)

    def actualizar_reloj(self):
        a = datetime.now()
        self.lbl_hora.configure(
            text=f"{a.hour % 12 or 12}:{a.minute:02d} {'am' if a.hour < 12 else 'pm'}")
        self.lbl_dia.configure(text=f"{DIAS[a.weekday()]}, {MESES_CORTO[a.month - 1]}")
        self.lbl_fecha.configure(text=str(a.day))
        return a

    def tic(self):
        a = self.actualizar_reloj()
        self.after(1000 - a.microsecond // 1000, self.tic)

    # ---------- segundo plano ----------
    def ocultar(self):
        """La X no cierra: esconde la app para que la alarma siga activa."""
        if self.bandeja.disponible:
            self.withdraw()
        else:
            self.iconify()

    def mostrar_ventana(self):
        self.deiconify()
        self.lift()
        self.focus_force()

    def salir(self):
        self.gestor.sonido.detener()
        self.bandeja.detener()
        self.destroy()

    def revisar_cola(self):
        """Atiende las órdenes del icono de la bandeja (otro hilo)."""
        try:
            while True:
                if self.cola.get_nowait() == "salir":
                    self.salir()
                    return
                self.mostrar_ventana()
        except queue.Empty:
            pass
        self.after(200, self.revisar_cola)


ARCHIVO = Path.home() / ".config" / "alarma" / "alarmas.json"
MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio",
         "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]


def hora_texto(h, m):
    return f"{h % 12 or 12}:{m:02d} {'am' if h < 12 else 'pm'}"


def fecha_corta(d):
    return f"{DIAS[d.weekday()][:3]}, {MESES[d.month - 1][:3]} {d.day}"


def restante(delta):
    s = max(int(delta.total_seconds()), 0)
    d, s = divmod(s, 86400)
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    return (f"{d}d " if d else "") + f"{h}h {m}m {s}s"


class GestorAlarmas:
    """Guarda las alarmas y revisa cada segundo si toca que suene alguna.

    Vive en la aplicación (no en una pantalla), así funciona aunque la
    ventana esté oculta. Cuando suena una alarma llama a
    app.sonar_alarma(alarma) si existe; la pantalla de alarma y el audio
    usan apagar() y reponer().
    """

    def __init__(self, app):
        self.app = app
        self.sonando = None
        self.escuchas = []  # funciones a llamar cuando cambian los datos
        self.sonido = Sonido()
        try:
            self.alarmas = json.loads(ARCHIVO.read_text())
        except (OSError, ValueError):
            self.alarmas = []
        self.tic()

    @staticmethod
    def objetivo(a):
        if a.get("posponida"):
            return datetime.fromisoformat(a["posponida"])
        return datetime.fromisoformat(a["fecha"]).replace(hour=a["hora"], minute=a["minuto"])

    def ordenadas(self):
        return sorted(self.alarmas, key=self.objetivo)

    def _avisar(self):
        for aviso in list(self.escuchas):
            aviso()

    def guardar(self):
        ARCHIVO.parent.mkdir(parents=True, exist_ok=True)
        ARCHIVO.write_text(json.dumps(self.alarmas, indent=2))
        self._avisar()

    def guardar_alarma(self, a):
        a.setdefault("id", uuid4().hex[:8])
        a["activa"] = True
        a.pop("posponida", None)
        if self.sonando and self.sonando["id"] == a["id"]:
            self.sonando = None
            self.sonido.detener()
        self.alarmas = [x for x in self.alarmas if x["id"] != a["id"]] + [a]
        self.guardar()

    def eliminar(self, a):
        if self.sonando and self.sonando["id"] == a["id"]:
            self.sonando = None
            self.sonido.detener()
        self.alarmas = [x for x in self.alarmas if x["id"] != a["id"]]
        self.guardar()

    def alternar(self, a):
        if not a["activa"] and self.objetivo(a) <= datetime.now():
            return False  # una hora pasada no se puede activar
        a["activa"] = not a["activa"]
        a.pop("posponida", None)
        self.guardar()
        return True

    def apagar(self):
        if self.sonando:
            self.sonando["activa"] = False
            self.sonando.pop("posponida", None)
            self.sonando = None
            self.sonido.detener()
            self.guardar()

    def reponer(self):
        if self.sonando:
            minutos = self.sonando.get("reponer", 5)
            nueva = datetime.now() + timedelta(minutes=minutos)
            self.sonando["posponida"] = nueva.isoformat(timespec="seconds")
            self.sonando = None
            self.sonido.detener()
            self.guardar()

    def disparar(self, a):
        self.sonando = a
        self.sonido.reproducir()
        gancho = getattr(self.app, "sonar_alarma", None)
        if gancho:
            gancho(a)
        else:
            self.app.mostrar_ventana()
        self._avisar()

    def tic(self):
        ahora = datetime.now()
        if self.sonando is None:
            for a in self.ordenadas():
                if a["activa"] and self.objetivo(a) <= ahora:
                    if ahora - self.objetivo(a) > timedelta(hours=1):
                        a["activa"] = False  # se pasó con la app/equipo apagado
                        self.guardar()
                    else:
                        self.disparar(a)
                    break
        elif not self.sonido.activo:
            self.app.bell()  # sin audio disponible, al menos el pitido del sistema
        self.app.after(1000 - ahora.microsecond // 1000, self.tic)


class PantallaAlarmas(tk.Frame):
    """Pestaña 'Alarma': lista de alarmas con interruptor On/Off."""

    def __init__(self, master, app):
        t, f = app.tema, app.fuente
        super().__init__(master, bg=t["lista"])
        self.app, self.gestor = app, app.gestor

        # Aviso cuando una alarma está sonando
        self.aviso = tk.Frame(self, bg=t["activo"], highlightthickness=3,
                              highlightbackground=t["borde"])
        self.lbl_aviso = tk.Label(self.aviso, bg=t["activo"], fg="#000000",
                                  font=(f, 14, "bold"))
        self.lbl_aviso.pack(side="left", padx=8, pady=6)
        app.hacer_boton(self.aviso, "Reponer", self.gestor.reponer, 12).pack(
            side="right", padx=4, pady=4)
        app.hacer_boton(self.aviso, "Apagar", self.gestor.apagar, 12).pack(
            side="right", padx=4, pady=4)

        self.lienzo = tk.Canvas(self, bg=t["lista"], highlightthickness=0)
        self.lista = tk.Frame(self.lienzo, bg=t["lista"])
        self.ventana = self.lienzo.create_window((0, 0), window=self.lista, anchor="nw")
        self.lienzo.pack(fill="both", expand=True, padx=6, pady=6)
        self.lienzo.bind("<Configure>",
                         lambda e: self.lienzo.itemconfigure(self.ventana, width=e.width))
        self.lista.bind("<Configure>",
                        lambda e: self.lienzo.configure(scrollregion=self.lienzo.bbox("all")))

        self.gestor.escuchas.append(self.refrescar)
        self.bind("<Destroy>", self._al_destruir)
        self.refrescar()

    def _al_destruir(self, evento):
        if evento.widget is self and self.refrescar in self.gestor.escuchas:
            self.gestor.escuchas.remove(self.refrescar)

    def agregar(self):
        Configurar(self.app, self.gestor, None)

    def refrescar(self):
        if not self.winfo_exists():
            return
        t, f = self.app.tema, self.app.fuente
        for w in self.lista.winfo_children():
            w.destroy()
        s = self.gestor.sonando
        if s:
            self.lbl_aviso.configure(text=f"Suena: {hora_texto(s['hora'], s['minuto'])}")
            self.aviso.pack(fill="x", padx=6, pady=(6, 0), before=self.lienzo)
        else:
            self.aviso.pack_forget()
        alarmas = self.gestor.ordenadas()
        if not alarmas:
            tk.Label(self.lista, text="Sin alarmas\nPulsa + para crear una",
                     bg=t["lista"], fg=t["texto"], font=(f, 16, "bold")).pack(pady=40)
        for a in alarmas:
            self._fila(a)
        self._rueda(self.lienzo)

    def _fila(self, a):
        t, f = self.app.tema, self.app.fuente
        fila = tk.Frame(self.lista, bg=t["borde"])
        fila.pack(fill="x", padx=4, pady=4)
        for c, peso in enumerate((3, 3, 2)):
            fila.columnconfigure(c, weight=peso, uniform="fila")
        d = self.gestor.objetivo(a)
        textos = (hora_texto(a["hora"], a["minuto"]), fecha_corta(d))
        for c, (texto, tam) in enumerate(zip(textos, (20, 13))):
            lbl = tk.Label(fila, text=texto, bg=t["boton"], fg=t["texto"],
                           font=(f, tam, "bold"), cursor="hand2")
            lbl.grid(row=0, column=c, sticky="nsew", padx=3, pady=3, ipady=8)
            lbl.bind("<Button-1>", lambda e, a=a: Configurar(self.app, self.gestor, a))
        self.app.hacer_boton(fila, "On" if a["activa"] else "Off",
                             lambda a=a: self._alternar(a), 20,
                             activo=a["activa"]).grid(row=0, column=2, sticky="nsew",
                                                      padx=3, pady=3)

    def _alternar(self, a):
        if not self.gestor.alternar(a):
            self.app.bell()

    def _rueda(self, w):
        w.bind("<Button-4>", lambda e: self.lienzo.yview_scroll(-1, "units"))
        w.bind("<Button-5>", lambda e: self.lienzo.yview_scroll(1, "units"))
        for hijo in w.winfo_children():
            self._rueda(hijo)


class Configurar(tk.Toplevel):
    """Ventana para crear o editar una alarma."""

    def __init__(self, app, gestor, alarma):
        super().__init__(app)
        t, f = app.tema, app.fuente
        self.app, self.gestor, self.alarma, self.t, self.f = app, gestor, alarma, t, f
        self.title("Configurar")
        self.configure(bg=t["lista"])
        self.resizable(False, False)
        self.transient(app)
        self.geometry(f"+{app.winfo_rootx() + 20}+{app.winfo_rooty() + 40}")

        if alarma:
            base = datetime.fromisoformat(alarma["fecha"]).replace(
                hour=alarma["hora"], minute=alarma["minuto"])
        else:
            base = datetime.now().replace(second=0, microsecond=0) + timedelta(hours=1)
        self.pm = base.hour >= 12
        valores = dict(h=base.hour % 12 or 12, mi=f"{base.minute:02d}", dia=base.day,
                       mes=base.month, anio=base.year,
                       rep=alarma["reponer"] if alarma else 5)
        self.v = {k: tk.StringVar(value=str(x)) for k, x in valores.items()}

        # Barra superior
        barra = tk.Frame(self, bg=t["lista"])
        barra.pack(fill="x", padx=8, pady=8)
        tk.Label(barra, text="Configurar", bg=t["panel"], fg=t["texto"],
                 font=(f, 22, "bold"), highlightthickness=3,
                 highlightbackground=t["borde"]).pack(side="left", fill="x", expand=True)
        app.hacer_boton(barra, "X", self.destroy, 20).pack(side="right", padx=(6, 0), fill="y")
        app.hacer_boton(barra, "✓", self.aceptar, 20, activo=True).pack(
            side="right", padx=(6, 0), fill="y")

        # Hora y fecha
        caja = tk.Frame(self, bg=t["borde"])
        caja.pack(fill="x", padx=8)
        izq = tk.Frame(caja, bg=t["panel"])
        izq.pack(side="left", fill="both", expand=True, padx=3, pady=3)
        fila_h = tk.Frame(izq, bg=t["panel"])
        fila_h.pack(padx=10, pady=14)
        self._spin(fila_h, "h", 1, 12, 2, 28).pack(side="left")
        tk.Label(fila_h, text=":", bg=t["panel"], fg=t["texto"],
                 font=(f, 28, "bold")).pack(side="left")
        self._spin(fila_h, "mi", 0, 59, 2, 28, "%02.0f").pack(side="left")
        self.btn_ampm = app.hacer_boton(fila_h, "pm" if self.pm else "am",
                                        self.alternar_ampm, 14)
        self.btn_ampm.pack(side="left", padx=(8, 0))

        der = tk.Frame(caja, bg=t["panel"])
        der.pack(side="left", fill="both", expand=True, padx=(0, 3), pady=3)
        self.lbl_fecha = tk.Label(der, bg=t["panel"], fg=t["texto"], font=(f, 15, "bold"))
        self.lbl_fecha.pack(pady=(8, 2))
        fila_f = tk.Frame(der, bg=t["panel"])
        fila_f.pack(pady=(0, 8))
        self._spin(fila_f, "dia", 1, 31, 2, 14).pack(side="left")
        self._spin(fila_f, "mes", 1, 12, 2, 14).pack(side="left", padx=3)
        self._spin(fila_f, "anio", base.year, base.year + 5, 4, 14).pack(side="left")

        # Reponer
        caja2 = tk.Frame(self, bg=t["panel"], highlightthickness=3,
                         highlightbackground=t["borde"])
        caja2.pack(fill="x", padx=8, pady=8)
        fila_r = tk.Frame(caja2, bg=t["panel"])
        fila_r.pack(pady=10)
        tk.Label(fila_r, text="Reponer:", bg=t["panel"], fg=t["texto"],
                 font=(f, 22, "bold")).pack(side="left")
        self._spin(fila_r, "rep", 1, 60, 3, 22).pack(side="left", padx=6)
        tk.Label(fila_r, text="min", bg=t["panel"], fg=t["texto"],
                 font=(f, 22, "bold")).pack(side="left")

        # Resumen con cuenta regresiva
        self.resumen = tk.Label(self, bg=t["panel"], fg=t["texto"], justify="left",
                                font=(f, 15, "bold"), highlightthickness=3,
                                highlightbackground=t["borde"], padx=12, pady=12)
        self.resumen.pack(fill="x", padx=8)
        if alarma:
            app.hacer_boton(self, "Eliminar alarma", self.eliminar, 12).pack(
                fill="x", padx=8, pady=8)
        else:
            tk.Frame(self, bg=t["lista"], height=8).pack()

        for var in self.v.values():
            var.trace_add("write", self.actualizar)
        self.actualizar()
        self._tic()
        try:
            self.wait_visibility()
            self.grab_set()
        except tk.TclError:
            pass

    def _spin(self, master, clave, desde, hasta, ancho, tam, formato=None):
        extra = {"format": formato} if formato else {}
        return tk.Spinbox(master, from_=desde, to=hasta, width=ancho, wrap=True,
                          textvariable=self.v[clave], font=(self.f, tam, "bold"),
                          bg=self.t["panel"], fg=self.t["texto"], justify="center",
                          buttonbackground=self.t["boton"], relief="flat",
                          highlightthickness=0, **extra)

    def alternar_ampm(self):
        self.pm = not self.pm
        self.btn_ampm.configure(text="pm" if self.pm else "am")
        self.actualizar()

    def leer(self):
        """Devuelve (fecha_hora, minutos_reponer) o None si los datos no valen."""
        try:
            h, mi = int(self.v["h"].get()), int(self.v["mi"].get())
            anio, mes = int(self.v["anio"].get()), int(self.v["mes"].get())
            dia, rep = int(self.v["dia"].get()), int(self.v["rep"].get())
            if not (1 <= h <= 12 and 0 <= mi <= 59 and 1 <= mes <= 12 and dia >= 1
                    and 1 <= rep <= 60 and 2000 <= anio <= 2100):
                return None
            dia = min(dia, calendar.monthrange(anio, mes)[1])
            return datetime(anio, mes, dia, h % 12 + (12 if self.pm else 0), mi), rep
        except ValueError:
            return None

    def actualizar(self, *_):
        datos = self.leer()
        if not datos:
            self.lbl_fecha.configure(text="")
            self.resumen.configure(text="Datos no válidos")
            return
        dt, rep = datos
        self.lbl_fecha.configure(text=f"{DIAS[dt.weekday()]},\n{MESES[dt.month - 1]} {dt.day}")
        falta = dt - datetime.now()
        cuenta = restante(falta) if falta.total_seconds() > 0 else "Esa hora ya pasó"
        self.resumen.configure(
            text=f"{hora_texto(dt.hour, dt.minute)} {DIAS[dt.weekday()]}, "
                 f"{MESES[dt.month - 1][:3]} {dt.day}\nReponer: {rep}min\n{cuenta}")

    def _tic(self):
        if self.winfo_exists():
            self.actualizar()
            self.app.after(1000, self._tic)

    def aceptar(self):
        datos = self.leer()
        if not datos or datos[0] <= datetime.now():
            self.app.bell()
            return
        dt, rep = datos
        a = dict(self.alarma or {})
        a.update(fecha=dt.strftime("%Y-%m-%d"), hora=dt.hour, minuto=dt.minute, reponer=rep)
        self.gestor.guardar_alarma(a)
        self.destroy()

    def eliminar(self):
        self.gestor.eliminar(self.alarma)
        self.destroy()
