"""Subida directa a S3 en pedazos: S3 como zona de llegada (Paso 44).

El problema que resuelve:
    La subida normal (uploads.py) manda todos los archivos en UN solo POST a
    Genevieve: si la conexión se cae al minuto 9, se pierde todo, y el
    servidor procesa los videos con la petición todavía abierta. Con varios
    videos grandes a la vez, eso se traba.

Cómo funciona:
    1. iniciar (web): Genevieve revisa el nombre, el tamaño anunciado y el
       cupo ANTES de que viaje un solo byte, y abre en S3 una "multipart
       upload" con una llave aleatoria: entrantes/ART-…/<aleatorio>.
    2. firmar (web): por cada pedazo de PART_SIZE, el navegador calcula su
       huella sha256 y pide un permiso firmado (presigned URL) que vale
       SIGN_SECONDS y solo sirve para ESE pedazo con ESA huella. El navegador
       sube el pedazo directo a S3: no pasa por Caddy ni por la web. Si S3
       recibe otros bytes, no coinciden con la huella y lo rechaza.
    3. completar (web): Genevieve le pregunta a S3 qué pedazos tiene (no le
       cree al navegador), comprueba número, tamaños y huellas, los une y deja
       la subida en cola.
    4. procesar (worker): baja el archivo, vuelve a calcular las huellas,
       comprueba el tamaño real y lo pasa a uploads.store_upload(), que hace
       lo de siempre (límite por tipo, cupo, declares_ai, ingesta). Después
       BORRA el objeto de S3 y deja un aviso en la biblioteca.

Por qué "zona de llegada" y no almacén:
    El material sigue viviendo en el disco del servidor, como antes. Así la
    edición, las copias de seguridad y el borrado de cuenta no cambian. S3
    solo guarda el archivo mientras viaja; si algo se queda a medias, las
    reglas del bucket (lifecycle) lo borran al día siguiente.

Sin S3 configurado (en la Mac y en las pruebas) nada de esto se usa: la
biblioteca sigue con la subida normal.

No usa ningún modelo de lenguaje: subir material no gasta tokens.
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# base64 y hashlib: las huellas sha256 de cada pedazo. binascii: base64 mal formado.
import base64
import binascii
import hashlib

# json: la lista de huellas guardada como texto. logging: avisos del worker.
import json
import logging

# math.ceil: cuántos pedazos tiene un archivo. secrets: llaves e ids aleatorios.
import math
import re
import secrets

# dataclass(frozen=True): lo que devuelven las funciones.
from dataclasses import dataclass

# datetime, timedelta y timezone: fechas en UTC.
from datetime import datetime, timedelta, timezone

# Any: el cliente de boto3 (no trae tipos). BinaryIO: el archivo que se baja de S3.
from typing import Any, BinaryIO

from sqlalchemy import Boolean, DateTime, Integer, String, Text, func, select, update
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Mapped, Session, mapped_column

from genevieve import uploads
from genevieve.cells import CellBase
from genevieve.workspace import Workspace

log = logging.getLogger("genevieve.s3_uploads")

MB = uploads.MB

# Tamaño de cada pedazo. S3 pide al menos 5 MB (salvo el último); 16 MB deja un
# video de 500 MB en 32 pedazos: pocas peticiones y un reintento barato si uno falla.
PART_SIZE = 16 * MB
# Pedazos que el navegador sube a la vez (lo lee app.js).
PARALLEL_PARTS = 3
# Cuánto vale cada permiso firmado: lo justo para subir un pedazo con mala señal.
SIGN_SECONDS = 15 * 60
# Una subida sin completar vence a las 24 h (igual que la regla del bucket).
UPLOAD_WINDOW = timedelta(days=1)
# Un archivo "procesando" más viejo que esto quedó colgado (el worker se reinició).
STALE_PROCESSING = timedelta(hours=1)
# Subidas en camino (subiendo, en cola o procesando) por artista.
MAX_IN_FLIGHT = uploads.MAX_FILES_PER_UPLOAD
# Avisos terminados que se muestran en la biblioteca (los más recientes).
MAX_NOTICES = 20

KEY_PREFIX = "entrantes"

# Estados de una subida.
UPLOADING = "subiendo"     # el navegador está mandando los pedazos a S3
QUEUED = "en_cola"         # ya está completa en S3; espera al worker
PROCESSING = "procesando"  # el worker la está bajando e ingiriendo
DONE = "listo"             # ya está en la biblioteca (y borrada de S3)
REJECTED = "rechazado"     # no entró; message dice por qué
CANCELLED = "cancelado"    # la artista (o el navegador) la canceló
EXPIRED = "vencido"        # nunca se completó
IN_FLIGHT = (UPLOADING, QUEUED, PROCESSING)
FINISHED = (DONE, REJECTED)

INCOMING_ID_PATTERN = re.compile(r"^ENT-[0-9a-f]{12}$")
# Una huella sha256 en base64: 32 bytes = 43 caracteres y un "=".
CHECKSUM_PATTERN = re.compile(r"^[A-Za-z0-9+/]{43}=$")


class IncomingError(Exception):
    """La subida no se puede iniciar, firmar, completar o cancelar."""


class StorageError(Exception):
    """S3 no respondió como se esperaba (red, permisos, objeto que no existe)."""


# --- 1. El bucket -----------------------------------------------------------


@dataclass(frozen=True)
class S3Config:
    """Dónde está la zona de llegada. La región por defecto es la del proyecto."""

    bucket: str
    region: str = "us-east-2"

    @property
    def endpoint(self) -> str:
        return f"https://s3.{self.region}.amazonaws.com"

    @property
    def origin(self) -> str:
        """La dirección a la que sube el navegador (va en la CSP, connect-src)."""
        return f"https://{self.bucket}.s3.{self.region}.amazonaws.com"


@dataclass(frozen=True)
class Part:
    """Un pedazo que S3 ya tiene."""

    number: int
    size: int
    etag: str
    checksum: str | None


class S3Store:
    """Lo poco que Genevieve le pide a S3, en un solo lugar.

    Las credenciales NO están aquí: boto3 las toma del rol de la instancia
    (genevieve-servidor) a través del servicio de metadatos (IMDSv2). Ningún
    archivo guarda claves de AWS.
    """

    def __init__(self, config: S3Config, client: Any = None):
        self.config = config
        if client is None:
            import boto3
            from botocore.config import Config

            # Dirección regional y "virtual" (bucket.s3.región…): es la que el navegador
            # ve en cada permiso firmado y la que permite la CSP.
            client = boto3.client("s3", region_name=config.region, endpoint_url=config.endpoint,
                                  config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"},
                                                retries={"max_attempts": 3, "mode": "standard"}))
        self.client = client

    @property
    def origin(self) -> str:
        return self.config.origin

    def _call(self, operation: str, **params):
        """Llama a S3 y convierte cualquier fallo en StorageError (sin datos de la artista)."""
        from botocore.exceptions import BotoCoreError, ClientError

        try:
            return getattr(self.client, operation)(Bucket=self.config.bucket, **params)
        except (BotoCoreError, ClientError) as error:
            raise StorageError(f"S3 {operation}: {type(error).__name__}") from None

    def start(self, key: str) -> str:
        """Abre la subida en pedazos; S3 exigirá una huella sha256 en cada uno."""
        return self._call("create_multipart_upload", Key=key, ChecksumAlgorithm="SHA256")["UploadId"]

    def sign_part(self, key: str, upload_id: str, number: int, checksum: str) -> str:
        """Permiso firmado para subir UN pedazo con ESA huella (la huella va en la firma)."""
        from botocore.exceptions import BotoCoreError, ClientError

        try:
            return self.client.generate_presigned_url("upload_part", ExpiresIn=SIGN_SECONDS, Params={
                "Bucket": self.config.bucket, "Key": key, "UploadId": upload_id,
                "PartNumber": number, "ChecksumSHA256": checksum})
        except (BotoCoreError, ClientError) as error:
            raise StorageError(f"S3 firmar: {type(error).__name__}") from None

    def parts(self, key: str, upload_id: str) -> list[Part]:
        """Los pedazos que S3 tiene de verdad (de mil en mil)."""
        found, marker = [], 0
        while True:
            page = self._call("list_parts", Key=key, UploadId=upload_id, PartNumberMarker=marker)
            found += [Part(p["PartNumber"], p["Size"], p["ETag"], p.get("ChecksumSHA256"))
                      for p in page.get("Parts", [])]
            if not page.get("IsTruncated"):
                return found
            marker = page["NextPartNumberMarker"]

    def complete(self, key: str, upload_id: str, parts: list[Part]) -> None:
        listed = [{"PartNumber": p.number, "ETag": p.etag, **({"ChecksumSHA256": p.checksum} if p.checksum else {})}
                  for p in parts]
        self._call("complete_multipart_upload", Key=key, UploadId=upload_id, MultipartUpload={"Parts": listed})

    def abort(self, key: str, upload_id: str) -> None:
        self._call("abort_multipart_upload", Key=key, UploadId=upload_id)

    def size(self, key: str) -> int:
        return int(self._call("head_object", Key=key)["ContentLength"])

    def open(self, key: str) -> BinaryIO:
        """El archivo completo como flujo: se lee de a poco, sin cargarlo en memoria."""
        return self._call("get_object", Key=key)["Body"]

    def delete(self, key: str) -> None:
        self._call("delete_object", Key=key)


# --- 2. La tabla ------------------------------------------------------------


class IncomingRecord(CellBase):
    """Una fila de la tabla "incoming_uploads": un archivo en camino."""

    __tablename__ = "incoming_uploads"

    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    # En la base de la celda; sin llave foránea: "artists" vive en la recepción (Paso 45).
    artist_id: Mapped[str] = mapped_column(String(16), index=True)
    # Llave en S3 (aleatoria; nunca el nombre del archivo) y la subida en pedazos que S3 abrió.
    object_key: Mapped[str] = mapped_column(String(128))
    upload_id: Mapped[str] = mapped_column(Text)
    # El nombre solo se MUESTRA (ya limpio con uploads.display_name).
    name: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(8))
    declared_size: Mapped[int] = mapped_column(Integer)
    # Tamaño de pedazo con el que empezó (si PART_SIZE cambia, las subidas a medias siguen valiendo).
    part_size: Mapped[int] = mapped_column(Integer)
    part_count: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16), index=True)
    # Por qué no entró (en español, como los errores de uploads.py).
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Huellas sha256 de cada pedazo que S3 confirmó (lista JSON en base64).
    part_checksums: Mapped[str] = mapped_column(Text, default="[]")
    # Huella sha256 del archivo completo, calculada por el worker al bajarlo.
    sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # ¿Ya vio el aviso de cómo terminó? (la biblioteca lo muestra una vez).
    seen: Mapped[bool] = mapped_column(Boolean, default=False)


@dataclass(frozen=True)
class Incoming:
    """Un archivo en camino, tal como lo ven la web y el worker."""

    id: str
    artist_id: str
    object_key: str
    upload_id: str
    name: str
    kind: str
    declared_size: int
    part_size: int
    part_count: int
    status: str
    message: str | None
    part_checksums: tuple[str, ...]
    sha256: str | None
    created_at: datetime


def _utc(moment: datetime) -> datetime:
    """SQLite devuelve las fechas sin zona; se guardan en UTC."""
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=timezone.utc)


def _incoming(record: IncomingRecord) -> Incoming:
    return Incoming(id=record.id, artist_id=record.artist_id, object_key=record.object_key,
                    upload_id=record.upload_id, name=record.name, kind=record.kind,
                    declared_size=record.declared_size, part_size=record.part_size,
                    part_count=record.part_count, status=record.status,
                    message=record.message, part_checksums=tuple(json.loads(record.part_checksums or "[]")),
                    sha256=record.sha256, created_at=_utc(record.created_at))


def _now(now: datetime | None) -> datetime:
    return now or datetime.now(timezone.utc)


def _own(session: Session, artist_id: str, incoming_id: str) -> IncomingRecord:
    """Una subida de ESTA artista. La de otra "no existe" (mismo mensaje)."""
    record = session.get(IncomingRecord, incoming_id) if INCOMING_ID_PATTERN.match(incoming_id or "") else None
    if record is None or record.artist_id != artist_id:
        raise IncomingError("no existe esa subida")
    return record


def _set(engine: Engine, incoming_id: str, now: datetime | None = None, **values) -> None:
    with Session(engine) as session, session.begin():
        session.execute(update(IncomingRecord).where(IncomingRecord.id == incoming_id)
                        .values(updated_at=_now(now), **values))


def reserved_bytes(engine: Engine, artist_id: str) -> int:
    """Bytes anunciados de lo que está en camino: cuentan contra el cupo desde ya."""
    with Session(engine) as session:
        return session.scalar(select(func.coalesce(func.sum(IncomingRecord.declared_size), 0)).where(
            IncomingRecord.artist_id == artist_id, IncomingRecord.status.in_(IN_FLIGHT))) or 0


# --- 3. Iniciar, firmar, completar y cancelar (lo usa la web) ---------------


def begin(engine: Engine, store: S3Store, workspace: Workspace, artist_id: str, filename: str | None,
          size: int, now: datetime | None = None) -> Incoming:
    """Prevalida y abre la subida en S3. Nada viaja si el archivo no podría entrar."""
    try:
        name, _extension, kind = uploads.check_name(filename)
    except uploads.UploadError as error:
        raise IncomingError(str(error)) from None
    if not isinstance(size, int) or isinstance(size, bool) or size <= 0:
        raise IncomingError(f"{name}: el archivo está vacío")
    limit = uploads.MAX_FILE_BYTES[kind]
    if size > limit:
        raise IncomingError(f"{name}: pasa del máximo de {limit // MB} MB para este tipo de archivo")
    with Session(engine) as session:
        in_flight = session.scalar(select(func.count()).select_from(IncomingRecord).where(
            IncomingRecord.artist_id == artist_id, IncomingRecord.status.in_(IN_FLIGHT)))
    if in_flight >= MAX_IN_FLIGHT:
        raise IncomingError(f"ya tienes {in_flight} archivos en camino; espera a que se guarden")
    # El cupo cuenta lo que ya está en el disco Y lo que viene en camino.
    if uploads.workspace_usage(workspace) + reserved_bytes(engine, artist_id) + size > uploads.STORAGE_QUOTA_BYTES:
        raise IncomingError("se llenó tu espacio de almacenamiento; borra material que ya no uses")

    key = f"{KEY_PREFIX}/{artist_id}/{secrets.token_hex(16)}"
    upload_id = store.start(key)
    now = _now(now)
    record = IncomingRecord(id=f"ENT-{secrets.token_hex(6)}", artist_id=artist_id, object_key=key,
                            upload_id=upload_id, name=name, kind=kind, declared_size=size,
                            part_size=PART_SIZE, part_count=math.ceil(size / PART_SIZE), status=UPLOADING,
                            created_at=now, updated_at=now, seen=False)
    with Session(engine) as session, session.begin():
        session.add(record)
        session.flush()
        return _incoming(record)


def _valid_checksum(checksum: str) -> bool:
    if not CHECKSUM_PATTERN.match(checksum or ""):
        return False
    try:
        return len(base64.b64decode(checksum, validate=True)) == 32
    except binascii.Error:
        return False


def sign_part(engine: Engine, store: S3Store, artist_id: str, incoming_id: str, number: int,
              checksum: str, now: datetime | None = None) -> str:
    """Permiso firmado para el pedazo `number` (desde 1) con su huella sha256 en base64."""
    with Session(engine) as session:
        incoming = _incoming(_own(session, artist_id, incoming_id))
    if incoming.status != UPLOADING:
        raise IncomingError("esa subida ya no está abierta")
    if _now(now) - incoming.created_at > UPLOAD_WINDOW:
        raise IncomingError("esa subida venció; vuelve a elegir el archivo")
    if not isinstance(number, int) or isinstance(number, bool) or not 1 <= number <= incoming.part_count:
        raise IncomingError("ese pedazo no es parte del archivo")
    if not _valid_checksum(checksum):
        raise IncomingError("falta la huella del pedazo")
    return store.sign_part(incoming.object_key, incoming.upload_id, number, checksum)


def _check_parts(incoming: Incoming, parts: list[Part]) -> str | None:
    """¿Lo que tiene S3 es exactamente el archivo anunciado? None si sí; si no, el motivo."""
    if [p.number for p in parts] != list(range(1, incoming.part_count + 1)):
        return "faltan pedazos del archivo"
    for part in parts[:-1]:
        if part.size != incoming.part_size:
            return "un pedazo llegó con otro tamaño"
    if not 0 < parts[-1].size <= incoming.part_size or sum(p.size for p in parts) != incoming.declared_size:
        return "el tamaño que llegó no coincide con el anunciado"
    if any(not p.checksum or not _valid_checksum(p.checksum) for p in parts):
        return "un pedazo llegó sin su huella sha256"
    return None


def complete(engine: Engine, store: S3Store, artist_id: str, incoming_id: str,
             now: datetime | None = None) -> Incoming:
    """Comprueba con S3 los pedazos, los une y deja la subida en cola para el worker."""
    with Session(engine) as session:
        incoming = _incoming(_own(session, artist_id, incoming_id))
    if incoming.status != UPLOADING:
        raise IncomingError("esa subida ya no está abierta")
    parts = store.parts(incoming.object_key, incoming.upload_id)
    problem = _check_parts(incoming, parts) if parts else "faltan pedazos del archivo"
    if problem is not None:
        # No se puede arreglar desde aquí: se descarta y se avisa.
        _abort_quietly(store, incoming)
        _set(engine, incoming.id, now, status=REJECTED, message=f"{incoming.name}: {problem}; súbelo otra vez")
        raise IncomingError(f"{incoming.name}: {problem}; súbelo otra vez")
    store.complete(incoming.object_key, incoming.upload_id, parts)
    with Session(engine) as session, session.begin():
        # WHERE status = subiendo: si dos "completar" llegan juntos, solo uno encola.
        changed = session.execute(update(IncomingRecord).where(
            IncomingRecord.id == incoming.id, IncomingRecord.status == UPLOADING).values(
            status=QUEUED, updated_at=_now(now),
            part_checksums=json.dumps([p.checksum for p in parts]))).rowcount
    if not changed:
        raise IncomingError("esa subida ya no está abierta")
    with Session(engine) as session:
        return _incoming(session.get(IncomingRecord, incoming.id))


def cancel(engine: Engine, store: S3Store, artist_id: str, incoming_id: str, now: datetime | None = None) -> None:
    """Cancela una subida que todavía no se completa (borra los pedazos de S3)."""
    with Session(engine) as session:
        incoming = _incoming(_own(session, artist_id, incoming_id))
    if incoming.status != UPLOADING:
        raise IncomingError("solo se puede cancelar una subida que todavía no termina")
    _abort_quietly(store, incoming)
    _set(engine, incoming.id, now, status=CANCELLED, seen=True)


def _abort_quietly(store: S3Store, incoming: Incoming) -> None:
    """Descarta los pedazos; si S3 falla, la regla del bucket los borra en un día."""
    try:
        store.abort(incoming.object_key, incoming.upload_id)
    except StorageError as error:
        log.warning("subida %s: no se pudo abortar (%s)", incoming.id, error)


@dataclass(frozen=True)
class Notice:
    """Un aviso de la biblioteca: status es "en_camino", "listo" o "rechazado"."""

    status: str
    name: str
    message: str | None


def notices(engine: Engine, artist_id: str) -> tuple[Notice, ...]:
    """Lo que está en camino y lo que terminó desde la última vez (y lo marca como visto)."""
    with Session(engine) as session, session.begin():
        waiting = session.scalars(select(IncomingRecord).where(
            IncomingRecord.artist_id == artist_id, IncomingRecord.status.in_((QUEUED, PROCESSING)))
            .order_by(IncomingRecord.created_at))
        found = [Notice("en_camino", r.name, None) for r in waiting]
        finished = list(session.scalars(select(IncomingRecord).where(
            IncomingRecord.artist_id == artist_id, IncomingRecord.status.in_(FINISHED),
            IncomingRecord.seen.is_(False)).order_by(IncomingRecord.updated_at).limit(MAX_NOTICES)))
        found += [Notice(r.status, r.name, r.message) for r in finished]
        for record in finished:
            record.seen = True
    return tuple(found)


def has_waiting(engine: Engine, artist_id: str) -> bool:
    """¿Hay archivos que el worker todavía no termina? (la biblioteca se recarga sola)."""
    with Session(engine) as session:
        return bool(session.scalar(select(func.count()).select_from(IncomingRecord).where(
            IncomingRecord.artist_id == artist_id, IncomingRecord.status.in_((QUEUED, PROCESSING)))))


def discard_artist(engine: Engine, store: S3Store | None, artist_id: str) -> None:
    """Antes de borrar una cuenta: descarta de S3 todo lo suyo que siga en camino."""
    with Session(engine) as session:
        pending = [_incoming(r) for r in session.scalars(select(IncomingRecord).where(
            IncomingRecord.artist_id == artist_id, IncomingRecord.status.in_(IN_FLIGHT)))]
    if store is None:
        return
    for incoming in pending:
        if incoming.status == UPLOADING:
            _abort_quietly(store, incoming)
        else:
            _delete_quietly(store, incoming)


# --- 4. Procesar (lo usa el worker) -----------------------------------------


def claim_next(engine: Engine, now: datetime | None = None) -> Incoming | None:
    """Toma la subida en cola más antigua, de forma atómica (como jobs.claim_next)."""
    while True:
        with Session(engine) as session:
            incoming_id = session.scalar(select(IncomingRecord.id).where(IncomingRecord.status == QUEUED)
                                         .order_by(IncomingRecord.updated_at).limit(1))
        if incoming_id is None:
            return None
        with Session(engine) as session, session.begin():
            changed = session.execute(update(IncomingRecord).where(
                IncomingRecord.id == incoming_id, IncomingRecord.status == QUEUED).values(
                status=PROCESSING, updated_at=_now(now))).rowcount
        if changed:
            with Session(engine) as session:
                return _incoming(session.get(IncomingRecord, incoming_id))


class _PartHasher:
    """Envuelve el archivo que se baja de S3 y calcula, al leer, la huella de cada pedazo.

    Así se comprueba la integridad sin escribir el archivo dos veces en el disco.
    """

    def __init__(self, stream: BinaryIO, part_size: int):
        self.stream, self.part_size = stream, part_size
        self.whole = hashlib.sha256()
        self.part = hashlib.sha256()
        self.in_part = 0
        self.checksums: list[str] = []

    def read(self, size: int = -1) -> bytes:
        data = self.stream.read(size)
        self.whole.update(data)
        view = memoryview(data)
        while view:
            take = min(len(view), self.part_size - self.in_part)
            self.part.update(view[:take])
            self.in_part += take
            view = view[take:]
            if self.in_part == self.part_size:
                self._close_part()
        return data

    def _close_part(self) -> None:
        self.checksums.append(base64.b64encode(self.part.digest()).decode())
        self.part, self.in_part = hashlib.sha256(), 0

    def finish(self) -> list[str]:
        if self.in_part:
            self._close_part()
        return self.checksums


def process(engine: Engine, store: S3Store, incoming: Incoming, workspace: Workspace,
            now: datetime | None = None) -> Incoming:
    """Baja, verifica e ingiere UNA subida; después la borra de S3. Devuelve cómo quedó."""
    damaged = uploads.UploadError(f"{incoming.name}: el archivo llegó dañado; súbelo otra vez")
    try:
        if store.size(incoming.object_key) != incoming.declared_size:
            raise uploads.UploadError(f"{incoming.name}: el tamaño que llegó no coincide con el anunciado; "
                                      "súbelo otra vez")
        reader = _PartHasher(store.open(incoming.object_key), incoming.part_size)

        def verify(written: int) -> None:
            # Se llama después de copiar y ANTES de revisar e ingerir (ver store_upload).
            if written != incoming.declared_size or reader.finish() != list(incoming.part_checksums):
                raise damaged

        uploads.store_upload(workspace, incoming.name, reader, verify=verify)
        _set(engine, incoming.id, now, status=DONE, message=None, sha256=reader.whole.hexdigest())
    except uploads.UploadError as error:
        _set(engine, incoming.id, now, status=REJECTED, message=str(error))
    except StorageError as error:
        log.warning("subida %s: %s", incoming.id, error)
        _set(engine, incoming.id, now, status=REJECTED,
             message=f"{incoming.name}: no se pudo traer el archivo; súbelo otra vez")
    finally:
        # Pase lo que pase, el archivo no se queda en la zona de llegada.
        _delete_quietly(store, incoming)
    with Session(engine) as session:
        return _incoming(session.get(IncomingRecord, incoming.id))


def reject(engine: Engine, store: S3Store, incoming: Incoming, message: str, now: datetime | None = None) -> None:
    """Rechaza una subida sin procesarla (p. ej., la cuenta ya no está activa) y la borra de S3."""
    _set(engine, incoming.id, now, status=REJECTED, message=message)
    _delete_quietly(store, incoming)


def _delete_quietly(store: S3Store, incoming: Incoming) -> None:
    try:
        store.delete(incoming.object_key)
    except StorageError as error:
        # La regla del bucket lo borra en un día; aquí solo queda registrado.
        log.warning("subida %s: no se pudo borrar de S3 (%s)", incoming.id, error)


def recover(engine: Engine, now: datetime | None = None) -> int:
    """Al arrancar el worker: lo que quedó "procesando" vuelve a la cola. Devuelve cuántas."""
    now = _now(now)
    with Session(engine) as session, session.begin():
        return session.execute(update(IncomingRecord).where(
            IncomingRecord.status == PROCESSING, IncomingRecord.updated_at < now - STALE_PROCESSING)
            .values(status=QUEUED, updated_at=now)).rowcount


def expire_stale(engine: Engine, now: datetime | None = None) -> int:
    """Las subidas que nunca se completaron vencen (S3 ya borró sus pedazos). Devuelve cuántas."""
    now = _now(now)
    with Session(engine) as session, session.begin():
        return session.execute(update(IncomingRecord).where(
            IncomingRecord.status == UPLOADING, IncomingRecord.created_at < now - UPLOAD_WINDOW)
            .values(status=EXPIRED, updated_at=now, seen=True)).rowcount
