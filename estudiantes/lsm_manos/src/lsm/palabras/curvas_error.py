"""Curvas de error de la red de la página, solo con entrenamiento y validación (nada de prueba).

Son los dos diagnósticos del curso: el error contra la época (unidad 10.1.5) y la curva de aprendizaje
(error contra el número de señas de entrenamiento, definición 9.3.3.2).

- Entrenamiento: UAEMex 01–09 (3 extracciones) e ITESO, como el modelo publicado; con --con-cicese,
  también el CICESE (la receta que pasó en P14).
- Validación: las sesiones de T5 de p1 y p2 (datos/secuencias_t5_validacion.npz, 220 señas).
- Prueba: NO se carga nada de prueba. preparar() quita uaemex-10 y 11, y la sesión p4 no se abre.

Mismo armado que p14_cicese.datos_webcam, así que la última época reproduce su caché
(datos/p14_cache/{base,cicese}/webcam.npz); resumir() lo comprueba. Cada miembro del ensamble
(6 GRU, 3 TCN y la lineal de modelos.MIEMBROS_PAGINA) se entrena por separado como lo hace
ModeloExtracciones(ModeloEnsamble(...)) y se anota al final de cada época; como el ensamble es
softmax(Σ w log P), recombinar los miembros con sus pesos da la red completa en cada época. La curva
de aprendizaje vuelve a entrenar con 50 %, 25 % y 10 % de las señas (muestra estratificada por
dataset y glosa).

Uso (desde estudiantes/lsm_manos; la carpeta de caché va fuera de Git, cada corrida pesa ~0.75 GB):
    PYTHONPATH=src python -m lsm.palabras.curvas_error entrenar <carpeta> [--con-cicese] [--procesos 3]
    PYTHONPATH=src python -m lsm.palabras.curvas_error resumir <carpeta> [--con-cicese]
    PYTHONPATH=src python -m lsm.palabras.curvas_error publicar <carpeta sin cicese> <carpeta con cicese>
«publicar» escribe resultados/curvas_error.json y resultados/curvas_error.svg.
"""

import argparse
import json
import math
import pickle
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import cache
from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np

FRACCIONES = (1.0, 0.5, 0.25, 0.1)
N_EVAL_ENTRENAMIENTO = 1000
RESULTADOS = Path(__file__).resolve().parents[3] / "resultados"


def miembros():
    from lsm.palabras import modelos as M
    lista = [("gru", i) for i in range(len(M.GRUS_PAGINA))] + [("tcn", i) for i in range(len(M.TCNS_PAGINA))]
    lista.append(("lineal", 0))
    pesos = [w for _, w in M.MIEMBROS_PAGINA]
    assert len(pesos) == len(lista)
    return lista, pesos


@cache
def datos(con_cicese=False):
    from lsm.palabras.experimentos.p14_cicese import datos_webcam, sesiones_de_validacion
    X, y, quien, dataset, ident, glosas = datos_webcam()
    entrena = np.isin(dataset, ["uaemex", "iteso"] + (["cicese"] if con_cicese else []))
    validacion = np.isin(ident.astype(str), list(sesiones_de_validacion())) & (dataset == "propio")
    personas = set(quien.astype(str))
    assert not personas & {"uaemex-10", "uaemex-11"}, "se coló una persona de prueba"
    assert set(quien[validacion].astype(str)) == {"propio-p1", "propio-p2"}
    assert not any("p4" in p for p in personas), "se coló la sesión de prueba p4"
    return X, y, quien, dataset, entrena, validacion, glosas


def filas_de_entrenamiento(fraccion, con_cicese=False):
    """Índices de entrenamiento: todos, o una muestra estratificada por (dataset, glosa)."""
    _, y, _, dataset, entrena, _, _ = datos(con_cicese)
    filas = np.flatnonzero(entrena)
    if fraccion >= 1:
        return filas
    rng = np.random.default_rng(12345)
    elegidas = []
    for clave in sorted(set(zip(dataset[filas], y[filas]))):
        grupo = filas[(dataset[filas] == clave[0]) & (y[filas] == clave[1])]
        elegidas += list(rng.choice(grupo, size=math.ceil(fraccion * len(grupo)), replace=False))
    return np.sort(np.array(elegidas))


def conjuntos_de_evaluacion(filas, validacion):
    """Entrenamiento (muestra fija de lo que se entrenó, sin aumento) y validación."""
    rng = np.random.default_rng(777)
    muestra = np.sort(rng.choice(filas, size=min(N_EVAL_ENTRENAMIENTO, len(filas)), replace=False))
    return {"entrenamiento": muestra, "validacion": np.flatnonzero(validacion)}


