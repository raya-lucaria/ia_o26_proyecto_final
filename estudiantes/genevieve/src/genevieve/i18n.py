"""Idiomas de la interfaz de Genevieve.

Cómo funciona (al estilo gettext, sin dependencias):
    - En las plantillas y en web.py, cada texto que ve la artista se
      escribe EN ESPAÑOL dentro de t(): {{ t("Tu biblioteca") }}.
      El texto en español es la clave: las plantillas se leen igual que
      antes y el español no necesita catálogo.
    - Cada otro idioma tiene su catálogo en locales/<código>.json:
      {"Tu biblioteca": "Your library", ...}.
    - Si a un catálogo le falta un texto, se muestra en español (nunca una
      clave rara). Una prueba (tests/test_i18n.py) comprueba que NINGÚN
      texto de las plantillas ni de web.py falte en ningún catálogo.
    - Los textos con datos usan {nombre}: t("Hola, {name}", name="Lía").

Añadir un idioma:
    1. Copiar locales/en.json como locales/<código>.json y traducir los valores.
    2. Añadirlo a LANGUAGES (con su nombre en su propio idioma).
    3. Correr las pruebas: dirán si falta algo.

Qué idioma se usa:
    - Con sesión: el que la artista eligió en Apariencia (se guarda en su cuenta).
    - Sin sesión (entrar, correo): el del navegador (Accept-Language), si existe aquí.
    - Si no, español (Genevieve empieza en México).
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# json: leer los catálogos. lru_cache: leerlos una sola vez.
import json
from functools import lru_cache

# Path representa una ruta de archivo.
from pathlib import Path

LOCALES_DIR = Path(__file__).parent / "locales"

# Idiomas disponibles, con su nombre en su propio idioma (así se reconocen al elegir).
LANGUAGES = {"es": "Español", "en": "English"}
DEFAULT_LANGUAGE = "es"

# Nombre de cada idioma en español, para las instrucciones del modelo
# ("escríbele a la artista en inglés").
LANGUAGE_NAMES_ES = {"es": "español", "en": "inglés"}


# Idiomas en los que la artista puede PUBLICAR. Son muchos más que los de la
# interfaz: la artista decide en cada encargo en qué idioma (o idiomas) va
# el texto de su publicación, sin importar el idioma de su app.
#   código ISO 639-1: (nombre en su propio idioma, nombre en español para el modelo)
# El nombre propio (endónimo) se reconoce sin traducir: "日本語", "Português".
PUBLISH_LANGUAGES: dict[str, tuple[str, str]] = {
    "es": ("Español", "español"),
    "en": ("English", "inglés"),
    "pt": ("Português", "portugués"),
    "fr": ("Français", "francés"),
    "it": ("Italiano", "italiano"),
    "de": ("Deutsch", "alemán"),
    "ca": ("Català", "catalán"),
    "nl": ("Nederlands", "neerlandés"),
    "ja": ("日本語", "japonés"),
    "ko": ("한국어", "coreano"),
    "zh": ("中文", "chino"),
    "ar": ("العربية", "árabe"),
    "hi": ("हिन्दी", "hindi"),
    "tr": ("Türkçe", "turco"),
    "pl": ("Polski", "polaco"),
}

# Máximo de idiomas en una misma publicación (p. ej. un pie bilingüe).
MAX_PUBLISH_LANGUAGES = 3


def clean_publish_languages(codes) -> tuple[str, ...]:
    """Los idiomas de publicación elegidos, sin repetidos ni códigos desconocidos.

    Falla con ValueError si hay más de MAX_PUBLISH_LANGUAGES o algún código no existe.
    """
    codes = tuple(dict.fromkeys(code for code in codes or () if code))
    unknown = [code for code in codes if code not in PUBLISH_LANGUAGES]
    if unknown:
        raise ValueError("ese idioma de publicación no está disponible")
    if len(codes) > MAX_PUBLISH_LANGUAGES:
        raise ValueError(f"elige como máximo {MAX_PUBLISH_LANGUAGES} idiomas para una publicación")
    return codes


def spanish_list(codes) -> str:
    """ "español e inglés", "español, inglés y francés": para las instrucciones del modelo."""
    names = [PUBLISH_LANGUAGES[code][1] for code in codes if code in PUBLISH_LANGUAGES]
    if len(names) <= 1:
        return "".join(names)
    # En español, "y" se vuelve "e" antes de sonido "i" ("portugués e inglés"),
    # pero no antes de "hie" ("agua y hielo").
    last = names[-1]
    conjunction = " e " if (last.startswith(("i", "hi")) and not last.startswith("hie")) else " y "
    return ", ".join(names[:-1]) + conjunction + last


@lru_cache(maxsize=None)
def catalog(language: str) -> dict[str, str]:
    """El catálogo de un idioma (vacío para el español, que es la clave)."""
    if language == DEFAULT_LANGUAGE:
        return {}
    path = LOCALES_DIR / f"{language}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def translate(language: str, text: str, **values: object) -> str:
    """El texto en el idioma pedido, con sus datos ({name}…) ya puestos."""
    translated = catalog(language).get(text, text) if language in LANGUAGES else text
    return translated.format(**values) if values else translated


def clean_language(language: str | None) -> str:
    """Un idioma válido; cualquier otro valor se cambia por el idioma por defecto."""
    return language if language in LANGUAGES else DEFAULT_LANGUAGE


def from_accept_language(header: str | None) -> str:
    """El primer idioma del navegador que Genevieve tenga ("en-US,en;q=0.9" → "en")."""
    for part in (header or "").split(","):
        code = part.split(";")[0].strip().lower()[:2]
        if code in LANGUAGES:
            return code
    return DEFAULT_LANGUAGE
