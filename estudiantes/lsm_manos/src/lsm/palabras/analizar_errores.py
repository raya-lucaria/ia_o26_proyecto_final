"""N8 · Qué señas confunde el modelo de la página.

No entrena ni elige nada: lee las probabilidades por persona que guardó P9
(datos/p9_confirmacion_cache/, cada miembro entrenado SIN esa persona) y las combina con los
pesos del candidato congelado de resultados/p9_confirmacion.json, que es la receta del modelo
de la página (6 GRU, 3 TCN y la cabeza lineal, promediando las 3 extracciones).

Qué sale (resultados/errores_por_glosa.json):
- Acierto por glosa (top-1, top-5) y con qué glosa se confunde más.
- Los pares más confundidos: errores a→b más b→a.
- En qué se parecen esos pares, medido en los puntos de UAEMex (no a ojo), con los parámetros de
  una seña: para cada glosa, la forma de la mano dominante sin importar cómo está girada (los 30
  números de geometría: flexión de cada dedo y distancias entre puntas), su orientación (hacia
  dónde apuntan los dedos y la palma), el lugar medio de su muñeca respecto a los hombros, su
  recorrido (la trayectoria de la muñeca menos su lugar medio) y cuánto se ve la otra mano. Cada
  par recibe, por componente, su percentil entre todos los pares de glosas: 0 = el par más
  parecido del vocabulario, 0.5 = como un par al azar.
- Si eso vale para todo el vocabulario: entre los ~31 mil pares de glosas, qué tan probable es que
  un par confundido (2 errores o más) sea más parecido, en cada componente, que uno que nunca se
  confunde (AUC), con una p de permutación que revuelve las glosas.
- Consistencia: si las glosas difíciles para 01–06 también lo son para 07–09 (Spearman); el
  acierto por persona dice cuánto pesa, además, quién hace la seña.
- Las glosas que nombran partes de la cabeza y la cara contra las demás (lista armada después
  de ver la tabla: exploratorio).
- Problemas de etiquetas en UAEMex 01–09: secuencias con la misma entrada en las 3 extracciones
  y glosas distintas (ningún modelo puede acertar las dos) y, si están las fotos
  (datos/crudos/uaemex), señas de glosas distintas que comparten fotos idénticas byte por byte y
  carpetas cuyo nombre dice otra clase que la carpeta donde están.

Pliegues: 07–09 son los únicos sin selección (la receta se eligió con 01–06), pero dan unas 3
señas por glosa y no alcanza para medir cada glosa. La tabla por glosa y los pares usan los 9
pliegues 01–09: cada predicción viene de un modelo que no vio a esa persona; la selección solo
eligió cómo combinar los miembros, no nada por glosa. uaemex-10 y 11 no se cargan.

Uso (desde estudiantes/lsm_manos):
    PYTHONPATH=src .venv/bin/python -m lsm.palabras.analizar_errores [--salida resultados/errores_por_glosa.json]
"""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np
from scipy.stats import mannwhitneyu, rankdata, spearmanr

from ..experimentos.comun import entorno
from .experimentos.comun import evaluar, medias, preparar
from .experimentos.p9_confirmacion import CONFIRMACION, RECORTES, SALIDA as P9, SELECCION, UAEMEX, log_p
from .modelos import softmax_filas
from .conjunto import leer_vocabulario
from .secuencias import POR_MANO, geometria_de_mano

SALIDA = Path("resultados/errores_por_glosa.json")
CRUDOS = Path("datos/crudos/uaemex")
PARES = 20
PARECIDO = 0.25  # percentil bajo el cual una componente cuenta como «parecida»
CONFUNDIDO = 2  # errores entre dos glosas desde los que el par cuenta como «confundido»
PERMUTACIONES = 1000
# Lista armada DESPUÉS de ver la tabla por glosa (exploratorio): todas las glosas del vocabulario
# que nombran una parte de la cabeza o de la cara. Probablemente se distinguen por qué parte toca o
# señala la mano, y la red no ve la cara: solo la muñeca respecto al centro de los hombros.
PARTES_DE_LA_CABEZA = ("BARBA", "BIGOTE", "BOCA", "CABELLO", "CABEZA", "CARA", "DIENTES", "MEJILLA", "NARIZ",
                       "OIDO", "OJOS", "OREJAS")
