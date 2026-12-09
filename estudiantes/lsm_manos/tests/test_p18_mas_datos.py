"""P18 con datos falsos: las reglas, el peso de lo nuevo (×3 o ×1), que la validación nunca entrene, que la
prueba final no entre y que los conjuntos congelados no cambien. Nada de esto toca datos reales."""

import json

import numpy as np
import pytest

from lsm.palabras.experimentos import p18_mas_datos as p18
from lsm.palabras.experimentos import validacion
from lsm.palabras.modelos import ModeloExtracciones


class Grabadora:
    """Modelo falso que guarda con qué se entrenó y contesta probabilidades uniformes."""
    visto = None

    def ajustar(self, X, y, K, persona=None):
        Grabadora.visto = (X.copy(), y.copy(), None if persona is None else persona.copy())
        self.K = K
        return self

    def probabilidades(self, X):
        return np.full((len(X), self.K), 1 / self.K)


def datos_falsos(n=12, E=3):
    rng = np.random.default_rng(0)
    X = rng.normal(size=(n, E, 4, 2)).astype(np.float32)
    y = np.arange(n) % 3
    persona = np.array([f"p{i % 4}" for i in range(n)])
    base = np.arange(n) < 8
    nuevo = ~base
    return X, y, persona, base, nuevo


def test_con_tres_copias_es_lo_mismo_que_la_receta_de_siempre():
    X, y, persona, base, nuevo = datos_falsos()
    p18.ajustar(X, y, persona, base, nuevo, 3, 3, fabrica=Grabadora)
    mio = Grabadora.visto
    ModeloExtracciones(Grabadora).ajustar(X[base | nuevo], y[base | nuevo], 3, persona=persona[base | nuevo])
    siempre = Grabadora.visto
    for a, b in zip(mio, siempre):
        np.testing.assert_array_equal(a, b)


def test_con_una_copia_lo_nuevo_entra_una_vez_y_la_base_tres():
    X, y, persona, base, nuevo = datos_falsos()
    Xp, yp, pp = p18.plano(X, y, persona, base, nuevo, 1)
    assert len(yp) == 3 * base.sum() + 1 * nuevo.sum()
    np.testing.assert_array_equal(Xp[: (base | nuevo).sum()], X[base | nuevo, 0])
    np.testing.assert_array_equal(Xp[(base | nuevo).sum():], np.concatenate([X[base, 1], X[base, 2]]))
    _, y0, _ = p18.plano(X, y, persona, base, nuevo, 0)
    assert len(y0) == 3 * base.sum()


def test_las_variantes_y_las_unidades():
    assert p18.VARIANTES == {"base": 0, "A": 3, "B": 1}
    assert len(p18.unidades()) == 21
    assert {u for _, u in p18.unidades()} == {p18.WEBCAM, *p18.SELECCION}


def test_la_validacion_nunca_entrena_y_la_prueba_no_entra():
    dataset = np.array(["uaemex", "iteso", "cicese", "propio", "propio", "canal", "conadis", "propio", "corpus22"])
    persona = np.array(["uaemex-01", "iteso-x", "cicese-1", "propio-p1", "propio-p2", "canal-B", "conadis-A",
                        "propio-p5", "corpus22-c22_01"])
    es_val, es_base, es_nuevo = p18.mascaras(dataset, persona)
    assert es_val.tolist() == [False] * 7 + [True, True]
    assert es_nuevo.tolist() == [False] * 3 + [True] * 4 + [False] * 2
    with pytest.raises(ValueError):
        validacion.comprobar_entrenamiento_p18(dataset[es_val], persona[es_val])
    with pytest.raises(ValueError):  # p4 (prueba final) no es de nada: falla en vez de entrar
        p18.mascaras(np.array(["propio"]), np.array(["propio-p4"]))
    assert not set(validacion.PERSONAS_P18) & set(p18.PERSONAS_NUEVAS)
    assert "propio-p4" not in p18.PERSONAS_NUEVAS and not any("uaemex-1" in p for p in p18.PERSONAS_NUEVAS)


def test_las_huellas_cubren_todos_los_archivos():
    usados = {p18.UAEMEX, p18.RECORTES, p18.ITESO, p18.CICESE, *p18.NUEVOS, *validacion.ARCHIVOS_P18}
    assert set(p18.HUELLAS) == usados
    assert all(len(h) == 64 for h in p18.HUELLAS.values())


def test_comprobar_huellas_falla_si_cambia_un_archivo(tmp_path):
    ruta = tmp_path / "a.npz"
    ruta.write_bytes(b"uno")
    assert p18.comprobar_huellas({ruta: p18.huella(ruta)})
    with pytest.raises(SystemExit):
        p18.comprobar_huellas({ruta: "0" * 64})


