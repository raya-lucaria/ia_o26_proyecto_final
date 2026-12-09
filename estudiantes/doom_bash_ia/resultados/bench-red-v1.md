# Red neuronal de combate (CMA-ES separable), versión 1

Red: 140 pesos (12 entradas, 8 ocultas con tanh, 4 maniobras). Entrenamiento: 40 generaciones de
sep-CMA-ES (λ = 18, σ inicial 0.5), aptitud = daño medio al bot guionado en 12 episodios nuevos por generación.
Generación elegida por validación (semillas 5001-5012): **4**, con 19.56 de daño medio en validación.
Curva completa: `red-curva-v1.csv`.

Escenario: jugador invulnerable 60 s, enemigos con A*, alertados cada 2 s y oleadas del director.
Prueba: semillas 10001 a 10100 (100), una sola vez. Media ± IC95.

| Nivel | Jugador | Política | Daño al jugador en 60 s | Enemigos que mató el jugador |
|---|---|---|---|---|
| access-node | guionado (el del entrenamiento) | táctica original | 10.9 ± 2.7 | 15.7 ± 0.3 |
| access-node | guionado (el del entrenamiento) | siempre acercarse | 9.8 ± 2.2 | 15.7 ± 0.3 |
| access-node | guionado (el del entrenamiento) | red al azar (sin entrenar) | 6.6 ± 1.7 | 16.0 ± 0.3 |
| access-node | guionado (el del entrenamiento) | red entrenada | 10.4 ± 2.1 | 15.5 ± 0.3 |
| access-node | habilidad 0.5 (no visto) | táctica original | 10.8 ± 2.7 | 16.2 ± 0.3 |
| access-node | habilidad 0.5 (no visto) | siempre acercarse | 8.2 ± 1.9 | 16.2 ± 0.3 |
| access-node | habilidad 0.5 (no visto) | red al azar (sin entrenar) | 5.1 ± 1.5 | 15.7 ± 0.3 |
| access-node | habilidad 0.5 (no visto) | red entrenada | 9.2 ± 2.0 | 16.4 ± 0.3 |
| glass-cistern | guionado (el del entrenamiento) | táctica original | 21.4 ± 4.3 | 14.9 ± 0.5 |
| glass-cistern | guionado (el del entrenamiento) | siempre acercarse | 25.2 ± 6.0 | 15.3 ± 0.5 |
| glass-cistern | guionado (el del entrenamiento) | red al azar (sin entrenar) | 11.1 ± 2.4 | 15.5 ± 0.4 |
| glass-cistern | guionado (el del entrenamiento) | red entrenada | 21.7 ± 5.1 | 15.3 ± 0.5 |
| glass-cistern | habilidad 0.5 (no visto) | táctica original | 18.1 ± 3.9 | 16.0 ± 0.4 |
| glass-cistern | habilidad 0.5 (no visto) | siempre acercarse | 16.2 ± 2.8 | 15.3 ± 0.4 |
| glass-cistern | habilidad 0.5 (no visto) | red al azar (sin entrenar) | 9.0 ± 2.0 | 15.9 ± 0.4 |
| glass-cistern | habilidad 0.5 (no visto) | red entrenada | 16.0 ± 2.9 | 15.3 ± 0.4 |
| relay-catacomb | guionado (el del entrenamiento) | táctica original | 9.7 ± 2.1 | 15.7 ± 0.4 |
| relay-catacomb | guionado (el del entrenamiento) | siempre acercarse | 14.8 ± 3.9 | 15.8 ± 0.4 |
| relay-catacomb | guionado (el del entrenamiento) | red al azar (sin entrenar) | 7.2 ± 1.8 | 16.0 ± 0.4 |
| relay-catacomb | guionado (el del entrenamiento) | red entrenada | 11.9 ± 3.3 | 15.3 ± 0.4 |
| relay-catacomb | habilidad 0.5 (no visto) | táctica original | 11.6 ± 2.4 | 15.6 ± 0.4 |
| relay-catacomb | habilidad 0.5 (no visto) | siempre acercarse | 9.8 ± 2.7 | 15.5 ± 0.3 |
| relay-catacomb | habilidad 0.5 (no visto) | red al azar (sin entrenar) | 5.1 ± 1.4 | 15.7 ± 0.4 |
| relay-catacomb | habilidad 0.5 (no visto) | red entrenada | 9.1 ± 2.2 | 15.6 ± 0.3 |
| shard-vault (no visto) | guionado (el del entrenamiento) | táctica original | 26.6 ± 8.9 | 15.1 ± 0.4 |
| shard-vault (no visto) | guionado (el del entrenamiento) | siempre acercarse | 20.2 ± 4.4 | 14.8 ± 0.4 |
| shard-vault (no visto) | guionado (el del entrenamiento) | red al azar (sin entrenar) | 5.9 ± 1.8 | 14.8 ± 0.4 |
| shard-vault (no visto) | guionado (el del entrenamiento) | red entrenada | 19.1 ± 4.4 | 14.8 ± 0.4 |
| shard-vault (no visto) | habilidad 0.5 (no visto) | táctica original | 18.2 ± 3.5 | 15.4 ± 0.3 |
| shard-vault (no visto) | habilidad 0.5 (no visto) | siempre acercarse | 16.7 ± 5.0 | 15.4 ± 0.4 |
| shard-vault (no visto) | habilidad 0.5 (no visto) | red al azar (sin entrenar) | 4.8 ± 1.5 | 14.9 ± 0.3 |
| shard-vault (no visto) | habilidad 0.5 (no visto) | red entrenada | 15.5 ± 3.6 | 15.5 ± 0.4 |

## Diferencia pareada: red entrenada menos cada alternativa (daño al jugador, mismas semillas)

| Nivel | Jugador | − táctica original | − siempre acercarse | − red al azar |
|---|---|---|---|---|
| access-node | guionado (el del entrenamiento) | -0.5 ± 3.7 | 0.6 ± 1.6 | 3.8 ± 2.6 |
| access-node | habilidad 0.5 (no visto) | -1.6 ± 3.5 | 1.0 ± 1.0 | 4.1 ± 2.6 |
| glass-cistern | guionado (el del entrenamiento) | 0.3 ± 6.1 | -3.5 ± 4.1 | 10.6 ± 5.3 |
| glass-cistern | habilidad 0.5 (no visto) | -2.1 ± 5.0 | -0.2 ± 2.0 | 7.0 ± 3.2 |
| relay-catacomb | guionado (el del entrenamiento) | 2.3 ± 3.5 | -2.9 ± 3.3 | 4.7 ± 3.5 |
| relay-catacomb | habilidad 0.5 (no visto) | -2.5 ± 3.2 | -0.7 ± 2.5 | 4.0 ± 2.6 |
| shard-vault | guionado (el del entrenamiento) | -7.6 ± 9.7 | -1.2 ± 2.5 | 13.2 ± 4.7 |
| shard-vault | habilidad 0.5 (no visto) | -2.7 ± 4.9 | -1.2 ± 2.8 | 10.7 ± 4.1 |

Maniobras que elige la red entrenada (10 episodios por nivel, bot guionado): acercarse 100 %, rodear_izq 0 %, rodear_der 0 %, retroceder 0 %.
