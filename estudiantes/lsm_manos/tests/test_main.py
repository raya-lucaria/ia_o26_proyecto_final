"""El contenedor debe servir la página después de obtener los modelos ausentes."""

import http.client
import threading

import main


def test_arranque_descarga_solo_faltantes_y_sirve_web(tmp_path, monkeypatch):
    web = tmp_path / "web"
    web.mkdir()
    (web / "index.html").write_text("<!doctype html><title>Demo</title>")
    modelos = tmp_path / "modelos"
    modelos.mkdir()
    propio = modelos / "animaciones.json"
    propio.write_text('{"propio": true}')
    llamadas = []

    def descargar_falsos(destino, nombres):
        llamadas.append(list(nombres))
        for nombre in nombres:
            (destino / nombre).write_text(nombre)

    monkeypatch.setattr(main, "descargar", descargar_falsos)
    servidor = main.crear_servidor(tmp_path, host="127.0.0.1", puerto=0)
    hilo = threading.Thread(target=servidor.serve_forever)
    hilo.start()
    try:
        conexion = http.client.HTTPConnection("127.0.0.1", servidor.server_port, timeout=3)
        conexion.request("GET", "/")
        respuesta = conexion.getresponse()
        assert respuesta.status == 302
        assert respuesta.getheader("Location") == "/web/"
        respuesta.read()
        conexion.request("GET", "/web/")
        respuesta = conexion.getresponse()
        assert respuesta.status == 200
        assert b"Demo" in respuesta.read()
        conexion.close()
    finally:
        servidor.shutdown()
        servidor.server_close()
        hilo.join(timeout=3)

    assert llamadas == [[nombre for nombre in main.MODELOS if nombre != "animaciones.json"]]
    assert propio.read_text() == '{"propio": true}'
