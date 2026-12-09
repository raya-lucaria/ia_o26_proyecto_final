"""Saca de cada seña la secuencia de puntos de las dos manos y del cuerpo.

Por cada cuadro: 33 puntos del cuerpo (PoseLandmarker) y hasta 2 manos de
21 puntos (HandLandmarker). Las manos se asignan al brazo del cuerpo cuya
muñeca queda más cerca, no a la etiqueta Left/Right de MediaPipe: con dos
manos esa etiqueta se confunde a menudo y el cuerpo es más estable.

Las fotos de una seña de UAEMex son cuadros seguidos. Con --video se leen
como un video (cuadros a 15 fps inventados): MediaPipe sigue cada mano desde
el cuadro anterior en vez de buscar la palma desde cero en cada foto, igual
que la página en vivo (web/camara.js). Con --recortes, en las fotos con
menos de dos manos se vuelven a buscar en 6 recortes que se traslapan
(2/3 del alto, así que el detector ve la mano el doble de grande). Ver P8.

Solo se guardan puntos. Las fotos y los videos (que muestran caras) se
quedan en datos/crudos/ y nunca se suben.

Con «conadis» la raíz es el manifiesto de anotaciones (resultados/conadis_anotaciones.json):
por video, la glosa (la dice el título del short), un alias de intérprete, el recorte que deja
solo a la persona y el tramo de la seña. Los videos están en datos/crudos/conadis/videos/.

Con «cicese» la raíz es la carpeta de videos del dataset «Mexican Sign Language Glosses (Dynamic
Signs)» del CICESE (Zenodo 10.5281/zenodo.18330565, CC BY 4.0): <GLOSA>/<GLOSA>_<sujeto>.mp4, 12
personas. Se extraen las 119 glosas; cuáles entran al vocabulario lo dice cicese_glosas.csv.

Con «canal» la raíz es resultados/canal_lsm_anotaciones.json: videos de un canal de enseñanza de LSM
(autorizado por su dueña) con varias señas cada uno; por seña, la glosa y el tramo (sin la
repetición). Los videos están en datos/crudos/canal_lsm/. El canal C (otro canal, también autorizado; shorts
verticales) usa el mismo dataset «canal» con su manifiesto, resultados/canal_c_anotaciones.json, que dice su carpeta
de videos (datos/crudos/canal_c/) y qué videos se voltean («espejo») o usan el acercamiento.

Uso:
    python -m lsm.palabras.extraer uaemex datos/crudos/uaemex datos/secuencias_uaemex.npz
    python -m lsm.palabras.extraer iteso datos/crudos/iteso datos/secuencias_iteso.npz
    python -m lsm.palabras.extraer conadis resultados/conadis_anotaciones.json datos/secuencias_conadis.npz
    python -m lsm.palabras.extraer cicese datos/crudos/cicese/videos datos/secuencias_cicese.npz
    python -m lsm.palabras.extraer canal resultados/canal_lsm_anotaciones.json datos/secuencias_canal.npz
    python -m lsm.palabras.extraer canal resultados/canal_c_anotaciones.json datos/secuencias_canal_c.npz
    python -m lsm.palabras.extraer limpiar datos/secuencias_canal_sin_limpiar.npz datos/secuencias_canal_limpia.npz
    python -m lsm.palabras.extraer limpiar entrada.npz salida.npz --manifiesto resultados/canal_c_anotaciones.json

En el canal la limpieza de confusiones va encendida y el acercamiento apagado; --sin-limpieza y
--acercamiento los cambian (también en los procesos hijos). datos/secuencias_canal.npz (sin opciones) ya sale
limpio y es el que usa el avatar. Las cuatro versiones de web/revision_manos.html (ver revision_manos.py) son
«canal --sin-limpieza» (datos/secuencias_canal_sin_limpiar.npz), lo mismo con --acercamiento
(datos/secuencias_canal_acercamiento_sin_limpiar.npz) y `extraer limpiar` sobre cada una (*_limpia.npz: da lo
mismo que extraer sin --sin-limpieza).
"""

import argparse
import os
import re
import unicodedata
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from itertools import product
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks.python import BaseOptions, vision

MODELO_MANOS = Path("modelos/hand_landmarker.task")
MODELO_CUERPO = Path("modelos/pose_landmarker_full.task")
MUNECA_IZQ, MUNECA_DER = 15, 16  # en el cuerpo: lados anatómicos de la persona
FPS_ITESO = 15  # los videos van a 30 o 60 fps; 15 basta para el movimiento de una seña


@dataclass(frozen=True)
class Muestra:
    """Una repetición de una seña: sus cuadros vienen de fotos o de un video."""
    dataset: str
    clase: str
    persona: str
    ident: str
    archivos: tuple  # fotos en orden, o un solo video
    recorte: tuple = None  # (x0, y0, x1, y1) en fracciones del cuadro: solo la persona
    tramo: tuple = None  # (t_inicio, t_fin) en segundos: solo la seña
    tapar: tuple = ()  # cajas (x0, y0, x1, y1) en fracciones del cuadro que se pintan antes de MediaPipe
    manos_juntas: bool = False  # canal: la seña lleva una mano encima de la otra (acomodar_manos)
    espejo: bool = False  # canal: el video viene volteado; cada cuadro se voltea antes de MediaPipe (ver procesar)
    acercamiento: bool = False  # canal: el acercamiento (ACERCAR_EN) solo para este video, marcado en el manifiesto


def muestras_uaemex(raiz):
    """.../MSLwords1/<clase>/<persona><clase>/<cuadros>.jpg (el zip de Mendeley
    agrega carpetas arriba de MSLwords1)."""
    muestras = []
    base = next(raiz.rglob("MSLwords1"))
    for carpeta in sorted(base.glob("*/*")):
        fotos = tuple(sorted(carpeta.glob("*.jpg")))
        if carpeta.is_dir() and fotos:
            clase = carpeta.parent.name
            muestras.append(Muestra("uaemex", clase, carpeta.name[:-len(clase)] or "?", carpeta.name, fotos))
    return muestras


def sin_acentos(texto):
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().upper()


def muestras_iteso(raiz):
    """<Palabra>/<video>. La página no dice quién es quién: el nombre del
    archivo («12», «12_1», «12_2», «IMG_5922») es la única pista y se guarda."""
    muestras = []
    for video in sorted(p for p in raiz.glob("*/*") if p.suffix.lower() in (".mp4", ".mov")):
        clase = sin_acentos(re.sub(r"\s+\d+$", "", video.parent.name))
        muestras.append(Muestra("iteso", clase, "?", f"{video.parent.name}/{video.stem}", (video,)))
    return muestras


CARPETA_CONADIS = Path("datos/crudos/conadis/videos")


def muestras_conadis(manifiesto, carpeta=CARPETA_CONADIS):
    """Los shorts de CONADIS marcados como usables en el manifiesto. La clase es la glosa y
    la persona, el alias del intérprete (nunca su nombre)."""
    import json
    muestras = []
    for v in json.loads(Path(manifiesto).read_text())["videos"]:
        if not v["usable"]:
            continue
        r = v["recorte"]
        muestras.append(Muestra("conadis", v["glosa"], v["interprete"], v["id"], (carpeta / f"{v['id']}.mp4",),
                                (r["x0"], r["y0"], r["x1"], r["y1"]), (v["t_inicio"], v["t_fin"])))
    return muestras


CARPETA_CICESE = Path("datos/crudos/cicese/videos")


def muestras_cicese(raiz=CARPETA_CICESE):
    """Un video por glosa y sujeto: <GLOSA>/<GLOSA>_<sujeto>.mp4 (el .7z de Zenodo agrega una carpeta
    arriba). La clase es el nombre de la carpeta del CICESE (cicese_glosas.csv la traduce) y la
    persona, el número de sujeto (0 intérprete, 11 persona sorda, 1–10 personas que no señan)."""
    def igual(nombre):  # algunos archivos escriben la Ñ como «NY» (DAÑAR/DANYAR_0.mp4)
        return unicodedata.normalize("NFC", nombre).replace("Ñ", "NY")

    muestras, saltados = [], []
    for video in sorted(Path(raiz).rglob("*.mp4")):
        m = re.fullmatch(r"(.+)_(\d+)", unicodedata.normalize("NFC", video.stem))
        carpeta = unicodedata.normalize("NFC", video.parent.name)
        if m is None:
            raise ValueError(f"nombre inesperado en CICESE: {video}")
        if igual(m.group(1)) != igual(carpeta):  # TEMPERATURA/ trae copias exactas de FIEBRE_*.mp4
            saltados.append(f"{carpeta}/{video.name}")
            continue
        muestras.append(Muestra("cicese", carpeta, m.group(2), f"{carpeta}/{carpeta}_{m.group(2)}", (video,)))
    if saltados:
        print(f"CICESE: se saltan {len(saltados)} videos con el nombre de otra glosa: {', '.join(saltados[:3])}…")
    return muestras


