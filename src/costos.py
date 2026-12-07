"""Variante 1 (G2 · Red): selección con costos de participación distintos.

Maximiza f(S) sujeto a sum_{i in S} c_i <= C, sin cupo k (Problema de costos
del informe). f es la misma de red.py. Algoritmo de Khuller, Moss y Naor (1999):
el mejor entre
	el voraz por razón: agrega el nodo de mayor ganancia marginal / costo entre
	los que caben, y descarta los que ya no caben;
	el mejor nodo individual: argmax f({i}) con c_i <= C.
Garantiza f(S) >= (1/2)(1 - 1/e) · f(S*). Para f monótona y submodular general
(no solo cobertura) la misma garantía la prueban Krause y Guestrin (2005).
El exacto enumera subconjuntos y solo se usa para verificar instancias pequeñas.
Solo biblioteca estándar.
"""
import argparse
import json
import math
import os
import time
from datetime import datetime, timezone

import red

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
COTA = (1 - 1 / math.e) / 2


def voraz_razon(inst, traza=True):
	"""Costo O(|S| · N · N): por paso, hasta N candidatos con ganancia O(N).
	Descartar al instante lo que no cabe da el mismo S que KMN: el costo solo crece."""
	miss = [1.0] * inst.N
	S, costo, pasos = [], 0, []
	activos = list(range(inst.N))
	while True:
		descartados = [i for i in activos if costo + inst.c[i] > inst.C]
		activos = [i for i in activos if costo + inst.c[i] <= inst.C]
		if traza and descartados and pasos:
			pasos[-1]["descartados_despues"] = [inst.ids[i] for i in descartados]
		if not activos:
			break
		ganancias = {i: red._marginal(inst, miss, i) for i in activos}
		i = max(activos, key=lambda l: (ganancias[l] / inst.c[l], -l))
		activos.remove(i)
		S.append(i)
		costo += inst.c[i]
		for j in range(inst.N):
			miss[j] *= 1.0 - inst.w[i][j]
		if traza:
			pasos.append({
				"paso": len(S), "elegido": inst.ids[i], "ganancia_marginal": ganancias[i],
				"costo": inst.c[i], "razon": ganancias[i] / inst.c[i], "costo_acumulado": costo,
				"candidatos_razon": {inst.ids[l]: round(ganancias[l] / inst.c[l], 6) for l in ganancias}})
	return S, pasos


def mejor_individual(inst):
	"""Costo O(N · N): f({i}) = sum_j a_j · w_ij."""
	valores = {i: inst.f([i]) for i in range(inst.N) if inst.c[i] <= inst.C}
	if not valores:
		return [], {}
	i = max(valores, key=lambda l: (valores[l], -l))
	return [i], {inst.ids[l]: v for l, v in valores.items()}


def exacto(inst, limite=2 ** 20):
	"""Recorre los subconjuntos que caben en C (poda por costo). None si N es tal
	que 2^N supera `limite`."""
	if 2 ** inst.N > limite:
		return None
	mejor, mejor_S = -1.0, []
	S = []

	def rec(i, resto):
		nonlocal mejor, mejor_S
		if i == inst.N:
			v = inst.f(S)
			if v > mejor:
				mejor, mejor_S = v, list(S)
			return
		if inst.c[i] <= resto:
			S.append(i)
			rec(i + 1, resto - inst.c[i])
			S.pop()
		rec(i + 1, resto)

	rec(0, inst.C)
	return mejor_S, mejor


def resolver(inst, verificar_exacto=True):
	t0 = time.perf_counter()
	Sv, pasos = voraz_razon(inst)
	Si, valores = mejor_individual(inst)
	fv, fi = inst.f(Sv), inst.f(Si)
	S, origen = (Sv, "voraz por razón") if fv >= fi else (Si, "mejor individual")
	seg = time.perf_counter() - t0
	ids = lambda T: [inst.ids[i] for i in T]
	r = {
		"N": inst.N, "C": inst.C, "tiempo_segundos": seg,
		"voraz_razon": {"seleccion": ids(Sv), "f": fv, "costo": sum(inst.c[i] for i in Sv), "traza": pasos},
		"mejor_individual": {"seleccion": ids(Si), "f": fi, "f_por_nodo": valores},
		"resultado": {"seleccion": ids(S), "f": max(fv, fi), "origen": origen,
		              "costo": sum(inst.c[i] for i in S)},
		"cota_garantizada": COTA,
	}
	if verificar_exacto:
		ex = exacto(inst)
		if ex:
			r["exacto"] = {"seleccion": ids(ex[0]), "f": ex[1],
			               "razon_sobre_optimo": r["resultado"]["f"] / ex[1] if ex[1] else 1.0}
	v = {
		f"sum c_i <= C ({r['resultado']['costo']} <= {inst.C})": r["resultado"]["costo"] <= inst.C,
		"nodos distintos y válidos": len(set(S)) == len(S) and all(0 <= i < inst.N for i in S),
		"resultado = max(voraz por razón, mejor individual)": r["resultado"]["f"] == max(fv, fi),
	}
	if "exacto" in r:
		v[f"f(S) >= (1/2)(1-1/e) f(S*) ({r['exacto']['razon_sobre_optimo']:.4f} >= {COTA:.4f})"] = (
			r["exacto"]["razon_sobre_optimo"] >= COTA)
	r["verificacion"] = v
	return r


