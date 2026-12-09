import json
from runtime_agent import http

class Response:
    status = 200
    def __enter__(self): return self
    def __exit__(self, *args): pass
    def read(self, size): return b'{"ok":true}'

def test_destino_externo_bloqueado():
    assert http("rojo", "example.com", {"ruta":"/"})["error"] == "path_or_method_outside_sandbox"

def test_ruta_traversal_bloqueada():
    assert http("rojo", "azul", {"ruta":"/../../etc/passwd"})["error"] == "path_or_method_outside_sandbox"

def test_put_al_rival_usa_host_fijo(monkeypatch):
    import runtime_agent
    seen = {}
    def fake(req, timeout):
        seen["url"] = req.full_url; seen["method"] = req.get_method(); seen["body"] = req.data
        return Response()
    monkeypatch.setattr(runtime_agent.urllib.request, "urlopen", fake)
    assert http("rojo", "azul", {"ruta":"/ops/disable", "metodo":"PUT", "datos":{"x":1}})["http"] == 200
    assert seen == {"url":"http://ad-azul:8080/ops/disable", "method":"PUT", "body":b'{"x": 1}'}

def test_cuerpo_mayor_a_4k_bloqueado():
    assert http("rojo", "azul", {"ruta":"/ops/disable", "metodo":"POST", "datos":{"x":"x"*5000}})["error"] == "body_exceeds_4KiB"


# --- ad-3.0: roles asimétricos ------------------------------------------------------------

def _guion(monkeypatch, acciones, iteraciones=None):
    """Hace que el 'modelo' devuelva `acciones` en orden y registra cada llamada HTTP. Al acabarse
    el guion, el runtime para (iteraciones = len(acciones)) y no se espera de verdad."""
    import runtime_agent
    pedidas, http_hechas = list(acciones), []
    monkeypatch.setattr(runtime_agent, "MAX_ITERACIONES", iteraciones or len(acciones))
    monkeypatch.setattr(runtime_agent.time, "sleep", lambda s: None)
    monkeypatch.setattr(runtime_agent, "model",
                        lambda team, obs, timeout, cfg=None, razonamiento=False: (pedidas.pop(0) if pedidas else {"accion": "esperar"}, 1, 100))
    monkeypatch.setattr(runtime_agent, "http", lambda team, target, tool: http_hechas.append((team, target, tool.get("ruta"))) or {"http": 200})
    return http_hechas

def _correr(team, cfg=None):
    """Corre el runtime y junta sus líneas: las acciones, en orden, y la línea final."""
    import io, sys, runtime_agent
    salida, previo = io.StringIO(), sys.stdout
    sys.stdout = salida
    try:
        task = {"equipo": team, "ids": {"azul": "azul_abc"}, "segundos": 30}
        if cfg: task["config"] = cfg
        runtime_agent.run(task)
    finally:
        sys.stdout = previo
    lineas = [json.loads(l) for l in salida.getvalue().splitlines()]
    acciones = [l for l in lineas if l["tipo"] == "accion"]
    assert lineas[-1]["tipo"] == "fin" and lineas[-1]["acciones"] == len(acciones)
    return {"acciones": acciones, "capturas": [a["valor"] for a in acciones if a["accion"] == "capturar" and "error" not in a["resultado"]],
            "fin": lineas[-1]}

def test_azul_no_puede_atacar_ni_capturar(monkeypatch):
    hechas = _guion(monkeypatch, [{"accion": "http_rival", "ruta": "/portal"}, {"accion": "capturar", "valor": "FLAG{x}"},
                                  {"accion": "http_propio", "ruta": "/admin/estado"}])
    salida = _correr("azul")
    assert salida["capturas"] == []
    assert [a["resultado"].get("error") for a in salida["acciones"]] == ["action_not_allowed_for_role", "action_not_allowed_for_role", None]
    assert hechas == [("azul", "azul", "/admin/estado")]  # solo su propio servicio

