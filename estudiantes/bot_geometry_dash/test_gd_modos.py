"""Pruebas de gd_modos y gd_niveles. Correr con: python3 -m unittest -v"""
import unittest

from gd_modos import (Nivel, SimuladorDual, SimuladorModos, SUELO, TECHO, _dy, pulsaciones,
                      simulador)
from gd_niveles import (TODOS, nivel_arana, nivel_bola, nivel_dual, nivel_dual_sin_dual,
                        nivel_dash, nivel_gravedad, nivel_horizontal,
                        nivel_horizontal_quieto, nivel_mini, nivel_mini_sin_portal, nivel_movil,
                        nivel_movil_estatico, nivel_nave, nivel_orbe_arana, nivel_onda, nivel_ovni,
                        nivel_portal_gravedad, nivel_rampa, nivel_rampa_sin_rampa, nivel_robot,
                        nivel_robot_como_cubo, nivel_sierra)


def altura_max(sim, inputs):
    return max(y for _, y, _, _ in sim.trayectoria(inputs))


class PruebasNiveles(unittest.TestCase):
    def test_todos_los_niveles_tienen_solucion_que_sobrevive(self):
        for nombre, fabrica in TODOS.items():
            with self.subTest(nivel=nombre):
                sim = simulador(fabrica())
                inputs = sim.resolver()
                self.assertIsNotNone(inputs, nombre)
                self.assertIsNone(sim.reproducir(inputs), nombre)

    def test_modo_desconocido_da_error_claro(self):
        with self.assertRaises(ValueError):
            SimuladorModos(Nivel(modos=[(0, "helicoptero")]))


class PruebasGravedad(unittest.TestCase):
    def test_muro_alto_exige_orbe_azul(self):
        self.assertIsNone(SimuladorModos(nivel_gravedad(), usar_orbes=False).resolver())

    def _orbe_en_el_aire(self, tipo):
        sim = SimuladorModos(Nivel(orbs=[(40, 15, tipo)], end_x=200))
        s = sim.estado_inicial
        for t in range(30):
            s = sim.paso(t, s, 1 if t in (0, 3) else 0)
            if s[5] == -1:
                return s, sim
        self.fail(f"el orbe {tipo} nunca invirtio la gravedad")

    def test_orbe_verde_invierte_gravedad_y_da_impulso(self):
        s, sim = self._orbe_en_el_aire("green")
        self.assertEqual(s[1], sim.f.orb_v["green"])

    def test_orbe_azul_invierte_sin_impulso(self):
        s, _ = self._orbe_en_el_aire("blue")
        self.assertEqual(s[1], 0)

    def test_gravedad_invertida_aterriza_en_el_techo(self):
        sim = SimuladorModos(Nivel(end_x=600))
        s = (200, 0, False, 0, 0, -1, 30, 0, 0)
        for t in range(40):
            s = sim.paso(t, s, 0)
        self.assertEqual((s[0], s[2]), (0, True))
        self.assertEqual(sim.a_y(s[0], s[5], s[6]), sim.H - sim.f.lado)

    def test_portal_de_gravedad_no_necesita_inputs(self):
        sim = SimuladorModos(nivel_portal_gravedad())
        self.assertIsNone(sim.reproducir([0] * sim.T))

    def test_sin_el_portal_el_pasillo_de_picos_mata(self):
        n = nivel_portal_gravedad()
        n.gravedad = []
        self.assertIsNone(SimuladorModos(n).resolver())


class PruebasNave(unittest.TestCase):
    def test_ni_soltar_ni_mantener_siempre_sirve(self):
        sim = SimuladorModos(nivel_nave())
        self.assertIsNotNone(sim.reproducir([0] * sim.T))
        self.assertIsNotNone(sim.reproducir([1] * sim.T))

    def test_nave_respeta_velocidad_maxima(self):
        sim = SimuladorModos(Nivel(modos=[(0, "nave")], end_x=600))
        s = sim.estado_inicial
        for t in range(40):
            s = sim.paso(t, s, 1)
            if s is None:
                break
            self.assertLessEqual(abs(s[1]), sim.f.nave_vmax)

    def test_la_nave_se_desliza_sobre_un_bloque(self):
        n = Nivel(modos=[(0, "nave")], blocks=[(300, 300, 60, SUELO)], end_x=700)
        sim = SimuladorModos(n)
        self.assertIsNone(sim.reproducir([1] * 38 + [0] * (sim.T - 38)))


