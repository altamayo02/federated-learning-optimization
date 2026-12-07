"""Medición de tiempos contra T(n) para cada pieza del Proyecto Red (G2).

Para cada pieza y cada tamaño N genera una instancia con generador.py (semilla
fija), mide el tiempo de la pieza y lo compara con su conteo de operaciones
T(n). Escribe por pieza:
	data/mediciones/<pieza>.csv   N, parámetros, tiempo, T(n), tiempo/T(n)
	data/mediciones/<pieza>.svg   tiempo medido y c·T(n) en escala log-log
La constante c es la mediana de tiempo/T(n). Si tiempo/T(n) se mantiene
estable al crecer N, el crecimiento medido es el que predice T(n).
Solo biblioteca estándar.
"""
import argparse
import csv
import math
import os
import random
import statistics
import time

import costos
import fallas
import generador
import grafo
import red

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")


def cronometrar(fn, repeticiones):
	"""Mediana de `repeticiones` mediciones. Las llamadas muy cortas se repiten
	hasta sumar 50 ms y se divide, para que la resolución del reloj no domine."""
	veces = 1
	while True:
		t0 = time.perf_counter()
		for _ in range(veces):
			fn()
		if time.perf_counter() - t0 >= 0.05 or veces >= 2 ** 20:
			break
		veces *= 2
	medidas = []
	for _ in range(repeticiones):
		t0 = time.perf_counter()
		for _ in range(veces):
			fn()
		medidas.append((time.perf_counter() - t0) / veces)
	return statistics.median(medidas)


# Cada pieza recibe (N, semilla) y devuelve (función a medir, T(n), parámetros).
def base_seleccion(N, semilla):
	inst = red.Instancia(generador.generar(N, semilla))
	eleg = list(range(N))
	pasos = max(len(red.seleccion_voraz(inst, eleg, m)[0]) for m in ("ganancia", "razon"))

	def fn():
		for m in ("ganancia", "razon"):
			red.seleccion_voraz(inst, eleg, m)
	# pasos · N candidatos · N términos de la ganancia marginal (tau = N)
	return fn, pasos * N * N, {"k": inst.k, "pasos": pasos}


def base_reparto(N, semilla):
	inst = red.Instancia(generador.generar(N, semilla))
	S = list(range(inst.k))
	restante = list(inst.P)
	fn = lambda: red.reparto_voraz(inst, S, inst.B, restante)
	return fn, inst.B * math.log2(max(2, inst.k)), {"k": inst.k, "B": inst.B}


def v1_costos(N, semilla):
	inst = red.Instancia(generador.generar(N, semilla))
	pasos = len(costos.voraz_razon(inst, traza=False)[0])

	def fn():
		costos.voraz_razon(inst, traza=False)
		costos.mejor_individual(inst)
	# |S| pasos · N candidatos · N términos de la ganancia, más N evaluaciones de f({i}) de costo N
	return fn, (pasos + 1) * N * N, {"C": inst.C, "pasos": pasos}


def v2_fallas(N, semilla, q=0.2):
	inst = red.Instancia(generador.generar(N, semilla))
	B = inst.T * inst.B
	act = fallas.trayectoria(N, inst.T, q, random.Random(semilla))
	# pasos por ronda, para contar la selección como en base_seleccion
	pasos = sum(max(len(red.seleccion_voraz(inst, a, m)[0]) for m in ("ganancia", "razon"))
	            for a in act)
	fn = lambda: fallas.simular(inst, B, "uniforme", act, traza=False)
	# selección por ronda + filtro O(N) de elegibles por ronda + B unidades con montículo de tamaño k
	return fn, pasos * N * N + inst.T * N + B * math.log2(max(2, inst.k)), {"B_total": B, "q": q, "pasos": pasos}


def _v3(N, semilla, densidad=0.3, gamma=0.2):
	return grafo.InstanciaGrafo(generador.generar(N, semilla, densidad, gamma=gamma, modelo="competencia"))


def v3_voraz(N, semilla):
	inst = _v3(N, semilla)
	fn = lambda: grafo.voraz(inst, traza=False)
	return fn, inst.B * (N + 2 * inst.aristas), {"B": inst.B, "aristas": inst.aristas}


