"""Variante 3 (G2 · Red): reparto del presupuesto entre nodos unidos por un grafo.

Cada nodo i tiene una utilidad propia u_i, creciente y cóncava, dada como tabla
(utilidad[x] para x = 0, 1, ...) o como a_i·ln(1+x), igual que en red.py. El
presupuesto que recibe un vecino j mueve la utilidad de i según el modelo:

	aditivo:     U_i(x) = u_i(x_i) + gamma · sum_{j in N(i)} w_ij · x_j
	competencia: U_i(x) = u_i(max(0, x_i - gamma · sum_{j in N(i)} w_ij · x_j))

y se maximiza U(x) = sum_i U_i(x) con sum_i x_i <= B, x_i enteros >= 0.

Algoritmos:
	voraz       entrega cada unidad al nodo de mayor ganancia marginal de U
	            (el de la Parte 1); se detiene si ninguna ganancia es positiva.
	concentrar  da las B unidades a un solo nodo y se queda con el mejor.
	heurística  parte del mejor entre voraz y concentrar y aplica búsqueda local
	            (mover, agregar o quitar una unidad) durante a lo sumo B iteraciones.
	exacto      enumera todos los repartos (solo instancias pequeñas, para verificar).

En el modelo aditivo U es separable y cóncava, así que el voraz es óptimo.
En el de competencia no lo es: el caso de control de la guía lo muestra.
Solo biblioteca estándar.
"""
import argparse
import json
import math
import os
import time
import copy
from datetime import datetime, timezone

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
EPS = 1e-12


class InstanciaGrafo:
	def __init__(self, datos, modelo=None, gamma=None):
		p = datos["parametros"]
		self.B = p["presupuesto_ruido_por_ronda_B"]
		self.gamma = gamma if gamma is not None else p.get("gamma", 1.0)
		self.modelo = modelo or p.get("modelo_interaccion", "competencia")
		if self.modelo not in ("aditivo", "competencia"):
			raise ValueError(f"modelo desconocido: {self.modelo}")
		if self.B < 0:
			raise ValueError("presupuesto_ruido_por_ronda_B debe ser >= 0")
		self.ids = [n["id"] for n in datos["nodos"]]
		self.N = len(self.ids)
		if self.N == 0:
			raise ValueError("la lista de nodos está vacía")
		idx = {s: i for i, s in enumerate(self.ids)}
		self.tabla = [n.get("utilidad") for n in datos["nodos"]]
		self.a = [n.get("coeficiente_utilidad") for n in datos["nodos"]]
		for i in range(self.N):
			if self.tabla[i] is None and self.a[i] is None:
				raise ValueError(f"{self.ids[i]}: falta utilidad o coeficiente_utilidad")
			if self.tabla[i] is not None and len(self.tabla[i]) == 0:
				raise ValueError(f"{self.ids[i]}: la tabla de utilidad está vacía (debe traer al menos utilidad[0])")
		self.wmap = [{} for _ in range(self.N)]  # wmap[i][j] = w_ij (simétrico)
		for e in datos["grafo"]:
			i, j = idx[e["u"]], idx[e["v"]]
			self.wmap[i][j] = self.wmap[j][i] = e["peso_influencia"]
		self.vec = [list(m.items()) for m in self.wmap]  # vec[i] = [(j, w_ij), ...]
		self.aristas = sum(len(m) for m in self.wmap) // 2

	def u(self, i, y):
		"""Utilidad propia en y >= 0 (real). Las tablas se interpolan linealmente y
		se mantienen constantes después de su último valor."""
		t = self.tabla[i]
		if t is None:
			return self.a[i] * math.log1p(y)
		if y >= len(t) - 1:
			return t[-1]
		k = int(y)
		return t[k] + (y - k) * (t[k + 1] - t[k])

	def carga(self, x):
		"""s_i = sum_{j in N(i)} w_ij · x_j para todo i. Costo O(N + |E|)."""
		return [sum(w * x[j] for j, w in self.vec[i]) for i in range(self.N)]

	def U_nodo(self, i, xi, si):
		"""Utilidad del nodo i con x_i = xi y carga de vecinos si. Costo O(1)."""
		if self.modelo == "aditivo":
			return self.u(i, xi) + self.gamma * si
		return self.u(i, max(0.0, xi - self.gamma * si))

	def U(self, x):
		s = self.carga(x)
		return sum(self.U_nodo(i, x[i], s[i]) for i in range(self.N))

	def delta(self, x, s, cambios):
		"""U(x + cambios) - U(x), evaluando solo los nodos afectados.
		cambios: {nodo: unidades}. s es la carga de x. Costo O(suma de los
		grados de los nodos cambiados)."""
		afectados = set(cambios)
		for i in cambios:
			afectados.update(self.wmap[i])
		d = 0.0
		for l in afectados:
			sl = s[l] + sum(self.wmap[i].get(l, 0.0) * c for i, c in cambios.items())
			d += self.U_nodo(l, x[l] + cambios.get(l, 0), sl) - self.U_nodo(l, x[l], s[l])
		return d

	def aplicar(self, x, s, cambios):
		"""Aplica cambios a x y actualiza s en O(suma de grados)."""
		for i, c in cambios.items():
			x[i] += c
			for j, w in self.vec[i]:
				s[j] += w * c

	def tablas_validas(self):
		"""Comprueba que cada tabla sea creciente y cóncava (lo exige el modelo)."""
		for t in self.tabla:
			if t is None:
				continue
			d = [t[k + 1] - t[k] for k in range(len(t) - 1)]
			if any(v < 0 for v in d) or any(d[k + 1] > d[k] + EPS for k in range(len(d) - 1)):
				return False
		return True


