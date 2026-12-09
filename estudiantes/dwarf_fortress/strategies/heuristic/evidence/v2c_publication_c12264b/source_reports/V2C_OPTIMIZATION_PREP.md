# Preparación de optimización acotada de V2C

**Estado:** optimizador implementado y verificado mediante pruebas unitarias y
un humo pequeño. La optimización extensa **no se inició**. V1, V2A, V2B y la
configuración original V2C permanecen intactas.

## Alcance y límites

- Máximo duro: **200 configuraciones**.
- Presupuesto temporal acumulado: **10800 s (3 horas)**, incluso después de
  reanudar.
- Leaderboard: mejores **20 configuraciones completas**, con parámetros
  completos y métricas.
- Desarrollo nocturno: 4 escenarios × 4 semillas = 16 episodios por
  configuración, hasta 3200 episodios si se alcanzan las 200 configuraciones.
- Horizonte de desarrollo: 168 días; decisión diaria; dificultad normal;
  enemigos desactivados; inicio fijo.
- Resultados y checkpoints: bajo `strategies/heuristic/results/`, directorio
  ignorado por Git.

La configuración original de V2C siempre ocupa la primera posición del plan
con identificador `v2c_original`. No se modifica ningún JSON original: cada
candidata contiene copias completas de los parámetros V1, V2B y V2C.

## Parámetros optimizados y rangos

| Grupo | Parámetro | Valores | Justificación |
|---|---|---|---|
| Bebida | `target_reserve_days` | 28, 42, 56, 84 | De un mes a una estación del simulador. Cambia la producción objetivo. |
| Bebida | `critical_reserve_days` | 7, 14, 21 | Rodea el umbral de muerte por sed de 8 días y permite aviso temprano. |
| Bebida | `overproduction_factor` | 1.10, 1.30, 1.50 | Margen acotado de 10–50 % sobre el objetivo. |
| Alimento | `food_target_reserve_days` | 28, 42, 56 | Uno a dos meses de cobertura. |
| Alimento | `food_critical_reserve_days` | 7, 14, 21 | Rodea el umbral de inanición de 16 días. |
| Alimento | `food_overproduction_factor` | 1.10, 1.30, 1.50 | Controla recolección/producción excedente. |
| Producción | `max_pending_gather_food` | 1, 2 | Una o dos órdenes; evita ráfagas mayores no justificadas. |
| Inversión | `max_pending_expand_farm` | 1, 2 | Limita construcción y competencia laboral. |
| Inversión | `farm_capacity_margin` | 1.00, 1.15, 1.30 | Sin margen, original o margen agrícola conservador. |
| Recursos | `wood_safety_stock` | 0, 1, 2 | Cubre la dependencia observada de barriles sin recolectar madera en exceso. |
| Prioridad | `queue_pressure_scale` | 1, 2, 4 | Penalización fuerte, original o relajada de presión de cola. |
| Competencia planta/comida | `food_safety_reserve_days` | 7, 14, 21, 28 | Cambia el costo de dedicar plantas a bebida alrededor del umbral de hambre. |
| Preencolado | `prequeue_max_resource_wait_days` | 1, 2, 4 | Ventana relacionada con cosecha y elaboración, sin colas de espera larga. |
| Hidratación | `urgency_critical_share` | 0.30, 0.45, 0.60 | Reparte urgencia entre déficit objetivo y reserva crítica proyectada. |

`urgency_shortage_share` se deriva como `1 - urgency_critical_share`; no es un
eje independiente. Se rechazan combinaciones donde una reserva crítica excede
su objetivo.

### Parámetros deliberadamente fijos

- `drinks_per_plant=5` y `max_plants_per_brew=5`: mecánicas auditadas, no
  hiperparámetros.
- `brew_days`, tiempos agrícolas y costos: configuración del simulador.
- `max_pending_brew=1`: barrera de seguridad ya validada contra acumulación.
- Pesos globales 4.0/2.0/0.75/3.0: se mantiene el enfoque heurístico; esta
  búsqueda ajusta fronteras de decisión, no reemplaza toda la función.
- Rendimientos agrícolas y factores de economía: mecánicas del simulador.

## Generación reproducible

La búsqueda discreta muestrea combinaciones válidas sin reemplazo con
`random.Random(260607)`. El plan completo se escribe en `manifest.json` antes
del primer episodio, incluida la referencia original. Cada candidata recibe un
identificador derivado del SHA-256 de sus parámetros canónicos.

No es una búsqueda cartesiana masiva: se detiene al completar 200
configuraciones o al consumir tres horas acumuladas, lo que ocurra primero.

## Separación experimental

| Fase | Semillas | Uso |
|---|---|---|
| Desarrollo | 1009, 1013, 1019, 1021 | Generar y clasificar hasta 200 candidatas. |
| Validación | 2003, 2011, 2017, 2027 | Evaluar posteriormente las 20 candidatas congeladas. |
| Prueba final | 3001, 3011, 3019, 3023 | Reservadas; el optimizador no las usa. |

Las tres listas provienen de `strategies.heuristic.splits`. Cada manifiesto
registra las listas completas, las semillas elegidas y auditorías de disjunción.
Las cuatro fases de escenario incluyen `scarce_food`, `scarce_drinks`,
`container_shortage` y `combined_scarcity`.

La validación está preparada, pero no se ejecutó. Debe hacerse solo después de
terminar desarrollo y congelar el leaderboard; sus resultados no deben usarse
para volver a ajustar rangos sobre las mismas semillas.

## Clasificación lexicográfica

Las configuraciones completas se ordenan, en este orden estricto:

