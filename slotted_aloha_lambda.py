"""
Slotted ALOHA · Barrido de λ con gráfica en vivo (Proyecto Redes Móviles)
Autor: Carlos Alberto Lazcano Vásquez

Qué hace:
  1. Pide en la terminal el número de dispositivos (K), los paquetes por
     dispositivo, el rango de λ, cuántos valores de λ y cuántas corridas.
  2. Para cada λ simula Slotted ALOHA:
       - tiempos entre paquetes con la transformada inversa
             T = -(1/λ) · ln(U),   U ~ Uniforme(0, 1)
       - cada paquete espera al inicio del siguiente slot
             slot = techo(t / duración_del_slot)
       - revisa cada slot: 0 -> vacío, 1 -> éxito, 2 o más -> colisión
       - eficiencia S = slots con éxito / slots de la ventana
  3. Abre una ventana con la gráfica de S contra λ (y el G que le toca,
     G = K·λ·T). Cada punto aparece en cuanto se simula.
  4. Repite el barrido varias veces con otra semilla. Cada corrida es una
     curva de otro color que se encima a las anteriores, sobre la curva
     teórica S = G·e^(-G), la de ALOHA puro y el punto de saturación (G = 1).
  5. Imprime la tabla de cada punto en la terminal y al final guarda
     grafica_slotted_aloha.png y resultados_lambda.csv.

Ventana de análisis: cada dispositivo tiene un número fijo de paquetes, así
que deja de transmitir cuando se le acaban. Para cada λ la ventana llega hasta
el slot en que el primer dispositivo se queda sin paquetes; así, dentro de la
ventana los K dispositivos siempre están activos y el tráfico real coincide
con G = K·λ·T.

Requisitos: Python 3.8+ y matplotlib (pip install matplotlib).

Uso:
    python slotted_aloha_lambda.py              # pregunta los parámetros
    python slotted_aloha_lambda.py --directo    # usa los valores por defecto
    python slotted_aloha_lambda.py --dispositivos 50 --paquetes 500 --corridas 3
"""
import argparse
import csv
import math
import os
import sys
import time

try:
    import numpy as np
    import matplotlib
except ImportError:
    print("\n  Falta matplotlib. Instálalo con:\n\n      pip install matplotlib\n")
    sys.exit(1)

AUTOR = "Carlos Alberto Lazcano Vásquez"
MATERIA = "Redes Móviles"
CARPETA = os.path.dirname(os.path.abspath(__file__))
ARCHIVO_PNG = os.path.join(CARPETA, "grafica_slotted_aloha.png")
ARCHIVO_CSV = os.path.join(CARPETA, "resultados_lambda.csv")

# ------------------------ Parámetros por defecto -------------------------
DEFECTO = {
    "dispositivos": 100,    # K
    "paquetes": 1000,       # paquetes por dispositivo
    "slot_ms": 1.0,         # duración del slot = duración del paquete
    "lam_min": 1.0,         # λ mínimo (paquetes/s por dispositivo)
    "lam_max": 30.0,        # λ máximo
    "puntos": 25,           # valores de λ por corrida
    "corridas": 5,          # curvas encimadas
    "semilla": 2026,        # semilla de la primera corrida
    "pausa": 0.12,          # segundos entre puntos (para ver la animación)
}

# ----------------------------- Colores ANSI ------------------------------
if os.name == "nt":
    os.system("")  # activa los colores ANSI en la terminal de Windows
USAR_COLOR = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None


def c(t, cod):
    return f"\033[{cod}m{t}\033[0m" if USAR_COLOR else str(t)


def verde(t): return c(t, "92")
def rojo(t): return c(t, "91")
def gris(t): return c(t, "90")
def oro(t): return c(t, "93")
def azul(t): return c(t, "96")
def negrita(t): return c(t, "1")


# Colores de las corridas (gráfica)
NAVY = "#0B1F3A"
ORO_HEX = "#D4A93A"
PALETA = ["#2F80ED", "#27AE60", "#EB5757", "#9B51E0", "#F2994A",
          "#00A3A3", "#E056A0", "#6D8A00", "#8C5A2B", "#4B5563"]


