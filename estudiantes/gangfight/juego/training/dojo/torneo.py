"""Torneo de evaluación: enfrenta redes y bots en la física real del juego, sin aprender nada.

Cada competidor se escribe como:
  bot:brawler:3                  un bot del juego (brawler:1-3, genetic:Duelo, chase, edge, minizero-v3-policy...)
  vieja:V4/NN_V4_10M             una red densa que ya tenía el equipo (Resources/Policies)
  red:results/.../jaguar.bin     una red de este entrenamiento

Ejemplo:
  python torneo.py salida --a red:mejor.bin --b bot:brawler:3 vieja:V4/NN_V4_10M --rondas 200 --escenarios todos
"""

import argparse
import json
from math import sqrt
from pathlib import Path
import socket

import numpy as np

from red import SALIDAS, empacar, matrices_onnx
from simulador import ESCENARIOS, JUGADOR, RAIZ, Simulador


def competidor(texto, carpeta):
    tipo, nombre = texto.split(":", 1)
    if tipo == "bot":
        return dict(id=nombre, tipo="bot", archivo=nombre)
    if tipo == "vieja":
        ruta = carpeta / (nombre.split("/")[1] + ".bin")
        ruta.write_bytes(empacar(matrices_onnx(RAIZ / f"Assets/GangFight/Resources/Policies/{nombre}.onnx")))
        return dict(id=nombre.split("/")[1], tipo="vieja", archivo=str(ruta))
    ruta = Path(nombre).resolve()
    return dict(id=ruta.stem, tipo="red", archivo=str(ruta))


def wilson(gana, n):
    """Intervalo del 95 % para una tasa de victorias."""
    if not n:
        return 0, 1
    z, p = 1.96, gana / n
    centro = (p + z * z / (2 * n)) / (1 + z * z / n)
    radio = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0, centro - radio), min(1, centro + radio)


def jugar(args, duelos, carpeta):
    """Juega todos los cruces repartidos entre los procesos y devuelve los conteos sumados."""
    servidor = socket.create_server(("127.0.0.1", 0))
    sims = [Simulador(servidor, i, args, carpeta) for i in range(args.procesos)]
    vacia = empacar([(np.zeros((SALIDAS, 1), np.float32), np.zeros(SALIDAS, np.float32))])
    total, pendientes = {}, sum(d["rondas"] for d in duelos)
    for i, sim in enumerate(sims):
        parte = [dict(d, rondas=d["rondas"] // args.procesos + (i < d["rondas"] % args.procesos)) for d in duelos]
        sim.plan = dict(pasos=100, muerte=75, liga=[], torneo=parte)
        sim.faltan = sum(d["rondas"] for d in parte)
        sim.enviar(sim.plan, vacia)
    vivos = list(sims)
    while vivos:
        for sim in list(vivos):
            informe = sim.recibir()["informe"]
            for clave, valor in informe.items():
                total[clave] = total.get(clave, 0) + valor
                if clave.endswith("|rondas"):
                    sim.faltan -= valor
            terminado = sim.faltan <= 0
            sim.enviar(dict(sim.plan, parar=terminado), vacia)
            if terminado:
                vivos.remove(sim)
    for sim in sims:
        sim.cerrar()
    return total


def resumir(total, por_escenario=False):
    filas = {}
    for clave, valor in total.items():
        a, b, escenario, dato = clave.split("|")
        fila = filas.setdefault((a, b, escenario if por_escenario else "todos"), {})
        fila[dato] = fila.get(dato, 0) + valor
    for fila in filas.values():
        n = fila["rondas"]
        fila["tasa"] = fila.get("gana", 0) / n
        fila["intervalo"] = wilson(fila.get("gana", 0), n)
    return filas


def main():
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("salida", type=Path)
    cli.add_argument("--a", nargs="+", required=True)
    cli.add_argument("--b", nargs="+", help="sin esto se juega todos contra todos entre los de --a")
    cli.add_argument("--rondas", type=int, default=100, help="por cruce")
    cli.add_argument("--escenarios", default="plataforma")
    cli.add_argument("--calor", type=float, default=1)
    cli.add_argument("--retraso-a", type=int, default=0, help="decisiones que tardan en cumplirse las órdenes de A (6 = 240 ms)")
    cli.add_argument("--procesos", type=int, default=4)
    cli.add_argument("--arenas", type=int, default=36)
    cli.add_argument("--semilla", type=int, default=9001)
    cli.add_argument("--jugador", type=Path, default=JUGADOR)
    args = cli.parse_args()
    args.salida = args.salida.resolve()     # Unity arranca en otra carpeta
    args.luchadores, args.limite = "2", 120
    if args.escenarios == "todos":
        args.escenarios = ESCENARIOS
    args.salida.mkdir(parents=True, exist_ok=True)
    primeros = [competidor(t, args.salida) for t in args.a]
    if args.b:
        cruces = [(a, b) for a in primeros for b in (competidor(t, args.salida) for t in args.b)]
    else:
        cruces = [(a, b) for i, a in enumerate(primeros) for b in primeros[i + 1:]]
    duelos = [dict(a=a, b=b, rondas=args.rondas, calor=args.calor, retraso=args.retraso_a) for a, b in cruces]
    total = jugar(args, duelos, args.salida)
    filas = resumir(total)
    print(f"{'primero':>16} {'segundo':>18} {'gana':>6} {'95 %':>13} {'pierde':>6} {'seg':>5} {'golpes':>6} {'ko':>5} {'combos':>6} {'vuelos':>6} {'malab':>5} {'lanza':>5} {'remata':>6} {'dist':>5} {'quieto':>6} {'limpias':>7} {'solas':>6}")
    for (a, b, _), f in filas.items():
        n = f["rondas"]
        bajo, alto = f["intervalo"]
        print(f"{a:>16} {b:>18} {f['tasa']:6.1%} {bajo:6.1%}–{alto:5.1%} {f.get('pierde', 0) / n:6.1%} {f['segundos'] / n:5.1f} "
              f"{f.get('golpes', 0) / n:6.1f} {f.get('ko', 0) / n:5.2f} {f.get('combos3', 0) / n:6.2f} "
              f"{f.get('vuelos', 0) / n:6.2f} {f.get('malabares', 0) / n:5.2f} "
              f"{f.get('lanzamientos', 0) / n:5.2f} {f.get('remates', 0) / n:6.2f} "
              f"{f.get('distancia', 0) / max(1, f.get('decisiones', 0)):5.1f} {f.get('quieto', 0) / max(1, f.get('decisiones', 0)):6.0%} "
              f"{f.get('limpias', 0) / max(1, f.get('gana', 0)):7.0%} {f.get('solas', 0) / n:6.1%}")
    if "," in args.escenarios:
        print("\nPor escenario (victorias del primero):")
        for (a, b, escenario), f in sorted(resumir(total, True).items()):
            print(f"{a:>16} {b:>18} {escenario:>12} {f['tasa']:6.1%} de {int(f['rondas'])}")
    (args.salida / "torneo.json").write_text(json.dumps(total, indent=1))


if __name__ == "__main__":
    main()
