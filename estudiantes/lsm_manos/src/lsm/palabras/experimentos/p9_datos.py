"""P9 · Familia datos/entrada: ¿qué cambio en la entrada sube el ensamble de P8?

Protocolo de esta ronda (fijado antes de correr, para no inflar el número):
- Se eligen ideas e hiperparámetros SOLO con los pliegues de las personas
  uaemex-01 a uaemex-06 (en cada uno se entrena con las demás de 01–09).
- uaemex-07, 08 y 09 entrenan pero nunca son pliegue de prueba aquí: quedan
  para la confirmación final. uaemex-10 y 11 no se tocan (preparar las quita).
- Toda variante se compara pareada por persona contra la referencia P8 (el
  modelo de la página, sin ITESO) reentrenada aquí con las mismas semillas.

Extracciones (todas de las mismas fotos y en el mismo orden):
- normal: datos/secuencias_uaemex.npz (la de la página).
- recortes: extraer.py --recortes; contiene todas las manos de la normal más
  las que se hallaron en recortes (15.1 % → 3.9 % de cuadros sin mano).
- filtrada: la normal más solo las manos de los recortes cuyo largo de palma
  está entre 0.5 y 1.6 veces la mediana de la seña en la normal (los umbrales
  salen de la distribución de las manos de la imagen completa, no del acierto:
  ahí el 5–95 % va de 0.42 a 1.45).
Opciones de la secuencia (secuencia_p9; con las de omisión es idéntica a
secuencias.secuencia, se comprueba al cargar):
- hueco: largo máximo de un hueco sin mano que se interpola (P8: 3 cuadros);
- extremos: «sostener» copia la primera/última mano vista a los cuadros sin
  mano del inicio y del final (en vez de ceros);
- arco: remuestrear por mitad tiempo y mitad recorrido de las muñecas, para
  que la seña hecha rápido o lento quede parecida;
- cara: dos columnas más, la nariz en el marco del cuerpo, para la posición
  de la mano respecto a la cara.
Features dentro del modelo (después del aumento, como la geometría):
- mov: velocidad y aceleración de las dos muñecas (8 columnas);
- cara: muñeca menos nariz, por mano (4 columnas).

Uso:
    python -m lsm.palabras.experimentos.p9_datos entrenar <miembro> ... [--procesos 2]
    python -m lsm.palabras.experimentos.p9_datos evaluar   # escribe resultados/p9_datos.json
"""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

from ...experimentos.comun import entorno
from ...features import normalizar
from ..conjunto import (cargar, centros_por_persona, corregir_aspecto, cortes, dominancia_por_persona, filtrada,
                        glosa_de, leer_secuencias, leer_vocabulario, personas_de, personas_de_prueba)
from ..modelos import (ConfigGRU, ConfigLineal, ModeloGRU, ModeloLineal, combinar, resumen_temporal)
from ..secuencias import (POR_MANO, D, T, con_geometria, preparar_sena, remuestrear)
from .comun import comparacion_con_top5, evaluar, resumir_metricas

RUTAS = {"normal": Path("datos/secuencias_uaemex.npz"), "recortes": Path("datos/secuencias_uaemex_recortes.npz")}
CACHE = Path("datos/p9_datos_cache")
PROBABILIDADES = Path("datos/p9_datos_probabilidades")
PLIEGUES = tuple(f"uaemex-{i:02d}" for i in range(1, 7))
NARIZ = 0


# ---------------------------------------------------------------- extracciones

@dataclass(frozen=True)
class OpcionesSecuencia:
    hueco: int = 3
    extremos: str = "cero"  # o "sostener"
    arco: bool = False
    cara: bool = False
    t: int = T


def rellenar(bloque, presente, hueco, extremos):
    """Interpola huecos de hasta `hueco` cuadros y, con «sostener», copia la
    primera/última mano vista hacia los extremos sin mano."""
    bloque, presente = bloque.copy(), presente.copy()
    idx = np.flatnonzero(presente)
    for a, b in zip(idx[:-1], idx[1:]):
        if 1 < b - a <= hueco + 1:
            t = (np.arange(a + 1, b) - a) / (b - a)
            bloque[a + 1:b] = bloque[a] + t[:, None] * (bloque[b] - bloque[a])
            presente[a + 1:b] = True
    if extremos == "sostener" and len(idx):
        bloque[:idx[0]] = bloque[idx[0]]
        bloque[idx[-1] + 1:] = bloque[idx[-1]]
        presente[:idx[0]] = presente[idx[-1] + 1:] = True
    return bloque, presente


def tiempos_por_arco(x):
    """Nuevo eje de tiempo en [0, 1]: mitad el tiempo y mitad el recorrido
    acumulado de las dos muñecas (en anchos de hombro)."""
    munecas = x[:, [0, 1, POR_MANO, POR_MANO + 1]]
    paso = np.linalg.norm(np.diff(munecas, axis=0).reshape(-1, 2, 2), axis=-1).sum(axis=1)
    arco = np.concatenate([[0], np.cumsum(paso)])
    tiempo = np.linspace(0, 1, len(x))
    if arco[-1] < 1e-6:
        return tiempo
    return 0.5 * tiempo + 0.5 * arco / arco[-1]


