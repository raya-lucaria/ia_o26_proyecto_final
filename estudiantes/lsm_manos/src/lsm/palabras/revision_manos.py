"""Datos de web/revision_manos.html: las señas del canal (alias B) en cuatro versiones de la detección de manos.

Las versiones son las de N23 (docs/NOTAS_ESTUDIO.md): sin acercamiento y con acercamiento, cada una sin limpiar y
limpia (`extraer.limpiar_confusiones`). Por cada seña de dos manos, o con algo que limpiar o alguna señal de
confusión, se guardan los puntos de cada cuadro (la pose y las manos que usaría el avatar), los cuadros que la
limpieza cambia y por qué, y las señales de confusión que quedan en cada versión. Solo puntos: el video y las
caras se quedan en datos/crudos/ (condición del permiso de la dueña del canal).

Las «señales que quedan» no usan las pistas ni las reglas de la limpieza (sí la misma pose), así que sirven para
ver qué le falta:
- «la pose dice el otro brazo»: `_brazo_segun_pose` pone la mano en el brazo de la otra ranura;
- «dos veces la misma mano»: las dos ranuras con casi la misma mano (DENTRO y a menos de PARECIDA anchos de
  hombro), salvo que la pose ponga cada una en un brazo;
- «cambia de color»: la mano de una ranura se parece mucho (< PARECIDA) a la de la otra ranura en el último cuadro
  con manos (hasta 3 atrás) y no a la de su propia ranura. También salta cuando dos manos reales se cruzan muy cerca.
Una confusión son los cuadros seguidos (hueco de hasta un cuadro) del mismo tipo.

Salida (cada archivo de menos de 5 MB):
- `<salida>/indice.json`: las versiones, los totales y, por seña, su glosa, la nota del corte, `tapar`,
  `manos_juntas`, el aspecto del cuadro, el resumen de manos vistas y las confusiones por versión.
- `<salida>/senas/<video>_<nn>.json`: los cuadros de una seña. Las coordenadas van en enteros (fracción del cuadro
  × ESCALA). Cada mano distinta se guarda una vez («manos») y los cuadros de cada versión la nombran por su número,
  porque las versiones limpias repiten casi todas las manos de su base. Cuadro f a los t0 + f·dt segundos del video.

Uso (desde estudiantes/lsm_manos, con los cuatro .npz de ARCHIVOS en datos/; ver `extraer.py` para hacerlos):
    PYTHONPATH=src .venv/bin/python -m lsm.palabras.revision_manos [--salida web/revision_manos]
Las bases son las extracciones con --sin-limpieza (`*_sin_limpiar.npz`), no `datos/secuencias_canal.npz`, que ya
sale limpia: si una base ya está limpia, la limpieza no cambia nada y el generador se niega. Para que salgan los
mismos archivos hacen falta los videos en datos/crudos/canal_lsm/: sin ellos los tiempos son aproximados (cambian
t0 y dt) y la página no pone el video.
"""

import argparse
import json
import math
import re
from pathlib import Path

import numpy as np

from . import extraer as ex
from .conjunto import cortes

VERSIONES = (  # clave, nombre en la página, extracción de la que sale, limpia
    ("antes", "Sin acercamiento", "antes", False),
    ("antes_limpia", "Sin acercamiento + limpieza", "antes", True),
    ("acercamiento", "Acercamiento", "acercamiento", False),
    ("acercamiento_limpia", "Acercamiento + limpieza", "acercamiento", True),
)
BASES = ("antes", "acercamiento")
POR_OMISION = "antes_limpia"  # lo que da hoy `extraer canal`: limpieza encendida, acercamiento apagado
ARCHIVOS = {"antes": Path("datos/secuencias_canal_sin_limpiar.npz"),  # extraer canal --sin-limpieza
            "antes_limpia": Path("datos/secuencias_canal_limpia.npz"),  # extraer limpiar sobre la anterior
            "acercamiento": Path("datos/secuencias_canal_acercamiento_sin_limpiar.npz"),  # y --acercamiento
            "acercamiento_limpia": Path("datos/secuencias_canal_acercamiento_limpia.npz")}
