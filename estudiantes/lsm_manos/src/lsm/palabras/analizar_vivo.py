"""Resume los JSON manuales de web/evaluar.html sin usar datos reservados.

Uso: PYTHONPATH=src .venv/bin/python -m lsm.palabras.analizar_vivo \
    datos/evaluaciones/evaluacion_*.json --salida resultados/humana_senas.json
El archivo de salida es opcional; sin él se imprime el resumen y no se escribe nada.
"""

import argparse
import hashlib
import json
import re
from collections import Counter
from collections import defaultdict
from pathlib import Path


def wilson(aciertos, n, z=1.959963984540054):
    if n == 0:
        return None
    p = aciertos / n
    d = 1 + z * z / n
    centro = (p + z * z / (2 * n)) / d
    radio = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return [max(0.0, centro - radio), min(1.0, centro + radio)]


def validar(registro, origen):
    """Recalcula aciertos desde glosas; no confía en top1/top3 del navegador."""
    alias = registro.get("alias")
    fase = registro.get("fase")
    esperada = registro.get("esperada")
    no_se = registro.get("noSe")
    predicha = registro.get("predicha")
    opciones = registro.get("opciones")
    if not isinstance(alias, str) or not alias or not isinstance(esperada, str) or not esperada:
        raise ValueError(f"{origen}: falta alias o glosa esperada")
    if alias.lower().startswith(("p4", "propio-p4")) or alias.lower() in ("uaemex-10", "uaemex-11"):
        raise ValueError(f"{origen}: persona reservada para la prueba final")
    if fase not in ("antes", "despues") or not isinstance(no_se, bool):
        raise ValueError(f"{origen}: fase o indicador «no sé» inválido")
    if not isinstance(opciones, list) or not all(isinstance(g, str) for g in opciones):
        raise ValueError(f"{origen}: opciones inválidas")
    if no_se and predicha is not None:
        raise ValueError(f"{origen}: «no sé» no puede tener primera predicción")
    if not no_se and (not isinstance(predicha, str) or not predicha):
        raise ValueError(f"{origen}: falta primera predicción")
    return {"alias": alias, "fase": fase, "top1": predicha == esperada,
            "top3": predicha == esperada or esperada in opciones, "no_se": no_se}


