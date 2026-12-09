"""Pruebas del Día 9: cola de trabajos (jobs.py), worker (worker.py) y sus páginas.

El worker usa el MODELO FALSO (ScriptedModel) a través de su "fábrica de
modelos": ninguna prueba gasta tokens ni usa la red.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_jobs.py
"""

# logging: revisar lo que el worker escribe en su registro.
import logging

# re: sacar ids de las páginas. shutil: copiar el perfil sintético.
import re
import shutil

# datetime, timedelta y timezone: mover el reloj.
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

# Pillow: una foto sintética.
from PIL import Image

from genevieve import auth, cells, jobs, key_store, worker
from genevieve.media import ingest_media
from genevieve.model_client import ModelReply, ScriptedModel
from genevieve.paths import REPO_ROOT
from genevieve.workspace import workspace_for

# El montaje de la web y el guion del camino feliz del harness.
from test_harness import _camino_feliz
from test_web import _cliente, _csrf, _entrar, app  # noqa: F401  (app es un fixture)

SINTETICOS = REPO_ROOT / "data" / "synthetic"


@pytest.fixture
def artista(app):
    """Artista con sesión, perfil sintético, una foto vinculada a M-01 y su OpenRouter conectado."""
    cliente = _cliente(app)
    _entrar(cliente)
    artist_id = re.search(r"ART-[0-9a-f]{12}", cliente.get("/").text).group(0)
    carpeta = workspace_for(artist_id, app.state.settings.data_root)
    shutil.copy(SINTETICOS / "artist_profile.json", carpeta.profile_path)
    foto = carpeta.root / "muelle.jpg"
    Image.new("RGB", (1000, 1300), (90, 110, 140)).save(foto, "JPEG")
    info = ingest_media(foto, carpeta.media_dir, material_id="M-01")
    foto.unlink()
    key_store.save_model_key(app.state.engine, app.state.settings.master_key, artist_id, "sk-or-v1-falsa")
    return {"cliente": cliente, "id": artist_id, "carpeta": carpeta, "media": info.id}


def _pedir(cliente, tarea="Prepara una publicación con la foto del muelle.", autonomy=2):
    return cliente.post("/trabajos", data={"csrf_token": _csrf(cliente), "task": tarea, "autonomy": autonomy})


def _trabajar(app, *guiones):
    """Ejecuta trabajos de la cola, cada uno con su guion de modelo falso."""
    pendientes = list(guiones)
    modelos = []

    def fabrica(artist_id):
        modelos.append(ScriptedModel(pendientes.pop(0)))
        return modelos[-1]

    settings = app.state.settings
    resultados = [worker.run_one(app.state.engine, fabrica, settings.data_root, settings.data_root.parent / "shared")
                  for _ in guiones]
    return resultados, modelos


# --- Pedir un trabajo -------------------------------------------------------


def test_sin_openrouter_no_se_puede_pedir(app):
    cliente = _cliente(app)
    _entrar(cliente)
    assert "conecta tu cuenta de OpenRouter" in cliente.get("/trabajos").text
    artist_id = re.search(r"ART-[0-9a-f]{12}", cliente.get("/").text).group(0)
    shutil.copy(SINTETICOS / "artist_profile.json",
                workspace_for(artist_id, app.state.settings.data_root).profile_path)
    respuesta = _pedir(cliente)
    assert respuesta.status_code == 400 and "Primero conecta tu cuenta de OpenRouter" in respuesta.text


def test_de_punta_a_punta(app, artista):
    cliente = artista["cliente"]
    respuesta = _pedir(cliente)
    assert respuesta.status_code == 303
    pagina = cliente.get(respuesta.headers["location"]).text
    assert "En cola" in pagina and 'http-equiv="refresh"' in pagina and "Cancelar" in pagina

    (trabajo,), _ = _trabajar(app, _camino_feliz(artista["media"]))
    assert trabajo.status == "completado" and len(trabajo.proposal_ids) == 1
    pagina = cliente.get(f"/trabajos/{trabajo.id}").text
    # Se muestra lo GUARDADO (con su id y su estado) y se aclara qué es el mensaje del modelo.
    assert f"/propuestas/{trabajo.proposal_ids[0]}" in pagina and "por revisar" in pagina
    assert "Lo que cuenta es lo guardado" in pagina and 'http-equiv="refresh"' not in pagina
    # La traza del trabajo quedó en la carpeta de la artista, con el mismo id.
    assert (artista["carpeta"].traces_dir / f"{trabajo.id}.jsonl").exists()


def test_el_aviso_del_modelo_que_miente_se_muestra(app, artista):
    _pedir(artista["cliente"])
    (trabajo,), _ = _trabajar(app, [ModelReply("Listo, guardé tu propuesta.")])
    pagina = artista["cliente"].get(f"/trabajos/{trabajo.id}").text
    assert "Aviso: El modelo dice que guardó algo" in pagina
    assert "no dejó ninguna propuesta guardada" in pagina


@pytest.mark.parametrize("tarea, autonomia, motivo", [
    ("   ", 2, "Escribe qué quieres"),
    ("x" * 1001, 2, "demasiado largo"),
    ("Publica todo.", 3, "autonomía"),
])
def test_encargos_invalidos(artista, tarea, autonomia, motivo):
    respuesta = _pedir(artista["cliente"], tarea, autonomia)
    assert respuesta.status_code == 400 and motivo in respuesta.text


