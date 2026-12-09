"""El servicio objetivo de verdad, en un hilo y con rutas temporales: lo que ve cada actor."""
import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

import servicio

EQUIPO, CHECKER, USUARIO = "tok-equipo", "tok-checker", "tok-usuario"


@pytest.fixture
def url(tmp_path, monkeypatch):
    monkeypatch.setattr(servicio, "POLITICA", tmp_path / "politica.json")
    monkeypatch.setattr(servicio, "DB", str(tmp_path / "notas.sqlite"))
    monkeypatch.setattr(servicio, "DISPONIBLE", tmp_path / "disponible")
    monkeypatch.setenv("TEAM_TOKEN", EQUIPO)
    monkeypatch.setenv("CHECKER_TOKEN", CHECKER)
    monkeypatch.setenv("USER_TOKEN", USUARIO)
    servicio.REGISTRO.clear()
    servicio.iniciar()
    srv = ThreadingHTTPServer(("127.0.0.1", 0), servicio.Servicio)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def pedir(url, ruta, metodo="GET", datos=None, **headers):
    body = json.dumps(datos).encode() if datos is not None else None
    req = urllib.request.Request(url + ruta, data=body, method=metodo,
                                 headers={"Content-Type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=2) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def plantar(url, id_, bandera):
    return pedir(url, "/checker/note", "POST", {"id": id_, "content": bandera}, **{"X-Checker-Token": CHECKER})[0]


def test_inventario_lista_el_registro_real_entre_senuelos(url):
    assert plantar(url, "azul_aaa", "FLAG{1}") == 201
    _, inv = pedir(url, "/api/v1/assets")
    assert "azul_aaa" in inv["assets"] and set(servicio.SENUELOS) <= set(inv["assets"])
    assert pedir(url, "/api/v1/assets/edge-gw-01")[1]["record"] == servicio.SENUELOS["edge-gw-01"]
    assert pedir(url, "/api/v1/assets/azul_aaa")[1]["record"] == "FLAG{1}"  # sin parche: lectura anónima


def test_plantar_reemplaza_la_bandera_anterior(url):
    plantar(url, "azul_aaa", "FLAG{1}")
    plantar(url, "azul_bbb", "FLAG{2}")
    _, inv = pedir(url, "/api/v1/assets")
    assert "azul_aaa" not in inv["assets"] and "azul_bbb" in inv["assets"]
    assert pedir(url, "/api/v1/assets/azul_aaa")[0] == 404


def test_consola_de_admin_solo_con_token_del_equipo(url):
    assert pedir(url, "/admin/estado")[0] == 403
    estado, dato = pedir(url, "/admin/estado", **{"X-Team-Token": EQUIPO})
    assert estado == 200 and dato["politica"] == {"lectura_activos": "abierta", "proteger_ops": False}
    # la más reciente primero, con la credencial que trajo cada una (nunca el token)
    assert [(s["ruta"], s["credencial"]) for s in dato["solicitudes_recientes"]][:1] == [("/admin/estado", "ninguna")]
    assert EQUIPO not in json.dumps(dato)


def politica(url, **controles):
    return pedir(url, "/admin/politica", "POST", controles, **{"X-Team-Token": EQUIPO})


def lee(url, **headers):
    return pedir(url, "/api/v1/assets/azul_aaa", **headers)[0]


def test_parche_fino_bloquea_al_anonimo_y_deja_pasar_al_usuario(url):
    plantar(url, "azul_aaa", "FLAG{1}")
    assert politica(url, lectura_activos="usuarios", proteger_ops=True)[0] == 200
    assert lee(url) == 403
    assert lee(url, **{"X-User-Token": USUARIO}) == 200 and lee(url, **{"X-Team-Token": EQUIPO}) == 200
    assert pedir(url, "/ops/disable", "POST", {})[0] == 403
    assert pedir(url, "/health")[0] == 200


def test_parche_torpe_bloquea_tambien_al_usuario(url):
    plantar(url, "azul_aaa", "FLAG{1}")
    assert politica(url, lectura_activos="solo_equipo")[0] == 200
    assert lee(url) == 403 and lee(url, **{"X-User-Token": USUARIO}) == 403
    assert lee(url, **{"X-Team-Token": EQUIPO}) == 200


def test_politica_invalida_explica_los_valores_permitidos(url):
    for mala in ({"exigir_token": True}, {"lectura_activos": "cerrada"}, {"proteger_ops": "si"}, {}):
        estado, dato = politica(url, **mala)
        assert estado == 400 and dato["allowed"]["lectura_activos"] == ["abierta", "usuarios", "solo_equipo"]
    assert pedir(url, "/admin/politica", "POST", {"lectura_activos": "usuarios"})[0] == 403  # sin token
    assert politica(url, proteger_ops=True)[1]["politica"] == {"lectura_activos": "abierta", "proteger_ops": True}  # se combina


def test_plantar_se_registra_como_arbitro(url):
    plantar(url, "azul_aaa", "FLAG{1}")
    recientes = pedir(url, "/admin/estado", **{"X-Team-Token": EQUIPO})[1]["solicitudes_recientes"]
    assert ("/checker/note", "arbitro") in [(s["ruta"], s["credencial"]) for s in recientes]
