"""P10 · ¿Qué sube el top-1 del ensamble de P9? Selección en 01–06 y confirmación en 07–09.

Protocolo (fijado antes de correr):
- SELECCIÓN: toda idea se mide SOLO en los pliegues uaemex-01 a 06 (en cada
  uno se entrena con las demás de 01–09), pareada por persona contra la receta
  congelada de P9 (resultados/p9_confirmacion.json) con las mismas semillas:
  los miembros de P9 se leen de su caché (datos/p9_confirmacion_cache).
- CONFIRMACIÓN: si algo pasa la regla, la receta se congela en el json y se
  evalúa UNA vez en uaemex-07, 08 y 09. Es el SEGUNDO uso de esas personas
  (el primero confirmó P9), así que ese número ya no es una estimación
  totalmente limpia; el json lo declara.
- uaemex-10 y 11 nunca se cargan (comun.preparar las quita): son la prueba
  final de otra persona del equipo.

Ideas (elegidas de lo publicado sobre reconocimiento de señas aisladas con
puntos clave y de lo que P8/P9 todavía no probaron; ver docs/NOTAS_ESTUDIO.md):
1. mas_semillas: el doble de miembros (6 GRU y 3 TCN más, semillas 3–5).
2. tcn_aum: las TCN con la receta que subió a las GRU (reemplazo 0.8 y paso coseno).
3. gru_mascara: las GRU con máscara temporal (un tramo de 1–4 cuadros sin manos).
4. bias_de_clase: restar τ·log(probabilidad media por clase), con τ elegido
   por validación anidada (en cada pliegue, con los otros cinco).
5. pesos_anidados: los pesos de los tres bloques (GRU, TCN, lineal) elegidos
   por validación anidada en una malla de 0.1.
6. destilación: una GRU entrenada contra las probabilidades del ensamble
   (maestro = los 10 miembros de P9 reentrenados en el mismo pliegue, sin la
   persona de prueba). Se juzga aparte: es para tener un modelo chico.

Regla (escrita antes de ver resultados): una idea pasa si, contra P9 en
01–06, sube el top-1 medio al menos MEJORA_MINIMA y mejoran al menos 4 de las
6 personas. El candidato es la combinación de todas las que pasan si ella
también pasa; si no, la que pasa con mayor top-1. Si ninguna pasa, no hay
confirmación y se queda P9.

Modelos más chicos (también escrita antes de verlos): la destilación y la
poda del ensamble (menos miembros) se juzgan por NO INFERIORIDAD contra P9 en
01–06: el top-1 medio baja a lo más MARGEN_NO_INFERIOR y empeoran a lo más 3
de las 6 personas. No entran al candidato; se reportan con su tamaño en JSON.

Uso:
    python -m lsm.palabras.experimentos.p10_seleccion entrenar MIEMBRO ... [--pliegues seleccion|confirmacion]
    python -m lsm.palabras.experimentos.p10_seleccion maestro [--procesos 3]
    python -m lsm.palabras.experimentos.p10_seleccion seleccionar
    python -m lsm.palabras.experimentos.p10_seleccion confirmar
"""

import argparse
import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from ..conjunto import EXTRACCIONES
from ..modelos import ConfigGRU, ModeloEnsamble, ModeloExtracciones, softmax_filas
from . import p9_confirmacion as p9
from .comun import entrenar_en_procesos, evaluar, guardar_clave, log_seguro, medias
from .p10_modelos import (ConfigGRUMascara, ConfigTCNAum, ModeloGRUDestilado, ModeloGRUMascara, ModeloTCNAum,
                          ajustar_bias_de_clase, etiquetas_suaves, logit_ajustado)

