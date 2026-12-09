"""N8: acierto por glosa, pares confundidos y en qué se parecen, sobre datos sintéticos."""

import numpy as np
import pytest

from lsm.palabras import analizar_errores as ae
from lsm.palabras.secuencias import D, POR_MANO

GLOSAS = ["A", "B", "C", "D"]


def probabilidades(predicciones, K=4):
    """Una fila por seña con casi toda la probabilidad en la glosa predicha y la segunda en la
    siguiente (para el top-5 no importa: K = 4 < 5)."""
    P = np.full((len(predicciones), K), 0.01)
    P[np.arange(len(predicciones)), predicciones] = 0.9
    return P / P.sum(axis=1, keepdims=True)


def test_acierto_por_glosa_ordena_de_peor_a_mejor_y_dice_con_que_se_confunde():
    y = np.array([0, 0, 0, 1, 1, 2, 2])
    P = probabilidades([0, 1, 1, 1, 1, 0, 3])
    filas = {f["glosa"]: f for f in ae.acierto_por_glosa(P, y, GLOSAS)}
    assert "D" not in filas, "sin señas no hay fila"
    assert filas["A"]["top1"] == pytest.approx(1 / 3) and filas["A"]["mas_confundida_con"] == {"glosa": "B", "veces": 2}
    assert filas["B"]["top1"] == 1 and filas["B"]["mas_confundida_con"] is None
    # Empate entre A y D (una vez cada una): gana la de menor índice.
    assert filas["C"]["top1"] == 0 and filas["C"]["mas_confundida_con"] == {"glosa": "A", "veces": 1}
    assert [f["glosa"] for f in ae.acierto_por_glosa(P, y, GLOSAS)] == ["C", "A", "B"]


def test_pares_suman_los_dos_sentidos_y_se_ordenan_por_errores():
    #           A→B  A→B  B→A  C→D  C→D  D→C  C→A
    y = np.array([0, 0, 1, 2, 2, 3, 2, 0])
    P = probabilidades([1, 1, 0, 3, 3, 2, 0, 0])
    pares = ae.pares_confundidos(P, y, GLOSAS, n=10)
    assert [(p["a"], p["b"], p["errores"], p["a_como_b"], p["b_como_a"]) for p in pares] == [
        ("A", "B", 3, 2, 1), ("C", "D", 3, 2, 1), ("A", "C", 1, 0, 1)]
    assert pares[0]["senas_a"] == 3 and pares[0]["senas_b"] == 1
    assert len(ae.pares_confundidos(P, y, GLOSAS, n=1)) == 1


def senas_sinteticas(rng, T=4):
    """Glosas 0 y 1: misma forma de mano y lugares lejanos; la 2: otra forma, en el lugar de la 0.
    Dos señas por glosa con un poco de ruido; la mano dominante se ve en todos los cuadros."""
    forma = {0: rng.normal(0, 1, 60), 2: rng.normal(0, 1, 60)}
    forma[1] = forma[0]
    lugar = {0: np.array([0.0, 0.0]), 1: np.array([3.0, 3.0]), 2: np.array([0.1, 0.0])}
    X, y = [], []
    for k in (0, 1, 2):
        for _ in range(2):
            x = np.zeros((T, D))
            x[:, :2] = lugar[k] + rng.normal(0, 0.01, (T, 2))
            x[:, 2:62] = forma[k] + rng.normal(0, 0.01, 60)
            x[:, 62] = 1
            x[:, POR_MANO:] = rng.normal(0, 1, (T, POR_MANO))  # otra mano al azar: no debe contar en la forma
            x[:, POR_MANO + 62] = 0
            X.append(x)
            y.append(k)
    return np.array(X), np.array(y)


