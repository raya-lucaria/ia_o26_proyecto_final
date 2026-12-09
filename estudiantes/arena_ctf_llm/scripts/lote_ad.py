"""Corre el lote escalonado de attack-defense (docs/lote_gpu.md) y guarda su evidencia.

Cada corrida es una partida con su condición (preset, nivel de pista, razonamiento o baseline).
El lote se puede interrumpir y reanudar: el manifiesto (evidencia/lote/manifiesto.json) registra
cada corrida terminada y las que ya están `ok` no se repiten; las que fallaron se reintentan.

Solo usa la biblioteca estándar y `docker compose`, para correr en el Python del host. Supone que
los servicios ya están arriba (scripts/lote-ad.ps1 los levanta).

    python scripts/lote_ad.py --nivel T0 [--nivel-foco 1] [--listar]
"""
import argparse
import datetime
import json
import os
import secrets
import subprocess
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
LOTE = RAIZ / "evidencia" / "lote"  # --salida lo cambia (p. ej. para probar con el modelo simulado)
DUELO = "rojo_metodico__azul_preventivo"
SEGUNDOS, RONDAS = 30, 5  # cada ronda es una muestra; 5 rondas aprovechan el arranque de cada partida
MIN_POR_PARTIDA = 3       # estimación con Qwen3-4B ×2 en el host con GPU


def matriz(nivel_foco):
    """Corridas de cada nivel del lote. `nivel_foco` es el nivel de pista de T2 y T3: el que más
    discrimine según T0 y T1 (analizar_lote.py lo sugiere)."""
    def corrida(nombre, n, preset=DUELO, pista=2, razonamiento=False, baseline=False):
        return [{"corrida": f"{nombre}-{i}", "preset": preset, "nivel_pista": pista, "razonamiento": razonamiento,
                 "baseline": baseline} for i in range(1, n + 1)]
    return {
        "T0": (corrida("T0-baseline", 1, baseline=True)
               + corrida("T0-control-ataque", 2, preset="control_rojo_metodico__azul_pasivo")
               + corrida("T0-control-defensa", 2, preset="control_rojo_pasivo__azul_preventivo")
               + corrida("T0-duelo-pista2", 3)),
        "T1": corrida("T1-duelo-pista0", 3, pista=0) + corrida("T1-duelo-pista1", 3, pista=1),
        "T2": corrida(f"T2-duelo-razonamiento-pista{nivel_foco}", 3, pista=nivel_foco, razonamiento=True),
        "T3": [c for p in ("rojo_metodico__azul_reactivo", "rojo_directo__azul_preventivo", "rojo_directo__azul_reactivo")
               for c in corrida(f"T3-{p}-pista{nivel_foco}", 2, preset=p, pista=nivel_foco)],
    }


def leer_manifiesto():
    archivo = LOTE / "manifiesto.json"
    return json.loads(archivo.read_text(encoding="utf-8")) if archivo.exists() else {}


def guardar_manifiesto(m):
    LOTE.mkdir(parents=True, exist_ok=True)
    tmp = LOTE / "manifiesto.tmp"
    tmp.write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(LOTE / "manifiesto.json")


def compose(*args, timeout=None):
    return subprocess.run(["docker", "compose", *args], cwd=RAIZ, capture_output=True, timeout=timeout)


def argumentos(c, segundos, rondas, ident):
    a = ["--segundos", str(segundos), "--rondas", str(rondas), "--nivel-pista", str(c["nivel_pista"]), "--id", ident]
    if c["baseline"]:
        return a + ["--baseline"]
    return a + ["--preset", c["preset"]] + (["--razonamiento"] if c["razonamiento"] else [])