def voraz(inst, traza=True):
	"""Unidad a unidad, al nodo de mayor ganancia marginal (desempate: menor
	índice). Costo O(B·(N + |E|))."""
	x, s = [0] * inst.N, [0.0] * inst.N
	pasos, acumulada = [], 0.0
	for unidad in range(1, inst.B + 1):
		ganancias = [inst.delta(x, s, {j: 1}) for j in range(inst.N)]
		j = max(range(inst.N), key=lambda i: (ganancias[i], -i))
		if ganancias[j] <= EPS:
			break
		inst.aplicar(x, s, {j: 1})
		acumulada += ganancias[j]
		if traza:
			pasos.append({
				"unidad": unidad, "elegido": inst.ids[j], "ganancia_marginal": ganancias[j],
				"utilidad_acumulada": acumulada,
				"candidatos": {inst.ids[i]: round(g, 6) for i, g in enumerate(ganancias)}})
	return x, pasos


def concentrar(inst):
	"""Las B unidades a un solo nodo; devuelve el mejor. Costo O(N + |E|)."""
	cero, s0 = [0] * inst.N, [0.0] * inst.N
	base = inst.U(cero)
	valores = [base + inst.delta(cero, s0, {i: inst.B}) for i in range(inst.N)]
	i = max(range(inst.N), key=lambda l: (valores[l], -l))
	x = [0] * inst.N
	x[i] = inst.B
	return x, {inst.ids[l]: valores[l] for l in range(inst.N)}


