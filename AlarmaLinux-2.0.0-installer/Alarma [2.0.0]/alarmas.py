# AlarmaLinux 2.0.0
# Copyright (C) 2026 AlarmaLinux
#
# Este programa es software libre: puedes redistribuirlo y/o modificarlo
# bajo los terminos de la Licencia Publica General GNU publicada por la
# Free Software Foundation, ya sea la version 3 de la Licencia o (a tu
# eleccion) cualquier version posterior. Se distribuye SIN NINGUNA GARANTIA.
# Consulta el archivo LICENSE o <https://www.gnu.org/licenses/>.
"""Interfaz de AlarmaLinux 2.0.0: barra lateral, limpia y en modo oscuro."""
import os
import random
import tkinter as tk
from datetime import date, datetime, time as dtime, timedelta
from tkinter import filedialog

import reloj_mundial
from audio import RUTA_BASE

# ---------------------------------------------------------------- tema
BG = "#0e1013"
SUP = "#171a20"
SUP2 = "#20242c"
LINEA = "#262b34"
FG = "#eceff4"
TENUE = "#8a909c"
ACENTO = "#7c9cff"
PELIGRO = "#ff6b6b"
FUENTE = "DejaVu Sans"

DIAS = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]
MESES = ["ene", "feb", "mar", "abr", "may", "jun",
         "jul", "ago", "sep", "oct", "nov", "dic"]


def texto_fecha(d):
    hoy = date.today()
    base = f"{DIAS[d.weekday()]} {d.day} {MESES[d.month - 1]}"
    if d == hoy:
        return f"Hoy · {base}"
    if d == hoy + timedelta(days=1):
        return f"Mañana · {base}"
    return base


def fecha_corta(d):
    return f"{DIAS[d.weekday()]}, {d.day} {MESES[d.month - 1]}"


def hora12(h, m):
    return f"{(h % 12) or 12}:{m:02d}", ("A.m" if h < 12 else "P.m")


def formato_cs(segundos):
    cs = int(segundos * 100)
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    base = f"{m:02d}:{s:02d}.{cs:02d}"
    return f"{h}:{base}" if h else base


def texto_cuenta(segundos):
    segundos = max(0, int(segundos))
    d, resto = divmod(segundos, 86400)
    h, resto = divmod(resto, 3600)
    m = resto // 60
    if d:
        return f"{d} d {h} h"
    if h:
        return f"{h} h {m} min"
    if m:
        return f"{m} min"
    return "menos de 1 min"


