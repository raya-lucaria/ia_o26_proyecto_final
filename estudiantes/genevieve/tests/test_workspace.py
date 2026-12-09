"""Pruebas de la base multiartista (Día 6).

Cubren workspace.py (carpetas por artista), accounts.py (registro en
SQLite), metrics_import.py (entrada opcional de métricas) y, sobre todo,
el AISLAMIENTO: una artista nunca ve el material, las propuestas ni las
trazas de otra.

Todo vive en carpetas temporales de pytest y usa el modelo FALSO: ninguna
prueba gasta tokens ni usa la red.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_workspace.py
"""

# asyncio: el cliente MCP es asíncrono.
import asyncio

# json y shutil: copiar el perfil sintético y leer posts.json.
import json
import shutil

# datetime y timezone: fechas de alta.
from datetime import timezone

import pytest

# Pillow: una foto sintética.
from PIL import Image

from mcp import Client

from genevieve.accounts import (
    SUSPENDED,
    AccountError,
    active_workspace,
    get_account,
    list_accounts,
    open_database,
    register_artist,
    set_status,
)
from genevieve.agent_runner import AgentJob
from genevieve.media import ingest_media
from genevieve.metrics_import import import_posts
from genevieve.model_client import ModelReply, ScriptedModel, call
from genevieve.paths import REPO_ROOT
from genevieve.validation import ValidationError
from genevieve.workspace import WorkspaceError, runner_for, server_for, trends_path_for, workspace_for

SINTETICOS = REPO_ROOT / "data" / "synthetic"


@pytest.fixture
def plataforma(tmp_path):
    """Base de datos y carpetas temporales, con dos artistas con perfil."""
    motor = open_database(f"sqlite:///{tmp_path / 'genevieve.db'}")
    raiz, compartido = tmp_path / "accounts", tmp_path / "shared"
    cuenta_a, carpeta_a = register_artist(motor, "MX", raiz)
    cuenta_b, carpeta_b = register_artist(motor, "MX", raiz)
    for carpeta in (carpeta_a, carpeta_b):
        shutil.copy(SINTETICOS / "artist_profile.json", carpeta.profile_path)
    return {"motor": motor, "raiz": raiz, "compartido": compartido,
            "a": (cuenta_a, carpeta_a), "b": (cuenta_b, carpeta_b), "tmp": tmp_path}


def _foto(plataforma, carpeta, color):
    archivo = plataforma["tmp"] / f"foto_{color[0]}.jpg"
    Image.new("RGB", (1000, 1300), color).save(archivo, "JPEG")
    return ingest_media(archivo, carpeta.media_dir, material_id="M-01")


def _texto(servidor, herramienta, argumentos=None):
    """Llama una herramienta del servidor y devuelve (es_error, texto)."""
    async def sesion():
        async with Client(servidor) as cliente:
            resultado = await cliente.call_tool(herramienta, argumentos or {})
            return resultado.is_error, resultado.content[0].text
    return asyncio.run(sesion())


# --- Registro y carpetas ----------------------------------------------------


def test_registro_y_estado(plataforma):
    motor = plataforma["motor"]
    cuenta_a, carpeta_a = plataforma["a"]
    assert cuenta_a.id.startswith("ART-") and cuenta_a.region == "MX"
    assert get_account(motor, cuenta_a.id).created_at.tzinfo == timezone.utc
    assert len(list_accounts(motor)) == 2
    # Las carpetas existen y solo el dueño puede entrar (0700).
    assert carpeta_a.media_dir.is_dir() and carpeta_a.traces_dir.is_dir()
    assert (carpeta_a.root.stat().st_mode & 0o777) == 0o700

    set_status(motor, cuenta_a.id, SUSPENDED)
    with pytest.raises(AccountError, match="suspendida"):
        active_workspace(motor, cuenta_a.id, plataforma["raiz"])
    with pytest.raises(AccountError, match="no existe"):
        get_account(motor, "ART-000000000000")
    with pytest.raises(AccountError, match="estado inválido"):
        set_status(motor, cuenta_a.id, "borrada-a-medias")


@pytest.mark.parametrize("malo", ["../ART-000000000000", "ART-../../etc", "ART-ABCDEF123456", "", "ART-1"])
def test_ids_con_forma_peligrosa_se_rechazan(plataforma, malo):
    with pytest.raises(WorkspaceError):
        workspace_for(malo, plataforma["raiz"])


def test_region_invalida(plataforma):
    with pytest.raises(WorkspaceError, match="región"):
        register_artist(plataforma["motor"], "mx", plataforma["raiz"])
    with pytest.raises(WorkspaceError):
        trends_path_for("../MX")