# ============================== Simulación ===============================
def simular_lambda(rng, K, N, lam, slot_ms):
    """Simula un punto (un valor de λ) y regresa sus conteos."""
    U = rng.random((K, N))
    U[U == 0.0] = np.finfo(float).tiny               # ln(0) no existe
    T_ms = -(1.0 / lam) * np.log(U) * 1000.0         # tiempo entre paquetes
    t_ms = np.cumsum(T_ms, axis=1)                   # instante de creación
    slots = np.ceil(t_ms / slot_ms).astype(np.int64)  # espera al siguiente slot
    slots[slots < 1] = 1
    # Un dispositivo no manda 2 paquetes en el mismo slot: si le toca un slot
    # ya usado por él mismo, se recorre al siguiente libre.
    idx = np.arange(N)
    slots = np.maximum.accumulate(slots - idx, axis=1) + idx

    # Ventana: hasta que el primer dispositivo se queda sin paquetes
    ventana = int(slots[:, -1].min())
    en_ventana = slots[slots <= ventana]
    cuenta = np.bincount(en_ventana, minlength=ventana + 1)[1:]

    exitos = int((cuenta == 1).sum())
    colisiones = int((cuenta >= 2).sum())
    vacios = ventana - exitos - colisiones
    G = K * lam * (slot_ms / 1000.0)
    return {
        "lam": lam, "G": G, "ventana": ventana,
        "paquetes_ventana": int(en_ventana.size),
        "G_medido": en_ventana.size / ventana,
        "exitos": exitos, "colisiones": colisiones, "vacios": vacios,
        "S_sim": exitos / ventana,
        "S_teo": G * math.exp(-G),
        "S_puro": G * math.exp(-2 * G),
    }


# ============================ Entrada de datos ===========================
def pedir(mensaje, tipo, actual, minimo=None, maximo=None):
    while True:
        txt = input(f"  {mensaje} [{actual}]: ").strip()
        if txt == "":
            return actual
        try:
            v = tipo(txt)
        except ValueError:
            print(rojo("    Escribe un número válido."))
            continue
        if minimo is not None and v < minimo:
            print(rojo(f"    Debe ser al menos {minimo}."))
            continue
        if maximo is not None and v > maximo:
            print(rojo(f"    Debe ser como máximo {maximo}."))
            continue
        return v


def pedir_parametros(p):
    print(gris("  Presiona Enter para dejar el valor entre corchetes.\n"))
    p["dispositivos"] = pedir("Número de dispositivos (K)", int, p["dispositivos"], 1, 2000)
    p["paquetes"] = pedir("Paquetes por dispositivo", int, p["paquetes"], 10, 100000)
    p["lam_min"] = pedir("λ mínimo (paquetes/s por dispositivo)", float, p["lam_min"], 0.01)
    p["lam_max"] = pedir("λ máximo", float, p["lam_max"], p["lam_min"] + 0.01)
    p["puntos"] = pedir("Valores de λ por corrida (mínimo 20)", int, p["puntos"], 20, 200)
    p["corridas"] = pedir("Corridas a encimar", int, p["corridas"], 1, 10)
    p["semilla"] = pedir("Semilla de la primera corrida", int, p["semilla"], 0)
    return p


def mostrar_parametros(p):
    T = p["slot_ms"] / 1000.0
    lam_sat = 1.0 / (p["dispositivos"] * T)
    print(negrita("\n  Parámetros"))
    print(f"    Dispositivos (K) ............ {oro(p['dispositivos'])}")
    print(f"    Paquetes por dispositivo .... {oro(p['paquetes'])}")
    print(f"    Slot = paquete .............. {p['slot_ms']} ms")
    print(f"    λ ........................... de {p['lam_min']:g} a {p['lam_max']:g} "
          f"({p['puntos']} valores)")
    print(f"    G = K·λ·T ................... de {p['dispositivos'] * p['lam_min'] * T:.2f} "
          f"a {p['dispositivos'] * p['lam_max'] * T:.2f}")
    print(f"    Saturación (G = 1) .......... λ = {oro(format(lam_sat, 'g'))} paquetes/s")
    print(f"    Corridas encimadas .......... {p['corridas']}")
    print(f"    Semillas .................... {p['semilla']} a "
          f"{p['semilla'] + p['corridas'] - 1}")


