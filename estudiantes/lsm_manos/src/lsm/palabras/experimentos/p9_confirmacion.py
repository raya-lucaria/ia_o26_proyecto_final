"""P9 · Integración de las tres familias: selección en 01–06 y confirmación en 07–09.

Protocolo (fijado antes de correr):
- SELECCIÓN: toda decisión (qué combinar, pesos) se toma con los pliegues de
  uaemex-01 a 06; en cada pliegue se entrena con las otras personas de 01–09.
- CONFIRMACIÓN: el candidato se congela (la receta completa queda escrita en
  el json) y luego se evalúa UNA vez, junto con la referencia P8, en los
  pliegues uaemex-07, 08 y 09. Nada se cambia después de verlos.
- uaemex-10 y 11 nunca se cargan (comun.preparar / personas_de_prueba las quita).

Regla para elegir el candidato (escrita antes de ver las combinaciones):
1. La base es lo más simple que ganó: la familia datos (P8 entrenado con las
   3 extracciones). Una variante que agrega otra familia la reemplaza solo si,
   contra ella y pareada por persona, sube el top-1 medio al menos MEJORA_MINIMA
   y mejoran al menos 4 de 6 personas; entre las que pasan, la de mayor top-1.
2. Probar promediando las 3 extracciones obliga a buscar manos en recortes en
   camara.js; se elige solo si supera a la misma variante probada en la normal
   por al menos MEJORA_MINIMA_RECORTES en top-1 medio.

Cada miembro se entrena una vez por pliegue con la unión de las extracciones
que pide y se prueba en cada extracción; se guarda log P por pliegue y
extracción. Una variante es softmax(Σ wᵢ log Pᵢ) (modelos.combinar).

Uso:
    python -m lsm.palabras.experimentos.p9_confirmacion entrenar MIEMBRO ... --pliegues seleccion|confirmacion
    python -m lsm.palabras.experimentos.p9_confirmacion seleccionar
    python -m lsm.palabras.experimentos.p9_confirmacion confirmar
"""

import argparse
import json
import time
from dataclasses import asdict, dataclass
from functools import cache
from pathlib import Path

import numpy as np

from ..conjunto import EXTRACCIONES
from ..modelos import (ConfigGRU, ConfigLineal, ConfigTCN, ModeloExtracciones, ModeloGRU, ModeloLineal, ModeloTCN,
                       softmax_filas)
from .comun import comparacion_con_top5, entrenar_en_procesos, evaluar, guardar_clave, log_seguro, medias, preparar

SELECCION = tuple(f"uaemex-0{i}" for i in range(1, 7))
CONFIRMACION = ("uaemex-07", "uaemex-08", "uaemex-09")
UAEMEX = Path("datos/secuencias_uaemex.npz")
RECORTES = Path("datos/secuencias_uaemex_recortes.npz")
CACHE = Path("datos/p9_confirmacion_cache")
CACHE_P8 = Path("datos/p8_cache")
SALIDA = Path("resultados/p9_confirmacion.json")
MEJORA_MINIMA = 0.005
MEJORA_MINIMA_RECORTES = 0.01
# Cada proceso carga su propia copia de UAEMex con las 3 extracciones; en una
# máquina de 16 GB, 3 a la vez dejan margen para lo demás.
PROCESOS = 3


@dataclass(frozen=True)
class Miembro:
    tipo: str  # "gru_p8", "gru_aum", "tcn", "lineal"
    semilla: int = 0
    invertir: bool = False

    def modelo(self):
        # Cada seña aparece 3 veces (una por extracción): 20 épocas = los pasos de 60 con una.
        epocas = 60 // len(EXTRACCIONES)
        if self.tipo == "lineal":
            return ModeloLineal(ConfigLineal(copias_aumentadas=4, semilla=self.semilla))
        if self.tipo == "gru_p8":
            return ModeloGRU(ConfigGRU(geometria=True, apagar=0.15, epocas=epocas, invertir=self.invertir,
                                       semilla=self.semilla))
        if self.tipo == "gru_aum":
            return ModeloGRU(ConfigGRU(geometria=True, apagar=0.15, epocas=epocas, invertir=self.invertir,
                                       coseno=True, reemplazo=0.8, abandono=0.5, semilla=self.semilla))
        if self.tipo == "tcn":
            # SWA sobre el último tercio, como las épocas 40–59 de 60.
            return ModeloTCN(ConfigTCN(epocas=epocas, swa_desde=epocas - epocas // 3, invertir=self.invertir,
                                       semilla=self.semilla))
        raise ValueError(self.tipo)


