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

Documentación: `doc/Manual Técnico.pdf` (algoritmo, formatos y limitaciones; fuente en `doc/Manual Técnico.tex`) y `doc/Formalización.pdf` (informe: formalización y prueba de NP-dureza; fuente en `doc/Formalización.tex`, compilar con pdfLaTeX).