def remuestrear_en(x, s, t):
    """(F, D) con tiempos crecientes s ∈ [0, 1] → (t, D) en tiempos parejos."""
    nuevo = np.linspace(0, 1, t)
    return np.stack([np.interp(nuevo, s, x[:, j]) for j in range(x.shape[1])], axis=1)


def secuencia_p9(cuerpo, manos, aspecto, dominante, centro_respaldo, op):
    """Como secuencias.secuencia (pasos 1–6) con las opciones de P9."""
    cuerpo_c, _ = corregir_aspecto(cuerpo, manos, aspecto)
    manos, centro, escala, _ = preparar_sena(cuerpo, manos, aspecto, centro_respaldo)
    espejo = dominante == 0
    F = len(manos)
    salida = np.zeros((F, D + (2 if op.cara else 0)))
    for posicion, brazo in enumerate((dominante, 1 - dominante)):
        mano = manos[:, brazo]
        presente = ~np.isnan(mano[:, 0, 0])
        bloque = np.zeros((F, POR_MANO))
        if presente.any():
            muneca = (mano[presente, 0, :2] - centro) / escala
            if espejo:
                muneca[:, 0] *= -1
            forma = np.delete(normalizar(mano[presente], brazo == 1), 0, axis=1).reshape(-1, 60)
            bloque[presente, :2] = muneca
            bloque[presente, 2:62] = forma
            bloque[presente, 62] = 1
            bloque, presente = rellenar(bloque, presente, op.hueco, op.extremos)
            bloque[~presente] = 0
        salida[:, posicion * POR_MANO:(posicion + 1) * POR_MANO] = bloque
    if op.cara:
        salida[:, D:] = nariz_en_marco(cuerpo_c, centro, escala, espejo)
    if F == 1:
        return np.repeat(salida, op.t, axis=0)
    if op.arco:
        return remuestrear_en(salida, tiempos_por_arco(salida), op.t)
    return remuestrear(salida, op.t)


def nariz_en_marco(cuerpo, centro, escala, espejo):
    """(F, 2) la nariz en el marco del cuerpo; donde no se ve, la mediana de la
    seña (y si nunca se ve, un ancho de hombro arriba del centro)."""
    nariz = (cuerpo[:, NARIZ, :2] - centro) / escala
    vista = np.isfinite(nariz[:, 0])
    respaldo = np.median(nariz[vista], axis=0) if vista.any() else np.array([0.0, -1.0])
    nariz[~vista] = respaldo
    if espejo:
        nariz[:, 0] *= -1
    return nariz


def cargar_z(z, op):
    """conjunto.cargar con secuencia_p9: X (n, t, D'), glosas y personas."""
    vocabulario = leer_vocabulario()
    personas = personas_de(z)
    respaldo = centros_por_persona(z, personas)
    dominante = dominancia_por_persona(z, personas, respaldo)
    X = np.stack([secuencia_p9(z["cuerpo"][a:b], z["manos"][a:b], float(z["aspecto"][i]), dominante[personas[i]],
                               respaldo.get(personas[i]), op) for i, (a, b) in enumerate(cortes(z))])
    glosas = np.array([glosa_de(vocabulario, d, c) for d, c in zip(z["dataset"], z["clase"])])
    return X, glosas, personas


def mezcla(normal, recortes, semilla, prob=0.5):
    """La normal más cada mano hallada solo en los recortes con probabilidad `prob`
    (por cuadro y por mano): otra extracción intermedia, como aumento de datos."""
    z = dict(normal)
    manos = normal["manos"].copy()
    nuevas = np.isfinite(recortes["manos"][:, :, 0, 0]) & ~np.isfinite(manos[:, :, 0, 0])
    aceptar = nuevas & (np.random.default_rng(semilla).random(nuevas.shape) < prob)
    manos[aceptar] = recortes["manos"][aceptar]
    z["manos"] = manos
    return z


@lru_cache(maxsize=None)
def _crudos(fuente):
    if fuente == "filtrada":
        return filtrada(_crudos("normal"), _crudos("recortes"))
    if fuente.startswith("mezcla"):
        return mezcla(_crudos("normal"), _crudos("recortes"), int(fuente.removeprefix("mezcla")))
    return leer_secuencias(RUTAS[fuente])


EXTRACCIONES = {
    "normal": ("normal", OpcionesSecuencia()),
    "recortes": ("recortes", OpcionesSecuencia()),
    "filtrada": ("filtrada", OpcionesSecuencia()),
    "normal_h6": ("normal", OpcionesSecuencia(hueco=6)),
    "normal_sostener": ("normal", OpcionesSecuencia(hueco=99, extremos="sostener")),
    "recortes_sostener": ("recortes", OpcionesSecuencia(hueco=99, extremos="sostener")),
    "normal_arco": ("normal", OpcionesSecuencia(arco=True)),
    "recortes_arco": ("recortes", OpcionesSecuencia(arco=True)),
    "normal_t24": ("normal", OpcionesSecuencia(t=24)),
    "normal_cara": ("normal", OpcionesSecuencia(cara=True)),
    "recortes_cara": ("recortes", OpcionesSecuencia(cara=True)),
    "mezcla1": ("mezcla1", OpcionesSecuencia()),
    "mezcla2": ("mezcla2", OpcionesSecuencia()),
}
# Extracciones con las muñecas recentradas por persona (ver centrar_por_persona).
CENTRADAS = {"normal_centrada": "normal", "recortes_centrada": "recortes"}


