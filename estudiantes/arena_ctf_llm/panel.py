import asyncio
import inspect
import json
import os
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, StreamingResponse
from ctf_ad import runtime_agent
from orquestador import red
from orquestador import torneo
from orquestador.torneo import ESCENARIOS, MAX_TOKENS_TURNO, PARTIDAS, RAIZ, REGLAS, cargar, verificar

AD = "portal_operaciones_attack_defense"
MODELO_AD = "qwen3:4b x2"
ABANDONO_S = 300  # una partida sin reporte cuyo eventos.jsonl no cambia en este tiempo quedó abandonada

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
    return {"servicios": servicios, "modelo": MODELO_AD if ad_mode else os.getenv("MODELO_NOMBRE", "arena-mock"),
            "alias": ["red", "blue"], "version_reglas": "ad-3.0" if ad_mode else REGLAS}


@app.get("/api/escenarios")
def escenarios():
    nombres = [ruta.stem for ruta in sorted(ESCENARIOS.glob("*.yaml"))]
    return [escenario(nombre) for nombre in nombres + ["cuatro_focos", "cuatro_focos_laboratorio", AD]]


@app.get("/api/escenarios/{nombre}")
def escenario(nombre: str):
    if nombre == AD:
        dato = {"nombre": nombre, "equipos": 2, "modelo": MODELO_AD, "version_reglas": "ad-3.0"}
    elif nombre in ("cuatro_focos", "cuatro_focos_laboratorio"):
        dato = {"nombre": nombre, **red.cargar(laboratorio=nombre.endswith("_laboratorio"))[0]}
    else:
        try:
            dato = {"nombre": nombre, **cargar(nombre)}
        except (FileNotFoundError, ValueError):
            raise HTTPException(404) from None
    return {**dato, "agentes": agentes(nombre)}


def texto(fuente):
    return (RAIZ / fuente).read_text(encoding="utf-8")


def funcion(nombre, descripcion, parametros, *codigo):
    """Una función del agente: su schema real y el código que la ejecuta."""
    ruta = lambda o: Path(inspect.getsourcefile(o)).resolve().relative_to(RAIZ).as_posix()
    return {"nombre": nombre, "descripcion": descripcion, "parametros": parametros,
            "definicion": "\n\n".join(inspect.getsource(o) for o in codigo),
            "fuente": " · ".join(f"{ruta(o)}:{o.__qualname__}" for o in codigo)}


def funciones_ad(equipo):
    """ad-3.0: cada rol tiene sus propias acciones y su schema (runtime_agent.ROL_ACCIONES)."""
    ra = runtime_agent
    return [funcion(a, ra.DESCRIPCIONES[a], ra.esquema_de(equipo), *((ra.http, ra.run) if a in ("inspeccionar", "http_rival", "http_propio") else (ra.run,)))
            for a in ra.ROL_ACCIONES[equipo]]


def agentes(nombre):
    """Quién juega en cada escenario; límites y prompts salen del código y archivos del motor."""
    if nombre == AD:
        return [{"equipo": equipo, "rol": rol, "tipo": "llm", "modelo": runtime_agent.MODELS[equipo],
                 "modelo_reportado": MODELO_AD,
                 "parametros": {"temperatura": runtime_agent.TEMPERATURA, "max_tokens": runtime_agent.MAX_TOKENS_TURNO},
                 "limites": {"iteraciones": runtime_agent.MAX_ITERACIONES, "tokens": runtime_agent.MAX_TOKENS,
                             "cuerpo_bytes": runtime_agent.CUERPO_MAX, "timeout_http_s": runtime_agent.TIMEOUT_HTTP},
                 "acciones": runtime_agent.ROL_ACCIONES[equipo], "funciones": funciones_ad(equipo),
                 "prompt": texto(f"ctf_ad/roles/{equipo}.md"),
                 "fuente": f"ctf_ad/roles/{equipo}.md"}
                for equipo, rol in (("rojo", "atacante"), ("azul", "defensor"))]
    if nombre in ("cuatro_focos", "cuatro_focos_laboratorio"):
        cfg, trazas = red.cargar(laboratorio=nombre.endswith("_laboratorio"))
        return [{"equipo": "rojo", "rol": "trazas_fijas", "tipo": "trazas_fijas", "modelo": None, "parametros": {},
                 "limites": {"focos": cfg["focos"], "emision_s": sorted({t["emision_s"] for t in trazas})},
                 "funciones": [], "prompt": None, "fuente": "escenarios/red/trazas"},
                {"equipo": "azul", "rol": "investigador", "tipo": "llm", "modelo": red.MODELO,
                 "parametros": {"temperatura": red.TEMPERATURA, "max_tokens": red.MAX_TOKENS},
                 "limites": {"defensores": cfg["defensores"], "ventana_s": cfg["ventana_s"]},
                 "acciones": red.SALIDA["properties"]["accion"]["enum"],
                 # en laboratorio, aislar_equipo además retira el web de verdad (red.jugar → retirar_web)
                 "funciones": [funcion(a, red.DESCRIPCIONES[a], red.SALIDA, *(
                     (red.efecto, red.retirar_web) if a == "aislar_equipo" and nombre.endswith("_laboratorio") else (red.efecto,)))
                     for a in red.ACCIONES],
                 "prompt": red.INSTRUCCIONES,
                 "fuente": "orquestador/red.py"}]
    cfg = cargar(nombre)
    rojo = f"agentes/roles/rojo/{cfg['rol_rojo']}/README.md"
    azul = f"agentes/roles/azul/{cfg['azul']['rol']}.md"
    return [{"equipo": "rojo", "rol": cfg["rol_rojo"], "tipo": "mensajes_fijos", "modelo": None, "parametros": {},
             "limites": {"emisores": cfg["rojos"], "tokens": cfg["presupuesto"]["rojo"]},
             "funciones": [], "prompt": texto(rojo), "fuente": rojo},
            {"equipo": "azul", "rol": cfg["azul"]["rol"], "tipo": "llm", "modelo": cfg["azul"]["modelo"],
             "parametros": {"temperatura": cfg["azul"]["temperatura"], "max_tokens": MAX_TOKENS_TURNO},
             "limites": {"tokens": cfg["presupuesto"]["azul"]},
             "herramientas": cfg["azul"]["herramientas"],
             "funciones": [funcion(t["function"]["name"], t["function"]["description"], t["function"]["parameters"],
                                   torneo.Mesa.ejecutar) for t in torneo.herramientas(cfg["azul"]["herramientas"])],
             "prompt": texto(azul), "fuente": azul}]


