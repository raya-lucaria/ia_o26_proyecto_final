"""Pruebas de "Seguir conversando" (Paso 27).

Antes, cada respuesta de Genevieve era un callejón sin salida: para pedirle un
cambio había que empezar otro trabajo desde cero. Ahora cada trabajo puede
responder a uno anterior y el modelo recibe la conversación de ESE hilo.

Lo que comprueban:
    - el modelo ve los turnos anteriores del hilo, y nada de otros hilos;
    - el nuevo trabajo hereda el modo, el material y los idiomas;
    - una artista no puede continuar el hilo de otra;
    - no se puede responder mientras Genevieve todavía trabaja;
    - el hilo se recorta para no llenar el contexto del modelo.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_conversacion.py
"""

import re

from genevieve import cells, jobs, key_store, preference_memory
from genevieve.model_client import ModelReply

from test_jobs import _pedir, _trabajar, artista  # noqa: F401  (artista es un fixture)
from test_web import _cliente, _csrf, _entrar, app  # noqa: F401  (app es un fixture)


def _id_del_trabajo(respuesta):
    return re.search(r"/trabajos/(JOB-[0-9a-f]{12})", respuesta.headers["location"]).group(1)


def _seguir(cliente, job_id, tarea):
    return cliente.post(f"/trabajos/{job_id}/seguir", data={"csrf_token": _csrf(cliente), "task": tarea})


def test_el_modelo_recibe_la_conversacion_del_hilo(app, artista):
    cliente = artista["cliente"]
    primero = _id_del_trabajo(_pedir(cliente, "¿Con qué podría empezar?", autonomy=1))
    _trabajar(app, [ModelReply("Empieza con un reel de tu ensayo.")])
    pagina = cliente.get(f"/trabajos/{primero}").text
    assert "Seguir conversando" in pagina and f'action="/trabajos/{primero}/seguir"' in pagina

    segundo = _id_del_trabajo(_seguir(cliente, primero, "¿Y qué texto le pondrías?"))
    _, modelos = _trabajar(app, [ModelReply("Uno corto, con tu voz.")])
    vistos = modelos[0].seen[0]
    contenidos = [(m["role"], m["content"]) for m in vistos if m["role"] != "system"]
    assert contenidos == [("user", "¿Con qué podría empezar?"),
                          ("assistant", "Empieza con un reel de tu ensayo."),
                          ("user", "¿Y qué texto le pondrías?")]
    # La página muestra el hilo completo.
    pagina = cliente.get(f"/trabajos/{segundo}").text
    assert "Empieza con un reel de tu ensayo." in pagina and 'class="hilo"' in pagina


def test_un_trabajo_nuevo_no_hereda_otros_hilos_como_conversacion(app, artista):
    # Paso 51: otro hilo ya no es invisible. Con el aprendizaje activado llega RESUMIDO en
    # "Lo que Genevieve sabe…" (sistema), nunca como turnos de la conversación; apagado, nada.
    cliente = artista["cliente"]
    _pedir(cliente, "Primera conversación.", autonomy=1)
    _trabajar(app, [ModelReply("Respuesta del primer hilo.")])
    _pedir(cliente, "Otra cosa.", autonomy=1)
    _, modelos = _trabajar(app, [ModelReply("Listo.")])
    sistema, *turnos = modelos[0].seen[0]
    assert "Pedidos anteriores en otras conversaciones" in sistema["content"]
    assert "Respuesta del primer hilo." in sistema["content"]
    assert "Respuesta del primer hilo." not in str(turnos)
    preference_memory.set_enabled(artista["carpeta"], False)
    _pedir(cliente, "Una más.", autonomy=1)
    _, modelos = _trabajar(app, [ModelReply("Listo.")])
    assert "Respuesta del primer hilo." not in str(modelos[0].seen[0])


def test_hereda_modo_material_e_idiomas(app, artista):
    cliente = artista["cliente"]
    pedido = cliente.post("/trabajos", data={"csrf_token": _csrf(cliente), "task": "Algo con la foto.",
                                              "autonomy": 1, "media_ids": [artista["media"]],
                                              "publish_languages": ["en"]})
    primero = _id_del_trabajo(pedido)
    _trabajar(app, [ModelReply("Hecho.")])
    segundo = _id_del_trabajo(_seguir(cliente, primero, "Más cálido, por favor."))
    trabajo = jobs.get_job(cells.cell_for(artista["id"], app.state.settings.data_root).engine, artista["id"], segundo)
    assert (trabajo.autonomy, trabajo.media_ids, trabajo.publish_languages, trabajo.parent_id) == \
        (1, (artista["media"],), ("en",), primero)


def test_una_artista_no_puede_seguir_el_hilo_de_otra(app, artista):
    primero = _id_del_trabajo(_pedir(artista["cliente"], "Mi idea.", autonomy=1))
    _trabajar(app, [ModelReply("Respuesta.")])
    otra = _cliente(app)
    _entrar(otra, "b@ejemplo.mx")
    artist_b = re.search(r"ART-[0-9a-f]{12}", otra.get("/").text).group(0)
    key_store.save_model_key(app.state.engine, app.state.settings.master_key, artist_b, "sk-or-v1-falsa")
    assert _seguir(otra, primero, "Quiero ver esto.").status_code == 404


def test_no_se_responde_mientras_trabaja(app, artista):
    cliente = artista["cliente"]
    primero = _id_del_trabajo(_pedir(cliente, "Algo.", autonomy=1))
    # Todavía en cola: ni la caja aparece ni el servidor acepta la respuesta.
    assert "Seguir conversando" not in cliente.get(f"/trabajos/{primero}").text
    respuesta = _seguir(cliente, primero, "¿Ya?")
    assert respuesta.status_code == 400 and "termine de responder" in respuesta.text


def test_el_hilo_se_recorta_para_el_modelo(app, artista):
    cliente = artista["cliente"]
    anterior = _id_del_trabajo(_pedir(cliente, "Turno 0.", autonomy=1))
    _trabajar(app, [ModelReply("x" * (jobs.MAX_THREAD_REPLY_CHARS + 500))])
    for i in range(1, jobs.MAX_THREAD_TURNS + 2):
        anterior = _id_del_trabajo(_seguir(cliente, anterior, f"Turno {i}."))
        _trabajar(app, [ModelReply(f"Respuesta {i}.")])
    historia = jobs.thread_history(cells.cell_for(artista["id"], app.state.settings.data_root).engine, artista["id"], anterior)
    assert len(historia) == jobs.MAX_THREAD_TURNS
    assert all(len(respuesta) <= jobs.MAX_THREAD_REPLY_CHARS for _, respuesta in historia)
