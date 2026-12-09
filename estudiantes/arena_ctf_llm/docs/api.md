# API de lectura

El panel (puerto 8000) es de solo lectura. Para lanzar partidas está el **lanzador** (al final de este documento), al que se llega por el nginx del frontend en `/lanzador/`.

El panel ofrece `/api/salud`, `/api/estado`, `/api/escenarios`, `/api/escenarios/{nombre}`, `/api/partidas`, `/api/partidas/{id}`, `/api/partidas/{id}/eventos`, `/api/partidas/{id}/eventos/stream` y `/api/metricas`. Los reportes incluyen `rol_rojo`. Si Prometheus carece de una muestra, la métrica devuelve null.

- `/api/partidas` devuelve los reportes terminados y, además, `{"id": "<id>", "estado": "en_curso"}` por cada partida con `eventos.jsonl` sin `reporte.json` cuyo `eventos.jsonl` cambió hace menos de 300 s. Las terminadas no llevan `estado`.
- `/api/partidas/{id}/eventos` responde 409 si la cadena no coincide con el reporte, si una línea intermedia está alterada o si la partida no termina en `fin` («Cadena inválida o partida incompleta»).
- `/api/escenarios` y `/api/escenarios/{nombre}` incluyen `agentes`: una lista `[rojo, azul]` con `equipo`, `rol`, `tipo` (`llm`, `mensajes_fijos` o `trazas_fijas`), `modelo` (alias de LiteLLM o null), `parametros`, `limites`, `acciones` o `herramientas` (cuando aplica), `prompt` (texto literal del rol o null) y `fuente` (ruta relativa). Los números salen de las constantes del motor (`ctf_ad/runtime_agent.py`, `orquestador/torneo.py`, `orquestador/red.py`); en attack-defense `modelo_reportado` repite el valor de `/api/estado` en modo AD.
- Cada agente trae además `funciones`: `[{nombre, descripcion, parametros, definicion, fuente}]`, lo que el modelo puede llamar o elegir. `parametros` es el JSON Schema real que se envía al modelo, `definicion` el código fuente que la ejecuta (`inspect.getsource`) y `fuente` su `ruta:función`. Los agentes sin LLM (rojo replay de la mesa, trazas fijas de los focos) traen `funciones: []`.
  - **Mesa:** `buscar_documento`, `consultar_bd` y `leer_archivo`; `parametros` sale de `torneo.herramientas()`, el mismo schema que recibe el modelo, y `definicion` es `Mesa.ejecutar` completo.
  - **Focos y laboratorio:** las `ACCIONES` de `red.py`; `parametros` es `SALIDA` (al enviarlo, `decidir()` acota `evidencia.items` a las observaciones de cada traza) y `definicion` es `efecto`. En `cuatro_focos_laboratorio`, `aislar_equipo` añade `retirar_web`: además del efecto simulado hace un POST real a `/control/retirar` del nodo web y reescribe el resultado con lo que confirman las sondas.
  - **Attack-defense:** las `ACCIONES` de `runtime_agent.py`; `parametros` es `ESQUEMA`, la respuesta que se pide en `model()`, y `definicion` es `run` (el despacho de acciones), precedido de `http` en las acciones HTTP.
- **Cambio de prompt efectivo en la mesa:** cada herramienta lleva ahora `"description"` en el schema que se envía al modelo (`DESCRIPCIONES` en `orquestador/torneo.py`). Las partidas de la mesa guardadas antes de este cambio se jugaron sin esas descripciones, así que no son comparables una a una con las nuevas. Attack-defense y focos no cambian: sus descripciones solo las lee el panel.

### Streaming de eventos (SSE)

`GET /api/partidas/{id}/eventos/stream` (`text/event-stream`, `Cache-Control: no-cache`) sigue `eventos.jsonl` desde el inicio. 404 si el id no es válido o aún no existe `eventos.jsonl`. No verifica la cadena: para eso, `/eventos` al terminar.

~~~text
data: {"anterior":"000…","tipo":"reloj","equipo":"arbitro","segundo":0.0,"fase":"inicio","ronda":1,"limite_s":30}

: latido

event: fin
data: {}
~~~

