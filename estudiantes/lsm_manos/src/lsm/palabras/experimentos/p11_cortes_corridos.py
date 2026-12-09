"""P11 (N7) · ¿Entrenar con cortes corridos ayuda al ensamble de P9?

En vivo la página corta cada seña sola, y la simulación (resultados/simulacion_vivo.json)
mostró que sus cortes, aun con los mismos puntos, bajan el top-1 de 0.308 a 0.233: empiezan
o terminan uno o dos cuadros antes o después que el corte a mano del dataset. Idea: entrenar
cada miembro del ensamble con el aumento aumento.correr_cortes, que corre el inicio y el fin
de cada seña al azar, para que la red no dependa de un corte perfecto.

Protocolo (fijado antes de correr, igual que P10):
- La idea es UNA: los mismos 10 miembros de P9 (6 GRU, 3 TCN y la cabeza lineal), con los
  mismos pesos y semillas, entrenados con corrimiento = CORRIMIENTO. Nada más cambia.
- SELECCIÓN: solo pliegues uaemex-01 a 06 (en cada uno se entrena con las demás de 01–09),
  pareada por persona contra P9 congelado (resultados/p9_confirmacion.json).
- Regla (escrita antes de ver resultados): pasa si sube el top-1 medio al menos MEJORA_MINIMA
  y mejoran al menos 4 de las 6 personas. No se prueba ningún otro valor de corrimiento.
- CONFIRMACIÓN, solo si pasa: UNA vez en uaemex-07, 08 y 09; se adopta si el top-1 medio sube
  y mejoran al menos 2 de 3. Esas personas ya se usaron para confirmar P9 y en la simulación
  en vivo: no es una estimación limpia y el json lo declara.
- uaemex-10 y 11 nunca se cargan (comun.preparar las quita): son la prueba final (B1).

SEGUNDA MEDICIÓN, ROBUSTEZ (agregada el 2026-12-02 después de ver la selección, que no pasó;
la regla se fijó y se guardó en git antes de correrla):
- Por qué: la selección califica con las señas de la persona escondida cortadas a mano, así
  que no puede mostrar si el aumento ayuda con los cortes de la página. Su resultado no se
  cambia ni se borra.
- Qué: en los mismos pliegues 01–06, P9 y P9 con cortes corridos (reentrenados igual, con
  las mismas semillas) se califican con las señas de la persona escondida cortadas a mano y
  con CORTES_DE_PRUEBA: el inicio o el fin corridos 1 o 2 cuadros hacia afuera o hacia
  adentro (8 cortes; aumento.recortar, como remuestrea la página: sin redondear la
  presencia, así el corte exacto da la seña idéntica). La medida es el top-1 medio de esos 8.
- Regla (la misma de la selección): el aumento es más robusto si ese top-1 sube al menos
  MEJORA_MINIMA y mejoran al menos 4 de 6. No se confirma en 07–09: es una pregunta de
  diagnóstico, no cambia el modelo de la página por sí sola.

CORRIMIENTO: 2 cuadros sobre una seña mediana de UAEMex (13 cuadros, 12 intervalos) = 2/12
del largo, para el inicio y para el fin por separado.

Uso:
    python -m lsm.palabras.experimentos.p11_cortes_corridos entrenar [--pliegues seleccion|confirmacion]
    python -m lsm.palabras.experimentos.p11_cortes_corridos seleccionar
    python -m lsm.palabras.experimentos.p11_cortes_corridos confirmar
    python -m lsm.palabras.experimentos.p11_cortes_corridos entrenar-robustez
    python -m lsm.palabras.experimentos.p11_cortes_corridos robustez
Necesita datos/secuencias_uaemex.npz y datos/secuencias_uaemex_recortes.npz. Los miembros de
P9 se leen de datos/p9_confirmacion_cache si existen; si no, se entrenan igual que en P9.
"""

import argparse
import dataclasses
import json
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from ..aumento import recortar
from ..conjunto import EXTRACCIONES
from ..modelos import ModeloExtracciones, softmax_filas
from . import p9_confirmacion as p9
from .comun import entrenar_en_procesos, evaluar, guardar_clave, log_seguro, medias

SELECCION, CONFIRMACION = p9.SELECCION, p9.CONFIRMACION
CACHE = Path("datos/p11_cache")
CACHE_ROBUSTEZ = Path("datos/p11_robustez_cache")
SALIDA = Path("resultados/p11_cortes_corridos.json")
CORRIMIENTO = 2 / 12
MEJORA_MINIMA = 0.005
SUFIJO = "_corr"
UN_CUADRO = 1 / 12  # en fracciones del largo de una seña mediana de UAEMex (13 cuadros)
CORTES_DE_PRUEBA = tuple((k * UN_CUADRO, 0.0) for k in (-2, -1, 1, 2)) + tuple((0.0, k * UN_CUADRO)
                                                                              for k in (-2, -1, 1, 2))


