"""P14 · ¿Entrenar también con el CICESE (12 personas, video) mejora el reconocimiento con webcam?

Contexto: N8 y P13 mostraron que el modelo de la página casi no usa el movimiento y que la mayor
parte de su entrenamiento (UAEMex) son ~13 fotos por seña con el cuerpo mal detectado. El CICESE
(Zenodo 10.5281/zenodo.18330565, CC BY 4.0; docs/DATOS.md, P4) trae video de 12 personas para 19
glosas nuestras (20 carpetas: BRAZO y BRAZOS van a BRAZO; conjunto.TIPOS_CICESE; 5 de ellas de la
lista T5: GRACIAS, POR-FAVOR, NOS-VEMOS, SORDO, BONITO).

DATOS DE VALIDACIÓN Y DE PRUEBA (decidido el 2026-12-06 con el equipo, antes de entrenar):
- Validación (decide): las sesiones de T5 grabadas después de P13 por p1 (2026-12-05, dos sesiones)
  y p2 (2026-12-06): 11 glosas × 10 repeticiones × 2 personas = 220 señas en
  datos/secuencias_t5_validacion.npz. Ninguna se había usado para nada.
- Prueba final (NO se usa aquí): la sesión p4 de Alexis (2026-12-03) se guarda sin abrir, junto con
  uaemex-10 y 11 (B1), hasta que el modelo quede congelado al final del proyecto.

PROTOCOLO (fijado antes de entrenar; no se cambia después de ver resultados):
- Receta: la de la página (modelos.MODELO_PAGINA), sin cambios. base se entrena con UAEMex 01–09
  (3 extracciones) e ITESO, como el modelo publicado; cicese con lo mismo más el CICESE.
- Webcam (decide): las dos se prueban en la validación, top-1 entre todas las glosas. cicese PASA si
  (a) sube al menos MEJORA_WEBCAM (0.02), (b) ninguna de las dos personas baja y (c) la prueba de
  signos permutados sobre las celdas persona × glosa (comun.prueba_por_celdas: las 10 repeticiones
  de una glosa, grabadas seguidas, no son independientes) da p < P_MAXIMA (0.05); y además
- UAEMex (guarda): en los pliegues 01–06 (cada uno entrenado con las otras personas de 01–09, como
  P9), cicese entrena también con el CICESE y su top-1 medio no baja más de TOLERANCIA_UAEMEX (0.012)
  contra el candidato de P9 (datos/p9_confirmacion_cache, que la simulación en vivo reproduce).
  Cambio del 2026-12-06, antes de ver ningún resultado (solo había terminado un pliegue de UAEMex y
  nadie lo había leído): la primera versión usaba 0.005, como P13. La revisión mostró que eso es
  menos que el ruido entre dos entrenamientos de la misma receta. Al agregar el CICESE cambian todas
  las barajas y los aumentos, así que cicese es otra realización al azar contra una base fija. Con
  las semillas de P9 y P10, la diferencia entre dos ensambles completos tiene una desviación de
  ~0.006, y con 0.005 un CICESE neutro fallaría la guarda ~1 de cada 5 veces. 0.012 son ~2
  desviaciones.
- Con dos personas la prueba tiene poca potencia: si cicese no pasa, se reporta como «no se
  demostró que ayude», no como «no ayuda».
- Si pasa, el modelo de la página se reentrena con el CICESE; la prueba final (p4 y uaemex-10/11) se
  corre una sola vez al final, con el modelo congelado.
- DIAGNÓSTICO (no decide): top-1 en las 5 glosas de T5 que tiene el CICESE y en las otras 6; top-1 en
  el dataset propio anterior (ya usado en P12 y P13); y la importancia por permutación del
  movimiento y de la forma en la validación (importancia_entradas), con permutaciones fijas.

Uso (desde estudiantes/lsm_manos; ~1.3 h con 3 procesos):
    python -m lsm.palabras.experimentos.p14_cicese entrenar
    python -m lsm.palabras.experimentos.p14_cicese decidir
"""

import argparse
import json
import time
from functools import cache
from pathlib import Path

import numpy as np

from .. import importancia_entradas as imp
from ..conjunto import leer_mapa_cicese
from ..modelos import MODELO_PAGINA, softmax_filas
from .comun import entrenar_en_procesos, guardar_clave, preparar, prueba_por_celdas
from .p9_confirmacion import RECORTES, SALIDA as SALIDA_P9, SELECCION, UAEMEX, log_p

