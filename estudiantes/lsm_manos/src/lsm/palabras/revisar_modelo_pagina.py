"""N16: el modelo de la página entrenado también con el CICESE, armado y revisado solo con validación.

    PYTHONPATH=src python -m lsm.palabras.revisar_modelo_pagina armar <carpeta de miembros> <palabras.json>
    PYTHONPATH=src python -m lsm.palabras.revisar_modelo_pagina revisar <palabras.json> --anterior <palabras.json viejo>
    (las dos órdenes aceptan --con-p5-anterior <palabras.json>: la misma red con el «no sé» de antes)

`armar` junta los 10 miembros ya entrenados (miembro_gru0…5, tcn0…2 y lineal0 en pickle, como los guarda
curvas_error.entrenar con --con-cicese) en el mismo objeto que entrena exportar.entrenar_final con
--uaemex, --recortes, --iteso y --cicese, y lo exporta igual. Antes comprueba que esos miembros entrenaron
con exactamente las mismas señas, en el mismo orden (datos de p14_cicese.datos_webcam contra los de
entrenar_final), y que reproducen las probabilidades guardadas por P14 «cicese». Es un atajo para no
volver a entrenar 1–2 horas: el camino normal es `exportar modelo ... --cicese datos/secuencias_cicese.npz`.
La temperatura y el umbral del «no sé» vienen de P5 corrido también con el CICESE
(resultados/p5_no_se_pagina_cicese.json), igual que en `exportar modelo --cicese`.

`revisar` mide el modelo en la validación de T5 (p1 y p2, 220 señas) y nada más: top-1, el «no sé» como lo
aplica la página (con la temperatura del modelo y el umbral efectivo de web/en_vivo.js: el del modelo si es
mayor que 0; si no, UMBRAL_NO_SE = 0.3), y la paridad de la página (web/gru.js en node) contra Python en
esas mismas señas. La prueba final (p4, uaemex-10 y 11) no se toca. Escribe
resultados/n16_modelo_pagina.json.
"""

import argparse
import hashlib
import json
import pickle
from functools import partial
from pathlib import Path

import numpy as np

VALIDACION = Path("datos/secuencias_t5_validacion.npz")
P5 = Path("resultados/p5_no_se_pagina_cicese.json")  # P5 de la misma receta (con el CICESE)
SALIDA = Path("resultados/n16_modelo_pagina.json")
NOMBRES = [f"gru{i}" for i in range(6)] + [f"tcn{i}" for i in range(3)] + ["lineal0"]
UMBRAL_NO_SE_PAGINA = 0.3  # web/en_vivo.js: UMBRAL_NO_SE, el que usa la página si el modelo trae umbral 0 o nada


def huella(ruta):
    return hashlib.sha256(Path(ruta).read_bytes()).hexdigest()


def umbral_efectivo(umbral):
    """El umbral con que la página dice «no sé» (web/en_vivo.js): el del modelo si es > 0; si no, 0.3."""
    return umbral if umbral is not None and umbral > 0 else UMBRAL_NO_SE_PAGINA


def no_se(P, y, umbral):
    """Con el «no sé» de la página (web/en_vivo.js: no responde si la mejor opción < umbral)."""
    elegida, responde = P.argmax(1), P.max(1) >= umbral
    falla = elegida != y
    return {"top1": float(np.mean(elegida == y)), "responde": float(responde.mean()),
            "acierta_al_responder": float(np.mean(elegida[responde] == y[responde])) if responde.any() else None,
            "no_se_cuando_fallaria": float(np.mean(~responde[falla])) if falla.any() else None}


def armar(carpeta, salida):
    from . import modelos as M
    from .experimentos.comun import preparar
    from .experimentos.p9_confirmacion import RECORTES, UAEMEX
    from .experimentos.p14_cicese import CICESE, ITESO, datos_webcam, sesiones_de_validacion
    from .exportar import calibracion, modelo_a_json
    from .pagina import compactar

    X, y, quien, dataset, ident, glosas = datos_webcam()
    entrena = np.isin(dataset, ["uaemex", "iteso", "cicese"])
    final, y_final, glosas_final, _ = preparar([UAEMEX, ITESO, CICESE], recortes=RECORTES)  # = entrenar_final
    mismos = {"glosas": glosas == glosas_final, "X": bool(np.array_equal(X[entrena], final.X, equal_nan=True)),
              "y": bool(np.array_equal(y[entrena], y_final)), "persona": bool(np.array_equal(quien[entrena], final.persona)),
              "ident": bool(np.array_equal(ident[entrena], final.ident))}
    assert all(mismos.values()), f"los miembros no entrenaron con los datos de entrenar_final: {mismos}"

    miembros = [pickle.loads((Path(carpeta) / f"miembro_{n}.pkl").read_bytes()) for n in NOMBRES]
    for m, (fabrica, _) in zip(miembros, M.MIEMBROS_PAGINA):
        assert type(m) is fabrica.func and m.config == fabrica.args[0], f"miembro distinto de MIEMBROS_PAGINA: {m.config}"
    ensamble = M.ModeloEnsamble(M.MIEMBROS_PAGINA)
    ensamble.modelos = miembros
    modelo = M.ModeloExtracciones(partial(M.ModeloEnsamble, M.MIEMBROS_PAGINA))
    modelo.modelo = ensamble

    validacion = np.isin(ident.astype(str), list(sesiones_de_validacion())) & (dataset == "propio")
    P = modelo.probabilidades(X[validacion])
    p14 = np.load("datos/p14_cache/cicese/webcam.npz")
    assert list(p14["glosas"]) == list(glosas)
    contra_p14 = {"misma_glosa": float(np.mean(P.argmax(1) == p14["P"].argmax(1))),
                  "max_diferencia": float(np.abs(P - p14["P"]).max())}
    assert contra_p14["misma_glosa"] == 1.0 and contra_p14["max_diferencia"] < 1e-5, contra_p14

    datos = compactar(modelo_a_json(modelo, glosas))
    datos["temperatura"], datos["umbral"] = calibracion(P5)
    Path(salida).write_text(json.dumps(datos, ensure_ascii=False))
    armado = {"miembros": {n: huella(Path(carpeta) / f"miembro_{n}.pkl")[:16] for n in NOMBRES},
              "mismos_datos_que_entrenar_final": mismos, "senas_de_entrenamiento": int(entrena.sum()),
              "por_dataset": {str(d): int(n) for d, n in zip(*np.unique(final.dataset, return_counts=True))},
              "objeto_contra_p14_cicese": contra_p14}
    print(json.dumps(armado, indent=1))
    return armado


