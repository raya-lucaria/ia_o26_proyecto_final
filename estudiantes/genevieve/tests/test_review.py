"""Pruebas del Día 11: la artista decide, descarga, consiente, exporta y borra.

Mismo montaje que test_jobs.py: la propuesta la prepara el worker con el
modelo FALSO. Editar el texto vuelve a dibujar la versión sin gastar tokens.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_review.py
"""

# io, json, re y zipfile: leer páginas, decisiones y el ZIP exportado. shutil: copiar tendencias.
import io
import shutil
import json
import re
import zipfile

import pytest

from genevieve import calendar_view, library, privacy
from genevieve.accounts import AccountError, get_account
from genevieve.decisions import load_decisions
from genevieve.paths import REPO_ROOT
from genevieve.proposals import load_proposals
from genevieve.workspace import trends_path_for

from test_harness import COPIA, _camino_feliz
from test_jobs import _pedir, _trabajar, artista  # noqa: F401  (artista es un fixture)
from test_web import _cliente, _csrf, _entrar, app  # noqa: F401  (app es un fixture)


@pytest.fixture
def propuesta(app, artista):
    """Una propuesta pendiente, hecha por el worker con el modelo falso."""
    _pedir(artista["cliente"])
    (trabajo,), _ = _trabajar(app, _camino_feliz(artista["media"]))
    return trabajo.proposal_ids[0]


def _decidir(cliente, propuesta, accion, **datos):
    return cliente.post(f"/propuestas/{propuesta}/{accion}", data={"csrf_token": _csrf(cliente), **datos})


# --- Decidir ----------------------------------------------------------------


def test_aprobar(artista, propuesta):
    cliente, carpeta = artista["cliente"], artista["carpeta"]
    assert _decidir(cliente, propuesta, "aprobar").status_code == 303
    (decision,) = load_decisions(carpeta.decisions_path)
    assert (decision.recommendation_id, decision.decision, decision.decided_by) == (propuesta, "approved", "artist")
    pagina = cliente.get(f"/propuestas/{propuesta}").text
    assert "Lista para que la publiques tú" in pagina and "?descargar=1" in pagina and 'data-copiar="pie-' in pagina
    # Ya no está "por revisar": está en "Aprobadas".
    dias, _ = calendar_view.build_calendar(carpeta, __import__("datetime").date.today())
    assert dias == () and [v.proposal.id for v in calendar_view.approved_views(carpeta)] == [propuesta]
    assert "Aprobadas: listas para publicar" in cliente.get("/calendario").text


def test_descargar_lo_aprobado(artista, propuesta):
    cliente = artista["cliente"]
    _decidir(cliente, propuesta, "aprobar")
    derivada = re.search(r"/editado/(DER-[0-9a-f]{12})\?descargar=1", cliente.get(f"/propuestas/{propuesta}").text).group(1)
    descarga = cliente.get(f"/editado/{derivada}?descargar=1")
    assert descarga.status_code == 200 and descarga.headers["content-disposition"].startswith("attachment;")
    assert f"genevieve-image-{derivada}.jpg" in descarga.headers["content-disposition"]
    # Sin ?descargar=1 se muestra en la página (sin "attachment"), como antes.
    assert "attachment" not in cliente.get(f"/editado/{derivada}").headers.get("content-disposition", "")


def test_rechazar_con_motivo(artista, propuesta):
    cliente, carpeta = artista["cliente"], artista["carpeta"]
    assert _decidir(cliente, propuesta, "rechazar", reason="Se siente genérica.").status_code == 303
    (decision,) = load_decisions(carpeta.decisions_path)
    assert decision.decision == "rejected" and decision.feedback == "Se siente genérica."
    assert propuesta not in cliente.get("/calendario").text
    # La foto deja de estar "en una propuesta" (sigue "editada": la versión existe).
    assert library.pieces(carpeta)[0].state == library.EDITED