COMPONENTES = ("forma", "orientacion", "lugar", "movimiento", "dos_manos")


def probabilidades_p9(pesos, pliegues):
    """P por persona del candidato congelado de P9: softmax(Σ w log P) sobre miembros y extracciones."""
    return {p: softmax_filas(sum(w * log_p(m, e, p) for m, e, w in pesos)) for p in pliegues}


def acierto_por_glosa(P, y, glosas):
    """Una fila por glosa con señas: top-1, top-5 y la glosa con la que más se confunde
    (empates: la de menor índice). Ordenadas de la peor a la mejor."""
    prediccion = P.argmax(axis=1)
    top5 = np.argsort(-P, axis=1)[:, :5]
    filas = []
    for k, glosa in enumerate(glosas):
        mias = y == k
        if not mias.any():
            continue
        errores = prediccion[mias][prediccion[mias] != k]
        confusion = None
        if len(errores):
            valores, veces = np.unique(errores, return_counts=True)
            j = int(np.argmax(veces))
            confusion = {"glosa": glosas[valores[j]], "veces": int(veces[j])}
        filas.append({"glosa": glosa, "senas": int(mias.sum()),
                      "top1": float(np.mean(prediccion[mias] == k)),
                      "top5": float(np.mean((top5[mias] == k).any(axis=1))),
                      "mas_confundida_con": confusion})
    return sorted(filas, key=lambda f: (f["top1"], f["top5"], f["glosa"]))


def matriz_de_errores(P, y, K):
    """C[a, b] = señas de la glosa a que el modelo llamó b (sin la diagonal)."""
    C = np.zeros((K, K), dtype=int)
    np.add.at(C, (y, P.argmax(axis=1)), 1)
    np.fill_diagonal(C, 0)
    return C


def pares_confundidos(P, y, glosas, n=PARES):
    """Los n pares {a, b} con más errores entre sí (a→b más b→a); empates por orden alfabético."""
    C = matriz_de_errores(P, y, len(glosas))
    S = C + C.T
    a, b = np.triu_indices(len(glosas), 1)
    orden = np.lexsort((b, a, -S[a, b]))
    senas = np.bincount(y, minlength=len(glosas))
    pares = []
    for i in orden[:n]:
        if S[a[i], b[i]] == 0:
            break
        pares.append({"a": glosas[a[i]], "b": glosas[b[i]], "errores": int(S[a[i], b[i]]),
                      "a_como_b": int(C[a[i], b[i]]), "b_como_a": int(C[b[i], a[i]]),
                      "senas_a": int(senas[a[i]]), "senas_b": int(senas[b[i]])})
    return pares


def _unitario(v):
    norma = np.linalg.norm(v, axis=-1, keepdims=True)
    return np.divide(v, norma, out=np.zeros_like(v), where=norma > 0)


