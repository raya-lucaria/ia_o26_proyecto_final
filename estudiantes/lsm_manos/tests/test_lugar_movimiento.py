"""N15 (P13): la nariz en la entrada, la muñeca respecto a la nariz y su velocidad, y tapar la forma
al entrenar. Todo apagado por omisión: lo de siempre no cambia."""

from functools import partial

import numpy as np
import pytest

from lsm.palabras import aumento
from lsm.palabras import secuencias as sec
from lsm.palabras.experimentos import p13_lugar_movimiento as p13
from lsm.palabras.modelos import MIEMBROS_PAGINA, ConfigGRU, ConfigLineal, ModeloEnsamble, ModeloGRU, ModeloLineal
from lsm.palabras.secuencias import CANALES_NARIZ, D, POR_MANO


def sena(F=6, con_cuerpo=True):
    """Hombros plausibles, nariz arriba del centro, la mano derecha subiendo y la izquierda quieta."""
    cuerpo = np.full((F, 33, 4), np.nan)
    if con_cuerpo:
        cuerpo[:, :, :2] = 0.5
        cuerpo[:, sec.HOMBRO_IZQ, :2], cuerpo[:, sec.HOMBRO_DER, :2] = [0.65, 0.5], [0.35, 0.5]
        cuerpo[:, sec.NARIZ, :2] = [0.52, 0.3]
    forma = np.random.default_rng(0).normal(0, 0.01, (21, 3))
    forma[0], forma[9] = 0, [0, -0.072, 0]
    manos = np.full((F, 2, 21, 3), np.nan)
    for f in range(F):
        manos[f, 1] = forma + [0.38, 0.8 - 0.05 * f, 0]
        manos[f, 0] = forma + [0.62, 0.8, 0]
    return cuerpo, manos


def test_la_nariz_va_al_final_igual_en_todos_los_cuadros_y_lo_demas_no_cambia():
    cuerpo, manos = sena()
    x, dom = sec.cuadros(cuerpo, manos, 1.0, nariz=True)
    x0, _ = sec.cuadros(cuerpo, manos, 1.0)
    assert x.shape == (len(cuerpo), D + CANALES_NARIZ)
    np.testing.assert_array_equal(x[:, :D], x0)
    assert np.allclose(x[:, D:], x[0, D:])
    _, centro, escala, _ = sec.preparar_sena(cuerpo, manos, 1.0)
    esperado = (np.array([0.52, 0.3]) - centro) / escala
    if dom == 0:
        esperado[0] *= -1
    np.testing.assert_allclose(x[0, D:], [*esperado, 1.0])


def test_la_nariz_lleva_el_mismo_espejo_que_la_muneca():
    cuerpo, manos = sena()
    derecha = sec.cuadros(cuerpo, manos, 1.0, dominante=1, nariz=True)[0]
    izquierda = sec.cuadros(cuerpo, manos, 1.0, dominante=0, nariz=True)[0]
    assert derecha[0, D] == pytest.approx(-izquierda[0, D]) and derecha[0, D + 1] == pytest.approx(izquierda[0, D + 1])


def test_sin_cuerpo_la_nariz_es_cero():
    cuerpo, manos = sena(con_cuerpo=False)
    x, _ = sec.cuadros(cuerpo, manos, 1.0, nariz=True)
    np.testing.assert_array_equal(x[:, D:], 0)


def test_una_nariz_imposible_no_es_creible():
    """Como en UAEMex: la nariz en el pecho (abajo de los hombros) o los hombros de otro tamaño."""
    cuerpo, manos = sena()
    cuerpo[:, sec.NARIZ, :2] = [0.52, 0.7]
    np.testing.assert_array_equal(sec.cuadros(cuerpo, manos, 1.0, nariz=True)[0][:, D:], 0)
    cuerpo, manos = sena()
    cuerpo[:3, sec.NARIZ, :2] = [0.52, 0.7]  # la mitad de los cuadros mal: cuenta solo la otra mitad
    x = sec.cuadros(cuerpo, manos, 1.0, nariz=True)[0]
    _, centro, escala, _ = sec.preparar_sena(cuerpo, manos, 1.0)
    assert x[0, D + 1] == pytest.approx((0.3 - centro[1]) / escala) and x[0, D + 2] == 1


