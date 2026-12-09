import json

import pytest

from lsm.palabras.analizar_vivo import analizar


def guardar(tmp_path, registros):
    ruta = tmp_path / "evaluacion.json"
    ruta.write_text(json.dumps({"version": 1, "tipo": "evaluacion_en_vivo_manual",
                                 "registros": registros}))
    return ruta


def intento(alias, fase, esperada="COMER", predicha="COMER", no_se=False, opciones=None):
    return {"alias": alias, "fase": fase, "esperada": esperada, "predicha": predicha,
            "noSe": no_se, "opciones": opciones or [], "top1": False}


def test_resumen_recalcula_y_separa_personas_y_fases(tmp_path):
    ruta = guardar(tmp_path, [intento("p1", "antes"),
                              intento("p1", "antes", predicha=None, no_se=True, opciones=["COMER"]),
                              intento("p1", "despues"),
                              intento("p2", "antes", predicha="DORMIR")])
    r = analizar([ruta])
    assert r["por_persona"]["p1"]["antes"]["top1"] == 0.5
    assert r["por_persona"]["p1"]["antes"]["top3"] == 1
    assert r["por_persona"]["p1"]["antes"]["no_se"] == 0.5
    assert r["por_persona"]["p1"]["antes"]["cobertura"] == 0.5
    assert r["por_persona"]["p1"]["antes"]["exactitud_respondidas"] == 1
    assert r["por_fase"]["antes"]["top1_media_por_persona"] == 0.25
    assert r["por_fase"]["antes"]["cobertura_media_por_persona"] == 0.75
    assert r["personas_con_ambas_fases"] == ["p1"]


def test_rechaza_formato_y_registro_incoherente(tmp_path):
    ruta = guardar(tmp_path, [intento("p1", "antes", predicha="COMER", no_se=True)])
    with pytest.raises(ValueError, match="no sé"):
        analizar([ruta])
    ruta.write_text(json.dumps({"registros": []}))
    with pytest.raises(ValueError, match="exportación"):
        analizar([ruta])


def test_sin_respuestas_no_inventa_exactitud(tmp_path):
    ruta = guardar(tmp_path, [intento("p1", "antes", predicha=None, no_se=True)])
    r = analizar([ruta])
    assert r["por_persona"]["p1"]["antes"]["cobertura"] == 0
    assert r["por_persona"]["p1"]["antes"]["exactitud_respondidas"] is None
    assert r["por_fase"]["antes"]["exactitud_respondidas_media_por_persona"] is None


def test_audita_sin_descartar_intento_con_adaptacion_y_conserva_huella(tmp_path):
    fila = {**intento("p1", "antes"), "adaptacionPrevia": True,
            "modelo": {"sha256": "a" * 64, "umbral_efectivo": 0.3}}
    ruta = guardar(tmp_path, [fila])
    r = analizar([ruta])
    assert r["por_persona"]["p1"]["antes"]["intentos"] == 1
    assert r["auditoria"]["advertencias"][0]["tipo"] == "antes_con_adaptacion"
    assert len(r["procedencia"][0]["sha256"]) == 64
    assert r["auditoria"]["por_persona"]["p1"]["cumple_minimos_de_cantidad"] is False


def test_rechaza_duplicados_versiones_mezcladas_y_reservados(tmp_path):
    ruta = guardar(tmp_path, [intento("p1", "antes")])
    with pytest.raises(ValueError, match="duplicado"):
        analizar([ruta, ruta])
    registros = [{**intento("p1", "antes"), "modelo": {"sha256": h * 64, "umbral_efectivo": 0.3}} for h in "ab"]
    ruta = guardar(tmp_path, registros)
    with pytest.raises(ValueError, match="versiones"):
        analizar([ruta])
    ruta = guardar(tmp_path, [intento("p4", "antes")])
    with pytest.raises(ValueError, match="reservada"):
        analizar([ruta])


def test_las_fases_deben_tener_las_mismas_glosas_y_repeticiones(tmp_path):
    filas = [intento("p1", fase, esperada=f"G{i}") for fase in ("antes", "despues") for i in range(30)]
    ruta = guardar(tmp_path, filas)
    assert analizar([ruta])["auditoria"]["personas_con_minimos_completos"] == 1
    filas[-1]["esperada"] = "OTRA"
    ruta = guardar(tmp_path, filas)
    assert analizar([ruta])["auditoria"]["personas_con_minimos_completos"] == 0


def test_legacy_sin_metadatos_advierte_sin_inventarlos(tmp_path):
    fila = {**intento("p1", "antes"), "nota": "La página tenía adaptación previa con 1 seña."}
    r = analizar([guardar(tmp_path, [fila])])
    assert r["versiones_declaradas"] == []
    assert {a["tipo"] for a in r["auditoria"]["advertencias"]} == {
        "modelo_no_identificado", "adaptacion_no_declarada", "revisar_nota_adaptacion"}
