"""P18 · ¿Entrenar también con las sesiones de p1 y p2 y con los canales A, B y C mejora el reconocimiento con webcam?

Contexto: la red de la página (N16) entrena con UAEMex 01–09, ITESO y el CICESE. Hay más datos de video que
todavía no entrenan: todas las sesiones de web/grabar.html de p1 y p2 (las 540 señas anteriores y las 220 de
T5, que antes validaban) y los canales de enseñanza con autorización de sus dueñas: A (CONADIS, 9 señas), B
(266) y C (108). P15 probó el canal B solo: la validación subió 0.427 → 0.468 y las dos personas mejoraron,
pero con 2 personas no se pudo demostrar (p = 0.44). Ahora hay una validación nueva, de 10 personas.

DATOS DE VALIDACIÓN Y DE PRUEBA (decidido el 2026-12-08 con Nadia, antes de entrenar):
- Validación (decide), 10 personas: las sesiones de p5 a p9 (5 personas nuevas, grabadas el 2026-12-08 con
  web/grabar.html; 692 señas de 32 glosas, sin las 3 repeticiones de importar_propios.DESCARTADAS;
  datos/secuencias_p5p9_validacion.npz) y el corpus22 (c22_01 a c22_05, 687 señas de 9 glosas; ya validó en
  N20 y P17, y su LEEME pide usarlo para una sola cosa, así que nunca entrena). Nadie había medido ningún
  modelo con p5–p9.
- Las sesiones de T5 de p1 y p2 dejan de validar: aquí entran al entrenamiento de A y B.
- Prueba final (NO se usa aquí): todas las sesiones p4 de Alexis y uaemex-10 y 11 (B1), hasta que el modelo
  quede congelado al final del proyecto.

PROTOCOLO (fijado el 2026-12-08 antes de ver ningún número y aprobado por Nadia; no se cambia después):
- Tres modelos con la receta de la página (modelos.MODELO_PAGINA: 6 GRU, 3 TCN y la lineal, 20 épocas, las
  3 extracciones de UAEMex):
      base   UAEMex 01–09, ITESO y CICESE: la receta de hoy (`exportar modelo --cicese`, PR #72).
      A      base + lo nuevo: todas las sesiones de p1 y p2 (760 señas), CONADIS (A), el canal B y el canal C,
             contando igual que lo demás (los datasets de una extracción entran 3 veces, como siempre).
      B      lo mismo que A, pero lo nuevo cuenta un tercio: entra 1 vez en vez de 3 (la base, 3 veces).
  Las señas nuevas de glosas que la red no tiene no entran (no se agregan clases).
- Validación, 10 personas: top-1 entre las 280 glosas de cada persona y luego el promedio simple de las 10
  (cada persona pesa lo mismo).
- Una variante (A o B) PASA solo si se cumplen las 5, cada una contra base:
  (1) el promedio de las 10 personas sube al menos MEJORA (0.02);
  (2) ninguna persona baja más de CAIDA_MAXIMA_PERSONA (0.03);
  (3) la prueba de signos permutados sobre las celdas persona × glosa (comun.prueba_por_celdas) da
      p < P_MAXIMA (0.025 = 0.05 / 2 variantes);
  (4) guarda de UAEMex: en los pliegues uaemex-01 a 06, entrenados como la guarda «cicese» de P14 (cada uno
      con las otras personas de UAEMex 01–09 y el CICESE) más lo nuevo con el peso de la variante, el top-1
      medio no baja más de TOLERANCIA_UAEMEX (0.01) contra los mismos pliegues sin lo nuevo, entrenados en
      la misma computadora;
  (5) vigilante: en esos pliegues, en las señas cuya glosa NO trae ningún dato nuevo (el conjunto se calcula
      con los archivos de entrenamiento y se congela antes de entrenar), el top-1 no baja más de
      CAIDA_MAXIMA_VIGILANTE (0.02) y la «preferencia» (la fracción de esas señas que la red contesta con una
      glosa que sí trae datos nuevos) no sube más de SUBIDA_MAXIMA_PREFERENCIA (0.05).
- Si pasan las dos: la de mayor promedio de las 10 personas; si difieren en menos de EMPATE (0.005), B
  (cambia menos la red). Si ninguna pasa: la receta se queda como está y se reporta «no se demostró que
  ayude».
- DIAGNÓSTICO (no decide; la tabla que se acordó): el top-1 de cada modelo en las señas nuevas de
  entrenamiento (¿memorizó a p1 y p2?), el cambio por persona, el vigilante y la preferencia, y cuál de las 5
  filas de la tabla aplica.
- La prueba final no se toca: ni las sesiones p4 ni uaemex-10 y 11.

Implementación (no cambia las reglas):
- Cada unidad (variante × webcam o pliegue de la guarda) es un entrenamiento completo y se guarda en
  datos/p18_cache/<variante>/<unidad>.npz (primero .tmp.npz y luego se renombra): si la corrida se corta,
  se vuelve a correr el mismo comando y se salta lo que ya terminó. Son 21 unidades: 3 de webcam y 18 de la
  guarda (3 variantes × 6 pliegues).
- ModeloExtracciones entrena con las 3 extracciones una tras otra, como más datos. `ajustar` arma esa misma
  lista: la base en las 3 y lo nuevo en las primeras `copias` (3 en A, 1 en B, 0 en base). Con copias = 3 es
  exactamente MODELO_PAGINA().ajustar; con 0, la base de P14.
- Los archivos se comprueban con su sha256 (HUELLAS) antes de entrenar y al decidir. Las glosas y los conjuntos
  del vigilante se congelan en datos/p18_cache/congelado.json la primera vez; si después no coinciden, falla.
- El vigilante y la preferencia son el promedio, con el mismo peso, de las 6 personas de la guarda (como el
  top-1 de la guarda).

Uso (desde estudiantes/lsm_manos, PYTHONPATH=src; ver docs/P18_INSTRUCCIONES.md):
    python -m lsm.palabras.experimentos.p18_mas_datos comprobar    # datos y huellas; no entrena
    python -m lsm.palabras.experimentos.p18_mas_datos correr       # entrena lo que falte y decide
    python -m lsm.palabras.experimentos.p18_mas_datos humo         # prueba rápida con datos de entrenamiento
"""

