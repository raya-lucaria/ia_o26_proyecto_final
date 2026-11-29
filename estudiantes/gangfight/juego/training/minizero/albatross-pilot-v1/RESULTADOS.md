# Albatross adaptado: primer piloto medido

Unity 6000.3.18f1, Apple M3. Duración: 356.7 s. Perfil físico: `isolated-physx-synchronous-grip-lifetime-v1`.

Proxy: 8/8 episodios aceptados. Respuesta: 8/8. Objetivos guardados: 1117. Evaluación congelada: 36 duelos.

| Variante | Rival | Victorias / derrotas / empates | NLL por acción ↓ | Temperatura media | ms/decisión |
|---|---|---|---:|---:|---:|
| adaptive | frozen-v3 | 0 / 1 / 3 | 1.7748 | 9.95 | 2.485 |
| adaptive | proxy-tau1 | 2 / 2 / 0 | 2.6511 | 6.75 | 2.080 |
| adaptive | proxy-tau8 | 3 / 1 / 0 | 2.6226 | 7.34 | 2.004 |
| fixed | frozen-v3 | 0 / 1 / 3 | 1.7890 | 5.00 | 0.011 |
| fixed | proxy-tau1 | 2 / 2 / 0 | 2.6361 | 5.00 | 0.009 |
| fixed | proxy-tau8 | 3 / 1 / 0 | 2.6095 | 5.00 | 0.010 |
| v3 | frozen-v3 | 0 / 1 / 3 | 1.7958 | 5.00 | 0.009 |
| v3 | proxy-tau1 | 1 / 3 / 0 | 2.6163 | 5.00 | 0.020 |
| v3 | proxy-tau8 | 2 / 2 / 0 | 2.5883 | 5.00 | 0.010 |

## Interpretación

Totales (victorias / derrotas / empates): v3: 3 / 6 / 3; fixed: 5 / 4 / 3; adaptive: 5 / 4 / 3.

Comparar adaptive con fixed aísla el estimador: ambos usan la misma red de respuesta y no hacen búsqueda durante la evaluación. v3 es una referencia adicional. Dos semillas y dos posiciones por rival son una prueba de funcionamiento; no permiten afirmar superioridad ni seleccionar un campeón.

En esta corrida la adaptación no cambió el balance respecto a la respuesta fija (5 victorias, 4 derrotas, 3 empates en ambas). La respuesta fija obtuvo dos victorias más que v3, una diferencia exploratoria con muy pocas semillas. No hay evidencia de beneficio incremental del estimador.

La calibración aún es débil: frente al proxy τ=1, la estimación final fue 10 en tres duelos y 0 en el restante; frente a τ=8 terminó en 10 en los cuatro. La NLL adaptativa fue peor que la fija contra ambos proxies. Antes de ampliar el benchmark conviene entrenar y validar mejor la dependencia de temperatura, comprobar que la respuesta cambia de acciones y reservar nuevas semillas para la siguiente evaluación.

La temperatura es inversa: 0 produce una política uniforme; valores mayores favorecen acciones de mayor utilidad. NLL evalúa predicciones hechas antes de incorporar la acción observada. Los rivales proxy pertenecen al mismo modelo usado para inferir temperatura; frozen-v3 comprueba una familia diferente y no tiene temperatura verdadera conocida.

En v3 la temperatura 5 y su NLL son diagnósticos del proxy; v3 no utiliza esa temperatura para decidir. La variante fija también registra acciones, pero conserva τ=5 durante todo el duelo.

Fallos de reconstrucción: 0; fallos del solucionador: 0. Máximo tramo de trabajo del Editor: 106.02 ms. El caso de regresión anterior se volvió a ejecutar bajo el nuevo perfil físico; su éxito no garantiza reconstrucción para todos los agarres.

Los objetivos de valor son utilidades esperadas de búsqueda corta, continuas y con bootstrap del crítico; no son resultados terminales observados. Se conservan las ponderaciones originales v3. Estas redes experimentales no se instalan como oponente del juego.

Consulte `protocol.json`, `rounds.jsonl` y `analysis.json` para el diseño y las métricas completas; `docs/Albatross_adaptado.md` explica las diferencias con el artículo.
