"""Genera modelos/animaciones.json para el avatar (formato en docs/FORMATOS.md).

Por glosa se elige el medoide: la repetición cuya secuencia de features
está, en promedio, más cerca de las demás de esa glosa. No se promedian
repeticiones porque el promedio de dos movimientos emborrona los dos. El
origen del clip se elige con una sola tabla (PRIORIDAD): primero el canal C,
luego nuestras grabaciones (webcam continua, grabadas con web/grabar.html),
el canal B, los datasets de video (ITESO, CONADIS y el corpus22) y al final
UAEMex (~14 fotos sueltas por seña, estiradas a 2 s: el avatar inventa el
movimiento entre fotos y se ve amorfo). Algunas glosas tienen el clip fijado
a mano (CLIP_FIJO), por encima de esa prioridad.

Cómo se arma cada cuadro. La pose 3D del cuerpo que da MediaPipe en estos
videos es poco confiable (en UAEMex, ropa negra sobre fondo negro), pero las
manos sí se detectan bien. Por eso:
- el torso y la cabeza son un esqueleto fijo de proporciones humanas (el
  torso de quien seña casi no se mueve, y la pose detectada solo metía ruido);
- la muñeca sale de la trayectoria 2D de la mano en el marco de los hombros
  (la misma de las features), pasada a metros con un ancho de hombros de
  0.36 m; la profundidad se estima por la altura, con lo que mide ITESO
  (profundidad_manos.py);
- el codo se resuelve con cinemática inversa de dos huesos;
- la forma de la mano son sus coordenadas 3D («world», en metros), giradas a
  los ejes del avatar y apoyadas en la muñeca;
- si quien seña es zurdo, se espeja: el avatar siempre seña con la derecha;
- cada mano queda con la quiralidad de su brazo: si el seguimiento cruzó las
  dos manos se descruzan (`descruzar`); si no, la profundidad estimada con una
  sola cámara salió reflejada y se refleja de vuelta (`con_quiralidad`).

Limpieza, porque una sola detección falsa deja un brazo levantado todo el clip:
- se quitan las detecciones sueltas (rachas de menos de MINIMA_RACHA cuadros) y
  los saltos de la muñeca que se alejan mucho de sus vecinos (filtro de Hampel);
- se quitan los volteos de la mano (N12): un cuadro cuya mano gira más de
  GIRO_VOLTEO grados y al siguiente regresa es un error de MediaPipe, no un giro;
- los huecos sin mano de hasta HUECO_CORTO cuadros se rellenan girando la mano
  (slerp) de un lado al otro del hueco, en vez de dejarla congelada en el avatar;
- una mano que casi no se ve (menos de PRESENCIA_MINIMA del clip) se queda en
  reposo, y antes de su primera detección y después de la última sale del
  reposo y vuelve a él, en vez de quedarse congelada;
- la muñeca no sube más que la coronilla, y si la mano entra en la cabeza o
  en el torso se empuja hacia adelante;
- entre las repeticiones de una glosa se prefieren las que empiezan y terminan
  con la mano dominante en reposo (en estos datasets toda seña arranca y acaba
  abajo; si no, el marco de los hombros se estimó mal y todo queda corrido) y,
  de esas, las que no se salen del espacio de señas; luego el medoide.

Ejes del avatar: metros, origen entre los hombros, x hacia la izquierda de la
persona (en una cámara sin espejo, la derecha de la imagen), y hacia arriba,
z hacia la cámara. Las «world» de MediaPipe tienen y hacia abajo y z
alejándose, así que se multiplican por (1, −1, −1).

Uso:
    python -m lsm.palabras.animaciones modelos/animaciones.json \
        --secuencias datos/secuencias_uaemex.npz datos/secuencias_iteso.npz datos/secuencias_propias.npz \
        --letras datos/landmarks_d1.csv
"""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

from ..datos import LETRAS_ESTATICAS
from ..entrenar import cargar_landmarks
from ..features import normalizar
from .conjunto import (centros_por_persona, cortes, dominancia_por_persona, glosa_de, leer_secuencias,
                       leer_vocabulario, personas_de)
from .secuencias import corregir_aspecto, marco_del_cuerpo, preparar_sena, reordenar, secuencia

