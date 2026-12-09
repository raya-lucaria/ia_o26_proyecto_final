"""P15 · ¿Entrenar también con el canal de enseñanza de LSM mejora el reconocimiento con webcam?

Contexto: el canal (alias B, autorizado por su dueña; docs/DATOS.md, P5) da 268 señas de 173 glosas
cortadas a mano y revisadas una por una en video, de una sola persona y casi siempre una repetición por
seña (ADIOS y BIEN tienen ~20). Trae ejemplos de las 11 glosas de la validación (NOS-VEMOS 8, GRACIAS 6,
las demás 1–2). P14 aprobó el CICESE, así que la receta de hoy entrena con UAEMex 01–09, ITESO y CICESE.

DATOS DE VALIDACIÓN Y DE PRUEBA (los mismos de P14, decidido el 2026-12-06 con el equipo):
- Validación (decide): las sesiones de T5 de p1 (2026-12-05) y p2 (2026-12-06): 11 glosas ×
  10 repeticiones × 2 personas = 220 señas en datos/secuencias_t5_validacion.npz. Ya decidieron P14:
  reusar la validación es normal, pero cada decisión la «gasta» un poco y se dice en el reporte.
- Prueba final (NO se usa aquí): todas las sesiones p4 de Alexis y uaemex-10 y 11 (B1), hasta que el
  modelo quede congelado al final del proyecto.

PROTOCOLO (fijado el 2026-12-07 antes de entrenar y aprobado por el equipo; no se cambia después):
- Receta: la de la página (modelos.MODELO_PAGINA), sin cambios. base es la variante «cicese» de P14
  (UAEMex 01–09 con 3 extracciones, ITESO y CICESE), ya entrenada: se leen sus resultados guardados
  (datos/p14_cache/cicese) y se comprueba que la lista de glosas y las etiquetas sean idénticas.
  canal entrena con lo mismo más las señas del canal cuya glosa ya está en la red (todas menos ESTAR,
  que sería una clase nueva, como en P14).
- Webcam (decide): top-1 entre todas las glosas en la validación. canal PASA si (a) sube al menos
  MEJORA_WEBCAM (0.02), (b) ninguna de las dos personas baja y (c) la prueba de signos permutados sobre
  las celdas persona × glosa (comun.prueba_por_celdas) da p < P_MAXIMA (0.05); y además
- UAEMex (guarda): en los pliegues 01–06 (cada uno entrenado con las otras personas de 01–09), canal
  entrena también con el CICESE y con las señas del canal de glosas de UAEMex, y su top-1 medio no baja
  más de TOLERANCIA_UAEMEX (0.012, ~2 desviaciones del ruido entre entrenamientos, como P14) contra la
  variante «cicese» de P14 en los mismos pliegues.
- Con dos personas la prueba tiene poca potencia: si canal no pasa, se reporta como «no se demostró
  que ayude», no como «no ayuda».
- Si pasa, el modelo de la página se reentrena con el canal; la prueba final se corre una sola vez al
  final, con el modelo congelado.
- DIAGNÓSTICO (no decide): top-1 en las glosas de la validación con 3 o más señas del canal (NOS-VEMOS
  y GRACIAS) y en las otras 9; top-1 en el dataset propio anterior (ya usado en P12 y P13); y la caída
  al revolver el movimiento, la trayectoria, la forma y la orientación (importancia_entradas), con las
  mismas permutaciones fijas de P14.

Uso (desde estudiantes/lsm_manos; solo se entrena la variante canal: ~40 min con 3 procesos):
    python -m lsm.palabras.experimentos.p15_canal entrenar
    python -m lsm.palabras.experimentos.p15_canal decidir
"""

import argparse
import json
import time
from functools import cache
from pathlib import Path

import numpy as np

from ..conjunto import cargar, personas_de_prueba
from ..modelos import MODELO_PAGINA
from ..secuencias import T
from .comun import entrenar_en_procesos, guardar_clave, prueba_por_celdas
from .p9_confirmacion import RECORTES, SELECCION, UAEMEX
from .p14_cicese import (CICESE, ITESO, PARTES, PROPIOS_ANTERIOR, REPETICIONES, VALIDACION, WEBCAM,
                         imp, permutacion_fija, sesiones_de_validacion)

CANAL = Path("datos/secuencias_canal.npz")
BASE = Path("datos/p14_cache/cicese")  # la variante «cicese» de P14 = la receta de hoy
CACHE = Path("datos/p15_cache/canal")
SALIDA = Path("resultados/p15_canal.json")
MEJORA_WEBCAM = 0.02
P_MAXIMA = 0.05
TOLERANCIA_UAEMEX = 0.012
PROCESOS = 3
MUCHAS_DEL_CANAL = 3  # diagnóstico: glosas de la validación con al menos estas señas del canal


def leer_npz(ruta):
    with np.load(ruta) as z:
        return {k: z[k] for k in z.files}