def senas_para_js(z, E):
    """Las señas de un .npz armadas como las ve la página (herramientas/probabilidades_sena.js)."""
    from .conjunto import centros_por_persona, cortes, dominancia_por_persona, personas_de
    from .exportar import a_cuadros_js
    personas = personas_de(z)
    respaldo = centros_por_persona(z, personas)
    dominante = dominancia_por_persona(z, personas, respaldo)
    senas = []
    for i, (a, b) in enumerate(cortes(z)):
        r = respaldo.get(personas[i])
        vista = {"cuadros": a_cuadros_js(z["cuerpo"][a:b], z["manos"][a:b]), "dominante": int(dominante[personas[i]]),
                 "respaldo": None if r is None else r.tolist()}
        senas.append({"aspecto": float(z["aspecto"][i]), "extracciones": [vista] * E})
    return senas


def revisar(ruta, anterior=None, armado=None, salida=SALIDA, con_p5_anterior=None):
    from .conjunto import _secuencias_de, glosa_de, leer_secuencias, leer_vocabulario, personas_de
    from .pagina import probabilidades
    from .reservados import rechazar_reservadas
    from .simulacion_vivo import probabilidades_js

    z = leer_secuencias(VALIDACION)
    personas = personas_de(z)
    vocabulario = leer_vocabulario()
    glosas_y = [glosa_de(vocabulario, d, c) for d, c in zip(z["dataset"], z["clase"])]

    class _Datos:  # rechazar_reservadas solo mira persona e ident
        persona, ident = personas, z["ident"]
    rechazar_reservadas(_Datos)

    def medir(ruta_modelo, con_paridad):
        m = json.loads(Path(ruta_modelo).read_text())
        E = len(m["extracciones"])
        X, _ = _secuencias_de(z, m["T"])
        X = np.repeat(X[:, None], E, axis=1)  # una sola extracción, repetida (conjunto.cargar)
        y = np.array([m["glosas"].index(g) for g in glosas_y])
        P = probabilidades(m, X)
        r = {"archivo": Path(ruta_modelo).name, "sha256": huella(ruta_modelo), "bytes": Path(ruta_modelo).stat().st_size,
             "temperatura": m.get("temperatura"), "umbral": m.get("umbral"),
             "umbral_efectivo": umbral_efectivo(m.get("umbral")), **no_se(P, y, umbral_efectivo(m.get("umbral"))),
             "top1_por_persona": {str(p): float(np.mean(P.argmax(1)[personas == p] == y[personas == p]))
                                  for p in sorted(set(personas))}}
        if con_paridad:
            P_js = probabilidades_js(Path(ruta_modelo), senas_para_js(z, E))
            r["paridad_js"] = {"misma_glosa": float(np.mean(P_js.argmax(1) == P.argmax(1))),
                               "max_diferencia": float(np.abs(P_js - P).max())}
        return r

    resultado = {"que_es": __doc__.split("\n\n")[0],
                 "validacion": "T5 de p1 y p2 (datos/secuencias_t5_validacion.npz); nada de la prueba final",
                 "senas": len(glosas_y), "nuevo": medir(ruta, True)}
    if con_p5_anterior:  # la misma red con la temperatura y el umbral del P5 sin CICESE
        resultado["nuevo_con_p5_anterior"] = medir(con_p5_anterior, False)
    if anterior:
        resultado["anterior"] = medir(anterior, False)
    if armado:
        resultado["armado"] = armado
    Path(salida).write_text(json.dumps(resultado, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in resultado.items() if k != "armado"}, indent=1, ensure_ascii=False))
    return resultado


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="que", required=True)
    a = sub.add_parser("armar")
    a.add_argument("carpeta", type=Path)
    a.add_argument("salida", type=Path)
    a.add_argument("--anterior", type=Path, help="el palabras.json publicado antes, para comparar")
    a.add_argument("--con-p5-anterior", type=Path, help="la misma red con el «no sé» del P5 sin CICESE")
    r = sub.add_parser("revisar")
    r.add_argument("modelo", type=Path)
    r.add_argument("--anterior", type=Path)
    r.add_argument("--con-p5-anterior", type=Path)
    args = ap.parse_args()
    if args.que == "armar":
        armado = armar(args.carpeta, args.salida)
        revisar(args.salida, args.anterior, armado, con_p5_anterior=args.con_p5_anterior)
    else:
        revisar(args.modelo, args.anterior, con_p5_anterior=args.con_p5_anterior)


if __name__ == "__main__":
    main()