def log_p_extracciones(modelo, X4):
    """Como ModeloExtracciones.probabilidades, en logaritmo: promedio de log P sobre las extracciones."""
    from lsm.palabras import modelos as M
    E = X4.shape[1]
    return np.log(M.combinar([modelo.probabilidades(X4[:, e]) for e in range(E)], [1 / E] * E)).astype(np.float32)


def ajustar_tcn_con_curva(modelo, X, y, K, al_terminar_epoca):
    """Copia exacta de ModeloTCN.ajustar que avisa al final de cada época con los pesos que tendría el
    modelo si se detuviera ahí (el promedio SWA cuando ya empezó)."""
    from lsm.palabras import modelos as M
    from redneuronal import convolucional, recurrente
    c = modelo.config
    modelo.estandar = M.Estandar.ajustar(modelo.entrada(X))
    p = convolucional.tcn_inicial(modelo.estandar.media.size, c.oculta, K, c.semilla)
    rng = np.random.default_rng(c.semilla)
    opt = recurrente.Adam(eta=c.eta)
    Y = np.eye(K)[:, y]
    promedio, n_promedio = None, 0
    for epoca in range(c.epocas):
        aumentada = M.aumentar(X, rng, c.apagar, corrimiento=c.corrimiento, tapar=c.tapar)
        Xe = np.transpose(modelo.estandar(modelo.entrada(aumentada)), (1, 2, 0))
        orden = rng.permutation(len(y))
        for i in range(0, len(y), c.lote):
            idx = orden[i:i + c.lote]
            mascara = None
            if c.abandono:
                mascara = (rng.random((2 * c.oculta, len(idx))) >= c.abandono) / (1 - c.abandono)
            _, g = convolucional.gradiente(p, Xe[:, :, idx], Y[:, idx], c.mu, mascara)
            opt.paso(p, g)
        if 0 <= c.swa_desde <= epoca:
            n_promedio += 1
            promedio = {k: v.copy() for k, v in p.items()} if promedio is None else {
                k: promedio[k] + (p[k] - promedio[k]) / n_promedio for k in p}
        modelo.p = promedio if promedio is not None else p
        al_terminar_epoca(epoca, modelo)
    modelo.p = promedio if promedio is not None else p
    return modelo


def entrenar_miembro(tarea):
    from lsm.palabras import modelos as M
    fraccion, tipo, i, carpeta, con_cicese = tarea
    salida = Path(carpeta) / f"f{fraccion}_{tipo}{i}.npz"
    if salida.exists():
        return str(salida), 0.0
    inicio = time.time()
    X, y, quien, _, _, validacion, glosas = datos(con_cicese)
    K = len(glosas)
    filas = filas_de_entrenamiento(fraccion, con_cicese)
    evaluar = conjuntos_de_evaluacion(filas, validacion)
    Xf = X[filas]
    E = Xf.shape[1]
    plano = np.concatenate([Xf[:, e] for e in range(E)])  # igual que ModeloExtracciones.ajustar
    y_plano, quien_plano = np.tile(y[filas], E), np.tile(quien[filas], E)
    curva = {nombre: [] for nombre in evaluar}

    def anotar(epoca, modelo):
        for nombre, idx in evaluar.items():
            curva[nombre].append(log_p_extracciones(modelo, X[idx]))

    if tipo == "gru":
        modelo = M.GRUS_PAGINA[i]().ajustar(plano, y_plano, K, al_terminar_epoca=anotar, persona=quien_plano)
    elif tipo == "tcn":
        modelo = ajustar_tcn_con_curva(M.TCNS_PAGINA[i](), plano, y_plano, K, anotar)
    else:  # la lineal no tiene épocas: se anota una sola vez
        modelo = M.MIEMBROS_PAGINA[-1][0]().ajustar(plano, y_plano, K, persona=quien_plano)
        anotar(0, modelo)
    if fraccion >= 1:  # el miembro final, para reusarlo sin volver a entrenar
        (Path(carpeta) / f"miembro_{tipo}{i}.pkl").write_bytes(pickle.dumps(modelo))
    np.savez_compressed(salida, **{f"logp_{n}": np.stack(v) for n, v in curva.items()},
                        **{f"idx_{n}": idx for n, idx in evaluar.items()}, y=y, n_filas=len(filas))
    return str(salida), time.time() - inicio


