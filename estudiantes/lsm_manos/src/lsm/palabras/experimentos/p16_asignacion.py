"""P16 (N14, paso B) · ¿Asignar las manos por la pose (asignación híbrida) mejora el reconocimiento?

Contexto: MediaPipe a veces detecta dos veces la misma mano, o la mano entra sola cerca del centro, y el
seguimiento por continuidad (seguir_manos) la pone en el brazo que no es; la red aprende y reconoce esas
señas con las manos volteadas (en el canal pasa en 9 % de las señas; en CONADIS, 4 de 9 clips).
secuencias.ASIGNACION = "hibrida" deja cada mano en el brazo de la muñeca de la pose cuando la seña tiene
hombros plausibles y quita la mano puesta en el brazo ajeno; sin hombros plausibles (UAEMex con ropa negra)
sigue la continuidad. El paso A de P12 (p12_asignacion_manos.py, exploratorio, sin reentrenar) dio en el
dataset propio anterior 0.210 → 0.258.

PROTOCOLO (actualizado el 2026-12-07 ANTES de reentrenar y aprobado por el equipo; no se cambia después).
Cambios contra el paso B escrito el 2026-12-04 en p12_asignacion_manos.py, del que nadie había visto
resultados, y por qué:
  1. Receta: la de hoy, con el CICESE (P14 lo aprobó). Sin el canal (P15 no pasó).
  2. Decide la validación de T5 y no el dataset propio anterior: el paso A ya miró el propio anterior, y el
     equipo acordó el 2026-12-06 decidir con las sesiones de T5. El propio anterior queda como diagnóstico.
  3. Prueba de signos por celdas persona × glosa (comun.prueba_por_celdas) en vez de McNemar: las
     repeticiones de una glosa grabadas seguidas no son independientes (revisión de P13, como P14 y P15).
  4. Guarda de UAEMex 0.012 y no 0.005: tolerancia fija, elegida antes de entrenar, la misma de P14 y P15.
     (Corrección del texto, sin tocar el número, tras la revisión del 2026-12-07 antes de ver resultados: P14
     la justificó con el ruido entre dos entrenamientos con barajas distintas, ~0.006; aquí las dos variantes
     comparten semillas, barajas y aumentos, así que el ruido de este par no está medido y probablemente es
     menor. Por eso se reporta el top-1 de cada pliegue junto a la media.)
  5. La mano dominante de cada persona se decide UNA vez juntando los votos de las tres extracciones
     (conjunto.dominancia_de_extracciones). Cambio del 2026-12-07, tras la revisión independiente y ANTES de
     ver resultados (el entrenamiento se detuvo y se borró lo poco que había): votando cada extracción por
     separado, con la asignación híbrida uaemex-02 salía zurda en «recortes» y diestra en las otras dos, y esa
     extracción entraba espejada al entrenamiento y a la guarda. Con la continuidad las tres ya coincidían en
     las 11 personas: sus entradas quedan idénticas bit por bit y la base de P14 sigue valiendo.

- Receta: modelos.MODELO_PAGINA sin cambios, con UAEMex 01–09 (3 extracciones), ITESO y CICESE. La única
  diferencia entre las variantes es la asignación con que se arman TODAS las entradas (entrenamiento,
  validación y pliegues): "continuidad" o "hibrida".
- continuidad es la variante «cicese» de P14, ya entrenada con la receta de hoy (datos/p14_cache/cicese):
  se comprueba que sus etiquetas sean las de hoy. hibrida se entrena.
- Webcam (decide): top-1 entre todas las glosas en la validación (sesiones de T5 de p1, 2026-12-05, y p2,
  2026-12-06: 220 señas; ya decidieron P14 y P15, así que cada decisión la gasta un poco). hibrida PASA si
  (a) sube al menos MEJORA_WEBCAM (0.02), (b) ninguna de las dos personas baja, (c) la prueba por celdas da
  p < P_MAXIMA (0.05), y (d) en los pliegues UAEMex 01–06 su top-1 medio no baja más de TOLERANCIA_UAEMEX
  (0.012) contra continuidad.
- Si pasa: confirmación UNA vez en UAEMex 07–09 (cada pliegue entrenado con las otras personas de 01–09 y el
  CICESE, con las dos asignaciones): se confirma si el top-1 medio de hibrida no baja más de 0.012 contra
  continuidad. Si no se confirma, no se adopta.
- Con dos personas la prueba tiene poca potencia: si no pasa, «no se demostró que ayude».
- Prueba final (NO se usa aquí): todas las sesiones p4 y uaemex-10 y 11, hasta el modelo congelado.
- Si se adopta: exportar con "asignacion": "hibrida" en palabras.json para que la página use la misma
  (paso 4 de N14) y, como se acordó al cerrar P15, volver a probar el canal con la receta nueva, de
  preferencia con validación nueva.
- DIAGNÓSTICO (no decide): top-1 en el dataset propio anterior; cuántas señas cambian de entrada con la
  asignación híbrida en cada conjunto; y la caída al revolver movimiento, trayectoria, forma y orientación.

Uso (desde estudiantes/lsm_manos):
    python -m lsm.palabras.experimentos.p16_asignacion comprobar
    python -m lsm.palabras.experimentos.p16_asignacion entrenar            # 7 entrenamientos, ~1 h
    python -m lsm.palabras.experimentos.p16_asignacion decidir
    python -m lsm.palabras.experimentos.p16_asignacion entrenar --fase confirmacion   # solo si pasó
    python -m lsm.palabras.experimentos.p16_asignacion confirmar
"""

