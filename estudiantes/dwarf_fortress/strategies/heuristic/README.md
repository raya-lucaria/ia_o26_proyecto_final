# Heurística portable de inventarios

Estrategia individual de Ariadna para el simulador de supervivencia. La política
recibe exclusivamente observaciones de `PortableSimulator` y sólo devuelve
`WAIT`, `BREW(1|2)` o `MAKE_BARREL(1|2)`. No importa el motor, no lee su RNG y no
usa necesidades individuales, temporizadores internos ni estado oculto.

Los resultados descritos aquí son **simulados**. No son resultados de Dwarf
Fortress real ni una calibración del videojuego.

## Primera versión funcional propuesta

La entrega para integración está resumida en [`V1_HANDOFF.md`](V1_HANDOFF.md).
El punto de entrada es
`strategies.heuristic.policy:AdaptiveScorePolicy`, los parámetros congelados
propuestos están en [`selected_parameters_v1.json`](selected_parameters_v1.json)
y [`examples/use_selected_v1.py`](examples/use_selected_v1.py) muestra el ciclo
mínimo `load → reset → act → step → observe_transition`. Esta propuesta fue
probada en desarrollo y validación, pero todavía no se ha ejecutado en Dwarf
Fortress real ni en el split de prueba final.

## Avance experimental publicado

El corte parcial del 5 de diciembre de 2026 está documentado en
[`RESULTS.md`](RESULTS.md). Incluye 5,221 configuraciones completas y 62,652
episodios comparables de desarrollo; cinco episodios de una configuración
incompleta se conservaron, pero se excluyeron del agregado. La validación y la
prueba final siguen pendientes.

Artefactos compactos y reproducibles:

- [`configuration_results.csv`](evidence/partial_2026-12-05/configuration_results.csv):
  una fila por configuración completa.
- [`experimental_summary.json`](evidence/partial_2026-12-05/experimental_summary.json):
  distribución, empates, escenarios y sensibilidad descriptiva.
- [`best_configuration_provisional.json`](evidence/partial_2026-12-05/best_configuration_provisional.json):
  índice 0, provisional y no validado.
- [`experimental_manifest.json`](evidence/partial_2026-12-05/experimental_manifest.json):
  hashes, inclusión y exclusiones.
- [`analysis/analyze_partial.py`](analysis/analyze_partial.py): analizador que
  sólo lee una copia de los resultados.
- [`RESUME_RECOVERY.md`](RESUME_RECOVERY.md): diagnóstico del error de Windows
  y procedimiento que conserva commit y huella del experimento.

Para probar la política sin usar las semillas finales, desde
`estudiantes/dwarf_fortress/`:

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = "$PWD;$PWD\simulator"
py -3.12 -B -m unittest discover -s strategies/heuristic -p "test_*.py" -v
py -3.12 -B -m strategies.heuristic.benchmark `
  --parameters strategies/heuristic/evidence/partial_2026-12-05/best_configuration_provisional.json `
  --output strategies/heuristic/results/team_check
```

`team_check` queda bajo `results/`, ignorado por Git. Este benchmark es una
comprobación preliminar y no sustituye la validación independiente.

## Preparación en PowerShell

Desde `estudiantes/dwarf_fortress/`:

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = "$PWD;$PWD\simulator"
py -3.12 -B -m unittest discover -s strategies/heuristic -p "test_*.py" -v
```

No se requieren paquetes de `pip`; todo el código nuevo usa la biblioteca
estándar de Python.

## Función de puntuación

Para una acción razonable `a`, la política calcula

```text
S(s,a) = w_u U(s,a) + w_b B(s,a) - w_c C(s,a) - w_o O(s,a)
```

Los componentes se normalizan aproximadamente al intervalo `[0,1]`:

- `U`, urgencia: combina el déficit relativo respecto a la reserva objetivo y
  una penalización adicional cuando los días estimados de bebida caen por
  debajo del nivel crítico. Se multiplica por la fracción del déficit que la
  acción puede cubrir.