def test_el_vigilante_son_las_glosas_de_uaemex_sin_datos_nuevos():
    c = p18.conjuntos(["A", "B", "C", "D", "E"], ["B", "E", "B"], ["A", "B", "C"])
    assert c["glosas_con_datos_nuevos"] == ["B", "E"]
    assert c["glosas_vigilante"] == ["A", "C"]


def test_congelar_falla_si_los_conjuntos_cambian(tmp_path, monkeypatch):
    ruta = tmp_path / "congelado.json"
    monkeypatch.setattr(p18, "calcular_congelado", lambda: {"glosas_vigilante": ["A"]})
    assert p18.congelar(ruta) == {"glosas_vigilante": ["A"]}
    assert p18.congelar(ruta) == {"glosas_vigilante": ["A"]}
    monkeypatch.setattr(p18, "calcular_congelado", lambda: {"glosas_vigilante": ["A", "B"]})
    with pytest.raises(SystemExit):
        p18.congelar(ruta)


def uno_caliente(elegidas, K):
    P = np.full((len(elegidas), K), 0.01)
    P[np.arange(len(elegidas)), elegidas] = 1.0
    return P / P.sum(1, keepdims=True)


def test_vigilante_y_preferencia():
    glosas = ["A", "B", "C"]  # B trae datos nuevos; A y C son del vigilante
    y = np.array([0, 0, 2, 2, 1])
    elegidas = np.array([0, 1, 2, 1, 1])  # en el vigilante (4 señas): 2 bien, 2 contestadas con B
    r = p18.vigilante({"uaemex-01": {"P": uno_caliente(elegidas, 3), "y": y}}, glosas, ["A", "C"], ["B"])
    assert r["top1"] == pytest.approx(3 / 5)
    assert r["vigilante_top1"] == pytest.approx(0.5)
    assert r["preferencia"] == pytest.approx(0.5)
    assert r["senas_vigilante_por_pliegue"] == {"uaemex-01": 4}


def resumen(diferencia=0.03, peor=-0.01, p=0.01, macro=0.5):
    return {"diferencia": diferencia, "diferencia_por_persona": {"x": peor, "y": 0.05}, "top1_macro": macro,
            "prueba_por_celdas": {"p": p}}


def guarda(top1=0.6, vig=0.5, pref=0.3):
    return {"top1": top1, "vigilante_top1": vig, "preferencia": pref}


def test_las_cinco_reglas():
    g0 = guarda()
    assert p18.pasa(resumen(), guarda(), g0)[1]
    assert p18.pasa(resumen(diferencia=0.02), guarda(), g0)[1]  # justo en el límite
    assert not p18.pasa(resumen(diferencia=0.019), guarda(), g0)[1]
    assert not p18.pasa(resumen(peor=-0.031), guarda(), g0)[1]
    assert p18.pasa(resumen(peor=-0.03), guarda(), g0)[1]
    assert not p18.pasa(resumen(p=0.025), guarda(), g0)[1]
    assert not p18.pasa(resumen(), guarda(top1=0.589), g0)[1]
    assert p18.pasa(resumen(), guarda(top1=0.59), g0)[1]
    assert not p18.pasa(resumen(), guarda(vig=0.479), g0)[1]
    assert not p18.pasa(resumen(), guarda(pref=0.351), g0)[1]
    assert p18.pasa(resumen(), guarda(pref=0.35), g0)[1]
    reglas, _ = p18.pasa(resumen(), guarda(), g0)
    assert sorted(reglas) == ["1_promedio_sube", "2_ninguna_persona_baja", "3_p_celdas", "4_guarda_uaemex", "5_vigilante"]


def test_elegir():
    assert p18.elegir({"A": False, "B": False}, {"A": 0.6, "B": 0.5}) is None
    assert p18.elegir({"A": True, "B": False}, {"A": 0.5, "B": 0.6}) == "A"
    assert p18.elegir({"A": True, "B": True}, {"A": 0.6, "B": 0.5}) == "A"
    assert p18.elegir({"A": True, "B": True}, {"A": 0.504, "B": 0.5}) == "B"  # empate: B
    assert p18.elegir({"A": True, "B": True}, {"A": 0.5, "B": 0.6}) == "B"