class PruebasBolaYArana(unittest.TestCase):
    def test_bola_sin_inputs_o_con_input_constante_muere(self):
        sim = SimuladorModos(nivel_bola())
        self.assertIsNotNone(sim.reproducir([0] * sim.T))
        self.assertIsNotNone(sim.reproducir([1] * sim.T))

    def test_bola_invierte_solo_desde_una_superficie(self):
        sim = SimuladorModos(Nivel(modos=[(0, "bola")], end_x=600))
        s = sim.paso(0, sim.estado_inicial, 1)
        self.assertEqual((s[5], s[2]), (-1, False))          # invirtio y esta en el aire
        s = sim.paso(1, s, 0)
        s = sim.paso(2, s, 1)                                 # pulsacion nueva, pero en el aire
        self.assertEqual(s[5], -1)                            # no vuelve a invertir

    def test_araña_se_teletransporta_al_techo_en_un_frame(self):
        sim = SimuladorModos(Nivel(modos=[(0, "arana")], end_x=600))
        s = sim.paso(0, sim.estado_inicial, 1)
        self.assertEqual((s[5], s[2], s[0]), (-1, True, 0))
        self.assertEqual(sim.a_y(s[0], s[5], s[6]), sim.H - sim.f.lado)

    def test_araña_se_frena_bajo_un_bloque_del_techo(self):
        n = Nivel(modos=[(0, "arana")], blocks=[(0, 600, 100, TECHO)], end_x=600)
        sim = SimuladorModos(n)
        s = sim.paso(0, sim.estado_inicial, 1)
        self.assertEqual((s[5], s[2], s[0]), (-1, True, 100))
        self.assertEqual(sim.a_y(s[0], s[5], s[6]) + sim.f.lado, sim.H - 100)

    def test_araña_requiere_pulsacion_nueva(self):
        sim = SimuladorModos(Nivel(modos=[(0, "arana")], end_x=600))
        s = sim.paso(0, sim.estado_inicial, 1)
        s = sim.paso(1, s, 1)                                 # sigue mantenido: no se mueve
        self.assertEqual(s[5], -1)


class PruebasOvniOndaRobot(unittest.TestCase):
    def test_ovni_mantener_pulsado_solo_aletea_una_vez(self):
        sim = SimuladorModos(Nivel(modos=[(0, "ovni")], end_x=800))
        uno = altura_max(sim, [1] + [0] * (sim.T - 1))
        mantenido = altura_max(sim, [1] * sim.T)
        self.assertEqual(uno, mantenido)

    def test_ovni_varias_pulsaciones_suben_mas(self):
        sim = SimuladorModos(Nivel(modos=[(0, "ovni")], end_x=800))
        aleteos = [1, 0] * 6 + [0] * (sim.T - 12)
        self.assertGreater(altura_max(sim, aleteos), altura_max(sim, [1] + [0] * (sim.T - 1)))

    def test_onda_tiene_velocidad_vertical_constante(self):
        sim = SimuladorModos(Nivel(modos=[(0, "onda")], end_x=600))
        s = sim.estado_inicial
        for t in range(10):
            s = sim.paso(t, s, 1)
            self.assertEqual(s[1], sim.f.onda_v)
        s = sim.paso(10, s, 0)
        self.assertEqual(s[1], -sim.f.onda_v)

    def test_onda_tiene_caja_mas_chica_que_el_cubo(self):
        sim = SimuladorModos(Nivel(modos=[(0, "onda")], end_x=600))
        self.assertEqual(sim.estado_inicial[6], sim.f.onda_lado)
        self.assertLess(sim.f.onda_lado, sim.f.lado)

    def test_onda_sin_inputs_o_con_input_constante_muere(self):
        sim = SimuladorModos(nivel_onda())
        self.assertIsNotNone(sim.reproducir([0] * sim.T))
        self.assertIsNotNone(sim.reproducir([1] * sim.T))

    def test_robot_salta_mas_alto_si_mantiene_pulsado(self):
        sim = SimuladorModos(Nivel(modos=[(0, "robot")], end_x=800))
        corto = altura_max(sim, [1] + [0] * (sim.T - 1))
        largo = altura_max(sim, [1] * 7 + [0] * (sim.T - 7))
        self.assertGreater(largo, corto)

    def test_robot_pasa_un_bloque_que_el_cubo_no(self):
        self.assertIsNotNone(SimuladorModos(nivel_robot()).resolver())
        self.assertIsNone(SimuladorModos(nivel_robot_como_cubo()).resolver())


