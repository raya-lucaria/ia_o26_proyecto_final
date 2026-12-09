"""Arma y publica la demo estática en GitHub Pages, en un repo público aparte.

Los modelos no caben en el repo del curso (límite de 5 MB por archivo), así que el sitio
publicado copia la misma estructura que se sirve en local (web/ junto a modelos/): las
páginas siguen leyendo ../modelos/ y no hay que tocar rutas.

    .venv/bin/python -m lsm.publicar_demo                    # arma y publica
    .venv/bin/python -m lsm.publicar_demo --solo-armar sitio  # solo arma la carpeta

Cada publicación reemplaza la historia del repo de la demo (un solo commit, push forzado)
para que los modelos viejos no se acumulen en él.
"""

import argparse
import shutil
import subprocess
import tempfile
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
REPO = "alexiscuevasheras/lsm-manos-demo"
REPO_CURSO = "https://github.com/alexiscuevasheras/ia_o26_proyecto_final"
MODELOS = (
    "palabras.json",
    "pesos.json",
    "animaciones.json",
    "hand_landmarker.task",
    "pose_landmarker_full.task",
)
LIMITE_ARCHIVO = 50 * 1024 * 1024  # GitHub advierte desde 50 MB y rechaza desde 100 MB

INDEX = """<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="refresh" content="0; url=web/index.html">
  <title>Manos que hablan</title>
</head>
<body>
  <p><a href="web/index.html">Señas → texto</a> · <a href="web/voz.html">Voz → señas</a>
  · <a href="README.md">Créditos y licencias</a></p>
</body>
</html>
"""

LEEME_SITIO = f"""# Manos que hablan · demo

Traductor Lengua de Señas Mexicana ⇄ español que corre completo en el navegador. Proyecto final
de Introducción a la IA (ITAM). Código, experimentos y documentación: {REPO_CURSO}
(carpeta `estudiantes/lsm_manos`). Este repo solo hospeda la demo publicada; se regenera con
`python -m lsm.publicar_demo` y cada publicación reemplaza su historia.

- Señas → texto: `web/index.html` (pide la cámara; los cuadros no salen del navegador).
- Voz → señas: `web/voz.html` (el reconocimiento de voz de Chrome manda el audio a Google;
  escribir no).

## Créditos y licencias

- Código de la página: licencia MIT, ver `LICENSE`.
- `modelos/palabras.json` y `modelos/animaciones.json` los entrenamos y extrajimos nosotros a
  partir de estos datasets, con licencia CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/):
  - Espejel, J.; Domínguez, L. Y.; Cervantes, J.; Cervantes, J. (2023). *Mexican sign language
    dataset*. Mendeley Data, V1. doi:10.17632/6rj76z6y3n.1. Universidad Autónoma del Estado de
    México (UAEMex).
  - Martínez Sánchez, V. H. (2026). *ITESO-MX-100*. Mendeley Data, V1.
    doi:10.17632/g45jkzys4f.1. ITESO. Artículo: «Exploring a Novel Mexican Sign Language Lexicon
    Video Dataset», *Multimodal Technologies and Interaction* 7(8):83 (2023),
    doi:10.3390/mti7080083.
  - Navarrete López, J. A.; Sainos-Vizuett, M.; Lopez-Nava, I. H. (2026). *Mexican Sign Language
    Glosses (Dynamic Signs)*. Zenodo. doi:10.5281/zenodo.18330565. Centro de Investigación
    Científica y de Educación Superior de Ensenada (CICESE). Solo en `modelos/palabras.json`.
- `modelos/pesos.json` (red de letras) y las 21 formas de letras de `modelos/animaciones.json`
  salen de «Mexican Sign Language Alphabet (static signs only)», Ricardo Morfín, Zenodo,
  doi:10.5281/zenodo.10067508, CC BY 4.0.
- En todos los casos solo se usaron los puntos del cuerpo y las manos que extrae MediaPipe;
  aquí no hay videos ni imágenes de los datasets. Las glosas en español las tradujimos nosotros y pueden tener errores.
- `modelos/hand_landmarker.task` y `modelos/pose_landmarker_full.task`: modelos de MediaPipe de
  Google. La etiqueta del de manos en Hugging Face (litert-community/MediaPipe-HandLandmarker-Full)
  dice Apache 2.0; la licencia del de cuerpo está sin verificar. `@mediapipe/tasks-vision`
  (Apache 2.0) y three.js (MIT) se cargan desde jsDelivr.
"""


