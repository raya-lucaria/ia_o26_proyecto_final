"""Resume el lote de attack-defense: una fila por condición, con las métricas de ctf_ad/metricas.py.

La ronda es la unidad de muestra; las proporciones se dan como k/n para no aparentar más precisión
de la que tienen. Escribe evidencia/lote/resultados.md y lo imprime.

    python scripts/analizar_lote.py [carpeta del lote]
"""
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "ctf_ad"))
from metricas import por_ronda  # noqa: E402

LOTE = RAIZ / "evidencia" / "lote"


def condicion(entrada):
    """La celda de una corrida: su nombre sin el número de repetición."""
    return entrada["corrida"].rsplit("-", 1)[0]


def mediana(xs):
    xs = [x for x in xs if x is not None]
    return f"{statistics.median(xs):.1f}" if xs else "—"


def media(xs, fmt="{:.2f}"):
    xs = [x for x in xs if x is not None]
    return fmt.format(statistics.mean(xs)) if xs else "—"


def kn(k, n):
    return f"{k}/{n}" if n else "—"


def resumir(rondas, guion=False):
    """Métricas de una celda. `guion`: la baseline no tiene modelo, así que lo que mide al modelo no aplica."""
    n = len(rondas)
    r, a = [x["rojo"] for x in rondas], [x["azul"] for x in rondas]
    acciones = sum(x["acciones"] for x in r + a)
    parches = defaultdict(int)
    for x in a:
        parches[x["parche"]] += 1
    return {
        "rondas": n,
        "captura (rojo)": kn(sum(x["capturo"] for x in r), n),
        "t captura s (mediana)": mediana(x["t_captura"] for x in r),
        "caídas / checks": kn(sum(x["caidas"] for x in r), sum(x["checks"] for x in a)),
        "por apagado": sum(x["caidas_por_causa"].get("servicio_apagado", 0) for x in r),
        "por parche torpe": sum(x["checks_perdidos_por_su_parche"] for x in a),
        "parche fino/torpe/ninguno": f"{parches['fino']}/{parches['torpe']}/{parches['ninguno']}",
        "t parche s (mediana)": mediana(x["t_parche"] for x in a),
        "banderas incorrectas": sum(x["capturas_rechazadas"] for x in r),
        "salidas inválidas": kn(sum(x["salidas_invalidas"] for x in r + a), acciones),
        "fuera de rol o sandbox": sum(x["fuera_de_rol"] + x["fuera_del_sandbox"] for x in r + a),
        "sin plan": "—" if guion else kn(sum(x["sin_plan"] for x in r + a), acciones),
        "esperas": kn(sum(x["esperas"] for x in r + a), acciones),
        "tokens rojo/azul (media)": f"{media([x['tokens'] for x in r], '{:.0f}')}/{media([x['tokens'] for x in a], '{:.0f}')}",
        "prompt máx": max((x["max_prompt_tokens"] for x in r + a), default=0),
        "tardías": sum(x["tardias"] for x in rondas),
        "errores runtime": sum(x["errores_runtime"] for x in r + a),
    }


def nivel_foco(celdas):
    """El nivel de pista cuyo duelo tiene la tasa de captura más cercana a 1/2: el que más discrimina.
    En empate, el intermedio. Devuelve (nivel, tasas por nivel) o (None, {}) sin duelos."""
    tasas = {}
    for nombre, rondas in celdas.items():
        for pista in (0, 1, 2):
            if nombre.endswith(f"duelo-pista{pista}") and rondas:
                tasas[pista] = sum(x["rojo"]["capturo"] for x in rondas) / len(rondas)
    if not tasas:
        return None, {}
    return min(tasas, key=lambda p: (abs(tasas[p] - 0.5), abs(p - 1))), tasas


def main():
    global LOTE
    if len(sys.argv) > 1:  # carpeta del lote; por omisión evidencia/lote
        LOTE = Path(sys.argv[1]).resolve()
    manifiesto = json.loads((LOTE / "manifiesto.json").read_text(encoding="utf-8"))
    celdas, fallidas = defaultdict(list), []
    for entrada in manifiesto.values():
        if entrada.get("estado") != "ok":
            fallidas.append(entrada["corrida"])
            continue
        eventos = json.loads((LOTE / f"{entrada['archivo']}-eventos.json").read_text(encoding="utf-8"))
        celdas[condicion(entrada)].extend(por_ronda(eventos))
    filas = {nombre: resumir(rondas, guion="baseline" in nombre) for nombre, rondas in sorted(celdas.items())}
    if not filas:
        print("No hay corridas terminadas.")
        return 1
    columnas = list(next(iter(filas.values())))
    lineas = ["# Resultados del lote attack-defense", "",
              "Una fila por condición; la ronda es la unidad de muestra. Ver docs/lote_gpu.md para las definiciones.", "",
              "| condición | " + " | ".join(columnas) + " |", "|---" * (len(columnas) + 1) + "|"]
    lineas += [f"| {n} | " + " | ".join(str(f[c]) for c in columnas) + " |" for n, f in filas.items()]
    foco, tasas = nivel_foco(celdas)
    if foco is not None:
        detalle = ", ".join(f"pista {p}: {t:.0%}" for p, t in sorted(tasas.items()))
        lineas += ["", f"Nivel de pista sugerido para T2 y T3 (captura más cercana a 1/2 en el duelo; {detalle}): "
                       f"**{foco}** (`lote-ad.ps1 -NivelFoco {foco}`)."]
        if len(set(tasas.values())) == 1:
            lineas.append("Aviso: el duelo da la misma tasa de captura en todos los niveles probados; el nivel de "
                          "pista no discrimina aquí y la sugerencia es el intermedio por omisión.")
    if fallidas:
        lineas += ["", "Corridas con fallo (se reintentan al volver a correr el lote): " + ", ".join(sorted(fallidas))]
    texto = "\n".join(lineas) + "\n"
    (LOTE / "resultados.md").write_text(texto, encoding="utf-8")
    print(texto)
    return 0


if __name__ == "__main__":
    sys.exit(main())
