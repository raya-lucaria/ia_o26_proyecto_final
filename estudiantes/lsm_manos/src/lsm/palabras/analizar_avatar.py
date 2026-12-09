"""Resume respuestas de web/evaluar_avatar.html por persona y por tipo de clip.

Uso: PYTHONPATH=src .venv/bin/python -m lsm.palabras.analizar_avatar \
    datos/evaluaciones/avatar_*.json --salida resultados/humana_avatar.json
"""

import argparse
import json
from collections import defaultdict
from pathlib import Path


def analizar(archivos):
    grupos = defaultdict(list)
    for ruta in archivos:
        datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
        if datos.get("version") != 1 or datos.get("tipo") != "evaluacion_avatar_manual":
            raise ValueError(f"{ruta}: no es una evaluación manual del avatar")
        for i, r in enumerate(datos.get("respuestas", []), 1):
            origen = f"{ruta}, respuesta {i}"
            alias, tipo, esperada = r.get("alias"), r.get("tipo"), r.get("esperada")
            entendida, naturalidad = r.get("entendida"), r.get("naturalidad")
            if not isinstance(alias, str) or not alias or tipo not in ("glosa", "deletreo"):
                raise ValueError(f"{origen}: alias o tipo inválido")
            if not isinstance(esperada, str) or not esperada or entendida is not None and not isinstance(entendida, str):
                raise ValueError(f"{origen}: glosa esperada o entendida inválida")
            if type(naturalidad) is not int or not 1 <= naturalidad <= 5:
                raise ValueError(f"{origen}: naturalidad fuera de 1–5")
            grupos[(alias, tipo)].append((esperada == entendida, naturalidad))
    if not grupos:
        raise ValueError("no hay respuestas del avatar")
    personas = {}
    for (alias, tipo), filas in sorted(grupos.items()):
        personas.setdefault(alias, {})[tipo] = {"respuestas": len(filas),
            "comprension": sum(a for a, _ in filas) / len(filas),
            "naturalidad_media": sum(n for _, n in filas) / len(filas)}
    por_tipo = {}
    for tipo in ("glosa", "deletreo"):
        grupos_tipo = [p[tipo] for p in personas.values() if tipo in p]
        if grupos_tipo:
            por_tipo[tipo] = {"personas": len(grupos_tipo),
                "respuestas": sum(g["respuestas"] for g in grupos_tipo),
                "comprension_media_por_persona": sum(g["comprension"] for g in grupos_tipo) / len(grupos_tipo),
                "naturalidad_media_por_persona": sum(g["naturalidad_media"] for g in grupos_tipo) / len(grupos_tipo)}
    return {"tipo": "resumen_evaluacion_avatar", "fuentes": [str(p) for p in archivos],
            "nota": "Cada persona pesa igual en la media por tipo; no se guardó video ni nombre real.",
            "por_persona": personas, "por_tipo": por_tipo}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("archivos", type=Path, nargs="+")
    ap.add_argument("--salida", type=Path)
    args = ap.parse_args()
    resultado = analizar(args.archivos)
    for tipo, r in resultado["por_tipo"].items():
        print(f"{tipo}: {r['personas']} personas, {r['respuestas']} respuestas, "
              f"comprensión media {r['comprension_media_por_persona']:.1%}, "
              f"naturalidad {r['naturalidad_media_por_persona']:.1f}/5")
    if args.salida:
        args.salida.parent.mkdir(parents=True, exist_ok=True)
        args.salida.write_text(json.dumps(resultado, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"escrito {args.salida}")


if __name__ == "__main__":
    main()