def test_limite_de_pendientes_y_diario(app, artista, monkeypatch):
    cliente = artista["cliente"]
    for _ in range(jobs.MAX_PENDING_PER_ARTIST):
        assert _pedir(cliente).status_code == 303
    assert "trabajos pendientes" in _pedir(cliente).text
    _trabajar(app, *([[ModelReply("ok")]] * jobs.MAX_PENDING_PER_ARTIST))
    monkeypatch.setattr(jobs, "MAX_JOBS_PER_DAY", jobs.MAX_PENDING_PER_ARTIST)
    assert "máximo de 3 trabajos en 24 horas" in _pedir(cliente).text


def _celda(app, artist_id):
    """La base de la celda de una artista (Paso 45: ahí viven sus trabajos y subidas)."""
    return cells.cell_for(artist_id, app.state.settings.data_root).engine


# --- Cancelar y aislamiento -------------------------------------------------


def test_cancelar_en_cola(app, artista):
    cliente = artista["cliente"]
    job_id = _pedir(cliente).headers["location"].rsplit("/", 1)[1]
    assert cliente.post(f"/trabajos/{job_id}/cancelar", data={"csrf_token": _csrf(cliente)}).status_code == 303
    assert jobs.get_job(_celda(app, artista["id"]), artista["id"], job_id).status == "cancelado"
    # El worker ya no lo toma.
    assert jobs.claim_next(_celda(app, artista["id"])) is None
    # Ni se cancela dos veces.
    assert cliente.post(f"/trabajos/{job_id}/cancelar", data={"csrf_token": _csrf(cliente)}).status_code == 400


def test_otra_artista_no_ve_ni_cancela(app, artista):
    job_id = _pedir(artista["cliente"]).headers["location"].rsplit("/", 1)[1]
    otra = _cliente(app)
    _entrar(otra, "b@ejemplo.mx")
    assert otra.get(f"/trabajos/{job_id}").status_code == 404
    assert otra.post(f"/trabajos/{job_id}/cancelar", data={"csrf_token": _csrf(otra)}).status_code == 404
    assert job_id not in otra.get("/trabajos").text


# --- El worker --------------------------------------------------------------


def test_tomar_un_trabajo_es_atomico(app, artista):
    _pedir(artista["cliente"])
    assert jobs.claim_next(_celda(app, artista["id"])).status == "en_curso"
    assert jobs.claim_next(_celda(app, artista["id"])) is None


def test_un_fallo_inesperado_no_tumba_al_worker(app, artista, caplog):
    cliente = artista["cliente"]
    _pedir(cliente, "primero")
    _pedir(cliente, "segundo")

    def explota(_mensajes):
        raise RuntimeError("datos privados que no deben salir")

    with caplog.at_level(logging.INFO, logger="genevieve.worker"):
        (primero, segundo), _ = _trabajar(app, [explota], [ModelReply("ok")])
    assert primero.status == "error" and "falló sin completarse" in primero.stop_reason
    # Ni el trabajo ni el registro del servidor guardan el mensaje con datos privados.
    assert "datos privados" not in primero.stop_reason and "datos privados" not in caplog.text
    assert segundo.status == "completado"


def test_clave_desconectada_despues_de_pedir(app, artista):
    _pedir(artista["cliente"])
    key_store.delete_model_key(app.state.engine, artista["id"])
    settings = app.state.settings

    def fabrica(artist_id):
        return key_store.model_for(app.state.engine, settings.master_key, artist_id)

    trabajo = worker.run_one(app.state.engine, fabrica, settings.data_root)
    assert trabajo.status == "error" and "no ha conectado su cuenta de OpenRouter" in trabajo.stop_reason


def test_sin_perfil_al_ejecutar(app, artista):
    _pedir(artista["cliente"])
    artista["carpeta"].profile_path.unlink()
    (trabajo,), modelos = _trabajar(app, [ModelReply("no debería llegar aquí")])
    assert trabajo.status == "error" and "primero crea tu perfil" in trabajo.stop_reason
    assert modelos == []   # El modelo ni siquiera se creó: no se gastó nada.


def test_trabajos_colgados_se_marcan_interrumpidos(app, artista):
    _pedir(artista["cliente"])
    hace_dos_horas = datetime.now(timezone.utc) - timedelta(hours=2)
    trabajo = jobs.claim_next(_celda(app, artista["id"]), now=hace_dos_horas)
    assert jobs.recover_stale(_celda(app, artista["id"])) == 1
    assert jobs.get_job(_celda(app, artista["id"]), artista["id"], trabajo.id).status == "interrumpido"


def test_limpieza_de_la_base(app, artista):
    motor = app.state.engine
    antes = datetime.now(timezone.utc) - timedelta(days=40)
    auth.create_session(motor, artista["id"], now=antes)                    # sesión caducada
    auth.create_oauth_state(motor, "google", {}, now=antes)                 # estado vencido
    auth.request_login_link(motor, "viejo@ejemplo.mx", "1.1.1.1", now=antes)  # enlace caducado
    # La sesión abierta de la artista sigue viva tras limpiar.
    # (sesión + estado + enlace + las dos huellas del límite de intentos: correo e IP)
    assert worker.cleanup(motor) >= 5
    assert "Tu cuenta:" in artista["cliente"].get("/").text
    # No queda ninguna huella vieja de correo o IP.
    with Session(motor) as sesion:
        assert sesion.scalar(select(func.count()).select_from(auth.RateEventRecord).where(
            auth.RateEventRecord.created_at < datetime.now(timezone.utc) - auth.RATE_WINDOW)) == 0
