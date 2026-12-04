<div align="center">

# 📡 Slotted ALOHA · Redes Móviles

**Simulación del protocolo Slotted ALOHA: eficiencia, saturación y curva teórica contra la experimental**

![Python](https://img.shields.io/badge/Python-3.8%2B-3776AB?logo=python&logoColor=white)
![Ramas](https://img.shields.io/badge/versiones-3%20ramas-7C5CC4)
![Licencia](https://img.shields.io/badge/licencia-MIT-D4A93A)

<img src="img/barrido_lambda.png" width="720" alt="Eficiencia de Slotted ALOHA al variar lambda">

</div>

---

## 🗂️ Las tres versiones del proyecto

Este repositorio tiene **tres implementaciones distintas** del mismo experimento. Cada una vive en su propia rama, con su propia interfaz, arquitectura y README.

| Rama | Autor(a) | Interfaz | Tecnología |
|---|---|---|---|
| [`main`](https://github.com/CharlieLkz/Slotted-Aloha-/tree/main) | **Carlos Alberto Lazcano Vásquez** | Terminal con menú + ventana de matplotlib | Python, numpy, matplotlib |
| [`emir-velasquez`](https://github.com/CharlieLkz/Slotted-Aloha-/tree/emir-velasquez) | **Emir Velasquez Rios** | Tablero gráfico **100 % en la terminal** (braille + colores) | Solo biblioteca estándar |
| [`sierra-dibri`](https://github.com/CharlieLkz/Slotted-Aloha-/tree/sierra-dibri) | **Sierra Rodriguez Dibri Merari** | **Aplicación de escritorio** con controles | Tkinter, numpy, matplotlib |

> 🤖 Las tres versiones se desarrollaron con apoyo de un modelo de inteligencia artificial (Claude) para mostrar cómo el mismo problema puede resolverse con diseños y arquitecturas distintas.

### Clonar solo una versión

```bash
git clone -b main           --single-branch https://github.com/CharlieLkz/Slotted-Aloha-.git slotted-carlos
git clone -b emir-velasquez --single-branch https://github.com/CharlieLkz/Slotted-Aloha-.git slotted-emir
git clone -b sierra-dibri   --single-branch https://github.com/CharlieLkz/Slotted-Aloha-.git slotted-sierra
```

---

## 📖 ¿Qué es Slotted ALOHA?

Muchos dispositivos comparten un mismo canal. El tiempo se divide en **slots** del tamaño de un paquete, y cada dispositivo solo transmite **al inicio de un slot**.

| Dispositivos en el slot | Resultado |
|:---:|---|
| 0 | ⬜ vacío |
| 1 | 🟩 éxito |
| 2 o más | 🟥 colisión |

Como una colisión solo puede durar un slot, la eficiencia máxima sube de **18.4 %** (ALOHA puro) a **36.8 %** (1/e). Ese máximo se alcanza en el **punto de saturación, G = 1**.

$$T = -\frac{1}{\lambda}\ln(U) \qquad S_{teo} = G\,e^{-G} \qquad G = K\cdot\lambda\cdot T_{slot}$$

---

## 👤 Versión de Carlos (esta rama)

### 1. `slotted_aloha_lambda.py`: barrido de λ con gráfica en vivo

Usa 100 dispositivos con 1000 paquetes cada uno y barre λ de 1 a 30. Cada punto aparece en la ventana en cuanto se simula, y cada corrida se encima en otro color sobre la curva teórica.

```bash
pip install -r requirements.txt
python slotted_aloha_lambda.py            # pregunta los parámetros
python slotted_aloha_lambda.py --directo  # usa los valores por defecto
```

<img src="img/ventana_en_vivo.png" width="720" alt="Ventana en vivo">

| Parámetro | Por defecto |
|---|---|
| Dispositivos (K) | 100 |
| Paquetes por dispositivo | 1000 |
| λ | 1 a 30 (25 valores + λ = 10) |
| Corridas encimadas | 5 |
| Semilla | 2026 |

**Resultado:** S máxima simulada de **0.373** en λ = 10 (G = 1), contra 0.368 de la teoría. El error promedio fue de **0.0017**.

### 2. `slotted_aloha_terminal.py`: simulador con menú

Arranca con 50 dispositivos y 10 paquetes cada uno. Desde el menú se cambia el número de dispositivos y se pueden ver la tabla de cada dispositivo, el mapa de slots, una animación y la curva S contra G. No necesita instalar nada.

```bash
python slotted_aloha_terminal.py --semilla 2026
```

<p>
<img src="img/menu.png" width="400" alt="Menú">
<img src="img/mapa.png" width="400" alt="Mapa de slots">
</p>

---

## 📄 Licencia

MIT. Ver [LICENSE](LICENSE).
