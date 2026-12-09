import json
from runtime_agent import http

class Response:
    status = 200
    def __enter__(self): return self
    def __exit__(self, *args): pass
    def read(self, size): return b'{"ok":true}'

def test_destino_externo_bloqueado():
    assert http("rojo", "example.com", {"ruta":"/"})["error"] == "destino_metodo_o_ruta_fuera_del_sandbox"

def test_ruta_traversal_bloqueada():
    assert http("rojo", "azul", {"ruta":"/../../etc/passwd"})["error"] == "destino_metodo_o_ruta_fuera_del_sandbox"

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
    assert http("rojo", "azul", {"ruta":"/ops/disable", "metodo":"POST", "datos":{"x":"x"*5000}})["error"] == "cuerpo_excede_4KiB"