import argparse
import json
import time
from functools import cache
from pathlib import Path

import numpy as np

from .. import secuencias as sec
from ..modelos import MODELO_PAGINA
from .comun import entrenar_en_procesos, guardar_clave, preparar, prueba_por_celdas
from .p9_confirmacion import CONFIRMACION, RECORTES, SELECCION, UAEMEX
from .p14_cicese import (CICESE, ITESO, PARTES, PROPIOS_ANTERIOR, REPETICIONES, VALIDACION, WEBCAM, imp,
                         permutacion_fija, sesiones_de_validacion)

BASE = Path("datos/p14_cache/cicese")  # continuidad con la receta de hoy (la variante cicese de P14)
CACHE = Path("datos/p16_cache")
SALIDA = Path("resultados/p16_asignacion.json")
MEJORA_WEBCAM = 0.02
P_MAXIMA = 0.05
TOLERANCIA_UAEMEX = 0.012
PROCESOS = 3
VARIANTES = ("continuidad", "hibrida")


@cache
def datos_webcam(asignacion):
    """(X, y, persona, dataset, ident, glosas) con todas las entradas armadas con `asignacion`."""
    sec.ASIGNACION = asignacion
    datos, y, glosas, _ = preparar([UAEMEX, ITESO, CICESE, VALIDACION, PROPIOS_ANTERIOR], recortes=RECORTES)
    return datos.X, y, datos.persona, datos.dataset, datos.ident, glosas


@cache
def datos_guarda(asignacion):
    """UAEMex y CICESE con `asignacion` (K = 249 glosas de UAEMex, como P9 y P14)."""
    sec.ASIGNACION = asignacion
    datos, y, glosas, _ = preparar([UAEMEX, CICESE], recortes=RECORTES)
    assert glosas == sorted(set(datos.glosa[datos.dataset == "uaemex"])), "los índices no serían los de P9"
    return datos.X, y, datos.persona, datos.dataset


def es_validacion(dataset, ident):
    return np.isin(ident.astype(str), list(sesiones_de_validacion())) & (dataset == "propio")


def archivo(variante, pliegue):
    if variante == "continuidad" and pliegue in (WEBCAM, *SELECCION):
        return BASE / f"{pliegue}.npz"
    return CACHE / variante / f"{pliegue}.npz"


def leer(variante, pliegue):
    with np.load(archivo(variante, pliegue)) as z:
        return {k: z[k] for k in z.files}


def _pliegue(tarea):
    variante, pliegue = tarea
    inicio = time.time()
    if pliegue == WEBCAM:
        X, y, quien, dataset, ident, glosas = datos_webcam(variante)
        entrena = np.isin(dataset, ["uaemex", "iteso", "cicese"])
        m = MODELO_PAGINA().ajustar(X[entrena], y[entrena], len(glosas), persona=quien[entrena])
        validacion = es_validacion(dataset, ident)
        anterior = (dataset == "propio") & ~validacion
        salida = {"P": m.probabilidades(X[validacion]).astype(np.float32), "y": y[validacion],
                  "persona": quien[validacion].astype(str), "glosas": np.array(glosas),
                  "P_anterior": m.probabilidades(X[anterior]).astype(np.float32), "y_anterior": y[anterior]}
        Xv, yv, pv = X[validacion], y[validacion], quien[validacion]
        for persona in sorted(set(pv)):
            k = pv == persona
            salida[f"importancia_{persona}"] = np.array(
                [[np.mean(m.probabilidades(imp.permutar(Xv[k], permutacion_fija(persona, r, k.sum()), parte)).argmax(1)
                          == yv[k]) for r in range(REPETICIONES)] for parte in PARTES])
    else:
        X, y, quien, dataset = datos_guarda(variante)
        fuera = (dataset == "uaemex") & (quien == pliegue)
        entrena = ((dataset == "uaemex") & ~fuera) | (dataset == "cicese")
        m = MODELO_PAGINA().ajustar(X[entrena], y[entrena], int(y.max()) + 1, persona=quien[entrena])
        salida = {"P": m.probabilidades(X[fuera]).astype(np.float32), "y": y[fuera]}
    return archivo(variante, pliegue), salida, time.time() - inicio


