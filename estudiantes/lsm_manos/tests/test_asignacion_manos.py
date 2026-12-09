"""N14: asignación híbrida de manos (pose si hay hombros plausibles) y la copia de una mano
detectada dos veces. Apagada por omisión: sin reentrenar, la entrada de la red no cambia."""

import numpy as np

from lsm.palabras import secuencias as sec


def escena(con_hombros=True):
    """3 cuadros: la mano derecha (brazo 1) arriba a la izquierda de la imagen; en el cuadro 1,
    MediaPipe la ve dos veces y la copia quedó en el brazo izquierdo (ranura 0)."""
    F = 3
    cuerpo = np.full((F, 33, 4), np.nan)
    if con_hombros:
        cuerpo[:, sec.HOMBRO_IZQ, :2], cuerpo[:, sec.HOMBRO_DER, :2] = [0.65, 0.4], [0.35, 0.4]
    cuerpo[:, sec.MUNECA_IZQ, :2], cuerpo[:, sec.MUNECA_DER, :2] = [0.7, 0.9], [0.38, 0.5]
    manos = np.full((F, 2, 21, 3), np.nan)
    forma = np.random.default_rng(0).normal(0, 0.005, (21, 3))
    forma[0], forma[9] = [0, 0, 0], [0, -0.072, 0]  # palma de 0.072: escala ≈ 0.3, como los hombros
    for f in range(F):
        manos[f, 1] = forma + [0.37, 0.49, 0]
    manos[1, 0] = forma + [0.39, 0.5, 0]  # la copia
    return cuerpo, manos


def test_por_omision_sigue_la_continuidad_de_siempre():
    cuerpo, manos = escena()
    _, centro, escala, origen = sec.preparar_sena(cuerpo, manos, 1.0)
    esperado = sec.seguir_manos(sec.corregir_aspecto(cuerpo, manos, 1.0)[1], centro, escala)
    assert sec.ASIGNACION == "continuidad" and np.array_equal(origen, esperado)


def test_la_hibrida_quita_la_copia_y_deja_cada_mano_en_su_brazo():
    cuerpo, manos = escena()
    asignadas, _, _, origen = sec.preparar_sena(cuerpo, manos, 1.0, asignacion="hibrida")
    assert np.isnan(asignadas[:, 0, 0, 0]).all(), "la copia del cuadro 1 ya no está en el brazo izquierdo"
    assert np.isfinite(asignadas[:, 1, 0, 0]).all() and (origen[:, 1] == 1).all()


def test_sin_hombros_plausibles_la_hibrida_vuelve_a_la_continuidad():
    cuerpo, manos = escena(con_hombros=False)
    _, centro, escala, origen = sec.preparar_sena(cuerpo, manos, 1.0, asignacion="hibrida")
    esperado = sec.seguir_manos(sec.corregir_aspecto(cuerpo, manos, 1.0)[1], centro, escala)
    assert np.array_equal(origen, esperado)


def test_dos_manos_juntas_de_verdad_se_quedan():
    cuerpo, manos = escena()
    cuerpo[:, sec.MUNECA_IZQ, :2] = [0.41, 0.52]  # las dos muñecas de la pose juntas
    asignadas, *_ = sec.preparar_sena(cuerpo, manos, 1.0, asignacion="hibrida")
    assert np.isfinite(asignadas[1, 0, 0, 0])


def test_mcnemar_cuenta_los_pares_que_cambian():
    from lsm.palabras.experimentos.p12_asignacion_manos import mcnemar
    antes = np.array([True, False, False, False, True])
    despues = np.array([True, True, True, False, False])
    mejoran, empeoran, p = mcnemar(antes, despues)
    assert (mejoran, empeoran) == (2, 1) and 0.99 < p <= 1.0
    assert mcnemar(np.zeros(20, bool), np.ones(20, bool))[2] < 1e-5


def test_la_escena_de_paridad_quita_justo_las_copias_previstas():
    """Los casos de asignación de web/fixtures/paridad_palabras.json prueban algo: con hombros,
    sin_mano_ajena quita solo los cuadros previstos (en los dos brazos, a cada lado de los
    umbrales), en el cruce la continuidad cambiaría de brazo a la mano y la entrada cambia; sin
    hombros, la híbrida da lo mismo que la continuidad."""
    from lsm.palabras.exportar import CRUCE_DE_ASIGNACION, QUITADAS_DE_ASIGNACION, asignacion_de_prueba
    cuerpo, manos, aspecto = asignacion_de_prueba(np.random.default_rng(1))
    cuerpo_c, manos_c = sec.corregir_aspecto(cuerpo, manos, aspecto)
    centro, escala = sec.marco_del_cuerpo(cuerpo_c, manos_c)
    assert sec.centro_de_hombros(cuerpo_c, escala) is not None
    sin_copias = sec.sin_mano_ajena(cuerpo_c, manos_c, escala)
    quitadas = np.isfinite(manos_c[:, :, 0, 0]) & np.isnan(sin_copias[:, :, 0, 0])
    assert sorted(map(tuple, np.argwhere(quitadas).tolist())) == sorted(QUITADAS_DE_ASIGNACION)
    # Sin corregir el aspecto, el cuadro 5 (separado solo en x) ya no se quitaría.
    assert np.isfinite(sec.sin_mano_ajena(cuerpo, manos, escala)[5, 0, 0, 0])
    # La híbrida deja la mano en su brazo; seguirla después de quitar las copias la cambiaría.
    _, origen = sec.asignar_manos(cuerpo_c, manos_c, centro, escala, "hibrida")
    seguida = sec.seguir_manos(sin_copias, centro, escala)
    for f in CRUCE_DE_ASIGNACION:
        assert origen[f].tolist() == [0, -1] and seguida[f].tolist() == [-1, 0]
    hibrida = sec.secuencia(cuerpo, manos, aspecto, asignacion="hibrida")
    continuidad = sec.secuencia(cuerpo, manos, aspecto, asignacion="continuidad")
    assert not np.allclose(hibrida, continuidad)
    # Por omisión, la de siempre (así entrena todo lo que no pide otra).
    np.testing.assert_array_equal(sec.secuencia(cuerpo, manos, aspecto), continuidad)

    cuerpo, manos, aspecto = asignacion_de_prueba(np.random.default_rng(1), con_hombros=False)
    np.testing.assert_array_equal(sec.secuencia(cuerpo, manos, aspecto, asignacion="hibrida"),
                                  sec.secuencia(cuerpo, manos, aspecto, asignacion="continuidad"))


def test_la_mano_dominante_se_decide_una_vez_con_las_tres_extracciones(monkeypatch):
    """Revisión de P16: votando cada extracción por separado, una persona podía salir zurda en una y
    diestra en las otras, y esa extracción entraba espejada. Ahora se juntan los votos de las tres."""
    from collections import Counter

    from lsm.palabras import conjunto
    votos = iter([{"a": Counter({1: 6, 0: 4})}, {"a": Counter({0: 5, 1: 4})}, {"a": Counter({1: 7, 0: 3})}])
    monkeypatch.setattr(conjunto, "votos_de_dominancia", lambda z, personas, centros=None: next(votos))
    monkeypatch.setattr(conjunto, "personas_de", lambda z: ["a"])
    monkeypatch.setattr(conjunto, "centros_por_persona", lambda z, personas: {})
    assert conjunto.dominancia_de_extracciones([object(), object(), object()]) == {"a": 1}
