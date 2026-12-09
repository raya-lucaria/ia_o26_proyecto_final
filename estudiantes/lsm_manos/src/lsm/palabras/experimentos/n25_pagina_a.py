"""N25 · El modelo de la página con la receta A de P18, y su «no sé» (P5) con la misma receta.

P18 eligió la receta A el 2026-12-09 (resultados/p18_mas_datos.json): entrenar también con todas las sesiones
de p1 y p2 y con los canales A, B y C, contando igual que lo demás. Aquí no se elige nada: se arma el modelo
final de la página y se calibra su «no sé» con reglas que ya existían.

DATOS (decidido el 2026-12-09, antes de entrenar):
- Modelo final: la receta A de P18 (UAEMex 01–09 con sus 3 extracciones, ITESO, CICESE, las 13 sesiones de p1 y
  p2 —760 señas—, CONADIS, el canal B y el canal C) más las sesiones de p5 a p9 (692 señas), que validaron
  P18. Regla del curso: una vez elegida la receta con la validación, el modelo final se reajusta con
  entrenamiento + validación («ningún modelo de pliegue es el que se usa al final»). El corpus22 NO entra: su
  LEEME permite un solo uso y ya validó (N20, P17 y P18). Las señas de glosas que la red no tiene no entran
  (no se agregan clases): las 280 glosas son las de UAEMex, ITESO y CICESE, las mismas de P18.
- P5 con la receta A: las reglas y constantes de p5_no_se sin cambios (las del P5 con el CICESE, PR #72) y las
  mismas 9 personas validadas (UAEMex 01–09). Cada pliegue entrena con todo lo demás del modelo final. Son 18
  entrenamientos: 9 pliegues y 9 con el 20 % de las glosas fuera (las mismas glosas desconocidas, semilla 0).
- Prueba final: no se toca (todas las sesiones p4, uaemex-10 y 11).

`correr` hace las dos cosas EN PARALELO, en dos procesos: uno entrena el modelo final (~15 min en una M4) y el
otro los 18 entrenamientos de P5, uno tras otro (~3–4 h); cada entrenamiento usa ~1.5–2.5 GB de memoria. Con
`--uno-a-la-vez`, primero uno y luego el otro (la mitad de memoria y ~15 min más). Cada pieza se guarda al terminar en datos/n25/ (el
modelo sin calibrar y cada pliegue de P5): si la corrida se corta, el mismo comando salta lo que ya está. Al
final aplica la temperatura y el umbral de P5 al modelo (exportar.recalibrar_modelo, la regla de siempre) y
escribe:
    datos/n25/palabras.json              el modelo de la página (no va a git: va en el zip de resultados)
    resultados/p5_no_se_pagina_a.json    el P5 de la receta A
    resultados/n25_modelo_pagina.json    con qué se entrenó, huellas, tiempos y entorno

Uso (desde estudiantes/lsm_manos, PYTHONPATH=src; ver docs/N25_INSTRUCCIONES.md):
    python -m lsm.palabras.experimentos.n25_pagina_a comprobar   # datos, huellas y cuentas; no entrena
    python -m lsm.palabras.experimentos.n25_pagina_a humo        # el camino completo con una lineal (minutos)
    python -m lsm.palabras.experimentos.n25_pagina_a correr      # el modelo y P5 a la vez; se retoma si se corta
"""

import argparse
import hashlib
import json
import shutil
import time
from collections import Counter
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from functools import cache, partial
from pathlib import Path

import numpy as np

from ...experimentos.comun import entorno
from ..conjunto import cargar
from ..exportar import modelo_a_json, recalibrar_modelo
from ..modelos import MODELO_PAGINA, ModeloExtracciones
from ..pagina import compactar
from ..reservados import PERSONAS_RESERVADAS
from ..secuencias import T
from . import p5_no_se, p18_mas_datos as p18, validacion
from .p9_confirmacion import RECORTES, UAEMEX
from .p14_cicese import CICESE, ITESO

