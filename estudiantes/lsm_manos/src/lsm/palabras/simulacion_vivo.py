"""Simulación de la página en vivo sin personas: señas de UAEMex por la cámara falsa de Chrome.

Mide la tubería completa de web/index.html (MediaPipe en el navegador, búsqueda
de manos en recortes, segmentador, secuencias.js y el ensamble de gru.js)
contra la predicción de Python para las mismas señas. No es la evaluación con
personas frente a la cámara (docs/EVALUACION_HUMANA.md): aquí la «persona» es
un video armado con las fotos de UAEMex.

Protocolo:
- Se evalúa en uaemex-07, 08 y 09 con un modelo por pliegue que no las vio:
  la receta de la página (modelos.MODELO_PAGINA, la de P9) entrenada con
  UAEMex 01–09 menos esa persona, sin ITESO, exactamente como los pliegues de
  p9_confirmacion. Esas personas ya se usaron una vez para confirmar P9; esta es
  su SEGUNDA vez y no se elige nada con ellas (el json lo dice).
- uaemex-10 y 11 no se evalúan: experimentos.comun.preparar las quita.

Dos maneras de pasar el video por la página (herramientas/simulacion_vivo.mjs):
- «cuadros»: cada foto pasa exactamente una vez, espere lo que espere la página. Mide
  la exactitud de la tubería sin que influya la velocidad de la computadora.
- «camara»: la cámara falsa de Chrome lee un .mjpeg en tiempo real (cada foto
  `repetir` veces a 30 cuadros/s) y la página se salta los cuadros que no alcanza a
  procesar, como con una cámara de verdad. Mide cuadros por segundo y latencia.

Pasos (desde estudiantes/lsm_manos, con PYTHONPATH=src):
    python -m lsm.palabras.simulacion_vivo modelo uaemex-07      # entrena y exporta el pliegue
    python -m lsm.palabras.simulacion_vivo indice uaemex-07      # fotos del video y cortes
    python -m lsm.palabras.simulacion_vivo video uaemex-07 --repetir 2   # solo para «camara»
    node herramientas/simulacion_vivo.mjs uaemex-07 cuadros --recortes anterior
    node herramientas/simulacion_vivo.mjs uaemex-07 cuadros --recortes actual
    node herramientas/simulacion_vivo.mjs uaemex-07 camara --repetir 2 --recortes anterior
    node herramientas/simulacion_vivo.mjs uaemex-07 camara --repetir 2 --recortes actual
    python -m lsm.palabras.simulacion_vivo comparar              # → resultados/simulacion_vivo.json

Todo lo intermedio (modelos, videos, puntos detectados) va a datos/simulacion_vivo/.
"""

import argparse
import json
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import numpy as np

from ..experimentos.comun import entorno
from .conjunto import (centros_por_persona, cortes, dominancia_por_persona, extracciones_de,
                       leer_secuencias, leer_vocabulario, personas_de)
from .exportar import a_cuadros_js, modelo_a_json
from .experimentos.comun import evaluar, preparar
from .extraer import muestras_uaemex
from .modelos import MODELO_PAGINA

UAEMEX = Path("datos/secuencias_uaemex.npz")
RECORTES = Path("datos/secuencias_uaemex_recortes.npz")
CARPETA = Path("datos/simulacion_vivo")
PERSONAS = ("uaemex-07", "uaemex-08", "uaemex-09")
CRUDOS = Path("datos/crudos/uaemex")
MODELO_PUBLICO = Path("modelos/palabras.json")
FPS_MJPEG = 30  # Chrome entrega un .mjpeg de cámara falsa siempre a 30 cuadros por segundo
FOTOS_POR_SEGUNDO = 15  # ritmo nominal de las fotos (UAEMex no lo publica; extraer.py usa 15)
REPOSO = 15  # fotos quietas (la primera y la última) antes y después de cada seña: ~1 s


def carpeta(persona):
    if persona not in PERSONAS:
        raise SystemExit(f"solo se simulan {PERSONAS}: 01–06 sirven para elegir y 10–11 son la prueba final")
    return CARPETA / persona


