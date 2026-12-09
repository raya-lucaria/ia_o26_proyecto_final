# Heurística V2C definitiva

La estrategia definitiva es `cfg_9038ea8ed0d9`. Sus parámetros están
congelados en `v2c_final_parameters.json`; la política no consulta archivos de
`results/` ni permite pasar ajustes al constructor.

## Integración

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

También puede usarse `make_final_v2c()` para obtener una instancia nueva. La
estrategia consume observaciones completas `simulator_full_v0.2` y puede emitir
`WAIT`, `BREW`, `MAKE_BARREL`, `GATHER_FOOD`, `EXPAND_FARM` y `GATHER_WOOD`.
Su compatibilidad con DFHack no está confirmada.

## Evaluación final

`V2C_FINAL_EVALUATION_PROTOCOL.json` congela 360 episodios: cuatro escenarios,
semillas 4901–4910, dificultades `normal`, `hard` y `brutal`, y las políticas
V2C definitiva, V2C original y V1. El checkpoint es autoritativo y permite
reanudar sin repetir episodios. Los resultados finales no deben emplearse para
ajustar parámetros ni escoger otra configuración.
