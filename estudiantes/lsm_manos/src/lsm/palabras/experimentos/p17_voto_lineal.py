"""P17 · ¿Cuánto voto le damos a la parte lineal del ensamble de la página?

Contexto: en las curvas de error de la red publicada (UAEMex 01–09 e ITESO), la cabeza lineal tiene un
tercio del voto pero, sola, no atina ninguna seña de la validación de T5, mientras que cada GRU y cada
TCN solas fallan entre 77 % y 85 % (el ensamble, 82.7 %). Aquí se prueba si quitarle voto ayuda, con la
receta que va a quedar en la página: la de hoy, entrenada también con el CICESE (P14).

DATOS DE VALIDACIÓN Y DE PRUEBA:
- Validación (decide), 7 personas: las sesiones de T5 de p1 y p2 (datos/secuencias_t5_validacion.npz:
  11 glosas, 220 señas) y el corpus de 22 señas (Zenodo 23744039, CC BY 4.0; docs/DATOS.md):
  c22_01 a c22_05, 9 glosas nuestras, 687 señas. T5 ya decidió P14 y P15; el corpus decide aquí por
  primera vez.
- Prueba final (NO se usa aquí): la sesión p4 de Alexis y uaemex-10 y 11 (B1), hasta que el modelo
  quede congelado al final del proyecto.

PROTOCOLO (fijado el 2026-12-07 antes de ver ningún número y aprobado por Nadia; no se cambia después):
- Dos experimentos, cada uno contra «actual» por separado: (1) sin lineal y (2) la lineal con la mitad
  del voto.
- Modelo: la receta de la página entrenada con el CICESE (UAEMex 01–09 con 3 extracciones, ITESO y
  CICESE), que es la que se va a publicar. Pesos (bloque GRU, bloque TCN, lineal), iguales dentro de
  cada bloque:
      actual       1/3    1/3    1/3
      sin_lineal   1/2    1/2    0
      mitad        5/12   5/12   1/6
  No se reentrena: el ensamble es softmax(Σ w log P) (modelos.combinar), así que las variantes vuelven
  a pesar los mismos miembros entrenados.
- Validación, 7 personas: T5 de p1 y p2 (220 señas) y el corpus c22_01 a c22_05 (687 señas). Medida:
  top-1 entre todas las glosas de cada persona, y luego el promedio simple de las 7 personas (cada
  persona pesa lo mismo).
- Una variante PASA solo si se cumplen las 4:
  (1) el promedio de las 7 personas sube al menos MEJORA (0.02) contra actual;
  (2) ninguna persona baja más de CAIDA_MAXIMA_PERSONA (0.03);
  (3) la prueba de signos permutados sobre las celdas persona × glosa (comun.prueba_por_celdas) da
      p < P_MAXIMA (0.025 = 0.05 / 2 variantes);
  (4) guarda de UAEMex: en los pliegues uaemex-01 a 06, entrenados exactamente como la guarda «cicese»
      de P14 (_pliegue / datos_guarda: cada uno con las otras personas de UAEMex 01–09 y el CICESE),
      el top-1 medio no baja más de TOLERANCIA_UAEMEX (0.01).
- Si pasan las dos: la de mayor promedio de las 7 personas; si difieren en menos de EMPATE (0.005),
  sin_lineal (es más simple). Si ninguna pasa: el modelo se queda como está y se reporta «no se
  demostró que ayude».
- La prueba final no se toca: ni la sesión p4 ni uaemex-10 y 11.

Implementación (no cambia las reglas):
- Cada miembro (6 GRU, 3 TCN y la lineal de modelos.MIEMBROS_PAGINA) se entrena por separado como lo
  hace ModeloExtracciones(ModeloEnsamble(...)): las 3 extracciones juntas como más datos, con y y la
  persona repetidas. Se guarda, por miembro, log P promediado sobre las 3 extracciones; como el
  ensamble es softmax(Σ w log P), recombinar esas salidas con los pesos de «actual» es exactamente el
  modelo de la página. Antes de decidir se comprueba que «actual» reproduce lo guardado por P14
  (datos/p14_cache/cicese: webcam.npz en T5 y uaemex-01…06.npz en la guarda).
- El corpus se carga igual que las sesiones propias (una extracción, repetida) y sus glosas se indexan
  con la lista de 280 de la red de webcam.

Uso (desde estudiantes/lsm_manos, PYTHONPATH=src):
    python -m lsm.palabras.experimentos.p17_voto_lineal importar <carpeta con miembro_*.pkl>   # opcional
    python -m lsm.palabras.experimentos.p17_voto_lineal entrenar [--procesos 2]   # ~3 h la guarda
    python -m lsm.palabras.experimentos.p17_voto_lineal decidir
"""

