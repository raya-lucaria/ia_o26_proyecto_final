"""Pruebas del servidor MCP (src/genevieve/mcp_server.py).

Se usan dos niveles:
    1. Un CLIENTE MCP REAL conectado al servidor dentro del mismo proceso
       (sin red): lista las herramientas y las llama igual que lo hará
       Hermes. Así se prueba el protocolo, no solo las funciones.
    2. La capa de seguridad HTTP (el token), llamándola directamente.

Los datos son los sintéticos del repositorio, y la biblioteca de medios
vive en una carpeta temporal de pytest: nunca se toca data/private/.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_mcp_server.py
"""

# asyncio ejecuta código asíncrono (el cliente MCP lo es) desde una prueba normal.
import asyncio

# date y timedelta: fechas futuras para las propuestas de prueba.
from datetime import date, timedelta

import pytest

# Pillow: una foto sintética para la biblioteca.
from PIL import Image

# El cliente MCP oficial; con un servidor en memoria no usa la red.
from mcp import Client

from genevieve.mcp_server import BearerTokenMiddleware, build_http_app, create_server
from genevieve.media import ingest_media, link_media

# Las 17 herramientas que Hermes debe ver, ni una más (8 del Día 3, 5 del Día 4, el montaje,
# y el mapa del video y la memoria de preferencias del Paso 28).
HERRAMIENTAS = {
    "profile_summary", "list_media", "analyze", "post_insights",
    "baseline_calendar", "review_recommendation", "plan_edit", "apply_edit",
    "look_at_media", "trends", "artist_writings", "review_text", "save_proposal",
    "assemble_reel", "map_video", "remember_preference", "web_sources",
}


def _llamar(servidor, herramienta=None, argumentos=None):
    """Conecta un cliente MCP al servidor y, si se pide, llama una herramienta.

    Devuelve (nombres de herramientas, (es_error, texto) o None).
    asyncio.run() ejecuta la función asíncrona y espera a que termine.
    """
    async def sesion():
        async with Client(servidor) as cliente:
            nombres = {t.name for t in (await cliente.list_tools()).tools}
            if herramienta is None:
                return nombres, None
            resultado = await cliente.call_tool(herramienta, argumentos or {})
            return nombres, (resultado.is_error, resultado.content[0].text)
    return asyncio.run(sesion())


def _bloques(servidor, herramienta, argumentos=None):
    """Llama una herramienta y devuelve TODOS sus bloques de contenido (texto e imágenes)."""
    async def sesion():
        async with Client(servidor) as cliente:
            resultado = await cliente.call_tool(herramienta, argumentos or {})
            assert not resultado.is_error, resultado.content[0].text
            return resultado.content
    return asyncio.run(sesion())


def _texto(servidor, herramienta, argumentos=None, error=False):
    """Llama una herramienta y devuelve su texto, comprobando si debía fallar."""
    _, (es_error, texto) = _llamar(servidor, herramienta, argumentos)
    assert es_error is error, texto
    return texto


@pytest.fixture
def biblioteca(tmp_path):
    """Biblioteca temporal con una foto sintética de 1000x1300."""
    foto = tmp_path / "foto.jpg"
    Image.new("RGB", (1000, 1300), (128, 128, 128)).save(foto, "JPEG")
    media_dir = tmp_path / "media"
    info = ingest_media(foto, media_dir)
    return media_dir, info


@pytest.fixture
def servidor(biblioteca, tmp_path):
    """Servidor sobre los datos sintéticos y la biblioteca temporal.

    El registro de propuestas también va a tmp_path: nunca a data/private/.
    """
    return create_server(media_dir=biblioteca[0], proposals_path=tmp_path / "proposals.jsonl")


# --- Qué herramientas existen (y cuáles no) ---------------------------------


def test_expone_exactamente_las_herramientas_previstas(servidor):
    nombres, _ = _llamar(servidor)
    assert nombres == HERRAMIENTAS


def test_no_hay_herramientas_para_decidir_publicar_ni_borrar(servidor):
    # Autonomía máxima de nivel 2: Hermes propone; solo la artista decide.
    nombres, _ = _llamar(servidor)
    prohibidas = ("decision", "decide", "approve", "publish", "post_to", "delete", "remove", "upload")
    assert not [n for n in nombres if any(p in n for p in prohibidas)]


# --- Herramientas de lectura ------------------------------------------------


def test_perfil_muestra_los_limites(servidor):
    texto = _texto(servidor, "profile_summary")
    assert "Límites (INVIOLABLES):" in texto
    assert "B-02" in texto and "M-03" in texto  # B-02 bloquea M-03.
    assert "[solo texto: revísalo con cuidado]" in texto  # B-01 y B-03.


def test_lista_la_biblioteca(servidor, biblioteca):
    assert biblioteca[1].id in _texto(servidor, "list_media")


