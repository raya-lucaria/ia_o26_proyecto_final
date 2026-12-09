"""P13 (N15) · ¿Que la red use el lugar y el movimiento la hace acertar más?

Contexto (N8): revolver el movimiento de la muñeca casi no cambia el top-1 del modelo de la página,
ni en UAEMex (resultados/importancia_entradas.json) ni en el dataset propio de webcam
(resultados/importancia_entradas_pagina.json); revolver la forma de la mano lo tumba. Las señas de
partes de la cara se aciertan 0.08 (resultados/errores_por_glosa.json). Y al preparar P13 se vio que
en UAEMex MediaPipe ve el cuerpo en ~30 % de las fotos y a veces pone la nariz en el pecho, mientras
que en ITESO y en el dataset propio la nariz sale siempre en su lugar: en UAEMex el lugar viene
mal medido, y la nariz no se puede evaluar ahí. Dos ideas, apagadas por omisión en el código:
- A «cara y movimiento»: la entrada lleva la nariz (x, y y si es creíble; secuencia(..., nariz=True))
  y cada miembro agrega, por mano, la muñeca respecto a la nariz y su velocidad
  (secuencias.con_cara_y_movimiento). Cambia lo que recibe la red: si se adopta, hay que pasarlo a
  la página (web/secuencias.js y web/gru.js, con su paridad) antes de exportar.
- B «tapar la forma»: un aumento que, con probabilidad TAPAR, cambia los puntos de las manos de una
  seña por la mano media (aumento.tapar_forma), en todos los miembros. Solo cambia el entrenamiento.

PROTOCOLO (fijado antes de entrenar; no se cambia después de ver resultados):
- Receta: la de la página (modelos.MODELO_PAGINA: 6 GRU, 3 TCN y la cabeza lineal, 3 extracciones
  de UAEMex). Cada variante cambia SOLO su idea; base es la receta tal cual.
- Webcam (decide): cada variante se entrena con UAEMex 01–09 e ITESO, como el modelo de la página, y
  se prueba en el dataset propio (p1 y p2, webcam, nunca usado para entrenar), top-1 entre todas
  las glosas. base se entrena igual (debe dar casi lo mismo que modelos/palabras.json).
- UAEMex (guarda): pliegues 01–06 sin ITESO, cada uno entrenado con las otras personas de 01–09 (como
  P9); base es el candidato de P9 (datos/p9_confirmacion_cache; la simulación en vivo comprobó que
  este código lo reproduce).
- REGLA: una variante PASA si (a) en el dataset propio su top-1 sube al menos MEJORA_WEBCAM (0.02)
  contra base, ninguna de las dos personas baja, y la prueba de signos permutados sobre las celdas
  persona × glosa da p < 0.05 (prueba_por_celdas); y (b) en UAEMex 01–06 su top-1 medio no baja
  más de TOLERANCIA_UAEMEX (0.005) contra base.
  Cambio del 2026-12-04, antes de ver ningún resultado (el entrenamiento estaba corriendo y no
  había terminado ningún pliegue): la primera versión pedía McNemar p < 0.05 sobre las 500 señas,
  como N14. La revisión mostró que no son independientes: son 50 celdas (persona, glosa) de 10
  repeticiones grabadas seguidas, y con eso una sola celda que cambia (10 señas, justo el +0.02)
  ya daba p < 0.001; dos modelos que solo difieren en la semilla de una TCN pasaban la regla.
  McNemar se sigue reportando, pero no decide.
- Se entrenan A y B; AB (las dos juntas) solo si las dos pasan. Gana la que pase con mayor top-1 en
  el dataset propio; si ninguna pasa, no se adopta nada y se reporta igual.
- CONFIRMACIÓN, una sola vez: la ganadora en UAEMex 07–09 con la guarda (b). Antes de exportarla a la
  página, además, se repite (a) con las sesiones de T5 grabadas después de hoy, que nadie ha visto.
- DIAGNÓSTICO (no decide): la importancia por permutación (importancia_entradas: movimiento,
  trayectoria, lugar, forma, orientación) en el dataset propio, con REPETICIONES permutaciones fijas
  por persona e iguales para todas las variantes. Se espera que A y B suban la caída por revolver
  el movimiento; si una variante gana sin usarlo más, se dice.
- uaemex-10 y 11 no se cargan.

Uso (desde estudiantes/lsm_manos; 3 entrenamientos a la vez, ~1.5 h para base, A y B):
    python -m lsm.palabras.experimentos.p13_lugar_movimiento entrenar base A B
    python -m lsm.palabras.experimentos.p13_lugar_movimiento seleccionar
    python -m lsm.palabras.experimentos.p13_lugar_movimiento entrenar AB      # solo si lo pide la selección
    python -m lsm.palabras.experimentos.p13_lugar_movimiento confirmar
"""