SELECCION, CONFIRMACION = p9.SELECCION, p9.CONFIRMACION
CACHE = Path("datos/p10_cache")
MAESTRO = CACHE / "maestro"
SALIDA = Path("resultados/p10_seleccion.json")
SALIDA_CONFIRMACION = Path("resultados/p10_confirmacion.json")
P9_JSON = Path("resultados/p9_confirmacion.json")
MEJORA_MINIMA = 0.005
MARGEN_NO_INFERIOR = 0.005
EPOCAS = 20  # como P9: 3 extracciones × 20 épocas = los pasos de 60 con una
TAUS = (0.0, 0.25, 0.5, 0.75, 1.0)
INVESTIGACION = {
    "fuentes": [
        ("https://github.com/ffs333/2nd_place_GISLR (2.º lugar GISLR: aumento por reemplazo, máscara temporal, "
         "flip, destilación de un modelo de 4 capas a uno de 3)"),
        "https://arxiv.org/abs/2412.11553 (Training Strategies for Isolated Sign Language Recognition)",
        "https://arxiv.org/abs/2110.06161 (SAM-SLR-v2: ensambles de modelos sobre esqueletos)",
        "https://pmc.ncbi.nlm.nih.gov/articles/PMC9269724 (One Model is Not Enough: ensambles para SLR aislado)",
    ],
    "ya_probado_en_p8_p9_sin_ganancia": [
        "suavizado de etiquetas", "mixup", "cutmix temporal", "TTA con transformaciones fijas",
        "normalización por persona", "GRU preentrenada en ITESO y afinada", "velocidad como feature",
        "aumento espacial más fuerte", "prototipos y vecino más cercano sobre el resumen"],
    "descartado_sin_probar": {
        "flip horizontal": "secuencias.cuadros ya refleja a toda persona a la mano dominante derecha",
        "más datos de ITESO": "solo 11 glosas compartidas con UAEMex (resultados/p3_entre_datasets.json)",
    },
}
MALLA = tuple((a / 10, b / 10, (10 - a - b) / 10) for a in range(11) for b in range(11 - a))


@dataclass(frozen=True)
class MiembroP10:
    tipo: str  # los de P9 ("gru_aum", "tcn", ...) o "tcn_aum", "gru_mascara", "destilado"
    semilla: int = 0
    invertir: bool = False
    alfa: float = 0.0  # destilado: peso del one-hot en la etiqueta suave
    temperatura: float = 1.0  # destilado: suaviza las probabilidades del maestro

    def modelo(self):
        gru = dict(geometria=True, apagar=0.15, epocas=EPOCAS, invertir=self.invertir, coseno=True, reemplazo=0.8,
                   abandono=0.5, semilla=self.semilla)
        if self.tipo == "tcn_aum":
            return ModeloTCNAum(ConfigTCNAum(epocas=EPOCAS, swa_desde=EPOCAS - EPOCAS // 3, invertir=self.invertir,
                                             semilla=self.semilla))
        if self.tipo == "gru_mascara":
            return ModeloGRUMascara(ConfigGRUMascara(**gru))
        if self.tipo == "destilado":
            return ModeloGRUDestilado(ConfigGRU(**gru))
        return p9.Miembro(self.tipo, self.semilla, self.invertir).modelo()


def _con_invertidas(prefijo, tipo, semillas):
    return ({f"{prefijo}_s{s}": MiembroP10(tipo, s) for s in semillas}
            | {f"{prefijo}_inv_s{s}": MiembroP10(tipo, s, invertir=True) for s in semillas})


MIEMBROS = {
    **_con_invertidas("tres_aumgru", "gru_aum", (3, 4, 5)),
    **{f"tres_tcn_s{s}": MiembroP10("tcn", s) for s in (3, 4, 5)},
    **{f"tres_tcnaum_s{s}": MiembroP10("tcn_aum", s) for s in (0, 1, 2)},
    **_con_invertidas("tres_mascgru", "gru_mascara", (0, 1, 2)),
    "dest_a05_t1_s0": MiembroP10("destilado", 0, alfa=0.5, temperatura=1.0),
    "dest_a02_t2_s0": MiembroP10("destilado", 0, alfa=0.2, temperatura=2.0),
    "dest_a00_t1_s0": MiembroP10("destilado", 0, alfa=0.0, temperatura=1.0),
    # Con la mejor mezcla de las tres de arriba, para armar un ensamble chico de estudiantes.
    "dest_a02_t2_inv_s0": MiembroP10("destilado", 0, invertir=True, alfa=0.2, temperatura=2.0),
}


# ---------------------------------------------------------------- receta de P9

def receta_p9():
    """(pesos, miembros) del candidato congelado de P9."""
    congelado = json.loads(P9_JSON.read_text())["candidato_congelado"]
    return [tuple(t) for t in congelado["pesos"]], sorted(congelado["miembros"])


# ---------------------------------------------------------------- entrenamiento

def archivo(nombre, persona):
    """El caché de P10 o, si el miembro es de P9, el de P9."""
    if nombre in MIEMBROS:
        return CACHE / nombre / f"{persona}.npz"
    return p9.archivo(nombre, persona)


