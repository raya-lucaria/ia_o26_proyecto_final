"""El proceso de UNA celda: las páginas de su artista y su worker (Paso 46).

Qué corre dentro del contenedor "celda-ART-…":
    1. La misma aplicación web, en MODO CELDA (web.create_app con settings.cell):
       solo atiende las rutas de la artista (inicio, perfil, material,
       trabajos, calendario, propuestas, ediciones). No tiene base de la
       recepción: quién es la artista, su token CSRF y lo que la recepción sabe
       de ella llegan en cabeceras, y solo valen con el token de ESTA celda.
    2. Su worker, en un hilo: toma los trabajos de SU base y los ejecuta con el
       harness. Para hablar con el modelo usa a la recepción como intermediaria
       (/interno/celda/ART-…/modelo): la llave de OpenRouter nunca entra aquí.
    3. Un vigilante de inactividad: si nadie la usa en GENEVIEVE_CELL_IDLE_SECONDS
       (15 min por defecto) y no tiene trabajos pendientes, la celda se apaga
       sola. La recepción la vuelve a prender en la siguiente visita.

La celda no tiene internet: su red solo llega a la recepción (cell_proxy.py).
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# logging: qué hace la celda (solo ids de trabajos, nunca contenido).
import logging

# os: la configuración llega en el entorno que fija el proxy.
import os

# threading: el worker y el vigilante corren junto al servidor web.
import threading

# time: medir la inactividad.
import time

from dataclasses import dataclass

import httpx

from genevieve import jobs, worker
from genevieve.cell_runner import ARTIST_HEADER, TOKEN_HEADER
from genevieve.cells import Cell, cell_for
from genevieve.i18n import DEFAULT_LANGUAGE
from genevieve.model_client import ModelClient, OpenAICompatibleClient
from genevieve.workspace import DEFAULT_SHARED_ROOT, check_artist_id

log = logging.getLogger("genevieve.cell")

POLL_SECONDS = 5


class ReceptionError(Exception):
    """La recepción no contestó o no reconoció a esta celda."""


@dataclass(frozen=True)
class CellIdentity:
    """Quién es esta celda y cómo habla con la recepción."""

    artist_id: str
    token: str
    reception_url: str
    s3_enabled: bool = False

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> "CellIdentity":
        env = os.environ if env is None else env
        artist_id = check_artist_id(env.get("GENEVIEVE_CELL_ARTIST", ""))
        token = env.get("GENEVIEVE_CELL_TOKEN", "")
        if len(token) != 64:
            raise SystemExit("Falta GENEVIEVE_CELL_TOKEN: la celda no arranca sin su token.")
        return cls(artist_id, token, env.get("GENEVIEVE_RECEPTION_URL", "http://genevieve-web:8000").rstrip("/"),
                   env.get("GENEVIEVE_CELL_S3", "0") == "1")

    @property
    def headers(self) -> dict[str, str]:
        return {TOKEN_HEADER: self.token, ARTIST_HEADER: self.artist_id}

    @property
    def relay_url(self) -> str:
        """El intermediario del modelo en la recepción (ahí se agrega la llave de la artista)."""
        return f"{self.reception_url}/interno/celda/{self.artist_id}/modelo"


class ReceptionClient:
    """Lo que la celda le pregunta a la recepción (siempre con su token)."""

    def __init__(self, identity: CellIdentity, http: httpx.Client | None = None) -> None:
        self.identity = identity
        self._http = http or httpx.Client(timeout=10.0)

    def context(self) -> dict:
        """Región, idioma y si tiene modelo conectado (sin la llave)."""
        try:
            response = self._http.get(f"{self.identity.reception_url}/interno/celda/{self.identity.artist_id}/contexto",
                                      headers=self.identity.headers)
        except httpx.HTTPError as error:
            raise ReceptionError(f"la recepción no contestó ({type(error).__name__})") from None
        if response.status_code != 200:
            raise ReceptionError(f"la recepción no reconoció a la celda ({response.status_code})")
        return response.json()

    def model(self) -> ModelClient:
        """El modelo de la artista, a través del intermediario (la "clave" es el token de la celda)."""
        return OpenAICompatibleClient(api_key=self.identity.token, base_url=self.identity.relay_url)


def run_worker(cell: Cell, reception: ReceptionClient, stop: threading.Event,
               shared_root=DEFAULT_SHARED_ROOT, poll_seconds: float = POLL_SECONDS) -> None:
    """El worker de la celda: un trabajo a la vez, de SU base."""
    if recovered := jobs.recover_stale(cell.engine):
        log.warning("%d trabajo(s) interrumpido(s) por un reinicio", recovered)
    while not stop.is_set():
        try:
            done = run_once(cell, reception, shared_root)
        except Exception as error:  # el worker nunca se cae (solo el tipo, sin datos)
            log.error("worker de la celda: fallo inesperado (%s)", type(error).__name__)
            done = None
        if done is None:
            stop.wait(poll_seconds)


def run_once(cell: Cell, reception: ReceptionClient, shared_root=DEFAULT_SHARED_ROOT) -> jobs.Job | None:
    """Toma y ejecuta UN trabajo de esta celda. None si no había."""
    job = jobs.claim_next(cell.engine)
    if job is None:
        return None
    try:
        context = reception.context()
    except ReceptionError as error:
        jobs.fail(cell.engine, job.id, f"Genevieve no pudo preparar el trabajo ({error}); vuelve a pedirlo")
        return jobs.get_job(cell.engine, job.artist_id, job.id)
    if not context.get("model_connected"):
        jobs.fail(cell.engine, job.id, "primero conecta tu cuenta de OpenRouter: Genevieve trabaja con tu cupo")
        return jobs.get_job(cell.engine, job.artist_id, job.id)
    return worker.execute_job(cell, job, context.get("region", "MX"), context.get("language") or DEFAULT_LANGUAGE,
                              lambda _artist_id: reception.model(), shared_root)


def busy(cell: Cell) -> bool:
    """¿Tiene trabajos en cola o en curso? Entonces no se apaga."""
    return any(j.is_active for j in jobs.list_jobs(cell.engine, cell.artist_id, limit=jobs.MAX_PENDING_PER_ARTIST + 5))


class Activity:
    """Cuándo fue la última petición (lo actualiza el modo celda de web.py)."""

    def __init__(self) -> None:
        self.last = time.monotonic()

    def touch(self) -> None:
        self.last = time.monotonic()

    def idle_for(self) -> float:
        return time.monotonic() - self.last


def should_stop(activity: Activity, cell: Cell, idle_seconds: float) -> bool:
    return activity.idle_for() >= idle_seconds and not busy(cell)


# Lo que NUNCA debe llegar a una celda. Si llega (un error de configuración), no arranca.
FORBIDDEN_ENV = ("GENEVIEVE_SECRET_KEY", "GENEVIEVE_CELL_PROXY_TOKEN", "RESEND_API_KEY", "GOOGLE_CLIENT_SECRET",
                 "META_APP_SECRET", "INSTAGRAM_APP_SECRET", "INSTAGRAM_WEBHOOK_VERIFY_TOKEN",
                 "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "RESTIC_PASSWORD")


def refuse_secrets(env) -> None:
    present = [name for name in FORBIDDEN_ENV if env.get(name)]
    if present:
        raise SystemExit("La celda no arranca: recibió secretos que no le corresponden: " + ", ".join(present))


def migrate_own_database(artist_id: str, data_root) -> None:
    """Aplica las migraciones pendientes de migrations_cell/ a la base de esta celda."""
    from genevieve.cell_migration import upgrade_cell
    from genevieve.cells import cell_db_path
    from genevieve.workspace import workspace_for

    path = cell_db_path(workspace_for(artist_id, data_root))
    if path.exists():
        upgrade_cell(path)


def main() -> None:
    import uvicorn

    from genevieve.web import cell_settings_from_env, create_app

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    refuse_secrets(os.environ)
    settings = cell_settings_from_env()
    identity = settings.cell
    # Migraciones de SU base al arrancar (Paso 47): una celda nunca corre con un esquema viejo.
    migrate_own_database(identity.artist_id, settings.data_root)
    cell = cell_for(identity.artist_id, settings.data_root)
    app = create_app(settings)
    activity: Activity = app.state.activity
    stop = threading.Event()
    reception = ReceptionClient(identity)
    threading.Thread(target=run_worker, args=(cell, reception, stop, settings.shared_root), daemon=True,
                     name="worker").start()
    server = uvicorn.Server(uvicorn.Config(app, host="0.0.0.0", port=8000, log_level="warning"))
    idle_seconds = float(os.environ.get("GENEVIEVE_CELL_IDLE_SECONDS", "900"))

    def watch() -> None:
        while not stop.wait(30):
            if should_stop(activity, cell, idle_seconds):
                log.info("celda %s: sin uso, se apaga", cell.name)
                stop.set()
                server.should_exit = True

    threading.Thread(target=watch, daemon=True, name="vigilante").start()
    server.run()
    stop.set()


if __name__ == "__main__":
    main()
