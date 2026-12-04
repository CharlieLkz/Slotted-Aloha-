# ◢◤ ALOHA LAB

> Slotted ALOHA en vivo, **todo dentro de la terminal**.
> Por **Emir Velasquez Rios** · Redes Móviles

![python](https://img.shields.io/badge/python-3.8+-00E5FF?style=flat-square&logo=python&logoColor=white)
![deps](https://img.shields.io/badge/dependencias-0-AAFF00?style=flat-square)
![ui](https://img.shields.io/badge/interfaz-terminal-FF40A0?style=flat-square)

![Tablero de ALOHA LAB](img/tablero.png)

ALOHA LAB barre la tasa de llegada **λ** y dibuja la eficiencia de Slotted ALOHA en un tablero de pantalla completa. La gráfica está hecha con **caracteres braille**: cada carácter equivale a 2×4 "píxeles". Cada corrida es una capa de color que se encima sobre la curva teórica, para ver con claridad la subida, el **punto de saturación** y la caída después.

No usa numpy ni matplotlib: solo la biblioteca estándar de Python.

---

## ⚡ Arranque rápido

```bash
git clone -b emir-velasquez --single-branch https://github.com/CharlieLkz/Slotted-Aloha-.git aloha-lab
cd aloha-lab
python aloha_lab.py
```

| comando | qué hace |
|---|---|
| `python aloha_lab.py` | muestra un formulario y luego el tablero |
| `python aloha_lab.py --rapido` | usa los valores por defecto, sin preguntar |
| `python aloha_lab.py --lam-max 40 --corridas 6` | cambia parámetros sueltos |
| `python aloha_lab.py --sin-animacion` | solo imprime los puntos (útil para scripts) |

> 💡 En Windows, usa **Windows Terminal** o la terminal de VS Code para ver bien los colores y los caracteres braille. En macOS y Linux, cualquier terminal moderna sirve.

## 🎛️ Parámetros por defecto

```
dispositivos (K) ........ 100
paquetes por dispositivo  1000
λ ....................... 0.5 → 35 paquetes/s (30 valores + λ de saturación)
corridas encimadas ...... 4
semilla ................. 7   (cada corrida suma 101)
slot .................... 1 ms
```

## 🧠 Cómo funciona

```
Ajustes ──► Laboratorio ──► MotorSlotted ──► Medicion
                 │                               │
                 ▼                               ▼
              Tablero ◄── LienzoBraille      Exportador ──► CSV + SVG
```

| pieza | responsabilidad |
|---|---|
| `Ajustes` | dataclass con los parámetros y la lista de λ |
| `MotorSlotted` | genera los slots de cada dispositivo y los cuenta con `collections.Counter` |
| `LienzoBraille` | dibuja líneas (Bresenham), puntos y curvas en caracteres braille |
| `Tablero` | arma el cuadro completo: encabezado, gráfica, paneles y barras de progreso |
| `Exportador` | escribe el CSV y una gráfica **SVG** hecha a mano |

**Modelo**

1. Tiempo entre paquetes: `T = -ln(1 − U) / λ`
2. Slot de salida: `⌈t / T_slot⌉`. Un dispositivo nunca repite slot.
3. Ventana: termina cuando el primer dispositivo se queda sin paquetes, para que los K estén activos todo el tiempo medido.
4. `S = éxitos / slots`, `G = K·λ·T_slot`, y la teoría es `S = G·e^(−G)`.

## 📊 Resultados

![Resumen](img/resumen.png)

| | valor |
|---|---|
| S máxima simulada | **0.3710** en λ = 10 (G = 1) |
| S máxima teórica | 0.3679 (1/e) |
| Error medio / máximo | 0.0017 / 0.0056 |
| Tiempo total | unos 7 s (124 puntos) |

Al terminar se guardan `aloha_lab_resultados.csv` y `aloha_lab_grafica.svg`. El SVG se abre con cualquier navegador:

![Gráfica SVG](img/grafica_svg.png)

---

MIT © Emir Velasquez Rios
