<div align="center">

# ◉ Slotted ALOHA Studio

*Una aplicación de escritorio para explorar la eficiencia de Slotted ALOHA*

**Sierra Rodriguez Dibri Merari** · Redes Móviles

![Python](https://img.shields.io/badge/Python-3.8%2B-7C5CC4?logo=python&logoColor=white)
![Tkinter](https://img.shields.io/badge/GUI-Tkinter-1F9E8F)
![numpy](https://img.shields.io/badge/numpy-✓-E66A6A)
![matplotlib](https://img.shields.io/badge/matplotlib-✓-E3A33B)

</div>

![Slotted ALOHA Studio](img/app_final.png)

## ✨ Qué hace

Slotted ALOHA Studio abre una ventana donde eliges el número de dispositivos, los paquetes por dispositivo y el rango de **λ**, y presionas **▶ Iniciar**. Luego:

- 📈 Cada punto se dibuja sobre la gráfica **S contra G** en cuanto termina de simularse.
- 🎨 Cada corrida se agrega con otro color, **encimada** sobre las anteriores y sobre la teoría.
- 🟥 La **zona saturada** (G > 1) está sombreada, y el máximo teórico 1/e está marcado.
- 📊 Una segunda gráfica muestra cómo se reparten los slots (**éxito / colisión / vacío**) al subir el tráfico.
- 📋 Una tabla lista cada punto, y los indicadores "en vivo" muestran S, G, el máximo y el error medio.
- ⏸ Puedes **pausar**, **detener**, cambiar la velocidad de la animación y **exportar** PNG + CSV.

## 🚀 Instalación

```bash
git clone -b sierra-dibri --single-branch https://github.com/CharlieLkz/Slotted-Aloha-.git slotted-aloha-studio
cd slotted-aloha-studio
pip install -r requirements.txt
python slotted_aloha_app.py
```

<details>
<summary><b>¿Error con tkinter?</b></summary>

- **Windows:** reinstala Python desde python.org con la casilla *tcl/tk and IDLE* activada.
- **macOS (Homebrew):** `brew install python-tk`
- **Ubuntu/Debian:** `sudo apt install python3-tk`

</details>

## ⚙️ Valores iniciales

| Control | Valor |
|---|---|
| Dispositivos (K) | 100 |
| Paquetes por dispositivo | 1000 |
| λ inicial → final | 1 → 28 paquetes/s |
| Valores de λ | 24 (+ λ de saturación) |
| Corridas encimadas | 6 |
| Semilla | 314 |

La ventana te avisa en qué λ cae la saturación según la K que pongas (λ = 1000 / K).

## 🏗️ Diseño del programa

La simulación corre en un **hilo aparte**, así que la ventana no se congela mientras calcula:

```mermaid
flowchart LR
    A[AppSlottedAloha<br/>Tkinter] -- Iniciar --> B[HiloSimulacion<br/>threading]
    B -- simular_punto --> C[numpy]
    B -- "queue.Queue" --> A
    A --> D[GraficaEficiencia<br/>matplotlib embebido]
    A --> E[Tabla y estado]
```

| Clase / función | Qué hace |
|---|---|
| `ParametrosSimulacion` | `NamedTuple` inmutable con los valores del experimento |
| `simular_punto()` | simulación vectorizada con numpy; cuenta los slots con `np.unique` |
| `HiloSimulacion` | recorre corridas y λ, y respeta pausa y detención con `threading.Event` |
| `GraficaEficiencia` | dibuja la teoría, la zona saturada, las corridas y el reparto de slots |
| `AppSlottedAloha` | ventana, controles, tabla, indicadores y exportación |

### El modelo

$$T = -\frac{1}{\lambda}\ln U \qquad G = K\,\lambda\,T_{slot} \qquad S_{teórica} = G\,e^{-G}$$

1. Cada dispositivo genera sus 1000 paquetes con tiempos exponenciales.
2. Cada paquete sale en el siguiente slot, sin que un dispositivo repita slot.
3. Se mide hasta que el primer dispositivo agota sus paquetes.
4. S = slots con un solo paquete ÷ slots medidos.

## 📈 Resultado

![Eficiencia](img/eficiencia.png)

Con las 6 corridas, el máximo simulado fue **S = 0.371 en λ = 10**, justo en G = 1. El máximo teórico es **0.368**. Pasando la saturación, las colisiones dominan y la eficiencia cae.

Al terminar, la app guarda automáticamente `resultados/eficiencia_slotted_aloha.png` y `resultados/puntos_slotted_aloha.csv`.

---

<sub>Licencia MIT © Sierra Rodriguez Dibri Merari</sub>