def centrar_por_persona(X, personas):
    """Resta a la muñeca de cada mano la mediana de esa persona (en todos sus
    cuadros con mano) y suma la mediana de todos: corrige marcos del cuerpo
    corridos de una persona (p. ej. la 06). En vivo sería la mediana de las
    señas que lleva la persona, como ya se hace con la mano dominante."""
    X = X.copy()
    for b in (0, POR_MANO):
        vista = X[:, :, b + 62] > 0.5
        global_ = np.median(X[:, :, b:b + 2][vista], axis=0)
        for p in np.unique(personas):
            mia = (personas == p)[:, None] & vista
            X[:, :, b:b + 2][mia] += global_ - np.median(X[:, :, b:b + 2][mia], axis=0)
    return X


@lru_cache(maxsize=None)
def conjunto(nombre):
    """(X, y, persona) de una extracción sin las personas de prueba; y usa el
    orden alfabético de las glosas (el de comun.preparar)."""
    if nombre in CENTRADAS:
        X, y, personas = conjunto(CENTRADAS[nombre])
        return centrar_por_persona(X, personas), y, personas
    fuente, op = EXTRACCIONES[nombre]
    X, glosas, personas = cargar_z(_crudos(fuente), op)
    fuera = np.isin(personas, list(personas_de_prueba(personas)))
    X, glosas, personas = X[~fuera], glosas[~fuera], personas[~fuera]
    indice = {g: k for k, g in enumerate(sorted(set(glosas)))}
    return X, np.array([indice[g] for g in glosas]), personas


def comprobar_identica():
    """Con las opciones de omisión, secuencia_p9 reproduce la entrada de P8."""
    datos = cargar([RUTAS["normal"]])
    datos = datos.filtrar(~np.isin(datos.persona, list(personas_de_prueba(datos.persona))))
    return float(np.abs(datos.X - conjunto("normal")[0]).max())


# ---------------------------------------------------------------- modelos

def movimiento(base):
    """Velocidad y aceleración de las dos muñecas (8 columnas); cero donde la
    mano falta en alguno de los cuadros que se restan."""
    partes = []
    for b in (0, POR_MANO):
        p = base[..., b:b + 2]
        vista = base[..., b + 62:b + 63]
        v = np.zeros_like(p)
        v[:, 1:] = (p[:, 1:] - p[:, :-1]) * vista[:, 1:] * vista[:, :-1]
        a = np.zeros_like(p)
        a[:, 1:] = (v[:, 1:] - v[:, :-1]) * vista[:, 1:] * vista[:, :-1]
        partes += [v, a]
    return np.concatenate(partes, axis=-1)


def respecto_a_cara(base, nariz):
    """Muñeca menos nariz por mano (4 columnas), cero si la mano falta."""
    return np.concatenate([(base[..., b:b + 2] - nariz) * base[..., b + 62:b + 63] for b in (0, POR_MANO)], axis=-1)


def entrada_p9(X, geometria, extras):
    base, crudos = X[..., :D], X[..., D:]
    partes = [con_geometria(base) if geometria else base]
    if "mov" in extras:
        partes.append(movimiento(base))
    if "cara" in extras:
        partes.append(respecto_a_cara(base, crudos[..., :2]))
    return np.concatenate(partes, axis=-1)


class ModeloGRUP9(ModeloGRU):
    def __init__(self, config, extras=()):
        super().__init__(config)
        self.extras = extras

    def entrada(self, X):
        X = entrada_p9(X, self.config.geometria, self.extras)
        return X[:, ::-1] if self.config.invertir else X


class ModeloLinealP9(ModeloLineal):
    def __init__(self, config, extras=()):
        super().__init__(config)
        self.extras = extras

    def resumen(self, X):
        return resumen_temporal(entrada_p9(X, self.config.geometria, self.extras), self.config.tramos)


@dataclass(frozen=True)
class Miembro:
    tipo: str  # "gru" o "lineal"
    entrenar: tuple  # extracciones que se juntan para entrenar
    probar: tuple  # extracciones en que se evalúa
    semilla: int = 0
    invertir: bool = False
    epocas: int = 60
    extras: tuple = ()
    apagar: float = 0.15

    def modelo(self):
        if self.tipo == "lineal":
            return ModeloLinealP9(ConfigLineal(copias_aumentadas=4, semilla=self.semilla), self.extras)
        return ModeloGRUP9(ConfigGRU(geometria=True, apagar=self.apagar, invertir=self.invertir, epocas=self.epocas,
                                     semilla=self.semilla), self.extras)


def _p8(entrenar, probar, prefijo, **extra):
    """Los 7 miembros del modelo de la página (6 GRU + cabeza lineal) con otra entrada."""
    miembros = {f"{prefijo}_gru_s{s}": Miembro("gru", entrenar, probar, s, **extra) for s in range(3)}
    miembros |= {f"{prefijo}_inv_s{s}": Miembro("gru", entrenar, probar, s, invertir=True, **extra) for s in range(3)}
    lineal = {k: v for k, v in extra.items() if k == "extras"}
    miembros[f"{prefijo}_lineal"] = Miembro("lineal", entrenar, probar, **lineal)
    return miembros