def _familia(prefijo, tipo, semillas=(0, 1, 2), invertidas=True, **extra):
    miembros = {f"{prefijo}_s{s}": Miembro(tipo, semilla=s, **extra) for s in semillas}
    if invertidas:
        miembros |= {f"{prefijo}_inv_s{s}": Miembro(tipo, semilla=s, invertir=True, **extra) for s in semillas}
    return miembros


MIEMBROS = {
    **_familia("tres_p8gru", "gru_p8"),  # la GRU de la página con las 3 extracciones (familia datos)
    **_familia("tres_aumgru", "gru_aum"),  # + coseno, reemplazo 0.8 y abandono 0.5 del resumen (familia aumento)
    **_familia("tres_tcn", "tcn", invertidas=False),  # TCN con abandono 0.5 y SWA (familia arquitectura)
    "tres_lineal": Miembro("lineal"),
}


# ---------------------------------------------------------------- entrenamiento

@cache
def datos_uaemex():
    """(X (n, 3, T, D), y, persona) de UAEMex sin las personas de prueba (preparar las quita)."""
    datos, y, _, _ = preparar([UAEMEX], recortes=RECORTES)
    return datos.X, y, datos.persona


def _pliegue(tarea):
    """Entrena el miembro sin la persona, con las 3 extracciones juntas (como
    modelos.ModeloExtracciones), y guarda log P en cada extracción por separado."""
    nombre, persona = tarea
    X, y, quien = datos_uaemex()
    fuera = quien == persona
    inicio = time.time()
    envoltura = ModeloExtracciones(MIEMBROS[nombre].modelo).ajustar(X[~fuera], y[~fuera], int(y.max()) + 1,
                                                                    persona=quien[~fuera])
    salida = {e: log_seguro(envoltura.modelo.probabilidades(X[fuera, k])).astype(np.float32)
              for k, e in enumerate(EXTRACCIONES)}
    return archivo(nombre, persona), salida, time.time() - inicio


def archivo(nombre, persona):
    return CACHE / nombre / f"{persona}.npz"


def entrenar(nombres, pliegues, procesos=PROCESOS):
    tareas = [(n, p) for n in nombres for p in pliegues if not archivo(n, p).exists()]
    entrenar_en_procesos(_pliegue, tareas, procesos)


# ---------------------------------------------------------------- variantes

P8_GRUS = [f"p8:geo_apagar_s{s}" for s in range(3)] + [f"p8:geo_apagar_inv_s{s}" for s in range(3)]


def log_p(clave, extraccion, persona):
    """log P de un miembro en un pliegue; «p8:<miembro>» lee el caché de P8 (solo la normal)."""
    if clave.startswith("p8:"):
        assert extraccion == "normal"
        with np.load(CACHE_P8 / f"{clave[3:]}.npz") as z:
            return log_seguro(z[persona])
    with np.load(archivo(clave, persona)) as z:
        return z[extraccion].astype(float)


def bloque(miembros, peso, pruebas=("normal",)):
    """El peso repartido por igual entre los miembros y las extracciones de prueba."""
    return [(m, e, peso / (len(miembros) * len(pruebas))) for m in miembros for e in pruebas]


def grus(prefijo):
    return [f"{prefijo}_s{s}" for s in range(3)] + [f"{prefijo}_inv_s{s}" for s in range(3)]


TCN = [f"tres_tcn_s{s}" for s in range(3)]
REFERENCIA = "p8_referencia"