CARPETA_CANAL = Path("datos/crudos/canal_lsm")


def muestras_canal(manifiesto, carpeta=None):
    """Una muestra por seña anotada: el mismo video con su tramo (sin la repetición). La clase es la
    glosa y la persona, el alias de la intérprete (nunca su nombre). Los videos están en `carpeta`; sin ella, en la
    que dice el manifiesto («carpeta_videos», p. ej. el canal C en datos/crudos/canal_c) o en CARPETA_CANAL (B).
    Un video con «espejo» se voltea al extraer (canal C: la intérprete es diestra, pero en 50 de sus shorts la mano
    que hace la seña sale del lado derecho de la imagen, como en un video en espejo; así todas las señas quedan con
    la mano dominante en la ranura derecha, como supone DOMINANTE_CANAL). Un video con «acercamiento» usa el
    acercamiento aunque el dataset no esté en ACERCAR_EN (canal C: solo donde se comprobó que ayuda)."""
    import json
    datos = json.loads(Path(manifiesto).read_text())
    carpeta = Path(carpeta or datos.get("carpeta_videos") or CARPETA_CANAL)
    muestras = []
    for v in datos["videos"]:
        recorte = v.get("recorte")
        caja = None if recorte is None else (recorte["x0"], recorte["y0"], recorte["x1"], recorte["y1"])
        for n, s in enumerate(v["senas"]):
            video = carpeta / f"{v['id']}.mp4"
            muestras.append(Muestra("canal", s["glosa"], v["interprete"], f"{v['id']}/{n:02d}", (video,), caja,
                                    (s["t_inicio"], s["t_fin"]), tuple(tuple(c) for c in s.get("tapar", ())),
                                    bool(s.get("manos_juntas", False)), bool(v.get("espejo", False)),
                                    bool(v.get("acercamiento", False))))
    return muestras


def tapar(bgr, cajas):
    """Copia del cuadro con cada caja (x0, y0, x1, y1), en fracciones, pintada de gris. Es para los
    dibujos que el video pone junto a la persona: en PIES del canal, el dibujo de un pie con color de piel
    que MediaPipe toma por mano. Como busca máximo dos manos, el dibujo le quitaba el lugar a la segunda
    mano real (salía en todos los cuadros), y acomodar_manos lo quitaba después, ya sin la otra mano."""
    if not cajas:
        return bgr
    bgr = bgr.copy()
    alto, ancho = bgr.shape[:2]
    for x0, y0, x1, y1 in cajas:
        bgr[int(round(y0 * alto)):int(round(y1 * alto)), int(round(x0 * ancho)):int(round(x1 * ancho))] = 128
    return bgr


def recortar(bgr, recorte):
    """El cuadro reducido a la caja (x0, y0, x1, y1) en fracciones; sin caja, igual."""
    if not recorte:
        return bgr
    alto, ancho = bgr.shape[:2]
    x0, y0, x1, y1 = recorte
    return bgr[int(round(y0 * alto)):int(round(y1 * alto)), int(round(x0 * ancho)):int(round(x1 * ancho))]


# Con 0.3, en UAEMex no se ve mano en 27 % de los cuadros; con 0.1, en 15 %, y la GRU
# reconoce mejor (P7). La página usa el mismo valor (web/camara.js).
CONFIANZA_MANOS = 0.1
_detectores = None
_detector_cerca = None
_confianza_manos = CONFIANZA_MANOS
_fotos_como_video = False
_recortes = False
_solo_piel = False
SEPARACION_MINIMA = 0.08  # entre muñecas, en fracción de la imagen: más cerca es la misma mano

# Canal (alias B): en el video de pronombres MediaPipe ve manos en el estampado de la blusa, y con más
# confianza que la mano real (en YO, a 0.5 solo queda la falsa), así que subir la confianza no sirve.
# Lo que sí las separa es el color bajo los huesos de la mano: en las reales casi todo es piel (mediana
# 1.00) y en las falsas, tela blanca con estampado (0.21–0.36). PIEL_MINIMA es el valle del histograma
# de los pronombres (casi nada entre 0.5 y 0.9). Solo se usa donde se comprobó: el rango de piel en
# YCrCb es fijo y con otra piel u otra luz habría que volver a medirlo.
SOLO_PIEL_EN = {"canal"}
PIEL_MINIMA = 0.5
PIEL_CR, PIEL_CB, PIEL_Y_MINIMA = (135, 175), (80, 130), 60
# El rango fijo se midió con los dos primeros videos; en otros videos del canal la imagen tira a azul o a
# rosa y hasta la cara queda fuera (Interrogativas: 0 % de manos reales pasaban; Días y Meses, 31 %). Por
# eso un punto también es piel si su color queda a ±PIEL_CERCA_DE_LA_CARA (en Cr y en Cb) del color de las
# mejillas de ella en ese video (color_de_la_cara). La unión de las dos reglas deja pasar 98–100 % de las
# manos reales en ocho videos, también las levantadas frente a la ventana que la luz pinta de azul, y
# ninguna de las 163 manos falsas de la blusa (la más alta llega a 0.49).
PIEL_CERCA_DE_LA_CARA = 10
_cara = None  # color (Y, Cr, Cb) de la cara en el video que se está extrayendo
HUESOS_MANO = [(0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8), (5, 9), (9, 10), (10, 11), (11, 12),
               (9, 13), (13, 14), (14, 15), (15, 16), (13, 17), (17, 18), (18, 19), (19, 20), (0, 17)]
# Y después, por seña (acomodar_manos): una mano que queda lejos de las dos muñecas del cuerpo cuando la
# pose ve las dos es otra cosa (en PIES, el dibujo del pie de la orilla del video); dos manos casi encimadas
# son la misma detectada dos veces; y si la pose no ve la muñeca del brazo no dominante (los pronombres: la
# mano izquierda está abajo, fuera del cuadro) solo hay una mano, la dominante: si quedan dos (la otra suele
# ser la cara o el cuello, que también son piel), la que sigue de donde iba. B es diestra.
DOMINANTE_CANAL = 1
# Acercamiento (canal): los videos son chicos (626×360) y con una mano sobre la otra (PIES, AYUDAR) MediaPipe
# casi siempre ve una sola. Un segundo detector mira, en cada cuadro, la zona de la persona ampliada
# ACERCAMIENTO veces (caja_de_acercamiento); si el cuadro entero dio menos de dos manos, se agregan las del
# acercamiento que no sean una mano ya vista (distancia punto a punto menor que MISMA_MANO palmas). Después
# pasan por el mismo filtro de piel y por acomodar_manos.
# Apagado por omisión (`extraer canal ... --acercamiento` lo prende para el canal): sube el porcentaje de cuadros
# con dos manos, pero parte de esa subida son copias de la misma mano, y en los clips hay más confusiones (más
# copias para la limpieza y manos deformes en CAMIONETA que no se limpian). La integrante decide mirando
# web/revision_manos.html (N23 en docs/NOTAS_ESTUDIO.md).
ACERCAR_EN = set()
ACERCAMIENTO = 2.0
# La caja: ACERCAR_LADO anchos de hombro a cada lado del centro de los hombros, desde ACERCAR_ARRIBA anchos arriba
# de la nariz hasta abajo. Lo que ayuda es que la zona sea chica (MediaPipe reduce la imagen a su tamaño de todos
# modos): con 1.8 y 1.0, PIES 79 % de cuadros con las dos manos y el dibujo de la nariz entraba como «mano» en
# NARIZ; con 1.2 y 0.6, PIES 86 % y NARIZ sin mano falsa; con 0.8 y 0.3 se corta la mano (PIES 61 %).
ACERCAR_LADO = 1.2
ACERCAR_ARRIBA = 0.6
MISMA_MANO = 0.3
_acercar = False
_caja_cerca = None
LEJOS_DE_LAS_MUNECAS = 1.0  # anchos de hombro
# Sin la otra muñeca y con dos manos, la que se queda es la que sigue de donde iba la muñeca dominante. Pero a veces
# la otra es un pedazo de la misma mano (BIEN del canal C: al bajar la mano al pecho MediaPipe sigue viendo una
# manita en la punta de los dedos, de silueta 25 a 60 veces más chica): su «muñeca» cae en los dedos, más cerca de
# donde iba, y se quitaba la mano entera. Si una tiene al menos PEDAZO veces el área de la otra, la otra cae dentro
# de su silueta (DENTRO) y el área de la grande se parece más a la de la mano dominante del cuadro anterior, se quita
# la chica. Lo del área anterior evita quedarse con la cara cuando la mano real es un puño frente a ella. (Por
# posición no sirve: la mano baja y gira, y el pedazo de la punta queda más cerca de la mano de antes.)
PEDAZO = 4.0
ENCIMADAS = 0.5  # distancia entre los centros de dos manos, en largos de palma: menos es la misma mano
MUNECA_VISIBLE = 0.5