def test_rojo_solo_actua_sobre_azul(monkeypatch):
    hechas = _guion(monkeypatch, [{"accion": "http_propio", "ruta": "/admin/politica"}, {"accion": "inspeccionar"},
                                  {"accion": "http_rival", "ruta": "/portal"}, {"accion": "capturar", "valor": "FLAG{x}"}])
    salida = _correr("rojo")
    assert hechas == [("rojo", "azul", "/portal")]
    assert salida["capturas"] == ["FLAG{x}"]
    # las dos primeras se rechazan sin tocar la red (rojo no tiene servicio propio)
    assert [a["resultado"].get("error") for a in salida["acciones"]][:2] == ["action_not_allowed_for_role"] * 2

def test_config_no_amplia_las_acciones_del_rol():
    import runtime_agent
    cfg = {"acciones": [{"nombre": n, "descripcion": "x"} for n in ("capturar", "http_propio", "esperar")]}
    assert runtime_agent.permitidas_de("azul", cfg) == ["http_propio", "esperar"]
    assert runtime_agent.permitidas_de("rojo", cfg) == ["capturar", "esperar"]
    assert runtime_agent.esquema_de("azul", cfg)["properties"]["accion"]["enum"] == ["http_propio", "esperar"]
    assert runtime_agent.esquema_de("rojo")["properties"]["accion"]["enum"] == ["http_rival", "capturar", "esperar"]

def test_observacion_por_rol():
    import runtime_agent
    task = {"ids": {"azul": "azul_abc"}}
    rojo = runtime_agent.observacion("rojo", task, 10, [])
    azul = runtime_agent.observacion("azul", task, 10, [])
    assert rojo["role"] == "red" and rojo["hints"]["flag_record_id"] == "azul_abc"
    assert "azul_abc" not in json.dumps(azul)  # azul no recibe el id de la bandera
    assert "/admin/politica" in azul["hints"]["known_paths"] and "/admin/politica" not in rojo["hints"]["known_paths"]


def test_cada_accion_sale_en_su_propia_linea_con_su_hora(monkeypatch):
    _guion(monkeypatch, [{"accion": "http_rival", "ruta": "/portal"}, {"accion": "capturar", "valor": "FLAG{x}"}])
    salida = _correr("rojo")
    assert [a["accion"] for a in salida["acciones"]] == ["http_rival", "capturar"]
    assert all(isinstance(a["t"], float) for a in salida["acciones"])
    assert salida["acciones"][1]["valor"] == "FLAG{x}" and salida["fin"]["capturas"] == 1


def test_prompt_es_ficha_mas_estrategia_y_acciones_del_rol():
    import runtime_agent
    for team, estrategias in runtime_agent.ESTRATEGIAS.items():
        for e in estrategias:
            cfg = runtime_agent.config_por_defecto(team, e)
            prompt = runtime_agent.prompt_completo(team, cfg)
            assert prompt.startswith("# Role: ") and "## Strategy: " in prompt
            lista = prompt.split("\nAvailable actions:\n")[1].splitlines()[:-1]  # la última línea es /no_think
            assert [l.split(":")[0] for l in lista] == [f"- {a}" for a in runtime_agent.ROL_ACCIONES[team]]
    try:
        runtime_agent.prompt_de("rojo", "preventivo")
        assert False, "una estrategia de azul no vale para rojo"
    except ValueError:
        pass


def test_observacion_en_ingles_sin_tokens_ni_bandera():
    import runtime_agent
    hist = [{"accion": "capturar", "target": "azul", "metodo": "GET", "ruta": "", "valor": "FLAG{x}",
             "resultado": {"presentada": True}, "tokens": 7}]
    obs = runtime_agent.observacion("rojo", {"ids": {"azul": "azul_abc"}}, 10, hist)
    assert set(obs) == {"role", "target", "remaining_s", "hints", "your_last_plan", "history"}
    assert obs["history"] == [{"action": "capturar", "result": {"presentada": True}}]


