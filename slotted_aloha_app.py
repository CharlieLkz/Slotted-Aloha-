"""
Slotted ALOHA Studio
--------------------
Aplicación de escritorio para estudiar la eficiencia de Slotted ALOHA
al variar la tasa de llegada λ.

Autora: Sierra Rodriguez Dibri Merari
Materia: Redes Móviles

Cómo está organizada
    ParametrosSimulacion   valores del experimento (NamedTuple inmutable)
    PuntoResultado         resultado de un valor de λ
    simular_punto()        núcleo numérico con numpy
    HiloSimulacion         corre el barrido en segundo plano y manda cada
                           punto a la interfaz por una cola (queue.Queue),
                           con pausa y detención
    GraficaEficiencia      figura de matplotlib incrustada en la ventana:
                           arriba S contra G con todas las corridas encimadas,
                           abajo el reparto de slots de la corrida actual
    AppSlottedAloha        ventana Tkinter: controles, gráfica, tabla y
                           barra de estado

Modelo
    tiempo entre paquetes   T = -(1/λ)·ln(U),   U ~ U(0, 1)
    slot de transmisión     el siguiente inicio de slot después de crear el
                            paquete; un dispositivo nunca usa dos veces el
                            mismo slot
    ventana medida          desde el slot 1 hasta que el primer dispositivo
                            se queda sin paquetes
    eficiencia              S = slots con un solo paquete / slots de la ventana
    tráfico                 G = K·λ·T_slot     teoría: S = G·e^(-G)

Requisitos: Python 3.8+, numpy y matplotlib  (pip install numpy matplotlib)
Uso:        python slotted_aloha_app.py
"""
import csv
import math
import os
import queue
import sys
import threading
import time
from typing import NamedTuple

import tkinter as tk
from tkinter import ttk, messagebox
import tkinter.font as tkfont

try:
    import numpy as np
    import matplotlib
    matplotlib.use("TkAgg")
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
except ImportError:
    print("Faltan librerías. Instálalas con:  pip install numpy matplotlib")
    sys.exit(1)

AUTORA = "Sierra Rodriguez Dibri Merari"
CARPETA = os.path.dirname(os.path.abspath(__file__))
CARPETA_SALIDA = os.path.join(CARPETA, "resultados")

# Paleta: lavanda + verde azulado, fondo claro
FONDO = "#F6F4FB"
LATERAL = "#EDE8F7"
TARJETA = "#FFFFFF"
TINTA = "#2B2340"
SUAVE = "#7A7091"
LAVANDA = "#7C5CC4"
LAVANDA_OSC = "#5E43A3"
TEAL = "#1F9E8F"
CORAL = "#E66A6A"
ARENA = "#D9D2E6"
COLORES = ["#7C5CC4", "#1F9E8F", "#E66A6A", "#E3A33B", "#3B82C4",
           "#C4508F", "#5A9E3A", "#8C6D4F", "#4B4E6D", "#B8860B"]


# ───────────────────────────── Modelo ─────────────────────────────
class ParametrosSimulacion(NamedTuple):
    dispositivos: int = 100
    paquetes: int = 1000
    lam_inicio: float = 1.0
    lam_fin: float = 28.0
    num_lambdas: int = 24
    corridas: int = 6
    semilla: int = 314
    slot_ms: float = 1.0

    @property
    def T(self):
        return self.slot_ms / 1000.0

    @property
    def lam_saturacion(self):
        return 1.0 / (self.dispositivos * self.T)

    def lista_lambdas(self):
        lams = np.linspace(self.lam_inicio, self.lam_fin, self.num_lambdas)
        ls = self.lam_saturacion
        if self.lam_inicio <= ls <= self.lam_fin and not np.any(np.isclose(lams, ls)):
            lams = np.sort(np.append(lams, ls))
        return lams


class PuntoResultado(NamedTuple):
    corrida: int
    semilla: int
    lam: float
    G: float
    ventana: int
    exitos: int
    colisiones: int
    vacios: int
    S: float
    S_teorica: float