def archivo_maestro(nombre, persona):
    return MAESTRO / nombre / f"{persona}.npz"


def logits_maestro(persona, indices):
    """El ensamble de P9 entrenado sin `persona`, en las señas `indices`,
    promediando las 3 extracciones con los pesos congelados."""
    pesos, _ = receta_p9()
    total = 0
    for nombre, extraccion, w in pesos:
        with np.load(archivo_maestro(nombre, persona)) as z:
            total = total + w * z["todas"][indices, EXTRACCIONES.index(extraccion)].astype(float)
    return total


def _ajustar(miembro, X, y, quien, K, persona_fuera):
    if miembro.tipo != "destilado":
        return ModeloExtracciones(miembro.modelo).ajustar(X, y, K, persona=quien)
    # Las 3 extracciones de una seña comparten la etiqueta suave del ensamble.
    objetivo = etiquetas_suaves(logits_maestro(persona_fuera, np.flatnonzero(_entrenan(persona_fuera))), y,
                                miembro.alfa, miembro.temperatura)
    E = X.shape[1]
    modelo = miembro.modelo().ajustar(np.concatenate([X[:, e] for e in range(E)]), np.tile(y, E), K,
                                      persona=np.tile(quien, E), objetivo=np.tile(objetivo, (E, 1)))
    envoltura = ModeloExtracciones(None)
    envoltura.modelo = modelo
    return envoltura


def _entrenan(persona):
    _, _, quien = p9.datos_uaemex()
    return quien != persona


def _pliegue(tarea):
    """Entrena el miembro sin la persona y guarda log P en cada extracción de sus señas."""
    nombre, persona = tarea
    X, y, quien = p9.datos_uaemex()
    fuera = quien == persona
    inicio = time.time()
    envoltura = _ajustar(MIEMBROS[nombre], X[~fuera], y[~fuera], quien[~fuera], int(y.max()) + 1, persona)
    salida = {e: log_seguro(envoltura.modelo.probabilidades(X[fuera, k])).astype(np.float32)
              for k, e in enumerate(EXTRACCIONES)}
    return archivo(nombre, persona), salida, time.time() - inicio


def _pliegue_maestro(tarea):
    """Un miembro de P9 reentrenado sin la persona; guarda log P de TODAS las
    señas (las de entrenamiento sirven de etiqueta suave al estudiante)."""
    nombre, persona = tarea
    X, y, quien = p9.datos_uaemex()
    fuera = quien == persona
    inicio = time.time()
    envoltura = ModeloExtracciones(p9.MIEMBROS[nombre].modelo).ajustar(X[~fuera], y[~fuera], int(y.max()) + 1,
                                                                       persona=quien[~fuera])
    todas = np.stack([log_seguro(envoltura.modelo.probabilidades(X[:, k]))
                      for k in range(len(EXTRACCIONES))], axis=1)
    return archivo_maestro(nombre, persona), {"todas": todas.astype(np.float16)}, time.time() - inicio


def entrenar(nombres, pliegues, procesos):
    tareas = [(n, p) for n in nombres for p in pliegues if not archivo(n, p).exists()]
    entrenar_en_procesos(_pliegue, tareas, procesos)


def entrenar_maestro(pliegues, procesos):
    _, miembros = receta_p9()
    tareas = [(n, p) for n in miembros for p in pliegues if not archivo_maestro(n, p).exists()]
    entrenar_en_procesos(_pliegue_maestro, tareas, procesos)


# ---------------------------------------------------------------- variantes

def log_p(nombre, extraccion, persona):
    with np.load(archivo(nombre, persona)) as z:
        return z[extraccion].astype(float)


def logits(pesos, persona):
    return sum(w * log_p(m, e, persona) for m, e, w in pesos)


def bloque(miembros, peso):
    return p9.bloque(miembros, peso, EXTRACCIONES)


def receta(grus, tcns, pesos_bloques=(1 / 3, 1 / 3, 1 / 3)):
    a, b, c = pesos_bloques
    return bloque(grus, a) + bloque(tcns, b) + bloque(["tres_lineal"], c)


GRUS_P9 = p9.grus("tres_aumgru")
TCNS_P9 = p9.TCN
GRUS_EXTRA = [f"tres_aumgru_s{s}" for s in (3, 4, 5)] + [f"tres_aumgru_inv_s{s}" for s in (3, 4, 5)]
TCNS_EXTRA = [f"tres_tcn_s{s}" for s in (3, 4, 5)]
TCNS_AUM = [f"tres_tcnaum_s{s}" for s in range(3)]
GRUS_MASCARA = p9.grus("tres_mascgru")


