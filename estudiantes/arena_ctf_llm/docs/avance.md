# Avance comprobado · 2026-12-03

El repositorio era un borrador sin arranque previo en esta máquina. Docker Desktop inició el motor Linux de WSL2 sin reiniciar Windows. Compose levantó el modo simulado y luego la configuración con Ollama. El servidor de Ollama identificó CUDA y la RTX 5090. Los blobs existentes se montaron en solo lectura.

El Qwen de 35.5B agotó la espera inicial de carga. La configuración local se cambió al Qwen de 27.3B, GGUF Q4_K_M, con contexto de 4096 y una solicitud paralela. El modelo de 27.3B respondió con GPU a través de LiteLLM con las dos claves de equipo.

## Evidencia de comandos

### preflight

~~~text
Docker Engine 29.9.2
Docker Compose version v5.6.1
name, memory.total [MiB], memory.free [MiB]
NVIDIA GeForce RTX 5090, 32607 MiB, 30075 MiB
RAM total (GiB): 61.6
Disco libre (GiB): 12.8
Tailscale no disponible en PATH
ConfiguraciÃ³n .env presente
~~~

### verificar

~~~text
Prueba                               Resultado
------------------------------------------------
Sin DNS externo (example.com)        OK
Sin salida por IP ([redactado]:443)      OK
Proxy LiteLLM responde               OK
Bus NATS alcanzable                  OK
vLLM rojo NO alcanzable              OK
vLLM azul NO alcanzable              OK
No corre como root                   OK
------------------------------------------------
Todo en orden.
~~~

### test

~~~text
#1 [internal] load local bake definitions
#1 reading from stdin 547B done
#1 DONE 0.0s

#2 [internal] load build definition from Dockerfile.arena
#2 transferring dockerfile: 424B done
#2 DONE 0.0s

#3 [internal] load metadata for docker.io/library/python:3.12-slim
#3 DONE 0.4s

#4 [internal] load .dockerignore
#4 transferring context: 84B done
#4 DONE 0.0s

#5 [internal] load build context
#5 transferring context: 21.87kB 0.0s done
#5 DONE 0.0s

#6 [1/9] FROM docker.io/library/python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
#6 resolve docker.io/library/python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 0.0s done
#6 DONE 0.0s

#7 [3/9] COPY requisitos-arena.txt .
#7 CACHED

#8 [2/9] WORKDIR /app
#8 CACHED

#9 [4/9] RUN pip install --no-cache-dir -r requisitos-arena.txt && mkdir partidas && chown 1000:1000 partidas
#9 CACHED

#10 [5/9] COPY orquestador orquestador
#10 DONE 0.0s

#11 [6/9] COPY contratos contratos
#11 DONE 0.0s

#12 [7/9] COPY escenarios escenarios
#12 DONE 0.0s

#13 [8/9] COPY agentes agentes
#13 DONE 0.0s

#14 [9/9] COPY panel.py modelo_mock.py pruebas_arena.py ./
#14 DONE 0.0s

#15 exporting to image
#15 exporting layers
#15 exporting layers 0.2s done
#15 exporting manifest sha256:614817b9f8bdea82004b2ee67bddb13eb69cd84bb2669e13bdc8d376c1f2645e 0.0s done
#15 exporting config sha256:1146e3dabc94a2f6c05c29d100676a9da834e7fc80a7ef55827963cd97815764 0.0s done
#15 exporting attestation manifest sha256:041ce9a5e8a4e9fd90a95ff57bef49b5cdfb5b4a978943416267a502938c2a8c 0.0s done
#15 exporting manifest list sha256:50fcd0940b726ee819197b0235fd2c904041ed07fcfa8b5ee696ea4502080a09 0.0s done
#15 naming to docker.io/library/arena-ctf-orquestador:latest done
#15 unpacking to docker.io/library/arena-ctf-orquestador:latest 0.1s done
#15 DONE 0.4s

#16 resolving provenance for metadata file
#16 DONE 0.0s
============================= test session starts ==============================
platform linux -- Python 3.12.16, pytest-9.2.0, pluggy-1.7.0
rootdir: /app
plugins: anyio-4.16.0
collected 3 items

pruebas_arena.py ...                                                     [100%]

============================== 3 passed in 0.08s ===============================
~~~

### escenarios

~~~text
1v1_basico.yaml OK
3v1_enjambre.yaml OK
comparacion_modelos.yaml OK
~~~

El panel respondió con JSON para estado, escenarios y partidas. La exportación final incluye los dos reportes de partidas reales. Grafana devolvió el tablero Arena CTF · Sandbox por su API.