- `B`, beneficio futuro: unidades que la acción puede aportar sin exceder el
  déficit, divididas entre la reserva objetivo. Para barriles se usa su
  capacidad productiva potencial, no bebidas inventadas.
- `C`, costo: fracción de plantas o madera observable que consumiría la acción,
  con una penalización adicional cuando las plantas son escasas y también
  podrían funcionar como alimento.
- `O`, sobreproducción: exceso proyectado sobre `factor_sobreproducción ×`
  reserva objetivo, más una penalización por órdenes estimadas todavía
  pendientes. Para barriles penaliza recipientes vacíos por encima de la
  necesidad calculada.

Si `P` es la población observable, `D` las bebidas y `r=7/84` la demanda media
documentada del modelo, los días estimados de reserva son

```text
R = D / (P r)
```

y la reserva objetivo en unidades es

```text
T = max(25, P r d_objetivo).
```

Las bebidas efectivas para puntuar incluyen `25 ×` las órdenes de elaboración
que la memoria interna estima pendientes. Esta cifra es una estimación del
modelo, no una observación live.

Una acción sólo participa si sus campos necesarios son conocidos, el adaptador
la soporta y existen suficientes unidades observables. `null` nunca se convierte
en cero. `WAIT` tiene un sesgo pequeño y gana cuando conservar recursos es mejor
que producir.

### Memoria de órdenes

El contrato portable no siempre informa órdenes. La política conserva una lista
acotada con tiempo de vida para las órdenes que envió. La reduce cuando observa
un aumento de bebidas o barriles y la descarta después de varios días. Esto
evita reenviar una orden diariamente, pero se etiqueta como creencia interna:
una orden aceptada no implica que haya empezado o terminado.

## Parámetros iniciales

El archivo `initial_parameters.json` contiene la configuración reproducible:

| Parámetro | Inicial |
|---|---:|
| `urgency_weight` | 4.0 |
| `future_benefit_weight` | 2.0 |
| `resource_cost_weight` | 0.75 |
| `overproduction_weight` | 3.0 |
| `wait_bias` | 0.05 |
| `target_reserve_days` | 56 |
| `critical_reserve_days` | 14 |
| `overproduction_factor` | 1.30 |
| `plant_safety_reserve` | 1 |
| `target_empty_barrels` | 1 |
| `max_pending_brew`, `max_pending_barrel` | 2, 2 |
| `order_memory_days` | 4 |

La demanda estimada (`7/84`), el rendimiento esperado (25 bebidas) y las cinco
plantas por orden permanecen fijos como supuestos del modelo; no se optimizan.

## Piloto y benchmark

Piloto predefinido, 12 semillas, `scarce_drinks`, 84 días:

```powershell
py -3.12 -B -m strategies.heuristic.pilot `
  --output strategies/heuristic/results/pilot
```

Benchmark preliminar, tres políticas, tres escenarios, seis semillas y 168 días:

```powershell
py -3.12 -B -m strategies.heuristic.benchmark `
  --parameters strategies/heuristic/initial_parameters.json `
  --output strategies/heuristic/results/benchmark
