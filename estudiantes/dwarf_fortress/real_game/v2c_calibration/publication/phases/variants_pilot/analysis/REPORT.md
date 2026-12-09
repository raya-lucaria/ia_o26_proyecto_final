# Evaluación nocturna offline de transferencia V2C

> Evalúa compatibilidad, seguridad y consistencia de decisiones; no demuestra supervivencia real.

Estado: `pilot_complete`. Tareas: 40; mediciones distintas evaluadas: 8.

## Selección predeclarada

Desarrollo: `v2c_hybrid_protected`. Validación: `None`.

| División | Política | Casos | Deterministas | Acciones inviables | Redundantes | Respuestas críticas seguras | Inactividad injustificada | Intervenciones omitidas |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| development | v1_portable | 8 | 8 | 0 | 1 | 1 | 2 | 3 |
| development | v2c_strict | 8 | 8 | 2 | 0 | 3 | 0 | 3 |
| development | v2c_partial | 8 | 8 | 0 | 0 | 2 | 1 | 2 |
| development | v2c_hybrid | 8 | 8 | 2 | 0 | 3 | 0 | 2 |
| development | v2c_hybrid_protected | 8 | 8 | 0 | 0 | 3 | 1 | 1 |

## Límites

- Los controles sintéticos son perturbaciones de observaciones, no transiciones ni evidencia de supervivencia.
- WAIT no se penaliza cuando es deliberado o evita duplicar una orden observada.
- Una orden admitida representa envío al manager, no producción completada.
- Las acciones de designación aproximada siguen sin autorización de ejecución.
- Los resultados reservados no cambian la política; solo caracterizan la selección confirmada.