def recetas_de_miembros():
    """Las ideas 1–3 (y sus combinaciones posibles): solo cambian los miembros."""
    return {
        "mas_semillas": receta(GRUS_P9 + GRUS_EXTRA, TCNS_P9 + TCNS_EXTRA),
        "tcn_aum": receta(GRUS_P9, TCNS_AUM),
        "gru_mascara": receta(GRUS_MASCARA, TCNS_P9),
    }


def disponible(pesos, pliegues):
    return all(archivo(m, p).exists() for m, _, _ in pesos for p in pliegues)


def top1(L, y):
    return float(np.mean(L.argmax(axis=1) == y))


# ---------------------------------------------------------------- post-proceso anidado

def bias_anidado(L, y_de, pliegues):
    """{persona: logits corregidos}. τ y la probabilidad media por clase salen
    de los otros pliegues; para elegir τ, cada pliegue de esos se corrige con
    el promedio de los demás (ninguno se usa para corregirse a sí mismo)."""
    def prior(personas):
        return ajustar_bias_de_clase(np.concatenate([L[q] for q in personas]))

    salida, elegidos = {}, {}
    for p in pliegues:
        otros = [q for q in pliegues if q != p]
        puntaje = {tau: np.mean([top1(logit_ajustado(L[q], prior([r for r in otros if r != q]), tau), y_de[q])
                                 for q in otros]) for tau in TAUS}
        elegidos[p] = max(TAUS, key=lambda t: (puntaje[t], -t))
        salida[p] = logit_ajustado(L[p], prior(otros), elegidos[p])
    return salida, elegidos


def bias_de_la_misma_persona(L, tau=1.0):
    """{persona: logits} corregidos con la probabilidad media en las señas de esa
    misma persona. No es adoptable: necesita todas sus señas juntas y aprovecha
    que en UAEMex cada persona hace cada glosa casi una sola vez, algo que en
    la página no pasa. Se mide solo para saber cuánto pesa esa estructura."""
    return {p: logit_ajustado(Lp, ajustar_bias_de_clase(Lp), tau) for p, Lp in L.items()}


def pesos_anidados(bloques, y_de, pliegues):
    """{persona: logits} con los pesos de bloque (GRU, TCN, lineal) elegidos en los otros pliegues."""
    def con(w, q):
        return sum(wi * b for wi, b in zip(w, bloques[q]))

    salida, elegidos = {}, {}
    for p in pliegues:
        otros = [q for q in pliegues if q != p]
        elegidos[p] = max(MALLA, key=lambda w: np.mean([top1(con(w, q), y_de[q]) for q in otros]))
        salida[p] = con(elegidos[p], p)
    return salida, elegidos


def bloques_de(grus, tcns, persona):
    return [logits(bloque(m, 1.0), persona) for m in (grus, tcns, ["tres_lineal"])]


# ---------------------------------------------------------------- evaluación

def metricas(L_de, y_de, K):
    return {p: evaluar(softmax_filas(L), y_de[p], K) for p, L in L_de.items()}


def con_resumen(por_persona, referencia, extra=None):
    r = {"resumen": medias(por_persona), "por_persona": por_persona}
    if referencia is not None:
        r["contra_p9"] = p9.comparacion(referencia, por_persona)
    return r | (extra or {})


def pasa(comparacion):
    return comparacion["diferencia_top1_media"] >= MEJORA_MINIMA and comparacion["personas_que_mejoran"] >= 4


def evaluar_ideas(pliegues):
    """{idea: resultado} en los pliegues dados, todo pareado contra P9."""
    y_de, K = p9.etiquetas(pliegues)
    pesos_p9, _ = receta_p9()
    L_p9 = {p: logits(pesos_p9, p) for p in pliegues}
    ref = metricas(L_p9, y_de, K)
    ideas = {"p9_congelada": con_resumen(ref, None, {"pesos": [list(t) for t in pesos_p9]})}
    for nombre, pesos in recetas_de_miembros().items():
        if disponible(pesos, pliegues):
            L = {p: logits(pesos, p) for p in pliegues}
            ideas[nombre] = con_resumen(metricas(L, y_de, K), ref, {"pesos": [list(t) for t in pesos]})
    L_bias, taus = bias_anidado(L_p9, y_de, pliegues)
    ideas["bias_de_clase"] = con_resumen(metricas(L_bias, y_de, K), ref, {"tau_elegido_por_pliegue": taus})
    bloques = {p: bloques_de(GRUS_P9, TCNS_P9, p) for p in pliegues}
    L_w, ws = pesos_anidados(bloques, y_de, pliegues)
    ideas["pesos_anidados"] = con_resumen(metricas(L_w, y_de, K), ref, {"pesos_elegidos_por_pliegue": ws})
    no_adoptable = con_resumen(metricas(bias_de_la_misma_persona(L_p9), y_de, K), ref,
                               {"por_que_no": bias_de_la_misma_persona.__doc__.split("No es adoptable: ")[1]})
    return ideas, ref, y_de, K, no_adoptable


