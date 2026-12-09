# Diagnóstico de Albatross con temperatura verdadera

96 duelos de 20 segundos como máximo, ocho semillas nuevas y ambas posiciones. Unity 6000.3.18f1, Apple M3; duración de reloj 40.1 s.

Se reutilizan sin actualizar los pesos de la continuación v2: 24 episodios previos por red. No se entrena ni se hace búsqueda; todos los actores eligen argmax. Fija usa τ=5, adaptativa estima a partir de acciones completadas y oracle recibe la temperatura verdadera del proxy.

| Variante | Rival | Victorias / derrotas / empates | Error medio τ | Acciones distintas de fija / decisiones | NLL por acción |
|---|---|---|---:|---:|---:|
| adaptive | proxy-tau1 | 11 / 4 / 1 | 5.651 | 3 / 970 | 2.6062 |
| adaptive | proxy-tau8 | 6 / 6 / 4 | 3.917 | 5 / 996 | 2.5873 |
| fixed | proxy-tau1 | 10 / 5 / 1 | 4.000 | 0 / 985 | 2.5923 |
| fixed | proxy-tau8 | 7 / 5 / 4 | 3.000 | 0 / 994 | 2.5761 |
| oracle | proxy-tau1 | 11 / 5 / 0 | 0.000 | 5 / 960 | 2.5931 |
| oracle | proxy-tau8 | 7 / 5 / 4 | 0.000 | 2 / 994 | 2.5748 |

Totales (victorias / derrotas / empates): fixed: 17 / 10 / 5; adaptive: 17 / 10 / 5; oracle: 18 / 10 / 4.

## Comparación emparejada frente a fija

Cada par comparte rival, semilla y posición. Puntuación: victoria 1, empate 0.5, derrota 0. Los estados pueden divergir al elegir otras acciones; la NLL se mide en las trayectorias de cada variante.

adaptive: mejor en 1, peor en 1, igual en 30 duelos; diferencia media de puntuación +0.0000.
oracle: mejor en 1, peor en 1, igual en 30 duelos; diferencia media de puntuación +0.0156.

Con temperatura verdadera, la acción argmax difiere de la respuesta fija en 7/1954 estados visitados (0.36%). Una sensibilidad de acciones tan pequeña limita la utilidad práctica de corregir solamente el estimador en este protocolo.

## Alcance

La temperatura verdadera es información privilegiada de diagnóstico. Oracle no es un oponente desplegable ni una cota superior garantizada: una respuesta aprendida imperfecta puede rendir peor incluso con información correcta. Los rivales frozen-v3 se excluyen porque no tienen temperatura verdadera definida.

Si oracle no muestra ventaja frente a fija, este ensayo no respalda atribuir el problema solo al estimador. Deben revisarse la sensibilidad de la respuesta y los objetivos de entrenamiento. Un resultado positivo tampoco demostraría por sí solo que el estimador sea la única limitación.

Los desacuerdos de acciones se calculan comparando las políticas en el mismo estado visitado por cada variante; no son la fracción de acciones distintas entre trayectorias alineadas. Ocho semillas siguen siendo pocas para conclusiones fuertes.

Las sumas de comprobación verifican que proxy, respuesta y contadores de entrenamiento permanecieron idénticos a sus archivos iniciales. No hubo búsqueda, así que los contadores de reconstrucción en cero no constituyen una nueva prueba de fidelidad del replay. El perfil físico se mantiene igual al de la continuación anterior.

Los resultados previos usaron otras semillas: comparar únicamente variantes de esta corrida. El protocolo se conserva en `protocol.json`, las rondas en `rounds.jsonl` y las métricas agregadas en `analysis.json`.
