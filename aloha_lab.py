#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ALOHA LAB  ·  Slotted ALOHA en la terminal
==========================================
Autor: Emir Velasquez Rios
Materia: Redes Móviles

Un tablero en vivo, 100 % en la terminal, que barre λ y va dibujando la
eficiencia de Slotted ALOHA. Cada corrida queda encimada sobre las
anteriores, sobre la curva teórica S = G·e^(-G).

Arquitectura
------------
    Ajustes          (dataclass)  parámetros del experimento
    MotorSlotted     simulación de un valor de λ (solo biblioteca estándar)
    Medicion         (dataclass)  resultado de un punto
    LienzoBraille    gráfica en caracteres braille, 2×4 "píxeles" por celda
    Tablero          dibuja la pantalla completa: encabezado, gráfica,
                     panel lateral y barras de progreso
    Exportador       guarda CSV y una gráfica SVG (sin librerías externas)
    Laboratorio      orquesta todo: corridas → puntos → tablero

Modelo
------
    • Tiempo entre paquetes (transformada inversa):  T = -ln(1 - U) / λ
    • Slot de salida:                                 s = ⌈t / T_slot⌉
    • Un dispositivo no repite slot: si ya lo ocupó, se recorre al siguiente.
    • Ventana: hasta que el primer dispositivo agota sus paquetes, así los K
      dispositivos están activos todo el tiempo medido.
    • Slot con 1 paquete = éxito, ≥ 2 = colisión, 0 = vacío.
    • S = éxitos / slots de la ventana,   G = K·λ·T_slot

Uso
---
    python aloha_lab.py                 # formulario y luego el tablero
    python aloha_lab.py --rapido        # sin formulario, valores por defecto
    python aloha_lab.py --lam-max 40 --corridas 6
