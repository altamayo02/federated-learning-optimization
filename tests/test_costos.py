import json, os, random, sys, unittest
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(RAIZ, "src"))
import costos, generador, red


class Control(unittest.TestCase):
    def test_mejor_individual_corrige_al_voraz_por_razon(self):
        with open(os.path.join(RAIZ, "data", "control", "v1_razon_vs_individual.json"), encoding="utf-8") as fh:
            r = costos.resolver(red.Instancia(json.load(fh)))
        self.assertEqual(r["voraz_razon"]["seleccion"], ["A"])
        self.assertAlmostEqual(r["voraz_razon"]["f"], 2)
        self.assertEqual(r["resultado"]["seleccion"], ["B"])
        self.assertAlmostEqual(r["resultado"]["f"], r["exacto"]["f"])
        self.assertTrue(all(r["verificacion"].values()))


class Aleatorias(unittest.TestCase):
    def test_factible_y_cota_en_instancias_pequenas(self):
        for s in range(40):
            rng = random.Random(s)
            d = generador.generar(rng.randint(4, 12), s, densidad=rng.choice([0.2, 0.6, 1.0]))
            d["parametros"]["presupuesto_costos_participacion_por_ronda"] = rng.randint(2, 20)
            r = costos.resolver(red.Instancia(d))
            self.assertTrue(all(r["verificacion"].values()), (s, r["verificacion"]))
            self.assertGreaterEqual(r["resultado"]["f"], costos.COTA * r["exacto"]["f"] - 1e-9)

    def test_descartar_temprano_equivale_a_kmn(self):
        """KMN recorre todos los nodos por razón y salta los que no caben."""
        for s in range(40):
            inst = red.Instancia(generador.generar(10, s))
            inst.C = random.Random(s).randint(3, 25)
            miss, S, costo, resto = [1.0] * inst.N, [], 0, list(range(inst.N))
            while resto:
                g = {i: red._marginal(inst, miss, i) for i in resto}
                i = max(resto, key=lambda l: (g[l] / inst.c[l], -l))
                resto.remove(i)
                if costo + inst.c[i] <= inst.C:
                    S.append(i)
                    costo += inst.c[i]
                    miss = [miss[j] * (1 - inst.w[i][j]) for j in range(inst.N)]
            self.assertEqual(costos.voraz_razon(inst, traza=False)[0], S, f"semilla {s}")


if __name__ == "__main__":
    unittest.main()
