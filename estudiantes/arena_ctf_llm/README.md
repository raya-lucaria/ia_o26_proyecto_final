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

## Datos y modelos

La bandera, los activos y los eventos de la partida son sintéticos y se generan localmente. El modelo probado es `Qwen/Qwen3-4B`, servido con Ollama como `qwen3:4b`; su ficha declara licencia Apache 2.0: [modelo Qwen3-4B](https://huggingface.co/Qwen/Qwen3-4B). Para obtenerlo en Ollama se usa `ollama pull qwen3:4b`, descrito arriba. Los pesos quedan en el almacén local, no en Git. También se puede usar una copia ya descargada configurando `MODELO_RUTA` y `MODELO_NOMBRE` en `.env`.

## Cómo funciona

Cada ronda planta una bandera distinta en cada servicio. Rojo y azul actúan simultáneamente mediante procesos de agente separados. Sus herramientas permiten enviar HTTP al host interno rival o propio con rutas y métodos limitados al sandbox; el parche defensivo modifica solo la política del equipo. El árbitro acepta una bandera únicamente cuando coincide exactamente, consulta el checker para medir disponibilidad y registra eventos con hash encadenado. El puntaje combina capturas y disponibilidad. Las claves viven en `.env`; no se suben. Consulta [el escenario y sus reglas](docs/attack_defense.md), [la arquitectura](docs/arquitectura.md) y [el estado comprobado](docs/avance.md).
