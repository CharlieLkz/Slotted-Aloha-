"""
Slotted ALOHA · Versión de terminal (Proyecto Redes Móviles)
Autor: Carlos Alberto Lazcano Vásquez

Hace lo mismo que la versión con interfaz gráfica, pero todo desde la terminal:

  1. Para cada dispositivo genera sus paquetes con la transformada inversa
         T = -(1/λ) · ln(U),   U ~ Uniforme(0, 1)
  2. Suma los T para obtener el instante de creación de cada paquete.
  3. Slotted ALOHA: el paquete espera al inicio del siguiente slot
         slot = techo(t / duración_del_slot)
  4. Revisa slot por slot cuántos dispositivos transmitieron:
         0 -> vacío,  1 -> éxito,  2 o más -> colisión
  5. Eficiencia S = slots con éxito / slots de la ventana,
     y la compara con la teórica S = G·e^(-G), con G = K·λ·T.

Tiene un menú para cambiar el número de dispositivos y los demás parámetros,
ver la tabla de cada dispositivo, el mapa de slots, una animación en texto,
la curva completa S contra G y guardar los resultados.

Solo usa la biblioteca estándar de Python (no hay que instalar nada).

Uso:
    python slotted_aloha_terminal.py                     # abre el menú
    python slotted_aloha_terminal.py --dispositivos 100  # empieza con 100
    python slotted_aloha_terminal.py --semilla 2026 --directo   # sin menú
"""
import argparse
import csv
import json
import math
import os
import random
import sys
import time

AUTOR = "Carlos Alberto Lazcano Vásquez"
MATERIA = "Redes Móviles"
CARPETA = os.path.dirname(os.path.abspath(__file__))

# ----------------------------- Colores ANSI ------------------------------
if os.name == "nt":
    os.system("")  # activa los colores ANSI en la terminal de Windows

USAR_COLOR = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None


def c(texto, codigo):
    return f"\033[{codigo}m{texto}\033[0m" if USAR_COLOR else str(texto)


def verde(t): return c(t, "92")
def rojo(t): return c(t, "91")
def gris(t): return c(t, "90")
def oro(t): return c(t, "93")
def azul(t): return c(t, "96")
def negrita(t): return c(t, "1")


BLOQUE_VACIO = gris("·")
BLOQUE_EXITO = verde("█")
BLOQUE_COLISION = rojo("█")

# ------------------------ Parámetros por defecto -------------------------
PARAMS_DEFECTO = {
    "dispositivos": 50,     # K
    "paquetes": 10,         # paquetes por dispositivo
    "lam": 10.0,            # λ, paquetes por segundo de cada dispositivo
    "slot_ms": 1.0,         # duración del slot = duración del paquete
    "ventana": 1000,        # slots analizados (1000 slots = 1 s)
    "semilla": None,        # None = semilla nueva cada corrida
}


# ============================== Simulación ===============================
def generar_dispositivo(rng, lam, slot_ms, n_paquetes=None, hasta_slot=None):
    """Genera los paquetes de UN dispositivo.

    Con n_paquetes genera exactamente esa cantidad (Parte 1).
    Con hasta_slot genera paquetes hasta pasar ese slot (curva completa).
    """
    paquetes = []
    t_ms = 0.0
    slot_anterior = 0
    i = 0
    while True:
        if n_paquetes is not None and i >= n_paquetes:
            break
        U = rng.random()
        while U == 0.0:                         # ln(0) no existe
            U = rng.random()
        T_ms = -(1.0 / lam) * math.log(U) * 1000.0   # segundos -> ms
        t_ms += T_ms                                  # instante de creación
        slot = math.ceil(t_ms / slot_ms)              # espera al siguiente slot
        recorrido = False
        if slot <= slot_anterior:                     # el mismo dispositivo no
            slot = slot_anterior + 1                  # manda 2 paquetes por slot
            recorrido = True
        if hasta_slot is not None and slot > hasta_slot:
            break
        slot_anterior = slot
        i += 1
        paquetes.append({"n": i, "U": U, "T_ms": T_ms, "t_ms": t_ms,
                         "slot": slot, "recorrido": recorrido})
    return paquetes


