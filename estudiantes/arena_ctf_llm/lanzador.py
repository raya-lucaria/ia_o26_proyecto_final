"""Lanzador: valida una config de la GUI y arranca el motor de esa familia como subproceso.

Es el único servicio que escribe en `partidas` desde la red `ui`; el panel sigue de solo lectura."""
import asyncio
import json
import os
import signal
import socket
import sys
from uuid import uuid4

from fastapi import Body, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from orquestador import lanzamiento
from orquestador.torneo import PARTIDAS

MAX_EN_CURSO = 2
EXCLUSIVAS = ("ad", "laboratorio")  # comparten servicios reales: de una en una
TOKENS_AD = ("AD_ROJO_TOKEN", "AD_AZUL_TOKEN", "AD_CHECKER_TOKEN", "AD_USER_TOKEN")
PARTIDA_AD = "/ctf/partida.py"
COMANDOS = {"mesa": ["-m", "orquestador.torneo", "jugar"], "focos": ["-m", "orquestador.red", "jugar"],
            "laboratorio": ["-m", "orquestador.red", "jugar"], "ad": [PARTIDA_AD]}
procesos: dict[str, tuple[str, asyncio.subprocess.Process]] = {}
cerrojo = asyncio.Lock()  # revisar cupo, lanzar y registrar sin que otro POST se cuele entre medias
tareas = set()  # referencia a las tareas que recogen procesos (asyncio solo guarda referencias débiles)

app = FastAPI(title="Arena CTF · lanzador", docs_url=None, redoc_url=None, openapi_url=None)
# CORS: producción va por el mismo origen (/lanzador/ del nginx del frontend) y desarrollo por el
# proxy de Vite; solo hace falta para una app publicada en NETLIFY_ORIGIN.
app.add_middleware(CORSMiddleware,
                   allow_origins=[os.environ["NETLIFY_ORIGIN"]] if os.getenv("NETLIFY_ORIGIN") else [],
                   allow_methods=["GET", "POST"], allow_headers=["Content-Type"])


def resuelve(host):
    try:
        socket.getaddrinfo(host, None)
        return True
    except OSError:
        return False


def disponibilidad():
    """{familia: None si se puede lanzar, o el motivo}."""
    ad = None
    if not resuelve("ad-rojo") or not os.path.exists(PARTIDA_AD):
        ad = "Attack-defense necesita su overlay: levanta el stack con compose.ad.yaml."
    elif faltan := [n for n in TOKENS_AD if not os.getenv(n)]:
        ad = "Faltan en .env: " + ", ".join(faltan) + "."
    lab = None if resuelve("lab-web") else "El laboratorio necesita su overlay: levanta el stack con compose.laboratorio.yaml."
    return {"mesa": None, "focos": None, "laboratorio": lab, "ad": ad}


def en_curso():
    return [f for f, p in procesos.values() if p.returncode is None]


@app.get("/api/salud")
def salud():
    return {"ok": True}


@app.get("/api/lanzador/catalogo")
def catalogo():
    return lanzamiento.catalogo(disponibilidad())


def tope_s(familia, config):
    """Tiempo máximo de una partida, de su propia config (más margen para arrancar y escribir el reporte).
    Mesa: hasta 20 casos con dos llamadas al modelo cada uno."""
    if familia == "ad":
        return config["segundos"] * config["rondas"] + 120
    if familia == "mesa":
        return 1800
    return config["ventana_s"] + 120


async def recoger(ident, proceso, log, tope):
    """Espera al motor con tope. Si sale con error o se le acaba el tiempo, lo anota en motor.log y
    envejece eventos.jsonl para que el panel la marque abandonada al instante (sin esperar 300 s)."""
    try:
        codigo = await asyncio.wait_for(proceso.wait(), tope)
        motivo = f"el motor salió con código {codigo}"
    except asyncio.TimeoutError:
        os.killpg(proceso.pid, signal.SIGKILL)  # su grupo: attack-defense lanza un runtime por equipo
        codigo = await proceso.wait()
        motivo = f"el motor superó el tope de {tope} s y se detuvo"
    log.close()
    if codigo:
        with (PARTIDAS / ident / "motor.log").open("a", encoding="utf-8") as archivo:
            archivo.write(f"\n[lanzador] {motivo}\n")
        eventos = PARTIDAS / ident / "eventos.jsonl"
        eventos.touch()
        os.utime(eventos, (0, 0))
    procesos.pop(ident, None)


@app.post("/api/partidas", status_code=202)
async def lanzar(cuerpo: dict = Body(...)):
    errores = lanzamiento.validar(cuerpo)
    if errores:
        raise HTTPException(422, {"mensaje": "La configuración no es válida.", "errores": errores})
    familia, config = cuerpo["familia"], cuerpo["config"]
    motivo = disponibilidad()[familia]
    if motivo:
        raise HTTPException(503, {"mensaje": motivo})
    async with cerrojo:
        return await arrancar(familia, config)


async def arrancar(familia, config):
    vivos = en_curso()
    if familia in EXCLUSIVAS and familia in vivos:
        raise HTTPException(409, {"mensaje": f"Ya hay una partida de {lanzamiento.TITULOS[familia]} en curso; espera a que termine."})
    if len(vivos) >= MAX_EN_CURSO:
        raise HTTPException(409, {"mensaje": f"Ya hay {len(vivos)} partidas en curso (máximo {MAX_EN_CURSO})."})
    ident = uuid4().hex
    destino = PARTIDAS / ident
    destino.mkdir(parents=True)
    (destino / "config.json").write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    # eventos.jsonl vacío: el stream del panel ya existe cuando la GUI navega a la partida
    (destino / "eventos.jsonl").touch()
    log = (destino / "motor.log").open("w", encoding="utf-8")
    proceso = await asyncio.create_subprocess_exec(
        sys.executable, *COMANDOS[familia], "--config", str(destino / "config.json"), "--id", ident,
        stdout=log, stderr=asyncio.subprocess.STDOUT, start_new_session=True)
    procesos[ident] = (familia, proceso)
    tarea = asyncio.create_task(recoger(ident, proceso, log, tope_s(familia, config)))
    tareas.add(tarea)
    tarea.add_done_callback(tareas.discard)
    return {"id": ident}