ITESO = Path("datos/secuencias_iteso.npz")
CICESE = Path("datos/secuencias_cicese.npz")
VALIDACION = Path("datos/secuencias_t5_validacion.npz")
PROPIOS_ANTERIOR = Path("datos/secuencias_propias.npz")
CACHE = Path("datos/p14_cache")
SALIDA = Path("resultados/p14_cicese.json")
MEJORA_WEBCAM = 0.02
P_MAXIMA = 0.05
TOLERANCIA_UAEMEX = 0.012  # ~2 desviaciones del ruido entre entrenamientos (ver el protocolo)
REPETICIONES = 3
PARTES = ("movimiento", "trayectoria", "forma", "orientacion")
PROCESOS = 3
VARIANTES = ("base", "cicese")
WEBCAM = "webcam"


@cache
def datos_webcam():
    """UAEMex, ITESO, CICESE, la validación y el dataset propio anterior: (X, y, persona, dataset,
    ident, glosas). Los dos datasets propios llevan dataset «propio»; se distinguen por el ident."""
    datos, y, glosas, _ = preparar([UAEMEX, ITESO, CICESE, VALIDACION, PROPIOS_ANTERIOR], recortes=RECORTES)
    return datos.X, y, datos.persona, datos.dataset, datos.ident, glosas


@cache
def sesiones_de_validacion():
    from ..conjunto import leer_secuencias
    return set(str(i) for i in leer_secuencias(VALIDACION)["ident"])


@cache
def datos_guarda():
    """UAEMex y CICESE (todas las glosas del CICESE que entran están en UAEMex: K = 249, como P9)."""
    datos, y, glosas, _ = preparar([UAEMEX, CICESE], recortes=RECORTES)
    solo_uaemex = sorted(set(datos.glosa[datos.dataset == "uaemex"]))
    assert glosas == solo_uaemex, "una glosa del CICESE no está en UAEMex: los índices no serían los de P9"
    return datos.X, y, datos.persona, datos.dataset


def archivo(variante, pliegue):
    return CACHE / variante / f"{pliegue}.npz"


def permutacion_fija(persona, repeticion, n):
    semilla = sum(ord(c) * 31 ** k for k, c in enumerate(persona)) % 100_000
    return imp.otra_sena(n, np.random.default_rng(1000 * semilla + repeticion))


def _pliegue(tarea):
    variante, pliegue = tarea
    inicio = time.time()
    if pliegue == WEBCAM:
        X, y, quien, dataset, ident, glosas = datos_webcam()
        entrena = np.isin(dataset, ["uaemex", "iteso"] + (["cicese"] if variante == "cicese" else []))
        m = MODELO_PAGINA().ajustar(X[entrena], y[entrena], len(glosas), persona=quien[entrena])
        validacion = np.isin(ident.astype(str), list(sesiones_de_validacion())) & (dataset == "propio")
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
        X, y, quien, dataset = datos_guarda()
        fuera = (dataset == "uaemex") & (quien == pliegue)
        entrena = (dataset == "uaemex") & ~fuera | (dataset == "cicese")
        m = MODELO_PAGINA().ajustar(X[entrena], y[entrena], int(y.max()) + 1, persona=quien[entrena])
        salida = {"P": m.probabilidades(X[fuera]).astype(np.float32), "y": y[fuera]}
    return archivo(variante, pliegue), salida, time.time() - inicio


def tareas():
    t = [(v, WEBCAM) for v in VARIANTES] + [("cicese", p) for p in SELECCION]
    return [x for x in t if not archivo(*x).exists()]


def entrenar(procesos=PROCESOS):
    entrenar_en_procesos(_pliegue, tareas(), procesos)


# ---------------------------------------------------------------- decisión

def leer(variante, pliegue):
    with np.load(archivo(variante, pliegue)) as z:
        return {k: z[k] for k in z.files}


def top1_uaemex_base(pliegues):
    """El candidato de P9 por persona (su caché), con las etiquetas de UAEMex sola."""
    pesos = [tuple(t) for t in json.loads(SALIDA_P9.read_text())["candidato_congelado"]["pesos"]]
    datos, y, _, _ = preparar([UAEMEX], recortes=RECORTES)
    return {p: float(np.mean(softmax_filas(sum(w * log_p(m, e, p) for m, e, w in pesos)).argmax(1)
                             == y[datos.persona == p])) for p in pliegues}


def glosas_t5_en_cicese(glosas):
    return sorted(set(leer_mapa_cicese().values()) & set(glosas))