def texto(nombre, r):
	L = [f"=== Caso: {nombre} | variante 1 | N={r['N']} | C={r['C']} | tiempo: {r['tiempo_segundos']:.6f} s ===",
	     "\n-- Voraz por razón ganancia/costo --"]
	for p in r["voraz_razon"]["traza"]:
		L.append(f"  paso {p['paso']}: +{p['elegido']}  ganancia={p['ganancia_marginal']:.4f} "
		         f"costo={p['costo']} razón={p['razon']:.4f} costo acumulado={p['costo_acumulado']}")
		if p.get("descartados_despues"):
			L.append(f"    ya no caben: {', '.join(p['descartados_despues'])}")
	v = r["voraz_razon"]
	L.append(f"Selección: {', '.join(v['seleccion']) or '(vacía)'}   f={v['f']:.4f}   costo={v['costo']}")
	L.append("\n-- Mejor nodo individual --")
	L.append("  " + " ".join(f"{k}:{x:.4f}" for k, x in r["mejor_individual"]["f_por_nodo"].items()))
	L.append(f"Mejor: {', '.join(r['mejor_individual']['seleccion']) or '(ninguno cabe)'}   "
	         f"f={r['mejor_individual']['f']:.4f}")
	res = r["resultado"]
	L.append(f"\nResultado ({res['origen']}): {', '.join(res['seleccion']) or '(vacía)'}   f={res['f']:.4f}   costo={res['costo']}")
	if "exacto" in r:
		e = r["exacto"]
		L.append(f"Óptimo exacto: {', '.join(e['seleccion']) or '(vacío)'}   f*={e['f']:.4f}   razón={e['razon_sobre_optimo']:.4f}")
	L.append("\n-- Verificación --")
	for k, ok in r["verificacion"].items():
		L.append(f"  [{'OK' if ok else 'FALLA'}] {k}")
	return "\n".join(L) + "\n"


def main():
	ap = argparse.ArgumentParser(description="Variante 1 G2 · Red: selección con costos de participación")
	ap.add_argument("entrada", nargs="+", help="archivo(s) JSON de casos (formato de N15.json)")
	ap.add_argument("-o", "--salida", default=DATA,
	                help="carpeta de salida; se crean results/ y trace/ dentro (por defecto data/)")
	ap.add_argument("--sin-exacto", action="store_true", help="omite la enumeración exhaustiva")
	a = ap.parse_args()
	for sub in ("results", "trace"):
		os.makedirs(os.path.join(a.salida, sub), exist_ok=True)
	for ruta in a.entrada:
		with open(ruta, encoding="utf-8") as fh:
			inst = red.Instancia(json.load(fh))
		if any(c <= 0 for c in inst.c):
			ap.error(f"{ruta}: costo_participacion debe ser > 0 en todos los nodos (la razón divide por c_i)")
		# sufijo para no sobrescribir los resultados de red.py del mismo caso
		nombre = os.path.splitext(os.path.basename(ruta))[0] + "_v1"
		r = resolver(inst, verificar_exacto=not a.sin_exacto)
		with open(os.path.join(a.salida, "results", f"{nombre}.json"), "w", encoding="utf-8") as fh:
			json.dump({"caso": nombre, **r}, fh, indent=2, ensure_ascii=False)
		txt = texto(nombre, r)
		tstamp = datetime.now(timezone.utc).strftime("%Y-%m-%d-%H-%M-%S")
		with open(os.path.join(a.salida, "trace", f"{nombre}_{tstamp}.txt"), "w", encoding="utf-8") as fh:
			fh.write(txt)
		print(txt)


if __name__ == "__main__":
	main()
