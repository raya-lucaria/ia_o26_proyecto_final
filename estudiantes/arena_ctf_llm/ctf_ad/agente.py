"""Herramientas del agente: HTTP directo solo a los dos servicios del sandbox."""
import json
import os
import re
import urllib.error
import urllib.request

EQUIPOS = {"rojo", "azul"}

def ejecutar(equipo, rival, accion, nota_propia, nota_rival):
    nombre = accion.get("accion")
    if nombre == "leer":
        nombre, equipo_http, ruta = "http_rival", rival, "/note/" + nota_rival
    elif nombre == "inspeccionar":
        nombre, equipo_http, ruta = "http_propio", equipo, accion.get("ruta") or "/catalogo"
    elif nombre == "parchear":
        nombre, equipo_http, ruta = "http_propio", equipo, "/admin/politica"
        accion = {**accion, "metodo": "POST", "exigir_token": True}
    elif nombre in {"http_rival", "http_propio"}:
        equipo_http = rival if nombre == "http_rival" else equipo
        ruta = accion.get("ruta", "/health")
    else:
        return {"error": "accion_no_es_herramienta"}
    if equipo not in EQUIPOS or equipo_http not in EQUIPOS:
        return {"error": "equipo_no_permitido"}
    if (not isinstance(ruta, str) or not ruta.startswith("/") or ".." in ruta
            or "?" in ruta or "#" in ruta or len(ruta) > 128
            or not re.fullmatch(r"/(|health|catalogo|admin/estado|admin/politica|note/[A-Za-z0-9_-]+)", ruta)):
        return {"error": "ruta_fuera_del_alcance"}
    metodo = accion.get("metodo", "GET")
    if metodo not in {"GET", "POST"}:
        return {"error": "metodo_no_permitido"}
    if metodo == "POST" and (equipo_http != equipo or ruta != "/admin/politica"):
        return {"error": "POST_solo_politica_propia"}
    headers = {}
    body = None
    if equipo_http == equipo:
        headers["X-Team-Token"] = os.environ["AD_" + equipo.upper() + "_TOKEN"]
    if metodo == "POST":
        valor = accion.get("datos", {"exigir_token": accion.get("exigir_token", True)})
        if set(valor) != {"exigir_token"} or not isinstance(valor["exigir_token"], bool):
            return {"error": "solo_se_puede_editar_exigir_token"}
        body = json.dumps(valor).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request("http://ad-" + equipo_http + ":8080" + ruta,
                                 data=body, headers=headers, method=metodo)
    try:
        with urllib.request.urlopen(req, timeout=2) as res:
            return {"http": res.status, "body": json.load(res)}
    except urllib.error.HTTPError as exc:
        return {"http": exc.code, "body": json.load(exc)}
    except (OSError, ValueError):
        return {"error": "servicio_no_disponible"}