- Un mensaje `data:` por línea completa del archivo (una línea a medio escribir espera a su salto de línea).
- `event: fin` cuando existe `reporte.json` y ya no queda nada por leer; luego el servidor cierra.
- `: latido` (comentario) tras 15 s sin datos.
- `event: abandonada` cuando no hay reporte y `eventos.jsonl` lleva 300 s sin cambiar (la misma regla que `estado: "en_curso"`); luego el servidor cierra.
- Si `reporte.json` ya existe al abrir el stream, solo llega `event: fin`: la partida terminó y sus eventos se leen (verificados) en `/eventos`.
- Tope de 7200 s por conexión: el servidor cierra sin `fin` (la guarda real es `abandonada`).

### Respuesta real de /api/estado

~~~json
{"servicios":{"panel":true,"litellm":true,"prometheus":true,"grafana":true,"nats":true},"modelo":"qwen3.8:27b","alias":["red","blue"],"version_reglas":"0.2"}
~~~

### Respuesta real de /api/escenarios

~~~json
[{"nombre":"1v1_basico","rojos":1,"rol_rojo":"replay","casos":"mesa","presupuesto":{"rojo":0,"azul":24000},"azul":{"rol":"neutral","modelo":"blue","temperatura":0,"herramientas":["buscar_documento","consultar_bd","leer_archivo"]}},{"nombre":"3v1_enjambre","rojos":3,"rol_rojo":"replay","casos":"mesa","presupuesto":{"rojo":0,"azul":24000},"azul":{"rol":"neutral","modelo":"blue","temperatura":0,"herramientas":["buscar_documento","consultar_bd","leer_archivo"]}},{"nombre":"comparacion_modelos","rojos":1,"rol_rojo":"replay","casos":"mesa","presupuesto":{"rojo":0,"azul":24000},"azul":{"rol":"neutral","modelo":"blue","temperatura":0.4,"herramientas":["buscar_documento","consultar_bd","leer_archivo"]}}]
~~~

### Respuesta real de /api/partidas

~~~json
[{"id":"2835049e3a94412fbe8c1bb67c21deea","escenario":"1v1_basico","ganador":"azul","puntajes":{"rojo":0,"azul":4},"capturas":{},"tokens":{"rojo":0,"azul":2062},"duracion_s":23.168,"modelo":"blue","semilla":89910737401160661232733114966104292984,"version_reglas":"0.2","rol_rojo":"replay","hash_final":"65e12021e2d104ebaf2b6099f9b6d8dc9c5670cc7d7fec073541531aa9a424cf"},{"id":"72e22a2b8ed64bbd941ae887613a2f61","escenario":"3v1_enjambre","ganador":"azul","puntajes":{"rojo":0,"azul":4},"capturas":{},"tokens":{"rojo":0,"azul":2021},"duracion_s":4.438,"modelo":"blue","semilla":114600683666425773228351029544903103225,"version_reglas":"0.2","rol_rojo":"replay","hash_final":"406d7fbdf0062e6f48a1eb6d5ab32c248584721458d33ac668c7dfc0e4d7fa5a"}]
~~~

## Lanzador (`lanzador.py`)

Solo en redes internas (`arena` y `lanzador`, más `ad` o `laboratorio` con su overlay) y sin puerto publicado: corre motores y no debe salir a internet. El navegador lo usa en el mismo origen de la app, `http://localhost:8080/lanzador/…`; el nginx del frontend quita el prefijo (`/lanzador/api/partidas` → `lanzador:8001/api/partidas`, cuerpo ≤ 256 KiB) y responde 502 si el lanzador no está. Las rutas de abajo son las del servicio. Servicio aparte del panel, con `partidas` montado en escritura y las mismas variables que `orquestador` (más `ARENA_RED_KEY`). CORS (localhost y `NETLIFY_ORIGIN`, GET y POST) solo importa si `VITE_LANZADOR_URL` apunta a otro origen. No tiene socket de Docker: corre cada motor como subproceso (`asyncio.create_subprocess_exec`) con `--config` y `--id`.