import argparse
import hashlib
import json
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import cache, partial
from pathlib import Path

import numpy as np

from ...experimentos.comun import entorno
from ..conjunto import cargar, personas_de_prueba
from ..modelos import MODELO_PAGINA, ConfigLineal, ModeloEnsamble, ModeloExtracciones, ModeloLineal
from ..reservados import PERSONAS_RESERVADAS, rechazar_reservadas
from ..secuencias import T
from . import validacion
from .comun import guardar_clave, prueba_por_celdas
from .p9_confirmacion import RECORTES, SELECCION, UAEMEX
from .p14_cicese import CICESE, ITESO

P1P2 = Path("datos/secuencias_p1p2_entrenamiento.npz")
CONADIS = Path("datos/secuencias_conadis.npz")
CANAL_B = Path("datos/secuencias_canal.npz")
CANAL_C = Path("datos/secuencias_canal_c.npz")
NUEVOS = (P1P2, CONADIS, CANAL_B, CANAL_C)
DATASETS_BASE = ("uaemex", "iteso", "cicese")
PERSONAS_NUEVAS = ("propio-p1", "propio-p2", "conadis-A", "canal-B", "canal-C")
PERSONAS_P1P2 = ("propio-p1", "propio-p2")
SESIONES_T5 = ("sesion_p1_2026-12-05", "sesion_p2_2026-12-06")  # las 220 señas que validaron P14, P15 y P17
CACHE = Path("datos/p18_cache")
SALIDA = Path("resultados/p18_mas_datos.json")

# Huellas (sha256) de los archivos con que se fijó el experimento el 2026-12-08. Si no coinciden, no corre.
HUELLAS = {
    UAEMEX: "e949f728b2862a7ed5f883de4e374401145bf85bb8fd0ad1d5250d2219b4a2f2",
    RECORTES: "bc670ba68a7fea79fc9ea7ffbc189b917d7f19709e50b67c5b6298834c0f3001",
    ITESO: "834c8fbe137e88835c3cf29ae0fb3e596a808c44959c8a53e316ccb1e5d3d145",
    CICESE: "9d7d7ec7a9f5949dbb34dd8f9b8e3442534a9407c9bfe4068410097b1c3c601b",
    P1P2: "745d1e2a3420a5929b22f7d3913dcf8baf49d34c1ebc3b3ca30eab6a8d0eaf78",
    CONADIS: "1820435ad23385f8861d58b799ab34c7b848edb00159640309ccfd2f0354deaf",
    CANAL_B: "94c38e42a1dd57ffdd6e3326e3dce8eea4f1cb7e9a641bac85d7c3bdbba29561",
    CANAL_C: "2bf22224b6a18e6e8a174fc721df0fa98e2e42f025797f6bda3e0440c5ebebf0",
    validacion.P5P9: "39889830595af76c07621b4d64a4d60a077eea56cc2e8ad8d9673914427cf57e",
    validacion.CORPUS22: "afd868fcc122d2e7878624ed664053311711a38ad180ba36ee8e607b6b2a4c20",
}

