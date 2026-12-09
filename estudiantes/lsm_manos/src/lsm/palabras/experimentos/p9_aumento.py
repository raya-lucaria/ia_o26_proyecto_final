"""P9 · ¿Sube el ensamble de la página con más aumento, regularización o mejor entrenamiento?

Familia «aumento / regularización / entrenamiento» de la ronda de mejoras. Todo
se elige con los pliegues de las personas uaemex-01 a uaemex-06 (en cada uno se
entrena con las demás de 01–09); 07, 08 y 09 solo entrenan (se reservan para
la confirmación final, que hace otro script) y 10 y 11 no se cargan
(`preparar` las quita). Cada variante se compara pareada por persona contra la
referencia P8 (el ensamble de la página, leído del caché de P8 en los mismos
pliegues y con las mismas semillas).

Ideas que se prueban (todas desde cero en NumPy y portables a JavaScript;
inspiradas en lo que publicaron soluciones de la competencia de Kaggle «Google
Isolated Sign Language Recognition», sin verificar aquí):
- aumento por reemplazo: la mano no dominante, o el segundo tramo de la seña,
  de otra persona en la misma glosa;
- aumento espacial y temporal más rico (estilo del 1.er lugar de GISLR):
  velocidad, giro global gradual, cizalla y escala de las muñecas, giro de
  cada dedo alrededor de su nudillo;
- mixup y cutmix temporal (etiquetas suaves);
- suavizado de etiquetas, paso con decaimiento coseno, más épocas, dropout
  en la entrada y en el resumen [h_T; h̄], decaimiento de pesos (AdamW);
- promedio en prueba sobre versiones transformadas (TTA) con un conjunto FIJO
  de transformaciones (sin azar: la página lo repite igual).

Cada miembro (una configuración con una semilla) se entrena una vez por
pliegue y sus log-probabilidades (sin y con TTA) se guardan en --cache; las
variantes son promedios pesados de log-probabilidades (`modelos.combinar`),
así que el integrador puede combinar miembros de otras familias sin reentrenar.

Uso (ver `variante` para los nombres; lo ya entrenado se lee del caché):
    python -m lsm.palabras.experimentos.p9_aumento datos/secuencias_uaemex.npz \\
        --variantes uno:coseno:0 pag:cos_reemp08_dropres05:lin_p8 ... \\
        [--cache datos/p9_cache] [--procesos 2] [--salida resultados/p9_aumento.json] \\
        [--exportar VARIANTE ...] [--normalizacion] [--receta receta.json]
"""

import argparse
import hashlib
import json
import time
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from redneuronal import recurrente

from ...experimentos.comun import entorno
from ..aumento import GIRO_MAXIMO, aumentar
from ..modelos import ConfigGRU, ConfigLineal, Estandar, ModeloGRU, ModeloLineal, combinar, softmax_filas
from ..secuencias import POR_MANO
from .comun import entrenar_en_procesos, evaluar, log_seguro, preparar, pruebas_pareadas

PLIEGUES_SELECCION = tuple(f"uaemex-0{i}" for i in range(1, 7))
RESERVADAS = ("uaemex-07", "uaemex-08", "uaemex-09")  # entrenan, nunca se evalúan aquí
CACHE_P8 = Path("datos/p8_cache")
SEMILLAS = (0, 1, 2)

# Los dedos en el arreglo de forma (20 puntos sin la muñeca: el punto k de
# MediaPipe va en k − 1): el nudillo y las falanges que giran alrededor de él.
DEDOS_GIRABLES = ((1, (2, 3)), (4, (5, 6, 7)), (8, (9, 10, 11)), (12, (13, 14, 15)), (16, (17, 18, 19)))


# --------------------------------------------------------------------------
# Aumento
# --------------------------------------------------------------------------

def remuestrear_velocidad(x, rng, rango):
    """Simula hacer la seña más rápido o más lento dentro de la misma ventana de
    T cuadros: con velocidad v > 1 la seña ocupa 1/v de la ventana y se rellena
    repitiendo el primer y el último cuadro; con v < 1 se ve solo una parte
    (desplazada al azar), como cuando el segmentador corta antes o después."""
    T = len(x)
    v = np.exp(rng.uniform(np.log(rango[0]), np.log(rango[1])))
    holgura = max(0.0, (1 - v) / 2)
    centro = 0.5 + rng.uniform(-holgura, holgura)
    rejilla = np.clip(centro + (np.linspace(0, 1, T) - 0.5) * v, 0, 1) * (T - 1)
    i = np.minimum(rejilla.astype(int), T - 2)
    f = (rejilla - i)[:, None]
    return x[i] * (1 - f) + x[i + 1] * f


def girar_xy(puntos, angulo):
    """Gira (x, y) de la última dimensión; `angulo` se difunde contra puntos[..., 0]."""
    c, s = np.cos(angulo), np.sin(angulo)
    x, y = puntos[..., 0].copy(), puntos[..., 1].copy()
    puntos[..., 0] = c * x - s * y
    puntos[..., 1] = s * x + c * y
    return puntos


