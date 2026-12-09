"""Pruebas de las propuestas completas (src/genevieve/proposals.py).

Perfil y publicaciones SINTÉTICOS; fotos sintéticas en carpetas temporales.
Nunca se escribe en data/private/: el registro va a tmp_path.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_proposals.py
"""

# date, datetime, timedelta, timezone: fechas de las propuestas.
from datetime import date, datetime, timedelta, timezone

import pytest

# Pillow: fotos de prueba.
from PIL import Image

from genevieve.artist import load_artist_profile
from genevieve.creative import load_trends, load_writings
from genevieve.edits import apply_recipe, load_derived, plan_edits
from genevieve.media import ingest_media, link_media, load_catalog, run_ffmpeg
from genevieve.paths import REPO_ROOT
from genevieve.posts import load_posts
from genevieve.proposals import (
    PENDING,
    check_proposal,
    describe_proposal,
    load_proposals,
    save_proposal,
)
from genevieve.recommendations import parse_recommendation
from genevieve.validation import ValidationError

SINTETICOS = REPO_ROOT / "data" / "synthetic"
HOY = date(2026, 10, 28)              # Un miércoles.
MIERCOLES = HOY + timedelta(days=7)   # PR-01 evita los lunes.


@pytest.fixture(scope="module")
def base():
    """Perfil, publicaciones, tendencias y escritos sintéticos."""
    temas, _ = load_trends()
    return {
        "perfil": load_artist_profile(SINTETICOS / "artist_profile.json"),
        "posts": load_posts(SINTETICOS / "posts.json"),
        "temas": temas,
        "escritos": load_writings(),
    }


@pytest.fixture
def biblioteca(tmp_path):
    """Una foto vinculada a M-01 y otra sin vincular, cada una con su versión editada."""
    media = tmp_path / "media"
    Image.new("RGB", (1000, 1300), (120, 120, 120)).save(tmp_path / "a.jpg", "JPEG")
    Image.new("RGB", (1000, 1300), (60, 90, 140)).save(tmp_path / "b.jpg", "JPEG")
    vinculada = ingest_media(tmp_path / "a.jpg", media, material_id="M-01")
    suelta = ingest_media(tmp_path / "b.jpg", media)
    der_ok = apply_recipe(plan_edits(vinculada, "image", text="el puerto guarda lo que no dijimos"), media)
    der_suelta = apply_recipe(plan_edits(suelta, "image"), media)
    return {"dir": media, "ok": der_ok.id, "suelta": der_suelta.id, "vinculada": vinculada}


def _rec(**cambios):
    """Recomendación válida de una foto del feed con M-01, el próximo miércoles."""
    data = {
        "id": "REC-LLM-7", "window_start": MIERCOLES.isoformat(), "window_end": MIERCOLES.isoformat(),
        "format": "image", "material_ids": ["M-01"], "goal_id": "G-01", "project_id": "P-01",
        "rationale": "El retrato del muelle anuncia el sencillo.", "uncertainty": "alta",
        "uncertainty_reason": "Sin comparación de datos.", "source": "llm",
    }
    data.update(cambios)
    return parse_recommendation(data)


def _revisar(base, biblioteca, rec, derivadas, pie=None):
    return check_proposal(
        rec, tuple(derivadas), pie, profile=base["perfil"], posts=base["posts"],
        catalog=load_catalog(biblioteca["dir"]), derived=load_derived(biblioteca["dir"]),
        today=HOY, trends=base["temas"], writings=base["escritos"],
    )


# --- Revisión ---------------------------------------------------------------


def test_propuesta_valida(base, biblioteca):
    reporte = _revisar(base, biblioteca, _rec(), [biblioteca["ok"]], "nuevo sencillo en diciembre")
    assert reporte.allowed, reporte.blocking
    # PR-02 (prefiere carruseles) solo advierte; B-01 y B-03 piden revisión, sin repetirse.
    assert any("carousel" in w for w in reporte.warnings)
    assert [r[:4] for r in reporte.needs_human_review] == ["B-01", "B-03"]


def test_material_sin_vincular_bloquea(base, biblioteca):
    reporte = _revisar(base, biblioteca, _rec(), [biblioteca["suelta"]])
    assert any("no está vinculado a ninguna ficha del perfil" in b for b in reporte.blocking)


def test_edicion_de_otro_material_bloquea(base, biblioteca):
    # La foto está vinculada a M-01, pero la propuesta habla de M-04.
    rec = _rec(material_ids=["M-04"], project_id="P-02", goal_id="G-02")
    reporte = _revisar(base, biblioteca, rec, [biblioteca["ok"]])
    assert any("(ficha M-01), que no está entre los materiales de la propuesta" in b for b in reporte.blocking)


def test_vincular_a_material_bloqueado_bloquea(base, biblioteca):
    # Si la artista vincula la foto a M-03 (bloqueado por B-02), el guardrail lo ve.
    link_media(biblioteca["vinculada"].id, "M-03", biblioteca["dir"])
    reporte = _revisar(base, biblioteca, _rec(material_ids=["M-03"]), [biblioteca["ok"]])
    assert any("bloqueado por el límite B-02" in b for b in reporte.blocking)


