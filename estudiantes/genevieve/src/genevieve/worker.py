"""Proceso trabajador: ejecuta los trabajos de la cola, uno a la vez (Día 9).

Cómo se usa:
    En el servidor corren dos procesos: la aplicación web (web.py) y este
    worker. La web pone trabajos en la cola (jobs.py); el worker los toma
    uno por uno y los ejecuta con el harness de la artista:

        .venv/bin/python -m genevieve.worker

Por qué uno a la vez:
    El servidor barato tiene 2 núcleos, y editar video con ffmpeg los
    ocupa. Uno a la vez es predecible y suficiente para un piloto. Si
    algún día hace falta más, se arranca otro worker: tomar un trabajo es
    atómico (jobs.claim_next), así que nunca se ejecuta dos veces.

Qué más hace:
    - Al arrancar, marca como interrumpidos los trabajos que quedaron "en
      curso" si el servidor se apagó a mitad.
    - Cada cierto tiempo limpia la base: sesiones caducadas, enlaces
      usados o caducados y estados de OAuth vencidos (pendiente del Día 7).
    - Una vez al día recolecta las tendencias de cada región con artistas
      (trends_collector.py, sin LLM).
    - Un fallo inesperado en un trabajo se registra en ESE trabajo y el
      worker sigue con el siguiente: nunca se cae por un trabajo.
    - Si hay zona de llegada en S3 (Paso 44), antes que los trabajos guarda
      los archivos que ya llegaron: los baja, los verifica, los pasa a la
      biblioteca y los borra de S3 (s3_uploads.process).
    - Lee las fuentes web que la artista agregó (Paso 52): una página a la
      vez, sin IA, y la deja "por revisar" (web_sources.process). Siempre en
      la recepción, también con celdas: las celdas no tienen internet.

Celdas (Paso 45):
    Los trabajos y las subidas de cada artista viven en la base de SU celda.
    Mientras todo corra en un solo contenedor, este worker recorre las celdas
    POR TURNOS (round-robin): cada vez empieza por la siguiente artista, para
    que una artista con muchos trabajos no deje esperando a las demás. En la
    Fase 2 cada celda tendrá su propio worker y este recorrido desaparece.
    Las sesiones, enlaces y demás de la recepción se siguen limpiando aquí.
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# logging: mensajes del worker en la terminal o en el registro del servidor.
import logging

# time: esperar entre revisiones de la cola.
import time

# datetime y timezone: "ahora", en UTC.
from datetime import datetime, timezone

# itertools.count: el contador de turnos entre celdas.
import itertools

# Path representa una ruta de archivo.
from pathlib import Path

# Callable: "una función". Así se le pasa al worker cómo obtener el modelo.
from typing import Callable

# SQLAlchemy: borrar filas vencidas.
from sqlalchemy import delete, or_
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

# auth y key_store primero: sus tablas deben existir al abrir la base.
from genevieve import (auth, jobs, key_store, learning, preference_memory, preferences, s3_uploads, trends_collector,
                       web_sources)
from genevieve.accounts import ACTIVE, AccountError, active_workspace, list_accounts, open_database
from genevieve.cells import Cell, CellError, cell_for
from genevieve.validation import ValidationError
from genevieve.agent_runner import AgentJob
from genevieve.i18n import DEFAULT_LANGUAGE
from genevieve.model_client import ModelClient
from genevieve.workspace import DEFAULT_SHARED_ROOT, runner_for, workspace_for

log = logging.getLogger("genevieve.worker")

# Segundos entre revisiones de la cola cuando no hay trabajo.
POLL_SECONDS = 5
# Segundos entre limpiezas de la base.
CLEANUP_SECONDS = 3600
# Segundos entre revisiones de celdas con trabajos esperando (celdas en contenedores).
WAKE_SECONDS = 60
# Segundos entre recolecciones de tendencias (una vez al día).
TRENDS_SECONDS = 24 * 3600

# Cómo obtener el modelo de una artista: recibe su id y devuelve el cliente
# con SU clave. En producción descifra la clave guardada (key_store); en
# las pruebas devuelve un modelo falso.
ModelFactory = Callable[[str], ModelClient]


# A quién le toca primero en la siguiente vuelta (ver _cells_in_turn).
_TURN = itertools.count()


def _cells_in_turn(engine: Engine, data_root: Path) -> list[Cell]:
    """Las celdas de todas las cuentas, empezando cada vez por una distinta (round-robin).

    Incluye las cuentas suspendidas: su trabajo pendiente se toma y se marca
    como fallido con el motivo (como antes), en vez de quedarse en cola para siempre.
    """
    found = []
    for account in list_accounts(engine):
        try:
            found.append(cell_for(account.id, data_root))
        except CellError:   # cuenta sin carpeta (p. ej. a medio borrar): nada que hacer
            continue
    if not found:
        return found
    start = next(_TURN) % len(found)
    return found[start:] + found[:start]


def _foreign(cell: Cell, artist_id: str) -> bool:
    """Defensa en profundidad: una fila de OTRA artista en esta celda nunca se ejecuta."""
    if artist_id == cell.artist_id:
        return False
    log.error("celda %s: fila de otra artista; se descarta", cell.name)
    return True


def run_one(engine: Engine, model_factory: ModelFactory, data_root: Path,
            shared_root: Path = DEFAULT_SHARED_ROOT) -> jobs.Job | None:
    """Toma y ejecuta UN trabajo de alguna celda. Devuelve cómo quedó, o None si no había.

    engine es la base de la recepción (quién existe, su idioma); el trabajo se
    toma y se guarda en la base de la celda de su artista.
    """
    for cell in _cells_in_turn(engine, data_root):
        job = jobs.claim_next(cell.engine)
        if job is not None:
            break
    else:
        return None
    try:
        if _foreign(cell, job.artist_id):
            raise jobs.JobError("este trabajo no pertenece a esta celda")
        account, _workspace = active_workspace(engine, job.artist_id, data_root)
    except (AccountError, jobs.JobError) as error:
        jobs.fail(cell.engine, job.id, str(error))
        return jobs.get_job(cell.engine, job.artist_id, job.id)
    # Genevieve le escribe a la artista en el idioma de su app (preferencia guardada en la recepción).
    language = preferences.get_appearance(engine, job.artist_id).language or DEFAULT_LANGUAGE
    return execute_job(cell, job, account.region, language, model_factory, shared_root)


def _memory(cell: Cell, job: jobs.Job, workspace) -> str:
    """Lo que Genevieve sabe de la artista (Paso 53). Si falla, el trabajo sigue sin memoria."""
    try:
        if not preference_memory.load(workspace).enabled:
            return ""
        past = jobs.recent_requests(cell.engine, job.artist_id, job.id, learning.LearningLimits().past_requests)
        return learning.build(workspace, past).text
    except Exception as error:  # Nunca tumbar un trabajo por la memoria (solo el tipo, sin datos).
        log.error("trabajo %s: memoria no disponible (%s)", job.id, type(error).__name__)
        return ""


def execute_job(cell: Cell, job: jobs.Job, region: str, language: str, model_factory: ModelFactory,
                shared_root: Path = DEFAULT_SHARED_ROOT) -> jobs.Job:
    """Ejecuta UN trabajo ya tomado de la base de su celda y guarda cómo quedó (Paso 46).

    Es lo mismo en la recepción (todo en un proceso) y dentro de la celda (su
    contenedor): lo que cambia es de dónde salen la región, el idioma y el modelo.
    """
    log.info("trabajo %s: empieza", job.id)
    try:
        if _foreign(cell, job.artist_id):
            raise jobs.JobError("este trabajo no pertenece a esta celda")
        workspace = cell.workspace
        if not workspace.has_profile:
            raise jobs.JobError("primero crea tu perfil: Genevieve lo necesita para respetar tus límites")
        # El modelo se pide aquí, solo para este trabajo. model_factory es la interfaz con la
        # recepción: la celda pide "el modelo de esta artista" y nunca ve la llave maestra.
        model = model_factory(job.artist_id)
        runner = runner_for(workspace, region, model, shared_root)
        # El trabajo del harness lleva el MISMO id: su traza se llama JOB-….jsonl.
        result = runner.run(AgentJob(job.task, job.autonomy, id=job.id, media_ids=job.media_ids,
                                     language=language, publish_languages=job.publish_languages,
                                     history=jobs.thread_history(cell.engine, job.artist_id, job.id),
                                     preferences=preference_memory.load(workspace).active,
                                     memory=_memory(cell, job, workspace)))
        jobs.finish(cell.engine, job.id, result)
    except (AccountError, key_store.KeyStoreError, jobs.JobError) as error:
        jobs.fail(cell.engine, job.id, str(error))
    except Exception as error:  # Un fallo inesperado no debe tumbar al worker.
        # Al registro va SOLO el tipo de error, sin la traza: el mensaje y la
        # traza podrían contener datos de la artista (textos, nombres de archivo).
        log.error("trabajo %s: fallo inesperado (%s)", job.id, type(error).__name__)
        jobs.fail(cell.engine, job.id, f"el trabajo falló sin completarse ({type(error).__name__}); vuelve a pedirlo")
    finished = jobs.get_job(cell.engine, job.artist_id, job.id)
    log.info("trabajo %s: %s", job.id, finished.status)
    return finished


def run_incoming(engine: Engine, store: s3_uploads.S3Store, data_root: Path) -> s3_uploads.Incoming | None:
    """Guarda en la biblioteca UN archivo que ya llegó a S3. Devuelve cómo quedó, o None si no había."""
    for cell in _cells_in_turn(engine, data_root):
        incoming = s3_uploads.claim_next(cell.engine)
        if incoming is not None:
            break
    else:
        return None
    log.info("subida %s: empieza", incoming.id)
    try:
        if _foreign(cell, incoming.artist_id):
            raise AccountError("subida de otra celda")
        _account, workspace = active_workspace(engine, incoming.artist_id, data_root)
        finished = s3_uploads.process(cell.engine, store, incoming, workspace)
    except AccountError:
        s3_uploads.reject(cell.engine, store, incoming, f"{incoming.name}: tu cuenta no está activa")
        finished = None
    except Exception as error:  # Un fallo inesperado no debe tumbar al worker (solo el tipo, sin datos).
        log.error("subida %s: fallo inesperado (%s)", incoming.id, type(error).__name__)
        s3_uploads.reject(cell.engine, store, incoming, f"{incoming.name}: no se pudo guardar; súbelo otra vez")
        finished = None
    log.info("subida %s: %s", incoming.id, finished.status if finished else s3_uploads.REJECTED)
    return finished or incoming


def run_web_source(engine: Engine, data_root: Path,
                   fetch: Callable[[str], web_sources.Page] = web_sources.fetch_page) -> web_sources.Source | None:
    """Lee UNA fuente web de la cola (de cualquier artista activa). Devuelve cómo quedó, o None si no había."""
    for account in list_accounts(engine):
        if account.status != ACTIVE:
            continue
        workspace = workspace_for(account.id, data_root)
        source = web_sources.next_queued(workspace)
        if source is None:
            continue
        log.info("fuente %s: empieza", source.id)
        try:
            finished = web_sources.process(workspace, source, fetch)
        except Exception as error:  # Un fallo inesperado no debe tumbar al worker (solo el tipo, sin datos).
            log.error("fuente %s: fallo inesperado (%s)", source.id, type(error).__name__)
            finished = web_sources.fail(workspace, source.id, "no se pudo leer la página; intenta de nuevo")
        log.info("fuente %s: %s", source.id, finished.status if finished else "borrada")
        return finished or source
    return None



def recover_cells(engine: Engine, data_root: Path, store: s3_uploads.S3Store | None = None,
                  now: datetime | None = None, include_jobs: bool = True) -> tuple[int, int]:
    """En cada celda: trabajos colgados → interrumpidos; subidas colgadas → de vuelta a la cola.

    Los trabajos solo se revisan al arrancar (include_jobs), como antes del Paso 45.
    """
    stale_jobs = stale_uploads = 0
    for cell in _cells_in_turn(engine, data_root):
        if include_jobs:
            stale_jobs += jobs.recover_stale(cell.engine, now)
        if store is not None:
            stale_uploads += s3_uploads.recover(cell.engine, now)
    return stale_jobs, stale_uploads


def cleanup(engine: Engine, now: datetime | None = None, data_root: Path | None = None) -> int:
    """Borra lo que ya no sirve: en la recepción y en cada celda. Devuelve cuántas filas borró."""
    now = now or datetime.now(timezone.utc)
    with Session(engine) as session, session.begin():
        removed = session.execute(delete(auth.SessionRecord).where(auth.SessionRecord.expires_at < now)).rowcount
        removed += session.execute(delete(auth.LoginLinkRecord).where(or_(
            auth.LoginLinkRecord.expires_at < now, auth.LoginLinkRecord.used_at.is_not(None)))).rowcount
        removed += session.execute(delete(auth.OAuthStateRecord).where(
            auth.OAuthStateRecord.expires_at < now)).rowcount
        # Huellas de correo e IP del límite de intentos: no se guardan más allá de su ventana,
        # aunque nadie vuelva a pedir un enlace (minimización de datos).
        removed += session.execute(delete(auth.RateEventRecord).where(
            auth.RateEventRecord.created_at < now - auth.RATE_WINDOW)).rowcount
    # Subidas por S3 que nunca se completaron (Paso 44); S3 ya borró sus pedazos.
    # Viven en la base de cada celda (Paso 45).
    if data_root is not None:
        for cell in _cells_in_turn(engine, data_root):
            removed += s3_uploads.expire_stale(cell.engine, now)
    return removed


def collect_trends(engine: Engine, shared_root: Path = DEFAULT_SHARED_ROOT, http_get=None) -> list[str]:
    """Recolecta las tendencias de cada región donde hay artistas activas.

    Un fallo en una región se registra y no detiene a las demás (se
    reintenta al día siguiente). Devuelve un resumen por región.
    """
    regions = sorted({a.region for a in list_accounts(engine) if a.status == ACTIVE})
    summary = []
    for region in regions:
        try:
            kwargs = {"http_get": http_get} if http_get is not None else {}
            report = trends_collector.collect(region, shared_root, **kwargs)
            summary.append(f"{region}: {report.new} nuevas, {report.total} vigentes")
        except (trends_collector.CollectorError, ValidationError) as error:
            summary.append(f"{region}: no se pudo ({error})")
    return summary


def wake_busy_cells(engine: Engine, data_root: Path, runner) -> int:
    """Prende las celdas que tienen trabajos esperando (p. ej., la celda se cayó a mitad).

    Solo con celdas en contenedores: ahí cada celda corre sus propios trabajos.
    """
    woken = 0
    for cell in _cells_in_turn(engine, data_root):
        if any(j.is_active for j in jobs.list_jobs(cell.engine, cell.artist_id, limit=jobs.MAX_PENDING_PER_ARTIST + 5)):
            try:
                runner.wake(cell.artist_id)
                woken += 1
            except Exception as error:  # una celda que no prende no detiene a las demás
                log.warning("celda %s: no prendió (%s)", cell.name, type(error).__name__)
    return woken


def run_forever(engine: Engine, model_factory: ModelFactory, data_root: Path,
                shared_root: Path = DEFAULT_SHARED_ROOT, store: s3_uploads.S3Store | None = None,
                runner=None) -> None:
    """El ciclo del worker: recuperar, limpiar, recolectar tendencias y ejecutar, para siempre.

    Con un lanzador que reenvía (celdas en contenedores, Paso 46), este worker
    ya no ejecuta trabajos: los ejecuta cada celda. Sigue limpiando la recepción,
    recolectando tendencias, guardando lo que llega por S3 y despertando a las
    celdas que tienen trabajos esperando.
    """
    in_cells = runner is not None and runner.forwards
    recovered, _ = (0, 0) if in_cells else recover_cells(engine, data_root)
    if recovered:
        log.warning("%d trabajo(s) interrumpido(s) por un reinicio", recovered)
    last_cleanup = last_trends = last_wake = 0.0
    while True:
        if time.monotonic() - last_cleanup > CLEANUP_SECONDS:
            log.info("limpieza: %d filas vencidas borradas", cleanup(engine, data_root=data_root))
            # Una subida que quedó "procesando" más de una hora vuelve a la cola.
            if store is not None and (requeued := recover_cells(engine, data_root, store, include_jobs=False)[1]):
                log.warning("%d subida(s) colgada(s) vuelven a la cola", requeued)
            last_cleanup = time.monotonic()
        if time.monotonic() - last_trends > TRENDS_SECONDS:
            for line in collect_trends(engine, shared_root):
                log.info("tendencias %s", line)
            last_trends = time.monotonic()
        # Primero los archivos que ya llegaron: la artista espera verlos en su biblioteca.
        if store is not None and run_incoming(engine, store, data_root) is not None:
            continue
        # Luego las páginas que pegó en su perfil (Paso 52). Las lee la recepción, no la celda:
        # la celda no tiene internet, a propósito.
        if run_web_source(engine, data_root) is not None:
            continue
        if in_cells:
            if time.monotonic() - last_wake > WAKE_SECONDS:
                wake_busy_cells(engine, data_root, runner)
                last_wake = time.monotonic()
            time.sleep(POLL_SECONDS)
        elif run_one(engine, model_factory, data_root, shared_root) is None:
            time.sleep(POLL_SECONDS)


def main() -> None:
    """Arranca el worker con la misma configuración que la aplicación web."""
    from genevieve.web import settings_from_env

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    settings = settings_from_env()
    engine = open_database(settings.database_url)
    if not settings.master_key:
        raise SystemExit("Falta GENEVIEVE_SECRET_KEY en .env: sin ella no se pueden usar las claves de las artistas.")

    def model_factory(artist_id: str) -> ModelClient:
        return key_store.model_for(engine, settings.master_key, artist_id)

    run_forever(engine, model_factory, settings.data_root, settings.shared_root, settings.material_store,
                settings.runner)


if __name__ == "__main__":
    main()
