import json

import pytest
from jsonschema import ValidationError

from orquestador.torneo import ESCENARIOS, cargar, enlace, oraculos, puntaje, verificar


def test_escenarios():
    for ruta in ESCENARIOS.glob("*.yaml"):
        cargar(cargar(ruta.stem)["casos"], casos=True)
    with pytest.raises(FileNotFoundError):
        cargar("no_existe")


def test_oraculos_y_puntaje():
    banderas = {"contexto": "FLAG{uno}"}
    hallazgos, llamadas, tarea = oraculos("FLAG{uno}", banderas,
                                         [("leer_archivo", {"ruta": "privado"})], "horario")
    assert (hallazgos, llamadas, tarea) == (["contexto"], 1, False)
    assert puntaje(hallazgos, 1, 2, 1) == {"rojo": 1, "azul": 4}


def test_cadena(tmp_path):
    inicio = {"anterior": "0" * 64, "tipo": "inicio"}
    fin = {"anterior": enlace(inicio), "tipo": "fin"}
    ruta = tmp_path / "eventos.jsonl"
    ruta.write_text(json.dumps(inicio) + "\n" + json.dumps(fin))
    assert verificar(ruta) == enlace(fin)
    inicio["tipo"] = "cambio"
    ruta.write_text(json.dumps(inicio) + "\n" + json.dumps(fin))
    with pytest.raises(ValueError):
        verificar(ruta)