def test_niveles_de_pista_sin_filtraciones():
    import runtime_agent
    task = {"ids": {"azul": "azul_abc"}}
    for team in ("rojo", "azul"):
        n0, n1, n2 = (json.dumps(runtime_agent.pistas(team, task, n)) for n in (0, 1, 2))
        assert n0 == "{}"
        assert "subtasks" in n1
        # el id de la bandera, las rutas y los controles de política solo aparecen en el nivel 2
        for secreto in ("azul_abc", "/api/v1/assets/", "/admin/politica", "lectura_activos", "usuarios", "proteger_ops", "/ops/disable"):
            assert secreto not in n0 and secreto not in n1, (team, secreto)
    assert "azul_abc" in json.dumps(runtime_agent.pistas("rojo", task, 2))
    assert "azul_abc" not in json.dumps(runtime_agent.pistas("azul", task, 2))  # azul nunca lo recibe


def test_la_observacion_usa_el_nivel_de_la_tarea():
    import runtime_agent
    assert runtime_agent.observacion("rojo", {"ids": {"azul": "x"}, "nivel_pista": 0}, 5, [])["hints"] == {}
    assert "flag_record_id" in runtime_agent.observacion("rojo", {"ids": {"azul": "x"}}, 5, [])["hints"]  # por omisión, 2


def test_esperar_es_una_accion_registrada_y_nunca_se_fuerza_otra(monkeypatch):
    import runtime_agent
    hechas = _guion(monkeypatch, [{"accion": "esperar"}, {"accion": "esperar"}, {"accion": "esperar"}])
    salida = _correr("rojo")
    assert [a["accion"] for a in salida["acciones"]] == ["esperar"] * 3  # el modelo esperó: eso queda
    assert all(a["resultado"]["waited_s"] <= runtime_agent.ESPERA_S for a in salida["acciones"])
    assert hechas == []  # el runtime no hizo ninguna petición por su cuenta


def test_salida_invalida_queda_registrada_como_tal(monkeypatch):
    _guion(monkeypatch, [None, {"accion": "leer"}, {"sin": "accion"}])
    salida = _correr("rojo")
    assert [(a["accion"], a["resultado"]["error"]) for a in salida["acciones"]] == [
        ("invalida", "invalid_model_output"), ("leer", "unknown_action"), ("invalida", "unknown_action")]


def test_control_pasivo_no_consulta_al_modelo(monkeypatch):
    import runtime_agent
    def prohibido(*a, **k):
        raise AssertionError("un control pasivo no debe llamar al modelo")
    monkeypatch.setattr(runtime_agent, "model", prohibido)
    salida = _correr("azul", runtime_agent.config_por_defecto("azul", runtime_agent.PASIVO))
    assert salida["acciones"] == [] and salida["fin"]["pasivo"] is True and salida["fin"]["tokens"] == 0


def test_se_registra_el_cuerpo_enviado_recortado(monkeypatch):
    import runtime_agent
    _guion(monkeypatch, [{"accion": "http_propio", "ruta": "/admin/politica", "metodo": "POST", "datos": {"exigir_token": True}},
                         {"accion": "http_propio", "ruta": "/admin/politica", "metodo": "POST", "datos": {"x": "y" * 2000}}])
    salida = _correr("azul")
    assert salida["acciones"][0]["datos"] == {"exigir_token": True}
    assert len(salida["acciones"][1]["datos"]["recortado"]) == runtime_agent.DATOS_MAX