def variantes():
    """Todas las que se miran en la selección (lista fijada antes de verlas)."""
    v = {REFERENCIA: bloque(P8_GRUS, 0.5) + bloque(["p8:lineal_aumento"], 0.5)}
    for pruebas, sufijo in ((EXTRACCIONES, "promedio_3"), (("normal",), "prueba_normal")):
        def b(miembros, peso, pruebas=pruebas):
            return bloque(miembros, peso, pruebas)

        lin = ["tres_lineal"]
        v[f"datos_{sufijo}"] = b(grus("tres_p8gru"), 0.5) + b(lin, 0.5)
        v[f"datos+aum_0.5_{sufijo}"] = b(grus("tres_aumgru"), 0.5) + b(lin, 0.5)
        v[f"datos+aum_0.7_{sufijo}"] = b(grus("tres_aumgru"), 0.7) + b(lin, 0.3)
        v[f"datos+tcn_tercios_{sufijo}"] = b(grus("tres_p8gru"), 1 / 3) + b(TCN, 1 / 3) + b(lin, 1 / 3)
        v[f"datos+aum+tcn_tercios_{sufijo}"] = b(grus("tres_aumgru"), 1 / 3) + b(TCN, 1 / 3) + b(lin, 1 / 3)
        v[f"datos+aum12_{sufijo}"] = b(grus("tres_p8gru") + grus("tres_aumgru"), 0.5) + b(lin, 0.5)
    return v


def disponible(pesos, pliegues):
    return all(m.startswith("p8:") or archivo(m, p).exists() for m, _, _ in pesos for p in pliegues)


def etiquetas(pliegues):
    _, y, personas = datos_uaemex()
    return {p: y[personas == p] for p in pliegues}, int(y.max()) + 1


def evaluar_variante(pesos, pliegues, y_de, K):
    por_persona = {}
    for p in pliegues:
        logits = sum(w * log_p(m, e, p) for m, e, w in pesos)
        por_persona[p] = evaluar(softmax_filas(logits), y_de[p], K)
    return por_persona


def comparacion(antes, despues):
    c = comparacion_con_top5(antes, despues)
    c["diferencias_top1"] = {p: round(despues[p]["top1"] - antes[p]["top1"], 4) for p in sorted(antes)}
    return c


def evaluar_todas(nombres_pesos, pliegues):
    y_de, K = etiquetas(pliegues)
    resultados = {}
    for nombre, pesos in nombres_pesos.items():
        if not disponible(pesos, pliegues):
            continue
        por_persona = evaluar_variante(pesos, pliegues, y_de, K)
        resultados[nombre] = {"pesos": [list(t) for t in pesos], "resumen": medias(por_persona),
                              "por_persona": por_persona}
    ref = resultados[REFERENCIA]["por_persona"]
    for nombre, r in resultados.items():
        if nombre != REFERENCIA:
            r["contra_p8"] = comparacion(ref, r["por_persona"])
    return resultados


def imprimir(resultados):
    for nombre, r in sorted(resultados.items(), key=lambda kv: -kv[1]["resumen"]["top1"]):
        c = r.get("contra_p8")
        print(f"{nombre:42s} top1 {r['resumen']['top1']:.3f} top5 {r['resumen']['top5']:.3f}"
              + (f"  Δ {c['diferencia_top1_media']:+.3f} mejoran {c['personas_que_mejoran']}/{c['personas']}"
                 f" p {c['p_wilcoxon']:.3f}" if c else ""))


BASE = "datos_promedio_3"


def elegir(resultados):
    """Aplica la regla del docstring y devuelve (nombre del candidato, el porqué)."""
    def contra(a, b):
        return comparacion(resultados[a]["por_persona"], resultados[b]["por_persona"])

    pasan = {}
    for nombre in resultados:
        if nombre.endswith("_promedio_3") and nombre != BASE:
            c = contra(BASE, nombre)
            if c["diferencia_top1_media"] >= MEJORA_MINIMA and c["personas_que_mejoran"] >= 4:
                pasan[nombre] = c
    mejor = max(pasan, key=lambda n: resultados[n]["resumen"]["top1"]) if pasan else BASE
    normal = mejor.replace("_promedio_3", "_prueba_normal")
    recortes = contra(normal, mejor)
    elegido = mejor if recortes["diferencia_top1_media"] >= MEJORA_MINIMA_RECORTES else normal
    return elegido, {"contra_base_" + BASE: {n: c for n, c in pasan.items()},
                     "promedio_3_contra_prueba_normal": {"variante": mejor, **recortes}}