def busqueda_local(inst, x, max_iter=None):
	"""Mejor movimiento entre: mover una unidad de i a j, agregar una unidad
	(si sobra presupuesto) o quitar una. Para cuando ninguno mejora o tras
	max_iter iteraciones (por defecto B). Cada iteración cuesta
	O(B·N·Δ), con Δ el grado máximo."""
	x = list(x)
	s = inst.carga(x)
	max_iter = inst.B if max_iter is None else max_iter
	movimientos = [[], []]
	dos_inst = [inst, copy.deepcopy(inst)]
	for it in range(1, max_iter + 1):
		mejor, mov = EPS, None
		dos_mejores = []
		soporte = [i for i in range(inst.N) if x[i] > 0]
		libre = sum(x) < inst.B
		for j in range(inst.N):
			""" if libre:
				d = inst.delta(x, s, {j: 1})
				if d > mejor:
					mejor, mov = d, {j: 1} """
			# Se prueba pasar  una unidad de un nodo  a un vecino. Si la utilidad total sube, se acepta
			for i in soporte:
				if i != j:
					d = inst.delta(x, s, {i: -1, j: 1})
					if d > mejor:
						mejor, mov = d, {i: -1, j: 1}
						dos_mejores.append((mejor, mov))
						if len(dos_mejores) > 2:
							dos_mejores.pop(0)
		""" for i in soporte:
			d = inst.delta(x, s, {i: -1})
			if d > mejor:
				mejor, mov = d, {i: -1} """
		if mov is None:
			break
		movimientos[0].append({
			"iteracion": it,
			"movimiento": {inst.ids[i]: d for i, d in dos_mejores[0][1].items()},
			"ganancia": dos_mejores[0][0]})
		movimientos[1].append({
			"iteracion": it,
			"movimiento": {inst.ids[i]: d for i, d in dos_mejores[1][1].items()},
			"ganancia": dos_mejores[1][0]})
	return x, movimientos[0], movimientos[1]


def heuristica(inst):
	"""Búsqueda local desde el mejor entre voraz y concentrar."""
	xv, _ = voraz(inst, traza=False)
	xc, _ = concentrar(inst)
	inicio, origen = (xc, "concentrar") if inst.U(xc) > inst.U(xv) + EPS else (xv, "voraz")
	x, movs0, movs1 = busqueda_local(inst, inicio)
	return x, origen, movs0, movs1


def exacto(inst, limite=2_000_000):
	"""Enumera todos los x con sum x_i <= B: C(B+N, N) repartos. None si son más
	de `limite`."""
	if math.comb(inst.B + inst.N, inst.N) > limite:
		return None
	mejor, mejor_x = -math.inf, None
	x = [0] * inst.N

	def rec(i, resto):
		nonlocal mejor, mejor_x
		if i == inst.N:
			v = inst.U(x)
			if v > mejor + EPS:
				mejor, mejor_x = v, list(x)
			return
		for c in range(resto + 1):
			x[i] = c
			rec(i + 1, resto - c)
		x[i] = 0

	rec(0, inst.B)
	return mejor_x, mejor


def resolver(inst, verificar_exacto=True):
	nombres = lambda x: {inst.ids[i]: v for i, v in enumerate(x) if v}
	t0 = time.perf_counter()
	xv, pasos = voraz(inst)
	t_voraz = time.perf_counter() - t0
	xc, valores_c = concentrar(inst)
	t1 = time.perf_counter()
	xh, origen, movs0, movs1 = heuristica(inst)
	t_heur = time.perf_counter() - t1
	r = {
		"modelo": inst.modelo, "gamma": inst.gamma, "B": inst.B,
		"N": inst.N, "aristas": inst.aristas,
		"voraz": {"reparto": nombres(xv), "utilidad": inst.U(xv), "tiempo_segundos": t_voraz,
		          "traza": pasos},
		"concentrar": {"reparto": nombres(xc), "utilidad": inst.U(xc),
		               "utilidad_por_nodo": valores_c},
		"heuristica": {"reparto": nombres(xh), "utilidad": inst.U(xh), "inicio": origen,
		               "tiempo_segundos": t_heur, "busqueda_local": movs},
	}
	if verificar_exacto:
		ex = exacto(inst)
		if ex:
			r["exacto"] = {"reparto": nombres(ex[0]), "utilidad": ex[1]}
	v = {
		"utilidades propias crecientes y cóncavas": inst.tablas_validas(),
		f"voraz: sum x_i <= B ({sum(xv)} <= {inst.B})": sum(xv) <= inst.B,
		f"heurística: sum x_i <= B ({sum(xh)} <= {inst.B})": sum(xh) <= inst.B,
		"x_i enteros >= 0": all(isinstance(c, int) and c >= 0 for c in xv + xh),
		"heurística >= voraz": r["heuristica"]["utilidad"] >= r["voraz"]["utilidad"] - EPS,
	}
	if "exacto" in r:
		opt = r["exacto"]["utilidad"]
		if inst.modelo == "aditivo":
			v["aditivo: voraz = óptimo"] = abs(r["voraz"]["utilidad"] - opt) <= 1e-9
		else:
			v["competencia: heurística = óptimo"] = abs(r["heuristica"]["utilidad"] - opt) <= 1e-9
	r["verificacion"] = v
	return r