def preparar_con_glosas(rutas, glosas):
    """Como comun.preparar, pero con la lista de glosas fija (la de la base): se quitan las señas del canal
    de glosas que no están en ella. Devuelve (datos, y, quitadas)."""
    datos = cargar(rutas, T, RECORTES)
    fuera_de_la_red = (datos.dataset == "canal") & ~np.isin(datos.glosa, list(glosas))
    quitadas = sorted(set(datos.glosa[fuera_de_la_red]))
    datos = datos.filtrar(~np.isin(datos.persona, list(personas_de_prueba(datos.persona))) & ~fuera_de_la_red)
    assert sorted(set(datos.glosa)) == list(glosas), "la lista de glosas no es la de la base: no se puede comparar"
    indice = {g: k for k, g in enumerate(glosas)}
    return datos, np.array([indice[g] for g in datos.glosa]), quitadas


@cache
def glosas_webcam():
    return [str(g) for g in leer_npz(BASE / f"{WEBCAM}.npz")["glosas"]]


@cache
def glosas_uaemex():
    datos = cargar([UAEMEX], T, RECORTES)
    datos = datos.filtrar(~np.isin(datos.persona, list(personas_de_prueba(datos.persona))))
    return sorted(set(datos.glosa))


@cache
def datos_webcam():
    return preparar_con_glosas([UAEMEX, ITESO, CICESE, CANAL, VALIDACION, PROPIOS_ANTERIOR], glosas_webcam())


@cache
def datos_guarda():
    return preparar_con_glosas([UAEMEX, CICESE, CANAL], glosas_uaemex())


def archivo(pliegue):
    return CACHE / f"{pliegue}.npz"


def _pliegue(pliegue):
    inicio = time.time()
    if pliegue == WEBCAM:
        datos, y, _ = datos_webcam()
        X, quien, dataset, ident = datos.X, datos.persona, datos.dataset, datos.ident
        entrena = np.isin(dataset, ["uaemex", "iteso", "cicese", "canal"])
        m = MODELO_PAGINA().ajustar(X[entrena], y[entrena], len(glosas_webcam()), persona=quien[entrena])
        validacion = np.isin(ident.astype(str), list(sesiones_de_validacion())) & (dataset == "propio")
        anterior = (dataset == "propio") & ~validacion
        salida = {"P": m.probabilidades(X[validacion]).astype(np.float32), "y": y[validacion],
                  "persona": quien[validacion].astype(str), "glosas": np.array(glosas_webcam()),
                  "P_anterior": m.probabilidades(X[anterior]).astype(np.float32), "y_anterior": y[anterior]}
        Xv, yv, pv = X[validacion], y[validacion], quien[validacion]
        for persona in sorted(set(pv)):
            k = pv == persona
            salida[f"importancia_{persona}"] = np.array(
                [[np.mean(m.probabilidades(imp.permutar(Xv[k], permutacion_fija(persona, r, k.sum()), parte)).argmax(1)
                          == yv[k]) for r in range(REPETICIONES)] for parte in PARTES])
    else:
        datos, y, _ = datos_guarda()
        X, quien, dataset = datos.X, datos.persona, datos.dataset
        fuera = (dataset == "uaemex") & (quien == pliegue)
        entrena = ((dataset == "uaemex") & ~fuera) | np.isin(dataset, ["cicese", "canal"])
        m = MODELO_PAGINA().ajustar(X[entrena], y[entrena], len(glosas_uaemex()), persona=quien[entrena])
        salida = {"P": m.probabilidades(X[fuera]).astype(np.float32), "y": y[fuera]}
    return archivo(pliegue), salida, time.time() - inicio


def comprobar_base():
    """Antes de entrenar: la base existe y sus etiquetas son las que se van a usar."""
    faltan = [p for p in [WEBCAM, *SELECCION] if not (BASE / f"{p}.npz").exists()]
    assert not faltan, f"faltan resultados de P14 en {BASE}: {faltan}"
    datos, y, quitadas = datos_webcam()
    validacion = np.isin(datos.ident.astype(str), list(sesiones_de_validacion())) & (datos.dataset == "propio")
    base = leer_npz(BASE / f"{WEBCAM}.npz")
    assert np.array_equal(base["y"], y[validacion]), "la validación no coincide con la de P14"
    for p in SELECCION:
        d, yg, _ = datos_guarda()
        assert np.array_equal(leer_npz(BASE / f"{p}.npz")["y"], yg[(d.dataset == "uaemex") & (d.persona == p)]), p
    n = int((datos.dataset == "canal").sum())
    print(f"base de P14 comprobada; señas del canal que entran: {n}; glosas que quedan fuera: {quitadas}")


def tareas():
    return [p for p in [WEBCAM, *SELECCION] if not archivo(p).exists()]


def entrenar(procesos=PROCESOS):
    comprobar_base()
    entrenar_en_procesos(_pliegue, tareas(), procesos)


# ---------------------------------------------------------------- decisión

