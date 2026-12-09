# Corrida de Docker, 6 de diciembre de 2026

Después de integrar la rama de otro integrante (commit `02ccab7` en `entrega`) se corrió Docker en la computadora de
José Malfavaun (macOS, Docker Desktop), desde `estudiantes/doom_bash_ia/`. Es lo mismo que hace el check de la entrega
(`config` y `build`), más el arranque.

| Comando | Resultado |
|---|---|
| `docker compose -f compose.yaml config -q` | Sin errores |
| `docker compose -f compose.yaml build` | Construye las dos imágenes, `doom_bash_ia-game` y `doom_bash_ia-game-master`: 25 pasos, 94.4 s |
| `docker compose up --build` | Levanta los dos contenedores; el juego queda en http://localhost:8000 y el servidor del Game Master en el puerto 3001 (WebSocket) |
| `curl -s -o /dev/null -w "%{http_code}\n" http://localhost:8000` | `200` |

Líneas relevantes de la salida de `docker compose up`:

```text
game-1         |   ➜  Local:   http://localhost:8000/
game-master-1  | [game-master] http://localhost:3001 (CORS http://localhost:8000, TTS off, Ollama http://ollama:11434, model llama3.2:3b)
game-master-1  | [server] ws://0.0.0.0:3001 (WebSocket multiplayer, 20 Hz)
```

El narrador con modelo local (perfil `llm`) no se probó en esta corrida.