AMBAS = ("normal", "recortes")
TRES = ("normal", "recortes", "filtrada")
CINCO = TRES + ("mezcla1", "mezcla2")
MIEMBROS = {
    **_p8(("normal",), AMBAS, "ref"),  # la referencia P8 (también probada con los recortes)
    **_p8(("recortes",), AMBAS, "rec"),
    **_p8(AMBAS, AMBAS, "ambas", epocas=30),  # mismos pasos de gradiente que 60 épocas con una
    "ambas60_gru_s0": Miembro("gru", AMBAS, AMBAS, epocas=60),
    **_p8(TRES, TRES, "tres", epocas=20),  # las tres extracciones: mismos pasos que 60 épocas con una
    # cinco: las tres más dos mezclas al azar (12 épocas = los mismos pasos); la cabeza
    # lineal de este ensamble es tres_lineal (con 5 extracciones × 5 copias no cabe bien en memoria).
    **{n: m for n, m in _p8(CINCO, TRES, "cinco", epocas=12).items() if n != "cinco_lineal"},
    **_p8(("filtrada",), ("filtrada", "normal", "recortes"), "filt"),
    **_p8(("normal_sostener",), ("normal_sostener",), "sost"),
    "h6_gru_s0": Miembro("gru", ("normal_h6",), ("normal_h6",)),
    "h6_lineal": Miembro("lineal", ("normal_h6",), ("normal_h6",)),
    **_p8(("normal_arco",), ("normal_arco",), "arco"),
    "t24_gru_s0": Miembro("gru", ("normal_t24",), ("normal_t24",)),
    "t24_lineal": Miembro("lineal", ("normal_t24",), ("normal_t24",)),
    **_p8(("normal",), ("normal",), "mov", extras=("mov",)),
    **_p8(("normal_cara",), ("normal_cara",), "cara", extras=("cara",)),
    "movcara_gru_s0": Miembro("gru", ("normal_cara",), ("normal_cara",), extras=("mov", "cara")),
    "movcara_lineal": Miembro("lineal", ("normal_cara",), ("normal_cara",), extras=("mov", "cara")),
    **_p8(("normal_centrada",), ("normal_centrada",), "cent"),
}
# Más semillas sobre la normal: controla si la fusión de extracciones gana solo por tener más miembros.
MIEMBROS |= {f"ref_gru_s{s}": Miembro("gru", ("normal",), AMBAS, s) for s in range(3, 6)}
MIEMBROS |= {f"ref_inv_s{s}": Miembro("gru", ("normal",), AMBAS, s, invertir=True) for s in range(3, 6)}
MIEMBROS["ref_lineal_s1"] = Miembro("lineal", ("normal",), AMBAS, semilla=1)
MIEMBROS |= {f"rec_gru_s{s}": Miembro("gru", ("recortes",), AMBAS, s) for s in range(3, 6)}
MIEMBROS |= {f"rec_inv_s{s}": Miembro("gru", ("recortes",), AMBAS, s, invertir=True) for s in range(3, 6)}


# ---------------------------------------------------------------- entrenamiento

DEFORMACIONES_PRUEBA = (-0.1, 0.0, 0.1)


def deformar(X, a):
    """La deformación del tiempo de aumento.deformar_tiempo con amplitud fija a."""
    T_ = X.shape[1]
    t = np.linspace(0, 1, T_)
    nuevo = np.clip(t + a * np.sin(np.pi * t), 0, 1) * (T_ - 1)
    i = np.minimum(nuevo.astype(int), T_ - 2)
    f = (nuevo - i)[None, :, None]
    return X[:, i] * (1 - f) + X[:, i + 1] * f


def _pliegue(tarea):
    """Probabilidades del miembro en la persona de prueba, por extracción. Las GRU
    dan además «<extracción>@tta»: el promedio (de logaritmos) sobre la seña con
    el tiempo deformado a −0.1, 0 y 0.1 (aumento en la prueba)."""
    nombre, persona = tarea
    m = MIEMBROS[nombre]
    partes = [conjunto(e) for e in m.entrenar]
    X = np.concatenate([X[p != persona] for X, _, p in partes])
    y = np.concatenate([y[p != persona] for _, y, p in partes])
    K = int(partes[0][1].max()) + 1
    modelo = m.modelo().ajustar(X, y, K)
    salida = {}
    for e in m.probar:
        Xp = conjunto(e)[0][conjunto(e)[2] == persona]
        salida[e] = modelo.probabilidades(Xp)
        if m.tipo == "gru":
            vistas = [modelo.probabilidades(deformar(Xp, a)) for a in DEFORMACIONES_PRUEBA]
            salida[f"{e}@tta"] = combinar(vistas, [1 / len(vistas)] * len(vistas))
    return salida