def entrenar_pliegue(persona):
    """La receta de la página sin `persona`; guarda el modelo para la página y la
    predicción de Python en sus señas (las 3 extracciones de los .npz)."""
    salida = carpeta(persona)
    datos, y, glosas, _ = preparar([UAEMEX], recortes=RECORTES)
    fuera = datos.persona == persona
    inicio = time.time()
    modelo = MODELO_PAGINA().ajustar(datos.X[~fuera], y[~fuera], len(glosas), persona=datos.persona[~fuera])
    salida.mkdir(parents=True, exist_ok=True)
    exportado = modelo_a_json(modelo, glosas) | {"temperatura": 1.0, "umbral": None}
    (salida / "palabras.json").write_text(json.dumps(exportado, ensure_ascii=False))
    np.savez_compressed(salida / "python.npz", P=modelo.probabilidades(datos.X[fuera]), y=y[fuera],
                        ident=datos.ident[fuera], glosas=np.array(glosas))
    print(f"{persona}: entrenado en {time.time() - inicio:.0f} s", flush=True)


def sin_metadatos(jpeg):
    """El JPEG sin sus segmentos APP1–APP15 (EXIF y miniaturas): Chrome separa los cuadros
    del .mjpeg buscando los marcadores de inicio y fin, y una miniatura traería otros.
    No toca la imagen: los datos comprimidos quedan idénticos."""
    if jpeg[:2] != b"\xff\xd8":
        raise ValueError("no es un JPEG")
    partes, i = [jpeg[:2]], 2
    while jpeg[i] == 0xFF and jpeg[i + 1] != 0xDA:  # hasta el inicio de los datos (SOS)
        largo = int.from_bytes(jpeg[i + 2:i + 4], "big")
        if not 0xE1 <= jpeg[i + 1] <= 0xEF:
            partes.append(jpeg[i:i + 2 + largo])
        i += 2 + largo
    partes.append(jpeg[i:])
    return b"".join(partes)


def cuadros_del_video(fotos, reposo=REPOSO):
    """Las fotos de una seña con `reposo` copias de la primera antes y de la última después:
    el segmentador corta de «manos abajo» a «manos abajo» y necesita ver ese reposo."""
    return [fotos[0]] * reposo + list(fotos) + [fotos[-1]] * reposo


def armar_indice(persona, limite=None):
    """indice.json: la lista de fotos del video de la persona (sus señas en el orden de los
    .npz, cada una con su reposo) y en qué foto empieza y termina cada seña sin el reposo."""
    salida = carpeta(persona)
    z = leer_secuencias(UAEMEX)
    idents = [str(i) for i, p in zip(z["ident"], z["persona"]) if f"uaemex-{p}" == persona][:limite]
    archivos = {m.ident: m.archivos for m in muestras_uaemex(CRUDOS)}
    fotos, senas = [], []
    for ident in idents:
        cuadros = cuadros_del_video(archivos[ident])
        senas.append({"ident": ident, "inicio": len(fotos) + REPOSO, "fin": len(fotos) + len(cuadros) - REPOSO})
        fotos += [str(f) for f in cuadros]
    indice = {"fotos_por_segundo": FOTOS_POR_SEGUNDO, "reposo": REPOSO, "senas": senas, "fotos": fotos}
    salida.mkdir(parents=True, exist_ok=True)
    (salida / "indice.json").write_text(json.dumps(indice, ensure_ascii=False))
    print(f"{persona}: {len(senas)} señas, {len(fotos)} fotos")


def preparar_b7(persona, senas):
    """Índice, modelo y video para comparar rendimiento; no entrena ni mide generalización."""
    armar_indice(persona, senas)
    destino = carpeta(persona) / "palabras.json"
    shutil.copyfile(MODELO_PUBLICO, destino)
    armar_video(persona, repetir=2)
    print(f"{persona}: preparado B7 con {MODELO_PUBLICO} y {senas} señas")


def armar_video(persona, repetir):
    """video_x{repetir}.mjpeg para la cámara falsa: cada foto del índice `repetir` veces, así la
    persona seña a FPS_MJPEG / repetir fotos por segundo."""
    indice = json.loads((carpeta(persona) / "indice.json").read_text())
    ruta = carpeta(persona) / f"video_x{repetir}.mjpeg"
    with open(ruta, "wb") as video:
        for foto in indice["fotos"]:
            video.write(sin_metadatos(Path(foto).read_bytes()) * repetir)
    print(f"escrito {ruta} ({ruta.stat().st_size / 1e6:.0f} MB, {len(indice['fotos']) * repetir / FPS_MJPEG:.0f} s)")


