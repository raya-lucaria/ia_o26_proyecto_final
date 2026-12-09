"""Pruebas de gd_cubo. Correr con: python3 -m unittest -v"""
import unittest

from gd_cubo import (Simulador, nivel_basico, nivel_orbes, pulsaciones, ventana_salto)


class PruebasCubo(unittest.TestCase):
    def test_basico_tiene_solucion_y_sobrevive_al_reproducirla(self):
        sim = Simulador(nivel_basico(), usar_pads=False, usar_orbes=False)
        inputs = sim.resolver()
        self.assertIsNotNone(inputs)
        self.assertEqual(pulsaciones(inputs), [43, 91, 128])
        self.assertIsNone(sim.reproducir(inputs))

    def test_sin_inputs_el_cubo_muere_en_el_primer_pico(self):
        sim = Simulador(nivel_basico())
        self.assertIsNotNone(sim.reproducir([0] * sim.T))

    def test_orbes_nivel_necesita_pad_y_orbe(self):
        n = nivel_orbes()
        self.assertIsNone(Simulador(n, usar_pads=False, usar_orbes=False).resolver())
        self.assertIsNone(Simulador(n, usar_pads=True, usar_orbes=False).resolver())
        inputs = Simulador(n).resolver()
        self.assertEqual(pulsaciones(inputs), [43, 91, 178, 192])

    def test_ventana_de_salto_es_mas_ancha_a_doble_velocidad(self):
        self.assertEqual(len(ventana_salto(300, 6)), 8)
        self.assertEqual(len(ventana_salto(300, 12)), 12)


if __name__ == "__main__":
    unittest.main()
