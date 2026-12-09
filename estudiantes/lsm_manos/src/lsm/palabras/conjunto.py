"""Las secuencias extraídas, listas para entrenar: X (n, T, D), glosas y personas.

Prueba final (fijada antes de ver ningún resultado, como en las letras):
las dos personas de UAEMex con número más alto. No se usan para elegir nada.

Extracciones (P9): de las fotos de UAEMex hay dos extracciones, la normal y
la que además busca en recortes las manos que faltan (extraer.py --recortes),
y de ellas sale una tercera, la «filtrada» (ver `filtrada`). Con `recortes`,
`cargar` da X de forma (n, 3, T, D) con las tres; los datasets con una sola
extracción (ITESO, el propio) la repiten tres veces, así cada seña pesa lo
mismo que antes en el entrenamiento.

ITESO no dice quién es quién. Los nombres de archivo «12», «12_1», «12_2»
sugieren que el sufijo es la persona (la página dice que son 3); es una
hipótesis que se revisa con las proporciones del cuerpo (ver DATOS.md).
"""

import csv
import unicodedata
from functools import cache
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .secuencias import (T, centro_de_hombros, corregir_aspecto, escala_de_palmas, mano_que_mas_se_mueve,
                         preparar_sena, secuencia)

VOCABULARIO = Path(__file__).parent / "vocabulario.csv"
MAPA_CICESE = Path(__file__).parent / "cicese_glosas.csv"
# Las glosas del CICESE que entran: «exacta» (mismo nombre que una nuestra, con datos de UAEMex o
# ITESO) y «comprobada» (otro nombre, pero el modelo de la página la reconoce como la nuestra:
# CARRO → COCHE; revisar_cicese.py). No entran las «rechazada» (otro nombre y otra seña), las
# «nueva» (en el vocabulario pero sin ningún ejemplo, como ESTAR: serían una clase nueva, y eso se
# decide aparte) ni las «fuera».
TIPOS_CICESE = ("exacta", "comprobada")


def leer_vocabulario(ruta=VOCABULARIO):
    """{(dataset, clase): fila} con glosa, sinónimos y tema."""
    with open(ruta, newline="", encoding="utf-8") as f:
        return {(fila["dataset"], fila["clase"]): fila for fila in csv.DictReader(f)}


@cache
def leer_mapa_cicese(ruta=MAPA_CICESE, tipos=TIPOS_CICESE):
    """{carpeta del CICESE: nuestra glosa} de las filas de esos tipos."""
    with open(ruta, newline="", encoding="utf-8") as f:  # NFC: la Ñ puede venir en dos formas (N + tilde)
        return {unicodedata.normalize("NFC", fila["cicese"]): unicodedata.normalize("NFC", fila["glosa"])
                for fila in csv.DictReader(f) if fila["tipo"] in tipos}


def persona_iteso(ident):
    """'Comer/12_1' → 'iteso-1'; 'Comer/12' → 'iteso-0'; 'Cansado/IMG_5922' → 'iteso-img'."""
    nombre = ident.rsplit("/", 1)[-1]
    if nombre.upper().startswith("IMG"):
        return "iteso-img"
    m = re.fullmatch(r"\s*\d+(?:_(\d+))?", nombre)
    return f"iteso-{m[1] or 0}" if m else "iteso-?"


@dataclass
class Secuencias:
    X: np.ndarray  # (n, T, D)
    glosa: np.ndarray  # (n,) texto
    persona: np.ndarray  # (n,) texto, con prefijo del dataset
    dataset: np.ndarray
    ident: np.ndarray

    def filtrar(self, mascara):
        return Secuencias(*(getattr(self, c)[mascara] for c in ("X", "glosa", "persona", "dataset", "ident")))

    def __len__(self):
        return len(self.glosa)


def leer_secuencias(ruta):
    """El .npz de extraer.py ya en memoria: indexar un .npz comprimido lo
    descomprime completo en cada acceso (cargar UAEMex tardaba 4 minutos)."""
    with np.load(ruta) as z:
        return {k: z[k] for k in z.files}