@app.get("/api/partidas")
def partidas():
    terminadas = [json.loads(ruta.read_text()) for ruta in sorted(PARTIDAS.glob("*/reporte.json"))]
    ahora = time.time()
    # En curso: escribe eventos y aún no hay reporte; tras ABANDONO_S sin cambios se da por abandonada.
    en_curso = [{"id": ruta.parent.name, "estado": "en_curso"} for ruta in sorted(PARTIDAS.glob("*/eventos.jsonl"))
                if not (ruta.parent / "reporte.json").is_file() and ahora - ruta.stat().st_mtime < ABANDONO_S]
    return terminadas + en_curso


def carpeta(identificador, archivo="reporte.json"):
    if not re.fullmatch(r"[a-f0-9]{32}", identificador):
        raise HTTPException(404)
    destino = PARTIDAS / identificador
    if not (destino / archivo).is_file():
        raise HTTPException(404)
    return destino


@app.get("/api/partidas/{identificador}")
def partida(identificador: str):
    return json.loads((carpeta(identificador) / "reporte.json").read_text())


@app.get("/api/partidas/{identificador}/eventos")
def eventos(identificador: str):
    ruta = carpeta(identificador) / "eventos.jsonl"
    try:
        huella = verificar(ruta)
    except ValueError:
        raise HTTPException(409, "Cadena inválida o partida incompleta") from None
    if huella != partida(identificador)["hash_final"]:
        raise HTTPException(409, "La cadena no coincide con el reporte")
    return [json.loads(linea) for linea in ruta.read_text().splitlines()]


async def seguir(ruta, intervalo=0.5, latido=15, tope=7200):
    """SSE de eventos.jsonl: una línea completa por mensaje; `fin` cuando existe el reporte;
    `abandonada` si el archivo deja de cambiar ABANDONO_S sin reporte."""
    if (ruta.parent / "reporte.json").is_file():  # ya terminó: el cliente lee /eventos, que verifica
        yield "event: fin\ndata: {}\n\n"
        return
    inicio = ultimo = time.monotonic()
    resto = ""
    with ruta.open(encoding="utf-8") as archivo:
        while time.monotonic() - inicio < tope:
            terminada = (ruta.parent / "reporte.json").is_file()  # antes de leer: el reporte va después del último evento
            *lineas, resto = (resto + archivo.read()).split("\n")
            for linea in lineas:
                yield f"data: {linea}\n\n"
            if lineas:
                ultimo = time.monotonic()
                continue
            if terminada:
                yield "event: fin\ndata: {}\n\n"
                return
            if time.time() - ruta.stat().st_mtime >= ABANDONO_S:
                yield "event: abandonada\ndata: {}\n\n"
                return
            if time.monotonic() - ultimo >= latido:
                ultimo = time.monotonic()
                yield ": latido\n\n"
            await asyncio.sleep(intervalo)


@app.get("/api/partidas/{identificador}/eventos/stream")
def stream(identificador: str):
    ruta = carpeta(identificador, "eventos.jsonl") / "eventos.jsonl"
    return StreamingResponse(seguir(ruta), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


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