def test_los_percentiles_dicen_en_que_se_parece_cada_par():
    X, y = senas_sinteticas(np.random.default_rng(0))
    PC = ae.percentiles(ae.distancias(ae.medias_por_glosa(ae.descriptores(X), y, 3)))
    assert PC["forma"][0, 1] == 0, "0 y 1 tienen la misma forma: el par más parecido"
    assert PC["forma"][0, 2] > 0 and PC["forma"][1, 2] > 0, "con otra forma ya no son los más parecidos"
    assert PC["lugar"][0, 2] == 0 and PC["lugar"][0, 1] > 0.5, "0 y 2 en el mismo lugar; 0 y 1 lejos"
    (fila,) = ae.percentiles_de_pares(PC, [{"a": "A", "b": "B"}], {"A": 0, "B": 1, "C": 2})
    assert fila["forma"] == 0 and fila["lugar"] > 0.5


def test_una_glosa_sin_mano_dominante_no_tiene_percentil():
    X, y = senas_sinteticas(np.random.default_rng(0))
    X[y == 2, :, :] = 0  # la glosa 2 nunca muestra la mano dominante
    PC = ae.percentiles(ae.distancias(ae.medias_por_glosa(ae.descriptores(X), y, 3)))
    (fila,) = ae.percentiles_de_pares(PC, [{"a": "A", "b": "C"}], {"A": 0, "B": 1, "C": 2})
    assert fila["forma"] is None and fila["dos_manos"] == 0  # la otra mano tampoco se ve en 0 ni en 2


def test_parecido_contra_confusion_ve_que_los_confundidos_se_parecen():
    K = 6
    rng = np.random.default_rng(0)
    d = rng.uniform(1, 2, (K, K))
    d = (d + d.T) / 2
    np.fill_diagonal(d, 0)
    C = np.zeros((K, K), dtype=int)
    for a, b in ((0, 1), (2, 3)):  # los confundidos son los más parecidos
        d[a, b] = d[b, a] = 0.1
        C[a, b] = 2
    r = ae.parecido_contra_confusion(ae.percentiles({"forma": d}), C, permutaciones=300)["forma"]
    assert r["pares_confundidos"] == 2 and r["pares_sin_errores"] == K * (K - 1) // 2 - 2
    assert r["auc"] == 1 and r["mediana_confundidos"] < r["mediana_sin_errores"]
    # Al revolver las glosas casi nunca caen los dos pares confundidos en los dos más parecidos.
    assert r["p_permutacion"] < 0.05 and r["auc_al_azar_p95"] < 1


def test_sin_relacion_la_p_de_permutacion_no_sale_chica():
    K = 12
    rng = np.random.default_rng(3)
    d = rng.uniform(1, 2, (K, K))
    d = (d + d.T) / 2
    np.fill_diagonal(d, 0)
    C = np.triu(rng.integers(0, 2, (K, K)) * 2, 1)  # errores al azar, sin relación con d
    r = ae.parecido_contra_confusion(ae.percentiles({"forma": d}), C, permutaciones=300)["forma"]
    assert r["p_permutacion"] > 0.05 and abs(r["auc"] - 0.5) < 0.2


def test_secuencias_identicas_solo_con_glosas_distintas_y_con_manos():
    rng = np.random.default_rng(0)
    X = rng.normal(0, 1, (6, 3, 4, D))
    X[1] = X[0]  # misma entrada, otra glosa: error del dataset
    X[3] = X[2]  # misma entrada, misma glosa: no es contradicción
    X[5] = X[4]
    X[4, 1] = X[5, 1] = 0  # sin manos en una extracción: las vacías se parecen todas
    y = np.array([0, 1, 2, 2, 0, 3])
    persona = np.array(["uaemex-01"] * 6)
    ident = np.array([f"0100{i}" for i in range(6)])
    grupos = ae.secuencias_identicas(X, y, GLOSAS, persona, ident)
    assert grupos == [{"persona": "uaemex-01", "glosas": ["A", "B"], "ident": ["01000", "01001"], "filas": [0, 1]}]


def test_consistencia_perfecta_y_al_reves():
    y = np.array([0, 0, 1, 1, 2, 2])
    y_de = {"p1": y, "p2": y}
    facil_a = probabilidades([0, 0, 1, 2, 0, 1])  # A 1.0, B 0.5, C 0.0
    facil_c = probabilidades([1, 2, 1, 0, 2, 2])  # A 0.0, B 0.5, C 1.0
    r = ae.consistencia({"p1": facil_a, "p2": facil_a}, y_de, 4, ["p1"], ["p2"])
    assert r["glosas"] == 3 and r["spearman"] == pytest.approx(1)
    r = ae.consistencia({"p1": facil_a, "p2": facil_c}, y_de, 4, ["p1"], ["p2"])
    assert r["spearman"] == pytest.approx(-1), "el grupo b tiene la dificultad al revés"


