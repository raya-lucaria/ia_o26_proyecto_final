# Pantalla completa en celular, 6 de diciembre de 2026

Después de probar los controles táctiles en un celular (ver `2026-12-06-controles-celular.md`) salieron dos problemas:
el juego se veía con marcos negros a los lados y los controles quedaban cortados abajo porque la altura de la página
incluía el espacio que tapan las barras del navegador. Esta ronda se probó con un celular **emulado** (Chrome 153 con
emulación táctil), no con uno físico.

Qué se cambió:

- El lienzo del juego se ensancha solo en dispositivos táctiles. En escritorio sigue en 960 × 540. En un celular se calcula
  con la pantalla física (lado largo entre lado corto, con tope de 20:9), así que da lo mismo si se abre en vertical y se
  gira después: una pantalla de 852 × 393 usa un lienzo de 1170 × 540 y lo llena a lo ancho.
- El campo de visión y el número de rayos del renderizador crecen en la misma proporción que el ancho, para que las
  paredes y los enemigos no se vean estirados.
- La altura de la página se toma del área realmente visible (`visualViewport`), no de `100vh`.
- Los avisos HTML (tutorial y muerte, que comparten la misma pieza; se revisó visualmente el del tutorial) se ensanchan con el lienzo; la pantalla final queda centrada con los lados
  en negro; el fondo animado del prólogo usa el ancho real.
- Corrección de un fallo encontrado en esta prueba: cuando Android entra a pantalla completa, el aviso «Gira tu
  celular» quedaba escondido detrás del juego porque el navegador solo dibuja el elemento en pantalla completa; ahora el
  aviso se cuelga de ese elemento.
- Se quitó un aviso de `eslint` (`let` que nunca cambia) en `VictoryScene.ts`; ahora `eslint .` termina limpio.

| Prueba | Resultado |
|---|---|
| Pantalla 852 × 393, página de 852 × 393 | Lienzo de 1170 × 540 que ocupa los 852 px de ancho, sin marcos (`2026-12-06-celular-ancho-menu.png`, `2026-12-06-celular-ancho-partida.png`) |
| Todos los controles en partida | Joystick circular, `DISPARAR`, `RECARGAR`, `PAUSA`, `MINIMAPA`, `1` `2` `3` y `◀` `▶` visibles y sin encimarse |
| Pantalla 915 × 412 | Lienzo de 1198 × 540, a todo lo ancho |
| Tableta 1024 × 768 y escritorio | Lienzo de 960 × 540, igual que antes |
| Abrir en vertical y girar | El lienzo se queda en 1170 y llena la pantalla al girar |
| Girar a vertical a media partida | El juego se pausa y sale el aviso «Gira tu celular» a pantalla completa (antes quedaba escondido en pantalla completa) |
| Barras del navegador visibles (página de 852 × 300 sobre pantalla de 852 × 393) | El lienzo se ajusta a la altura visible (650 × 300); quedan márgenes laterales de unos 150 px, que solo se quitan con pantalla completa o con «Agregar a pantalla de inicio» |
| `tsc`, `eslint .`, `vitest`, build | Sin errores; 122 archivos y 897 pruebas (7 nuevas en `src/tests/game-width-phone.test.ts`) |

Límites que se conocen: en iPhone, Safari no permite pantalla completa desde la página; con sus barras visibles quedan
márgenes laterales. Las pantallas más anchas que 20:9 también conservan un margen pequeño. Falta confirmar todo en un
celular físico (rendimiento, tamaño de los botones con el pulgar y la pantalla completa de Android).