def simular(p, semilla=None, modo_curva=False):
    """Corre una simulación completa con los parámetros p."""
    if semilla is None:
        semilla = int(time.time() * 1000) % 1_000_000
    rng = random.Random(semilla)

    disp = []
    for d in range(1, p["dispositivos"] + 1):
        if modo_curva:
            paq = generar_dispositivo(rng, p["lam"], p["slot_ms"],
                                      hasta_slot=p["ventana"])
        else:
            paq = generar_dispositivo(rng, p["lam"], p["slot_ms"],
                                      n_paquetes=p["paquetes"])
        disp.append({"id": d, "paquetes": paq})

    # Revisión del canal slot por slot
    quien = {}                                   # slot -> [dispositivos]
    for dv in disp:
        for paq in dv["paquetes"]:
            if paq["slot"] <= p["ventana"]:
                quien.setdefault(paq["slot"], []).append(dv["id"])

    estados = []                                 # 0 vacío, 1 éxito, 2 colisión
    vacios = exitos = colisiones = 0
    for s in range(1, p["ventana"] + 1):
        n = len(quien.get(s, []))
        if n == 0:
            vacios += 1
            estados.append(0)
        elif n == 1:
            exitos += 1
            estados.append(1)
        else:
            colisiones += 1
            estados.append(2)

    G = p["dispositivos"] * p["lam"] * (p["slot_ms"] / 1000.0)   # G = K·λ·T
    return {
        "semilla": semilla,
        "parametros": dict(p),
        "dispositivos": disp,
        "quien": quien,
        "estados": estados,
        "vacios": vacios,
        "exitos": exitos,
        "colisiones": colisiones,
        "G": G,
        "S_sim": exitos / p["ventana"],
        "S_teo": G * math.exp(-G),
    }


# ============================ Utilidades UI ==============================
def limpiar():
    os.system("cls" if os.name == "nt" else "clear")


def linea(ancho=64, car="─"):
    print(gris(car * ancho))


def encabezado(titulo):
    limpiar()
    linea(64, "═")
    print(negrita(azul("  SLOTTED ALOHA")) + gris("  ·  ") + titulo)
    print(gris(f"  {MATERIA}  ·  Autor: {AUTOR}"))
    linea(64, "═")
    print()


def pausa():
    input(gris("\n  Presiona Enter para volver al menú..."))


def pedir_numero(mensaje, tipo, actual, minimo=None, maximo=None):
    """Pide un número; Enter deja el valor actual."""
    while True:
        txt = input(f"  {mensaje} [{actual}]: ").strip()
        if txt == "":
            return actual
        try:
            valor = tipo(txt)
        except ValueError:
            print(rojo("    Escribe un número válido."))
            continue
        if minimo is not None and valor < minimo:
            print(rojo(f"    Debe ser al menos {minimo}."))
            continue
        if maximo is not None and valor > maximo:
            print(rojo(f"    Debe ser como máximo {maximo}."))
            continue
        return valor


def mostrar_parametros(p):
    G = p["dispositivos"] * p["lam"] * (p["slot_ms"] / 1000.0)
    sem = p["semilla"] if p["semilla"] is not None else "nueva cada corrida"
    print(negrita("  Parámetros"))
    print(f"    Dispositivos (K) ......... {oro(p['dispositivos'])}")
    print(f"    Paquetes por dispositivo . {p['paquetes']}")
    print(f"    λ (paquetes/s c/u) ....... {p['lam']}")
    print(f"    Slot = paquete ........... {p['slot_ms']} ms")
    print(f"    Ventana .................. {p['ventana']} slots")
    print(f"    G = K·λ·T ................ {oro(format(G, ".3f"))}")
    print(f"    Semilla .................. {sem}")
    if G > 1:
        print(rojo("    Ojo: G > 1, se generan más paquetes que slots disponibles."))