FPS = 15
CUERPO_INDICES = [0, 2, 5, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 23, 24]
PALMA_METROS = 0.09
CUADROS_UAEMEX = 30  # sus ~14 fotos no tienen tiempo real; 30 cuadros a 15 fps = 2 s (con 1.2 s se veía apresurado)
# Las sesiones de grabar.html no traen marcas de tiempo: la página procesa cada cuadro nuevo
# de la cámara (640×480, 30 fps) y una repetición dura ~58 cuadros, unos 2 s a 30 fps.
FPS_PROPIO = 30
LETRAS_CON_MOVIMIENTO = ["J", "K", "Ñ", "Q", "X", "Z"]
EJES = np.array([1.0, -1.0, -1.0])
# Prioridad de cada origen de los clips: gana el número más alto y, con la misma prioridad, deciden el reposo, el
# encuadre, el short de una sola seña (si quedan dos clips del canal C) y el medoide (elegir_candidato). La clave es
# el dataset, salvo en el canal, donde es la persona (canal-B, canal-C, canal-D): cada canal es otro origen. Un origen
# que no esté aquí falla con KeyError en vez de colarse con cualquier prioridad. Los clips fijados a mano (CLIP_FIJO)
# ganan a toda la tabla.
# Orden decidido por la integrante el 2026-12-08, al revisar la ronda 4 (canal C > nuestras grabaciones > canal B >
# datasets); antes (decisión del equipo, 2026-12-07) iban propias > canal (B y luego C) > datasets.
PRIORIDAD = {
    # Canal C: lo pidió ella sobre todas las grabaciones. Revisó sus cortes en video (25 se rehicieron con la regla del
    # proyecto: desde que empieza el movimiento de la seña hasta que acaba) y ya lo había elegido sobre el B o las
    # propias en PAPÁ, MAYO, PANTALÓN, CORRER y BLUSA.
    "canal-C": 5,
    # Nuestras grabaciones: la misma cámara y encuadre que la página (y a quien practica le sirve imitar a alguien
    # como él). Entran también las sesiones p4 de la prueba final (acuerdo B1: el avatar no entrena la red).
    "propio": 4,
    # Canal B: sus señas se cortaron a mano y la integrante revisó cada una en video.
    "canal-B": 3,
    # Datasets de video continuo. ITESO y CONADIS (intérpretes; CONADIS solo en CONADIS_EN_AVATAR). El corpus22 entra
    # aquí por decisión de la integrante, pero solo trae los puntos de la imagen, no los 3D («world»), y la forma de la
    # mano del avatar sale de esos: sus clips se quedan fuera (tiene_forma_3d) y hoy no da ninguna glosa.
    "iteso": 2, "conadis": 2, "corpus22": 2,
    # UAEMex: fotos sueltas, el último recurso. Ya iba debajo de ITESO y CONADIS antes del cambio; la integrante no
    # dio orden entre los datasets, así que ese orden se queda.
    "uaemex": 1,
    # Canal D: señas venezolanas, que pueden no ser las de la LSM (un solo video, con permiso, elegido por la integrante
    # para CARPINTERO; resultados/canal_d_anotaciones.json). Solo entra por CLIP_FIJO; por su cuenta no le gana a ningún
    # otro origen. Antes iba con el canal (3) y hoy da lo mismo: no trae otra glosa.
    "canal-D": 0,
    # Canales E y F: un solo video cada uno, con permiso de sus dueños, elegidos por la integrante para CONSTRUIR (E) y
    # DEPORTE (F) (2026-12-08; resultados/canal_e_anotaciones.json y canal_f_anotaciones.json). Como el D, solo entran
    # por CLIP_FIJO.
    "canal-E": 0,
    "canal-F": 0,
}
# Clips fijados a mano: la glosa usa ESTE clip (el origen exacto, como sale en animaciones.json) aunque otra fuente
# tenga más prioridad, incluso una grabación propia, y sin los filtros automáticos (mano levantada, CONADIS_EN_AVATAR).
# Los eligió la integrante mirando el avatar y los videos (revisiones del 2026-12-08). Si el clip no está en las
# secuencias (no se pasó su .npz en --secuencias), el generador lo avisa y decide la regla normal.
# Con el canal C al frente de PRIORIDAD, fijar un clip del C sigue sirviendo: elige entre los clips del C de la glosa,
# se salta el filtro de mano levantada y se usa entero (CANALES_CORTADOS_A_LA_SENA).
CLIP_FIJO = {
    # PAPÁ lleva una sola mano y las propias levantaban las dos. De los dos PAPÁ del canal C, el short suelto: la mano en
    # P sube de abajo directo a la barbilla y la otra se queda abajo (MediaPipe la ve en un solo cuadro, que la limpieza
    # quita). El otro sale de la frase «Tengo papá»: empieza con la mano ya en el pecho y pone el índice en los labios.
    # El de B (TzfEPqQtYFc/04, el que ganaba sin fijar cuando B iba antes que C) también es de una mano, pero su corte
    # empieza donde acaba de deletrear la P, a un lado de la cara, y la mano cruza de lado hasta la barbilla (13 cm en el
    # avatar): ese movimiento viene del deletreo. La integrante eligió el del canal C (2026-12-08).
    "PAPA": "canal-C/Zav7eyTr6po/00",
    # MAYO: la del canal C (la integrante pidió que gane); la propia se veía perdida y la del B es otra forma.
    "MAYO": "canal-C/dkLoFfU4uio/00",
    # PANTALÓN: la del canal C (la integrante pidió quitar la del B). Va fijada porque se hace a la altura de la cadera
    # y el filtro de mano levantada (MINIMO_ARRIBA, pensado para las fotos de UAEMex) la descartaría.
    "PANTALON": "canal-C/_cxw20l5pz0/02",
    # CORRER: la del canal C (la integrante la eligió sobre la del B, que se hace distinto; 2026-12-08).
    "CORRER": "canal-C/SDySXhAhJTA/00",
    # AYUDAR: el del canal B no sirve (MediaPipe no ve el brazo izquierdo), así que se queda el de ITESO; con él la
    # integrante vio mejor AYUDAR (ronda 3 de límites). El del canal C hace un movimiento muy corto.
    "AYUDAR": "iteso-0/Ayudar/32",
    # CONSTRUIR: la integrante eligió un video del canal E (2026-12-08). El del B casi no mueve las manos y el de ITESO
    # mete un brazo en la panza (el avatar lo tenía que sacar 20 cm y se veía trabado).
    "CONSTRUIR": "canal-E/1eMsvIOpuuI/00",
    # DEPORTE: la integrante eligió un video del canal F, de 24 a 27 s (2026-12-08).
    "DEPORTE": "canal-F/K_bdRepc4dA/00",
    # CARPINTERO: el clip del canal B se veía mal; la integrante eligió el del canal D (resultados/canal_d_anotaciones.json).
    "CARPINTERO": "canal-D/bDt77K_llS8/00",
}
# Un clip fijado de los canales B o C se usa entero, sin quitarle el reposo del principio y del final (sin_reposo_largo,
# pensado para los videos de ITESO de 5 s): esos cortes ya van desde que empieza el movimiento de la seña hasta que
# acaba (la regla del proyecto). A PANTALÓN, que acaba con las manos en la cadera, le quitaba 10 de sus 19 cuadros y en
# el avatar la mano izquierda no bajaba. El D no entra: su corte (del inicio del video al segundo 3, el que dio la
# integrante) trae 1.2 s de reposo con las manos entrelazadas. Los clips del canal que no están fijados se siguen
# recortando: cambiarlos movería glosas que la integrante ya revisó en el avatar (CABEZA, CINE, ESCUCHAR…).
CANALES_CORTADOS_A_LA_SENA = {"canal-B", "canal-C"}
# El canal C son shorts: unos traen una sola seña y otros una frase o varias señas seguidas (los días de la semana, «mi
# familia»). Si dos clips suyos de la misma glosa empatan, gana el short de una sola seña (elegir_candidato). El B no
# entra: son videos largos por tema y sus videos de una seña que empatan son dos: BICICLETA, 5 s de pedaleo con las
# manos borrosas, que cambiaría el clip que ya se veía en el avatar, y AYER, que hoy sale del C.
CANALES_DE_SHORTS = {"canal-C"}
# Solo en estas glosas el clip de CONADIS se usa en el avatar: se ve mejor que el de UAEMex (o igual
# y más fiel a la seña), medido como lo dibuja la página (herramientas/medir_avatar.mjs;
# resultados/conadis_avatar.json). En BUENAS-TARDES (los antebrazos se cruzan y la profundidad de
# una sola cámara los encima) y NOS-VEMOS se ve peor, así que ahí se queda UAEMex.
CONADIS_EN_AVATAR = {"POR-FAVOR", "BUENAS-NOCHES", "BUENOS-DIAS", "GRACIAS", "POLICIA", "BOMBERO"}
# Repeticiones fijadas a mano porque la regla automática elige mal. A diferencia de CLIP_FIJO, cada una solo decide
# entre las de su propio dataset (el del origen), así que la prioridad entre datasets no cambia.
# - BUENAS-TARDES: la elegida de UAEMex (uaemex-10/10002) casi no se mueve (MediaPipe no vio la mano en la
#   barbilla ni la izquierda en TARDE, y su marco del cuerpo quedó en la coronilla), así que el avatar «se ve
#   fluido» pero no se parece a la seña; 06002 es la más parecida al video de CONADIS (distancia DTW de las
#   muñecas 0.47 contra 1.52). Una grabación propia de la glosa sigue ganando por prioridad.
# PAPA (la repetición propia 0016) y CARPINTERO (canal D) estuvieron aquí; ahora van en CLIP_FIJO.
REPETICION_FIJA = {
    "BUENAS-TARDES": "uaemex-06/06002",
}
# En UAEMex el detector pierde la mano justo cuando sube frente a la cara (caras
# pixeladas y fotos movidas): una repetición sirve para el avatar solo si la mano
# dominante se vio levantada (sobre ARRIBA anchos de hombro) en varios cuadros.
ARRIBA = 1.0
MINIMO_ARRIBA = 0.3  # fracción de cuadros