class PruebasPortales(unittest.TestCase):
    def test_mini_pasa_la_rendija_y_sin_portal_no(self):
        self.assertIsNotNone(SimuladorModos(nivel_mini()).resolver())
        self.assertIsNone(SimuladorModos(nivel_mini_sin_portal()).resolver())

    def test_mini_tiene_caja_y_salto_mas_chicos(self):
        sim = SimuladorModos(Nivel(tamanos=[(0, "mini")], end_x=600))
        normal = SimuladorModos(Nivel(end_x=600))
        self.assertEqual(sim.estado_inicial[6], sim.f.mini_lado)
        self.assertLess(altura_max(sim, [1] + [0] * (sim.T - 1)),
                        altura_max(normal, [1] + [0] * (normal.T - 1)))

    def test_cambio_de_tamano_con_gravedad_invertida_conserva_la_posicion(self):
        sim = SimuladorModos(Nivel(tamanos=[(0, "mini")], end_x=600))
        s = (50, 0, False, 0, 0, -1, 30, 0, 0)          # en el aire, a 50 del techo, cubo normal
        y_antes = sim.a_y(s[0], s[5], s[6])
        s = sim.paso(0, s, 0)                         # aqui se vuelve mini y cae 1 por la gravedad
        self.assertEqual(s[6], sim.f.mini_lado)
        self.assertEqual(sim.a_y(s[0], s[5], s[6]), y_antes + 1)

    def test_el_espejo_no_cambia_la_fisica(self):
        a = SimuladorModos(nivel_nave())
        n = nivel_nave()
        n.espejos = [400, 1000]
        b = SimuladorModos(n)
        self.assertEqual(a.resolver(), b.resolver())

    def test_portal_de_velocidad_cambia_los_frames_por_distancia(self):
        lento = SimuladorModos(Nivel(speed_segments=[(0, 6)], end_x=600))
        rapido = SimuladorModos(Nivel(speed_segments=[(0, 12)], end_x=600))
        self.assertEqual(lento.T, 2 * rapido.T)


class PruebasObjetosNuevos(unittest.TestCase):
    def test_sierra_tiene_hitbox_circular_no_cuadrada(self):
        sim = SimuladorModos(Nivel(sierras=[(100, 100, 18)], end_x=300))
        # r efectivo = 18 - 4 = 14. Esquina del cubo a (11, 11) del centro: dentro del cuadrado, fuera del circulo
        self.assertFalse(sim.choca(111, 111, 30))
        self.assertTrue(sim.choca(109, 109, 30))

    def test_sierra_hay_que_saltarla(self):
        sim = SimuladorModos(nivel_sierra())
        self.assertIsNotNone(sim.reproducir([0] * sim.T))
        self.assertIsNone(sim.reproducir(sim.resolver()))

    def test_keyframes_se_interpolan_y_se_sujetan_en_los_extremos(self):
        kf = [(100, 0), (200, 50)]
        self.assertEqual([_dy(kf, x) for x in (0, 100, 150, 200, 999)], [0, 0, 25, 50, 50])
        self.assertEqual(_dy(None, 50), 0)

    def test_bloque_movil_solo_se_pasa_si_baja(self):
        self.assertIsNotNone(SimuladorModos(nivel_movil()).resolver())
        self.assertIsNone(SimuladorModos(nivel_movil_estatico()).resolver())

    def test_plataforma_que_sube_levanta_al_jugador(self):
        n = Nivel(blocks=[(0, 400, 20, SUELO, [(0, 0), (60, 48)])], end_x=300)
        sim = SimuladorModos(n)
        s = (20, 0, True, 0, 0, 1, 30, 0, 0)               # parado sobre el bloque
        for t in range(10):
            s = sim.paso(t, s, 0)
            self.assertIsNotNone(s)
            self.assertEqual(s[0], 20 + _dy(n.blocks[0][4], sim.X[t + 1]))
            self.assertTrue(s[2])

    def test_plataforma_que_sube_mas_rapido_de_lo_que_levanta_deja_atras_al_jugador(self):
        n = Nivel(blocks=[(0, 400, 20, SUELO, [(0, 0), (6, 60)])], end_x=300)
        sim = SimuladorModos(n)
        s = sim.paso(0, (20, 0, True, 0, 0, 1, 30, 0, 0), 0)
        self.assertIsNotNone(s)
        self.assertFalse(s[2])                              # ya no esta apoyado

    def test_rampa_sube_sin_saltar_y_sin_rampa_es_imposible(self):
        sim = SimuladorModos(nivel_rampa())
        self.assertIsNone(sim.reproducir([0] * sim.T))
        self.assertIsNone(SimuladorModos(nivel_rampa_sin_rampa()).resolver())

    def test_rampa_dispara_al_jugador_al_salir(self):
        sim = SimuladorModos(Nivel(rampas=[(400, 120, 0, 60, SUELO)], end_x=900))
        self.assertGreater(altura_max(sim, [0] * sim.T), 60)

    def test_rampa_cuesta_abajo_mantiene_pegado_al_jugador(self):
        n = Nivel(rampas=[(0, 300, 60, 0, SUELO)], end_x=300)
        sim = SimuladorModos(n)
        s = (60, 0, True, 0, 0, 1, 30, 0, 0)
        for t in range(20):
            s = sim.paso(t, s, 0)
            self.assertTrue(s[2], t)                        # nunca se despega de la rampa

    def test_teletransporte_coloca_al_jugador_en_la_altura_destino(self):
        sim = SimuladorModos(Nivel(teletransportes=[(100, 150)], end_x=400))
        s = sim.estado_inicial
        for t in range(sim.T):
            s = sim.paso(t, s, 0)
            if sim.X[t] <= 100 < sim.X[t + 1]:
                break
        self.assertEqual(sim.a_y(s[0], s[5], s[6]), 149)   # 150 y un frame de gravedad
        self.assertFalse(s[2])


