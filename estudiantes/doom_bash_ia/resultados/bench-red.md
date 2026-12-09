# Red neuronal de combate (CMA-ES separable), versión 2

Red: 140 pesos (12 entradas, 8 ocultas con tanh, 4 maniobras). Entrenamiento: 40 generaciones de
sep-CMA-ES (λ = 18, σ inicial 0.5), aptitud = daño medio al bot guionado en 36 episodios nuevos por generación.
Generación elegida por validación (semillas 5001-5024, 72 episodios): **37**, con 17.69 de daño medio en validación.
Curva completa: `red-curva.csv`.

Escenario: jugador invulnerable 60 s, enemigos con A*, alertados cada 2 s y oleadas del director.
Prueba: semillas 20001 a 20100 (100), una sola vez. Media ± IC95.

| Nivel | Jugador | Política | Daño al jugador en 60 s | Enemigos que mató el jugador |
|---|---|---|---|---|
| access-node | guionado (el del entrenamiento) | táctica original | 10.6 ± 4.0 | 15.8 ± 0.3 |
| access-node | guionado (el del entrenamiento) | siempre acercarse | 11.7 ± 2.7 | 15.6 ± 0.3 |
| access-node | guionado (el del entrenamiento) | red al azar (sin entrenar) | 6.6 ± 1.6 | 15.3 ± 0.3 |
| access-node | guionado (el del entrenamiento) | red entrenada | 9.0 ± 2.3 | 15.3 ± 0.3 |
| access-node | habilidad 0.5 (no visto) | táctica original | 7.7 ± 1.7 | 15.9 ± 0.3 |
| access-node | habilidad 0.5 (no visto) | siempre acercarse | 10.7 ± 2.3 | 16.1 ± 0.3 |
| access-node | habilidad 0.5 (no visto) | red al azar (sin entrenar) | 4.5 ± 1.3 | 15.5 ± 0.3 |
| access-node | habilidad 0.5 (no visto) | red entrenada | 8.8 ± 2.0 | 15.6 ± 0.3 |
| glass-cistern | guionado (el del entrenamiento) | táctica original | 17.2 ± 3.2 | 14.9 ± 0.4 |
| glass-cistern | guionado (el del entrenamiento) | siempre acercarse | 17.2 ± 3.1 | 15.4 ± 0.5 |
| glass-cistern | guionado (el del entrenamiento) | red al azar (sin entrenar) | 12.0 ± 2.3 | 15.3 ± 0.5 |
| glass-cistern | guionado (el del entrenamiento) | red entrenada | 24.4 ± 5.4 | 15.4 ± 0.5 |
| glass-cistern | habilidad 0.5 (no visto) | táctica original | 13.8 ± 2.5 | 15.8 ± 0.4 |
| glass-cistern | habilidad 0.5 (no visto) | siempre acercarse | 18.5 ± 3.3 | 16.2 ± 0.5 |
| glass-cistern | habilidad 0.5 (no visto) | red al azar (sin entrenar) | 10.6 ± 2.3 | 16.0 ± 0.4 |
| glass-cistern | habilidad 0.5 (no visto) | red entrenada | 16.8 ± 2.9 | 15.6 ± 0.5 |
| relay-catacomb | guionado (el del entrenamiento) | táctica original | 11.7 ± 2.7 | 15.3 ± 0.4 |
| relay-catacomb | guionado (el del entrenamiento) | siempre acercarse | 9.5 ± 2.4 | 15.4 ± 0.4 |
| relay-catacomb | guionado (el del entrenamiento) | red al azar (sin entrenar) | 5.5 ± 1.8 | 15.8 ± 0.4 |
| relay-catacomb | guionado (el del entrenamiento) | red entrenada | 13.3 ± 3.0 | 15.2 ± 0.4 |
| relay-catacomb | habilidad 0.5 (no visto) | táctica original | 10.7 ± 2.5 | 15.9 ± 0.3 |
| relay-catacomb | habilidad 0.5 (no visto) | siempre acercarse | 10.6 ± 2.0 | 15.3 ± 0.3 |
| relay-catacomb | habilidad 0.5 (no visto) | red al azar (sin entrenar) | 5.2 ± 1.5 | 15.9 ± 0.4 |
| relay-catacomb | habilidad 0.5 (no visto) | red entrenada | 10.6 ± 2.1 | 15.6 ± 0.4 |
| shard-vault (no visto) | guionado (el del entrenamiento) | táctica original | 17.7 ± 3.8 | 14.8 ± 0.4 |
| shard-vault (no visto) | guionado (el del entrenamiento) | siempre acercarse | 18.4 ± 4.6 | 14.9 ± 0.4 |
| shard-vault (no visto) | guionado (el del entrenamiento) | red al azar (sin entrenar) | 5.1 ± 1.5 | 14.7 ± 0.4 |
| shard-vault (no visto) | guionado (el del entrenamiento) | red entrenada | 16.0 ± 4.4 | 14.9 ± 0.4 |
| shard-vault (no visto) | habilidad 0.5 (no visto) | táctica original | 20.8 ± 6.8 | 15.5 ± 0.4 |
| shard-vault (no visto) | habilidad 0.5 (no visto) | siempre acercarse | 15.1 ± 2.8 | 15.4 ± 0.4 |
| shard-vault (no visto) | habilidad 0.5 (no visto) | red al azar (sin entrenar) | 7.0 ± 1.8 | 15.3 ± 0.3 |
| shard-vault (no visto) | habilidad 0.5 (no visto) | red entrenada | 16.5 ± 3.4 | 15.3 ± 0.3 |

## Diferencia pareada: red entrenada menos cada alternativa (daño al jugador, mismas semillas)

| Nivel | Jugador | − táctica original | − siempre acercarse | − red al azar |
|---|---|---|---|---|
| access-node | guionado (el del entrenamiento) | -1.6 ± 4.7 | -2.7 ± 3.5 | 2.4 ± 2.8 |
| access-node | habilidad 0.5 (no visto) | 1.1 ± 2.4 | -1.9 ± 2.4 | 4.3 ± 2.1 |
| glass-cistern | guionado (el del entrenamiento) | 7.2 ± 6.2 | 7.2 ± 6.3 | 12.5 ± 6.0 |
| glass-cistern | habilidad 0.5 (no visto) | 3.1 ± 3.8 | -1.7 ± 4.2 | 6.2 ± 3.5 |
| relay-catacomb | guionado (el del entrenamiento) | 1.5 ± 4.3 | 3.8 ± 3.4 | 7.7 ± 3.2 |
| relay-catacomb | habilidad 0.5 (no visto) | -0.2 ± 3.3 | -0.1 ± 2.6 | 5.3 ± 2.8 |
| shard-vault | guionado (el del entrenamiento) | -1.7 ± 5.9 | -2.5 ± 6.1 | 10.9 ± 4.7 |
| shard-vault | habilidad 0.5 (no visto) | -4.3 ± 7.4 | 1.3 ± 4.3 | 9.4 ± 3.9 |

Maniobras que elige la red entrenada (10 episodios por nivel, bot guionado): acercarse 92 %, rodear_izq 0 %, rodear_der 8 %, retroceder 0 %.
