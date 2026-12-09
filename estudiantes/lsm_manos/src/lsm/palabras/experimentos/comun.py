"""Piezas compartidas por los experimentos de palabras (P1–P10)."""

import hashlib
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np
from scipy.stats import binomtest, wilcoxon

from ...evaluar import matriz_confusion
from ...experimentos.comun import entorno, resumir
from ..conjunto import cargar, personas_de_prueba
from ..reservados import PREFIJO_SESIONES_RESERVADAS, PERSONAS_RESERVADAS, rechazar_reservadas
from ..secuencias import T


def huella(ruta):
    """sha256 del archivo, para saber después qué versión de los datos entró."""
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def procedencia(rutas, datos):
    """Qué entró de verdad: la huella de cada archivo, las señas por dataset y, del dataset propio,
    las señas por persona y por sesión (así se comprueba sin los datos que no entró ninguna reservada)."""
    propias = datos.dataset == "propio"
    return {"huellas_sha256": {str(r): huella(r) for r in rutas},
            "senas_por_dataset": dict(sorted(Counter(map(str, datos.dataset)).items())),
            "senas_propias_por_persona": dict(sorted(Counter(map(str, datos.persona[propias])).items())),
            "sesiones_propias": dict(sorted(Counter(str(i).split("/")[0] for i in datos.ident[propias]).items()))}


def preparar(rutas, t=T, recortes=None, nariz=False):
    """Conjunto sin las personas de prueba, etiquetas y lista de glosas. Con
    `recortes`, X trae las 3 extracciones (conjunto.cargar); con `nariz`, las 2 columnas de la nariz.
    Falla si, quitadas uaemex-10 y 11, queda alguna sesión reservada (p4)."""
    datos = cargar(rutas, t, recortes, nariz)
    prueba = personas_de_prueba(datos.persona)
    datos = datos.filtrar(~np.isin(datos.persona, list(prueba)))
    rechazar_reservadas(datos)
    glosas = sorted(set(datos.glosa))
    indice = {g: k for k, g in enumerate(glosas)}
    return datos, np.array([indice[g] for g in datos.glosa]), glosas, sorted(prueba)


def personas_de_validacion(datos):
    """Las de UAEMex (sin las de prueba) y las del dataset propio. Las de ITESO
    solo entrenan: no se sabe con certeza quién es quién."""
    return sorted({p for p in datos.persona if not p.startswith("iteso-")})


def top_k(P, y, k):
    mejores = np.argsort(-P, axis=1)[:, :k]
    return float(np.mean((mejores == y[:, None]).any(axis=1)))


def evaluar(P, y, K):
    """Top-1, top-5 y F1 macro promediado solo sobre las glosas que la persona
    tiene (las demás valdrían 0 y lo bajarían sin decir nada)."""
    C = matriz_confusion(y, P.argmax(axis=1), K)
    verdaderos = np.diag(C).astype(float)
    denominador = C.sum(axis=0) + C.sum(axis=1)
    f1 = np.divide(2 * verdaderos, denominador, out=np.zeros_like(verdaderos), where=denominador > 0)
    return {"top1": float(np.mean(P.argmax(axis=1) == y)), "top5": top_k(P, y, 5),
            "f1_macro": float(f1[np.unique(y)].mean())}


METRICAS = ("top1", "top5", "f1_macro")
TINY = np.finfo(float).tiny


def log_seguro(P):
    """log P sin −inf: una probabilidad redondeada a 0 haría −inf todo promedio de logaritmos."""
    return np.log(np.maximum(P, TINY))


def medias(por_persona):
    """La media de cada métrica sobre las personas."""
    return {m: float(np.mean([r[m] for r in por_persona.values()])) for m in METRICAS}


def pruebas_pareadas(d):
    """p de Wilcoxon y de la prueba de signos para las diferencias por persona.
    Si todas son 0 no hay nada que probar (y wilcoxon fallaría): p = 1."""
    distintas = int((d != 0).sum())
    if not distintas:
        return {"p_wilcoxon": 1.0, "p_signos": 1.0}
    return {"p_wilcoxon": float(wilcoxon(d).pvalue),
            "p_signos": float(binomtest(int((d > 0).sum()), distintas, 0.5).pvalue)}


def comparacion_pareada(antes, despues):
    """Diferencia de top-1 pareada por persona entre dos {persona: métricas}."""
    personas = sorted(antes)
    d = np.array([despues[p]["top1"] - antes[p]["top1"] for p in personas])
    return {"diferencia_top1_media": float(d.mean()), "personas_que_mejoran": int((d > 0).sum()),
            "personas": len(personas), **pruebas_pareadas(d)}


