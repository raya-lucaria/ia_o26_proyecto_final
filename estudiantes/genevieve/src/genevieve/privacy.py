"""Privacidad de cada artista: consentimiento, exportar sus datos y borrar su cuenta (Día 11).

Por qué existe:
    Genevieve guarda material real (fotos, videos, música, textos) de
    personas reales. La ley mexicana de protección de datos (LFPDPPP) y el
    respeto básico piden tres cosas, que aquí son código:

    1. CONSENTIMIENTO informado y versionado. Antes de subir material o de
       pedirle algo a Genevieve, la artista acepta el aviso de privacidad y
       entiende que lo que Genevieve mira (imágenes y textos) se envía al
       proveedor del modelo a través de SU cuenta de OpenRouter. Si el aviso
       cambia (CONSENT_VERSION), se le vuelve a pedir.
    2. ACCESO (exportar): un ZIP con todo lo suyo: perfil, publicaciones,
       material original y editado, propuestas, decisiones, trazas y los
       datos de su cuenta. Lo único que no incluye es su clave de OpenRouter
       (es un secreto; está cifrada y ella la tiene en OpenRouter).
    3. CANCELACIÓN (borrar): su carpeta completa (que incluye la base de su
       celda, con sus trabajos y subidas) y todas sus filas en la base de la
       recepción (sesiones, identidades, clave, preferencias, consentimientos,
       la asignación de celda y la cuenta). Es definitivo.

No usa ningún modelo de lenguaje.
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# json: los datos de la cuenta dentro del ZIP. shutil: borrar la carpeta.
import json
import shutil

# zipfile: el archivo de exportación.
import zipfile

# datetime y timezone: fechas en UTC.
from datetime import datetime, timezone

# Path representa una ruta de archivo.
from pathlib import Path

# SQLAlchemy: tablas, consultas y sesiones.
from sqlalchemy import DateTime, ForeignKey, Integer, String, delete, inspect, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Mapped, Session, mapped_column

from genevieve import auth, instagram, jobs, key_store, preferences, waitlist
from genevieve.accounts import ArtistRecord, Base, CellRecord, get_account
from genevieve.cells import cell_db_files, cell_for, close_cell
from genevieve.workspace import Workspace

# Tablas que vivían en la base compartida antes del Paso 45. La migración a celdas
# las COPIA y deja el original como respaldo para volver atrás; al borrar una cuenta,
# sus filas se borran también de esa copia (si la tabla sigue existiendo).
LEGACY_CELL_TABLES = ("jobs", "incoming_uploads")

# Versión de lo que se acepta (aviso de privacidad, términos, edad mínima). Cambiarla
# hace que se vuelva a pedir el consentimiento. ".2": se añadieron los términos y la edad. 2026-11-02: el formulario externo del estudio.
# 2026-11-05: Genevieve es solo para artistas y solo para obra hecha por personas (sin IA generativa).
CONSENT_VERSION = "2026-11-05"


class ConsentRecord(Base):
    """Un consentimiento dado (se conservan todos: es la prueba de cuándo aceptó qué)."""

    __tablename__ = "consents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    artist_id: Mapped[str] = mapped_column(ForeignKey("artists.id"), index=True)
    version: Mapped[str] = mapped_column(String(16))
    accepted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


def has_consent(engine: Engine, artist_id: str) -> bool:
    """¿Aceptó la versión ACTUAL del aviso?"""
    with Session(engine) as session:
        return session.scalar(select(ConsentRecord.id).where(
            ConsentRecord.artist_id == artist_id, ConsentRecord.version == CONSENT_VERSION)) is not None


def record_consent(engine: Engine, artist_id: str, now: datetime | None = None) -> None:
    with Session(engine) as session, session.begin():
        session.add(ConsentRecord(artist_id=artist_id, version=CONSENT_VERSION,
                                  accepted_at=now or datetime.now(timezone.utc)))


# --- Exportar ---------------------------------------------------------------


def _account_data(engine: Engine, artist_id: str, cell_engine: Engine) -> dict:
    """Lo que la base sabe de ella, en JSON (sin secretos ni huellas de sesión)."""
    account = get_account(engine, artist_id)
    appearance = preferences.get_appearance(engine, artist_id)
    with Session(engine) as session:
        identities = session.scalars(select(auth.IdentityRecord).where(auth.IdentityRecord.artist_id == artist_id))
        identity_list = [{"provider": i.provider, "subject": i.subject} for i in identities]
        consents = session.scalars(select(ConsentRecord).where(ConsentRecord.artist_id == artist_id))
        consent_list = [{"version": c.version, "accepted_at": str(c.accepted_at)} for c in consents]
        # Su solicitud de la lista de espera (Paso 31), si entró con una aprobada.
        emails = [i["subject"] for i in identity_list if i["provider"] == auth.EMAIL]
        requests = session.scalars(select(waitlist.AccessRequestRecord).where(
            waitlist.AccessRequestRecord.email.in_(emails))) if emails else []
        request_list = [{"artist_name": r.artist_name, "discipline": r.discipline, "link": r.link,
                         "statement": r.statement, "status": r.status, "created_at": str(r.created_at)}
                        for r in requests]
    return {
        "account": {"id": account.id, "region": account.region, "created_at": account.created_at.isoformat(),
                    "status": account.status},
        "identities": identity_list,
        "preferences": {"theme": appearance.theme, "accent": appearance.accent, "language": appearance.language},
        "openrouter_connected": key_store.has_model_key(engine, artist_id),
        "consents": consent_list,
        "waitlist": request_list,
        "jobs": [{"id": j.id, "task": j.task, "status": j.status, "created_at": j.created_at.isoformat(),
                  "media_ids": list(j.media_ids), "publish_languages": list(j.publish_languages),
                  "proposal_ids": list(j.proposal_ids), "notes": list(j.notes), "stop_reason": j.stop_reason,
                  "final_text": j.final_text}
                 # Sus trabajos viven en la base de SU celda (Paso 45).
                 for j in jobs.list_jobs(cell_engine, artist_id, limit=10_000)],
        "exported_at": datetime.now(timezone.utc).isoformat(),
    }


def export_zip(engine: Engine, artist_id: str, workspace: Workspace, destination: Path) -> Path:
    """Escribe en destination un ZIP con TODOS sus datos y devuelve su ruta."""
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    cell = cell_for(artist_id, workspace.root.parent)
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("cuenta.json", json.dumps(_account_data(engine, artist_id, cell.engine), ensure_ascii=False, indent=2))
        # La base de la celda no va como archivo: sus datos ya están en cuenta.json, legibles.
        skip = set(cell_db_files(workspace))
        for path in sorted(workspace.root.rglob("*")):
            if path in skip:
                continue
            # Los temporales de subidas a medias no son datos suyos.
            if path.is_file() and "uploads" not in path.relative_to(workspace.root).parts:
                archive.write(path, Path("carpeta") / path.relative_to(workspace.root))
    return destination


# --- Borrar -----------------------------------------------------------------


def delete_account(engine: Engine, artist_id: str, workspace: Workspace) -> None:
    """Borra DEFINITIVAMENTE su cuenta: la carpeta y todas sus filas.

    Primero la carpeta (sus obras), después la base. Si algo fallara a mitad,
    lo que queda en la base ya no tiene datos creativos detrás.
    """
    # Primero se cierra la base de su celda: vive DENTRO de su carpeta (Paso 45).
    close_cell(artist_id, workspace.root.parent)
    if workspace.root.exists():
        shutil.rmtree(workspace.root)
    with Session(engine) as session, session.begin():
        emails = [i.subject for i in session.scalars(select(auth.IdentityRecord).where(
            auth.IdentityRecord.artist_id == artist_id, auth.IdentityRecord.provider == auth.EMAIL))]
        if emails:
            session.execute(delete(auth.LoginLinkRecord).where(auth.LoginLinkRecord.email.in_(emails)))
            # Su solicitud de la lista de espera se va con la cuenta (Paso 31).
            session.execute(delete(waitlist.AccessRequestRecord).where(waitlist.AccessRequestRecord.email.in_(emails)))
        # instagram.InstagramConnectionRecord: el acceso a su Instagram se borra con la cuenta (Paso 42).
        for table in (auth.SessionRecord, auth.IdentityRecord, key_store.ModelKeyRecord,
                      instagram.InstagramConnectionRecord,
                      # Sus trabajos y subidas en camino (Paso 44) vivían aquí; desde el Paso 45
                      # están en la base de su celda, que se fue con la carpeta.
                      preferences.PreferencesRecord, ConsentRecord, CellRecord):
            session.execute(delete(table).where(table.artist_id == artist_id))
        existing = set(inspect(session.connection()).get_table_names())
        for legacy in LEGACY_CELL_TABLES:
            if legacy in existing:
                session.execute(text(f"DELETE FROM {legacy} WHERE artist_id = :a"), {"a": artist_id})
        session.execute(delete(ArtistRecord).where(ArtistRecord.id == artist_id))
