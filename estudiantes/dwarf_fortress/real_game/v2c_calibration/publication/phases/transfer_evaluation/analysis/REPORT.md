# Evaluación nocturna offline de transferencia V2C

> Evalúa compatibilidad, seguridad y consistencia de decisiones; no demuestra supervivencia real.

Estado: `complete`. Tareas: 169; mediciones distintas evaluadas: 37.

## Selección predeclarada

Desarrollo: `v2c_hybrid_protected`. Validación: `v2c_hybrid_protected`.

| División | Política | Casos | Deterministas | Acciones inviables | Redundantes | Respuestas críticas seguras | Inactividad injustificada | Intervenciones omitidas |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| development | v1_portable | 18 | 18 | 0 | 4 | 4 | 2 | 7 |
| development | v2c_strict | 18 | 18 | 2 | 1 | 7 | 0 | 7 |
| development | v2c_partial | 18 | 18 | 0 | 0 | 4 | 1 | 6 |
| development | v2c_hybrid | 18 | 18 | 2 | 1 | 8 | 0 | 6 |
| development | v2c_hybrid_protected | 18 | 18 | 0 | 0 | 11 | 1 | 1 |
| validation | v1_portable | 11 | 11 | 0 | 3 | 4 | 0 | 3 |
| validation | v2c_strict | 11 | 11 | 0 | 1 | 4 | 0 | 3 |
| validation | v2c_partial | 11 | 11 | 0 | 0 | 2 | 0 | 2 |
| validation | v2c_hybrid | 11 | 11 | 0 | 1 | 6 | 0 | 2 |
| validation | v2c_hybrid_protected | 11 | 11 | 0 | 0 | 6 | 0 | 0 |
| reserved | v1_portable | 8 | 8 | 0 | 1 | 2 | 1 | 4 |
| reserved | v2c_strict | 8 | 8 | 0 | 0 | 3 | 0 | 4 |
| reserved | v2c_hybrid_protected | 8 | 8 | 0 | 0 | 4 | 0 | 2 |

## Límites

- Los controles sintéticos son perturbaciones de observaciones, no transiciones ni evidencia de supervivencia.
- WAIT no se penaliza cuando es deliberado o evita duplicar una orden observada.
- Una orden admitida representa envío al manager, no producción completada.
- Las acciones de designación aproximada siguen sin autorización de ejecución.
- Los resultados reservados no cambian la política; solo caracterizan la selección confirmada.