def comparacion_con_top5(antes, despues):
    c = comparacion_pareada(antes, despues)
    c["diferencia_top5_media"] = float(np.mean([despues[p]["top5"] - antes[p]["top5"] for p in antes]))
    return c


def guardar_clave(ruta, clave, valor):
    """Escribe `clave` en el json de resultados sin borrar las demás (cada fase guarda la suya)."""
    datos = json.loads(ruta.read_text()) if ruta.exists() else {}
    datos[clave] = valor
    datos["entorno"] = entorno()
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos, indent=2, ensure_ascii=False))


def entrenar_en_procesos(pliegue, tareas, procesos, **opciones_del_ejecutor):
    """Corre `pliegue(tarea)` en `procesos` procesos y guarda en un .npz cada
    (ruta, {nombre: arreglo}, segundos) que devuelve, conforme van terminando."""
    if not tareas:
        return
    print(f"{len(tareas)} entrenamientos pendientes con {procesos} procesos", flush=True)
    with ProcessPoolExecutor(procesos, **opciones_del_ejecutor) as ejecutor:
        for futuro in as_completed([ejecutor.submit(pliegue, t) for t in tareas]):
            ruta, salida, segundos = futuro.result()
            ruta.parent.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(ruta, **salida)
            print(f"  {ruta.parent.name} · {ruta.stem}: {segundos:.0f} s", flush=True)


def resumen_con_peor(valores):
    return {**resumir(valores), "peor": float(np.min(valores))}


def resumir_metricas(por_persona):
    return {m: resumen_con_peor([r[m] for r in por_persona.values()]) for m in METRICAS}


def _pliegue(tarea):
    fabrica, X, y, persona, es_val, K = tarea
    modelo = fabrica().ajustar(X[~es_val], y[~es_val], K, persona=persona[~es_val])
    return modelo.probabilidades(X[es_val])


def dejando_una_persona_fuera(fabrica, datos, X, y, K, procesos=6, personas=None):
    """Entrena sin cada persona de validación y evalúa en sus señas; con `personas`, solo esos
    pliegues (deben ser de validación). Devuelve ({persona: métricas}, {persona: (P, y)}).
    Falla si los datos traen a alguien reservado (uaemex-10/11, p4), aunque no hayan pasado por
    preparar: entrarían a entrenar en todos los pliegues."""
    rechazar_reservadas(datos)
    validacion = personas_de_validacion(datos)
    if personas is not None:
        ajenas = sorted(set(personas) - set(validacion))
        if ajenas:
            raise ValueError(f"no son personas de validación: {ajenas}")
        validacion = sorted(set(personas))
    mascaras = [datos.persona == p for p in validacion]
    with ProcessPoolExecutor(procesos) as ejecutor:
        probabilidades = list(ejecutor.map(_pliegue, [(fabrica, X, y, datos.persona, m, K) for m in mascaras]))
    salidas = {p: (P, y[m]) for p, P, m in zip(validacion, probabilidades, mascaras)}
    return {p: evaluar(P, yv, K) for p, (P, yv) in salidas.items()}, salidas


def linea(nombre, resumen):
    r = resumen
    return (f"{nombre}: top1 {r['top1']['media']:.3f} ± {r['top1']['desviacion']:.3f} "
            f"(peor {r['top1']['peor']:.3f}), top5 {r['top5']['media']:.3f}, F1 {r['f1_macro']['media']:.3f}")


def prueba_por_celdas(bien_base, bien, persona, glosa, volteos=100_000, semilla=0):
    """Prueba de signos permutados, de dos colas, sobre la diferencia media de acierto por celda
    (persona, glosa). Las repeticiones de una glosa de una persona (en el dataset propio, 10
    grabadas seguidas) no son independientes: contar señas sueltas, como McNemar, exagera la
    evidencia (ver P13). Bajo la hipótesis nula cada celda puede cambiar de signo."""
    celdas = sorted(set(zip(persona, glosa)))
    d = np.array([np.mean(bien[(persona == p) & (glosa == g)]) - np.mean(bien_base[(persona == p) & (glosa == g)])
                  for p, g in celdas])
    signos = np.random.default_rng(semilla).choice([-1.0, 1.0], size=(volteos, len(d)))
    al_azar = np.abs((signos * d).mean(axis=1))
    p = (1 + int(np.sum(al_azar >= abs(d.mean()) - 1e-12))) / (1 + volteos)
    return {"celdas": len(d), "celdas_que_mejoran": int(np.sum(d > 0)), "celdas_que_empeoran": int(np.sum(d < 0)),
            "diferencia_media": float(d.mean()), "p": float(p)}

