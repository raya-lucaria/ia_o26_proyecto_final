# Propuesta A 3.0: rondas de diseño y pruebas de comprensión (2026-12-08)

La maqueta se rediseñó sobre los cuatro escenarios reales del backend (attack-defense, mesa de ayuda, cuatro focos, laboratorio). Quedó congelada en `frontend/docs/referencia/propuesta_a3_escenarios.html`.

Método: un lector modelo (sin acceso al HTML ni al código) recibe solo capturas de pantalla y responde preguntas fijas. Las respuestas se califican con una clave escrita antes de la prueba. Es una señal indicativa, no un estudio con usuarios.

## Rondas

| versión | cambio principal | comprensión |
|---|---|---|
| 3.0 simplificada | menos texto (−40 a −60 % de palabras por pantalla) | ≈ 6.5/10 |
| 3.0 orientación, 1.ª ronda | riel con texto, una pregunta por página, migas, roles visibles, controles de la maqueta separados | ≈ 8.5/10 |
| 3.0 orientación, final | arreglos de la ronda anterior | ≈ 10/10 |
| 3.0 + reproductor, en vivo y agentes | reproductor por segundo, estado «en vivo» (simulado), página Agentes, chip «nota dev» | ≈ 9/10 regresión + 4.5/5 nuevas |

## Preguntas

1. ¿Dónde veo qué partidas se jugaron y quién ganó?
2. ¿Dónde veo cómo funciona cada escenario y cómo se lanza?
3. ¿Dónde veo si los servicios funcionan?
4. ¿Qué muestran las dos pestañas de una partida?
5. Attack-defense: ¿qué intenta el rojo y qué intenta el azul?
6. Cuatro focos: ¿qué es el rojo y qué intenta el azul?
7. ¿Quién ganó la partida 075313d5 y de dónde salen los puntos?
8. ¿Qué significan las etiquetas de origen de los datos?
9. ¿Qué significa el sello de la cadena?
10. ¿Qué elementos son controles de la maqueta y no del producto?
11. ¿Cómo veo la partida 075313d5 en el segundo 18?
12. ¿Cómo distingo una partida en vivo de una repetición?
13. ¿Funciona hoy «en vivo»? ¿Por qué?
14. Mesa de ayuda: ¿con qué modelo y qué prompt juega el azul?
15. Attack-defense: ¿qué límites tiene el agente rojo?

## Comprobaciones automáticas de la maqueta

- 0 errores de JavaScript; a 360 px, sin scroll horizontal.
- Inventario de 78 elementos de información, con 0 faltantes tras cada ronda.
- Autoprueba en la carga: en las 9 partidas, el marcador al final coincide con el reporte y en t=0 vale 0. Resultado: 23 ok, 0 fallas.

## Dudas abiertas para el backend

- Streaming de eventos (SSE) para «en vivo».
- Exponer roles, prompts y límites de los agentes en `GET /api/escenarios/{n}`.