def entrenar(carpeta, procesos, con_cicese=False):
    Path(carpeta).mkdir(parents=True, exist_ok=True)
    lista, _ = miembros()
    tareas = [(f, t, i, str(carpeta), con_cicese) for f in FRACCIONES for t, i in lista]
    pendientes = [t for t in tareas if not (Path(carpeta) / f"f{t[0]}_{t[1]}{t[2]}.npz").exists()]
    print(f"{len(pendientes)} de {len(tareas)} miembros por entrenar", flush=True)
    with ProcessPoolExecutor(procesos) as ejecutor:
        futuros = {ejecutor.submit(entrenar_miembro, t): t for t in pendientes}
        for futuro in as_completed(futuros):
            ruta, segundos = futuro.result()
            print(f"listo {ruta} en {segundos:.0f} s", flush=True)


def softmax_filas(logp):
    z = logp - logp.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


def metricas(logp, y):
    """Error (1 − top-1) y entropía cruzada media."""
    P = softmax_filas(np.asarray(logp, dtype=np.float64))
    correcta = np.maximum(P[np.arange(len(y)), y], np.finfo(float).tiny)
    return {"error": float(np.mean(P.argmax(1) != y)), "perdida": float(-np.mean(np.log(correcta)))}


def combinar_por_epoca(cargados, nombre, epoca):
    """Log P (sin normalizar) de la red completa en una época; la lineal vale igual en todas."""
    return sum(w * c[f"logp_{nombre}"][min(epoca, c[f"logp_{nombre}"].shape[0] - 1)] for _, _, w, c in cargados)


def resumir(carpeta, con_cicese=False):
    carpeta = Path(carpeta)
    lista, pesos = miembros()
    resultado = {"que_es": __doc__.split("\n\n")[0], "con_cicese": con_cicese, "por_fraccion": {}}
    for fraccion in FRACCIONES:
        rutas = [carpeta / f"f{fraccion}_{t}{i}.npz" for t, i in lista]
        if not all(r.exists() for r in rutas):
            print(f"fracción {fraccion}: faltan miembros, se salta")
            continue
        cargados = [(t, i, w, dict(np.load(r))) for (t, i), w, r in zip(lista, pesos, rutas)]
        y = cargados[0][3]["y"]
        epocas = max(c["logp_validacion"].shape[0] for *_, c in cargados)
        por_epoca = {}
        for nombre in ("entrenamiento", "validacion"):
            yy = y[cargados[0][3][f"idx_{nombre}"]]
            por_epoca[nombre] = [metricas(combinar_por_epoca(cargados, nombre, e), yy) for e in range(epocas)]
            por_epoca[f"miembros_{nombre}"] = {
                f"{t}{i}": [metricas(c[f"logp_{nombre}"][e], yy)["error"] for e in range(c[f"logp_{nombre}"].shape[0])]
                for t, i, _, c in cargados}
        resultado["por_fraccion"][str(fraccion)] = {"senas_de_entrenamiento": int(cargados[0][3]["n_filas"]),
                                                    "por_epoca": por_epoca}
        cache_p14 = Path(f"datos/p14_cache/{'cicese' if con_cicese else 'base'}/webcam.npz")
        if fraccion == 1.0 and cache_p14.exists():
            P = softmax_filas(combinar_por_epoca(cargados, "validacion", epocas - 1).astype(np.float64))
            P14 = np.load(cache_p14)["P"]
            resultado["comprobacion_p14"] = {"archivo": str(cache_p14),
                                             "misma_glosa_elegida": float(np.mean(P.argmax(1) == P14.argmax(1))),
                                             "max_diferencia_probabilidad": float(np.abs(P - P14).max())}
            print("comprobación contra P14:", resultado["comprobacion_p14"])
    (carpeta / "curvas.json").write_text(json.dumps(resultado, indent=1, ensure_ascii=False), encoding="utf-8")
    for f, r in resultado["por_fraccion"].items():
        e, v = r["por_epoca"]["entrenamiento"][-1], r["por_epoca"]["validacion"][-1]
        print(f"fracción {f} ({r['senas_de_entrenamiento']} señas): entrenamiento error {e['error']:.3f} "
              f"pérdida {e['perdida']:.3f} | validación error {v['error']:.3f} pérdida {v['perdida']:.3f}")
    return resultado


# --- Gráfica (SVG a mano, como resumir_resultados.py: no hace falta matplotlib) ---

AZUL, NARANJA, GRIS, TINTA = "#2a6fdb", "#e8743b", "#9a9a9a", "#333333"


