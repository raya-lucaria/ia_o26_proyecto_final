# Cuatro focos, tres defensores

Cuatro fuentes emiten telemetría sintética al mismo tiempo. Tres investigadores azules toman focos de una cola compartida, cada uno con su propia llamada al alias `blue` por LiteLLM. La cuarta investigación espera a que quede libre un investigador. El escenario termina cuando se procesan los cuatro focos o vence el plazo de 120 segundos.

Las trazas están en `escenarios/red/trazas/`. Incluyen un monitor autorizado, conexiones fallidas desde un origen externo, un incidente en el servidor web con una alerta simulada del IDS y una transferencia saliente no autorizada. El motor ejecuta las decisiones sobre un modelo simulado de red. No emite tráfico de intrusión. Los tres investigadores pueden compartir el mismo servidor físico de Qwen.

Azul suma dos puntos por incidente contenido y un punto si deja operar el monitor autorizado. Rojo suma dos por incidente que avanza y uno por interrupción del tráfico legítimo. El árbitro exige una acción del catálogo y referencias a evidencias de la traza. El panel muestra la asignación, la decisión, el efecto, el puntaje y la cadena de eventos.

```bash
docker compose run --build --rm --no-deps --entrypoint python orquestador -m orquestador.red validar
docker compose run --rm --no-deps --entrypoint python orquestador -m orquestador.red jugar
```
