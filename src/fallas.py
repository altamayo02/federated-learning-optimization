"""Variante 2 (G2 · Red): T rondas con nodos que fallan con probabilidad q.

Convenciones (las del informe, Problema con rondas, con fallos absorbentes):
	* Entre una ronda y la siguiente cada nodo activo falla con probabilidad q y
	  no vuelve. La ronda 1 empieza con todos activos. El conjunto activo se
	  conoce antes de seleccionar.
	* B es el presupuesto total de ruido para las T rondas (por defecto
	  T · presupuesto_ruido_por_ronda_B del JSON).
	* En cada ronda: selección con la solución base (cupo k y costos C) entre los
	  activos con presupuesto propio, y reparto voraz de lo disponible.
	  Lo que no se gasta pasa a la ronda siguiente.
Políticas de gasto planeado b_t (la última ronda recibe todo lo que queda):
	uniforme     b_t = floor(B / T)
	concentrada  b_t = floor(B · (T - t + 1) / (T (T + 1) / 2))
Para comparar, ambas políticas usan la misma trayectoria de fallos en cada
repetición. Costo de una simulación: O(T · (N·k·tau + N) + B log k), con tau = N
el costo de una ganancia marginal.
regla=1, 2 o 3 en simular aplica las reglas de la sustentación individual.
Solo biblioteca estándar.
"""
import argparse
import json
import os
import random
import statistics
import time
from datetime import datetime, timezone

import red

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
POLITICAS = ("uniforme", "concentrada")