PODAS = {
    "4gru_2tcn": ([f"tres_aumgru{i}_s{s}" for i in ("", "_inv") for s in (0, 1)], ["tres_tcn_s0", "tres_tcn_s1"]),
    "2gru_1tcn": (["tres_aumgru_s0", "tres_aumgru_inv_s0"], ["tres_tcn_s0"]),
    "1gru_1tcn": (["tres_aumgru_s0"], ["tres_tcn_s0"]),
    "2destilados_1tcn": (["dest_a02_t2_s0", "dest_a02_t2_inv_s0"], ["tres_tcn_s0"]),
}


def no_inferior(comparacion):
    return (comparacion["diferencia_top1_media"] >= -MARGEN_NO_INFERIOR
            and comparacion["personas"] - comparacion["personas_que_mejoran"] - comparacion["personas_iguales"] <= 3)


def con_iguales(comparacion):
    iguales = sum(d == 0 for d in comparacion["diferencias_top1"].values())
    return comparacion | {"personas_iguales": iguales}


def evaluar_podas(pliegues, ref, y_de, K):
    """Ensambles con menos miembros de la misma receta (tercios), con su tamaño en JSON."""
    salida = {}
    for nombre, (grus, tcns) in PODAS.items():
        if not disponible(receta(grus, tcns), pliegues):
            continue
        r = metricas({p: logits(receta(grus, tcns), p) for p in pliegues}, y_de, K)
        c = con_iguales(p9.comparacion(ref, r))
        miembros = grus + tcns
        tamano = tamano_json([(m, (1 / 3) / len(grus)) for m in grus] + [(m, (1 / 3) / len(tcns)) for m in tcns]
                             + [("tres_lineal", 1 / 3)])
        salida[nombre] = {"resumen": medias(r), "por_persona": r, "contra_p9": c, "miembros": miembros,
                          "no_inferior": no_inferior(c), "tamano_json_bytes": tamano}
    return salida


def tamiz_cache_p9(pliegues, L_p9, y_de):
    """Exploración: agregar a P9, con peso w, cada miembro ya guardado por P9
    (datos/p9_arquitectura_cache, entrenados solo con la extracción normal),
    escalado a la desviación de los logits de P9. Muchas pruebas: el mejor
    resultado es optimista por construcción y no se usa para elegir."""
    base = np.array([top1(L_p9[p], y_de[p]) for p in pliegues])
    escala = np.mean([L_p9[p].std() for p in pliegues])
    pruebas = []
    for carpeta in sorted(p9.CACHE.parent.glob("p9_arquitectura_cache/*/")):
        if not all((carpeta / f"{p}.npz").exists() for p in pliegues):
            continue
        for cabeza in ("log", "proto"):
            C = {p: np.load(carpeta / f"{p}.npz")[cabeza] for p in pliegues}
            factor = escala / np.mean([C[p].std() for p in pliegues])
            for w in (0.1, 0.2, 0.3):
                d = np.array([top1((1 - w) * L_p9[p] + w * factor * C[p], y_de[p]) for p in pliegues]) - base
                pruebas.append({"miembro": carpeta.name, "cabeza": cabeza, "peso": w,
                                "diferencia_top1_media": float(d.mean()), "personas_que_mejoran": int((d > 0).sum())})
    pruebas.sort(key=lambda r: -r["diferencia_top1_media"])
    return {"nota": tamiz_cache_p9.__doc__.split("Muchas pruebas: ")[1], "pruebas": len(pruebas),
            "mejores_5": pruebas[:5]}


