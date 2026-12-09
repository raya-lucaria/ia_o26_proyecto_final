"""Pruebas del Paso 45: recepción y celdas separadas dentro del código.

Qué se comprueba:
    - Cada base tiene SOLO sus tablas: la de una celda no tiene sesiones ni
      llaves; la de la recepción no tiene trabajos.
    - Aislamiento: una celda no puede leer los trabajos de otra, ni abrirse
      con un id manipulado, ni "revivir" la carpeta de una cuenta borrada.
    - El worker reparte por turnos y nunca ejecuta una fila ajena.
    - La migración reparte los datos viejos a la celda correcta (y es idempotente).
    - Exportar, borrar, respaldos y señales de uso siguen completos.
"""

import json
import sqlite3
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, func, inspect, select, text
from sqlalchemy.orm import Session

from genevieve import backup, cell_migration, cells, jobs, privacy, self_improve, worker
from genevieve.accounts import CellRecord, assigned_cell, open_database, register_artist
from genevieve.model_client import ScriptedModel
from genevieve.workspace import WorkspaceError, create_workspace

RAIZ = Path(__file__).resolve().parents[1]


@pytest.fixture
def recepcion(tmp_path):
    motor = open_database(f"sqlite:///{tmp_path / 'g.db'}")
    yield motor, tmp_path / "accounts"
    cells.close_all()


def _alta(recepcion):
    motor, raiz = recepcion
    cuenta, _ = register_artist(motor, "MX", raiz)
    return cuenta.id


def _tablas(motor):
    return set(inspect(motor).get_table_names()) - {"alembic_version"}


# --- Cada base con sus tablas ---------------------------------------------------


def test_la_celda_y_la_recepcion_no_comparten_tablas(recepcion):
    motor, raiz = recepcion
    celda = cells.cell_for(_alta(recepcion), raiz)
    assert _tablas(celda.engine) == {"jobs", "incoming_uploads"}
    en_recepcion = _tablas(motor)
    # Nada de lo de una artista en la base compartida...
    assert not en_recepcion & {"jobs", "incoming_uploads"}
    # ...y nada de la recepción (sesiones, llaves, identidades) en la celda.
    assert {"sessions", "model_keys", "identities", "instagram_connections", "cells"} <= en_recepcion


def test_la_base_de_la_celda_vive_en_su_carpeta_cerrada(recepcion):
    _, raiz = recepcion
    artist_id = _alta(recepcion)
    celda = cells.cell_for(artist_id, raiz)
    archivo = cells.cell_db_path(celda.workspace)
    assert archivo == raiz / artist_id / "cell.db" and archivo.exists()
    assert archivo.stat().st_mode & 0o777 == 0o600
    assert archivo.parent.stat().st_mode & 0o777 == 0o700
    assert celda.name == f"celda-{artist_id}"
    # Marcada con la última migración de celda (Alembic sabe que está al día).
    version = sqlite3.connect(archivo).execute("SELECT version_num FROM alembic_version").fetchone()
    assert version == (cells.CELL_SCHEMA_HEAD,)


def test_el_alta_asigna_su_celda(recepcion):
    motor, _ = recepcion
    artist_id = _alta(recepcion)
    with Session(motor) as session:
        assert session.get(CellRecord, artist_id).name == f"celda-{artist_id}"
    assert assigned_cell(motor, artist_id) == f"celda-{artist_id}"


def test_una_cuenta_de_antes_recibe_su_celda(recepcion):
    motor, _ = recepcion
    artist_id = _alta(recepcion)
    with Session(motor) as session, session.begin():
        session.execute(text("DELETE FROM cells"))
    assert assigned_cell(motor, artist_id) == f"celda-{artist_id}"


# --- Aislamiento ------------------------------------------------------------------


@pytest.mark.parametrize("malo", ["../ART-1a2b3c4d5e6f", "ART-1A2B3C4D5E6F", "ART-xyz", "", "ART-1a2b3c4d5e6f/.."])
def test_un_id_manipulado_no_abre_ninguna_celda(recepcion, malo):
    _, raiz = recepcion
    with pytest.raises(WorkspaceError):
        cells.cell_for(malo, raiz)


def test_una_celda_sin_carpeta_no_se_crea(recepcion):
    _, raiz = recepcion
    with pytest.raises(cells.CellError):
        cells.cell_for("ART-000000000000", raiz)
    assert not (raiz / "ART-000000000000").exists()


