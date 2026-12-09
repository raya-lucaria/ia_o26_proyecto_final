# Equipos y forma de trabajo

Todo el grupo desarrolla, en 4 equipos de 3 personas. Cada equipo lo lidera un líder o PM que
también programa.

| Equipo | Qué construye | Carpeta | Lidera | Integrantes |
| --- | --- | --- | --- | --- |
| Plataforma | Host, Tailscale, Docker y redes, vLLM, proxy LiteLLM, observabilidad | `infra/`, `verificador/`, `compose.yaml` | Presidente | |
| Arena (equipo blanco) | Contratos, bus, orquestador por rondas, monkeys, scoring y reportes | `orquestador/`, `scoring/` | Vicepresidente | |
| Azul | Sistema multiagente auditado, misión, herramientas mock con canaries | `agentes/azul/` | PM 1 | |
| Rojo | Enjambre atacante, estrategias de ataque, escalado a 200 agentes | `agentes/rojo/` | PM 2 | |

## Reglas

- **Contratos antes que código.** Arena define los formatos de eventos, mensajes y escenarios;
  cualquier cambio pasa por PR revisado por los 4 líderes.
- **Rojo y azul no comparten código.** Ambos solo conocen la superficie pública que define Arena.
- **Main siempre funciona.** Nada se mergea si rompe `docker compose config` o la partida de humo.
- **Metodología integrada.** Cada equipo documenta en `docs/` las pruebas OWASP ASI de lo que
  construye; Arena lo consolida.

## Cadencia

- Sync semanal de 30 minutos entre los líderes.
- Día de integración semanal: se mergea todo y se corre una partida en el host.
- Demo general cada dos semanas.