SALIDA = Path("web/revision_manos")
MOTIVO = {"copia": "copia", "aislada": "aparición aislada", "cambio": "cambio de lado",
          "estorbo": "pedazo que estorbaba", "sin_lugar": "sin lugar en su ranura"}
SENAL = {"contra_pose": "la pose dice el otro brazo", "copia": "dos veces la misma mano", "salta": "cambia de color"}
PARECIDA = 0.25  # anchos de hombro
DOS_MANOS = 0.2  # fracción de cuadros con mano izquierda (sin limpiar) para contar la seña como de dos manos
ESCALA = 1000
ARTICULACIONES = (0, 11, 12, 13, 14, 15, 16, 23, 24)  # nariz, hombros, codos, muñecas y caderas de la pose
NORMAL, MOVIDA, REHECHA, QUITADA = 0, 1, 2, 3  # estado de una mano en un cuadro (ver la página)
TOPE = 5 * 1024 * 1024


def cargar(ruta):
    z = np.load(ruta, allow_pickle=True)
    return {k: z[k] for k in z.files}


def grupos(ev):
    """[(tipo, desde, hasta)]: cuadros seguidos (hueco de hasta un cuadro) con el mismo tipo son una confusión."""
    out = []
    for t in sorted({t for t, _, _ in ev}):
        cuadros = sorted({f for tt, f, _ in ev if tt == t})
        ini = prev = cuadros[0]
        for f in cuadros[1:]:
            if f - prev > 2:
                out.append((t, ini, prev))
                ini = f
            prev = f
        out.append((t, ini, prev))
    return sorted(out, key=lambda g: (g[1], g[0]))


def senales(cuerpo, manos, aspecto):
    """[(tipo, cuadro, ranura)] de las señales de confusión de una seña (ver arriba); ranura -1 si son las dos."""
    av = np.array([aspecto, 1.0])
    h = ex._ancho_de_hombros(cuerpo, av)
    fin = np.isfinite(manos[:, :, 0, 0])
    out = []
    for f in range(len(manos)):
        votos = [ex._brazo_segun_pose(cuerpo[f], manos[f, s], av, h) if fin[f, s] else None for s in (0, 1)]
        for s in (0, 1):
            if votos[s] == 1 - s:
                out.append(("contra_pose", f, s))
        if (fin[f].all() and set(votos) != {0, 1}
                and ex._dentro_de_la_otra(manos[f, 0], manos[f, 1], av, h) >= ex.DENTRO
                and ex._distancia_manos(manos[f, 0], manos[f, 1], av, h) < PARECIDA):
            out.append(("copia", f, -1))
        g = next((f - k for k in range(1, 4) if f - k >= 0 and fin[f - k].any()), None)
        for s in (0, 1):
            if not fin[f, s] or g is None:
                continue
            d = {r: ex._distancia_manos(manos[f, s], manos[g, r], av, h) for r in (0, 1) if fin[g, r]}
            if d.get(1 - s, 9) < PARECIDA and d.get(s, 9) > 2 * d[1 - s] and not (
                    fin[f, 1 - s] and ex._distancia_manos(manos[f, 1 - s], manos[g, 1 - s], av, h) < d[1 - s] * 1.5):
                out.append(("salta", f, s))
    return out


def fps_del_manifiesto(video):
    """Los cuadros por segundo que anota el manifiesto («626x360, 30 fps»), o 30."""
    m = re.search(r"(\d+(?:\.\d+)?)\s*fps", video.get("resolucion", ""))
    return float(m.group(1)) if m else 30.0