@dataclass(frozen=True)
class MiembroCorrido:
    """Un miembro de P9 idéntico, salvo el aumento de cortes corridos."""
    base: str

    def modelo(self):
        modelo = p9.MIEMBROS[self.base].modelo()
        modelo.config = dataclasses.replace(modelo.config, corrimiento=CORRIMIENTO)
        return modelo


def receta_p9():
    """(pesos, miembros) del candidato congelado de P9."""
    congelado = json.loads(p9.SALIDA.read_text())["candidato_congelado"]
    return [tuple(t) for t in congelado["pesos"]], sorted(congelado["miembros"])


def receta_corrida():
    """Los mismos pesos de P9, cada miembro cambiado por su versión con cortes corridos."""
    pesos, _ = receta_p9()
    return [(m + SUFIJO, e, w) for m, e, w in pesos]


def archivo(nombre, persona):
    if nombre.endswith(SUFIJO):
        return CACHE / nombre / f"{persona}.npz"
    return p9.archivo(nombre, persona)


def _pliegue(tarea):
    """Entrena el miembro corrido sin la persona (las 3 extracciones juntas, como P9) y guarda
    log P de sus señas en cada extracción."""
    nombre, persona = tarea
    X, y, quien = p9.datos_uaemex()
    fuera = quien == persona
    inicio = time.time()
    miembro = MiembroCorrido(nombre.removesuffix(SUFIJO))
    envoltura = ModeloExtracciones(miembro.modelo).ajustar(X[~fuera], y[~fuera], int(y.max()) + 1,
                                                           persona=quien[~fuera])
    salida = {e: log_seguro(envoltura.modelo.probabilidades(X[fuera, k])).astype(np.float32)
              for k, e in enumerate(EXTRACCIONES)}
    return archivo(nombre, persona), salida, time.time() - inicio


def entrenar(pliegues, procesos):
    _, miembros = receta_p9()
    p9.entrenar(miembros, pliegues, procesos)  # la referencia: salta lo que ya esté en el caché de P9
    tareas = [(m + SUFIJO, p) for m in miembros for p in pliegues if not archivo(m + SUFIJO, p).exists()]
    entrenar_en_procesos(_pliegue, tareas, procesos)


# ---------------------------------------------------------------- robustez

def clave(corte):
    """Nombre de un corte de prueba en el caché: «exacto» o p. ej. «inicio-2», «fin+1»."""
    inicio, fin = corte
    if inicio == fin == 0:
        return "exacto"
    lado, valor = ("inicio", inicio) if inicio else ("fin", fin)
    return f"{lado}{round(valor / UN_CUADRO):+d}"


def archivo_robustez(nombre, persona):
    return CACHE_ROBUSTEZ / nombre / f"{persona}.npz"


def fabrica(nombre):
    return MiembroCorrido(nombre.removesuffix(SUFIJO)).modelo if nombre.endswith(SUFIJO) else p9.MIEMBROS[nombre].modelo


def _pliegue_robustez(tarea):
    """Entrena el miembro sin la persona y guarda log P de sus señas con cada corte de prueba
    (y el exacto), en cada extracción. Claves «extracción|corte»."""
    nombre, persona = tarea
    X, y, quien = p9.datos_uaemex()
    fuera = quien == persona
    inicio = time.time()
    envoltura = ModeloExtracciones(fabrica(nombre)).ajustar(X[~fuera], y[~fuera], int(y.max()) + 1,
                                                            persona=quien[~fuera])
    salida = {}
    for corte in ((0.0, 0.0),) + CORTES_DE_PRUEBA:
        for k, e in enumerate(EXTRACCIONES):
            Xc = np.stack([recortar(x, *corte) for x in X[fuera, k]])
            salida[f"{e}|{clave(corte)}"] = log_seguro(envoltura.modelo.probabilidades(Xc)).astype(np.float16)
    return archivo_robustez(nombre, persona), salida, time.time() - inicio


def entrenar_robustez(procesos):
    pesos_p9, _ = receta_p9()
    nombres = sorted({m for m, _, _ in pesos_p9 + receta_corrida()})
    tareas = [(n, p) for n in nombres for p in SELECCION if not archivo_robustez(n, p).exists()]
    entrenar_en_procesos(_pliegue_robustez, tareas, procesos)


