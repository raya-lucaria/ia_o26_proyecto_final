"""Revisión del dataset del CICESE antes de usarlo: calidad de los puntos, qué tal lo reconoce el
modelo de la página (12 personas que nunca vio) y si las glosas «probable» son nuestra seña.

No entrena nada. Una glosa «probable» (otro nombre, quizá la misma seña: CARRO → COCHE) se da por
comprobada si el modelo de la página pone la glosa candidata en su top-5 en al menos
UMBRAL_COMPROBADA de sus videos (al azar sería 5/280 ≈ 0.02). El umbral se puso al ver los números,
pero quedan muy separados (≥ 0.92 o ≤ 0.08), así que cualquier umbral razonable parte igual.

Uso (desde estudiantes/lsm_manos, con datos/secuencias_cicese.npz y modelos/palabras.json):
    PYTHONPATH=src .venv/bin/python -m lsm.palabras.revisar_cicese [--salida resultados/cicese_revision.json]
"""

import argparse
import hashlib
import json
import unicodedata
from collections import defaultdict
from pathlib import Path

import numpy as np

from ..experimentos.comun import entorno
from .conjunto import EXTRACCIONES, _secuencias_de, cortes, leer_mapa_cicese, leer_secuencias
from .pagina import probabilidades

DATOS = Path("datos/secuencias_cicese.npz")
MODELO = Path("modelos/palabras.json")
SALIDA = Path("resultados/cicese_revision.json")
UMBRAL_COMPROBADA = 0.75
EXPERTOS = {"0": "intérprete", "11": "persona sorda"}


def comprobar_probables(orden, clase, probables, indice, umbral=UMBRAL_COMPROBADA):
    """Por glosa probable: fracción de sus videos con la candidata en el top-1 y en el top-5."""
    r = {}
    for c, g in sorted(probables.items()):
        m = clase == c
        top5 = float(np.mean((orden[m, :5] == indice[g]).any(axis=1)))
        r[c] = {"candidata": g, "videos": int(m.sum()), "top1": float(np.mean(orden[m, 0] == indice[g])), "top5": top5,
                "comprobada": top5 >= umbral}
    return r


def analizar(salida=SALIDA):
    z = leer_secuencias(DATOS)
    largos = np.array([b - a for a, b in cortes(z)])
    con_mano = np.isfinite(z["manos"][:, :, 0, 0]).any(axis=1)
    con_cuerpo = np.isfinite(z["cuerpo"][:, 11, 0])
    X, _ = _secuencias_de(z, 16)
    modelo = json.loads(MODELO.read_text())
    glosas = modelo["glosas"]
    indice = {g: k for k, g in enumerate(glosas)}
    clase = np.array([unicodedata.normalize("NFC", str(c)) for c in z["clase"]])
    exactas = leer_mapa_cicese(tipos=("exacta",))
    P = probabilidades(modelo, np.repeat(X[:, None], len(EXTRACCIONES), axis=1))
    orden = np.argsort(-P, axis=1)
    usar = np.isin(clase, list(exactas))
    y = np.array([indice[exactas[c]] for c in clase[usar]])
    acierta = orden[usar, 0] == y
    suyas = sorted({indice[g] for g in exactas.values()})
    solo_suyas = np.where(np.isin(np.arange(len(glosas)), suyas), P[usar], -1).argmax(axis=1) == y
    sujeto = z["persona"][usar]
    por_glosa = defaultdict(list)
    for c, a in zip(clase[usar], acierta):
        por_glosa[exactas[c]].append(bool(a))
    resultado = {
        "que_es": __doc__.split("\n\n")[0],
        "fuente": "Mexican Sign Language Glosses (Dynamic Signs), CICESE, Zenodo 10.5281/zenodo.18330565, CC BY 4.0",
        "calidad": {"senas": int(len(largos)), "cuadros_mediana": float(np.median(largos)),
                    "cuadros_min_max": [int(largos.min()), int(largos.max())],
                    "cuadros_con_alguna_mano": float(con_mano.mean()), "cuadros_con_cuerpo": float(con_cuerpo.mean()),
                    "saltados": "TEMPERATURA/ trae 10 copias exactas de FIEBRE_*.mp4: no se extraen"},
        "modelo": {"archivo": str(MODELO), "huella": hashlib.sha256(MODELO.read_bytes()).hexdigest()[:16]},
        "glosas_exactas": {"glosas": sorted(set(exactas.values())), "senas": int(usar.sum()),
                           "top1": float(acierta.mean()),
                           "top5": float(np.mean((orden[usar, :5] == y[:, None]).any(axis=1))),
                           "top1_solo_entre_ellas": float(solo_suyas.mean()),
                           "por_sujeto": {nombre: {"senas": int(m.sum()), "top1": float(acierta[m].mean())}
                                          for nombre, m in (("intérprete (0)", sujeto == "0"),
                                                            ("persona sorda (11)", sujeto == "11"),
                                                            ("10 personas que no señan", ~np.isin(sujeto, list(EXPERTOS))))},
                           "por_glosa": {g: float(np.mean(v)) for g, v in sorted(por_glosa.items())}},
        "probables": comprobar_probables(orden, clase, leer_mapa_cicese(tipos=("comprobada", "rechazada")), indice),
        "umbral_comprobada": UMBRAL_COMPROBADA,
        "entorno": entorno(),
    }
    if salida:
        Path(salida).write_text(json.dumps(resultado, indent=1, ensure_ascii=False))
    return resultado


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--salida", default=str(SALIDA))
    r = analizar(ap.parse_args().salida)
    print(json.dumps({k: r[k] for k in ("calidad", "glosas_exactas", "probables")}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
