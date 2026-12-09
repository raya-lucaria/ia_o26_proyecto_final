# Red neuronal de combate ajustada con CMA-ES

Código: `src/ai/neural/` (`mlp.ts`, `cmaes.ts`, `steer.ts`; pesos que usa el juego en `red-pesos.json`, de la versión 2).
Entrenamiento y medición: `npm run bench:red` (versión 2) → `resultados/bench-red.md`, `bench-red.csv` y `red-curva.csv`.
La versión 1 está en `resultados/bench-red-v1.md`, `bench-red-v1.csv`, `red-curva-v1.csv` y `red-pesos-v1.json`, y se
reproduce con `npm run bench:red -- --episodes 4 --val 12 --test-start 10001 --tag v1`. Pruebas: `src/tests/ai-neural.test.ts`.

## Qué decide la red

Cuando un enemigo cuerpo a cuerpo ya ve al jugador, el juego base elige su movimiento con una táctica escrita a mano
(`computeTacticalMoveDirection`: acercarse, rodear, mantener distancia según un perfil por tipo de enemigo). Aquí esa
decisión la toma una red: 12 entradas, una capa oculta de 8 neuronas con tanh y 4 salidas, una por maniobra (acercarse,
rodear por un lado, rodear por el otro, retroceder); gana la de mayor puntaje. Son 140 pesos, escritos en TypeScript
sin librerías. El ataque no cambia: si está en rango, ataca como siempre.

Entradas (todas entre −1 y 1): distancia al jugador, si está en rango de ataque, su vida, si el jugador le apunta
(coseno y seno del ángulo entre la mira del jugador y el enemigo), espacio libre hacia el jugador, a cada lado y hacia
atrás (con el `castRay` del juego), aliados a menos de 3 celdas y si acaba de recibir un golpe.

## Cómo se entrenó

**Por qué CMA-ES y no retropropagación.** Para un enemigo no hay "maniobra correcta" que sirva de etiqueta: solo se
sabe, al final de la partida, si le fue bien. Con retropropagación habría que copiar a un maestro (la táctica original)
y en el mejor caso solo se le imitaría. CMA-ES es una estrategia evolutiva: muestrea pesos alrededor de una media,
evalúa cada candidato jugando y mueve la media y la escala de búsqueda hacia los mejores. Se usó la versión
**separable** (sep-CMA-ES, covarianza diagonal), la recomendada con muchas dimensiones; λ = 18 candidatos por
generación, σ inicial 0.5, 40 generaciones. La implementación se probó maximizando una cuadrática en 10 dimensiones.
Hubo dos corridas (abajo); lo único que cambió entre ellas es cuántos episodios se usan para medir cada candidato.

**Escenario y aptitud.** Jugador (bot guionado) invulnerable 60 s; enemigos con A\*, alertados cada 2 s y oleadas del
director del juego. Aptitud = daño medio que los enemigos le hacen al jugador. Sin las oleadas, el bot mata a los
enemigos de cada nivel casi sin recibir daño y no hay nada que aprender (se midió antes de diseñar el escenario).

**Semillas separadas** (lo que pide la unidad de aprendizaje de máquina): entrenamiento con semillas nuevas en cada
generación (las mismas para todos los candidatos de esa generación); validación para elegir la generación; prueba una
sola vez en los tres niveles de entrenamiento y en uno que la red no vio (`shard-vault`), contra el bot del entrenamiento
y contra uno de habilidad 0.5 que tampoco vio.

| | Versión 1 | Versión 2 |
|---|---|---|
| Episodios por candidato | 12 (4 por nivel) | 36 (12 por nivel) |
| Validación | 5001–5012 (36 episodios) | 5001–5024 (72 episodios) |
| Prueba | 10001–10100 | 20001–20100 (nuevas: las de la v1 ya se habían visto) |
| Generación elegida | 4 | 37 |
| Tiempo | ~12 min | ~40 min |

El protocolo de la versión 2 se fijó **antes** de correrla, incluida la decisión de que el juego usaría sus pesos fuera
cual fuera el resultado.

