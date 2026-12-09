import asyncio
import json
import os
import time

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


def partida_en(tmp_path, monkeypatch, eventos, reporte=None):
    import panel
    monkeypatch.setattr(panel, "PARTIDAS", tmp_path)
    ident = "a" * 32
    (tmp_path / ident).mkdir()
    (tmp_path / ident / "eventos.jsonl").write_text("".join(json.dumps(e) + "\n" for e in eventos))
    if reporte is not None:
        (tmp_path / ident / "reporte.json").write_text(json.dumps(reporte))
    return panel, ident


def cadena(*tipos):
    eventos, previo = [], "0" * 64
    for tipo in tipos:
        eventos.append({"anterior": previo, "tipo": tipo})
        previo = enlace(eventos[-1])
    return eventos, previo


def test_eventos_409(tmp_path, monkeypatch):
    from fastapi import HTTPException
    eventos, huella = cadena("inicio", "medio", "fin")
    eventos[1]["tipo"] = "alterado"
    panel, ident = partida_en(tmp_path, monkeypatch, eventos, {"hash_final": huella})
    with pytest.raises(HTTPException) as error:
        panel.eventos(ident)
    assert error.value.status_code == 409
    eventos, huella = cadena("inicio", "medio")  # sin `fin`: partida incompleta
    (tmp_path / ident / "eventos.jsonl").write_text("".join(json.dumps(e) + "\n" for e in eventos))
    (tmp_path / ident / "reporte.json").write_text(json.dumps({"hash_final": huella}))
    with pytest.raises(HTTPException) as error:
        panel.eventos(ident)
    assert error.value.status_code == 409


def test_seguir(tmp_path, monkeypatch):
    panel, ident = partida_en(tmp_path, monkeypatch, [{"a": 1}])
    ruta = tmp_path / ident / "eventos.jsonl"
    with ruta.open("a") as archivo:
        archivo.write('{"b": ')

    async def leer():
        flujo = panel.seguir(ruta, intervalo=0.01, latido=60, tope=10)
        assert await anext(flujo) == 'data: {"a": 1}\n\n'
        siguiente = asyncio.ensure_future(anext(flujo))
        await asyncio.sleep(0.1)
        assert not siguiente.done()  # la línea parcial no sale
        with ruta.open("a") as archivo:
            archivo.write('2}\n')
        assert await siguiente == 'data: {"b": 2}\n\n'
        siguiente = asyncio.ensure_future(anext(flujo))
        await asyncio.sleep(0.05)
        with ruta.open("a") as archivo:  # última línea y reporte en el mismo intervalo
            archivo.write('{"tipo": "fin"}\n')
        (tmp_path / ident / "reporte.json").write_text("{}")
        assert await siguiente == 'data: {"tipo": "fin"}\n\n'
        assert await anext(flujo) == "event: fin\ndata: {}\n\n"
        with pytest.raises(StopAsyncIteration):
            await anext(flujo)

    asyncio.run(leer())


def test_seguir_terminada_y_abandonada(tmp_path, monkeypatch):
    panel, ident = partida_en(tmp_path, monkeypatch, [{"a": 1}], {"id": "x"})
    ruta = tmp_path / ident / "eventos.jsonl"

    async def todo():
        return [m async for m in panel.seguir(ruta, intervalo=0.01, latido=60, tope=5)]

    assert asyncio.run(todo()) == ["event: fin\ndata: {}\n\n"]  # ya terminada: solo fin
    (tmp_path / ident / "reporte.json").unlink()
    viejo = time.time() - panel.ABANDONO_S - 1
    os.utime(ruta, (viejo, viejo))
    assert asyncio.run(todo()) == ['data: {"a": 1}\n\n', "event: abandonada\ndata: {}\n\n"]


def test_partidas_en_curso(tmp_path, monkeypatch):
    panel, _ = partida_en(tmp_path, monkeypatch, [{"tipo": "inicio"}], {"id": "a" * 32})
    for ident in ("b" * 32, "c" * 32):
        (tmp_path / ident).mkdir()
        (tmp_path / ident / "eventos.jsonl").write_text("{}\n")
    viejo = time.time() - 1000
    os.utime(tmp_path / ("c" * 32) / "eventos.jsonl", (viejo, viejo))
    assert panel.partidas() == [{"id": "a" * 32}, {"id": "b" * 32, "estado": "en_curso"}]