# ================================ Gráfica ================================
def preparar_grafica(p, plt):
    K, T = p["dispositivos"], p["slot_ms"] / 1000.0
    a_G = lambda lam: K * lam * T
    a_lam = lambda G: G / (K * T)
    lam_sat = a_lam(1.0)

    plt.rcParams.update({"font.size": 10, "axes.edgecolor": "#9AA5B1",
                         "axes.titleweight": "bold"})
    fig, ax = plt.subplots(figsize=(11, 6.9))
    try:
        fig.canvas.manager.set_window_title("Slotted ALOHA · " + AUTOR)
    except Exception:
        pass
    fig.subplots_adjust(left=0.08, right=0.97, top=0.825, bottom=0.10)

    # Curvas teóricas
    lam_t = np.linspace(0, p["lam_max"] * 1.02, 600)
    G_t = a_G(lam_t)
    ax.plot(lam_t, G_t * np.exp(-G_t), color=ORO_HEX, lw=3.2, zorder=2,
            label="Slotted ALOHA teórica  S = G·e$^{-G}$")
    ax.plot(lam_t, G_t * np.exp(-2 * G_t), color="#7A8BA6", lw=1.8, ls="--", zorder=2,
            label="ALOHA puro teórica  S = G·e$^{-2G}$")

    # Saturación
    s_max = 1 / math.e
    if lam_sat <= p["lam_max"] * 1.02:
        ax.axvline(lam_sat, color=NAVY, lw=1.2, ls=":", zorder=1)
        ax.annotate(f"Saturación\nG = 1  (λ = {lam_sat:g})\nS máx = 1/e ≈ {s_max:.3f}",
                    xy=(lam_sat, s_max), xytext=(12, 22), textcoords="offset points",
                    fontsize=9, color=NAVY,
                    bbox=dict(boxstyle="round,pad=0.35", fc="white", ec=NAVY, lw=0.8),
                    arrowprops=dict(arrowstyle="->", color=NAVY, lw=0.9))
    ax.axhline(s_max, color=ORO_HEX, lw=0.9, ls=":", zorder=1)

    ax.set_xlim(0, p["lam_max"] * 1.02)
    ax.set_ylim(0, 0.46)
    ax.set_xlabel("λ  (paquetes por segundo de cada dispositivo)")
    ax.set_ylabel("Eficiencia  S  (slots con éxito / slots)")
    ax.grid(True, color="#E3E8EF", lw=0.8)
    ax.set_axisbelow(True)
    sec = ax.secondary_xaxis("top", functions=(a_G, a_lam))
    sec.set_xlabel("G = K·λ·T  (tráfico ofrecido por slot)", color="#52606D")

    fig.suptitle("Slotted ALOHA · Eficiencia al variar λ", fontsize=15,
                 fontweight="bold", color=NAVY, x=0.08, ha="left", y=0.985)
    fig.text(0.08, 0.925, f"{MATERIA} · {AUTOR}   ·   K = {K} dispositivos, "
             f"{p['paquetes']:,} paquetes c/u, slot = {p['slot_ms']:g} ms",
             fontsize=9.5, color="#52606D")
    estado = ax.text(0.985, 0.035, "", transform=ax.transAxes, fontsize=10, color=NAVY,
                     ha="right", va="bottom", fontweight="bold", zorder=7,
                     bbox=dict(boxstyle="round,pad=0.4", fc="white", ec="#C9D2DE", lw=0.8))
    ax.legend(loc="upper right", fontsize=8.8, framealpha=0.95)
    return fig, ax, estado


def refrescar(plt, fig, pausa):
    fig.canvas.draw_idle()
    plt.pause(max(pausa, 0.001))


# ================================ Programa ===============================
def encabezado():
    print()
    print(gris("═" * 70))
    print(negrita(azul("  SLOTTED ALOHA")) + gris("  ·  ") + "Barrido de λ con gráfica en vivo")
    print(gris(f"  {MATERIA}  ·  Autor: {AUTOR}"))
    print(gris("═" * 70))