import argparse
import json
import time
from dataclasses import replace
from functools import cache, partial
from math import comb
from pathlib import Path

import numpy as np

from .. import importancia_entradas as imp
from ..modelos import MIEMBROS_PAGINA, ModeloEnsamble, ModeloExtracciones, softmax_filas
from .comun import evaluar, guardar_clave, preparar
from .p9_confirmacion import CONFIRMACION, RECORTES, SALIDA as SALIDA_P9, SELECCION, UAEMEX, log_p

ITESO = Path("datos/secuencias_iteso.npz")
PROPIOS = Path("datos/secuencias_propias.npz")
CACHE = Path("datos/p13_cache")
SALIDA = Path("resultados/p13_lugar_movimiento.json")
TAPAR = 0.25
MEJORA_WEBCAM = 0.02
P_MAXIMA = 0.05
VOLTEOS = 100_000  # permutaciones de signos de la prueba por celdas
TOLERANCIA_UAEMEX = 0.005
REPETICIONES = 3
PARTES = ("movimiento", "trayectoria", "lugar", "forma", "orientacion")
PROCESOS = 3  # cada proceso carga los datos completos; con 8 GB no conviene más
VARIANTES = {
    "base": {},
    "A": {"cara_movimiento": True},
    "B": {"tapar": TAPAR},
    "AB": {"cara_movimiento": True, "tapar": TAPAR},
}
WEBCAM = "propios"


def con_nariz(variante):
    return bool(VARIANTES[variante].get("cara_movimiento"))


def miembros(variante):
    """MIEMBROS_PAGINA con los cambios de la variante en la configuración de cada miembro."""
    cambios = VARIANTES[variante]
    return tuple((partial(fabrica.func, replace(fabrica.args[0], **cambios)), peso) for fabrica, peso in MIEMBROS_PAGINA)


def modelo(variante):
    return ModeloExtracciones(partial(ModeloEnsamble, miembros(variante)))


@cache
def datos_todos(nariz):
    """UAEMex (3 extracciones), ITESO y el dataset propio, sin las personas de prueba: (X, y, persona,
    dataset, glosas)."""
    datos, y, glosas, _ = preparar([UAEMEX, ITESO, PROPIOS], recortes=RECORTES, nariz=nariz)
    return datos.X, y, datos.persona, datos.dataset, glosas


@cache
def datos_uaemex(nariz):
    """(X, y, persona) de UAEMex sin las personas de prueba (los pliegues de P9)."""
    datos, y, _, _ = preparar([UAEMEX], recortes=RECORTES, nariz=nariz)
    return datos.X, y, datos.persona


def permutacion_fija(persona, repeticion, n):
    """La misma «otra seña» para todas las variantes (depende solo de la persona y la repetición)."""
    semilla = sum(ord(c) * 31 ** k for k, c in enumerate(persona)) % 100_000
    return imp.otra_sena(n, np.random.default_rng(1000 * semilla + repeticion))


def archivo(variante, pliegue):
    return CACHE / variante / f"{pliegue}.npz"


