# Albatross: interacción y horizontes emparejados

Estado: measured-no-signal. 12/12 episodios aceptados; 22 estados físicos, 44 matrices de horizonte y 5632 pares simulados. Duración 135.5 s.

Dos guiones generan trayectorias: golpear/patear/saltar y agarrar/llevar hacia fuera. Los rivales de recolección son proxy τ=0 (uniforme) y τ=10. Cada estado cumple proximidad, borde, agarre del rival o recuperación. Los horizontes 0.4 y 1.2 segundos parten del mismo replay y usan las mismas 256 combinaciones de acciones; la macro conjunta se mantiene durante la rama, sin replantear acciones en nodos posteriores.

Cobertura observada (categorías no excluyentes): near=22, edge=6, rival_grip=6, recovery=8.

## Señal de los objetivos

| Horizonte | Datos | Estados | Cambia argmax τ0/τ10 | Cambios robustos | Semillas robustas | Cambia argmax τ1/τ8 |
|---|---|---:|---:|---:|---:|---:|
| 0.4 s | train | 14 | 1 | 1 | 1 | 2 |
| 0.4 s | validation | 8 | 0 | 0 | 0 | 0 |
| 1.2 s | train | 14 | 1 | 1 | 1 | 0 |
| 1.2 s | validation | 8 | 1 | 1 | 1 | 0 |

Un cambio es robusto si las acciones óptimas difieren y la suma de las pérdidas de utilidad al intercambiarlas entre ambos rivales alcanza 0.005. La regla exige dos estados robustos en dos semillas de entrenamiento; selecciona el horizonte con más estados robustos, el corto en empate. La validación no decide la selección.

## Entrenamiento y prueba

No se superó el criterio de señal. Se completó la auditoría sin nuevas actualizaciones ni duelos finales; los pesos anteriores se conservan. Esto no demuestra imposibilidad de adaptación: la cobertura y el crítico siguen siendo limitados.

## Límites

El proxy τ=10 no representa una garantía de mayor habilidad real que el rival aleatorio. La elección de extremos 0/10 cambia la pregunta respecto a los ensayos anteriores con 1/8. No comparar directamente porcentajes entre corridas. Las semillas 70005–70006 se reservan para validar objetivos; el entrenamiento usa 70001–70004.

Los guiones fuerzan interacción pero no aseguran representar todos los contactos o estrategias humanas. La cobertura indica qué se observó realmente. El horizonte largo mantiene las macros más tiempo; no equivale a búsqueda de profundidad mayor con replanteamiento. Ambos dependen del mismo crítico congelado a τ=5.

Fallos de reconstrucción: 0; presupuestos agotados: 0. Se descartan todos los estados de episodios con fallos. Se conserva la protección frente al corte temporal, y el presupuesto activo es 30 segundos por estado físico. No se promueve automáticamente ninguna candidata.

La muestra es pequeña y los estados de un mismo episodio están correlacionados. Mejorar objetivos o imitar al crítico no basta para acreditar fuerza. Los pesos iniciales y el proxy se verifican por hash; los contadores de episodios permanecen en 24 y las actualizaciones se informan aparte.
