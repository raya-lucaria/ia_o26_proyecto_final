"""Piezas compartidas por los experimentos de palabras (lsm.palabras.experimentos.comun)."""

import json

import numpy as np
from scipy.stats import binomtest, wilcoxon

from lsm.palabras.experimentos import comun, p9_confirmacion


def metricas(top1, top5=0.5):
    return {"top1": top1, "top5": top5, "f1_macro": top1 / 2}


def test_log_seguro_no_da_menos_infinito():
    L = comun.log_seguro(np.array([[0.0, 1.0]]))
    assert np.isfinite(L).all()
    assert L[0, 1] == 0.0


def test_pruebas_pareadas_sin_diferencias_dan_uno():
    assert comun.pruebas_pareadas(np.zeros(6)) == {"p_wilcoxon": 1.0, "p_signos": 1.0}


def test_pruebas_pareadas_usan_wilcoxon_y_signos():
    d = np.array([0.1, 0.2, -0.05, 0.0, 0.3, 0.15])
    p = comun.pruebas_pareadas(d)
    assert p["p_wilcoxon"] == float(wilcoxon(d).pvalue)
    assert p["p_signos"] == float(binomtest(4, 5, 0.5).pvalue)


def test_comparacion_pareada_por_persona():
    antes = {"a": metricas(0.2), "b": metricas(0.4), "c": metricas(0.5)}
    despues = {"a": metricas(0.3, 0.7), "b": metricas(0.4, 0.5), "c": metricas(0.4, 0.6)}
    c = comun.comparacion_con_top5(antes, despues)
    assert np.isclose(c["diferencia_top1_media"], 0.0)
    assert c["personas_que_mejoran"] == 1 and c["personas"] == 3
    assert np.isclose(c["diferencia_top5_media"], 0.1)


def test_medias_por_metrica():
    m = comun.medias({"a": metricas(0.2, 0.4), "b": metricas(0.6, 0.8)})
    assert np.isclose(m["top1"], 0.4) and np.isclose(m["top5"], 0.6) and np.isclose(m["f1_macro"], 0.2)


def test_guardar_clave_conserva_las_demas(tmp_path):
    ruta = tmp_path / "resultados" / "x.json"
    comun.guardar_clave(ruta, "seleccion", {"top1": 0.4})
    comun.guardar_clave(ruta, "confirmacion", {"top1": 0.3})
    datos = json.loads(ruta.read_text())
    assert datos["seleccion"] == {"top1": 0.4} and datos["confirmacion"] == {"top1": 0.3}
    assert "entorno" in datos


def _pliegue_de_prueba(tarea):
    ruta, valor = tarea
    return ruta, {"log": np.full(3, valor)}, 0.0


def test_entrenar_en_procesos_guarda_cada_tarea(tmp_path):
    tareas = [(tmp_path / "miembro" / f"p{k}.npz", float(k)) for k in range(3)]
    comun.entrenar_en_procesos(_pliegue_de_prueba, tareas, procesos=2)
    for ruta, valor in tareas:
        with np.load(ruta) as z:
            assert np.array_equal(z["log"], np.full(3, valor))


def test_confirmacion_entrena_con_pocos_procesos_por_omision(monkeypatch):
    pedidos = {}
    monkeypatch.setattr(p9_confirmacion, "entrenar", lambda nombres, pliegues, procesos: pedidos.update(p=procesos))
    monkeypatch.setattr("sys.argv", ["p9_confirmacion", "entrenar", "tres_lineal"])
    p9_confirmacion.main()
    assert pedidos["p"] == p9_confirmacion.PROCESOS <= 3
    monkeypatch.setattr("sys.argv", ["p9_confirmacion", "entrenar", "tres_lineal", "--procesos", "1"])
    p9_confirmacion.main()
    assert pedidos["p"] == 1
