# Albatross adaptado: continuación medida

Unity 6000.3.18f1, Apple M3. Duración: 676.7 s. Perfil físico: `isolated-physx-synchronous-grip-lifetime-v1`.

Proxy: 16/16 episodios nuevos aceptados. Respuesta: 16/16. Objetivos nuevos guardados: 2058. Evaluación congelada: 72 duelos.

| Variante | Rival | Victorias / derrotas / empates | NLL por acción ↓ | Temperatura media | ms/decisión |
|---|---|---|---:|---:|---:|
| adaptive | frozen-v3 | 0 / 3 / 5 | 1.5559 | 9.95 | 2.496 |
| adaptive | proxy-tau1 | 3 / 4 / 1 | 2.7100 | 3.97 | 2.060 |
| adaptive | proxy-tau8 | 4 / 3 / 1 | 2.6942 | 3.82 | 2.040 |
| fixed | frozen-v3 | 0 / 3 / 5 | 1.6103 | 5.00 | 0.009 |
| fixed | proxy-tau1 | 2 / 5 / 1 | 2.6873 | 5.00 | 0.009 |
| fixed | proxy-tau8 | 5 / 2 / 1 | 2.6579 | 5.00 | 0.009 |
| v3 | frozen-v3 | 0 / 3 / 5 | 1.6092 | 5.00 | 0.008 |
| v3 | proxy-tau1 | 5 / 3 / 0 | 2.7420 | 5.00 | 0.031 |
| v3 | proxy-tau8 | 5 / 2 / 1 | 2.6652 | 5.00 | 0.009 |

## Interpretación

Totales (victorias / derrotas / empates): v3: 10 / 8 / 6; fixed: 7 / 10 / 7; adaptive: 7 / 10 / 7.

Comparar adaptive con fixed aísla el estimador: ambos usan la misma red de respuesta y no hacen búsqueda durante la evaluación. v3 es una referencia adicional. 4 semillas y dos posiciones por rival siguen siendo una muestra pequeña; no permiten afirmar superioridad ni seleccionar un campeón.

La temperatura es inversa: 0 produce una política uniforme; valores mayores favorecen acciones de mayor utilidad. NLL evalúa predicciones hechas antes de incorporar la acción observada. Los rivales proxy pertenecen al mismo modelo usado para inferir temperatura; frozen-v3 comprueba una familia diferente y no tiene temperatura verdadera conocida.

En v3 la temperatura 5 y su NLL son diagnósticos del proxy; v3 no utiliza esa temperatura para decidir. La variante fija también registra acciones, pero conserva τ=5 durante todo el duelo.

Fallos de reconstrucción: 0; fallos del solucionador: 0. Máximo tramo de trabajo del Editor: 134.53 ms. El caso de regresión anterior se volvió a ejecutar bajo el nuevo perfil físico; su éxito no garantiza reconstrucción para todos los agarres.

Los objetivos de valor son utilidades esperadas de búsqueda corta, continuas y con bootstrap del crítico; no son resultados terminales observados. Se conservan las ponderaciones originales v3. Estas redes experimentales no se instalan como oponente del juego.

Consulte `protocol.json`, `rounds.jsonl` y `analysis.json` para el diseño y las métricas completas; `docs/Albatross_adaptado.md` explica las diferencias con el artículo.

## Diagnóstico del estimador

proxy-tau1: temperaturas finales [0.0, 0.25, 0.25, 10.0, 10.0, 0.25, 10.0, 0.0]; error absoluto medio final 3.91.
proxy-tau8: temperaturas finales [0.0, 0.25, 0.25, 10.0, 3.25, 10.0, 10.0, 0.25]; error absoluto medio final 5.25.

La adaptación y la temperatura fija obtuvieron el mismo balance global; esta corrida no demuestra un beneficio incremental del estimador.

## Continuidad y comparación

Se continuaron 8 episodios previos del proxy y 8 de la respuesta. Se importaron 718 objetivos anteriores del proxy. No se reutilizaron objetivos de respuesta antiguos: correspondían al proxy anterior.

El piloto anterior obtuvo v3 3/6/3 y respuesta fija/adaptativa 5/4/3, pero usó otras semillas y otro proxy. No comparar directamente sus porcentajes con estos para atribuir mejoras al entrenamiento. El control contemporáneo v3 y la comparación fija/adaptativa comparten rivales y semillas dentro de esta corrida.

No se añadieron capas ni se escogieron checkpoints por victorias finales. Cada etapa publica su último checkpoint físicamente válido. Los pesos originales y el archivo del piloto previo se conservan.

## Sensibilidad a la temperatura

Diagnóstico posterior en hasta 128 estados de entrenamiento; no es validación independiente ni demuestra calibración. Se compara la política en el mismo estado con τ=1 y τ=8. La variación total mide cuánto cambia la distribución (0: idéntica; 1: soportes separados).

| Modelo | Variación total media | Estados con distinta acción argmax |
|---|---:|---:|
| proxy-frozen | 0.020410 | 6 / 128 |
| response-frozen | 0.013607 | 2 / 128 |
| initial-proxy | 0.005280 | 0 / 128 |
| initial-response | 0.007630 | 1 / 128 |
