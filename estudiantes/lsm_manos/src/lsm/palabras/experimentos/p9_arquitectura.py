"""P9 · Arquitectura, transferencia y ensamble contra el modelo de la página (P8).

PROTOCOLO (fijado antes de correr): todo se elige SOLO con los pliegues de las
personas uaemex-01 a uaemex-06 (en cada uno se entrena con las otras 8 de
01–09, como en P8). Las personas 07, 08 y 09 nunca son pliegue de prueba aquí:
se reservan para la confirmación final. Las de prueba fija (10 y 11) ni se
cargan (comun.preparar las quita). Toda variante se compara pareada, persona
por persona, contra la referencia P8 en los mismos pliegues; la referencia se
recalcula de las probabilidades guardadas por P8 (datos/p8_cache), que salen
de los mismos pliegues y semillas.

Miembros nuevos (`MIEMBROS`, ver p9_redes.py): la GRU de P8 reescrita (para
comprobar que se reproduce), GRU bidireccional entrenada junta, de dos capas,
convolución temporal (TCN) de varios anchos, red densa sobre el resumen de la
cabeza lineal, abandono del resumen r (0.3, 0.5, 0.7), suavizado de
etiquetas, promedio de pesos de las épocas 40–59 (SWA), aumento al evaluar
(TTA) y la GRU preentrenada en ITESO y afinada en UAEMex. Se tamizó con la
semilla 0 y lo prometedor se corrió con 3 (o 6) semillas. De cada miembro se
guarda, por pliegue, el logaritmo de sus probabilidades y dos cabezas sobre su
resumen r aprendido: prototipos (coseno con la media de cada glosa) y vecino
más cercano por glosa (coseno máximo).

Cada variante es softmax(Σ wᵢ zᵢ) con zᵢ el log de las probabilidades (o el
coseno de una cabeza de prototipos), igual que modelos.combinar.

Uso:
    python -m lsm.palabras.experimentos.p9_arquitectura preentrenar datos/secuencias_iteso.npz
    python -m lsm.palabras.experimentos.p9_arquitectura entrenar datos/secuencias_uaemex.npz \\
        --miembros red_gru_s0 tcn_s0 [--pliegues uaemex-01 uaemex-02] [--procesos 2]
    python -m lsm.palabras.experimentos.p9_arquitectura reportar datos/secuencias_uaemex.npz
"""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, replace
from functools import partial
from pathlib import Path

import numpy as np

from redneuronal import recurrente

from ...experimentos.comun import entorno
from ..aumento import aumentar
from ..conjunto import cargar
from ..modelos import ConfigLineal, Estandar, resumen_temporal, softmax_filas
from ..secuencias import D_CON_GEOMETRIA, D, con_geometria
from . import p9_redes
from .comun import evaluar, log_seguro, medias, preparar, pruebas_pareadas

TRAMOS = ConfigLineal().tramos
PLIEGUES_SELECCION = tuple(f"uaemex-{i:02d}" for i in range(1, 7))
RESERVADAS = ("uaemex-07", "uaemex-08", "uaemex-09")
CACHE = Path("datos/p9_arquitectura_cache")
CACHE_P8 = Path("datos/p8_cache")
PRE_ITESO = CACHE / "iteso"
P8_GRUS = [f"geo_apagar_s{s}" for s in range(3)] + [f"geo_apagar_inv_s{s}" for s in range(3)]
REFERENCIA = {**{f"p8/{n}": 0.5 / 6 for n in P8_GRUS}, "p8/lineal_aumento": 0.5}


@dataclass
class ConfigRed:
    arquitectura: str = "gru"
    oculta: int = 128
    epocas: int = 60
    lote: int = 32
    eta: float = 2e-3
    mu: float = 1e-5
    geometria: bool = True
    apagar: float = 0.15
    invertir: bool = False
    velocidad: bool = False  # agregar x_t − x_{t−1} a cada momento (otra entrada para el ensamble)
    abandono: float = 0.0  # probabilidad de apagar cada número del resumen r al entrenar
    suavizar: float = 0.0  # suavizado de etiquetas: objetivo (1 − ε)·one-hot + ε/K
    swa_desde: int = -1  # ≥ 0: los pesos finales son el promedio desde esa época (SWA)
    preentrenada: str = ""  # npz con la capa "a." de una GRU preentrenada (ITESO)
    semilla: int = 0