def metricas_corte(pesos, pliegues, corte):
    y_de, K = p9.etiquetas(pliegues)
    resultado = {}
    for p in pliegues:
        logits = 0
        for m, e, w in pesos:
            with np.load(archivo_robustez(m, p)) as z:
                logits = logits + w * z[f"{e}|{clave(corte)}"].astype(float)
        resultado[p] = evaluar(softmax_filas(logits), y_de[p], K)
    return resultado


def media_de_cortes(por_corte):
    """{persona: métricas} promediando las métricas de los CORTES_DE_PRUEBA."""
    claves = [clave(c) for c in CORTES_DE_PRUEBA]
    personas = por_corte[claves[0]]
    return {p: {m: float(np.mean([por_corte[c][p][m] for c in claves])) for m in personas[p]} for p in personas}


def robustez():
    pliegues = list(SELECCION)
    pesos = {"p9": receta_p9()[0], "cortes_corridos": receta_corrida()}
    faltan = sorted({m for w in pesos.values() for m, _, _ in w for p in pliegues
                     if not archivo_robustez(m, p).exists()})
    if faltan:
        raise SystemExit(f"faltan miembros entrenados para la robustez: {faltan}")
    por_corte = {n: {clave(c): metricas_corte(w, pliegues, c) for c in ((0.0, 0.0),) + CORTES_DE_PRUEBA}
                 for n, w in pesos.items()}
    ref, nuevo = media_de_cortes(por_corte["p9"]), media_de_cortes(por_corte["cortes_corridos"])
    c = p9.comparacion(ref, nuevo)
    mas_robusto = c["diferencia_top1_media"] >= MEJORA_MINIMA and c["personas_que_mejoran"] >= 4
    resumen = {n: {k: round(medias(v)["top1"], 4) for k, v in pc.items()} for n, pc in por_corte.items()}
    print("top-1 medio por corte de prueba (01–06):")
    for k in resumen["p9"]:
        print(f"  {k:>9}: P9 {resumen['p9'][k]:.3f}   con cortes corridos {resumen['cortes_corridos'][k]:.3f}")
    print(f"media de los 8 cortes: P9 {medias(ref)['top1']:.3f} · con cortes corridos {medias(nuevo)['top1']:.3f} "
          f"({c['diferencia_top1_media']:+.3f}; mejoran {c['personas_que_mejoran']} de 6)")
    print("MÁS ROBUSTO según la regla" if mas_robusto else "NO es más robusto según la regla")
    guardar_clave(SALIDA, "robustez", {
        "por_que": "la selección califica con cortes a mano y no puede mostrar si el aumento ayuda con los cortes "
                   "de la página; esta medición se agregó después de ver la selección, con la regla fijada antes "
                   "de correrla, y no cambia el resultado de la selección",
        "cortes_de_prueba": [clave(c) for c in CORTES_DE_PRUEBA],
        "regla": f"más robusto si el top-1 medio de los 8 cortes sube ≥ {MEJORA_MINIMA} y mejoran ≥ 4 de 6 (01–06)",
        "pliegues": pliegues, "top1_por_corte": resumen,
        "p9_media_de_cortes": {"resumen": medias(ref), "por_persona": ref},
        "cortes_corridos_media_de_cortes": {"resumen": medias(nuevo), "por_persona": nuevo, "contra_p9": c},
        "mas_robusto": bool(mas_robusto)})


def metricas(pesos, pliegues):
    """{persona: top-1, top-5, F1} del ensamble softmax(Σ w log P) en cada pliegue."""
    y_de, K = p9.etiquetas(pliegues)
    resultado = {}
    for p in pliegues:
        logits = 0
        for m, e, w in pesos:
            with np.load(archivo(m, p)) as z:
                logits = logits + w * z[e].astype(float)
        resultado[p] = evaluar(softmax_filas(logits), y_de[p], K)
    return resultado


def faltantes(pesos, pliegues):
    return sorted({m for m, _, _ in pesos for p in pliegues if not archivo(m, p).exists()})


def comparar(pliegues):
    pesos_p9, _ = receta_p9()
    pesos_corr = receta_corrida()
    faltan = faltantes(pesos_p9 + pesos_corr, pliegues)
    if faltan:
        raise SystemExit(f"faltan miembros entrenados en {pliegues[0]}–{pliegues[-1]}: {faltan}")
    ref, nuevo = metricas(pesos_p9, pliegues), metricas(pesos_corr, pliegues)
    return ({"resumen": medias(ref), "por_persona": ref},
            {"resumen": medias(nuevo), "por_persona": nuevo, "contra_p9": p9.comparacion(ref, nuevo)})