def v3_heuristica(N, semilla):
	inst = _v3(N, semilla)
	_, _, movs = grafo.heuristica(inst)
	xv, _ = grafo.voraz(inst, traza=False)
	soporte = sum(1 for v in xv if v > 0)
	grado = 2 * inst.aristas / N
	fn = lambda: grafo.heuristica(inst)
	# voraz + concentrar + (iteraciones + la que comprueba que no hay mejora) · pares · grado
	ops = inst.B * (N + 2 * inst.aristas) + (len(movs) + 1) * (soporte + 1) * N * (1 + grado)
	return fn, ops, {"B": inst.B, "aristas": inst.aristas, "iteraciones": len(movs)}


PIEZAS = {
	"base_seleccion": (base_seleccion, "pasos·N²", [20, 40, 80, 160, 320]),
	"base_reparto": (base_reparto, "B·log k", [20, 40, 80, 160, 320]),
	"v1_costos": (v1_costos, "(|S|+1)·N²", [20, 40, 80, 160, 320]),
	"v2_fallas": (v2_fallas, "T·pasos·N² + T·N + B·log k", [20, 40, 80, 160, 320]),
	"v3_voraz": (v3_voraz, "B·(N+2|E|)", [15, 30, 60, 120, 240]),
	"v3_heuristica": (v3_heuristica, "B·(N+2|E|) + it·|sop|·N·Δ", [15, 30, 60, 120, 240]),
}


def svg_loglog(filas, titulo, etiqueta, ruta):
	"""Gráfica log-log: puntos = tiempo medido, línea = c·T(n)."""
	W, H, m = 640, 420, 60
	xs = [r["N"] for r in filas]
	ys = [r["tiempo_s"] for r in filas] + [r["ajuste_s"] for r in filas]
	lx0, lx1 = math.log10(min(xs)), math.log10(max(xs))
	ly0, ly1 = math.floor(math.log10(min(ys))), math.ceil(math.log10(max(ys)))
	px = lambda x: m + (math.log10(x) - lx0) / (lx1 - lx0) * (W - 2 * m)
	py = lambda y: H - m - (math.log10(y) - ly0) / (ly1 - ly0) * (H - 2 * m)
	e = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" font-family="sans-serif" font-size="12">',
	     f'<rect width="{W}" height="{H}" fill="white"/>',
	     f'<text x="{W / 2}" y="24" text-anchor="middle" font-size="14">{titulo}</text>',
	     f'<line x1="{m}" y1="{H - m}" x2="{W - m}" y2="{H - m}" stroke="#333"/>',
	     f'<line x1="{m}" y1="{m}" x2="{m}" y2="{H - m}" stroke="#333"/>']
	for x in xs:
		e.append(f'<line x1="{px(x):.1f}" y1="{H - m}" x2="{px(x):.1f}" y2="{H - m + 5}" stroke="#333"/>')
		e.append(f'<text x="{px(x):.1f}" y="{H - m + 18}" text-anchor="middle">{x}</text>')
	for d in range(ly0, ly1 + 1):
		y = py(10 ** d)
		e.append(f'<line x1="{m}" y1="{y:.1f}" x2="{W - m}" y2="{y:.1f}" stroke="#ddd"/>')
		e.append(f'<text x="{m - 6}" y="{y + 4:.1f}" text-anchor="end">1e{d}</text>')
	e.append(f'<text x="{W / 2}" y="{H - 16}" text-anchor="middle">N (escala log)</text>')
	e.append(f'<text x="16" y="{H / 2}" text-anchor="middle" transform="rotate(-90 16 {H / 2})">tiempo en s (escala log)</text>')
	linea = " ".join(f"{px(r['N']):.1f},{py(r['ajuste_s']):.1f}" for r in filas)
	e.append(f'<polyline points="{linea}" fill="none" stroke="#c0392b" stroke-width="2"/>')
	for r in filas:
		e.append(f'<circle cx="{px(r["N"]):.1f}" cy="{py(r["tiempo_s"]):.1f}" r="4" fill="#1f4e99"/>')
	e.append(f'<circle cx="{m + 20}" cy="{m}" r="4" fill="#1f4e99"/><text x="{m + 30}" y="{m + 4}">medido</text>')
	e.append(f'<line x1="{m + 12}" y1="{m + 18}" x2="{m + 28}" y2="{m + 18}" stroke="#c0392b" stroke-width="2"/>'
	         f'<text x="{m + 30}" y="{m + 22}">c·T(n), T(n) = {etiqueta}</text>')
	e.append("</svg>")
	with open(ruta, "w", encoding="utf-8") as fh:
		fh.write("\n".join(e) + "\n")