class ModeloRed:
    """Como modelos.ModeloGRU (mismo aumento, mismo orden de números al azar:
    con arquitectura "gru" y sin abandono ni SWA reproduce a la GRU de P8),
    pero con las redes de p9_redes."""

    def __init__(self, config=ConfigRed()):
        self.config = config

    def entrada(self, X):
        X = con_geometria(X) if self.config.geometria else X
        if self.config.velocidad:
            X = np.concatenate([X, np.diff(X, axis=1, prepend=X[:, :1])], axis=2)
        if self.config.arquitectura == "densa":  # un solo «momento»: el resumen de la cabeza lineal
            return resumen_temporal(X, TRAMOS)[:, None, :]
        return X[:, ::-1] if self.config.invertir else X

    def _inicial(self, X, K):
        """Parámetros iniciales. Con `preentrenada`, todo menos la capa de salida
        (V, c) sale del preentrenamiento; la estandarización es siempre la de
        UAEMex, que absorbe la diferencia entre cámaras."""
        c = self.config
        Xin = self.entrada(X)
        self.estandar = Estandar.ajustar(Xin)
        if c.arquitectura == "gru":
            red = recurrente.gru_inicial(Xin.shape[-1], c.oculta, K, c.semilla)
            p = {(k if k in ("V", "c") else "a." + k): v for k, v in red.p.items()}
        else:
            p = p9_redes.red_inicial(c.arquitectura, Xin.shape[-1], c.oculta, K, c.semilla)
        if c.preentrenada:
            with np.load(c.preentrenada) as z:
                p.update({k: z[k] for k in z.files if k in p and k not in ("V", "c")})
        return p

    def ajustar(self, X, y, K):
        c = self.config
        p = self._inicial(X, K)
        rng = np.random.default_rng(c.semilla)
        opt = recurrente.Adam(eta=c.eta)
        Y = (1 - c.suavizar) * np.eye(K)[:, y] + c.suavizar / K
        promedio, n_promedio = None, 0
        for epoca in range(c.epocas):
            Xe = np.transpose(self.estandar(self.entrada(aumentar(X, rng, c.apagar))), (1, 2, 0))
            orden = rng.permutation(len(y))
            for i in range(0, len(y), c.lote):
                idx = orden[i:i + c.lote]
                mascara = None
                if c.abandono:
                    mascara = (rng.random((p["V"].shape[1], len(idx))) >= c.abandono) / (1 - c.abandono)
                _, g = p9_redes.gradiente(p, Xe[:, :, idx], Y[:, idx], c.arquitectura, c.mu, mascara)
                opt.paso(p, g)
            if 0 <= c.swa_desde <= epoca:
                n_promedio += 1
                promedio = {k: v.copy() for k, v in p.items()} if promedio is None else {
                    k: promedio[k] + (p[k] - promedio[k]) / n_promedio for k in p}
        self.p = promedio if promedio is not None else p
        return self

    def _lotes(self, X, funcion):
        Xe = np.transpose(self.estandar(self.entrada(X)), (1, 2, 0))
        return np.concatenate([funcion(self.p, Xe[:, :, i:i + 512], self.config.arquitectura).T
                               for i in range(0, Xe.shape[2], 512)])

    def probabilidades(self, X):
        return self._lotes(X, p9_redes.predecir)

    def resumen(self, X):
        return self._lotes(X, p9_redes.resumen)


def _normalizar(F):
    return F / (np.linalg.norm(F, axis=1, keepdims=True) + 1e-12)


def cabezas_de_resumen(modelo, X_ent, y_ent, X_val, K):
    """Prototipos y vecino más cercano por glosa sobre el resumen r aprendido,
    estandarizado con el entrenamiento y normalizado (coseno)."""
    R_ent, R_val = modelo.resumen(X_ent), modelo.resumen(X_val)
    est = Estandar.ajustar(R_ent[:, None, :])
    N_ent, N_val = _normalizar(est(R_ent)), _normalizar(est(R_val))
    S = N_val @ N_ent.T
    proto = np.zeros((len(X_val), K))
    vecino = np.full((len(X_val), K), -1.0)
    for k in range(K):
        de_k = y_ent == k
        if de_k.any():
            centro = N_ent[de_k].mean(axis=0)
            proto[:, k] = N_val @ (centro / (np.linalg.norm(centro) + 1e-12))
            vecino[:, k] = S[:, de_k].max(axis=1)
    return {"proto": proto, "vecino": vecino}