# Limpieza de confusiones (canal, después de acomodar_manos; ver limpiar_confusiones). Con y sin acercamiento
# quedaban confusiones de pocos cuadros que la integrante vio en los clips: la misma mano dibujada dos veces
# (una por ranura), la mano que se pasa a la otra ranura unos cuadros y regresa o que empieza o termina la seña
# en la otra ranura (la izquierda que sube sale roja hasta que la pose ve su muñeca), y manos de uno o dos
# cuadros del otro lado del cuerpo. Las distancias van en anchos de hombro (mediana de la seña, con el aspecto)
# y, entre dos manos, son la distancia media de sus 21 puntos: así cuentan la posición y la forma.
# Encendida por omisión para el canal (la pidió la integrante); `--sin-limpieza` la apaga, para reproducir las
# versiones sin limpiar de web/revision_manos.html.
LIMPIAR_EN = {"canal"}
# Entre dos cuadros seguidos la misma mano se mueve menos de 0.21 en el 95 % de los casos y menos de 0.40 en el
# 98 % (8356 pares de las 268 señas); más de SALTO es otra mano.
SALTO = 0.5
HUECO = 3  # cuadros sin ver una mano que su pista aguanta (con un hueco la mano suele moverse rápido)
CAMBIO_PENAL = 0.25  # seguir a la mano en la otra ranura cuesta esto más (fracción de SALTO): solo si es claro
VENTANA = 4  # cuadros antes y después donde se mira si una pista corta sigue a otra mano
PASO = 0.15  # cuánto más se tolera por cada cuadro de hueco al mirar si una pista corta sigue a otra mano
CORTA = 4  # cuadros (un cuarto de segundo): «pocos cuadros»
# Un cambio de lado más largo (hasta un segundo) solo se deshace si la pose dice claro, en algún cuadro de los
# tramos vecinos (o del tramo mismo, si está en la orilla de la pista), en qué brazo está esa mano. AYUDAR: la palma
# izquierda sale como derecha 10 cuadros (la pose cruza las muñecas justo ahí).
PUENTE = 15
# Copias: en las verificadas (CALOR, CAMIONETA, AYUDAR) 0.67–1.00 de los puntos de una caen dentro de la silueta
# de la otra; en dos manos reales que se tocan (SEMANA, BRAZO), 0.05–0.19. Pero dos manos de verdad encimadas
# (BARCO, CUARTO, MAESTRO, PIES) también pasan de 0.6: por eso además hace falta que la pose diga dónde está la
# mano o que una de las dos dure pocos cuadros. De las dos detecciones de una copia se queda la de silueta más
# grande: la otra suele ser una raya o un pedazo de la mano (CALOR, LENGUA-DE-SEÑAS, CREER, BAJO, REGLA).
DENTRO = 0.6
MARGEN_DENTRO = 0.05  # anchos de hombro alrededor de la silueta
# La pose dice de qué brazo es una mano si la muñeca de ese brazo está a menos de CERCA_POSE (el 90 % de las
# manos del canal está a menos de 0.28–0.31 de la suya) y la del otro brazo al menos LEJOS_POSE veces más lejos.
# Con las muñecas de la pose cruzadas o juntas no se le cree (AYUDAR, CARPINTERO: se equivoca de brazo).
CERCA_POSE = 0.35
LEJOS_POSE = 2.0
# Para una aparición aislada (una mano que acomodar_manos pasó a la dominante porque la pose no veía la otra
# muñeca) también se usa la muñeca que la pose estima aunque no la vea: si está a menos de CERCA_DEBIL, la mano
# se pasa a ese brazo en vez de quitarla. Las manos izquierdas reales que la limpieza quitaba (JOVEN, GRACIAS,
# BICICLETA, SEMANA, MERCADO) quedan a 0.06–0.47 de esa muñeca; las manos falsas (el hombro en ELLA, el cuello en
# TÚ, el codo en PARED), a 0.95–1.89.
CERCA_DEBIL = 0.5
# Una mano está «del otro lado» si su muñeca pasa la línea media de los hombros por más de LADO_MARGEN. Sin esta
# condición la regla de las apariciones aisladas quitaba manos reales que se mueven rápido (AVIÓN, PARED,
# NOS-VEMOS: 15 de 102 eventos revisados eran manos reales).
LADO_MARGEN = 0.25
PASADAS = 5  # se repite hasta que no cambia nada; en las 268 señas cambian algo a lo más 2 pasadas


def _detector_de_manos(corriendo, confianza_manos):
    return vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(MODELO_MANOS)), running_mode=corriendo,
        num_hands=2, min_hand_detection_confidence=confianza_manos, min_hand_presence_confidence=confianza_manos))


def _iniciar(modo, confianza_manos=CONFIANZA_MANOS, fotos_como_video=False, recortes=False, solo_piel=False,
             acercar=False):
    global _detectores, _confianza_manos, _fotos_como_video, _recortes, _solo_piel, _acercar, _detector_cerca
    _confianza_manos, _fotos_como_video, _recortes, _solo_piel = confianza_manos, fotos_como_video, recortes, solo_piel
    corriendo = vision.RunningMode.VIDEO if modo == "video" else vision.RunningMode.IMAGE
    manos = _detector_de_manos(corriendo, confianza_manos)
    _acercar = acercar and modo == "video"
    _detector_cerca = _detector_de_manos(corriendo, confianza_manos) if _acercar else None
    # Con 0.5 (el valor por defecto) el cuerpo sale en 47 % de los cuadros de UAEMex
    # (ropa negra sobre fondo negro y caras pixeladas); con 0.2, en 74 %.
    cuerpo = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(MODELO_CUERPO)), running_mode=corriendo,
        min_pose_detection_confidence=0.2, min_pose_presence_confidence=0.2))
    _detectores = (manos, cuerpo)


def _iniciar_proceso(opciones, acercar_en, limpiar_en):
    """Inicio de cada proceso hijo de main: fija ACERCAR_EN y LIMPIAR_EN (en macOS los hijos arrancan con el módulo
    recién importado y no ven lo que el padre cambió) y crea los detectores con `opciones` (las de _iniciar)."""
    global ACERCAR_EN, LIMPIAR_EN
    ACERCAR_EN, LIMPIAR_EN = set(acercar_en), set(limpiar_en)
    _iniciar(*opciones)


def puntos_de_cuadro(rgb, tiempo_ms=None):
    """Puntos de un cuadro. Mano 0 = la del brazo izquierdo de la persona,
    mano 1 = la del derecho; NaN si falta. Además de las coordenadas de imagen
    se guardan las «world» de MediaPipe (metros, origen en la cadera o en el
    centro de la mano): con ellas se anima el avatar en 3D."""
    manos_det, cuerpo_det = _detectores
    imagen = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb))
    if tiempo_ms is None:
        r_manos, r_cuerpo = manos_det.detect(imagen), cuerpo_det.detect(imagen)
    else:
        r_manos = manos_det.detect_for_video(imagen, tiempo_ms)
        r_cuerpo = cuerpo_det.detect_for_video(imagen, tiempo_ms)

    cuerpo = np.full((33, 4), np.nan, np.float32)
    cuerpo_3d = np.full((33, 3), np.nan, np.float32)
    if r_cuerpo.pose_landmarks:
        cuerpo[:] = [(p.x, p.y, p.z, p.visibility) for p in r_cuerpo.pose_landmarks[0]]
        cuerpo_3d[:] = [(p.x, p.y, p.z) for p in r_cuerpo.pose_world_landmarks[0]]
    detectadas = _manos_de(r_manos)
    if _acercar and tiempo_ms is not None and _caja_cerca is not None:
        detectadas = sumar_manos(detectadas, manos_de_cerca(rgb, tiempo_ms), rgb.shape[1] / rgb.shape[0])
    if _recortes and tiempo_ms is None and len(detectadas) < 2:
        detectadas += manos_en_recortes(rgb, manos_det, detectadas)
    if _solo_piel:
        detectadas = [(mano, mundo) for mano, mundo in detectadas if fraccion_de_piel(rgb, mano, _cara) >= PIEL_MINIMA]
    manos = np.full((2, 21, 3), np.nan, np.float32)
    manos_3d = np.full((2, 21, 3), np.nan, np.float32)
    for mano, mundo in detectadas:
        lado = lado_de_mano(mano, cuerpo, manos)
        manos[lado], manos_3d[lado] = mano, mundo
    return cuerpo, manos, cuerpo_3d, manos_3d


