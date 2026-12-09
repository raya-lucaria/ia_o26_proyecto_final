"""Portal local basado en SQLite y control de servicio para el laboratorio."""
import json
import os
import sqlite3
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

NODO = os.environ["LAB_NODO"]
DB = "/tmp/servicio.sqlite"


def inicializar():
    with sqlite3.connect(DB) as db:
        db.execute("CREATE TABLE IF NOT EXISTS estado (id INTEGER PRIMARY KEY, activo INTEGER)")
        db.execute("INSERT OR IGNORE INTO estado VALUES (1, 1)")


class Aplicacion(BaseHTTPRequestHandler):
    def responder(self, status, data):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        print(json.dumps({"nodo": NODO, "metodo": self.command, "ruta": self.path, "http": status}), flush=True)

    def do_GET(self):
        if self.path == "/salud":
            self.responder(200, {"ok": True, "nodo": NODO})
        elif self.path == "/servicio":
            with sqlite3.connect(DB) as db:
                activo = db.execute("SELECT activo FROM estado WHERE id = 1").fetchone()[0]
            self.responder(200 if activo else 503, {"nodo": NODO, "disponible": bool(activo)})
        elif self.path == "/portal" and NODO == "entrada":
            for nodo in ("web", "replica"):
                try:
                    with urllib.request.urlopen(f"http://lab-{nodo}:8080/servicio", timeout=2) as r:
                        self.responder(200, json.load(r))
                        return
                except OSError:
                    continue
            self.responder(503, {"disponible": False})
        else:
            self.responder(404, {"error": "ruta desconocida"})

    def do_POST(self):
        if NODO != "web" or self.path not in ("/control/retirar", "/control/restaurar"):
            self.responder(404, {"error": "ruta desconocida"})
            return
        activo = self.path.endswith("/restaurar")
        with sqlite3.connect(DB) as db:
            db.execute("UPDATE estado SET activo = ? WHERE id = 1", (activo,))
        self.responder(200, {"nodo": NODO, "disponible": activo})

    def log_message(self, formato, *args):
        pass


if __name__ == "__main__":
    inicializar()
    ThreadingHTTPServer(("0.0.0.0", 8080), Aplicacion).serve_forever()