def armar_sitio(destino: Path, raiz: Path = RAIZ) -> list[Path]:
    """Copia web/, los modelos, el index raíz y el README con créditos a destino; devuelve los archivos."""
    faltan = [m for m in MODELOS if not (raiz / "modelos" / m).is_file()]
    if faltan:
        raise FileNotFoundError(f"Faltan modelos en {raiz / 'modelos'}: {', '.join(faltan)}")
    # Importación local: descargar_modelos usa MODELOS de este módulo.
    # Revisar antes de borrar el destino o realizar cualquier publicación.
    from .descargar_modelos import verificar
    for modelo in MODELOS:
        verificar(raiz / "modelos" / modelo, modelo)
    if destino.exists():
        shutil.rmtree(destino)
    shutil.copytree(raiz / "web", destino / "web", ignore=shutil.ignore_patterns("package.json"))
    (destino / "modelos").mkdir()
    for modelo in MODELOS:
        shutil.copy2(raiz / "modelos" / modelo, destino / "modelos" / modelo)
    shutil.copy2(raiz / "LICENSE", destino / "LICENSE")
    (destino / "index.html").write_text(INDEX, encoding="utf-8")
    (destino / "README.md").write_text(LEEME_SITIO, encoding="utf-8")
    (destino / ".nojekyll").touch()  # sin Jekyll, GitHub Pages sirve los archivos tal cual

    archivos = sorted(p for p in destino.rglob("*") if p.is_file())
    grandes = [p.name for p in archivos if p.stat().st_size > LIMITE_ARCHIVO]
    if grandes:
        raise ValueError(f"Archivos demasiado grandes para GitHub: {', '.join(grandes)}")
    return archivos


def _correr(*comando: str, cwd: Path | None = None) -> str:
    return subprocess.run(comando, cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def _asegurar_repo(repo: str) -> None:
    try:
        _correr("gh", "repo", "view", repo, "--json", "name")
    except subprocess.CalledProcessError:
        _correr("gh", "repo", "create", repo, "--public",
                "--description", "Demo web de Manos que hablan: traductor LSM ⇄ español")


def _mensaje() -> str:
    """Dice de qué commit del repo del curso sale la demo, para poder rastrearla."""
    commit = _correr("git", "rev-parse", "--short", "HEAD", cwd=RAIZ)
    cambios = " con cambios sin commit" if _correr("git", "status", "--porcelain", "web", cwd=RAIZ) else ""
    return f"Publica la demo desde {commit}{cambios} con los modelos del {date.today().isoformat()}"


def _subir(sitio: Path, repo: str) -> None:
    # Credenciales de gh por HTTPS: no depende de que haya una llave SSH configurada.
    git = ("git", "-c", "credential.helper=", "-c", "credential.helper=!gh auth git-credential")
    _correr("git", "init", "-q", "-b", "main", cwd=sitio)
    _correr("git", "add", "-A", cwd=sitio)
    _correr("git", "commit", "-q", "-m", _mensaje(), cwd=sitio)
    _correr(*git, "push", "-q", "--force", f"https://github.com/{repo}.git", "main", cwd=sitio)


def _activar_pages(repo: str) -> str:
    try:
        _correr("gh", "api", "-X", "POST", f"repos/{repo}/pages",
                "-f", "source[branch]=main", "-f", "source[path]=/")
    except subprocess.CalledProcessError:
        pass  # ya estaba activado
    return _correr("gh", "api", f"repos/{repo}/pages", "--jq", ".html_url")


def publicar(repo: str = REPO) -> str:
    """Arma el sitio en una carpeta temporal, lo sube a repo y devuelve la URL de Pages."""
    with tempfile.TemporaryDirectory() as temporal:
        sitio = Path(temporal) / "sitio"
        armar_sitio(sitio)
        _asegurar_repo(repo)
        _subir(sitio, repo)
    return _activar_pages(repo)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", default=REPO, help="repo de GitHub donde se publica")
    parser.add_argument("--solo-armar", type=Path, metavar="CARPETA", help="arma el sitio sin publicarlo")
    args = parser.parse_args()
    if args.solo_armar:
        archivos = armar_sitio(args.solo_armar)
        print(f"{len(archivos)} archivos en {args.solo_armar}")
    else:
        print(publicar(args.repo))


if __name__ == "__main__":
    main()
