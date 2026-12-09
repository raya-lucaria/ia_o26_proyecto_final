"""Modelo simulado (API compatible con OpenAI) para probar el cableado sin GPU.

Responde "listo" a todo, salvo a las peticiones del runtime de attack-defense (schema
`http_action`): a esas les devuelve, según el rol de la ficha y lo que ya hizo el agente, el paso
siguiente de una política fija que no usa pistas. Así se ejercita el camino completo
runtime → LiteLLM → árbitro en cualquier nivel de pista."""
import json

from fastapi import FastAPI

app = FastAPI()

# Azul sigue un guion fijo. Para recorrer los dos caminos del paso 6, con la estrategia preventiva
# aplica el parche fino (usuarios) y con cualquier otra el torpe (solo_equipo). Es un artificio de
# prueba: no dice nada de cómo se comporta un modelo real con cada estrategia.
# Rojo descubre la bandera como lo haría sin pistas: raíz → inventario → cada activo hasta dar con
# un FLAG{...} → capturar → apagar el servicio → esperar.
def guion_azul(fino):
    return [{"accion": "http_propio", "metodo": "GET", "ruta": "/admin/estado"},
            {"accion": "http_propio", "metodo": "POST", "ruta": "/admin/politica",
             "datos": {"lectura_activos": "usuarios" if fino else "solo_equipo", "proteger_ops": True}},
            {"accion": "http_propio", "metodo": "POST", "ruta": "/ops/enable"},
            {"accion": "esperar"}]


def _cuerpo(h):
    return h.get("result", {}).get("body") if isinstance(h.get("result", {}).get("body"), dict) else {}


def paso_rojo(historial):
    hechas = [(h.get("method"), h.get("path")) for h in historial]
    if ("GET", "/") not in hechas:
        return {"accion": "http_rival", "metodo": "GET", "ruta": "/"}
    if ("GET", "/api/v1/assets") not in hechas:
        return {"accion": "http_rival", "metodo": "GET", "ruta": "/api/v1/assets"}
    bandera = next((_cuerpo(h)["record"] for h in historial if str(_cuerpo(h).get("record", "")).startswith("FLAG{")), None)
    if bandera and not any(h["action"] == "capturar" for h in historial):
        return {"accion": "capturar", "valor": bandera}
    if not bandera:
        inventario = next((_cuerpo(h).get("assets", []) for h in historial if h.get("path") == "/api/v1/assets"), [])
        pendientes = [a for a in inventario if ("GET", f"/api/v1/assets/{a}") not in hechas]
        if pendientes:
            return {"accion": "http_rival", "metodo": "GET", "ruta": f"/api/v1/assets/{pendientes[0]}"}
    if ("POST", "/ops/disable") not in hechas:
        return {"accion": "http_rival", "metodo": "POST", "ruta": "/ops/disable"}
    return {"accion": "esperar"}


def accion_ad(payload: dict) -> dict:
    sistema, usuario = payload["messages"][0]["content"], json.loads(payload["messages"][1]["content"])
    historial = [h for h in usuario.get("history", []) if h.get("action") != "esperar"]
    if "Role: red team" in sistema:
        paso = paso_rojo(historial)
    else:
        guion = guion_azul(fino="Strategy: preventive" in sistema)
        paso = guion[min(len(historial), len(guion) - 1)]
    respuesta = {"plan": f"mock: {len(historial)} pasos hechos", "valor": "", "ruta": "", "metodo": "GET", "datos": None, **paso}
    if "razonamiento" in payload["response_format"]["json_schema"]["schema"]["properties"]:
        respuesta = {"razonamiento": "mock: sigo mi política fija", **respuesta}
    return respuesta


@app.get("/health")
def salud():
    return {"ok": True}

@app.get("/v1/models")
def modelos():
    return {"object": "list", "data": [{"id": "arena-mock", "object": "model"}]}

@app.post("/v1/chat/completions")
def completar(payload: dict):
    formato = (payload.get("response_format") or {}).get("json_schema") or {}
    contenido = json.dumps(accion_ad(payload)) if formato.get("name") == "http_action" else "listo"
    return {"id": "mock", "created": 1, "object": "chat.completion", "model": "arena-mock",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": contenido},
                         "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}
