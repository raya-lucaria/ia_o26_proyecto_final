"""Regenera las copias del backend que usa el frontend sin pasar por la API.

- frontend/src/data/archivos.ts: copia literal de cada archivo listado (las claves que no son
  rutas, como «orquestador/red.py · INSTRUCCIONES», se dejan como están).
- frontend/src/data/catalogo-lanzador.json: salida real de lanzamiento.catalogo() con la misma
  disponibilidad que ya tenía el fixture.

Uso, desde estudiantes/arena_ctf_llm/ y con las dependencias de requisitos-arena.txt:
    python scripts/regenerar_copias_frontend.py
"""
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from orquestador import lanzamiento  # noqa: E402

ARCHIVOS = RAIZ / "frontend/src/data/archivos.ts"
CATALOGO = RAIZ / "frontend/src/data/catalogo-lanzador.json"


def regenerar_archivos():
    lineas, cambiadas = ARCHIVOS.read_text(encoding="utf-8").split("\n"), []
    for i, linea in enumerate(lineas):
        if not linea.startswith('  "') or '": ' not in linea:
            continue
        ruta = json.loads(linea[2:linea.index('": ') + 1])
        archivo = RAIZ / ruta
        if not archivo.is_file():
            continue
        nueva = f"  {json.dumps(ruta, ensure_ascii=False)}: {json.dumps(archivo.read_text(encoding='utf-8'), ensure_ascii=False)},"
        if nueva != linea:
            lineas[i] = nueva
            cambiadas.append(ruta)
    ARCHIVOS.write_text("\n".join(lineas), encoding="utf-8")
    return cambiadas


def regenerar_catalogo():
    viejo = json.loads(CATALOGO.read_text(encoding="utf-8"))
    nuevo = lanzamiento.catalogo({f: viejo[f]["motivo"] for f in lanzamiento.FAMILIAS})
    CATALOGO.write_text(json.dumps(nuevo, ensure_ascii=False, indent=1), encoding="utf-8")
    return nuevo != viejo


if __name__ == "__main__":
    print("archivos.ts:", ", ".join(regenerar_archivos()) or "sin cambios")
    print("catalogo-lanzador.json:", "regenerado" if regenerar_catalogo() else "sin cambios")