import argparse
import pickle
import time
from pathlib import Path

import numpy as np

from .. import modelos as M
from ..modelos import combinar, softmax_filas
from . import validacion
from .comun import entrenar_en_procesos, guardar_clave, log_seguro, preparar, prueba_por_celdas
from .p9_confirmacion import SELECCION
from .p14_cicese import CACHE as CACHE_P14
from .p14_cicese import WEBCAM, datos_guarda, datos_webcam, sesiones_de_validacion

VARIANTES = {  # (bloque GRU, bloque TCN, lineal)
    "actual": (1 / 3, 1 / 3, 1 / 3),
    "sin_lineal": (1 / 2, 1 / 2, 0.0),
    "mitad": (5 / 12, 5 / 12, 1 / 6),
}
CANDIDATAS = ("sin_lineal", "mitad")
MEJORA = 0.02
CAIDA_MAXIMA_PERSONA = 0.03
P_MAXIMA = 0.05 / len(CANDIDATAS)
TOLERANCIA_UAEMEX = 0.01
EMPATE = 0.005
PREFERIDA_EN_EMPATE = "sin_lineal"
PERSONAS_T5 = ("p1", "p2")
PERSONAS_CORPUS = ("c22_01", "c22_02", "c22_03", "c22_04", "c22_05")
CACHE = Path("datos/p17_cache")
SALIDA = Path("resultados/p17_voto_lineal.json")
PROCESOS = 2
MIEMBROS = ([("gru", i) for i in range(len(M.GRUS_PAGINA))] + [("tcn", i) for i in range(len(M.TCNS_PAGINA))]
            + [("lineal", 0)])
DURACION = {"gru": 0, "tcn": 1, "lineal": 2}  # para lanzar primero los más tardados


def fabrica(tipo, i):
    return {"gru": M.GRUS_PAGINA, "tcn": M.TCNS_PAGINA}[tipo][i] if tipo != "lineal" else M.MIEMBROS_PAGINA[-1][0]


def pesos(variante):
    """Pesos por miembro, en el orden de MIEMBROS (= el de modelos.MIEMBROS_PAGINA)."""
    g, c, lineal = VARIANTES[variante]
    return [{"gru": g / len(M.GRUS_PAGINA), "tcn": c / len(M.TCNS_PAGINA), "lineal": lineal}[t] for t, _ in MIEMBROS]


def comprobar_receta():
    """Los miembros y los pesos de «actual» son exactamente los de la página."""
    assert [f for f, _ in M.MIEMBROS_PAGINA] == [fabrica(t, i) for t, i in MIEMBROS]
    assert np.allclose(pesos("actual"), [w for _, w in M.MIEMBROS_PAGINA])
    assert all(abs(sum(pesos(v)) - 1) < 1e-12 for v in VARIANTES)


def ajustar_miembro(tipo, i, X, y, K, persona):
    """Como ModeloExtracciones(ModeloEnsamble(...)).ajustar, para un solo miembro: las extracciones
    juntas como más datos, con y y la persona repetidas."""
    E = X.shape[1]
    plano = np.concatenate([X[:, e] for e in range(E)])
    return fabrica(tipo, i)().ajustar(plano, np.tile(y, E), K, persona=np.tile(persona, E))