def plan(politica, B, T):
	if politica == "uniforme":
		b = [B // T] * T
	else:
		total = T * (T + 1) // 2
		b = [B * (T - t + 1) // total for t in range(1, T + 1)]
	b[-1] = B - sum(b[:-1])
	return b


def trayectoria(N, T, q, rng):
	"""Activos de cada ronda. Sortea también los nodos ya caídos para que el número
	de sorteos por ronda sea siempre N y la semilla dé la misma secuencia para todo q."""
	activos, vivos = [], set(range(N))
	for t in range(1, T + 1):
		sorteo = [rng.random() for _ in range(N)]
		if t > 1:
			vivos = {i for i in vivos if sorteo[i] >= q}
		activos.append(sorted(vivos))
	return activos


def elegir_participantes(inst, eleg, disponible, restante, regla=0):
	"""Con regla 1, mejora el S del voraz con intercambios mientras suba la utilidad de la ronda."""
	S, traza = max((red.seleccion_voraz(inst, eleg, m) for m in ("ganancia", "razon")),
	               key=lambda r: inst.f(r[0]))
	intercambios = []
	if regla != 1:
		return S, traza, intercambios

	def utilidad(T):
		x, _ = red.reparto_voraz(inst, T, disponible, restante)
		return inst.f(T) + sum(inst.utilidad_nodo(i, v) for i, v in x.items())

	actual = utilidad(S)
	while True:
		costo = sum(inst.c[i] for i in S)
		mejor = None
		for sale in S:
			for entra in eleg:
				if entra in S or costo - inst.c[sale] + inst.c[entra] > inst.C:
					continue
				T = [entra if i == sale else i for i in S]
				v = utilidad(T)
				if v > (mejor[0] if mejor else actual) + 1e-9:
					mejor = (v, sale, entra, T)
		if mejor is None:
			return S, traza, intercambios
		intercambios.append({"sale": inst.ids[mejor[1]], "entra": inst.ids[mejor[2]],
		                     "antes": actual, "despues": mejor[0]})
		actual, S = mejor[0], mejor[3]


def simular(inst, B, politica, activos, traza=True, regla=0):
	"""Una trayectoria de fallos con una política.
	Devuelve (utilidad, rondas, presupuesto sin gastar al terminar)."""
	if regla == 2:
		mejor = max((simular(inst, B, p, activos, traza) + (p,) for p in POLITICAS), key=lambda r: r[0])
		for r in mejor[1]:
			r["plan"] = mejor[3]
		return mejor[:3]
	if regla == 3:
		nodos = sorted(set().union(*activos))
		grupos = (set(nodos[:len(nodos) // 2]), set(nodos[len(nodos) // 2:]))
		mejor = max((simular(inst, B // 2, politica, [[i for i in a if i in g] for a in activos], traza) + (n,)
		             for n, g in enumerate(grupos, 1)), key=lambda r: r[0])
		for r in mejor[1]:
			r["grupo"] = mejor[3]
		return mejor[:3]
	restante = list(inst.P)
	b = plan(politica, B, inst.T)
	arrastre, total, rondas = 0, 0.0, []
	for t in range(inst.T):
		eleg = [i for i in activos[t] if restante[i] > 0]
		disponible = b[t] + arrastre
		S, trS, intercambios = elegir_participantes(inst, eleg, disponible, restante, regla)
		x, trX = red.reparto_voraz(inst, S, disponible, restante)
		gastado = sum(x.values())
		arrastre = disponible - gastado
		for i, v in x.items():
			restante[i] -= v
		fS = inst.f(S)
		u = sum(inst.utilidad_nodo(i, v) for i, v in x.items())
		total += fS + u
		if traza:
			fallaron = sorted(set(activos[t - 1]) - set(activos[t])) if t else []
			rondas.append({
				"ronda": t + 1, "fallaron_antes": [inst.ids[i] for i in fallaron],
				"activos": len(activos[t]), "elegibles": len(eleg),
				"seleccion": [inst.ids[i] for i in S], "f_S": fS, "traza_seleccion": trS,
				"intercambios": intercambios,
				"planeado": b[t], "disponible": disponible, "gastado": gastado, "pasa_a_siguiente": arrastre,
				"reparto": {inst.ids[i]: v for i, v in x.items()}, "utilidad_reparto": u,
				"traza_reparto": trX,
				"verificacion": {
					"S subconjunto de los activos": set(S) <= set(activos[t]),
					f"|S| <= k ({len(S)} <= {inst.k})": len(S) <= inst.k,
					f"sum c_i <= C ({sum(inst.c[i] for i in S)} <= {inst.C})": sum(inst.c[i] for i in S) <= inst.C,
					f"gastado <= disponible ({gastado} <= {disponible})": gastado <= disponible,
					"x_i <= presupuesto restante del nodo": all(r >= 0 for r in restante),
				}})
	return total, rondas, arrastre


def comparar(inst, B, qs, repeticiones, semilla):
	"""Para cada q, R trayectorias; cada una se simula con las dos políticas."""
	resumen = []
	for q in qs:
		util = {p: [] for p in POLITICAS}
		sobra = {p: [] for p in POLITICAS}
		for r in range(repeticiones):
			act = trayectoria(inst.N, inst.T, q, random.Random(semilla * 1_000_003 + r))
			for p in POLITICAS:
				u, _, resto = simular(inst, B, p, act, traza=False)
				util[p].append(u)
				sobra[p].append(resto)
		fila = {"q": q, "repeticiones": repeticiones}
		for p in POLITICAS:
			fila[f"{p}_media"] = statistics.mean(util[p])
			fila[f"{p}_desviacion"] = statistics.stdev(util[p]) if repeticiones > 1 else 0.0
			fila[f"{p}_sin_gastar_media"] = statistics.mean(sobra[p])
		pares = list(zip(util["uniforme"], util["concentrada"]))
		fila["concentrada_gana_en"] = sum(1 for a, c in pares if c > a + 1e-9)
		fila["uniforme_gana_en"] = sum(1 for a, c in pares if a > c + 1e-9)
		resumen.append(fila)
	return resumen


def texto(nombre, B, q_traza, detalle, resumen, seg):
	L = [f"=== Caso: {nombre} | variante 2 | B total={B} | tiempo de la comparación: {seg:.3f} s ==="]
	for p, (util, rondas, _) in detalle.items():
		L.append(f"\n-- Trayectoria de ejemplo (q={q_traza}, repetición 0), política {p}: utilidad {util:.4f} --")
		for r in rondas:
			L.append(f"Ronda {r['ronda']}: fallaron antes {', '.join(r['fallaron_antes']) or 'ninguno'}; "
			         f"activos {r['activos']}, elegibles {r['elegibles']}")
			L.append(f"  selección: {', '.join(r['seleccion']) or '(vacía)'}   f(S)={r['f_S']:.4f}")
			for s in r["traza_seleccion"]:
				L.append(f"    paso {s['paso']}: +{s['elegido']} ganancia={s['ganancia_marginal']:.4f} costo={s['costo']}")
			L.append(f"  presupuesto: planeado {r['planeado']}, disponible {r['disponible']}, "
			         f"gastado {r['gastado']}, pasa a la siguiente {r['pasa_a_siguiente']}")
			L.append("  reparto: " + (", ".join(f"{k}={v}" for k, v in r["reparto"].items()) or "(nada)")
			         + f"   utilidad={r['utilidad_reparto']:.4f}")
			for k, ok in r["verificacion"].items():
				L.append(f"    [{'OK' if ok else 'FALLA'}] {k}")
	L.append("\n-- Comparación de políticas (media ± desviación de la utilidad total) --")
	L.append(f"{'q':>5} {'uniforme':>21} {'concentrada':>21} {'gana unif.':>11} {'gana conc.':>11}"
	         f" {'sin gastar unif.':>17} {'sin gastar conc.':>17}")
	for f in resumen:
		L.append(f"{f['q']:5.2f} {f['uniforme_media']:12.4f} ± {f['uniforme_desviacion']:6.2f} "
		         f"{f['concentrada_media']:12.4f} ± {f['concentrada_desviacion']:6.2f} "
		         f"{f['uniforme_gana_en']:11d} {f['concentrada_gana_en']:11d}"
		         f" {f['uniforme_sin_gastar_media']:17.2f} {f['concentrada_sin_gastar_media']:17.2f}")
	return "\n".join(L) + "\n"


def main():
	ap = argparse.ArgumentParser(description="Variante 2 G2 · Red: T rondas con fallos de probabilidad q")
	ap.add_argument("entrada", nargs="+", help="archivo(s) JSON de casos (formato de N15.json)")
	ap.add_argument("--q", type=float, nargs="+", default=[0.0, 0.1, 0.2, 0.3, 0.5, 0.8, 1.0])
	ap.add_argument("--presupuesto-total", type=int, help="B total (por defecto T · B por ronda)")
	ap.add_argument("--repeticiones", type=int, default=200)
	ap.add_argument("--semilla", type=int, default=2026)
	ap.add_argument("-o", "--salida", default=DATA,
	                help="carpeta de salida; se crean results/ y trace/ dentro (por defecto data/)")
	a = ap.parse_args()
	if any(not 0.0 <= q <= 1.0 for q in a.q):
		ap.error("cada q debe estar en [0, 1]")
	if a.repeticiones < 1:
		ap.error("--repeticiones debe ser >= 1")
	if a.presupuesto_total is not None and a.presupuesto_total < 0:
		ap.error("--presupuesto-total debe ser >= 0")
	for sub in ("results", "trace"):
		os.makedirs(os.path.join(a.salida, sub), exist_ok=True)
	for ruta in a.entrada:
		with open(ruta, encoding="utf-8") as fh:
			inst = red.Instancia(json.load(fh))
		if inst.T < 1:
			ap.error(f"{ruta}: numero_rondas debe ser >= 1 (el plan reparte B entre T rondas)")
		if any(c <= 0 for c in inst.c):
			ap.error(f"{ruta}: costo_participacion debe ser > 0 en todos los nodos (la selección por razón divide por c_i)")
		B = a.presupuesto_total if a.presupuesto_total is not None else inst.T * inst.B
		nombre = os.path.splitext(os.path.basename(ruta))[0] + "_v2"
		q_traza = 0.3 if 0.3 in a.q else a.q[0]
		act = trayectoria(inst.N, inst.T, q_traza, random.Random(a.semilla * 1_000_003))
		detalle = {p: simular(inst, B, p, act) for p in POLITICAS}
		t0 = time.perf_counter()
		resumen = comparar(inst, B, a.q, a.repeticiones, a.semilla)
		seg = time.perf_counter() - t0
		salida = {"caso": nombre, "presupuesto_total": B, "semilla": a.semilla,
		          "tiempo_comparacion_segundos": seg, "comparacion": resumen,
		          "ejemplo": {"q": q_traza, **{p: {"utilidad": u, "rondas": r, "sin_gastar": s}
		                                       for p, (u, r, s) in detalle.items()}}}
		with open(os.path.join(a.salida, "results", f"{nombre}.json"), "w", encoding="utf-8") as fh:
			json.dump(salida, fh, indent=2, ensure_ascii=False)
		txt = texto(nombre, B, q_traza, detalle, resumen, seg)
		tstamp = datetime.now(timezone.utc).strftime("%Y-%m-%d-%H-%M-%S")
		with open(os.path.join(a.salida, "trace", f"{nombre}_{tstamp}.txt"), "w", encoding="utf-8") as fh:
			fh.write(txt)
		print(txt)


if __name__ == "__main__":
	main()