def cortes(z):
    inicio = z["inicio"]
    return [(inicio[i], inicio[i + 1]) for i in range(len(inicio) - 1)]


def personas_de(z):
    if z["dataset"][0] == "iteso":
        return np.array([persona_iteso(i) for i in z["ident"]])
    return np.array([f"{d}-{p}" for d, p in zip(z["dataset"], z["persona"])])


DATASETS_CON_GLOSA = ("propio", "conadis", "canal", "corpus22")  # su clase ya es la glosa


def glosa_de(vocabulario, dataset, clase):
    """En el dataset propio, en CONADIS, en el canal y en el corpus22 la clase ya es la glosa. En el CICESE la
    traduce cicese_glosas.csv; None si esa glosa no entra al vocabulario."""
    if dataset == "cicese":
        return leer_mapa_cicese().get(unicodedata.normalize("NFC", str(clase)))
    return clase if dataset in DATASETS_CON_GLOSA else vocabulario[(dataset, clase)]["glosa"]


def votos_de_dominancia(z, personas, centros=None):
    """{persona: Counter} de la mano que más se mueve en cada una de sus señas
    (con las manos ya seguidas, ver secuencias.seguir_manos)."""
    centros = centros or {}
    votos = {}
    for i, ((a, b), p) in enumerate(zip(cortes(z), personas)):
        manos, *_ = preparar_sena(z["cuerpo"][a:b], z["manos"][a:b], float(z["aspecto"][i]), centros.get(p))
        votos.setdefault(p, Counter())[mano_que_mas_se_mueve(manos)] += 1
    return votos


def dominancia_por_persona(z, personas, centros=None):
    """{persona: 0 o 1} por mayoría de la mano que más se mueve en sus señas."""
    return {p: c.most_common(1)[0][0] for p, c in votos_de_dominancia(z, personas, centros).items()}


def dominancia_de_extracciones(vistas):
    """{persona: 0 o 1} con los votos de las tres extracciones juntos: la misma mano dominante en las
    tres. Votando cada extracción por separado, con la asignación híbrida (N14) uaemex-02 salía zurda en
    «recortes» y diestra en las otras dos, y esa extracción entraba espejada (revisión de P16). Con la
    continuidad las tres ya coincidían en todas las personas, así que sus entradas no cambian."""
    juntos = {}
    for v in vistas:
        personas = personas_de(v)
        for p, c in votos_de_dominancia(v, personas, centros_por_persona(v, personas)).items():
            juntos.setdefault(p, Counter()).update(c)
    return {p: c.most_common(1)[0][0] for p, c in juntos.items()}


def centros_por_persona(z, personas):
    """{persona: centro de hombros en todas sus señas} para UAEMex y el dataset
    propio, donde cada persona se grabó con la cámara fija; sirve de respaldo a
    las señas en que no hubo ningún cuadro con hombros plausibles. En ITESO
    (teléfono en mano) no aplica y se devuelve {}."""
    # CONADIS y el canal: cada video tiene su propio encuadre. El corpus22 también: entre sus clips, el
    # centro de los hombros de una misma persona se mueve 0.58–0.85 anchos de hombro (en T5, 0.11–0.24).
    if z["dataset"][0] in ("iteso", "conadis", "canal", "corpus22"):
        return {}
    centros = {}
    todos = cortes(z)
    for p in set(personas):
        partes = [corregir_aspecto(z["cuerpo"][a:b], z["manos"][a:b], float(z["aspecto"][i]))
                  for i, (a, b) in enumerate(todos) if personas[i] == p]
        cuerpo = np.concatenate([c for c, _ in partes])
        manos = np.concatenate([m for _, m in partes])
        centro = centro_de_hombros(cuerpo, escala_de_palmas(manos) or 1.0)
        if centro is not None:
            centros[p] = centro
    return centros


EXTRACCIONES = ("normal", "recortes", "filtrada")
PALMA_PLAUSIBLE = (0.5, 1.6)