def simular_punto(rng, p: ParametrosSimulacion, lam: float, corrida: int, semilla: int):
    """Simula los K dispositivos para un valor de λ."""
    K, N = p.dispositivos, p.paquetes
    U = 1.0 - rng.random((K, N))                    # en (0, 1], evita ln(0)
    entre = -np.log(U) / lam                        # segundos entre paquetes
    creacion = np.cumsum(entre, axis=1) / p.T       # instante en unidades de slot
    slot = np.maximum(np.ceil(creacion), 1).astype(np.int64)

    # Sin repetir slot dentro del mismo dispositivo:
    # slot_i >= slot_(i-1) + 1  →  se resta el índice, se toma el máximo
    # acumulado y se vuelve a sumar.
    k = np.arange(N, dtype=np.int64)
    slot = np.maximum.accumulate(slot - k, axis=1) + k

    ventana = int(slot[:, -1].min())
    usados = slot[slot <= ventana]
    _, veces = np.unique(usados, return_counts=True)
    exitos = int(np.count_nonzero(veces == 1))
    colisiones = int(np.count_nonzero(veces > 1))
    vacios = ventana - exitos - colisiones

    G = K * lam * p.T
    return PuntoResultado(corrida, semilla, float(lam), G, ventana, exitos, colisiones,
                          vacios, exitos / ventana, G * math.exp(-G))


class HiloSimulacion(threading.Thread):
    """Corre el barrido completo y entrega los puntos por una cola."""

    def __init__(self, params: ParametrosSimulacion, cola: queue.Queue, retardo):
        super().__init__(daemon=True)
        self.p, self.cola, self.retardo = params, cola, retardo
        self.continuar = threading.Event()
        self.continuar.set()
        self.detener = threading.Event()

    def run(self):
        lams = self.p.lista_lambdas()
        for c in range(1, self.p.corridas + 1):
            semilla = self.p.semilla * 10 + c
            rng = np.random.default_rng(semilla)
            self.cola.put(("corrida", c))
            for lam in lams:
                self.continuar.wait()
                if self.detener.is_set():
                    self.cola.put(("fin", "detenido"))
                    return
                self.cola.put(("punto", simular_punto(rng, self.p, lam, c, semilla)))
                time.sleep(self.retardo())
        self.cola.put(("fin", "completo"))


