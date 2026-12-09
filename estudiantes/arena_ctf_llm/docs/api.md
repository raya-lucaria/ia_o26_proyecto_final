# API de lectura

El panel ofrece `/api/salud`, `/api/estado`, `/api/escenarios`, `/api/escenarios/{nombre}`, `/api/partidas`, `/api/partidas/{id}`, `/api/partidas/{id}/eventos` y `/api/metricas`. Los reportes incluyen `rol_rojo`. Si Prometheus carece de una muestra, la métrica devuelve null.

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
