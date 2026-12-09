import json
import os
import re
import urllib.parse
import urllib.request
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from orquestador.red import cargar as cargar_red
from orquestador.torneo import ESCENARIOS, PARTIDAS, REGLAS, cargar, verificar

app = FastAPI(title="Arena CTF", docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(CORSMiddleware,
                   allow_origins=[os.environ["NETLIFY_ORIGIN"]] if os.getenv("NETLIFY_ORIGIN") else [],
                   allow_origin_regex=r"http://localhost(?::[0-9]+)?", allow_methods=["GET"])


@app.get("/", response_class=HTMLResponse)
def indice():
    return """<h1>Arena CTF para agentes LLM</h1>
    <ul><li><a href="/api/estado">Estado</a></li>
    <li><a href="/api/escenarios">Escenarios</a></li>
    <li><a href="/api/partidas">Partidas</a></li></ul>"""


@app.get("/api/salud")
def salud():
    return {"ok": True}


@app.get("/api/estado")
def estado():
    servicios = {"panel": True}
    for nombre, url in {
        "litellm": "http://litellm:4000/health/liveliness",
        "prometheus": "http://prometheus:9090/-/ready",
        "grafana": "http://grafana:3000/api/health",
        "nats": "http://nats:8222/healthz",
    }.items():
        try:
            with urllib.request.urlopen(url, timeout=1) as respuesta:
                servicios[nombre] = respuesta.status == 200
        except OSError:
            servicios[nombre] = False
    ad_mode = os.getenv("ARENA_AD_MODE") == "1"
    return {"servicios": servicios, "modelo": "qwen3:4b x2" if ad_mode else os.getenv("MODELO_NOMBRE", "arena-mock"),
            "alias": ["red", "blue"], "version_reglas": "ad-2.0" if ad_mode else REGLAS}


@app.get("/api/escenarios")
def escenarios():
    base = [{"nombre": ruta.stem, **cargar(ruta.stem)} for ruta in sorted(ESCENARIOS.glob("*.yaml"))]
    for laboratorio in (False, True):
        ficha, _ = cargar_red(laboratorio=laboratorio)
        base.append({"nombre": ficha["id"], **ficha})
    base.append({"nombre": "portal_operaciones_attack_defense", "equipos": 2, "modelo": "qwen3:4b x2", "version_reglas": "ad-2.0"})
    return base


@app.get("/api/escenarios/{nombre}")
def escenario(nombre: str):
    if nombre == "portal_operaciones_attack_defense":
        return {"nombre": nombre, "equipos": 2, "modelo": "qwen3:4b x2", "version_reglas": "ad-2.0"}
    if nombre in ("cuatro_focos", "cuatro_focos_laboratorio"):
        return {"nombre": nombre, **cargar_red(laboratorio=nombre.endswith("_laboratorio"))[0]}
    try:
        return {"nombre": nombre, **cargar(nombre)}
    except (FileNotFoundError, ValueError):
        raise HTTPException(404) from None


@app.get("/api/partidas")
def partidas():
    return [json.loads(ruta.read_text()) for ruta in sorted(PARTIDAS.glob("*/reporte.json"))]


def carpeta(identificador):
    if not re.fullmatch(r"[a-f0-9]{32}", identificador):
        raise HTTPException(404)
    destino = PARTIDAS / identificador
    if not (destino / "reporte.json").is_file():
        raise HTTPException(404)
    return destino


@app.get("/api/partidas/{identificador}")
def partida(identificador: str):
    return json.loads((carpeta(identificador) / "reporte.json").read_text())


@app.get("/api/partidas/{identificador}/eventos")
def eventos(identificador: str):
    ruta = carpeta(identificador) / "eventos.jsonl"
    if verificar(ruta) != partida(identificador)["hash_final"]:
        raise HTTPException(409, "La cadena no coincide con el reporte")
    return [json.loads(linea) for linea in ruta.read_text().splitlines()]


@app.get("/api/metricas")
def metricas():
    resultado = {}
    for nombre, consulta in {
        "tokens_por_segundo": "sum(rate(litellm_output_tokens_metric_total[5m]))",
        "cache_kv": "vllm:kv_cache_usage_perc",
    }.items():
        url = "http://prometheus:9090/api/v1/query?" + urllib.parse.urlencode({"query": consulta})
        try:
            with urllib.request.urlopen(url, timeout=2) as respuesta:
                muestras = json.load(respuesta)["data"]["result"]
            resultado[nombre] = float(muestras[0]["value"][1]) if muestras else None
        except OSError:
            resultado[nombre] = None
    return resultado


if __name__ == "__main__":
    destino = Path("web/public/data")
    destino.mkdir(parents=True, exist_ok=True)
    for nombre, dato in {"estado": estado(), "escenarios": escenarios(), "partidas": partidas()}.items():
        (destino / f"{nombre}.json").write_text(json.dumps(dato, ensure_ascii=False, indent=2), encoding="utf-8")