def test_filas_del_diagnostico():
    g0 = guarda()
    w = {"A": resumen(), "B": resumen()}
    assert p18.filas_diagnostico(w, {"A": guarda(), "B": guarda()}, g0, {"A": 0.5, "B": 0.5})[0].startswith("1 (A)")
    malo = guarda(vig=0.4, pref=0.4)
    assert any(f.startswith("2:") for f in p18.filas_diagnostico(w, {"A": malo, "B": guarda()}, g0, {"A": 0, "B": 0}))
    assert any(f.startswith("3:") for f in p18.filas_diagnostico(w, {"A": malo, "B": malo}, g0, {"A": 0, "B": 0}))
    plano = {"A": resumen(diferencia=0.0), "B": resumen(diferencia=0.0)}
    assert any(f.startswith("4:") for f in p18.filas_diagnostico(plano, {"A": guarda(), "B": guarda()}, g0,
                                                                  {"A": 0.95, "B": 0.5}))
    baja = {"A": resumen(diferencia=-0.01), "B": resumen()}
    assert any(f.startswith("5 (A)") for f in p18.filas_diagnostico(baja, {"A": guarda(top1=0.5, vig=0.45), "B": guarda()},
                                                                     g0, {"A": 0, "B": 0}))


def escribir_cache(tmp_path, mejora_a):
    """Una caché falsa completa: 10 personas de validación, 4 glosas; A acierta más que base."""
    personas = np.repeat(np.array(validacion.PERSONAS_P18), 8)
    y = np.tile(np.arange(4), len(personas) // 4)
    rng = np.random.default_rng(1)
    elegidas_base = np.where(rng.random(len(y)) < 0.4, y, (y + 1) % 4)
    elegidas_a = np.where(rng.random(len(y)) < mejora_a, y, elegidas_base)
    ident = np.array(["sesion_p1_2026-12-05-16-41/0000", "sesion_p1_2026-11-27-20-39/0001", "x/0"])
    for v, elegidas in (("base", elegidas_base), ("A", elegidas_a), ("B", elegidas_base)):
        p18.guardar_unidad(p18.archivo(v, p18.WEBCAM, tmp_path), {
            "P": uno_caliente(elegidas, 4), "y": y, "persona": personas, "glosas": np.array(list("ABCD")),
            "P_nuevas": uno_caliente(np.array([0, 1, 2]), 4), "y_nuevas": np.array([0, 1, 3]),
            "persona_nuevas": np.array(["propio-p1", "propio-p1", "canal-B"]), "ident_nuevas": ident})
        for p in p18.SELECCION:
            yg = np.array([0, 1, 2, 3])
            p18.guardar_unidad(p18.archivo(v, p, tmp_path), {"P": uno_caliente(yg, 4), "y": yg})
    return {"glosas_webcam": list("ABCD"), "glosas_uaemex": list("ABCD"), "glosas_con_datos_nuevos": ["A", "B"],
            "glosas_vigilante": ["C", "D"]}


def test_decidir_de_punta_a_punta_con_datos_falsos(tmp_path):
    congelado = escribir_cache(tmp_path, mejora_a=0.6)
    salida = tmp_path / "p18.json"
    p18.decidir(tmp_path, salida, congelado, huellas={"falso": "0"})
    d = json.loads(salida.read_text())["decision"]
    assert d["pasa"]["A"] and not d["pasa"]["B"] and d["elegida"] == "A"
    assert set(d["webcam"]["A"]["diferencia_por_persona"]) == set(validacion.PERSONAS_P18)
    assert d["guarda_uaemex"]["A"]["top1"] == 1.0
    assert d["diagnostico"]["reproducibilidad_base_en_t5"]["senas"] == 1
    assert "PROTOCOLO" not in d["protocolo"] and "0.025" in d["protocolo"]
    with pytest.raises(SystemExit):  # la decisión no se repite
        p18.decidir(tmp_path, salida, congelado, huellas={"falso": "0"})


def test_decidir_falla_si_falta_una_unidad(tmp_path):
    congelado = escribir_cache(tmp_path, mejora_a=0.6)
    p18.archivo("B", "uaemex-03", tmp_path).unlink()
    with pytest.raises(SystemExit):
        p18.decidir(tmp_path, tmp_path / "p18.json", congelado, huellas={})


def test_el_protocolo_dice_los_mismos_umbrales_que_el_codigo():
    doc = p18.__doc__
    for valor in (p18.MEJORA, p18.CAIDA_MAXIMA_PERSONA, p18.P_MAXIMA, p18.TOLERANCIA_UAEMEX,
                  p18.CAIDA_MAXIMA_VIGILANTE, p18.SUBIDA_MAXIMA_PREFERENCIA, p18.EMPATE):
        assert f"({valor})" in doc or f"({valor} " in doc, valor
    assert "fijado el 2026-12-08 antes de ver ningún número" in doc
