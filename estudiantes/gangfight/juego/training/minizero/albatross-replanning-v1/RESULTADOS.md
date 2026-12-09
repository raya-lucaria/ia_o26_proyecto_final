# Albatross: macro sostenida frente a decisiones futuras

12/12 episodios aceptados. 21 estados físicos y 42 registros emparejados. Duración 370.2 s. Sin nuevas actualizaciones, partidas finales de fuerza ni promoción de modelo.

Ambos métodos ejecutan la misma macro inicial durante 0.2 segundos y alcanzan 1.2 segundos de horizonte. El control repite esa macro hasta el final. La variante replanteada consulta de nuevo las redes congeladas cada 0.2 s: argmax de la respuesta y muestreo del proxy, ambos condicionados a τ=0 o τ=10. El crítico final es el mismo a τ=5 en todos los casos.

Para cada una de las 256 combinaciones iniciales se simulan tres ramas: control, continuación a τ0 y continuación a τ10. Las dos temperaturas comparten la semilla aleatoria de continuación para cada par de acciones. Hay una sola muestra de continuación por temperatura/par; esto introduce ruido en las utilidades.

Cobertura observada (categorías superpuestas): near=18, edge=6, rival_grip=5, recovery=11.

## Señal de adaptación en los objetivos

| Continuación | Datos | Estados | Cambia acción τ0/τ10 | Cambios con margen ≥0.005 | Semillas con margen | TV media |
|---|---|---:|---:|---:|---:|---:|
| hold | train | 14 | 2 | 2 | 2 | 0.03566 |
| hold | validation | 7 | 0 | 0 | 0 | 0.02421 |
| replan | train | 14 | 8 | 7 | 3 | 0.10100 |
| replan | validation | 7 | 3 | 3 | 2 | 0.16472 |

El margen suma la pérdida de utilidad al intercambiar las acciones óptimas entre ambos rivales. En esta prueba es exploratorio: el ruido de una continuación muestreada puede crear cambios de argmax y márgenes aparentes. No equivale a una señal estable validada para entrenar.

Pasar de mantener la macro a replantearla cambió la mejor acción en 18/21 estados para τ0 y 18/21 para τ10.

## Comprobaciones y límites

Se realizaron 10752 comprobaciones del prefijo físico común. Máximo error de posición: 0.000014 m. Se comparan 12 cuerpos, velocidades, rotaciones, velocidades angulares y banderas de agarre. La fidelidad del estado inicial usa también las verificaciones completas de replay existentes.

Fallos de reconstrucción/prefijo: 0; presupuestos agotados: 0. Todo episodio con fallos se excluye. El presupuesto activo es 90 s por estado y el Editor cede control tras cada rama física.

Las matrices del control son comunes a ambas temperaturas; las del replanteamiento son específicas de cada temperatura y no se reutilizan indebidamente entre ellas. Los colectores comprueban dimensiones, probabilidades del proxy, objetivos de política/valor y procedencia emparejada.

La recolección usa guiones de golpe o agarre/llevar, semillas nuevas 72001–72006 y dos posiciones. Se reservan 72005–72006 para validación. Los pesos de proxy y respuesta permanecen congelados. Una temperatura mayor no garantiza mayor habilidad real.

Esta comparación modifica la continuación de ambos agentes. No aísla qué lado explica los cambios, no construye un árbol MCTS y no demuestra una mejora de victorias. Si la señal parece más fuerte, la siguiente prueba debe repetir continuaciones con varias semillas aleatorias y promediar sus utilidades antes de generar un dataset de entrenamiento. No se ajustaron pesos con estos objetivos muestreados.