# ---------------------------------------------------------------- miembros

def _red(**config):
    return partial(ModeloRed, ConfigRed(**config))


def _con_semillas(prefijo, semillas=(0,), **config):
    return {f"{prefijo}_s{s}": _red(semilla=s, **config) for s in semillas}


TCN = {"arquitectura": "tcn"}
# Los miembros que se entrenaron (el tamiz con la semilla 0; 3 o 6 semillas para lo prometedor).
# «ab» = abandono del resumen r (0.3, o 0.5/0.7 si lleva número); «swa» = promedio de pesos desde la época 40.
MIEMBROS = {
    # La GRU de P8 (geometría, apagar 0.15), reescrita: reproduce datos/p8_cache/geo_apagar_s0.
    **_con_semillas("red_gru"),
    **_con_semillas("bigru", arquitectura="bigru"),
    **_con_semillas("gru2", arquitectura="gru2"),
    **_con_semillas("gru_ab", abandono=0.3),
    **_con_semillas("gru_ab50", abandono=0.5),
    **_con_semillas("gru_swa", swa_desde=40),
    **_con_semillas("gru_ab50_swa", range(3), abandono=0.5, swa_desde=40),
    **_con_semillas("gru_inv_ab50_swa", range(3), invertir=True, abandono=0.5, swa_desde=40),
    "iteso_gru_s0": _red(preentrenada=str(PRE_ITESO / "gru_s0.npz")),
    **_con_semillas("tcn", **TCN),
    **_con_semillas("tcn_ab", range(3), **TCN, abandono=0.3),
    **_con_semillas("tcn_ab_ls", **TCN, abandono=0.3, suavizar=0.1),
    **_con_semillas("tcn256_ab", **TCN, oculta=256, abandono=0.3),
    **_con_semillas("tcn_ab50", range(3), **TCN, abandono=0.5),
    **_con_semillas("tcn_ab70", **TCN, abandono=0.7),
    **_con_semillas("tcn64_ab50", **TCN, oculta=64, abandono=0.5),
    **_con_semillas("tcn_inv_ab50", **TCN, invertir=True, abandono=0.5),
    **_con_semillas("tcn_vel_ab50", **TCN, velocidad=True, abandono=0.5),
    **_con_semillas("tcn_ab50_e100", **TCN, abandono=0.5, epocas=100),
    **_con_semillas("tcn_ab50_swa", range(6), **TCN, abandono=0.5, swa_desde=40),
    **_con_semillas("tcn_ab50_swa20", **TCN, abandono=0.5, swa_desde=20),
    **_con_semillas("tcn_inv_ab50_swa", **TCN, invertir=True, abandono=0.5, swa_desde=40),
    **_con_semillas("tcn64_ab50_swa", range(3), **TCN, oculta=64, abandono=0.5, swa_desde=40),
    **_con_semillas("tcn_ab70_swa", **TCN, abandono=0.7, swa_desde=40),
    **_con_semillas("tcn_ab50_e100_swa", **TCN, abandono=0.5, epocas=100, swa_desde=40),
    "iteso_tcn_ab50_swa_s0": _red(**TCN, abandono=0.5, swa_desde=40,
                                  preentrenada=str(PRE_ITESO / "tcn_ab50_swa_s0.npz")),
    **_con_semillas("densa_ab", arquitectura="densa", oculta=256, abandono=0.5),
}


# ---------------------------------------------------------------- preentrenar en ITESO

PREENTRENAMIENTOS = {"gru": ConfigRed(), "tcn_ab50_swa": ConfigRed(**TCN, abandono=0.5, swa_desde=40)}