# ---------------------------------------------------------------- comparación

def marco_de_la_persona(z, persona):
    """(mano dominante, centro de respaldo) de la persona en una extracción, como en el
    entrenamiento (conjunto._secuencias_de)."""
    personas = personas_de(z)
    respaldo = centros_por_persona(z, personas)
    centro = respaldo.get(persona)
    return dominancia_por_persona(z, personas, respaldo)[persona], None if centro is None else centro.tolist()


def senas_de_python(persona):
    """Las señas de la persona con las 3 extracciones de los .npz, en el formato de
    herramientas/probabilidades_sena.js: lo que ve Python, pasado al modelo de la página."""
    extracciones = extracciones_de(leer_secuencias(UAEMEX), leer_secuencias(RECORTES))
    marcos = [marco_de_la_persona(z, persona) for z in extracciones]
    z = extracciones[0]
    senas = []
    for i, (a, b) in enumerate(cortes(z)):
        if f"uaemex-{z['persona'][i]}" != persona:
            continue
        vistas = [{"cuadros": a_cuadros_js(e["cuerpo"][a:b], e["manos"][a:b]), "dominante": int(d), "respaldo": r}
                  for e, (d, r) in zip(extracciones, marcos)]
        senas.append({"ident": str(z["ident"][i]), "aspecto": float(z["aspecto"][i]), "extracciones": vistas})
    return senas, marcos[0]


def foto_de(tiempo, vivo):
    return round(tiempo * vivo["fotosPorSegundo"])


def puntos_por_foto(vivo):
    por_foto = {}
    for (tiempo, _), puntos in zip(vivo["cuadros"], vivo["puntos"]):
        por_foto.setdefault(foto_de(tiempo, vivo), puntos)
    return por_foto


def sena_js(cuadros, dominante, respaldo):
    return {"aspecto": 4 / 3, "dominante": int(dominante), "respaldo": respaldo, "cuadros": cuadros}


def senas_con_cortes_exactos(vivo, indice, marco):
    """Los puntos que halló el navegador en las fotos de cada seña (sin el reposo agregado),
    con la mano dominante y el centro de la persona de Python: aísla la detección de los
    puntos del segmentador y del marco que la página va estimando en vivo."""
    por_foto = puntos_por_foto(vivo)
    return [sena_js([por_foto[f] for f in range(s["inicio"], s["fin"]) if f in por_foto], *marco)
            for s in indice["senas"]]


def desglose_en_las_cortadas(vivo, indice, marco, modelo, y, P_python):
    """En las señas que la página cortó como palabra: top-1 de la página, con los mismos
    cortes pero el marco de Python (mano dominante y centro de la persona), y con los cortes
    exactos y el marco de Python. Dice cuánto cuesta el marco en vivo y cuánto el corte."""
    por_sena, _ = asignar_eventos(vivo, indice)
    por_foto = puntos_por_foto(vivo)
    elegidas = [i for i, e in enumerate(por_sena) if e and vivo["senas"][e[0]]["tipo"] != "deletreo"]
    eventos = [vivo["senas"][por_sena[i][0]] for i in elegidas]
    cortes_vivos = [sena_js([por_foto[f] for f in sorted({foto_de(t, vivo) for t in e["tiempos"]})], *marco)
                    for e in eventos]
    cortes_exactos = [sena_js([por_foto[f] for f in range(indice["senas"][i]["inicio"], indice["senas"][i]["fin"])
                               if f in por_foto], *marco) for i in elegidas]
    y = y[elegidas]

    def top1(P):
        return float(np.mean(np.argmax(P, axis=1) == y))
    return {"senas": len(elegidas), "pagina": top1(np.array([e["probabilidades"] for e in eventos])),
            "cortes_de_la_pagina_con_marco_de_python": top1(probabilidades_js(modelo, cortes_vivos)),
            "cortes_exactos_con_marco_de_python": top1(probabilidades_js(modelo, cortes_exactos)),
            "python": top1(P_python[elegidas]),
            "fotos_por_sena": {"pagina": float(np.mean([len(c["cuadros"]) for c in cortes_vivos])),
                               "exactas": float(np.mean([len(c["cuadros"]) for c in cortes_exactos]))}}


