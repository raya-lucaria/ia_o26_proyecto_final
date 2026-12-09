"""Vocabulario compartido por varios módulos de Genevieve.

Por qué existe este archivo:
    artist.py necesita saber qué formatos y qué días de la semana son
    válidos (para las reglas de preferencia, p. ej. "evitar los lunes").
    Esos valores estaban en posts.py y analysis.py, pero posts.py ya
    importa artist.py. Si artist.py importara posts.py, se formaría una
    IMPORTACIÓN CIRCULAR: Python empieza a cargar A, A pide B, B pide A
    (que aún no terminó de cargarse) y falla.

    La solución es poner el vocabulario aquí, en un módulo que no importa
    nada de Genevieve. Todos pueden importarlo sin depender entre sí:

        vocabulary.py  ◄── artist.py  ◄── posts.py  ◄── analysis.py
              ▲                                            │
              └────────────────────────────────────────────┘

posts.py y analysis.py siguen ofreciendo POST_FORMATS y WEEKDAYS_ES
(los importan de aquí), así que el código que ya los usaba no cambia.
"""

# unicodedata sabe convertir un texto a una forma Unicode única (ver normalize_tag).
import unicodedata

# Formatos de publicación que Genevieve reconoce.
POST_FORMATS = frozenset({"image", "carousel", "reel", "story"})

# Días de la semana en español. datetime.weekday() devuelve 0 para lunes
# y 6 para domingo, que es justo la posición en esta tupla.
WEEKDAYS_ES = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")


def normalize_tag(tag: str) -> str:
    """Devuelve la forma única de un tag, para comparar tags con seguridad.

    Dos tags que una persona considera iguales pueden ser textos distintos
    para la computadora, y entonces un límite se saltaría sin que nadie lo
    note:
      - Mayúsculas: "Familia" y "familia".
      - Formas Unicode: la "ó" de "canción" puede guardarse como UN
        carácter (ó, forma NFC) o como DOS (o + acento, forma NFD). Se ven
        iguales, pero no son el mismo texto. Pasa al copiar texto de otras
        apps, y pasará con los tags que proponga un modelo de IA.

    Por eso todos los tags pasan por aquí al leerse y al compararse:
      1. strip(): quita espacios al inicio y al final.
      2. NFC: junta letra + acento en un solo carácter.
      3. casefold(): minúsculas "fuertes" (más completas que lower()).

    normalize_tag("  Canción ") -> "canción"
    """
    return unicodedata.normalize("NFC", tag.strip()).casefold()
