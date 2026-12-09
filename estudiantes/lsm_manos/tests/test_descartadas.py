"""Las repeticiones de importar_propios.DESCARTADAS no se convierten; las demás conservan su número."""

import re

from lsm.palabras.importar_propios import DESCARTADAS, resultados_de_dict

SESION = "sesion_p6_2026-12-08-23-08"


def cuadro():
    return {"cuerpo": [[0.5, 0.5, 0.0, 1.0]] * 33, "manos": [None, [[0.5, 0.5, 0.0]] * 21], "t": 0}


def sesion_falsa(n=15):
    return {"alias": "p6", "aspecto": 4 / 3,
            "muestras": [{"glosa": f"G{i}", "cuadros": [cuadro(), cuadro()]} for i in range(n)]}


def test_se_quitan_solo_las_descartadas_y_los_numeros_no_cambian():
    idents = [m.ident for m, _ in resultados_de_dict(sesion_falsa(), SESION)]
    quitadas = {f"{SESION}/{k:04d}" for k in (2, 3, 13)}
    assert quitadas <= set(DESCARTADAS)
    assert set(idents) == {f"{SESION}/{k:04d}" for k in range(15)} - quitadas
    assert [m.clase for m, _ in resultados_de_dict(sesion_falsa(), SESION)][:3] == ["G0", "G1", "G4"]


def test_otra_sesion_no_pierde_nada():
    assert len(resultados_de_dict(sesion_falsa(), "sesion_p7_2026-12-08-23-46")) == 15


def test_cada_descartada_tiene_ident_valido_y_motivo():
    for ident, motivo in DESCARTADAS.items():
        assert re.fullmatch(r"sesion_p\d+_\d{4}-\d{2}-\d{2}-\d{2}-\d{2}/\d{4}", ident), ident
        assert len(motivo) > 20