def manos_de_cerca(rgb, tiempo_ms):
    """Las manos que ve el segundo detector en la zona `_caja_cerca` ampliada ACERCAMIENTO veces, con las
    coordenadas de imagen devueltas al cuadro entero. Se llama en todos los cuadros para que su seguimiento
    (modo video) no se corte."""
    alto, ancho = rgb.shape[:2]
    x0, y0, x1, y1 = _caja_cerca
    zona = rgb[int(round(y0 * alto)):int(round(y1 * alto)), int(round(x0 * ancho)):int(round(x1 * ancho))]
    zona = cv2.resize(zona, None, fx=ACERCAMIENTO, fy=ACERCAMIENTO, interpolation=cv2.INTER_CUBIC)
    r = _detector_cerca.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(zona)),
                                         tiempo_ms)
    escala = np.array([x1 - x0, y1 - y0, x1 - x0], np.float32)
    return [(mano * escala + np.array([x0, y0, 0], np.float32), mundo) for mano, mundo in _manos_de(r)]


def sumar_manos(detectadas, de_cerca, aspecto):
    """`detectadas` más las manos de cerca que no son una de ellas, hasta tener dos."""
    a = np.array([aspecto, 1.0])
    juntas = list(detectadas)
    for mano, mundo in de_cerca:
        if len(juntas) >= 2:
            break
        palma = lambda m: np.linalg.norm((m[9, :2] - m[0, :2]) * a)
        if all(np.linalg.norm((mano[:, :2] - otra[:, :2]) * a, axis=1).mean() / ((palma(mano) + palma(otra)) / 2)
               >= MISMA_MANO for otra, _ in juntas):
            juntas.append((mano, mundo))
    return juntas


def caja_de_acercamiento(video, t_inicio, t_fin, muestras=5):
    """(x0, y0, x1, y1) en fracciones: la zona donde se mueven las manos, según la pose (mediana de
    `muestras` cuadros del tramo): ver ACERCAR_LADO y ACERCAR_ARRIBA. None si la pose no se ve."""
    global _pose_imagen
    if _pose_imagen is None:
        _pose_imagen = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(MODELO_CUERPO)), running_mode=vision.RunningMode.IMAGE))
    cap = cv2.VideoCapture(str(video))
    puntos, aspecto = [], 1.0
    for t in np.linspace(t_inicio, t_fin, muestras):
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        ok, bgr = cap.read()
        if not ok:
            continue
        aspecto = bgr.shape[1] / bgr.shape[0]
        r = _pose_imagen.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))))
        if r.pose_landmarks:
            lm = r.pose_landmarks[0]
            puntos.append([(lm[j].x, lm[j].y) for j in (0, 11, 12)])
    cap.release()
    if not puntos:
        return None
    nariz, hombro_i, hombro_d = np.median(np.array(puntos), axis=0)
    ancho = abs(hombro_i[0] - hombro_d[0])
    centro = (hombro_i[0] + hombro_d[0]) / 2
    return (max(0.0, centro - ACERCAR_LADO * ancho), max(0.0, nariz[1] - ACERCAR_ARRIBA * ancho * aspecto),
            min(1.0, centro + ACERCAR_LADO * ancho), 1.0)


def fraccion_de_piel(rgb, mano, cara=None):
    """Fracción de puntos sobre los huesos de la mano (5 por hueso) con color de piel en YCrCb: dentro del
    rango fijo o, si se da `cara` (Y, Cr, Cb), cerca del color de la cara."""
    alto, ancho = rgb.shape[:2]
    ycc = cv2.cvtColor(np.ascontiguousarray(rgb), cv2.COLOR_RGB2YCrCb)
    t = np.linspace(0, 1, 5)[:, None]
    puntos = np.concatenate([mano[u, :2] * (1 - t) + mano[v, :2] * t for u, v in HUESOS_MANO])
    x = np.clip((puntos[:, 0] * ancho).astype(int), 0, ancho - 1)
    y = np.clip((puntos[:, 1] * alto).astype(int), 0, alto - 1)
    Y, cr, cb = ycc[y, x].T.astype(int)
    piel = (cr >= PIEL_CR[0]) & (cr <= PIEL_CR[1]) & (cb >= PIEL_CB[0]) & (cb <= PIEL_CB[1])
    if cara is not None:
        piel |= (np.abs(cr - cara[1]) <= PIEL_CERCA_DE_LA_CARA) & (np.abs(cb - cara[2]) <= PIEL_CERCA_DE_LA_CARA)
    return float((piel & (Y > PIEL_Y_MINIMA)).mean())


_pose_imagen = None


def color_de_la_cara(video, t_inicio, t_fin, muestras=8):
    """Mediana (Y, Cr, Cb) de las dos mejillas (entre el ojo y la comisura de cada lado, lejos de la nariz,
    que la mano suele tapar) en `muestras` cuadros del tramo; None si la pose no ve la cara."""
    global _pose_imagen
    if _pose_imagen is None:
        _pose_imagen = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(MODELO_CUERPO)), running_mode=vision.RunningMode.IMAGE))
    cap = cv2.VideoCapture(str(video))
    colores = []
    for t in np.linspace(t_inicio, t_fin, muestras):
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        ok, bgr = cap.read()
        if not ok:
            continue
        r = _pose_imagen.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))))
        if not r.pose_landmarks:
            continue
        lm, (alto, ancho) = r.pose_landmarks[0], bgr.shape[:2]
        for ojo, boca in ((2, 9), (5, 10)):
            x, y = int((lm[ojo].x + lm[boca].x) / 2 * ancho), int((lm[ojo].y + lm[boca].y) / 2 * alto)
            parche = bgr[max(0, y - 3):y + 4, max(0, x - 3):x + 4]
            if parche.size:
                colores.append(np.median(cv2.cvtColor(parche, cv2.COLOR_BGR2YCrCb).reshape(-1, 3), axis=0))
    cap.release()
    return np.median(colores, axis=0) if colores else None


def _muneca_visible(cuerpo, brazo):
    w = cuerpo[(MUNECA_IZQ, MUNECA_DER)[brazo]]
    return bool(np.isfinite(w[:2]).all() and 0 <= w[0] <= 1 and 0 <= w[1] <= 1 and w[3] >= MUNECA_VISIBLE)


