"""Comprueba las páginas y los cinco modelos de la demo pública."""

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import urlopen

from .descargar_modelos import HUELLAS
from .publicar_demo import RAIZ

BASE = "https://alexiscuevasheras.github.io/lsm-manos-demo/"


def revisar(base=BASE, paginas=None, huellas=HUELLAS, abrir=urlopen, estricto=True):
    """Devuelve el detalle de cada archivo; falla si alguna página o modelo difiere."""
    if paginas is None:
        paginas = ["index.html"] + [f"web/{p.name}" for p in sorted((RAIZ / "web").glob("*.html"))]
    base = base.rstrip("/") + "/"
    archivos = [(ruta, None) for ruta in paginas]
    archivos += [(f"modelos/{nombre}", huellas[nombre]) for nombre in huellas]
    resultados = []
    errores = []
    fallidos = []
    for ruta, esperado in archivos:
        url = base + ruta
        tamano, huella = None, None
        try:
            with abrir(url, timeout=60) as respuesta:
                h = hashlib.sha256()
                tamano = 0
                inicio = b""
                for bloque in iter(lambda: respuesta.read(1024 * 1024), b""):
                    if tamano == 0:
                        inicio = bloque[:100]
                    tamano += len(bloque)
                    h.update(bloque)
            huella = h.hexdigest()
            if esperado:
                tamano_esperado, prefijo = esperado
                if tamano != tamano_esperado or not huella.startswith(prefijo):
                    raise ValueError(f"tamaño/SHA-256 incorrectos: {tamano} bytes, {huella[:16]}")
            elif tamano == 0 or b"<!doctype html" not in inicio.lower():
                raise ValueError("la página no contiene HTML válido")
            resultados.append({"ruta": ruta, "bytes": tamano, "sha256": huella})
        except Exception as exc:
            errores.append(f"{ruta}: {exc}")
            fallidos.append({"ruta": ruta, "error": str(exc), "bytes": tamano,
                             "sha256": huella, "esperado": esperado})
    if errores and estricto:
        raise ValueError("La demo pública no pasó la revisión:\n" + "\n".join(errores))
    return {"fecha_utc": datetime.now(timezone.utc).isoformat(), "url": base,
            "correcto": not errores, "archivos": resultados, "errores": fallidos}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default=BASE, help="URL raíz de la demo")
    parser.add_argument("--salida", type=Path, help="guardar el resultado JSON")
    args = parser.parse_args()
    resultado = revisar(base=args.base, estricto=False)
    if args.salida:
        args.salida.parent.mkdir(parents=True, exist_ok=True)
        args.salida.write_text(json.dumps(resultado, indent=2) + "\n", encoding="utf-8")
    if not resultado["correcto"]:
        parser.exit(1, "La demo pública no pasó la revisión:\n" + "\n".join(
            f"{r['ruta']}: {r['error']}" for r in resultado["errores"]) + "\n")
    print(f"{len(resultado['archivos'])} archivos verificados en {resultado['url']}")


if __name__ == "__main__":
    main()