1. mayor supervivencia media;
2. mayor fracción de episodios que alcanzan 168 días;
3. menor déficit de hidratación por día-enano expuesto;
4. menor déficit alimentario por día-enano expuesto;
5. menos acciones rechazadas;
6. menos órdenes finales `queued`, `running` o `waiting_worker`;
7. menos plantas gastadas por día-enano;
8. menos madera gastada por día-enano;
9. menos piedra gastada por día-enano;
10. menos inversiones por episodio;
11. menor CPU total como último desempate.

La supervivencia nunca se intercambia por una mejora secundaria. Se conservan
además supervivencia por episodio, censura, déficits brutos, exposición total,
producción, materiales, inversiones, acciones, trabajos, pared y CPU. Las tasas
de déficit se calculan agrupando numerador y exposición de todos los episodios,
no promediando tasas con denominadores diferentes.

## Checkpoints y reanudación

Después de cada episodio completo se actualiza atómicamente `checkpoint.json`.
La clave `candidate_id|scenario|seed` impide repetir episodios ya guardados. Si
una interrupción ocurre dentro de un episodio, solo ese episodio incompleto se
repite.

Archivos de salida:

- `manifest.json`: plan inmutable, rangos, parámetros, semillas y procedencia.
- `checkpoint.json`: fuente autoritativa para reanudación y recuperación.
- `episodes.jsonl`: auditoría incremental append-only.
- `leaderboard.json`: mejores 20 configuraciones completas.
- `summary.json`: estado, progreso, tiempo y rutas de recuperación.
- `analysis.json` y `ranking.csv`: generados por el analizador.

Ctrl+C guarda estado `interrupted_by_user`. El tiempo consumido se acumula en
el checkpoint, por lo que reanudar no reinicia el presupuesto de tres horas.
Un directorio existente exige `--resume`; esto evita sobrescribir evidencia.

## Pruebas

Se ejecutaron 64 pruebas:

- 15 originales de V1;
- 17 de V2A/V2B;
- 18 de V2C y mecánicas de elaboración;
- 14 del optimizador.

Resultado: **64/64 correctas** en 1.163 s. Las pruebas nuevas cubren referencia
obligatoria, muestreo reproducible, restricciones de parámetros, separación de
semillas, normalización por exposición, precedencia lexicográfica, top 20,
checkpoint incremental, reanudación sin duplicados, rechazo de manifiestos
cambiados, Ctrl+C y límite temporal.

## Prueba de humo ejecutada

Solo se ejecutó un humo no selectivo:

- 2 configuraciones;
- configuración original incluida;
- semilla de desarrollo 1009;
- los cuatro escenarios;
- horizonte reducido a 14 días;
- 8 episodios totales;
- 0.264 s de pared;
- estado `complete`.

Ambas configuraciones alcanzaron 14 días sin déficit; la original quedó antes
porque la alternativa terminó con una orden bloqueada. Este resultado solo
verifica la tubería y no se usa para escoger parámetros.

## Comando nocturno exacto

Desde `estudiantes/dwarf_fortress/` en PowerShell:

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = "$PWD;$PWD\simulator"
py -3.12 -B -m strategies.heuristic.optimize_v2c `
  --phase development `
  --output strategies/heuristic/results/v2c_optimization_nightly `
  --max-configs 200 `
  --max-seconds 10800 `
  --search-seed 260607 `
  --top-k 20
```

## Comando para reanudar

Use exactamente el mismo directorio:

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = "$PWD;$PWD\simulator"
py -3.12 -B -m strategies.heuristic.optimize_v2c `
  --output strategies/heuristic/results/v2c_optimization_nightly `
  --resume
```

No copie parámetros al comando de reanudación: el manifiesto original es la
fuente de verdad y se valida antes de continuar.

## Recuperación y análisis

1. Revise `summary.json` para conocer `status`, configuraciones completas y
   tiempo consumido.
2. Si el estado es `interrupted_by_user`, `running` por terminación abrupta o
   parcialmente completo, ejecute el comando `--resume`.
3. Para reconstruir el ranking desde el checkpoint:

```powershell
py -3.12 -B -m strategies.heuristic.analyze_v2c_optimization `
  --output strategies/heuristic/results/v2c_optimization_nightly `
  --top 20
```

4. Consulte `ranking.csv` para una tabla compacta y `analysis.json` para
   parámetros completos, referencia original y resultados por escenario.
5. Si `episodes.jsonl` quedara incompleto por una interrupción entre escrituras,
   use `checkpoint.json`: es la fuente autoritativa y el analizador no depende
   del JSONL.

### Validación posterior, sin prueba final

Después de congelar las 20 candidatas de desarrollo:

```powershell
py -3.12 -B -m strategies.heuristic.optimize_v2c `
  --phase validation `
  --candidate-file strategies/heuristic/results/v2c_optimization_nightly/leaderboard.json `
  --output strategies/heuristic/results/v2c_validation `
  --max-configs 20 `
  --max-seconds 10800 `
  --top-k 20
```

Este comando usaría exclusivamente las semillas de validación. No ejecuta ni
abre las semillas de prueba final.

## Archivos creados

- `v2c_optimization.py`: espacio de búsqueda, evaluación, ranking y checkpoint.
- `optimize_v2c.py`: CLI de desarrollo, validación y reanudación.
- `analyze_v2c_optimization.py`: recuperación y exportación JSON/CSV.
- `test_v2c_optimization.py`: 14 pruebas del optimizador.
- `V2C_OPTIMIZATION_PREP.md`: este documento.