def entrenar(nombres, procesos):
    CACHE.mkdir(parents=True, exist_ok=True)
    pendientes = [n for n in nombres if not (CACHE / f"{n}.npz").exists()]
    tareas = [(n, p) for n in pendientes for p in PLIEGUES]
    salidas = {}
    with ProcessPoolExecutor(procesos) as ejecutor:
        for (n, p), salida in zip(tareas, ejecutor.map(_pliegue, tareas)):
            salidas[(n, p)] = salida
            if p == PLIEGUES[-1]:  # map entrega en orden: el miembro ya tiene sus 6 pliegues
                por_pliegue = {q: salidas.pop((n, q)) for q in PLIEGUES}
                guardar = {f"{q}|{e}": P for q, Ps in por_pliegue.items() for e, P in Ps.items()}
                np.savez_compressed(CACHE / f"{n}.npz", **guardar)
                print(f"guardado {n}", flush=True)


# Miembros de P8 que ya están entrenados en datos/p8_cache con la misma
# configuración y semilla (reproducibilidad() lo comprueba: reentrenar da lo mismo
# bit a bit); se copian en lugar de volver a entrenarlos. Solo traen la prueba en
# la extracción en que se entrenaron.
DE_P8 = {**{f"ref_{d}_s{s}": (f"geo_apagar{'_inv' if d == 'inv' else ''}_s{s}", "normal")
            for d in ("gru", "inv") for s in range(3)},
         **{f"rec_{d}_s{s}": (f"secuencias_uaemex_recortes/geo_apagar{'_inv' if d == 'inv' else ''}_s{s}", "recortes")
            for d in ("gru", "inv") for s in range(3)}}


def copiar_de_p8():
    for nombre, (anterior, extraccion) in DE_P8.items():
        destino = CACHE / f"{nombre}.npz"
        origen = Path("datos/p8_cache") / f"{anterior}.npz"
        if destino.exists() or not origen.exists():
            continue
        with np.load(origen) as z:
            np.savez_compressed(destino, **{f"{p}|{extraccion}": z[p] for p in PLIEGUES})
        print(f"copiado de P8: {nombre}", flush=True)


def probabilidades(nombre):
    with np.load(CACHE / f"{nombre}.npz") as z:
        return {k: z[k] for k in z.files}


# ---------------------------------------------------------------- variantes

def p8_en(prefijo, extraccion, semillas=range(3), tta=False):
    """Pesos del modelo de la página: 0.5 repartido en las GRU y 0.5 a la lineal.
    Con tta, las GRU usan la prueba con el tiempo deformado (ver _pliegue)."""
    grus = [f"{prefijo}_{d}_s{s}" for d in ("gru", "inv") for s in semillas]
    prueba = f"{extraccion}@tta" if tta else extraccion
    return [(g, prueba, 0.5 / len(grus)) for g in grus] + [(f"{prefijo}_lineal", extraccion, 0.5)]


def p8_con_lineal(prefijo, extraccion, lineal):
    """Como p8_en pero con la cabeza lineal de otro ensamble."""
    return [(m, e, w) for m, e, w in p8_en(prefijo, extraccion)[:-1]] + [(lineal, extraccion, 0.5)]


def mitad_y_mitad(pref_a, ext_a, pref_b, ext_b):
    """Fusión del tamaño de la página: las 3 GRU hacia adelante de A, las 3 al revés
    de B y las dos cabezas lineales (0.25 cada una)."""
    grus = [(f"{pref_a}_gru_s{s}", ext_a) for s in range(3)] + [(f"{pref_b}_inv_s{s}", ext_b) for s in range(3)]
    return [(m, e, 0.5 / 6) for m, e in grus] + [(f"{pref_a}_lineal", ext_a, 0.25), (f"{pref_b}_lineal", ext_b, 0.25)]


def promedio(*ensambles):
    """Mitad y mitad (o partes iguales) de varios ensambles: sus pesos se dividen."""
    return [(m, e, w / len(ensambles)) for ens in ensambles for m, e, w in ens]


def solo(miembro, extraccion):
    return [(miembro, extraccion, 1.0)]


def gru_y_lineal(prefijo, extraccion):
    """Tamiz barato: la GRU de semilla 0 y la cabeza lineal, mitad y mitad."""
    return [(f"{prefijo}_gru_s0", extraccion, 0.5), (f"{prefijo}_lineal", extraccion, 0.5)]