def test_editar_el_texto_y_aprobar(artista, propuesta):
    cliente, carpeta = artista["cliente"], artista["carpeta"]
    respuesta = _decidir(cliente, propuesta, "editar", screen_text="el muelle\nsabe esperar", caption="pronto")
    assert respuesta.status_code == 303
    nueva = respuesta.headers["location"].rsplit("/", 1)[1]
    assert nueva != propuesta
    original, editada = load_decisions(carpeta.decisions_path)
    assert original.decision == "edited" and {e.field: e.value for e in original.edits} == {
        "screen_text": "el muelle\nsabe esperar", "caption": "pronto"}
    assert (editada.recommendation_id, editada.decision) == (nueva, "approved")
    # Su versión: otra versión editada, con su texto y su pie, sin tocar la original.
    vista = calendar_view.proposal_view(carpeta, nueva)
    assert vista.proposal.caption == "pronto" and vista.derived[0].recipe.text.text == "el muelle\nsabe esperar"
    assert vista.derived[0].id not in calendar_view.proposal_view(carpeta, propuesta).proposal.derived_ids
    assert "Guardaste tu versión" in cliente.get(f"/propuestas/{propuesta}").text


def test_editar_tambien_pasa_por_los_limites(app, artista, propuesta, tmp_path):
    cliente, carpeta = artista["cliente"], artista["carpeta"]
    # Las tendencias de la región de la artista (MX), donde las buscaría el servidor real.
    app.state.settings.shared_root = tmp_path / "shared"
    destino = trends_path_for("MX", app.state.settings.shared_root)
    destino.parent.mkdir(parents=True)
    shutil.copy(REPO_ROOT / "data" / "synthetic" / "trends.json", destino)
    antes = len(load_proposals(carpeta.proposals_path))
    respuesta = _decidir(cliente, propuesta, "editar", screen_text="ok", caption=COPIA)
    assert respuesta.status_code == 400 and "BLOQUEADA" in respuesta.text
    assert len(load_proposals(carpeta.proposals_path)) == antes and load_decisions(carpeta.decisions_path) == ()


def test_editar_sin_cambios_o_ya_decidida(artista, propuesta):
    cliente = artista["cliente"]
    vista = calendar_view.proposal_view(artista["carpeta"], propuesta)
    mismo = _decidir(cliente, propuesta, "editar", screen_text=vista.derived[0].recipe.text.text,
                     caption=vista.proposal.caption)
    assert mismo.status_code == 400 and "No cambiaste nada" in mismo.text
    _decidir(cliente, propuesta, "aprobar")
    tarde = _decidir(cliente, propuesta, "editar", screen_text="otro", caption="otro")
    assert tarde.status_code == 400 and "ya tiene una decisión" in tarde.text


def test_otra_artista_no_decide_y_sin_csrf_tampoco(app, artista, propuesta):
    assert artista["cliente"].post(f"/propuestas/{propuesta}/aprobar", data={}).status_code == 403
    otra = _cliente(app)
    _entrar(otra, "b@ejemplo.mx")
    assert _decidir(otra, propuesta, "aprobar").status_code == 404
    assert load_decisions(artista["carpeta"].decisions_path) == ()


# --- Consentimiento ---------------------------------------------------------


