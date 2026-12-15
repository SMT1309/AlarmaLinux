#!/usr/bin/env python3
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
"""Interfaz principal: ventana, pestañas, alarmas, ajustes y bandeja del sistema."""

import calendar
import json
import tkinter as tk
from datetime import datetime, timedelta
from pathlib import Path
from tkinter import font as tkfont
from tkinter import messagebox
from uuid import uuid4

import reloj_mundial
from audio import Sonido

try:
    from PIL import Image, ImageDraw, ImageTk
except ImportError:  # sin Pillow: fondo liso
    Image = ImageDraw = ImageTk = None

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


def posicion_esquina(app, ancho, alto, margen=16, panel=48):
    """Coordenadas para pegar una ventana a la esquina elegida (deja sitio al panel)."""
    esquina = app.cfg.get("esquina", "abajo-derecha")
    x = margen if esquina.endswith("izquierda") else app.winfo_screenwidth() - ancho - margen
    if esquina.startswith("arriba"):
        y = margen + panel
    else:
        y = app.winfo_screenheight() - alto - margen - panel
    return x, y


class Burbuja(tk.Toplevel):
    """Ventanita con el logo en una esquina: al pulsarla se abre la app."""

    TAM = 64

    def __init__(self, app):
        super().__init__(app)
        t = app.tema
        self.app = app
        self.overrideredirect(True)
        try:
            self.attributes("-topmost", True)
        except tk.TclError:
            pass
        self.configure(bg=t["borde"])
        self.imagen = self._cargar_logo()
        if self.imagen:
            lbl = tk.Label(self, image=self.imagen, bg=t["boton"], cursor="hand2")
        else:
            lbl = tk.Label(self, text="⏰", font=(app.fuente, 26), bg=t["boton"],
                           fg=t["texto"], cursor="hand2")
        lbl.pack(padx=3, pady=3)
        menu = tk.Menu(self, tearoff=0)
        menu.add_command(label="Abrir", command=app.mostrar_ventana)
        menu.add_command(label="Salir", command=lambda: app.cerrar(self))
        lbl.bind("<Button-1>", lambda e: app.mostrar_ventana())
        lbl.bind("<Button-3>", lambda e: menu.tk_popup(e.x_root, e.y_root))
        self.colocar()

    def _cargar_logo(self):
        if not ICONO.exists():
            return None
        try:
            if Image and ImageTk:
                img = Image.open(ICONO).convert("RGBA").resize((self.TAM, self.TAM))
                return ImageTk.PhotoImage(img)
            img = tk.PhotoImage(file=str(ICONO))
            return img.subsample(max(1, img.width() // self.TAM))
        except (tk.TclError, OSError):
            return None

    def colocar(self):
        self.update_idletasks()
        x, y = posicion_esquina(self.app, self.winfo_reqwidth(), self.winfo_reqheight())
        self.geometry(f"+{x}+{y}")


class Pendiente(tk.Frame):
    def __init__(self, master, app, nombre):
        t = app.tema
        super().__init__(master, bg=t["lista"])
        tk.Label(self, text=f"{nombre}\nPróximamente", bg=t["lista"], fg=t["texto"],
                 font=(app.fuente, 18, "bold")).pack(expand=True)


ESQUINAS = ["abajo-derecha", "abajo-izquierda", "arriba-derecha", "arriba-izquierda"]


class Ajustes(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=app.tema["lista"])
        self.app = app
        oscuro = app.cfg.get("tema") == "oscuro"
        self._fila("Modo oscuro", "On" if oscuro else "Off", self.alternar_tema, oscuro)
        esquina = app.cfg.get("esquina", ESQUINAS[0])
        self._fila("Esquina del logo", esquina.replace("-", " "), self.cambiar_esquina,
                   False, 11)

    def _fila(self, texto, boton, comando, activo, tam=16):
        t = self.app.tema
        fila = tk.Frame(self, bg=t["lista"])
        fila.pack(fill="x")
        tk.Label(fila, text=texto, bg=t["lista"], fg=t["texto"],
                 font=(self.app.fuente, 16, "bold")).pack(side="left", padx=12, pady=10)
        self.app.hacer_boton(fila, boton, comando, tam, activo=activo).pack(
            side="right", padx=12)

    def alternar_tema(self):
        nuevo = "claro" if self.app.cfg.get("tema") == "oscuro" else "oscuro"
        self.app.after(0, self.app.cambiar_tema, nuevo)

    def cambiar_esquina(self):
        actual = self.app.cfg.get("esquina", ESQUINAS[0])
        i = ESQUINAS.index(actual) if actual in ESQUINAS else -1
        self.app.cfg["esquina"] = ESQUINAS[(i + 1) % len(ESQUINAS)]
        guardar_config(self.app.cfg)
        self.app.after(0, self.app.construir)


class Aplicacion(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Alarma")
        ancho, alto = 480, 580
        self.geometry(f"{ancho}x{alto}+{(self.winfo_screenwidth() - ancho) // 2}"
                      f"+{(self.winfo_screenheight() - alto) // 2}")
        self.minsize(400, 500)
        self.cfg = cargar_config()
        self.fuente = elegir_fuente(self)
        self.pestana = "alarma"
        self.vistas = {}
        self._pend = None
        if ICONO.exists():
            self._icono = tk.PhotoImage(file=str(ICONO))
            self.iconphoto(True, self._icono)
        self.protocol("WM_DELETE_WINDOW", self.cerrar)  # la X del sistema cierra del todo
        self.bind("<Configure>", self.al_cambiar_tamano)
        self.burbuja = None  # ventanita con el logo cuando la app está oculta
        self.gestor = GestorAlarmas(self)  # vigila las alarmas aunque la ventana esté oculta
        self.gestor.escuchas.append(self.actualizar_aviso)
        self.construir()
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
        self.aviso = tk.Frame(self, bg=t["activo"], highlightthickness=3,
                              highlightbackground=t["borde"])
        self.lbl_aviso = tk.Label(self.aviso, bg=t["activo"], fg="#000000",
                                  font=(f, 14, "bold"))
        self.lbl_aviso.pack(side="left", padx=8, pady=6)
        self.btn_rep = self.hacer_boton(self.aviso, "Reponer", self.gestor.reponer, 12)
        self.btn_rep.pack(side="right", padx=4, pady=4)
        self.hacer_boton(self.aviso, "Apagar", self.gestor.apagar, 12).pack(
            side="right", padx=4, pady=4)
        self.vistas.clear()
        self.mostrar(self.pestana)
        self.actualizar_aviso()
        self.actualizar_reloj()
        self.after(50, self.redibujar_fondo)

    def fabrica(self, nombre):
        """Crea la vista de cada pestaña."""
        if nombre == "alarma":
            return PantallaAlarmas(self.contenedor, self)
        if nombre == "temporizador":
            return PantallaTemporizador(self.contenedor, self)
        if nombre == "tiempo":
            return PantallaTiempoReal(self.contenedor, self)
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

    def actualizar_aviso(self):
        """Barra inferior con Apagar/Reponer mientras suena una alarma o temporizador."""
        if not getattr(self, "aviso", None):
            return
        s = self.gestor.sonando if self.gestor else None
        if not s:
            self.aviso.grid_remove()
            return
        temp = s.get("tipo") == "temporizador"
        n = s.get("repeticiones", 0)
        self.lbl_aviso.configure(
            text="Temporizador terminado" if temp
            else f"Suena: {hora_texto(s['hora'], s['minuto'])}"
            + (f" ({n}/{MAX_REPETICIONES})" if n else ""))
        self.btn_rep.configure(text="+1 min" if temp else "Reponer")
        self.aviso.grid(row=4, column=0, columnspan=5, sticky="ew", padx=8, pady=(0, 8))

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
        img = hacer_degradado(w, h, self.tema["degradado"])
        ImageDraw.Draw(img).rectangle([0, 0, w - 1, h - 1], outline=self.tema["borde"], width=5)
        self._fondo_img = ImageTk.PhotoImage(img)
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

    # ---------- segundo plano
    def ocultar(self):
        """La X de la app no cierra: esconde la ventana y deja el logo en una esquina."""
        self.withdraw()
        if self.burbuja is None or not self.burbuja.winfo_exists():
            self.burbuja = Burbuja(self)
        else:
            self.burbuja.deiconify()
            self.burbuja.colocar()

    def mostrar_ventana(self):
        if self.burbuja is not None and self.burbuja.winfo_exists():
            self.burbuja.withdraw()
        self.deiconify()
        self.lift()
        self.focus_force()

    def cerrar(self, padre=None):
        """Cierra la app del todo (mata el proceso), avisando si hay algo activo."""
        g = self.gestor
        if g and (any(a["activa"] for a in g.alarmas)
                  or any(t["estado"] == "corriendo" for t in g.temporizadores)):
            if not messagebox.askyesno(
                    "Salir", "Hay alarmas o temporizadores activos y no sonarán si "
                    "cierras la app.\n¿Cerrar de todos modos?", parent=padre or self):
                return
        self.salir()

    def salir(self):
        self.gestor.sonido.detener()
        self.destroy()


ARCHIVO = Path.home() / ".config" / "alarma" / "alarmas.json"
ARCHIVO_TEMP = ARCHIVO.with_name("temporizadores.json")
MAX_REPETICIONES = 5  # veces que se puede repetir una alarma antes de apagarse
SEGUNDOS_SONANDO = 60  # si nadie responde, se calla sola y se repone
MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio",
         "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]


def hora_texto(h, m):
    return f"{h % 12 or 12}:{m:02d} {'am' if h < 12 else 'pm'}"


def fecha_corta(d):
    return f"{DIAS[d.weekday()][:3]}, {MESES[d.month - 1][:3]} {d.day}"


def proxima_ocurrencia(hora, minuto, desde=None):
    """Próxima vez que será esa hora: hoy si todavía no llega, si no, mañana."""
    ahora = desde or datetime.now()
    d = ahora.replace(hour=hora, minute=minuto, second=0, microsecond=0)
    return d if d > ahora else d + timedelta(days=1)


def cronometro(segundos):
    s = int(segundos + 0.999)  # redondea hacia arriba
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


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
        self.inicio_sonando = datetime.now()
        try:
            self.alarmas = json.loads(ARCHIVO.read_text())
        except (OSError, ValueError):
            self.alarmas = []
        try:
            self.temporizadores = json.loads(ARCHIVO_TEMP.read_text())
        except (OSError, ValueError):
            self.temporizadores = []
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
        a.pop("repeticiones", None)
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
        a["activa"] = not a["activa"]
        a.pop("posponida", None)
        a.pop("repeticiones", None)
        if a["activa"] and self.objetivo(a) <= datetime.now():  # la hora ya pasó
            a["fecha"] = proxima_ocurrencia(a["hora"], a["minuto"]).strftime("%Y-%m-%d")
        self.guardar()
        return True

    def apagar(self):
        a = self.sonando
        if not a:
            return
        self.sonando = None
        self.sonido.detener()
        if a.get("tipo") == "temporizador":
            a.update(estado="pausa", resta=a["total"], fin=None)  # listo para repetir
            self.guardar_temps()
        else:
            a["activa"] = False  # queda lista para mañana, pero apagada
            a.pop("posponida", None)
            a.pop("repeticiones", None)
            a["fecha"] = proxima_ocurrencia(a["hora"], a["minuto"]).strftime("%Y-%m-%d")
            self.guardar()

    def reponer(self):
        a = self.sonando
        if not a:
            return
        temp = a.get("tipo") == "temporizador"
        if not temp and a.get("repeticiones", 0) >= MAX_REPETICIONES:
            self.apagar()  # ya se repitió el máximo: se apaga y queda para mañana
            return
        self.sonando = None
        self.sonido.detener()
        if temp:  # un minuto más
            fin = datetime.now() + timedelta(minutes=1)
            a.update(estado="corriendo", fin=fin.isoformat())
            self.guardar_temps()
        else:
            a["repeticiones"] = a.get("repeticiones", 0) + 1
            nueva = datetime.now() + timedelta(minutes=a.get("reponer", 5))
            a["posponida"] = nueva.isoformat(timespec="seconds")
            self.guardar()

    # ----- temporizadores
    @staticmethod
    def restante_temporizador(tmp):
        if tmp["estado"] == "corriendo":
            return max((datetime.fromisoformat(tmp["fin"]) - datetime.now()).total_seconds(), 0)
        return tmp["resta"]

    def guardar_temps(self):
        ARCHIVO_TEMP.parent.mkdir(parents=True, exist_ok=True)
        ARCHIVO_TEMP.write_text(json.dumps(self.temporizadores, indent=2))
        self._avisar()

    def agregar_temporizador(self, segundos):
        self.temporizadores.append(dict(id=uuid4().hex[:8], tipo="temporizador",
                                        total=segundos, resta=segundos,
                                        estado="pausa", fin=None))
        self.guardar_temps()

    def eliminar_temporizador(self, tmp):
        if self.sonando is tmp:
            self.sonando = None
            self.sonido.detener()
        self.temporizadores = [x for x in self.temporizadores if x["id"] != tmp["id"]]
        self.guardar_temps()

    def alternar_temporizador(self, tmp):
        if tmp["estado"] == "corriendo":
            tmp.update(resta=self.restante_temporizador(tmp), estado="pausa", fin=None)
        else:
            fin = datetime.now() + timedelta(seconds=tmp["resta"])
            tmp.update(estado="corriendo", fin=fin.isoformat())
        self.guardar_temps()

    def disparar(self, a):
        self.sonando = a
        self.inicio_sonando = datetime.now()
        if a.get("tipo") != "temporizador":  # al sonar, la alarma ya queda para mañana
            a.pop("posponida", None)
            d = proxima_ocurrencia(a["hora"], a["minuto"])
            a["fecha"] = d.strftime("%Y-%m-%d")
            self.guardar()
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
                        a.pop("posponida", None)
                        a["fecha"] = proxima_ocurrencia(
                            a["hora"], a["minuto"], ahora).strftime("%Y-%m-%d")
                        self.guardar()
                    else:
                        self.disparar(a)
                    break
            for tmp in self.temporizadores:
                if (self.sonando is None and tmp["estado"] == "corriendo"
                        and datetime.fromisoformat(tmp["fin"]) <= ahora):
                    self.disparar(tmp)
        elif (ahora - self.inicio_sonando).total_seconds() >= SEGUNDOS_SONANDO:
            # nadie respondió: se calla sola y se repone (el temporizador se apaga)
            if self.sonando.get("tipo") == "temporizador":
                self.apagar()
            else:
                self.reponer()
        elif not self.sonido.activo:
            self.app.bell()  # sin audio disponible, al menos el pitido del sistema
        self.app.after(1000 - ahora.microsecond // 1000, self.tic)


class PantallaAlarmas(tk.Frame):
    """Pestaña 'Alarma': lista de alarmas con interruptor On/Off."""

    def __init__(self, master, app):
        t = app.tema
        super().__init__(master, bg=t["lista"])
        self.app, self.gestor = app, app.gestor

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
            dt = datetime(anio, mes, dia, h % 12 + (12 if self.pm else 0), mi)
            if dt <= datetime.now():  # esa hora ya pasó: se pasa a la próxima vez que llegue
                dt = proxima_ocurrencia(dt.hour, dt.minute)
            return dt, rep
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


class PantallaTemporizador(tk.Frame):
    """Pestaña 'temporizador': varios temporizadores con Iniciar/Pausa."""

    def __init__(self, master, app):
        super().__init__(master, bg=app.tema["lista"])
        self.app, self.gestor = app, app.gestor
        self.etiquetas = {}
        self.lista = tk.Frame(self, bg=app.tema["lista"])
        self.lista.pack(fill="both", expand=True, padx=6, pady=6)
        self.gestor.escuchas.append(self.refrescar)
        self.bind("<Destroy>", self._al_destruir)
        self.refrescar()
        self._tic()

    def _al_destruir(self, evento):
        if evento.widget is self and self.refrescar in self.gestor.escuchas:
            self.gestor.escuchas.remove(self.refrescar)

    def agregar(self):
        NuevoTemporizador(self.app, self.gestor)

    def refrescar(self):
        if not self.winfo_exists():
            return
        t, f = self.app.tema, self.app.fuente
        for w in self.lista.winfo_children():
            w.destroy()
        self.etiquetas.clear()
        if not self.gestor.temporizadores:
            tk.Label(self.lista, text="Sin temporizadores\nPulsa + para crear uno",
                     bg=t["lista"], fg=t["texto"], font=(f, 16, "bold")).pack(pady=40)
        for tmp in self.gestor.temporizadores:
            self._fila(tmp)

    def _fila(self, tmp):
        t, f = self.app.tema, self.app.fuente
        fila = tk.Frame(self.lista, bg=t["borde"])
        fila.pack(fill="x", padx=4, pady=4)
        for c, peso in enumerate((4, 3, 1)):
            fila.columnconfigure(c, weight=peso, uniform="fila")
        lbl = tk.Label(fila, bg=t["boton"], fg=t["texto"], font=(f, 22, "bold"),
                       text=cronometro(self.gestor.restante_temporizador(tmp)))
        lbl.grid(row=0, column=0, sticky="nsew", padx=3, pady=3, ipady=8)
        self.etiquetas[tmp["id"]] = (lbl, tmp)
        corriendo = tmp["estado"] == "corriendo"
        self.app.hacer_boton(fila, "Pausa" if corriendo else "Iniciar",
                             lambda tmp=tmp: self.gestor.alternar_temporizador(tmp), 14,
                             activo=corriendo).grid(row=0, column=1, sticky="nsew",
                                                    padx=3, pady=3)
        self.app.hacer_boton(fila, "X", lambda tmp=tmp: self.gestor.eliminar_temporizador(tmp),
                             14).grid(row=0, column=2, sticky="nsew", padx=3, pady=3)

    def _tic(self):
        if not self.winfo_exists():
            return
        for lbl, tmp in self.etiquetas.values():
            lbl.configure(text=cronometro(self.gestor.restante_temporizador(tmp)))
        self.app.after(250, self._tic)


class NuevoTemporizador(tk.Toplevel):
    """Ventana para crear un temporizador (horas, minutos y segundos)."""

    def __init__(self, app, gestor):
        super().__init__(app)
        t, f = app.tema, app.fuente
        self.app, self.gestor = app, gestor
        self.title("Nuevo temporizador")
        self.configure(bg=t["lista"])
        self.resizable(False, False)
        self.transient(app)
        self.geometry(f"+{app.winfo_rootx() + 20}+{app.winfo_rooty() + 60}")
        self.v = {k: tk.StringVar(value=x) for k, x in (("h", "00"), ("m", "05"), ("s", "00"))}

        barra = tk.Frame(self, bg=t["lista"])
        barra.pack(fill="x", padx=8, pady=8)
        tk.Label(barra, text="Temporizador", bg=t["panel"], fg=t["texto"],
                 font=(f, 20, "bold"), highlightthickness=3,
                 highlightbackground=t["borde"]).pack(side="left", fill="x", expand=True)
        app.hacer_boton(barra, "X", self.destroy, 20).pack(side="right", padx=(6, 0), fill="y")
        app.hacer_boton(barra, "✓", self.aceptar, 20, activo=True).pack(
            side="right", padx=(6, 0), fill="y")

        caja = tk.Frame(self, bg=t["panel"], highlightthickness=3,
                        highlightbackground=t["borde"])
        caja.pack(fill="x", padx=8)
        fila = tk.Frame(caja, bg=t["panel"])
        fila.pack(pady=14)
        for clave, hasta, rotulo in (("h", 99, "h"), ("m", 59, "m"), ("s", 59, "s")):
            tk.Spinbox(fila, from_=0, to=hasta, width=2, wrap=True, format="%02.0f",
                       textvariable=self.v[clave], font=(f, 28, "bold"), justify="center",
                       bg=t["panel"], fg=t["texto"], buttonbackground=t["boton"],
                       relief="flat", highlightthickness=0).pack(side="left")
            tk.Label(fila, text=rotulo, bg=t["panel"], fg=t["texto"],
                     font=(f, 16, "bold")).pack(side="left", padx=(2, 10))

        rapidos = tk.Frame(self, bg=t["lista"])
        rapidos.pack(fill="x", padx=8, pady=8)
        for texto, seg in (("1 min", 60), ("5 min", 300), ("10 min", 600), ("30 min", 1800)):
            app.hacer_boton(rapidos, texto, lambda seg=seg: self.poner(seg), 12).pack(
                side="left", expand=True, fill="x", padx=2)
        try:
            self.wait_visibility()
            self.grab_set()
        except tk.TclError:
            pass

    def poner(self, seg):
        self.v["h"].set(f"{seg // 3600:02d}")
        self.v["m"].set(f"{seg % 3600 // 60:02d}")
        self.v["s"].set(f"{seg % 60:02d}")

    def aceptar(self):
        try:
            total = (int(self.v["h"].get()) * 3600 + int(self.v["m"].get()) * 60
                     + int(self.v["s"].get()))
        except ValueError:
            total = 0
        if total <= 0:
            self.app.bell()
            return
        self.gestor.agregar_temporizador(total)
        self.destroy()


class ListaDesplazable(tk.Frame):
    """Marco con desplazamiento (rueda del ratón) para listas largas."""

    def __init__(self, master, fondo):
        super().__init__(master, bg=fondo)
        self.lienzo = tk.Canvas(self, bg=fondo, highlightthickness=0)
        self.interior = tk.Frame(self.lienzo, bg=fondo)
        ventana = self.lienzo.create_window((0, 0), window=self.interior, anchor="nw")
        self.lienzo.pack(fill="both", expand=True)
        self.lienzo.bind("<Configure>",
                         lambda e: self.lienzo.itemconfigure(ventana, width=e.width))
        self.interior.bind("<Configure>",
                           lambda e: self.lienzo.configure(scrollregion=self.lienzo.bbox("all")))

    def rueda(self, w=None):
        w = w or self
        w.bind("<Button-4>", lambda e: self.lienzo.yview_scroll(-1, "units"))
        w.bind("<Button-5>", lambda e: self.lienzo.yview_scroll(1, "units"))
        for hijo in w.winfo_children():
            self.rueda(hijo)


class PantallaTiempoReal(tk.Frame):
    """Pestaña 'Tiempo Real': reloj mundial, la hora en cada país elegido."""

    def __init__(self, master, app):
        t = app.tema
        super().__init__(master, bg=t["lista"])
        self.app = app
        self.lista = ListaDesplazable(self, t["lista"])
        self.lista.pack(fill="both", expand=True, padx=6, pady=6)
        self.filas = []  # (nombre, etiqueta de hora, etiqueta de fecha y diferencia)
        self.refrescar()
        self._tic()

    def zonas(self):
        return [n for n in self.app.cfg.get("zonas", reloj_mundial.POR_DEFECTO)
                if n in reloj_mundial.ZONAS]

    def agregar(self):
        if reloj_mundial.ZONAS:
            ElegirPais(self.app, self.anadir)
        else:
            self.app.bell()

    def anadir(self, nombre):
        zonas = self.zonas()
        if nombre not in zonas:
            zonas.append(nombre)
        self.app.cfg["zonas"] = zonas
        guardar_config(self.app.cfg)
        self.refrescar()

    def quitar(self, nombre):
        self.app.cfg["zonas"] = [n for n in self.zonas() if n != nombre]
        guardar_config(self.app.cfg)
        self.refrescar()

    def refrescar(self):
        t, f = self.app.tema, self.app.fuente
        for w in self.lista.interior.winfo_children():
            w.destroy()
        self.filas.clear()
        self._fila(None)  # la hora de esta computadora, siempre arriba
        for nombre in self.zonas():
            self._fila(nombre)
        if not reloj_mundial.ZONAS:
            tk.Label(self.lista.interior, bg=t["lista"], fg=t["texto"], font=(f, 13, "bold"),
                     text="Faltan las zonas horarias.\nInstala: sudo apt install tzdata"
                     ).pack(pady=30)
        self.lista.rueda()
        self._actualizar()

    def _fila(self, nombre):
        t, f = self.app.tema, self.app.fuente
        fila = tk.Frame(self.lista.interior, bg=t["borde"])
        fila.pack(fill="x", padx=4, pady=4)
        for c, peso in enumerate((5, 4, 3, 1)):
            fila.columnconfigure(c, weight=peso, uniform="fila")
        tk.Label(fila, text=(nombre or "Tu hora").replace(" · ", "\n"), bg=t["boton"],
                 fg=t["texto"], font=(f, 12, "bold"), justify="left", anchor="w",
                 padx=8).grid(row=0, column=0, sticky="nsew", padx=3, pady=3, ipady=6)
        hora = tk.Label(fila, bg=t["boton"], fg=t["texto"], font=(f, 18, "bold"))
        hora.grid(row=0, column=1, sticky="nsew", padx=3, pady=3)
        info = tk.Label(fila, bg=t["boton"], fg=t["texto"], font=(f, 11, "bold"))
        info.grid(row=0, column=2, sticky="nsew", padx=3, pady=3)
        if nombre:
            self.app.hacer_boton(fila, "X", lambda n=nombre: self.quitar(n), 12).grid(
                row=0, column=3, sticky="nsew", padx=3, pady=3)
        else:
            tk.Label(fila, bg=t["boton"]).grid(row=0, column=3, sticky="nsew", padx=3, pady=3)
        self.filas.append((nombre, hora, info))

    def _actualizar(self):
        for nombre, hora, info in self.filas:
            dt = reloj_mundial.ahora_en(nombre) if nombre else datetime.now()
            dif = (reloj_mundial.texto_diferencia(reloj_mundial.diferencia_con_local(nombre))
                   if nombre else "Tu zona")
            hora.configure(text=hora_texto(dt.hour, dt.minute))
            info.configure(text=f"{fecha_corta(dt)}\n{dif}")

    def _tic(self):
        if not self.winfo_exists():
            return
        self._actualizar()
        self.app.after(1000 - datetime.now().microsecond // 1000, self._tic)


class ElegirPais(tk.Toplevel):
    """Ventana con buscador para agregar un país al reloj mundial."""

    def __init__(self, app, al_elegir):
        super().__init__(app)
        t, f = app.tema, app.fuente
        self.al_elegir = al_elegir
        self.title("Agregar país")
        self.configure(bg=t["lista"])
        self.transient(app)
        self.geometry(f"380x480+{app.winfo_rootx() + 20}+{app.winfo_rooty() + 40}")

        barra = tk.Frame(self, bg=t["lista"])
        barra.pack(fill="x", padx=8, pady=8)
        tk.Label(barra, text="Agregar país", bg=t["panel"], fg=t["texto"],
                 font=(f, 20, "bold"), highlightthickness=3,
                 highlightbackground=t["borde"]).pack(side="left", fill="x", expand=True)
        app.hacer_boton(barra, "X", self.destroy, 20).pack(side="right", padx=(6, 0), fill="y")
        app.hacer_boton(barra, "✓", self.aceptar, 20, activo=True).pack(
            side="right", padx=(6, 0), fill="y")

        self.texto = tk.StringVar()
        entrada = tk.Entry(self, textvariable=self.texto, font=(f, 16, "bold"),
                           bg=t["panel"], fg=t["texto"], insertbackground=t["texto"],
                           relief="flat", highlightthickness=3,
                           highlightbackground=t["borde"], highlightcolor=t["borde"])
        entrada.pack(fill="x", padx=8, pady=(0, 8))
        marco = tk.Frame(self, bg=t["lista"])
        marco.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        self.lb = tk.Listbox(marco, font=(f, 14, "bold"), bg=t["panel"], fg=t["texto"],
                             selectbackground=t["activo"], selectforeground="#000000",
                             relief="flat", highlightthickness=3, activestyle="none",
                             highlightbackground=t["borde"], exportselection=False)
        barra_v = tk.Scrollbar(marco, command=self.lb.yview)
        self.lb.configure(yscrollcommand=barra_v.set)
        barra_v.pack(side="right", fill="y")
        self.lb.pack(side="left", fill="both", expand=True)
        self.lb.bind("<Double-Button-1>", lambda e: self.aceptar())
        entrada.bind("<Return>", lambda e: self.aceptar())
        self.texto.trace_add("write", self.filtrar)
        self.filtrar()
        entrada.focus_set()
        try:
            self.wait_visibility()
            self.grab_set()
        except tk.TclError:
            pass

    def filtrar(self, *_):
        self.lb.delete(0, "end")
        for nombre in reloj_mundial.buscar(self.texto.get()):
            self.lb.insert("end", nombre)
        if self.lb.size():
            self.lb.selection_set(0)

    def aceptar(self):
        sel = self.lb.curselection()
        if sel:
            self.al_elegir(self.lb.get(sel[0]))
            self.destroy()
