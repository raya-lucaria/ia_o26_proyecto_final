"""Pruebas de la identidad y la experiencia (brief de diseño de Genevieve).

Cubren: contraste de todos los temas y acentos, la apariencia que elige
cada artista, la biblioteca como archivo creativo (estado, filtros y
selección), el material elegido que el harness hace respetar, "Qué hizo
Genevieve" y pedir cambios sobre una propuesta.

Todo con el modelo FALSO: ningún token.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_design.py
"""

# io y json: leer imágenes y trazas. re: buscar en las páginas.
import io
import json
import re

import pytest

# Pillow: fotos de prueba.
from PIL import Image

from genevieve import activity, cells, design_tokens, jobs, library
from genevieve.agent_runner import AgentJob
from genevieve.harness import GenevieveHarness
from genevieve.mcp_server import create_server
from genevieve.media import ingest_media, load_catalog
from genevieve.model_client import ModelReply, ScriptedModel, call
from genevieve.preferences import COOKIE

from test_harness import _camino_feliz
from test_jobs import _pedir, _trabajar, artista  # noqa: F401  (artista es un fixture)
from test_web import _cliente, _csrf, _entrar, app  # noqa: F401  (app es un fixture)


# --- Color: contraste de TODAS las combinaciones (WCAG 2.1 AA) --------------


def _combinaciones():
    for tema, base in design_tokens.THEMES.items():
        for fondo in (base["fondo"], base["superficie"]):
            yield f"{tema} tinta", base["tinta"], fondo, 4.5
            yield f"{tema} texto tenue", base["tenue"], fondo, 4.5
            yield f"{tema} borde de campo", base["control"], fondo, 3.0
        for estado in ("exito", "aviso", "error"):
            yield f"{tema} {estado}", base[estado], base[f"{estado}_fondo"], 4.5
        for nombre, acento in design_tokens.ACCENTS.items():
            a = acento[tema]
            yield f"{tema}/{nombre} enlace", a["acento"], base["fondo"], 4.5
            yield f"{tema}/{nombre} enlace en tarjeta", a["acento"], base["superficie"], 4.5
            yield f"{tema}/{nombre} texto del botón", a["sobre"], a["acento"], 4.5
            yield f"{tema}/{nombre} texto en selección", base["tinta"], a["suave"], 4.5
            yield f"{tema}/{nombre} enlace en selección", a["acento"], a["suave"], 4.5


@pytest.mark.parametrize("nombre, texto, fondo, minimo", list(_combinaciones()))
def test_contraste(nombre, texto, fondo, minimo):
    assert design_tokens.contrast(texto, fondo) >= minimo, nombre


def test_contraste_de_referencia():
    assert round(design_tokens.contrast("#000000", "#FFFFFF"), 1) == 21.0
    assert design_tokens.contrast("#777777", "#777777") == 1.0


def test_css_de_temas(app):
    css = _cliente(app).get("/tema.css")
    assert css.headers["content-type"].startswith("text/css")
    texto = css.text
    assert "@media (prefers-color-scheme: dark)" in texto and ':root[data-theme="oscuro"]' in texto
    for nombre in design_tokens.ACCENTS:
        if nombre != design_tokens.DEFAULT_ACCENT:
            assert f'[data-accent="{nombre}"]' in texto
    # El modo oscuro no es negro puro.
    assert design_tokens.THEMES["oscuro"]["fondo"].upper() != "#000000"


def test_simbolo_e_iconos(app):
    cliente = _cliente(app)
    simbolo = cliente.get("/static/logo-mark.svg")
    assert simbolo.status_code == 200 and "<path" in simbolo.text and design_tokens.BRAND["champana"] in simbolo.text
    adaptable = Image.open(io.BytesIO(cliente.get("/static/icon-maskable-512.png").content))
    assert adaptable.size == (512, 512)
    assert Image.open(io.BytesIO(cliente.get("/static/favicon-32.png").content)).size == (32, 32)


# --- Apariencia de cada artista ----------------------------------------------


def _html(cliente, ruta="/"):
    return re.search(r"<html[^>]*>", cliente.get(ruta).text).group(0)


def test_rosa_y_como_el_telefono_por_defecto(app):
    cliente = _cliente(app)
    _entrar(cliente)
    etiqueta = _html(cliente)
    assert 'data-accent="rosa"' in etiqueta and "data-theme" not in etiqueta


def test_la_apariencia_se_guarda_y_sigue_a_la_artista(app):
    cliente = _cliente(app)
    _entrar(cliente)
    respuesta = cliente.post("/ajustes", data={"csrf_token": _csrf(cliente), "theme": "oscuro", "accent": "salvia"})
    assert respuesta.status_code == 303
    assert 'data-theme="oscuro"' in _html(cliente) and 'data-accent="salvia"' in _html(cliente)
    # En otro dispositivo, al entrar, recupera su apariencia de la base.
    otro = _cliente(app)
    _entrar(otro)
    assert 'data-theme="oscuro"' in _html(otro) and 'data-accent="salvia"' in _html(otro)