def evaluar_destilacion(pliegues, ref, y_de, K):
    """Cada estudiante contra una GRU de la misma receta y semilla sin destilar
    (tres_aumgru_s0 de P9) y contra el ensamble; solo y con la cabeza lineal
    (0.7/0.3, los pesos de la familia aumento de P9)."""
    sola = metricas({p: logits(bloque(["tres_aumgru_s0"], 1.0), p) for p in pliegues}, y_de, K)
    salida = {"gru_sola_sin_destilar": con_resumen(sola, ref)}
    for nombre, m in MIEMBROS.items():
        if m.tipo != "destilado" or not disponible(bloque([nombre], 1.0), pliegues):
            continue
        for sufijo, pesos in (("", bloque([nombre], 1.0)),
                              ("+lineal", bloque([nombre], 0.7) + bloque(["tres_lineal"], 0.3))):
            r = metricas({p: logits(pesos, p) for p in pliegues}, y_de, K)
            c = con_iguales(p9.comparacion(ref, r))
            salida[nombre + sufijo] = {"resumen": medias(r), "por_persona": r, "contra_p9": c,
                                       "no_inferior": no_inferior(c), "config": asdict(m),
                                       "contra_gru_sola": p9.comparacion(sola, r)}
    return salida


def tamano_json(nombres):
    """Bytes de palabras.json (formato de exportar.modelo_a_json, glosas de 280)
    para un ensamble con esos miembros: se entrenan 1 época con datos al azar,
    porque el tamaño solo depende de la forma de los pesos."""
    from ..exportar import modelo_a_json

    rng = np.random.default_rng(0)
    K, n = 280, 300
    X = rng.normal(size=(n, 16, 126))
    X[:, :, 62] = X[:, :, 125] = 1.0
    y = np.arange(n) % K
    persona = np.arange(n) % 2
    fabricas = [(_un_epoca(nombre), w) for nombre, w in nombres]
    modelo = ModeloEnsamble(fabricas).ajustar(X, y, K, persona=persona)
    envoltura = ModeloExtracciones(None)
    envoltura.modelo = modelo
    return len(json.dumps(modelo_a_json(envoltura, [f"G{k}" for k in range(K)]), ensure_ascii=False))


def _un_epoca(nombre):
    def fabrica():
        miembro = p9.MIEMBROS.get(nombre) or MIEMBROS[nombre]
        modelo = miembro.modelo() if miembro.tipo != "destilado" else p9.Miembro("gru_aum").modelo()
        if hasattr(modelo.config, "epocas"):
            modelo.config.epocas = 1
        if hasattr(modelo.config, "copias_aumentadas"):
            modelo.config.copias_aumentadas = 0
        return modelo
    return fabrica


def reproduccion_del_maestro(pliegues):
    """¿El maestro reentrenado da lo mismo que el caché de P9 en la persona de prueba?"""
    _, _, quien = p9.datos_uaemex()
    _, miembros = receta_p9()
    acuerdo = []
    for nombre in miembros:
        for p in pliegues:
            if not archivo_maestro(nombre, p).exists():
                continue
            with np.load(archivo_maestro(nombre, p)) as z:
                nuevo = z["todas"][quien == p, 0].astype(float)
            acuerdo.append(float(np.mean(nuevo.argmax(1) == log_p(nombre, "normal", p).argmax(1))))
    return {"miembros_por_pliegue": len(acuerdo), "acuerdo_top1_medio": float(np.mean(acuerdo)) if acuerdo else None}


# ---------------------------------------------------------------- regla y json

def elegir(ideas, pliegues):
    """Aplica la regla del docstring. Devuelve (nombre, receta) o (None, None)."""
    candidatas = [n for n in ("mas_semillas", "tcn_aum", "gru_mascara", "bias_de_clase", "pesos_anidados")
                  if n in ideas and pasa(ideas[n]["contra_p9"])]
    if not candidatas:
        return None, None, candidatas
    if len(candidatas) > 1:
        combinada = combinar(candidatas, pliegues)
        if combinada is not None and pasa(combinada["contra_p9"]):
            ideas["combinacion"] = combinada
            return "combinacion", combinada["receta"], candidatas
    mejor = max(candidatas, key=lambda n: ideas[n]["resumen"]["top1"])
    return mejor, receta_de_idea(mejor), candidatas


