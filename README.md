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

### Segunda entrega (en construcción)

```bash
python3 src/costos.py data/control/v1_razon_vs_individual.json   # control V1: razón 2, mejor individual y óptimo 10
python3 src/costos.py data/N15.json                     # V1 con el caso de la docente (sin cupo k)
python3 src/fallas.py data/N15.json                     # V2: uniforme vs concentrada, q = 0…1, 200 repeticiones, semilla 2026
python3 src/grafo.py data/control/v3_competencia.json   # control V3: voraz (2,0) U=7; heurística y óptimo (0,2) U=9
python3 src/grafo.py data/control/v3_aditivo.json       # mismo caso, modelo aditivo: el voraz es óptimo
python3 src/generador.py --n 15 30 60 120 240 --semilla 2026   # instancias sintéticas en data/sinteticas/
python3 tests/test_grafo.py                             # pruebas de la variante 3 y del generador
python3 tests/test_costos.py                            # pruebas de la variante 1
python3 tests/test_fallas.py                            # pruebas de la variante 2
python3 src/medir.py                                    # todas las piezas, 5 tamaños, semilla 2026 (unos 3 min)
python3 src/medir.py v3_voraz --n 15 30 60 120 240      # una pieza con tamaños propios
python3 tests/test_medir.py
```
`medir.py` escribe en `data/mediciones/` un CSV y una gráfica SVG log-log por pieza (tiempo medido contra c·T(n)) y `resumen.csv` con la pendiente medida y la que predice T(n). Piezas: `base_seleccion`, `base_reparto`, `v1_costos`, `v2_fallas`, `v3_voraz`, `v3_heuristica`.
`costos.py`, `fallas.py` y `grafo.py` escriben en `data/results` y `data/trace`, igual que `red.py`; `costos.py` y `fallas.py` agregan los sufijos `_v1` y `_v2` al nombre del caso para no sobrescribir los resultados de `red.py`. El generador produce el mismo formato que `data/N15.json`; con la misma semilla el archivo es idéntico.

Documentación: `doc/Manual Técnico.pdf` (algoritmo, formatos y limitaciones; fuente en `doc/Manual Técnico.tex`) y `doc/Formalización.pdf` (informe: formalización y prueba de NP-dureza; fuente en `doc/Formalización.tex`, compilar con pdfLaTeX).
