"""Espacio de trabajo de cada artista: sus carpetas y archivos (Día 6).

Por qué existe:
    En la versión alojada habrá varias artistas en el mismo servidor.
    Cada una tiene SU carpeta, y todo lo que Genevieve lee o escribe para
    ella sale de ahí: perfil, publicaciones, material, propuestas,
    decisiones y trazas. El servidor MCP y el harness se crean POR
    ARTISTA con esas rutas, así que el modelo nunca puede llegar a los
    archivos de otra.

    data/private/accounts/           ← DATA_ROOT (fuera de Git)
      ART-1a2b3c4d5e6f/              ← una artista (permisos 0700: solo el servidor)
        artist_profile.json
        posts.json                   ← opcional: las métricas pueden no existir
        writings.json                ← opcional
        media/                       ← originales, copias de trabajo y ediciones
        proposals.jsonl
        decisions.jsonl
        traces/                      ← una traza por trabajo del harness
    data/private/shared/trends/
      trends_MX.json                 ← tendencias por región (compartidas)

Reglas de seguridad:
    - El id de la artista se valida con una expresión exacta ("ART-" + 12
      hexadecimales) ANTES de construir cualquier ruta: un id como
      "../otra" nunca llega a ser una ruta.
    - Además, la ruta final se comprueba con resolve(): debe quedar
      dentro de DATA_ROOT (defensa en profundidad).
    - Las carpetas se crean con permisos 0700.
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# os: leer la variable de entorno que cambia la carpeta de datos.
import os

# re: validar ids de artista y códigos de región.
import re

# secrets: ids aleatorios imposibles de adivinar.
import secrets

# dataclass(frozen=True): objetos de datos inmutables.
from dataclasses import dataclass

# Path representa una ruta de archivo.
from pathlib import Path

from genevieve.harness import GenevieveHarness, HarnessLimits
from genevieve.mcp_server import create_server
from genevieve.model_client import ModelClient
from genevieve.paths import PRIVATE_DIR

# Carpeta raíz de las artistas; se cambia con GENEVIEVE_DATA_ROOT (p. ej. en el servidor).
DEFAULT_DATA_ROOT = Path(os.environ.get("GENEVIEVE_DATA_ROOT", PRIVATE_DIR / "accounts"))

# Carpeta de lo compartido entre artistas (tendencias por región).
DEFAULT_SHARED_ROOT = Path(os.environ.get("GENEVIEVE_SHARED_ROOT", PRIVATE_DIR / "shared"))

# Forma exacta de un id de artista y de un código de región (ISO 3166, p. ej. "MX").
ARTIST_ID_PATTERN = re.compile(r"^ART-[0-9a-f]{12}$")
REGION_PATTERN = re.compile(r"^[A-Z]{2}$")

# Permisos de las carpetas: lectura, escritura y entrada solo para el dueño.
FOLDER_MODE = 0o700


class WorkspaceError(Exception):
    """Un id o una región con forma inválida, o una ruta fuera de su sitio."""


def new_artist_id() -> str:
    """Id aleatorio de artista: "ART-" + 12 caracteres hexadecimales."""
    return "ART-" + secrets.token_hex(6)


def check_artist_id(artist_id: str) -> str:
    if not isinstance(artist_id, str) or not ARTIST_ID_PATTERN.match(artist_id):
        raise WorkspaceError(f"id de artista inválido: {artist_id!r}")
    return artist_id


def check_region(region: str) -> str:
    if not isinstance(region, str) or not REGION_PATTERN.match(region):
        raise WorkspaceError(f"región inválida: {region!r} (se esperan 2 letras mayúsculas, p. ej. 'MX')")
    return region


@dataclass(frozen=True)
class Workspace:
    """Las rutas de UNA artista. No crea nada por sí solo: ver create_workspace()."""

    artist_id: str
    root: Path

    @property
    def profile_path(self) -> Path:
        return self.root / "artist_profile.json"

    @property
    def posts_path(self) -> Path:
        return self.root / "posts.json"

    @property
    def writings_path(self) -> Path:
        return self.root / "writings.json"

    @property
    def media_dir(self) -> Path:
        return self.root / "media"

    @property
    def proposals_path(self) -> Path:
        return self.root / "proposals.jsonl"

    @property
    def decisions_path(self) -> Path:
        return self.root / "decisions.jsonl"

    @property
    def traces_dir(self) -> Path:
        return self.root / "traces"

    @property
    def has_profile(self) -> bool:
        return self.profile_path.exists()

    @property
    def has_metrics(self) -> bool:
        """¿Hay publicaciones con métricas? Son opcionales: sin ellas Genevieve sigue funcionando."""
        return self.posts_path.exists()


def workspace_for(artist_id: str, data_root: Path = DEFAULT_DATA_ROOT) -> Workspace:
    """Las rutas de una artista, comprobando que el id y la ruta sean seguros."""
    check_artist_id(artist_id)
    data_root = Path(data_root).resolve()
    root = (data_root / artist_id).resolve()
    # Defensa en profundidad: aunque el id ya está validado, la ruta final
    # debe ser una subcarpeta directa de data_root.
    if root.parent != data_root:
        raise WorkspaceError(f"la carpeta de {artist_id} queda fuera de la raíz de datos")
    return Workspace(artist_id, root)


def create_workspace(artist_id: str, data_root: Path = DEFAULT_DATA_ROOT) -> Workspace:
    """Crea las carpetas de una artista nueva, con permisos 0700."""
    workspace = workspace_for(artist_id, data_root)
    for folder in (workspace.root.parent, workspace.root, workspace.media_dir, workspace.traces_dir):
        folder.mkdir(mode=FOLDER_MODE, parents=True, exist_ok=True)
        # mkdir no cambia los permisos si la carpeta ya existía: se fijan siempre.
        folder.chmod(FOLDER_MODE)
    return workspace


def trends_path_for(region: str, shared_root: Path = DEFAULT_SHARED_ROOT) -> Path:
    """Archivo de tendencias de una región (puede no existir todavía)."""
    return Path(shared_root) / "trends" / f"trends_{check_region(region)}.json"


# --- Servidor y harness por artista -----------------------------------------


def server_for(workspace: Workspace, region: str, shared_root: Path = DEFAULT_SHARED_ROOT):
    """Servidor MCP de Genevieve que SOLO ve los archivos de esta artista."""
    return create_server(
        profile_path=workspace.profile_path,
        posts_path=workspace.posts_path,
        media_dir=workspace.media_dir,
        trends_path=trends_path_for(region, shared_root),
        writings_path=workspace.writings_path,
        proposals_path=workspace.proposals_path,
        memory_root=workspace.root,
    )


def runner_for(workspace: Workspace, region: str, model: ModelClient,
               shared_root: Path = DEFAULT_SHARED_ROOT,
               limits: HarnessLimits = HarnessLimits()) -> GenevieveHarness:
    """El ejecutor del agente para esta artista, con SU modelo (y su clave).

    Se crea uno por trabajo: el servidor se conecta en el mismo proceso,
    sin red ni token, y las trazas quedan en la carpeta de la artista.
    """
    return GenevieveHarness(server_for(workspace, region, shared_root), model, workspace.traces_dir, limits)