"""
from __future__ import annotations

import argparse
import csv
import math
import os
import random
import re
import shutil
import sys
import time
from collections import Counter
from dataclasses import dataclass, field, asdict
from typing import List, Optional

FIRMA = "Emir Velasquez Rios"
VERSION = "1.0"

# ════════════════════════════════════════════════════════════════════════
#  Estilo de la terminal
# ════════════════════════════════════════════════════════════════════════
if os.name == "nt":
    os.system("")                                   # ANSI en Windows
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ESC = "\x1b["
COLOR = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None
RESET = ESC + "0m" if COLOR else ""


def rgb(r: int, g: int, b: int) -> str:
    return f"{ESC}38;2;{r};{g};{b}m" if COLOR else ""


# Paleta "neón": fondo oscuro de la terminal, acentos cian y magenta
CIAN = rgb(0, 229, 255)
MAGENTA = rgb(255, 64, 160)
LIMA = rgb(170, 255, 0)
AMBAR = rgb(255, 196, 0)
TENUE = rgb(110, 120, 140)
BLANCO = rgb(235, 240, 250)
TEORIA = rgb(255, 214, 102)
PURO = rgb(120, 130, 160)
NEGRITA = ESC + "1m" if COLOR else ""
COLORES_CORRIDA = [rgb(0, 229, 255), rgb(255, 64, 160), rgb(170, 255, 0),
                   rgb(255, 140, 50), rgb(160, 120, 255), rgb(0, 255, 170),
                   rgb(255, 90, 90), rgb(90, 160, 255)]
HEX_CORRIDA = ["#00E5FF", "#FF40A0", "#AAFF00", "#FF8C32",
               "#A078FF", "#00FFAA", "#FF5A5A", "#5AA0FF"]

_ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


def visible(s: str) -> int:
    return len(_ANSI.sub("", s))


def ajustar(s: str, ancho: int) -> str:
    """Rellena con espacios hasta 'ancho' columnas visibles."""
    return s + " " * max(0, ancho - visible(s))


# ════════════════════════════════════════════════════════════════════════
#  Datos
# ════════════════════════════════════════════════════════════════════════
@dataclass
class Ajustes:
    dispositivos: int = 100
    paquetes: int = 1000
    slot_ms: float = 1.0
    lam_min: float = 0.5
    lam_max: float = 35.0
    valores: int = 30
    corridas: int = 4
    semilla: int = 7
    retardo: float = 0.05          # pausa extra entre puntos (s)

    @property
    def lam_saturacion(self) -> float:
        return 1000.0 / (self.dispositivos * self.slot_ms)

    def lambdas(self) -> List[float]:
        paso = (self.lam_max - self.lam_min) / (self.valores - 1)
        lista = [self.lam_min + i * paso for i in range(self.valores)]
        ls = self.lam_saturacion
        if self.lam_min <= ls <= self.lam_max and all(abs(x - ls) > 1e-9 for x in lista):
            lista.append(ls)
        return sorted(lista)

    def G(self, lam: float) -> float:
        return self.dispositivos * lam * self.slot_ms / 1000.0


@dataclass
class Medicion:
    corrida: int
    semilla: int
    lam: float
    G: float
    ventana: int
    exitos: int
    colisiones: int
    vacios: int
    S: float = field(init=False)
    S_teorica: float = field(init=False)

    def __post_init__(self):
        self.S = self.exitos / self.ventana
        self.S_teorica = self.G * math.exp(-self.G)


# ════════════════════════════════════════════════════════════════════════
#  Motor de simulación (biblioteca estándar, sin numpy)
# ════════════════════════════════════════════════════════════════════════
class MotorSlotted:
    def __init__(self, ajustes: Ajustes):
        self.a = ajustes

    def _slots_de_un_dispositivo(self, rng: random.Random, lam: float) -> List[int]:
        """Lista de slots en los que transmite un dispositivo."""
        log, ceil = math.log, math.ceil
        azar = rng.random
        escala = 1000.0 / (lam * self.a.slot_ms)    # pasa de segundos a slots
        t = 0.0
        ultimo = 0
        slots = []
        agregar = slots.append
        for _ in range(self.a.paquetes):
            t += -log(1.0 - azar()) * escala         # T = -ln(1-U)/λ  (en slots)
            s = ceil(t)
            if s <= ultimo:                          # ya ocupó ese slot
                s = ultimo + 1
            agregar(s)
            ultimo = s
        return slots

    def medir(self, rng: random.Random, lam: float, corrida: int, semilla: int) -> Medicion:
        listas = [self._slots_de_un_dispositivo(rng, lam) for _ in range(self.a.dispositivos)]
        ventana = min(l[-1] for l in listas)        # todos siguen activos
        ocupacion = Counter()
        for l in listas:
            ocupacion.update(s for s in l if s <= ventana)
        exitos = sum(1 for n in ocupacion.values() if n == 1)
        colisiones = len(ocupacion) - exitos
        return Medicion(corrida, semilla, lam, self.a.G(lam), ventana,
                        exitos, colisiones, ventana - len(ocupacion))


# ════════════════════════════════════════════════════════════════════════
#  Gráfica en braille
# ════════════════════════════════════════════════════════════════════════
class LienzoBraille:
    _BITS = ((0x01, 0x08), (0x02, 0x10), (0x04, 0x20), (0x40, 0x80))

    def __init__(self, columnas: int, filas: int, x_max: float, y_max: float):
        self.cols, self.filas = columnas, filas
        self.px, self.py = columnas * 2, filas * 4
        self.x_max, self.y_max = x_max, y_max
        self.bits = [[0] * columnas for _ in range(filas)]
        self.color = [[""] * columnas for _ in range(filas)]

    def _a_pixel(self, x: float, y: float):
        px = int(round(x / self.x_max * (self.px - 1)))
        py = int(round((1 - y / self.y_max) * (self.py - 1)))
        return px, py

    def punto_px(self, px: int, py: int, color: str):
        if 0 <= px < self.px and 0 <= py < self.py:
            c, f = px // 2, py // 4
            self.bits[f][c] |= self._BITS[py % 4][px % 2]
            self.color[f][c] = color

    def linea(self, x0, y0, x1, y1, color):
        a, b = self._a_pixel(x0, y0)
        c, d = self._a_pixel(x1, y1)
        dx, dy = abs(c - a), -abs(d - b)
        sx, sy = (1 if a < c else -1), (1 if b < d else -1)
        err = dx + dy
        while True:                                   # Bresenham
            self.punto_px(a, b, color)
            if a == c and b == d:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                a += sx
            if e2 <= dx:
                err += dx
                b += sy

    def marca(self, x, y, color):
        px, py = self._a_pixel(x, y)
        for ox in (0, 1):
            for oy in (-1, 0, 1):
                self.punto_px(px + ox, py + oy, color)

    def curva(self, fx, color, punteada=False):
        prev = None
        for i in range(self.px):
            x = i / (self.px - 1) * self.x_max
            y = fx(x)
            if punteada and i % 3:
                prev = None
                continue
            if prev:
                self.linea(prev[0], prev[1], x, y, color)
            else:
                px, py = self._a_pixel(x, y)
                self.punto_px(px, py, color)
            prev = (x, y)

    def vertical(self, x, color):
        px, _ = self._a_pixel(x, 0)
        for py in range(0, self.py, 2):
            self.punto_px(px, py, color)

    def horizontal(self, y, color):
        _, py = self._a_pixel(0, y)
        for px in range(0, self.px, 3):
            self.punto_px(px, py, color)

    def filas_texto(self) -> List[str]:
        out = []
        for f in range(self.filas):
            linea, actual = [], None
            for c in range(self.cols):
                b = self.bits[f][c]
                if b == 0:
                    linea.append(" ")
                    continue
                col = self.color[f][c]
                if col != actual:
                    linea.append(col)
                    actual = col
                linea.append(chr(0x2800 + b))
            out.append("".join(linea) + RESET)
        return out


# ════════════════════════════════════════════════════════════════════════
#  Tablero (pantalla completa)
# ════════════════════════════════════════════════════════════════════════
class Tablero:
    PANEL = 38

    def __init__(self, ajustes: Ajustes):
        self.a = ajustes
        self.x_max = ajustes.lam_max * 1.03
        self.y_max = 0.45

    # -- piezas ------------------------------------------------------------
    def _caja(self, titulo: str, lineas: List[str], ancho: int, color=CIAN) -> List[str]:
        top = f"{color}╭─ {NEGRITA}{titulo}{RESET}{color} " + "─" * max(0, ancho - visible(titulo) - 5) + "╮" + RESET
        cuerpo = [f"{color}│{RESET} " + ajustar(l, ancho - 4) + f" {color}│{RESET}" for l in lineas]
        return [top] + cuerpo + [f"{color}╰" + "─" * (ancho - 2) + "╯" + RESET]

    @staticmethod
    def _barra(frac: float, ancho: int, color: str) -> str:
        llenas = int(round(frac * ancho))
        return color + "▰" * llenas + TENUE + "▱" * (ancho - llenas) + RESET

    def _grafica(self, ancho: int, alto: int, series, actual: Optional[Medicion]) -> List[str]:
        lienzo = LienzoBraille(ancho - 8, alto, self.x_max, self.y_max)
        G = self.a.G
        lienzo.horizontal(1 / math.e, TENUE)
        if self.a.lam_saturacion <= self.x_max:
            lienzo.vertical(self.a.lam_saturacion, TENUE)
        lienzo.curva(lambda x: G(x) * math.exp(-2 * G(x)), PURO, punteada=True)
        lienzo.curva(lambda x: G(x) * math.exp(-G(x)), TEORIA)
        for idx, puntos in series:
            col = COLORES_CORRIDA[idx % len(COLORES_CORRIDA)]
            for p, q in zip(puntos, puntos[1:]):
                lienzo.linea(p.lam, p.S, q.lam, q.S, col)
            for p in puntos:
                lienzo.marca(p.lam, p.S, col)
        if actual:
            lienzo.marca(actual.lam, actual.S, BLANCO)

        filas = lienzo.filas_texto()
        out = []
        # eje G arriba
        out.append(" " * 7 + TENUE + self._regla(lienzo.cols, lambda v: G(v), "G") + RESET)
        for i, f in enumerate(filas):
            yv = self.y_max * (1 - i / (alto - 1))
            etiqueta = f"{yv:5.2f} ┤" if i % 3 == 0 else "      │"
            out.append(TENUE + etiqueta + RESET + f)
        out.append(TENUE + "      └" + "─" * lienzo.cols + RESET)
        out.append(" " * 7 + TENUE + self._regla(lienzo.cols, lambda v: v, "λ") + RESET)
        return out

    def _regla(self, cols: int, conv, nombre: str) -> str:
        marcas = 5
        txt = [" "] * cols
        for k in range(marcas + 1):
            v = self.x_max * k / marcas
            etiqueta = f"{conv(v):.1f}" if nombre == "G" else f"{v:.0f}"
            pos = min(cols - len(etiqueta), int(k / marcas * (cols - 1)))
            for j, ch in enumerate(etiqueta):
                txt[pos + j] = ch
        return "".join(txt) + f"  {nombre}"

    def _panel(self, series, actual: Optional[Medicion], mejor: Optional[Medicion]) -> List[str]:
        L = []
        if actual:
            L += self._caja("PUNTO ACTUAL", [
                f"{TENUE}λ{RESET}         {BLANCO}{actual.lam:8.2f}{RESET} paq/s",
                f"{TENUE}G = K·λ·T{RESET} {BLANCO}{actual.G:8.3f}{RESET}",
                f"{TENUE}ventana{RESET}   {actual.ventana:8,} slots",
                f"{LIMA}■ éxitos{RESET}     {actual.exitos:8,}",
                f"{MAGENTA}■ colisiones{RESET} {actual.colisiones:7,}",
                f"{TENUE}□ vacíos{RESET}     {actual.vacios:8,}",
                f"{NEGRITA}S simulada{RESET}  {CIAN}{actual.S:.4f}{RESET}",
                f"S teórica   {TEORIA}{actual.S_teorica:.4f}{RESET}",
            ], self.PANEL)
        if mejor:
            L += self._caja("RÉCORD", [
                f"S máx {AMBAR}{mejor.S:.4f}{RESET} en λ={mejor.lam:.2f}",
                f"{TENUE}teoría: 1/e = {1/math.e:.4f} en G = 1{RESET}",
            ], self.PANEL, AMBAR)
        filas = []
        for idx, pts in series:
            col = COLORES_CORRIDA[idx % len(COLORES_CORRIDA)]
            smax = max((p.S for p in pts), default=0)
            filas.append(f"{col}━━{RESET} corrida {idx+1}  {TENUE}máx{RESET} {smax:.3f}")
        filas.append(f"{TEORIA}━━{RESET} teoría  G·e^-G")
        filas.append(f"{PURO}┄┄{RESET} ALOHA puro G·e^-2G")
        L += self._caja("CAPAS", filas, self.PANEL, MAGENTA)
        return L

    # -- cuadro completo ---------------------------------------------------------
    def cuadro(self, series, actual, mejor, corrida, total_corridas, i_punto,
               n_puntos, hechos, total, estado="SIMULANDO") -> str:
        cols, rows = shutil.get_terminal_size((120, 40))
        cols = max(cols, 96)
        rows = max(rows, 32)
        ancho_graf = cols - self.PANEL - 2
        alto_graf = rows - 11

        a = self.a
        cab = (f"{CIAN}{NEGRITA}◢◤ ALOHA LAB{RESET}  {TENUE}Slotted ALOHA · barrido de λ{RESET}"
               f"   {MAGENTA}{FIRMA}{RESET}")
        sub = (f"{TENUE}K={RESET}{a.dispositivos}  {TENUE}paquetes={RESET}{a.paquetes:,}  "
               f"{TENUE}slot={RESET}{a.slot_ms:g} ms  {TENUE}λ∈{RESET}[{a.lam_min:g}, {a.lam_max:g}]  "
               f"{TENUE}saturación λ={RESET}{a.lam_saturacion:g}   {AMBAR}{estado}{RESET}")

        izq = self._grafica(ancho_graf, alto_graf, series, actual)
        der = self._panel(series, actual, mejor)
        cuerpo = []
        for k in range(max(len(izq), len(der))):
            l = izq[k] if k < len(izq) else ""
            r = der[k] if k < len(der) else ""
            cuerpo.append(ajustar(l, ancho_graf) + "  " + r)

        b1 = self._barra(i_punto / max(1, n_puntos), 26, COLORES_CORRIDA[(corrida - 1) % 8])
        b2 = self._barra(hechos / max(1, total), 26, AMBAR)
        pie = (f" corrida {corrida}/{total_corridas} {b1} {i_punto}/{n_puntos}"
               f"   total {b2} {100 * hechos / max(1, total):5.1f}%"
               f"   {TENUE}Ctrl+C para detener{RESET}")
        lineas = [" " + cab, " " + sub, TENUE + "─" * cols + RESET] + cuerpo + [
            TENUE + "─" * cols + RESET, pie]
        return ESC + "H" + "\n".join(l + ESC + "K" for l in lineas) + ESC + "J"


# ════════════════════════════════════════════════════════════════════════
#  Exportación (CSV + SVG hecho a mano)
# ════════════════════════════════════════════════════════════════════════
class Exportador:
    def __init__(self, ajustes: Ajustes, carpeta: str):
        self.a, self.carpeta = ajustes, carpeta

    def csv(self, mediciones: List[Medicion]) -> str:
        ruta = os.path.join(self.carpeta, "aloha_lab_resultados.csv")
        with open(ruta, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(asdict(mediciones[0]).keys()))
            w.writeheader()
            for m in mediciones:
                w.writerow(asdict(m))
        return ruta

    def svg(self, series) -> str:
        W, H, m = 960, 560, dict(l=70, r=30, t=70, b=60)
        xmax, ymax = self.a.lam_max * 1.03, 0.45
        X = lambda x: m["l"] + x / xmax * (W - m["l"] - m["r"])
        Y = lambda y: H - m["b"] - y / ymax * (H - m["t"] - m["b"])
        G = self.a.G
        e = []
        e.append(f'<rect width="{W}" height="{H}" fill="#0B0F1A"/>')
        for k in range(10):
            yv = 0.05 * k
            e.append(f'<line x1="{m["l"]}" x2="{W-m["r"]}" y1="{Y(yv):.1f}" y2="{Y(yv):.1f}" stroke="#1E2638"/>'
                     f'<text x="{m["l"]-10}" y="{Y(yv)+4:.1f}" fill="#8A93A8" font-size="12" text-anchor="end">{yv:.2f}</text>')
        for k in range(8):
            xv = xmax * k / 7
            e.append(f'<text x="{X(xv):.1f}" y="{H-m["b"]+22}" fill="#8A93A8" font-size="12" text-anchor="middle">{xv:.0f}</text>')
        def ruta(f):
            pts = [(X(xmax * i / 400), Y(f(xmax * i / 400))) for i in range(401)]
            return "M" + " L".join(f"{a:.1f},{b:.1f}" for a, b in pts)
        e.append(f'<path d="{ruta(lambda x: G(x)*math.exp(-2*G(x)))}" fill="none" stroke="#7882A0" stroke-width="2" stroke-dasharray="6 5"/>')
        e.append(f'<path d="{ruta(lambda x: G(x)*math.exp(-G(x)))}" fill="none" stroke="#FFD666" stroke-width="4"/>')
        ls = self.a.lam_saturacion
        e.append(f'<line x1="{X(ls):.1f}" x2="{X(ls):.1f}" y1="{m["t"]}" y2="{H-m["b"]}" stroke="#8A93A8" stroke-dasharray="3 4"/>')
        for idx, pts in series:
            col = HEX_CORRIDA[idx % len(HEX_CORRIDA)]
            d = "M" + " L".join(f"{X(p.lam):.1f},{Y(p.S):.1f}" for p in pts)
            e.append(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="1.6" opacity="0.9"/>')
            e += [f'<circle cx="{X(p.lam):.1f}" cy="{Y(p.S):.1f}" r="3.2" fill="{col}"/>' for p in pts]
            e.append(f'<text x="{W-m["r"]-10}" y="{m["t"]+18+idx*18}" fill="{col}" font-size="13" text-anchor="end">corrida {idx+1}</text>')
        e.append(f'<text x="{m["l"]}" y="34" fill="#00E5FF" font-size="22" font-weight="700">ALOHA LAB · Slotted ALOHA</text>')
        e.append(f'<text x="{m["l"]}" y="54" fill="#8A93A8" font-size="13">{FIRMA} · K={self.a.dispositivos}, '
                 f'{self.a.paquetes:,} paquetes, slot {self.a.slot_ms:g} ms · amarillo: S = G·e^(−G) · punteada: ALOHA puro</text>')
        e.append(f'<text x="{(W+m["l"]-m["r"])/2}" y="{H-14}" fill="#8A93A8" font-size="13" text-anchor="middle">λ (paquetes/s por dispositivo)</text>')
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
               f'font-family="Consolas, Menlo, monospace">' + "".join(e) + "</svg>")
        ruta_svg = os.path.join(self.carpeta, "aloha_lab_grafica.svg")
        with open(ruta_svg, "w", encoding="utf-8") as f:
            f.write(svg)
        return ruta_svg


# ════════════════════════════════════════════════════════════════════════
#  Laboratorio
# ════════════════════════════════════════════════════════════════════════
class Laboratorio:
    def __init__(self, ajustes: Ajustes, animado: bool = True):
        self.a = ajustes
        self.motor = MotorSlotted(ajustes)
        self.tablero = Tablero(ajustes)
        self.animado = animado and sys.stdout.isatty()
        self.mediciones: List[Medicion] = []

    def correr(self):
        lams = self.a.lambdas()
        total = len(lams) * self.a.corridas
        series = []
        mejor = None
        inicio = time.time()
        if self.animado:
            sys.stdout.write(ESC + "?1049h" + ESC + "?25l")   # pantalla alterna
        try:
            for c in range(self.a.corridas):
                semilla = self.a.semilla + 101 * c
                rng = random.Random(semilla)
                puntos: List[Medicion] = []
                series.append((c, puntos))
                for i, lam in enumerate(lams, 1):
                    m = self.motor.medir(rng, lam, c + 1, semilla)
                    puntos.append(m)
                    self.mediciones.append(m)
                    if mejor is None or m.S > mejor.S:
                        mejor = m
                    if self.animado:
                        sys.stdout.write(self.tablero.cuadro(
                            series, m, mejor, c + 1, self.a.corridas, i, len(lams),
                            len(self.mediciones), total))
                        sys.stdout.flush()
                        time.sleep(self.a.retardo)
                    else:
                        print(f"  c{c+1} λ={lam:6.2f} G={m.G:5.2f} S={m.S:.4f} teo={m.S_teorica:.4f}")
            if self.animado:
                sys.stdout.write(self.tablero.cuadro(
                    series, None, mejor, self.a.corridas, self.a.corridas, len(lams), len(lams),
                    total, total, estado="TERMINADO · Enter para salir"))
                sys.stdout.flush()
                try:
                    input()
                except EOFError:
                    pass
        except KeyboardInterrupt:
            pass
        finally:
            if self.animado:
                sys.stdout.write(ESC + "?25h" + ESC + "?1049l")
                sys.stdout.flush()
        return series, mejor, time.time() - inicio


# ════════════════════════════════════════════════════════════════════════
#  Formulario de inicio
# ════════════════════════════════════════════════════════════════════════
def portada():
    print()
    print(f"  {CIAN}{NEGRITA}◢◤ ALOHA LAB{RESET} {TENUE}v{VERSION}{RESET}")
    print(f"  {TENUE}Slotted ALOHA · barrido de λ en vivo · Redes Móviles{RESET}")
    print(f"  {MAGENTA}{FIRMA}{RESET}")
    print(f"  {TENUE}{'─' * 52}{RESET}")


def preguntar(etiqueta: str, tipo, valor, minimo=None):
    while True:
        r = input(f"  {CIAN}›{RESET} {etiqueta:<34}{TENUE}({valor}){RESET} ").strip()
        if not r:
            return valor
        try:
            v = tipo(r)
            if minimo is not None and v < minimo:
                raise ValueError
            return v
        except ValueError:
            print(f"    {MAGENTA}✗ valor no válido{RESET}")


def formulario(a: Ajustes) -> Ajustes:
    print(f"  {TENUE}Enter = dejar el valor entre paréntesis{RESET}\n")
    a.dispositivos = preguntar("dispositivos (K)", int, a.dispositivos, 1)
    a.paquetes = preguntar("paquetes por dispositivo", int, a.paquetes, 10)
    a.lam_min = preguntar("λ mínimo [paq/s]", float, a.lam_min, 0.01)
    a.lam_max = preguntar("λ máximo [paq/s]", float, a.lam_max, a.lam_min + 0.01)
    a.valores = preguntar("valores de λ por corrida", int, a.valores, 20)
    a.corridas = preguntar("corridas encimadas (máx 8)", int, a.corridas, 1)
    a.corridas = min(a.corridas, 8)
    a.semilla = preguntar("semilla", int, a.semilla, 0)
    return a


def main():
    ap = argparse.ArgumentParser(description=f"ALOHA LAB · Slotted ALOHA en terminal · {FIRMA}")
    ap.add_argument("--rapido", action="store_true", help="sin formulario")
    ap.add_argument("--sin-animacion", action="store_true", help="solo imprime los puntos")
    for nombre in ("dispositivos", "paquetes", "valores", "corridas", "semilla"):
        ap.add_argument("--" + nombre, type=int)
    for nombre in ("lam-min", "lam-max", "retardo"):
        ap.add_argument("--" + nombre, type=float)
    args = ap.parse_args()

    a = Ajustes()
    for k, v in vars(args).items():
        if v is not None and hasattr(a, k):
            setattr(a, k, v)

    portada()
    if not args.rapido:
        formulario(a)
    print(f"\n  {TENUE}Saturación esperada: λ = {a.lam_saturacion:g} paq/s (G = 1){RESET}")
    if not args.rapido:
        input(f"  {AMBAR}▶ Enter para iniciar{RESET} ")

    lab = Laboratorio(a, animado=not args.sin_animacion)
    series, mejor, dur = lab.correr()
    if not lab.mediciones:
        return

    carpeta = os.path.dirname(os.path.abspath(__file__))
    exp = Exportador(a, carpeta)
    r_csv, r_svg = exp.csv(lab.mediciones), exp.svg(series)
    errores = [abs(m.S - m.S_teorica) for m in lab.mediciones]

    portada()
    print(f"  {NEGRITA}Resumen{RESET}")
    print(f"  puntos simulados   {len(lab.mediciones)}")
    print(f"  S máxima simulada  {AMBAR}{mejor.S:.4f}{RESET}  (λ = {mejor.lam:.2f}, G = {mejor.G:.2f})")
    print(f"  S máxima teórica   {TEORIA}{1/math.e:.4f}{RESET}  (G = 1, λ = {a.lam_saturacion:g})")
    print(f"  error medio / máx  {sum(errores)/len(errores):.4f} / {max(errores):.4f}")
    print(f"  tiempo             {dur:.1f} s")
    print(f"\n  {LIMA}✔{RESET} {os.path.basename(r_csv)}")
    print(f"  {LIMA}✔{RESET} {os.path.basename(r_svg)}  {TENUE}(ábrelo con el navegador){RESET}\n")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        sys.stdout.write(ESC + "?25h" + RESET + "\n")
        print("  hasta luego.")
