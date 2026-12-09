"""Clave del modelo de cada artista, guardada CIFRADA (Día 7).

Qué guarda:
    La clave de OpenRouter que la artista conectó con "Conectar con
    OpenRouter". Con ella pagan sus trabajos (su cupo gratuito o sus
    créditos), no la cuenta de la autora.

Cómo se protege:
    - Se cifra con Fernet (cifrado simétrico autenticado de la biblioteca
      cryptography) usando una CLAVE MAESTRA que vive en .env
      (GENEVIEVE_SECRET_KEY), fuera de Git y fuera de la base. Quien robe
      solo la base no puede leer ninguna clave.
    - Fernet además detecta si alguien modificó lo cifrado.
    - Ninguna función devuelve la clave en texto: model_for() la descifra
      solo para crear el cliente del modelo, que la oculta (repr=False).
    - Desconectar borra la fila: la clave deja de existir en Genevieve.

Para generar la clave maestra SIN mostrarla (una sola vez, en el servidor):
    .venv/bin/python -c "from cryptography.fernet import Fernet; open('.env','a').write('GENEVIEVE_SECRET_KEY=' + Fernet.generate_key().decode() + '\\n')"
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# datetime y timezone: fecha de conexión, en UTC.
from datetime import datetime, timezone

# Fernet: cifrado autenticado. InvalidToken: lo cifrado fue alterado o la clave maestra no coincide.
from cryptography.fernet import Fernet, InvalidToken

# SQLAlchemy: tipos de columna y sesiones.
from sqlalchemy import DateTime, ForeignKey, String, Text, delete
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Mapped, Session, mapped_column

from genevieve.accounts import Base
from genevieve.model_client import OpenAICompatibleClient

OPENROUTER = "openrouter"


class KeyStoreError(Exception):
    """No hay clave conectada, o no se puede descifrar."""


class ModelKeyRecord(Base):
    """La clave cifrada del modelo de una artista (una por artista)."""

    __tablename__ = "model_keys"

    artist_id: Mapped[str] = mapped_column(ForeignKey("artists.id"), primary_key=True)
    provider: Mapped[str] = mapped_column(String(16))
    ciphertext: Mapped[str] = mapped_column(Text)
    connected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


def _fernet(master_key: str) -> Fernet:
    if not master_key:
        raise KeyStoreError("falta GENEVIEVE_SECRET_KEY en .env")
    try:
        return Fernet(master_key.encode("ascii"))
    except (ValueError, UnicodeEncodeError):
        raise KeyStoreError("GENEVIEVE_SECRET_KEY no tiene el formato de una clave Fernet") from None


def save_model_key(engine: Engine, master_key: str, artist_id: str, api_key: str,
                   provider: str = OPENROUTER) -> None:
    """Cifra y guarda (o reemplaza) la clave del modelo de una artista."""
    ciphertext = _fernet(master_key).encrypt(api_key.encode("utf-8")).decode("ascii")
    with Session(engine) as session, session.begin():
        # merge: inserta, o reemplaza si la artista ya tenía una clave.
        session.merge(ModelKeyRecord(artist_id=artist_id, provider=provider, ciphertext=ciphertext,
                                     connected_at=datetime.now(timezone.utc)))


def has_model_key(engine: Engine, artist_id: str) -> bool:
    with Session(engine) as session:
        return session.get(ModelKeyRecord, artist_id) is not None


def delete_model_key(engine: Engine, artist_id: str) -> None:
    """Desconectar: la clave se borra de Genevieve."""
    with Session(engine) as session, session.begin():
        session.execute(delete(ModelKeyRecord).where(ModelKeyRecord.artist_id == artist_id))


def api_key_for(engine: Engine, master_key: str, artist_id: str) -> str:
    """La clave de OpenRouter de ESTA artista, descifrada (solo en la recepción, Paso 46)."""
    with Session(engine) as session:
        record = session.get(ModelKeyRecord, artist_id)
        if record is None:
            raise KeyStoreError("la artista no ha conectado su cuenta de OpenRouter")
        ciphertext = record.ciphertext
    try:
        return _fernet(master_key).decrypt(ciphertext.encode("ascii")).decode("utf-8")
    except InvalidToken:
        raise KeyStoreError("no se pudo descifrar la clave (¿cambió GENEVIEVE_SECRET_KEY?)") from None


def model_for(engine: Engine, master_key: str, artist_id: str) -> OpenAICompatibleClient:
    """El cliente del modelo de ESTA artista, con su clave descifrada solo aquí."""
    return OpenAICompatibleClient(api_key_for(engine, master_key, artist_id))
