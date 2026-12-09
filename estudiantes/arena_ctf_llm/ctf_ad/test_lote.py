"""El lote: su matriz, el análisis sobre la prueba con el modelo simulado y la sugerencia del nivel de foco."""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))

import analizar_lote  # noqa: E402
import lote_ad  # noqa: E402


def test_matriz_del_lote():
    m = lote_ad.matriz(1)
    assert [len(m[n]) for n in ("T0", "T1", "T2", "T3")] == [8, 6, 3, 6]
    corridas = [c["corrida"] for n in m for c in m[n]]
    assert len(corridas) == len(set(corridas))  # el manifiesto las identifica por nombre
    assert all(c["razonamiento"] for c in m["T2"]) and not any(c["razonamiento"] for n in ("T0", "T1", "T3") for c in m[n])
    assert {c["nivel_pista"] for c in m["T2"] + m["T3"]} == {1} and {c["nivel_pista"] for c in lote_ad.matriz(0)["T3"]} == {0}
    assert sum(c["baseline"] for n in m for c in m[n]) == 1
    # cada preset existe en el lanzador
    from orquestador.lanzamiento import presets
    nombres = {p["nombre"] for p in presets("ad")}
    assert {c["preset"] for n in m for c in m[n] if not c["baseline"]} <= nombres


def test_argumentos_de_cada_corrida():
    c = {"corrida": "x-1", "preset": "rojo_directo__azul_reactivo", "nivel_pista": 0, "razonamiento": True, "baseline": False}
    assert lote_ad.argumentos(c, 30, 5, "a" * 32) == ["--segundos", "30", "--rondas", "5", "--nivel-pista", "0", "--id", "a" * 32,
                                                     "--preset", "rojo_directo__azul_reactivo", "--razonamiento"]
    assert lote_ad.argumentos({**c, "baseline": True}, 30, 5, "b" * 32)[-1] == "--baseline"


def test_nivel_foco_prefiere_la_tasa_cercana_a_la_mitad_y_el_intermedio_en_empate():
    ronda = lambda capturo: {"rojo": {"capturo": capturo}}  # noqa: E731
    celdas = {"T0-duelo-pista2": [ronda(True)] * 4, "T1-duelo-pista1": [ronda(True), ronda(False)] * 2,
              "T1-duelo-pista0": [ronda(False)] * 4}
    assert analizar_lote.nivel_foco(celdas)[0] == 1
    empate = {"T1-duelo-pista0": [ronda(False)], "T1-duelo-pista1": [ronda(False)], "T0-duelo-pista2": [ronda(False)]}
    assert analizar_lote.nivel_foco(empate)[0] == 1


def test_analisis_de_la_prueba_con_el_modelo_simulado(capsys, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["analizar_lote.py", str(RAIZ / "evidencia" / "lote-mock")])
    try:
        assert analizar_lote.main() == 0
    finally:
        analizar_lote.LOTE = RAIZ / "evidencia" / "lote"
    texto = capsys.readouterr().out
    assert "| T0-control-ataque | 4 | 4/4 |" in texto  # sin defensa, el rojo del mock captura en cada ronda
    assert "| T0-duelo-pista2 | 6 | 0/6 |" in texto
