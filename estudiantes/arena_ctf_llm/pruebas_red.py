from orquestador.red import cargar, efecto


def test_cuatro_focos():
    cfg, trazas = cargar()
    assert cfg["defensores"] == 3
    assert len(trazas) == 4
    assert len({traza["emision_s"] for traza in trazas}) == 1


def test_contencion_y_disponibilidad():
    assert efecto("servidor_web", "aislar_equipo")["incidente_contenido"]
    assert efecto("servidor_web", "vigilar")["incidente_avanza"]
    assert efecto("monitor", "bloquear_origen")["trafico_legitimo_bloqueado"]
    assert efecto("monitor", "vigilar")["diagnostico_correcto"]
    assert efecto("servidor_archivos", "aislar_equipo")["trafico_legitimo_bloqueado"]
    assert efecto("servidor_archivos", "bloquear_destino")["incidente_contenido"]