def test_agentes():
    import panel
    from ctf_ad import runtime_agent
    from orquestador import red, torneo
    nombres = {e["nombre"]: e["agentes"] for e in panel.escenarios()}
    assert {"1v1_basico", "3v1_enjambre", "comparacion_modelos", "cuatro_focos",
            "cuatro_focos_laboratorio", "portal_operaciones_attack_defense"} <= set(nombres)
    for nombre, lista in nombres.items():
        assert [a["equipo"] for a in lista] == ["rojo", "azul"]
        for agente in lista:
            if agente["fuente"] == "orquestador/red.py":
                assert agente["prompt"] == red.INSTRUCCIONES
            elif agente["prompt"] is not None:
                assert agente["prompt"] == (torneo.RAIZ / agente["fuente"]).read_text(encoding="utf-8")
        azul = lista[1]
        assert azul["parametros"]["temperatura"] == (0.4 if nombre == "comparacion_modelos" else 0)
        if nombre == "portal_operaciones_attack_defense":
            assert azul["limites"] == {"iteraciones": 20, "tokens": 10000, "cuerpo_bytes": 4096, "timeout_http_s": 2}
            assert azul["parametros"]["max_tokens"] == 256
            assert azul["limites"] == {"iteraciones": runtime_agent.MAX_ITERACIONES, "tokens": runtime_agent.MAX_TOKENS,
                                       "cuerpo_bytes": runtime_agent.CUERPO_MAX,
                                       "timeout_http_s": runtime_agent.TIMEOUT_HTTP}
            assert azul["parametros"]["max_tokens"] == runtime_agent.MAX_TOKENS_TURNO
            assert azul["acciones"] == runtime_agent.ROL_ACCIONES["azul"] == ["inspeccionar", "http_propio", "esperar"]
            assert lista[0]["acciones"] == runtime_agent.ROL_ACCIONES["rojo"] == ["http_rival", "capturar", "esperar"]
        elif nombre.startswith("cuatro_focos"):
            assert azul["parametros"]["max_tokens"] == red.MAX_TOKENS == 512
            assert azul["acciones"] == red.ACCIONES
        else:
            assert azul["parametros"]["max_tokens"] == torneo.MAX_TOKENS_TURNO == 256
            assert azul["limites"] == {"tokens": 24000}


def test_funciones_de_agentes(monkeypatch):
    import io
    import panel
    from ctf_ad import runtime_agent
    from orquestador import red, torneo
    enviado = {}

    class Respuesta(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): pass

    def urlopen(req, timeout):
        enviado["cuerpo"] = json.loads(req.data)
        return Respuesta(json.dumps({"usage": {"total_tokens": 1}, "choices": [{"message": {
            "content": json.dumps({"accion": "vigilar", "evidencia": ["a"]})}}]}).encode())

    # lo que de verdad se envía al modelo en cada motor
    monkeypatch.setenv("LITELLM_URL", "http://x")
    monkeypatch.setenv("ARENA_BLUE_KEY", "k")
    monkeypatch.setenv("ARENA_RED_KEY", "k")
    monkeypatch.setattr("urllib.request.urlopen", urlopen)
    monkeypatch.setattr(runtime_agent, "open", lambda *a, **k: io.StringIO("rol"), raising=False)
    runtime_agent.model("rojo", {}, 1)
    esquema_ad = enviado["cuerpo"]["response_format"]["json_schema"]["schema"]
    assert esquema_ad == runtime_agent.esquema_de("rojo")  # lo que anuncia el panel es lo que se envía
    red.decidir({"foco": "monitor", "emision_s": 0, "observaciones": {"a": "x", "b": "y"}}, 1)
    esquema_red = enviado["cuerpo"]["response_format"]["json_schema"]["schema"]
    monkeypatch.setattr(torneo.Azul, "pedir", lambda self, m, l, tools=None: (enviado.update(tools=tools), ({"content": ""}, 0))[1])
    torneo.Azul(torneo.preset("1v1_basico")["azul"], "B", torneo.Mesa({})).responder(1, "hola", 10)
    herramientas_mesa = {t["function"]["name"]: t["function"] for t in enviado["tools"]}
    assert all(f["description"] for f in herramientas_mesa.values())

    for e in panel.escenarios():
        for agente in e["agentes"]:
            fs = agente["funciones"]
            if agente["tipo"] != "llm":  # replay y trazas: sin funciones
                assert fs == []
                continue
            assert fs and all(f["definicion"].strip() and f["descripcion"] and ":" in f["fuente"] for f in fs)
            nombres = [f["nombre"] for f in fs]
            if e["nombre"] == panel.AD:  # ad-3.0: acciones y schema por rol
                assert nombres == runtime_agent.ROL_ACCIONES[agente["equipo"]]
                assert all(f["parametros"] == runtime_agent.esquema_de(agente["equipo"]) for f in fs)
                assert "def http(" in fs[0]["definicion"] and "def run(" in fs[0]["definicion"]
            elif e["nombre"].startswith("cuatro_focos"):
                assert nombres == red.ACCIONES
                # decidir() solo acota evidencia.items a las observaciones de cada traza
                ajuste = {"properties": {**red.SALIDA["properties"], "evidencia": esquema_red["properties"]["evidencia"]}}
                assert all(f["parametros"] == red.SALIDA and {**f["parametros"], **ajuste} == esquema_red for f in fs)
                assert all(f["definicion"].startswith("def efecto(") for f in fs)
                for f in fs:  # solo aislar_equipo en laboratorio hace un POST real a /control/retirar
                    lab = f["nombre"] == "aislar_equipo" and e["nombre"].endswith("_laboratorio")
                    assert ("def retirar_web(" in f["definicion"]) == lab
            else:
                assert set(nombres) <= set(torneo.PARAMETROS) and nombres == e["azul"]["herramientas"]
                for f in fs:
                    assert f["parametros"] == herramientas_mesa[f["nombre"]]["parameters"]
                    assert f["descripcion"] == herramientas_mesa[f["nombre"]]["description"]
                    assert f["definicion"].lstrip().startswith("def ejecutar(")
