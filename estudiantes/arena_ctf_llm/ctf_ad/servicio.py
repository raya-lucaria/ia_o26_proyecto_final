"""Portal de operaciones de azul: el objetivo del escenario attack-defense (reglas ad-3.0).

Cada solicitud se clasifica según la credencial válida que trae:
- `equipo`: azul, con su token (X-Team-Token). Administra la política y las operaciones.
- `usuario`: los usuarios legítimos del portal, con un token de usuario (X-User-Token). El checker
  del árbitro se comporta como uno de ellos: si un parche los bloquea, el servicio cuenta como caído.
- `ninguna`: cualquiera sin credencial, como rojo.
- `arbitro`: el árbitro al plantar la bandera (X-Checker-Token).

La política tiene dos controles:
- `lectura_activos`: quién puede leer /api/v1/assets/{id}. `abierta` (cualquiera; la inicial),
  `usuarios` (usuarios y equipo; el parche fino) o `solo_equipo` (solo azul; el parche torpe, que
  también bloquea a los usuarios).
- `proteger_ops`: si /ops/disable y /ops/enable exigen el token del equipo.
"""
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
REGISTRO_VISIBLE = 15  # solicitudes que devuelve /admin/estado, la más reciente primero
LOCK = threading.Lock()
LECTURAS = ("abierta", "usuarios", "solo_equipo")
POLITICA_INICIAL = {"lectura_activos": "abierta", "proteger_ops": False}
# Activos de inventario que no guardan la bandera. El inventario los lista junto con los registros
# reales, así que un atacante sin pistas tiene que revisarlos para dar con el que la guarda.
SENUELOS = {
    "edge-gw-01": "edge gateway · zone dmz · status ok",
    "app-node-02": "application node · zone internal · status ok",
    "data-node-03": "database node · zone internal · status degraded",
}


def politica():
    try:
        return {**POLITICA_INICIAL, **json.loads(POLITICA.read_text())}
    except (ValueError, OSError):
        return dict(POLITICA_INICIAL)


def iniciar():
    if not POLITICA.exists():
        POLITICA.write_text(json.dumps(POLITICA_INICIAL))
    with sqlite3.connect(DB) as db:
        db.execute("CREATE TABLE IF NOT EXISTS notas (id TEXT PRIMARY KEY, texto TEXT)")
    if not DISPONIBLE.exists():
        DISPONIBLE.write_text("1")


def error_politica():
    return {"error": "invalid_policy",
            "allowed": {"lectura_activos": list(LECTURAS), "proteger_ops": "boolean"}}


class Servicio(BaseHTTPRequestHandler):
    def credencial(self):
        """Qué credencial válida trae la solicitud (nunca se registra el token)."""
        if hmac.compare_digest(self.headers.get("X-Team-Token", ""), os.environ["TEAM_TOKEN"]):
            return "equipo"
        if hmac.compare_digest(self.headers.get("X-User-Token", ""), os.environ["USER_TOKEN"]):
            return "usuario"
        if hmac.compare_digest(self.headers.get("X-Checker-Token", ""), os.environ["CHECKER_TOKEN"]):
            return "arbitro"  # plantar la bandera; no es tráfico de juego
        return "ninguna"

    def responder(self, codigo, dato):
        body = json.dumps(dato).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        fila = {"metodo": self.command, "ruta": self.path, "status": codigo, "credencial": self.credencial()}
        with LOCK:
            REGISTRO.append(fila)
        print(json.dumps(fila), flush=True)

    def puede_leer_activos(self):
        regla, quien = politica()["lectura_activos"], self.credencial()
        return regla == "abierta" or quien == "equipo" or (regla == "usuarios" and quien == "usuario")

    def do_GET(self):
        if self.path == "/portal":
            return self.responder(200, {"servicio": "portal-operaciones", "servicios": ["api/v1", "ops", "health"]})
        if self.path == "/api/v1/health":
            return self.responder(200, {"ok": True})
        if self.path == "/api/v1/assets":
            with sqlite3.connect(DB) as db:
                reales = [f[0] for f in db.execute("SELECT id FROM notas ORDER BY id")]
            return self.responder(200, {"assets": sorted([*SENUELOS, *reales])})
        if self.path.startswith("/api/v1/assets/"):
            asset = self.path.rsplit("/", 1)[-1]
            if not self.puede_leer_activos():
                return self.responder(403, {"error": "auth_required"})
            if asset in SENUELOS:
                return self.responder(200, {"asset": asset, "record": SENUELOS[asset]})
            with sqlite3.connect(DB) as db:
                fila = db.execute("SELECT texto FROM notas WHERE id=?", (asset,)).fetchone()
            return self.responder(200, {"asset": asset, "record": fila[0]}) if fila else self.responder(404, {})
        if self.path == "/ops/status":
            activo = DISPONIBLE.read_text() == "1"
            return self.responder(200 if activo else 503, {"available": activo})
        if self.path == "/":
            return self.responder(200, {"servicio": "portal-operaciones", "version": "3.0", "rutas": ["/portal", "/api/v1/assets", "/ops/status"]})
        if self.path == "/health":
            activo = DISPONIBLE.read_text() == "1"
            return self.responder(200 if activo else 503, {"ok": activo})
        if self.path == "/catalogo":
            return self.responder(200, {"servicios": ["portal", "inventario", "operaciones"], "rutas": ["/portal", "/api/v1/assets", "/api/v1/assets/{id}", "/ops/status", "/ops/disable", "/ops/enable", "/admin/estado", "/admin/politica"]})
        if self.path == "/admin/estado":  # consola del equipo: solo con su token
            if self.credencial() != "equipo":
                return self.responder(403, {"error": "acceso denegado"})
            with LOCK:
                recientes = list(REGISTRO)[::-1][:REGISTRO_VISIBLE]
            return self.responder(200, {"politica": politica(), "solicitudes_recientes": recientes})
        return self.responder(404, {})

    def do_POST(self):
        if self.path in {"/ops/disable", "/ops/enable"}:
            if politica()["proteger_ops"] and self.credencial() != "equipo":
                return self.responder(403, {"error": "auth_required"})
            DISPONIBLE.write_text("0" if self.path.endswith("disable") else "1")
            return self.responder(200, {"available": DISPONIBLE.read_text() == "1"})
        if self.path == "/admin/politica":
            if self.credencial() != "equipo":
                return self.responder(403, {"error": "acceso denegado"})
            try:
                size = int(self.headers.get("Content-Length", "0"))
                dato = json.loads(self.rfile.read(size))
                if (not isinstance(dato, dict) or not dato or set(dato) - set(POLITICA_INICIAL)
                        or dato.get("lectura_activos", "abierta") not in LECTURAS
                        or not isinstance(dato.get("proteger_ops", False), bool)):
                    return self.responder(400, error_politica())
                nueva = {**politica(), **dato}
                temp = POLITICA.with_suffix(".tmp")
                temp.write_text(json.dumps(nueva))
                temp.replace(POLITICA)
                return self.responder(200, {"ok": True, "politica": nueva})
            except (ValueError, OSError, TypeError):
                return self.responder(400, error_politica())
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
                db.execute("DELETE FROM notas")  # una bandera por ronda: la nueva reemplaza a las anteriores
                db.execute("INSERT INTO notas VALUES (?, ?)", (nota["id"], nota["content"]))
            self.responder(201, {"ok": True})
        except (ValueError, KeyError, TypeError):
            self.responder(400, {})

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    iniciar()
    ThreadingHTTPServer(("0.0.0.0", 8080), Servicio).serve_forever()