def aumento_espacial(x, rng, k):
    """Extras del estilo GISLR sobre un cuadro ya aumentado (T, 126):
    - giro global de la cámara, que cambia poco a poco a lo largo de la seña
      (de a0 a a1, hasta ±15°·k), aplicado a las muñecas (alrededor del centro
      de los hombros) y a la forma de las manos;
    - cizalla y escala de las muñecas en x y en y por separado (±10 %·k);
    - giro de cada dedo alrededor de su nudillo (±10°·k), independiente por dedo.
    Una mano ausente se queda en ceros."""
    T = len(x)
    a0, a1 = rng.uniform(-np.deg2rad(15) * k, np.deg2rad(15) * k, 2)
    angulos = np.linspace(a0, a1, T)
    cizalla = rng.uniform(-0.1 * k, 0.1 * k)
    escala = rng.uniform(1 - 0.1 * k, 1 + 0.1 * k, 2)
    for mano in range(2):
        b = mano * POR_MANO
        presente = x[:, b + 62] > 0.5
        muneca = x[:, b:b + 2].copy()
        muneca[:, 0] += cizalla * muneca[:, 1]
        muneca *= escala
        x[:, b:b + 2] = girar_xy(muneca, angulos)
        forma = x[:, b + 2:b + 62].reshape(T, 20, 3).copy()
        for raiz, falanges in DEDOS_GIRABLES:
            a = rng.uniform(-np.deg2rad(10) * k, np.deg2rad(10) * k)
            rel = forma[:, falanges] - forma[:, raiz:raiz + 1]
            forma[:, falanges] = forma[:, raiz:raiz + 1] + girar_xy(rel, a)
        forma = girar_xy(forma, angulos[:, None])
        x[:, b + 2:b + 62] = forma.reshape(T, 60)
        x[~presente, b:b + POR_MANO] = 0
    return x


def candidatos_mismo_signo(y, persona):
    """Para cada seña, los índices de las señas de la misma glosa hechas por otra persona."""
    return [np.flatnonzero((y == y[i]) & (persona != persona[i])) for i in range(len(y))]