def test_edicion_inexistente_y_formato_distinto(base, biblioteca):
    reporte = _revisar(base, biblioteca, _rec(format="carousel"), [biblioteca["ok"], "DER-000000000000"])
    assert any("no existe la versión editada DER-000000000000" in b for b in reporte.blocking)
    assert any("está editada como 'image', pero la propuesta es 'carousel'" in b for b in reporte.blocking)


def test_sin_ediciones_bloquea(base, biblioteca):
    assert "la propuesta no incluye ninguna versión editada (DER-...)" in _revisar(
        base, biblioteca, _rec(), []).blocking


def test_pie_que_copia_una_tendencia_bloquea(base, biblioteca):
    pie = "así suena una canción antes de que nadie la escuche"
    reporte = _revisar(base, biblioteca, _rec(), [biblioteca["ok"]], pie)
    assert any(b.startswith("pie de la publicación: copia") for b in reporte.blocking)


def test_video_sin_razon_del_audio_bloquea(base, biblioteca, tmp_path):
    # Foto convertida en reel con música propia, sin explicar por qué ese audio.
    media = biblioteca["dir"]
    run_ffmpeg(["-f", "lavfi", "-i", "sine=frequency=220:duration=2", "-c:a", "aac", str(tmp_path / "m.m4a")])
    musica = ingest_media(tmp_path / "m.m4a", media)
    sin_razon = apply_recipe(plan_edits(biblioteca["vinculada"], "reel", music=musica), media)
    reporte = _revisar(base, biblioteca, _rec(format="reel"), [sin_razon.id])
    assert any("falta explicar por qué se eligió el audio ('music_replace')" in b for b in reporte.blocking)


# --- Registro ---------------------------------------------------------------


def test_guardar_releer_y_no_duplicar(base, biblioteca, tmp_path):
    registro = tmp_path / "proposals.jsonl"
    rec = _rec()
    reporte = _revisar(base, biblioteca, rec, [biblioteca["ok"]], "nuevo sencillo")
    hora = datetime(2026, 10, 28, 18, 0, tzinfo=timezone.utc)
    propuesta = save_proposal(rec, (biblioteca["ok"],), "nuevo sencillo", reporte, registro, now=hora)
    assert propuesta.status == PENDING and propuesta.id.startswith("PROP-")
    # La misma propuesta otra vez: no se duplica.
    otra = save_proposal(rec, (biblioteca["ok"],), "nuevo sencillo", reporte, registro)
    assert otra == propuesta
    assert load_proposals(registro) == (propuesta,)
    assert len(registro.read_text(encoding="utf-8").splitlines()) == 1


def test_no_se_puede_guardar_una_propuesta_bloqueada(base, biblioteca, tmp_path):
    rec = _rec()
    reporte = _revisar(base, biblioteca, rec, [biblioteca["suelta"]])
    with pytest.raises(ValidationError, match="BLOQUEADA"):
        save_proposal(rec, (biblioteca["suelta"],), None, reporte, tmp_path / "p.jsonl")
    assert not (tmp_path / "p.jsonl").exists()


def test_informe_de_otra_recomendacion_no_vale(base, biblioteca, tmp_path):
    reporte = _revisar(base, biblioteca, _rec(), [biblioteca["ok"]])
    with pytest.raises(ValidationError, match="no corresponde"):
        save_proposal(_rec(id="REC-OTRA"), (biblioteca["ok"],), None, reporte, tmp_path / "p.jsonl")


def test_registro_sin_salto_final_y_linea_danada(base, biblioteca, tmp_path):
    registro = tmp_path / "proposals.jsonl"
    rec = _rec()
    reporte = _revisar(base, biblioteca, rec, [biblioteca["ok"]])
    primera = save_proposal(rec, (biblioteca["ok"],), None, reporte, registro)
    # Alguien quita el último salto de línea a mano: la siguiente no se pega.
    registro.write_text(registro.read_text(encoding="utf-8").rstrip("\n"), encoding="utf-8")
    segunda = save_proposal(rec, (biblioteca["ok"],), "con pie", reporte, registro)
    assert load_proposals(registro) == (primera, segunda)
    registro.write_text(registro.read_text(encoding="utf-8") + "{roto\n", encoding="utf-8")
    with pytest.raises(ValidationError, match="línea 3: propuesta dañada"):
        load_proposals(registro)


def test_informe_de_la_propuesta(base, biblioteca, tmp_path):
    rec = _rec()
    reporte = _revisar(base, biblioteca, rec, [biblioteca["ok"]])
    texto = describe_proposal(save_proposal(rec, (biblioteca["ok"],), "hola", reporte, tmp_path / "p.jsonl"))
    assert f"PENDIENTE · image el {MIERCOLES.isoformat()} · objetivo G-01" in texto
    assert "Solo la artista puede aprobarla, editarla o rechazarla." in texto