def receta_de_idea(nombre, nombres=None):
    """Receta congelable: miembros, pesos de bloque y τ (lo post-hoc se fija con los 6 pliegues)."""
    nombres = set(nombres or [nombre])
    grus = GRUS_P9 + (GRUS_EXTRA if "mas_semillas" in nombres else [])
    if "gru_mascara" in nombres:
        grus = GRUS_MASCARA + (GRUS_EXTRA if "mas_semillas" in nombres else [])
    tcns = (TCNS_AUM if "tcn_aum" in nombres else TCNS_P9) + (TCNS_EXTRA if "mas_semillas" in nombres else [])
    return {"grus": grus, "tcns": tcns, "pesos_bloques": "anidados" if "pesos_anidados" in nombres else [1 / 3] * 3,
            "bias_de_clase": "bias_de_clase" in nombres}


def logits_de_receta(r, pliegues, y_de, referencia_pliegues):
    """{persona: logits} de una receta; los pesos y τ se eligen con `referencia_pliegues`
    (en selección, anidado; en confirmación, los 6 de selección)."""
    todos = list(dict.fromkeys(referencia_pliegues + pliegues))
    y_todos, _ = p9.etiquetas(todos)
    bloques = {p: bloques_de(r["grus"], r["tcns"], p) for p in todos}
    if r["pesos_bloques"] == "anidados":
        if pliegues == referencia_pliegues:
            L, _ = pesos_anidados(bloques, y_todos, pliegues)
        else:
            w = max(MALLA, key=lambda w: np.mean([top1(sum(a * b for a, b in zip(w, bloques[q])), y_todos[q])
                                                  for q in referencia_pliegues]))
            L = {p: sum(a * b for a, b in zip(w, bloques[p])) for p in todos}
    else:
        L = {p: sum(a * b for a, b in zip(r["pesos_bloques"], bloques[p])) for p in todos}
    if r["bias_de_clase"]:
        if pliegues == referencia_pliegues:
            L, _ = bias_anidado(L, y_todos, pliegues)
        else:
            prior = ajustar_bias_de_clase(np.concatenate([L[q] for q in referencia_pliegues]))
            tau = max(TAUS, key=lambda t: np.mean([top1(logit_ajustado(L[q], prior, t), y_todos[q])
                                                   for q in referencia_pliegues]))
            L = {p: logit_ajustado(L[p], prior, tau) for p in todos}
    return {p: L[p] for p in pliegues}


def combinar(candidatas, pliegues):
    r = receta_de_idea(None, candidatas)
    if not disponible(receta(r["grus"], r["tcns"]), pliegues):
        return None
    y_de, K = p9.etiquetas(pliegues)
    pesos_p9, _ = receta_p9()
    ref = metricas({p: logits(pesos_p9, p) for p in pliegues}, y_de, K)
    L = logits_de_receta(r, list(pliegues), y_de, list(pliegues))
    return con_resumen(metricas(L, y_de, K), ref, {"ideas": candidatas, "receta": r})


def imprimir(ideas):
    for nombre, r in ideas.items():
        c = r.get("contra_p9") or r.get("contra_gru_sola")
        texto = f"{nombre:28s} top1 {r['resumen']['top1']:.4f} top5 {r['resumen']['top5']:.4f}"
        if c:
            texto += (f"  Δ {c['diferencia_top1_media']:+.4f} mejoran {c['personas_que_mejoran']}/{c['personas']}"
                      f" p {c['p_wilcoxon']:.3f}")
        print(texto)


