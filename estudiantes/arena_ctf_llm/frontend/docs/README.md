# Documentación del frontend

Guía para quien desarrolle pantallas de la Arena CTF. No se sirve en ninguna ruta: se lee aquí.

| Documento | Qué tiene |
| --- | --- |
| [guia-diseno.md](guia-diseno.md) | Principios, tokens, tipografía, pantallas, patrones, vocabulario, datos y API, accesibilidad y reglas para contribuir. |
| [componentes.md](componentes.md) | Cada componente: para qué sirve, import, props y variantes, ejemplo y su equivalente en la maqueta. |
| [referencia/propuesta_a3_escenarios.html](referencia/propuesta_a3_escenarios.html) | **El modelo visual:** la Propuesta A 3.0 «Arena por escenarios». Ábrelo en el navegador. Copia congelada de la maqueta elegida; no se edita. |

Código:

- `src/styles/tokens.css`: la única fuente de tokens (claro y oscuro).
- `src/components/ui/`: primitivos (§0 de la maqueta: clases base, `.pa2-*` y `.v3-*`).
- `src/components/arena/`: componentes propios de la arena (franja, columnas, tarjeta de agente, inspector y marco).
- `src/pages/`: las pantallas (Partidas, Partida, Escenarios, Agentes y Sandbox) y la navegación por hash (`comun.tsx`).
- `src/lib/api.ts`: cliente de la API del panel con respaldo de evidencia. `src/lib/eventos.ts`: tipos de eventos de los tres motores, eje de tiempo y puntaje en cualquier instante.
- `src/data/`: evidencia guardada (dos partidas attack-defense), fichas de escenarios y definiciones de agentes copiadas literal del backend.
- `src/lib/utils.ts`: `cn()`. `src/lib/theme.ts`: tema claro, oscuro o sistema.

Comandos, desde `frontend/`: `npm run dev`, `npm run typecheck`, `npm run test`, `npm run build`.