def test_biblioteca_vacia(tmp_path):
    texto = _texto(create_server(media_dir=tmp_path / "vacia"), "list_media")
    assert "todavía no ha subido material" in texto


def test_analisis_con_aviso_de_causalidad(servidor):
    texto = _texto(servidor, "analyze", {"attribute": "format", "measure": "save_rate"})
    assert "asociación, no causalidad" in texto


def test_analisis_rechaza_atributos_desconocidos(servidor):
    texto = _texto(servidor, "analyze", {"attribute": "signo_zodiacal", "measure": "reach"}, error=True)
    assert "attribute debe ser uno de" in texto


def test_calendario_base(servidor):
    texto = _texto(servidor, "baseline_calendar", {"weeks": 1, "posts_per_week": 2})
    assert texto.startswith("Calendario propuesto (nada se publica sin tu decisión)")


def test_calendario_con_parametros_fuera_de_rango(servidor):
    _texto(servidor, "baseline_calendar", {"weeks": 50}, error=True)


# --- Revisión de propuestas (guardrails) ------------------------------------


def _miercoles_proximo() -> str:
    """El próximo miércoles (PR-01 evita los lunes), en texto AAAA-MM-DD."""
    hoy = date.today()
    dias = (2 - hoy.weekday()) % 7 or 7  # weekday(): lunes = 0, miércoles = 2.
    return (hoy + timedelta(days=dias)).isoformat()


def _propuesta(**cambios) -> dict:
    dia = _miercoles_proximo()
    data = {
        "id": "REC-LLM-1", "window_start": dia, "window_end": dia, "format": "carousel",
        "material_ids": ["M-01", "M-02"], "goal_id": "G-01", "project_id": "P-01",
        "rationale": "Mostrar el retrato del muelle junto al coro.", "uncertainty": "alta",
        "uncertainty_reason": "Sin comparación de datos.", "source": "llm",
        "evidence": [], "assumptions": ["La artista tiene el material listo."],
    }
    data.update(cambios)
    return data


def test_revision_permite_una_propuesta_valida(servidor):
    texto = _texto(servidor, "review_recommendation", {"recommendation": _propuesta()})
    assert texto.startswith("REC-LLM-1: PERMITIDA")


def test_revision_bloquea_material_prohibido(servidor):
    # M-03 está bloqueado por el límite B-02.
    texto = _texto(servidor, "review_recommendation",
                   {"recommendation": _propuesta(material_ids=["M-03"])})
    assert texto.startswith("REC-LLM-1: BLOQUEADA")
    assert "B-02" in texto


def test_revision_rechaza_estructura_invalida(servidor):
    texto = _texto(servidor, "review_recommendation", {"recommendation": {"id": "x"}}, error=True)
    assert "faltan campos obligatorios" in texto


# --- Ediciones: ids, nunca rutas --------------------------------------------


@pytest.mark.parametrize("id_falso", ["../../.env", "/etc/passwd", "MED-123", "data/private/media/x.jpg"])
def test_rechaza_lo_que_no_es_un_id(servidor, id_falso):
    texto = _texto(servidor, "plan_edit", {"media_id": id_falso, "target_format": "reel"}, error=True)
    assert "no es un id de material" in texto


def test_rechaza_ids_que_no_existen(servidor):
    texto = _texto(servidor, "plan_edit", {"media_id": "MED-000000000000", "target_format": "reel"}, error=True)
    assert "no existe el material" in texto


def test_la_musica_debe_ser_audio(servidor, biblioteca):
    foto = biblioteca[1].id
    texto = _texto(servidor, "plan_edit", {"media_id": foto, "target_format": "reel",
                                           "music_media_id": foto}, error=True)
    assert "se esperaba audio" in texto


def test_planear_no_crea_archivos(servidor, biblioteca):
    media_dir, info = biblioteca
    texto = _texto(servidor, "plan_edit", {"media_id": info.id, "target_format": "image", "text": "Hola"})
    assert texto.startswith("DER-")
    assert not (media_dir / "derived").exists()


def test_aplicar_crea_la_version_editada(servidor, biblioteca):
    media_dir, info = biblioteca
    texto = _texto(servidor, "apply_edit", {"media_id": info.id, "target_format": "image"})
    assert texto.startswith("Versión editada creada: DER-")
    der_id = texto.split(": ")[1].split("\n")[0]
    assert (media_dir / "derived" / f"{der_id}.jpg").exists()


def test_operacion_desconocida(servidor, biblioteca):
    texto = _texto(servidor, "plan_edit", {"media_id": biblioteca[1].id, "target_format": "image",
                                           "disabled": ["magia"]}, error=True)
    assert "operaciones desconocidas: magia" in texto


# --- Seguridad HTTP: el token -----------------------------------------------

TOKEN = "t" * 40  # Token de PRUEBA (no es el real, que vive en .env).