def preentrenar(ruta_iteso, red, semillas):
    """La red `red` (PREENTRENAMIENTOS) por semilla sobre los 2,159 videos de
    ITESO (42 glosas). No depende de ningún pliegue de UAEMex: ITESO nunca se
    evalúa. Guarda todo menos la capa de salida."""
    datos = cargar([ruta_iteso])
    glosas = sorted(set(datos.glosa))
    y = np.array([glosas.index(g) for g in datos.glosa])
    PRE_ITESO.mkdir(parents=True, exist_ok=True)
    for s in semillas:
        modelo = ModeloRed(replace(PREENTRENAMIENTOS[red], semilla=s)).ajustar(datos.X, y, len(glosas))
        acierto = float(np.mean(modelo.probabilidades(datos.X).argmax(axis=1) == y))
        archivo = PRE_ITESO / f"{red}_s{s}.npz"
        np.savez(archivo, **{k: v for k, v in modelo.p.items() if k not in ("V", "c")})
        print(f"preentrenada {archivo}: acierto en su propio entrenamiento {acierto:.3f}", flush=True)


# ---------------------------------------------------------------- entrenar por pliegue

def _archivo(nombre, persona):
    return CACHE / nombre / f"{persona}.npz"


COPIAS_TTA = 8


def log_con_aumento(modelo, X, copias=COPIAS_TTA, semilla=1234):
    """Aumento al evaluar (TTA): promedio del log de las probabilidades de la
    seña original y de `copias` versiones aumentadas (sin apagar cuadros)."""
    rng = np.random.default_rng(semilla)
    return np.mean([log_seguro(modelo.probabilidades(X))] +
                   [log_seguro(modelo.probabilidades(aumentar(X, rng))) for _ in range(copias)], axis=0)


def _pliegue(tarea):
    nombre, X, y, es_val, K, persona = tarea
    modelo = MIEMBROS[nombre]().ajustar(X[~es_val], y[~es_val], K)
    puntajes = {"log": log_seguro(modelo.probabilidades(X[es_val])), "log_tta": log_con_aumento(modelo, X[es_val])}
    puntajes.update(cabezas_de_resumen(modelo, X[~es_val], y[~es_val], X[es_val], K))
    archivo = _archivo(nombre, persona)
    archivo.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(archivo, **puntajes)
    top1 = float(np.mean(puntajes["log"].argmax(axis=1) == y[es_val]))
    return nombre, persona, top1


def entrenar(ruta, miembros, pliegues, procesos):
    assert not set(pliegues) & set(RESERVADAS), "07–09 se reservan para la confirmación final"
    assert set(pliegues) <= set(PLIEGUES_SELECCION)
    datos, y, glosas, _ = preparar([ruta])
    tareas = [(n, datos.X, y, datos.persona == p, len(glosas), p) for n in miembros for p in pliegues
              if not _archivo(n, p).exists()]
    print(f"{len(tareas)} entrenamientos pendientes", flush=True)
    with ProcessPoolExecutor(procesos) as ejecutor:
        for nombre, persona, top1 in ejecutor.map(_pliegue, tareas):
            print(f"  {nombre} {persona}: top1 {top1:.3f}", flush=True)


# ---------------------------------------------------------------- reportar

def puntajes(clave, persona):
    """«p8/miembro» (log P de datos/p8_cache), «miembro» (log P) o «miembro~cabeza»."""
    if clave.startswith("p8/"):
        with np.load(CACHE_P8 / f"{clave[3:]}.npz") as z:
            return log_seguro(z[persona])
    nombre, _, cabeza = clave.partition("~")
    with np.load(_archivo(nombre, persona)) as z:
        return z[cabeza or "log"]


def disponible(clave, persona):
    if clave.startswith("p8/"):
        return True
    return _archivo(clave.partition("~")[0], persona).exists()


class Puntajes:
    """Caché en memoria de los puntajes por (clave, persona)."""

    def __init__(self):
        self._memoria = {}

    def __call__(self, clave, persona):
        if (clave, persona) not in self._memoria:
            self._memoria[clave, persona] = puntajes(clave, persona)
        return self._memoria[clave, persona]


def probabilidades(pesos, persona, leer):
    return softmax_filas(sum(w * leer(c, persona) for c, w in pesos.items() if w))


def por_persona(pesos, personas, y_de, K, leer):
    return {p: evaluar(probabilidades(pesos, p, leer), y_de[p], K) for p in personas}