def test_una_celda_no_ve_los_trabajos_de_otra(recepcion):
    _, raiz = recepcion
    a, b = _alta(recepcion), _alta(recepcion)
    celda_a, celda_b = cells.cell_for(a, raiz), cells.cell_for(b, raiz)
    trabajo = jobs.enqueue(celda_a.engine, a, "prepara un carrusel")
    # Bases distintas, archivos distintos.
    assert celda_a.engine.url.database != celda_b.engine.url.database
    assert jobs.list_jobs(celda_b.engine, b) == ()
    # Ni pidiendo el id exacto desde la celda de B (no está en su base)...
    with pytest.raises(jobs.JobError):
        jobs.get_job(celda_b.engine, b, trabajo.id)
    # ...ni desde la celda de A haciéndose pasar por B (la columna artist_id sigue filtrando).
    with pytest.raises(jobs.JobError):
        jobs.get_job(celda_a.engine, b, trabajo.id)
    assert jobs.claim_next(celda_b.engine) is None


def test_la_base_de_una_celda_no_contiene_nada_de_otra(recepcion):
    _, raiz = recepcion
    a, b = _alta(recepcion), _alta(recepcion)
    jobs.enqueue(cells.cell_for(a, raiz).engine, a, "encargo secreto de A")
    jobs.enqueue(cells.cell_for(b, raiz).engine, b, "encargo de B")
    cells.close_all()
    contenido_b = b"".join(p.read_bytes() for p in (raiz / b).glob("cell.db*"))
    assert b"encargo secreto de A" not in contenido_b and a.encode() not in contenido_b


# --- El worker --------------------------------------------------------------------


def _sin_modelo(_artist_id):
    return ScriptedModel([])


def test_el_worker_reparte_por_turnos(recepcion):
    motor, raiz = recepcion
    a, b = _alta(recepcion), _alta(recepcion)
    for i in range(3):
        jobs.enqueue(cells.cell_for(a, raiz).engine, a, f"encargo {i}")
    jobs.enqueue(cells.cell_for(b, raiz).engine, b, "encargo de B")
    # Sin perfil, cada trabajo termina en error al instante: sirve para ver el orden.
    primeros = [worker.run_one(motor, _sin_modelo, raiz).artist_id for _ in range(2)]
    # B no espera a que A vacíe su cola: entra en uno de los dos primeros turnos.
    assert set(primeros) == {a, b}


def test_el_worker_no_ejecuta_una_fila_ajena(recepcion):
    motor, raiz = recepcion
    a, b = _alta(recepcion), _alta(recepcion)
    # Una fila de B que (por un error o un ataque) apareció en la base de A.
    ajeno = jobs.enqueue(cells.cell_for(a, raiz).engine, b, "intruso")
    hecho = worker.run_one(motor, _sin_modelo, raiz)
    assert hecho.id == ajeno.id and hecho.status == "error"
    assert "no pertenece a esta celda" in hecho.stop_reason


def test_la_limpieza_y_la_recuperacion_recorren_las_celdas(recepcion):
    motor, raiz = recepcion
    a = _alta(recepcion)
    celda = cells.cell_for(a, raiz).engine
    jobs.enqueue(celda, a, "encargo")
    hace_dos_horas = datetime(2020, 1, 1, tzinfo=timezone.utc)
    jobs.claim_next(celda, now=hace_dos_horas)
    assert worker.recover_cells(motor, raiz) == (1, 0)
    assert worker.cleanup(motor, data_root=raiz) >= 0


# --- Migración de los datos de antes ----------------------------------------------


def _base_vieja(tmp_path, monkeypatch, raiz):
    """Una base compartida como la del servidor antes del Paso 45, con datos de dos artistas."""
    url = f"sqlite:///{tmp_path / 'vieja.db'}"
    monkeypatch.setenv("GENEVIEVE_DATABASE_URL", url)
    command.upgrade(Config(str(RAIZ / "alembic.ini")), "head")
    motor = create_engine(url)
    ids = ["ART-aaaaaaaaaaaa", "ART-bbbbbbbbbbbb"]
    ahora = datetime.now(timezone.utc)
    with motor.begin() as con:
        for n, artist_id in enumerate(ids):
            create_workspace(artist_id, raiz)
            con.execute(text("INSERT INTO artists VALUES (:i, 'MX', :t, 'activa')"), {"i": artist_id, "t": ahora})
            for k in range(n + 1):   # A tiene 1 trabajo, B tiene 2
                con.execute(text(
                    "INSERT INTO jobs (id, artist_id, task, autonomy, media_ids, publish_languages, status, "
                    "created_at, proposal_ids, notes, steps, tool_calls, failures) VALUES "
                    "(:id, :a, :task, 1, '[]', '[]', 'completado', :t, '[]', '[]', 0, 0, 0)"),
                    {"id": f"JOB-{n}{k}0000000000"[:16], "a": artist_id, "task": f"tarea {artist_id} {k}", "t": ahora})
        con.execute(text(
            "INSERT INTO incoming_uploads (id, artist_id, object_key, upload_id, name, kind, declared_size, "
            "part_size, part_count, status, part_checksums, created_at, updated_at, seen) VALUES "
            "('INC-000000000001', :a, 'entrantes/x', 'u', 'a.jpg', 'image', 10, 10, 1, 'listo', '[]', :t, :t, 0)"),
            {"a": ids[1], "t": ahora})
    motor.dispose()
    return url, ids