def senas_que_cambian():
    """Diagnóstico: fracción de señas cuya entrada cambia con la asignación híbrida, por conjunto."""
    Xc, _, _, dc, ic, _ = datos_webcam("continuidad")
    Xh, _, _, dh, ih, _ = datos_webcam("hibrida")
    assert np.array_equal(dc, dh) and np.array_equal(ic, ih)
    cambia = ~np.isclose(Xc, Xh, equal_nan=True).reshape(len(Xc), -1).all(axis=1)
    validacion = es_validacion(dc, ic)
    grupos = {"validacion_t5": validacion, "propio_anterior": (dc == "propio") & ~validacion}
    grupos.update({d: dc == d for d in ("uaemex", "iteso", "cicese")})
    return {nombre: float(cambia[m].mean()) for nombre, m in grupos.items() if m.any()}


def comprobar():
    """Antes de entrenar: la base de P14 existe y sus etiquetas son las de hoy con continuidad."""
    faltan = [p for p in (WEBCAM, *SELECCION) if not archivo("continuidad", p).exists()]
    assert not faltan, f"faltan resultados de P14 en {BASE}: {faltan}"
    X, y, quien, dataset, ident, glosas = datos_webcam("continuidad")
    base = leer("continuidad", WEBCAM)
    assert list(base["glosas"]) == list(glosas), "la lista de glosas no es la de P14"
    assert np.array_equal(base["y"], y[es_validacion(dataset, ident)]), "la validación no es la de P14"
    _, yg, qg, dg = datos_guarda("continuidad")
    for p in SELECCION:
        assert np.array_equal(leer("continuidad", p)["y"], yg[(dg == "uaemex") & (qg == p)]), p
    cambios = senas_que_cambian()
    print("base de P14 comprobada; señas cuya entrada cambia con la híbrida:",
          {k: round(v, 3) for k, v in cambios.items()})
    return cambios


def tareas(fase):
    if fase == "seleccion":
        lista = [("hibrida", WEBCAM)] + [("hibrida", p) for p in SELECCION]
    else:
        lista = [(v, p) for v in VARIANTES for p in CONFIRMACION]
    return [t for t in lista if not archivo(*t).exists()]


def entrenar(fase="seleccion", procesos=PROCESOS):
    if fase == "seleccion":
        comprobar()
    else:
        decision = json.loads(SALIDA.read_text()).get("decision", {}) if SALIDA.exists() else {}
        assert decision.get("hibrida_pasa"), "la confirmación solo se corre si la selección pasó"
    entrenar_en_procesos(_pliegue, tareas(fase), procesos)


# ---------------------------------------------------------------- decisión

def top1(leido):
    return float(np.mean(leido["P"].argmax(1) == leido["y"]))


def resumen_webcam(leido, base):
    bien, bien_base = leido["P"].argmax(1) == leido["y"], base["P"].argmax(1) == base["y"]
    persona = leido["persona"]
    importancia = {}
    for q in sorted(set(persona)):
        k = persona == q
        I = leido[f"importancia_{q}"]
        importancia[q] = {parte: float(bien[k].mean() - I[j].mean()) for j, parte in enumerate(PARTES)}
    return {"top1": float(bien.mean()), "diferencia": float(bien.mean() - bien_base.mean()),
            "diferencia_por_persona": {q: float(bien[persona == q].mean() - bien_base[persona == q].mean())
                                       for q in sorted(set(persona))},
            "prueba_por_celdas": prueba_por_celdas(bien_base, bien, persona, leido["y"]),
            "top1_dataset_propio_anterior": float(np.mean(leido["P_anterior"].argmax(1) == leido["y_anterior"])),
            "caida_al_revolver": importancia}


