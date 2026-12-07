# Métodos de optimización de aprendizaje federado
El presente proyecto representa un trabajo semestral que consolida los saberes adquiridos en el curso de Análisis y Diseño de Algoritmos.

## Solución base, Grupo 2 · Red

Elige los nodos participantes de cada ronda con un voraz submodular y reparte el presupuesto de ruido con un voraz de montículo, a lo largo de T rondas.

### Ejecución
```bash
python3 src/red.py data/N15.json                         # escribe en data/results y data/trace
python3 src/red.py caso1.json caso2.json -o salida       # varios casos, otra carpeta (se crea sola)
python3 src/red.py caso.json --sin-exacto                # omite la verificación por fuerza bruta
python3 tests/test_red.py                                # pruebas
```
Requiere Python 3.8 o superior (probado en 3.8 y 3.14) y ninguna dependencia (`requirements.txt`).
Los comandos funcionan desde cualquier directorio.

Por cada caso escribe, dentro de la carpeta de salida (por defecto `data/`):

- `results/<caso>.json`: resultado, tiempo y traza completa. Se sobrescribe en cada ejecución.
- `trace/<caso>_<AAAA-MM-DD-hh-mm-ss>.txt`: la misma traza en texto legible, con la fecha UTC de la ejecución. No se sobrescribe, así quedan las corridas anteriores.

La evidencia entregada del caso N15 es `data/results/N15.json` y su traza `data/trace/N15_2026-11-05-10-00-00.txt` (mismo tiempo, 0,001095 s).

### Segunda entrega

```bash
python3 src/costos.py data/control/v1_razon_vs_individual.json   # control V1: razón 2, mejor individual y óptimo 10
python3 src/costos.py data/N15.json                     # V1 con el caso de la docente (sin cupo k)
python3 src/fallas.py data/N15.json                     # V2: uniforme vs concentrada, q en {0; 0,1; 0,2; 0,3; 0,5; 0,8; 1}, 200 repeticiones, semilla 2026
python3 src/grafo.py data/control/v3_competencia.json   # control V3: voraz (2,0) U=7; heurística y óptimo (0,2) U=9 (escribe v3_competencia_v3)
python3 src/grafo.py data/control/v3_aditivo.json       # mismo caso, modelo aditivo: el voraz es óptimo (escribe v3_aditivo_v3)
python3 src/generador.py --n 20 40 80 160 320 --semilla 2026   # instancias de base, V1 y V2 en data/sinteticas/G_N<N>_s2026.json
python3 src/generador.py --n 15 30 60 120 240 --semilla 2026 --densidad 0.3 --gamma 0.2 --modelo competencia   # instancias de V3
python3 tests/test_grafo.py                             # pruebas de la variante 3 y del generador
python3 tests/test_costos.py                            # pruebas de la variante 1
python3 tests/test_fallas.py                            # pruebas de la variante 2
python3 src/medir.py                                    # todas las piezas, 5 tamaños, semilla 2026 (unos 3 min)
python3 src/medir.py v3_voraz --n 15 30 60 120 240      # una pieza con tamaños propios
python3 tests/test_medir.py
```
`medir.py` escribe en `data/mediciones/` un CSV y una gráfica SVG log-log por pieza (tiempo medido contra c·T(n)) y `resumen.csv` con la pendiente medida y la que predice T(n). Piezas: `base_seleccion`, `base_reparto`, `v1_costos`, `v2_fallas`, `v3_voraz`, `v3_heuristica`. Opciones: `--n` (tamaños), `--semilla` (2026), `--repeticiones` (mediana de 5 mediciones) y `-o` (carpeta, por defecto `data/mediciones`). Si se mide solo una parte de las piezas, `resumen.csv` conserva las filas de las demás.
`costos.py`, `fallas.py` y `grafo.py` escriben en `data/results` y `data/trace`, igual que `red.py`, y aceptan `-o carpeta` (se crea sola). Agregan los sufijos `_v1`, `_v2` y `_v3` al nombre del caso para no sobrescribir los resultados de `red.py` (por ejemplo `data/results/N15_v1.json`); con `--modelo`, `grafo.py` agrega además el modelo antes del sufijo (`<caso>_aditivo_v3`). `costos.py` y `grafo.py` aceptan `--sin-exacto` para omitir la enumeración exhaustiva; `grafo.py` acepta `--modelo {aditivo,competencia}` y `--gamma` para sobrescribir los del JSON.

Opciones de `fallas.py`: `--q` (lista de probabilidades en [0, 1]), `--presupuesto-total` (B de las T rondas; por defecto T · `presupuesto_ruido_por_ronda_B`), `--repeticiones` (por defecto 200) y `--semilla` (por defecto 2026). La traza de ejemplo usa q = 0,3 si está en la lista y, si no, el primer q.

Opciones del generador: `--n` (tamaños), `--semilla` (2026), `--densidad` (probabilidad de cada arista, 1,0), `--rondas` (3), `--gamma` y `--modelo` (campos de la variante 3; con `--modelo` el archivo termina en `_<modelo>.json`) y `-o` (carpeta, por defecto `data/sinteticas`). Produce el mismo formato que `data/N15.json`; con la misma semilla y los mismos argumentos el archivo es idéntico. Las 10 instancias de `data/sinteticas/` salen de los dos comandos anteriores y son las mismas que `medir.py` genera en memoria para cada pieza.

Documentación: `doc/Manual Técnico.pdf` (algoritmo, formatos y limitaciones; fuente en `doc/Manual Técnico.tex`) y `doc/Formalización.pdf` (informe: formalización y prueba de NP-dureza; fuente en `doc/Formalización.tex`, compilar con pdfLaTeX).
