"""Evalúa solo los cortes del segmentador con puntos UAEMex 01–06.

Uso: PYTHONPATH=src .venv/bin/python -m lsm.palabras.simulacion_segmentador
No usa fotos ni MediaPipe en Chrome: es un diagnóstico de cortes, no exactitud en vivo.
"""

import json
import subprocess
from pathlib import Path

import numpy as np

from .conjunto import cortes, leer_secuencias

PERSONAS = tuple(f"{i:02}" for i in range(1, 7))


def ejemplos(ruta):
    z = leer_secuencias(ruta)
    tramos = cortes(z)
    centros = {}
    for persona in PERSONAS:
        indices = [i for i, p in enumerate(z["persona"]) if p == persona]
        cuerpo = np.concatenate([z["cuerpo"][tramos[i][0]:tramos[i][1]] for i in indices])
        aspecto = float(np.median(z["aspecto"][indices]))
        hombros = cuerpo[:, [11, 12], :2].copy()
        hombros[:, :, 0] *= aspecto
        distancia = np.linalg.norm(hombros[:, 0] - hombros[:, 1], axis=1)
        validos = (np.isfinite(hombros).all(axis=(1, 2)) & (cuerpo[:, 11, 3] > .5)
                   & (cuerpo[:, 12, 3] > .5) & (distancia > .1) & (distancia < .6))
        if not validos.any():
            raise ValueError(f"sin hombros fiables para {persona}")
        centros[persona] = (float(np.median(hombros[validos, :, 1].mean(axis=1))),
                            float(np.median(distancia[validos])))
    salida = []
    for i, (a, b) in enumerate(tramos):
        persona = str(z["persona"][i])
        if persona not in centros:
            continue
        centro, escala = centros[persona]
        alturas = (z["manos"][a:b, :, 0, 1] - centro) / escala
        salida.append({"persona": persona, "alturas": [
            [round(float(y), 3) if np.isfinite(y) else None for y in par] for par in alturas]})
    return salida


def main():
    raiz = Path(__file__).resolve().parents[3]
    proceso = subprocess.run(["node", str(raiz / "herramientas" / "simulacion_segmentador.mjs")],
                             input=json.dumps(ejemplos(raiz / "datos" / "secuencias_uaemex.npz")),
                             text=True, capture_output=True, check=True)
    resultado = json.loads(proceso.stdout)
    destino = raiz / "resultados" / "segmentador_seleccion_validacion.json"
    destino.write_text(json.dumps(resultado, ensure_ascii=False, indent=2) + "\n")
    print(f"escrito {destino}: {resultado['anterior']['cobertura']:.1%} → "
          f"{resultado['nuevo']['cobertura']:.1%} de señas cortadas")


if __name__ == "__main__":
    main()