def comparacion(antes, despues):
    personas = sorted(antes)
    d = np.array([despues[p]["top1"] - antes[p]["top1"] for p in personas])
    return {
        "diferencia_top1_media": float(d.mean()),
        "diferencia_top5_media": float(np.mean([despues[p]["top5"] - antes[p]["top5"] for p in personas])),
        "mejoran": int((d > 0).sum()), "empeoran": int((d < 0).sum()), "personas": len(personas),
        **pruebas_pareadas(d),
        "diferencias": [round(float(x), 4) for x in d],
    }


def mezcla(base, extra, alfa):
    """(1 − α)·base + α·extra, con extra un dict de pesos que suma 1."""
    return {**{c: (1 - alfa) * w for c, w in base.items()},
            **{c: alfa * w + (1 - alfa) * base.get(c, 0) for c, w in extra.items()}}


def promedio(claves, peso=1.0):
    return {c: peso / len(claves) for c in claves}


def seleccion_anidada(candidatos, personas, y_de, K, leer):
    """Para cada persona, elige el candidato (dict de pesos) con mejor top-1 medio
    en las OTRAS personas de selección y lo evalúa en ella: estima cuánto de la
    ganancia de elegir pesos sobre 01–06 es real."""
    tabla = {nombre: por_persona(pesos, personas, y_de, K, leer) for nombre, pesos in candidatos.items()}
    resultado, elegidos = {}, {}
    for p in personas:
        otras = [q for q in personas if q != p]
        mejor = max(tabla, key=lambda n: np.mean([tabla[n][q]["top1"] for q in otras]))
        elegidos[p] = mejor
        resultado[p] = tabla[mejor][p]
    return resultado, elegidos, tabla


def variantes_fijas():
    """Cada miembro solo (y sus cabezas de prototipos y vecino), agregado a P8 con
    peso 0.15; y, para las familias con 3 semillas, su promedio, agregado a P8
    con peso 0.25 o en lugar de las GRU de P8."""
    v = {"p8_pagina": REFERENCIA,
         "p8_6_grus": promedio([f"p8/{n}" for n in P8_GRUS]),
         "p8_geo_apagar_s0": {"p8/geo_apagar_s0": 1.0},
         "p8_lineal_aumento": {"p8/lineal_aumento": 1.0}}
    for m in MIEMBROS:  # tamiz con una semilla
        v[m] = {m: 1.0}
        v[m + "~proto"] = {m + "~proto": 1.0}
        v[m + "~vecino"] = {m + "~vecino": 1.0}
        v[f"p8+{m}"] = mezcla(REFERENCIA, {m: 1.0}, 0.15)
    familias = sorted({n.rsplit("_s", 1)[0] for n in MIEMBROS})
    for f in familias:
        semillas = [n for n in MIEMBROS if n.rsplit("_s", 1)[0] == f][:3]
        if len(semillas) < 3:
            continue
        v[f"{f}_3"] = promedio(semillas)
        v[f"{f}_3~proto"] = promedio([s + "~proto" for s in semillas])
        v[f"p8+{f}_3"] = mezcla(REFERENCIA, promedio(semillas), 0.25)
        v[f"p8_grus->{f}_3"] = {**promedio(semillas, 0.5), "p8/lineal_aumento": 0.5}
    return v


def evaluar_variantes(variantes, personas, y_de, K, leer):
    """Cada variante contra P8; un miembro solo, además, contra una GRU de P8 (semilla 0)."""
    referencia = por_persona(REFERENCIA, personas, y_de, K, leer)
    una_gru = por_persona({"p8/geo_apagar_s0": 1.0}, personas, y_de, K, leer)
    salida = {}
    for nombre, pesos in variantes.items():
        if not all(disponible(c, p) for c in pesos for p in personas):
            continue
        r = por_persona(pesos, personas, y_de, K, leer)
        salida[nombre] = {"pesos": pesos, "resumen": medias(r),
                          "top1_por_persona": {p: round(r[p]["top1"], 4) for p in personas},
                          "contra_p8": comparacion(referencia, r)}
        if len(pesos) == 1:
            salida[nombre]["contra_una_gru_p8"] = comparacion(una_gru, r)
    return salida