# ============================== Pantallas ================================
def pantalla_resultados(r):
    encabezado("Resultados de la simulación")
    mostrar_parametros(r["parametros"])
    print(f"    Semilla usada ............ {r['semilla']}")
    print()
    v = r["parametros"]["ventana"]
    print(negrita("  Revisión del canal"))
    print(f"    {BLOQUE_VACIO} Vacíos ....... {r['vacios']:>5}  ({r['vacios']/v:6.1%})")
    print(f"    {BLOQUE_EXITO} Éxitos ....... {r['exitos']:>5}  ({r['exitos']/v:6.1%})")
    print(f"    {BLOQUE_COLISION} Colisiones ... {r['colisiones']:>5}  ({r['colisiones']/v:6.1%})")
    print()
    print(negrita("  Eficiencia"))
    print(f"    Simulada  S = éxitos / ventana = {verde(format(r["S_sim"], ".4f"))}")
    print(f"    Teórica   S = G·e^(-G)         = {oro(format(r["S_teo"], ".4f"))}")
    dif = abs(r["S_sim"] - r["S_teo"])
    print(f"    Diferencia                     = {dif:.4f}")
    print()
    barra("Simulada", r["S_sim"], verde)
    barra("Teórica ", r["S_teo"], oro)
    barra("Máximo  ", 1 / math.e, gris)


def barra(nombre, valor, color, ancho=40):
    llenos = int(round(valor / 0.5 * ancho))  # escala 0 a 0.5
    llenos = max(0, min(ancho, llenos))
    print(f"    {nombre} {color('█' * llenos)}{gris('░' * (ancho - llenos))} {valor:.3f}")


def pantalla_dispositivo(r):
    encabezado("Vector de tiempos y slots de un dispositivo")
    k = r["parametros"]["dispositivos"]
    d = pedir_numero(f"¿Qué dispositivo quieres ver? (1-{k})", int, 1, 1, k)
    dv = r["dispositivos"][d - 1]
    print()
    print(negrita(f"  Dispositivo {d}") + gris("   T = -(1/λ)·ln(U)   slot = techo(t / slot)"))
    linea()
    print(f"  {'n':>3}  {'U':>9}  {'T (ms)':>10}  {'t (ms)':>10}  {'slot':>6}  estado")
    linea()
    quien = r["quien"]
    ventana = r["parametros"]["ventana"]
    for paq in dv["paquetes"]:
        s = paq["slot"]
        if s > ventana:
            est = gris("fuera de la ventana")
        elif len(quien.get(s, [])) == 1:
            est = verde("éxito")
        else:
            otros = [x for x in quien[s] if x != d]
            est = rojo("colisión con " + ", ".join(map(str, otros)))
        marca = oro("*") if paq["recorrido"] else " "
        print(f"  {paq['n']:>3}  {paq['U']:>9.6f}  {paq['T_ms']:>10.4f}  "
              f"{paq['t_ms']:>10.4f}  {s:>5}{marca}  {est}")
    linea()
    print(gris("  * slot recorrido: el dispositivo ya tenía un paquete en ese slot."))
    print(f"  Vector de slots: {[p['slot'] for p in dv['paquetes']]}")