def texto(nombre, r):
	f = lambda d: ", ".join(f"{k}={v}" for k, v in d.items()) or "(nada)"
	L = [f"=== Caso: {nombre} | modelo: {r['modelo']} | gamma={r['gamma']} | B={r['B']} "
	     f"| N={r['N']} | aristas={r['aristas']} ===",
	     f"\n-- Voraz (tiempo {r['voraz']['tiempo_segundos']:.6f} s) --"]
	for p in r["voraz"]["traza"]:
		cand = " ".join(f"{k}:{v:+.4f}" for k, v in p["candidatos"].items())
		L.append(f"  unidad {p['unidad']}: +{p['elegido']} ganancia={p['ganancia_marginal']:.4f} "
		         f"acumulada={p['utilidad_acumulada']:.4f}   [{cand}]")
	L.append(f"Reparto voraz: {f(r['voraz']['reparto'])}   U={r['voraz']['utilidad']:.4f}")
	L.append("\n-- Concentrar todo en un nodo --")
	L.append("  " + " ".join(f"{k}:{v:.4f}" for k, v in r["concentrar"]["utilidad_por_nodo"].items()))
	L.append(f"Mejor: {f(r['concentrar']['reparto'])}   U={r['concentrar']['utilidad']:.4f}")
	h = r["heuristica"]
	L.append(f"\n-- Heurística (inicio: {h['inicio']}, tiempo {h['tiempo_segundos']:.6f} s) --")
	for m in h["busqueda_local"]:
		L.append(f"  iteración {m['iteracion']}: {f(m['movimiento'])} ganancia={m['ganancia']:.4f}")
	if not h["busqueda_local"]:
		L.append("  la búsqueda local no encontró mejoras")
	L.append(f"Reparto heurística: {f(h['reparto'])}   U={h['utilidad']:.4f}")
	if "exacto" in r:
		L.append(f"\nÓptimo exacto: {f(r['exacto']['reparto'])}   U={r['exacto']['utilidad']:.4f}")
	L.append("\n-- Verificación --")
	for k, ok in r["verificacion"].items():
		L.append(f"  [{'OK' if ok else 'FALLA'}] {k}")
	return "\n".join(L) + "\n"


def main():
	ap = argparse.ArgumentParser(description="Variante 3 G2 · Red: reparto con interacciones de red")
	ap.add_argument("entrada", nargs="+", help="archivo(s) JSON de casos")
	ap.add_argument("--modelo", choices=["aditivo", "competencia"], help="sobrescribe el del JSON")
	ap.add_argument("--gamma", type=float, help="sobrescribe el del JSON")
	ap.add_argument("-o", "--salida", default=DATA,
	                help="carpeta de salida; se crean results/ y trace/ dentro (por defecto data/)")
	ap.add_argument("--sin-exacto", action="store_true", help="omite la enumeración exhaustiva")
	a = ap.parse_args()
	for sub in ("results", "trace"):
		os.makedirs(os.path.join(a.salida, sub), exist_ok=True)
	for ruta in a.entrada:
		with open(ruta, encoding="utf-8") as fh:
			inst = InstanciaGrafo(json.load(fh), a.modelo, a.gamma)
		# sufijo para no sobrescribir los resultados de red.py del mismo caso
		nombre = os.path.splitext(os.path.basename(ruta))[0]
		if a.modelo:
			nombre += f"_{a.modelo}"
		nombre += "_v3"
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