def test_combina_los_miembros_como_p9(monkeypatch):
    """softmax(Σ w log P): con dos miembros de peso 1/2, la media geométrica normalizada."""
    P1 = np.array([[0.7, 0.2, 0.1]])
    P2 = np.array([[0.1, 0.6, 0.3]])
    monkeypatch.setattr(ae, "log_p", lambda m, e, p: np.log({"m1": P1, "m2": P2}[m]))
    P = ae.probabilidades_p9([("m1", "normal", 0.5), ("m2", "normal", 0.5)], ["uaemex-07"])["uaemex-07"]
    esperado = np.sqrt(P1 * P2)
    np.testing.assert_allclose(P, esperado / esperado.sum())


def test_dos_manos_cuenta_los_cuadros_con_la_otra_mano():
    X = np.zeros((1, 4, D))
    X[0, :, 62] = 1
    X[0, :2, POR_MANO + 62] = 1
    assert ae.descriptores(X)["dos_manos"][0] == pytest.approx(0.5)


def test_grupo_contra_resto():
    por_glosa = [{"glosa": "BOCA", "top1": 0.0}, {"glosa": "OJOS", "top1": 0.2},
                 {"glosa": "CASA", "top1": 0.6}, {"glosa": "MESA", "top1": 0.8}, {"glosa": "PISO", "top1": 1.0}]
    r = ae.grupo_contra_resto(por_glosa, ae.PARTES_DE_LA_CABEZA)
    assert r["glosas"] == ["BOCA", "OJOS"]
    assert r["top1_medio"] == pytest.approx(0.1) and r["top1_medio_del_resto"] == pytest.approx(0.8)
    assert 0 < r["p_mann_whitney"] < 1


def mano(rng):
    """20 puntos de una mano respecto a la muñeca, con la palma (punto 9) de largo 1."""
    p = rng.normal(0, 0.5, (20, 3))
    p[8] = [0.0, -1.0, 0.0]
    return p


def test_la_forma_no_cambia_al_girar_la_mano_pero_la_orientacion_si():
    rng = np.random.default_rng(1)
    p = mano(rng)
    giro = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])  # 90° en el plano de la imagen
    X = np.zeros((3, 4, D))
    for i, puntos in enumerate((p, p @ giro.T, mano(rng))):
        X[i, :, 2:62] = puntos.reshape(-1)
        X[i, :, 62] = 1
    Dist = ae.distancias(ae.medias_por_glosa(ae.descriptores(X), np.arange(3), 3))
    assert Dist["forma"][0, 1] == pytest.approx(0, abs=1e-6) and Dist["forma"][0, 2] > 0.1
    assert Dist["orientacion"][0, 1] > 0.5


def test_las_medias_ignoran_los_cuadros_y_las_senas_sin_mano():
    X = np.zeros((3, 4, D))
    X[:, :, 62] = 1
    X[0, :, :2] = [1.0, 2.0]
    X[0, 2:, 62] = 0
    X[0, 2:, :2] = 100.0  # basura en cuadros sin mano: no debe contar
    X[1, :, :] = 0  # seña de la misma glosa sin mano dominante: no entra en la media
    X[2, :, :2] = [5.0, 5.0]
    desc = ae.descriptores(X)
    np.testing.assert_allclose(desc["lugar"][0], [1.0, 2.0])
    np.testing.assert_allclose(desc["movimiento"][0], 0)  # quieta en su lugar: sin recorrido
    medias = ae.medias_por_glosa(desc, np.array([0, 0, 1]), 2)
    np.testing.assert_allclose(medias["lugar"][0], [1.0, 2.0])


