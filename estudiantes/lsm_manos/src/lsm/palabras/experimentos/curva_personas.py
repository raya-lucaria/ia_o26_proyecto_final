"""B13 · Curva de aprendizaje según el número de personas de entrenamiento.

Protocolo fijado antes de mirar los resultados:
- Solo UAEMex 01–06. Cada persona es prueba una vez por tamaño; 07–11 no entran.
- Para cada persona de prueba, las otras cinco se ordenan cíclicamente por número.
  Los conjuntos de 1, 2, 3 y 5 personas son anidados. Con una persona de
  entrenamiento, cada una aparece exactamente una vez en los seis pliegues.
- Misma GRU de la familia de datos de P9, reducida a 32 unidades y 8 épocas
  para hacer 24 entrenamientos. Se usa solo la extracción normal, porque esta
  curva pregunta por personas, no por el beneficio de los recortes.
- Top-1 en todas las señas de la persona excluida; se informa por separado qué
  proporción de sus glosas estuvo representada en el entrenamiento. También se
  informa top-1 entre esas glosas, sin ocultar las demás del resultado principal.
- Es una medición exploratoria con una selección cíclica, no la prueba final.

Uso desde estudiantes/lsm_manos:
    PYTHONPATH=src .venv/bin/python -m lsm.palabras.experimentos.curva_personas
"""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from ..conjunto import cargar
from ..modelos import ConfigGRU, ModeloGRU
from ..reservados import rechazar_reservadas

PERSONAS = tuple(f"uaemex-{i:02d}" for i in range(1, 7))
TAMANOS = (1, 2, 3, 5)
CONFIG = ConfigGRU(oculta=32, epocas=8, geometria=True, apagar=0.15, semilla=0)
DATOS = Path("datos/secuencias_uaemex.npz")
SALIDA = Path("resultados/curva_personas.json")
GRAFICA = Path("resultados/curva_personas.png")


def plan_pliegues():
    """(persona de prueba, tamaño, personas de entrenamiento) en orden fijo."""
    return [(prueba, tamano, tuple(PERSONAS[(i + j) % len(PERSONAS)] for j in range(1, tamano + 1)))
            for i, prueba in enumerate(PERSONAS) for tamano in TAMANOS]


def medir(datos, glosas, indice, prueba, tamano, entrenamiento):
    quien = datos.persona
    en_tren = np.isin(quien, entrenamiento)
    en_prueba = quien == prueba
    y = np.array([indice[g] for g in datos.glosa])
    K = len(glosas)
    modelo = ModeloGRU(CONFIG).ajustar(datos.X[en_tren], y[en_tren], K, persona=quien[en_tren])
    P = modelo.probabilidades(datos.X[en_prueba])
    pred = P.argmax(axis=1)
    real = y[en_prueba]
    cubierta = np.isin(real, np.unique(y[en_tren]))
    return {
        "prueba": prueba, "personas_entrenamiento": list(entrenamiento), "n_personas": tamano,
        "n_entrenamiento": int(en_tren.sum()), "n_prueba": int(en_prueba.sum()),
        "glosas_entrenamiento": int(len(np.unique(y[en_tren]))),
        "cobertura_glosas_prueba": round(float(cubierta.mean()), 4),
        "top1": round(float(np.mean(pred == real)), 4),
        "top1_glosas_cubiertas": round(float(np.mean(pred[cubierta] == real[cubierta])), 4)
        if cubierta.any() else None,
        "top5": round(float(np.mean(np.any(np.argsort(P, axis=1)[:, -5:] == real[:, None], axis=1))), 4),
    }


def resumir(pliegues):
    return {str(tamano): {
        "top1_medio": round(float(np.mean([p["top1"] for p in pliegues if p["n_personas"] == tamano])), 4),
        "top1_por_persona": {p["prueba"]: p["top1"] for p in pliegues if p["n_personas"] == tamano},
        "cobertura_media": round(float(np.mean([p["cobertura_glosas_prueba"] for p in pliegues
                                               if p["n_personas"] == tamano])), 4),
    } for tamano in TAMANOS}


def graficar(resumen, salida):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(7, 4.5))
    for persona in PERSONAS:
        ax.plot(TAMANOS, [resumen[str(k)]["top1_por_persona"][persona] for k in TAMANOS],
                color="#9aa6b2", alpha=0.45, linewidth=1)
    ax.plot(TAMANOS, [resumen[str(k)]["top1_medio"] for k in TAMANOS],
            color="#1769aa", marker="o", linewidth=2.5, label="Media de 6 personas nuevas")
    ax.set(xlabel="Personas usadas para entrenar", ylabel="Top-1 en la persona excluida",
           title="UAEMex 01–06 · curva exploratoria")
    ax.set_xticks(TAMANOS)
    ax.set_ylim(bottom=0)
    ax.grid(axis="y", alpha=0.25)
    ax.legend()
    fig.tight_layout()
    salida.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(salida, dpi=160)
    plt.close(fig)


def ejecutar(ruta, salida, grafica):
    datos = cargar([ruta])
    datos = datos.filtrar(np.isin(datos.persona, PERSONAS))
    rechazar_reservadas(datos)
    if set(datos.persona) != set(PERSONAS):
        raise ValueError("faltan personas UAEMex 01–06")
    glosas = sorted(set(datos.glosa))
    indice = {g: i for i, g in enumerate(glosas)}
    pliegues = []
    for prueba, tamano, entrenamiento in plan_pliegues():
        fila = medir(datos, glosas, indice, prueba, tamano, entrenamiento)
        pliegues.append(fila)
        print(f"{prueba} · {tamano} persona(s): top-1 {fila['top1']:.3f}", flush=True)
    resumen = resumir(pliegues)
    resultado = {
        "protocolo": "B13 · seis personas excluidas, entrenamiento cíclico anidado, GRU P9 pequeña, extracción normal",
        "archivo": str(ruta), "sha256": hashlib.sha256(ruta.read_bytes()).hexdigest(),
        "configuracion": vars(CONFIG), "tamanos": list(TAMANOS), "personas": list(PERSONAS),
        "glosas": len(glosas), "pliegues": pliegues, "resumen": resumen,
        "limitacion": "Selección cíclica única por persona; 6 personas y 8 épocas. Descriptivo, no prueba final.",
    }
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(resultado, ensure_ascii=False, indent=2) + "\n")
    graficar(resumen, grafica)
    return resultado


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("datos", nargs="?", type=Path, default=DATOS)
    ap.add_argument("--salida", type=Path, default=SALIDA)
    ap.add_argument("--grafica", type=Path, default=GRAFICA)
    args = ap.parse_args()
    ejecutar(args.datos, args.salida, args.grafica)


if __name__ == "__main__":
    main()