def descriptores(X):
    """Por seña (X: n × T × D, la entrada de la red, con la mano dominante primero y espejada a la
    derecha), solo de los cuadros donde se ve la mano dominante:
    - forma: la media de sus 30 números de geometría (no cambian si la mano gira);
    - orientacion: la media de la dirección muñeca → base del dedo medio y de la normal de la palma
      (los 60 números de la entrada no están girados: llevan forma y orientación juntas);
    - lugar: la media de su muñeca (2); movimiento: su trayectoria menos ese lugar (T × 2, 0 donde
      no se ve); dos_manos: la fracción de cuadros con la otra mano.
    Las medias pesan cada cuadro por la presencia (al remuestrear queda entre 0 y 1)."""
    w = np.clip(X[:, :, 62], 0, 1)
    total = w.sum(axis=1)
    con_mano = total > 0
    seguro = np.where(con_mano, total, 1)[:, None]

    def media(v):
        return (w[:, :, None] * v).sum(axis=1) / seguro

    puntos = X[:, :, 2:62].reshape(*X.shape[:2], 20, 3)  # puntos 1–20 respecto a la muñeca
    forma = media(geometria_de_mano(X[:, :, 2:62], np.ones(X.shape[:2])))
    orientacion = media(np.concatenate([_unitario(puntos[..., 8, :]),  # punto 9: base del dedo medio
                                        _unitario(np.cross(puntos[..., 4, :], puntos[..., 16, :]))], axis=-1))
    lugar = media(X[:, :, :2])
    recorrido = (X[:, :, :2] - lugar[:, None]) * w[:, :, None]
    otra = np.clip(X[:, :, POR_MANO + 62], 0, 1).mean(axis=1)
    for v in (forma, orientacion, lugar, recorrido):
        v[~con_mano] = np.nan
    return {"forma": forma, "orientacion": orientacion, "lugar": lugar, "movimiento": recorrido, "dos_manos": otra}


def medias_por_glosa(desc, y, K):
    """La media de cada descriptor sobre las señas de cada glosa (ignorando las sin mano dominante)."""
    salida = {}
    for nombre, v in desc.items():
        planos = v.reshape(len(v), -1)
        m = np.full((K, planos.shape[1]), np.nan)
        for k in range(K):
            filas = planos[(y == k) & ~np.isnan(planos).any(axis=1)]
            if len(filas):
                m[k] = filas.mean(axis=0)
        salida[nombre] = m
    return salida


def distancias(medias):
    """Por componente, la matriz K × K de distancias entre glosas: euclidiana para forma,
    orientación, lugar y dos manos; para el recorrido, la media por cuadro de la distancia entre
    las dos trayectorias."""
    D = {}
    for nombre, m in medias.items():
        if nombre == "movimiento":
            t = m.reshape(len(m), -1, 2)
            D[nombre] = np.linalg.norm(t[:, None] - t[None], axis=-1).mean(axis=-1)
        else:
            D[nombre] = np.linalg.norm(m[:, None] - m[None], axis=-1)
    return D


def percentiles(D):
    """Por componente, K × K con la fracción de pares de glosas distintas más parecidos que cada par
    (0 = el más parecido de todos, 0.5 = como uno al azar); NaN si a una glosa le falta el dato."""
    salida = {}
    for nombre, d in D.items():
        a, b = np.triu_indices(len(d), 1)
        referencia = np.sort(d[a, b][np.isfinite(d[a, b])])
        pc = np.full(d.shape, np.nan)
        ok = np.isfinite(d)
        pc[ok] = np.searchsorted(referencia, d[ok], side="left") / len(referencia)
        salida[nombre] = pc
    return salida


def percentiles_de_pares(PC, pares, indice):
    """El percentil de cada componente para cada par (None si falta el dato)."""
    def valor(pc, i, j):
        return None if np.isnan(pc[i, j]) else float(pc[i, j])
    return [{n: valor(pc, indice[par["a"]], indice[par["b"]]) for n, pc in PC.items()} for par in pares]


def _auc(v, errores, umbral):
    """P(un par confundido es más parecido que uno sin errores), con empates a la mitad."""
    x, z = v[errores >= umbral], v[errores == 0]
    if not len(x) or not len(z):
        return None, x, z
    rangos = rankdata(np.concatenate([x, z]))
    u = rangos[:len(x)].sum() - len(x) * (len(x) + 1) / 2  # pares (x > z) + empates / 2
    return float(1 - u / (len(x) * len(z))), x, z