def pantalla_mapa(r):
    encabezado("Mapa de los slots de la ventana")
    print(f"  {BLOQUE_VACIO} vacío   {BLOQUE_EXITO} éxito   {BLOQUE_COLISION} colisión"
          + gris("   (50 slots por renglón)"))
    print()
    est = r["estados"]
    simb = [BLOQUE_VACIO, BLOQUE_EXITO, BLOQUE_COLISION]
    for i in range(0, len(est), 50):
        fila = "".join(simb[e] for e in est[i:i + 50])
        print(f"  {i + 1:>5} {fila}")
    print()
    col = [s for s, l in sorted(r["quien"].items())
           if len(l) > 1 and s <= r["parametros"]["ventana"]]
    if col:
        print(negrita("  Primeras colisiones:"))
        for s in col[:8]:
            print(f"    slot {s:>5}: dispositivos {', '.join(map(str, r['quien'][s]))}")


def pantalla_animacion(r):
    encabezado("Animación: el canal slot por slot")
    ventana = r["parametros"]["ventana"]
    hasta = pedir_numero("¿Cuántos slots animar?", int, min(200, ventana), 1, ventana)
    vel = pedir_numero("Velocidad (slots por segundo)", int, 40, 1, 1000)
    print()
    ex = co = va = 0
    try:
        for s in range(1, hasta + 1):
            l = r["quien"].get(s, [])
            if len(l) == 0:
                va += 1
                txt = gris("vacío")
            elif len(l) == 1:
                ex += 1
                txt = verde(f"ÉXITO      disp {l[0]}  →  antena  (ACK)")
            else:
                co += 1
                txt = rojo(f"COLISIÓN   disp {', '.join(map(str, l))}  (sin ACK)")
            S = ex / s
            print(f"  slot {s:>5} │ {txt}")
            print(f"\r  {gris('éxitos')} {ex}  {gris('colisiones')} {co}  "
                  f"{gris('vacíos')} {va}  {gris('S =')} {verde(format(S, ".3f"))}   ",
                  end="", flush=True)
            time.sleep(1.0 / vel)
            print("\r" + " " * 70 + "\r", end="")
    except KeyboardInterrupt:
        print(oro("\n  Animación detenida."))
    print(f"\n  Resultado en {s} slots: {ex} éxitos, {co} colisiones, "
          f"{va} vacíos  →  S = {verde(format(ex / s, ".3f"))}")


def pantalla_curva(p):
    encabezado("Curva completa: eficiencia contra G")
    print("  Se repite la simulación con varios valores de λ, dejando fijos K y T.")
    print("  Cada dispositivo genera paquetes hasta llenar la ventana.\n")
    n = pedir_numero("¿Cuántos puntos? (mínimo 20)", int, 20, 20, 60)
    gmax = pedir_numero("G máximo", float, 3.0, 0.5, 10.0)
    print()
    puntos = []
    K, T = p["dispositivos"], p["slot_ms"] / 1000.0
    base = p["semilla"] if p["semilla"] is not None else int(time.time()) % 100000
    print(f"  {'#':>3}  {'λ':>9}  {'G':>6}  {'S sim':>7}  {'S teo':>7}")
    linea(44)
    for i in range(1, n + 1):
        G = gmax * i / n
        lam = G / (K * T)
        q = dict(p, lam=lam)
        r = simular(q, semilla=base + i, modo_curva=True)
        puntos.append((G, r["S_sim"], r["S_teo"], lam))
        print(f"  {i:>3}  {lam:>9.2f}  {G:>6.3f}  {verde(format(r["S_sim"], ".4f"))}  "
              f"{oro(format(r["S_teo"], ".4f"))}")
    print()
    grafica_ascii(puntos, gmax)
    mejor = max(puntos, key=lambda x: x[1])
    print(f"\n  Máximo simulado: S = {verde(format(mejor[1], ".3f"))} en G = {mejor[0]:.2f}"
          f"   (teoría: {1 / math.e:.3f} en G = 1)")
    ruta = os.path.join(CARPETA, "resultados_curva.csv")
    with open(ruta, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["lambda", "G", "S_simulada", "S_teorica"])
        for G, ss, st, lam in puntos:
            w.writerow([f"{lam:.4f}", f"{G:.4f}", f"{ss:.6f}", f"{st:.6f}"])
    print(gris(f"  Datos guardados en {os.path.basename(ruta)}"))