def probabilidades_js(modelo, senas):
    """Corre herramientas/evaluar_senas.mjs (el modelo de la página en node) sobre las señas."""
    with tempfile.TemporaryDirectory() as tmp:
        entrada, salida = Path(tmp) / "entrada.json", Path(tmp) / "salida.json"
        entrada.write_text(json.dumps({"senas": senas}))
        subprocess.run(["node", "herramientas/evaluar_senas.mjs", str(modelo), str(entrada), str(salida)], check=True)
        return np.array(json.loads(salida.read_text()))


def asignar_eventos(vivo, indice):
    """Para cada seña del video, los eventos de la página cuyo tramo se traslapa con sus fotos
    (cada evento va a la seña con la que más se traslapa). Devuelve (por seña, sin seña)."""
    tramos = [(s["inicio"], s["fin"] - 1) for s in indice["senas"]]
    por_sena, sueltos = [[] for _ in tramos], []
    for k, evento in enumerate(vivo["senas"]):
        a, b = foto_de(evento["tiempos"][0], vivo), foto_de(evento["tiempos"][-1], vivo)
        traslape = [min(b, fin) - max(a, inicio) + 1 for inicio, fin in tramos]
        mejor = int(np.argmax(traslape))
        (por_sena[mejor] if traslape[mejor] > 0 else sueltos).append(k)
    return por_sena, sueltos


def aciertos(P, y, k):
    return np.array([y_i in np.argsort(-p)[:k] for p, y_i in zip(P, y)])


def metricas_tuberia(vivo, indice, y):
    """Top-1 y top-5 de la página contando como error la seña que no cortó o que tomó por
    deletreo (la página escribe letras y no una glosa); con varias detecciones en una seña
    cuenta la primera."""
    por_sena, sueltos = asignar_eventos(vivo, indice)
    top1, top5 = np.zeros(len(y), bool), np.zeros(len(y), bool)
    for i, eventos in enumerate(por_sena):
        if eventos and vivo["senas"][eventos[0]]["tipo"] != "deletreo":
            p = np.array(vivo["senas"][eventos[0]]["probabilidades"])
            top1[i], top5[i] = aciertos([p], [y[i]], 1)[0], aciertos([p], [y[i]], 5)[0]
    detectada = np.array([bool(e) for e in por_sena])
    fusionadas = sum(1 for e in vivo["senas"] if _senas_tocadas(e, vivo, indice) > 1)
    deletreo = sum(1 for e in vivo["senas"] if e["tipo"] == "deletreo")
    return {"top1": float(top1.mean()), "top5": float(top5.mean()),
            "top1_en_las_cortadas": float(top1[detectada].mean()) if detectada.any() else None,
            "senas": len(y), "cortadas": int(detectada.sum()), "con_mas_de_un_evento": sum(len(e) > 1 for e in por_sena),
            "eventos": len(vivo["senas"]), "eventos_sin_sena": len(sueltos), "eventos_que_juntan_senas": fusionadas,
            "eventos_como_deletreo": deletreo}, detectada


def _senas_tocadas(evento, vivo, indice):
    a, b = foto_de(evento["tiempos"][0], vivo), foto_de(evento["tiempos"][-1], vivo)
    return sum(1 for s in indice["senas"] if min(b, s["fin"] - 1) >= max(a, s["inicio"]))