def filtrada(normal, recortes):
    """La extracción normal más las manos que solo hallaron los recortes cuyo largo
    de palma (|p9 − p0| en coordenadas de imagen) está entre 0.5 y 1.6 veces la
    mediana de las palmas de la normal en esa seña: descarta detecciones de
    tamaño imposible. Los límites salen de la distribución de las palmas de la
    imagen completa, no del acierto. Una
    seña sin ninguna mano en la normal se queda igual (no hay con qué comparar).
    web/secuencias.js (manosFiltradas) hace lo mismo con la cámara."""
    z = dict(normal)
    manos = normal["manos"].copy()
    extra = recortes["manos"]
    nuevas = np.isfinite(extra[:, :, 0, 0]) & ~np.isfinite(manos[:, :, 0, 0])
    palma = np.linalg.norm(extra[:, :, 9, :2] - extra[:, :, 0, :2], axis=-1)
    bajo, alto = PALMA_PLAUSIBLE
    for a, b in cortes(normal):
        propia = np.linalg.norm(manos[a:b, :, 9, :2] - manos[a:b, :, 0, :2], axis=-1)
        if not np.isfinite(propia).any():
            continue
        razon = palma[a:b] / np.nanmedian(propia)
        aceptar = nuevas[a:b] & (razon >= bajo) & (razon <= alto)
        manos[a:b][aceptar] = extra[a:b][aceptar]
    z["manos"] = manos
    return z


def _secuencias_de(z, t, nariz=False, dominante=None):
    """(X, personas) de un .npz ya leído: dominancia (la dada o por persona) y centro de respaldo por persona."""
    personas = personas_de(z)
    respaldo = centros_por_persona(z, personas)
    if dominante is None:
        dominante = dominancia_por_persona(z, personas, respaldo)
    X = np.stack([secuencia(z["cuerpo"][a:b], z["manos"][a:b], float(z["aspecto"][i]), dominante[personas[i]], t,
                            respaldo.get(personas[i]), nariz=nariz) for i, (a, b) in enumerate(cortes(z))])
    return X, personas


def extracciones_de(z, z_recortes):
    """Las tres extracciones (EXTRACCIONES) de las mismas fotos, en el mismo orden."""
    if not np.array_equal(z["ident"], z_recortes["ident"]):
        raise ValueError("la extracción con recortes no es de las mismas señas, en el mismo orden")
    return [z, z_recortes, filtrada(z, z_recortes)]


def cargar(rutas, t=T, recortes=None, nariz=False):
    """Une uno o más .npz de extraer.py en un solo conjunto. Con `recortes` (la
    extracción con recortes del primer archivo), X es (n, 3, T, D). Con `nariz` (N15), D lleva
    al final las 2 columnas de la nariz (secuencias.cuadros)."""
    vocabulario = leer_vocabulario()
    partes = []
    for k, ruta in enumerate(rutas):
        z = leer_secuencias(ruta)
        if recortes is None:
            X, personas = _secuencias_de(z, t, nariz)
        elif k == 0:
            vistas = extracciones_de(z, leer_secuencias(recortes))
            dominante = dominancia_de_extracciones(vistas)
            X = np.stack([_secuencias_de(v, t, nariz, dominante)[0] for v in vistas], axis=1)
            personas = personas_de(z)
        else:
            X, personas = _secuencias_de(z, t, nariz)
            X = np.repeat(X[:, None], len(EXTRACCIONES), axis=1)
        glosas = [glosa_de(vocabulario, d, c) for d, c in zip(z["dataset"], z["clase"])]
        usar = np.array([g is not None for g in glosas])  # el CICESE trae glosas que no son nuestras
        partes.append(Secuencias(X[usar], np.array([g for g in glosas if g is not None]), personas[usar],
                                 z["dataset"][usar], z["ident"][usar]))
    return Secuencias(*(np.concatenate([getattr(p, c) for p in partes])
                        for c in ("X", "glosa", "persona", "dataset", "ident")))


def personas_de_prueba(personas):
    """Las dos personas de UAEMex con número más alto."""
    uaemex = sorted({p for p in personas if p.startswith("uaemex-")}, key=lambda p: int(p.split("-")[1]))
    return set(uaemex[-2:])