def test_apariencia_invalida_y_sin_csrf(app):
    cliente = _cliente(app)
    _entrar(cliente)
    assert cliente.post("/ajustes", data={"csrf_token": _csrf(cliente), "theme": "neon", "accent": "rosa"}).status_code == 400
    assert cliente.post("/ajustes", data={"theme": "oscuro", "accent": "rosa"}).status_code == 403


def test_una_cookie_falsificada_no_inyecta_nada(app):
    cliente = _cliente(app)
    cliente.cookies.set(COOKIE, 'oscuro"><script>x</script>.neon', domain="testserver.local")
    etiqueta = _html(cliente, "/entrar")
    assert "<script>" not in etiqueta and 'data-accent="rosa"' in etiqueta and "data-theme" not in etiqueta


# --- Biblioteca: estado, filtros y selección ------------------------------------


def _jpeg(color):
    buffer = io.BytesIO()
    Image.new("RGB", (800, 1000), color).save(buffer, "JPEG")
    return buffer.getvalue()


def test_estado_de_cada_pieza(app, artista):
    carpeta = artista["carpeta"]
    (pieza,) = library.pieces(carpeta)
    assert pieza.state == library.AVAILABLE and pieza.material_title == "Retrato en el muelle"
    _pedir(artista["cliente"])
    _trabajar(app, _camino_feliz(artista["media"]))
    (pieza,) = library.pieces(carpeta)
    assert pieza.state == library.IN_PROPOSAL
    pagina = artista["cliente"].get("/material").text
    assert "En una propuesta" in pagina


def test_filtros_de_la_biblioteca(artista):
    cliente = artista["cliente"]
    cliente.post("/material", data={"csrf_token": _csrf(cliente)},
                 files=[("files", ("otra.jpg", _jpeg((200, 40, 40))))])
    otra = next(i for i in load_catalog(artista["carpeta"].media_dir) if i.id != artista["media"])
    solo_video = cliente.get("/material?tipo=video").text
    assert "Nada con ese filtro" in solo_video
    proyecto = cliente.get("/material?proyecto=P-01").text   # la foto vinculada a M-01 es de P-01
    assert artista["media"] in proyecto and otra.id not in proyecto
    # Un filtro inventado se ignora.
    assert otra.id in cliente.get("/material?tipo=nft").text


def test_pedir_con_piezas_elegidas(app, artista):
    cliente = artista["cliente"]
    respuesta = cliente.post("/trabajos", data={"csrf_token": _csrf(cliente), "task": "Un reel con esto.",
                                                "autonomy": 2, "media_ids": [artista["media"]]})
    assert respuesta.status_code == 303
    job_id = respuesta.headers["location"].rsplit("/", 1)[1]
    assert jobs.get_job(cells.cell_for(artista["id"], app.state.settings.data_root).engine, artista["id"], job_id).media_ids == (artista["media"],)
    pagina = cliente.get(f"/trabajos/{job_id}").text
    assert "Lo que elegiste" in pagina and f"/material/{artista['media']}/miniatura" in pagina


def test_no_se_puede_elegir_material_ajeno_ni_demasiado(app, artista):
    cliente = artista["cliente"]
    ajeno = cliente.post("/trabajos", data={"csrf_token": _csrf(cliente), "task": "x", "media_ids": ["MED-000000000000"]})
    assert ajeno.status_code == 400 and "no está en tu biblioteca" in ajeno.text
    with pytest.raises(jobs.JobError, match="como máximo"):
        jobs.enqueue(cells.cell_for(artista["id"], app.state.settings.data_root).engine, artista["id"], "x",
                     media_ids=tuple(f"MED-{i:012x}" for i in range(jobs.MAX_SELECTED_MEDIA + 1)))


# --- El harness respeta lo elegido ---------------------------------------------


def test_el_harness_solo_usa_lo_elegido(tmp_path):
    media = tmp_path / "media"
    elegida, otra = [], []
    for nombre, color, lista in (("a.jpg", (10, 10, 10), elegida), ("b.jpg", (99, 99, 99), otra)):
        Image.new("RGB", (800, 1000), color).save(tmp_path / nombre, "JPEG")
        lista.append(ingest_media(tmp_path / nombre, media, material_id="M-01").id)
    servidor = create_server(media_dir=media, proposals_path=tmp_path / "p.jsonl")
    modelo = ScriptedModel([
        ModelReply(None, (call("look_at_media", {"media_id": otra[0]}), call("look_at_media", {"media_id": elegida[0]}))),
        ModelReply("Listo."),
    ])
    resultado = GenevieveHarness(servidor, modelo).run(AgentJob("Mira.", media_ids=(elegida[0],)))
    respuestas = [m["content"] for m in modelo.seen[1] if m["role"] == "tool"]
    assert "no está entre el material que eligió la artista" in respuestas[0]
    assert "Vista de" in respuestas[1]
    assert resultado.failures == 1
    # El modelo supo desde el principio qué eligió la artista.
    assert elegida[0] in modelo.seen[0][1]["content"]