def rendimiento(vivo, indice):
    """Cuadros por segundo, costo por cuadro y por seña, y latencia de cada seña."""
    ms = np.array([c[1] for c in vivo["cuadros"]])
    segundos = (vivo["fin"] - vivo["inicio"]) / 1000
    cierre = np.array([s["ms"] for s in vivo["senas"]])
    r = {"tarjeta_grafica": vivo["tarjetaGrafica"], "cuadros_procesados": len(ms), "segundos": segundos,
         "cuadros_por_segundo": len(ms) / segundos, "ms_por_cuadro": _percentiles(ms),
         "busquedas_en_recortes_por_cuadro": vivo["recortesBuscados"] / len(ms),
         # extraer.py --recortes busca en todo cuadro con menos de dos manos; la página solo si
         # se ve la muñeca del brazo sin mano (o no hay cuerpo). Cada búsqueda son 6 recortes.
         "regla_de_recortes": {
             "cuadros_con_menos_de_dos_manos": sum(sum(m is not None for m in p["manos"]) < 2 for p in vivo["puntos"]),
             "cuadros_en_que_se_busco": vivo["recortesBuscados"] / 6,
             "cuadros_sin_cuerpo": sum(p["cuerpo"] is None for p in vivo["puntos"])},
         "fotos_que_el_navegador_no_leyo": len(vivo.get("fotosSaltadas", [])),
         "cuadros_con_error": len(vivo.get("errores", [])),
         "ms_al_cerrar_una_sena": _percentiles(cierre)}
    if vivo["modo"] == "camara":
        fotos_en_video = len({foto_de(c[0], vivo) for c in vivo["cuadros"]})
        r["fotos_vistas"] = fotos_en_video / len(indice["fotos"])
        por_sena, _ = asignar_eventos(vivo, indice)
        # Desde la última foto de la seña hasta que la página la entrega: incluye esperar el
        # reposo que la cierra (4 cuadros procesados) y lo que tarda el cuadro que la cierra.
        retraso = [vivo["senas"][e[0]]["tiempo"] - (s["fin"] - 1) / vivo["fotosPorSegundo"]
                   + vivo["senas"][e[0]]["ms"] / 1000 for s, e in zip(indice["senas"], por_sena) if e]
        r["segundos_del_fin_de_la_sena_a_la_respuesta"] = _percentiles(np.array(retraso))
    return r


def _percentiles(v):
    return {"media": float(v.mean()), "mediana": float(np.median(v)), "p90": float(np.percentile(v, 90))}


def comparar_persona(persona, corridas):
    base = carpeta(persona)
    indice = json.loads((base / "indice.json").read_text())
    python = np.load(base / "python.npz")
    y, K = python["y"], len(python["glosas"])
    assert [s["ident"] for s in indice["senas"]] == python["ident"].tolist()
    senas, marco = senas_de_python(persona)
    P_js = probabilidades_js(base / "palabras.json", senas)
    r = {"python": evaluar(python["P"], y, K),
         "modelo_js_con_puntos_de_python": evaluar(P_js, y, K) | {
             "misma_glosa_que_python": float(np.mean(P_js.argmax(1) == python["P"].argmax(1))),
             "max_diferencia_de_probabilidad": float(np.abs(P_js - python["P"]).max())}}
    for nombre in corridas:
        ruta = base / f"vivo_{nombre}.json"
        if not ruta.exists():
            continue
        vivo = json.loads(ruta.read_text())
        assert vivo["glosas"] == python["glosas"].tolist()
        P_exacto = probabilidades_js(base / "palabras.json", senas_con_cortes_exactos(vivo, indice, marco))
        tuberia, cortada = metricas_tuberia(vivo, indice, y)
        r[nombre] = {"puntos_del_navegador_con_cortes_exactos": evaluar(P_exacto, y, K),
                     "tuberia_completa": tuberia,
                     "python_en_las_mismas_senas_cortadas": float(aciertos(python["P"][cortada], y[cortada], 1).mean()),
                     "desglose_en_las_cortadas_como_palabra": desglose_en_las_cortadas(
                         vivo, indice, marco, base / "palabras.json", y, python["P"]),
                     "rendimiento": rendimiento(vivo, indice)}
    return r