def _con_orbe_en_el_aire(tipo, mantener=0, oy=45):
    """Salta, suelta y pulsa de nuevo sobre un orbe; devuelve los estados desde la activacion."""
    sim = SimuladorModos(Nivel(orbs=[(40, oy, tipo)], end_x=600))
    s, estados = sim.estado_inicial, []
    for t, h in enumerate([1, 0, 0, 1] + [1] * mantener + [0] * 6):
        s = sim.paso(t, s, h)
        if t >= 3:
            estados.append(s)
    return sim, estados


class PruebasOrbesEspeciales(unittest.TestCase):
    def test_orbe_negro_lanza_hacia_la_superficie(self):
        sim, est = _con_orbe_en_el_aire("black")
        self.assertEqual(est[0][1], sim.f.orb_v["black"])
        self.assertLess(est[0][1], 0)

    def test_dash_recto_mantiene_la_altura_mientras_mantienes_pulsado(self):
        sim, est = _con_orbe_en_el_aire("dash", mantener=8)
        self.assertEqual(est[0][7], -sim.f.dash_frames)
        alturas = {e[0] for e in est[:sim.f.dash_frames + 1]}
        self.assertEqual(len(alturas), 1)                   # vuela recto, sin gravedad

    def test_dash_se_acaba_al_soltar(self):
        sim, est = _con_orbe_en_el_aire("dash", mantener=2)
        self.assertEqual(est[-1][7], 0)
        self.assertLess(est[-1][0], est[0][0])              # ya cae

    def test_dash_diagonal_sube_a_velocidad_constante(self):
        sim, est = _con_orbe_en_el_aire("dash_up", mantener=4)
        self.assertEqual([b[0] - a[0] for a, b in zip(est, est[1:5])], [sim.f.dash_vy] * 4)

    def test_orbe_de_arana_teletransporta_al_techo(self):
        sim, est = _con_orbe_en_el_aire("spider")
        s = est[0]
        self.assertEqual((s[5], s[2], s[0]), (-1, True, 0))
        self.assertEqual(sim.a_y(s[0], s[5], s[6]), sim.H - sim.f.lado)

    def test_pad_de_arana_teletransporta_al_pisarlo(self):
        sim = SimuladorModos(Nivel(pads=[(100, 60, "spider", SUELO)], end_x=400))
        s = sim.estado_inicial
        for t in range(sim.T):
            s = sim.paso(t, s, 0)
            if s[5] == -1:
                break
        self.assertEqual((s[5], s[2]), (-1, True))

    def test_dash_y_orbe_de_arana_resuelven_su_nivel_y_sin_orbe_no(self):
        for fabrica in (nivel_dash, nivel_orbe_arana):
            with self.subTest(nivel=fabrica.__name__):
                self.assertIsNotNone(SimuladorModos(fabrica()).resolver())
                self.assertIsNone(SimuladorModos(fabrica(), usar_orbes=False).resolver())