def _pliegue(tarea):
    """Entrena la variante en un pliegue: WEBCAM (UAEMex + ITESO → dataset propio, con la importancia
    por permutación por persona) o una persona de UAEMex (las otras de 01–09 → esa persona)."""
    variante, pliegue = tarea
    inicio = time.time()
    if pliegue == WEBCAM:
        X, y, quien, dataset, glosas = datos_todos(con_nariz(variante))
        prueba = dataset == "propio"
        m = modelo(variante).ajustar(X[~prueba], y[~prueba], len(glosas), persona=quien[~prueba])
        Xp, yp, personas = X[prueba], y[prueba], quien[prueba]
        P = m.probabilidades(Xp)
        por_persona = {}
        for persona in sorted(set(personas)):
            k = personas == persona
            por_persona[persona] = np.array([[np.mean(m.probabilidades(imp.permutar(Xp[k], permutacion_fija(persona, r, k.sum()),
                                                                                  parte)).argmax(axis=1) == yp[k])
                                              for r in range(REPETICIONES)] for parte in PARTES])
        salida = {"P": P.astype(np.float32), "y": yp, "persona": personas.astype(str),
                  **{f"importancia_{p}": v for p, v in por_persona.items()}}
    else:
        X, y, quien = datos_uaemex(con_nariz(variante))
        fuera = quien == pliegue
        m = modelo(variante).ajustar(X[~fuera], y[~fuera], int(y.max()) + 1, persona=quien[~fuera])
        salida = {"P": m.probabilidades(X[fuera]).astype(np.float32), "y": y[fuera]}
    return archivo(variante, pliegue), salida, time.time() - inicio


def tareas_de(variantes, uaemex):
    """WEBCAM para todas (base incluida); los pliegues de UAEMex solo para las variantes (base = P9)."""
    tareas = [(v, WEBCAM) for v in variantes]
    tareas += [(v, p) for v in variantes if v != "base" for p in uaemex]
    return [t for t in tareas if not archivo(*t).exists()]


def entrenar(variantes, uaemex=SELECCION, procesos=PROCESOS):
    from .comun import entrenar_en_procesos
    entrenar_en_procesos(_pliegue, tareas_de(variantes, uaemex), procesos)


# ---------------------------------------------------------------- comparación

def mcnemar(antes, despues):
    """(mejoran, empeoran, p de dos colas binomial exacta) sobre los pares discordantes."""
    mejoran = int(np.sum(~antes & despues))
    empeoran = int(np.sum(antes & ~despues))
    n = mejoran + empeoran
    if n == 0:
        return mejoran, empeoran, 1.0
    cola = sum(comb(n, i) for i in range(min(mejoran, empeoran) + 1)) / 2 ** n
    return mejoran, empeoran, float(min(1.0, 2 * cola))


def prueba_por_celdas(bien_base, bien, persona, glosa, volteos=VOLTEOS, semilla=0):
    """Prueba de signos permutados, de dos colas, sobre la diferencia media de acierto por celda
    (persona, glosa): cada celda junta las repeticiones de una glosa de una persona, que no son
    independientes entre sí. Bajo la hipótesis nula cada celda puede cambiar de signo."""
    celdas = sorted(set(zip(persona, glosa)))
    d = np.array([np.mean(bien[(persona == p) & (glosa == g)]) - np.mean(bien_base[(persona == p) & (glosa == g)])
                  for p, g in celdas])
    medida = abs(d.mean())
    signos = np.random.default_rng(semilla).choice([-1.0, 1.0], size=(volteos, len(d)))
    al_azar = np.abs((signos * d).mean(axis=1))
    p = (1 + int(np.sum(al_azar >= medida - 1e-12))) / (1 + volteos)
    return {"celdas": len(d), "celdas_que_mejoran": int(np.sum(d > 0)), "celdas_que_empeoran": int(np.sum(d < 0)),
            "diferencia_media": float(d.mean()), "p": float(p)}


def leer_webcam(variante):
    if not archivo(variante, WEBCAM).exists():
        return None
    with np.load(archivo(variante, WEBCAM)) as z:
        return {k: z[k] for k in z.files}


def top1_uaemex(variante, pliegues):
    """{persona: top-1} de la variante en esos pliegues de UAEMex (base: el candidato de P9), o None."""
    if variante == "base":
        pesos = [tuple(t) for t in json.loads(SALIDA_P9.read_text())["candidato_congelado"]["pesos"]]
        _, y, quien = datos_uaemex(False)
        return {p: float(np.mean(softmax_filas(sum(w * log_p(m, e, p) for m, e, w in pesos)).argmax(1) == y[quien == p]))
                for p in pliegues}
    if not all(archivo(variante, p).exists() for p in pliegues):
        return None
    salida = {}
    for p in pliegues:
        with np.load(archivo(variante, p)) as z:
            salida[p] = float(np.mean(z["P"].argmax(1) == z["y"]))
    return salida


