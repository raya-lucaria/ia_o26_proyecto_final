"""P5 con --cache: un pliegue a la vez, guardado para retomar, con los mismos números."""

from types import SimpleNamespace

import numpy as np

from lsm.palabras.experimentos.p5_no_se import _pliegue_abierto, por_pliegue, senas_desconocidas

LLAMADAS = []


class _Fijo:
    """Modelo de juguete y determinista: P depende solo de la seña y de K."""

    def ajustar(self, X, y, K, persona=None):
        LLAMADAS.append(len(y))
        self.K = K
        return self

    def probabilidades(self, X):
        z = np.outer(X.sum(axis=1), np.arange(1, self.K + 1))
        e = np.exp(z - z.max(axis=1, keepdims=True))
        return e / e.sum(axis=1, keepdims=True)


def test_por_pliegue_calcula_una_vez(tmp_path):
    veces = []
    calcular = lambda: (veces.append(1) or np.arange(3.0), np.eye(2))  # noqa: E731
    a = por_pliegue(tmp_path, "x", calcular)
    b = por_pliegue(tmp_path, "x", calcular)
    assert len(veces) == 1 and np.array_equal(a[0], b[0]) and np.array_equal(a[1], np.eye(2))


def test_senas_desconocidas_con_cache_da_lo_mismo_y_retoma(tmp_path):
    rng = np.random.default_rng(0)
    persona = np.array(["uaemex-01"] * 10 + ["uaemex-02"] * 10 + ["cicese-1"] * 10)
    datos = SimpleNamespace(persona=persona, X=rng.normal(size=(30, 4)))
    y = np.tile(np.arange(10), 3)
    pliegues = ["uaemex-01", "uaemex-02"]  # el CICESE solo entrena
    LLAMADAS.clear()
    con, des, desconocidas = senas_desconocidas(_Fijo, datos, y, 10, 1, pliegues, tmp_path)
    assert len(LLAMADAS) == 2 and all(n == 16 for n in LLAMADAS)  # sin la persona y sin las 2 glosas desconocidas
    conocida = ~np.isin(y, desconocidas)
    y_nueva = np.searchsorted(np.unique(y[conocida]), y)
    esperado = [_pliegue_abierto((_Fijo, datos.X, y_nueva, persona, (persona != p) & conocida,
                                  (persona == p) & conocida, (persona == p) & ~conocida, 8)) for p in pliegues]
    assert np.allclose(con, np.concatenate([a for a, _ in esperado]))
    assert np.allclose(des, np.concatenate([b for _, b in esperado]))
    LLAMADAS.clear()
    otra = senas_desconocidas(_Fijo, datos, y, 10, 1, pliegues, tmp_path)  # todo sale de la caché
    assert LLAMADAS == []
    assert np.array_equal(otra[0], con) and np.array_equal(otra[1], des)