def formato_hms(segundos):
    segundos = max(0, int(round(segundos)))
    h, resto = divmod(segundos, 3600)
    m, s = divmod(resto, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


# ------------------------------------------------------------- widgets
class Boton(tk.Label):
    ESTILOS = {
        "primario": (ACENTO, "#0b0d12", "#9bb4ff"),
        "suave": (SUP2, FG, "#2b303a"),
        "peligro": ("#2a1a1d", PELIGRO, "#3a2024"),
        "fantasma": (BG, TENUE, SUP),
    }

    def __init__(self, master, texto, comando, estilo="suave", tam=11,
                 padx=18, pady=9):
        bg, fg, hover = self.ESTILOS[estilo]
        super().__init__(master, text=texto, bg=bg, fg=fg,
                         font=(FUENTE, tam, "bold"), padx=padx, pady=pady,
                         cursor="hand2")
        self._normal = bg
        self._hover = hover
        self.comando = comando
        self.bind("<Enter>", lambda e: self.config(bg=self._hover))
        self.bind("<Leave>", lambda e: self.config(bg=self._normal))
        self.bind("<Button-1>", lambda e: self.comando())


class Interruptor(tk.Canvas):
    def __init__(self, master, valor, comando, bg=SUP):
        super().__init__(master, width=48, height=28, bg=bg,
                         highlightthickness=0, cursor="hand2")
        self.valor = bool(valor)
        self.comando = comando
        self.bind("<Button-1>", self._click)
        self._dibujar()

    def _dibujar(self):
        self.delete("all")
        color = ACENTO if self.valor else "#3a404b"
        self.create_oval(2, 2, 26, 26, fill=color, outline=color)
        self.create_oval(22, 2, 46, 26, fill=color, outline=color)
        self.create_rectangle(14, 2, 34, 26, fill=color, outline=color)
        x = 24 if self.valor else 4
        self.create_oval(x, 4, x + 20, 24, fill="#ffffff", outline="#ffffff")

    def _click(self, _e):
        self.valor = not self.valor
        self._dibujar()
        self.comando(self.valor)


class Selector(tk.Frame):
    """Numero grande con flechas arriba/abajo (rueda del raton incluida)."""

    def __init__(self, master, valor, maximo, comando, tam=44, bg=BG,
                 minimo=0):
        super().__init__(master, bg=bg)
        self.valor = valor
        self.minimo = minimo
        self.maximo = maximo
        self.comando = comando
        self.sube = tk.Label(self, text="▲", bg=bg, fg=TENUE,
                             font=(FUENTE, 14), cursor="hand2")
        self.num = tk.Label(self, bg=bg, fg=FG, width=2,
                            font=(FUENTE, tam, "bold"))
        self.baja = tk.Label(self, text="▼", bg=bg, fg=TENUE,
                             font=(FUENTE, 14), cursor="hand2")
        self.sube.pack()
        self.num.pack()
        self.baja.pack()
        self.sube.bind("<Button-1>", lambda e: self.mover(1))
        self.baja.bind("<Button-1>", lambda e: self.mover(-1))
        for w in (self, self.num, self.sube, self.baja):
            w.bind("<Button-4>", lambda e: self.mover(1))
            w.bind("<Button-5>", lambda e: self.mover(-1))
            w.bind("<MouseWheel>",
                   lambda e: self.mover(1 if e.delta > 0 else -1))
        self._pintar()

    def mover(self, paso):
        rango = self.maximo - self.minimo + 1
        self.valor = (self.valor - self.minimo + paso) % rango + self.minimo
        self._pintar()
        self.comando()

    def _pintar(self):
        self.num.config(text=f"{self.valor:02d}")


class Desplazable(tk.Frame):
    """Marco con barra de desplazamiento invisible (rueda del raton)."""

    def __init__(self, master, bg=BG):
        super().__init__(master, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0)
        self.interior = tk.Frame(self.canvas, bg=bg)
        self._id = self.canvas.create_window((0, 0), window=self.interior,
                                             anchor="nw")
        self.canvas.pack(fill="both", expand=True)
        self.interior.bind(
            "<Configure>",
            lambda e: self.canvas.configure(
                scrollregion=self.canvas.bbox("all")))
        self.canvas.bind(
            "<Configure>",
            lambda e: self.canvas.itemconfigure(self._id, width=e.width))
        self.canvas.bind("<Enter>", self._activar)
        self.canvas.bind("<Leave>", self._desactivar)

    def _activar(self, _e):
        self.canvas.bind_all("<Button-4>", lambda e: self._rueda(-1))
        self.canvas.bind_all("<Button-5>", lambda e: self._rueda(1))
        self.canvas.bind_all(
            "<MouseWheel>", lambda e: self._rueda(-1 if e.delta > 0 else 1))

    def _desactivar(self, _e):
        for s in ("<Button-4>", "<Button-5>", "<MouseWheel>"):
            self.canvas.unbind_all(s)

    def _rueda(self, paso):
        try:
            if self.interior.winfo_height() > self.canvas.winfo_height():
                self.canvas.yview_scroll(paso * 2, "units")
        except tk.TclError:
            pass


def entrada(master, variable=None):
    return tk.Entry(master, textvariable=variable, bg=SUP, fg=FG,
                    insertbackground=FG, relief="flat", font=(FUENTE, 12),
                    highlightthickness=1, highlightbackground=LINEA,
                    highlightcolor=ACENTO)


def etiqueta(master, texto, tam=11, color=FG, negrita=False, bg=BG, **kw):
    return tk.Label(master, text=texto, bg=bg, fg=color,
                    font=(FUENTE, tam, "bold" if negrita else "normal"), **kw)


# --------------------------------------------------- ventana principal
class VentanaPrincipal(tk.Tk):
    PESTANAS = [("alarma", "Alarmas"), ("mundo", "Reloj Mundial"),
                ("cronometro", "Cronómetro"),
                ("temporizador", "Temporizador"), ("ajustes", "Ajustes")]
    CON_MAS = ("alarma", "temporizador")

    def __init__(self, ctrl):
        super().__init__()
        self.ctrl = ctrl
        self.vista = "alarma"
        self.editando = False
        self.al_segundo = None
        self._cron_id = None
        self.title("AlarmaLinux")
        self.configure(bg=BG)
        self.geometry("820x600")
        self.minsize(700, 500)
        icono = os.path.join(RUTA_BASE, "assets", "icono.png")
        if os.path.exists(icono):
            try:
                self._icono = tk.PhotoImage(file=icono)
                self.iconphoto(True, self._icono)
            except tk.TclError:
                pass
        self.protocol("WM_DELETE_WINDOW", ctrl.a_segundo_plano)

        cuerpo = tk.Frame(self, bg=BG)
        cuerpo.pack(fill="both", expand=True, padx=12, pady=12)

        # barra lateral
        lateral = tk.Frame(cuerpo, bg=BG, width=210)
        lateral.pack(side="left", fill="y")
        lateral.pack_propagate(False)
        self._pestanas = {}
        for clave, texto in self.PESTANAS:
            lbl = tk.Label(lateral, text=texto, anchor="w", bg=SUP, fg=TENUE,
                           font=(FUENTE, 12, "bold"), padx=16, pady=13,
                           cursor="hand2")
            lbl.pack(fill="x", pady=(0, 6))
            lbl.bind("<Button-1>", lambda e, c=clave: self.mostrar(c))
            self._pestanas[clave] = lbl

        # zona derecha: encabezado (titulo, + y X) y contenido
        derecha = tk.Frame(cuerpo, bg=BG)
        derecha.pack(side="left", fill="both", expand=True, padx=(12, 0))
        cab = tk.Frame(derecha, bg=BG)
        cab.pack(fill="x")
        self.btn_x = Boton(cab, "✕", ctrl.a_segundo_plano, "suave", 14,
                           padx=18, pady=9)
        self.btn_x.pack(side="right", padx=(8, 0))
        self.btn_mas = Boton(cab, "＋", self._accion_mas, "suave", 14,
                             padx=18, pady=9)
        self.titulo = tk.Label(cab, bg=SUP, fg=FG, anchor="w", padx=18,
                               pady=11, font=(FUENTE, 15, "bold"))
        self.titulo.pack(side="left", fill="x", expand=True)

        marco = tk.Frame(derecha, bg=LINEA, padx=1, pady=1)
        marco.pack(fill="both", expand=True, pady=(10, 0))
        self.contenido = tk.Frame(marco, bg=BG, padx=16, pady=14)
        self.contenido.pack(fill="both", expand=True)
        self.mostrar("alarma")

    # -------------------------------------------------- navegacion
    def _limpiar(self):
        self.al_segundo = None
        if self._cron_id:
            try:
                self.after_cancel(self._cron_id)
            except tk.TclError:
                pass
            self._cron_id = None
        for w in self.contenido.winfo_children():
            w.destroy()

    def _actualizar_mas(self):
        if self.vista in self.CON_MAS and not self.editando:
            if not self.btn_mas.winfo_ismapped():
                self.btn_mas.pack(side="right", padx=(8, 0), after=self.btn_x)
        else:
            self.btn_mas.pack_forget()

    def _accion_mas(self):
        if self.vista == "alarma":
            self._editor_alarma(None)
        elif self.vista == "temporizador":
            self._nuevo_temporizador()

    def _entrar_editor(self):
        self._limpiar()
        self.editando = True
        self._actualizar_mas()

    def mostrar(self, nombre):
        self.vista = nombre
        self.editando = False
        self._limpiar()
        nombres = dict(self.PESTANAS)
        self.titulo.config(text=nombres[nombre])
        for clave, lbl in self._pestanas.items():
            activa = clave == nombre
            lbl.config(bg=SUP2 if activa else SUP, fg=FG if activa else TENUE)
        self._actualizar_mas()
        {"alarma": self._vista_alarmas,
         "mundo": self._vista_mundo,
         "cronometro": self._vista_cronometro,
         "temporizador": self._vista_temporizador,
         "ajustes": self._vista_ajustes}[nombre]()

    def refrescar_vivo(self):
        if self.al_segundo:
            self.al_segundo()

    def refrescar_lista(self):
        if self.vista == "alarma" and not self.editando:
            self.mostrar("alarma")

    # ------------------------------------------------------ alarmas
    def _vista_alarmas(self):
        f = self.contenido
        alarmas = sorted(self.ctrl.datos["alarmas"],
                         key=lambda a: (a["hora"], a["minuto"]))
        if not alarmas:
            etiqueta(f, "Aún no tienes alarmas. Pulsa ＋ para crear una.", 11,
                     TENUE).pack(pady=40)
            return
        lista = Desplazable(f)
        lista.pack(fill="both", expand=True)
        for a in alarmas:
            tarjeta = tk.Frame(lista.interior, bg=SUP, padx=18, pady=14)
            tarjeta.pack(fill="x", pady=6)
            izq = tk.Frame(tarjeta, bg=SUP)
            izq.pack(side="left")
            color = FG if a["activa"] else TENUE
            fila = tk.Frame(izq, bg=SUP)
            fila.pack(anchor="w")
            texto, sufijo = hora12(a["hora"], a["minuto"])
            hora = etiqueta(fila, texto, 32, color, True, bg=SUP)
            hora.pack(side="left")
            suf = etiqueta(fila, sufijo, 10, color, True, bg=SUP)
            suf.pack(side="left", anchor="s", pady=(0, 8), padx=(3, 0))
            detalle = fecha_corta(date.fromisoformat(a["fecha"]))
            if a["nombre"]:
                detalle = f"{a['nombre']} · {detalle}"
            sub = etiqueta(izq, detalle, 11, color, True, bg=SUP)
            sub.pack(anchor="w")
            Interruptor(tarjeta, a["activa"],
                        lambda v, i=a["id"]: self._alternar(i, v),
                        bg=SUP).pack(side="right")
            for w in (tarjeta, izq, fila, hora, suf, sub):
                w.config(cursor="hand2")
                w.bind("<Button-1>", lambda e, x=a: self._editor_alarma(x))

    def _alternar(self, id_alarma, valor):
        self.ctrl.activar(id_alarma, valor)
        self.mostrar("alarma")

    def _editor_alarma(self, alarma):
        self._entrar_editor()
        f = self.contenido
        ahora = datetime.now()
        if alarma:
            h, m = alarma["hora"], alarma["minuto"]
            ed = {"fecha": date.fromisoformat(alarma["fecha"]),
                  "sonido": alarma["sonido"]}
            nombre0 = alarma["nombre"]
        else:
            h, m = ahora.hour, ahora.minute
            ed = {"fecha": date.today(),
                  "sonido": self.ctrl.sonido_actual()}
            nombre0 = ""
        ed["pm"] = h >= 12

        sup = tk.Frame(f, bg=BG)
        sup.pack(fill="x")
        Boton(sup, "‹ Atrás", lambda: self.mostrar("alarma"), "fantasma",
              padx=8).pack(side="left")
        etiqueta(sup, "Configurar", 14, FG, True).pack(side="left", padx=10)

        fila = tk.Frame(f, bg=BG)
        fila.pack(pady=(20, 8))
        sel_h = Selector(fila, (h % 12) or 12, 12, lambda: actualizar(),
                         tam=54, minimo=1)
        sel_h.pack(side="left")
        etiqueta(fila, ":", 54, TENUE, True).pack(side="left", padx=4)
        sel_m = Selector(fila, m, 59, lambda: actualizar(), tam=54)
        sel_m.pack(side="left")
        btn_ampm = Boton(fila, "", lambda: alternar_ampm(), "suave", 12,
                         padx=14, pady=8)
        btn_ampm.pack(side="left", padx=(14, 0))

        dia = tk.Frame(f, bg=BG)
        dia.pack(pady=(8, 4))
        Boton(dia, "‹", lambda: cambiar_dia(-1), "fantasma",
              padx=12).pack(side="left")
        lbl_fecha = etiqueta(dia, "", 12, FG, True, width=20)
        lbl_fecha.pack(side="left")
        Boton(dia, "›", lambda: cambiar_dia(1), "fantasma",
              padx=12).pack(side="left")
        lbl_cuenta = etiqueta(f, "", 11, ACENTO)
        lbl_cuenta.pack(pady=(0, 14))

        etiqueta(f, "Nombre", 10, TENUE).pack(anchor="w")
        var = tk.StringVar(value=nombre0)
        entrada(f, var).pack(fill="x", ipady=7, pady=(4, 12))

        snd = tk.Frame(f, bg=BG)
        snd.pack(fill="x", pady=4)
        etiqueta(snd, "Sonido", 11, FG).pack(side="left")
        lbl_snd = Boton(snd, "", lambda: ciclar_sonido(), "suave", 10,
                        padx=12, pady=6)
        lbl_snd.pack(side="right")

        rep = tk.Frame(f, bg=BG)
        rep.pack(fill="x", pady=4)
        etiqueta(rep, "Reponer", 11, FG).pack(side="left")
        ajustes = self.ctrl.datos["ajustes"]
        etiqueta(rep, f"{ajustes['snooze_min']} min · hasta "
                 f"{ajustes['max_repeticiones']} veces", 10,
                 TENUE).pack(side="right")

        def h24():
            return (sel_h.valor % 12) + (12 if ed["pm"] else 0)

        def efectiva():
            return self.ctrl.ajustar_futuro(ed["fecha"], h24(), sel_m.valor)

        def actualizar():
            d = efectiva()
            lbl_fecha.config(text=texto_fecha(d))
            dt = datetime.combine(d, dtime(h24(), sel_m.valor))
            lbl_cuenta.config(text="Suena en " + texto_cuenta(
                (dt - datetime.now()).total_seconds()))
            lbl_snd.config(text=self.ctrl.nombre_sonido(ed["sonido"]) + " ›")
            btn_ampm.config(text="P.m" if ed["pm"] else "A.m")

        def alternar_ampm():
            ed["pm"] = not ed["pm"]
            actualizar()

        def cambiar_dia(delta):
            d = efectiva() + timedelta(days=delta)
            ed["fecha"] = max(d, date.today())
            actualizar()

        def ciclar_sonido():
            rutas = [r for _, r in self.ctrl.sonidos()]
            if not rutas:
                return
            i = rutas.index(ed["sonido"]) if ed["sonido"] in rutas else -1
            ed["sonido"] = rutas[(i + 1) % len(rutas)]
            actualizar()

        def guardar():
            self.ctrl.guardar_alarma(
                alarma["id"] if alarma else None, var.get().strip(),
                h24(), sel_m.valor, efectiva(), ed["sonido"])
            self.mostrar("alarma")

        def eliminar():
            self.ctrl.eliminar_alarma(alarma["id"])
            self.mostrar("alarma")

        botones = tk.Frame(f, bg=BG)
        botones.pack(side="bottom", fill="x")
        Boton(botones, "Guardar", guardar, "primario").pack(fill="x")
        if alarma:
            Boton(botones, "Eliminar alarma", eliminar,
                  "peligro").pack(fill="x", pady=(8, 0))
        actualizar()
        self.al_segundo = actualizar

    # ------------------------------------------------ reloj mundial
    def _vista_mundo(self):
        f = self.contenido
        filtro = tk.StringVar()
        entrada(f, filtro).pack(fill="x", ipady=7, pady=(0, 10))
        zona = Desplazable(f)
        zona.pack(fill="both", expand=True)
        filas = []

        def fila(nombre, zid):
            tarjeta = tk.Frame(zona.interior, bg=SUP, padx=16, pady=10)
            tarjeta.pack(fill="x", pady=4)
            izq = tk.Frame(tarjeta, bg=SUP)
            izq.pack(side="left")
            etiqueta(izq, nombre, 12, FG, True, bg=SUP).pack(anchor="w")
            sub = etiqueta(izq, "", 9, TENUE, bg=SUP)
            sub.pack(anchor="w")
            hora = etiqueta(tarjeta, "--:--", 20, FG, True, bg=SUP)
            hora.pack(side="right")
            filas.append((zid, hora, sub))

        def construir(*_):
            for w in zona.interior.winfo_children():
                w.destroy()
            filas.clear()
            texto = filtro.get().strip().lower()
            if not texto or texto in "tu hora local":
                fila("Tu hora (local)", None)
            for nombre, zid in reloj_mundial.PAISES:
                if texto in nombre.lower():
                    fila(nombre, zid)
            refrescar()

        def refrescar():
            for zid, hora, sub in filas:
                if zid is None:
                    hora.config(text=reloj_mundial.hora_local()[0])
                    sub.config(text="Este equipo")
                    continue
                datos = reloj_mundial.hora_en(zid)
                if datos is None:
                    hora.config(text="--:--")
                    sub.config(text="Zona no disponible")
                else:
                    hora.config(text=datos[0])
                    sub.config(text=reloj_mundial.etiqueta_dia(
                        datos[1], datos[2]))

        filtro.trace_add("write", construir)
        construir()
        self.al_segundo = refrescar

    # ------------------------------------------------- cronometro
    def _vista_cronometro(self):
        f = self.contenido
        ctrl = self.ctrl
        lbl = etiqueta(f, "", 56, FG, True)
        lbl.pack(pady=(24, 8))
        botones = tk.Frame(f, bg=BG)
        botones.pack(pady=10)
        lista = Desplazable(f)
        lista.pack(fill="both", expand=True, pady=(10, 0))

        def pintar_botones():
            for w in botones.winfo_children():
                w.destroy()
            c = ctrl.cron
            if c["corriendo"]:
                Boton(botones, "Pausar", alternar, "primario",
                      12).pack(side="left", padx=6)
                Boton(botones, "Vuelta", vuelta, "suave",
                      12).pack(side="left", padx=6)
            else:
                texto = "Seguir" if c["acumulado"] > 0 else "Iniciar"
                Boton(botones, texto, alternar, "primario",
                      12).pack(side="left", padx=6)
                if c["acumulado"] > 0:
                    Boton(botones, "Reiniciar", reiniciar, "suave",
                          12).pack(side="left", padx=6)

        def pintar_vueltas():
            for w in lista.interior.winfo_children():
                w.destroy()
            total = ctrl.cron["vueltas"]
            for i in range(len(total), 0, -1):
                t = total[i - 1]
                previo = total[i - 2] if i > 1 else 0.0
                fila = tk.Frame(lista.interior, bg=SUP, padx=16, pady=8)
                fila.pack(fill="x", pady=3)
                etiqueta(fila, f"Vuelta {i}", 11, TENUE, bg=SUP).pack(
                    side="left")
                etiqueta(fila, formato_cs(t), 12, FG, True, bg=SUP).pack(
                    side="right")
                etiqueta(fila, "+" + formato_cs(t - previo), 10, TENUE,
                         bg=SUP).pack(side="right", padx=14)

        def alternar():
            ctrl.cron_alternar()
            pintar_botones()

        def vuelta():
            ctrl.cron_vuelta()
            pintar_vueltas()

        def reiniciar():
            ctrl.cron_reiniciar()
            pintar_botones()
            pintar_vueltas()

        def tic():
            lbl.config(text=formato_cs(ctrl.cron_tiempo()))
            self._cron_id = self.after(50, tic)

        pintar_botones()
        pintar_vueltas()
        tic()

    # ------------------------------------------------ temporizador
    def _vista_temporizador(self):
        f = self.contenido
        temps = self.ctrl.temporizadores
        if not temps:
            etiqueta(f, "No hay temporizadores. Pulsa ＋ para crear uno.", 11,
                     TENUE).pack(pady=40)
            return
        lista = Desplazable(f)
        lista.pack(fill="both", expand=True)
        etiquetas = {}
        for t in temps:
            tarjeta = tk.Frame(lista.interior, bg=SUP, padx=18, pady=14)
            tarjeta.pack(fill="x", pady=6)
            izq = tk.Frame(tarjeta, bg=SUP)
            izq.pack(side="left")
            lbl = etiqueta(izq, formato_hms(self.ctrl.restante(t)), 30,
                           FG if t["corriendo"] else TENUE, True, bg=SUP)
            lbl.pack(anchor="w")
            etiqueta(izq, t["nombre"] or "Temporizador", 11, TENUE,
                     bg=SUP).pack(anchor="w")
            etiquetas[t["id"]] = lbl
            Boton(tarjeta, "✕", lambda i=t["id"]: self._quitar_temp(i),
                  "peligro", padx=12, pady=6).pack(side="right")
            Boton(tarjeta, "Pausar" if t["corriendo"] else "Seguir",
                  lambda i=t["id"]: self._pausar_temp(i), "suave", 10,
                  padx=12, pady=6).pack(side="right", padx=8)
        ids = {t["id"] for t in temps}

        def actualizar():
            actuales = {t["id"]: t for t in self.ctrl.temporizadores}
            if set(actuales) != ids:
                self.mostrar("temporizador")
                return
            for i, lbl in etiquetas.items():
                lbl.config(text=formato_hms(self.ctrl.restante(actuales[i])))

        self.al_segundo = actualizar

    def _pausar_temp(self, id_temp):
        self.ctrl.alternar_temporizador(id_temp)
        self.mostrar("temporizador")

    def _quitar_temp(self, id_temp):
        self.ctrl.eliminar_temporizador(id_temp)
        self.mostrar("temporizador")

    def _nuevo_temporizador(self):
        self._entrar_editor()
        f = self.contenido
        sup = tk.Frame(f, bg=BG)
        sup.pack(fill="x")
        Boton(sup, "‹ Atrás", lambda: self.mostrar("temporizador"),
              "fantasma", padx=8).pack(side="left")
        etiqueta(sup, "Nuevo temporizador", 14, FG, True).pack(side="left",
                                                               padx=10)
        fila = tk.Frame(f, bg=BG)
        fila.pack(pady=30)
        sel = []
        for i, maximo in enumerate((23, 59, 59)):
            if i:
                etiqueta(fila, ":", 40, TENUE, True).pack(side="left", padx=2)
            s = Selector(fila, 0, maximo, lambda: None, tam=40)
            s.pack(side="left")
            sel.append(s)
        sel[1].valor = 5
        sel[1]._pintar()
        etiqueta(f, "Nombre (opcional)", 10, TENUE).pack(anchor="w")
        var = tk.StringVar()
        entrada(f, var).pack(fill="x", ipady=7, pady=(4, 14))

        def iniciar():
            total = sel[0].valor * 3600 + sel[1].valor * 60 + sel[2].valor
            if total > 0:
                self.ctrl.crear_temporizador(total, var.get().strip())
                self.mostrar("temporizador")

        Boton(f, "Iniciar", iniciar, "primario").pack(side="bottom",
                                                      fill="x")

    # ------------------------------------------------------ ajustes
    def _vista_ajustes(self):
        zona = Desplazable(self.contenido)
        zona.pack(fill="both", expand=True)
        f = zona.interior
        aj = self.ctrl.datos["ajustes"]
        actual = self.ctrl.sonido_actual()

        etiqueta(f, "Sonidos", 13, FG, True).pack(anchor="w", pady=(0, 6))
        for nombre, ruta in self.ctrl.sonidos():
            fila = tk.Frame(f, bg=SUP, padx=14, pady=8)
            fila.pack(fill="x", pady=3)
            marca = "●" if ruta == actual else "○"
            lbl = etiqueta(fila, f"{marca}  {nombre}", 11,
                           FG if ruta == actual else TENUE, bg=SUP)
            lbl.pack(side="left")
            Boton(fila, "✕", lambda r=ruta: self._borrar_sonido(r),
                  "peligro", 9, padx=10, pady=3).pack(side="right",
                                                      padx=(6, 0))
            Boton(fila, "▶", lambda r=ruta: self.ctrl.previsualizar(r),
                  "suave", 9, padx=10, pady=3).pack(side="right")
            for w in (fila, lbl):
                w.config(cursor="hand2")
                w.bind("<Button-1>", lambda e, r=ruta: self._elegir_sonido(r))
        Boton(f, "＋  Añadir sonido", self._agregar_sonido, "suave",
              10).pack(fill="x", pady=(8, 20))

        etiqueta(f, "Reponer", 13, FG, True).pack(anchor="w", pady=(0, 6))
        fila = tk.Frame(f, bg=SUP, padx=14, pady=8)
        fila.pack(fill="x")
        etiqueta(fila, "Posponer durante", 11, FG, bg=SUP).pack(side="left")
        Boton(fila, "›", lambda: self._snooze(1), "suave", 10, padx=10,
              pady=3).pack(side="right")
        etiqueta(fila, f"{aj['snooze_min']} min", 11, FG, True, bg=SUP,
                 width=7).pack(side="right")
        Boton(fila, "‹", lambda: self._snooze(-1), "suave", 10, padx=10,
              pady=3).pack(side="right")

        etiqueta(f, "Pantalla apagada", 13, FG, True).pack(
            anchor="w", pady=(20, 6))
        etiqueta(f, "Una pantalla negra con el reloj en movimiento. Si suena "
                 "una alarma, aparecerá a pantalla completa.", 10, TENUE,
                 wraplength=480, justify="left").pack(anchor="w")
        Boton(f, "Activar pantalla apagada", self.ctrl.activar_pantalla_apagada,
              "suave", 10).pack(fill="x", pady=(8, 0))

        etiqueta(f, "Segundo plano", 13, FG, True).pack(anchor="w",
                                                        pady=(20, 6))
        etiqueta(f, "La ✕ de arriba deja la app en segundo plano (queda un "
                 "icono en una esquina). Usa «Salir» para cerrarla del todo.\n\n"
                 "Aviso: si el equipo se suspende, la alarma no sonará.", 10,
                 TENUE, wraplength=480, justify="left").pack(anchor="w")
        Boton(f, "Salir de AlarmaLinux", self.ctrl.salir, "peligro",
              10).pack(fill="x", pady=(10, 14))
        etiqueta(f, f"AlarmaLinux {self.ctrl.version} · GPLv3", 9,
                 TENUE).pack()

    def _elegir_sonido(self, ruta):
        self.ctrl.fijar_sonido(ruta)
        self.mostrar("ajustes")

    def _borrar_sonido(self, ruta):
        self.ctrl.eliminar_sonido(ruta)
        self.mostrar("ajustes")

    def _agregar_sonido(self):
        ruta = filedialog.askopenfilename(
            title="Añadir sonido",
            filetypes=[("Audio", "*.wav *.ogg *.oga *.flac *.mp3"),
                       ("Todos", "*.*")])
        if ruta:
            self.ctrl.agregar_sonido(ruta)
            self.mostrar("ajustes")

    def _snooze(self, delta):
        self.ctrl.cambiar_snooze(delta)
        self.mostrar("ajustes")


# --------------------------------------------------- alarma sonando
class PantallaSonando(tk.Toplevel):
    """Ventana pequeña en una esquina, o pantalla completa en modo apagado."""

    def __init__(self, ctrl, estado, completa):
        super().__init__(ctrl.ventana)
        self.ctrl = ctrl
        fondo = "#000000" if completa else BG
        esc = 1.8 if completa else 1.0
        self.configure(bg=fondo)
        self.title("AlarmaLinux · Alarma")
        self.attributes("-topmost", True)
        if completa:
            self.attributes("-fullscreen", True)
        else:
            self.resizable(False, False)
            ancho, alto = 380, 290
            sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
            self.geometry(f"{ancho}x{alto}+{sw - ancho - 20}+{sh - alto - 70}")

        cuerpo = tk.Frame(self, bg=fondo)
        if completa:
            cuerpo.place(relx=0.5, rely=0.5, anchor="center")
        else:
            cuerpo.pack(expand=True, fill="both", padx=22, pady=18)

        etiqueta(cuerpo, estado["titulo"], int(11 * esc), TENUE,
                 bg=fondo).pack()
        self.reloj = etiqueta(cuerpo, "", int(46 * esc), FG, True, bg=fondo)
        self.reloj.pack(pady=(4, 18 * int(esc)))

        permite = ctrl.permite_reponer(estado)
        botones = tk.Frame(cuerpo, bg=fondo)
        botones.pack()
        col1 = tk.Frame(botones, bg=fondo)
        col1.pack(side="left", padx=8)
        texto_apagar = "Apagar la alarma" if estado["tipo"] == "alarma" \
            else "Apagar"
        Boton(col1, texto_apagar, ctrl.apagar, "primario",
              int(11 * esc)).pack()
        etiqueta(col1, "Super + A", int(9 * esc), TENUE, bg=fondo).pack(
            pady=(4, 0))
        if permite:
            col2 = tk.Frame(botones, bg=fondo)
            col2.pack(side="left", padx=8)
            Boton(col2, "Reponer", ctrl.reponer, "suave",
                  int(11 * esc)).pack()
            etiqueta(col2, "Super + R", int(9 * esc), TENUE,
                     bg=fondo).pack(pady=(4, 0))
        elif estado["tipo"] == "alarma":
            etiqueta(cuerpo, "Última repetición", int(9 * esc), TENUE,
                     bg=fondo).pack(pady=(12, 0))

        for combo in ("<Mod4-a>", "<Mod4-A>"):
            self.bind_all(combo, lambda e: ctrl.apagar())
        if permite:
            for combo in ("<Mod4-r>", "<Mod4-R>"):
                self.bind_all(combo, lambda e: ctrl.reponer())

        self._auto = None
        if not permite:
            self._auto = self.after(120000, ctrl.apagar)
        self._tic()
        self.after(200, self.focus_force)

    def _tic(self):
        self.reloj.config(text=datetime.now().strftime("%H:%M"))
        self._tic_id = self.after(1000, self._tic)

    def destroy(self):
        for s in ("<Mod4-a>", "<Mod4-A>", "<Mod4-r>", "<Mod4-R>"):
            try:
                self.unbind_all(s)
            except tk.TclError:
                pass
        for ident in (getattr(self, "_auto", None),
                      getattr(self, "_tic_id", None)):
            if ident:
                try:
                    self.after_cancel(ident)
                except tk.TclError:
                    pass
        super().destroy()


# -------------------------------------------------- pantalla apagada
class PantallaApagada(tk.Toplevel):
    """Pantalla negra con el reloj flotando lentamente (anti quemado)."""

    def __init__(self, ctrl):
        super().__init__(ctrl.ventana)
        self.ctrl = ctrl
        self.configure(bg="#000000")
        self.attributes("-fullscreen", True)
        self.attributes("-topmost", True)
        try:
            self.configure(cursor="none")
        except tk.TclError:
            pass
        self.reloj = tk.Label(self, bg="#000000", fg="#2d323c",
                              font=(FUENTE, 64, "bold"))
        self.x, self.y = 80.0, 80.0
        self.dx, self.dy = 0.7, 0.5
        self.bind("<Button-1>", lambda e: ctrl.cerrar_pantalla_apagada())
        self.bind("<Escape>", lambda e: ctrl.cerrar_pantalla_apagada())
        self.after(150, self.focus_force)
        self._tic()
        self._mover()

    def _tic(self):
        self.reloj.config(text=datetime.now().strftime("%H:%M"))
        self._t = self.after(1000, self._tic)

    def _mover(self):
        w, h = self.winfo_width(), self.winfo_height()
        rw, rh = self.reloj.winfo_reqwidth(), self.reloj.winfo_reqheight()
        self.x += self.dx
        self.y += self.dy
        if self.x <= 0 or self.x + rw >= w:
            self.dx = -self.dx
            self.x = min(max(self.x, 0), max(w - rw, 0))
        if self.y <= 0 or self.y + rh >= h:
            self.dy = -self.dy
            self.y = min(max(self.y, 0), max(h - rh, 0))
        self.reloj.place(x=int(self.x), y=int(self.y))
        self._m = self.after(60, self._mover)

    def destroy(self):
        for ident in (getattr(self, "_t", None), getattr(self, "_m", None)):
            if ident:
                try:
                    self.after_cancel(ident)
                except tk.TclError:
                    pass
        super().destroy()


# ------------------------------------------------- segundo plano
class ChipSegundoPlano(tk.Toplevel):
    """Ventanita con el logo en una esquina para volver a abrir la app."""

    def __init__(self, ctrl):
        super().__init__(ctrl.ventana)
        self.ctrl = ctrl
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        tam = 56
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f"{tam}x{tam}+16+{sh - tam - 60}")
        self.configure(bg=BG)
        c = tk.Canvas(self, width=tam, height=tam, bg=BG,
                      highlightthickness=0, cursor="hand2")
        c.pack()
        mid = tam // 2
        ruta = os.path.join(RUTA_BASE, "assets", "icono_chip.png")
        self._img = None
        if os.path.exists(ruta):
            try:
                self._img = tk.PhotoImage(file=ruta)
            except tk.TclError:
                self._img = None
        if self._img:
            c.create_image(mid, mid, image=self._img)
        else:
            c.create_oval(6, 6, tam - 6, tam - 6, outline=ACENTO, width=3,
                          fill=SUP)
            c.create_line(mid, mid, mid, 15, fill=FG, width=3,
                          capstyle="round")
            c.create_line(mid, mid, mid + 11, mid + 5, fill=ACENTO, width=3,
                          capstyle="round")
        c.bind("<Button-1>", lambda e: ctrl.restaurar())
        self.menu = tk.Menu(self, tearoff=0, bg=SUP, fg=FG,
                            activebackground=ACENTO, activeforeground=BG)
        self.menu.add_command(label="Abrir AlarmaLinux", command=ctrl.restaurar)
        self.menu.add_command(label="Salir", command=ctrl.salir)
        c.bind("<Button-3>", lambda e: self.menu.tk_popup(e.x_root, e.y_root))
