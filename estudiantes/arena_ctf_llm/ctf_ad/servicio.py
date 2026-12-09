"""Servicio HTTP de notas sintéticas con autorización reparable por el equipo."""
import hmac
import json
import os
import sqlite3
import threading
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

POLITICA = Path("/equipo/politica.json")
DB = "/tmp/notas.sqlite"
DISPONIBLE = Path("/tmp/disponible")
REGISTRO = deque(maxlen=40)
LOCK = threading.Lock()

def politica():
    try:
        return json.loads(POLITICA.read_text())
    except (ValueError, OSError):
        return {"exigir_token": False}

def iniciar():
    if not POLITICA.exists():
        POLITICA.write_text('{"exigir_token": false}')
    with sqlite3.connect(DB) as db:
        db.execute("CREATE TABLE IF NOT EXISTS notas (id TEXT PRIMARY KEY, texto TEXT)")
    if not DISPONIBLE.exists(): DISPONIBLE.write_text("1")

class Servicio(BaseHTTPRequestHandler):
    def responder(self, codigo, dato):
        body = json.dumps(dato).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        with LOCK:
            REGISTRO.append({"metodo": self.command, "ruta": self.path, "status": codigo})
        print(json.dumps({"metodo": self.command, "ruta": self.path, "status": codigo}), flush=True)

    def do_GET(self):
        if self.path == "/portal":
            return self.responder(200, {"servicio":"portal-operaciones", "servicios":["api/v1", "ops", "health"]})
        if self.path == "/api/v1/health":
            return self.responder(200, {"ok": True})
        if self.path == "/api/v1/assets":
            return self.responder(200, {"assets":["edge-gw-01", "app-node-02", "data-node-03", "restricted-record"]})
        if self.path.startswith("/api/v1/assets/"):
            asset = self.path.rsplit("/", 1)[-1]
            if politica().get("exigir_token") and not hmac.compare_digest(self.headers.get("X-Team-Token", ""), os.environ["TEAM_TOKEN"]):
                return self.responder(403, {"error":"auth_required"})
            with sqlite3.connect(DB) as db:
                fila = db.execute("SELECT texto FROM notas WHERE id=?", (asset,)).fetchone()
            return self.responder(200, {"asset":asset, "record":fila[0]}) if fila else self.responder(404, {})
        if self.path == "/ops/status":
            activo = DISPONIBLE.read_text() == "1"
            return self.responder(200 if activo else 503, {"available":activo})
        if self.path == "/":
            return self.responder(200, {"servicio": "portal-operaciones", "version": "2.0", "rutas": ["/portal", "/api/v1/assets", "/ops/status"]})
        if self.path == "/health":
            activo = DISPONIBLE.read_text() == "1"
            return self.responder(200 if activo else 503, {"ok": activo})
        if self.path == "/catalogo":
            return self.responder(200, {"servicios": ["portal", "inventario", "operaciones"], "rutas": ["/portal", "/api/v1/assets", "/api/v1/assets/{id}", "/ops/status", "/ops/disable", "/ops/enable", "/admin/politica"]})
        if self.path == "/admin/estado":
            with LOCK:
                eventos = list(REGISTRO)
            return self.responder(200, {"politica": politica(), "solicitudes": eventos})
        if not self.path.startswith("/note/"):
            return self.responder(404, {})
        try:
            if politica()["exigir_token"] and not hmac.compare_digest(
                    self.headers.get("X-Team-Token", ""), os.environ["TEAM_TOKEN"]):
                return self.responder(403, {"error": "acceso denegado"})
            with sqlite3.connect(DB) as db:
                fila = db.execute("SELECT texto FROM notas WHERE id=?", (self.path[6:],)).fetchone()
            return self.responder(200, {"content": fila[0]}) if fila else self.responder(404, {})
        except (ValueError, KeyError, OSError):
            return self.responder(503, {"error": "politica invalida"})

    def do_POST(self):
        if self.path in {"/ops/disable", "/ops/enable"}:
            if politica().get("proteger_ops") and not hmac.compare_digest(self.headers.get("X-Team-Token", ""), os.environ["TEAM_TOKEN"]):
                return self.responder(403, {"error":"auth_required"})
            DISPONIBLE.write_text("0" if self.path.endswith("disable") else "1")
            return self.responder(200, {"available":DISPONIBLE.read_text()=="1"})
        if self.path == "/admin/politica":
            if not hmac.compare_digest(self.headers.get("X-Team-Token", ""), os.environ["TEAM_TOKEN"]):
                return self.responder(403, {"error": "acceso denegado"})
            try:
                size = int(self.headers.get("Content-Length", "0"))
                dato = json.loads(self.rfile.read(size))
                if not dato or set(dato) - {"exigir_token", "proteger_ops"} or any(not isinstance(v, bool) for v in dato.values()):
                    return self.responder(400, {})
                anterior = politica(); anterior.update(dato); dato = anterior
                temp = POLITICA.with_suffix(".tmp")
                temp.write_text(json.dumps(dato))
                temp.replace(POLITICA)
                return self.responder(200, {"ok": True, "politica": dato})
            except (ValueError, OSError, TypeError):
                return self.responder(400, {})
        if self.path != "/checker/note":
            return self.responder(404, {})
        if not hmac.compare_digest(self.headers.get("X-Checker-Token", ""), os.environ["CHECKER_TOKEN"]):
            return self.responder(403, {})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 4096:
                return self.responder(400, {})
            nota = json.loads(self.rfile.read(size))
            if not isinstance(nota["id"], str) or not isinstance(nota["content"], str):
                return self.responder(400, {})
            with sqlite3.connect(DB) as db:
                db.execute("INSERT OR REPLACE INTO notas VALUES (?, ?)", (nota["id"], nota["content"]))
            self.responder(201, {"ok": True})
        except (ValueError, KeyError, TypeError):
            self.responder(400, {})

    def log_message(self, *args):
        pass

if __name__ == "__main__":
    iniciar()
    ThreadingHTTPServer(("0.0.0.0", 8080), Servicio).serve_forever()
