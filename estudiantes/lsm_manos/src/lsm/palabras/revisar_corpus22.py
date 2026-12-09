"""Revisión del corpus22 antes de usarlo como validación (descriptiva: no decide nada).

Qué entra, cómo vienen los puntos y cuánto acierta el modelo publicado sin adaptar.

Uso (desde estudiantes/lsm_manos, con PYTHONPATH=src; importar_corpus22 ya corrido con --sesiones):
    node herramientas/adaptacion_propios.mjs modelos/palabras.json datos/corpus22_base.json \
        datos/crudos/corpus22/sesiones/*.json
    node herramientas/adaptacion_propios.mjs modelos/palabras.json datos/corpus22_base_estimado.json \
        datos/crudos/corpus22/sesiones_aspecto_estimado/*.json
    python -m lsm.palabras.revisar_corpus22 --base datos/corpus22_base.json \
        --base-estimado datos/corpus22_base_estimado.json
"""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from . import conjunto
from .experimentos.comun import huella
from .experimentos.validacion import CORPUS22
from .importar_corpus22 import ASPECTO, GLOSAS, estimar_aspecto
from .secuencias import centro_de_hombros, corregir_aspecto, escala_de_palmas

SALIDA = Path("resultados/corpus22_validacion.json")
MODELO = Path("modelos/palabras.json")
FUENTE = {
    "titulo": "22 señas del vocabulario conversacional cotidiano de la LSM",
    "institucion": "Universidad de Guadalajara",
    "doi": "10.5281/zenodo.23744039",
    "licencia": "CC BY 4.0",
    "publicado": "2026-10-28",
    "archivos_md5": {"DataSet_5_SIGNERS.zip": "03ddbec46c180f9dfb65c85159b48c40",
                     "Supplementary_Materials.zip": "c9e74ba5d68df530d945948470406972"},
    "articulo": "doi:10.3390/app162211248 (README: 96.1 % con división aleatoria contra 63.1 % dejando "
                "fuera a la persona)",
}
def por_persona(z):
    personas = conjunto.personas_de(z)
    alias = np.array([str(p).split("-", 1)[1] for p in personas])
    dominante = conjunto.dominancia_por_persona(z, personas)
    filas = defaultdict(lambda: defaultdict(list))
    for i, (a, b) in enumerate(conjunto.cortes(z)):
        cuerpo, manos = corregir_aspecto(z["cuerpo"][a:b], z["manos"][a:b], float(z["aspecto"][i]))
        escala = escala_de_palmas(manos) or 1.0
        centro = centro_de_hombros(cuerpo, escala)
        f = filas[alias[i]]
        f["cuadros"].append(b - a)
        f["con_mano"].append(float(np.isfinite(z["manos"][a:b, :, 0, 0]).any(axis=1).mean()))
        f["con_hombros"].append(float(np.isfinite(z["cuerpo"][a:b, 11, 0]).mean()))
        f["sin_hombros_plausibles"].append(centro is None)
        if centro is not None:
            f["centro"].append(np.asarray(centro) / escala)
    salida = {}
    for p in sorted(filas):
        f = filas[p]
        manos = z["manos"][np.concatenate([np.arange(a, b) for i, (a, b) in enumerate(conjunto.cortes(z))
                                           if alias[i] == p])].reshape(-1, 21, 3)
        manos = manos[np.isfinite(manos[:, 0, 0])]
        salida[p] = {
            "senas": len(f["cuadros"]),
            "por_glosa": dict(sorted(Counter(map(str, z["clase"][alias == p])).items())),
            "cuadros_por_sena": {"mediana": int(np.median(f["cuadros"])), "min": int(min(f["cuadros"])),
                                 "max": int(max(f["cuadros"]))},
            "fraccion_de_cuadros_con_mano": round(float(np.mean(f["con_mano"])), 3),
            "fraccion_de_cuadros_con_hombros": round(float(np.mean(f["con_hombros"])), 3),
            "senas_sin_hombros_plausibles": int(np.sum(f["sin_hombros_plausibles"])),
            "desviacion_del_centro_entre_senas": [round(float(v), 3) for v in np.std(f["centro"], axis=0)],
            "mano_dominante": "derecha" if dominante[f"corpus22-{p}"] == 1 else "izquierda",
            "aspecto": estimar_aspecto(manos),
        }
    return salida


def duplicados_exactos(z):
    """Cuántas señas repiten exactamente los puntos (manos y cuerpo) de otra."""
    huellas = Counter(hashlib.sha256(np.ascontiguousarray(z["manos"][a:b]).tobytes()
                                     + np.ascontiguousarray(z["cuerpo"][a:b]).tobytes()).hexdigest()
                      for a, b in conjunto.cortes(z))
    return int(sum(n - 1 for n in huellas.values()))


def base_publicada(ruta):
    """Top-1 sin adaptar (k = 0) por persona del json de herramientas/adaptacion_propios.mjs."""
    d = json.loads(Path(ruta).read_text())
    top1 = {p: round(v["curva"]["0"]["top1"], 3) for p, v in sorted(d["por_persona"].items())}
    return {"modelo": d["modelo"],
            "modelo_sha256": huella(MODELO) if MODELO.exists() else None,
            "como": "herramientas/adaptacion_propios.mjs, k = 0: la tubería de la página (web/secuencias.js y "
                    "web/gru.js) con las sesiones de importar_corpus22, top-1 entre las 280 glosas",
            "top1_por_persona": top1,
            "senas_por_persona": {p: v["muestras"] for p, v in sorted(d["por_persona"].items())},
            "top1_macro": round(float(np.mean(list(top1.values()))), 3)}


def revisar(ruta=CORPUS22, base=None, base_estimado=None):
    z = conjunto.leer_secuencias(ruta)
    glosas = sorted(set(map(str, z["clase"])))
    vocabulario = {f["glosa"]: set() for f in conjunto.leer_vocabulario().values()}
    for (dataset, _), f in conjunto.leer_vocabulario().items():
        vocabulario[f["glosa"]].add(dataset)
    del_cicese = set(conjunto.leer_mapa_cicese().values())
    resultado = {
        "que_es": __doc__.splitlines()[0],
        "fuente": FUENTE,
        "uso": "solo validación (experimentos/validacion.py): nunca entrena ni sirve de examen",
        "datos_sha256": huella(ruta),
        "senas": int(len(z["clase"])),
        "duplicados_exactos": duplicados_exactos(z),
        "glosas": glosas,
        "carpetas_del_corpus": GLOSAS,
        "glosas_que_el_cicese_entrena": sorted(set(glosas) & del_cicese),
        "glosas_solo_de_iteso": sorted(g for g in glosas if vocabulario.get(g) == {"iteso"}),
        "aspecto_usado": ASPECTO,
        "por_persona": por_persona(z),
    }
    if base:
        resultado["modelo_publicado"] = base_publicada(base)
    if base_estimado:
        resultado["modelo_publicado_con_aspecto_estimado"] = base_publicada(base_estimado)
    return resultado


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", type=Path, help="salida de herramientas/adaptacion_propios.mjs con el corpus22")
    ap.add_argument("--base-estimado", type=Path,
                    help="lo mismo con las sesiones de importar_corpus22 --aspecto-estimado")
    ap.add_argument("--salida", type=Path, default=SALIDA)
    args = ap.parse_args()
    resultado = revisar(base=args.base, base_estimado=args.base_estimado)
    args.salida.write_text(json.dumps(resultado, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps({p: v["senas"] for p, v in resultado["por_persona"].items()}),
          resultado.get("modelo_publicado", {}).get("top1_por_persona"))


if __name__ == "__main__":
    main()