def acomodar_manos(cuerpo, manos, manos_3d, aspecto, dominante=DOMINANTE_CANAL, lejos=LEJOS_DE_LAS_MUNECAS,
                   manos_juntas=False):
    """Copias de `manos` y `manos_3d` (F, 2, 21, 3) con las reglas de arriba, cuadro por cuadro. Con
    `manos_juntas` (marcado a mano en el manifiesto, p. ej. PIES: una mano sobre la otra) no se aplica la
    regla de las encimadas: ahí dos manos reales tienen los centros a menos de media palma. En las 268
    señas del canal la distancia punto a punto de los pares que esa regla quita va de 0.22 a 1.96 palmas,
    sin un corte limpio entre «la misma mano dos veces» y «dos manos encimadas», así que no se cambió la
    regla para todas."""
    manos, manos_3d = manos.copy(), manos_3d.copy()
    a = np.array([aspecto, 1.0])
    hombros = np.linalg.norm((cuerpo[:, 11, :2] - cuerpo[:, 12, :2]) * a, axis=1)
    ancho = float(np.nanmedian(hombros)) if np.isfinite(hombros).any() else 0.25
    nd = 1 - dominante
    ultima = None  # dónde iba la mano dominante
    ultima_mano = None  # y la mano entera, para reconocer un pedazo (ver PEDAZO)
    quitar = lambda f, s: (manos[f, s].fill(np.nan), manos_3d[f, s].fill(np.nan))
    for f in range(len(manos)):
        visibles = [b for b in (0, 1) if _muneca_visible(cuerpo[f], b)]
        vistas = lambda: [s for s in (0, 1) if np.isfinite(manos[f, s, 0, 0])]
        if len(visibles) == 2:
            for s in vistas():
                d = min(np.linalg.norm((manos[f, s, 0, :2] - cuerpo[f, (MUNECA_IZQ, MUNECA_DER)[b], :2]) * a) for b in (0, 1))
                if d / ancho > lejos:
                    quitar(f, s)
        if len(vistas()) == 2 and not manos_juntas:
            palma = np.mean([np.linalg.norm((manos[f, s, 9, :2] - manos[f, s, 0, :2]) * a) for s in (0, 1)])
            centros = [manos[f, s, :, :2].mean(axis=0) * a for s in (0, 1)]
            if np.linalg.norm(centros[0] - centros[1]) < ENCIMADAS * palma:
                quitar(f, nd)
        if nd not in visibles and vistas():
            if len(vistas()) == 2:
                referencia = ultima if ultima is not None else cuerpo[f, (MUNECA_IZQ, MUNECA_DER)[dominante], :2] * a
                lejana = max((0, 1), key=lambda s: np.linalg.norm(manos[f, s, 0, :2] * a - referencia)
                             if np.isfinite(referencia).all() else s == nd)
                chica = min((0, 1), key=lambda s: _area(manos[f, s], a))
                if (ultima_mano is not None and _area(manos[f, 1 - chica], a) >= PEDAZO * _area(manos[f, chica], a)
                        and _dentro_de_la_otra(manos[f, 0], manos[f, 1], a, ancho) >= DENTRO
                        and abs(np.log(_area(manos[f, 1 - chica], a) / max(_area(ultima_mano, a), 1e-9)))
                        < abs(np.log(max(_area(manos[f, chica], a), 1e-9) / max(_area(ultima_mano, a), 1e-9)))):
                    lejana = chica  # un pedazo de la mano: se queda la entera, del tamaño de la mano de antes
                quitar(f, lejana)
            s = vistas()[0]
            if s != dominante:
                manos[f, dominante], manos_3d[f, dominante] = manos[f, s].copy(), manos_3d[f, s].copy()
                quitar(f, s)
        if np.isfinite(manos[f, dominante, 0, 0]):
            ultima, ultima_mano = manos[f, dominante, 0, :2] * a, manos[f, dominante].copy()
    return manos, manos_3d


def _ancho_de_hombros(cuerpo, a):
    h = np.linalg.norm((cuerpo[:, 11, :2] - cuerpo[:, 12, :2]) * a, axis=1)
    return float(np.nanmedian(h)) if np.isfinite(h).any() else 0.25


def _distancia_manos(x, y, a, h):
    """Distancia media entre los 21 puntos de dos manos, en anchos de hombro: cuenta la posición y la forma."""
    return float(np.linalg.norm((x[:, :2] - y[:, :2]) * a, axis=1).mean() / h)


def _dentro_de_la_otra(x, y, a, h):
    """La fracción mayor de puntos de una mano que caen dentro de la silueta (casco convexo) de la otra."""
    def fraccion(p, q):
        casco = cv2.convexHull((q[:, :2] * a).astype(np.float32))
        return float(np.mean([cv2.pointPolygonTest(casco, (float(u), float(v)), True) >= -MARGEN_DENTRO * h
                              for u, v in p[:, :2] * a]))
    return max(fraccion(x, y), fraccion(y, x))


def _area(mano, a):
    """Área de la silueta (casco convexo) de una mano, con el aspecto."""
    return float(cv2.contourArea(cv2.convexHull((mano[:, :2] * a).astype(np.float32))))


def _brazo_segun_pose(c, mano, a, h, debil=False):
    """0 o 1 si la pose dice claro de qué brazo es la mano (CERCA_POSE, LEJOS_POSE); None si no, o si las
    muñecas de la pose están cruzadas o juntas. Con `debil` cuentan también las muñecas que la pose no ve
    (visibilidad baja o fuera del cuadro) y basta CERCA_DEBIL."""
    if debil:
        ve = lambda b: bool(np.isfinite(c[(MUNECA_IZQ, MUNECA_DER)[b], :2]).all())
    else:
        ve = lambda b: _muneca_visible(c, b)
    if ve(0) and ve(1) and (
            c[MUNECA_IZQ, 0] < c[MUNECA_DER, 0] or
            np.linalg.norm((c[MUNECA_IZQ, :2] - c[MUNECA_DER, :2]) * a) / h < CERCA_POSE):
        return None
    w = mano[0, :2] * a
    d = [np.linalg.norm(w - c[(MUNECA_IZQ, MUNECA_DER)[b], :2] * a) / h if ve(b) else None for b in (0, 1)]
    cerca = CERCA_DEBIL if debil else CERCA_POSE
    for b in (0, 1):
        if d[b] is not None and d[b] <= cerca and (d[1 - b] is None or d[1 - b] >= LEJOS_POSE * d[b]):
            return b
    return None


def _brazo_del_par(c, par, votos, a):
    """Si las dos manos de un cuadro son una sola, el brazo donde está según la pose: las dos detecciones
    dicen claro el mismo brazo (basta con que la pose vea esa muñeca: LEER, la otra muñeca abajo del cuadro), o
    alguna lo dice claro, la pose ve las dos muñecas y las dos detecciones quedan más cerca de esa muñeca que de
    la otra. None si no."""
    if votos[0] is not None and votos[0] == votos[1]:
        return votos[0]
    if not (_muneca_visible(c, 0) and _muneca_visible(c, 1)):
        return None
    for b in sorted({votos[0], votos[1]} - {None}):
        propia, otra = c[(MUNECA_IZQ, MUNECA_DER)[b], :2], c[(MUNECA_IZQ, MUNECA_DER)[1 - b], :2]
        if all(np.linalg.norm((par[s, 0, :2] - propia) * a) < np.linalg.norm((par[s, 0, :2] - otra) * a) for s in (0, 1)):
            return b
    return None


def _del_otro_lado(c, mano, s, a, h):
    """La muñeca de la mano pasa la línea media de los hombros, hacia el lado del otro brazo, más de LADO_MARGEN
    (sin espejo, el brazo izquierdo, ranura 0, sale a la derecha de la imagen)."""
    medio = (c[11, 0] + c[12, 0]) / 2
    if not np.isfinite(medio):
        return False
    hacia_el_izquierdo = (mano[0, 0] - medio) * a[0] / h
    return hacia_el_izquierdo < -LADO_MARGEN if s == 0 else hacia_el_izquierdo > LADO_MARGEN


def pistas_de_manos(manos, aspecto, h, votos):
    """(F, 2) con el número de pista (la misma mano física) de cada detección; -1 donde no hay. Sin mirar la
    ranura: cada detección sigue a la pista vista hace HUECO cuadros o menos que le queda más cerca, si está a
    menos de SALTO (pasar a la otra ranura cuesta CAMBIO_PENAL más); en cada cuadro se elige la asignación de
    menor costo (empezar una pista nueva cuesta 1). Dos manos que la pose dice claro que son de brazos distintos
    no son la misma pista."""
    a = np.array([aspecto, 1.0])
    pista = np.full((len(manos), 2), -1)
    ultima = {}  # pista -> (cuadro, ranura) de su última detección
    for f in range(len(manos)):
        dets = [s for s in (0, 1) if np.isfinite(manos[f, s, 0, 0])]
        activas = sorted(p for p, (g, _) in ultima.items() if f - g <= HUECO)
        costo = {}
        for s in dets:
            for p in activas:
                g, r = ultima[p]
                if None not in (votos[f, s], votos[g, r]) and votos[f, s] != votos[g, r]:
                    continue
                c = _distancia_manos(manos[f, s], manos[g, r], a, h) / SALTO + (CAMBIO_PENAL if r != s else 0)
                if c <= 1:
                    costo[s, p] = c
        mejor = None
        for elegidas in product([None] + activas, repeat=len(dets)):
            usadas = [p for p in elegidas if p is not None]
            if len(set(usadas)) < len(usadas) or any(p is not None and (s, p) not in costo for s, p in zip(dets, elegidas)):
                continue
            total = sum(1.0 if p is None else costo[s, p] for s, p in zip(dets, elegidas))
            if mejor is None or total < mejor[0] - 1e-9:
                mejor = (total, elegidas)
        for s, p in zip(dets, mejor[1]):
            if p is None:
                p = max(ultima, default=-1) + 1
            pista[f, s] = p
            ultima[p] = (f, s)
    return pista