REFERENCIA = "p8_referencia"
VARIANTES = {
    REFERENCIA: p8_en("ref", "normal"),
    # --- tamiz: una GRU (semilla 0) y la lineal, contra lo mismo en la normal
    "tamiz_ref_gru": solo("ref_gru_s0", "normal"),
    "tamiz_ref_lineal": solo("ref_lineal", "normal"),
    "tamiz_ref_gru+lineal": gru_y_lineal("ref", "normal"),
    "tamiz_ref_gru_tta": solo("ref_gru_s0", "normal@tta"),
    "tamiz_rec_gru": solo("rec_gru_s0", "recortes"),
    "tamiz_rec_lineal": solo("rec_lineal", "recortes"),
    "tamiz_ambas_gru_prueba_normal": solo("ambas_gru_s0", "normal"),
    "tamiz_ambas_gru_prueba_recortes": solo("ambas_gru_s0", "recortes"),
    "tamiz_ambas60_gru_prueba_normal": solo("ambas60_gru_s0", "normal"),
    "tamiz_ambas60_gru_prueba_recortes": solo("ambas60_gru_s0", "recortes"),
    "tamiz_ambas_gru_prueba_promedio": promedio(solo("ambas_gru_s0", "normal"), solo("ambas_gru_s0", "recortes")),
    "tamiz_ambas60_gru_prueba_promedio": promedio(solo("ambas60_gru_s0", "normal"), solo("ambas60_gru_s0", "recortes")),
    "tamiz_filt_gru": solo("filt_gru_s0", "filtrada"),
    "tamiz_filt_lineal": solo("filt_lineal", "filtrada"),
    "tamiz_sost_gru": solo("sost_gru_s0", "normal_sostener"),
    "tamiz_sost_lineal": solo("sost_lineal", "normal_sostener"),
    "tamiz_h6_gru": solo("h6_gru_s0", "normal_h6"),
    "tamiz_h6_lineal": solo("h6_lineal", "normal_h6"),
    "tamiz_arco_gru": solo("arco_gru_s0", "normal_arco"),
    "tamiz_arco_lineal": solo("arco_lineal", "normal_arco"),
    "tamiz_t24_gru": solo("t24_gru_s0", "normal_t24"),
    "tamiz_t24_lineal": solo("t24_lineal", "normal_t24"),
    "tamiz_mov_gru": solo("mov_gru_s0", "normal"),
    "tamiz_mov_lineal": solo("mov_lineal", "normal"),
    "tamiz_cara_gru": solo("cara_gru_s0", "normal_cara"),
    "tamiz_cara_lineal": solo("cara_lineal", "normal_cara"),
    "tamiz_movcara_gru": solo("movcara_gru_s0", "normal_cara"),
    "tamiz_movcara_lineal": solo("movcara_lineal", "normal_cara"),
    "tamiz_cent_gru": solo("cent_gru_s0", "normal_centrada"),
    "tamiz_cent_lineal": solo("cent_lineal", "normal_centrada"),
    # --- ensambles completos (7 miembros como la página)
    "p8_probado_en_recortes": p8_en("ref", "recortes"),
    "p8_entrenado_en_recortes": p8_en("rec", "recortes"),
    "p8_ambas_prueba_normal": p8_en("ambas", "normal"),
    "p8_ambas_prueba_recortes": p8_en("ambas", "recortes"),
    "p8_ambas_prueba_promedio": promedio(p8_en("ambas", "normal"), p8_en("ambas", "recortes")),
    "p8_ref_prueba_promedio": promedio(p8_en("ref", "normal"), p8_en("ref", "recortes")),
    "fusion_ref_normal+rec_recortes": promedio(p8_en("ref", "normal"), p8_en("rec", "recortes")),
    "control_ref_12_grus_normal": p8_en("ref", "normal", range(6)),
    # Control del tamaño de la fusión: dos modelos de la página completos en la normal
    # (otras 6 semillas de GRU y otra semilla de las copias aumentadas de la lineal).
    "control_ref_doble_normal": promedio(
        p8_en("ref", "normal"),
        [(f"ref_{d}_s{s}", "normal", 0.5 / 6) for d in ("gru", "inv") for s in range(3, 6)]
        + [("ref_lineal_s1", "normal", 0.5)]),
    "control_rec_12_grus_recortes": p8_en("rec", "recortes", range(6)),
    "fusion12_ref_normal+rec_recortes": promedio(p8_en("ref", "normal", range(6)), p8_en("rec", "recortes", range(6))),
    "p8_filtrada": p8_en("filt", "filtrada"),
    "p8_filtrada_prueba_normal": p8_en("filt", "normal"),
    "p8_sostener": p8_en("sost", "normal_sostener"),
    "p8_arco": p8_en("arco", "normal_arco"),
    "p8_mov": p8_en("mov", "normal"),
    "p8_cara": p8_en("cara", "normal_cara"),
    "p8_centrada": p8_en("cent", "normal_centrada"),
    "p8_filtrada_prueba_recortes": p8_en("filt", "recortes"),
    "p8_entrenado_en_recortes_prueba_normal": p8_en("rec", "normal"),
    "p8_tta": p8_en("ref", "normal", tta=True),
    "p8_filtrada_tta": p8_en("filt", "filtrada", tta=True),
    "p8_ambas_prueba_normal_tta": p8_en("ambas", "normal", tta=True),
    "p8_tres_prueba_normal": p8_en("tres", "normal"),
    "p8_tres_prueba_promedio_3": promedio(*(p8_en("tres", e) for e in TRES)),
    "p8_tres_prueba_promedio_normal+recortes": promedio(p8_en("tres", "normal"), p8_en("tres", "recortes")),
    "p8_cinco_prueba_normal": p8_con_lineal("cinco", "normal", "tres_lineal"),
    "p8_cinco_prueba_promedio_3": promedio(*(p8_con_lineal("cinco", e, "tres_lineal") for e in TRES)),
    "p8_ambas_prueba_promedio_tta": promedio(p8_en("ambas", "normal", tta=True), p8_en("ambas", "recortes", tta=True)),
    "fusion_ambas_promedio+filt_filtrada": promedio(p8_en("ambas", "normal"), p8_en("ambas", "recortes"),
                                                    p8_en("filt", "filtrada")),
    "fusion_ref_normal+filt_filtrada": promedio(p8_en("ref", "normal"), p8_en("filt", "filtrada")),
    "fusion_ambas_normal+filt_filtrada": promedio(p8_en("ambas", "normal"), p8_en("filt", "filtrada")),
    "fusion_mitad_ref_normal+filt_filtrada": mitad_y_mitad("ref", "normal", "filt", "filtrada"),
    "fusion_mitad_ref_normal+rec_recortes": mitad_y_mitad("ref", "normal", "rec", "recortes"),
    "fusion_mitad_ambas_normal+ambas_recortes": mitad_y_mitad("ambas", "normal", "ambas", "recortes"),
    "fusion_mitad_ref_normal+filt_normal": mitad_y_mitad("ref", "normal", "filt", "normal"),
}
# Tamiz de las ideas de features: la GRU de semilla 0 + la lineal, contra lo mismo en la normal.
VARIANTES |= {f"tamiz_{p}_prueba_{e}_gru+lineal": gru_y_lineal(p, e) for p, e in (
    ("rec", "recortes"), ("rec", "normal"), ("ambas", "normal"), ("ambas", "recortes"), ("filt", "filtrada"),
    ("filt", "normal"), ("sost", "normal_sostener"), ("h6", "normal_h6"), ("arco", "normal_arco"),
    ("t24", "normal_t24"), ("mov", "normal"), ("cara", "normal_cara"), ("movcara", "normal_cara"),
    ("cent", "normal_centrada"))}


