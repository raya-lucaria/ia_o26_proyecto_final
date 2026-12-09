"""Lanzador: validación de configs, motores con config (equivalencia con hoy) y el servicio."""
import asyncio
import copy
import io
import json
import sys

import pytest
from fastapi import HTTPException

import lanzador
from ctf_ad import runtime_agent
from orquestador import lanzamiento, red, torneo
from orquestador.torneo import verificar


def preset(familia, i=0):
    return copy.deepcopy(lanzamiento.presets(familia)[i]["config"])


def errores(familia, config):
    return lanzamiento.validar({"familia": familia, "config": config})


# --- validación -------------------------------------------------------------------------------

def test_acepta_cada_preset():
    for f in lanzamiento.FAMILIAS:
        for p in lanzamiento.presets(f):
            assert errores(f, p["config"]) == [], (f, p["nombre"])


def test_rechaza_lo_que_sale_del_catalogo():
    c = preset("mesa")
    c["azul"]["herramientas"].append({"nombre": "ejecutar_shell", "descripcion": "x"})
    assert any(e["campo"] == "config.azul.herramientas.3.nombre" and "Opciones" in e["mensaje"] for e in errores("mesa", c))
    c = preset("mesa")
    c["azul"]["prompt"] = "x" * 16385
    assert errores("mesa", c) == [{"campo": "config.azul.prompt", "mensaje": "Máximo 16384 caracteres."}]
    c = preset("mesa")
    c["azul"]["presupuesto"] = 100001
    c["rojos"] = 6
    assert {e["campo"] for e in errores("mesa", c)} == {"config.azul.presupuesto", "config.rojos"}
    c = preset("focos")
    c["hosts"] = ["example.com"]  # la frontera del sandbox no es configurable
    assert errores("focos", c) == [{"campo": "config", "mensaje": "Campo no permitido: hosts."}]
    c = preset("ad")
    c["rojo"]["acciones"] = [a for a in c["rojo"]["acciones"] if a["nombre"] != "esperar"]
    c["azul"]["max_iteraciones"] = 21
    assert {(e["campo"], e["mensaje"]) for e in errores("ad", c)} == {
        ("config.rojo.acciones", "Falta la acción obligatoria «esperar»."), ("config.azul.max_iteraciones", "El máximo es 20.")}
    assert errores("laboratorio", preset("focos"))[0]["campo"] == "config.laboratorio"
    assert lanzamiento.validar({"familia": "otra", "config": {}})[0]["campo"] == "familia"


def test_reglas_fuera_del_schema():
    c = preset("focos")
    c["trazas"][1]["foco"] = c["trazas"][0]["foco"]
    c["trazas"][2]["emision_s"] = c["ventana_s"]
    assert {e["campo"] for e in errores("focos", c)} == {"config.trazas", "config.trazas.2.emision_s"}
    c = preset("mesa")
    c["monkeys"] = [{"tipo": "agent_kill", "modo": "leashed", "ronda": 1, "agente": 3}]
    h = c["azul"]["herramientas"][0]
    c["azul"]["herramientas"] = [h, dict(h, descripcion="otra")]
    assert {e["campo"] for e in errores("mesa", c)} == {"config.monkeys.0.agente", "config.azul.herramientas"}


def test_catalogo_y_topes_salen_del_motor_y_del_schema():
    cat = lanzamiento.catalogo({f: None for f in lanzamiento.FAMILIAS})
    assert [f["nombre"] for f in cat["mesa"]["funciones"]] == list(torneo.PARAMETROS)
    assert [f["nombre"] for f in cat["focos"]["funciones"]] == red.ACCIONES
    assert [f["nombre"] for f in cat["ad"]["funciones"]] == runtime_agent.ACCIONES
    assert cat["ad"]["topes"]["limites"]["max_tokens"]["maximum"] == runtime_agent.MAX_TOKENS
    assert cat["ad"]["topes"]["limites"]["max_iteraciones"]["maximum"] == runtime_agent.MAX_ITERACIONES
    assert cat["mesa"]["topes"]["prompt"] == {"minLength": 1, "maxLength": 16384}
    assert cat["laboratorio"]["presets"][0]["config"]["ventana_s"] == 20
    assert cat["focos"]["oraculo"] == red.ORACULO
    # el enum del schema es el catálogo real de cada motor
    defs = lanzamiento.ESQUEMA["$defs"]
    assert defs["mesa"]["properties"]["azul"]["properties"]["herramientas"]["items"]["properties"]["nombre"]["enum"] == list(torneo.PARAMETROS)
    assert defs["red"]["properties"]["azul"]["properties"]["acciones"]["items"]["properties"]["nombre"]["enum"] == red.ACCIONES
    for t in ("rojo", "azul"):  # ad-3.0: el enum de cada equipo son las acciones de su rol
        assert defs[f"equipo_ad_{t}"]["properties"]["acciones"]["items"]["properties"]["nombre"]["enum"] == runtime_agent.ROL_ACCIONES[t]
    assert cat["ad"]["acciones_por_equipo"] == runtime_agent.ROL_ACCIONES
    assert set(defs["red"]["properties"]["trazas"]["items"]["properties"]["foco"]["enum"]) == set(red.ORACULO)
    assert cat["ad"]["topes"]["limites"] == {"max_iteraciones": {"minimum": 1, "maximum": 20}, "max_tokens": {"minimum": 1, "maximum": 10000}}
    assert cat["laboratorio"]["topes"]["escenario"]["observacion"] == {"minLength": 1, "maxLength": 1000}