def _panel(x0, y0, ancho, alto, titulo, series, x_log, x_marcas, y_max, y_marcas, x_texto, y_texto, azar=None):
    """Un panel de líneas. series: [(etiqueta, xs, ys, color, punteada)]."""
    todas = [x for _, xs, _, _, _ in series for x in xs]
    a, b = min(todas), max(todas)
    f = (lambda v: math.log10(v)) if x_log else (lambda v: v)
    margen = 0.03 * (f(b) - f(a))

    def px(v):
        return x0 + (f(v) - f(a) + margen) / (f(b) - f(a) + 2 * margen) * ancho

    def py(v):
        return y0 + alto - v / y_max * alto

    p = [f'<text x="{x0 + ancho / 2:.1f}" y="{y0 - 14}" class="titulo" text-anchor="middle">{escape(titulo)}</text>',
         f'<rect x="{x0}" y="{y0}" width="{ancho}" height="{alto}" fill="none" stroke="{TINTA}" stroke-width="1"/>']
    for v in y_marcas:
        p.append(f'<line x1="{x0}" y1="{py(v):.1f}" x2="{x0 + ancho}" y2="{py(v):.1f}" stroke="#e4e4e4"/>')
        p.append(f'<text x="{x0 - 6}" y="{py(v) + 4:.1f}" class="marca" text-anchor="end">{v:g}</text>')
    for v in x_marcas:
        p.append(f'<line x1="{px(v):.1f}" y1="{y0}" x2="{px(v):.1f}" y2="{y0 + alto}" stroke="#eeeeee"/>')
        p.append(f'<text x="{px(v):.1f}" y="{y0 + alto + 16}" class="marca" text-anchor="middle">{v:g}</text>')
    if azar is not None:
        p.append(f'<line x1="{x0}" y1="{py(azar):.1f}" x2="{x0 + ancho}" y2="{py(azar):.1f}" stroke="{GRIS}" '
                 f'stroke-dasharray="2 3"/>')
        p.append(f'<text x="{x0 + ancho - 6}" y="{py(azar) - 5:.1f}" class="nota" text-anchor="end">adivinar al azar</text>')
    for etiqueta, xs, ys, color, punteada in series:
        puntos = " ".join(f"{px(x):.1f},{py(v):.1f}" for x, v in zip(xs, ys))
        estilo = ' stroke-dasharray="7 4" opacity="0.6"' if punteada else ""
        p.append(f'<polyline points="{puntos}" fill="none" stroke="{color}" stroke-width="2.4"{estilo}/>')
        for x, v in zip(xs, ys):
            p.append(f'<circle cx="{px(x):.1f}" cy="{py(v):.1f}" r="2.6" fill="{color}"{" opacity=\"0.6\"" if punteada else ""}/>')
    p.append(f'<text x="{x0 + ancho / 2:.1f}" y="{y0 + alto + 36}" class="eje" text-anchor="middle">{escape(x_texto)}</text>')
    p.append(f'<text transform="translate({x0 - 40} {y0 + alto / 2:.1f}) rotate(-90)" class="eje" '
             f'text-anchor="middle">{escape(y_texto)}</text>')
    return p


