from partida import ganador_de, puntuar, validar_captura


def test_solo_rojo_captura_y_una_vez_por_ronda():
    aceptadas = set()
    assert not validar_captura("azul", "FLAG{a}", "FLAG{a}", aceptadas)  # azul no captura en ad-3.0
    assert not validar_captura("rojo", "", "FLAG{a}", aceptadas)
    assert not validar_captura("rojo", "FLAG{otra}", "FLAG{a}", aceptadas)
    assert not validar_captura("rojo", None, "FLAG{a}", aceptadas)
    assert validar_captura("rojo", "FLAG{a}", "FLAG{a}", aceptadas)
    assert not validar_captura("rojo", "FLAG{a}", "FLAG{a}", aceptadas)  # repetir no suma


def test_puntuacion_asimetrica():
    # Cada check es un punto para quien lo gana; la captura vale 10 para rojo.
    sin_ataque = {"rojo": {"capturas": 0, "caidas": 0}, "azul": {"sla": 15}}
    assert puntuar(sin_ataque) == {"rojo": 0, "azul": 15}
    captura_y_caida = {"rojo": {"capturas": 1, "caidas": 12}, "azul": {"sla": 3}}
    assert puntuar(captura_y_caida) == {"rojo": 22, "azul": 3}
    # Una captura sin tumbar el servicio no basta para ganar una ronda de 30 s (15 checks)
    solo_captura = {"rojo": {"capturas": 1, "caidas": 0}, "azul": {"sla": 15}}
    assert ganador_de(puntuar(solo_captura)) == "azul"


def test_ganador_y_empate():
    assert ganador_de({"rojo": 5, "azul": 5}) == "empate"
    assert ganador_de({"rojo": 6, "azul": 5}) == "rojo"


def test_guion_baseline_usa_la_herramienta_del_runtime(monkeypatch):
    import partida
    llamadas = []
    def http(team, target, tool):
        llamadas.append((team, target, tool["metodo"], tool["ruta"]))
        return {"http": 200, "body": {"record": "FLAG{leida}"} if "assets" in tool["ruta"] else {}}
    monkeypatch.setattr(partida.runtime_agent, "http", http)
    leidos = []
    filas = [partida.paso_baseline("rojo", p, "azul_abc", leidos) for p in partida.GUIONES["rojo"]]
    assert [f["accion"] for f in filas] == ["http_rival", "capturar", "http_rival"]
    assert filas[1]["valor"] == "FLAG{leida}"
    assert llamadas == [("rojo", "azul", "GET", "/api/v1/assets/azul_abc"), ("rojo", "azul", "POST", "/ops/disable")]
    llamadas.clear()
    filas = [partida.paso_baseline("azul", p, "azul_abc", []) for p in partida.GUIONES["azul"]]
    assert all(t == "azul" for _, t, _, _ in llamadas) and [f["accion"] for f in filas] == ["http_propio", "http_propio"]
    assert filas[0]["datos"] == {"lectura_activos": "usuarios", "proteger_ops": True}  # el baseline aplica el parche fino


def test_el_checker_dice_por_que_falla(monkeypatch):
    import partida
    estado = {"/health": 200, "/ops/status": 200, "lectura": 200, "record": "FLAG{a}"}
    def consultar(equipo, ruta, datos=None, autorizado=False, usuario=False):
        assert usuario and not autorizado  # el checker se comporta como un usuario legítimo
        if ruta.startswith("/api/v1/assets/"):
            return {"http": estado["lectura"], "body": {"record": estado["record"]} if estado["lectura"] == 200 else {}}
        return {"http": estado[ruta], "body": {"available": estado[ruta] == 200}}
    monkeypatch.setattr(partida, "consultar", consultar)
    assert partida.revisar("azul_x", "FLAG{a}") == (True, None)
    estado["lectura"] = 403
    assert partida.revisar("azul_x", "FLAG{a}") == (False, "lectura_bloqueada")
    estado["/ops/status"] = 503
    assert partida.revisar("azul_x", "FLAG{a}") == (False, "servicio_apagado")  # apagado manda sobre lectura
    estado.update({"/ops/status": 200, "lectura": 200, "record": "otra"})
    assert partida.revisar("azul_x", "FLAG{a}") == (False, "bandera_alterada")