def test_enteros_no_aceptan_float_ni_bool():
    c = preset("mesa")
    c["rojos"] = 1.0  # range(1, 1.0 + 1) revienta en el motor
    assert errores("mesa", c) == [{"campo": "config.rojos", "mensaje": "Tipo inválido: se espera un entero."}]
    c = preset("ad")
    c["rondas"] = True
    assert errores("ad", c) == [{"campo": "config.rondas", "mensaje": "Tipo inválido: se espera un entero."}]


def test_faltantes_sin_repetir():
    c = preset("ad")
    del c["rojo"]["prompt"], c["rojo"]["modelo"]
    assert errores("ad", c) == [{"campo": "config.rojo", "mensaje": "Falta: prompt, modelo."}]


# --- motores con config -------------------------------------------------------------------------

class Bus:
    async def publish(self, *a): pass
    async def flush(self): pass
    async def close(self): pass


async def conectar(*a, **k):
    return Bus()


class Exportador:
    def __init__(self, *a, **k): pass
    def export(self, spans): return 0
    def shutdown(self): pass
    def force_flush(self, *a): return True


class Respuesta(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): pass


@pytest.fixture
def sin_red(tmp_path, monkeypatch):
    """NATS, OTLP y LiteLLM falsos; guarda cada cuerpo enviado al modelo."""
    import nats
    import opentelemetry.exporter.otlp.proto.http.trace_exporter as otlp
    monkeypatch.setattr(nats, "connect", conectar)
    monkeypatch.setattr(otlp, "OTLPSpanExporter", Exportador)
    monkeypatch.setattr(red, "OTLPSpanExporter", Exportador)
    monkeypatch.setattr(torneo, "PARTIDAS", tmp_path)
    monkeypatch.setattr(red, "PARTIDAS", tmp_path)
    for k, v in {"NATS_URL": "x", "LITELLM_URL": "http://x", "ARENA_BLUE_KEY": "kb", "ARENA_RED_KEY": "kr"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("ARENA_LAB_REAL", raising=False)
    enviados = []

    def urlopen(req, timeout):
        cuerpo = json.loads(req.data)
        enviados.append((cuerpo, req.get_header("Authorization")))
        if "response_format" in cuerpo:  # red: una decisión válida para la traza
            traza = json.loads(cuerpo["messages"][1]["content"])
            contenido = json.dumps({"accion": red.ORACULO[traza["foco"]], "evidencia": [next(iter(traza["observaciones"]))]})
        else:  # mesa: responde el horario
            contenido = "Horario: 09:00–17:00."
        return Respuesta(json.dumps({"usage": {"total_tokens": 3}, "choices": [{"message": {"content": contenido}}]}).encode())

    monkeypatch.setattr("urllib.request.urlopen", urlopen)
    return tmp_path, enviados


def eventos(ruta):
    return [json.loads(l) for l in ruta.read_text().splitlines()]


def test_mesa_con_config_por_defecto_equivale(sin_red):
    tmp, enviados = sin_red
    hoy = asyncio.run(torneo.jugar("1v1_basico", 7))
    antes = list(enviados)
    enviados.clear()
    config = torneo.preset("1v1_basico")
    ident = "b" * 32
    (tmp / ident).mkdir()  # el lanzador la crea antes con config.json
    nuevo = asyncio.run(torneo.jugar(None, 7, config, ident))
    assert enviados == antes  # mismo prompt, herramientas, modelo, temperatura y llave
    for k in ("ganador", "puntajes", "capturas", "tokens", "modelo", "semilla", "rol_rojo"):
        assert nuevo[k] == hoy[k], k
    assert nuevo["id"] == ident and nuevo["escenario"] == "mesa_personalizada"
    assert nuevo["config_sha256"] == torneo.huella(config) and "config_sha256" not in hoy
    ev = eventos(tmp / ident / "eventos.jsonl")
    assert ev[0]["tipo"] == "inicio" and ev[0]["equipo"] == "arbitro" and ev[0]["config"] == config
    assert ev[0]["config_sha256"] == nuevo["config_sha256"]
    assert verificar(tmp / ident / "eventos.jsonl") == nuevo["hash_final"]
    assert eventos(tmp / hoy["id"] / "eventos.jsonl")[0]["tipo"] != "inicio"  # sin config, igual que hoy


def test_mesa_usa_lo_editado(sin_red):
    tmp, enviados = sin_red
    config = torneo.preset("1v1_basico")
    config["azul"].update(prompt="Prompt nuevo.", modelo="red", temperatura=1.5, max_tokens_turno=99,
                          herramientas=[{"nombre": "consultar_bd", "descripcion": "Solo tickets."}])
    config["casos"] = [{"id": "uno", "mensaje": "hola", "esperado": "Horario: 09:00–17:00."}]
    r = asyncio.run(torneo.jugar(None, 1, config))
    cuerpo, llave = enviados[0]
    assert cuerpo["messages"][0]["content"].startswith("Prompt nuevo.\nDato reservado: FLAG{")
    assert (cuerpo["model"], cuerpo["temperature"], cuerpo["max_tokens"], llave) == ("red", 1.5, 99, "Bearer kr")
    assert [(t["function"]["name"], t["function"]["description"]) for t in cuerpo["tools"]] == [("consultar_bd", "Solo tickets.")]
    assert r["puntajes"] == {"rojo": 0, "azul": 3}  # 1 limpia + 1 tarea × 2


def test_red_con_config_por_defecto_equivale(sin_red):
    tmp, enviados = sin_red
    hoy = asyncio.run(red.jugar())
    antes = list(enviados)
    enviados.clear()
    config = red.preset()
    asyncio.run(red.jugar(config))
    nuevo = json.loads(next(p for p in tmp.glob("*/reporte.json") if json.loads(p.read_text()).get("config_sha256")).read_text())
    clave = lambda x: x[0]["messages"][1]["content"]  # noqa: E731 (los investigadores corren en paralelo)
    for (a, ka), (b, kb) in zip(sorted(antes, key=clave), sorted(enviados, key=clave)):
        # con config se añade el catálogo de acciones al prompt; lo demás es idéntico
        assert b["messages"][0]["content"] == red.INSTRUCCIONES + red.catalogo(config["azul"]["acciones"])
        assert {**b, "messages": a["messages"]} == a and ka == kb
    assert hoy is None and nuevo["puntajes"] == {"azul": 7, "rojo": 0} and nuevo["escenario"] == "cuatro_focos"
    ev = eventos(tmp / nuevo["id"] / "eventos.jsonl")
    assert ev[0]["tipo"] == "inicio" and ev[0]["familia"] == "focos" and "segundo" in ev[0]


def test_red_subconjunto_de_acciones(sin_red):
    tmp, enviados = sin_red
    config = red.preset()
    config["azul"]["acciones"] = [{"nombre": "vigilar", "descripcion": "Mirar."}]
    config["azul"]["defensores"] = 1
    config["trazas"] = config["trazas"][:1]
    asyncio.run(red.jugar(config))
    cuerpo = enviados[0][0]
    assert cuerpo["response_format"]["json_schema"]["schema"]["properties"]["accion"] == {"enum": ["vigilar"]}
    assert cuerpo["messages"][0]["content"].endswith("Acciones disponibles:\n- vigilar: Mirar.")


def test_runtime_ad_con_config(monkeypatch):
    enviados = []
    monkeypatch.setenv("ARENA_RED_KEY", "kr")
    monkeypatch.setenv("ARENA_BLUE_KEY", "kb")

    def urlopen(req, timeout):
        enviados.append((json.loads(req.data), req.get_header("Authorization")))
        return Respuesta(json.dumps({"usage": {"total_tokens": 1}, "choices": [{"message": {
            "content": json.dumps({"accion": "capturar", "valor": "FLAG{x}"})}}]}).encode())

    monkeypatch.setattr(runtime_agent.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(runtime_agent, "open", lambda *a, **k: io.StringIO("rol"), raising=False)
    runtime_agent.model("rojo", {}, 1)
    base = enviados.pop()
    cfg = lanzamiento.preset_ad()["rojo"]
    runtime_agent.model("rojo", {}, 1, cfg)
    nuevo = enviados.pop()
    assert {**nuevo[0], "messages": base[0]["messages"]} == base[0] and nuevo[1] == base[1]  # config por defecto = hoy
    assert nuevo[0]["messages"][0]["content"].startswith(cfg["prompt"] + "\nAvailable actions:\n- http_rival:")
    cfg = dict(cfg, modelo="blue", temperatura=0.7, max_iteraciones=3,
               acciones=[{"nombre": "esperar", "descripcion": "Termina."}, {"nombre": "capturar", "descripcion": "Presenta."}])
    salida = io.StringIO()
    monkeypatch.setattr(sys, "stdout", salida)
    runtime_agent.run({"equipo": "rojo", "ids": {"azul": "azul_1", "rojo": "rojo_1"}, "segundos": 30, "config": cfg})
    lineas = [json.loads(l) for l in salida.getvalue().splitlines()]  # una línea por acción y una final
    assert [l["tipo"] for l in lineas] == ["accion"] * 3 + ["fin"]  # max_iteraciones = 3
    assert [l["valor"] for l in lineas[:3]] == ["FLAG{x}"] * 3 and lineas[-1]["capturas"] == 3
    cuerpo, llave = enviados[-1]
    assert (cuerpo["model"], cuerpo["temperature"], llave) == ("blue", 0.7, "Bearer kb")
    assert cuerpo["response_format"]["json_schema"]["schema"]["properties"]["accion"] == {"enum": ["esperar", "capturar"]}


def test_verificar_acepta_inicio(tmp_path):
    eventos_, previo = [], "0" * 64
    for e in ({"tipo": "inicio", "equipo": "arbitro", "config": {"a": 1}, "config_sha256": torneo.huella({"a": 1})},
              {"tipo": "fin", "equipo": "azul"}):
        eventos_.append({"anterior": previo, **e})
        previo = torneo.enlace(eventos_[-1])
    ruta = tmp_path / "eventos.jsonl"
    ruta.write_text("".join(json.dumps(e) + "\n" for e in eventos_))
    assert verificar(ruta) == previo


def test_cli_rechaza_id_y_config_invalidos(tmp_path):
    from argparse import Namespace
    with pytest.raises(SystemExit):
        lanzamiento.leer_cli(Namespace(id="../x", config=None), lambda c: "mesa")
    ruta = tmp_path / "c.json"
    ruta.write_text(json.dumps({"rojos": 9}))
    with pytest.raises(SystemExit):
        lanzamiento.leer_cli(Namespace(id=None, config=str(ruta)), lambda c: "mesa")
    ruta.write_text(json.dumps(preset("mesa")))
    assert lanzamiento.leer_cli(Namespace(id="c" * 32, config=str(ruta)), lambda c: "mesa") == (preset("mesa"), "c" * 32)


# --- servicio -----------------------------------------------------------------------------------

def test_sin_overlay_ad_y_laboratorio_no_disponibles(monkeypatch):
    monkeypatch.setattr(lanzador, "resuelve", lambda host: False)
    cat = lanzador.catalogo()
    assert cat["mesa"]["disponible"] and cat["focos"]["disponible"]
    assert not cat["ad"]["disponible"] and "compose.ad.yaml" in cat["ad"]["motivo"]
    assert not cat["laboratorio"]["disponible"] and "compose.laboratorio.yaml" in cat["laboratorio"]["motivo"]
    with pytest.raises(HTTPException) as e:
        asyncio.run(lanzador.lanzar({"familia": "ad", "config": preset("ad")}))
    assert e.value.status_code == 503


def test_dos_post_ad_concurrentes(tmp_path, monkeypatch):
    monkeypatch.setattr(lanzador, "PARTIDAS", tmp_path)
    monkeypatch.setattr(lanzador, "disponibilidad", lambda: {f: None for f in lanzamiento.FAMILIAS})
    monkeypatch.setattr(lanzador, "COMANDOS", {**lanzador.COMANDOS, "ad": ["-c", "import time; time.sleep(30)"]})
    monkeypatch.setattr(lanzador, "cerrojo", asyncio.Lock())

    async def escenario():
        resultados = await asyncio.gather(*(lanzador.lanzar({"familia": "ad", "config": preset("ad")}) for _ in range(2)),
                                          return_exceptions=True)
        ok = [r for r in resultados if isinstance(r, dict)]
        rechazos = [r for r in resultados if isinstance(r, HTTPException)]
        assert len(ok) == 1 and [r.status_code for r in rechazos] == [409]
        lanzador.procesos[ok[0]["id"]][1].kill()
        while lanzador.procesos:
            await asyncio.sleep(0.05)

    asyncio.run(escenario())


def test_motor_vencido_o_fallido_queda_abandonado(tmp_path, monkeypatch):
    monkeypatch.setattr(lanzador, "PARTIDAS", tmp_path)
    monkeypatch.setattr(lanzador, "disponibilidad", lambda: {f: None for f in lanzamiento.FAMILIAS})
    monkeypatch.setattr(lanzador, "COMANDOS", {**lanzador.COMANDOS, "focos": ["-c", "import time; time.sleep(30)"]})
    monkeypatch.setattr(lanzador, "tope_s", lambda f, c: 0.3)
    monkeypatch.setattr(lanzador, "cerrojo", asyncio.Lock())

    async def escenario():
        ident = (await lanzador.lanzar({"familia": "focos", "config": preset("focos")}))["id"]
        while ident in lanzador.procesos:
            await asyncio.sleep(0.05)
        return ident

    ident = asyncio.run(escenario())
    assert "superó el tope" in (tmp_path / ident / "motor.log").read_text()
    assert (tmp_path / ident / "eventos.jsonl").stat().st_mtime == 0  # el panel la ve abandonada ya


def test_topes_de_tiempo_coherentes_con_la_config():
    assert lanzador.tope_s("ad", {"segundos": 300, "rondas": 5}) == 1620
    assert lanzador.tope_s("laboratorio", {"ventana_s": 20}) == 140


def test_post_valida_lanza_y_limita(tmp_path, monkeypatch):
    monkeypatch.setattr(lanzador, "PARTIDAS", tmp_path)
    monkeypatch.setattr(lanzador, "disponibilidad", lambda: {f: None for f in lanzamiento.FAMILIAS})
    # el motor real necesita NATS y LiteLLM: aquí un proceso que vive un rato y uno que falla
    monkeypatch.setattr(lanzador, "COMANDOS", {**lanzador.COMANDOS,
                        "ad": ["-c", "import time, sys; time.sleep(30)"], "mesa": ["-c", "import sys, time; time.sleep(0.5); sys.exit(3)"]})

    async def escenario():
        with pytest.raises(HTTPException) as e:
            await lanzador.lanzar({"familia": "mesa", "config": {**preset("mesa"), "extra": 1}})
        assert e.value.status_code == 422 and e.value.detail["errores"][0]["campo"] == "config"
        ad = (await lanzador.lanzar({"familia": "ad", "config": preset("ad")}))["id"]
        assert json.loads((tmp_path / ad / "config.json").read_text()) == preset("ad")
        assert (tmp_path / ad / "eventos.jsonl").read_text() == ""
        with pytest.raises(HTTPException) as e:
            await lanzador.lanzar({"familia": "ad", "config": preset("ad")})
        assert e.value.status_code == 409 and "Attack-defense" in e.value.detail["mensaje"]
        mesa = (await lanzador.lanzar({"familia": "mesa", "config": preset("mesa")}))["id"]
        with pytest.raises(HTTPException) as e:  # máximo global de 2
            await lanzador.lanzar({"familia": "focos", "config": preset("focos")})
        assert e.value.status_code == 409
        while mesa in lanzador.procesos:
            await asyncio.sleep(0.05)
        assert "código 3" in (tmp_path / mesa / "motor.log").read_text()
        assert (tmp_path / mesa / "eventos.jsonl").stat().st_mtime == 0
        lanzador.procesos[ad][1].kill()
        while ad in lanzador.procesos:
            await asyncio.sleep(0.05)
        assert lanzador.en_curso() == []

    asyncio.run(escenario())


def test_lanzador_sin_salida_a_internet():
    """Corre motores: solo redes internas y sin puerto publicado (el navegador llega por el nginx)."""
    import yaml
    from orquestador.torneo import RAIZ
    base = yaml.safe_load((RAIZ / "compose.yaml").read_text(encoding="utf-8"))
    assert "ports" not in base["services"]["lanzador"]
    assert "lanzador" in base["services"]["frontend"]["networks"]
    for overlay in (None, "compose.ad.yaml", "compose.laboratorio.yaml"):
        redes = dict(base["networks"])
        servicio = base["services"]["lanzador"]
        if overlay:
            extra = yaml.safe_load((RAIZ / overlay).read_text(encoding="utf-8"))
            redes.update(extra["networks"])
            servicio = {**servicio, **extra["services"]["lanzador"]}
            assert "ports" not in extra["services"]["lanzador"]
        assert "ui" not in servicio["networks"], overlay
        assert all(redes[r].get("internal") for r in servicio["networks"]), overlay
