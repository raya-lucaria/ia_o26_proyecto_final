# Resultados parciales de la heurística

**Estado:** parcial, desarrollo solamente. Corte analizado: 5 de diciembre de 2026.  
**No hay validación independiente ni prueba final. No se ejecutaron semillas finales.**

## Recuperación e integridad

Se analizó una copia verificada de los artefactos, no los archivos originales. Las 62,657 líneas no vacías de `episodes.jsonl` son JSON válido y sus claves de episodio son únicas. De ellas, 62,652 forman 5,221 configuraciones de desarrollo completas (12 episodios cada una). Otras 5 filas válidas pertenecen a la configuración 5221, incompleta, y se excluyeron de comparaciones agregadas.

| Comprobación | Antes de reanudar (reportado por la operadora) | Artefacto recuperado | Interpretación |
|---|---:|---:|---|
| Configuraciones completas | 5,221 | 5,221 | Coincide |
| Episodios | 62,652 | 62,657 | Hay 5 episodios adicionales de un candidato parcial |
| Tiempo de invocación | 9,581.703 s | 5.125 s | El checkpoint fue reemplazado al iniciar la reanudación; el valor nocturno ya no es verificable en ese archivo |
| Mejor media de desarrollo | 120 días | 120.000 días | Coincide |
| Mejor índice | 0 | 0 | Coincide, pero forma parte de un empate |
| Validación | Pendiente | 0 configuraciones | Coincide |

`checkpoint.json`, `manifest.json` y `best_development.json` son JSON válidos. El checkpoint recuperado concuerda con las 62,657 filas y 5,221 configuraciones completas. Existe `best_development.json.tmp`; su SHA-256 es idéntico al destino, evidencia de que la escritura terminó pero falló al reemplazar el archivo.

## Metodología

La búsqueda aleatoria reproducible usa semilla `20261205`, horizonte de 168 días, tres escenarios y cuatro semillas de desarrollo por configuración. La clasificación lexicográfica maximiza supervivencia media y fracción censurada, y después minimiza déficit de hidratación, acciones rechazadas y órdenes pendientes. Este análisis reconstruye parámetros por índice con el mismo generador, valida la cuadrícula escenario–semilla y agrega únicamente configuraciones completas.

Las asociaciones de sensibilidad son correlaciones de rangos de Spearman y comparaciones descriptivas por cuartiles o niveles. No permiten inferir causalidad; además, los parámetros interactúan dentro de una política no lineal y fueron muestreados conjuntamente.

## Distribución de resultados

| Métrica por configuración | Mínimo | Q1 | Mediana | Media | Q3 | Máximo | Valores únicos |
|---|---:|---:|---:|---:|---:|---:|---:|
| Supervivencia media | 69.167 | 69.167 | 69.167 | 94.228 | 120.000 | 120.000 | 2 |
| Fracción censurada | 0.333 | 0.333 | 0.333 | 0.498 | 0.667 | 0.667 | 2 |
| Déficit de hidratación | 9.250 | 9.250 | 15.500 | 12.419 | 15.500 | 15.500 | 4 |
| Bebidas producidas | 25.000 | 33.333 | 41.667 | 59.876 | 83.333 | 108.333 | 26 |

Hay 4 claves lexicográficas distintas. La mejor clave es compartida por 2,569 configuraciones; la peor, por 2,647. El índice 0 permanece primero porque tiene la mejor clave y el orden estable del optimizador conserva al candidato evaluado primero entre empates exactos. Esto **no demuestra que sus valores sean óptimos ni superiores a todas las alternativas**: su posición refleja una meseta amplia bajo las métricas y escenarios de desarrollo.

| Supervivencia | Censura | Déficit hidratación | Rechazos | Órdenes pendientes | Configuraciones |
|---:|---:|---:|---:|---:|---:|
| 120.000 | 0.667 | 9.250 | -0.000 | -0.000 | 2,569 |
| 120.000 | 0.667 | 9.333 | -0.000 | -0.000 | 3 |
| 120.000 | 0.667 | 10.000 | -0.000 | -0.000 | 2 |
| 69.167 | 0.333 | 15.500 | -0.000 | -0.000 | 2,647 |

La peor configuración observada por la misma regla fue el índice 3 (media 69.167 días). “Peor” sólo describe esta muestra y este criterio de desarrollo.

## Diferencias entre escenarios

| Escenario | Episodios | Supervivencia media | Medias distintas por configuración | Fracción censurada | Déficit hidratación medio | Bebidas producidas medias |
|---|---:|---:|---:|---:|---:|---:|
| `scarce_drinks` | 20,884 | 90.684 | 2 | 0.493 | 9.507 | 68.754 |
| `container_shortage` | 20,884 | 168.000 | 1 | 1.000 | 0.000 | 110.874 |
| `combined_scarcity` | 20,884 | 24.000 | 1 | 0.000 | 27.750 | 0.000 |