def log_p(modelo, X):
    """log P del miembro con las extracciones promediadas como ModeloExtracciones.probabilidades."""
    E = X.shape[1]
    return log_seguro(combinar([modelo.probabilidades(X[:, e]) for e in range(E)], [1 / E] * E)).astype(np.float32)


def recombinar(logps, w):
    """softmax(Σ w log P): el ensamble con otros pesos (los miembros con peso 0 no entran)."""
    return softmax_filas(sum(wi * lp.astype(np.float64) for lp, wi in zip(logps, w) if wi > 0))


# ---------------------------------------------------------------- entrenamiento

def archivo_guarda(pliegue, tipo, i):
    return CACHE / "guarda" / f"{pliegue}_{tipo}{i}.npz"


def archivo_webcam(tipo, i):
    return CACHE / WEBCAM / f"{tipo}{i}.npz"


def _miembro(tarea):
    """Un miembro: en la red de webcam (se guarda el modelo entero) o en un pliegue de la guarda (se
    guarda su log P en la persona que se deja fuera), entrenado como P14 «cicese»."""
    pliegue, tipo, i = tarea
    inicio = time.time()
    if pliegue == WEBCAM:
        X, y, quien, dataset, _, glosas = datos_webcam()
        entrena = np.isin(dataset, ["uaemex", "iteso", "cicese"])
        m = ajustar_miembro(tipo, i, X[entrena], y[entrena], len(glosas), quien[entrena])
        salida = {"modelo": np.frombuffer(pickle.dumps(m), dtype=np.uint8)}
        return archivo_webcam(tipo, i), salida, time.time() - inicio
    X, y, quien, dataset = datos_guarda()
    fuera = (dataset == "uaemex") & (quien == pliegue)
    entrena = (dataset == "uaemex") & ~fuera | (dataset == "cicese")
    m = ajustar_miembro(tipo, i, X[entrena], y[entrena], int(y.max()) + 1, quien[entrena])
    return archivo_guarda(pliegue, tipo, i), {"logp": log_p(m, X[fuera]), "y": y[fuera]}, time.time() - inicio


def tareas():
    t = [(WEBCAM, tipo, i) for tipo, i in MIEMBROS if not archivo_webcam(tipo, i).exists()]
    t += [(p, tipo, i) for p in SELECCION for tipo, i in MIEMBROS if not archivo_guarda(p, tipo, i).exists()]
    return sorted(t, key=lambda x: DURACION[x[1]])


def entrenar(procesos=PROCESOS):
    comprobar_receta()
    entrenar_en_procesos(_miembro, tareas(), procesos)


def importar_webcam(carpeta):
    """Usa miembros de la red de webcam ya entrenados con la misma receta y los mismos datos (los
    miembro_<tipo><i>.pkl de la corrida de curvas de error), en vez de volver a entrenarlos. Se aceptan
    solo si «actual» reproduce lo guardado por P14 (comprobar_reproduccion)."""
    for tipo, i in MIEMBROS:
        ruta = archivo_webcam(tipo, i)
        if not ruta.exists():
            ruta.parent.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(ruta, modelo=np.frombuffer((Path(carpeta) / f"miembro_{tipo}{i}.pkl").read_bytes(),
                                                           dtype=np.uint8))
    print("importados", len(MIEMBROS), "miembros de", carpeta)


def miembro_webcam(tipo, i):
    with np.load(archivo_webcam(tipo, i)) as z:
        return pickle.loads(z["modelo"].tobytes())


# ---------------------------------------------------------------- salidas en la validación

def leer_npz(ruta):
    with np.load(ruta) as z:
        return {k: z[k] for k in z.files}