def grafica_ascii(puntos, gmax, ancho=60, alto=16):
    smax = 0.45
    malla = [[" "] * ancho for _ in range(alto)]
    for x in range(ancho):                                   # curva teórica
        G = gmax * x / (ancho - 1)
        y = int(round(G * math.exp(-G) / smax * (alto - 1)))
        malla[alto - 1 - y][x] = oro("·")
    for G, ss, _, _ in puntos:                               # puntos simulados
        x = int(round(G / gmax * (ancho - 1)))
        y = int(round(min(ss, smax) / smax * (alto - 1)))
        malla[alto - 1 - y][x] = verde("●")
    print(f"  {verde('●')} simulada   {oro('·')} teórica S = G·e^(-G)\n")
    for i, fila in enumerate(malla):
        val = smax * (alto - 1 - i) / (alto - 1)
        etiqueta = f"{val:4.2f}" if i % 3 == 0 else "    "
        print(f"  {etiqueta} │{''.join(fila)}")
    print("       └" + "─" * ancho)
    marcas = "".join(f"{gmax * k / 4:<15.2f}" for k in range(4))
    print(f"        {marcas}{gmax:.2f}")
    print(" " * (8 + ancho // 2 - 1) + "G")


def guardar(r):
    rj = os.path.join(CARPETA, "resultados_terminal.json")
    rc = os.path.join(CARPETA, "vectores_terminal.csv")
    datos = {k: r[k] for k in ("semilla", "parametros", "vacios", "exitos",
                               "colisiones", "G", "S_sim", "S_teo")}
    datos["autor"] = AUTOR
    datos["vectores"] = {dv["id"]: [p["slot"] for p in dv["paquetes"]]
                         for dv in r["dispositivos"]}
    with open(rj, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=2)
    with open(rc, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["dispositivo", "paquete", "U", "T_ms", "t_ms", "slot"])
        for dv in r["dispositivos"]:
            for p in dv["paquetes"]:
                w.writerow([dv["id"], p["n"], f"{p['U']:.6f}", f"{p['T_ms']:.4f}",
                            f"{p['t_ms']:.4f}", p["slot"]])
    print(verde("\n  Guardado:"))
    print(f"    {os.path.basename(rj)}")
    print(f"    {os.path.basename(rc)}")


def cambiar_dispositivos(p):
    encabezado("Cambiar el número de dispositivos")
    print(f"  Actualmente hay {oro(p['dispositivos'])} dispositivos.")
    print(gris("  Atajos: + suma 10, - resta 10, o escribe el número exacto.\n"))
    txt = input("  Nuevo número de dispositivos: ").strip()
    if txt == "+":
        p["dispositivos"] += 10
    elif txt == "-":
        p["dispositivos"] = max(1, p["dispositivos"] - 10)
    elif txt:
        try:
            p["dispositivos"] = max(1, min(10000, int(txt)))
        except ValueError:
            print(rojo("  Número no válido, no se cambió."))
    print()
    mostrar_parametros(p)


def cambiar_parametros(p):
    encabezado("Cambiar parámetros")
    print(gris("  Presiona Enter para dejar el valor actual.\n"))
    p["dispositivos"] = pedir_numero("Dispositivos (K)", int, p["dispositivos"], 1, 10000)
    p["paquetes"] = pedir_numero("Paquetes por dispositivo", int, p["paquetes"], 1, 100000)
    p["lam"] = pedir_numero("λ (paquetes/s por dispositivo)", float, p["lam"], 0.001)
    p["slot_ms"] = pedir_numero("Duración del slot (ms)", float, p["slot_ms"], 0.001)
    p["ventana"] = pedir_numero("Ventana (slots)", int, p["ventana"], 1, 1000000)
    sem = input(f"  Semilla (vacío = nueva cada corrida) [{p['semilla']}]: ").strip()
    if sem.lower() in ("none", "n", "nueva"):
        p["semilla"] = None
    elif sem:
        try:
            p["semilla"] = int(sem)
        except ValueError:
            print(rojo("    Semilla no válida, no se cambió."))
    print()
    mostrar_parametros(p)


# ================================ Menú ===================================
def menu(p):
    r = None
    while True:
        encabezado("Menú principal")
        mostrar_parametros(p)
        if r:
            print(f"\n  Última corrida: S simulada = {verde(format(r["S_sim"], ".4f"))}"
                  f"  ·  S teórica = {oro(format(r["S_teo"], ".4f"))}")
        print()
        linea()
        print(f"  {oro('1')}  Correr simulación")
        print(f"  {oro('2')}  Cambiar número de dispositivos")
        print(f"  {oro('3')}  Cambiar todos los parámetros")
        print(f"  {oro('4')}  Ver tabla de un dispositivo (U, T, t, slot)")
        print(f"  {oro('5')}  Ver mapa de slots")
        print(f"  {oro('6')}  Animación del canal")
        print(f"  {oro('7')}  Curva completa S contra G")
        print(f"  {oro('8')}  Guardar resultados (JSON y CSV)")
        print(f"  {oro('9')}  Restaurar parámetros por defecto")
        print(f"  {oro('0')}  Salir")
        linea()
        op = input("  Elige una opción: ").strip()

        necesita = op in ("4", "5", "6", "8")
        if necesita and r is None:
            r = simular(p, p["semilla"])
        if necesita and r["parametros"] != p:
            print(oro("\n  Cambiaste parámetros; corro la simulación de nuevo."))
            r = simular(p, p["semilla"])
            time.sleep(1)

        if op == "1":
            r = simular(p, p["semilla"])
            pantalla_resultados(r)
            pausa()
        elif op == "2":
            cambiar_dispositivos(p)
            pausa()
        elif op == "3":
            cambiar_parametros(p)
            pausa()
        elif op == "4":
            pantalla_dispositivo(r)
            pausa()
        elif op == "5":
            pantalla_mapa(r)
            pausa()
        elif op == "6":
            pantalla_animacion(r)
            pausa()
        elif op == "7":
            pantalla_curva(p)
            pausa()
        elif op == "8":
            guardar(r)
            pausa()
        elif op == "9":
            p.clear()
            p.update(PARAMS_DEFECTO)
        elif op == "0":
            limpiar()
            print(f"\n  ¡Gracias!  ·  Slotted ALOHA  ·  {AUTOR}\n")
            break


def main():
    ap = argparse.ArgumentParser(description="Slotted ALOHA en terminal · " + AUTOR)
    ap.add_argument("--dispositivos", type=int, default=PARAMS_DEFECTO["dispositivos"])
    ap.add_argument("--paquetes", type=int, default=PARAMS_DEFECTO["paquetes"])
    ap.add_argument("--lam", type=float, default=PARAMS_DEFECTO["lam"])
    ap.add_argument("--slot", type=float, default=PARAMS_DEFECTO["slot_ms"])
    ap.add_argument("--ventana", type=int, default=PARAMS_DEFECTO["ventana"])
    ap.add_argument("--semilla", type=int, default=None)
    ap.add_argument("--directo", action="store_true",
                    help="corre una vez, muestra resultados y sale (sin menú)")
    a = ap.parse_args()
    p = {"dispositivos": a.dispositivos, "paquetes": a.paquetes, "lam": a.lam,
         "slot_ms": a.slot, "ventana": a.ventana, "semilla": a.semilla}
    try:
        if a.directo:
            r = simular(p, p["semilla"])
            pantalla_resultados(r)
            guardar(r)
        else:
            menu(p)
    except (KeyboardInterrupt, EOFError):
        print("\n  Saliste del programa.")


if __name__ == "__main__":
    main()
