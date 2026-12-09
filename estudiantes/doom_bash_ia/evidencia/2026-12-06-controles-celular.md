# Controles táctiles para celular, 6 de diciembre de 2026

El juego base ya traía controles táctiles pensados para iPad (joystick, mirar arrastrando, botones y menús). Hoy se
adaptaron para celular y se probaron con un celular **emulado** (Chrome 153 con emulación táctil, pantalla de 844 × 390
y de 390 × 844, un Pixel 8 y un iPhone simulados). No se probó en un celular físico.

Qué se cambió: el aviso de girar el celular ahora sale de verdad (antes comparaba el tamaño interno del juego, que
siempre es 960 × 540, y nunca veía la vertical); los botones crecen para medir al menos 46 px reales en pantalla
chica; el D-pad de los menús y las flechas de arma ya no se salen de la pantalla ni se encima con el joystick; los
controles solo salen en celulares y tabletas (puntero principal táctil), no en laptops con pantalla táctil y mouse; la
altura usa `100dvh` para que la barra del navegador no tape los botones; se puede mantener presionado `DISPARAR`; si
el celular se gira a vertical durante la partida, el juego se pausa.

| Prueba | Resultado |
|---|---|
| Celular horizontal, menú | D-pad completo dentro de la pantalla y botones más grandes (`2026-12-06-celular-menu.png`) |
| Celular vertical | Aviso «Gira tu celular» a pantalla completa (`2026-12-06-celular-vertical.png`); antes el juego era una tira de 390 × 219 px |
| Escritorio con mouse | Sin controles táctiles ni aviso |
| Toques de menú a nivel (menú, misión, entrenamiento, partida) | Se llega al nivel 1 solo con toques sobre `A` |
| Joystick, mirar arrastrando, `DISPARAR` | La vista avanza, gira y la munición baja (`2026-12-06-celular-partida.png`) |
| Girar a vertical a media partida y volver | El aviso sale y se quita; al volver, el juego queda en pausa con el menú táctil |
| `tsc`, `eslint` en los archivos tocados, `vitest` | Sin errores; 121 archivos y 890 pruebas (7 nuevas, en `src/tests/raycast-touch-phone.test.ts`) |

Pendiente: probarlo en un celular físico (el rendimiento real, el tamaño de los botones con el pulgar y la pantalla
completa de Android solo se pueden confirmar ahí).
