"""Compactar palabras.json (pesos en float16) y medir qué se pierde.

No se reentrena: se convierte el JSON exportado y se corren el original y el
compacto con las mismas ecuaciones de la página (lsm.palabras.pagina) en las señas
de UAEMex 01–09. Como alternativa más chica se mide también int8 con escala por fila
(no se guarda): se probó primero y cambió 3 predicciones top-1, todas en 01–06, así
que se quedó float16, que no cambió ninguna.

Qué mide y qué no:
- Cuántas predicciones top-1 cambian y la diferencia de exactitud entre el modelo
  completo y el comprimido. Es fidelidad de la conversión, no generalización:
  palabras.json se entrenó con esas mismas personas, así que su exactitud absoluta
  aquí es la de entrenamiento.
- Las personas 07–09 ya se usaron una vez para confirmar P9: esta es su segunda
  lectura y el json lo dice. Por eso se reporta aparte lo de 01–06, que basta para
  elegir el formato. Las personas 10 y 11 se quitan al cargar (comun.preparar) y
  nunca se evalúan.

Uso:
    python -m lsm.palabras.experimentos.compresion_modelo modelos/palabras_listas.json \
        --compacto modelos/palabras.json \
        --uaemex datos/secuencias_uaemex.npz --recortes datos/secuencias_uaemex_recortes.npz
"""

import argparse
import base64
import json
from pathlib import Path

import numpy as np

from ..pagina import FORMATO, compactar, con_params, descompactar, es_matriz, probabilidades
from .comun import preparar

PERSONAS = tuple(f"uaemex-{i:02d}" for i in range(1, 10))
SELECCION = PERSONAS[:6]
TAMANO_LOTE = 256


def _escalas(M):
    maximo = np.abs(M).max(axis=1)
    # 7 cifras: lo que se escribiría en el JSON.
    return np.array([float(f"{s:.7g}") for s in np.where(maximo > 0, maximo / 127, 1.0)])


def _enteros(M, escalas):
    return np.clip(np.rint(M / escalas[:, None]), -127, 127).astype(np.int8)


def int8_por_fila(modelo):
    """(modelo con los pesos cuantizados a int8 con escala por fila, bytes que ocuparía su JSON).
    w ≈ q · escala, q en [−127, 127]."""
    def a_json(v):
        if not es_matriz(v):
            return v
        M = np.asarray(v, dtype=float)
        escalas = _escalas(M)
        return {"forma": list(M.shape), "escalas": escalas.tolist(),
                "int8": base64.b64encode(_enteros(M, escalas).tobytes()).decode()}

    def cuantizar(v):
        if v.ndim != 2:
            return v
        escalas = _escalas(v)
        return _enteros(v, escalas) * escalas[:, None]

    texto = json.dumps({**con_params(modelo, a_json), "pesos": "int8_por_fila"}, ensure_ascii=False)
    return con_params(descompactar(modelo), cuantizar), len(texto.encode())


def probabilidades_por_lotes(modelo, X):
    return np.vstack([probabilidades(modelo, X[a:a + TAMANO_LOTE]) for a in range(0, len(X), TAMANO_LOTE)])


def _cuantas(completo, otro, y, mascara):
    def top1(pred):
        return float(np.mean(pred[mascara] == y[mascara]))
    return {"n": int(mascara.sum()), "top1_cambian": int((completo != otro)[mascara].sum()),
            "top1_completo": top1(completo), "top1_comprimido": top1(otro), "delta_top1": top1(otro) - top1(completo)}


def comparar(P_completo, P_otro, y, persona):
    completo, otro = P_completo.argmax(axis=1), P_otro.argmax(axis=1)
    return {**_cuantas(completo, otro, y, np.ones(len(y), bool)),
            "max_diferencia_probabilidad": float(np.abs(P_completo - P_otro).max()),
            "seleccion_01_06": _cuantas(completo, otro, y, np.isin(persona, SELECCION)),
            "por_persona": {p: _cuantas(completo, otro, y, persona == p) for p in PERSONAS}}


def senas_de_uaemex(uaemex, recortes, glosas_modelo):
    datos, _, _, prueba = preparar([uaemex], recortes=recortes)
    assert not set(prueba) & set(PERSONAS)
    datos = datos.filtrar(np.isin(datos.persona, PERSONAS))
    indice = {g: k for k, g in enumerate(glosas_modelo)}
    return datos.X, np.array([indice[g] for g in datos.glosa]), datos.persona


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("modelo", type=Path, help="palabras.json con los pesos en listas (el que exporta el entrenamiento)")
    ap.add_argument("--compacto", type=Path, required=True, help="dónde escribir el modelo compacto")
    ap.add_argument("--uaemex", type=Path, required=True)
    ap.add_argument("--recortes", type=Path, required=True)
    ap.add_argument("--salida", type=Path, default=Path("resultados/compresion_modelo.json"))
    args = ap.parse_args()

    modelo = json.loads(args.modelo.read_text())
    if "pesos" in modelo:
        raise SystemExit(f"{args.modelo} ya viene compacto: hace falta el de listas para comparar")
    args.compacto.write_text(json.dumps(compactar(modelo), ensure_ascii=False))
    compacto = json.loads(args.compacto.read_text())
    modelo_int8, bytes_int8 = int8_por_fila(modelo)

    X, y, persona = senas_de_uaemex(args.uaemex, args.recortes, modelo["glosas"])
    P_completo = probabilidades_por_lotes(modelo, X)
    original = args.modelo.stat().st_size
    resultado = {
        "que": "palabras.json compacto contra el original, sin reentrenar, con las ecuaciones de web/gru.js",
        "formato_elegido": FORMATO,
        "personas": list(PERSONAS),
        "uso_de_personas": ("01–09 entraron al entrenamiento de palabras.json: mide fidelidad de la conversión, no "
                            "generalización. Segundo uso de 07–09 (el primero: resultados/p9_confirmacion.json); "
                            "el formato se eligió después de medir, y seleccion_01_06 basta para elegirlo igual. "
                            "10 y 11 no se cargan."),
        "bytes_original": original,
        FORMATO: {"bytes": args.compacto.stat().st_size, "razon": original / args.compacto.stat().st_size,
                  **comparar(P_completo, probabilidades_por_lotes(compacto, X), y, persona)},
        "alternativa_int8_por_fila": {"bytes": bytes_int8, "razon": original / bytes_int8,
                                      **comparar(P_completo, probabilidades_por_lotes(modelo_int8, X), y, persona)},
    }
    args.salida.write_text(json.dumps(resultado, ensure_ascii=False, indent=2) + "\n")
    for nombre in (FORMATO, "alternativa_int8_por_fila"):
        r = resultado[nombre]
        print(f"{nombre}: {original / 1e6:.1f} MB → {r['bytes'] / 1e6:.1f} MB; "
              f"top-1 cambian {r['top1_cambian']} de {r['n']}, delta {r['delta_top1']:+.4f}")


if __name__ == "__main__":
    main()