def resumen_webcam(leido, base):
    bien, bien_base = leido["P"].argmax(1) == leido["y"], base["P"].argmax(1) == base["y"]
    persona = leido["persona"]
    glosas = leido["glosas"]
    en_cicese = np.isin(glosas[leido["y"]], glosas_t5_en_cicese(list(glosas)))
    importancia = {}
    for q in sorted(set(persona)):
        k = persona == q
        I = leido[f"importancia_{q}"]
        importancia[q] = {parte: float(bien[k].mean() - I[j].mean()) for j, parte in enumerate(PARTES)}
    return {"top1": float(bien.mean()), "diferencia": float(bien.mean() - bien_base.mean()),
            "diferencia_por_persona": {q: float(bien[persona == q].mean() - bien_base[persona == q].mean())
                                       for q in sorted(set(persona))},
            "prueba_por_celdas": prueba_por_celdas(bien_base, bien, persona, leido["y"]),
            "top1_glosas_del_cicese": float(bien[en_cicese].mean()), "top1_otras_glosas": float(bien[~en_cicese].mean()),
            "glosas_del_cicese": sorted(set(glosas[leido["y"][en_cicese]])),
            "top1_dataset_propio_anterior": float(np.mean(leido["P_anterior"].argmax(1) == leido["y_anterior"])),
            "caida_al_revolver": importancia}


def decidir():
    if SALIDA.exists() and "decision" in json.loads(SALIDA.read_text()):
        raise SystemExit("la decisión ya se tomó; no se repite")
    base, cicese = leer("base", WEBCAM), leer("cicese", WEBCAM)
    assert np.array_equal(base["y"], cicese["y"]) and np.array_equal(base["persona"], cicese["persona"])
    webcam = {"base": resumen_webcam(base, base), "cicese": resumen_webcam(cicese, base)}
    uaemex_base = top1_uaemex_base(SELECCION)
    uaemex_cicese = {p: float(np.mean(leer("cicese", p)["P"].argmax(1) == leer("cicese", p)["y"])) for p in SELECCION}
    diferencia_uaemex = float(np.mean(list(uaemex_cicese.values())) - np.mean(list(uaemex_base.values())))
    w = webcam["cicese"]
    pasa = bool(w["diferencia"] >= MEJORA_WEBCAM - 1e-9 and min(w["diferencia_por_persona"].values()) >= -1e-9
                and w["prueba_por_celdas"]["p"] < P_MAXIMA and diferencia_uaemex >= -TOLERANCIA_UAEMEX - 1e-9)
    guardar_clave(SALIDA, "decision", {
        "protocolo": __doc__.split("PROTOCOLO")[1].split("Uso (")[0].strip(),
        "validacion": "sesiones de T5 de p1 (2026-12-05) y p2 (2026-12-06), 220 señas",
        "reservado_para_la_prueba_final": ["sesión p4 (2026-12-03)", "uaemex-10", "uaemex-11"],
        "mejora_webcam": MEJORA_WEBCAM, "p_maxima": P_MAXIMA, "tolerancia_uaemex": TOLERANCIA_UAEMEX,
        "webcam": webcam,
        "uaemex": {"base": uaemex_base, "cicese": uaemex_cicese, "diferencia": diferencia_uaemex},
        "cicese_pasa": pasa})
    for v, r in webcam.items():
        c = r["prueba_por_celdas"]
        print(f"{v:6s} validación {r['top1']:.3f} (Δ {r['diferencia']:+.3f}; por persona "
              f"{', '.join(f'{d:+.3f}' for d in r['diferencia_por_persona'].values())}; celdas "
              f"{c['celdas_que_mejoran']}↑ {c['celdas_que_empeoran']}↓ p {c['p']:.3g})  glosas del CICESE "
              f"{r['top1_glosas_del_cicese']:.3f}, otras {r['top1_otras_glosas']:.3f}, propio anterior "
              f"{r['top1_dataset_propio_anterior']:.3f}")
    print(f"UAEMex 01–06: base {np.mean(list(uaemex_base.values())):.3f}, cicese {np.mean(list(uaemex_cicese.values())):.3f}"
          f" (Δ {diferencia_uaemex:+.4f})")
    print("CICESE", "PASA: se agrega al entrenamiento" if pasa else "NO PASA: no se agrega")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    e = sub.add_parser("entrenar")
    e.add_argument("--procesos", type=int, default=PROCESOS)
    sub.add_parser("decidir")
    args = ap.parse_args()
    if args.orden == "entrenar":
        entrenar(args.procesos)
    else:
        decidir()


if __name__ == "__main__":
    main()