def test_el_movimiento_no_depende_del_lugar():
    """Dos glosas con el mismo recorrido en lugares distintos y una tercera quieta en el lugar de la 0."""
    T = 4
    X = np.zeros((3, T, D))
    X[:, :, 62] = 1
    vaiven = np.array([[0, 0], [1, 0], [0, 0], [1, 0]], float)
    X[0, :, :2] = vaiven
    X[1, :, :2] = vaiven + [10.0, 10.0]
    X[2, :, :2] = [0.5, 0.0]
    PC = ae.percentiles(ae.distancias(ae.medias_por_glosa(ae.descriptores(X), np.arange(3), 3)))
    assert PC["movimiento"][0, 1] == 0 and PC["lugar"][0, 1] > PC["lugar"][0, 2]


def test_un_error_no_cuenta_y_uno_de_ida_y_otro_de_vuelta_si():
    K = 5
    d = np.arange(K * K, dtype=float).reshape(K, K)
    d = d + d.T
    np.fill_diagonal(d, 0)
    C = np.zeros((K, K), dtype=int)
    C[0, 1] = C[1, 0] = 1  # 1 + 1 = 2 errores entre 0 y 1: confundido
    C[2, 3] = 1  # un solo error: ni confundido ni «sin errores»
    r = ae.parecido_contra_confusion(ae.percentiles({"forma": d}), C, permutaciones=10)["forma"]
    assert r["pares_confundidos"] == 1 and r["pares_sin_errores"] == K * (K - 1) // 2 - 2


def test_revisar_fotos_halla_copias_parciales_y_carpetas_de_otra_clase(tmp_path):
    raiz = tmp_path / "uaemex" / "zip" / "MSLwords1"

    def carpeta(clase, nombre, fotos):
        c = raiz / clase / nombre
        c.mkdir(parents=True)
        for i, contenido in enumerate(fotos):
            (c / f"{i:02d}.jpg").write_bytes(contenido)

    carpeta("001", "01001", [b"a", b"b"])
    carpeta("002", "01002", [b"a", b"b"])  # copia completa de otra glosa
    carpeta("003", "01003", [b"a", b"x", b"y"])  # comparte una foto con las dos de arriba
    carpeta("003", "02003", [b"x", b"z"])  # misma glosa que 01003: no es contradicción
    carpeta("001", "02002", [b"w"])  # su nombre dice clase 002 pero está en la 001
    carpeta("002", "10002", [b"a"])  # persona de prueba: ni se mira
    vocabulario = {("uaemex", c): {"glosa": g} for c, g in (("001", "UNO"), ("002", "DOS"), ("003", "TRES"))}
    r = ae.revisar_fotos({"uaemex-01", "uaemex-02"}, tmp_path / "uaemex", vocabulario)
    pares = {(tuple(p["glosas"]), p["fotos_compartidas"], tuple(p["fotos"])) for p in r["pares_que_comparten_fotos"]}
    assert pares == {(("UNO", "DOS"), 2, (2, 2)), (("UNO", "TRES"), 1, (2, 3)), (("DOS", "TRES"), 1, (2, 3))}
    assert r["carpetas_con_nombre_de_otra_clase"] == [
        {"carpeta": "001/02002", "glosa_de_la_carpeta": "UNO", "glosa_que_dice_su_nombre": "DOS"}]
    assert ae.revisar_fotos({"uaemex-01"}, tmp_path / "no_existe", vocabulario) is None


def test_voltear_la_palma_cambia_la_orientacion_aunque_los_dedos_apunten_igual():
    """Girar 180° alrededor del eje de los dedos deja igual la dirección muñeca → dedo medio: solo
    la normal de la palma lo nota."""
    p = mano(np.random.default_rng(2))
    volteo = np.diag([-1.0, 1.0, -1.0])
    X = np.zeros((2, 4, D))
    for i, puntos in enumerate((p, p @ volteo.T)):
        X[i, :, 2:62] = puntos.reshape(-1)
        X[i, :, 62] = 1
    Dist = ae.distancias(ae.medias_por_glosa(ae.descriptores(X), np.arange(2), 2))
    assert Dist["forma"][0, 1] == pytest.approx(0, abs=1e-6) and Dist["orientacion"][0, 1] > 0.5
