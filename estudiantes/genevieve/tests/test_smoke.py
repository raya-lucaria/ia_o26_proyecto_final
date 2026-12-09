"""Smoke tests: comprueban que el paquete existe y está bien instalado.

No prueban lógica de Genevieve; solo que "la máquina enciende".
"""

# version() lee los metadatos que pip guardó al instalar el paquete.
from importlib.metadata import version

# Si esta línea falla, el paquete no está instalado en el entorno
# (y pytest ni siquiera llega a ejecutar las pruebas de abajo).
import genevieve


def test_paquete_se_importa():
    # __name__ es el nombre con el que Python registró el módulo importado.
    assert genevieve.__name__ == "genevieve"


def test_version_coincide_con_pyproject():
    # version() lee los metadatos de la instalación (que vienen de
    # pyproject.toml). Si no coinciden con __version__, una de las dos
    # quedó desactualizada.
    assert genevieve.__version__ == version("genevieve")