def importancia_webcam(leido):
    """Por persona y parte: top-1 normal, top-1 tras revolver (media de las repeticiones) y su caída."""
    r = {}
    for persona in sorted(set(leido["persona"])):
        k = leido["persona"] == persona
        normal = float(np.mean(leido["P"][k].argmax(1) == leido["y"][k]))
        I = leido[f"importancia_{persona}"]
        r[persona] = {"top1": normal, **{parte: {"top1": float(I[j].mean()), "caida": float(normal - I[j].mean())}
                                         for j, parte in enumerate(PARTES)}}
    return r


def evaluar_variante(variante, base_webcam, base_uaemex, pliegues):
    leido = leer_webcam(variante)
    uaemex = top1_uaemex(variante, pliegues)
    if leido is None or uaemex is None:
        return None
    bien_base = base_webcam["P"].argmax(1) == base_webcam["y"]
    bien = leido["P"].argmax(1) == leido["y"]
    assert np.array_equal(leido["y"], base_webcam["y"]), "las señas del dataset propio no coinciden con base"
    mejoran, empeoran, p = mcnemar(bien_base, bien)
    personas = leido["persona"]
    celdas = prueba_por_celdas(bien_base, bien, personas, leido["y"])
    por_persona = {q: float(bien[personas == q].mean() - bien_base[personas == q].mean()) for q in sorted(set(personas))}
    webcam = {"top1": float(bien.mean()), "diferencia": float(bien.mean() - bien_base.mean()),
              "diferencia_por_persona": por_persona, "prueba_por_celdas": celdas,
              "mcnemar_solo_informativo": {"mejoran": mejoran, "empeoran": empeoran, "p": p}}
    diferencia_uaemex = float(np.mean(list(uaemex.values())) - np.mean(list(base_uaemex.values())))
    r = {"webcam": webcam, "uaemex": {"por_persona": uaemex, "top1_medio": float(np.mean(list(uaemex.values()))),
                                      "diferencia": diferencia_uaemex},
         "importancia_webcam": importancia_webcam(leido)}
    if variante != "base":
        r["pasa"] = bool(webcam["diferencia"] >= MEJORA_WEBCAM - 1e-9 and min(por_persona.values()) >= -1e-9
                         and celdas["p"] < P_MAXIMA and diferencia_uaemex >= -TOLERANCIA_UAEMEX - 1e-9)
    return r


def igual_que_la_pagina(base_webcam, ruta=Path("modelos/palabras.json")):
    """Fracción de señas del dataset propio en que base elige lo mismo que el modelo publicado
    (debería ser casi 1: misma receta y mismos datos; el publicado va en float16), o None."""
    if not ruta.exists():
        return None
    from ..pagina import probabilidades
    X, _, _, dataset, _ = datos_todos(False)
    P = probabilidades(json.loads(ruta.read_text()), X[dataset == "propio"])
    _, _, _, _, glosas = datos_todos(False)
    pagina = np.array(json.loads(ruta.read_text())["glosas"])[P.argmax(1)]
    return float(np.mean(pagina == np.array(glosas)[base_webcam["P"].argmax(1)]))