# Esqueleto fijo (metros, ejes del avatar), con proporciones de un adulto promedio.
ANCHO_HOMBROS = 0.36
BRAZO, ANTEBRAZO = 0.28, 0.25
ESQUELETO = {
    0: (0.0, 0.21, 0.10),  # nariz
    2: (0.032, 0.235, 0.085), 5: (-0.032, 0.235, 0.085),  # ojos
    7: (0.075, 0.215, 0.0), 8: (-0.075, 0.215, 0.0),  # orejas
    9: (0.025, 0.165, 0.085), 10: (-0.025, 0.165, 0.085),  # boca
    11: (ANCHO_HOMBROS / 2, 0.0, 0.0), 12: (-ANCHO_HOMBROS / 2, 0.0, 0.0),  # hombros
    23: (0.13, -0.50, 0.0), 24: (-0.13, -0.50, 0.0),  # caderas
}
HOMBRO = {0: np.array(ESQUELETO[11]), 1: np.array(ESQUELETO[12])}  # brazo 0 = izquierdo
POLO_CODO = {0: np.array([0.5, -1.0, -0.3]), 1: np.array([-0.5, -1.0, -0.3])}  # abajo, afuera y un poco atrás

QUIRALIDAD_DUDOSA = 0.1  # palmas: con los dedos casi rectos el signo de `quiralidad` es ruido
# (altura bajo los hombros, delante de la nariz), en anchos de hombro; de profundidad_manos.py.
PROFUNDIDAD_POR_ALTURA = np.array([
    [-0.9, -0.7, -0.5, -0.3, -0.1, 0.1, 0.3, 0.5, 0.7, 0.9, 1.1, 1.3],
    [0.13, 0.27, 0.33, 0.36, 0.39, 0.42, 0.40, 0.38, 0.20, -0.02, -0.36, -0.41],
])
REPOSO_Z = 0.04  # la mano colgando, junto al muslo
MINIMA_RACHA = 2
PRESENCIA_MINIMA = 0.25
RAMPA = 4  # cuadros para salir del reposo o volver a él
HAMPEL_VENTANA, HAMPEL_MINIMO = 2, 0.12  # vecinos de cada lado; metros que siempre se toleran
REPOSO = 1.1  # anchos de hombro bajo los hombros: la mano está abajo (como SUBIR en web/segmentador.js)
CORONILLA = 0.30  # altura máxima de la muñeca (la cabeza del avatar llega a ~0.34 m)
# Volúmenes que la mano no puede atravesar, como los dibuja web/avatar.js, con margen.
CABEZA_CENTRO, CABEZA_RADIOS = np.array([0.0, 0.226, 0.0]), np.array([0.105, 0.135, 0.125])
TORSO_FRENTE, TORSO_ANCHO, TORSO_ALTURA = 0.13, 0.19, (-0.56, 0.05)


GIRO_VOLTEO = 60  # grados en un cuadro (1/15 s): una muñeca real no gira tanto
REGRESA = 30  # grados: tras ese giro, el cuadro siguiente vuelve cerca del anterior
HUECO_CORTO = 6  # cuadros sin mano entre dos con mano que se rellenan en vez de congelar


def interpolar_faltantes(a):
    """Rellena NaN a lo largo del tiempo (eje 0) con interpolación lineal por
    coordenada; antes del primer valor y después del último se repite el extremo."""
    a = a.copy()
    plano = a.reshape(len(a), -1)
    t = np.arange(len(a))
    for j in range(plano.shape[1]):
        bien = np.isfinite(plano[:, j])
        if bien.any() and not bien.all():
            plano[:, j] = np.interp(t, t[bien], plano[bien, j])
    return plano.reshape(a.shape)