def limpiar_confusiones(cuerpo, manos, manos_3d, aspecto, manos_juntas=False, dominante=DOMINANTE_CANAL,
                        eventos=None):
    """Copias de `manos` y `manos_3d` (F, 2, 21, 3) donde cada ranura sigue a la misma mano física. Primero se
    sigue a cada mano por continuidad de posición y forma (pistas_de_manos); luego, en orden:

    1. Copias: si las dos ranuras tienen la misma mano (DENTRO de sus puntos en la silueta de la otra), la mano
       se queda en la ranura del brazo donde la pose dice que está (_brazo_del_par) o, si la pose no lo dice, en
       la de la pista larga frente a una de pocos cuadros (CORTA). De las dos detecciones se queda la de silueta
       más grande, con su manos_3d.
    2. Apariciones aisladas: una pista de pocos cuadros que no sigue a nada (la detección más cercana en el tiempo
       de cada ranura, antes y después, está lejos), que está del otro lado del cuerpo y que la pose no pone en su
       ranura. Si la otra ranura está libre y la muñeca de ese brazo, aunque la pose no la vea bien, está junto a
       la mano (CERCA_DEBIL), pasa a esa ranura: era la mano no dominante que acomodar_manos movió. Si no, se
       quita cuando aparece junto a otra mano o en medio de la trayectoria de su ranura, y la otra mano del cuadro
       (si hay) está bien de su lado; si no, no se sabe cuál es cuál y se deja.
    3. Cambios de lado: en una pista (la misma mano) que pasa por las dos ranuras, un tramo vuelve a la ranura de
       sus vecinos si
       - está en medio («venía en una ranura, aparece en la otra y regresa»): tiene pocos cuadros y sus vecinos
         al menos los mismos, o hasta PUENTE cuadros si la pose dice el otro brazo en el tramo o en sus vecinos;
       - está en la orilla (el principio o el final de la pista): tiene hasta PUENTE cuadros, no más que su vecino
         (salvo que la pose diga el otro brazo en el tramo, o en el vecino si la ranura del tramo la puso
         acomodar_manos: BAILAR, y entonces hasta 2·PUENTE), la pose no pone a la mano en la ranura del tramo en ningún cuadro de la pista,
         y además el tramo tiene pocos cuadros y es más corto que su vecino, o la pose dice el otro brazo en el
         tramo, o el tramo está en la ranura dominante sin que la pose vea la muñeca no dominante en ninguno de
         sus cuadros (ahí la ranura la puso acomodar_manos: TECHO, MESA, ABRAZAR, LEER).
       Una pista corta que está toda en una ranura cambia si la pose dice el otro brazo y nunca el suyo. Si la
       pose dice claro que en un tramo la mano está en su ranura, no se toca. Primero se deciden los tramos en
       medio, luego los de la orilla, y los que tienen la pose a favor antes que los que no.
       Si la ranura destino está ocupada: se intercambian si la otra mano también vuelve, si la pose la pone en
       la ranura que se desocupa o si está de ese lado del cuerpo; se quita la otra si es un pedazo de pocos
       cuadros que la pose no pone ahí, o si está lejos y la pose pone ahí a la que se mueve y no a ella; si las
       dos están juntas (a menos de SALTO) son la misma mano y se queda la más completa; si no, se quita la que
       no cabe (mejor un hueco, que el avatar rellena, que la mano en el brazo equivocado).

    Con `manos_juntas` (PIES: una mano encima de la otra) no se toca nada: las dos manos están en el mismo lugar,
    la continuidad no distingue una de otra y la pose junta las muñecas.
    Lo que no es confusión se queda: dos manos que se cruzan de verdad siguen cada una en su pista (BRAZO,
    ABRAZAR), y una segunda mano real (SEMANA con acercamiento) no se toca: dura más de CORTA cuadros o está de
    su lado del cuerpo. No se quitan manos falsas del lado correcto del cuerpo ni dibujos del video que duran
    toda la seña (HACER, BIEN); a esas a veces solo les cambia el color. Es determinista y se puede aplicar a los
    arreglos ya guardados (limpiar_archivo).
    Quitar una copia cambia las pistas y deja ver otro cambio de lado (BAJO, SUPERMERCADO, LEER), así que se repite
    hasta que una pasada ya no cambia nada (como mucho PASADAS). Si se da `eventos` (lista), se le agregan
    (tipo, cuadro, ranura de la que salió la mano) de cada cambio: «copia» y «aislada» (quitadas), «cambio» (pasó
    a la otra ranura), «estorbo» (otra detección quitada para hacerle lugar) y «sin_lugar» (quitada porque su
    ranura era de otra mano)."""
    ev = eventos if eventos is not None else []
    if manos_juntas:
        return manos.copy(), manos_3d.copy()
    for _ in range(PASADAS):
        antes = len(ev)
        manos, manos_3d = _limpiar_una_vez(cuerpo, manos, manos_3d, aspecto, dominante, ev)
        if len(ev) == antes:
            break
    return manos, manos_3d