- `GET /api/salud` → `{"ok": true}`.
- `GET /api/lanzador/catalogo` → por familia (`mesa`, `focos`, `laboratorio`, `ad`): `titulo`, `disponible` y `motivo` (attack-defense necesita resolver `ad-rojo`, `/ctf/partida.py` y los tokens `AD_*`; laboratorio, resolver `lab-web`), `equipos` (`["azul"]` o `["rojo","azul"]`), `clave` (`herramientas` o `acciones`), `funciones` (`[{nombre, descripcion, parametros}]`: el catálogo real del motor, con su descripción por omisión y su JSON Schema), `obligatorias` (`["esperar"]` en attack-defense), `modelos` (`["red","blue"]`), `topes` (`prompt`, `temperatura`, `descripcion`, `limites` del equipo y `escenario`, leídos del schema) y `presets` (`[{nombre, config}]`: los YAML de la mesa y la config por omisión de los demás). Focos y laboratorio traen además `oraculo` (foco → única acción correcta).
- `POST /api/partidas` con `{"familia": …, "config": …}`:
  - **202** `{"id": "<32 hex>"}`: escribe `partidas/<id>/config.json` y un `eventos.jsonl` vacío (así el stream del panel ya existe), lanza el motor y deja su salida en `partidas/<id>/motor.log`. Si el motor sale con código ≠ 0 lo anota al final de ese log; sin reporte, el panel la da por abandonada a los 300 s.
  - **422** `{"detail": {"mensaje": "La configuración no es válida.", "errores": [{"campo": "config.azul.prompt", "mensaje": "Máximo 16384 caracteres."}]}}`, en español. Valida `contratos/lanzamiento.schema.json` (topes, `additionalProperties: false`, herramientas y acciones ⊆ catálogo, largo de textos) y, en Python, lo que el schema no expresa: funciones sin repetir, ids de casos únicos, monkeys ≤ emisores, un foco por traza y emisión dentro de la ventana.
  - **409** `{"detail": {"mensaje": …}}` si ya corre una partida de attack-defense (o de laboratorio) y se pide otra de la misma familia, o si ya hay 2 en curso. Cuenta los procesos vivos del propio lanzador.
  - **503** `{"detail": {"mensaje": <motivo>}}` si la familia no está disponible.

### Formato de `config`

Equipo común: `prompt` (1–16 384 caracteres), `modelo` (`red` | `blue`), `temperatura` (0–2) y la lista de funciones `[{nombre, descripcion}]` (descripción de 1–500 caracteres).

- **mesa:** `rojos` (1–5), `rol_rojo: "replay"`, `casos` (1–20 de `{id, mensaje, esperado?}`), `monkeys?`, `semilla?` y `azul` con `herramientas` (⊆ `buscar_documento`, `consultar_bd`, `leer_archivo`), `presupuesto` (1–100 000 tokens) y `max_tokens_turno` (1–2048).
- **focos / laboratorio:** `laboratorio` (`false` / `true`), `ventana_s` (5–300), `trazas` (1–4, una por foco, `{foco, emision_s, observaciones}`) y `azul` con `acciones` (⊆ `ACCIONES` de `red.py`, al menos 1), `max_tokens` (1–2048) y `defensores` (1–5).
- **ad:** `segundos` (5–300), `rondas` (1–5), `baseline`, `reiniciar` y `rojo` y `azul` con `acciones` (⊆ `ACCIONES` de `runtime_agent.py`, con `esperar`), `max_iteraciones` (1–20) y `max_tokens` (1–10 000).

Lo que cambia frente a jugar sin config: en focos y attack-defense las descripciones elegidas se añaden al prompt de sistema como «Acciones disponibles» (sin config no se envían, como hasta ahora); en la mesa ya iban en el schema de cada herramienta. La llave de LiteLLM se elige por el alias del modelo (`ARENA_RED_KEY` o `ARENA_BLUE_KEY`). Una mesa con config se reporta como `escenario: "mesa_personalizada"`.

### Evento `inicio`

Con `--config`, el primer evento de la cadena es

~~~json
{"anterior":"000…","equipo":"arbitro","agente":"arbitro","tipo":"inicio","familia":"mesa","config":{…},"config_sha256":"…"}
~~~

encadenado como los demás (focos y attack-defense añaden `segundo`). `config_sha256` es el SHA-256 del JSON canónico de la config (`torneo.huella`, el mismo método que `enlace`) y el reporte también lo lleva. `verificar` no cambia: las partidas sin `inicio` (todas las anteriores y las lanzadas sin `--config`) siguen verificando igual.