def comparar(corridas, salida):
    por_persona = {p: comparar_persona(p, corridas) for p in PERSONAS if (carpeta(p) / "python.npz").exists()}
    resultado = {
        "que_es": __doc__.split("\n\n")[0],
        "protocolo": {
            "personas": list(por_persona),
            "segundo_uso": "uaemex-07, 08 y 09 ya se usaron una vez para confirmar P9 "
                           "(resultados/p9_confirmacion.json); esta es su segunda vez. No se eligió nada con ellas.",
            "modelo": "la receta de la página (modelos.MODELO_PAGINA) entrenada por pliegue con UAEMex 01–09 "
                      "menos la persona evaluada, sin ITESO; no vio a la persona",
            "nunca_cargadas": ["uaemex-10", "uaemex-11"],
            "video": f"las fotos de cada seña con {REPOSO} copias de la primera antes y de la última después "
                     f"(reposo); ritmo nominal {FOTOS_POR_SEGUNDO} fotos/s (UAEMex no publica el suyo)",
        },
        "niveles": {
            "python": "Python offline: puntos de los .npz (extraer.py) y el modelo de Python",
            "modelo_js_con_puntos_de_python": "los mismos puntos por secuencias.js y gru.js (paridad del modelo exportado)",
            "puntos_del_navegador_con_cortes_exactos": "los puntos que halló MediaPipe en el navegador, cortados en las "
                                                       "fotos exactas de cada seña y con la mano dominante y el centro de "
                                                       "la persona que usa Python",
            "tuberia_completa": "lo que la página entrega: segmentador, marco y dominancia estimados en vivo; "
                                "una seña sin cortar cuenta como error",
        },
        "corridas": {
            "cuadros_antes": "modo «cuadros» con la página antes de arreglar el centro de respaldo (en_vivo.js)",
            "cuadros": "modo «cuadros» con la página arreglada",
            "camara_x2": f"modo «camara», cada foto 2 veces: {FPS_MJPEG // 2} fotos/s en tiempo real",
        },
        "nota_rendimiento": "Mac con M2 y Chrome sin cabeza con GPU (Metal). Las corridas «camara» y la «cuadros» arreglada "
                            "de uaemex-07 corrieron solas; las demás «cuadros» corrieron junto con otras, así que "
                            "sus cuadros por segundo son pesimistas.",
        "por_persona": por_persona,
        "entorno": entorno(),
    }
    resultado["media"] = _medias(por_persona)
    if {"camara_x2_anterior", "camara_x2_actual"} <= set(resultado["media"]):
        resultado["b7"] = comparacion_b7(resultado["media"])
    Path(salida).write_text(json.dumps(resultado, indent=2, ensure_ascii=False))
    print(json.dumps(resultado["media"], indent=1, ensure_ascii=False))


def comparacion_b7(media):
    """Criterio fijado para comparar la regla anterior y la que evita el reposo."""
    anterior, actual = media["camara_x2_anterior"], media["camara_x2_actual"]
    ra, rn = anterior["rendimiento"], actual["rendimiento"]
    ta, tn = anterior["tuberia_completa"], actual["tuberia_completa"]
    fps = rn["cuadros_por_segundo"] / ra["cuadros_por_segundo"] - 1
    busquedas = rn["busquedas_en_recortes_por_cuadro"] / ra["busquedas_en_recortes_por_cuadro"] - 1
    top1 = tn["top1"] - ta["top1"]
    cobertura = tn["cortadas"] / tn["senas"] - ta["cortadas"] / ta["senas"]
    limites = {"mejora_fps_minima": .10, "reduccion_busquedas_minima": .20,
               "caida_top1_maxima": .01, "caida_cobertura_maxima": .01}
    aceptada = fps >= limites["mejora_fps_minima"] and busquedas <= -limites["reduccion_busquedas_minima"] \
        and top1 >= -limites["caida_top1_maxima"] and cobertura >= -limites["caida_cobertura_maxima"]
    return {"criterio": "Aceptar si FPS sube al menos 10 %, búsquedas bajan al menos 20 %, y top-1 y cobertura no caen más de un punto porcentual.",
            "limites": limites, "cambio_relativo_fps": fps,
            "cambio_relativo_busquedas_por_cuadro": busquedas,
            "cambio_absoluto_top1": top1, "cambio_absoluto_cobertura": cobertura,
            "aceptada": aceptada}


def resultado_b7_persona(persona):
    base = carpeta(persona)
    indice = json.loads((base / "indice.json").read_text())
    vivos = {nombre: json.loads((base / f"vivo_camara_x2_{nombre}.json").read_text())
             for nombre in ("anterior", "actual")}
    z = leer_secuencias(UAEMEX)
    clase_por_ident = {str(ident): str(clase) for ident, clase in zip(z["ident"], z["clase"])}
    vocabulario = leer_vocabulario()
    glosas = vivos["actual"]["glosas"]
    indice_glosa = {g: i for i, g in enumerate(glosas)}
    y = np.array([indice_glosa[vocabulario[("uaemex", clase_por_ident[s["ident"]])]["glosa"]]
                  for s in indice["senas"]])
    salida = {}
    for nombre, vivo in vivos.items():
        tuberia, _ = metricas_tuberia(vivo, indice, y)
        salida[f"camara_x2_{nombre}"] = {"tuberia_completa": tuberia,
                                         "rendimiento": rendimiento(vivo, indice)}
    return salida