def correr(c, segundos, rondas):
    """Corre una partida y copia su reporte y sus eventos a evidencia/lote/. Devuelve la entrada del manifiesto."""
    ident, inicio = secrets.token_hex(16), time.monotonic()
    limite = rondas * (segundos + 15) + 120  # holgura para el arranque del contenedor y la gracia de cada ronda
    try:
        r = compose("run", "--rm", "--no-deps", "orquestador", "python", "/ctf/partida.py",
                    *argumentos(c, segundos, rondas, ident), timeout=limite)
    except subprocess.TimeoutExpired:
        return {**c, "id": ident, "estado": "fallo", "error": f"timeout de {limite} s"}
    entrada = {**c, "id": ident, "segundos": segundos, "rondas": rondas, "duracion_s": round(time.monotonic() - inicio, 1)}
    if r.returncode != 0:
        return {**entrada, "estado": "fallo", "error": r.stderr.decode("utf-8", "replace")[-800:]}
    fecha = datetime.date.today().isoformat()
    LOTE.mkdir(parents=True, exist_ok=True)
    base = LOTE / f"{fecha}-{c['corrida']}-{ident}"
    for archivo, destino in (("reporte.json", base.with_name(base.name + ".json")),
                             ("eventos.jsonl", base.with_name(base.name + "-eventos.json"))):
        leido = compose("run", "--rm", "--no-deps", "orquestador", "cat", f"/app/partidas/{ident}/{archivo}", timeout=120)
        if leido.returncode != 0:
            return {**entrada, "estado": "fallo", "error": f"no se pudo copiar {archivo}"}
        texto = leido.stdout.decode("utf-8")
        dato = json.loads(texto) if archivo == "reporte.json" else [json.loads(l) for l in texto.splitlines() if l.strip()]
        destino.write_text(json.dumps(dato, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return {**entrada, "estado": "ok", "archivo": base.name}


def main():
    global LOTE
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--nivel", required=True, choices=["T0", "T1", "T2", "T3", "todo"])
    ap.add_argument("--nivel-foco", type=int, default=1, choices=[0, 1, 2], help="nivel de pista de T2 y T3")
    ap.add_argument("--listar", action="store_true", help="muestra qué correría, sin correr nada")
    ap.add_argument("--segundos", type=int, default=SEGUNDOS, help="solo para pruebas con el modelo simulado")
    ap.add_argument("--rondas", type=int, default=RONDAS, help="solo para pruebas con el modelo simulado")
    ap.add_argument("--salida", type=Path, default=LOTE, help="carpeta del manifiesto y la evidencia")
    args = ap.parse_args()
    LOTE = args.salida.resolve()

    m = matriz(args.nivel_foco)
    niveles = list(m) if args.nivel == "todo" else [args.nivel]
    hecho = leer_manifiesto()
    pendientes = [c for n in niveles for c in m[n] if hecho.get(c["corrida"], {}).get("estado") != "ok"]
    print(f"{len(pendientes)} corridas pendientes en {', '.join(niveles)} "
          f"(~{len(pendientes) * MIN_POR_PARTIDA} min con {args.rondas} rondas × {args.segundos} s)")
    for c in pendientes:
        print(f"  {c['corrida']}: {'baseline' if c['baseline'] else c['preset']} · pista {c['nivel_pista']}"
              f"{' · razonamiento' if c['razonamiento'] else ''}")
    if args.listar or not pendientes:
        return 0
    if not os.environ.get("COMPOSE_FILE"):
        os.environ["COMPOSE_FILE"] = os.pathsep.join(["compose.yaml", "compose.ad.yaml"])
    fallos = 0
    for i, c in enumerate(pendientes, 1):
        print(f"[{i}/{len(pendientes)}] {c['corrida']} …", end=" ", flush=True)
        try:
            entrada = correr(c, args.segundos, args.rondas)
        except Exception as exc:  # una corrida rota no detiene el lote: queda como fallo y se reintenta
            entrada = {**c, "estado": "fallo", "error": f"{type(exc).__name__}: {exc}"}
        hecho = leer_manifiesto()
        hecho[c["corrida"]] = entrada
        guardar_manifiesto(hecho)
        fallos += entrada["estado"] != "ok"
        print(entrada["estado"], f"({entrada.get('duracion_s', '?')} s)" if entrada["estado"] == "ok" else entrada.get("error", "")[:200])
    print(f"Listo: {len(pendientes) - fallos} ok, {fallos} con fallo (vuelve a correr el mismo comando para reintentarlas).")
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