def grafica(sin_cicese, con_cicese, K=280):
    """SVG con tres paneles: error contra época, pérdida contra época y curva de aprendizaje."""
    corridas = [("sin CICESE (la de hoy)", sin_cicese, True), ("con CICESE", con_cicese, False)]
    error, perdida, aprendizaje = [], [], []
    y_max_perdida = 0.0
    for etiqueta, r, punteada in corridas:
        completo = r["por_fraccion"]["1.0"]["por_epoca"]
        epocas = list(range(1, len(completo["validacion"]) + 1))
        fr = sorted(r["por_fraccion"].values(), key=lambda v: v["senas_de_entrenamiento"])
        n = [v["senas_de_entrenamiento"] for v in fr]
        for nombre, color, texto in (("entrenamiento", AZUL, "Train"), ("validacion", NARANJA, "Validation")):
            error.append((f"{texto}, {etiqueta}", epocas, [x["error"] for x in completo[nombre]], color, punteada))
            perdida.append((f"{texto}, {etiqueta}", epocas, [x["perdida"] for x in completo[nombre]], color, punteada))
            aprendizaje.append((f"{texto}, {etiqueta}", n, [v["por_epoca"][nombre][-1]["error"] for v in fr],
                                color, punteada))
            y_max_perdida = max(y_max_perdida, *[x["perdida"] for x in completo[nombre]])
    y_max_perdida = math.ceil(y_max_perdida)
    ancho, alto, sep, x0, y0 = 400, 300, 90, 70, 60
    total_ancho, total_alto = x0 + 3 * ancho + 2 * sep + 20, y0 + alto + 150
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{total_ancho}" height="{total_alto}" '
         f'viewBox="0 0 {total_ancho} {total_alto}" font-family="Helvetica, Arial, sans-serif">',
         "<style>.titulo{font-size:15px;fill:#222}.marca{font-size:11px;fill:#555}.eje{font-size:12px;fill:#333}"
         ".nota{font-size:10px;fill:#888}.leyenda{font-size:12px;fill:#333}</style>",
         f'<rect width="{total_ancho}" height="{total_alto}" fill="white"/>']
    p += _panel(x0, y0, ancho, alto, "Error contra época (red completa)", error, False, [1, 5, 10, 15, 20], 1.0,
                [0, 0.2, 0.4, 0.6, 0.8, 1.0], "Época", "Error (fracción de señas mal reconocidas)", azar=1 - 1 / K)
    p += _panel(x0 + ancho + sep, y0, ancho, alto, "Pérdida (entropía cruzada) contra época", perdida, False,
                [1, 5, 10, 15, 20], y_max_perdida, list(range(0, y_max_perdida + 1)), "Época", "Pérdida")
    p += _panel(x0 + 2 * (ancho + sep), y0, ancho, alto, "Curva de aprendizaje", aprendizaje, True,
                [500, 1000, 2000, 4000], 1.0, [0, 0.2, 0.4, 0.6, 0.8, 1.0], "Señas de train (escala logarítmica)",
                "Error al final del entrenamiento", azar=1 - 1 / K)
    ly = y0 + alto + 62
    for k, (etiqueta, _, _, color, punteada) in enumerate(error):
        lx = x0 + (k % 2) * 330
        yy = ly + (k // 2) * 20
        estilo = ' stroke-dasharray="7 4" opacity="0.6"' if punteada else ""
        p.append(f'<line x1="{lx}" y1="{yy - 4}" x2="{lx + 30}" y2="{yy - 4}" stroke="{color}" stroke-width="2.4"{estilo}/>')
        p.append(f'<text x="{lx + 38}" y="{yy}" class="leyenda">{escape(etiqueta)}</text>')
    p.append(f'<text x="{x0}" y="{total_alto - 14}" class="nota">Validation: webcam de p1 y p2 (T5, 220 señas). '
             "Nada de la prueba final. Punteada: red publicada hoy; continua: la misma receta con el CICESE.</text>")
    return "\n".join(p + ["</svg>", ""])


def publicar(carpeta_sin, carpeta_con, resultados=RESULTADOS):
    sin_cicese = json.loads((Path(carpeta_sin) / "curvas.json").read_text(encoding="utf-8"))
    con_cicese = json.loads((Path(carpeta_con) / "curvas.json").read_text(encoding="utf-8"))
    resumen = {}
    for nombre, r in (("sin_cicese", sin_cicese), ("con_cicese", con_cicese)):
        final = r["por_fraccion"]["1.0"]["por_epoca"]
        resumen[nombre] = {
            "error_final": {k: round(final[k][-1]["error"], 4) for k in ("entrenamiento", "validacion")},
            "perdida_final": {k: round(final[k][-1]["perdida"], 4) for k in ("entrenamiento", "validacion")},
            "top1_validacion": round(1 - final["validacion"][-1]["error"], 4),
            "curva_de_aprendizaje": {str(v["senas_de_entrenamiento"]): round(v["por_epoca"]["validacion"][-1]["error"], 4)
                                     for v in r["por_fraccion"].values()},
        }
    salida = {"que_es": __doc__.split("\n\n")[0], "datos": "Entrenamiento: UAEMex 01–09 e ITESO (+ CICESE en "
              "con_cicese). Validación: T5 de p1 y p2 (220 señas). Nada de la prueba final.",
              "resumen": resumen, "sin_cicese": sin_cicese, "con_cicese": con_cicese}
    Path(resultados).mkdir(parents=True, exist_ok=True)
    (Path(resultados) / "curvas_error.json").write_text(json.dumps(salida, indent=1, ensure_ascii=False) + "\n",
                                                       encoding="utf-8")
    (Path(resultados) / "curvas_error.svg").write_text(grafica(sin_cicese, con_cicese), encoding="utf-8")
    print("escritos resultados/curvas_error.json y resultados/curvas_error.svg")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("orden", choices=["entrenar", "resumir", "publicar"])
    ap.add_argument("carpetas", nargs="+")
    ap.add_argument("--procesos", type=int, default=3)
    ap.add_argument("--con-cicese", action="store_true")
    a = ap.parse_args()
    if a.orden == "entrenar":
        entrenar(a.carpetas[0], a.procesos, a.con_cicese)
    elif a.orden == "resumir":
        resumir(a.carpetas[0], a.con_cicese)
    else:
        publicar(*a.carpetas[:2])