def imprimir(referencia, corrida):
    c = corrida["contra_p9"]
    print(f"P9:              top-1 {referencia['resumen']['top1']:.3f}")
    print(f"cortes corridos: top-1 {corrida['resumen']['top1']:.3f}  "
          f"({c['diferencia_top1_media']:+.3f}; mejoran {c['personas_que_mejoran']} de {len(c['diferencias_top1'])})")
    for p, d in c["diferencias_top1"].items():
        print(f"  {p}: {d:+.3f}")


def protocolo():
    return {"corrimiento": CORRIMIENTO,
            "corrimiento_en_cuadros": "2 cuadros de una seña mediana de UAEMex (13 cuadros), en el inicio y en el fin",
            "miembros": "los 10 de P9 con sus pesos y semillas; solo cambia el aumento",
            "regla_seleccion": f"pasa si el top-1 medio sube ≥ {MEJORA_MINIMA} y mejoran ≥ 4 de 6 (01–06)",
            "regla_confirmacion": "se adopta si en 07–09 el top-1 medio sube y mejoran ≥ 2 de 3",
            "nunca_cargadas": ["uaemex-10", "uaemex-11"]}


def seleccionar():
    pliegues = list(SELECCION)
    referencia, corrida = comparar(pliegues)
    c = corrida["contra_p9"]
    paso = c["diferencia_top1_media"] >= MEJORA_MINIMA and c["personas_que_mejoran"] >= 4
    imprimir(referencia, corrida)
    print("PASA la regla: queda congelada para confirmar" if paso else "NO PASA la regla: se queda P9")
    guardar_clave(SALIDA, "seleccion", {
        "protocolo": protocolo(), "pliegues": pliegues, "p9_congelada": referencia, "cortes_corridos": corrida,
        "pasa": bool(paso), "candidato_congelado": [list(t) for t in receta_corrida()] if paso else None})


def confirmar():
    """Una sola vez y solo si la selección pasó."""
    datos = json.loads(SALIDA.read_text()) if SALIDA.exists() else {}
    if "confirmacion" in datos:
        raise SystemExit("la confirmación de P11 ya se hizo; no se repite")
    if not datos.get("seleccion", {}).get("pasa"):
        raise SystemExit("la selección no pasó (o no se ha corrido): no hay nada que confirmar")
    pliegues = list(CONFIRMACION)
    referencia, corrida = comparar(pliegues)
    c = corrida["contra_p9"]
    confirmado = c["diferencia_top1_media"] > 0 and c["personas_que_mejoran"] >= 2
    imprimir(referencia, corrida)
    print("CONFIRMADO" if confirmado else "NO CONFIRMADO")
    guardar_clave(SALIDA, "confirmacion", {
        "nota": "uaemex-07, 08 y 09 ya se usaron para confirmar P9 y en la simulación en vivo: esta estimación "
                "no es limpia. 10 y 11 no se cargaron.",
        "pliegues": pliegues, "p9_congelada": referencia, "cortes_corridos": corrida,
        "confirmado": bool(confirmado)})


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    e = sub.add_parser("entrenar", help="la referencia de P9 (si falta) y los miembros con cortes corridos")
    e.add_argument("--pliegues", choices=["seleccion", "confirmacion"], default="seleccion")
    e.add_argument("--procesos", type=int, default=p9.PROCESOS)
    sub.add_parser("seleccionar", help="aplica la regla en 01–06 y escribe el json")
    sub.add_parser("confirmar", help="una sola vez, en 07–09, si la selección pasó")
    r = sub.add_parser("entrenar-robustez", help="P9 y cortes corridos en 01–06, calificados con cortes corridos")
    r.add_argument("--procesos", type=int, default=p9.PROCESOS)
    sub.add_parser("robustez", help="aplica la regla de robustez y escribe el json")
    args = ap.parse_args()
    if args.orden == "entrenar":
        pliegues = SELECCION if args.pliegues == "seleccion" else CONFIRMACION
        seleccion = json.loads(SALIDA.read_text()).get("seleccion", {}) if SALIDA.exists() else {}
        if args.pliegues == "confirmacion" and not seleccion.get("pasa"):
            raise SystemExit("solo se entrena en 07–09 si la selección pasó")
        entrenar(list(pliegues), args.procesos)
    elif args.orden == "seleccionar":
        seleccionar()
    elif args.orden == "entrenar-robustez":
        entrenar_robustez(args.procesos)
    elif args.orden == "robustez":
        robustez()
    else:
        confirmar()


if __name__ == "__main__":
    main()