def num_parametros(config, K):
    """Parámetros de la red (con su parte de V y c) y de su estandarización: lo que
    pesaría en el JSON de la página."""
    d = D_CON_GEOMETRIA if config.geometria else D
    d *= 2 if config.velocidad else 1
    if config.arquitectura == "densa":
        d *= 4 + sum(TRAMOS)
    p = p9_redes.red_inicial(config.arquitectura, d, config.oculta, K)
    return int(sum(v.size for v in p.values()) + 2 * d)


def reproduccion(personas, leer):
    """La GRU reescrita contra las probabilidades guardadas por P8 (mismas semillas)."""
    pares = {f"red_gru_s{s}": f"p8/geo_apagar_s{s}" for s in range(3)}
    pares.update({f"red_gru_inv_s{s}": f"p8/geo_apagar_inv_s{s}" for s in range(3)})
    salida = {}
    for nuevo, viejo in pares.items():
        hechos = [p for p in personas if disponible(nuevo, p)]
        if hechos:
            salida[nuevo] = max(float(np.abs(np.exp(leer(nuevo, p)) - np.exp(leer(viejo, p))).max()) for p in hechos)
    return {"diferencia_maxima_en_probabilidades": salida, "contra": pares}


def reportar(ruta, pliegues, salida):
    assert set(pliegues) <= set(PLIEGUES_SELECCION) and not set(pliegues) & set(RESERVADAS)
    datos, y, glosas, prueba = preparar([ruta])
    K = len(glosas)
    y_de = {p: y[datos.persona == p] for p in pliegues}
    leer = Puntajes()
    variantes = evaluar_variantes({**variantes_fijas(), **variantes_buscadas()}, pliegues, y_de, K, leer)
    for nombre, v in sorted(variantes.items(), key=lambda kv: -kv[1]["resumen"]["top1"]):
        c = v["contra_p8"]
        print(f"{nombre:42s} top1 {v['resumen']['top1']:.3f} top5 {v['resumen']['top5']:.3f}  "
              f"Δ {c['diferencia_top1_media']:+.3f}  mejoran {c['mejoran']}/{c['personas']}  p {c['p_wilcoxon']:.3f}")
    anidadas = {}
    for nombre, candidatos in busquedas_de_pesos().items():
        if not all(disponible(cl, p) for pesos in candidatos.values() for cl in pesos for p in pliegues):
            continue
        r, elegidos, tabla = seleccion_anidada(candidatos, pliegues, y_de, K, leer)
        referencia = por_persona(REFERENCIA, pliegues, y_de, K, leer)
        mejor = max(tabla, key=lambda n: medias(tabla[n])["top1"])
        anidadas[nombre] = {
            "candidatos": {n: {"pesos": pesos, "top1": medias(tabla[n])["top1"]} for n, pesos in candidatos.items()},
            "mejor_en_01_06": mejor, "mejor_top1_en_01_06": medias(tabla[mejor])["top1"],
            "anidada": {"elegido_por_persona": elegidos, "resumen": medias(r), "contra_p8": comparacion(referencia, r)},
        }
        print(f"[anidada] {nombre}: elegido en 01–06 {mejor} ({anidadas[nombre]['mejor_top1_en_01_06']:.3f}); "
              f"estimación anidada {medias(r)['top1']:.3f}")
    resultado = {
        "experimento": "P9 arquitectura, transferencia y ensamble (selección solo en pliegues uaemex-01..06)",
        "protocolo": {"pliegues_de_seleccion": list(pliegues), "reservadas_para_confirmar": list(RESERVADAS),
                      "prueba_fija_sin_cargar": prueba,
                      "entrenamiento_de_cada_pliegue": "las otras 8 personas de uaemex-01..09",
                      "referencia": "P8 (modelo de la página) recalculado de datos/p8_cache en los mismos pliegues"},
        "datos": {"archivo": str(ruta), "glosas": K},
        "referencia_p8": {"pesos": REFERENCIA, "resumen": medias(por_persona(REFERENCIA, pliegues, y_de, K, leer)),
                          "top1_por_persona": {p: r["top1"] for p, r in
                                               por_persona(REFERENCIA, pliegues, y_de, K, leer).items()}},
        "reproduccion_de_p8": reproduccion(pliegues, leer),
        "miembros": {n: {**asdict(f.args[0]), "parametros": num_parametros(f.args[0], K)}
                     for n, f in MIEMBROS.items() if all(disponible(n, p) for p in pliegues)},
        "variantes": variantes,
        "busquedas_de_pesos": anidadas,
        "recomendacion": recomendacion(variantes, K),
        "puntajes_por_pliegue": {
            "carpeta": str(CACHE),
            "formato": "datos/p9_arquitectura_cache/<miembro>/<persona>.npz con 'log' (log P, n × 249; filas en el "
                       "orden de comun.preparar para esa persona, glosas en orden alfabético), 'log_tta' (con aumento "
                       "al evaluar, solo los miembros entrenados después de agregarlo), 'proto' y 'vecino' (coseno, "
                       "se usan como logits). Las claves 'p8/<miembro>' son datos/p8_cache/<miembro>.npz.",
            "combinar": "softmax(Σ peso · puntaje) con los pesos de la variante (equivale a modelos.combinar)"},
        "entorno": entorno(),
    }
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(resultado, indent=2, ensure_ascii=False))
    print(f"escrito {salida}")