```

El piloto ejecutado el 5 de diciembre de 2026 obtuvo 17.25 días medios para
`WAIT` y censura a 84 días en 12/12 episodios para `PortableThresholdPolicy`.
La diferencia mediana pareada fue 66.5 días. Es un criterio de desarrollo, no
una conclusión estadística universal.

En el benchmark inicial, la heurística obtuvo 120.28 días medios y 12/18
episodios censurados, frente a 37.28 y 0/18 para `WAIT`, y 123.39 y 12/18 para
el umbral portable. `combined_scarcity` limita a las tres políticas porque las
acciones portables no producen comida.

## Búsqueda aleatoria autónoma

`optimize.py` ejecuta una búsqueda aleatoria serial y reproducible en CPU. El
índice de cada candidato determina sus parámetros independientemente, por lo
que reanudar no cambia candidatos anteriores.

Rangos:

| Parámetro | Rango |
|---|---:|
| `urgency_weight` | 1.5–7.0 |
| `future_benefit_weight` | 0.5–4.0 |
| `resource_cost_weight` | 0.1–2.0 |
| `overproduction_weight` | 1.0–6.0 |
| `wait_bias` | 0.0–0.5 |
| `target_reserve_days` | 28–112 |
| `critical_reserve_days` | 5–28, nunca mayor que el objetivo |
| `overproduction_factor` | 1.05–1.8 |
| `plant_safety_reserve` | enteros 0–3 |
| `target_empty_barrels` | enteros 0–3 |
| `max_pending_brew`, `max_pending_barrel` | enteros 1–2 |
| `order_memory_days` | enteros 2–7 |

Desarrollo usa semillas `1009,1013,1019,1021`; validación usa
`2003,2011,2017,2027`. Las semillas finales `3001,3011,3019,3023` están en
`splits.py`, pero el optimizador no las importa ni las ejecuta.

El objetivo es lexicográfico: maximiza primero supervivencia oficial media,
luego fracción censurada; los desempates minimizan déficit de hidratación,
acciones rechazadas y órdenes sin terminar.

### Ejecución nocturna propuesta

La verificación previa a publicación de 72 episodios tardó 15.14 s y midió
aproximadamente 0.18 s internos por episodio. Incluyendo checkpoints, esto
equivale conservadoramente a unos 2.5 s por configuración de doce episodios.
Un presupuesto de 6 500 configuraciones proyecta unas 4.5 horas y ~41 MB de
JSONL; el límite de cinco horas prevalece si la computadora es más lenta.

```powershell
py -3.12 -B -m strategies.heuristic.optimize `
  --output strategies/heuristic/results/nightly `
  --max-configurations 6500 `
  --max-hours 5 `
  --validation-top-k 20 `
  --validation-reserve-minutes 15
```

El límite de desarrollo vence 15 minutos antes del límite total. Si la búsqueda
no terminó, el programa conserva el último candidato completo y utiliza ese
tiempo reservado para validar los mejores candidatos disponibles. La ejecución
es serial; no usa GPU, red, APIs externas ni agentes. Puede
detenerse con `Ctrl+C` y conserva episodios completos.

Reanudar con los mismos datos y, si se desea, un límite mayor:

```powershell
py -3.12 -B -m strategies.heuristic.optimize `
  --output strategies/heuristic/results/nightly `
  --max-configurations 6500 `
  --max-hours 5 `
  --validation-top-k 20 `
  --validation-reserve-minutes 15 `
  --resume
```

Evaluar después la mejor configuración validada sobre el split final, una sola
vez que la política se haya congelado:

```powershell
py -3.12 -B -m strategies.heuristic.evaluate_saved `
  --parameters strategies/heuristic/results/nightly/best_validated.json `
  --split final `
  --output strategies/heuristic/results/final_evaluation
```

## Archivos de resultados

`results/` está ignorado por Git. Cada optimización contiene:

- `manifest.json`: commit, huella SHA-256 del código de la estrategia, Python,
  plataforma, splits, espacio de búsqueda y regla de ranking.
- `episodes.jsonl`: una fila sincronizada a disco por episodio completo.
- `checkpoint.json`: progreso y rankings, escrito atómicamente.
- `best_development.json`: mejor candidato en semillas de búsqueda.
- `best_validated.json`: mejor candidato entre los validados.

La reanudación verifica commit, semilla de búsqueda, horizonte, splits y rangos.
No repite claves `(fase, candidato, escenario, semilla)` ya registradas.

## Limitaciones

- La optimización ajusta una aproximación no calibrada del juego.
- Las mismas semillas no producen flujos exógenos perfectamente pareados entre
  políticas porque cada política puede consumir el RNG de forma distinta.
- La memoria de órdenes es una estimación por falta de estado portable completo.
- El vocabulario no permite producir comida, cultivar ni construir talleres;
  por eso no puede resolver todos los escenarios de escasez.
- El split final no debe ejecutarse hasta congelar parámetros.
