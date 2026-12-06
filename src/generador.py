"""Generador de instancias sintéticas para el Proyecto Red (G2).

Produce archivos JSON con el mismo formato que data/N15.json, así que los lee
red.py sin cambios. Los rangos imitan el caso de la docente:
	a_i en [7,5; 12,5] (un decimal), P_i = 6·T, c_i entero en [2, 7],
	w_ij en {0,20; 0,25; ...; 0,80}, k = max(1, N // 3), B = 2N, C = round(4,8·k).
Cada arista {i, j} existe con probabilidad `densidad` (1,0 = grafo completo).
Con la misma semilla y los mismos argumentos el archivo es idéntico.
Opcionalmente agrega gamma y modelo_interaccion para la variante 3 (grafo.py).
Solo biblioteca estándar.
"""
import argparse
import json
import os
import random

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
PESOS = [round(0.20 + 0.05 * s, 2) for s in range(13)]


def generar(N, semilla, densidad=1.0, T=3, gamma=None, modelo=None):
	rng = random.Random(semilla)
	k = max(1, N // 3)
	ids = [f"N{i + 1:0{max(2, len(str(N)))}d}" for i in range(N)]
	nodos = [{
		"id": ids[i],
		"coeficiente_utilidad": round(rng.uniform(7.5, 12.5), 1),
		"presupuesto_total_nodo": 6 * T,
		"costo_participacion": rng.randint(2, 7),
	} for i in range(N)]
	grafo = []
	for i in range(N):
		for j in range(i + 1, N):
			# se sortea siempre, así la densidad no cambia los demás valores aleatorios
			existe = rng.random() < densidad
			w = rng.choice(PESOS)
			if existe:
				grafo.append({"u": ids[i], "v": ids[j], "peso_influencia": w})
	parametros = {
		"numero_nodos": N,
		"numero_rondas": T,
		"cupo_participantes_por_ronda_k": k,
		"presupuesto_ruido_por_ronda_B": 2 * N,
		"presupuesto_costos_participacion_por_ronda": round(4.8 * k),
	}
	if gamma is not None:
		parametros["gamma"] = gamma
	if modelo is not None:
		parametros["modelo_interaccion"] = modelo
	return {
		"generador": {"semilla": semilla, "densidad": densidad},
		"parametros": parametros,
		"grafo": grafo,
		"nodos": nodos,
	}


def main():
	ap = argparse.ArgumentParser(description="Generador de instancias sintéticas G2 · Red")
	ap.add_argument("--n", type=int, nargs="+", required=True, help="tamaños N a generar")
	ap.add_argument("--semilla", type=int, default=2026)
	ap.add_argument("--densidad", type=float, default=1.0, help="probabilidad de cada arista")
	ap.add_argument("--rondas", type=int, default=3)
	ap.add_argument("--gamma", type=float, help="intensidad de la interacción (variante 3)")
	ap.add_argument("--modelo", choices=["aditivo", "competencia"], help="modelo de interacción (variante 3)")
	ap.add_argument("-o", "--salida", default=os.path.join(DATA, "sinteticas"))
	a = ap.parse_args()
	os.makedirs(a.salida, exist_ok=True)
	for N in a.n:
		datos = generar(N, a.semilla, a.densidad, a.rondas, a.gamma, a.modelo)
		sufijo = f"_{a.modelo}" if a.modelo else ""
		ruta = os.path.join(a.salida, f"G_N{N}_s{a.semilla}{sufijo}.json")
		with open(ruta, "w", encoding="utf-8") as fh:
			json.dump(datos, fh, indent=1, ensure_ascii=False)
		print(f"{ruta}: N={N}, aristas={len(datos['grafo'])}")


if __name__ == "__main__":
	main()