def parecido_contra_confusion(PC, C, umbral=CONFUNDIDO, permutaciones=PERMUTACIONES, semilla=0):
    """En todos los pares de glosas: percentil mediano de los confundidos (≥ umbral errores entre
    sí) y de los que nunca se confunden, y la probabilidad de que un confundido sea más parecido
    que uno que no (AUC; 0.5 = no se distinguen). Los pares comparten glosas y no son
    independientes, así que la p es de permutación: se revuelven las glosas de la matriz de
    errores (filas y columnas juntas) y se cuenta cuántas veces el AUC sale igual o mayor."""
    S = C + C.T
    a, b = np.triu_indices(len(S), 1)
    rng = np.random.default_rng(semilla)
    revueltas = [rng.permutation(len(S)) for _ in range(permutaciones)]
    r = {}
    for nombre, pc in PC.items():
        v = pc[a, b]
        ok = np.isfinite(v)
        auc, x, z = _auc(v[ok], S[a, b][ok], umbral)
        if auc is None:
            r[nombre] = None
            continue
        al_azar = [_auc(v[ok], S[orden][:, orden][a, b][ok], umbral)[0] for orden in revueltas]
        r[nombre] = {"pares_confundidos": len(x), "pares_sin_errores": len(z),
                     "mediana_confundidos": float(np.median(x)), "mediana_sin_errores": float(np.median(z)),
                     "auc": auc, "auc_al_azar_p95": float(np.percentile(al_azar, 95)),
                     "p_permutacion": (1 + sum(valor >= auc for valor in al_azar)) / (1 + permutaciones)}
    return r


def secuencias_identicas(X, y, glosas, persona, ident):
    """Grupos de señas con la misma entrada en todas las extracciones (X: n × E × T × D) y glosas
    distintas, con sus filas en X. Las señas sin ninguna mano en alguna extracción no cuentan:
    vacías se parecen todas."""
    grupos = defaultdict(list)
    for i in range(len(X)):
        if all(np.abs(X[i, e]).sum() > 0 for e in range(X.shape[1])):
            grupos[np.round(X[i], 6).tobytes()].append(i)
    salida = []
    for indices in grupos.values():
        if len({int(y[i]) for i in indices}) > 1:
            salida.append({"persona": str(persona[indices[0]]), "glosas": [str(glosas[y[i]]) for i in indices],
                           "ident": [str(ident[i]) for i in indices], "filas": [int(i) for i in indices]})
    return sorted(salida, key=lambda g: g["ident"])


def revisar_fotos(personas, crudos=CRUDOS, vocabulario=None):
    """Con las fotos de UAEMex (None si no están), solo de `personas`: los pares de señas de glosas
    distintas que comparten fotos idénticas byte por byte (todas o algunas) y las carpetas cuyo
    nombre (<persona><clase>) dice otra clase que la carpeta donde están."""
    if not crudos.is_dir():
        return None
    from .extraer import muestras_uaemex  # carga MediaPipe: solo si hay fotos
    vocabulario = vocabulario or leer_vocabulario()

    def glosa(clase):
        return vocabulario[("uaemex", clase)]["glosa"]

    muestras = [m for m in muestras_uaemex(crudos) if f"uaemex-{m.persona}" in personas]
    nombre = [f"{Path(m.archivos[0]).parent.parent.name}/{Path(m.archivos[0]).parent.name}" for m in muestras]
    por_foto = defaultdict(set)
    for k, m in enumerate(muestras):
        for foto in m.archivos:
            por_foto[hashlib.sha256(Path(foto).read_bytes()).hexdigest()].add(k)
    compartidas = Counter(par for dueños in por_foto.values() for par in combinations(sorted(dueños), 2))
    pares = [{"personas": sorted({f"uaemex-{muestras[a].persona}", f"uaemex-{muestras[b].persona}"}),
              "glosas": [glosa(muestras[a].clase), glosa(muestras[b].clase)], "carpetas": [nombre[a], nombre[b]],
              "fotos_compartidas": n, "fotos": [len(muestras[a].archivos), len(muestras[b].archivos)]}
             for (a, b), n in sorted(compartidas.items()) if muestras[a].clase != muestras[b].clase]
    otra_clase = [{"carpeta": nombre[k], "glosa_de_la_carpeta": glosa(m.clase),
                   "glosa_que_dice_su_nombre": glosa(m.ident[-len(m.clase):])}
                  for k, m in enumerate(muestras) if m.ident[-len(m.clase):] != m.clase]
    return {"pares_que_comparten_fotos": pares, "carpetas_con_nombre_de_otra_clase": otra_clase}