## Resultados de la versión 1 (100 semillas; diferencias pareadas de daño al jugador, media ± IC95)

| Comparación | Resultado en los 8 casos (4 niveles × 2 jugadores) |
|---|---|
| Red entrenada − red al azar (sin entrenar) | **Mejor en los 8**: +3.8 a +13.2, todos significativos, también en el nivel y el jugador no vistos |
| Red entrenada − táctica original | **Empate en los 8** (de −7.6 ± 9.7 a +2.3 ± 3.5; ningún intervalo excluye el 0) |
| Red entrenada − "siempre acercarse" | **Empate en los 8** (de −3.5 ± 4.1 a +1.0 ± 1.0) |

**Lectura: resultado neutro.** La red aprendió lo básico: una red al azar rodea y retrocede sin sentido y hace la mitad
de daño; la entrenada casi siempre elige acercarse. Pero no descubrió nada mejor que la táctica escrita a mano ni que la
regla trivial "siempre acercarse".

**Por qué, con lo que muestran los datos:**

- La aptitud es muy ruidosa. La validación de la media de la distribución brinca entre 7.7 y 19.6 de una generación a
  otra sin tendencia (`red-curva.csv`). La generación elegida (la 4, con 19.6) es casi seguro un pico de ruido: elegir
  el máximo de 40 mediciones ruidosas sobreestima (la prueba da entre 9 y 22 según el nivel).
- En este escenario, acercarse ya es casi óptimo: los enemigos cuerpo a cuerpo solo hacen daño en contacto, y el bot
  los mata a casi todos (unos 15 de cada oleada) sin importar la maniobra.

## Resultados de la versión 2

| Comparación | Resultado en los 8 casos |
|---|---|
| Red entrenada − red al azar | Mejor en los 8; significativo en 7 (+4.3 a +12.5); en access-node con el bot del entrenamiento, +2.4 ± 2.8 |
| Red entrenada − táctica original | Mejor en 1 (glass-cistern, bot del entrenamiento: +7.2 ± 6.2); empate en 7 |
| Red entrenada − "siempre acercarse" | Mejor en 2 (glass-cistern +7.2 ± 6.3 y relay-catacomb +3.8 ± 3.4, ambos con el bot del entrenamiento); empate en 6; no pierde en ninguno |

La red ya no solo se acerca: rodea el 8 % de las veces (acercarse 92 %).

**Lectura: mejora pequeña y no concluyente.** Las tres diferencias significativas contra las reglas aparecen solo en
niveles de entrenamiento y con el bot del entrenamiento; ninguna en el nivel ni con el jugador que la red no vio. Además,
con 16 comparaciones contra las reglas a un nivel de 5 % se espera casi una "significativa" por puro azar, y las tres
apenas excluyen el cero. Lo honesto es decir que con menos ruido la red empieza a separarse de "siempre acercarse"
en el escenario donde se entrenó, pero no hay evidencia de que generalice.

**El ruido sigue ahí.** En la curva de la versión 2, la validación de la media se queda en 12.83 en la mitad de las
generaciones: ese valor es el de una red que siempre elige acercarse, o sea que la media de la distribución casi no
cambia de conducta. σ casi no baja (0.50 a 0.42). La generación elegida (37, con 17.7) puede volver a ser un pico.

## En el juego

Tecla `U`: regla original → A\* → A\* + acechador → **A\* + red neuronal**. También `?ia=red`. El panel (`I`) muestra
de qué generación son los pesos (37, de la versión 2) y qué porcentaje de las veces eligió cada maniobra.

## Límites

- Un entrenamiento por versión (una semilla de CMA-ES); no se estimó la varianza entre entrenamientos.
- Triplicar los episodios por candidato (versión 2) ayudó poco; el siguiente paso sería un escenario menos ruidoso o
  muchos más episodios, y no se hizo.
- Contra bots, no contra personas; la entrada "el jugador me apunta" probablemente importa más contra personas.
- La red solo controla el movimiento en combate con el jugador a la vista; la navegación (A\*) y el ataque son los de
  siempre.
