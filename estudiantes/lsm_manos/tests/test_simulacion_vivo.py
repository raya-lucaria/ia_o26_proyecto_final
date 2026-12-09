import numpy as np
import pytest

from lsm.palabras.simulacion_vivo import (asignar_eventos, carpeta, comparacion_b7,
                                         cuadros_del_video, lista_de_grabar, metricas_tuberia,
                                         sin_metadatos, top1_en_vocabulario)


def segmento(marcador, datos):
    return b"\xff" + bytes([marcador]) + (len(datos) + 2).to_bytes(2, "big") + datos


def test_sin_metadatos_quita_exif_y_deja_la_imagen_igual():
    jfif, exif = segmento(0xE0, b"JFIF\x00"), segmento(0xE1, b"Exif\x00\x00\xff\xd8miniatura\xff\xd9")
    tabla, datos = segmento(0xDB, b"\x00" * 4), b"\xff\xda\x00\x02comprimido\xff\xd9"
    jpeg = b"\xff\xd8" + jfif + exif + tabla + datos
    assert sin_metadatos(jpeg) == b"\xff\xd8" + jfif + tabla + datos


def test_cada_sena_va_entre_reposos():
    assert cuadros_del_video(["a", "b", "c"], reposo=2) == ["a", "a", "a", "b", "c", "c", "c"]


def test_las_personas_de_seleccion_y_de_prueba_final_no_se_simulan():
    for persona in ("uaemex-01", "uaemex-10", "uaemex-11"):
        with pytest.raises(SystemExit):
            carpeta(persona)


def vivo_con(eventos):
    """Eventos de la página como tramos de fotos [a, b] (15 fotos por segundo)."""
    return {"fotosPorSegundo": 15, "senas": [
        {"tiempos": [a / 15, b / 15], "tipo": tipo, "probabilidades": p} for a, b, tipo, p in eventos]}


INDICE = {"senas": [{"inicio": 10, "fin": 20}, {"inicio": 40, "fin": 50}, {"inicio": 70, "fin": 80}]}


def test_cada_evento_va_a_la_sena_con_la_que_mas_se_traslapa():
    vivo = vivo_con([(7, 18, "glosa", None), (45, 72, "glosa", None), (90, 95, "glosa", None)])
    por_sena, sueltos = asignar_eventos(vivo, INDICE)
    assert por_sena == [[0], [1], []]
    assert sueltos == [2]


def test_la_sena_sin_cortar_o_tomada_por_deletreo_cuenta_como_error():
    acierta, falla = [0.0, 0.9, 0.1], [0.9, 0.0, 0.1]
    vivo = vivo_con([(8, 21, "glosa", acierta), (38, 52, "glosa", falla), (68, 82, "deletreo", acierta)])
    r, cortada = metricas_tuberia(vivo, INDICE, np.array([1, 1, 1]))
    assert r["top1"] == pytest.approx(1 / 3)
    assert r["top1_en_las_cortadas"] == pytest.approx(1 / 3)
    assert r["eventos_como_deletreo"] == 1
    assert cortada.tolist() == [True, True, True]


def test_b7_exige_velocidad_y_ahorro_sin_perder_exactitud():
    def corrida(fps, busquedas, top1, cortadas):
        return {"rendimiento": {"cuadros_por_segundo": fps,
                                "busquedas_en_recortes_por_cuadro": busquedas},
                "tuberia_completa": {"top1": top1, "cortadas": cortadas, "senas": 100}}

    pasa = comparacion_b7({"camara_x2_anterior": corrida(10, .5, .30, 80),
                           "camara_x2_actual": corrida(12, .3, .295, 80)})
    assert pasa["aceptada"]
    falla = comparacion_b7({"camara_x2_anterior": corrida(10, .5, .30, 80),
                            "camara_x2_actual": corrida(12, .3, .28, 80)})
    assert not falla["aceptada"]


def test_vocabulario_reducido_elige_solo_entre_las_glosas_permitidas():
    P = [[0.5, 0.3, 0.2], [0.6, 0.1, 0.3], None, [0.9, 0.05, 0.05]]
    y = [1, 2, 2, 0]
    # Entre {1, 2}: la 1.ª acierta (0.3 > 0.2), la 2.ª acierta (0.3 > 0.1), la 3.ª no se cortó;
    # la 4.ª (glosa 0) no está en el vocabulario y no cuenta.
    assert top1_en_vocabulario(P, y, [1, 2]) == pytest.approx(2 / 3)
    assert top1_en_vocabulario(P, y, [0, 1, 2]) == pytest.approx(1 / 4)


def test_la_lista_de_grabar_es_la_de_t5_y_todas_existen():
    import json
    from pathlib import Path
    lista = lista_de_grabar()
    assert len(lista) == len(set(lista)) == 39
    vocabulario = json.loads((Path(__file__).resolve().parent.parent / "web" / "vocabulario.json").read_text())
    assert set(lista) <= set(vocabulario["glosas"]), "el grabador rechaza las que no están en el vocabulario"


def test_vocabulario_reducido_mide_la_lista_anterior_con_los_mismos_datos(tmp_path, monkeypatch):
    import json
    from lsm.palabras import simulacion_vivo as sv
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sv, "CARPETA", tmp_path / "sim")
    (tmp_path / "web").mkdir()
    (tmp_path / "web" / "grabar.js").write_text("const PREDETERMINADAS = `A B`;")
    base = tmp_path / "sim" / "uaemex-07"
    base.mkdir(parents=True)
    P = np.array([[.2, .5, .3], [.1, .6, .3], [.5, .1, .4], [.3, .3, .4]])
    np.savez(base / "python.npz", P=P, y=np.array([0, 1, 2, 2]), glosas=np.array(["A", "B", "C"]))
    (base / "indice.json").write_text(json.dumps({"senas": []}))
    anterior = tmp_path / "anterior.json"
    anterior.write_text(json.dumps({"vocabulario": ["B", "C"], "fuera_del_modelo": ["Z"]}))
    sv.vocabulario_reducido(["cuadros"], tmp_path / "salida.json", anterior)
    r = json.loads((tmp_path / "salida.json").read_text())
    # Lista nueva {A, B}: cuentan las señas 0 y 1; la 0 elige B (0.5 > 0.2) y falla, la 1 acierta.
    assert r["vocabulario"] == ["A", "B"]
    assert r["media"]["python"]["vocabulario"] == pytest.approx(0.5)
    # Lista anterior {B, C} con las mismas probabilidades: cuentan 1, 2 y 3, y aciertan las tres.
    assert r["lista_anterior"]["vocabulario"] == ["B", "C"]
    assert r["lista_anterior"]["fuera_del_modelo"] == ["Z"]
    assert r["lista_anterior"]["media"]["python"]["vocabulario"] == pytest.approx(1.0)
    assert r["lista_anterior"]["media"]["python"]["todas"] == r["media"]["python"]["todas"]
