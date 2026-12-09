"""Socket proxy de celdas: el ÚNICO proceso que habla con Docker (Paso 46).

Por qué existe:
    Quien tiene acceso a /var/run/docker.sock manda en todo el servidor:
    puede crear un contenedor privilegiado y leer cualquier archivo. Por eso
    docker.sock NUNCA se monta en la web ni en las celdas. Se monta solo aquí,
    en un proceso pequeño que no habla con internet y que sabe hacer cuatro
    cosas, todas con la imagen y las opciones FIJAS que define cell_spec():

        POST /celdas/ART-…/arrancar   crea (si falta) y prende la celda de una artista
        POST /celdas/ART-…/detener    la apaga (sus datos se quedan)
        POST /celdas/ART-…/borrar     quita el contenedor y su red (al borrar la cuenta)
        GET  /celdas                  qué celdas existen y si están prendidas

    La recepción no puede pedirle otra imagen, otro volumen, otro usuario ni
    "privileged": el proxy no recibe esas opciones, las escribe él. Solo la
    recepción llega al proxy (red "control") y debe presentar
    GENEVIEVE_CELL_PROXY_TOKEN.

Cómo es cada celda (cell_spec):
    - contenedor "celda-ART-…" con la imagen de Genevieve y `python -m genevieve.cell_main`;
    - monta SOLO accounts/ART-…/ del volumen de datos (opción Subpath, Docker ≥ 26)
      y las tendencias compartidas en solo lectura;
    - su propia red "genevieve-celda-ART-…", INTERNA (sin internet, sin AWS):
      solo están ella y la recepción. Dos celdas nunca comparten red;
    - su token en el entorno; la llave maestra nunca.

Uso (en docker compose, servicio cell-proxy):
    python -m genevieve.cell_proxy
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# hashlib: la huella de la forma de cada celda. hmac: comparar el token del proxy en tiempo constante.
import hashlib
import hmac

# json: los filtros de la API de Docker van en JSON.
import json

# logging: qué hizo con cada celda (solo ids).
import logging

# os: la configuración viene del entorno.
import os

# re: validar el token de una celda (64 hexadecimales).
import re

from dataclasses import dataclass, field

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from genevieve.cells import cell_name
from genevieve.workspace import ARTIST_ID_PATTERN

log = logging.getLogger("genevieve.cell_proxy")

# Versión mínima de la API de Docker: 1.45 (Docker 26) trae VolumeOptions.Subpath.
DOCKER_API = "v1.45"
LABEL = "genevieve.celda"
SHAPE_LABEL = "genevieve.forma"
TOKEN_PATTERN = re.compile(r"^[0-9a-f]{64}$")
# Dónde ve la celda su carpeta y las tendencias (igual que en la imagen: /app/data/private).
CELL_DATA_ROOT = "/app/data/private/accounts"
CELL_SHARED_ROOT = "/app/data/private/shared"


@dataclass(frozen=True)
class ProxyConfig:
    """Lo fijo de todas las celdas. Lo decide quien despliega, nunca la recepción."""

    image: str = "genevieve:local"
    data_volume: str = "genevieve-os_genevieve-data"
    reception_container: str = "genevieve-web"
    reception_url: str = "http://genevieve-web:8000"
    base_url: str = "http://localhost:8000"
    idle_seconds: int = 900
    s3_enabled: bool = False
    environment: str = "production"
    # Endurecimiento (Paso 47): límites de cada celda y, si se quiere, gVisor ("runsc").
    memory_bytes: int = 1024 * 2**20
    nano_cpus: int = 1_000_000_000
    pids_limit: int = 256
    tmp_megabytes: int = 256
    runtime: str = ""
    extra_env: tuple[str, ...] = field(default_factory=tuple)

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> "ProxyConfig":
        env = os.environ if env is None else env
        defaults = cls()
        return cls(
            image=env.get("GENEVIEVE_CELL_IMAGE", defaults.image),
            data_volume=env.get("GENEVIEVE_DATA_VOLUME", defaults.data_volume),
            reception_container=env.get("GENEVIEVE_RECEPTION_CONTAINER", defaults.reception_container),
            reception_url=env.get("GENEVIEVE_RECEPTION_URL", defaults.reception_url),
            base_url=env.get("GENEVIEVE_BASE_URL", defaults.base_url),
            idle_seconds=int(env.get("GENEVIEVE_CELL_IDLE_SECONDS", defaults.idle_seconds)),
            s3_enabled=env.get("GENEVIEVE_CELL_S3", "0") == "1" or bool(env.get("GENEVIEVE_S3_MATERIAL_BUCKET", "").strip()),
            environment=env.get("GENEVIEVE_ENV", defaults.environment),
            memory_bytes=int(env.get("GENEVIEVE_CELL_MEMORY_MB", defaults.memory_bytes // 2**20)) * 2**20,
            nano_cpus=int(float(env.get("GENEVIEVE_CELL_CPUS", "1")) * 1_000_000_000),
            pids_limit=int(env.get("GENEVIEVE_CELL_PIDS", defaults.pids_limit)),
            tmp_megabytes=int(env.get("GENEVIEVE_CELL_TMP_MB", defaults.tmp_megabytes)),
            runtime=runtime_from_env(env),
        )


# Runtimes aceptados: el de siempre (runc) o gVisor. Nada más (p. ej. nunca uno "privilegiado").
ALLOWED_RUNTIMES = frozenset({"", "runc", "runsc"})


def runtime_from_env(env: dict[str, str]) -> str:
    runtime = env.get("GENEVIEVE_CELL_RUNTIME", "").strip()
    if runtime not in ALLOWED_RUNTIMES:
        raise SystemExit(f"GENEVIEVE_CELL_RUNTIME no permitido: {runtime!r} (usa runc o runsc)")
    return runtime


def network_name(artist_id: str) -> str:
    return f"genevieve-{cell_name(artist_id)}"


def cell_spec(artist_id: str, token: str, config: ProxyConfig) -> dict:
    """El contenedor de UNA celda, completo. Nada de esto viene de la petición salvo id y token."""
    if not ARTIST_ID_PATTERN.match(artist_id or "") or not TOKEN_PATTERN.match(token or ""):
        raise ValueError("id de artista o token inválido")
    env = [
        f"GENEVIEVE_CELL_ARTIST={artist_id}",
        f"GENEVIEVE_CELL_TOKEN={token}",
        f"GENEVIEVE_RECEPTION_URL={config.reception_url}",
        f"GENEVIEVE_BASE_URL={config.base_url}",
        f"GENEVIEVE_CELL_IDLE_SECONDS={config.idle_seconds}",
        f"GENEVIEVE_CELL_S3={'1' if config.s3_enabled else '0'}",
        f"GENEVIEVE_ENV={config.environment}",
        f"GENEVIEVE_DATA_ROOT={CELL_DATA_ROOT}",
        f"GENEVIEVE_SHARED_ROOT={CELL_SHARED_ROOT}",
        # Con la raíz de solo lectura, lo temporal (cachés de fuentes, etc.) va a /tmp.
        "HOME=/tmp",
        "TMPDIR=/tmp",
        *config.extra_env,
    ]
    host_config: dict = {
        "Mounts": [
            # SOLO su carpeta: la celda no puede ni listar las de las demás.
            {"Type": "volume", "Source": config.data_volume, "Target": f"{CELL_DATA_ROOT}/{artist_id}",
             "VolumeOptions": {"Subpath": f"accounts/{artist_id}"}},
            # Las tendencias por región (compartidas), en solo lectura.
            {"Type": "volume", "Source": config.data_volume, "Target": CELL_SHARED_ROOT, "ReadOnly": True,
             "VolumeOptions": {"Subpath": "shared"}},
        ],
        "NetworkMode": network_name(artist_id),
        "RestartPolicy": {"Name": "no"},
        # Endurecimiento (Paso 47):
        # - raíz de solo lectura: el código de la imagen no se puede cambiar desde dentro;
        # - sin capacidades de Linux y sin poder ganar privilegios (setuid, etc.);
        # - límites de memoria (sin swap extra), CPU y número de procesos;
        # - /tmp en memoria, sin ejecutables; IPC propio.
        "ReadonlyRootfs": True,
        "CapDrop": ["ALL"],
        "SecurityOpt": ["no-new-privileges:true"],
        "Privileged": False,
        "Memory": config.memory_bytes,
        "MemorySwap": config.memory_bytes,
        "NanoCpus": config.nano_cpus,
        "PidsLimit": config.pids_limit,
        "Tmpfs": {"/tmp": f"rw,noexec,nosuid,nodev,size={config.tmp_megabytes}m"},
        "IpcMode": "private",
    }
    if config.runtime:
        # gVisor ("runsc"): un kernel en espacio de usuario entre la celda y el del servidor.
        host_config["Runtime"] = config.runtime
    spec = {
        "Image": config.image,
        "Cmd": ["python", "-m", "genevieve.cell_main"],
        # El usuario sin privilegios de la imagen (uid 10001), explícito aunque la imagen ya lo diga.
        "User": "10001:10001",
        "Env": env,
        "Labels": {LABEL: artist_id},
        "Hostname": cell_name(artist_id),
        "HostConfig": host_config,
        "NetworkingConfig": {"EndpointsConfig": {network_name(artist_id): {"Aliases": [cell_name(artist_id)]}}},
    }
    # Huella de la forma (incluye el token): si cambia algo (endurecimiento, límites, llave
    # maestra rotada), el proxy recrea la celda en vez de prender la vieja.
    spec["Labels"][SHAPE_LABEL] = hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()[:16]
    return spec


def network_spec(artist_id: str) -> dict:
    """La red de UNA celda: interna (sin salida a internet ni a la IP de metadatos de AWS)."""
    return {"Name": network_name(artist_id), "Driver": "bridge", "Internal": True,
            "Labels": {LABEL: artist_id}, "CheckDuplicate": True}


class DockerCells:
    """Las operaciones fijas sobre Docker. `docker` es un cliente HTTP ya apuntado a la API."""

    def __init__(self, docker: httpx.Client, config: ProxyConfig) -> None:
        self.docker = docker
        self.config = config

    def _ok(self, response: httpx.Response, *allowed: int) -> httpx.Response:
        if response.status_code not in (200, 201, 204, *allowed):
            # El mensaje de Docker (p. ej. "cannot access path …") no lleva secretos y ayuda a diagnosticar.
            try:
                detail = str(response.json().get("message", ""))[:300]
            except ValueError:
                detail = ""
            raise RuntimeError(f"Docker respondió {response.status_code}: {detail}")
        return response

    def _ensure_network(self, artist_id: str) -> None:
        name = network_name(artist_id)
        found = self.docker.get(f"/networks/{name}")
        if found.status_code == 404:
            self._ok(self.docker.post("/networks/create", json=network_spec(artist_id)))
            found = self.docker.get(f"/networks/{name}")
        info = self._ok(found).json()
        if not info.get("Internal") or info.get("Labels", {}).get(LABEL) != artist_id:
            raise RuntimeError(f"la red {name} existe pero no es la de esta celda")
        attached = {c.get("Name") for c in (info.get("Containers") or {}).values()}
        if self.config.reception_container not in attached:
            # La recepción entra a la red de la celda (para reenviarle peticiones).
            self._ok(self.docker.post(f"/networks/{name}/connect",
                                      json={"Container": self.config.reception_container}), 403, 409)

    def _image_id(self) -> str:
        return self._ok(self.docker.get(f"/images/{self.config.image}/json")).json()["Id"]

    def start(self, artist_id: str, token: str) -> dict:
        spec = cell_spec(artist_id, token, self.config)   # valida id y token antes de tocar Docker
        name = cell_name(artist_id)
        self._ensure_network(artist_id)
        found = self.docker.get(f"/containers/{name}/json")
        if found.status_code == 200:
            info = found.json()
            labels = info.get("Config", {}).get("Labels") or {}
            stale = info.get("Image") != self._image_id() or labels.get(SHAPE_LABEL) != spec["Labels"][SHAPE_LABEL]
            if info.get("Config", {}).get("Labels", {}).get(LABEL) != artist_id:
                raise RuntimeError(f"{name} existe pero no es una celda de Genevieve")
            if stale:
                # Imagen nueva (despliegue) o forma nueva (opciones, token): se recrea.
                self._ok(self.docker.delete(f"/containers/{name}", params={"force": "true"}), 404)
                found = None
        if found is None or found.status_code == 404:
            self._ok(self.docker.post("/containers/create", params={"name": name}, json=spec))
        self._ok(self.docker.post(f"/containers/{name}/start"), 304)
        log.info("celda %s: prendida", name)
        return {"name": name}

    def stop(self, artist_id: str) -> dict:
        name = cell_name(artist_id)
        self._ok(self.docker.post(f"/containers/{name}/stop", params={"t": "10"}), 304, 404)
        log.info("celda %s: apagada", name)
        return {"name": name}

    def remove(self, artist_id: str) -> dict:
        name = cell_name(artist_id)
        self._ok(self.docker.delete(f"/containers/{name}", params={"force": "true"}), 404)
        net = network_name(artist_id)
        self._ok(self.docker.post(f"/networks/{net}/disconnect",
                                  json={"Container": self.config.reception_container, "Force": True}), 404, 500)
        self._ok(self.docker.delete(f"/networks/{net}"), 404)
        log.info("celda %s: quitada", name)
        return {"name": name}

    def list(self) -> list[dict]:
        found = self._ok(self.docker.get("/containers/json", params={
            "all": "1", "filters": json.dumps({"label": [LABEL]})})).json()
        return [{"artist_id": c["Labels"][LABEL], "state": c.get("State", "")} for c in found]


def docker_client(socket_path: str = "/var/run/docker.sock") -> httpx.Client:
    """Cliente HTTP hacia la API de Docker por el socket de unix."""
    return httpx.Client(transport=httpx.HTTPTransport(uds=socket_path),
                        base_url=f"http://docker/{DOCKER_API}", timeout=60.0)


def create_proxy_app(cells: DockerCells, proxy_token: str) -> FastAPI:
    """La API mínima del proxy (sin documentación automática)."""
    if not proxy_token:
        raise SystemExit("Falta GENEVIEVE_CELL_PROXY_TOKEN: el proxy no arranca sin él.")
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    def allowed(request: Request) -> bool:
        presented = request.headers.get("authorization", "").removeprefix("Bearer ")
        return hmac.compare_digest(presented.encode(), proxy_token.encode())

    def guard(request: Request, artist_id: str | None = None) -> JSONResponse | None:
        if not allowed(request):
            return JSONResponse({"error": "no autorizado"}, 401)
        if artist_id is not None and not ARTIST_ID_PATTERN.match(artist_id):
            return JSONResponse({"error": "id inválido"}, 400)
        return None

    def run(action) -> JSONResponse:
        try:
            return JSONResponse(action())
        except ValueError as error:
            return JSONResponse({"error": str(error)}, 400)
        except (RuntimeError, httpx.HTTPError) as error:
            log.error("Docker: %s", error)
            return JSONResponse({"error": "Docker no pudo hacerlo"}, 502)

    @app.post("/celdas/{artist_id}/arrancar")
    async def start(request: Request, artist_id: str):
        if (refusal := guard(request, artist_id)) is not None:
            return refusal
        try:
            token = (await request.json()).get("token", "")
        except (ValueError, AttributeError):
            token = ""
        return run(lambda: cells.start(artist_id, token))

    @app.post("/celdas/{artist_id}/detener")
    def stop(request: Request, artist_id: str):
        return guard(request, artist_id) or run(lambda: cells.stop(artist_id))

    @app.post("/celdas/{artist_id}/borrar")
    def remove(request: Request, artist_id: str):
        return guard(request, artist_id) or run(lambda: cells.remove(artist_id))

    @app.get("/celdas")
    def listing(request: Request):
        return guard(request) or run(lambda: {"celdas": cells.list()})

    return app


def main() -> None:
    import uvicorn

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    config = ProxyConfig.from_env()
    app = create_proxy_app(DockerCells(docker_client(), config), os.environ.get("GENEVIEVE_CELL_PROXY_TOKEN", ""))
    uvicorn.run(app, host="0.0.0.0", port=2375, log_level="info")


if __name__ == "__main__":
    main()