def test_la_migracion_reparte_cada_fila_a_su_celda(tmp_path, monkeypatch):
    raiz = tmp_path / "accounts"
    url, (a, b) = _base_vieja(tmp_path, monkeypatch, raiz)
    resumen = cell_migration.migrate_all(url, raiz)
    assert len(resumen) == 2
    celda_a, celda_b = cells.cell_for(a, raiz).engine, cells.cell_for(b, raiz).engine
    assert {j.artist_id for j in jobs.list_jobs(celda_a, a)} == {a} and len(jobs.list_jobs(celda_a, a)) == 1
    assert len(jobs.list_jobs(celda_b, b)) == 2
    with Session(celda_a) as s:
        assert s.scalar(select(func.count()).select_from(jobs.JobRecord).where(jobs.JobRecord.artist_id == b)) == 0
    with celda_b.connect() as con:
        assert con.execute(text("SELECT count(*) FROM incoming_uploads")).scalar() == 1
    # Correrla otra vez no duplica nada.
    cell_migration.migrate_all(url, raiz)
    assert len(jobs.list_jobs(celda_b, b)) == 2
    # Cada una con su celda asignada, y el original intacto como respaldo.
    control = create_engine(url)
    with control.connect() as con:
        assert con.execute(text("SELECT count(*) FROM cells")).scalar() == 2
        assert con.execute(text("SELECT count(*) FROM jobs")).scalar() == 3
    cells.close_all()


# --- Exportar, borrar, respaldos y señales ----------------------------------------


def test_exportar_trae_sus_trabajos_pero_no_el_archivo_de_la_base(recepcion, tmp_path):
    motor, raiz = recepcion
    artist_id = _alta(recepcion)
    celda = cells.cell_for(artist_id, raiz)
    jobs.enqueue(celda.engine, artist_id, "mi encargo")
    destino = privacy.export_zip(motor, artist_id, celda.workspace, tmp_path / "x.zip")
    with zipfile.ZipFile(destino) as z:
        nombres = z.namelist()
        cuenta = json.loads(z.read("cuenta.json"))
    assert [j["task"] for j in cuenta["jobs"]] == ["mi encargo"]
    assert not any("cell.db" in n for n in nombres)


def test_borrar_quita_la_celda_y_las_copias_viejas(tmp_path, monkeypatch):
    raiz = tmp_path / "accounts"
    url, (a, b) = _base_vieja(tmp_path, monkeypatch, raiz)
    cell_migration.migrate_all(url, raiz)
    motor = open_database(url)
    privacy.delete_account(motor, b, cells.cell_for(b, raiz).workspace)
    assert not (raiz / b).exists()
    with motor.connect() as con:
        # Ni en la tabla vieja (respaldo) quedan sus filas, ni su asignación de celda.
        assert con.execute(text("SELECT count(*) FROM jobs WHERE artist_id = :b"), {"b": b}).scalar() == 0
        assert con.execute(text("SELECT count(*) FROM incoming_uploads")).scalar() == 0
        assert con.execute(text("SELECT count(*) FROM cells WHERE artist_id = :b"), {"b": b}).scalar() == 0
        # Lo de la otra artista sigue intacto.
        assert con.execute(text("SELECT count(*) FROM jobs WHERE artist_id = :a"), {"a": a}).scalar() == 1
    assert len(jobs.list_jobs(cells.cell_for(a, raiz).engine, a)) == 1
    cells.close_all()


def test_respaldo_coherente_de_cada_celda(recepcion, tmp_path):
    _, raiz = recepcion
    a, b = _alta(recepcion), _alta(recepcion)
    jobs.enqueue(cells.cell_for(a, raiz).engine, a, "encargo")
    cells.cell_for(b, raiz)
    copias = tmp_path / "copias"
    hechas = backup.snapshot_cells(raiz, copias)
    assert sorted(p.name for p in hechas) == sorted([f"{a}.db", f"{b}.db"])
    assert sqlite3.connect(copias / "cells" / f"{a}.db").execute("SELECT task FROM jobs").fetchone() == ("encargo",)
    assert all(p.stat().st_mode & 0o777 == 0o600 for p in hechas)
    # Una artista que ya no existe sale de las copias.
    cells.close_cell(b, raiz)
    import shutil
    shutil.rmtree(raiz / b)
    backup.snapshot_cells(raiz, copias)
    assert not (copias / "cells" / f"{b}.db").exists()


def test_las_senales_de_uso_suman_todas_las_celdas(recepcion):
    motor, raiz = recepcion
    a, b = _alta(recepcion), _alta(recepcion)
    jobs.enqueue(cells.cell_for(a, raiz).engine, a, "uno")
    jobs.enqueue(cells.cell_for(b, raiz).engine, b, "dos")
    assert self_improve.usage_signals(motor, raiz) == {jobs.QUEUED: 2}