# ───────────────────────────── Gráfica ─────────────────────────────
class GraficaEficiencia:
    def __init__(self, master):
        self.fig = Figure(figsize=(7.0, 5.2), dpi=100, facecolor=TARJETA)
        gs = self.fig.add_gridspec(2, 1, height_ratios=[3.1, 1], hspace=0.42,
                                   left=0.09, right=0.975, top=0.86, bottom=0.09)
        self.ax = self.fig.add_subplot(gs[0])
        self.ax2 = self.fig.add_subplot(gs[1])
        self.canvas = FigureCanvasTkAgg(self.fig, master=master)
        self.widget = self.canvas.get_tk_widget()
        self.series = {}

    def preparar(self, p: ParametrosSimulacion):
        self.series.clear()
        ax, ax2 = self.ax, self.ax2
        for eje in (ax, ax2):
            eje.clear()
            eje.set_facecolor("#FCFBFE")
            for lado in ("top", "right"):
                eje.spines[lado].set_visible(False)
            for lado in ("left", "bottom"):
                eje.spines[lado].set_color(ARENA)
            eje.tick_params(colors=SUAVE, labelsize=8.5)
            eje.grid(True, color="#EEEAF5", lw=0.8)
            eje.set_axisbelow(True)

        G_max = p.dispositivos * p.lam_fin * p.T * 1.03
        G = np.linspace(0, G_max, 500)
        ax.fill_between(G, G * np.exp(-G), color=LAVANDA, alpha=0.07, lw=0)
        ax.plot(G, G * np.exp(-G), color=LAVANDA_OSC, lw=2.6, label="Teoría Slotted: G·e$^{-G}$")
        ax.plot(G, G * np.exp(-2 * G), color=SUAVE, lw=1.4, ls=(0, (4, 3)),
                label="Teoría ALOHA puro: G·e$^{-2G}$")
        ax.axvspan(1, G_max, color=CORAL, alpha=0.045, lw=0)
        ax.axvline(1, color=CORAL, lw=1.1, ls="--")
        ax.text(1.03, 0.425, "zona saturada  (G > 1)", color=CORAL, fontsize=8.5,
                fontweight="bold", va="top")
        ax.scatter([1], [1 / math.e], s=60, facecolor="white", edgecolor=CORAL, lw=1.6, zorder=6)
        ax.annotate("máximo teórico\n1/e ≈ 0.368", (1, 1 / math.e), xytext=(-78, 14),
                    textcoords="offset points", fontsize=8.5, color=TINTA,
                    arrowprops=dict(arrowstyle="-", color=CORAL, lw=0.8))
        ax.set_xlim(0, G_max)
        ax.set_ylim(0, 0.44)
        ax.set_xlabel("Tráfico ofrecido  G = K·λ·T", color=TINTA, fontsize=9.5)
        ax.set_ylabel("Eficiencia  S", color=TINTA, fontsize=9.5)
        top = ax.secondary_xaxis("top", functions=(lambda g: g / (p.dispositivos * p.T),
                                                   lambda l: l * p.dispositivos * p.T))
        top.set_xlabel("λ  (paquetes/s por dispositivo)", color=SUAVE, fontsize=8.5)
        top.tick_params(colors=SUAVE, labelsize=8)
        top.spines["top"].set_color(ARENA)
        ax.legend(loc="lower right", fontsize=8, frameon=False)

        self.fig.texts.clear()
        self.fig.text(0.09, 0.955, "Eficiencia de Slotted ALOHA al variar λ", fontsize=13,
                      fontweight="bold", color=TINTA)
        self.fig.text(0.09, 0.925, f"K = {p.dispositivos} dispositivos · {p.paquetes:,} paquetes "
                      f"por dispositivo · slot = {p.slot_ms:g} ms", fontsize=8.8, color=SUAVE)

        ax2.set_xlim(0, G_max)
        ax2.set_ylim(0, 1)
        ax2.set_xlabel("G", color=TINTA, fontsize=9)
        ax2.set_ylabel("slots", color=TINTA, fontsize=9)
        ax2.set_title("Reparto de slots en la corrida actual", fontsize=9, color=TINTA,
                      loc="left", pad=4)
        self.canvas.draw_idle()

    def nueva_corrida(self, c):
        color = COLORES[(c - 1) % len(COLORES)]
        linea, = self.ax.plot([], [], color=color, lw=1.5, alpha=0.9, zorder=4,
                              label=f"Corrida {c}")
        pts = self.ax.scatter([], [], s=26, color=color, edgecolor="white", lw=0.7, zorder=5)
        self.series[c] = {"linea": linea, "pts": pts, "G": [], "S": [], "fr": []}
        self.ax.legend(loc="lower right", fontsize=8, frameon=False, ncol=2)

    def agregar(self, r: PuntoResultado):
        s = self.series[r.corrida]
        s["G"].append(r.G)
        s["S"].append(r.S)
        s["fr"].append((r.exitos / r.ventana, r.colisiones / r.ventana, r.vacios / r.ventana))
        s["linea"].set_data(s["G"], s["S"])
        s["pts"].set_offsets(np.column_stack([s["G"], s["S"]]))
        # reparto de slots de esta corrida
        for art in list(self.ax2.collections):
            art.remove()
        fr = np.array(s["fr"])
        self.ax2.stackplot(s["G"], fr[:, 0], fr[:, 1], fr[:, 2],
                           colors=[TEAL, CORAL, ARENA], alpha=0.9,
                           labels=["éxito", "colisión", "vacío"])
        if not self.ax2.get_legend():
            self.ax2.legend(loc="upper right", fontsize=7.5, frameon=False, ncol=3,
                            bbox_to_anchor=(1, 1.32))
        self.canvas.draw_idle()

    def marcar_maximo(self, r: PuntoResultado):
        self.ax.scatter([r.G], [r.S], marker="D", s=70, color="#E3A33B", edgecolor=TINTA,
                        lw=1, zorder=7)
        self.ax.annotate(f"máx. simulado {r.S:.3f}\n(λ = {r.lam:.1f})", (r.G, r.S),
                         xytext=(22, -46), textcoords="offset points", fontsize=8.5,
                         color=TINTA, zorder=8, bbox=dict(boxstyle="round,pad=0.3", fc="white",
                                                          ec="#E3A33B", lw=0.8))
        self.canvas.draw_idle()


