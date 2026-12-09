"""main.py - demo de la fase 1: resuelve cada nivel de prueba y muestra cuantos inputs hacen falta."""
from gd_cubo import Simulador, nivel_basico, nivel_orbes, pulsaciones
from gd_modos import simulador
from gd_niveles import TODOS


def correr(nombre, sim):
    inputs = sim.resolver()
    if inputs is None:
        print(f"{nombre:20s} sin solucion")
        return
    muerte = sim.reproducir(inputs)
    print(f"{nombre:20s} {len(inputs):4d} frames | {len(pulsaciones(inputs)):2d} pulsaciones | "
          f"{sum(inputs):3d} frames con input | verificacion: "
          f"{'ok' if muerte is None else f'muere en {muerte}'}")


def main():
    correr("cubo basico", Simulador(nivel_basico(), usar_pads=False, usar_orbes=False))
    correr("cubo pad y orbe", Simulador(nivel_orbes()))
    for nombre, fabrica in TODOS.items():
        correr(nombre, simulador(fabrica()))


if __name__ == "__main__":
    main()
