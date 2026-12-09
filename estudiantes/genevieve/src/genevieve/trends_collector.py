"""Recolector de tendencias por región, sin LLM (pendiente desde el plan de la PWA).

Qué hace:
    Una vez al día (lo llama el worker), por cada región donde hay artistas:
    1. Descarga el RSS PÚBLICO de búsquedas en tendencia de Google Trends
       ("Trending now") de esa región: unas 10 búsquedas con su tráfico
       aproximado y titulares de noticias relacionados.
    2. Convierte cada búsqueda en una tendencia de Genevieve (creative.py),
       con su FUENTE (la URL) y su FECHA de captura. Los titulares quedan
       como "frases de ejemplo": son lo que el anti-plagio compara, así que
       Genevieve no puede copiar un titular en el pie de una artista.
    3. Las mezcla con las anteriores de esa región: guarda las de los
       últimos TREND_MAX_AGE_DAYS días (las viejas caducan), no repite
       temas y conserva intactas las tendencias curadas a mano y los audios.
    4. Valida el archivo con las reglas de siempre (load_trends) antes de
       reemplazarlo, de golpe.

Por qué así:
    - Cero tokens: es lectura y transformación determinista.
    - El modelo NO inventa tendencias: solo puede elegir, entre las que
      trae este recolector, las que sirven para la obra de cada artista.
    - Son tendencias GENERALES de búsqueda (contexto cultural), no lo que
      suena en los reels. Para eso hará falta la API de Instagram.

Seguridad:
    - El XML viene de internet: se rechaza si declara DOCTYPE o entidades
      (defensa contra "XML bombs") y si pesa más de MAX_RSS_BYTES.
    - Un fallo de red no rompe nada: se registra y se reintenta mañana.
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# hashlib: ids estables por tema y fecha. json y os: escribir el archivo de golpe.
import hashlib
import json
import os

# ElementTree: leer el XML del RSS (con las defensas de arriba).
import xml.etree.ElementTree as ElementTree

# dataclass: las señales y el informe. date y timedelta: caducidad.
from dataclasses import dataclass
from datetime import date, timedelta

# Path representa una ruta de archivo. Callable: la función de descarga (falsa en pruebas).
from pathlib import Path
from typing import Callable

# httpx: la descarga del RSS.
import httpx

from genevieve.creative import TREND_MAX_AGE_DAYS, load_trends
from genevieve.validation import ValidationError
from genevieve.workspace import DEFAULT_SHARED_ROOT, check_region, trends_path_for

GOOGLE_TRENDS_RSS = "https://trends.google.com/trending/rss?geo={region}"
HT_NAMESPACE = {"ht": "https://trends.google.com/trending/rss"}

# Tamaño máximo del RSS (el real pesa unos 20 KB).
MAX_RSS_BYTES = 2 * 1024 * 1024
HTTP_TIMEOUT = 20

# Máximo de titulares guardados por tendencia.
MAX_HEADLINES = 3

# Prefijo de los ids de las tendencias recolectadas (las curadas a mano usan otro).
COLLECTED_PREFIX = "G-"

# Cómo descargar (en las pruebas, una función falsa sin red).
HttpGet = Callable[..., httpx.Response]


class CollectorError(Exception):
    """No se pudo descargar o leer el RSS."""


@dataclass(frozen=True)
class Signal:
    """Una búsqueda en tendencia, tal como la da Google Trends."""

    topic: str
    traffic: str | None
    headlines: tuple[tuple[str, str], ...]   # (titular, URL)


@dataclass(frozen=True)
class CollectReport:
    region: str
    new: int      # temas nuevos hoy
    total: int    # temas recolectados vigentes, tras mezclar


def parse_rss(content: bytes) -> list[Signal]:
    """Lee el RSS de Google Trends. Rechaza XML con DOCTYPE o entidades."""
    if len(content) > MAX_RSS_BYTES:
        raise CollectorError("el RSS es demasiado grande")
    head = content[:4096].upper()
    if b"<!DOCTYPE" in head or b"<!ENTITY" in content.upper():
        raise CollectorError("el RSS declara DOCTYPE o entidades: se rechaza por seguridad")
    try:
        root = ElementTree.fromstring(content)
    except ElementTree.ParseError as error:
        raise CollectorError(f"el RSS no es XML válido ({error})") from None
    signals = []
    for item in root.iter("item"):
        topic = (item.findtext("title") or "").strip()
        if not topic:
            continue
        traffic = (item.findtext("ht:approx_traffic", namespaces=HT_NAMESPACE) or "").strip() or None
        headlines = []
        for news in item.findall("ht:news_item", HT_NAMESPACE)[:MAX_HEADLINES]:
            title = (news.findtext("ht:news_item_title", namespaces=HT_NAMESPACE) or "").strip()
            url = (news.findtext("ht:news_item_url", namespaces=HT_NAMESPACE) or "").strip()
            if title:
                headlines.append((title, url))
        signals.append(Signal(topic, traffic, tuple(headlines)))
    return signals


def fetch_rss(region: str, http_get: HttpGet = httpx.get) -> bytes:
    """Descarga el RSS público de una región."""
    url = GOOGLE_TRENDS_RSS.format(region=check_region(region))
    try:
        response = http_get(url, timeout=HTTP_TIMEOUT, follow_redirects=True,
                            headers={"User-Agent": "Genevieve/0.1 (prototipo de tesis)"})
        response.raise_for_status()
    except httpx.HTTPError as error:
        raise CollectorError(f"no se pudo descargar el RSS de {region}: {type(error).__name__}") from None
    return response.content


def _topic_id(topic: str, day: date) -> str:
    """Id estable: el mismo tema el mismo día siempre da el mismo id."""
    digest = hashlib.sha256(f"{topic.lower()}|{day.isoformat()}".encode("utf-8")).hexdigest()[:10]
    return f"{COLLECTED_PREFIX}{digest}"


def to_topics(signals: list[Signal], region: str, today: date) -> list[dict]:
    """Convierte las señales en tendencias con el formato de trends.json."""
    topics = []
    for signal in signals:
        traffic = f" (tráfico aproximado: {signal.traffic})" if signal.traffic else ""
        first = signal.headlines[0] if signal.headlines else None
        description = f"Búsqueda en tendencia en {region}{traffic}."
        if first:
            description += f" Titular relacionado: {first[0]}"
        topics.append({
            "id": _topic_id(signal.topic, today),
            "topic": signal.topic,
            "description": description,
            # Los titulares son "frases de ejemplo": el anti-plagio impide copiarlos.
            "example_phrases": [title for title, _ in signal.headlines],
            "captured_at": today.isoformat(),
            "source": f"Google Trends {region}: {first[1] if first and first[1] else GOOGLE_TRENDS_RSS.format(region=region)}",
        })
    return topics


def merge_and_save(path: Path, new_topics: list[dict], today: date) -> tuple[int, int]:
    """Mezcla con lo anterior, valida y guarda de golpe. Devuelve (nuevas, vigentes recolectadas)."""
    path = Path(path)
    existing = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    old_topics = existing.get("topics", [])
    oldest = today - timedelta(days=TREND_MAX_AGE_DAYS)

    # Curadas a mano: se conservan siempre. Recolectadas: solo las vigentes.
    curated = [t for t in old_topics if not t.get("id", "").startswith(COLLECTED_PREFIX)]
    collected = [t for t in old_topics if t.get("id", "").startswith(COLLECTED_PREFIX)
                 and date.fromisoformat(t["captured_at"]) >= oldest]
    # "Nuevas" = temas que no estaban ANTES de mezclar.
    known = {t["topic"].lower() for t in collected}
    new_count = sum(1 for t in new_topics if t["topic"].lower() not in known)
    # Un tema repetido se queda con su captura más reciente (la de hoy).
    seen_today = {t["topic"].lower() for t in new_topics}
    collected = [t for t in collected if t["topic"].lower() not in seen_today]
    data = {"data_origin": "real", "topics": curated + new_topics + collected,
            "audios": existing.get("audios", [])}

    # Validar con las reglas de siempre ANTES de reemplazar el archivo.
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    try:
        load_trends(temporary)
    except ValidationError:
        temporary.unlink(missing_ok=True)
        raise
    os.replace(temporary, path)
    return new_count, len(new_topics) + len(collected)


def collect(region: str, shared_root: Path = DEFAULT_SHARED_ROOT, today: date | None = None,
            http_get: HttpGet = httpx.get) -> CollectReport:
    """Recolecta las tendencias de hoy de una región y las guarda."""
    today = today or date.today()
    signals = parse_rss(fetch_rss(region, http_get))
    new, total = merge_and_save(trends_path_for(region, shared_root), to_topics(signals, region, today), today)
    return CollectReport(region, new, total)


def main() -> None:
    """Recolectar a mano: .venv/bin/python -m genevieve.trends_collector MX US …"""
    import sys

    for region in sys.argv[1:] or ["MX"]:
        try:
            report = collect(region)
            print(f"{region}: {report.new} nuevas, {report.total} vigentes")
        except (CollectorError, ValidationError) as error:
            print(f"{region}: no se pudo ({error})")


if __name__ == "__main__":
    main()
