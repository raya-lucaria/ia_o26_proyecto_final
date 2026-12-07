"""Pruebas del entrenamiento de Jaguar (training/dojo). Necesitan numpy, torch y onnx; sin ellos se omiten."""

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "training/dojo"))

try:
    import numpy as np
    import torch
    import entrenar
    import exportar
    import red
except ImportError as falta:
    raise unittest.SkipTest(f"Falta {falta.name}") from falta


class Ventaja(unittest.TestCase):
    def datos(self, premio, fin):
        pasos = len(premio)
        return dict(pasos=pasos, asientos=1, paso=np.arange(pasos + 1), asiento=np.zeros(pasos + 1, int),
                    premio=np.array(premio, np.float32)[:, None], fin=np.array(fin, np.float32)[:, None])

    def test_con_lambda_1_es_el_retorno_menos_lo_esperado(self):
        # Gana (+1) en la tercera decisión: el retorno de cada una es γ elevado a las que faltan.
        valores = np.array([.2, .3, .4, .9], np.float32)
        _, ventaja, retorno = entrenar.ventajas(self.datos([0, 0, 1], [0, 0, 1]), valores, .9, 1)
        np.testing.assert_allclose(retorno, [.81, .9, 1], atol=1e-6)
        np.testing.assert_allclose(ventaja, retorno - valores[:3], atol=1e-6)

    def test_una_ronda_terminada_no_cobra_de_la_siguiente(self):
        valores = np.array([0, 0, 5, 5], np.float32)
        _, ventaja, _ = entrenar.ventajas(self.datos([0, -1, 0], [0, 1, 0]), valores, .9, 1)
        self.assertAlmostEqual(ventaja[1], -1, places=5)
        self.assertAlmostEqual(ventaja[0], -.9, places=5)


class Politica(unittest.TestCase):
    def test_la_inercia_empuja_hacia_lo_que_ya_hacia(self):
        obs = torch.zeros(1, entrenar.ENTRADAS)
        obs[0, red.ULTIMO_RUMBO], obs[0, red.ULTIMO_RUMBO + 1] = 1, 0      # iba a la derecha: rumbo 3
        obs[0, red.SOSTENIDOS + 1] = 1                                     # y sostenía con la mano izquierda
        salida = red.con_inercia(torch.zeros(1, red.SALIDAS), obs)[0]
        self.assertEqual(int(salida[:red.RUMBOS].argmax()), 3)
        self.assertGreater(salida[red.RUMBOS + 1], 0)
        self.assertLess(salida[red.RUMBOS + 2], 0)

    def test_las_probabilidades_de_todas_las_acciones_suman_uno(self):
        salida = torch.randn(1, red.SALIDAS)
        total = 0
        for rumbo in range(red.RUMBOS):
            for mascara in range(1 << red.BOTONES):
                botones = torch.tensor([[float(mascara >> i & 1) for i in range(red.BOTONES)]])
                total += red.probabilidades(salida, torch.tensor([rumbo]), botones)[0].exp().item()
        self.assertAlmostEqual(total, 1, places=3)


class LoRA(unittest.TestCase):
    def setUp(self):
        torch.manual_seed(3)
        self.red = red.Red(12, red.SALIDAS, 24)
        self.red.desviacion.uniform_(.5, 2)
        self.x = torch.randn(40, 12)
        self.antes = self.red(self.x).detach().numpy()
        self.red.agregar_lora(4)

    def test_nace_igual_que_la_base_y_no_la_toca(self):
        np.testing.assert_allclose(self.red(self.x).detach().numpy(), self.antes)
        base = self.red.capas[0].weight.clone()
        optim = red.Adam(self.red.aprendibles(), 1e-2)
        for _ in range(5):
            optim.limpiar()
            self.red(self.x).pow(2).mean().backward()
            optim.paso()
        self.assertTrue(torch.equal(base, self.red.capas[0].weight))
        self.assertGreater(np.abs(self.red(self.x).detach().numpy() - self.antes).max(), .01)
        # La perilla en 0 regresa la red original; en 1 es la red adaptada.
        np.testing.assert_allclose(exportar.calcular(self.red.matrices(0), self.x.numpy()), self.antes, atol=1e-4)
        np.testing.assert_allclose(exportar.calcular(self.red.matrices(), self.x.numpy()), self.red(self.x).detach().numpy(), atol=1e-4)


    def test_fundir_mete_el_adaptador_en_los_pesos(self):
        import tempfile
        with torch.no_grad():
            for b in self.red.B:
                b.normal_(0, .1)
        with tempfile.TemporaryDirectory() as carpeta:
            origen, salida = Path(carpeta) / "lora.pt", Path(carpeta) / "base.pt"
            torch.save(dict(actor=self.red.state_dict(), critico={}, optim={}), origen)
            exportar.fundir(origen, salida, .5)
            punto = torch.load(salida)
            self.assertNotIn("A.0", punto["actor"])
            self.assertNotIn("optim", punto)
            sin = red.Red(12, red.SALIDAS, 24)
            sin.load_state_dict(punto["actor"])
            np.testing.assert_allclose(sin(self.x).detach().numpy(),
                                       exportar.calcular(self.red.matrices(.5), self.x.numpy()), atol=1e-4)


class Liga(unittest.TestCase):
    def test_el_enfasis_hace_que_un_rival_salga_cuatro_veces_mas(self):
        import tempfile
        import types
        with tempfile.TemporaryDirectory() as carpeta:
            liga = entrenar.Liga(Path(carpeta), types.SimpleNamespace(sin_fijos=True, liga=[], enfasis=["NN_V5_10M"]))
            liga.gana = {"NN_V5_10M": .9, "NN_V4_10M": .9}
            self.assertAlmostEqual(liga.peso({"id": "NN_V5_10M"}), 4 * liga.peso({"id": "NN_V4_10M"}))
            # A quien más le gana, menos sale; pero nunca desaparece.
            liga.gana["NN_V4_10M"] = 1
            self.assertGreater(liga.peso({"id": "NN_V4_10M"}), 0)


class Exportar(unittest.TestCase):
    def test_el_onnx_da_los_mismos_numeros(self):
        from onnx.reference import ReferenceEvaluator
        torch.manual_seed(5)
        modelo, x = red.Red(12, red.SALIDAS, 24), torch.randn(30, 12)
        onnx = exportar.construir(modelo.matrices())
        np.testing.assert_allclose(ReferenceEvaluator(onnx).run(None, {"sentidos": x.numpy()})[0],
                                   modelo(x).detach().numpy(), atol=1e-4)


if __name__ == "__main__":
    unittest.main()