def _limpiar_una_vez(cuerpo, manos, manos_3d, aspecto, dominante, ev):
    manos, manos_3d = manos.copy(), manos_3d.copy()
    a = np.array([aspecto, 1.0])
    h = _ancho_de_hombros(cuerpo, a)
    F = len(manos)
    nd = 1 - dominante
    votos = np.full((F, 2), None, dtype=object)
    for f in range(F):
        for s in (0, 1):
            if np.isfinite(manos[f, s, 0, 0]):
                votos[f, s] = _brazo_segun_pose(cuerpo[f], manos[f, s], a, h)
    pista = pistas_de_manos(manos, aspecto, h, votos)
    largo = {int(p): int((pista == p).sum()) for p in np.unique(pista[pista >= 0])}
    cuadros_de = lambda p: [(int(f), int(s)) for f, s in zip(*np.nonzero(pista == p))]

    def quitar(f, s, tipo):
        manos[f, s], manos_3d[f, s] = np.nan, np.nan
        pista[f, s] = -1
        ev.append((tipo, int(f), int(s)))

    def mover(f, s, o):
        manos[f, o], manos_3d[f, o] = manos[f, s].copy(), manos_3d[f, s].copy()
        manos[f, s], manos_3d[f, s] = np.nan, np.nan
        pista[f, o], pista[f, s] = pista[f, s], -1
        votos[f, o], votos[f, s] = votos[f, s], None
        ev.append(("cambio", int(f), int(s)))

    def intercambiar(f):
        manos[f], manos_3d[f] = manos[f, ::-1].copy(), manos_3d[f, ::-1].copy()
        pista[f], votos[f] = pista[f, ::-1].copy(), votos[f, ::-1].copy()
        ev.extend([("cambio", int(f), 0), ("cambio", int(f), 1)])

    for f in range(F):  # 1. copias
        if (pista[f] < 0).any() or _dentro_de_la_otra(manos[f, 0], manos[f, 1], a, h) < DENTRO:
            continue
        b = _brazo_del_par(cuerpo[f], manos[f], votos[f], a)
        l0, l1 = largo[pista[f, 0]], largo[pista[f, 1]]
        if b is None and min(l0, l1) <= CORTA and l0 != l1:
            b = 0 if l0 > l1 else 1
        if b is None:
            continue
        if _area(manos[f, 1 - b], a) > _area(manos[f, b], a):  # se queda la detección más completa
            manos[f, b], manos_3d[f, b] = manos[f, 1 - b].copy(), manos_3d[f, 1 - b].copy()
        quitar(f, 1 - b, "copia")

    for p in sorted(largo):  # 2. apariciones aisladas
        c = cuadros_de(p)
        if not c or len(c) > CORTA or any(votos[f, s] == s for f, s in c):
            continue
        sigue = False
        for (f, s), paso in ((c[0], -1), (c[-1], 1)):
            for r in (0, 1):
                g = next((f + paso * k for k in range(1, VENTANA + 1)
                          if 0 <= f + paso * k < F and pista[f + paso * k, r] not in (-1, p)), None)
                if g is not None and _distancia_manos(manos[f, s], manos[g, r], a, h) <= SALTO + PASO * (abs(g - f) - 1):
                    sigue = True
        if sigue:
            continue
        s0 = c[0][1]
        if not all(_del_otro_lado(cuerpo[f], manos[f, s], s, a, h) for f, s in c):
            continue
        junto = any(pista[f, 1 - s] >= 0 for f, s in c)
        debiles = [_brazo_segun_pose(cuerpo[f], manos[f, s], a, h, debil=True) for f, s in c]
        if not junto and 1 - s0 in debiles and s0 not in debiles:  # la otra ranura está libre y es su brazo
            for f, s in c:
                mover(f, s, 1 - s)
            continue
        en_medio = (any(pista[g, s0] >= 0 for g in range(max(0, c[0][0] - VENTANA), c[0][0])) and
                    any(pista[g, s0] >= 0 for g in range(c[-1][0] + 1, min(F, c[-1][0] + 1 + VENTANA))))
        if not (junto or en_medio):
            continue
        if not all(_del_otro_lado(cuerpo[f], manos[f, 1 - s], s, a, h) for f, s in c if pista[f, 1 - s] >= 0):
            continue
        for f, s in c:
            quitar(f, s, "aislada")

    destino = {}  # 3. cambios de lado
    for p in sorted(largo):
        c = cuadros_de(p)
        if not c:
            continue
        lado = dict(c)
        voto = {f: votos[f, s] for f, s in c}
        while True:
            tramos = []  # [(ranura, [cuadros])] seguidos en la misma ranura
            for f, _ in c:
                if tramos and tramos[-1][0] == lado[f]:
                    tramos[-1][1].append(f)
                else:
                    tramos.append((lado[f], [f]))
            if len(tramos) == 1:  # toda la pista en una ranura: solo se mueve si es corta y la pose dice el otro brazo
                s, tramo = tramos[0]
                if len(tramo) <= CORTA and 1 - s in voto.values() and s not in voto.values():
                    for f in tramo:
                        lado[f] = 1 - s
                break
            candidatos = []
            for k, (s, tramo) in enumerate(tramos):
                vecinos = [tramos[j][1] for j in (k - 1, k + 1) if 0 <= j < len(tramos)]
                if any(voto[f] == s for f in tramo):
                    continue
                n = len(tramo)
                pose = any(voto[f] == 1 - s for f in tramo)
                if len(vecinos) == 2:
                    corto = n <= CORTA and n <= min(map(len, vecinos)) and n < max(map(len, vecinos))
                    apoyo = pose or any(voto[f] == 1 - s for f in vecinos[0] + vecinos[1])
                    if not (corto or (n <= PUENTE and apoyo)):
                        continue
                else:
                    # En la orilla solo hay un vecino: además, la pose no puede poner a la mano en la ranura del
                    # tramo en ningún otro cuadro de la pista. Un tramo más largo que su vecino solo cambia si la
                    # pose dice el otro brazo en el tramo, o si su ranura la puso acomodar_manos y la pose dice el
                    # otro brazo en el vecino (BAILAR: la izquierda sale roja 15 o 16 cuadros y azul al final,
                    # cuando la pose ya ve su muñeca); en ese caso, hasta 2·PUENTE cuadros.
                    vecino = vecinos[0]
                    forzada = s == dominante and not any(_muneca_visible(cuerpo[f], nd) for f in tramo)
                    del_vecino = forzada and any(voto[f] == 1 - s for f in vecino)
                    apoyo = pose or del_vecino
                    if (n > (2 * PUENTE if del_vecino else PUENTE) or (n > len(vecino) and not apoyo)
                            or any(voto[f] == s for f, _ in c)):
                        continue
                    corto = n <= CORTA and n < len(vecino)
                    if not (pose or corto or forzada):
                        continue
                # Primero el más seguro: un tramo entre dos vecinos antes que uno en la orilla, con la pose a favor
                # antes que sin ella, y con los vecinos más largos.
                candidatos.append((len(vecinos) == 1, not apoyo, -sum(map(len, vecinos)), tramo[0], tramo))
            if not candidatos:
                break
            for f in min(candidatos)[-1]:
                lado[f] = 1 - lado[f]
        destino.update({(f, s): lado[f] for f, s in c if lado[f] != s})
    for f in range(F):
        mov = {s: o for (g, s), o in destino.items() if g == f}
        if len(mov) == 2:
            intercambiar(f)
        elif len(mov) == 1:
            (s, o), = mov.items()
            if pista[f, o] < 0:
                mover(f, s, o)
            elif votos[f, o] == s or (votos[f, o] != o and _del_otro_lado(cuerpo[f], manos[f, o], o, a, h)):
                intercambiar(f)  # la pose pone a la otra en la ranura que se desocupa, o está de ese lado
            elif largo[int(pista[f, o])] <= CORTA and votos[f, o] != o:  # un pedazo de pocos cuadros estorba
                quitar(f, o, "estorbo")
                mover(f, s, o)
            elif _distancia_manos(manos[f, s], manos[f, o], a, h) < SALTO:
                # Juntas: dos detecciones de la misma mano (REGLA: la mano entera y una raya en la muñeca). Se
                # queda la más completa en la ranura de la pista.
                if _area(manos[f, s], a) > _area(manos[f, o], a):
                    manos[f, o], manos_3d[f, o] = manos[f, s].copy(), manos_3d[f, s].copy()
                quitar(f, s, "copia")
            elif votos[f, s] == o and votos[f, o] != o:  # la pose pone ahí a la que se mueve, no a la otra
                quitar(f, o, "estorbo")
                mover(f, s, o)
            else:  # la ranura es de otra mano: no hay lugar
                quitar(f, s, "sin_lugar")
    return manos, manos_3d


MANIFIESTO_CANAL = Path("resultados/canal_lsm_anotaciones.json")


def limpiar_archivo(entrada, salida, manifiesto=MANIFIESTO_CANAL):
    """Escribe en `salida` el .npz `entrada` (de guardar) con limpiar_confusiones aplicada a las señas de los
    datasets de LIMPIAR_EN: el mismo último paso de procesar, sin volver a correr MediaPipe. `manos_juntas` sale del
    manifiesto. Devuelve {ident: [(tipo, cuadro, ranura)]} de las señas que cambiaron."""
    z = np.load(entrada, allow_pickle=True)
    datos = {k: z[k] for k in z.files}
    juntas = {m.ident: m.manos_juntas for m in muestras_canal(manifiesto)}
    manos, manos_3d = datos["manos"].copy(), datos["manos_3d"].copy()
    cambios = {}
    for i in range(len(datos["ident"])):
        if datos["dataset"][i] not in LIMPIAR_EN:
            continue
        a, b = datos["inicio"][i], datos["inicio"][i + 1]
        ev = []
        manos[a:b], manos_3d[a:b] = limpiar_confusiones(datos["cuerpo"][a:b], manos[a:b], manos_3d[a:b],
                                                        float(datos["aspecto"][i]),
                                                        juntas.get(str(datos["ident"][i]), False), eventos=ev)
        if ev:
            cambios[str(datos["ident"][i])] = ev
    datos["manos"], datos["manos_3d"] = manos, manos_3d
    np.savez_compressed(salida, **datos)
    return cambios


def _manos_de(resultado):
    """[(puntos de imagen, puntos «world»)] de un resultado de HandLandmarker."""
    def arreglo(puntos):
        return np.array([(p.x, p.y, p.z) for p in puntos], np.float32)
    pares = zip(resultado.hand_landmarks, resultado.hand_world_landmarks)
    return [(arreglo(lm), arreglo(mundo)) for lm, mundo in pares]


def manos_en_recortes(rgb, detector, ya):
    """Manos nuevas (hasta completar dos) halladas en recortes cuadrados de 2/3 del
    alto: tres a lo ancho por dos a lo alto. Las coordenadas se pasan a las de la
    imagen completa; una mano cuya muñeca queda a menos de SEPARACION_MINIMA de
    otra ya hallada es la misma y se ignora."""
    alto, ancho = rgb.shape[:2]
    lado = 2 * alto // 3
    nuevas = []
    for x0 in (0, (ancho - lado) // 2, ancho - lado):
        for y0 in (0, alto - lado):
            recorte = np.ascontiguousarray(rgb[y0:y0 + lado, x0:x0 + lado])
            for mano, mundo in _manos_de(detector.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=recorte))):
                mano[:, 0] = (mano[:, 0] * lado + x0) / ancho
                mano[:, 1] = (mano[:, 1] * lado + y0) / alto
                mano[:, 2] *= lado / ancho  # z viene en la escala del ancho del recorte
                vistas = [m for m, _ in ya + nuevas]
                if len(vistas) < 2 and all(np.linalg.norm(mano[0, :2] - v[0, :2]) > SEPARACION_MINIMA for v in vistas):
                    nuevas.append((mano, mundo))
    return nuevas