def test_cara_y_movimiento_da_la_muneca_respecto_a_la_nariz_y_su_velocidad():
    T = 4
    x = np.zeros((1, T, D + CANALES_NARIZ))
    x[0, :, D:] = [0.1, -1.0, 1.0]
    x[0, :, 62] = 1
    x[0, :, :2] = [[0, 0], [0, 0.5], [0, 1.0], [1.0, 1.0]]
    x[0, 2, POR_MANO + 62] = 1  # la otra mano solo en el cuadro 2
    x[0, 2, POR_MANO:POR_MANO + 2] = [5.0, 5.0]
    z = sec.con_cara_y_movimiento(x)
    assert z.shape[-1] == D + CANALES_NARIZ + 8
    extra = z[0, :, D + CANALES_NARIZ:]
    np.testing.assert_allclose(extra[:, 0:2], x[0, :, :2] - [0.1, -1.0])  # dominante respecto a la nariz
    np.testing.assert_allclose(extra[:, 2:4], [[0, 0], [0, 0.5], [0, 0.5], [1.0, 0]])  # su velocidad
    np.testing.assert_allclose(extra[:, 4:6], [[0, 0], [0, 0], [4.9, 6.0], [0, 0]])  # la otra, solo donde se ve
    np.testing.assert_allclose(extra[:, 6:8], 0)  # se ve en un solo cuadro: sin velocidad
    x[0, :, D + 2] = 0  # nariz no creíble: sin lugar respecto a la cara, la velocidad se queda
    z = sec.con_cara_y_movimiento(x)[0, :, D + CANALES_NARIZ:]
    np.testing.assert_allclose(z[:, [0, 1, 4, 5]], 0)
    np.testing.assert_allclose(z[:, 2:4], extra[:, 2:4])


def test_cara_y_movimiento_pide_la_nariz():
    with pytest.raises(ValueError, match="nariz"):
        sec.con_cara_y_movimiento(np.zeros((1, 4, D)))


def lote(rng, n=5, T=4, extra=0):
    X = rng.normal(0, 1, (n, T, D + extra))
    X[:, :, [62, POR_MANO + 62]] = 1
    X[0, 1, POR_MANO:2 * POR_MANO] = 0  # un cuadro sin la otra mano
    return X


def test_tapar_cambia_los_puntos_por_la_mano_media_solo_donde_hay_mano():
    rng = np.random.default_rng(0)
    X = lote(rng)
    Y = aumento.tapar_forma(X, 1.0, np.random.default_rng(1))
    for b in (0, POR_MANO):
        presente = X[:, :, b + 62] > 0.5
        media = X[:, :, b + 2:b + 62][presente].mean(axis=0)
        np.testing.assert_allclose(Y[:, :, b + 2:b + 62][presente], np.broadcast_to(media, (presente.sum(), 60)))
    np.testing.assert_array_equal(Y[0, 1, POR_MANO:2 * POR_MANO], 0)
    np.testing.assert_array_equal(Y[..., :2], X[..., :2])  # el lugar y el movimiento se quedan
    np.testing.assert_array_equal(aumento.tapar_forma(X, 0.0, np.random.default_rng(1)), X)


def test_sin_tapar_el_aumento_da_exactamente_lo_mismo_que_antes():
    X = lote(np.random.default_rng(2))
    r1, r2 = np.random.default_rng(3), np.random.default_rng(3)
    np.testing.assert_array_equal(aumento.aumentar(X, r1, 0.15, 1.0), aumento.aumentar(X, r2, 0.15, 1.0, tapar=0.0))
    assert r1.random() == r2.random(), "tapar=0 no gasta números del generador"


def test_el_reemplazo_no_toca_las_columnas_de_la_nariz():
    rng = np.random.default_rng(4)
    X = lote(rng, extra=CANALES_NARIZ)
    candidatos = [np.array([1]), np.array([0])] + [np.array([], dtype=int)] * 3
    for semilla in range(20):
        Y = aumento.reemplazar(X, candidatos, np.random.default_rng(semilla), 1.0)
        changed = ~np.isclose(Y[0, :, D:], X[0, :, D:]).all()
        tail = ~np.isclose(Y[0, -1, :POR_MANO], X[0, -1, :POR_MANO]).all()
        assert not changed or tail, "la nariz solo cambia si se reemplazó toda la cola de la seña"


def test_los_miembros_aceptan_la_nariz_y_la_piden():
    rng = np.random.default_rng(5)
    X = lote(rng, n=8, extra=CANALES_NARIZ)
    y = np.arange(8) % 2
    gru = ModeloGRU(ConfigGRU(oculta=4, epocas=1, cara_movimiento=True, tapar=0.5, geometria=True)).ajustar(X, y, 2)
    assert gru.probabilidades(X).shape == (8, 2)
    lin = ModeloLineal(ConfigLineal(cara_movimiento=True, tapar=0.5, copias_aumentadas=1)).ajustar(X, y, 2)
    assert lin.probabilidades(X).shape == (8, 2)
    with pytest.raises(ValueError, match="nariz"):
        gru.probabilidades(X[..., :D])


