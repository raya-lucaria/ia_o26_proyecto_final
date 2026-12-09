"""Cola de trabajos de Genevieve (Día 9).

Por qué una cola:
    Un trabajo de Genevieve (mirar material, editar, escribir, proponer)
    tarda de segundos a minutos. La página no puede quedarse esperando:
    la artista pide el trabajo, la página responde enseguida, y un proceso
    aparte (worker.py) lo ejecuta. La página muestra el estado.

Por qué en la base de datos (y no Redis, Celery u otro servicio):
    Bajo costo y bajo mantenimiento: la misma base del Día 6, sin otro
    servidor que pagar ni vigilar. Para el volumen de un piloto sobra.

Reglas (protegen el cupo de la artista y el servidor):
    - Solo con la cuenta de OpenRouter conectada: cada trabajo usa SU clave.
    - Como máximo MAX_PENDING_PER_ARTIST trabajos en cola o en curso.
    - Como máximo MAX_JOBS_PER_DAY trabajos al día por artista.
    - Un trabajo solo se puede cancelar mientras está en cola.
    - Cada artista solo ve y toca sus propios trabajos.

Tomar un trabajo es ATÓMICO: el worker hace
    UPDATE jobs SET status = 'en_curso' WHERE id = ? AND status = 'en_cola'
y solo si cambió una fila el trabajo es suyo. Así, aunque algún día haya
dos workers, nunca ejecutan el mismo trabajo dos veces.
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# json: listas guardadas como texto (propuestas, avisos, material elegido).
import json

# re: comprobar la forma de los ids de material elegidos.
import re

# dataclass(frozen=True): lo que devuelven las funciones.
from dataclasses import dataclass

# datetime, timedelta y timezone: fechas en UTC.
from datetime import datetime, timedelta, timezone

# SQLAlchemy: tipos de columna, consultas y sesiones.
from sqlalchemy import DateTime, Integer, String, Text, func, select, update
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Mapped, Session, mapped_column

from genevieve.cells import CellBase
from genevieve.agent_runner import MAX_AUTONOMY, AgentJob, JobResult, new_job_id
from genevieve.i18n import clean_publish_languages

QUEUED = "en_cola"
RUNNING = "en_curso"
CANCELLED = "cancelado"
INTERRUPTED = "interrumpido"
# Además, los estados finales de agent_runner: "completado", "detenido" y "error".
ACTIVE_STATUSES = (QUEUED, RUNNING)

MAX_PENDING_PER_ARTIST = 3
MAX_JOBS_PER_DAY = 10
MAX_TASK_LENGTH = 1000

# Un trabajo "en curso" más viejo que esto se considera interrumpido
# (el worker se apagó a mitad). Mayor que el peor caso de un trabajo.
STALE_AFTER = timedelta(hours=1)


class JobError(Exception):
    """El trabajo no se puede pedir, ver o cancelar."""


class JobRecord(CellBase):
    """Una fila de la tabla "jobs" (en la base de la celda de cada artista, Paso 45)."""

    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    # Sin llave foránea: "artists" vive en la base de la recepción (Paso 45).
    artist_id: Mapped[str] = mapped_column(String(16), index=True)
    task: Mapped[str] = mapped_column(Text)
    autonomy: Mapped[int] = mapped_column(Integer)
    # Material elegido por la artista (lista JSON de MED-…); "[]" = toda la biblioteca.
    media_ids: Mapped[str] = mapped_column(Text, default="[]")
    # Idiomas en que la artista quiere publicar (lista JSON de códigos); "[]" = los de su perfil.
    publish_languages: Mapped[str] = mapped_column(Text, default="[]")
    status: Mapped[str] = mapped_column(String(16), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Resultado (lo llena el worker al terminar).
    stop_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    final_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    proposal_ids: Mapped[str] = mapped_column(Text, default="[]")
    notes: Mapped[str] = mapped_column(Text, default="[]")
    steps: Mapped[int] = mapped_column(Integer, default=0)
    tool_calls: Mapped[int] = mapped_column(Integer, default=0)
    failures: Mapped[int] = mapped_column(Integer, default=0)
    # Conversación (Paso 27): el trabajo anterior del mismo hilo; None = empieza un hilo.
    parent_id: Mapped[str | None] = mapped_column(String(16), nullable=True)


@dataclass(frozen=True)
class Job:
    """Un trabajo tal como lo ven la página y el worker."""

    id: str
    artist_id: str
    task: str
    autonomy: int
    media_ids: tuple[str, ...]
    publish_languages: tuple[str, ...]
    status: str
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    stop_reason: str | None
    final_text: str | None
    proposal_ids: tuple[str, ...]
    notes: tuple[str, ...]
    steps: int
    tool_calls: int
    failures: int
    parent_id: str | None = None

    @property
    def is_active(self) -> bool:
        return self.status in ACTIVE_STATUSES


def _utc(moment: datetime | None) -> datetime | None:
    """SQLite devuelve las fechas sin zona; se guardan en UTC, así que se les pone UTC."""
    if moment is None or moment.tzinfo is not None:
        return moment
    return moment.replace(tzinfo=timezone.utc)


def _job(record: JobRecord) -> Job:
    return Job(
        id=record.id, artist_id=record.artist_id, task=record.task, autonomy=record.autonomy,
        media_ids=tuple(json.loads(record.media_ids or "[]")),
        publish_languages=tuple(json.loads(record.publish_languages or "[]")),
        status=record.status, created_at=_utc(record.created_at), started_at=_utc(record.started_at),
        finished_at=_utc(record.finished_at), stop_reason=record.stop_reason, final_text=record.final_text,
        proposal_ids=tuple(json.loads(record.proposal_ids or "[]")), notes=tuple(json.loads(record.notes or "[]")),
        steps=record.steps or 0, tool_calls=record.tool_calls or 0, failures=record.failures or 0,
        parent_id=record.parent_id,
    )


def _now(now: datetime | None) -> datetime:
    return now or datetime.now(timezone.utc)


# --- 1. Pedir, ver y cancelar (lo usa la página) ----------------------------


# Máximo de piezas elegidas para un trabajo (p. ej. clips para un reel).
MAX_SELECTED_MEDIA = 10
MEDIA_ID_PATTERN = re.compile(r"^MED-[0-9a-f]{12}$")


def enqueue(engine: Engine, artist_id: str, task: str, autonomy: int = MAX_AUTONOMY,
            now: datetime | None = None, media_ids: tuple[str, ...] = (),
            publish_languages: tuple[str, ...] = (), parent_id: str | None = None) -> Job:
    """Pone un trabajo en cola, si se cumplen las reglas.

    media_ids: material que eligió la artista (debe ser de su biblioteca;
    eso lo comprueba la web antes de llamar aquí).
    publish_languages: en qué idioma(s) publicar esta vez (vacío = los de su perfil).
    parent_id: el trabajo al que responde (seguir la conversación). Debe ser de la
    misma artista y haber terminado.

    engine es la base de la CELDA de la artista. Que tenga su llave de OpenRouter
    lo comprueba antes la recepción (require_model_key): la llave no vive en la celda.
    """
    try:
        publish_languages = clean_publish_languages(publish_languages)
    except ValueError as error:
        raise JobError(str(error)) from None
    now = _now(now)
    task = (task or "").strip()
    if not task:
        raise JobError("escribe qué quieres que prepare Genevieve")
    if len(task) > MAX_TASK_LENGTH:
        raise JobError(f"el encargo es demasiado largo (máximo {MAX_TASK_LENGTH} caracteres)")
    # AgentJob valida la autonomía (1 o 2; nunca más).
    try:
        AgentJob(task, autonomy)
    except ValueError as error:
        raise JobError(str(error)) from None
    media_ids = tuple(dict.fromkeys(media_ids))   # sin repetidos, en orden
    if len(media_ids) > MAX_SELECTED_MEDIA:
        raise JobError(f"elige como máximo {MAX_SELECTED_MEDIA} piezas para un trabajo")
    if any(not MEDIA_ID_PATTERN.match(m) for m in media_ids):
        raise JobError("hay material elegido que no es válido")

    with Session(engine) as session, session.begin():
        if parent_id is not None:
            parent = session.get(JobRecord, parent_id)
            # Otra artista no puede continuar un hilo ajeno, ni saber si existe.
            if parent is None or parent.artist_id != artist_id:
                raise JobError("no existe ese trabajo")
            if parent.status in ACTIVE_STATUSES:
                raise JobError("espera a que Genevieve termine de responder")
        pending = session.scalar(select(func.count()).select_from(JobRecord).where(
            JobRecord.artist_id == artist_id, JobRecord.status.in_(ACTIVE_STATUSES)))
        if pending >= MAX_PENDING_PER_ARTIST:
            raise JobError(f"ya tienes {pending} trabajos pendientes; espera a que terminen")
        today = session.scalar(select(func.count()).select_from(JobRecord).where(
            JobRecord.artist_id == artist_id, JobRecord.created_at >= now - timedelta(days=1)))
        if today >= MAX_JOBS_PER_DAY:
            raise JobError(f"llegaste al máximo de {MAX_JOBS_PER_DAY} trabajos en 24 horas")
        record = JobRecord(id=new_job_id(), artist_id=artist_id, task=task, autonomy=autonomy,
                           media_ids=json.dumps(list(media_ids)),
                           publish_languages=json.dumps(list(publish_languages)), status=QUEUED, created_at=now,
                           parent_id=parent_id)
        session.add(record)
        session.flush()
        return _job(record)


# Cuántos turnos anteriores del hilo recibe el modelo, y cuántos caracteres de cada respuesta:
# suficiente para seguir la conversación sin llenar el contexto de un modelo gratuito.
MAX_THREAD_TURNS = 6
MAX_THREAD_REPLY_CHARS = 2000


def thread(engine: Engine, artist_id: str, job_id: str) -> tuple[Job, ...]:
    """Los trabajos anteriores del hilo de `job_id`, del más viejo al más nuevo (sin incluirlo).

    Solo sigue trabajos de la MISMA artista: nada de un hilo ajeno puede colarse.
    """
    chain: list[Job] = []
    with Session(engine) as session:
        record = session.get(JobRecord, job_id)
        seen = {job_id}
        while record is not None and record.parent_id and record.parent_id not in seen:
            seen.add(record.parent_id)
            record = session.get(JobRecord, record.parent_id)
            if record is None or record.artist_id != artist_id:
                break
            chain.append(_job(record))
    return tuple(reversed(chain))


def thread_history(engine: Engine, artist_id: str, job_id: str) -> tuple[tuple[str, str], ...]:
    """El hilo como pares (lo que pidió, lo que respondió Genevieve), recortado para el modelo."""
    turns = [(job.task, (job.final_text or "")[:MAX_THREAD_REPLY_CHARS])
             for job in thread(engine, artist_id, job_id) if job.final_text]
    return tuple(turns[-MAX_THREAD_TURNS:])


def recent_requests(engine: Engine, artist_id: str, job_id: str, limit: int = 5) -> tuple[tuple[str, str], ...]:
    """Pedidos terminados de OTROS hilos de la misma artista, del más reciente al más viejo (Paso 53).

    Así un pedido nuevo sabe qué se pidió y respondió antes, sin mezclarlo con
    el hilo actual (ese ya llega completo en thread_history).
    """
    in_thread = {job_id, *(job.id for job in thread(engine, artist_id, job_id))}
    found = []
    for job in list_jobs(engine, artist_id, limit=limit * 4 + len(in_thread)):
        if job.id not in in_thread and job.final_text:
            found.append((job.task, job.final_text))
        if len(found) >= limit:
            break
    return tuple(found)


def get_job(engine: Engine, artist_id: str, job_id: str) -> Job:
    """Un trabajo de ESTA artista. El de otra artista "no existe" (mismo mensaje)."""
    with Session(engine) as session:
        record = session.get(JobRecord, job_id or "")
        if record is None or record.artist_id != artist_id:
            raise JobError("no existe ese trabajo")
        return _job(record)


def list_jobs(engine: Engine, artist_id: str, limit: int = 20) -> tuple[Job, ...]:
    """Los trabajos de una artista, del más reciente al más antiguo."""
    with Session(engine) as session:
        records = session.scalars(select(JobRecord).where(JobRecord.artist_id == artist_id)
                                  .order_by(JobRecord.created_at.desc()).limit(limit))
        return tuple(_job(r) for r in records)


def cancel(engine: Engine, artist_id: str, job_id: str, now: datetime | None = None) -> Job:
    """Cancela un trabajo que todavía está en cola (uno en curso ya no se puede parar)."""
    get_job(engine, artist_id, job_id)   # Comprueba que sea suyo.
    with Session(engine) as session, session.begin():
        changed = session.execute(update(JobRecord).where(
            JobRecord.id == job_id, JobRecord.status == QUEUED).values(
            status=CANCELLED, finished_at=_now(now))).rowcount
    if not changed:
        raise JobError("solo se puede cancelar un trabajo que todavía está en cola")
    return get_job(engine, artist_id, job_id)


# --- 2. Tomar y terminar (lo usa el worker) ---------------------------------


def require_model_key(has_key: bool) -> None:
    """La regla de la recepción antes de encolar: sin llave no hay trabajo."""
    if not has_key:
        raise JobError("primero conecta tu cuenta de OpenRouter: Genevieve trabaja con tu cupo")


def claim_next(engine: Engine, now: datetime | None = None) -> Job | None:
    """Toma el trabajo en cola más antiguo, de forma atómica. None si no hay."""
    now = _now(now)
    while True:
        with Session(engine) as session:
            job_id = session.scalar(select(JobRecord.id).where(JobRecord.status == QUEUED)
                                    .order_by(JobRecord.created_at).limit(1))
        if job_id is None:
            return None
        with Session(engine) as session, session.begin():
            changed = session.execute(update(JobRecord).where(
                JobRecord.id == job_id, JobRecord.status == QUEUED).values(
                status=RUNNING, started_at=now)).rowcount
        if changed:
            with Session(engine) as session:
                return _job(session.get(JobRecord, job_id))
        # Otro worker (o una cancelación) se adelantó: se busca el siguiente.


def finish(engine: Engine, job_id: str, result: JobResult, now: datetime | None = None) -> None:
    """Guarda el resultado de un trabajo terminado (de cualquier forma)."""
    with Session(engine) as session, session.begin():
        record = session.get(JobRecord, job_id)
        record.status = result.status
        record.finished_at = _now(now)
        record.stop_reason = result.stop_reason
        record.final_text = result.final_text
        record.proposal_ids = json.dumps(list(result.proposal_ids))
        record.notes = json.dumps(list(result.notes), ensure_ascii=False)
        record.steps, record.tool_calls, record.failures = result.steps, result.tool_calls, result.failures


def fail(engine: Engine, job_id: str, reason: str, now: datetime | None = None) -> None:
    """Marca un trabajo como fallido sin resultado del harness (p. ej. sin clave)."""
    with Session(engine) as session, session.begin():
        record = session.get(JobRecord, job_id)
        record.status, record.stop_reason, record.finished_at = "error", reason, _now(now)


def recover_stale(engine: Engine, now: datetime | None = None) -> int:
    """Marca como interrumpidos los trabajos "en curso" que se quedaron colgados.

    Pasa si el worker se apagó a mitad de un trabajo. Devuelve cuántos.
    """
    now = _now(now)
    with Session(engine) as session, session.begin():
        return session.execute(update(JobRecord).where(
            JobRecord.status == RUNNING, JobRecord.started_at < now - STALE_AFTER).values(
            status=INTERRUPTED, finished_at=now,
            stop_reason="el trabajo se interrumpió (el servidor se reinició); vuelve a pedirlo")).rowcount
