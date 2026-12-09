# Evaluación offline de transferencia V2C

> Este reporte mide compatibilidad de interfaz y consistencia de decisiones. No mide supervivencia real.

Estado del checkpoint: `complete`. Tareas: 21. Registros reales: 3; controles sintéticos: 18.

## Resumen por política

| Política | Tareas | Disponibles | Deterministas | Acciones no admitidas |
|---|---:|---:|---:|---:|
| v1_portable | 7 | 7 | 7 | 0 |
| v2c_adapted | 7 | 6 | 7 | 1 |
| v2c_direct | 7 | 6 | 7 | 1 |

## Decisiones pareadas

| Caso | Origen | V1 | V2C directa | V2C adaptada | Estado adaptado |
|---|---|---|---|---|---|
| real_alondra_region3_readonly | real_recorded | WAIT | — | — | unavailable / not_selected |
| synthetic_blocked_pending_order | synthetic_control | BREW | WAIT | WAIT | available / admitted |
| synthetic_container_shortage | synthetic_control | MAKE_BARREL | MAKE_BARREL | MAKE_BARREL | available / admitted_submission_only |
| synthetic_inaccessible_resources | synthetic_control | WAIT | WAIT | WAIT | available / admitted |
| synthetic_incomplete_workshops | synthetic_control | WAIT | WAIT | WAIT | available / admitted |
| synthetic_scarce_drinks | synthetic_control | BREW | BREW | BREW | available / admitted_submission_only |
| synthetic_scarce_food | synthetic_control | WAIT | GATHER_FOOD | GATHER_FOOD | available / not_admitted |

## Límites y siguiente prueba supervisada

- Los conteos `unflagged` no prueban accesibilidad ni reserva real.
- Una orden BREW o MAKE_BARREL admitida solo prueba envío al manager, no inicio ni finalización.
- GATHER_FOOD, GATHER_WOOD y EXPAND_FARM tienen semántica de designación aproximada y no se ejecutan aquí.
- La siguiente prueba útil requiere Still terminado, un contenedor vacío observado, accesibilidad explícita, estado de orden/trabajo antes y después, y un intervalo corto supervisado.
- No deben ajustarse parámetros con estos casos ni con las semillas finales 4901–4910.