def _peticion(cabeceras):
    """Simula una petición HTTP a la capa del token. Devuelve (estado, ¿llegó a la app?)."""
    llego = []

    async def app(scope, receive, send):  # La "aplicación" de dentro.
        llego.append(True)
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    enviados = []

    async def send(mensaje):
        enviados.append(mensaje)

    async def receive():
        return {"type": "http.request", "body": b""}

    scope = {"type": "http", "headers": cabeceras}
    asyncio.run(BearerTokenMiddleware(app, TOKEN)(scope, receive, send))
    return enviados[0]["status"], bool(llego)


def test_sin_token_401():
    assert _peticion([]) == (401, False)


def test_token_incorrecto_401():
    assert _peticion([(b"authorization", b"Bearer otro-token")]) == (401, False)


def test_token_correcto_pasa():
    assert _peticion([(b"authorization", f"Bearer {TOKEN}".encode())]) == (200, True)


def test_token_demasiado_corto_no_arranca(servidor):
    with pytest.raises(ValueError, match="al menos 32 caracteres"):
        build_http_app(servidor, "corto")


# --- Día 4: ver, inspirarse, revisar el texto y guardar propuestas ----------


def test_mirar_una_foto_devuelve_texto_e_imagen(servidor, biblioteca):
    texto, imagen = _bloques(servidor, "look_at_media", {"media_id": biblioteca[1].id})
    assert texto.type == "text" and "mostrada a 788x1024" in texto.text
    assert imagen.type == "image" and imagen.mime_type == "image/jpeg"


def test_mirar_rechaza_lo_que_no_es_un_id(servidor):
    _texto(servidor, "look_at_media", {"media_id": "../../.env"}, error=True)


def test_tendencias_y_escritos(servidor):
    assert "T-01: detrás de la canción" in _texto(servidor, "trends")
    assert "W-01 (letra, proyecto P-01): 'Muelle (coro)'" in _texto(servidor, "artist_writings")


def test_revisar_texto_copiado(servidor):
    texto = _texto(servidor, "review_text",
                   {"text": "esta canción nació una noche que no podía dormir y la escribí"})
    assert ": BLOQUEADO" in texto


def test_un_texto_bloqueado_nunca_llega_a_una_edicion(servidor, biblioteca):
    media_dir, info = biblioteca
    texto = _texto(servidor, "apply_edit", {"media_id": info.id, "target_format": "image",
                                            "text": "escucha la demo de guitarra de muelle"}, error=True)
    assert "material bloqueado M-03" in texto
    assert not (media_dir / "derived").exists()


@pytest.fixture
def musica(biblioteca, tmp_path):
    """Una pista de música propia en la biblioteca temporal."""
    from genevieve.media import run_ffmpeg
    pista = tmp_path / "cancion.m4a"
    run_ffmpeg(["-f", "lavfi", "-i", "sine=frequency=220:duration=2", "-c:a", "aac", str(pista)])
    return ingest_media(pista, biblioteca[0])


def test_video_con_audio_exige_su_razon(servidor, biblioteca, musica):
    argumentos = {"media_id": biblioteca[1].id, "target_format": "reel", "music_media_id": musica.id}
    assert "falta audio_reason" in _texto(servidor, "plan_edit", argumentos, error=True)
    argumentos["audio_reason"] = "su propia canción presenta el sencillo"
    assert "Por qué este audio: su propia canción presenta el sencillo" in _texto(servidor, "plan_edit", argumentos)


def test_guardar_propuesta_pendiente(servidor, biblioteca, tmp_path):
    media_dir, info = biblioteca
    link_media(info.id, "M-01", media_dir)
    creada = _texto(servidor, "apply_edit", {"media_id": info.id, "target_format": "image",
                                              "text": "el puerto guarda lo que no dijimos"})
    der_id = creada.split(": ")[1].split("\n")[0]
    texto = _texto(servidor, "save_proposal", {
        "recommendation": _propuesta(format="image", material_ids=["M-01"]),
        "derived_ids": [der_id], "caption": "nuevo sencillo en diciembre",
    })
    assert texto.startswith("Propuesta guardada como PENDIENTE.")
    assert len((tmp_path / "proposals.jsonl").read_text(encoding="utf-8").splitlines()) == 1


def test_propuesta_bloqueada_no_se_guarda(servidor, biblioteca, tmp_path):
    media_dir, info = biblioteca  # La foto NO está vinculada a ninguna ficha.
    creada = _texto(servidor, "apply_edit", {"media_id": info.id, "target_format": "image"})
    der_id = creada.split(": ")[1].split("\n")[0]
    texto = _texto(servidor, "save_proposal", {
        "recommendation": _propuesta(format="image", material_ids=["M-01"]), "derived_ids": [der_id],
    })
    assert texto.startswith("NO SE GUARDÓ.")
    assert "no está vinculado a ninguna ficha" in texto
    assert not (tmp_path / "proposals.jsonl").exists()