def test_las_variantes_solo_cambian_su_idea():
    base = p13.miembros("base")
    for v, cambios in p13.VARIANTES.items():
        for (fabrica, peso), (original, peso_original) in zip(p13.miembros(v), MIEMBROS_PAGINA):
            assert peso == peso_original and fabrica.func is original.func
            config, antes = fabrica.args[0], original.args[0]
            for campo in vars(antes):
                assert getattr(config, campo) == cambios.get(campo, getattr(antes, campo)), (v, campo)
    assert [f.args[0] for f, _ in base] == [f.args[0] for f, _ in MIEMBROS_PAGINA]
    assert p13.con_nariz("A") and p13.con_nariz("AB") and not p13.con_nariz("B") and not p13.con_nariz("base")


def test_no_se_exporta_un_modelo_que_la_pagina_no_sabe_correr():
    from lsm.palabras.exportar import modelo_a_json
    rng = np.random.default_rng(6)
    X = lote(rng, n=6, extra=CANALES_NARIZ)
    m = ModeloEnsamble([(partial(ModeloLineal, ConfigLineal(cara_movimiento=True)), 1.0)]).ajustar(X, np.arange(6) % 2, 2)
    with pytest.raises(ValueError, match="N15"):
        modelo_a_json(m, ["A", "B"])


def test_la_permutacion_fija_es_igual_para_todas_las_variantes():
    a = p13.permutacion_fija("propio-p1", 1, 50)
    assert np.array_equal(a, p13.permutacion_fija("propio-p1", 1, 50))
    assert not np.array_equal(a, p13.permutacion_fija("propio-p1", 2, 50))
    assert not np.array_equal(a, p13.permutacion_fija("propio-p2", 1, 50))
    assert (a != np.arange(50)).all()


def test_mcnemar():
    antes = np.array([True, False, False, False, True])
    despues = np.array([True, True, True, False, False])
    assert p13.mcnemar(antes, despues)[:2] == (2, 1) and 0.99 < p13.mcnemar(antes, despues)[2] <= 1
    assert p13.mcnemar(np.zeros(20, bool), np.ones(20, bool))[2] < 1e-5


def test_base_no_se_reentrena_en_uaemex():
    tareas = p13.tareas_de(["base", "A"], ["uaemex-01"])
    assert ("base", p13.WEBCAM) in tareas or p13.archivo("base", p13.WEBCAM).exists()
    assert ("base", "uaemex-01") not in tareas


def test_la_prueba_por_celdas_no_confunde_una_glosa_con_muchas_senas():
    """50 celdas de 10 repeticiones: si solo una celda pasa de fallar a acertar (10 señas, +0.02),
    no hay evidencia (p = 1); si mejoran 20 celdas y ninguna empeora, sí."""
    persona = np.repeat(np.array(["p1"] * 25 + ["p2"] * 25), 10)
    glosa = np.repeat(np.tile(np.arange(25), 2), 10)
    base = np.zeros(500, bool)
    una = base.copy()
    una[:10] = True
    r = p13.prueba_por_celdas(base, una, persona, glosa, volteos=2000)
    assert r["celdas"] == 50 and r["celdas_que_mejoran"] == 1 and r["p"] == 1.0
    p_mcnemar = p13.mcnemar(base, una)[2]
    assert p_mcnemar < 0.01, "McNemar sobre señas sí la daría por buena"
    veinte = base.copy()
    veinte[:200:10] = True  # una seña más en 20 celdas
    r = p13.prueba_por_celdas(base, veinte, persona, glosa, volteos=2000)
    assert r["celdas_que_mejoran"] == 20 and r["p"] < 0.01
    assert p13.prueba_por_celdas(base, base, persona, glosa, volteos=100)["p"] == 1.0


def test_otra_mano_no_se_lleva_la_nariz():
    from lsm.palabras import importancia_entradas as ie
    X = np.random.default_rng(8).normal(0, 1, (4, 2, 3, D + CANALES_NARIZ))
    j = np.array([1, 0, 3, 2])
    Y = ie.permutar(X, j, "otra_mano")
    np.testing.assert_array_equal(Y[..., D:], X[..., D:])
    np.testing.assert_array_equal(Y[..., POR_MANO:2 * POR_MANO], X[j][..., POR_MANO:2 * POR_MANO])
