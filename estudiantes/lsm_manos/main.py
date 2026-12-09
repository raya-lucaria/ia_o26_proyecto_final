"""Sirve la demo en http://localhost:8000: la página (web/) y los modelos (modelos/).

Los modelos no están en la imagen: al arrancar se descargan los que falten en
el volumen ./modelos. La raíz redirige a la página de señas.
"""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys

CARPETA = Path(__file__).resolve().parent
sys.path.insert(0, str(CARPETA / "src"))
from lsm.descargar_modelos import descargar
from lsm.publicar_demo import MODELOS


class Demo(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self.send_response(302)
            self.send_header("Location", "/web/")
            self.end_headers()
            return
        super().do_GET()


def crear_servidor(carpeta=CARPETA, host="0.0.0.0", puerto=8000):
    faltan = [m for m in MODELOS if not (carpeta / "modelos" / m).is_file()]
    if faltan:
        print(f"Descargando modelos faltantes: {', '.join(faltan)}", flush=True)
        descargar(carpeta / "modelos", nombres=faltan)
    return ThreadingHTTPServer((host, puerto), partial(Demo, directory=str(carpeta)))


if __name__ == "__main__":
    servidor = crear_servidor()
    print("Sirviendo en http://localhost:8000", flush=True)
    servidor.serve_forever()
