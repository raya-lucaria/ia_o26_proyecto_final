"""Lanzadores de celdas: quién prende y apaga la celda de cada artista (Pasos 46 y 48).

Por qué existe:
    La recepción no sabe ni le importa DÓNDE corre una celda. Solo necesita
    tres cosas: "asegúrate de que la celda de esta artista esté corriendo y
    dime su dirección", "apágala" y "quítala del todo" (al borrar la cuenta).
    Esa es la interfaz CellRunner. Cada forma de correr celdas la implementa:

    - InProcessRunner   todo en el mismo proceso (Fase 1, desarrollo y pruebas).
                        No reenvía nada: las rutas de la artista se atienden aquí.
    - DockerLocalRunner un contenedor por artista en este servidor, creado por
                        el socket proxy (cell_proxy.py). La recepción nunca toca
                        docker.sock: le pide al proxy, que solo sabe hacer eso.
    - FargateRunner     (trabajo futuro, Fase 4) una tarea de ECS Fargate por artista.

    Se elige con GENEVIEVE_CELL_RUNNER (runner_from_env). Cambiar de una a otra
    no toca el resto del código: es el patrón "estrategia" (strategy).

El token de cada celda:
    La recepción y la celda comparten un token por artista, derivado de la
    llave maestra con HMAC (cell_token). La llave maestra NUNCA sale de la
    recepción: a la celda solo llega su token, que no sirve para nada más
    (ni para otra celda, ni para descifrar llaves).
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# hashlib y hmac: derivar el token de cada celda a partir de la llave maestra.
import hashlib
import hmac

# logging: qué celda se prendió o apagó (solo ids, nunca contenido).
import logging

# os: leer la configuración del entorno.
import os

# threading: la recepción atiende varias peticiones a la vez.
import threading

# time: esperar a que una celda recién prendida responda; recordar cuándo se usó.
import time

from typing import Protocol

import httpx

from genevieve.cells import cell_name
from genevieve.workspace import check_artist_id

log = logging.getLogger("genevieve.cell_runner")

# Cabeceras con que la recepción habla con una celda (y la celda con la recepción).
TOKEN_HEADER = "X-Genevieve-Celda-Token"
CONTEXT_HEADER = "X-Genevieve-Contexto"
ARTIST_HEADER = "X-Genevieve-Artista"

# Puerto en que escucha cada celda dentro de su red.
CELL_PORT = 8000

# Cuánto esperar a que una celda recién prendida conteste (la primera vez carga Whisper, etc.).
START_TIMEOUT_SECONDS = 60.0


class RunnerError(Exception):
    """No se pudo prender, apagar o encontrar una celda."""


def cell_token(master_key: str, artist_id: str) -> str:
    """El token de UNA celda: HMAC-SHA256 de su id con la llave maestra.

    Así la recepción no tiene que guardar tokens (los recalcula) y una celda
    no puede adivinar el de otra. Cambiar la llave maestra cambia todos.
    """
    check_artist_id(artist_id)
    if not master_key:
        raise RunnerError("falta GENEVIEVE_SECRET_KEY: sin ella no hay tokens de celda")
    return hmac.new(master_key.encode("utf-8"), f"celda:{artist_id}".encode("ascii"), hashlib.sha256).hexdigest()


def token_matches(master_key: str, artist_id: str, presented: str | None) -> bool:
    """¿El token presentado es el de esta celda? (comparación en tiempo constante)."""
    try:
        expected = cell_token(master_key, artist_id)
    except (RunnerError, Exception):
        return False
    return hmac.compare_digest(expected.encode("ascii"), (presented or "").encode("ascii", "ignore"))


class CellRunner(Protocol):
    """Lo que la recepción necesita de cualquier lanzador de celdas."""

    # True si las rutas de la artista se reenvían a otra dirección (contenedor, tarea).
    forwards: bool

    def ensure(self, artist_id: str) -> str:
        """Prende la celda si hace falta y devuelve su dirección base (p. ej. http://celda-ART-…:8000)."""
        ...

    def wake(self, artist_id: str) -> None:
        """Prende la celda sin esperar a que conteste (lo usa el worker, que no está en su red)."""
        ...

    def stop(self, artist_id: str) -> None:
        """Apaga la celda (sus datos se quedan)."""
        ...

    def remove(self, artist_id: str) -> None:
        """Quita la celda del todo (al borrar la cuenta). Sus datos los borra privacy.py."""
        ...


class InProcessRunner:
    """Sin contenedores: la celda es este mismo proceso (Fase 1)."""

    forwards = False

    def ensure(self, artist_id: str) -> str:
        check_artist_id(artist_id)
        return ""

    def wake(self, artist_id: str) -> None:
        check_artist_id(artist_id)

    def stop(self, artist_id: str) -> None:
        check_artist_id(artist_id)

    def remove(self, artist_id: str) -> None:
        check_artist_id(artist_id)


class DockerLocalRunner:
    """Un contenedor por artista en este servidor, a través del socket proxy.

    proxy_url: dirección del proxy (http://cell-proxy:2375 en docker compose).
    proxy_token: secreto compartido SOLO entre la recepción y el proxy.
    master_key: para derivar el token de cada celda (no se envía a nadie).
    """

    forwards = True

    def __init__(self, proxy_url: str, proxy_token: str, master_key: str,
                 http: httpx.Client | None = None, cell_http: httpx.Client | None = None,
                 start_timeout: float = START_TIMEOUT_SECONDS) -> None:
        if not proxy_url or not proxy_token:
            raise RunnerError("faltan GENEVIEVE_CELL_PROXY_URL o GENEVIEVE_CELL_PROXY_TOKEN")
        self.proxy_url = proxy_url.rstrip("/")
        self._proxy_token = proxy_token
        self._master_key = master_key
        self._http = http or httpx.Client(timeout=30.0)
        self._cell_http = cell_http or httpx.Client(timeout=5.0)
        self._start_timeout = start_timeout
        # Celdas que sabemos prendidas y cuándo lo comprobamos (para no preguntar en cada petición).
        self._up: dict[str, float] = {}
        # Un candado por artista: prender la celda de una no hace esperar a las demás.
        self._locks: dict[str, threading.Lock] = {}
        self._lock = threading.Lock()

    def _lock_for(self, artist_id: str) -> threading.Lock:
        with self._lock:
            return self._locks.setdefault(artist_id, threading.Lock())

    def _proxy(self, action: str, artist_id: str, **body) -> dict:
        response = self._http.post(f"{self.proxy_url}/celdas/{artist_id}/{action}", json=body,
                                   headers={"Authorization": f"Bearer {self._proxy_token}"})
        if response.status_code != 200:
            raise RunnerError(f"el proxy no pudo {action} la celda ({response.status_code})")
        return response.json()

    def _healthy(self, base: str, artist_id: str) -> bool:
        try:
            response = self._cell_http.get(f"{base}/salud", headers={
                TOKEN_HEADER: cell_token(self._master_key, artist_id), ARTIST_HEADER: artist_id})
        except httpx.HTTPError:
            return False
        return response.status_code == 200

    def ensure(self, artist_id: str) -> str:
        check_artist_id(artist_id)
        base = f"http://{cell_name(artist_id)}:{CELL_PORT}"
        with self._lock_for(artist_id):
            # Se vuelve a preguntar al proxy cada 30 s: la celda pudo apagarse sola por inactividad.
            if time.monotonic() - self._up.get(artist_id, -1e9) < 30 and self._healthy(base, artist_id):
                self._up[artist_id] = time.monotonic()
                return base
            self._proxy("arrancar", artist_id, token=cell_token(self._master_key, artist_id))
            deadline = time.monotonic() + self._start_timeout
            while not self._healthy(base, artist_id):
                if time.monotonic() > deadline:
                    raise RunnerError(f"la celda {cell_name(artist_id)} no respondió a tiempo")
                time.sleep(0.25)
            log.info("celda %s: lista", cell_name(artist_id))
            self._up[artist_id] = time.monotonic()
            return base

    def wake(self, artist_id: str) -> None:
        check_artist_id(artist_id)
        self._proxy("arrancar", artist_id, token=cell_token(self._master_key, artist_id))

    def stop(self, artist_id: str) -> None:
        check_artist_id(artist_id)
        with self._lock_for(artist_id):
            self._up.pop(artist_id, None)
            self._proxy("detener", artist_id)

    def remove(self, artist_id: str) -> None:
        check_artist_id(artist_id)
        with self._lock_for(artist_id):
            self._up.pop(artist_id, None)
            self._proxy("borrar", artist_id)


class FargateRunner:
    """Trabajo futuro (Fase 4): una tarea de ECS Fargate por celda. Diseño en docs/CELDAS_FARGATE.md.

    Existe para que la interfaz quede probada con tres implementaciones y para que elegirlo por
    error falle al arrancar, no a la mitad de una petición. No crea nada en AWS.
    """

    forwards = True

    def __init__(self, cluster: str = "", task_definition: str = "", subnets: tuple[str, ...] = (),
                 security_group: str = "", master_key: str = "") -> None:
        raise NotImplementedError(
            "FargateRunner todavía no está implementado (trabajo futuro). Diseño: docs/CELDAS_FARGATE.md. "
            "Usa GENEVIEVE_CELL_RUNNER=proceso o docker.")

    def ensure(self, artist_id: str) -> str:   # pragma: no cover - no se puede construir
        raise NotImplementedError

    def wake(self, artist_id: str) -> None:   # pragma: no cover
        raise NotImplementedError

    def stop(self, artist_id: str) -> None:   # pragma: no cover
        raise NotImplementedError

    def remove(self, artist_id: str) -> None:   # pragma: no cover
        raise NotImplementedError


RUNNERS = ("proceso", "docker", "fargate")


def runner_from_env(env: dict[str, str] | None = None, master_key: str = "") -> CellRunner:
    """El lanzador que pide GENEVIEVE_CELL_RUNNER: "proceso" (por defecto), "docker" o "fargate"."""
    env = os.environ if env is None else env
    kind = env.get("GENEVIEVE_CELL_RUNNER", "proceso").strip().lower()
    if kind in ("", "proceso", "inprocess"):
        return InProcessRunner()
    if kind == "docker":
        return DockerLocalRunner(env.get("GENEVIEVE_CELL_PROXY_URL", ""), env.get("GENEVIEVE_CELL_PROXY_TOKEN", ""),
                                 master_key)
    if kind == "fargate":
        return FargateRunner(cluster=env.get("GENEVIEVE_FARGATE_CLUSTER", ""),
                             task_definition=env.get("GENEVIEVE_FARGATE_TASK_DEFINITION", ""),
                             master_key=master_key)
    raise RunnerError(f"GENEVIEVE_CELL_RUNNER desconocido: {kind!r} (usa proceso o docker)")