LINEAL = "p8/lineal_aumento"
BLOQUES = {
    "p8_grus": [f"p8/{n}" for n in P8_GRUS],
    "grus_ab50_swa": [f"gru_ab50_swa_s{s}" for s in range(3)] + [f"gru_inv_ab50_swa_s{s}" for s in range(3)],
    "tcn_ab50": [f"tcn_ab50_s{s}" for s in range(3)],
    "tcn_ab50_swa": [f"tcn_ab50_swa_s{s}" for s in range(3)],
    "tcn_ab50_swa_6": [f"tcn_ab50_swa_s{s}" for s in range(6)],
    "tcn64_ab50_swa": [f"tcn64_ab50_swa_s{s}" for s in range(3)],
}


def bloques(*pares):
    """{clave: peso} de (bloque, peso del bloque) repartido por igual entre sus miembros."""
    pesos = {}
    for bloque, w in pares:
        pesos.update(promedio(BLOQUES[bloque], w) if bloque in BLOQUES else {bloque: w})
    return pesos


RECOMENDADA = "tercios:p8_grus+tcn_ab50_swa+lineal"
ALTERNATIVA_CHICA = "tcn_ab50_swa+lineal"


def recomendacion(variantes, K):
    """La receta que se recomienda llevar a la página y su costo, con los números del json."""
    tcn = MIEMBROS["tcn_ab50_swa_s0"].args[0]
    gru = MIEMBROS["red_gru_s0"].args[0]
    lineal = (4 + sum(TRAMOS)) * D_CON_GEOMETRIA * (K + 2)
    return {
        "variante": RECOMENDADA,
        "resultado": variantes.get(RECOMENDADA),
        "receta": "Las 6 GRU de P8 y su cabeza lineal con aumento, sin cambios, más 3 TCN (p9_redes, arquitectura "
                  "'tcn': convoluciones de núcleo 3 con dilataciones 1, 2, 4, 128 canales, ReLU y residuales; resumen "
                  "r = [media; máximo] en el tiempo) con la misma entrada que las GRU (geometría, apagar 0.15, aumento "
                  "de P8), abandono 0.5 en r al entrenar, Adam η = 2e-3, μ = 1e-5, lote 32, 60 épocas y pesos finales "
                  "= promedio de los pesos al final de las épocas 40 a 59 (SWA), semillas 0, 1 y 2. Pesos del "
                  "ensamble: 1/3 al bloque de GRU (1/18 cada una), 1/3 a las TCN (1/9 cada una) y 1/3 a la cabeza "
                  "lineal; todo en la misma capa softmax única (modelos.combinar).",
        "como_en_js": "Cada TCN: x estandarizada (T × D); por capa A[t] = Σ_j W_j x[t + (j−1)·dil] + b con ceros fuera "
                      "de la seña, h = ReLU(A) (+ la entrada de la capa desde la segunda); r = [media_t h; max_t h]. "
                      "r entra en la capa softmax única igual que el resumen [h_T; h̄] de cada GRU.",
        "parametros": {"gru": num_parametros(gru, K), "tcn": num_parametros(tcn, K), "lineal_aprox": lineal,
                       "p8": 6 * num_parametros(gru, K) + lineal,
                       "recomendada": 6 * num_parametros(gru, K) + 3 * num_parametros(tcn, K) + lineal},
        "alternativa_chica": {"variante": ALTERNATIVA_CHICA, "resultado": variantes.get(ALTERNATIVA_CHICA),
                              "parametros": 3 * num_parametros(tcn, K) + lineal},
    }


