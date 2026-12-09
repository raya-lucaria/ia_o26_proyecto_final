"""Hace la lista de todas las redes neuronales que hay en el repositorio y señala las copias exactas.

Solo lee archivos: no cambia ni borra ninguna red.

  python training/inventario_redes.py            -> escribe docs/Redes.csv y muestra el resumen
"""

from collections import defaultdict
import csv
import hashlib
from pathlib import Path
import subprocess

RAIZ = Path(__file__).resolve().parents[1]


def redes():
    lista = subprocess.run(["git", "ls-files"], cwd=RAIZ, capture_output=True, text=True, check=True).stdout.splitlines()
    lista += subprocess.run(["git", "ls-files", "--others", "--exclude-standard"], cwd=RAIZ, capture_output=True,
                            text=True, check=True).stdout.splitlines()
    for nombre in sorted(set(lista)):
        ruta = RAIZ / nombre
        if not ruta.is_file():
            continue
        if ruta.suffix in {".onnx", ".pt"}:
            yield nombre, ruta.read_bytes()
        elif ruta.suffix == ".txt" and "inizero" in nombre.lower():
            datos = ruta.read_bytes()
            # Los pesos de MiniZero y Albatross son texto y empiezan con el nombre del formato.
            if datos.startswith(b"GangFight"):
                yield nombre, datos


def familia(nombre):
    if "Policies/Jaguar" in nombre:
        return "Jaguar"
    if "albatross" in nombre:
        return "Albatross"
    if "inizero" in nombre.lower():
        return "MiniZero"
    if "FighterV3" in nombre:
        return "V3 (86 entradas, interfaz retirada)"
    if "lstm" in nombre.lower():
        return "LSTM"
    if "Policies/V6/" in nombre:
        return "LSTM V6 (566 entradas)"
    if "V5" in nombre or "nn-v5" in nombre:
        return "NN V5 (565 entradas)"
    return "NN V4 (526 entradas)"


def en_el_juego(nombre):
    return nombre.startswith("Assets/GangFight/Resources/Policies/")


def main():
    filas, por_huella = [], defaultdict(list)
    for nombre, datos in redes():
        huella = hashlib.sha256(datos).hexdigest()
        por_huella[huella].append(nombre)
        filas.append([nombre, familia(nombre), en_el_juego(nombre), len(datos), huella])
    # De cada grupo de copias se conserva la que usa el juego; si ninguna lo hace, la de ruta más corta.
    original = {h: min(n, key=lambda x: (not en_el_juego(x), len(x), x)) for h, n in por_huella.items()}
    with open(RAIZ / "docs/Redes.csv", "w", newline="", encoding="utf-8") as archivo:
        tabla = csv.writer(archivo)
        tabla.writerow(["archivo", "familia", "en_el_juego", "bytes", "copia_exacta_de", "sha256"])
        for nombre, grupo, juego, tamano, huella in filas:
            copia = "" if original[huella] == nombre else original[huella]
            tabla.writerow([nombre, grupo, "sí" if juego else "no", tamano, copia, huella])
    copias = [f for f in filas if original[f[4]] != f[0]]
    print(f"{len(filas)} archivos de redes, {len(por_huella)} distintas, {len(copias)} copias exactas "
          f"({sum(f[3] for f in copias) / 1e6:.1f} MB)")
    for grupo in sorted({f[1] for f in filas}):
        suyas = [f for f in filas if f[1] == grupo]
        print(f"{len(suyas):4d} archivos  {len({f[4] for f in suyas}):4d} distintas  {sum(f[3] for f in suyas) / 1e6:7.1f} MB  {grupo}")


if __name__ == "__main__":
    main()