def etiquetas():
    """{persona: y} de los pliegues (todas las extracciones comparten el orden)."""
    _, y, personas = conjunto("normal")
    return {p: y[personas == p] for p in PLIEGUES}


def probabilidades_de_variante(pesos, cache):
    return {p: combinar([cache[m][f"{p}|{e}"] for m, e, _ in pesos], [w for *_, w in pesos]) for p in PLIEGUES}


def evaluar_variantes():
    disponibles = {f.stem for f in CACHE.glob("*.npz")}
    cache = {n: probabilidades(n) for n in disponibles}
    y = etiquetas()
    K = int(conjunto("normal")[1].max()) + 1
    resultados = {}
    for nombre, pesos in VARIANTES.items():
        if not all(m in disponibles and f"{PLIEGUES[0]}|{e}" in cache[m] for m, e, _ in pesos):
            continue
        P = probabilidades_de_variante(pesos, cache)
        por_persona = {p: evaluar(P[p], y[p], K) for p in PLIEGUES}
        resultados[nombre] = {"pesos": [list(t) for t in pesos], "resumen": resumir_metricas(por_persona),
                              "por_persona": por_persona}
    for nombre, r in resultados.items():
        if nombre != REFERENCIA and REFERENCIA in resultados:
            r["contra_p8"] = comparacion_con_top5(resultados[REFERENCIA]["por_persona"], r["por_persona"])
        referencia = referencia_de_tamiz(nombre)
        if referencia and referencia != nombre and referencia in resultados:
            r["contra_" + referencia] = comparacion_con_top5(resultados[referencia]["por_persona"], r["por_persona"])
    return resultados


def referencia_de_tamiz(nombre):
    """Un tamiz se compara con lo mismo entrenado y probado en la extracción normal."""
    if not nombre.startswith("tamiz_"):
        return None
    for tipo in ("gru+lineal", "lineal", "gru"):
        if nombre.endswith(tipo) or f"_{tipo}_" in nombre:
            return f"tamiz_ref_{tipo}"
    return None


def guardar_probabilidades(nombres):
    """Las probabilidades por pliegue de las variantes elegidas (fuera de git), para que
    otra familia las combine sin reentrenar: un .npz por variante con claves = persona."""
    disponibles = {f.stem for f in CACHE.glob("*.npz")}
    cache = {n: probabilidades(n) for n in disponibles}
    PROBABILIDADES.mkdir(parents=True, exist_ok=True)
    rutas = {}
    for nombre in nombres:
        P = probabilidades_de_variante(VARIANTES[nombre], cache)
        rutas[nombre] = str(PROBABILIDADES / f"{nombre}.npz")
        np.savez_compressed(rutas[nombre], **P)
    return rutas


def reproducibilidad():
    """La referencia reentrenada aquí contra el caché de P8 (mismas semillas)."""
    viejo = Path("datos/p8_cache")
    pares = {"ref_gru_s0": "geo_apagar_s0", "ref_lineal": "lineal_aumento"}  # los dos que se reentrenaron aquí
    salida = {}
    for nuevo, anterior in pares.items():
        if not (viejo / f"{anterior}.npz").exists() or not (CACHE / f"{nuevo}.npz").exists():
            continue
        with np.load(viejo / f"{anterior}.npz") as z:
            a = {p: z[p] for p in PLIEGUES}
        b = probabilidades(nuevo)
        salida[nuevo] = {"miembro_p8": anterior,
                         "max_diferencia_absoluta": float(max(np.abs(a[p] - b[f"{p}|normal"]).max() for p in PLIEGUES)),
                         "mismas_predicciones": bool(all((a[p].argmax(1) == b[f"{p}|normal"].argmax(1)).all()
                                                         for p in PLIEGUES))}
    return salida