def reemplazar(X, candidatos, rng, prob, modo):
    """Aumento por reemplazo dentro de la misma glosa (otra persona): con
    probabilidad `prob` cada seña toma de otra la mano no dominante («mano»),
    o desde un corte al azar en adelante el resto de la seña («tramo»);
    «ambos» elige uno de los dos al azar."""
    X = X.copy()
    T = X.shape[1]
    for i in np.flatnonzero(rng.random(len(X)) < prob):
        if len(candidatos[i]) == 0:
            continue
        j = rng.choice(candidatos[i])
        m = modo if modo != "ambos" else ("mano", "tramo")[rng.integers(2)]
        if m == "mano":
            X[i, :, POR_MANO:] = X[j, :, POR_MANO:]
        else:
            corte = rng.integers(T // 4, 3 * T // 4 + 1)
            X[i, corte:] = X[j, corte:]
    return X


def aumentar_p9(X, rng, c, candidatos=None):
    """El aumento de P8 (aumento.aumentar) más las opciones de P9 de la config `c`."""
    if c.reemplazo and candidatos is not None:
        X = reemplazar(X, candidatos, rng, c.reemplazo, c.modo_reemplazo)
    if c.velocidad:
        X = np.stack([remuestrear_velocidad(x, rng, c.velocidad) for x in X])
    X = aumentar(X, rng, c.apagar, c.intensidad)
    if c.espacial:
        X = np.stack([aumento_espacial(x, rng, c.espacial) for x in X])
    return X


# --------------------------------------------------------------------------
# TTA con transformaciones fijas (la página puede repetirlas sin azar)
# --------------------------------------------------------------------------

def transformar(X, tiempo=0.0, escala=1.0, giro=0.0):
    """Una transformación fija para todas las señas: deformación del tiempo
    t' = t + a·sen(πt) (como aumento.deformar_tiempo con a fija), escala de las
    muñecas y giro de la forma de las manos en el plano de la imagen. Todo es
    lineal y sin traslación: una mano ausente (ceros) sigue en ceros y la
    presencia no cambia."""
    X = X.copy()
    if tiempo:
        T = X.shape[1]
        t = np.linspace(0, 1, T)
        nuevo = np.clip(t + tiempo * np.sin(np.pi * t), 0, 1) * (T - 1)
        i = np.minimum(nuevo.astype(int), T - 2)
        f = (nuevo - i)[None, :, None]
        X = X[:, i] * (1 - f) + X[:, i + 1] * f
    for mano in range(2):
        b = mano * POR_MANO
        X[:, :, b:b + 2] *= escala
        forma = X[:, :, b + 2:b + 62].reshape(*X.shape[:2], 20, 3)
        X[:, :, b + 2:b + 62] = girar_xy(forma.copy(), giro).reshape(*X.shape[:2], 60)
    return X


GIRO_TTA = GIRO_MAXIMO / 2
TTA = {
    # 8 versiones además de la original: tiempo adelantado/atrasado, muñecas
    # más cerca/lejos, mano girada a un lado y al otro, y dos combinaciones.
    "tta8": ((0.08, 1.0, 0.0), (-0.08, 1.0, 0.0), (0.0, 1.05, 0.0), (0.0, 0.95, 0.0),
             (0.0, 1.0, GIRO_TTA), (0.0, 1.0, -GIRO_TTA), (0.08, 1.05, GIRO_TTA), (-0.08, 0.95, -GIRO_TTA)),
    # Solo tiempo: lo más barato de portar.
    "tta_tiempo": ((0.08, 1.0, 0.0), (-0.08, 1.0, 0.0), (0.15, 1.0, 0.0), (-0.15, 1.0, 0.0)),
}


def log_prob_tta(modelo, X, transformaciones):
    """log de la media geométrica normalizada de las probabilidades de la
    original y de sus versiones transformadas (= promedio de logits)."""
    Ps = [modelo.probabilidades(X)] + [modelo.probabilidades(transformar(X, *t)) for t in transformaciones]
    return log_seguro(combinar(Ps, [1 / len(Ps)] * len(Ps)))


# --------------------------------------------------------------------------
# GRU con las opciones de entrenamiento de P9
# --------------------------------------------------------------------------

@dataclass
class ConfigP9(ConfigGRU):
    reemplazo: float = 0.0  # probabilidad de reemplazo por seña (ver `reemplazar`)
    modo_reemplazo: str = "ambos"
    velocidad: tuple = ()  # (v_min, v_max) de `remuestrear_velocidad`; () = sin
    espacial: float = 0.0  # intensidad de `aumento_espacial`; 0 = sin
    suavizado: float = 0.0  # suavizado de etiquetas ε
    coseno: bool = False  # el paso baja de eta a eta·eta_final con medio coseno
    eta_final: float = 0.02
    caida_pesos: float = 0.0  # decaimiento de pesos desacoplado (AdamW), por paso: w -= eta·λ·w
    drop_entrada: float = 0.0  # dropout por elemento en la entrada estandarizada
    drop_resumen: float = 0.0  # dropout en [h_T; h̄] antes de la salida
    mixup: float = 0.0  # α de Beta(α, α); 0 = sin
    cutmix: float = 0.0  # probabilidad por lote de cutmix temporal


def _bptt(red, cache, d_resumen, g):
    """La parte recurrente de recurrente.gradiente, desde ∂L/∂[h_T; h̄]."""
    p = red.p
    X, H, Zs, Rs, Cs, _ = cache
    T = X.shape[0]
    n = red.d_oculta
    d_promedio = d_resumen[n:] / T
    dh = d_resumen[:n] + d_promedio
    for t in range(T - 1, -1, -1):
        h_prev = H[t]
        dz = dh * (Cs[t] - h_prev)
        dac = dh * Zs[t] * (1 - Cs[t] ** 2)
        dh_prev = dh * (1 - Zs[t])
        g["W_h"] += dac @ X[t].T
        g["U_h"] += dac @ (Rs[t] * h_prev).T
        g["b_h"] += dac.sum(axis=1)
        d_rh = p["U_h"].T @ dac
        dh_prev += d_rh * Rs[t]
        for nombre, da in (("z", dz * Zs[t] * (1 - Zs[t])), ("r", d_rh * h_prev * Rs[t] * (1 - Rs[t]))):
            g[f"W_{nombre}"] += da @ X[t].T
            g[f"U_{nombre}"] += da @ h_prev.T
            g[f"b_{nombre}"] += da.sum(axis=1)
            dh_prev += p[f"U_{nombre}"].T @ da
        dh = dh_prev + (d_promedio if t > 0 else 0)


def gradiente_con_dropout(red, X, Y, mu, mascara):
    """Como recurrente.gradiente, con una máscara (2n × m, ya dividida entre
    1 − p) sobre el resumen [h_T; h̄]: dropout invertido, así que al predecir
    no cambia nada."""
    p = red.p
    _, cache = recurrente.adelante(red, X)
    resumen = cache[5] * mascara
    Y_gorro = softmax_filas((p["V"] @ resumen + p["c"][:, None]).T).T
    m = X.shape[2]
    g = {k: np.zeros_like(v) for k, v in p.items()}
    delta = (Y_gorro - Y) / m
    g["V"] = delta @ resumen.T
    g["c"] = delta.sum(axis=1)
    _bptt(red, cache, (p["V"].T @ delta) * mascara, g)
    if mu:
        for k in p:
            if k[0] in "WUV":
                g[k] += 2 * mu * p[k]
    return g


class ModeloGRUP9(ModeloGRU):
    """La GRU de P8 con las opciones de ConfigP9. Con todas apagadas reproduce
    exactamente a ModeloGRU (mismo consumo del generador al azar)."""

    def ajustar(self, X, y, K, al_terminar_epoca=None, persona=None):
        c = self.config
        self.estandar = Estandar.ajustar(self.entrada(X))
        rng = np.random.default_rng(c.semilla)
        red = recurrente.gru_inicial(self.estandar.media.size, c.oculta, K, c.semilla)
        opt = recurrente.Adam(eta=c.eta)
        candidatos = candidatos_mismo_signo(y, persona) if c.reemplazo else None
        Y = np.eye(K)[:, y] * (1 - c.suavizado) + c.suavizado / K
        for epoca in range(c.epocas):
            if c.coseno:
                opt.eta = c.eta * (c.eta_final + (1 - c.eta_final) * 0.5 * (1 + np.cos(np.pi * epoca / c.epocas)))
            Xe = self.entrada(aumentar_p9(X, rng, c, candidatos) if c.aumentar else X)
            Xe = np.transpose(self.estandar(Xe), (1, 2, 0))  # T × D × n
            orden = rng.permutation(len(y))
            for i in range(0, len(y), c.lote):
                idx = orden[i:i + c.lote]
                Xb, Yb = self._lote(Xe[:, :, idx], Y[:, idx], rng)
                if c.drop_resumen:
                    mascara = (rng.random((2 * c.oculta, len(idx))) >= c.drop_resumen) / (1 - c.drop_resumen)
                    g = gradiente_con_dropout(red, Xb, Yb, c.mu, mascara)
                else:
                    _, g = recurrente.gradiente(red, Xb, Yb, c.mu)
                opt.paso(red.p, g)
                if c.caida_pesos:
                    for k in red.p:
                        if k[0] in "WUV":
                            red.p[k] *= 1 - opt.eta * c.caida_pesos
        self.red = red
        return self

    def _lote(self, Xb, Yb, rng):
        c = self.config
        if c.drop_entrada:
            Xb = Xb * ((rng.random(Xb.shape) >= c.drop_entrada) / (1 - c.drop_entrada))
        if c.mixup:
            lam = rng.beta(c.mixup, c.mixup)
            otro = rng.permutation(Xb.shape[2])
            Xb = lam * Xb + (1 - lam) * Xb[:, :, otro]
            Yb = lam * Yb + (1 - lam) * Yb[:, otro]
        if c.cutmix and rng.random() < c.cutmix:
            T = Xb.shape[0]
            largo = rng.integers(2, T // 2 + 1)
            inicio = rng.integers(0, T - largo + 1)
            otro = rng.permutation(Xb.shape[2])
            Xb = Xb.copy()
            Xb[inicio:inicio + largo] = Xb[inicio:inicio + largo][:, :, otro]
            Yb = (1 - largo / T) * Yb + (largo / T) * Yb[:, otro]
        return Xb, Yb


@dataclass
class ConfigLinealP9(ConfigLineal):
    reemplazo: float = 0.0
    modo_reemplazo: str = "ambos"
    velocidad: tuple = ()
    espacial: float = 0.0
    apagar: float = 0.0
    intensidad: float = 1.0


class ModeloLinealP9(ModeloLineal):
    """La cabeza lineal de P8 cuyas copias aumentadas usan `aumentar_p9`. Con
    las opciones de P9 apagadas reproduce exactamente a ModeloLineal."""

    def ajustar(self, X, y, K, al_terminar_epoca=None, persona=None):
        c = self.config
        rng = np.random.default_rng(c.semilla)
        candidatos = candidatos_mismo_signo(y, persona) if c.reemplazo else None
        X = np.concatenate([X] + [aumentar_p9(X, rng, c, candidatos) for _ in range(c.copias_aumentadas)])
        y = np.tile(y, c.copias_aumentadas + 1)
        F = self.resumen(X)
        self.estandar = Estandar.ajustar(F)
        A = self.estandar(F)
        Yh = np.eye(K)[y]
        lam = c.lam_por_columna * A.shape[1]
        self.W = np.linalg.solve(A.T @ A + lam * np.eye(A.shape[1]), A.T @ (Yh - Yh.mean(axis=0)))
        self.b = Yh.mean(axis=0)
        self.escala = float((A @ self.W + self.b).std())
        return self


# --------------------------------------------------------------------------
# Miembros (una configuración y una semilla) y variantes (sus combinaciones)
# --------------------------------------------------------------------------

P8_GRU = dict(geometria=True, apagar=0.15)


def _gru(**cambios):
    return ("gru", ConfigP9(**{**P8_GRU, **cambios}))


def _lineal(**cambios):
    return ("lineal", ConfigLinealP9(**{"copias_aumentadas": 4, **cambios}))


# Configuraciones sin semilla; un miembro es «config_sS» (o «config_inv_sS» si lee al revés).
CONFIGS = {
    "p8": _gru(),  # la GRU de P8 (control: debe reproducir el caché de P8)
    "ls01": _gru(suavizado=0.1),
    "ls02": _gru(suavizado=0.2),
    "coseno": _gru(coseno=True),
    "aw": _gru(caida_pesos=0.05),
    "drop_res03": _gru(drop_resumen=0.3),
    "drop_ent01": _gru(drop_entrada=0.1),
    "mixup02": _gru(mixup=0.2),
    "cutmix05": _gru(cutmix=0.5),
    "reemp_mano": _gru(reemplazo=0.5, modo_reemplazo="mano"),
    "reemp_tramo": _gru(reemplazo=0.5, modo_reemplazo="tramo"),
    "reemp_ambos": _gru(reemplazo=0.5),
    "vel": _gru(velocidad=(0.7, 1.4)),
    "esp05": _gru(espacial=0.5),
    "esp1": _gru(espacial=1.0),
    # Segunda ronda: el paso con coseno combinado con el reemplazo y lo demás que sumó.
    "cos_reemp_ambos": _gru(coseno=True, reemplazo=0.5),
    "cos_reemp_mano": _gru(coseno=True, reemplazo=0.5, modo_reemplazo="mano"),
    "cos_reemp08": _gru(coseno=True, reemplazo=0.8),
    "cos_reemp_cutmix": _gru(coseno=True, reemplazo=0.5, cutmix=0.5),
    "cos_reemp_dropres": _gru(coseno=True, reemplazo=0.5, drop_resumen=0.3),
    # Tercera ronda: juntar lo que sumó (reemplazo, coseno, dropout del resumen, cutmix).
    "cos_reemp08_dropres": _gru(coseno=True, reemplazo=0.8, drop_resumen=0.3),
    "cos_reemp08_dropres_cutmix": _gru(coseno=True, reemplazo=0.8, drop_resumen=0.3, cutmix=0.5),
    "cos_reemp08_dropres05": _gru(coseno=True, reemplazo=0.8, drop_resumen=0.5),
    "cos_mano08_dropres": _gru(coseno=True, reemplazo=0.8, modo_reemplazo="mano", drop_resumen=0.3),
    # Cuarta ronda: más regularización o más épocas sobre la mejor de la tercera.
    "cos_reemp08_dropres05_e100": _gru(coseno=True, reemplazo=0.8, drop_resumen=0.5, epocas=100),
    "cos_reemp08_dropres07": _gru(coseno=True, reemplazo=0.8, drop_resumen=0.7),
    # Quinta ronda: el dropout del resumen siguió subiendo el acierto hasta 0.7.
    "cos_reemp08_dropres085": _gru(coseno=True, reemplazo=0.8, drop_resumen=0.85),
    "cos_reemp10_dropres07": _gru(coseno=True, reemplazo=1.0, drop_resumen=0.7),
    "cos_reemp08_dropres07_e100": _gru(coseno=True, reemplazo=0.8, drop_resumen=0.7, epocas=100),
    "lin_p8": _lineal(),
    "lin_c8": _lineal(copias_aumentadas=8),
    "lin_reemp": _lineal(reemplazo=0.5),
    "lin_reemp_c8": _lineal(reemplazo=0.5, copias_aumentadas=8),
    "lin_esp1": _lineal(espacial=1.0),
    "lin_apagar": _lineal(apagar=0.15),
    "lin_vel": _lineal(velocidad=(0.7, 1.4)),
}


def config_de(miembro):
    """'ls01_inv_s2' → (tipo, config con invertir y semilla)."""
    base, semilla = miembro.rsplit("_s", 1)
    invertir = base.endswith("_inv")
    tipo, c = CONFIGS[base.removesuffix("_inv")]
    if tipo == "gru":
        return tipo, replace(c, semilla=int(semilla), invertir=invertir)
    return tipo, replace(c, semilla=int(semilla))


def fabricar(miembro):
    tipo, c = config_de(miembro)
    return (ModeloGRUP9 if tipo == "gru" else ModeloLinealP9)(c)


def huella(miembro):
    """Cambia si cambia la configuración: el caché no se confunde entre versiones."""
    tipo, c = config_de(miembro)
    return hashlib.sha256(f"{tipo}{sorted(vars(c).items())}".encode()).hexdigest()[:10]


# --------------------------------------------------------------------------
# Entrenar pliegues (en procesos) y caché
# --------------------------------------------------------------------------

_DATOS = {}


def _iniciar(ruta):
    datos, y, glosas, _ = preparar([ruta])
    _DATOS.update(datos=datos, y=y, K=len(glosas))


def _pliegue(tarea):
    miembro, persona_fuera, ruta = tarea
    d = _DATOS["datos"]
    y, K = _DATOS["y"], _DATOS["K"]
    fuera = d.persona == persona_fuera
    inicio = time.time()
    modelo = fabricar(miembro).ajustar(d.X[~fuera], y[~fuera], K, persona=d.persona[~fuera])
    Xv = d.X[fuera]
    salida = {"simple": log_seguro(modelo.probabilidades(Xv))}
    for nombre, transformaciones in TTA.items():
        salida[nombre] = log_prob_tta(modelo, Xv, transformaciones)
    return ruta, {k: v.astype(np.float32) for k, v in salida.items()}, time.time() - inicio


def archivo_cache(cache, miembro, persona):
    return cache / f"{miembro}-{huella(miembro)}" / f"{persona}.npz"


def entrenar_faltantes(miembros, pliegues, ruta, cache, procesos):
    tareas = [(m, p, archivo_cache(cache, m, p)) for m in miembros for p in pliegues]
    tareas = [t for t in tareas if not t[2].exists()]
    entrenar_en_procesos(_pliegue, tareas, procesos, initializer=_iniciar, initargs=(ruta,))


def log_probabilidades(clave, pliegues, cache):
    """{persona: log P} de 'miembro' o 'miembro@salida'; 'p8:nombre' lee el caché de P8."""
    if clave.startswith("p8:"):
        with np.load(CACHE_P8 / f"{clave[3:]}.npz") as z:
            return {p: log_seguro(z[p]) for p in pliegues}
    miembro, _, salida = clave.partition("@")
    resultado = {}
    for p in pliegues:
        with np.load(archivo_cache(cache, miembro, p)) as z:
            resultado[p] = z[salida or "simple"].astype(float)
    return resultado


# --------------------------------------------------------------------------
# Normalización por persona (idea 6), probada solo con la cabeza lineal
# --------------------------------------------------------------------------

def columnas_por_persona(modo):
    """Columnas que se recentran: posición de la muñeca, forma de la mano o ambas."""
    columnas = []
    for b in (0, POR_MANO):
        if modo in ("muneca", "todo"):
            columnas += [b, b + 1]
        if modo in ("forma", "todo"):
            columnas += list(range(b + 2, b + 62))
    return np.array(columnas)


def _presencia(X, columna):
    return X[:, :, (0 if columna < POR_MANO else POR_MANO) + 62] > 0.5


def medias_presentes(X, columnas):
    return np.array([X[:, :, c][_presencia(X, c)].mean() if _presencia(X, c).any() else 0.0 for c in columnas])


def recentrar(X, propia, comun, columnas):
    """Cambia la media de la persona por la común, solo en cuadros con la mano presente."""
    X = X.copy()
    for j, c in enumerate(columnas):
        X[:, :, c] = np.where(_presencia(X, c), X[:, :, c] - propia[j] + comun[j], X[:, :, c])
    return X


def normalizacion_por_persona(datos, y, K, pliegues, semilla=0):
    """Cada persona de entrenamiento se recentra con sus propias medias; la de
    prueba, con las medias de k señas suyas tomadas al azar (lo que la página
    tendría tras k señas de la sesión; «todas» usa todas sus señas sin
    etiqueta, lo más optimista). Se mide con la cabeza lineal de P8 sin copias
    aumentadas (2 s por pliegue) para filtrar rápido."""
    rng = np.random.default_rng(semilla)
    resultados = {}
    for modo, ks in (("ninguno", (None,)), ("muneca", (10, 30, "todas")), ("forma", (10, 30, "todas")),
                     ("todo", (10, 30, "todas"))):
        for k in ks:
            por_persona = {}
            for p in pliegues:
                ent, val = datos.persona != p, datos.persona == p
                Xe, ye, Xv = datos.X[ent], y[ent], datos.X[val]
                if modo != "ninguno":
                    cols = columnas_por_persona(modo)
                    comun = medias_presentes(Xe, cols)
                    otras = sorted(set(datos.persona[ent]))
                    Xe = np.concatenate([recentrar(datos.X[datos.persona == q], medias_presentes(
                        datos.X[datos.persona == q], cols), comun, cols) for q in otras])
                    ye = np.concatenate([y[datos.persona == q] for q in otras])
                    idx = np.arange(len(Xv)) if k == "todas" else rng.choice(len(Xv), k, replace=False)
                    Xv = recentrar(Xv, medias_presentes(Xv[idx], cols), comun, cols)
                modelo = ModeloLineal(ConfigLineal()).ajustar(Xe, ye, K)
                por_persona[p] = evaluar(modelo.probabilidades(Xv), y[val], K)
            nombre = f"{modo}" + (f"_k{k}" if k else "")
            resultados[nombre] = {"por_persona": por_persona,
                                  "top1": float(np.mean([r["top1"] for r in por_persona.values()]))}
            print(f"normalización {nombre}: top1 {resultados[nombre]['top1']:.3f}", flush=True)
    base = resultados["ninguno"]["por_persona"]
    for nombre, r in resultados.items():
        if nombre != "ninguno":
            r["contra_sin_normalizar"] = comparacion_pareada(base, r["por_persona"])
    return resultados


# --------------------------------------------------------------------------
# Variantes
# --------------------------------------------------------------------------

def miembros_de(clave):
    return [] if clave.startswith("p8:") else [clave.partition("@")[0]]


def grus_pagina(gru, salida=""):
    """Las 6 GRU de la página con esa configuración: 3 semillas hacia adelante y 3 al revés."""
    sufijo = f"@{salida}" if salida else ""
    return [f"{gru}_s{s}{sufijo}" for s in SEMILLAS] + [f"{gru}_inv_s{s}{sufijo}" for s in SEMILLAS]


def ensamble_pagina(gru, lineal, salida="", peso_grus=0.5):
    """Como el modelo de la página: las 6 GRU (`peso_grus` repartido entre ellas;
    0.5 en P8) y la cabeza lineal (el resto)."""
    sufijo = f"@{salida}" if salida else ""
    return {**{g: peso_grus / 6 for g in grus_pagina(gru, salida)}, f"{lineal}_s0{sufijo}": 1 - peso_grus}


REFERENCIA = "P8"
P8_GRUS = [f"p8:geo_apagar_s{s}" for s in SEMILLAS] + [f"p8:geo_apagar_inv_s{s}" for s in SEMILLAS]
VARIANTES_FIJAS = {
    REFERENCIA: {**{g: 0.5 / 6 for g in P8_GRUS}, "p8:lineal_aumento": 0.5},
    "P8_gru_s0": {"p8:geo_apagar_s0": 1.0},
    "P8_gru_s1": {"p8:geo_apagar_s1": 1.0},
    "P8_gru_s2": {"p8:geo_apagar_s2": 1.0},
    "P8_lineal": {"p8:lineal_aumento": 1.0},
    "P8_grus": {g: 1 / 6 for g in P8_GRUS},
}


def variante(nombre):
    """Nombres:
    - los de VARIANTES_FIJAS (la referencia P8 y sus miembros, del caché de P8);
    - 'uno:CONFIG:S[:SALIDA]': una sola GRU (o cabeza lineal) con semilla S;
    - 'pag:GRU:LINEAL[:SALIDA]': el ensamble de la página con esas configuraciones;
    - 'pag8gru:LINEAL[:SALIDA]': las 6 GRU de P8 (caché) con otra cabeza lineal."""
    if nombre in VARIANTES_FIJAS:
        return VARIANTES_FIJAS[nombre]
    partes = nombre.split(":")
    if partes[0] == "uno":
        cfg, s, *salida = partes[1:]
        return {f"{cfg}_s{s}" + (f"@{salida[0]}" if salida else ""): 1.0}
    if partes[0] == "pag":
        gru, lineal, *salida = partes[1:]
        return ensamble_pagina(gru, lineal, salida[0] if salida else "")
    if partes[0] == "mezcla":  # 'mezcla:GRU1+GRU2:PESO_GRUS': las 12 GRU de dos configuraciones
        configs, peso = partes[1].split("+"), float(partes[2])
        grus = [g for c in configs for g in grus_pagina(c)]
        return {**{g: peso / len(grus) for g in grus}, "lin_p8_s0": 1 - peso}
    if partes[0] == "pagw":  # 'pagw:GRU:LINEAL:PESO_GRUS[:SALIDA]'
        gru, lineal, peso, *salida = partes[1:]
        return ensamble_pagina(gru, lineal, salida[0] if salida else "", float(peso))
    if partes[0] == "grus":  # 'grus:GRU[:SALIDA]': solo las 6 GRU
        gru, *salida = partes[1:]
        return {g: 1 / 6 for g in grus_pagina(gru, salida[0] if salida else "")}
    if partes[0] == "p8w":  # 'p8w:PESO_GRUS': la referencia con otro peso para las GRU
        peso = float(partes[1])
        return {**{g: peso / 6 for g in P8_GRUS}, "p8:lineal_aumento": 1 - peso}
    if partes[0] == "pag8gru":
        lineal, *salida = partes[1:]
        suf = f"@{salida[0]}" if salida else ""
        return {**{g: 0.5 / 6 for g in P8_GRUS}, f"{lineal}_s0{suf}": 0.5}
    raise ValueError(f"variante desconocida: {nombre}")


def comparacion_pareada(antes, despues, metrica="top1"):
    personas = sorted(antes)
    d = np.array([despues[p][metrica] - antes[p][metrica] for p in personas])
    return {
        "diferencia_media": float(d.mean()),
        "diferencias": {p: float(x) for p, x in zip(personas, d)},
        "personas_que_mejoran": int((d > 0).sum()),
        "personas_que_empeoran": int((d < 0).sum()),
        **pruebas_pareadas(d),
    }


def referencia_propia(nombre):
    """La comparación justa además de P8: una GRU sola contra la GRU de P8 con la
    misma semilla, y las 6 GRU contra las 6 de P8."""
    partes = nombre.split(":")
    if partes[0] == "uno" and CONFIGS[partes[1]][0] == "gru":
        return f"P8_gru_s{partes[2]}"
    if partes[0] == "uno":
        return "P8_lineal"
    return "P8_grus" if partes[0] == "grus" else None


def evaluar_variantes(nombres, pliegues, y_de, K, cache):
    memo = {}
    resultados = {}
    for nombre in nombres:
        pesos = variante(nombre)
        for clave in pesos:
            if clave not in memo:
                memo[clave] = log_probabilidades(clave, pliegues, cache)
        por_persona = {p: evaluar(combinar([np.exp(memo[c][p]) for c in pesos], list(pesos.values())), y_de[p], K)
                       for p in pliegues}
        resultados[nombre] = {"pesos": pesos, "por_persona": por_persona,
                              "top1": float(np.mean([r["top1"] for r in por_persona.values()])),
                              "top5": float(np.mean([r["top5"] for r in por_persona.values()]))}
    referencia = resultados.get(REFERENCIA)
    for nombre, r in resultados.items():
        if referencia and nombre != REFERENCIA:
            r["contra_P8"] = comparacion_pareada(referencia["por_persona"], r["por_persona"])
            r["contra_P8_top5"] = comparacion_pareada(referencia["por_persona"], r["por_persona"], "top5")
        propia = referencia_propia(nombre)
        if propia in resultados:
            r[f"contra_{propia}"] = comparacion_pareada(resultados[propia]["por_persona"], r["por_persona"])
        c = r.get("contra_P8", {})
        print(f"{nombre:45s} top1 {r['top1']:.3f} top5 {r['top5']:.3f}"
              + (f"  Δ {c['diferencia_media']:+.3f} mejoran {c['personas_que_mejoran']}/6 p {c['p_wilcoxon']:.3f}"
                 if c else ""), flush=True)
    return resultados


def exportar(nombre, pliegues, cache):
    """Guarda en el caché las log-probabilidades por pliegue de la variante
    combinada y de cada miembro, para que se pueda combinar con miembros de
    otras familias sin reentrenar. Devuelve su descripción para el json."""
    pesos = variante(nombre)
    por_miembro = {c: log_probabilidades(c, pliegues, cache) for c in pesos}
    combinada = {p: log_seguro(combinar([np.exp(por_miembro[c][p]) for c in pesos], list(pesos.values())))
                 for p in pliegues}
    archivo = cache / f"exportada_{nombre.replace(':', '_')}.npz"
    np.savez_compressed(archivo, **{f"combinada/{p}": v.astype(np.float32) for p, v in combinada.items()},
                        **{f"{c}/{p}": por_miembro[c][p].astype(np.float32) for c in pesos for p in pliegues})
    return {"variante": nombre, "archivo": str(archivo),
            "sha256": hashlib.sha256(archivo.read_bytes()).hexdigest(),
            "claves": "«combinada/<persona>» y «<miembro>[@tta]/<persona>»: log P (señas × 249 glosas), "
                      "filas en el orden de preparar() para esa persona; glosas en orden alfabético",
            "pesos": pesos}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("uaemex", type=Path)
    ap.add_argument("--variantes", nargs="+", default=[])
    ap.add_argument("--pliegues", nargs="+", default=list(PLIEGUES_SELECCION))
    ap.add_argument("--cache", type=Path, default=Path("datos/p9_cache"))
    ap.add_argument("--procesos", type=int, default=2)
    ap.add_argument("--salida", type=Path, help="p. ej. resultados/p9_aumento.json")
    ap.add_argument("--exportar", nargs="+", default=[], help="variantes cuyas log-probabilidades se guardan")
    ap.add_argument("--normalizacion", action="store_true", help="también la prueba de normalización por persona")
    ap.add_argument("--receta", type=Path, help="json con la receta recomendada, se copia a la salida")
    args = ap.parse_args()
    fuera_de_seleccion = set(args.pliegues) - set(PLIEGUES_SELECCION)
    if fuera_de_seleccion:
        raise SystemExit(f"en P9 solo se evalúa en {PLIEGUES_SELECCION}; no en {sorted(fuera_de_seleccion)}")

    nombres = [REFERENCIA] + [v for v in args.variantes if v != REFERENCIA]
    miembros = list(dict.fromkeys(m for v in nombres for c in variante(v) for m in miembros_de(c)))
    entrenar_faltantes(miembros, args.pliegues, args.uaemex, args.cache, args.procesos)

    datos, y, glosas, prueba = preparar([args.uaemex])
    K = len(glosas)
    y_de = {p: y[datos.persona == p] for p in args.pliegues}
    resultados = evaluar_variantes(nombres, args.pliegues, y_de, K, args.cache)
    if args.salida:
        salida = {
            "experimento": "P9 aumento, regularización y entrenamiento (selección en uaemex-01..06)",
            "datos": {"archivo": str(args.uaemex), "pliegues_evaluados": args.pliegues,
                      "solo_entrenan": list(RESERVADAS), "prueba_sin_tocar": prueba},
            "variantes": resultados,
            "para_integrar": [exportar(v, args.pliegues, args.cache) for v in args.exportar],
            "normalizacion_por_persona": (normalizacion_por_persona(datos, y, K, args.pliegues)
                                          if args.normalizacion else None),
            "receta": json.loads(args.receta.read_text()) if args.receta else None,
            "configs": {n: {"tipo": t, **vars(c)} for n, (t, c) in CONFIGS.items()},
            "tta": {n: [list(t) for t in ts] for n, ts in TTA.items()},
            "entorno": entorno(),
        }
        args.salida.parent.mkdir(parents=True, exist_ok=True)
        args.salida.write_text(json.dumps(salida, indent=2, ensure_ascii=False))
        print(f"escrito {args.salida}")


if __name__ == "__main__":
    main()