def resumen_webcam(leido, base, muchas):
    bien, bien_base = leido["P"].argmax(1) == leido["y"], base["P"].argmax(1) == base["y"]
    persona, glosas = leido["persona"], leido["glosas"]
    con_muchas = np.isin(glosas[leido["y"]], muchas)
    importancia = {}
    for q in sorted(set(persona)):
        k = persona == q
        I = leido[f"importancia_{q}"]
        importancia[q] = {parte: float(bien[k].mean() - I[j].mean()) for j, parte in enumerate(PARTES)}
    return {"top1": float(bien.mean()), "diferencia": float(bien.mean() - bien_base.mean()),
            "diferencia_por_persona": {q: float(bien[persona == q].mean() - bien_base[persona == q].mean())
                                       for q in sorted(set(persona))},
            "prueba_por_celdas": prueba_por_celdas(bien_base, bien, persona, leido["y"]),
            "top1_glosas_con_muchas_del_canal": float(bien[con_muchas].mean()),
            "top1_otras_glosas": float(bien[~con_muchas].mean()),
            "top1_dataset_propio_anterior": float(np.mean(leido["P_anterior"].argmax(1) == leido["y_anterior"])),
            "caida_al_revolver": importancia}


def decidir():
    if SALIDA.exists() and "decision" in json.loads(SALIDA.read_text()):
        raise SystemExit("la decisión ya se tomó; no se repite")
    base, canal = leer_npz(BASE / f"{WEBCAM}.npz"), leer_npz(archivo(WEBCAM))
    assert np.array_equal(base["y"], canal["y"]) and np.array_equal(base["persona"], canal["persona"])
    datos, _, quitadas = datos_webcam()
    del_canal = datos.glosa[datos.dataset == "canal"]
    cuenta = {g: int((del_canal == g).sum()) for g in sorted(set(base["glosas"][base["y"]]))}
    muchas = sorted(g for g, n in cuenta.items() if n >= MUCHAS_DEL_CANAL)
    webcam = {"base": resumen_webcam(base, base, muchas), "canal": resumen_webcam(canal, base, muchas)}
    uaemex_base = {p: float(np.mean(leer_npz(BASE / f"{p}.npz")["P"].argmax(1) == leer_npz(BASE / f"{p}.npz")["y"]))
                   for p in SELECCION}
    uaemex_canal = {p: float(np.mean(leer_npz(archivo(p))["P"].argmax(1) == leer_npz(archivo(p))["y"])) for p in SELECCION}
    diferencia_uaemex = float(np.mean(list(uaemex_canal.values())) - np.mean(list(uaemex_base.values())))
    w = webcam["canal"]
    pasa = bool(w["diferencia"] >= MEJORA_WEBCAM - 1e-9 and min(w["diferencia_por_persona"].values()) >= -1e-9
                and w["prueba_por_celdas"]["p"] < P_MAXIMA and diferencia_uaemex >= -TOLERANCIA_UAEMEX - 1e-9)
    guardar_clave(SALIDA, "decision", {
        "protocolo": __doc__.split("PROTOCOLO")[1].split("Uso (")[0].strip(),
        "validacion": "sesiones de T5 de p1 (2026-12-05) y p2 (2026-12-06), 220 señas (ya decidieron P14)",
        "reservado_para_la_prueba_final": ["todas las sesiones p4", "uaemex-10", "uaemex-11"],
        "mejora_webcam": MEJORA_WEBCAM, "p_maxima": P_MAXIMA, "tolerancia_uaemex": TOLERANCIA_UAEMEX,
        "senas_del_canal_que_entrenan": int(len(del_canal)), "glosas_del_canal_fuera": quitadas,
        "senas_del_canal_por_glosa_de_la_validacion": cuenta, "glosas_con_muchas_del_canal": muchas,
        "webcam": webcam,
        "uaemex": {"base": uaemex_base, "canal": uaemex_canal, "diferencia": diferencia_uaemex},
        "canal_pasa": pasa})
    for v, r in webcam.items():
        c = r["prueba_por_celdas"]
        print(f"{v:6s} validación {r['top1']:.3f} (Δ {r['diferencia']:+.3f}; por persona "
              f"{', '.join(f'{d:+.3f}' for d in r['diferencia_por_persona'].values())}; celdas "
              f"{c['celdas_que_mejoran']}↑ {c['celdas_que_empeoran']}↓ p {c['p']:.3g})  glosas con muchas del canal "
              f"{r['top1_glosas_con_muchas_del_canal']:.3f}, otras {r['top1_otras_glosas']:.3f}, propio anterior "
              f"{r['top1_dataset_propio_anterior']:.3f}")
    print(f"UAEMex 01–06: base {np.mean(list(uaemex_base.values())):.3f}, canal {np.mean(list(uaemex_canal.values())):.3f}"
          f" (Δ {diferencia_uaemex:+.4f})")
    print("CANAL", "PASA: se agrega al entrenamiento" if pasa else "NO PASA: no se agrega")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    e = sub.add_parser("entrenar")
    e.add_argument("--procesos", type=int, default=PROCESOS)
    sub.add_parser("decidir")
    sub.add_parser("comprobar")
    args = ap.parse_args()
    if args.orden == "entrenar":
        entrenar(args.procesos)
    elif args.orden == "comprobar":
        comprobar_base()
    else:
        decidir()


if __name__ == "__main__":
    main()