def resumen_de_parecido(percentiles, umbral=PARECIDO):
    """Cuántos pares se parecen en cada componente (percentil < umbral) y la mediana de cada una."""
    r = {}
    for nombre in COMPONENTES:
        valores = [p[nombre] for p in percentiles if p.get(nombre) is not None]
        r[nombre] = {"pares_parecidos": int(sum(v < umbral for v in valores)), "pares_con_dato": len(valores),
                     "mediana_del_percentil": float(np.median(valores)) if valores else None}
    return r


def grupo_contra_resto(por_glosa, grupo):
    """Top-1 medio de las glosas de `grupo` contra el de las demás, con la p de Mann-Whitney (dos colas)."""
    dentro = [f["top1"] for f in por_glosa if f["glosa"] in grupo]
    fuera = [f["top1"] for f in por_glosa if f["glosa"] not in grupo]
    return {"glosas": sorted(f["glosa"] for f in por_glosa if f["glosa"] in grupo),
            "top1_medio": float(np.mean(dentro)), "top1_medio_del_resto": float(np.mean(fuera)),
            "p_mann_whitney": float(mannwhitneyu(dentro, fuera, alternative="two-sided").pvalue)}


def consistencia(P_de, y_de, K, grupo_a, grupo_b):
    """Spearman entre el top-1 por glosa de dos grupos de personas, en las glosas que ambos tienen."""
    def top1(grupo):
        P = np.concatenate([P_de[p] for p in grupo])
        y = np.concatenate([y_de[p] for p in grupo])
        n = np.bincount(y, minlength=K)
        aciertos = np.bincount(y, weights=P.argmax(axis=1) == y, minlength=K)
        return np.divide(aciertos, n, out=np.full(K, np.nan), where=n > 0)
    a, b = top1(grupo_a), top1(grupo_b)
    ambos = np.isfinite(a) & np.isfinite(b)
    rho, p = spearmanr(a[ambos], b[ambos])
    return {"grupos": [list(grupo_a), list(grupo_b)], "glosas": int(ambos.sum()), "spearman": float(rho), "p": float(p)}