def lado_de_mano(mano, cuerpo, ya):
    """0 o 1 según la muñeca del cuerpo más cercana; si no hay cuerpo, por
    posición en la imagen (sin espejo, el brazo izquierdo sale a la derecha)."""
    libres = [i for i in (0, 1) if np.isnan(ya[i, 0, 0])] or [0, 1]
    if not np.isnan(cuerpo[MUNECA_IZQ, 0]):
        d = [np.linalg.norm(mano[0, :2] - cuerpo[(MUNECA_IZQ, MUNECA_DER)[i], :2]) for i in (0, 1)]
        orden = np.argsort(d)
    else:
        orden = [0, 1] if mano[0, 0] > 0.5 else [1, 0]
    return next(int(i) for i in orden if i in libres)


def procesar(muestra):
    cuadros, aspecto = [], 1.0
    if muestra.dataset == "uaemex":
        if _fotos_como_video:
            _iniciar("video", _confianza_manos, True, _recortes)
        for i, foto in enumerate(muestra.archivos):
            bgr = cv2.imread(str(foto))
            if bgr is None:
                continue
            aspecto = bgr.shape[1] / bgr.shape[0]
            tiempo = int(1000 * i / FPS_ITESO) if _fotos_como_video else None
            cuadros.append(puntos_de_cuadro(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), tiempo))
    else:
        global _cara, _caja_cerca
        acercar = (muestra.dataset in ACERCAR_EN or muestra.acercamiento) and bool(muestra.tramo)
        _iniciar("video", _confianza_manos, solo_piel=muestra.dataset in SOLO_PIEL_EN,  # detectores nuevos por video
                 acercar=acercar)
        _cara = color_de_la_cara(muestra.archivos[0], *muestra.tramo) if muestra.dataset in SOLO_PIEL_EN and muestra.tramo else None
        _caja_cerca = caja_de_acercamiento(muestra.archivos[0], *muestra.tramo) if acercar else None
        if _caja_cerca is not None and muestra.recorte:  # la caja es del cuadro entero; las manos, del recortado
            rx0, ry0, rx1, ry1 = muestra.recorte
            x0, y0, x1, y1 = _caja_cerca
            cx = lambda x: min(1.0, max(0.0, (x - rx0) / (rx1 - rx0)))
            cy = lambda y: min(1.0, max(0.0, (y - ry0) / (ry1 - ry0)))
            _caja_cerca = (cx(x0), cy(y0), cx(x1), cy(y1))
        if _caja_cerca is not None and muestra.espejo:  # la caja se midió en el cuadro sin voltear
            x0, y0, x1, y1 = _caja_cerca
            _caja_cerca = (1 - x1, y0, 1 - x0, y1)
        cap = cv2.VideoCapture(str(muestra.archivos[0]))
        fps = cap.get(cv2.CAP_PROP_FPS) or 30
        paso = max(1, round(fps / FPS_ITESO))
        i = 0
        while True:
            ok, bgr = cap.read()
            if not ok:
                break
            t = i / fps
            if muestra.tramo and t > muestra.tramo[1] + 1e-6:
                break  # el resto del video ya no es de esta seña (en el canal, cada video trae muchas)
            fuera = muestra.tramo and not (muestra.tramo[0] - 1e-6 <= t <= muestra.tramo[1] + 1e-6)
            if i % paso == 0 and not fuera:
                bgr = reducir(recortar(tapar(bgr, muestra.tapar), muestra.recorte))  # tapar: cajas del video original
                if muestra.espejo:  # los puntos salen del cuadro volteado: x = 1 - x para dibujarlos sobre el video
                    bgr = cv2.flip(bgr, 1)
                aspecto = bgr.shape[1] / bgr.shape[0]
                cuadros.append(puntos_de_cuadro(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), int(1000 * i / fps)))
            i += 1
        cap.release()
    if not cuadros:
        return muestra, None
    campos = [np.stack(c) for c in zip(*cuadros)]
    if muestra.dataset in SOLO_PIEL_EN:
        campos[1], campos[3] = acomodar_manos(campos[0], campos[1], campos[3], aspecto,
                                              manos_juntas=muestra.manos_juntas)
    if muestra.dataset in LIMPIAR_EN:  # el último paso: limpiar_archivo lo repite sobre un .npz ya guardado
        campos[1], campos[3] = limpiar_confusiones(campos[0], campos[1], campos[3], aspecto,
                                                   manos_juntas=muestra.manos_juntas)
    return muestra, (campos, aspecto)


def reducir(bgr, lado_mayor=960):
    """Los videos de teléfono vienen en 1080p o 4K; MediaPipe trabaja a 256 px de todos modos."""
    escala = lado_mayor / max(bgr.shape[:2])
    return cv2.resize(bgr, None, fx=escala, fy=escala, interpolation=cv2.INTER_AREA) if escala < 1 else bgr


CAMPOS_POR_CUADRO = ("cuerpo", "manos", "cuerpo_3d", "manos_3d")


def guardar(salida, resultados):
    """Secuencias de largo variable concatenadas; `inicio[i]:inicio[i+1]` es la i-ésima."""
    validos = [(m, r) for m, r in resultados if r is not None]
    largos = np.array([len(r[0][0]) for _, r in validos])
    por_cuadro = {campo: np.concatenate([r[0][j] for _, r in validos])
                  for j, campo in enumerate(CAMPOS_POR_CUADRO)}
    np.savez_compressed(
        salida,
        **por_cuadro,
        inicio=np.concatenate([[0], np.cumsum(largos)]),
        aspecto=np.array([r[1] for _, r in validos], np.float32),
        dataset=np.array([m.dataset for m, _ in validos]),
        clase=np.array([m.clase for m, _ in validos]),
        persona=np.array([m.persona for m, _ in validos]),
        ident=np.array([m.ident for m, _ in validos]),
    )
    return len(validos), len(resultados) - len(validos)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("dataset", choices=("uaemex", "iteso", "conadis", "cicese", "canal", "limpiar"),
                    help="«limpiar»: aplica limpiar_confusiones a un .npz ya extraído (raiz) y lo escribe en salida")
    ap.add_argument("raiz", type=Path)
    ap.add_argument("salida", type=Path)
    ap.add_argument("--procesos", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--confianza-manos", type=float, default=CONFIANZA_MANOS,
                    help="umbral de detección y presencia de manos de MediaPipe")
    ap.add_argument("--video", action="store_true", help="UAEMex: leer las fotos de cada seña como un video")
    ap.add_argument("--recortes", action="store_true", help="UAEMex: buscar las manos que falten en recortes")
    ap.add_argument("--acercamiento", action="store_true",
                    help="canal: buscar también las manos en la zona de la persona ampliada (apagado por omisión)")
    ap.add_argument("--sin-limpieza", action="store_true",
                    help="canal: no aplicar limpiar_confusiones (encendida por omisión)")
    ap.add_argument("--manifiesto", type=Path, default=MANIFIESTO_CANAL,
                    help="limpiar: el manifiesto del que salen las señas con manos juntas (p. ej. el del canal C)")
    args = ap.parse_args(argv)
    if args.dataset == "limpiar":
        cambios = limpiar_archivo(args.raiz, args.salida, args.manifiesto)
        print(f"escrito {args.salida}: {len(cambios)} señas con cambios, "
              f"{sum(len(e) for e in cambios.values())} manos quitadas o cambiadas de lado", flush=True)
        return

    muestras = {"uaemex": muestras_uaemex, "iteso": muestras_iteso, "conadis": muestras_conadis,
                "cicese": muestras_cicese, "canal": muestras_canal}[args.dataset](args.raiz)
    print(f"{args.dataset}: {len(muestras)} muestras", flush=True)
    resultados = []
    opciones = ("imagen", args.confianza_manos, args.video, args.recortes)
    # Los procesos hijos no heredan lo que se cambie aquí en ACERCAR_EN o LIMPIAR_EN: se les pasa al iniciar.
    acercar_en = ACERCAR_EN | {"canal"} if args.acercamiento else ACERCAR_EN
    limpiar_en = set() if args.sin_limpieza else LIMPIAR_EN
    with ProcessPoolExecutor(args.procesos, initializer=_iniciar_proceso,
                             initargs=(opciones, frozenset(acercar_en), frozenset(limpiar_en))) as ejecutor:
        for i, r in enumerate(ejecutor.map(procesar, muestras, chunksize=4), 1):
            resultados.append(r)
            if i % 200 == 0:
                print(f"  {i} de {len(muestras)}", flush=True)
    ok, vacias = guardar(args.salida, resultados)
    print(f"escrito {args.salida}: {ok} secuencias, {vacias} sin cuadros", flush=True)


if __name__ == "__main__":
    main()