# ───────────────────────────── Ventana ─────────────────────────────
class AppSlottedAloha(tk.Tk):
    CAMPOS = [("dispositivos", "Dispositivos (K)", int, 1, 1000),
              ("paquetes", "Paquetes por dispositivo", int, 10, 20000),
              ("lam_inicio", "λ inicial (paq/s)", float, 0.1, 500),
              ("lam_fin", "λ final (paq/s)", float, 0.2, 500),
              ("num_lambdas", "Valores de λ", int, 20, 120),
              ("corridas", "Corridas encimadas", int, 1, 10),
              ("semilla", "Semilla", int, 0, 99999)]

    def __init__(self, auto=False):
        super().__init__()
        self.title(f"Slotted ALOHA Studio · {AUTORA}")
        self.configure(bg=FONDO)
        self.geometry("1320x800")
        self.minsize(1100, 700)
        self.cola = queue.Queue()
        self.hilo = None
        self.resultados = []
        self.mejor = None
        self.total = 1
        self._estilos()
        self._construir()
        self.grafica.preparar(self.leer_parametros())
        self.after(60, self._revisar_cola)
        if auto:
            self.after(600, self.iniciar)

    # ---------- estilo ----------
    def _fuente(self):
        """Primera fuente disponible: Windows, macOS o Linux."""
        disponibles = set(tkfont.families(self))
        for f in ("Segoe UI", "SF Pro Text", "Helvetica Neue", "Ubuntu", "Cantarell",
                  "DejaVu Sans", "Arial"):
            if f in disponibles:
                return f
        return "TkDefaultFont"

    def _estilos(self):
        F = self.F = self._fuente()
        st = ttk.Style(self)
        st.theme_use("clam")
        st.configure(".", background=FONDO, foreground=TINTA, font=(F, 10))
        st.configure("Lateral.TFrame", background=LATERAL)
        st.configure("Tarjeta.TFrame", background=TARJETA)
        st.configure("Lateral.TLabel", background=LATERAL, foreground=TINTA)
        st.configure("Seccion.TLabel", background=LATERAL, foreground=LAVANDA_OSC,
                     font=(F, 9, "bold"))
        st.configure("Titulo.TLabel", background=LAVANDA, foreground="white",
                     font=(F, 15, "bold"))
        st.configure("Sub.TLabel", background=LAVANDA, foreground="#E9E2FA", font=(F, 9))
        st.configure("Dato.TLabel", background=LATERAL, foreground=TINTA, font=(F, 18, "bold"))
        st.configure("DatoSub.TLabel", background=LATERAL, foreground=SUAVE, font=(F, 8))
        st.configure("Estado.TLabel", background=ARENA, foreground=TINTA, font=(F, 9))
        st.configure("Primario.TButton", background=LAVANDA, foreground="white",
                     font=(F, 10, "bold"), borderwidth=0, padding=(10, 7))
        st.map("Primario.TButton", background=[("active", LAVANDA_OSC), ("disabled", ARENA)])
        st.configure("Secundario.TButton", background=TARJETA, foreground=LAVANDA_OSC,
                     borderwidth=1, padding=(8, 6))
        st.map("Secundario.TButton", background=[("active", "#F1ECFA")])
        st.configure("TSpinbox", fieldbackground=TARJETA, arrowsize=12, padding=3)
        st.configure("Treeview", background=TARJETA, fieldbackground=TARJETA, rowheight=22,
                     font=("Consolas", 9))
        st.configure("Treeview.Heading", background=LATERAL, foreground=LAVANDA_OSC,
                     font=(F, 9, "bold"))
        st.configure("Lavanda.Horizontal.TProgressbar", troughcolor=ARENA, background=TEAL,
                     thickness=8, borderwidth=0)
        st.configure("Lateral.Horizontal.TScale", background=LATERAL)

    # ---------- interfaz ----------
    def _construir(self):
        cab = tk.Frame(self, bg=LAVANDA, height=62)
        cab.pack(fill="x")
        ttk.Label(cab, text="◉  Slotted ALOHA Studio", style="Titulo.TLabel").pack(
            side="left", padx=(18, 10), pady=12)
        ttk.Label(cab, text=f"Redes Móviles · {AUTORA}", style="Sub.TLabel").pack(
            side="left", pady=(18, 10))

        # Barra de estado (se empaca primero para que siempre se vea)
        pie = tk.Frame(self, bg=ARENA, height=30)
        pie.pack(fill="x", side="bottom")
        self.estado = ttk.Label(pie, text="Listo. Ajusta los parámetros y presiona Iniciar.",
                                style="Estado.TLabel")
        self.estado.pack(side="left", padx=12, pady=5)
        self.progreso = ttk.Progressbar(pie, style="Lavanda.Horizontal.TProgressbar",
                                        length=260, maximum=100)
        self.progreso.pack(side="right", padx=12)

        cuerpo = tk.Frame(self, bg=FONDO)
        cuerpo.pack(fill="both", expand=True)

        # Lateral
        lat = ttk.Frame(cuerpo, style="Lateral.TFrame", width=270)
        lat.pack(side="left", fill="y")
        lat.pack_propagate(False)
        ttk.Label(lat, text="PARÁMETROS", style="Seccion.TLabel").pack(anchor="w", padx=16, pady=(16, 6))
        defecto = ParametrosSimulacion()
        self.vars = {}
        for clave, etiqueta, tipo, mn, mx in self.CAMPOS:
            fila = ttk.Frame(lat, style="Lateral.TFrame")
            fila.pack(fill="x", padx=16, pady=3)
            ttk.Label(fila, text=etiqueta, style="Lateral.TLabel").pack(side="left")
            var = tk.StringVar(value=str(getattr(defecto, clave)))
            inc = 1 if tipo is int else 0.5
            ttk.Spinbox(fila, from_=mn, to=mx, increment=inc, textvariable=var,
                        width=8, justify="right").pack(side="right")
            self.vars[clave] = (var, tipo, mn, mx)

        self.lbl_sat = ttk.Label(lat, text="", style="DatoSub.TLabel")
        self.lbl_sat.pack(anchor="w", padx=16, pady=(4, 0))
        for var, *_ in self.vars.values():
            var.trace_add("write", lambda *a: self._actualizar_saturacion())
        self._actualizar_saturacion()

        ttk.Label(lat, text="VELOCIDAD DE LA ANIMACIÓN", style="Seccion.TLabel").pack(
            anchor="w", padx=16, pady=(16, 2))
        self.velocidad = tk.DoubleVar(value=0.6)
        ttk.Scale(lat, from_=0.0, to=1.0, variable=self.velocidad,
                  style="Lateral.Horizontal.TScale").pack(fill="x", padx=16)
        fila = ttk.Frame(lat, style="Lateral.TFrame")
        fila.pack(fill="x", padx=16)
        ttk.Label(fila, text="lenta", style="DatoSub.TLabel").pack(side="left")
        ttk.Label(fila, text="rápida", style="DatoSub.TLabel").pack(side="right")

        botones = ttk.Frame(lat, style="Lateral.TFrame")
        botones.pack(fill="x", padx=16, pady=(18, 4))
        self.btn_iniciar = ttk.Button(botones, text="▶  Iniciar", style="Primario.TButton",
                                      command=self.iniciar)
        self.btn_iniciar.pack(fill="x", pady=3)
        fila = ttk.Frame(botones, style="Lateral.TFrame")
        fila.pack(fill="x")
        self.btn_pausa = ttk.Button(fila, text="⏸ Pausar", style="Secundario.TButton",
                                    command=self.pausar, state="disabled")
        self.btn_pausa.pack(side="left", expand=True, fill="x", padx=(0, 3), pady=3)
        self.btn_detener = ttk.Button(fila, text="■ Detener", style="Secundario.TButton",
                                      command=self.detener, state="disabled")
        self.btn_detener.pack(side="left", expand=True, fill="x", padx=(3, 0), pady=3)
        ttk.Button(botones, text="⤓  Exportar PNG + CSV", style="Secundario.TButton",
                   command=self.exportar).pack(fill="x", pady=3)

        ttk.Label(lat, text="EN VIVO", style="Seccion.TLabel").pack(anchor="w", padx=16, pady=(16, 4))
        datos = ttk.Frame(lat, style="Lateral.TFrame")
        datos.pack(fill="x", padx=16)
        self.dato_S = self._dato(datos, "S simulada", 0, 0)
        self.dato_G = self._dato(datos, "G actual", 0, 1)
        self.dato_max = self._dato(datos, "S máxima", 1, 0)
        self.dato_err = self._dato(datos, "error medio", 1, 1)

        # Centro: gráfica + tabla
        centro = tk.Frame(cuerpo, bg=FONDO)
        centro.pack(side="left", fill="both", expand=True, padx=12, pady=12)
        derecha = tk.Frame(centro, bg=FONDO, width=330)
        derecha.pack(side="right", fill="y", padx=(12, 0))
        derecha.pack_propagate(False)
        tk.Label(derecha, text="Puntos simulados", bg=FONDO, fg=LAVANDA_OSC,
                 font=(self.F, 10, "bold")).pack(anchor="w", pady=(0, 4))
        columnas = ("c", "lam", "G", "S", "teo")
        self.tabla = ttk.Treeview(derecha, columns=columnas, show="headings", height=12)
        for col, txt, w in zip(columnas, ("#", "λ", "G", "S sim", "S teo"), (34, 64, 64, 78, 70)):
            self.tabla.heading(col, text=txt)
            self.tabla.column(col, width=w, anchor="e")
        for c, color in enumerate(COLORES, 1):
            self.tabla.tag_configure(f"c{c}", foreground=color)
        barra = ttk.Scrollbar(derecha, orient="vertical", command=self.tabla.yview)
        self.tabla.configure(yscrollcommand=barra.set)
        self.tabla.pack(side="left", fill="both", expand=True)
        barra.pack(side="left", fill="y")

        tarjeta = tk.Frame(centro, bg=TARJETA, highlightbackground=ARENA, highlightthickness=1)
        tarjeta.pack(side="left", fill="both", expand=True)
        self.grafica = GraficaEficiencia(tarjeta)
        self.grafica.widget.pack(fill="both", expand=True, padx=4, pady=4)


    def _dato(self, master, titulo, fila, col):
        caja = ttk.Frame(master, style="Lateral.TFrame")
        caja.grid(row=fila, column=col, sticky="w", padx=(0, 18), pady=4)
        valor = ttk.Label(caja, text="—", style="Dato.TLabel")
        valor.pack(anchor="w")
        ttk.Label(caja, text=titulo, style="DatoSub.TLabel").pack(anchor="w")
        return valor

    # ---------- lógica ----------
    def leer_parametros(self):
        valores = {}
        for clave, (var, tipo, mn, mx) in self.vars.items():
            try:
                v = tipo(float(var.get()))
            except ValueError:
                raise ValueError(f"El valor de «{clave}» no es un número.")
            if not mn <= v <= mx:
                raise ValueError(f"«{clave}» debe estar entre {mn} y {mx}.")
            valores[clave] = v
        if valores["lam_fin"] <= valores["lam_inicio"]:
            raise ValueError("λ final debe ser mayor que λ inicial.")
        return ParametrosSimulacion(**valores)

    def _actualizar_saturacion(self):
        try:
            k = float(self.vars["dispositivos"][0].get())
            self.lbl_sat.configure(text=f"La saturación (G = 1) cae en λ = {1000 / k:g} paq/s")
        except (ValueError, ZeroDivisionError):
            pass

    def _retardo(self):
        return 0.02 + (1 - self.velocidad.get()) * 0.6

    def iniciar(self):
        try:
            p = self.leer_parametros()
        except ValueError as e:
            messagebox.showerror("Parámetros", str(e))
            return
        self.p = p
        self.resultados.clear()
        self.mejor = None
        self.tabla.delete(*self.tabla.get_children())
        self.grafica.preparar(p)
        self.total = len(p.lista_lambdas()) * p.corridas
        self.progreso["value"] = 0
        self.hilo = HiloSimulacion(p, self.cola, self._retardo)
        self.hilo.start()
        self.btn_iniciar.configure(state="disabled")
        self.btn_pausa.configure(state="normal", text="⏸ Pausar")
        self.btn_detener.configure(state="normal")

    def pausar(self):
        if not self.hilo:
            return
        if self.hilo.continuar.is_set():
            self.hilo.continuar.clear()
            self.btn_pausa.configure(text="▶ Seguir")
            self.estado.configure(text="En pausa.")
        else:
            self.hilo.continuar.set()
            self.btn_pausa.configure(text="⏸ Pausar")

    def detener(self):
        if self.hilo:
            self.hilo.detener.set()
            self.hilo.continuar.set()

    def _revisar_cola(self):
        try:
            while True:
                tipo, dato = self.cola.get_nowait()
                if tipo == "corrida":
                    self.grafica.nueva_corrida(dato)
                elif tipo == "punto":
                    self._nuevo_punto(dato)
                elif tipo == "fin":
                    self._terminar(dato)
        except queue.Empty:
            pass
        self.after(40, self._revisar_cola)

    def _nuevo_punto(self, r: PuntoResultado):
        self.resultados.append(r)
        if self.mejor is None or r.S > self.mejor.S:
            self.mejor = r
        self.grafica.agregar(r)
        self.tabla.insert("", "end", tags=(f"c{r.corrida}",),
                          values=(r.corrida, f"{r.lam:.2f}", f"{r.G:.3f}", f"{r.S:.4f}",
                                  f"{r.S_teorica:.4f}"))
        self.tabla.yview_moveto(1.0)
        err = np.mean([abs(x.S - x.S_teorica) for x in self.resultados])
        self.dato_S.configure(text=f"{r.S:.3f}")
        self.dato_G.configure(text=f"{r.G:.2f}")
        self.dato_max.configure(text=f"{self.mejor.S:.3f}")
        self.dato_err.configure(text=f"{err:.4f}")
        self.progreso["value"] = 100 * len(self.resultados) / self.total
        zona = "antes de saturar" if r.G < 0.999 else ("saturación" if r.G < 1.001 else "saturado")
        self.estado.configure(text=f"Corrida {r.corrida} de {self.p.corridas}  ·  λ = {r.lam:.2f}  "
                                   f"·  G = {r.G:.2f} ({zona})  ·  éxitos {r.exitos:,}  "
                                   f"·  colisiones {r.colisiones:,}  ·  vacíos {r.vacios:,}")

    def _terminar(self, como):
        self.btn_iniciar.configure(state="normal")
        self.btn_pausa.configure(state="disabled", text="⏸ Pausar")
        self.btn_detener.configure(state="disabled")
        if self.mejor:
            self.grafica.marcar_maximo(self.mejor)
        n = len(self.resultados)
        self.estado.configure(text=("Terminado" if como == "completo" else "Detenido") +
                              f": {n} puntos. Máximo simulado S = "
                              f"{self.mejor.S:.4f} en λ = {self.mejor.lam:.2f}" if self.mejor
                              else "Detenido.")
        if n:
            self.exportar(silencioso=True)

    def exportar(self, silencioso=False):
        if not self.resultados:
            messagebox.showinfo("Exportar", "Todavía no hay resultados.")
            return
        os.makedirs(CARPETA_SALIDA, exist_ok=True)
        png = os.path.join(CARPETA_SALIDA, "eficiencia_slotted_aloha.png")
        csv_ruta = os.path.join(CARPETA_SALIDA, "puntos_slotted_aloha.csv")
        self.grafica.fig.savefig(png, dpi=170, facecolor=TARJETA)
        with open(csv_ruta, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(PuntoResultado._fields)
            w.writerows(self.resultados)
        if not silencioso:
            messagebox.showinfo("Exportar", f"Se guardaron en la carpeta «resultados»:\n\n"
                                            f"• {os.path.basename(png)}\n• {os.path.basename(csv_ruta)}")


if __name__ == "__main__":
    AppSlottedAloha(auto="--auto" in sys.argv).mainloop()
