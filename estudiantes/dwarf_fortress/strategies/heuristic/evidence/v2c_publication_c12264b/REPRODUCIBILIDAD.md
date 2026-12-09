# Integración y reproducibilidad

## Instanciar la política definitiva

```python
from strategies.heuristic.final_v2c import FinalHeuristicV2C

policy = FinalHeuristicV2C()
observation, info = simulator.reset(seed=seed)
policy.reset(observation, config.as_dict())

while not simulator.terminated and not simulator.truncated:
    action = policy.act(observation)
    next_observation, reward, terminated, truncated, info = simulator.step(action)
    policy.observe_transition(
        observation, action, reward, next_observation,
        terminated, truncated, info,
    )
    observation = next_observation
```

`make_final_v2c()` crea la misma política. El constructor no acepta parámetros
de ajuste. `v2c_final_parameters.json` conserva la configuración y
`final_v2c.py` verifica su SHA-256 canónico antes de instanciarla.

## Contrato necesario

La política necesita la observación completa del simulador, no el contrato
portable. Lee población, inventarios disponibles, almacenamiento y contenedores,
infraestructura, trabajo, colas, agricultura, ambiente y reservas naturales.

Puede devolver una acción con `type` y `quantity`:

```text
WAIT, BREW, MAKE_BARREL, GATHER_FOOD, EXPAND_FARM, GATHER_WOOD
```

Debe llamarse `observe_transition` después de cada paso para retirar memoria de
una orden rechazada.

## Incompatibilidades estáticas con DFHack

La inspección de `simulator/dwarf_sim/portable.py` muestra que
`ReadOnlyDFHack`:

- solo produce el esquema `portable_v1`;
- marca `BREW` y `MAKE_BARREL` como no soportadas y solo permite `WAIT`;
- no implementa `reset`, avance de tiempo ni ejecución de órdenes;
- no reconoce `GATHER_FOOD`, `EXPAND_FARM` ni `GATHER_WOOD`;
- no expone trabajadores, etapas agrícolas, reservas naturales, contenedores
  detallados ni estados completos de trabajos.

V2C también depende de supuestos del simulador: elaboración parcial, rendimiento
de cinco bebidas por planta, preencolado antes de disponer del recurso y
duraciones de trabajo. No existe una comprobación de que DFHack reproduzca esas
semánticas. Por estas razones, la política no es compatible actualmente con el
adaptador real y no se afirma funcionamiento en el videojuego.

## Entorno

Desde `estudiantes/dwarf_fortress/` en PowerShell:

```powershell
$env:PYTHONPATH = "simulator;."
```

Los comandos históricos usan Python 3.12:

### Piloto V2A/V2B

```powershell
py -3.12 -B -m strategies.heuristic.pilot_v2 --output strategies/heuristic/results/v2_initial_pilot
```

### Piloto V2C

```powershell
py -3.12 -B -m strategies.heuristic.pilot_v2c --output strategies/heuristic/results/v2c_initial_pilot
```

### Optimización acotada

```powershell
py -3.12 -B -m strategies.heuristic.optimize_v2c --output strategies/heuristic/results/v2c_optimization_nightly --phase development --max-configs 200 --max-seconds 10800
```

Reanudación:

```powershell
py -3.12 -B -m strategies.heuristic.optimize_v2c --output strategies/heuristic/results/v2c_optimization_nightly --resume
```

Análisis:

```powershell
py -3.12 -B -m strategies.heuristic.analyze_v2c_optimization --output strategies/heuristic/results/v2c_optimization_nightly
```

### Investigación A–D

```powershell
py -3.12 -B -m strategies.heuristic.run_v2c_research --protocol strategies/heuristic/V2C_RESEARCH_PROTOCOL.json --optimization-dir strategies/heuristic/results/v2c_optimization_nightly --output strategies/heuristic/results/v2c_research
```

Reanudación:

```powershell
py -3.12 -B -m strategies.heuristic.run_v2c_research --protocol strategies/heuristic/V2C_RESEARCH_PROTOCOL.json --optimization-dir strategies/heuristic/results/v2c_optimization_nightly --output strategies/heuristic/results/v2c_research --resume
```

Análisis:

```powershell
py -3.12 -B -m strategies.heuristic.analyze_v2c_research --output strategies/heuristic/results/v2c_research
```

### Evaluación final independiente

```powershell
py -3.12 -B -m strategies.heuristic.run_v2c_final_evaluation --protocol strategies/heuristic/V2C_FINAL_EVALUATION_PROTOCOL.json --output strategies/heuristic/results/v2c_final_evaluation
```

Reanudación:

```powershell
py -3.12 -B -m strategies.heuristic.run_v2c_final_evaluation --protocol strategies/heuristic/V2C_FINAL_EVALUATION_PROTOCOL.json --output strategies/heuristic/results/v2c_final_evaluation --resume
```

Análisis:

```powershell
py -3.12 -B -m strategies.heuristic.analyze_v2c_final_evaluation --output strategies/heuristic/results/v2c_final_evaluation
```

### Reconstruir la evidencia pública

Los resultados originales deben existir localmente bajo `results/`:

```powershell
py -3.12 -B -m strategies.heuristic.prepare_publication_evidence --output strategies/heuristic/results/v2c_publication_rebuild
```

El script valida 4684 registros y 4444 trayectorias antes de escribir el
manifiesto. El destino debe ser nuevo: el constructor se niega a sobrescribir
evidencia. `--manifest-only` sirve únicamente para regenerar hashes en un
paquete ya construido. El script no ejecuta ni modifica experimentos.