def medir_pieza(nombre, tamanos, semilla, repeticiones, salida):
	preparar, etiqueta, _ = PIEZAS[nombre]
	filas = []
	for N in tamanos:
		fn, ops, params = preparar(N, semilla)
		t = cronometrar(fn, repeticiones)
		filas.append({"N": N, **params, "tiempo_s": t, "T_n": ops, "tiempo_sobre_T": t / ops})
		print(f"  {nombre} N={N}: {t:.6f} s, T(n)={ops:.0f}, tiempo/T(n)={t / ops:.3e}")
	c = statistics.median(r["tiempo_sobre_T"] for r in filas)
	for r in filas:
		r["ajuste_s"] = c * r["T_n"]
	pend = lambda clave: (math.log(filas[-1][clave] / filas[0][clave])
	                      / math.log(filas[-1]["N"] / filas[0]["N"]))
	resumen = {"pieza": nombre, "T(n)": etiqueta, "c": c,
	           "pendiente_medida": pend("tiempo_s"), "pendiente_T(n)": pend("T_n")}
	campos = list(dict.fromkeys(k for r in filas for k in r))
	with open(os.path.join(salida, f"{nombre}.csv"), "w", newline="", encoding="utf-8") as fh:
		w = csv.DictWriter(fh, fieldnames=campos)
		w.writeheader()
		w.writerows(filas)
	svg_loglog(filas, f"{nombre}: tiempo medido vs T(n)", etiqueta, os.path.join(salida, f"{nombre}.svg"))
	return resumen


def main():
	ap = argparse.ArgumentParser(description="Medición de tiempos contra T(n), G2 · Red")
	ap.add_argument("piezas", nargs="*", default=list(PIEZAS), help=f"por defecto todas: {', '.join(PIEZAS)}")
	ap.add_argument("--n", type=int, nargs="+", help="tamaños (por defecto los de cada pieza)")
	ap.add_argument("--semilla", type=int, default=2026)
	ap.add_argument("--repeticiones", type=int, default=5)
	ap.add_argument("-o", "--salida", default=os.path.join(DATA, "mediciones"))
	a = ap.parse_args()
	os.makedirs(a.salida, exist_ok=True)
	resumenes = []
	for nombre in a.piezas:
		if nombre not in PIEZAS:
			ap.error(f"pieza desconocida: {nombre}")
		resumenes.append(medir_pieza(nombre, a.n or PIEZAS[nombre][2], a.semilla, a.repeticiones, a.salida))
	# conserva las filas de las piezas que no se midieron en esta corrida
	ruta = os.path.join(a.salida, "resumen.csv")
	filas = {}
	if os.path.exists(ruta):
		with open(ruta, newline="", encoding="utf-8") as fh:
			filas = {f["pieza"]: f for f in csv.DictReader(fh)}
	filas.update({r["pieza"]: r for r in resumenes})
	with open(ruta, "w", newline="", encoding="utf-8") as fh:
		w = csv.DictWriter(fh, fieldnames=list(resumenes[0]))
		w.writeheader()
		w.writerows(filas[p] for p in PIEZAS if p in filas)
	print("\npieza            pendiente medida   pendiente de T(n)")
	for r in resumenes:
		print(f"{r['pieza']:16s} {r['pendiente_medida']:16.2f} {r['pendiente_T(n)']:18.2f}")


if __name__ == "__main__":
	main()