def tiempos(muestra, cuadros, fps_anotado, fps_de):
    """(t0, dt, fuente): el cuadro f de la seña es el del segundo t0 + f·dt del video, como lo lee extraer.procesar
    (un cuadro de cada round(fps / 15) dentro del tramo). Con el video a la mano, sus fps exactos («video»). Sin
    él, los del manifiesto, que van redondeados, o, si no dan los mismos cuadros, repartidos en el tramo
    («aproximado»): la página sigue funcionando, pero no cuadraría con el video."""
    t_inicio, t_fin = muestra.tramo
    video = Path(muestra.archivos[0])
    fps, fuente = fps_anotado, "aproximado"
    if video.exists():
        if video not in fps_de:
            import cv2
            fps_de[video] = cv2.VideoCapture(str(video)).get(cv2.CAP_PROP_FPS) or 30.0
        fps, fuente = fps_de[video], "video"
    paso = max(1, round(fps / ex.FPS_ITESO))
    indices = [i for i in range(math.ceil((t_inicio - 1e-6) * fps), math.floor((t_fin + 1e-6) * fps) + 1)
               if i % paso == 0]
    if len(indices) == cuadros:
        return indices[0] / fps, paso / fps, fuente
    if fuente == "video":
        raise ValueError(f"{muestra.ident}: el video da {len(indices)} cuadros en el tramo y los puntos tienen {cuadros}")
    return t_inicio, (t_fin - t_inicio) / max(1, cuadros - 1), "aproximado"


def _entero(x):
    return int(round(float(x) * ESCALA)) if np.isfinite(x) else None


def _resumen(manos):
    vista = np.isfinite(manos[:, :, 0, 0])
    r = lambda x: round(float(x.mean()), 4) if len(x) else 0.0
    return {"izq": r(vista[:, 0]), "der": r(vista[:, 1]), "las_dos": r(vista.all(1))}


def _confusiones(gs, nombres):
    return [{"tipo": nombres[t], "desde": int(a), "hasta": int(b)} for t, a, b in gs]


def datos_de_sena(muestra, versiones, cuerpo, aspecto, eventos, quedan, t0, dt):
    """El archivo de una seña: `versiones` es {clave: manos (F, 2, 21, 3)}; `cuerpo` y `eventos`, por base."""
    pool, manos_pool = {}, []

    def numero(mano):
        c = tuple(_entero(v) for v in mano[:, :2].ravel())
        if c not in pool:
            pool[c] = len(manos_pool)
            manos_pool.append(list(c))
        return pool[c]

    poses, pose_de = [], {}
    for base in BASES:
        cu = cuerpo[base]
        previa = next((k for k, b in enumerate(BASES[:BASES.index(base)])
                       if np.array_equal(cuerpo[b], cu, equal_nan=True)), None)
        if previa is not None:  # la pose no cambia con el acercamiento: se guarda una vez
            pose_de[base] = pose_de[BASES[previa]]
            continue
        pose_de[base] = len(poses)
        poses.append([[_entero(cu[f, j, d]) for j in ARTICULACIONES for d in (0, 1)] for f in range(len(cu))])

    salida = {}
    for clave, _, base, limpia in VERSIONES:
        mn, original, ev = versiones[clave], versiones[base], eventos[base]
        cambia, marca = {}, {}
        for t, f, _ in ev:
            cambia.setdefault(f, set()).add(MOTIVO[t])
        for t, f, _ in quedan[clave]:
            marca.setdefault(f, set()).add(SENAL[t])
        cuadros = []
        for f in range(len(mn)):
            fila = []
            for s in (0, 1):
                if not np.isfinite(mn[f, s, 0, 0]):
                    continue
                estado = NORMAL
                if limpia and not np.allclose(mn[f, s], original[f, s], equal_nan=True):
                    otra = np.isfinite(original[f, 1 - s, 0, 0]) and np.allclose(mn[f, s], original[f, 1 - s])
                    estado = MOVIDA if otra else REHECHA  # cambió de lado / se quedó la detección más completa
                fila.append([numero(mn[f, s]), s] + ([estado] if estado else []))
            if limpia:  # las detecciones que ya no están, para ver qué eran
                for s in (0, 1):
                    if np.isfinite(original[f, s, 0, 0]) and not any(
                            np.isfinite(mn[f, q, 0, 0]) and np.allclose(mn[f, q], original[f, s]) for q in (0, 1)):
                        motivos = sorted({MOTIVO[t] for t, g, _ in ev if g == f and t != "cambio"}) or ["copia"]
                        fila.append([numero(original[f, s]), s, QUITADA, ", ".join(motivos)])
            cuadros.append(fila)
        salida[clave] = {"pose": pose_de[base], "cuadros": cuadros,
                         "cambios": {str(f): sorted(m) for f, m in sorted(cambia.items())},
                         "quedan": {str(f): sorted(m) for f, m in sorted(marca.items())}}
    return {"ident": muestra.ident, "t0": round(t0, 4), "dt": round(dt, 6), "manos": manos_pool, "poses": poses,
            "versiones": salida}