# --- Sin métricas ni tendencias, Genevieve funciona -------------------------


def test_sin_metricas_ni_tendencias(plataforma):
    _, carpeta = plataforma["a"]
    assert not carpeta.has_metrics
    servidor = server_for(carpeta, "MX", plataforma["compartido"])
    # Ninguna de estas herramientas falla por no tener publicaciones.
    for herramienta, argumentos in (("analyze", {"attribute": "format", "measure": "reach"}),
                                    ("post_insights", {}), ("baseline_calendar", {})):
        es_error, texto = _texto(servidor, herramienta, argumentos)
        assert not es_error, (herramienta, texto)
    assert _texto(servidor, "trends") == (False, "Todavía no hay tendencias recolectadas para la región de la artista.")


# --- Aislamiento entre artistas ---------------------------------------------


def test_una_artista_no_ve_el_material_de_otra(plataforma):
    _, carpeta_a = plataforma["a"]
    _, carpeta_b = plataforma["b"]
    foto_a = _foto(plataforma, carpeta_a, (200, 80, 80))
    # El modelo de B intenta mirar la foto de A usando su id.
    guion = [ModelReply(None, (call("look_at_media", {"media_id": foto_a.id}),)), ModelReply("No la encuentro.")]
    modelo = ScriptedModel(guion)
    resultado = runner_for(carpeta_b, "MX", modelo, plataforma["compartido"]).run(AgentJob("Mira la foto."))

    respuesta = next(m["content"] for m in modelo.seen[1] if m["role"] == "tool")
    assert f"no existe el material {foto_a.id}" in respuesta
    # Ni el contexto inicial de B menciona el material de A.
    assert foto_a.id not in modelo.seen[0][0]["content"]
    # La traza quedó en la carpeta de B, no en la de A.
    assert resultado.trace_path.parent == carpeta_b.traces_dir
    assert list(carpeta_a.traces_dir.iterdir()) == []


def test_cada_artista_ve_solo_su_biblioteca(plataforma):
    _, carpeta_a = plataforma["a"]
    _, carpeta_b = plataforma["b"]
    foto_a = _foto(plataforma, carpeta_a, (200, 80, 80))
    foto_b = _foto(plataforma, carpeta_b, (80, 80, 200))
    _, lista_a = _texto(server_for(carpeta_a, "MX", plataforma["compartido"]), "list_media")
    _, lista_b = _texto(server_for(carpeta_b, "MX", plataforma["compartido"]), "list_media")
    assert foto_a.id in lista_a and foto_b.id not in lista_a
    assert foto_b.id in lista_b and foto_a.id not in lista_b


# --- Entrada de métricas ----------------------------------------------------


def _publicaciones():
    return json.loads((SINTETICOS / "posts.json").read_text(encoding="utf-8"))


def test_importar_y_actualizar_metricas(plataforma):
    _, carpeta = plataforma["a"]
    informe = import_posts(carpeta, "instagram_export", _publicaciones())
    assert (informe.added, informe.updated, informe.total) == (12, 0, 12) and carpeta.has_metrics

    # Más tarde llegan métricas nuevas de una publicación que ya existía.
    nueva = _publicaciones()[0]
    nueva["metrics"]["reach"] = 999
    informe = import_posts(carpeta, "instagram_api", [nueva])
    assert (informe.added, informe.updated, informe.total) == (0, 1, 12)
    guardadas = json.loads(carpeta.posts_path.read_text(encoding="utf-8"))
    assert guardadas[0]["metrics"]["reach"] == 999


def test_importacion_invalida_no_guarda_nada(plataforma):
    _, carpeta = plataforma["a"]
    import_posts(carpeta, "instagram_export", _publicaciones())
    antes = carpeta.posts_path.read_text(encoding="utf-8")
    rota = _publicaciones()[0]
    rota["metrics"]["reach"] = -5   # Un alcance negativo no es válido.
    with pytest.raises(ValidationError):
        import_posts(carpeta, "instagram_api", [rota])
    assert carpeta.posts_path.read_text(encoding="utf-8") == antes


def test_importacion_contra_el_perfil_y_fuente_desconocida(plataforma):
    _, carpeta = plataforma["a"]
    ajena = _publicaciones()[0]
    ajena["project_id"] = "P-99"   # No existe en el perfil de la artista.
    with pytest.raises(ValidationError):
        import_posts(carpeta, "instagram_api", [ajena])
    assert not carpeta.has_metrics
    with pytest.raises(ValidationError, match="fuente de métricas desconocida"):
        import_posts(carpeta, "scraping", _publicaciones())