ARCHIVOS = (UAEMEX, ITESO, CICESE, *p18.NUEVOS, validacion.P5P9)
HUELLAS = {r: p18.HUELLAS[r] for r in (UAEMEX, RECORTES, ITESO, CICESE, *p18.NUEVOS, validacion.P5P9)}
PERSONAS_EXTRA = p18.PERSONAS_NUEVAS + validacion.PERSONAS_P5P9  # entrenan, nunca se validan aquí
PLIEGUES_P5 = tuple(f"uaemex-0{i}" for i in range(1, 10))  # las del P5 con el CICESE (personas_validadas)
P18 = Path("resultados/p18_mas_datos.json")
P5_CICESE = Path("resultados/p5_no_se_pagina_cicese.json")
CARPETA = Path("datos/n25")
SALIDA_P5 = Path("resultados/p5_no_se_pagina_a.json")
SALIDA = Path("resultados/n25_modelo_pagina.json")
SIN_CALIBRAR = "palabras_sin_calibrar.json"
MODELO = "palabras.json"
FABRICA_PAGINA = MODELO_PAGINA().fabrica  # el ensamble de adentro (6 GRU, 3 TCN y la lineal)


def huella(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def mascaras(dataset, persona):
    """(es_base, es_extra) de cada fila. Falla si una fila no es de ninguna, si viene el corpus22 o si hay
    alguien reservado para la prueba final."""
    dataset, persona = np.asarray(dataset).astype(str), np.asarray(persona).astype(str)
    if np.any(dataset == "corpus22") or np.isin(persona, validacion.PERSONAS_CORPUS22).any():
        raise ValueError("el corpus22 nunca entrena")
    if np.isin(persona, PERSONAS_RESERVADAS).any():
        raise ValueError(f"datos reservados para la prueba final: {sorted(set(persona) & set(PERSONAS_RESERVADAS))}")
    es_base = np.isin(dataset, p18.DATASETS_BASE)
    es_extra = np.isin(persona, PERSONAS_EXTRA) & ~es_base
    if not np.all(es_base | es_extra):
        raise ValueError(f"filas que no son de nada: {sorted(set(persona[~(es_base | es_extra)]))}")
    return es_base, es_extra


def preparar(datos):
    """Quita la prueba final, comprueba los datos y deja solo las glosas de la base: (datos, y, glosas, quitadas)."""
    datos = p18.sin_prueba(datos)
    es_base, _ = mascaras(datos.dataset, datos.persona)
    glosas = sorted(set(map(str, datos.glosa[es_base])))
    fuera = ~np.isin(datos.glosa, glosas)
    quitadas = dict(sorted(Counter(map(str, datos.glosa[fuera])).items()))
    datos = datos.filtrar(~fuera)
    return datos, p18.indices(datos.glosa, glosas), glosas, quitadas


@cache
def datos_finales():
    return preparar(cargar([*ARCHIVOS], T, RECORTES))


def cuentas(datos, glosas, quitadas):
    es_base, es_extra = mascaras(datos.dataset, datos.persona)
    return {"glosas": len(glosas),
            "senas_base_por_dataset": dict(sorted(Counter(map(str, datos.dataset[es_base])).items())),
            "senas_extra_por_persona": dict(sorted(Counter(map(str, datos.persona[es_extra])).items())),
            "senas_quitadas_por_glosa_fuera_de_la_red": quitadas,
            "pliegues_p5": list(PLIEGUES_P5)}


def comprobar_contra_p18(glosas):
    """Las glosas deben ser las 280 de P18, y los pliegues de P5 los del P5 con el CICESE."""
    congelado = json.loads(P18.read_text())["decision"]["congelado"]
    if list(glosas) != congelado["glosas_webcam"]:
        raise SystemExit("las glosas no son las mismas de P18")
    if list(PLIEGUES_P5) != json.loads(P5_CICESE.read_text())["personas_validadas"]:
        raise SystemExit("los pliegues de P5 no son los del P5 con el CICESE")


# ---------------------------------------------------------------- las dos tareas (cada una en su proceso)

def tarea_modelo(carpeta, fabrica=None, preparados=None):
    """Entrena el modelo final y lo guarda sin calibrar (primero .tmp y luego se renombra)."""
    ruta = Path(carpeta) / SIN_CALIBRAR
    if ruta.exists():
        return "modelo", 0.0
    inicio = time.time()
    datos, y, glosas, _ = datos_finales() if preparados is None else preparados
    fabrica = FABRICA_PAGINA if fabrica is None else fabrica
    modelo = ModeloExtracciones(fabrica).ajustar(datos.X, y, len(glosas), persona=datos.persona)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_name(f"{ruta.stem}.tmp.json")
    temporal.write_text(json.dumps(compactar(modelo_a_json(modelo, glosas)), ensure_ascii=False))  # como exportar
    temporal.replace(ruta)
    return "modelo", time.time() - inicio


def tarea_p5(carpeta, salida_p5, fabrica=None, preparados=None):
    """Los 18 entrenamientos de P5, uno tras otro, guardando cada pliegue en carpeta/p5_cache."""
    inicio = time.time()
    datos, y, glosas, _ = datos_finales() if preparados is None else preparados
    fabrica = partial(ModeloExtracciones, FABRICA_PAGINA) if fabrica is None else fabrica
    resultado = p5_no_se.calcular(fabrica, datos, y, glosas, list(PLIEGUES_P5), cache=Path(carpeta) / "p5_cache")
    salida_p5 = Path(salida_p5)
    salida_p5.parent.mkdir(parents=True, exist_ok=True)
    salida_p5.write_text(json.dumps({
        "experimento": "P5 «no sé» con la receta A de P18 (N25): cobertura contra exactitud, calibración y señas "
                       "desconocidas",
        "datos": [str(r) for r in ARCHIVOS] + [f"recortes: {RECORTES}"],
        "modelo": "pagina",
        "receta": "A de P18 más p5–p9 en el entrenamiento de cada pliegue; el corpus22 no entra",
        **resultado,
        "entorno": entorno(),
    }, indent=2, ensure_ascii=False))
    return "p5", time.time() - inicio


def avance(carpeta):
    hechos = len(list((Path(carpeta) / "p5_cache").glob("*[0-9].npz")))
    modelo = (Path(carpeta) / SIN_CALIBRAR).exists()
    return f"modelo {'listo' if modelo else 'entrenando'}; P5 {hechos} de {2 * len(PLIEGUES_P5)}"


def correr(carpeta=CARPETA, salida_p5=SALIDA_P5, salida=SALIDA, fabrica_modelo=None, fabrica_p5=None,
           paralelo=True, preparados=None, revisar_huellas=True):
    """El modelo y P5 a la vez; al final, el modelo calibrado y el resumen."""
    carpeta = Path(carpeta)
    huellas = {str(r): h for r, h in HUELLAS.items()}
    if revisar_huellas:
        huellas = p18.comprobar_huellas(HUELLAS)
    datos, y, glosas, quitadas = datos_finales() if preparados is None else preparados
    resumen = cuentas(datos, glosas, quitadas)
    print(f"{len(y)} señas para entrenar, {len(glosas)} glosas; extra: {resumen['senas_extra_por_persona']}", flush=True)
    print(f"inicio: {avance(carpeta)}", flush=True)
    tiempos = {}
    if paralelo:
        if preparados is None:  # cada proceso carga sus datos: este no necesita guardar otra copia
            datos_finales.cache_clear()
            del datos, y
        with ProcessPoolExecutor(2) as ejecutor:
            # Sin `preparados` (la corrida de verdad) cada proceso carga los datos por su cuenta.
            pendientes = {ejecutor.submit(tarea_modelo, carpeta, fabrica_modelo, preparados),
                          ejecutor.submit(tarea_p5, carpeta, salida_p5, fabrica_p5, preparados)}
            ultimo = None
            while pendientes:
                listos, pendientes = wait(pendientes, timeout=60, return_when=FIRST_COMPLETED)
                for f in listos:
                    que, segundos = f.result()  # si una tarea falló, aquí se ve el error
                    tiempos[que] = segundos
                    print(f"  terminó {que}: {segundos / 60:.1f} min", flush=True)
                estado = avance(carpeta)
                if estado != ultimo:
                    print(f"  {time.strftime('%H:%M')} · {estado}", flush=True)
                    ultimo = estado
    else:
        for tarea in (partial(tarea_modelo, carpeta, fabrica_modelo, (datos, y, glosas, quitadas)),
                      partial(tarea_p5, carpeta, salida_p5, fabrica_p5, (datos, y, glosas, quitadas))):
            que, segundos = tarea()
            tiempos[que] = segundos
            print(f"  {time.strftime('%H:%M')} · terminó {que}: {segundos / 60:.1f} min · {avance(carpeta)}", flush=True)

    modelo = recalibrar_modelo(json.loads((carpeta / SIN_CALIBRAR).read_text()), salida_p5)
    if modelo["glosas"] != list(glosas):
        raise SystemExit("el modelo guardado no tiene las glosas de estos datos")
    final = carpeta / MODELO
    final.write_text(json.dumps(modelo, ensure_ascii=False))  # como `exportar recalibrar`
    p5 = json.loads(Path(salida_p5).read_text())
    Path(salida).parent.mkdir(parents=True, exist_ok=True)
    Path(salida).write_text(json.dumps({
        "experimento": "N25 · el modelo de la página con la receta A de P18 (más p5–p9) y su «no sé» (P5)",
        "protocolo": __doc__.split("DATOS", 1)[1].split("`correr`", 1)[0].strip(),
        "datos_sha256": huellas,
        **resumen,
        "modelo": {"archivo": str(final), "bytes": final.stat().st_size, "sha256": huella(final),
                   "temperatura": modelo["temperatura"], "umbral": modelo["umbral"]},
        "p5": {"archivo": str(salida_p5), "temperatura_final": p5["temperatura_final"],
               "umbral_elegido": p5["umbral_elegido"], "umbral_operacion": p5["umbral_operacion"]},
        "minutos": {k: round(v / 60, 1) for k, v in tiempos.items()},
        "reservado_para_la_prueba_final": ["todas las sesiones p4", "uaemex-10", "uaemex-11"],
        "entorno": entorno(),
    }, indent=2, ensure_ascii=False))
    print(f"listo: {final} ({final.stat().st_size:,} bytes, sha256 {huella(final)[:16]}), temperatura "
          f"{modelo['temperatura']:.4f}, umbral {modelo['umbral']}", flush=True)
    print(f"escrito {salida_p5} y {salida}", flush=True)


# ---------------------------------------------------------------- comprobar y humo

def comprobar():
    p18.comprobar_huellas(HUELLAS)
    print(f"huellas sha256: las {len(HUELLAS)} coinciden")
    datos, y, glosas, quitadas = datos_finales()
    comprobar_contra_p18(glosas)
    c = cuentas(datos, glosas, quitadas)
    print(f"para entrenar: {len(y)} señas (contando las 3 extracciones de UAEMex una vez), {c['glosas']} glosas, "
          "las mismas de P18")
    print(f"base por dataset: {c['senas_base_por_dataset']}")
    print(f"extra por persona: {c['senas_extra_por_persona']}")
    print(f"quitadas por glosa fuera de la red: {sum(quitadas.values())}")
    print(f"pliegues de P5: {len(PLIEGUES_P5)} ({PLIEGUES_P5[0]} a {PLIEGUES_P5[-1]}), los del P5 con el CICESE")
    print("ni corpus22, ni p4, ni uaemex-10/11: ok")


def humo():
    """El camino completo, con los dos procesos en paralelo como `correr`, pero con una lineal chica y un décimo
    de las señas, en datos/n25_humo (no toca resultados/). Se borra y se vuelve a hacer cada vez."""
    comprobar()
    datos, y, glosas, quitadas = datos_finales()
    chica = np.random.default_rng(0).random(len(y)) < 0.1
    chica |= np.isin(datos.persona, PLIEGUES_P5) & (np.arange(len(y)) % 5 == 0)  # que cada pliegue tenga señas
    preparados = (datos.filtrar(chica), y[chica], glosas, quitadas)
    carpeta = Path("datos/n25_humo")
    shutil.rmtree(carpeta, ignore_errors=True)
    correr(carpeta, carpeta / "p5.json", carpeta / "resumen.json", fabrica_modelo=p18.FABRICA_HUMO,
           fabrica_p5=partial(ModeloExtracciones, p18.FABRICA_HUMO), paralelo=True, preparados=preparados,
           revisar_huellas=False)
    print("humo ok (es solo una prueba: sus números no significan nada)")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    sub.add_parser("comprobar")
    sub.add_parser("humo")
    c = sub.add_parser("correr")
    c.add_argument("--uno-a-la-vez", action="store_true",
                   help="primero el modelo y luego P5, en vez de a la vez (menos memoria; tarda ~15 min más)")
    args = ap.parse_args()
    if args.orden == "comprobar":
        comprobar()
    elif args.orden == "humo":
        humo()
    else:
        comprobar()
        correr(paralelo=not args.uno_a_la_vez)


if __name__ == "__main__":
    main()
