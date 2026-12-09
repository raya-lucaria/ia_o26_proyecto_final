"""Pruebas del recolector de tendencias (src/genevieve/trends_collector.py).

Sin red: el RSS es un texto FICTICIO con el mismo formato que el de
Google Trends, y la descarga es una función falsa.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_trends_collector.py
"""

# json: leer el archivo guardado. date y timedelta: mover el calendario.
import json
from datetime import date, timedelta

import httpx
import pytest

from genevieve import trends_collector, worker
from genevieve.accounts import SUSPENDED, open_database, register_artist, set_status
from genevieve.creative import load_trends, review_text
from genevieve.artist import load_artist_profile
from genevieve.paths import REPO_ROOT
from genevieve.workspace import trends_path_for

HOY = date(2026, 10, 29)

# Mismo formato que el RSS real; contenido inventado.
RSS = """<?xml version="1.0" encoding="UTF-8"?>
<rss xmlns:ht="https://trends.google.com/trending/rss" version="2.0"><channel>
  <item>
    <title>festival de jazz en el puerto</title>
    <ht:approx_traffic>2000+</ht:approx_traffic>
    <ht:news_item>
      <ht:news_item_title>El festival de jazz del puerto anuncia su cartel completo para noviembre</ht:news_item_title>
      <ht:news_item_url>https://noticias.example/jazz</ht:news_item_url>
    </ht:news_item>
  </item>
  <item>
    <title>luna llena de noviembre</title>
    <ht:approx_traffic>500+</ht:approx_traffic>
  </item>
  <item><title>   </title></item>
</channel></rss>""".encode("utf-8")


class _Respuesta:
    def __init__(self, contenido, estado=200):
        self.content, self.status_code = contenido, estado

    def raise_for_status(self):
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("error", request=httpx.Request("GET", "https://x"), response=None)


def _descarga(contenido=RSS, estado=200):
    pedidas = []

    def http_get(url, **kwargs):
        pedidas.append(url)
        return _Respuesta(contenido, estado)
    http_get.pedidas = pedidas
    return http_get


# --- Leer el RSS ------------------------------------------------------------


def test_leer_el_rss():
    senales = trends_collector.parse_rss(RSS)
    assert [s.topic for s in senales] == ["festival de jazz en el puerto", "luna llena de noviembre"]
    assert senales[0].traffic == "2000+" and senales[0].headlines[0][1] == "https://noticias.example/jazz"
    assert senales[1].headlines == ()


@pytest.mark.parametrize("malo", [
    b'<?xml version="1.0"?><!DOCTYPE rss [<!ENTITY a "aaaa">]><rss>&a;</rss>',
    b"<rss><channel><item><title>roto",
    b"x" * (trends_collector.MAX_RSS_BYTES + 1),
])
def test_rss_peligroso_o_roto(malo):
    with pytest.raises(trends_collector.CollectorError):
        trends_collector.parse_rss(malo)


def test_error_de_red():
    with pytest.raises(trends_collector.CollectorError, match="no se pudo descargar"):
        trends_collector.fetch_rss("MX", _descarga(estado=503))


# --- Guardar y caducar ------------------------------------------------------


def test_recolectar_guardar_y_validar(tmp_path):
    descarga = _descarga()
    informe = trends_collector.collect("MX", tmp_path, HOY, descarga)
    assert (informe.new, informe.total) == (2, 2)
    assert descarga.pedidas == ["https://trends.google.com/trending/rss?geo=MX"]
    temas, _ = load_trends(trends_path_for("MX", tmp_path))
    jazz = temas[0]
    assert jazz.id.startswith("G-") and jazz.captured_at == HOY and "noticias.example/jazz" in jazz.source
    assert "tráfico aproximado: 2000+" in jazz.description
    # Al día siguiente, los mismos temas no son "nuevos".
    otra = trends_collector.collect("MX", tmp_path, HOY + timedelta(days=1), _descarga())
    assert (otra.new, otra.total) == (0, 2)


def test_lo_curado_a_mano_y_los_audios_se_conservan(tmp_path):
    destino = trends_path_for("MX", tmp_path)
    destino.parent.mkdir(parents=True)
    destino.write_text((REPO_ROOT / "data" / "synthetic" / "trends.json").read_text(encoding="utf-8"), encoding="utf-8")
    trends_collector.collect("MX", tmp_path, HOY, _descarga())
    temas, audios = load_trends(destino)
    assert {"T-01", "T-02", "T-03"} <= {t.id for t in temas} and len(audios) == 2
    assert json.loads(destino.read_text(encoding="utf-8"))["data_origin"] == "real"


def test_las_recolectadas_caducan(tmp_path):
    trends_collector.collect("MX", tmp_path, HOY, _descarga())
    vacio = b'<?xml version="1.0"?><rss><channel></channel></rss>'
    trends_collector.collect("MX", tmp_path, HOY + timedelta(days=10), _descarga(vacio))
    assert len(load_trends(trends_path_for("MX", tmp_path))[0]) == 2
    trends_collector.collect("MX", tmp_path, HOY + timedelta(days=15), _descarga(vacio))
    assert load_trends(trends_path_for("MX", tmp_path))[0] == ()


def test_el_antiplagio_protege_los_titulares(tmp_path):
    """El objetivo: Genevieve no puede copiar un titular en el texto de una artista."""
    trends_collector.collect("MX", tmp_path, HOY, _descarga())
    temas, _ = load_trends(trends_path_for("MX", tmp_path))
    perfil = load_artist_profile(REPO_ROOT / "data" / "synthetic" / "artist_profile.json")
    copia = review_text("el festival de jazz del puerto anuncia su cartel completo para noviembre", perfil, temas)
    assert not copia.allowed
    assert review_text("esta noche el puerto suena a jazz", perfil, temas).allowed


# --- El worker --------------------------------------------------------------


def test_el_worker_recolecta_por_region_activa(tmp_path):
    motor = open_database(f"sqlite:///{tmp_path / 'g.db'}")
    raiz, compartido = tmp_path / "accounts", tmp_path / "shared"
    register_artist(motor, "MX", raiz)
    register_artist(motor, "MX", raiz)
    suspendida, _ = register_artist(motor, "AR", raiz)
    set_status(motor, suspendida.id, SUSPENDED)
    descarga = _descarga()
    resumen = worker.collect_trends(motor, compartido, http_get=descarga)
    # Una sola vez por región, y solo regiones con artistas activas.
    assert descarga.pedidas == ["https://trends.google.com/trending/rss?geo=MX"]
    assert resumen == ["MX: 2 nuevas, 2 vigentes"]


def test_un_fallo_no_detiene_a_las_demas_regiones(tmp_path):
    motor = open_database(f"sqlite:///{tmp_path / 'g.db'}")
    register_artist(motor, "AR", tmp_path / "accounts")
    register_artist(motor, "MX", tmp_path / "accounts")

    def http_get(url, **kwargs):
        return _Respuesta(RSS, 503 if "geo=AR" in url else 200)

    resumen = worker.collect_trends(motor, tmp_path / "shared", http_get=http_get)
    assert resumen[0].startswith("AR: no se pudo") and resumen[1] == "MX: 2 nuevas, 2 vigentes"
