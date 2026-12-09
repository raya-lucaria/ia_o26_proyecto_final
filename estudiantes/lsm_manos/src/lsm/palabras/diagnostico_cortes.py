"""Diagnóstico continuo de cortes sobre puntos UAEMex 01–06, sin entrenar ni evaluar la red."""
import json
import subprocess
from pathlib import Path
from .simulacion_segmentador import ejemplos


def main():
    raiz = Path(__file__).resolve().parents[3]
    proceso = subprocess.run(['node', str(raiz / 'herramientas/diagnostico_cortes.mjs')],
        input=json.dumps(ejemplos(raiz / 'datos/secuencias_uaemex.npz')),
        text=True, capture_output=True, check=True)
    salida = raiz / 'resultados/diagnostico_cortes.json'
    salida.write_text(json.dumps(json.loads(proceso.stdout), ensure_ascii=False, indent=2) + '\n')
    print(f'escrito {salida}')


if __name__ == '__main__':
    main()