def seleccionar():
    datos = json.loads(SALIDA.read_text()) if SALIDA.exists() else {}
    if "confirmacion" in datos:
        raise SystemExit("la confirmación ya se hizo: la selección no se vuelve a correr")
    base_webcam = leer_webcam("base")
    if base_webcam is None:
        raise SystemExit("falta entrenar base en el dataset propio")
    base_uaemex = top1_uaemex("base", SELECCION)
    resultados = {"base": evaluar_variante("base", base_webcam, base_uaemex, SELECCION)}
    resultados["base"]["igual_que_la_pagina"] = igual_que_la_pagina(base_webcam)
    for v in ("A", "B", "AB"):
        r = evaluar_variante(v, base_webcam, base_uaemex, SELECCION)
        if r is not None:
            resultados[v] = r
    for v, r in resultados.items():
        w, u = r["webcam"], r["uaemex"]
        mov = np.mean([x["movimiento"]["caida"] for x in r["importancia_webcam"].values()])
        c = w["prueba_por_celdas"]
        print(f"{v:5s} webcam {w['top1']:.3f} (Δ {w['diferencia']:+.3f}, por persona "
              f"{', '.join(f'{d:+.3f}' for d in w['diferencia_por_persona'].values())}, celdas {c['celdas_que_mejoran']}↑ "
              f"{c['celdas_que_empeoran']}↓ p {c['p']:.3g})"
              f"  UAEMex 01–06 {u['top1_medio']:.3f} (Δ {u['diferencia']:+.4f})  caída por movimiento {mov:+.3f}"
              + (f"  pasa {r['pasa']}" if "pasa" in r else ""))
    if not {"A", "B"} <= set(resultados):
        raise SystemExit("faltan A o B: la regla las compara a las dos antes de elegir")
    pasan = [v for v in ("A", "B", "AB") if resultados.get(v, {}).get("pasa")]
    falta_ab = "A" in pasan and "B" in pasan and "AB" not in resultados
    ganadora = None if falta_ab or not pasan else max(pasan, key=lambda v: resultados[v]["webcam"]["top1"])
    if falta_ab:
        print("pasan A y B: la regla pide entrenar AB antes de elegir (entrenar AB y volver a seleccionar)")
    guardar_clave(SALIDA, "seleccion", {
        "protocolo": __doc__.split("PROTOCOLO")[1].split("Uso (")[0].strip(),
        "uaemex": list(SELECCION), "webcam": "dataset propio (p1, p2)", "nunca_cargadas": ["uaemex-10", "uaemex-11"],
        "mejora_webcam": MEJORA_WEBCAM, "p_maxima": P_MAXIMA, "volteos": VOLTEOS, "tolerancia_uaemex": TOLERANCIA_UAEMEX, "tapar": TAPAR,
        "repeticiones_importancia": REPETICIONES, "variantes": resultados, "pendiente_ab": falta_ab, "ganadora": ganadora})
    print("ganadora:", ganadora)


def confirmar():
    datos = json.loads(SALIDA.read_text())
    if "confirmacion" in datos:
        raise SystemExit("la confirmación ya se hizo; no se repite")
    ganadora = datos["seleccion"]["ganadora"]
    if ganadora is None:
        raise SystemExit("ninguna variante pasó la selección: no hay nada que confirmar")
    from .comun import entrenar_en_procesos
    entrenar_en_procesos(_pliegue, [(ganadora, p) for p in CONFIRMACION if not archivo(ganadora, p).exists()], PROCESOS)
    base, gana = top1_uaemex("base", CONFIRMACION), top1_uaemex(ganadora, CONFIRMACION)
    diferencia = float(np.mean(list(gana.values())) - np.mean(list(base.values())))
    adoptada = diferencia >= -TOLERANCIA_UAEMEX
    guardar_clave(SALIDA, "confirmacion", {
        "criterio": f"en UAEMex 07–09 el top-1 medio no baja más de {TOLERANCIA_UAEMEX} contra base (el candidato de P9)",
        "ganadora": ganadora, "base": base, ganadora: gana, "diferencia": diferencia, "adoptada": bool(adoptada),
        "falta": "repetir la parte de webcam con las sesiones de T5 grabadas después del 2026-12-04 antes de exportar"})
    print(f"{ganadora}: Δ UAEMex 07–09 {diferencia:+.4f} →", "CONFIRMADA" if adoptada else "NO CONFIRMADA")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    e = sub.add_parser("entrenar")
    e.add_argument("variantes", nargs="+", choices=list(VARIANTES))
    e.add_argument("--procesos", type=int, default=PROCESOS)
    sub.add_parser("seleccionar")
    sub.add_parser("confirmar")
    args = ap.parse_args()
    if args.orden == "entrenar":
        if "AB" in args.variantes:
            sel = json.loads(SALIDA.read_text()).get("seleccion", {}) if SALIDA.exists() else {}
            if not sel.get("pendiente_ab"):
                raise SystemExit("AB solo se entrena si A y B pasan la selección (ver el protocolo)")
        entrenar(args.variantes, SELECCION, args.procesos)
    elif args.orden == "seleccionar":
        seleccionar()
    else:
        confirmar()


if __name__ == "__main__":
    main()
