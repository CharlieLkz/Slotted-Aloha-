<div align="center">

# 📡 Slotted ALOHA en terminal

**Simulación del protocolo de acceso al medio Slotted ALOHA, 100% desde la terminal**

![Python](https://img.shields.io/badge/Python-3.8%2B-3776AB?logo=python&logoColor=white)
![Sin dependencias](https://img.shields.io/badge/dependencias-ninguna-2ea44f)
![Plataforma](https://img.shields.io/badge/Windows%20%7C%20macOS%20%7C%20Linux-terminal-0B1F3A)
![Licencia](https://img.shields.io/badge/licencia-MIT-D4A93A)

Proyecto de **Redes Móviles** · Autor: **Carlos Alberto Lazcano Vásquez**

<img src="img/menu.png" width="620" alt="Menú principal del simulador">

</div>

---

## 📖 ¿Qué es Slotted ALOHA?

Es un protocolo en el que muchos dispositivos comparten un mismo canal. El tiempo se divide en **ranuras (slots)** del tamaño de un paquete, y cada dispositivo solo puede transmitir **al inicio de un slot**.

En cada slot pasa una de tres cosas:

| Dispositivos que transmiten | Resultado |
|:---:|:---|
| 0 | ⬜ **Vacío**: nadie usó el slot |
| 1 | 🟩 **Éxito**: el paquete llega y la antena manda un ACK |
| 2 o más | 🟥 **Colisión**: los paquetes chocan y se pierden |

Comparado con ALOHA puro, una colisión solo puede durar un slot. Por eso la eficiencia máxima sube de **18.4 %** a **36.8 %** (1/e), cuando **G = 1**.

## ⚙️ Cómo funciona la simulación

1. **Tráfico.** Cada dispositivo genera sus paquetes con la transformada inversa de la exponencial:

   $$T = -\frac{1}{\lambda}\ln(U), \qquad U \sim \text{Uniforme}(0,1)$$

2. **Instante de creación.** Se suman los tiempos $T$ de cada dispositivo.
3. **Asignación a slots.** El paquete espera al siguiente slot: $\text{slot} = \lceil t / T_{slot} \rceil$.
4. **Revisión del canal.** Se cuentan los slots vacíos, los éxitos y las colisiones.
5. **Eficiencia.** Se compara la eficiencia simulada con la teórica:

   $$S_{sim} = \frac{\text{éxitos}}{\text{slots}} \qquad\qquad S_{teo} = G\,e^{-G}, \quad G = K\cdot\lambda\cdot T$$

### Parámetros por defecto

| Parámetro | Valor |
|---|---|
| Dispositivos (K) | **50** (se puede cambiar desde el menú) |
| Paquetes por dispositivo | 10 |
| λ por dispositivo | 10 paquetes/s |
| Duración del slot | 1 ms |
| Ventana analizada | 1000 slots (1 s) |
| Tráfico G | 0.5 |

## 🚀 Cómo usarlo

No hay que instalar nada. Solo necesitas **Python 3.8 o más nuevo**.

```bash
git clone https://github.com/CharlieLkz/Slotted-Aloha-.git
cd Slotted-Aloha-
python slotted_aloha_terminal.py
```

> En macOS y Linux usa `python3` en lugar de `python`.

### Otras formas de correrlo

```bash
python slotted_aloha_terminal.py --dispositivos 100          # empezar con 100 dispositivos
python slotted_aloha_terminal.py --semilla 2026 --directo    # una corrida sin menú
python slotted_aloha_terminal.py --help                      # ver todas las opciones
```

## 🖥️ Menú

| Opción | Qué hace |
|:---:|---|
| 1 | Corre la simulación y muestra vacíos, éxitos, colisiones y eficiencia |
| 2 | **Cambia el número de dispositivos** (número exacto, o `+` y `-` de 10 en 10) |
| 3 | Cambia todos los parámetros: λ, paquetes, slot, ventana y semilla |
| 4 | Tabla de un dispositivo con U, T, t y slot |
| 5 | Mapa a colores de los 1000 slots |
| 6 | Animación del canal slot por slot |
| 7 | Curva completa de S contra G (20 puntos o más) |
| 8 | Guarda los resultados en JSON y CSV |

## 📊 Resultados

### Una corrida con 50 dispositivos (semilla 2026)

<img src="img/resultados.png" width="620" alt="Resultados de la simulación">

Hubo **627** slots vacíos, **308** éxitos y **65** colisiones. La eficiencia simulada fue **0.308** y la teórica es **0.303**.

### Mapa de los slots

<img src="img/mapa.png" width="620" alt="Mapa de los 1000 slots">

### Curva completa: S contra G (100 dispositivos)

<img src="img/curva.png" width="620" alt="Curva de eficiencia simulada contra teórica">

Los puntos simulados siguen la curva teórica $S = G\,e^{-G}$, y el máximo queda cerca de **G = 1**.

## 📁 Archivos que genera

| Archivo | Contenido |
|---|---|
| `resultados_terminal.json` | Parámetros, conteos, eficiencia y vector de slots de cada dispositivo |
| `vectores_terminal.csv` | U, T, t y slot de cada paquete |
| `resultados_curva.csv` | λ, G, S simulada y S teórica de cada punto de la curva |

## 👤 Autor

**Carlos Alberto Lazcano Vásquez**
Proyecto de la materia **Redes Móviles**

## 📄 Licencia

Distribuido bajo la licencia MIT. Ver [LICENSE](LICENSE).