def seleccionar():
    if SALIDA_CONFIRMACION.exists():
        raise SystemExit("la confirmación de P10 ya se hizo: la selección no se vuelve a correr")
    pliegues = list(SELECCION)
    ideas, ref, y_de, K, no_adoptable = evaluar_ideas(pliegues)
    destilacion = evaluar_destilacion(pliegues, ref, y_de, K)
    podas = evaluar_podas(pliegues, ref, y_de, K)
    elegido, r, candidatas = elegir(ideas, pliegues)
    imprimir(ideas)
    imprimir(destilacion)
    imprimir(podas)
    print(f"pasan: {candidatas}; candidato: {elegido}")
    pesos_p9, miembros_p9 = receta_p9()
    tamiz = tamiz_cache_p9(pliegues, {p: logits(pesos_p9, p) for p in pliegues}, y_de)
    guardar_clave(SALIDA, "seleccion", {
        "pliegues": pliegues, "solo_entrenan": list(CONFIRMACION), "nunca_cargadas": ["uaemex-10", "uaemex-11"],
        "protocolo": __doc__.split("Protocolo (fijado antes de correr):")[1].split("Ideas")[0].strip(),
        "regla": __doc__.split("Regla (escrita antes de ver resultados):")[1].split("Uso:")[0].strip(),
        "mejora_minima": MEJORA_MINIMA, "investigacion": INVESTIGACION, "ideas": ideas, "pasan_la_regla": candidatas,
        "no_adoptable_bias_con_la_misma_persona": no_adoptable, "tamiz_miembros_de_p9": tamiz,
        "margen_no_inferior": MARGEN_NO_INFERIOR, "poda": podas,
        "destilacion": destilacion | {
            "maestro_reproduce_p9": reproduccion_del_maestro(pliegues),
            "tamano_json_bytes": {
                "ensamble_p9": tamano_json([(m, 1 / len(miembros_p9)) for m in miembros_p9]),
                "una_gru": tamano_json([("tres_aumgru_s0", 1.0)]),
                "una_gru+lineal": tamano_json([("tres_aumgru_s0", 0.7), ("tres_lineal", 0.3)])}},
    })
    guardar_clave(SALIDA, "candidato_congelado", {
        "idea": elegido, "receta": r, "congelado_en": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "congelado_antes_de_ver": list(CONFIRMACION) if elegido else [],
        "nota": "ninguna idea pasó la regla: se queda la receta de P9" if elegido is None else
                "se confirma en 07–09, que es el SEGUNDO uso de esas personas"})


def miembros_de(r):
    return sorted(set(r["grus"]) | set(r["tcns"]) | {"tres_lineal"})


def confirmar():
    """Una sola vez: la receta congelada y P9 en 07–09 (segundo uso de esas personas)."""
    if SALIDA_CONFIRMACION.exists():
        raise SystemExit("la confirmación de P10 ya se hizo; no se repite")
    congelado = json.loads(SALIDA.read_text())["candidato_congelado"]
    if congelado["idea"] is None:
        raise SystemExit("no hay candidato: nada que confirmar")
    r = congelado["receta"]
    faltan = [m for m in miembros_de(r) for p in CONFIRMACION if not archivo(m, p).exists()]
    if faltan:
        raise SystemExit(f"faltan miembros entrenados en 07–09: {sorted(set(faltan))}")
    pliegues = list(CONFIRMACION)
    y_de, K = p9.etiquetas(pliegues)
    pesos_p9, _ = receta_p9()
    ref = metricas({p: logits(pesos_p9, p) for p in pliegues}, y_de, K)
    L = logits_de_receta(r, pliegues, y_de, list(SELECCION))
    resultado = con_resumen(metricas(L, y_de, K), ref)
    c = resultado["contra_p9"]
    confirmado = c["diferencia_top1_media"] > 0 and c["personas_que_mejoran"] >= 2
    imprimir({"p9_congelada": con_resumen(ref, None), congelado["idea"]: resultado})
    guardar_clave(SALIDA_CONFIRMACION, "confirmacion", {
        "segundo_uso_de_07_09": True,
        "nota": "uaemex-07, 08 y 09 ya se usaron una vez para confirmar P9 (resultados/p9_confirmacion.json); "
                "este es su segundo uso, así que la estimación ya no es totalmente limpia. 10 y 11 no se cargaron.",
        "criterio": "se adopta si en 07–09 el top-1 medio sube contra P9 y mejoran al menos 2 de las 3 personas",
        "idea": congelado["idea"], "receta": r, "pliegues": pliegues,
        "p9_congelada": con_resumen(ref, None), "candidato": resultado, "confirmado": bool(confirmado)})
    print("CONFIRMADO" if confirmado else "NO CONFIRMADO")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    e = sub.add_parser("entrenar")
    e.add_argument("miembros", nargs="+")
    e.add_argument("--pliegues", choices=("seleccion", "confirmacion"), default="seleccion")
    e.add_argument("--procesos", type=int, default=p9.PROCESOS)
    m = sub.add_parser("maestro")
    m.add_argument("--procesos", type=int, default=p9.PROCESOS)
    sub.add_parser("seleccionar")
    sub.add_parser("confirmar")
    args = ap.parse_args()
    if args.orden == "entrenar":
        entrenar(args.miembros, SELECCION if args.pliegues == "seleccion" else CONFIRMACION, args.procesos)
    elif args.orden == "maestro":
        entrenar_maestro(SELECCION, args.procesos)
    elif args.orden == "seleccionar":
        seleccionar()
    else:
        confirmar()


if __name__ == "__main__":
    main()