def main():
    ap = argparse.ArgumentParser(description="Slotted ALOHA: barrido de λ · " + AUTOR)
    ap.add_argument("--dispositivos", type=int)
    ap.add_argument("--paquetes", type=int)
    ap.add_argument("--lam-min", type=float)
    ap.add_argument("--lam-max", type=float)
    ap.add_argument("--puntos", type=int)
    ap.add_argument("--corridas", type=int)
    ap.add_argument("--semilla", type=int)
    ap.add_argument("--pausa", type=float, help="segundos entre puntos (default 0.12)")
    ap.add_argument("--directo", action="store_true",
                    help="no pregunta nada: usa los valores por defecto o los que pases")
    ap.add_argument("--sin-ventana", action="store_true",
                    help="no abre la ventana; solo guarda la imagen al final")
    a = ap.parse_args()

    p = dict(DEFECTO)
    for k_arg, k in [("dispositivos", "dispositivos"), ("paquetes", "paquetes"),
                     ("lam_min", "lam_min"), ("lam_max", "lam_max"), ("puntos", "puntos"),
                     ("corridas", "corridas"), ("semilla", "semilla"), ("pausa", "pausa")]:
        v = getattr(a, k_arg)
        if v is not None:
            p[k] = v

    encabezado()
    if not a.directo:
        print()
        pedir_parametros(p)
    mostrar_parametros(p)

    # Ventana en vivo o solo imagen
    if a.sin_ventana:
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    no_interactivos = {"agg", "pdf", "ps", "svg", "cairo", "pgf", "template"}
    backend = matplotlib.get_backend().lower()
    en_vivo = (not a.sin_ventana and backend not in no_interactivos
               and "inline" not in backend)
    if not a.sin_ventana and not en_vivo:
        print(oro("\n  No se pudo abrir una ventana gráfica; la imagen se guardará al final."))
    if en_vivo:
        plt.ion()

    fig, ax, estado = preparar_grafica(p, plt)
    if en_vivo:
        plt.show(block=False)
        refrescar(plt, fig, 0.3)

    if not a.directo:
        input(gris("\n  Presiona Enter para empezar la simulación..."))

    K, N, slot = p["dispositivos"], p["paquetes"], p["slot_ms"]
    lams = np.linspace(p["lam_min"], p["lam_max"], p["puntos"])
    lam_sat = 1.0 / (K * slot / 1000.0)              # λ con G = 1
    if p["lam_min"] <= lam_sat <= p["lam_max"] and not np.isclose(lams, lam_sat).any():
        lams = np.sort(np.append(lams, lam_sat))     # siempre incluye la saturación
    filas = []
    mejor = None
    inicio = time.time()

    try:
        for r in range(p["corridas"]):
            semilla = p["semilla"] + r
            rng = np.random.default_rng(semilla)
            color = PALETA[r % len(PALETA)]
            print()
            print(negrita(f"  Corrida {r + 1} de {p['corridas']}") + gris(f"   semilla {semilla}"))
            print(gris("  " + "─" * 86))
            print(f"  {'#':>3} {'λ':>8} {'G':>7} {'ventana':>9} {'éxitos':>8} "
                  f"{'colisión':>9} {'vacíos':>8}   {'S sim':>7} {'S teo':>7} {'error':>7}")
            print(gris("  " + "─" * 86))

            xs, ys = [], []
            linea, = ax.plot([], [], color=color, lw=1.6, alpha=0.85, zorder=3,
                             label=f"Corrida {r + 1} (semilla {semilla})")
            puntos = ax.scatter([], [], s=34, color=color, edgecolor="white",
                                linewidth=0.8, zorder=4)
            ax.legend(loc="upper right", fontsize=8.8, framealpha=0.95)

            for i, lam in enumerate(lams, 1):
                d = simular_lambda(rng, K, N, float(lam), slot)
                d.update({"corrida": r + 1, "semilla": semilla})
                filas.append(d)
                if mejor is None or d["S_sim"] > mejor["S_sim"]:
                    mejor = d

                err = d["S_sim"] - d["S_teo"]
                marca = oro(" ◄ saturación (G = 1)") if math.isclose(d["G"], 1.0) else ""
                print(f"  {i:>3} {lam:>8.2f} {d['G']:>7.3f} {d['ventana']:>9,} "
                      f"{d['exitos']:>8,} {d['colisiones']:>9,} {d['vacios']:>8,}   "
                      f"{verde(format(d['S_sim'], '.4f'))} "
                      f"{oro(format(d['S_teo'], '.4f'))} {err:>+7.4f}{marca}")

                xs.append(lam)
                ys.append(d["S_sim"])
                linea.set_data(xs, ys)
                puntos.set_offsets(np.column_stack([xs, ys]))
                estado.set_text(f"Corrida {r + 1}/{p['corridas']}  ·  λ = {lam:.2f}  ·  "
                                f"G = {d['G']:.2f}  ·  S = {d['S_sim']:.3f}")
                if en_vivo:
                    if not plt.fignum_exists(fig.number):
                        raise KeyboardInterrupt
                    refrescar(plt, fig, p["pausa"])

            prom = np.mean([abs(f["S_sim"] - f["S_teo"]) for f in filas if f["corrida"] == r + 1])
            print(gris("  " + "─" * 86))
            print(f"  Error promedio contra la teoría: {prom:.4f}")
    except KeyboardInterrupt:
        print(oro("\n\n  Simulación detenida. Se guarda lo que se alcanzó a simular."))

    if not filas:
        return

    # Máximo simulado
    ax.scatter([mejor["lam"]], [mejor["S_sim"]], marker="*", s=320, color=ORO_HEX,
               edgecolor=NAVY, linewidth=1.1, zorder=6,
               label=f"Máximo simulado: S = {mejor['S_sim']:.3f} (λ = {mejor['lam']:.2f})")
    ax.legend(loc="upper right", fontsize=8.8, framealpha=0.95)
    total = len(filas)
    estado.set_text(f"Listo: {total} puntos en {len({f['corrida'] for f in filas})} corridas")

    # Guardar
    fig.savefig(ARCHIVO_PNG, dpi=160)
    with open(ARCHIVO_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["corrida", "semilla", "lambda", "G", "ventana_slots", "paquetes_en_ventana",
                    "G_medido", "exitos", "colisiones", "vacios", "S_simulada",
                    "S_teorica", "S_aloha_puro"])
        for d in filas:
            w.writerow([d["corrida"], d["semilla"], f"{d['lam']:.4f}", f"{d['G']:.4f}",
                        d["ventana"], d["paquetes_ventana"], f"{d['G_medido']:.4f}",
                        d["exitos"], d["colisiones"], d["vacios"], f"{d['S_sim']:.6f}",
                        f"{d['S_teo']:.6f}", f"{d['S_puro']:.6f}"])

    print()
    print(gris("═" * 70))
    print(negrita("  Resumen"))
    print(f"    Puntos simulados ........... {total}")
    print(f"    Máximo simulado ............ S = {verde(format(mejor['S_sim'], '.4f'))} "
          f"en λ = {mejor['lam']:.2f} (G = {mejor['G']:.2f})")
    print(f"    Máximo teórico ............. S = {oro(format(1 / math.e, '.4f'))} en G = 1 "
          f"(λ = {1 / (K * slot / 1000):g})")
    errs = [abs(d["S_sim"] - d["S_teo"]) for d in filas]
    print(f"    Error promedio / máximo .... {np.mean(errs):.4f} / {max(errs):.4f}")
    print(f"    Tiempo ..................... {time.time() - inicio:.1f} s")
    print(verde("\n  Guardado:"))
    print(f"    {os.path.basename(ARCHIVO_PNG)}")
    print(f"    {os.path.basename(ARCHIVO_CSV)}")
    print(gris("═" * 70))

    if en_vivo and plt.fignum_exists(fig.number):
        print(gris("\n  Cierra la ventana de la gráfica para terminar."))
        plt.ioff()
        plt.show()


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\n  Saliste del programa.")
