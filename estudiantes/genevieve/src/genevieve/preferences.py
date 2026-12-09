"""Preferencias de cada artista: tema, color de acento e idioma de la app.

Dónde viven:
    - En la base (tabla "preferences"): son de la artista y la siguen a
      cualquier teléfono o computadora donde entre.
    - En una cookie (__Host-genevieve-tema): solo para que cada página se dibuje
      ya con su tema, sin consultar la base en cada petición. Se vuelve a
      escribir desde la base cada vez que la artista entra.

La cookie no es secreta (dice "oscuro.salvia.en"), pero lo que trae se valida
siempre contra las listas de design_tokens: un valor inventado se ignora.
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# dataclass(frozen=True): la preferencia, sin depender de la base.
from dataclasses import dataclass

# SQLAlchemy: tipos de columna y sesiones.
from sqlalchemy import ForeignKey, String
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Mapped, Session, mapped_column

from genevieve.accounts import Base
from genevieve.design_tokens import ACCENTS, DEFAULT_ACCENT, DEFAULT_THEME, THEME_NAMES
from genevieve.i18n import DEFAULT_LANGUAGE, LANGUAGES

# __Host-: solo HTTPS y solo este sitio, como la cookie de sesión.
COOKIE = "__Host-genevieve-tema"


class PreferencesRecord(Base):
    __tablename__ = "preferences"

    artist_id: Mapped[str] = mapped_column(ForeignKey("artists.id"), primary_key=True)
    theme: Mapped[str] = mapped_column(String(16), default=DEFAULT_THEME)
    accent: Mapped[str] = mapped_column(String(16), default=DEFAULT_ACCENT)
    # Idioma de la interfaz (ver i18n.LANGUAGES).
    language: Mapped[str] = mapped_column(String(8), default=DEFAULT_LANGUAGE)


@dataclass(frozen=True)
class Appearance:
    theme: str = DEFAULT_THEME
    accent: str = DEFAULT_ACCENT
    # None = la artista todavía no eligió idioma (se usa el del navegador).
    language: str | None = None

    @property
    def cookie_value(self) -> str:
        # Sin idioma elegido, el tercer campo va vacío: se usará el del navegador.
        return f"{self.theme}.{self.accent}.{self.language or ''}"


def clean(theme: str | None, accent: str | None, language: str | None = None) -> Appearance:
    """Una apariencia válida: lo que no está en las listas se cambia por el valor por defecto."""
    return Appearance(theme if theme in THEME_NAMES else DEFAULT_THEME,
                      accent if accent in ACCENTS else DEFAULT_ACCENT,
                      language if language in LANGUAGES else None)


def from_cookie(value: str | None) -> Appearance:
    theme, accent, language = ((value or "").split(".") + ["", "", ""])[:3]
    return clean(theme, accent, language)


def get_appearance(engine: Engine, artist_id: str) -> Appearance:
    with Session(engine) as session:
        record = session.get(PreferencesRecord, artist_id)
        return clean(record.theme, record.accent, record.language) if record else Appearance()


def save_appearance(engine: Engine, artist_id: str, theme: str, accent: str,
                    language: str | None = None) -> Appearance:
    """Guarda las preferencias elegidas. Falla si el tema, el acento o el idioma no existen.

    language None = se conserva el idioma que ya tenía.
    """
    if theme not in THEME_NAMES or accent not in ACCENTS:
        raise ValueError("ese tema o ese color no existen")
    if language is not None and language not in LANGUAGES:
        raise ValueError("ese idioma no está disponible")
    if language is None:
        language = get_appearance(engine, artist_id).language or DEFAULT_LANGUAGE
    with Session(engine) as session, session.begin():
        session.merge(PreferencesRecord(artist_id=artist_id, theme=theme, accent=accent, language=language))
    return Appearance(theme, accent, language)
