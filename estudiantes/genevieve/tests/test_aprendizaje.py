"""Pruebas de "Genevieve aprende de ti" (Paso 53, learning.py).

Comprueban que:
    - su voz sale de los pies de SUS publicaciones (primero las reales, las más recientes);
    - lo que corrigió y lo que pidió en otros hilos llega al siguiente trabajo;
    - si apaga el aprendizaje, no llega nada;
    - la traza guarda solo el tamaño, no sus textos;
    - sus métricas se vuelven SUGERENCIAS (nunca reglas solas);
    - los topes de la capa de personalización no se pueden pasar;
    - su perfil le muestra lo mismo que ve el modelo.

Todas usan el modelo falso: ninguna gasta cupo ni usa la red.

    .venv/bin/python -m pytest -v tests/test_aprendizaje.py
"""

import json
from datetime import datetime, timedelta, timezone

from genevieve import learning
from genevieve import preference_memory as memoria
from genevieve.model_client import ModelReply
from genevieve.posts import Post, PostMetrics

from test_jobs import _pedir, _trabajar, artista  # noqa: F401  (artista es un fixture)
from test_review import _decidir, propuesta  # noqa: F401  (propuesta es un fixture)
from test_web import _csrf, app  # noqa: F401  (app es un fixture)

T0 = datetime(2026, 10, 1, 12, tzinfo=timezone.utc)


def _post(i, caption=None, origin="real", fmt="image", saves=None, reach=1000, days=0):
    publicado = T0 + timedelta(days=days)
    metricas = None if saves is None else PostMetrics(collected_at=publicado + timedelta(days=7), reach=reach,
                                                      saves=saves)
    return Post(id=f"POST-{i:03d}", published_at=publicado, format=fmt, is_collaboration=False,
                data_origin=origin, caption=caption, metrics=metricas)


# --- Su voz -------------------------------------------------------------------


def test_su_voz_primero_lo_real_y_lo_reciente():
    posts = (_post(1, "viejo real", days=0), _post(2, "nuevo real", days=5),
             _post(3, "sintético más nuevo", origin="synthetic", days=9), _post(4, None, days=10),
             _post(5, "Nuevo   real", days=6), _post(6, "x" * 400, days=1))
    voz = learning.voice_samples(posts, count=3, chars=50)
    # Lo real va antes que lo sintético; sin repetir ("Nuevo real" ya está); recortado a 50.
    assert voz == ("Nuevo real", "x" * 49 + "…", "viejo real")


def test_los_topes_no_se_pueden_pasar():
    extremo = learning.bounded(learning.LearningLimits(voice_samples=999, sample_chars=1, corrections=-5))
    assert (extremo.voice_samples, extremo.sample_chars, extremo.corrections) == (12, 80, 0)


# --- De un trabajo al siguiente -------------------------------------------------


def _segundo_trabajo(app, artista):  # noqa: F811
    _pedir(artista["cliente"], "Ideas para la semana.", autonomy=1)
    (trabajo,), (modelo,) = _trabajar(app, [ModelReply("Te propongo tres ideas.")])
    return trabajo, modelo.seen[0][0]["content"]


def test_lo_que_corrigio_y_lo_que_pidio_llega_al_siguiente_trabajo(app, artista, propuesta):  # noqa: F811
    cliente, carpeta = artista["cliente"], artista["carpeta"]
    assert memoria.load(carpeta).enabled  # activado desde el inicio (Paso 53)
    _decidir(cliente, propuesta, "editar", caption="el muelle sabe esperar")
    trabajo, sistema = _segundo_trabajo(app, artista)
    assert "Lo que Genevieve sabe de la artista por su uso" in sistema
    assert "ella lo dejó «el muelle sabe esperar»" in sistema
    assert "1 aprobadas tal cual, 1 corregidas, 0 rechazadas" in sistema
    # El pedido del primer trabajo (otro hilo) también llega.
    assert "Pidió: «Prepara una publicación con la foto del muelle.»" in sistema
    # La traza guarda el tamaño de la memoria, no su texto.
    traza = (carpeta.root / "traces" / f"{trabajo.id}.jsonl").read_text(encoding="utf-8")
    eventos = [json.loads(linea) for linea in traza.splitlines()]
    (memoria_evento,) = [e for e in eventos if e["event"] == "memoria"]
    assert memoria_evento["chars"] > 0 and "el muelle sabe esperar" not in traza


def test_apagado_no_llega_nada(app, artista, propuesta):  # noqa: F811
    cliente, carpeta = artista["cliente"], artista["carpeta"]
    _decidir(cliente, propuesta, "rechazar", reason="muy oscuro")
    memoria.set_enabled(carpeta, False)
    _, sistema = _segundo_trabajo(app, artista)
    assert "Lo que Genevieve sabe" not in sistema and "muy oscuro" not in sistema


def test_su_perfil_muestra_lo_mismo_que_ve_el_modelo(app, artista, propuesta):  # noqa: F811
    cliente = artista["cliente"]
    assert "Todavía nada" in cliente.get("/perfil").text
    _decidir(cliente, propuesta, "rechazar", reason="el texto tapa la foto")
    pagina = cliente.get("/perfil").text
    assert "Ver lo que Genevieve sabe de ti" in pagina and "Rechazó una porque: «el texto tapa la foto»" in pagina


# --- Métricas → sugerencias ---------------------------------------------------------


def _con_metricas():
    reels = tuple(_post(i, fmt="reel", saves=90, days=i * 7) for i in range(1, 4))
    fotos = tuple(_post(i, fmt="image", saves=30, days=i * 7 + 1) for i in range(4, 7))
    return reels + fotos


def test_sus_metricas_dan_una_frase_descriptiva():
    hallazgos = learning.metric_findings(_con_metricas())
    assert any("formato «reel»" in h and "3.0× más guardados" in h and "«image»" in h for h in hallazgos)
    # Con muy pocas publicaciones no se concluye nada.
    assert learning.metric_findings(_con_metricas()[:2]) == ()


def test_las_metricas_quedan_como_sugerencia_no_como_regla(tmp_path, monkeypatch):
    from genevieve.workspace import Workspace
    carpeta = Workspace("ART-000000000000", tmp_path)
    monkeypatch.setattr(learning, "_posts", lambda _ws: _con_metricas())
    guardadas = learning.suggest_from_metrics(carpeta)
    assert guardadas and len(guardadas) <= learning.MAX_METRIC_SUGGESTIONS
    estado = memoria.load(carpeta)
    assert {p.source for p in estado.suggestions} == {"métricas"} and estado.active == ()
    # Apagado: no se guarda nada.
    otra = Workspace("ART-000000000001", tmp_path / "otra")
    memoria.set_enabled(otra, False)
    assert learning.suggest_from_metrics(otra) == ()