def filas_t5():
    """Las señas de T5 de p1 y p2 en datos_webcam (las mismas de P14 y P15)."""
    _, _, quien, dataset, ident, _ = datos_webcam()
    filas = np.isin(ident.astype(str), list(sesiones_de_validacion())) & (dataset == "propio")
    assert set(quien[filas].astype(str)) == {f"propio-{p}" for p in PERSONAS_T5}, "la validación de T5 no es p1 y p2"
    return np.flatnonzero(filas)


def comprobar_reproduccion_t5():
    """«actual» sobre T5 = lo que guardó P14 «cicese» (datos/p14_cache/cicese/webcam.npz)."""
    X, y, _, dataset, ident, glosas = datos_webcam()
    validacion.comprobar_entrenamiento(dataset[np.isin(dataset, ["uaemex", "iteso", "cicese"])],
                                       ident[np.isin(dataset, ["uaemex", "iteso", "cicese"])])
    filas = filas_t5()
    p14 = leer_npz(CACHE_P14 / "cicese" / f"{WEBCAM}.npz")
    assert [str(g) for g in p14["glosas"]] == list(glosas) and np.array_equal(p14["y"], y[filas])
    logps = [log_p(miembro_webcam(t, i), X[filas]) for t, i in MIEMBROS]
    P = recombinar(logps, pesos("actual"))
    r = {"misma_glosa_elegida": float(np.mean(P.argmax(1) == p14["P"].argmax(1))),
         "max_diferencia_probabilidad": float(np.abs(P - p14["P"]).max())}
    assert r["misma_glosa_elegida"] == 1.0 and r["max_diferencia_probabilidad"] < 1e-4, r
    return r, logps


def datos_corpus(glosas):
    """(X, y, persona) del corpus22 procesado como las sesiones de T5, con y en `glosas`. Se carga junto
    con T5 y se comprueba que las señas de T5 salen idénticas a las de datos_webcam; luego su única
    extracción se repite, como conjunto.cargar hace con las sesiones propias."""
    datos, _, _, _ = preparar(list(validacion.ARCHIVOS))
    X_w, _, _, _, ident_w, _ = datos_webcam()
    filas = filas_t5()
    E = X_w.shape[1]
    orden = {str(i): k for k, i in enumerate(datos.ident)}
    k = [orden[str(i)] for i in ident_w[filas]]
    assert all(np.array_equal(X_w[filas][:, e], datos.X[k]) for e in range(E)), \
        "T5 no sale igual que en datos_webcam: el corpus no se estaría procesando como T5"
    c = datos.dataset == "corpus22"
    persona = datos.persona[c].astype(str)
    assert tuple(sorted(set(persona))) == validacion.PERSONAS_CORPUS22 and c.sum() == 687
    indice = {g: j for j, g in enumerate(glosas)}
    return np.repeat(datos.X[c][:, None], E, axis=1), np.array([indice[g] for g in datos.glosa[c]]), persona


def salidas_validacion(datos_corpus):
    """log P de cada miembro en las 7 personas (T5 y el corpus), con y, persona y glosas; se guarda en
    CACHE/validacion.npz. `datos_corpus(glosas)` da (X, y, persona) del corpus con esas glosas."""
    ruta = CACHE / "validacion.npz"
    if ruta.exists():
        return leer_npz(ruta)
    _, logps_t5 = comprobar_reproduccion_t5()
    _, y, quien, _, _, glosas = datos_webcam()
    filas = filas_t5()
    Xc, yc, pc = datos_corpus(list(glosas))
    logps_c = [log_p(miembro_webcam(t, i), Xc) for t, i in MIEMBROS]
    salida = {"logp": np.stack([np.concatenate([a, b]) for a, b in zip(logps_t5, logps_c)]),
              "y": np.concatenate([y[filas], yc]), "glosas": np.array(glosas),
              "persona": np.concatenate([quien[filas].astype(str), np.asarray(pc).astype(str)])}
    np.savez_compressed(ruta, **salida)
    return salida


