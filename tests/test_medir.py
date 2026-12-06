import csv, os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import medir


class Medir(unittest.TestCase):
    def test_todas_las_piezas_escriben_csv_y_svg(self):
        with tempfile.TemporaryDirectory() as tmp:
            for pieza in medir.PIEZAS:
                r = medir.medir_pieza(pieza, [8, 12], 1, 1, tmp)
                self.assertGreater(r["c"], 0)
                with open(os.path.join(tmp, f"{pieza}.csv"), encoding="utf-8") as fh:
                    self.assertEqual([int(f["N"]) for f in csv.DictReader(fh)], [8, 12])
                self.assertTrue(os.path.exists(os.path.join(tmp, f"{pieza}.svg")))


if __name__ == "__main__":
    unittest.main()
