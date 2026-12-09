# MiniZero v3: aprender contra rivales variados

La v2 aprendió a acercarse y golpear al muñeco pasivo. La v3 prueba si continuar ese aprendizaje con más rivales ayuda a ganar duelos y evitar caídas. Conserva v1 y v2 como referencias y publica una candidata separada. Sigue siendo Monte Carlo actor-critic con física real, sin objetivos MCTS.

## Experimento fijado antes de la prueba final

Tres corridas parten de los mismos pesos congelados v2. Usan semillas de exploración y escenarios diferentes (43, 44 y 45); no son tres inicializaciones nuevas. Cada corrida entrena 768 episodios, alternando los dos asientos y cuatro adversarios: pasivo, perseguidor, bot de borde y v2 congelada. El adversario cambia cada dos episodios. Los primeros 128 empiezan a un metro y el resto en las posiciones normales. Límite de entrenamiento: 20 segundos; evaluación: 30 segundos; ventilador 0, paso físico 0.02 s y decisión macro cada 0.2 s.

Se mantiene la red pequeña de 24 entradas, 16 unidades ocultas y 16 acciones. Las acciones se muestrean durante el episodio, con una actualización al terminar, gamma 0.97, tasa 0.005 y entropía 0.02. Se reducen las ayudas por impacto y acercamiento para dar más peso al resultado:

| Evento por macro | Recompensa |
|---|---:|
| Impacto propio | +0.03 |
| KO al rival | +0.05 |
| KO propio | −0.10 |
| Caída propia | −0.25 |
| Metro de acercamiento | +0.01 |
| Paso | −0.002 |
| Victoria / derrota / empate final | +1 / −1 / −0.10 |

La recompensa de cada macro y los retornos se recortan a [−1,1]. No se premia adquirir agarres: así se evita optimizar su contador sin utilidad. Las caídas propias incluyen las causadas por el rival. Cambian simultáneamente rivales, duración y recompensa respecto de v2; una mejora no puede atribuirse solo a los rivales sin una ablación adicional.

Los checkpoints de 256, 512 y 768 episodios se validan en 32 rondas cada uno: cuatro semillas (42001–42004), dos asientos y cuatro rivales. La puntuación es victoria 1, empate 0.5 y derrota 0. Se conserva el mejor checkpoint de cada corrida; en empate, el más temprano. La candidata de juego se elige por mayor puntuación de validación; en empate, menor índice de corrida.

Solo después de congelar esta selección se evalúan v2 y los tres checkpoints seleccionados en 640 rondas: 20 semillas nuevas (52001–52020), dos asientos y los mismos cuatro rivales. Durante evaluación se usa argmax sin aprender. Las semillas de entrenamiento se calculan como `200000 + semilla_corrida * 1000 + índice_episodio`, sin solaparse con validación ni prueba final. El protocolo legible por máquina está en [v3-protocol.json](../training/minizero/v3-protocol.json).

## Métricas de agarres y defensa

Se cuentan impactos, KO propios y del rival, recuperaciones de KO, caídas propias, agarres que conectan con el rival y tiempo total sujetándolo con al menos una mano. Agarrar el bloque del escenario no cuenta como agarre al rival. El tiempo no se duplica cuando hay dos manos sujetando.

Una **expulsión tras agarre** significa que el rival cae mientras está sujeto o hasta dos segundos después del último agarre propio. Es una asociación temporal: no prueba que el agarre causara la expulsión. Cada mano y nueva adquisición pueden aumentar el contador de agarres. Por eso la evaluación informa también segundos de sujeción, caídas y victorias.

## Uso, resultados y reproducción

El menú **GangFight → Entrenamiento → Entrenar MiniZero v3 con rivales variados** ejecuta todo el experimento en una escena temporal de Play. Rechaza sobrescribir resultados o el recurso publicado. **Detener MiniZero v3** conserva datos parciales; no implementa reanudación. Guarda primero cualquier escena con cambios. El nuevo botón **V3 (red)*** y el rol `minizero-v3-policy` usan `Policies/MiniZero/V3Selected`, con v1 y v2 disponibles.

El colector comprueba la selección usando solo validación, el emparejamiento final, las semillas separadas y los hashes de pesos. Desde la raíz de GangFight:

```sh
python3 training/minizero/collect_v3.py
```

Los [resultados completos](../training/minizero/physx-v3-mixed/RESULTADOS.md) incluyen datos por episodio, validación y prueba, todos los checkpoints y las tres candidatas. Los eventos crudos quedan en `results/minizero-v3-mixed/`. El informe contiene una comparación pareada por semilla con intervalo bootstrap; no mide la incertidumbre entre diferentes entrenamientos ni garantiza reproducibilidad exacta de PhysX entre versiones/plataformas.

## Resultado de esta corrida

El trabajo completo terminó en aproximadamente 252.8 segundos en Apple M3 (Unity 6000.3.18f1), excluyendo importación y arranque. La validación eligió la semilla 43, checkpoint de 512 episodios adicionales sobre v2. Los otros checkpoints elegidos fueron 512 (semilla 44) y 768 (semilla 45).

| Rival | Victorias v2 | Victorias v3 seleccionada | Caídas propias v2 | Caídas propias v3 |
|---|---:|---:|---:|---:|
| Pasivo | 35/40 | 37/40 | 2 | 3 |
| Perseguidor | 8/40 | 18/40 | 16 | 8 |
| Bot de borde | 13/40 | 11/40 | 18 | 16 |
| v2 congelada | 7/40 | 8/40 | 10 | 11 |

En total: 63 frente a 74 victorias de 160, y 46 frente a 38 caídas propias. La diferencia de puntuación con empates a medio punto es +0.0594, con intervalo bootstrap por semilla del 95% [−0.0156, +0.1344]. Incluye cero: estos datos no sostienen una superioridad global concluyente.

La candidata adquirió 89 agarres al rival frente a 42 de v2, pero las expulsiones asociadas fueron 3 frente a 4 y el tiempo de sujeción bajó aproximadamente de 94.9 a 47.9 segundos. No demuestra mejores agarres efectivos. La mejora más clara observada está frente al perseguidor, con retrocesos en otras celdas. La tercera corrida ganó 77 rondas finales, pero se conserva la candidata elegida por validación (74), sin cambiar la selección después de ver la prueba.

Con estos datos, el siguiente experimento debería centrarse en duración y control de los agarres y comportamiento ante el bot de borde, con nuevas semillas finales y sin recompensar únicamente el número de agarres. La v3 es una candidata separada, no una sustitución automática de v2.

## Alcance

El rival histórico está congelado: esta etapa no implementa una liga de autojuego que se actualice. Los rivales finales pertenecen a las familias de entrenamiento; las semillas son nuevas, pero no se demuestra generalización a familias inéditas, jugadores humanos u otros mapas. Tres continuaciones y cuatro semillas de validación dan una primera medida de variabilidad, todavía pequeña. Las semillas finales se consideran consumidas después del informe.

La búsqueda y el autojuego AlphaZero siguen siendo trabajo posterior. Primero conviene comprobar con estos resultados si faltan control de agarres, defensa o variedad de observaciones, y comparar varias repeticiones sin seleccionar por la prueba final.