def comprobar_reproduccion_guarda():
    """«actual» en cada pliegue = lo que guardó P14 «cicese» (datos/p14_cache/cicese/uaemex-0N.npz)."""
    r = {}
    for p in SELECCION:
        leidos = [leer_npz(archivo_guarda(p, t, i)) for t, i in MIEMBROS]
        p14 = leer_npz(CACHE_P14 / "cicese" / f"{p}.npz")
        assert all(np.array_equal(l["y"], p14["y"]) for l in leidos), p
        P = recombinar([l["logp"] for l in leidos], pesos("actual"))
        r[p] = {"misma_glosa_elegida": float(np.mean(P.argmax(1) == p14["P"].argmax(1))),
                "max_diferencia_probabilidad": float(np.abs(P - p14["P"]).max())}
        assert r[p]["misma_glosa_elegida"] == 1.0 and r[p]["max_diferencia_probabilidad"] < 1e-4, (p, r[p])
    return r


def top1_guarda(variante):
    por_pliegue = {}
    for p in SELECCION:
        leidos = [leer_npz(archivo_guarda(p, t, i)) for t, i in MIEMBROS]
        por_pliegue[p] = float(np.mean(recombinar([l["logp"] for l in leidos], pesos(variante)).argmax(1)
                                       == leidos[0]["y"]))
    return por_pliegue


def top1_por_persona(bien, persona):
    return {q: float(bien[persona == q].mean()) for q in sorted(set(persona))}


def aplicar_reglas(por_persona_actual, por_persona, p, guarda_actual, guarda):
    """Las 4 reglas del protocolo para una variante contra «actual»."""
    sube = float(np.mean(list(por_persona.values())) - np.mean(list(por_persona_actual.values())))
    cambios = {q: por_persona[q] - por_persona_actual[q] for q in por_persona_actual}
    cambio_guarda = float(guarda - guarda_actual)
    reglas = {"1_promedio_de_7_sube_al_menos_0.02": sube >= MEJORA - 1e-9,
              "2_ninguna_persona_baja_mas_de_0.03": min(cambios.values()) >= -CAIDA_MAXIMA_PERSONA - 1e-9,
              "3_p_menor_a_0.025": p < P_MAXIMA,
              "4_guarda_uaemex_no_baja_mas_de_0.01": cambio_guarda >= -TOLERANCIA_UAEMEX - 1e-9}
    return {"sube_promedio": sube, "cambio_por_persona": cambios, "cambio_guarda": cambio_guarda,
            "reglas": reglas, "pasa": all(reglas.values())}


def elegir(pasan, promedio):
    """Si ninguna pasa, «actual»; si pasan las dos, la de mayor promedio, o sin_lineal si casi empatan."""
    if not pasan:
        return "actual"
    if len(pasan) == 1:
        return pasan[0]
    a, b = pasan
    if abs(promedio[a] - promedio[b]) < EMPATE:
        return PREFERIDA_EN_EMPATE
    return max(pasan, key=lambda v: promedio[v])


