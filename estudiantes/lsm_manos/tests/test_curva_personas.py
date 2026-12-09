"""El plan de B13 deja fuera a la persona evaluada y equilibra el primer tamaño."""

from collections import Counter

from lsm.palabras.experimentos.curva_personas import PERSONAS, TAMANOS, plan_pliegues


def test_pliegues_sin_fuga_y_anidados():
    plan = plan_pliegues()
    assert len(plan) == len(PERSONAS) * len(TAMANOS)
    for prueba in PERSONAS:
        grupos = {k: set(entrenamiento) for p, k, entrenamiento in plan if p == prueba}
        assert all(prueba not in grupo and len(grupo) == k for k, grupo in grupos.items())
        assert grupos[1] < grupos[2] < grupos[3] < grupos[5]
    assert Counter(entrenamiento[0] for _, k, entrenamiento in plan if k == 1) == Counter(PERSONAS)
