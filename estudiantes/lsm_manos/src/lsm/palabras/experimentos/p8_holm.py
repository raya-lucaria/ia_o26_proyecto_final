"""Corrige por Holm las comparaciones exploratorias de P8 contra su referencia inmediata."""

import argparse
import json
from pathlib import Path

from .p8_mejoras import REFERENCIAS


def holm(pruebas):
    """{nombre: p crudo} -> {nombre: p ajustado}, monótono en orden de p."""
    orden = sorted(pruebas, key=lambda nombre: pruebas[nombre])
    m = len(orden)
    ajustadas = {}
    maximo = 0.0
    for i, nombre in enumerate(orden):
        maximo = max(maximo, (m - i) * pruebas[nombre])
        ajustadas[nombre] = min(1.0, maximo)
    return ajustadas


def corregir(datos):
    pruebas = {}
    for nombre, variante in datos["variantes"].items():
        referencia = REFERENCIAS.get(nombre, "base")
        comparacion = variante.get("contra_" + referencia)
        if comparacion is not None:
            pruebas[nombre] = (referencia, comparacion["p_wilcoxon"])
    ajustadas = holm({nombre: p for nombre, (_, p) in pruebas.items()})
    return {"familia": "comparaciones de variantes P8 contra su referencia inmediata; análisis exploratorio",
            "metodo": "Holm, bilateral, alfa=0.05",
            "numero_pruebas": len(pruebas),
            "comparaciones": {nombre: {"referencia": referencia, "p_cruda": p,
                                       "p_holm": ajustadas[nombre], "significativa_holm_005": ajustadas[nombre] < 0.05}
                              for nombre, (referencia, p) in pruebas.items()}}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--entrada", type=Path, default=Path("resultados/p8_mejoras.json"))
    ap.add_argument("--salida", type=Path, default=Path("resultados/p8_holm.json"))
    args = ap.parse_args()
    salida = corregir(json.loads(args.entrada.read_text()))
    args.salida.write_text(json.dumps(salida, indent=2, ensure_ascii=False) + "\n")
    print(f"{salida['numero_pruebas']} comparaciones; escrito {args.salida}")


if __name__ == "__main__":
    main()
