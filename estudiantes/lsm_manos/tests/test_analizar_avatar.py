import json

import pytest

from lsm.palabras.analizar_avatar import analizar


def test_media_por_persona_y_tipo(tmp_path):
    ruta = tmp_path / "avatar.json"
    respuestas = [
        {"alias": "a1", "tipo": "glosa", "esperada": "COMER", "entendida": "COMER", "naturalidad": 5},
        {"alias": "a1", "tipo": "glosa", "esperada": "DORMIR", "entendida": None, "naturalidad": 3},
        {"alias": "a2", "tipo": "glosa", "esperada": "YO", "entendida": "YO", "naturalidad": 4},
        {"alias": "a2", "tipo": "deletreo", "esperada": "CASA", "entendida": "CASA", "naturalidad": 2},
    ]
    ruta.write_text(json.dumps({"version": 1, "tipo": "evaluacion_avatar_manual", "respuestas": respuestas}))
    r = analizar([ruta])
    assert r["por_tipo"]["glosa"]["comprension_media_por_persona"] == 0.75
    assert r["por_tipo"]["glosa"]["naturalidad_media_por_persona"] == 4
    assert r["por_tipo"]["deletreo"]["personas"] == 1


def test_rechaza_calificacion_fuera_de_escala(tmp_path):
    ruta = tmp_path / "avatar.json"
    ruta.write_text(json.dumps({"version": 1, "tipo": "evaluacion_avatar_manual", "respuestas": [
        {"alias": "a1", "tipo": "glosa", "esperada": "COMER", "entendida": "COMER", "naturalidad": 6}]}))
    with pytest.raises(ValueError, match="naturalidad"):
        analizar([ruta])
