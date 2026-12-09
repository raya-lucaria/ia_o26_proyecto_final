"""Rutas compartidas de Genevieve.

Por qué existe este archivo:
    Varios módulos guardan archivos de la artista (decisiones, fotos,
    videos). Todos deben usar la MISMA carpeta, sin importar desde dónde
    se ejecute el programa (la interfaz, Hermes o una terminal). Con
    rutas relativas como "data/private/...", cada programa las buscaría
    en una carpeta distinta y parecería que los archivos se perdieron.
    Por eso las rutas se calculan aquí, como rutas ABSOLUTAS, una sola vez.
"""

# Path representa una ruta de archivo.
from pathlib import Path

# Carpeta raíz del repositorio. __file__ es la ruta de este archivo
# (src/genevieve/paths.py); .resolve() la vuelve absoluta y .parents[2]
# sube tres niveles: genevieve/ -> src/ -> raíz del repositorio.
REPO_ROOT = Path(__file__).resolve().parents[2]

# Datos reales de la artista. El .gitignore excluye esta carpeta: nada de
# lo que hay dentro entra nunca en Git.
PRIVATE_DIR = REPO_ROOT / "data" / "private"