def analizar(salida=SALIDA):
    candidato = json.loads(P9.read_text())["candidato_congelado"]
    pesos = [tuple(t) for t in candidato["pesos"]]
    datos, y, glosas, _ = preparar([UAEMEX], recortes=RECORTES)
    pliegues = SELECCION + CONFIRMACION
    y_de = {p: y[datos.persona == p] for p in pliegues}
    P_de = probabilidades_p9(pesos, pliegues)
    K = len(glosas)
    P = np.concatenate([P_de[p] for p in pliegues])
    Y = np.concatenate([y_de[p] for p in pliegues])
    pares = pares_confundidos(P, Y, glosas)
    PC = percentiles(distancias(medias_por_glosa(descriptores(datos.X[:, 0]), y, K)))  # la extracción normal
    de_pares = percentiles_de_pares(PC, pares, {g: k for k, g in enumerate(glosas)})
    for par, pc in zip(pares, de_pares):
        par["percentil_de_parecido"] = pc
    identicas = secuencias_identicas(datos.X, y, glosas, datos.persona, datos.ident)
    posicion = np.concatenate([np.where(datos.persona == p)[0] for p in pliegues])  # fila de P → fila de datos
    en_P = {int(fila): k for k, fila in enumerate(posicion)}
    for g in identicas:  # misma entrada, mismo modelo (misma persona): la misma respuesta, a lo más un acierto
        g["respuesta_del_modelo"] = sorted({str(glosas[P[en_P[i]].argmax()]) for i in g.pop("filas")})
    por_persona = {p: evaluar(P_de[p], y_de[p], K)["top1"] for p in pliegues}
    por_glosa = acierto_por_glosa(P, Y, glosas)
    resultado = {
        "que_es": __doc__.split("\n\n")[0],
        "modelo": f"candidato congelado de {P9}: {candidato['variante']}",
        "pliegues": list(pliegues),
        "nunca_cargadas": ["uaemex-10", "uaemex-11"],
        "nota": "La tabla por glosa y los pares usan 01–09 (cada predicción, de un modelo que no vio a la "
                "persona; la receta se eligió con 01–06). 07–09 solos dan ~3 señas por glosa.",
        # Media por persona, como P9: debe dar lo mismo que su confirmación (comprueba la combinación).
        "global": {nombre: medias({p: evaluar(P_de[p], y_de[p], K) for p in grupo})
                   for nombre, grupo in (("01_09", pliegues), ("07_09", CONFIRMACION))},
        "glosas_nunca_acertadas": sum(f["top1"] == 0 for f in por_glosa),
        "glosas_siempre_acertadas": sum(f["top1"] == 1 for f in por_glosa),
        "top1_por_persona": por_persona,
        "consistencia_01_06_contra_07_09": consistencia(P_de, y_de, K, SELECCION, CONFIRMACION),
        "partes_de_la_cabeza": {"nota": "lista armada después de ver la tabla: exploratorio",
                                **grupo_contra_resto(por_glosa, PARTES_DE_LA_CABEZA)},
        "pares_mas_confundidos": pares,
        "parecido_de_los_pares": {"umbral": PARECIDO, "componentes": {
            "forma": "forma de la mano dominante sin importar el giro: media de sus 30 números de geometría "
                     "(flexión de cada dedo, distancias entre puntas y de cada punta a la muñeca)",
            "orientacion": "media de la dirección muñeca → base del dedo medio y de la normal de la palma",
            "lugar": "lugar medio de la muñeca dominante respecto al centro de los hombros, en anchos de hombro",
            "movimiento": "trayectoria de la muñeca dominante menos su lugar medio (16 cuadros)",
            "dos_manos": "fracción de cuadros en que se ve la otra mano"},
            **resumen_de_parecido(de_pares)},
        "parecido_contra_confusion": {"umbral_de_errores": CONFUNDIDO, "permutaciones": PERMUTACIONES,
                                      **parecido_contra_confusion(PC, matriz_de_errores(P, Y, K))},
        "secuencias_identicas_con_glosas_distintas": identicas,
        "fotos_de_uaemex": revisar_fotos(set(pliegues)),
        "por_glosa": por_glosa,
        "entorno": entorno(),
    }
    if salida:
        Path(salida).write_text(json.dumps(resultado, indent=1, ensure_ascii=False))
    return resultado


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--salida", default=str(SALIDA))
    r = analizar(ap.parse_args().salida)
    print(json.dumps({k: r[k] for k in ("global", "glosas_nunca_acertadas", "glosas_siempre_acertadas",
                                        "top1_por_persona", "consistencia_01_06_contra_07_09",
                                        "partes_de_la_cabeza")},
                     indent=1, ensure_ascii=False))
    for par in r["pares_mas_confundidos"]:
        pc = par["percentil_de_parecido"]
        print(f"{par['a']:>18s} ↔ {par['b']:<18s} {par['errores']:2d} errores ({par['a_como_b']}+{par['b_como_a']})  "
              + "  ".join(f"{n} {pc[n]:.2f}" if pc[n] is not None else f"{n} —" for n in COMPONENTES))
    print(json.dumps(r["parecido_contra_confusion"], indent=1, ensure_ascii=False))
    for g in r["secuencias_identicas_con_glosas_distintas"]:
        print(g)
    print(json.dumps(r["fotos_de_uaemex"], indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