def decidir(datos_corpus):
    if SALIDA.exists() and "decision" in __import__("json").loads(SALIDA.read_text()):
        raise SystemExit("la decisión ya se tomó; no se repite")
    comprobar_receta()
    reproduccion = {"t5": comprobar_reproduccion_t5()[0], "guarda": comprobar_reproduccion_guarda()}
    v = salidas_validacion(datos_corpus)
    persona, y = v["persona"], v["y"]
    assert tuple(sorted(set(persona))) == tuple(sorted(validacion.PERSONAS)), sorted(set(persona))
    assert len(validacion.PERSONAS) == len(PERSONAS_T5) + len(PERSONAS_CORPUS)
    logps = list(v["logp"])
    bien = {var: recombinar(logps, pesos(var)).argmax(1) == y for var in VARIANTES}
    por_persona = {var: top1_por_persona(bien[var], persona) for var in VARIANTES}
    promedio = {var: float(np.mean(list(por_persona[var].values()))) for var in VARIANTES}
    resumen = {var: validacion.resumir(recombinar(logps, pesos(var)), y, persona) for var in VARIANTES}
    assert all(abs(resumen[var]["top1_macro"] - promedio[var]) < 1e-12 for var in VARIANTES)
    guarda = {var: top1_guarda(var) for var in VARIANTES}
    guarda_media = {var: float(np.mean(list(guarda[var].values()))) for var in VARIANTES}
    comparaciones = {}
    for c in CANDIDATAS:
        celdas = prueba_por_celdas(bien["actual"], bien[c], persona, y)
        comparaciones[c] = {**aplicar_reglas(por_persona["actual"], por_persona[c], celdas["p"],
                                             guarda_media["actual"], guarda_media[c]),
                            "prueba_por_celdas": celdas}
    pasan = [c for c in CANDIDATAS if comparaciones[c]["pasa"]]
    elegida = elegir(pasan, promedio)
    diagnostico = {  # no decide
        "top1_macro_t5_y_corpus22_por_variante": {var: {"t5": resumen[var]["top1_macro_t5"],
                                                        "corpus22": resumen[var]["top1_macro_corpus22"]}
                                                  for var in VARIANTES},
        "top1_por_persona_de_cada_bloque_solo": {
            bloque: top1_por_persona(recombinar(logps, [float(t == bloque) for t, _ in MIEMBROS]).argmax(1) == y, persona)
            for bloque in ("gru", "tcn", "lineal")}}
    guardar_clave(SALIDA, "decision", {
        "protocolo": __doc__.split("PROTOCOLO")[1].split("Implementación")[0].strip(),
        "validacion": "T5 de p1 y p2 (220 señas) y el corpus de 22 señas c22_01 a c22_05 (687 señas): 7 personas",
        "reservado_para_la_prueba_final": ["sesión p4 (2026-12-03)", "uaemex-10", "uaemex-11"],
        "pesos": {var: list(VARIANTES[var]) for var in VARIANTES},
        "reproduccion_de_p14": reproduccion,
        "senas_por_persona": {q: int(np.sum(persona == q)) for q in sorted(set(persona))},
        "top1_por_persona": por_persona, "promedio_de_7_personas": promedio,
        "guarda_uaemex": {"por_pliegue": guarda, "media": guarda_media},
        "comparaciones": comparaciones, "pasan": pasan, "elegida": elegida,
        "veredicto": ("no se demostró que ayude: el modelo se queda como está" if elegida == "actual"
                      else f"pasa {elegida}: la página se publica con esos pesos"),
        "diagnostico_no_decide": diagnostico})
    for var in VARIANTES:
        print(f"{var:10s} promedio de 7 {promedio[var]:.3f} | " +
              " ".join(f"{q.split('-')[-1]} {x:.3f}" for q, x in por_persona[var].items()) +
              f" | guarda {guarda_media[var]:.4f}")
    for c, r in comparaciones.items():
        print(f"{c:10s} Δ {r['sube_promedio']:+.3f}, peor persona {min(r['cambio_por_persona'].values()):+.3f}, "
              f"p {r['prueba_por_celdas']['p']:.3g}, guarda {r['cambio_guarda']:+.4f} → "
              f"{'PASA' if r['pasa'] else 'no pasa'} {r['reglas']}")
    print("elegida:", elegida)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    e = sub.add_parser("entrenar")
    e.add_argument("--procesos", type=int, default=PROCESOS)
    i = sub.add_parser("importar")
    i.add_argument("carpeta")
    sub.add_parser("decidir")
    args = ap.parse_args()
    if args.orden == "entrenar":
        entrenar(args.procesos)
    elif args.orden == "importar":
        importar_webcam(args.carpeta)
    else:
        decidir(datos_corpus)


if __name__ == "__main__":
    main()