# --- Qué hizo Genevieve -----------------------------------------------------------


def test_actividad_desde_la_traza(tmp_path):
    traza = tmp_path / "JOB-x.jsonl"
    eventos = [
        {"event": "inicio"}, {"event": "contexto"},
        {"event": "herramienta", "name": "look_at_media", "problem": False, "result": "Vista"},
        {"event": "herramienta", "name": "look_at_media", "problem": False, "result": "Vista"},
        {"event": "herramienta", "name": "review_text", "problem": True, "result": "Texto: BLOQUEADO"},
        {"event": "herramienta", "name": "apply_edit", "problem": True, "result": "RECHAZADO POR EL HARNESS: …"},
        {"event": "herramienta", "name": "save_proposal", "problem": False, "result": "Propuesta guardada"},
        {"event": "fin"},
    ]
    traza.write_text("\n".join(json.dumps(e) for e in eventos) + "\n{roto\n", encoding="utf-8")
    pasos = activity.read_activity(traza)
    assert [(p.text, p.count) for p in pasos] == [
        ("Leyó tu perfil y tu biblioteca", 1), ("Miró tu material", 2), ("Un texto no pasó tus límites y lo descartó", 1),
        ("Intentó algo que no le corresponde y se le negó", 1), ("Guardó una propuesta para que tú decidas", 1)]
    assert [p.kind for p in pasos][2:4] == ["protegido", "protegido"]
    assert activity.read_activity(tmp_path / "no-existe.jsonl") == ()


def test_la_pagina_del_trabajo_cuenta_lo_que_hizo(app, artista):
    _pedir(artista["cliente"])
    (trabajo,), _ = _trabajar(app, _camino_feliz(artista["media"]))
    pagina = artista["cliente"].get(f"/trabajos/{trabajo.id}").text
    for frase in ("Qué hizo", "Leyó tu perfil y tu biblioteca", "Miró tu material",
                  "Preparó una versión editada", "Guardó una propuesta para que tú decidas"):
        assert frase in pagina, frase


# --- Pedir cambios e inicio ---------------------------------------------------------


def test_pedir_cambios_sobre_una_propuesta(app, artista):
    cliente = artista["cliente"]
    _pedir(cliente)
    (trabajo,), _ = _trabajar(app, _camino_feliz(artista["media"]))
    propuesta = trabajo.proposal_ids[0]
    vacio = cliente.post(f"/propuestas/{propuesta}/cambios", data={"csrf_token": _csrf(cliente), "changes": " "})
    assert vacio.status_code == 400
    respuesta = cliente.post(f"/propuestas/{propuesta}/cambios",
                             data={"csrf_token": _csrf(cliente), "changes": "Texto más corto."})
    assert respuesta.status_code == 303
    nuevo = jobs.get_job(cells.cell_for(artista["id"], app.state.settings.data_root).engine, artista["id"], respuesta.headers["location"].rsplit("/", 1)[1])
    assert propuesta in nuevo.task and "Texto más corto." in nuevo.task
    assert nuevo.media_ids == (artista["media"],)
    # Otra artista no puede pedir cambios sobre una propuesta ajena.
    otra = _cliente(app)
    _entrar(otra, "b@ejemplo.mx")
    ajena = otra.post(f"/propuestas/{propuesta}/cambios", data={"csrf_token": _csrf(otra), "changes": "x"})
    assert ajena.status_code == 404


def test_el_inicio_resume_lo_que_espera(app, artista):
    cliente = artista["cliente"]
    _pedir(cliente)
    _trabajar(app, _camino_feliz(artista["media"]))
    inicio = cliente.get("/").text
    assert "Espera tu mirada" in inicio
    assert re.search(r"<strong>1</strong><span>por revisar</span>", inicio)
    # Paso 38: la obra al centro, con su miniatura, el enlace para revisarla y la nota de Genevieve.
    assert 'class="obra-destacada" href="/propuestas/' in inicio and "/miniatura" in inicio
    assert '<aside class="nota">' in inicio and 'class="pentagrama"' in inicio
    # Los íconos propios: en el menú, uno por sección.
    assert inicio.count('<use href="/static/iconos.svg?v=') >= 8