def variantes_buscadas():
    """Combinaciones nombradas por su receta: P8 más un bloque nuevo (con peso α
    para el bloque nuevo), o bloques en tercios (pesos fijados de antemano)."""
    v = {}
    for nuevo in ("tcn_ab50", "tcn_ab50_swa", "tcn_ab50_swa_6", "tcn64_ab50_swa", "grus_ab50_swa"):
        for alfa in (0.1, 0.2, 0.3, 0.4, 0.5):
            v[f"p8+{nuevo}_a{alfa}"] = mezcla(REFERENCIA, promedio(BLOQUES[nuevo]), alfa)
        v[f"{nuevo}+lineal"] = bloques((nuevo, 0.5), (LINEAL, 0.5))
        v[f"{nuevo}_solo"] = bloques((nuevo, 1.0))
    v["p8+tcn_ab50_3~tta_a0.2"] = mezcla(REFERENCIA, promedio([t + "~log_tta" for t in BLOQUES["tcn_ab50"]]), 0.2)
    tercio = 1 / 3
    for grus in ("p8_grus", "grus_ab50_swa"):
        for tcn in ("tcn_ab50", "tcn_ab50_swa", "tcn_ab50_swa_6", "tcn64_ab50_swa"):
            v[f"tercios:{grus}+{tcn}+lineal"] = bloques((grus, tercio), (tcn, tercio), (LINEAL, tercio))
    return v


def simplex(paso):
    """Ternas (gru, tcn, lineal) ≥ 0 que suman 1, en la rejilla de `paso`."""
    n = round(1 / paso)
    return [(i / n, j / n, (n - i - j) / n) for i in range(n + 1) for j in range(n + 1 - i)]


def busquedas_de_pesos():
    """Pesos de tres bloques (GRU, TCN, cabeza lineal) en una rejilla de 0.05; la
    selección anidada dice cuánto de la ganancia de elegirlos en 01–06 se
    sostiene en una persona que no se usó para elegir."""
    busquedas = {}
    for grus, tcn in (("p8_grus", "tcn_ab50"), ("p8_grus", "tcn_ab50_swa"), ("grus_ab50_swa", "tcn_ab50_swa")):
        busquedas[f"rejilla:{grus}+{tcn}+lineal"] = {
            f"gru{a:.2f}_tcn{b:.2f}_lin{c:.2f}": bloques((grus, a), (tcn, b), (LINEAL, c)) for a, b, c in simplex(0.05)}
    busquedas["alfa:p8+tcn_ab50_swa"] = {f"a{a:.2f}": mezcla(REFERENCIA, promedio(BLOQUES["tcn_ab50_swa"]), a)
                                         for a in np.arange(0, 0.61, 0.05)}
    return busquedas


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    a = sub.add_parser("preentrenar")
    a.add_argument("iteso", type=Path)
    a.add_argument("--red", choices=list(PREENTRENAMIENTOS), default="gru")
    a.add_argument("--semillas", type=int, nargs="+", default=[0, 1, 2])
    b = sub.add_parser("entrenar")
    b.add_argument("uaemex", type=Path)
    b.add_argument("--miembros", nargs="+", required=True)
    b.add_argument("--pliegues", nargs="+", default=list(PLIEGUES_SELECCION))
    b.add_argument("--procesos", type=int, default=2)
    c = sub.add_parser("reportar")
    c.add_argument("uaemex", type=Path)
    c.add_argument("--pliegues", nargs="+", default=list(PLIEGUES_SELECCION))
    c.add_argument("--salida", type=Path, default=Path("resultados/p9_arquitectura.json"))
    args = ap.parse_args()
    if args.orden == "preentrenar":
        preentrenar(args.iteso, args.red, args.semillas)
    elif args.orden == "entrenar":
        entrenar(args.uaemex, args.miembros, args.pliegues, args.procesos)
    else:
        reportar(args.uaemex, args.pliegues, args.salida)


if __name__ == "__main__":
    main()
