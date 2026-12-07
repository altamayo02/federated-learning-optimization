import os, random, subprocess, sys, tempfile, unittest
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(RAIZ, "src"))
import fallas, generador, red
import json


def n15():
    with open(os.path.join(RAIZ, "data", "N15.json"), encoding="utf-8") as fh:
        return red.Instancia(json.load(fh))


class Plan(unittest.TestCase):
    def test_valores(self):
        self.assertEqual(fallas.plan("uniforme", 90, 3), [30, 30, 30])
        self.assertEqual(fallas.plan("concentrada", 90, 3), [45, 30, 15])
        self.assertEqual(fallas.plan("uniforme", 10, 3), [3, 3, 4])
        self.assertEqual(fallas.plan("concentrada", 10, 3), [5, 3, 2])

    def test_suma_B(self):
        for B in range(0, 60):
            for T in range(1, 7):
                for p in fallas.POLITICAS:
                    self.assertEqual(sum(fallas.plan(p, B, T)), B)


class Trayectoria(unittest.TestCase):
    def test_absorbente_y_reproducible(self):
        a = fallas.trayectoria(30, 5, 0.3, random.Random(1))
        self.assertEqual(a, fallas.trayectoria(30, 5, 0.3, random.Random(1)))
        self.assertEqual(a[0], list(range(30)))
        for t in range(1, 5):
            self.assertTrue(set(a[t]) <= set(a[t - 1]))

    def test_extremos(self):
        self.assertEqual(fallas.trayectoria(8, 3, 0.0, random.Random(2)), [list(range(8))] * 3)
        self.assertEqual(fallas.trayectoria(8, 3, 1.0, random.Random(2))[1:], [[], []])


class Simulacion(unittest.TestCase):
    def test_q0_uniforme_coincide_con_la_solucion_base(self):
        inst = n15()
        act = fallas.trayectoria(inst.N, inst.T, 0.0, random.Random(0))
        u, _, resto = fallas.simular(inst, inst.T * inst.B, "uniforme", act)
        self.assertAlmostEqual(u, red.resolver(inst, verificar_exacto=False)[1], places=9)
        self.assertEqual(resto, 0)

    def test_q1_solo_se_gasta_la_primera_ronda(self):
        inst = n15()
        act = fallas.trayectoria(inst.N, inst.T, 1.0, random.Random(0))
        for p in fallas.POLITICAS:
            _, _, resto = fallas.simular(inst, 90, p, act)
            self.assertEqual(resto, 90 - fallas.plan(p, 90, inst.T)[0])

    def test_arrastre_con_topes_y_verificaciones(self):
        d = generador.generar(9, 4)
        for n in d["nodos"]:
            n["presupuesto_total_nodo"] = 3
        inst = red.Instancia(d)
        for s in range(20):
            act = fallas.trayectoria(inst.N, inst.T, 0.3, random.Random(s))
            for p in fallas.POLITICAS:
                _, rondas, _ = fallas.simular(inst, 3 * inst.B, p, act)
                for r in rondas:
                    self.assertTrue(all(r["verificacion"].values()), r["verificacion"])
                    self.assertEqual(r["disponible"] - r["gastado"], r["pasa_a_siguiente"])
                self.assertTrue(any(r["pasa_a_siguiente"] > 0 for r in rondas))


class Entradas(unittest.TestCase):
    def correr(self, d, *extra):
        with tempfile.TemporaryDirectory() as tmp:
            ruta = os.path.join(tmp, "caso.json")
            with open(ruta, "w", encoding="utf-8") as fh:
                json.dump(d, fh)
            return subprocess.run([sys.executable, os.path.join(RAIZ, "src", "fallas.py"), ruta,
                                   "--repeticiones", "2", "-o", tmp] + list(extra),
                                  capture_output=True, text=True)

    def test_errores_claros(self):
        d = generador.generar(4, 1)
        casos = [(dict(d, parametros=dict(d["parametros"], numero_rondas=0)), [], "numero_rondas"),
                 (d, ["--q", "1.5"], "[0, 1]"),
                 (d, ["--repeticiones", "0"], "--repeticiones"),
                 (d, ["--presupuesto-total", "-1"], "--presupuesto-total")]
        for datos, extra, texto in casos:
            p = self.correr(datos, *extra)
            self.assertEqual(p.returncode, 2, p.stderr)
            self.assertIn(texto, p.stderr)

    def test_B0_y_N1(self):
        d = generador.generar(1, 1)
        p = self.correr(d, "--presupuesto-total", "0", "--q", "0", "1")
        self.assertEqual(p.returncode, 0, p.stderr)


if __name__ == "__main__":
    unittest.main()