VARIANTES = {"base": 0, "A": 3, "B": 1}  # cuántas de las 3 extracciones lleva lo nuevo
CANDIDATAS = ("A", "B")
WEBCAM = "webcam"
MEJORA = 0.02
CAIDA_MAXIMA_PERSONA = 0.03
P_MAXIMA = 0.025
TOLERANCIA_UAEMEX = 0.01
CAIDA_MAXIMA_VIGILANTE = 0.02
SUBIDA_MAXIMA_PREFERENCIA = 0.05
EMPATE = 0.005
MEMORIZA = 0.9  # diagnóstico (no decide): «atina casi todo» en las señas de p1 y p2 con que entrenó
EPS = 1e-9


def huella(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def comprobar_huellas(huellas=None):
    """Falla si falta un archivo o su sha256 no es el fijado."""
    huellas = HUELLAS if huellas is None else huellas
    faltan = [str(r) for r in huellas if not Path(r).exists()]
    if faltan:
        raise SystemExit(f"faltan archivos de datos: {faltan}")
    distintas = [str(r) for r, h in huellas.items() if huella(r) != h]
    if distintas:
        raise SystemExit(f"estos archivos no son los fijados (sha256 distinto): {distintas}")
    return {str(r): h for r, h in huellas.items()}


def sin_prueba(datos):
    """Quita uaemex-10 y 11 y falla si queda algo reservado para la prueba final."""
    datos = datos.filtrar(~np.isin(datos.persona, list(personas_de_prueba(datos.persona))))
    rechazar_reservadas(datos)
    assert not set(map(str, datos.persona)) & set(PERSONAS_RESERVADAS)
    return datos


def indices(glosas_de_filas, glosas):
    indice = {g: k for k, g in enumerate(glosas)}
    return np.array([indice[g] for g in glosas_de_filas])


def mascaras(dataset, persona):
    """(es_validacion, es_base, es_nuevo) de cada fila; cada fila es exactamente de una."""
    dataset, persona = np.asarray(dataset).astype(str), np.asarray(persona).astype(str)
    es_val = validacion.es_validacion_p18(dataset, persona)
    es_base = np.isin(dataset, DATASETS_BASE)
    es_nuevo = np.isin(persona, PERSONAS_NUEVAS) & ~es_base
    if np.any(es_val & (es_base | es_nuevo)):
        raise ValueError("una fila es de validación y de entrenamiento a la vez")
    if not np.all(es_val | es_base | es_nuevo):
        raise ValueError(f"filas que no son de nada: {sorted(set(persona[~(es_val | es_base | es_nuevo)]))}")
    return es_val, es_base, es_nuevo


@cache
def datos_webcam():
    """Todo lo de webcam: (datos, y, glosas, quitadas). Las glosas son las de la base (UAEMex sin la prueba,
    ITESO y CICESE): las 280 de la red. Las señas nuevas de otras glosas se quitan; la validación debe caber."""
    datos = sin_prueba(cargar([UAEMEX, ITESO, CICESE, *NUEVOS, *validacion.ARCHIVOS_P18], T, RECORTES))
    es_val, es_base, es_nuevo = mascaras(datos.dataset, datos.persona)
    glosas = sorted(set(map(str, datos.glosa[es_base])))
    fuera = ~np.isin(datos.glosa, glosas)
    if np.any(fuera & es_val):
        raise ValueError(f"glosas de validación que la red no tiene: {sorted(set(datos.glosa[fuera & es_val]))}")
    quitadas = dict(sorted(Counter(map(str, datos.glosa[fuera & es_nuevo])).items()))
    datos = datos.filtrar(~fuera)
    return datos, indices(datos.glosa, glosas), glosas, quitadas


@cache
def datos_guarda():
    """La guarda: UAEMex (sin la prueba), CICESE y lo nuevo, con las glosas de UAEMex (como P14 y P15)."""
    datos = sin_prueba(cargar([UAEMEX, CICESE, *NUEVOS], T, RECORTES))
    glosas = sorted(set(map(str, datos.glosa[datos.dataset == "uaemex"])))
    assert set(map(str, datos.glosa[datos.dataset == "cicese"])) <= set(glosas), "el CICESE trae glosas fuera de UAEMex"
    datos = datos.filtrar(np.isin(datos.glosa, glosas))
    return datos, indices(datos.glosa, glosas), glosas


def conjuntos(glosas_webcam, glosas_nuevas, glosas_uaemex):
    """Lo que se congela: las glosas con datos nuevos y, dentro de la guarda, las que no traen ninguno."""
    nuevas = sorted(set(glosas_nuevas))
    return {"glosas_webcam": list(glosas_webcam), "glosas_uaemex": list(glosas_uaemex),
            "glosas_con_datos_nuevos": nuevas,
            "glosas_vigilante": sorted(set(glosas_uaemex) - set(nuevas))}


def calcular_congelado():
    datos, _, glosas, quitadas = datos_webcam()
    es_val, es_base, es_nuevo = mascaras(datos.dataset, datos.persona)
    guarda, _, glosas_uaemex = datos_guarda()
    c = conjuntos(glosas, map(str, datos.glosa[es_nuevo]), glosas_uaemex)
    c["senas_nuevas_quitadas_por_glosa_fuera_de_la_red"] = quitadas
    c["senas_por_persona"] = {
        "validacion": dict(sorted(Counter(map(str, datos.persona[es_val])).items())),
        "nuevas": dict(sorted(Counter(map(str, datos.persona[es_nuevo])).items())),
        "base": dict(sorted(Counter(map(str, datos.dataset[es_base])).items())),
        "guarda_nuevas_en_glosas_de_uaemex": dict(sorted(Counter(
            map(str, guarda.persona[np.isin(guarda.persona, PERSONAS_NUEVAS)])).items()))}
    faltan = sorted(set(validacion.PERSONAS_P18) - set(c["senas_por_persona"]["validacion"]))
    if faltan:
        raise ValueError(f"faltan personas de validación: {faltan}")
    return c


def congelar(ruta=None):
    """Escribe congelado.json la primera vez; después solo comprueba que no cambió."""
    ruta = CACHE / "congelado.json" if ruta is None else ruta
    actual = calcular_congelado()
    if ruta.exists():
        guardado = json.loads(ruta.read_text())
        if guardado != actual:
            raise SystemExit(f"los datos cambiaron desde que se congelaron ({ruta}): no se puede seguir")
    else:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(json.dumps(actual, indent=1, ensure_ascii=False))
    return actual


# ---------------------------------------------------------------- entrenamiento

FABRICA_PAGINA = MODELO_PAGINA().fabrica  # el ensamble de adentro (6 GRU, 3 TCN y la lineal)
FABRICA_HUMO = partial(ModeloEnsamble, ((partial(ModeloLineal, ConfigLineal()), 1.0),))


def plano(X, y, persona, base, nuevo, copias):
    """La lista con que entrena ModeloExtracciones: extracción por extracción, la base siempre y lo nuevo
    solo en las primeras `copias` extracciones."""
    E = X.shape[1]
    filas = [base | (nuevo if e < copias else np.zeros_like(nuevo)) for e in range(E)]
    return (np.concatenate([X[f, e] for e, f in enumerate(filas)]), np.concatenate([y[f] for f in filas]),
            np.concatenate([persona[f] for f in filas]))


def ajustar(X, y, persona, base, nuevo, copias, K, fabrica=None):
    fabrica = FABRICA_PAGINA if fabrica is None else fabrica
    Xp, yp, pp = plano(X, y, persona, base, nuevo, copias)
    m = ModeloExtracciones(fabrica)
    m.modelo = fabrica().ajustar(Xp, yp, K, persona=pp)
    return m


def archivo(variante, unidad, cache_dir=None):
    return (CACHE if cache_dir is None else cache_dir) / variante / f"{unidad}.npz"


def unidades():
    return [(v, WEBCAM) for v in VARIANTES] + [(v, p) for p in SELECCION for v in VARIANTES]


def entrenar_unidad(tarea, fabrica=None):
    variante, unidad = tarea
    copias = VARIANTES[variante]
    inicio = time.time()
    if unidad == WEBCAM:
        datos, y, glosas, _ = datos_webcam()
        es_val, es_base, es_nuevo = mascaras(datos.dataset, datos.persona)
        nuevo = es_nuevo if copias else np.zeros_like(es_nuevo)
        validacion.comprobar_entrenamiento_p18(datos.dataset[es_base | nuevo], datos.persona[es_base | nuevo])
        m = ajustar(datos.X, y, datos.persona, es_base, nuevo, copias, len(glosas), fabrica)
        salida = {"P": m.probabilidades(datos.X[es_val]).astype(np.float32), "y": y[es_val],
                  "persona": datos.persona[es_val].astype(str), "glosas": np.array(glosas),
                  "P_nuevas": m.probabilidades(datos.X[es_nuevo]).astype(np.float32), "y_nuevas": y[es_nuevo],
                  "persona_nuevas": datos.persona[es_nuevo].astype(str), "ident_nuevas": datos.ident[es_nuevo].astype(str)}
    else:
        datos, y, glosas = datos_guarda()
        fuera = (datos.dataset == "uaemex") & (datos.persona == unidad)
        base = ((datos.dataset == "uaemex") & ~fuera) | (datos.dataset == "cicese")
        nuevo = np.isin(datos.persona, PERSONAS_NUEVAS) & (copias > 0)
        assert not np.any(fuera & (base | nuevo))
        m = ajustar(datos.X, y, datos.persona, base, nuevo, copias, len(glosas), fabrica)
        salida = {"P": m.probabilidades(datos.X[fuera]).astype(np.float32), "y": y[fuera]}
    return tarea, salida, time.time() - inicio


def guardar_unidad(ruta, salida):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_name(f"{ruta.stem}.tmp.npz")
    np.savez_compressed(temporal, **salida)
    temporal.replace(ruta)


def entrenar(procesos=1):
    pendientes = [t for t in unidades() if not archivo(*t).exists()]
    hechas = len(unidades()) - len(pendientes)
    print(f"{hechas} de {len(unidades())} unidades ya estaban; faltan {len(pendientes)} ({procesos} proceso(s))",
          flush=True)
    if procesos <= 1:
        for t in pendientes:
            _, salida, segundos = entrenar_unidad(t)
            guardar_unidad(archivo(*t), salida)
            hechas += 1
            print(f"  [{hechas}/{len(unidades())}] {t[0]} · {t[1]}: {segundos / 60:.1f} min", flush=True)
        return
    with ProcessPoolExecutor(procesos) as ejecutor:
        for futuro in as_completed([ejecutor.submit(entrenar_unidad, t) for t in pendientes]):
            t, salida, segundos = futuro.result()
            guardar_unidad(archivo(*t), salida)
            hechas += 1
            print(f"  [{hechas}/{len(unidades())}] {t[0]} · {t[1]}: {segundos / 60:.1f} min", flush=True)


# ---------------------------------------------------------------- decisión

def leer(variante, unidad, cache_dir=None):
    with np.load(archivo(variante, unidad, cache_dir)) as z:
        return {k: z[k] for k in z.files}


def acierto(P, y):
    return np.asarray(P).argmax(1) == np.asarray(y)


def resumen_webcam(leido, base):
    """Validación de una variante contra base: el macro de las 10, por persona y las celdas."""
    bien, bien_base = acierto(leido["P"], leido["y"]), acierto(base["P"], base["y"])
    persona = leido["persona"].astype(str)
    por_persona = validacion.top1_por_persona(leido["P"], leido["y"], persona)
    por_persona_base = validacion.top1_por_persona(base["P"], base["y"], persona)
    macro = validacion.top1_macro(leido["P"], leido["y"], persona, validacion.PERSONAS_P18)
    macro_base = validacion.top1_macro(base["P"], base["y"], persona, validacion.PERSONAS_P18)
    return {"top1_macro": macro, "diferencia": macro - macro_base,
            "top1_por_persona": por_persona,
            "diferencia_por_persona": {p: por_persona[p] - por_persona_base[p] for p in validacion.PERSONAS_P18},
            "prueba_por_celdas": prueba_por_celdas(bien_base, bien, persona, leido["y"])}


def vigilante(leidos, glosas_uaemex, glosas_vigilante, glosas_nuevas):
    """Sobre los pliegues de la guarda ({pliegue: {P, y}}): top-1 medio, y en las señas del vigilante, su top-1
    y la preferencia (fracción contestada con una glosa con datos nuevos), promediados por persona."""
    vig = np.isin(np.array(glosas_uaemex), list(glosas_vigilante))
    nuevas = np.isin(np.array(glosas_uaemex), list(glosas_nuevas))
    top1, top1_vig, pref = {}, {}, {}
    for p, z in leidos.items():
        elegida = z["P"].argmax(1)
        top1[p] = float(np.mean(elegida == z["y"]))
        k = vig[z["y"]]
        top1_vig[p] = float(np.mean(elegida[k] == z["y"][k]))
        pref[p] = float(np.mean(nuevas[elegida[k]]))
    media = lambda d: float(np.mean(list(d.values())))  # noqa: E731
    return {"top1": media(top1), "top1_por_pliegue": top1, "vigilante_top1": media(top1_vig),
            "vigilante_top1_por_pliegue": top1_vig, "preferencia": media(pref), "preferencia_por_pliegue": pref,
            "senas_vigilante_por_pliegue": {p: int(np.sum(vig[z["y"]])) for p, z in leidos.items()}}


def pasa(w, g, g_base):
    """Las 5 reglas de una variante (w: resumen_webcam; g y g_base: vigilante de la variante y de base)."""
    reglas = {
        "1_promedio_sube": w["diferencia"] >= MEJORA - EPS,
        "2_ninguna_persona_baja": min(w["diferencia_por_persona"].values()) >= -CAIDA_MAXIMA_PERSONA - EPS,
        "3_p_celdas": w["prueba_por_celdas"]["p"] < P_MAXIMA,
        "4_guarda_uaemex": g["top1"] - g_base["top1"] >= -TOLERANCIA_UAEMEX - EPS,
        "5_vigilante": (g["vigilante_top1"] - g_base["vigilante_top1"] >= -CAIDA_MAXIMA_VIGILANTE - EPS
                        and g["preferencia"] - g_base["preferencia"] <= SUBIDA_MAXIMA_PREFERENCIA + EPS),
    }
    return {k: bool(v) for k, v in reglas.items()}, bool(all(reglas.values()))


def elegir(pasan, macros):
    """La variante que se queda (o None): la de mayor promedio; si difieren en menos de EMPATE, B."""
    candidatas = [v for v in CANDIDATAS if pasan[v]]
    if not candidatas:
        return None
    if len(candidatas) == 2 and abs(macros["A"] - macros["B"]) < EMPATE:
        return "B"
    return max(candidatas, key=lambda v: macros[v])


def filas_diagnostico(w, g, g_base, memoriza):
    """Cuáles de las 5 filas de la tabla acordada aplican (no decide). w, g: por variante (A y B)."""
    sube = {v: w[v]["diferencia"] >= MEJORA - EPS for v in CANDIDATAS}
    vig_baja = {v: g[v]["vigilante_top1"] - g_base["vigilante_top1"] < -CAIDA_MAXIMA_VIGILANTE - EPS for v in CANDIDATAS}
    pref_sube = {v: g[v]["preferencia"] - g_base["preferencia"] > SUBIDA_MAXIMA_PREFERENCIA + EPS for v in CANDIDATAS}
    filas = []
    for v in CANDIDATAS:
        if sube[v] and not vig_baja[v] and not pref_sube[v]:
            filas.append(f"1 ({v}): sube la validación, el vigilante no baja y la preferencia no sube: ayuda de verdad")
    if pref_sube["A"] and vig_baja["A"] and not (pref_sube["B"] or vig_baja["B"]):
        filas.append("2: A sube la preferencia y baja el vigilante, B no: datos (sobraban ejemplos de lo nuevo)")
    if all(pref_sube[v] and vig_baja[v] for v in CANDIDATAS):
        filas.append("3: A y B suben la preferencia y bajan el vigilante: datos (no es solo la cantidad)")
    if not any(sube.values()) and any(memoriza[v] >= MEMORIZA for v in CANDIDATAS):
        filas.append("4: ninguna sube la validación aunque atina casi todo en p1 y p2 al entrenar: memorizó a 2 personas")
    for v in CANDIDATAS:
        if (w[v]["diferencia"] < 0 and g[v]["top1"] < g_base["top1"] and g[v]["vigilante_top1"] < g_base["vigilante_top1"]
                and not pref_sube[v]):
            filas.append(f"5 ({v}): baja todo sin que suba la preferencia: sospechar de la red o de grabaciones con errores")
    return filas or ["ninguna fila aplica"]


def top1_en_nuevas(leido):
    """Top-1 en las señas nuevas (de entrenamiento en A y B; no vistas por base), por fuente."""
    persona = leido["persona_nuevas"].astype(str)
    bien = acierto(leido["P_nuevas"], leido["y_nuevas"])
    fuentes = {"p1_y_p2": np.isin(persona, PERSONAS_P1P2), **{p: persona == p for p in PERSONAS_NUEVAS[2:]}}
    return {f: float(np.mean(bien[k])) for f, k in fuentes.items() if k.any()}


def decidir(cache_dir=None, salida=SALIDA, congelado=None, huellas=None):
    if salida.exists() and "decision" in json.loads(salida.read_text()):
        raise SystemExit("la decisión ya se tomó; no se repite")
    faltan = [f"{v}/{u}" for v, u in unidades() if not archivo(v, u, cache_dir).exists()]
    if faltan:
        raise SystemExit(f"faltan unidades por entrenar: {faltan}")
    congelado = congelar() if congelado is None else congelado
    huellas = comprobar_huellas() if huellas is None else huellas
    web = {v: leer(v, WEBCAM, cache_dir) for v in VARIANTES}
    for v in CANDIDATAS:
        assert np.array_equal(web[v]["y"], web["base"]["y"]) and np.array_equal(web[v]["persona"], web["base"]["persona"])
    assert list(map(str, web["base"]["glosas"])) == congelado["glosas_webcam"]
    w = {v: resumen_webcam(web[v], web["base"]) for v in CANDIDATAS}
    g = {v: vigilante({p: leer(v, p, cache_dir) for p in SELECCION}, congelado["glosas_uaemex"],
                      congelado["glosas_vigilante"], congelado["glosas_con_datos_nuevos"]) for v in VARIANTES}
    reglas, pasan = {}, {}
    for v in CANDIDATAS:
        reglas[v], pasan[v] = pasa(w[v], g[v], g["base"])
    macros = {v: w[v]["top1_macro"] for v in CANDIDATAS}
    elegida = elegir(pasan, macros)
    nuevas = {v: top1_en_nuevas(web[v]) for v in VARIANTES}
    memoriza = {v: nuevas[v].get("p1_y_p2", 0.0) for v in CANDIDATAS}
    base_macro = validacion.top1_macro(web["base"]["P"], web["base"]["y"], web["base"]["persona"].astype(str),
                                       validacion.PERSONAS_P18)
    t5 = np.array([str(i).startswith(SESIONES_T5) for i in web["base"]["ident_nuevas"]], dtype=bool)
    elegidas_t5 = web["base"]["P_nuevas"][t5].argmax(1)
    guardar_clave(salida, "decision", {
        "protocolo": __doc__.split("PROTOCOLO")[1].split("Implementación")[0].strip(),
        "validacion": "p5–p9 (692 señas, 2026-12-08) y corpus22 (c22_01 a c22_05, 687 señas): 10 personas",
        "reservado_para_la_prueba_final": ["todas las sesiones p4", "uaemex-10", "uaemex-11"],
        "umbrales": {"mejora": MEJORA, "caida_maxima_persona": CAIDA_MAXIMA_PERSONA, "p_maxima": P_MAXIMA,
                     "tolerancia_uaemex": TOLERANCIA_UAEMEX, "caida_maxima_vigilante": CAIDA_MAXIMA_VIGILANTE,
                     "subida_maxima_preferencia": SUBIDA_MAXIMA_PREFERENCIA, "empate": EMPATE},
        "huellas_sha256": huellas, "congelado": congelado,
        "webcam": {"base": {"top1_macro": base_macro,
                            "top1_por_persona": validacion.top1_por_persona(web["base"]["P"], web["base"]["y"],
                                                                            web["base"]["persona"].astype(str))},
                   **w},
        "guarda_uaemex": g,
        "reglas": reglas, "pasa": pasan, "elegida": elegida,
        "conclusion": (f"{elegida} pasa: la receta de la página agrega lo nuevo" + (" con un tercio del peso" if elegida == "B" else "")
                       if elegida else "ninguna pasa: no se demostró que ayude; la receta se queda como está"),
        "diagnostico": {"top1_en_senas_nuevas": nuevas, "filas": filas_diagnostico(w, g, g["base"], memoriza),
                        "reproducibilidad_base_en_t5": {
                            "senas": int(t5.sum()),
                            "top1": float(np.mean(elegidas_t5 == web["base"]["y_nuevas"][t5])),
                            "huella_elegidas": hashlib.sha256(elegidas_t5.astype(np.int32).tobytes()).hexdigest()}}})
    print(f"base: promedio de las 10 personas {base_macro:.3f}")
    for v in CANDIDATAS:
        c = w[v]["prueba_por_celdas"]
        print(f"{v}: promedio {w[v]['top1_macro']:.3f} (Δ {w[v]['diferencia']:+.3f}); peor persona "
              f"{min(w[v]['diferencia_por_persona'].values()):+.3f}; celdas {c['celdas_que_mejoran']}↑ "
              f"{c['celdas_que_empeoran']}↓ p {c['p']:.3g}; guarda Δ {g[v]['top1'] - g['base']['top1']:+.4f}; "
              f"vigilante Δ {g[v]['vigilante_top1'] - g['base']['vigilante_top1']:+.4f}; preferencia Δ "
              f"{g[v]['preferencia'] - g['base']['preferencia']:+.4f} → {'PASA' if pasan[v] else 'no pasa'}")
    print("DECISIÓN:", elegida or "ninguna (no se demostró que ayude)")


# ---------------------------------------------------------------- comprobar y humo

def comprobar():
    huellas = comprobar_huellas()
    c = congelar()
    print("huellas sha256: las 10 coinciden")
    print("validación (señas por persona):", c["senas_por_persona"]["validacion"])
    print("nuevas para entrenar (señas por persona):", c["senas_por_persona"]["nuevas"])
    print(f"glosas: {len(c['glosas_webcam'])} en la red, {len(c['glosas_con_datos_nuevos'])} con datos nuevos, "
          f"{len(c['glosas_vigilante'])} en el vigilante (de {len(c['glosas_uaemex'])} de UAEMex)")
    return huellas, c


def humo():
    """Prueba rápida del camino completo sin tocar la validación: una lineal chica, un pliegue de la guarda con
    pocas señas y el armado de A y B con datos de entrenamiento. Solo imprime formas y «ok»."""
    comprobar_huellas()
    datos, y, glosas = datos_guarda()
    rng = np.random.default_rng(0)
    fuera = (datos.dataset == "uaemex") & (datos.persona == SELECCION[0])
    base = ((datos.dataset == "uaemex") & ~fuera) | (datos.dataset == "cicese")
    nuevo = np.isin(datos.persona, PERSONAS_NUEVAS)
    for copias in (0, 1, 3):
        Xp, yp, _ = plano(datos.X, y, datos.persona, base, nuevo, copias)
        assert len(yp) == 3 * base.sum() + copias * nuevo.sum()
    chica = rng.random(len(y)) < 0.1
    m = ajustar(datos.X, y, datos.persona, base & chica, nuevo & chica, 1, len(glosas), FABRICA_HUMO)
    P = m.probabilidades(datos.X[np.flatnonzero(fuera)[:20]])
    assert P.shape == (20, len(glosas))
    web, yw, glosas_w, _ = datos_webcam()
    es_val, es_base, es_nuevo = mascaras(web.dataset, web.persona)
    validacion.comprobar_entrenamiento_p18(web.dataset[es_base | es_nuevo], web.persona[es_base | es_nuevo])
    print(f"ok: guarda {datos.X.shape}, webcam {web.X.shape}, {len(glosas_w)} glosas, {int(es_val.sum())} señas de "
          "validación (no se tocaron)")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    sub.add_parser("comprobar")
    c = sub.add_parser("correr")
    c.add_argument("--procesos", type=int, default=1)
    e = sub.add_parser("entrenar")
    e.add_argument("--procesos", type=int, default=1)
    sub.add_parser("decidir")
    sub.add_parser("humo")
    args = ap.parse_args()
    if args.orden == "comprobar":
        comprobar()
    elif args.orden == "humo":
        humo()
    elif args.orden == "entrenar":
        comprobar()
        entrenar(args.procesos)
    elif args.orden == "decidir":
        decidir()
    else:
        comprobar()
        entrenar(args.procesos)
        decidir()


if __name__ == "__main__":
    main()