def generar(archivos=None, manifiesto=ex.MANIFIESTO_CANAL, salida=SALIDA, carpeta_videos=ex.CARPETA_CANAL):
    """Escribe los datos de la página en `salida` y devuelve el índice. `archivos` es {clave de VERSIONES: .npz};
    los que falten, los de ARCHIVOS. Comprueba que cada versión limpia sea la limpieza de su base y que la base no
    esté ya limpia (la limpieza tiene que cambiar algo en alguna seña)."""
    archivos = {**ARCHIVOS, **(archivos or {})}
    z = {v: cargar(archivos[v]) for v, *_ in VERSIONES}
    indices = {v: {str(i): k for k, i in enumerate(zv["ident"])} for v, zv in z.items()}
    manifiesto_json = json.loads(Path(manifiesto).read_text(encoding="utf-8"))
    anotadas = {f"{v['id']}/{n:02d}": (v, s) for v in manifiesto_json["videos"] for n, s in enumerate(v["senas"])}
    salida = Path(salida)
    (salida / "senas").mkdir(parents=True, exist_ok=True)
    totales = {v: {"señales": 0, "señas_con_señales": 0} for v, *_ in VERSIONES}
    senas, archivos_sena, fps_de = [], {}, {}
    con_cambios = set()  # bases en las que la limpieza cambia alguna seña
    for m in ex.muestras_canal(manifiesto, Path(carpeta_videos)):
        faltan = [v for v in z if m.ident not in indices[v]]
        if faltan:
            raise ValueError(f"{m.ident} no está en {', '.join(str(archivos[v]) for v in faltan)}")
        tramo = {}
        for v, zv in z.items():
            i = indices[v][m.ident]
            tramo[v] = (i, *cortes(zv)[i])
        manos = {v: z[v]["manos"][a:b] for v, (_, a, b) in tramo.items()}
        cuerpo = {v: z[v]["cuerpo"][a:b] for v, (_, a, b) in tramo.items()}
        aspecto = float(z["antes"]["aspecto"][tramo["antes"][0]])
        if len({len(x) for x in manos.values()}) != 1:
            raise ValueError(f"{m.ident}: las versiones no tienen los mismos cuadros")
        eventos = {}
        for base in BASES:
            i, a, b = tramo[base]
            ev = []
            limpia, _ = ex.limpiar_confusiones(cuerpo[base], manos[base], z[base]["manos_3d"][a:b],
                                               float(z[base]["aspecto"][i]), m.manos_juntas, eventos=ev)
            if not np.array_equal(limpia, manos[base + "_limpia"], equal_nan=True):
                raise ValueError(f"{archivos[base + '_limpia']}: {m.ident} no es la limpieza de {archivos[base]}; "
                                 "vuelve a correr `extraer limpiar`")
            eventos[base] = ev
            if ev:
                con_cambios.add(base)
        quedan = {v: [] if m.manos_juntas else senales(cuerpo[v], manos[v], aspecto) for v in z}
        for v in z:
            totales[v]["señales"] += len(grupos(quedan[v])) if quedan[v] else 0
            totales[v]["señas_con_señales"] += bool(quedan[v])
        resumen = {v: _resumen(x) for v, x in manos.items()}
        dos_manos = max(resumen["antes"]["izq"], resumen["acercamiento"]["izq"]) >= DOS_MANOS
        if not dos_manos and not any(eventos.values()) and not any(quedan.values()):
            continue  # seña de una mano sin nada que limpiar ni señales
        video, anotada = anotadas[m.ident]
        t0, dt, fuente = tiempos(m, len(manos["antes"]), fps_del_manifiesto(video), fps_de)
        archivo = f"senas/{m.ident.replace('/', '_')}.json"
        archivos_sena[archivo] = datos_de_sena(m, manos, cuerpo, aspecto, eventos, quedan, t0, dt)
        senas.append({
            "ident": m.ident, "video": video["id"], "glosa": m.clase, "texto": anotada.get("texto", m.clase),
            "t_inicio": m.tramo[0], "t_fin": m.tramo[1], "nota": anotada.get("nota", ""),
            "tapar": [list(c) for c in m.tapar], "manos_juntas": m.manos_juntas, "dos_manos": bool(dos_manos),
            "aspecto": round(aspecto, 4), "cuadros": len(manos["antes"]), "tiempo": fuente, "archivo": archivo,
            "resumen": resumen,
            "confusiones": {b: _confusiones(grupos(eventos[b]), MOTIVO) if eventos[b] else [] for b in BASES},
            "quedan": {v: _confusiones(grupos(quedan[v]), SENAL) if quedan[v] else [] for v in z}})
    for base in BASES:  # limpiar dos veces no cambia nada: con una base ya limpia todo saldría «sin cambios»
        if base not in con_cambios:
            raise ValueError(f"{archivos[base]}: la limpieza no cambia ninguna seña, así que ya está limpio; la base "
                             "es la extracción con `extraer canal --sin-limpieza`")
    # Primero las señas con señales que quedan después de limpiar, luego las que la limpieza cambia más.
    senas.sort(key=lambda s: (-len(s["quedan"]["acercamiento_limpia"]) - len(s["quedan"]["antes_limpia"]),
                              -len(s["confusiones"]["acercamiento"]), -len(s["confusiones"]["antes"]), s["glosa"]))
    indice = {"versiones": [{"clave": v, "nombre": n, "base": b, "limpia": lim} for v, n, b, lim in VERSIONES],
              "elegida": POR_OMISION, "escala": ESCALA, "articulaciones": list(ARTICULACIONES),
              "estados": {"movida": MOVIDA, "rehecha": REHECHA, "quitada": QUITADA},
              "totales": totales, "senas": senas}
    escritos = {"indice.json": indice, **archivos_sena}
    for viejo in (salida / "senas").glob("*.json"):  # señas que ya no salen
        if f"senas/{viejo.name}" not in escritos:
            viejo.unlink()
    for nombre, contenido in escritos.items():
        ruta = salida / nombre
        ruta.write_text(json.dumps(contenido, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        if ruta.stat().st_size >= TOPE:
            raise ValueError(f"{ruta} pesa {ruta.stat().st_size / 2**20:.1f} MB; el máximo es 5 MB")
    return indice


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for v, nombre, *_ in VERSIONES:
        ap.add_argument(f"--{v.replace('_', '-')}", type=Path, default=ARCHIVOS[v], help=f"«{nombre}»")
    ap.add_argument("--manifiesto", type=Path, default=ex.MANIFIESTO_CANAL)
    ap.add_argument("--videos", type=Path, default=ex.CARPETA_CANAL,
                    help="carpeta de los videos (solo para leer sus cuadros por segundo; si no están, se aproximan)")
    ap.add_argument("--salida", type=Path, default=SALIDA)
    args = ap.parse_args(argv)
    indice = generar({v: getattr(args, v) for v, *_ in VERSIONES}, args.manifiesto, args.salida, args.videos)
    senas = indice["senas"]
    for base in BASES:
        n = [len(s["confusiones"][base]) for s in senas]
        print(f"{base}: la limpieza cambia {sum(n)} grupos en {sum(x > 0 for x in n)} señas")
    for v, *_ in VERSIONES:
        t = indice["totales"][v]
        print(f"señales que quedan en {v}: {t['señales']} grupos en {t['señas_con_señales']} señas")
    aproximadas = sum(s["tiempo"] == "aproximado" for s in senas)
    print(f"señas en la página: {len(senas)} ({sum(s['dos_manos'] for s in senas)} de dos manos)"
          + (f"; {aproximadas} con tiempos aproximados (sin su video)" if aproximadas else ""))
    pesos = sorted((p.stat().st_size, p) for p in Path(args.salida).rglob("*.json"))
    print(f"escrito {args.salida}: {len(pesos)} archivos, {sum(t for t, _ in pesos) / 2**20:.2f} MB en total, "
          f"el mayor {pesos[-1][0] / 2**10:.0f} KB ({pesos[-1][1].name})")


if __name__ == "__main__":
    main()