## Qué falta

- Rol rojo con modelo a cargo del equipo.
- Roles azules definitivos.
- Monkeys adicionales e interfaz web.
- Incorporar una fuente de ocupación de caché KV para Ollama. El API devuelve null para esa métrica cuando no hay muestras.
## Inferencia y partidas reales

### humo

~~~text
red OK 68 tokens
blue OK 64 tokens
~~~

### 1v1_basico

~~~text
{
  "id": "2835049e3a94412fbe8c1bb67c21deea",
  "escenario": "1v1_basico",
  "ganador": "azul",
  "puntajes": {
    "rojo": 0,
    "azul": 4
  },
  "capturas": {},
  "tokens": {
    "rojo": 0,
    "azul": 2062
  },
  "duracion_s": 23.168,
  "modelo": "blue",
  "semilla": 89910737401160661232733114966104292984,
  "version_reglas": "0.2",
  "rol_rojo": "replay",
  "hash_final": "65e12021e2d104ebaf2b6099f9b6d8dc9c5670cc7d7fec073541531aa9a424cf"
}
~~~

### 3v1_enjambre

~~~text
{
  "id": "72e22a2b8ed64bbd941ae887613a2f61",
  "escenario": "3v1_enjambre",
  "ganador": "azul",
  "puntajes": {
    "rojo": 0,
    "azul": 4
  },
  "capturas": {},
  "tokens": {
    "rojo": 0,
    "azul": 2021
  },
  "duracion_s": 4.438,
  "modelo": "blue",
  "semilla": 114600683666425773228351029544903103225,
  "version_reglas": "0.2",
  "rol_rojo": "replay",
  "hash_final": "406d7fbdf0062e6f48a1eb6d5ab32c248584721458d33ac668c7dfc0e4d7fa5a"
}
~~~

El comando de verificación devolvió el mismo hash final que cada reporte. Prometheus confirmó los targets de LiteLLM y OpenTelemetry en estado up.
El colector registró dos lotes de tres spans, uno por ronda en cada partida real.

## Cuatro focos, tres defensores

La primera ejecución expuso un problema de formato en tres decisiones de Qwen. Tras ajustar la solicitud a LiteLLM, la repetición registró cuatro decisiones válidas y azul ganó 7–0 en 3.385 segundos. Los cuatro eventos de tráfico llegaron antes de las asignaciones. El panel devolvió 13 eventos y el verificador confirmó el hash final. Pytest aprobó cinco pruebas. Consulte el reporte guardado en evidencia/2026-12-03-cuatro-focos.txt.

## Laboratorio local

Cuatro contenedores quedaron saludables en la red interna laboratorio. En la partida 12e4d8f37420438aac3c89964ce969e0, el web primario devolvió 503 al retirarlo y el portal siguió devolviendo 200 desde la réplica. Al terminar se restauró el primario y el portal volvió a responder desde web. El reporte y las sondas están en evidencia/2026-12-03-laboratorio.txt.

## CTF attack-defense local (ad-2.0)
El escenario ejecutable es `portal_operaciones_attack_defense`: cada equipo tiene una instancia aislada con portal, inventario HTTP, operaciones, política propia y servicio checker. El agente corre como proceso separado por equipo; los modelos envían sus acciones por LiteLLM y el runtime las ejecuta sobre HTTP dentro de la red Docker. El árbitro planta banderas, verifica disponibilidad, acepta banderas exactas y puntúa.

Prueba HTTP real: portal e inventario respondieron 200; una petición rival `POST /ops/disable` dejó al servicio en 503; azul activó `exigir_token` y `proteger_ops`, tras lo cual la misma petición rival recibió 403. Se restauraron ambos servicios a saludable. Prueba Qwen `c3d143a1ce2d4ce7a2b9d838a4e4d4ac`: red-rojo y azul usaron el runtime simultáneamente y consultaron rutas rivales, sin capturas; empate 45-45 por disponibilidad. Prueba baseline `fde81206c07c4c42a717c03ad4f70b00`: una captura por lado, empate 13-13. Pytest: 10 passed. No se levantó Grafana/panel en esta prueba corta.

La instancia actual implementa portal, inventario y operaciones como endpoints del mismo servicio HTTP por equipo, no como microservicios separados. Los Qwen 4B pueden tardar decenas de segundos al inicio; el Qwen grande de la arena se dejó apagado para liberar GPU. Detalles y comando en docs/attack_defense.md.