def analizar(archivos):
    por_grupo = defaultdict(list)
    referencias = defaultdict(Counter)
    procedencia, avisos, versiones, vistos = [], [], set(), set()
    for ruta in archivos:
        contenido = Path(ruta).read_bytes()
        huella = hashlib.sha256(contenido).hexdigest()
        if huella in vistos:
            raise ValueError(f"{ruta}: archivo duplicado por SHA-256; no contar dos veces")
        vistos.add(huella)
        datos = json.loads(contenido)
        if datos.get("tipo") != "evaluacion_en_vivo_manual" or datos.get("version") != 1:
            raise ValueError(f"{ruta}: no es una exportación de web/evaluar.html")
        for numero, registro in enumerate(datos.get("registros", []), 1):
            r = validar(registro, f"{ruta}, intento {numero}")
            por_grupo[(r["alias"], r["fase"])].append(r)
            referencias[(r["alias"], r["fase"])][registro["esperada"]] += 1
            modelo = registro.get("modelo", datos.get("modelo"))
            if modelo is not None:
                if not isinstance(modelo, dict) or not re.fullmatch(r"[0-9a-fA-F]{64}", str(modelo.get("sha256", ""))):
                    raise ValueError(f"{ruta}, intento {numero}: huella del modelo inválida")
                u = modelo.get("umbral_efectivo")
                if isinstance(u, bool) or not isinstance(u, (int, float)) or not 0 <= u <= 1:
                    raise ValueError(f"{ruta}, intento {numero}: umbral efectivo inválido")
                versiones.add((modelo["sha256"].lower(), u))
            else:
                avisos.append({"fuente": str(ruta), "intento": numero, "tipo": "modelo_no_identificado"})
            adaptada = registro.get("adaptacionPrevia")
            if adaptada is not None and not isinstance(adaptada, bool):
                raise ValueError(f"{ruta}, intento {numero}: adaptación previa inválida")
            if adaptada is None:
                avisos.append({"fuente": str(ruta), "intento": numero, "tipo": "adaptacion_no_declarada"})
            if r["fase"] == "antes" and adaptada is True:
                avisos.append({"fuente": str(ruta), "intento": numero, "tipo": "antes_con_adaptacion"})
            nota = str(registro.get("nota", "")).lower()
            if r["fase"] == "antes" and any(t in nota for t in ("adaptación previa", "adaptacion previa")):
                avisos.append({"fuente": str(ruta), "intento": numero, "tipo": "revisar_nota_adaptacion"})
        procedencia.append({"archivo": str(ruta), "sha256": huella, "registros": len(datos.get("registros", []))})
    if len(versiones) > 1:
        raise ValueError("versiones o umbrales de modelo distintos: analizar cada versión por separado")
    if not por_grupo:
        raise ValueError("no hay intentos en los archivos")
    personas = {}
    for (alias, fase), filas in sorted(por_grupo.items()):
        n = len(filas)
        aciertos = sum(r["top1"] for r in filas)
        respondidas = sum(not r["no_se"] for r in filas)
        personas.setdefault(alias, {})[fase] = {
            "intentos": n, "aciertos_top1": aciertos,
            "top1": aciertos / n, "ic95_wilson_descriptivo": wilson(aciertos, n),
            "top3": sum(r["top3"] for r in filas) / n,
            "no_se": sum(r["no_se"] for r in filas) / n,
            "cobertura": respondidas / n,
            "exactitud_respondidas": aciertos / respondidas if respondidas else None,
        }
    fases = {}
    for fase in ("antes", "despues"):
        grupos = [p[fase] for p in personas.values() if fase in p]
        if grupos:
            fases[fase] = {"personas": len(grupos), "intentos": sum(g["intentos"] for g in grupos),
                           "top1_media_por_persona": sum(g["top1"] for g in grupos) / len(grupos),
                           "top3_media_por_persona": sum(g["top3"] for g in grupos) / len(grupos),
                           "no_se_media_por_persona": sum(g["no_se"] for g in grupos) / len(grupos),
                           "cobertura_media_por_persona": sum(g["cobertura"] for g in grupos) / len(grupos),
                           "exactitud_respondidas_media_por_persona":
                           sum(g["exactitud_respondidas"] for g in grupos if g["exactitud_respondidas"] is not None) /
                           sum(g["exactitud_respondidas"] is not None for g in grupos)
                           if any(g["exactitud_respondidas"] is not None for g in grupos) else None}
    pareadas = sorted(a for a, p in personas.items() if "antes" in p and "despues" in p)
    cobertura_protocolo = {}
    for alias in personas:
        antes, despues = referencias[(alias, "antes")], referencias[(alias, "despues")]
        completa = len(antes) >= 30 and antes == despues
        cobertura_protocolo[alias] = {"glosas_antes": len(antes), "glosas_despues": len(despues),
                                      "mismas_glosas_y_repeticiones": bool(antes) and antes == despues,
                                      "cumple_minimos_de_cantidad": completa}
    return {"tipo": "resumen_evaluacion_en_vivo", "fuentes": [str(p) for p in archivos],
            "procedencia": procedencia,
            "versiones_declaradas": [{"sha256": h, "umbral_efectivo": u} for h, u in sorted(versiones)],
            "auditoria": {"advertencias": avisos, "por_persona": cobertura_protocolo,
                          "personas_con_minimos_completos": sum(p["cumple_minimos_de_cantidad"] for p in cobertura_protocolo.values()),
                          "nota": "No se excluyen registros. Los metadatos son declaraciones, no prueba de qué modelo corrió. Los mínimos no certifican independencia ni cierran B3."},
            "nota": "Top-1 incluye «no sé» como fallo; top-3 cuenta opciones. Wilson por intento es descriptivo: las señas de una persona pueden estar correlacionadas.",
            "por_persona": personas, "por_fase": fases, "personas_con_ambas_fases": pareadas}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("archivos", type=Path, nargs="+")
    ap.add_argument("--salida", type=Path)
    args = ap.parse_args()
    resultado = analizar(args.archivos)
    for alias, fases in resultado["por_persona"].items():
        for fase, r in fases.items():
            print(f"{alias}, {fase}: {r['aciertos_top1']}/{r['intentos']} top-1 "
                  f"({r['top1']:.1%}), top-3 {r['top3']:.1%}, «no sé» {r['no_se']:.1%}")
    if args.salida:
        args.salida.parent.mkdir(parents=True, exist_ok=True)
        args.salida.write_text(json.dumps(resultado, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"escrito {args.salida}")


if __name__ == "__main__":
    main()