def seleccionar():
    if SALIDA.exists() and "confirmacion" in json.loads(SALIDA.read_text()):
        raise SystemExit("la confirmación ya se hizo: la selección no se vuelve a correr")
    resultados = evaluar_todas(variantes(), SELECCION)
    imprimir(resultados)
    candidato, porque = elegir(resultados)
    print(f"candidato: {candidato}")
    usados = sorted({m for m, _, _ in resultados[candidato]["pesos"]})
    guardar_clave(SALIDA, "seleccion", {
        "pliegues": list(SELECCION), "solo_entrenan": list(CONFIRMACION), "nunca_cargadas": ["uaemex-10", "uaemex-11"],
        "regla": __doc__.split("Regla para elegir el candidato")[1].split("Cada miembro")[0].strip(),
        "mejora_minima": MEJORA_MINIMA, "mejora_minima_recortes": MEJORA_MINIMA_RECORTES,
        "variantes": resultados, "aplicacion_de_la_regla": porque})
    guardar_clave(SALIDA, "candidato_congelado", {
        "variante": candidato, "pesos": resultados[candidato]["pesos"],
        "miembros": {m: asdict(MIEMBROS[m]) | {"config": repr(MIEMBROS[m].modelo().config)} for m in usados},
        "congelado_antes_de_ver": list(CONFIRMACION)})


def confirmar():
    """Una sola vez: el candidato congelado y la referencia en 07–09 (y los 9 por continuidad)."""
    datos = json.loads(SALIDA.read_text())
    if "confirmacion" in datos:
        raise SystemExit("la confirmación ya se hizo; no se repite")
    candidato = datos["candidato_congelado"]
    pesos = {"candidato": [tuple(t) for t in candidato["pesos"]],
             REFERENCIA: variantes()[REFERENCIA]}
    resultado = {}
    for nombre_pliegues, pliegues in (("07_09", CONFIRMACION), ("01_09", SELECCION + CONFIRMACION)):
        r = evaluar_todas({REFERENCIA: pesos[REFERENCIA], candidato["variante"]: pesos["candidato"]}, pliegues)
        resultado[nombre_pliegues] = r
        print(nombre_pliegues)
        imprimir(r)
    c = resultado["07_09"][candidato["variante"]]["contra_p8"]
    confirmado = c["diferencia_top1_media"] > 0 and c["personas_que_mejoran"] >= 2
    guardar_clave(SALIDA, "confirmacion", {
        "nota": "01_09 incluye los pliegues 01–06, que se usaron para seleccionar (optimista); "
                "07_09 es la única estimación sin selección",
        "criterio": "se adopta si en 07–09 el top-1 medio sube contra P8 y mejoran al menos 2 de las 3 personas",
        "confirmado": bool(confirmado), **resultado})
    print("CONFIRMADO" if confirmado else "NO CONFIRMADO")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    e = sub.add_parser("entrenar")
    e.add_argument("miembros", nargs="+")
    e.add_argument("--pliegues", choices=("seleccion", "confirmacion"), default="seleccion")
    e.add_argument("--procesos", type=int, default=PROCESOS,
                   help=f"procesos en paralelo (por omisión {PROCESOS}; cada uno ocupa varios GB)")
    sub.add_parser("seleccionar")
    sub.add_parser("confirmar")
    args = ap.parse_args()
    if args.orden == "entrenar":
        entrenar(args.miembros, SELECCION if args.pliegues == "seleccion" else CONFIRMACION, args.procesos)
    elif args.orden == "seleccionar":
        seleccionar()
    else:
        confirmar()


if __name__ == "__main__":
    main()
