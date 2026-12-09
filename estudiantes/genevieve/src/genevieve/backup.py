"""Copia consistente de la base para las copias de seguridad (Día 12).

Por qué existe:
    La base (SQLite) está en uso todo el tiempo: la web y el worker
    escriben en ella. Copiar el archivo "a mano" mientras alguien escribe
    puede dar una copia rota. SQLite trae una función de copia EN LÍNEA
    (backup API) que produce una copia coherente sin detener nada.

Cómo encaja en las copias de seguridad (ver deploy/backup.sh):
    1. Este módulo deja la copia coherente en data/private/backup/genevieve.db
       y, desde el Paso 45, una por celda en data/private/backup/cells/ART-….db.
    2. restic copia data/private (carpetas de las artistas + esa copia),
       CIFRADA con una contraseña que solo tiene la responsable, a un bucket S3.
    3. restic borra las copias de más de 30 días: lo que una artista borra
       desaparece también de las copias en 30 días, como promete el aviso.

Para usarlo:
    python -m genevieve.backup

No usa ningún modelo de lenguaje.
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# sqlite3: la función de copia en línea de SQLite (biblioteca estándar).
import sqlite3

# Path representa una ruta de archivo.
from pathlib import Path

from genevieve.accounts import DEFAULT_DATABASE_URL
from genevieve.cells import CELL_DB_NAME
from genevieve.paths import PRIVATE_DIR
from genevieve.workspace import DEFAULT_DATA_ROOT

# Dónde queda la copia coherente (dentro de lo que restic respalda).
DEFAULT_SNAPSHOT_DIR = PRIVATE_DIR / "backup"


class BackupError(Exception):
    """No se pudo hacer la copia."""


def _copy(source_path: Path, destination: Path) -> Path:
    """Copia coherente de UNA base SQLite (en línea), revisada y con permisos 600."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    # Se escribe primero en un archivo temporal y luego se renombra: si algo falla a la
    # mitad, la copia anterior sigue intacta.
    partial = destination.with_name(destination.name + ".parcial")
    source = sqlite3.connect(source_path)
    try:
        target = sqlite3.connect(partial)
        try:
            source.backup(target)
            # integrity_check: la copia se abre y se revisa antes de darla por buena.
            if target.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise BackupError("la copia no pasó la revisión de integridad")
        finally:
            target.close()
    finally:
        source.close()
    partial.replace(destination)
    # Solo la dueña del servidor puede leerla (tiene correos y claves cifradas).
    destination.chmod(0o600)
    return destination


def snapshot(database_url: str = DEFAULT_DATABASE_URL, out_dir: Path = DEFAULT_SNAPSHOT_DIR) -> Path:
    """Copia la base SQLite en out_dir/genevieve.db de forma coherente y devuelve la ruta."""
    if not database_url.startswith("sqlite:///"):
        # Con PostgreSQL, la copia se hace con pg_dump (cuando se cambie de base).
        raise BackupError("la copia en línea solo aplica a SQLite")
    source_path = Path(database_url.removeprefix("sqlite:///"))
    if not source_path.exists():
        raise BackupError(f"no existe la base {source_path}")
    return _copy(source_path, Path(out_dir) / "genevieve.db")


def snapshot_cells(data_root: Path = DEFAULT_DATA_ROOT, out_dir: Path = DEFAULT_SNAPSHOT_DIR) -> list[Path]:
    """Copia coherente de la base de CADA celda en out_dir/cells/ART-….db (Paso 45).

    restic no respalda los cell.db "vivos" (se excluyen en docker-compose.yml):
    respalda estas copias. Las de artistas que ya no existen se quitan, para que
    lo borrado salga también de las copias en 30 días.
    """
    cells_dir = Path(out_dir) / "cells"
    made = []
    for source in sorted(Path(data_root).glob(f"ART-*/{CELL_DB_NAME}")):
        made.append(_copy(source, cells_dir / f"{source.parent.name}.db"))
    if cells_dir.is_dir():
        for stale in cells_dir.glob("ART-*.db"):
            if stale not in made:
                stale.unlink()
    return made


def main() -> None:
    """Hace la copia con la misma base que usa la aplicación."""
    import os

    path = snapshot(os.environ.get("GENEVIEVE_DATABASE_URL", DEFAULT_DATABASE_URL))
    print(f"copia coherente de la base: {path}")
    cells = snapshot_cells(Path(os.environ.get("GENEVIEVE_DATA_ROOT", DEFAULT_DATA_ROOT)))
    print(f"copias coherentes de las celdas: {len(cells)}")


if __name__ == "__main__":
    main()