RECETAS = {
    "p8_tres_prueba_promedio_3": (
        "Mismo modelo que la página (6 GRU geometría + apagar 0.15, 3 semillas × adelante/al revés, y la "
        "cabeza lineal ridge con 4 copias aumentadas; pesos 0.5/6 y 0.5), pero entrenado con la unión de "
        "TRES extracciones de las mismas fotos de UAEMex: normal, recortes y filtrada (cada seña aparece 3 "
        "veces; GRU con 20 épocas = los mismos pasos que 60 con una). En la prueba la seña se extrae de las "
        "tres maneras y se promedian los logaritmos de las probabilidades de las tres pasadas (pesos 1/3). "
        "Tamaño del modelo igual al de P8. En la web exige recortes en camara.js (ver camara_js)."),
    "p8_tres_prueba_normal": (
        "El mismo modelo entrenado con las tres extracciones, probado solo con la extracción normal: "
        "no cambia nada en la web (ni camara.js ni secuencias.js ni el tamaño), solo el entrenamiento."),
    "camara_js": (
        "Para probar como en el dataset: (1) además del HandLandmarker en VIDEO, otro en IMAGE (numHands 2, "
        "confianzas 0.1). (2) En cada cuadro con menos de 2 manos, recortes cuadrados de lado L = floor(2H/3) "
        "en x0 ∈ {0, floor((W−L)/2), W−L} × y0 ∈ {0, H−L}; detect() en cada uno; pasar a la imagen completa "
        "x = (x·L + x0)/W, y = (y·L + y0)/H, z ·= L/W; aceptar una mano nueva si su muñeca está a más de 0.08 "
        "(fracción de imagen) de las ya halladas, hasta 2; asignarla al brazo por la muñeca del cuerpo más "
        "cercana (igual que extraer.lado_de_mano). (3) Guardar por cuadro las manos sin recortes (normal) y con "
        "recortes. (4) Al cerrar la seña, filtrada = normal + manos de recortes cuyo largo de palma |p9 − p0| "
        "(coordenadas de imagen sin corregir aspecto) esté entre 0.5 y 1.6 veces la mediana de las palmas de "
        "la normal en esa seña. (5) secuencias.js sin cambios sobre cada una; correr el ensamble 3 veces y "
        "promediar los logits (softmax(Σ w log P) = softmax de la media de logits). Costo: hasta 6 "
        "detecciones extra por cuadro al que le falta una mano."),
}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    e = sub.add_parser("entrenar")
    e.add_argument("miembros", nargs="+")
    e.add_argument("--procesos", type=int, default=2)
    e.add_argument("--sin-copiar", action="store_true",
                   help="no copiar miembros de P8: entrenarlos aquí (da además la prueba en recortes y @tta)")
    v = sub.add_parser("evaluar")
    v.add_argument("--guardar", nargs="*", default=[], help="variantes cuyas probabilidades se guardan")
    v.add_argument("--salida", type=Path, default=Path("resultados/p9_datos.json"))
    args = ap.parse_args()
    if args.orden == "entrenar":
        desconocidos = set(args.miembros) - set(MIEMBROS)
        if desconocidos:
            raise SystemExit(f"miembros desconocidos: {sorted(desconocidos)}")
        if not args.sin_copiar:
            copiar_de_p8()
        entrenar(args.miembros, args.procesos)
        return
    resultados = evaluar_variantes()
    for nombre, r in resultados.items():
        referencia = referencia_de_tamiz(nombre)
        c = r.get(f"contra_{referencia}" if referencia else "contra_p8", {})
        print(f"{nombre:45s} top1 {r['resumen']['top1']['media']:.3f} top5 {r['resumen']['top5']['media']:.3f}"
              + (f"  Δ {c['diferencia_top1_media']:+.3f} mejoran {c['personas_que_mejoran']}/6 "
                 f"p {c['p_wilcoxon']:.3f}" if c else ""))
    salida = {
        "experimento": "P9 familia datos/entrada; selección solo con los pliegues uaemex-01 a 06",
        "protocolo": {"pliegues": list(PLIEGUES), "entrenan_tambien": ["uaemex-07", "uaemex-08", "uaemex-09"],
                      "nunca_cargadas": ["uaemex-10", "uaemex-11"], "referencia": REFERENCIA},
        "comprobacion_secuencia_p9_igual_a_p8": comprobar_identica(),
        "reproducibilidad_contra_cache_p8": reproducibilidad(),
        "miembros": {n: vars(m) for n, m in MIEMBROS.items() if (CACHE / f"{n}.npz").exists()},
        "variantes": resultados,
        "probabilidades_guardadas": guardar_probabilidades(args.guardar),
        "cache_de_miembros": str(CACHE) + "/<miembro>.npz con claves '<persona>|<extracción>' (y '@tta' en algunas GRU)",
        "recetas": RECETAS,
        "entorno": entorno(),
    }
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    args.salida.write_text(json.dumps(salida, indent=2, ensure_ascii=False))
    print(f"escrito {args.salida}")


if __name__ == "__main__":
    main()
