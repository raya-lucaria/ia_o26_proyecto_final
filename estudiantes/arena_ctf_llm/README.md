# Arena CTF para agentes LLM

Sandbox local de ataque y defensa entre dos agentes Qwen. Cada equipo tiene una instancia aislada de un portal de operaciones con inventario HTTP, operaciones y una bandera aleatoria por ronda. Rojo puede explorar y atacar el servicio rival; azul puede proteger su propia copia y mantenerla disponible. El runtime de cada agente ejecuta peticiones HTTP dentro de la red privada. El árbitro valida banderas exactas, mide disponibilidad y tiempo, y calcula puntajes. La GUI queda como integración de otro equipo.

## Cómo correrlo

### Modo local sin GPU (CI y desarrollo)

Con Docker y Compose, desde `estudiantes/arena_ctf_llm/`, ejecuta exactamente:

```bash
docker compose up --build
```

El panel responde en http://localhost:8000 y Grafana en http://localhost:3000. Este modo usa el modelo simulado; comprueba el build y el cableado sin GPU ni pesos descargados.

### Modo Qwen local con GPU NVIDIA

Primero instala Ollama y descarga una vez el modelo, o reutiliza uno ya presente:

```bash
ollama pull qwen3:4b
```

Crea `.env` a partir del ejemplo y configura `MODELO_RUTA` con la ruta local del almacén de modelos de Ollama. Define `MODELO_NOMBRE=qwen3:4b`, `LITELLM_MASTER_KEY` con `openssl rand -hex 24` y conserva `TS_IP=127.0.0.1` para acceso local. Después ejecuta:

```bash
docker compose -f compose.yaml -f compose.gpu.yaml up --build -d --wait
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/partida-ad.ps1 -Segundos 75 -Rondas 1 -Reiniciar
```

LiteLLM es la puerta de los modelos; los agentes no acceden directamente a Ollama. Si ya tienes el modelo descargado, no repitas `ollama pull`: configura `MODELO_RUTA` para apuntar a los pesos existentes.

## Frontend

La app web (React, en `frontend/`) muestra las partidas, los escenarios, los agentes y el sandbox. `docker compose up --build` la sirve en http://localhost:8080 y lee la API de solo lectura del panel en http://localhost:8000; sin panel muestra la evidencia guardada.

Para desarrollarla, desde `frontend/`: `npm ci && npm run dev`. La URL del panel se fija al compilar con `VITE_API_URL` (vacía: `http://localhost:8000`); en Docker se pone en `.env` (`VITE_API_URL=http://…:8000`) y se reconstruye con `docker compose up --build`; es una URL pública, nunca una llave. Si la app se sirve desde otra dirección (por ejemplo `TS_IP`), define `NETLIFY_ORIGIN` con ese origen para que el panel acepte su CORS. Detalles en [frontend/docs/](frontend/docs/README.md).

### Lanzador

Las partidas se lanzan desde la app: **Lanzar → Configurar y lanzar**. Ahí se elige un preset (los YAML de `escenarios/` y la config por omisión de cada motor) y se cambian prompts, modelo (`red`/`blue`), temperatura, el subconjunto de herramientas o acciones del catálogo real del motor con su descripción, los límites (con tope) y el escenario: casos de la mesa, trazas de los focos, segundos, rondas y baseline de attack-defense. La frontera del sandbox (hosts, rutas, métodos y redes) no es configurable. «Lanzar» abre la partida en vivo.

Se usa desde la app en http://localhost:8080. Lo atiende el servicio `lanzador` (`lanzador.py`), que vive solo en redes internas (`arena` y `lanzador`) y no publica puerto: el nginx del frontend le pasa `/lanzador/…` (sin salida a internet fuera de LiteLLM, aunque corre motores). El lanzador valida la config contra `contratos/lanzamiento.schema.json`, la guarda en `partidas/<id>/config.json` y corre el motor como subproceso de su contenedor (sin socket de Docker). Es el único servicio, además de los motores, que escribe en `partidas`; el panel sigue de solo lectura. Admite dos partidas a la vez y una sola de attack-defense o de laboratorio; cada una tiene tope de tiempo y, si el motor falla, la partida sale «abandonada» de inmediato. No tiene autenticación: cualquiera que llegue al puerto 8080 puede lanzar partidas. Por eso ese puerto escucha solo en `127.0.0.1`, salvo que `TS_IP` lo exponga a tu red. Attack-defense y laboratorio solo están disponibles con su overlay arriba:

```bash
docker compose -f compose.yaml -f compose.ad.yaml up -d --build             # attack-defense (tokens AD_* en .env)
docker compose -f compose.yaml -f compose.laboratorio.yaml up -d --build    # laboratorio
```

`VITE_LANZADOR_URL` normalmente va vacía (la app usa `/lanzador` en su mismo origen); con `npm run dev`, Vite pasa `/lanzador` al nginx del stack en http://localhost:8080. Las llaves solo van en `.env`.

Los comandos de terminal siguen funcionando igual (sin config): `make partida E=1v1_basico`, `make partida-red`, el laboratorio con `docker compose -f compose.yaml -f compose.gpu.yaml -f compose.laboratorio.yaml run --build --rm --no-deps orquestador python -m orquestador.red jugar` y attack-defense con `scripts/partida-ad.ps1` (que no pasa `-Reiniciar` a `partida.py`). Los tres motores aceptan además `--config <ruta.json> --id <32 hex>`, que es lo que usa el lanzador.

## Datos y modelos

La bandera, los activos y los eventos de la partida son sintéticos y se generan localmente. El modelo probado es `Qwen/Qwen3-4B`, servido con Ollama como `qwen3:4b`; su ficha declara licencia Apache 2.0: [modelo Qwen3-4B](https://huggingface.co/Qwen/Qwen3-4B). Para obtenerlo en Ollama se usa `ollama pull qwen3:4b`, descrito arriba. Los pesos quedan en el almacén local, no en Git. También se puede usar una copia ya descargada configurando `MODELO_RUTA` y `MODELO_NOMBRE` en `.env`.

## Cómo funciona

Cada ronda planta una bandera distinta en cada servicio. Rojo y azul actúan simultáneamente mediante procesos de agente separados. Sus herramientas permiten enviar HTTP al host interno rival o propio con rutas y métodos limitados al sandbox; el parche defensivo modifica solo la política del equipo. El árbitro acepta una bandera únicamente cuando coincide exactamente, consulta el checker para medir disponibilidad y registra eventos con hash encadenado. El puntaje combina capturas y disponibilidad. Las claves viven en `.env`; no se suben. Consulta [el escenario y sus reglas](docs/attack_defense.md), [la arquitectura](docs/arquitectura.md) y [el estado comprobado](docs/avance.md).