def test_sin_consentimiento_no_se_sube_ni_se_pide(app):
    cliente = _cliente(app)
    _entrar(cliente, consentir=False)
    assert "Leer y aceptar" in cliente.get("/").text
    subir = cliente.post("/material", data={"csrf_token": _csrf(cliente)}, files=[("files", ("a.jpg", b"x"))])
    assert subir.status_code == 303 and subir.headers["location"].startswith("/consentimiento")
    pedir = cliente.post("/trabajos", data={"csrf_token": _csrf(cliente), "task": "Algo."})
    assert pedir.status_code == 303 and pedir.headers["location"].startswith("/consentimiento")
    # Las cinco casillas son necesarias (aviso, modelo, términos, mayoría de edad y obra propia).
    csrf = re.search(r'name="csrf_token" value="([^"]+)"', cliente.get("/consentimiento").text).group(1)
    todas = {"acepto_aviso": "1", "acepto_modelo": "1", "acepto_terminos": "1", "mayor_de_edad": "1",
             "obra_propia": "1"}
    for falta in todas:
        incompleto = {k: v for k, v in todas.items() if k != falta}
        respuesta = cliente.post("/consentimiento", data={"csrf_token": csrf, "next": "/material", **incompleto})
        assert respuesta.status_code == 400, falta
    completas = cliente.post("/consentimiento", data={"csrf_token": csrf, "next": "/material", **todas})
    assert completas.status_code == 303 and completas.headers["location"] == "/material"


def test_un_aviso_nuevo_pide_aceptar_otra_vez(app, artista, monkeypatch):
    assert privacy.has_consent(app.state.engine, artista["id"])
    monkeypatch.setattr(privacy, "CONSENT_VERSION", "2099-01-01")
    assert not privacy.has_consent(app.state.engine, artista["id"])


def test_aviso_de_privacidad_publico(app):
    cliente = _cliente(app)
    pagina = cliente.get("/privacidad").text
    assert "Tus derechos (ARCO)" in pagina and "Borrador: falta configurar" in pagina
    app.state.settings.privacy_controller = "Responsable de Prueba"
    assert "Responsable de Prueba" in cliente.get("/privacidad").text
    assert "Borrador" not in cliente.get("/privacidad").text


# --- Exportar y borrar --------------------------------------------------------


def test_exportar_todo_lo_suyo(app, artista, propuesta):
    cliente = artista["cliente"]
    respuesta = cliente.get("/cuenta/exportar")
    assert respuesta.status_code == 200 and respuesta.headers["content-type"] == "application/zip"
    with zipfile.ZipFile(io.BytesIO(respuesta.content)) as archivo:
        nombres = archivo.namelist()
        cuenta = json.loads(archivo.read("cuenta.json"))
        contenido = b"".join(archivo.read(n) for n in nombres)
    assert "carpeta/artist_profile.json" in nombres and "carpeta/proposals.jsonl" in nombres
    assert any(n.startswith("carpeta/media/originals/") for n in nombres)
    assert cuenta["account"]["id"] == artista["id"] and cuenta["openrouter_connected"] is True
    assert cuenta["identities"] == [{"provider": "email", "subject": "a@ejemplo.mx"}]
    # La clave de OpenRouter NO va en el ZIP, y el ZIP temporal no se queda en el servidor.
    assert b"sk-or-v1-falsa" not in contenido
    assert list(app.state.settings.data_root.glob(".export-*")) == []


def test_borrar_la_cuenta(app, artista):
    cliente, carpeta, motor = artista["cliente"], artista["carpeta"], app.state.engine
    otra = _cliente(app)
    _entrar(otra, "b@ejemplo.mx")
    mal = cliente.post("/cuenta/borrar", data={"csrf_token": _csrf(cliente), "confirm": "borrar"})
    assert mal.status_code == 400 and carpeta.root.exists()
    bien = cliente.post("/cuenta/borrar", data={"csrf_token": _csrf(cliente), "confirm": "BORRAR"})
    assert bien.status_code == 303 and bien.headers["location"] == "/entrar?borrada=1"
    assert not carpeta.root.exists()
    with pytest.raises(AccountError):
        get_account(motor, artista["id"])
    # Su sesión ya no sirve; la otra artista sigue intacta.
    assert cliente.get("/").headers["location"] == "/entrar"
    assert "Tu cuenta:" in otra.get("/").text
    # El mismo correo puede volver a empezar, con una cuenta nueva y vacía.
    _entrar(cliente)
    assert artista["id"] not in cliente.get("/").text