def escribir_b7(salida):
    por_persona = {p: resultado_b7_persona(p) for p in PERSONAS
                   if (carpeta(p) / "vivo_camara_x2_anterior.json").exists()
                   and (carpeta(p) / "vivo_camara_x2_actual.json").exists()}
    if not por_persona:
        raise SystemExit("faltan las corridas anterior y actual de B7")
    media = _medias(por_persona)
    resultado = {
        "protocolo": "Comparación pareada en cámara falsa de Chrome. Mismas fotos y modelo público en ambas reglas; no mide generalización porque el modelo pudo ver a estas personas.",
        "personas": list(por_persona),
        "nunca_cargadas": ["uaemex-10", "uaemex-11"],
        "por_persona": por_persona,
        "media": media,
        "b7": comparacion_b7(media),
        "entorno": entorno(),
    }
    Path(salida).write_text(json.dumps(resultado, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(resultado["b7"], indent=2, ensure_ascii=False))


def top1_en_vocabulario(probabilidades, y, indices):
    """Top-1 al elegir solo entre `indices`, en las señas cuya glosa está en ellos. Una fila
    None (seña sin cortar o tomada por deletreo) cuenta como error, como en metricas_tuberia."""
    indices = np.asarray(indices)
    dentro = [(p, y_i) for p, y_i in zip(probabilidades, y) if y_i in indices]
    aciertos_ = [p is not None and indices[int(np.argmax(np.asarray(p)[indices]))] == y_i for p, y_i in dentro]
    return float(np.mean(aciertos_)) if aciertos_ else None


def primera_respuesta(vivo, indice):
    """Las probabilidades del primer evento de cada seña, o None si no se cortó o fue deletreo."""
    por_sena, _ = asignar_eventos(vivo, indice)
    return [vivo["senas"][e[0]]["probabilidades"] if e and vivo["senas"][e[0]]["tipo"] != "deletreo" else None
            for e in por_sena]


def lista_de_grabar():
    """La lista que propone web/grabar.js. Hasta el 2026-12-03 eran 50 glosas cotidianas
    (resultados/simulacion_vivo_vocabulario.json); ahora es la lista del equipo de T5."""
    codigo = Path("web/grabar.js").read_text()
    return codigo.split("PREDETERMINADAS = `")[1].split("`")[0].split()


def lista_de_resultado(ruta):
    """La lista completa que usó un json anterior de vocabulario-reducido (las glosas que el
    modelo tenía y las que no)."""
    r = json.loads(Path(ruta).read_text())
    return r["vocabulario"] + r["fuera_del_modelo"]


def vocabulario_reducido(corridas, salida, anterior=None):
    """Misma simulación, pero la página elige solo entre las glosas de grabar.js que el modelo
    conoce (enmascarar las demás). No reentrena ni vuelve a correr el navegador. Con `anterior`
    (un json de vocabulario-reducido) mide también la lista de ese json con las MISMAS corridas:
    así las dos listas se comparan en igualdad de condiciones."""
    resultado = {
        "que_es": "Top-1 de la simulación en vivo si la página eligiera solo entre las glosas de la lista "
                  "de web/grabar.js, frente a elegir entre todas.",
        **_en_vocabulario(lista_de_grabar(), corridas),
    }
    senas = resultado["media"].get("senas_en_el_vocabulario") or 0
    resultado["protocolo"] = (
        f"Pliegues de «simulacion_vivo modelo» y corridas {', '.join(corridas)} (uaemex-07 a 09, que ya se "
        "usaron para confirmar P9 y para la simulación: número exploratorio). Las listas se fijaron antes de "
        f"medir y no se eligió nada con estos datos. Cada persona aporta ~{senas:.0f} señas del vocabulario: "
        "el intervalo es ancho.")
    if anterior:
        resultado["lista_anterior"] = {"de": str(anterior), **_en_vocabulario(lista_de_resultado(anterior), corridas)}
    resultado["entorno"] = entorno()
    Path(salida).write_text(json.dumps(resultado, indent=2, ensure_ascii=False))
    print(json.dumps({"lista": resultado["media"]} | (
        {"lista_anterior": resultado["lista_anterior"]["media"]} if anterior else {}), indent=1, ensure_ascii=False))


def _en_vocabulario(lista, corridas):
    """Top-1 de Python y de cada corrida eligiendo entre todas las glosas o solo entre `lista`."""
    por_persona, glosas = {}, []
    for persona in PERSONAS:
        base = carpeta(persona)
        if not (base / "python.npz").exists():
            continue
        python = np.load(base / "python.npz")
        y, glosas = python["y"], python["glosas"].tolist()
        indices = [glosas.index(g) for g in lista if g in glosas]
        indice = json.loads((base / "indice.json").read_text())
        r = {"senas_en_el_vocabulario": int(np.isin(y, indices).sum()),
             "python": {"todas": float(np.mean(python["P"].argmax(1) == y)),
                        "vocabulario": top1_en_vocabulario(python["P"], y, indices)}}
        for nombre in corridas:
            ruta = base / f"vivo_{nombre}.json"
            if ruta.exists():
                respuestas = primera_respuesta(json.loads(ruta.read_text()), indice)
                r[nombre] = {"todas": top1_en_vocabulario(respuestas, y, range(len(glosas))),
                             "vocabulario": top1_en_vocabulario(respuestas, y, indices)}
        por_persona[persona] = r
    return {"vocabulario": [g for g in lista if g in glosas],
            "fuera_del_modelo": [g for g in lista if g not in glosas],
            "por_persona": por_persona,
            "media": _medias(por_persona)}


def _medias(por_persona):
    """Promedio entre personas de cada número (las personas pesan igual, como en P9)."""
    def recorrer(valores):
        if all(isinstance(v, dict) for v in valores):
            claves = set.intersection(*(set(v) for v in valores))
            return {k: recorrer([v[k] for v in valores]) for k in sorted(claves)}
        if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in valores):
            return float(np.mean(valores))
        return None
    return recorrer(list(por_persona.values())) if por_persona else {}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    sub.add_parser("modelo").add_argument("persona")
    sub.add_parser("indice").add_argument("persona")
    v = sub.add_parser("video")
    v.add_argument("persona")
    v.add_argument("--repetir", type=int, default=2, help="cuadros del .mjpeg por foto")
    c = sub.add_parser("comparar")
    c.add_argument("--corridas", nargs="+", default=["cuadros_antes", "cuadros", "camara_x2"],
                   help="vivo_<corrida>.json de cada persona que entran a la comparación")
    c.add_argument("--salida", default="resultados/simulacion_vivo.json")
    pb7 = sub.add_parser("preparar-b7")
    pb7.add_argument("persona")
    pb7.add_argument("--senas", type=int, default=60,
                     help="primeras glosas de la persona; 60 equilibran duración y variedad")
    vr = sub.add_parser("vocabulario-reducido")
    vr.add_argument("--corridas", nargs="+", default=["cuadros", "camara_x2"])
    vr.add_argument("--salida", default="resultados/simulacion_vivo_vocabulario.json")
    vr.add_argument("--anterior", help="json de vocabulario-reducido cuya lista se mide también, con las mismas corridas")
    b7 = sub.add_parser("comparar-b7")
    b7.add_argument("--salida", default="resultados/b7_recortes.json")
    args = ap.parse_args()
    if args.orden == "modelo":
        entrenar_pliegue(args.persona)
    elif args.orden == "indice":
        armar_indice(args.persona)
    elif args.orden == "video":
        armar_video(args.persona, args.repetir)
    elif args.orden == "preparar-b7":
        preparar_b7(args.persona, args.senas)
    elif args.orden == "vocabulario-reducido":
        vocabulario_reducido(args.corridas, args.salida, args.anterior)
    elif args.orden == "comparar-b7":
        escribir_b7(args.salida)
    else:
        comparar(args.corridas, args.salida)


if __name__ == "__main__":
    main()
