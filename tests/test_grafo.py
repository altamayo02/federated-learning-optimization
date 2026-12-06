import json, os, random, subprocess, sys, tempfile, unittest
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(RAIZ, "src"))
import generador, grafo, red


def cargar(nombre, **kw):
    with open(os.path.join(RAIZ, "data", "control", nombre), encoding="utf-8") as fh:
        return grafo.InstanciaGrafo(json.load(fh), **kw)


def pequena(semilla, modelo):
    """Instancia aleatoria pequeña (N=4, B=6) con tablas cóncavas o con a·ln(1+x)."""
    rng = random.Random(semilla)
    d = generador.generar(4, semilla, densidad=0.7, gamma=rng.choice([0.3, 1.0, 2.0]), modelo=modelo)
    d["parametros"]["presupuesto_ruido_por_ronda_B"] = 6
    for n in d["nodos"]:
        if rng.random() < 0.5:  # tabla cóncava: incrementos decrecientes
            inc = sorted((rng.randint(0, 9) for _ in range(6)), reverse=True)
            n["utilidad"] = [sum(inc[:k]) for k in range(7)]
    return grafo.InstanciaGrafo(d)


class ControlCompetencia(unittest.TestCase):
    def test_valores_de_la_guia(self):
        inst = cargar("v3_competencia.json")
        xv, _ = grafo.voraz(inst)
        self.assertEqual(xv, [2, 0])
        self.assertAlmostEqual(inst.U(xv), 7)
        xo, opt = grafo.exacto(inst)
        self.assertEqual(xo, [0, 2])
        self.assertAlmostEqual(opt, 9)
        xh, _, _ = grafo.heuristica(inst)
        self.assertAlmostEqual(inst.U(xh), 9)

    def test_control_aditivo(self):
        inst = cargar("v3_competencia.json", modelo="aditivo")
        xv, _ = grafo.voraz(inst)
        self.assertAlmostEqual(inst.U(xv), grafo.exacto(inst)[1])


class Aleatorias(unittest.TestCase):
    def test_aditivo_voraz_es_optimo(self):
        for s in range(40):
            inst = pequena(s, "aditivo")
            xv, _ = grafo.voraz(inst)
            self.assertAlmostEqual(inst.U(xv), grafo.exacto(inst)[1], places=9, msg=f"semilla {s}")

    def test_competencia_heuristica_factible_y_no_peor(self):
        for s in range(40):
            inst = pequena(s, "competencia")
            xv, _ = grafo.voraz(inst)
            xh, _, _ = grafo.heuristica(inst)
            self.assertLessEqual(sum(xh), inst.B)
            self.assertGreaterEqual(inst.U(xh), inst.U(xv) - 1e-9)
            self.assertLessEqual(inst.U(xh), grafo.exacto(inst)[1] + 1e-9)


class Generador(unittest.TestCase):
    def test_misma_semilla_mismo_archivo(self):
        self.assertEqual(generador.generar(30, 7), generador.generar(30, 7))
        self.assertNotEqual(generador.generar(30, 7), generador.generar(30, 8))

    def test_formato_compatible_con_red(self):
        d = generador.generar(12, 3, densidad=0.5)
        inst = red.Instancia(d)
        rondas, _, _ = red.resolver(inst)
        for r in rondas:
            self.assertTrue(all(r["verificacion"].values()), r["verificacion"])

    def test_cli_crea_carpetas(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([sys.executable, os.path.join(RAIZ, "src", "grafo.py"),
                            os.path.join(RAIZ, "data", "control", "v3_competencia.json"),
                            "-o", os.path.join(tmp, "nueva")], check=True, capture_output=True)
            self.assertTrue(os.path.exists(os.path.join(tmp, "nueva", "results", "v3_competencia.json")))


if __name__ == "__main__":
    unittest.main()