def decidir():
    if SALIDA.exists() and "decision" in json.loads(SALIDA.read_text()):
        raise SystemExit("la decisión ya se tomó; no se repite")
    base, hibrida = leer("continuidad", WEBCAM), leer("hibrida", WEBCAM)
    assert np.array_equal(base["y"], hibrida["y"]) and np.array_equal(base["persona"], hibrida["persona"])
    webcam = {"continuidad": resumen_webcam(base, base), "hibrida": resumen_webcam(hibrida, base)}
    uaemex = {v: {p: top1(leer(v, p)) for p in SELECCION} for v in VARIANTES}
    diferencia_uaemex = float(np.mean(list(uaemex["hibrida"].values())) - np.mean(list(uaemex["continuidad"].values())))
    w = webcam["hibrida"]
    pasa = bool(w["diferencia"] >= MEJORA_WEBCAM - 1e-9 and min(w["diferencia_por_persona"].values()) >= -1e-9
                and w["prueba_por_celdas"]["p"] < P_MAXIMA and diferencia_uaemex >= -TOLERANCIA_UAEMEX - 1e-9)
    guardar_clave(SALIDA, "decision", {
        "protocolo": __doc__.split("PROTOCOLO")[1].split("Uso (")[0].strip(),
        "validacion": "sesiones de T5 de p1 (2026-12-05) y p2 (2026-12-06), 220 señas (ya decidieron P14 y P15)",
        "reservado_para_la_prueba_final": ["todas las sesiones p4", "uaemex-10", "uaemex-11"],
        "mejora_webcam": MEJORA_WEBCAM, "p_maxima": P_MAXIMA, "tolerancia_uaemex": TOLERANCIA_UAEMEX,
        "senas_cuya_entrada_cambia": senas_que_cambian(),
        "webcam": webcam, "uaemex_01_06": {**uaemex, "diferencia": diferencia_uaemex},
        "hibrida_pasa": pasa, "falta_confirmar_en_07_09": pasa})
    for v, r in webcam.items():
        c = r["prueba_por_celdas"]
        print(f"{v:11s} validación {r['top1']:.3f} (Δ {r['diferencia']:+.3f}; por persona "
              f"{', '.join(f'{d:+.3f}' for d in r['diferencia_por_persona'].values())}; celdas "
              f"{c['celdas_que_mejoran']}↑ {c['celdas_que_empeoran']}↓ p {c['p']:.3g}); propio anterior "
              f"{r['top1_dataset_propio_anterior']:.3f}")
    print(f"UAEMex 01–06: continuidad {np.mean(list(uaemex['continuidad'].values())):.3f}, "
          f"híbrida {np.mean(list(uaemex['hibrida'].values())):.3f} (Δ {diferencia_uaemex:+.4f})")
    print("  por pliegue:", ", ".join(f"{p[-2:]} {uaemex['continuidad'][p]:.3f}→{uaemex['hibrida'][p]:.3f}" for p in SELECCION))
    print("HÍBRIDA", "PASA la selección: falta confirmar una vez en 07–09" if pasa else "NO PASA: no se adopta")


def confirmar():
    datos = json.loads(SALIDA.read_text())
    assert datos.get("decision", {}).get("hibrida_pasa"), "solo se confirma si pasó la selección"
    if "confirmacion" in datos:
        raise SystemExit("la confirmación ya se hizo; no se repite")
    uaemex = {v: {p: top1(leer(v, p)) for p in CONFIRMACION} for v in VARIANTES}
    diferencia = float(np.mean(list(uaemex["hibrida"].values())) - np.mean(list(uaemex["continuidad"].values())))
    confirmada = bool(diferencia >= -TOLERANCIA_UAEMEX - 1e-9)
    guardar_clave(SALIDA, "confirmacion", {"uaemex_07_09": {**uaemex, "diferencia": diferencia},
                                           "tolerancia_uaemex": TOLERANCIA_UAEMEX, "confirmada": confirmada})
    print(f"UAEMex 07–09: continuidad {np.mean(list(uaemex['continuidad'].values())):.3f}, "
          f"híbrida {np.mean(list(uaemex['hibrida'].values())):.3f} (Δ {diferencia:+.4f})")
    print("  por pliegue:", ", ".join(f"{p[-2:]} {uaemex['continuidad'][p]:.3f}→{uaemex['hibrida'][p]:.3f}" for p in CONFIRMACION))
    print("HÍBRIDA", "CONFIRMADA: se adopta" if confirmada else "NO SE CONFIRMA: no se adopta")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    e = sub.add_parser("entrenar")
    e.add_argument("--fase", choices=("seleccion", "confirmacion"), default="seleccion")
    e.add_argument("--procesos", type=int, default=PROCESOS)
    for orden in ("comprobar", "decidir", "confirmar"):
        sub.add_parser(orden)
    args = ap.parse_args()
    if args.orden == "entrenar":
        entrenar(args.fase, args.procesos)
    else:
        {"comprobar": comprobar, "decidir": decidir, "confirmar": confirmar}[args.orden]()


if __name__ == "__main__":
    main()