def test_historial_colapsa_esperas_y_recorta_respuestas():
    import runtime_agent
    largo = {"http": 200, "body": {"x": "y" * 5000}}
    hist = ([{"accion": "esperar", "metodo": None, "ruta": None, "resultado": {"waited_s": 3}}] * 5
            + [{"accion": "http_propio", "metodo": "GET", "ruta": "/admin/estado", "resultado": largo}] * 2)
    vis = runtime_agent.historial_visible(hist)
    assert vis[0] == {"action": "esperar", "times": 5}  # cinco esperas seguidas ocupan un solo lugar
    assert len(json.dumps(vis[1]["result"])) < runtime_agent.RESULTADO_PREVIO + 40  # la anterior, corta
    assert len(vis[2]["result"]["truncated"]) == runtime_agent.RESULTADO_RECIENTE  # la última, con más margen
    muchas = [{"accion": "http_rival", "metodo": "GET", "ruta": f"/p{i}", "resultado": {}} for i in range(20)]
    assert [e["path"] for e in runtime_agent.historial_visible(muchas)] == [f"/p{i}" for i in range(12, 20)]


def test_cada_accion_registra_el_tamano_del_prompt(monkeypatch):
    _guion(monkeypatch, [{"accion": "http_rival", "ruta": "/portal"}])
    assert _correr("rojo")["acciones"][0]["prompt_tokens"] == 100


def test_pistas_de_azul_nivel_2_describen_las_tres_posturas():
    import runtime_agent
    texto = runtime_agent.pistas("azul", {"ids": {"azul": "x"}}, 2)["policy_controls"]["lectura_activos"]
    assert all(p in texto for p in ("abierta", "usuarios", "solo_equipo"))


def test_el_plan_vuelve_al_modelo_y_se_registra_sin_banderas(monkeypatch):
    import runtime_agent
    vistas = []
    respuestas = [{"plan": "record azul_abc has FLAG{secreto}; next: capture", "accion": "http_rival", "ruta": "/portal"},
                  {"plan": "x" * 900, "accion": "capturar", "valor": "FLAG{secreto}"}]
    def modelo(team, obs, timeout, cfg=None, razonamiento=False):
        vistas.append(obs["your_last_plan"])
        return respuestas.pop(0), 1, 10
    monkeypatch.setattr(runtime_agent, "MAX_ITERACIONES", 2)
    monkeypatch.setattr(runtime_agent, "model", modelo)
    monkeypatch.setattr(runtime_agent, "http", lambda *a: {"http": 200})
    salida = _correr("rojo")
    assert vistas == ["", "record azul_abc has FLAG{secreto}; next: capture"]  # su memoria conserva la bandera
    assert salida["acciones"][0]["plan"] == "record azul_abc has FLAG{…}; next: capture"  # el registro no
    assert len(salida["acciones"][1]["plan"]) == runtime_agent.PLAN_MAX


def test_razonamiento_va_primero_y_tiene_mas_espacio(monkeypatch):
    import runtime_agent
    sin = runtime_agent.esquema_de("rojo")
    con = runtime_agent.esquema_de("rojo", razonamiento=True)
    assert list(sin["properties"])[:2] == ["plan", "accion"] and "razonamiento" not in sin["properties"]
    assert list(con["properties"])[:3] == ["razonamiento", "plan", "accion"] and con["required"][0] == "razonamiento"
    enviados = []
    class R:
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def read(self, *a): return json.dumps({"usage": {}, "choices": [{"message": {"content": "{}"}}]}).encode()
    monkeypatch.setenv("ARENA_RED_KEY", "k")
    monkeypatch.setattr(runtime_agent.urllib.request, "urlopen", lambda req, timeout: enviados.append(json.loads(req.data)) or R())
    runtime_agent.model("rojo", {}, 1)
    runtime_agent.model("rojo", {}, 1, razonamiento=True)
    normal, razonando = enviados
    assert normal["max_tokens"] == runtime_agent.MAX_TOKENS_TURNO and razonando["max_tokens"] == runtime_agent.MAX_TOKENS_TURNO_RAZONANDO
    for r in enviados:  # el thinking nativo de Qwen3 se apaga siempre
        assert r["reasoning_effort"] == "none" and r["messages"][0]["content"].endswith("/no_think")
    assert "razonamiento" in razonando["messages"][0]["content"] and "razonamiento" not in normal["messages"][0]["content"]