def suavizar(a, ventana=3):
    """Promedio móvil en el tiempo: quita el temblor de MediaPipe sin mover los extremos."""
    if len(a) < ventana:
        return a
    relleno = np.concatenate([a[:1]] * (ventana // 2) + [a] + [a[-1:]] * (ventana // 2))
    nucleo = np.ones(ventana) / ventana
    return np.apply_along_axis(lambda v: np.convolve(v, nucleo, mode="valid"), 0, relleno)


def remuestrear_en_tiempo(a, n):
    t = np.linspace(0, 1, len(a))
    nuevo = np.linspace(0, 1, n)
    plano = a.reshape(len(a), -1)
    return np.stack([np.interp(nuevo, t, plano[:, j]) for j in range(plano.shape[1])], 1).reshape((n,) + a.shape[1:])


def marco_de_mano(forma):
    """Rotación de una mano relativa a su muñeca (columnas: ejes x, y, z): y hacia el
    nudillo del medio, x de meñique a índice, z = x × y."""
    y = forma[9] - forma[0]
    y = y / max(np.linalg.norm(y), 1e-9)
    x = forma[5] - forma[17]
    x = x - np.dot(x, y) * y
    x = x / max(np.linalg.norm(x), 1e-9)
    return np.stack([x, y, np.cross(x, y)], axis=1)


def _girar(R0, R1, a):
    """La rotación a una fracción `a` del camino más corto de R0 a R1 (equivale a slerp)."""
    relativa = R0.T @ R1
    angulo = np.arccos(np.clip((np.trace(relativa) - 1) / 2, -1, 1))
    if angulo < 1e-6:
        return R0
    eje = np.array([relativa[2, 1] - relativa[1, 2], relativa[0, 2] - relativa[2, 0], relativa[1, 0] - relativa[0, 1]])
    if np.linalg.norm(eje) < 1e-6:  # giro de ~180°: el eje es la columna dominante de (R + I) / 2
        simetrica = (relativa + np.eye(3)) / 2
        eje = simetrica[:, np.argmax(np.diag(simetrica))]
    eje = eje / np.linalg.norm(eje)
    K = np.array([[0, -eje[2], eje[1]], [eje[2], 0, -eje[0]], [-eje[1], eje[0], 0]])
    t = a * angulo
    return R0 @ (np.eye(3) + np.sin(t) * K + (1 - np.cos(t)) * K @ K)


def remuestrear_manos(formas, n):
    """Como remuestrear_en_tiempo para formas de mano (T, 2, 21, 3) relativas a la muñeca,
    pero interpolando el giro de la mano (slerp) y, aparte, la forma en su propio marco:
    promediar los puntos de una mano que gira entre dos fotos de UAEMex (~31° de una a otra)
    la encogía y el avatar sacaba de ahí una mano amorfa."""
    salida = remuestrear_en_tiempo(formas, n)
    tiempos = np.linspace(0, len(formas) - 1, n)
    for brazo in (0, 1):
        serie = formas[:, brazo]
        if not np.isfinite(serie).all():
            continue  # una mano que nunca se vio se queda como la da la interpolación lineal
        marcos = [marco_de_mano(f) for f in serie]
        locales = [f @ R for f, R in zip(serie, marcos)]
        for k, t in enumerate(tiempos):
            i = min(int(t), len(formas) - 2) if len(formas) > 1 else 0
            a = t - i if len(formas) > 1 else 0.0
            j = min(i + 1, len(formas) - 1)
            local = (1 - a) * locales[i] + a * locales[j]
            salida[k, brazo] = local @ _girar(marcos[i], marcos[j], a).T
    return salida


def angulo_entre(R0, R1):
    """Grados de la rotación que lleva el marco R0 al R1."""
    return float(np.degrees(np.arccos(np.clip((np.trace(R0.T @ R1) - 1) / 2, -1, 1))))


VOLTEO_MAS_LARGO = 3  # cuadros vistos que puede durar un volteo


def sin_volteos(formas, presente):
    """Quita (marca como no vistos) los volteos de MediaPipe: una racha de hasta VOLTEO_MAS_LARGO
    cuadros vistos cuya mano gira más de GIRO_VOLTEO grados respecto al último cuadro limpio,
    tras la cual la mano regresa a menos de REGRESA grados de él. Compara con los cuadros VISTOS
    más cercanos, así que un hueco en medio no lo esconde. formas: (T, 21, 3) relativas a la
    muñeca; presente: (T,) bool."""
    limpio = presente.copy()
    vistos = [t for t in range(len(formas)) if presente[t]]
    marcos = {t: marco_de_mano(formas[t]) for t in vistos}
    k = 1
    while k < len(vistos):
        ancla = marcos[vistos[k - 1]]
        if angulo_entre(ancla, marcos[vistos[k]]) > GIRO_VOLTEO:
            regreso = next((j for j in range(k + 1, min(k + 1 + VOLTEO_MAS_LARGO, len(vistos)))
                            if angulo_entre(ancla, marcos[vistos[j]]) < REGRESA), None)
            if regreso is not None:
                for j in range(k, regreso):
                    limpio[vistos[j]] = False
                k = regreso + 1
                continue
        k += 1
    return limpio


def huecos_cortos(presente, maximo=HUECO_CORTO):
    """Los cuadros no vistos que están en un hueco de hasta `maximo` cuadros con mano a los dos lados."""
    vistos = np.flatnonzero(presente)
    hueco = np.zeros_like(presente)
    for a, b in zip(vistos, vistos[1:]):
        if 1 < b - a <= maximo + 1:
            hueco[a + 1:b] = True
    return hueco


def interpolar_manos(formas):
    """Como interpolar_faltantes para formas de mano (T, 2, 21, 3), pero dentro de cada hueco la
    mano gira de un lado al otro (slerp) y la forma se interpola en su propio marco; mezclar los
    puntos en línea recta aplastaba la mano que gira. En las orillas se repite el extremo."""
    salida = interpolar_faltantes(formas)
    for brazo in (0, 1):
        vistos = np.flatnonzero(np.isfinite(formas[:, brazo]).all(axis=(1, 2)))
        for a, b in zip(vistos, vistos[1:]):
            if b - a < 2:
                continue
            Ra, Rb = marco_de_mano(formas[a, brazo]), marco_de_mano(formas[b, brazo])
            la, lb = formas[a, brazo] @ Ra, formas[b, brazo] @ Rb
            for t in range(a + 1, b):
                f = (t - a) / (b - a)
                salida[t, brazo] = ((1 - f) * la + f * lb) @ _girar(Ra, Rb, f).T
    return salida


def reposo(brazo):
    """Muñeca colgando junto a la cadera."""
    return HOMBRO[brazo] + np.array([0.03 if brazo == 0 else -0.03, -(BRAZO + ANTEBRAZO) * 0.97, REPOSO_Z])


def profundidad(altura):
    """z de la muñeca según su altura (`altura` en anchos de hombro bajo los
    hombros, como en las features): la mediana de ITESO de cuánto está delante
    de la nariz (resultados/profundidad_manos.json), sin quedar detrás de la
    mano en reposo. Antes se usaba una rampa que dejaba la mano a 0.3 m al
    frente a la altura de la cara: el doble de lo medido."""
    adelante = np.interp(altura, *PROFUNDIDAD_POR_ALTURA)
    return np.maximum(ESQUELETO[0][2] + adelante * ANCHO_HOMBROS, REPOSO_Z)


def sin_rachas_cortas(presente, minimo=MINIMA_RACHA):
    """Quita las detecciones que duran menos de `minimo` cuadros seguidos."""
    limpio = presente.copy()
    inicio = None
    for t, visto in enumerate(np.append(presente, False)):
        if visto and inicio is None:
            inicio = t
        elif not visto and inicio is not None:
            if t - inicio < minimo:
                limpio[inicio:t] = False
            inicio = None
    return limpio


def sin_saltos(trayectoria, presente):
    """Filtro de Hampel: descarta los cuadros cuya muñeca se aleja de la mediana
    de sus vecinos más de 3 desviaciones (y más de HAMPEL_MINIMO metros)."""
    limpio = presente.copy()
    vistos = np.flatnonzero(presente)
    for k, t in enumerate(vistos):
        vecinos = trayectoria[vistos[max(0, k - HAMPEL_VENTANA):k + HAMPEL_VENTANA + 1]]
        mediana = np.median(vecinos, axis=0)
        mad = np.median(np.linalg.norm(vecinos - mediana, axis=1))
        if np.linalg.norm(trayectoria[t] - mediana) > max(3 * 1.4826 * mad, HAMPEL_MINIMO):
            limpio[t] = False
    return limpio


def con_rampas_al_reposo(trayectoria, presente, brazo):
    """Antes de la primera detección y después de la última, el reposo (con
    RAMPA cuadros de transición); los huecos de en medio se interpolan."""
    t = trayectoria.copy()
    t[~presente] = np.nan
    vistos = np.flatnonzero(presente)
    t[:max(0, vistos[0] - RAMPA)] = reposo(brazo)
    t[min(len(t), vistos[-1] + RAMPA + 1):] = reposo(brazo)
    return interpolar_faltantes(t)


def munecas_desde_imagen(manos, centro, escala, espejo):
    """(F, 2, 3) muñecas en metros del avatar a partir de las manos 2D seguidas, limpias."""
    munecas = np.full((len(manos), 2, 3), reposo(0))
    presentes = np.zeros((len(manos), 2), bool)
    for brazo in (0, 1):
        destino = 1 - brazo if espejo else brazo
        m = manos[:, brazo, 0, :2]
        x = (m[:, 0] - centro[0]) / escala
        y = (m[:, 1] - centro[1]) / escala
        if espejo:
            x = -x
        crudas = np.stack([x * ANCHO_HOMBROS, -y * ANCHO_HOMBROS, profundidad(y)], axis=1)
        presente = sin_rachas_cortas(np.isfinite(crudas).all(axis=1))
        presente = sin_saltos(crudas, presente)
        if presente.mean() < PRESENCIA_MINIMA:
            munecas[:, destino], presentes[:, destino] = reposo(destino), False
            continue
        munecas[:, destino] = con_rampas_al_reposo(crudas, presente, destino)
        presentes[:, destino] = presente
    return munecas, presentes


def en_espacio_de_senas(muneca):
    """Baja la muñeca a la coronilla si la detección la dejó más arriba."""
    return np.array([muneca[0], min(muneca[1], CORONILLA), muneca[2]])


def adelante_para_no_atravesar(puntos):
    """Cuánto mover la mano hacia la cámara (z) para que ningún punto quede
    dentro de la cabeza (elipsoide) ni detrás del frente del torso."""
    empuje = 0.0
    rel = (puntos - CABEZA_CENTRO) / CABEZA_RADIOS
    dentro = (rel ** 2).sum(axis=1) < 1
    if dentro.any():
        superficie = CABEZA_RADIOS[2] * np.sqrt(np.clip(1 - rel[dentro, 0] ** 2 - rel[dentro, 1] ** 2, 0, None))
        # El milímetro de más evita que el redondeo del JSON la deje rozando por dentro.
        empuje = max(empuje, float(np.max(CABEZA_CENTRO[2] + superficie - puntos[dentro, 2])) + 0.001)
    frente = ((np.abs(puntos[:, 0]) < TORSO_ANCHO) & (puntos[:, 1] > TORSO_ALTURA[0])
              & (puntos[:, 1] < TORSO_ALTURA[1]) & (puntos[:, 2] < TORSO_FRENTE))
    if frente.any():
        empuje = max(empuje, float(np.max(TORSO_FRENTE - puntos[frente, 2])))
    return empuje


def extremos_en_reposo(manos, centro, escala, dominante):
    """0, 1 o 2: cuántos extremos de la seña (primera y última detección de la
    mano dominante) quedan abajo, en reposo."""
    altura = (manos[:, dominante, 0, 1] - centro[1]) / escala
    vista = altura[np.isfinite(altura)]
    return int(len(vista) > 0 and vista[0] > REPOSO) + int(len(vista) > 0 and vista[-1] > REPOSO)


def fuera_del_espacio(manos, centro, escala, espejo):
    """Fracción de cuadros con una muñeca detectada sobre la coronilla."""
    munecas, presentes = munecas_desde_imagen(manos, centro, escala, espejo)
    return float(np.mean(((munecas[:, :, 1] > CORONILLA) & presentes).any(axis=1)))


def alcanzable(hombro, muneca):
    """Acerca la muñeca al hombro si queda más lejos de lo que mide el brazo."""
    d = muneca - hombro
    largo = np.linalg.norm(d)
    maximo = 0.98 * (BRAZO + ANTEBRAZO)
    return hombro + d * min(1.0, maximo / max(largo, 1e-9))


def codo_ik(hombro, muneca, polo):
    """Cinemática inversa de dos huesos: el codo queda en el plano del polo,
    con los largos BRAZO y ANTEBRAZO."""
    d = muneca - hombro
    largo = max(np.linalg.norm(d), 1e-9)
    u = d / largo
    v = polo - np.dot(polo, u) * u
    v /= max(np.linalg.norm(v), 1e-9)
    coseno = np.clip((BRAZO ** 2 + largo ** 2 - ANTEBRAZO ** 2) / (2 * BRAZO * largo), -1, 1)
    return hombro + BRAZO * (coseno * u + np.sqrt(1 - coseno ** 2) * v)


def quiralidad(mano):
    """Hacia qué lado se doblan los dedos respecto a n = (p5 − p0) × (p17 − p0), en
    palmas. En ejes de mano derecha (como los del avatar), n sale por la palma de una
    mano derecha y por el dorso de una izquierda; como los dedos se doblan hacia la
    palma, sale positiva en una derecha y negativa en una izquierda. Cerca de 0 (mano
    plana) no decide."""
    n = np.cross(mano[5] - mano[0], mano[17] - mano[0])
    n /= max(np.linalg.norm(n), 1e-9)
    centro = mano[[0, 5, 9, 13, 17]].mean(axis=0)
    puntas = mano[[8, 12, 16, 20]] - centro
    return float(np.mean(puntas @ n) / max(np.linalg.norm(mano[9] - mano[0]), 1e-9))


def con_quiralidad(forma, derecha):
    """La profundidad de una sola cámara es ambigua: a veces MediaPipe da la mano
    reflejada (o el seguimiento le pasa al brazo la forma de la otra mano), y sale una
    mano izquierda en el brazo derecho, imposible de hacer. Se refleja a través del
    plano de la palma (muñeca, nudillo del índice y del meñique): la palma se queda
    donde está y apunta adonde apuntaba, y solo los dedos pasan a doblarse hacia el
    otro lado, que es lo que distingue una mano derecha de una izquierda.

    Antes se reflejaba z respecto a la muñeca. En una mano que apunta a la cámara eso
    dejaba los dedos apuntando al pecho (la muñeca tendría que doblarse 80-90°: la
    «mano caída» de HACER), y como la decisión depende de una quiralidad ruidosa, unas
    fotos se reflejaban y otras no y la mano daba volteos de 150-165° (N12)."""
    q = quiralidad(forma)
    if abs(q) > QUIRALIDAD_DUDOSA and (q > 0) != derecha:
        n = np.cross(forma[5] - forma[0], forma[17] - forma[0])
        n = n / max(np.linalg.norm(n), 1e-9)
        relativa = forma - forma[0]
        return forma[0] + relativa - 2 * np.outer(relativa @ n, n)
    return forma


def descruzar(manos, manos_3d):
    """Devuelve copias con las manos intercambiadas en los cuadros donde el
    seguimiento las cruzó: las dos tienen la forma de la otra mano (quiralidad al
    revés) y la del brazo derecho quedó a la derecha de la imagen."""
    manos, manos_3d = manos.copy(), manos_3d.copy()
    for f in range(len(manos)):
        if not np.isfinite(manos_3d[f]).all():
            continue
        q_izq, q_der = (quiralidad(manos_3d[f, brazo] * EJES) for brazo in (0, 1))
        cruzadas = manos[f, 1, 0, 0] > manos[f, 0, 0, 0]
        if q_izq > QUIRALIDAD_DUDOSA and q_der < -QUIRALIDAD_DUDOSA and cruzadas:
            manos[f] = manos[f, ::-1]
            manos_3d[f] = manos_3d[f, ::-1]
    return manos, manos_3d


def forma_3d(mano_3d, espejo, derecha):
    """Puntos 3D de una mano relativos a su muñeca, en ejes del avatar, con la
    quiralidad de la mano del brazo que la lleva."""
    m = mano_3d * EJES
    if espejo:
        m = m * np.array([-1.0, 1.0, 1.0])
    return con_quiralidad(m - m[0], derecha)


def sin_reposo_largo(manos, centro, escala, margen=3):
    """Índices [inicio, fin) sin el reposo de más al principio y al final: los videos
    de ITESO duran 5 s y la seña ocupa poco más de uno."""
    altura = (manos[:, :, 0, 1] - centro[1]) / escala
    activos = np.flatnonzero((altura < ARRIBA).any(axis=1))
    if len(activos) == 0:
        return 0, len(manos)
    return max(0, activos[0] - margen), min(len(manos), activos[-1] + 1 + margen)


def cuadros_del_clip(dataset, n):
    """Cuántos cuadros (a FPS) tiene el clip de una seña de `n` cuadros: las fotos de UAEMex
    se estiran a CUADROS_UAEMEX; el video propio se pasa de FPS_PROPIO a FPS; ITESO ya está a FPS."""
    if dataset == "uaemex":
        return CUADROS_UAEMEX
    if dataset == "propio":
        return max(2, round(n * FPS / FPS_PROPIO))
    return None


def clip_de_muestra(manos, manos_3d, centro, escala, espejo, dataset, entero=False):
    """Lista de cuadros {cuerpo, manos} en el sistema del avatar (ver el docstring). Con `entero`, sin quitar el
    reposo (CANALES_CORTADOS_A_LA_SENA)."""
    inicio, fin = (0, len(manos)) if entero else sin_reposo_largo(manos, centro, escala)
    manos, manos_3d = manos[inicio:fin], manos_3d[inicio:fin]
    n_cuadros = cuadros_del_clip(dataset, len(manos))
    munecas, presente = munecas_desde_imagen(manos, centro, escala, espejo)
    munecas = suavizar(munecas)
    formas = np.full_like(manos_3d, np.nan)
    for brazo in (0, 1):
        destino = 1 - brazo if espejo else brazo
        formas[:, destino] = [forma_3d(m, espejo, destino == 1) if np.isfinite(m).all() else np.full((21, 3), np.nan)
                              for m in manos_3d[:, brazo]]
    presente &= np.isfinite(formas[:, :, 0, 0])
    for brazo in (0, 1):
        limpio = sin_volteos(formas[:, brazo], presente[:, brazo])
        # Todo cuadro no limpio sin forma: también los que ya quitaron sin_rachas_cortas o Hampel,
        # que si no se rellenaban con su forma cruda (lo encontró la revisión de N12).
        formas[~limpio, brazo] = np.nan
        # Un hueco corto se rellena girando la mano y cuenta como visto: si no, el avatar
        # congelaría la última forma (rellenarManos en web/avatar.js).
        presente[:, brazo] = limpio | huecos_cortos(limpio)
    formas = interpolar_manos(formas)
    if n_cuadros:
        munecas, formas = remuestrear_en_tiempo(munecas, n_cuadros), remuestrear_manos(formas, n_cuadros)
        presente = remuestrear_en_tiempo(presente.astype(float), n_cuadros) > 0.5
    cuadros = []
    for muneca, forma, visto in zip(munecas, formas, presente):
        puntos = {k: np.array(v) for k, v in ESQUELETO.items()}
        lista_manos = []
        for brazo in (0, 1):
            w = alcanzable(HOMBRO[brazo], en_espacio_de_senas(muneca[brazo]))
            ok = visto[brazo] and np.isfinite(forma[brazo]).all()
            # Otra vez después de interpolar: mezclar dos cuadros puede dejar una mano ambigua.
            mano = con_quiralidad(forma[brazo], brazo == 1) if ok else None
            w = w + [0, 0, adelante_para_no_atravesar(mano + w if ok else w[None])]
            w = alcanzable(HOMBRO[brazo], w)
            puntos[(15, 16)[brazo]] = w
            puntos[(13, 14)[brazo]] = codo_ik(HOMBRO[brazo], w, POLO_CODO[brazo])
            lista_manos.append((mano + w).round(4).tolist() if ok else None)
        cuadros.append({"cuerpo": np.array([puntos[k] for k in CUERPO_INDICES]).round(4).tolist(),
                        "manos": lista_manos})
    return cuadros


def distancias_al_resto(X):
    """Suma de distancias de cada repetición a las demás (features estandarizadas)."""
    plano = X.reshape(len(X), -1)
    plano = (plano - plano.mean(0)) / (plano.std(0) + 1e-6)
    return np.linalg.norm(plano[:, None] - plano[None], axis=-1).sum(axis=1)


def medoide(X):
    return int(distancias_al_resto(X).argmin())


# Elegir entre repeticiones de UAEMex (N12). El medoide solo mira qué tan típica es una
# repetición, no si se ve creíble, y en fotos sueltas MediaPipe a veces da la mano volteada:
# en HACER el medoide (06201) giraba la mano a más de 450 °/s la mitad de la seña y 01201,
# casi igual de típica, no tiene ningún defecto. Regla (medida con una réplica del navegador
# sobre las 206 glosas de UAEMex: los clips que se ven mal bajan de 85 a 68):
CERCA_DEL_MEDOIDE = 1.15  # una alternativa debe ser casi igual de típica: suma de distancias ≤ 1.15 × la del medoide
MOVIMIENTO_MINIMO = 0.6  # y mover la muñeca al menos 0.6 × la mediana (que no gane la que casi no se movió)
MARGEN_PLAUSIBLE = 0.15  # entre las de costo ≤ mínimo + margen, la más típica
GIRO_RAPIDO = 30  # grados entre dos cuadros (450 °/s a 15 fps)
DOBLEZ_IMPOSIBLE = 70  # grados entre el antebrazo y la mano, como MUNECA_MAXIMA en web/cinematica.js
_CODO, _MUNECA = CUERPO_INDICES.index(14), CUERPO_INDICES.index(16)  # brazo derecho: el que seña


def costo_de_clip(cuadros):
    """Qué tan poco creíble se ve un clip: fracción de pasos entre cuadros con mano en los dos con
    la mano girando más de GIRO_RAPIDO (las dos manos) + la mitad de la fracción de cuadros con la muñeca derecha
    doblada más de DOBLEZ_IMPOSIBLE + la mitad de la fracción de cuadros sin mano derecha."""
    pasos = rapidos = 0
    for brazo in (0, 1):
        manos = [c["manos"][brazo] for c in cuadros]
        for a, b in zip(manos, manos[1:]):
            # Solo cuentan los pares con mano en los dos cuadros: si no, un clip con menos mano
            # parecía más creíble (revisión de N12). La mano ausente ya cuenta abajo.
            if a is not None and b is not None:
                pasos += 1
                Ra, Rb = marco_de_mano(np.array(a) - a[0]), marco_de_mano(np.array(b) - b[0])
                rapidos += angulo_entre(Ra, Rb) > GIRO_RAPIDO
    dobleces, vistas = [], 0
    for c in cuadros:
        mano = c["manos"][1]
        if mano is None:
            continue
        vistas += 1
        antebrazo = np.array(c["cuerpo"][_MUNECA]) - c["cuerpo"][_CODO]
        eje = np.array(mano[9]) - mano[0]
        coseno = antebrazo @ eje / max(np.linalg.norm(antebrazo) * np.linalg.norm(eje), 1e-9)
        dobleces.append(np.degrees(np.arccos(np.clip(coseno, -1, 1))) > DOBLEZ_IMPOSIBLE)
    doblez = float(np.mean(dobleces)) if dobleces else 0.0
    return rapidos / max(pasos, 1) + 0.5 * doblez + 0.5 * (1 - vistas / max(len(cuadros), 1))


def recorrido_de_muneca(cuadros):
    """Metros que recorre la muñeca derecha en el clip."""
    w = np.array([c["cuerpo"][_MUNECA] for c in cuadros])
    return float(np.linalg.norm(np.diff(w, axis=0), axis=1).sum())


def mas_plausible(lista):
    """(índice, cuadros) de la repetición elegida entre `lista` (candidatos que ya pasaron los
    filtros): el medoide siempre compite; otra solo si es casi igual de típica y se mueve."""
    distancias = distancias_al_resto(np.stack([c[1] for c in lista]))
    base = int(distancias.argmin())
    clips = [clip_de_muestra(*c[2]) for c in lista]
    if len(lista) == 1:
        return 0, clips[0]
    recorridos = [recorrido_de_muneca(c) for c in clips]
    minimo_mov = MOVIMIENTO_MINIMO * float(np.median(recorridos))
    elegibles = [base] + [i for i in range(len(lista)) if i != base
                          and distancias[i] <= CERCA_DEL_MEDOIDE * distancias[base] and recorridos[i] >= minimo_mov]
    costos = {i: costo_de_clip(clips[i]) for i in elegibles}
    mejor = min(costos.values())
    k = min((i for i in elegibles if costos[i] <= mejor + MARGEN_PLAUSIBLE), key=lambda i: distancias[i])
    return k, clips[k]


def prioridad_de(dataset, persona):
    """La prioridad del clip en PRIORIDAD: la de su dataset o, en el canal, la de su canal (persona canal-B, canal-C…)."""
    return PRIORIDAD[persona if dataset == "canal" else dataset]


def video_de(origen):
    """El video de un clip del canal: «canal-C/<video>/<corte>» → «canal-C/<video>»."""
    return origen.rsplit("/", 1)[0]


def elegir_candidato(lista):
    """Prioridad del dataset, reposo, encuadre y por último medoide de la misma fuente. En
    UAEMex (fotos sueltas), en vez del medoide, la más creíble entre las más típicas
    (mas_plausible, N12). Con solo dos, antes del medoide, el short de una sola seña."""
    mejor = max(c[0] for c in lista)
    lista = [c for c in lista if c[0] == mejor]
    mas_reposo = max(c[5] for c in lista)
    lista = [c for c in lista if c[5] == mas_reposo]
    menos_afuera = min(c[4] for c in lista)
    lista = [c for c in lista if c[4] == menos_afuera]
    if len(lista) == 2:
        # Con dos, el medoide no decide: los dos suman la misma distancia y ganaba el primero del .npz, es decir, el
        # orden de resultados/canal_c_anotaciones.json (16 glosas del canal C). Gana el short de una sola seña (c[6],
        # señas cortadas de su video, es 1) sobre el corte de una frase o de un video con varias: ahí la seña se hace
        # sola, sin venir de otra ni irse a la siguiente. Así eligió la integrante PAPÁ, y el NOS-VEMOS de la frase
        # acaba borroso. Si los dos son de una sola seña o los dos de varias, sigue ganando el primero (hoy, solo YO).
        # Fuera de CANALES_DE_SHORTS c[6] siempre es 1 y no cambia nada.
        lista = [c for c in lista if c[6] == 1] or lista
    if all(c[3].startswith("uaemex-") for c in lista):  # origen = "uaemex-NN/ident"
        return lista[mas_plausible(lista)[0]]
    return lista[medoide(np.stack([c[1] for c in lista]))]


# MediaPipe a veces detecta dos veces la misma mano en un cuadro; extraer.py manda la copia al
# brazo que quedaba libre y luego el seguimiento (seguir_manos) sigue a la copia: los brazos quedan
# intercambiados el resto del clip (CONADIS: BUENOS-DIAS cruzaba un brazo a través del otro, BOMBERO
# salía en espejo, BUENAS-NOCHES y BUENAS-TARDES se veían mal). En CONADIS la pose es buena, así que
# se quita la mano cuya muñeca queda mucho más cerca de la muñeca del OTRO brazo que de la suya. Dos
# manos juntas de verdad (POR-FAVOR) tienen cerca las dos muñecas del cuerpo y se quedan.
SIN_MANO_AJENA_EN = {"conadis"}
# El canal (alias B) ya sale limpio de extraer.py (manos falsas por color de piel, dibujos del video,
# manos repetidas y la mano dominante cuando la pose no ve la otra muñeca; ver acomodar_manos). Aquí
# solo se respeta el brazo que le dio extraer.py a cada mano: el seguimiento por continuidad
# (seguir_manos) ponía la mano real en el brazo izquierdo cuando entraba sola desde abajo cerca del
# centro (ÉL, ELLA, USTEDES y OREJAS se quedaban sin clip). No se le aplica sin_mano_ajena: en los
# pronombres la pose pone el brazo derecho fuera del cuadro y quitaría la mano real.
LADO_DE_LA_POSE_EN = {"canal"}
AJENA_FACTOR = 2.0  # la muñeca propia queda más de 2 veces más lejos que la ajena…
AJENA_MINIMO = 0.15  # …y a más de 0.15 (fracción de la imagen) de la mano


def con_lado_de_la_pose(cuerpo, manos, aspecto, centro_respaldo=None):
    """Como preparar_sena, pero cada mano se queda en el brazo que le dio extraer.py (la muñeca del
    cuerpo más cercana) en vez de seguirla por continuidad."""
    cuerpo, manos = corregir_aspecto(cuerpo, manos, aspecto)
    centro, escala = marco_del_cuerpo(cuerpo, manos, centro_respaldo)
    origen = np.where(np.isfinite(manos[:, :, 0, 0]), np.array([0, 1]), -1)
    return manos, centro, escala, origen


def sin_mano_ajena(cuerpo, manos, factor=AJENA_FACTOR, minimo=AJENA_MINIMO):
    """Copia de `manos` (F, 2, 21, k) sin las manos puestas en el brazo que no les toca según la pose."""
    manos = manos.copy()
    for f in range(len(manos)):
        if not np.isfinite(cuerpo[f, [15, 16], :2]).all():
            continue
        for k in (0, 1):
            if not np.isfinite(manos[f, k, 0, 0]):
                continue
            w = manos[f, k, 0, :2]
            propia = np.linalg.norm(w - cuerpo[f, (15, 16)[k], :2])
            ajena = np.linalg.norm(w - cuerpo[f, (15, 16)[1 - k], :2])
            if propia > factor * ajena and propia > minimo:
                manos[f, k] = np.nan
    return manos


def tiene_forma_3d(manos_3d):
    """True si algún cuadro trae los puntos 3D de alguna mano (`manos_3d`: F × 2 × 21 × 3)."""
    return bool(np.isfinite(manos_3d[:, :, 0, 0]).any())


def no_es_la_fijada(glosa, dataset, origen):
    """True si la glosa tiene una repetición fijada a mano (REPETICION_FIJA) del mismo dataset y esta no es."""
    fija = REPETICION_FIJA.get(glosa)
    return bool(fija) and fija.split("-", 1)[0] == dataset and origen != fija


def elegir_de_glosa(glosa, lista):
    """El clip fijado de la glosa (CLIP_FIJO) si está entre las candidatas; si no, la regla normal (elegir_candidato)."""
    fijado = [c for c in lista if c[3] == CLIP_FIJO.get(glosa)]
    return fijado[0] if fijado else elegir_candidato(lista)


def clips_fijos_faltantes(candidatos):
    """[(glosa, origen)] de CLIP_FIJO cuya glosa tiene candidatas pero no la fijada (falta su .npz en --secuencias)."""
    return [(glosa, origen) for glosa, origen in sorted(CLIP_FIJO.items())
            if glosa in candidatos and all(c[3] != origen for c in candidatos[glosa])]


def animaciones_de_glosas(rutas):
    return elegir_clips(candidatos_por_glosa(rutas))


def elegir_clips(candidatos):
    glosas = {}
    for glosa, lista in sorted(candidatos.items()):
        _, _, datos, origen, *_ = elegir_de_glosa(glosa, lista)
        glosas[glosa] = {"origen": origen, "cuadros": clip_de_muestra(*datos)}
    return glosas


def candidatos_por_glosa(rutas):
    vocabulario = leer_vocabulario()
    # glosa → [(prioridad, X, datos para el clip, origen, afuera, extremos en reposo, señas cortadas de su video)]
    candidatos = {}
    for ruta in rutas:
        z = leer_secuencias(ruta)
        personas = personas_de(z)
        respaldo = centros_por_persona(z, personas)
        dominante = dominancia_por_persona(z, personas, respaldo)
        # Cuántas señas se cortaron de cada short del canal C (CANALES_DE_SHORTS), contadas en todo el .npz.
        senas_del_video = Counter(video_de(f"{p}/{ident}") for p, ident in zip(personas, z["ident"])
                                  if p in CANALES_DE_SHORTS)
        for i, (a, b) in enumerate(cortes(z)):
            p = personas[i]
            aspecto = float(z["aspecto"][i])
            manos_crudas = z["manos"][a:b]
            if z["dataset"][i] in SIN_MANO_AJENA_EN:
                manos_crudas = sin_mano_ajena(z["cuerpo"][a:b], manos_crudas)
            preparar = con_lado_de_la_pose if z["dataset"][i] in LADO_DE_LA_POSE_EN else preparar_sena
            manos, centro, escala, origen = preparar(z["cuerpo"][a:b], manos_crudas, aspecto, respaldo.get(p))
            d = dominante[p]
            glosa = glosa_de(vocabulario, z["dataset"][i], z["clase"][i])
            origen_clip = f"{p}/{z['ident'][i]}"
            # Un clip fijado no pasa por los filtros automáticos: lo eligió una persona mirando el video
            # (PANTALÓN se hace a la altura de la cadera y MINIMO_ARRIBA lo descartaría).
            fijado = CLIP_FIJO.get(glosa) == origen_clip
            altura = (manos[:, d, 0, 1] - centro[1]) / escala
            if not fijado and np.mean(altura < ARRIBA) < MINIMO_ARRIBA:  # NaN cuenta como no vista
                continue
            if not fijado and z["dataset"][i] == "conadis" and glosa not in CONADIS_EN_AVATAR:
                continue
            if no_es_la_fijada(glosa, str(z["dataset"][i]), origen_clip):
                continue
            manos_3d = reordenar(z["manos_3d"][a:b], origen)  # mismas manos por brazo que en las features
            # La forma de la mano del avatar sale de los puntos 3D («world»). Un clip sin ninguno no tiene qué mano
            # poner: la página pondría la mano relajada todo el clip. Pasa con el corpus22, que solo trae los puntos
            # de la imagen; en los demás orígenes cada mano vista trae sus puntos 3D.
            if not fijado and not tiene_forma_3d(manos_3d):
                continue
            X = secuencia(z["cuerpo"][a:b], manos_crudas, aspecto, d, 16, respaldo.get(p))
            manos, manos_3d = descruzar(manos, manos_3d)
            entero = fijado and p in CANALES_CORTADOS_A_LA_SENA
            datos = (manos, manos_3d, centro, escala, d == 0, str(z["dataset"][i]), entero)
            afuera = fuera_del_espacio(manos, centro, escala, d == 0)
            reposo_ok = extremos_en_reposo(manos, centro, escala, d)
            candidatos.setdefault(glosa, []).append(
                (prioridad_de(str(z["dataset"][i]), p), X, datos, origen_clip, afuera, reposo_ok,
                 senas_del_video.get(video_de(origen_clip), 1)))
    return candidatos


def contar_origenes(glosas):
    """Cuenta las glosas elegidas por dataset; `origen` empieza con `dataset-persona`."""
    return Counter(clip["origen"].split("-", 1)[0] for clip in glosas.values())


def exigir_cobertura_propia(glosas, minimo, candidatos=None):
    """Evita publicar un avatar viejo si faltan sesiones propias en la entrada. Con `candidatos` también cuentan las
    glosas con grabación propia en las que ganó otro clip (el canal C, que va antes en PRIORIDAD, o CLIP_FIJO): esa
    sesión sí se pasó. Sin `candidatos`, solo las glosas cuyo clip elegido es propio."""
    if minimo < 0:
        raise ValueError("--min-glosas-propias no puede ser negativo")
    con_propia = {g for g, clip in glosas.items() if clip["origen"].startswith("propio-")}
    for glosa, lista in (candidatos or {}).items():
        if any(c[3].startswith("propio-") for c in lista):
            con_propia.add(glosa)
    propias = len(con_propia)
    if propias < minimo:
        raise ValueError(f"glosas con grabaciones propias: {propias}; se requieren {minimo}. "
                         "Comprueba que importaste todas las sesiones y pasaste secuencias_propias.npz "
                         "y secuencias_prueba_final.npz (las p4 se convierten aparte, con --prueba-final)")


def formas_de_letras(ruta_csv, por_letra=400, semilla=0):
    """Medoide de la forma normalizada de cada letra en D1 (partición train),
    como mano derecha vista de frente, con la palma de PALMA_METROS."""
    d1 = cargar_landmarks(ruta_csv)
    d1 = d1.filtrar(d1.particion == "train")
    rng = np.random.default_rng(semilla)
    letras = {}
    for k, letra in enumerate(LETRAS_ESTATICAS):
        idx = np.flatnonzero(d1.letra == k)
        idx = rng.choice(idx, min(por_letra, len(idx)), replace=False)
        P = normalizar(d1.puntos[idx], d1.es_izquierda[idx], d1.aspecto[idx])
        mano = P[medoide(P)]
        # normalizar ya la deja como mano derecha: antes se espejaba otra vez y las
        # 21 letras salían como mano izquierda en el brazo derecho (quiralidad < 0).
        mano = con_quiralidad(mano * EJES * PALMA_METROS, derecha=True)
        letras[letra] = {"mano": mano.round(4).tolist()}
    return letras


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("salida", type=Path)
    ap.add_argument("--secuencias", type=Path, nargs="+", required=True)
    ap.add_argument("--letras", type=Path, required=True)
    ap.add_argument("--min-glosas-propias", type=int, default=0,
                    help="rechaza la exportación si menos glosas traen sesiones propias en la entrada")
    args = ap.parse_args()

    candidatos = candidatos_por_glosa(args.secuencias)
    for glosa, origen in clips_fijos_faltantes(candidatos):
        print(f"aviso: {glosa} tiene fijado {origen} (CLIP_FIJO), pero ese clip no está en --secuencias; "
              "decide la regla normal", file=sys.stderr)
    glosas = elegir_clips(candidatos)
    try:
        exigir_cobertura_propia(glosas, args.min_glosas_propias, candidatos)
    except ValueError as error:
        ap.error(str(error))
    datos = {
        "fps": FPS,
        "cuerpo_indices": CUERPO_INDICES,
        "glosas": glosas,
        "letras": formas_de_letras(args.letras),
        "letras_con_movimiento": LETRAS_CON_MOVIMIENTO,
    }
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    args.salida.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")))
    print(f"escrito {args.salida}: {len(datos['glosas'])} glosas, {len(datos['letras'])} letras, "
          f"{args.salida.stat().st_size / 1e6:.1f} MB; origen {dict(contar_origenes(glosas))}")


if __name__ == "__main__":
    main()