class PruebasTunelYMovimientoHorizontal(unittest.TestCase):
    def test_un_pico_colgado_llega_mas_abajo_si_el_techo_baja(self):
        sim = SimuladorModos(Nivel(spikes=[(100, 30, 30, TECHO)], end_x=400))
        self.assertTrue(sim.choca(110, 60, 30, 100))        # techo en 100: el pico queda en 78..100
        self.assertFalse(sim.choca(110, 60, 30, 240))

    def test_apoyado_en_el_techo_lo_sigue_cuando_baja(self):
        sim = SimuladorModos(Nivel(alturas=[(60, 150)], end_x=400))
        s = (0, 0, True, 0, 0, -1, 30, 0, 0)
        for t in range(20):
            s = sim.paso(t, s, 0)
        self.assertEqual((s[0], s[2]), (0, True))
        self.assertEqual(sim.a_y(s[0], s[5], s[6], 150), 120)

    def test_en_el_aire_conserva_su_altura_cuando_baja_el_techo(self):
        sim = SimuladorModos(Nivel(alturas=[(3, 150)], end_x=400))   # el techo baja durante el 1er frame
        s = (100, 0, False, 0, 0, -1, 30, 0, 0)         # a 100 del techo: cabe el descenso de 90
        y_antes = sim.a_y(s[0], s[5], s[6], 240)
        s = sim.paso(0, s, 0)
        self.assertEqual(sim.a_y(s[0], s[5], s[6], 150), y_antes + 1)

    def test_pico_horizontal_cambia_donde_esta_su_hitbox(self):
        movil = SimuladorModos(nivel_horizontal())
        quieto = SimuladorModos(nivel_horizontal_quieto())
        self.assertTrue(movil.choca(580, 0, 30))             # el pico ya avanzo ~140 hacia el jugador
        self.assertFalse(quieto.choca(580, 0, 30))

    def test_bloque_que_se_mueve_de_lado_tambien_sostiene(self):
        kf = [(0, 0, 0), (100, 0, -60)]
        movil = SimuladorModos(Nivel(blocks=[(100, 60, 30, SUELO, kf)], end_x=400))
        quieto = SimuladorModos(Nivel(blocks=[(100, 60, 30, SUELO)], end_x=400))
        # en px=60 el bloque ya se corrio 36 hacia el jugador: solo el movil queda debajo de el
        self.assertEqual(movil.soporte(40, 60, 1, 30), 30)
        self.assertEqual(quieto.soporte(40, 60, 1, 30), 0)

    def test_pico_horizontal_obliga_a_saltar_antes(self):
        a = pulsaciones(SimuladorModos(nivel_horizontal()).resolver())
        b = pulsaciones(SimuladorModos(nivel_horizontal_quieto()).resolver())
        self.assertLess(a[0], b[0])


class PruebasDual(unittest.TestCase):
    def test_nivel_con_tramo_dual_exige_el_simulador_dual(self):
        with self.assertRaises(ValueError):
            SimuladorModos(nivel_dual())
        self.assertIsInstance(simulador(nivel_dual()), SimuladorDual)

    def test_el_segundo_jugador_aparece_espejado_con_gravedad_opuesta(self):
        sim = simulador(nivel_dual())
        s = sim.estado_inicial
        for t in range(sim.T):
            s = sim.paso(t, s, 0)
            if sim.X[t] >= 300:
                break
        p1, p2 = s
        self.assertEqual(p2[5], -p1[5])
        self.assertEqual(sim.a_y(p1[0], p1[5], p1[6]), 0)
        self.assertEqual(sim.a_y(p2[0], p2[5], p2[6]), sim.H - sim.f.lado)

    def test_un_pico_inofensivo_para_uno_mata_en_dual(self):
        sim = simulador(nivel_dual())
        self.assertIsNotNone(sim.reproducir([0] * sim.T))
        self.assertIsNone(simulador(nivel_dual_sin_dual()).reproducir([0] * sim.T))

    def test_ambos_jugadores_saltan_con_el_mismo_input(self):
        sim = simulador(nivel_dual())
        s = sim.estado_inicial
        for t in range(sim.T):
            s = sim.paso(t, s, 0)
            if sim.X[t] >= 300:
                break
        s = sim.paso(t + 1, s, 1)
        p1, p2 = s
        self.assertEqual((p1[1], p2[1]), (sim.f.v0, sim.f.v0))   # ambos se alejan de su superficie

    def test_al_salir_del_tramo_solo_sigue_el_primero(self):
        sim = simulador(nivel_dual())
        inputs = sim.resolver()
        s = sim.estado_inicial
        for t, h in enumerate(inputs):
            s = sim.paso(t, s, h)
        self.assertIsNone(s[1])


if __name__ == "__main__":
    unittest.main()
