"""Convierte un punto de control (punto.pt) o una red .bin en el ONNX que usa el juego.

  python exportar.py results/.../punto.pt                      -> Resources/Policies/Jaguar/Jaguar.onnx
  python exportar.py results/.../liga/00123.4M.bin --salida otra.onnx
  python exportar.py results/.../lora/punto.pt --perilla 0.75 --salida results/.../base/punto.pt

Comprueba que el ONNX dé los mismos números que la red original antes de aceptarlo. Con una salida .pt mete el
adaptador LoRA en los pesos, W = W0 + λ·B·A, para seguir entrenando la red completa desde ahí.
"""

import argparse
import hashlib
from pathlib import Path
import struct

import numpy as np
import onnx
from onnx import TensorProto, helper, numpy_helper

RAIZ = Path(__file__).resolve().parents[2]
DESTINO = RAIZ / "Assets/GangFight/Resources/Policies/Jaguar/Jaguar.onnx"


def leer(ruta, perilla=1.0):
    """Las matrices de un punto de control de PyTorch o de una red guardada en la liga."""
    if ruta.suffix == ".pt":
        import torch
        from red import SALIDAS, Red
        estado = torch.load(ruta, map_location="cpu")["actor"]
        red = Red(estado["capas.0.weight"].shape[1], SALIDAS, estado["capas.0.weight"].shape[0])
        if "A.0" in estado:
            red.agregar_lora(estado["A.0"].shape[0])
        red.load_state_dict(estado)
        return red.matrices(perilla)
    datos, at, capas = ruta.read_bytes(), 4, []
    for _ in range(struct.unpack_from("<i", datos)[0]):
        salidas, entradas = struct.unpack_from("<ii", datos, at)
        at += 8
        pesos = np.frombuffer(datos, "<f4", salidas * entradas, at).reshape(salidas, entradas)
        at += pesos.nbytes
        sesgos = np.frombuffer(datos, "<f4", salidas, at)
        at += sesgos.nbytes
        capas.append((pesos, sesgos))
    return capas


def fundir(origen, salida, perilla):
    """Un punto de control sin LoRA: el adaptador queda dentro de los pesos con la perilla λ. El crítico y la
    estandarización se conservan; el estado de Adam no, porque era de las matrices A y B."""
    import torch
    from red import SALIDAS, Red
    punto = torch.load(origen, map_location="cpu")
    estado = punto["actor"]
    if "A.0" not in estado:
        raise SystemExit(f"{origen} no tiene adaptador LoRA.")
    red = Red(estado["capas.0.weight"].shape[1], SALIDAS, estado["capas.0.weight"].shape[0])
    red.agregar_lora(estado["A.0"].shape[0])
    red.load_state_dict(estado)
    junto = {k: v.clone() for k, v in estado.items() if not k.startswith(("A.", "B."))}
    for i in range(len(red.capas)):
        junto[f"capas.{i}.weight"] += perilla * red.escala * (estado[f"B.{i}"] @ estado[f"A.{i}"])
    punto["actor"] = junto
    punto.pop("optim", None)
    salida.parent.mkdir(parents=True, exist_ok=True)
    torch.save(punto, salida)


def calcular(capas, x):
    """El pase hacia adelante, capa por capa."""
    for i, (pesos, sesgos) in enumerate(capas):
        x = x @ pesos.T + sesgos
        if i + 1 < len(capas):
            x = x / (1 + np.exp(-np.clip(x, -80, None)))
    return x


def construir(capas):
    nodos, valores, anterior = [], [], "sentidos"
    for i, (pesos, sesgos) in enumerate(capas, 1):
        valores += [numpy_helper.from_array(np.ascontiguousarray(pesos, np.float32), f"W{i}"),
                    numpy_helper.from_array(np.ascontiguousarray(sesgos, np.float32), f"b{i}")]
        ultima = i == len(capas)
        nodos.append(helper.make_node("Gemm", [anterior, f"W{i}", f"b{i}"], ["salida" if ultima else f"z{i}"], transB=1))
        if not ultima:
            nodos += [helper.make_node("Sigmoid", [f"z{i}"], [f"s{i}"]), helper.make_node("Mul", [f"z{i}", f"s{i}"], [f"a{i}"])]
            anterior = f"a{i}"
    entrada = helper.make_tensor_value_info("sentidos", TensorProto.FLOAT, ["lote", capas[0][0].shape[1]])
    salida = helper.make_tensor_value_info("salida", TensorProto.FLOAT, ["lote", capas[-1][0].shape[0]])
    modelo = helper.make_model(helper.make_graph(nodos, "Jaguar", [entrada], [salida], valores),
                               opset_imports=[helper.make_opsetid("", 13)], producer_name="GangFight Dojo")
    modelo.ir_version = 8
    onnx.checker.check_model(modelo)
    return modelo


def main():
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("origen", type=Path)
    cli.add_argument("--salida", type=Path, default=DESTINO,
                     help=".onnx para el juego, .bin para el simulador o .pt para seguir entrenando con el LoRA ya metido")
    cli.add_argument("--perilla", type=float, default=1, help="cuánto del adaptador LoRA se mezcla: 0 la red base, 1 completo")
    args = cli.parse_args()
    capas = leer(args.origen, args.perilla)
    if args.salida.suffix == ".pt":
        fundir(args.origen, args.salida, args.perilla)
        x = np.random.default_rng(0).normal(size=(64, capas[0][0].shape[1])).astype(np.float32)
        diferencia = np.abs(calcular(leer(args.salida), x) - calcular(capas, x)).max()
        print(f"{args.salida}\nperilla {args.perilla}, diferencia máxima con la red adaptada {diferencia:.1e}")
        return
    if args.salida.suffix == ".bin":
        from red import empacar
        args.salida.write_bytes(empacar(capas))
        print(args.salida)
        return
    modelo = construir(capas)
    from onnx.reference import ReferenceEvaluator
    x = np.random.default_rng(0).normal(size=(64, capas[0][0].shape[1])).astype(np.float32)
    diferencia = np.abs(ReferenceEvaluator(modelo).run(None, {"sentidos": x})[0] - calcular(capas, x)).max()
    if diferencia > 1e-3:
        raise SystemExit(f"El ONNX no coincide con la red: {diferencia}")
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    onnx.save(modelo, str(args.salida))
    parametros = sum(p.size + s.size for p, s in capas)
    print(f"{args.salida}\n{' → '.join(str(c[0].shape[1]) for c in capas)} → {capas[-1][0].shape[0]}, {parametros:,} parámetros, "
          f"diferencia máxima {diferencia:.1e}\nsha256 {hashlib.sha256(args.salida.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