`container_shortage` queda censurado a 168 días para todos los episodios y `combined_scarcity` produce la misma media de 24 días para todas las configuraciones. En este corte, la clasificación sólo obtiene resolución de `scarce_drinks`; esto ayuda a explicar los empates masivos. Las diferencias son descriptivas y combinan las mismas configuraciones con cuatro semillas por escenario. No deben interpretarse como efectos causales aislados del escenario.

## Sensibilidad observada

Mayores asociaciones absolutas estimables entre parámetros y métricas agregadas:

| Parámetro | Métrica | Spearman ρ |
|---|---|---:|
| `plant_safety_reserve` | `survival_days_mean` | -0.8927 |
| `plant_safety_reserve` | `censored_fraction` | -0.8927 |
| `plant_safety_reserve` | `hydration_unmet_mean` | 0.8922 |
| `plant_safety_reserve` | `drinks_produced_mean` | -0.7950 |
| `target_reserve_days` | `drinks_produced_mean` | 0.3959 |
| `overproduction_factor` | `drinks_produced_mean` | 0.0535 |
| `wait_bias` | `drinks_produced_mean` | -0.0510 |
| `future_benefit_weight` | `drinks_produced_mean` | 0.0392 |
| `urgency_weight` | `drinks_produced_mean` | 0.0298 |
| `overproduction_weight` | `drinks_produced_mean` | -0.0244 |

La asociación dominante corresponde a `plant_safety_reserve`:

| Reserva de plantas | Configuraciones | Supervivencia media | Fracción censurada | Déficit hidratación | Bebidas producidas |
|---:|---:|---:|---:|---:|---:|
| 0 | 1,238 | 119.877 | 0.666 | 9.266 | 83.522 |
| 1 | 1,340 | 119.962 | 0.666 | 9.255 | 83.218 |
| 2 | 1,323 | 69.167 | 0.333 | 15.500 | 36.946 |
| 3 | 1,320 | 69.167 | 0.333 | 15.500 | 36.985 |

Los niveles 2 y 3 están asociados con el perfil inferior, mientras 0 y 1 casi siempre alcanzan el superior. Es una asociación observada dentro del muestreo conjunto, no una estimación causal aislada.

Cuando una métrica es constante, su correlación aparece como `null` en el JSON porque no es matemáticamente estimable. El detalle completo por parámetro, incluidos cuartiles y niveles discretos, está en `experimental_summary.json`. Estas asociaciones pueden reflejar interacciones, umbrales y empates conductuales; no prueban que mover un parámetro cause el cambio observado.

## Conclusiones provisionales

1. Se recuperaron 62,657 episodios válidos; el conjunto comparable contiene 5,221 configuraciones y 62,652 episodios.
2. La configuración inicial, índice 0, es una mejor configuración **provisional de desarrollo**, pero está empatada en la clave completa con 2,568 alternativas.
3. El empate explica por qué más de cinco mil muestras no la desplazaron: el optimizador no aplica un criterio adicional a claves idénticas y conserva el orden de inserción.
4. No existe evidencia de validación independiente ni de prueba final. No se afirma superioridad frente a estrategias de compañeros porque no hay aquí un protocolo comparable común ejecutado sobre el mismo split.

## Limitaciones

- Simulación aproximada y no calibrada con el juego real.
- Optimización y análisis sobre semillas de desarrollo; riesgo de sobreajuste.
- Sólo cuatro semillas por escenario y censura a 168 días.
- Vocabulario portable limitado a esperar, elaborar bebida y fabricar barriles; no resuelve directamente escasez de comida.
- Muchas configuraciones inducen métricas idénticas, reduciendo la resolución del objetivo.
- La reanudación fallida reemplazó el tiempo de invocación del checkpoint; los 9,581.703 segundos son un dato reportado antes del fallo, no recuperable del checkpoint actual.

## Reproducción

Desde `estudiantes/dwarf_fortress/`, con una copia del directorio `nightly`:

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = "$PWD;$PWD\simulator"
py -3.12 -B -m strategies.heuristic.analysis.analyze_partial `
  --input-dir <copia-de-nightly> `
  --output-dir strategies/heuristic/evidence/partial_2026-12-05 `
  --reported-pre-resume-elapsed 9581.703 `
  --reported-pre-resume-episodes 62652 `
  --reported-pre-resume-configurations 5221
```

El script sólo lee la entrada. Regenera este documento, el CSV, el resumen JSON, la mejor configuración provisional y el manifiesto experimental.

## Contexto de publicaciones remotas

Se actualizaron y revisaron las ramas remotas el 5 de diciembre de 2026. Las estrategias de investigación de Alondra publican `RESULTS.md`, decisiones, comandos reproducibles y mantienen datasets/modelos grandes fuera de Git; esta entrega adopta esa estructura compacta. No existe una rama remota de estrategia ni commits atribuibles a Ben Zimbrón (`@benbenutoravioli`) en las referencias disponibles; sólo aparece su entrada de bitácora. Por ello no se atribuyen a Ben resultados que no están publicados.
