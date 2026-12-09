# Evaluador experimental común

Este módulo compara las estrategias congeladas sin entrenarlas ni alterar sus
implementaciones. Los resultados se separan en políticas portables, búsquedas
oráculo y políticas con capacidades extendidas. El simulador usa las mecánicas
de `d0894fc` y la interfaz portable de `a4aa7f5`.

## Integridad experimental

- Por omisión cada estrategia conserva su frecuencia original: 1 día para
  WAIT, threshold, heurística, MLP y Agente GA; 2 para Agente C; 7 para UCT,
  policy–value y PUCT.
- Un `--decision-days` común exige
  `--acknowledge-frequency-override` y queda registrado como otro experimento.
- `common-capabilities` sólo admite políticas portables; sigue siendo una
  prueba fuera de distribución para cualquier red entrenada con otra cadencia.
- Se rechazan las semillas ya reservadas/finales `1000..1031` y `3000..3103`.
  No se define aquí ninguna semilla para el nuevo benchmark final.
- Modelos, resultados y archivos de trabajo deben estar fuera del repositorio.

## Disposición externa de modelos

Dentro de la ruta pasada en `--artifact-root`:

```text
modelos/neural_network/mlp_v3_relative.pt
modelos/neural_network/normalization_v3_relative.json
policy_value/model.pt
```

El preflight exige las huellas SHA-256 registradas en `registry.py`. PUCT usa el
checkpoint B seleccionado; no se sustituye por `improved_v2.pt`.
La versión de PyTorch original queda registrada; una versión distinta genera
una advertencia y debe superar un smoke con el checkpoint real antes de usarse.
El evaluador requiere `psutil>=5.9` para aplicar el límite de memoria.

## Flujo

Desde `estudiantes/dwarf_fortress`:

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = "$PWD;$PWD\simulator"
$artifacts = 'D:\dwarf_eval_artifacts'
$results = 'D:\dwarf_eval_results'

py -3.12 -B -m evaluacion_comparativa.runner preflight `
  --artifact-root $artifacts

py -3.12 -B -m evaluacion_comparativa.runner run `
  --artifact-root $artifacts `
  --output-root $results `
  --run-id piloto_42 `
  --strategies wait portable_threshold adaptive_score_v1 agente_c pure_mcts `
  --scenarios scarce_drinks `
  --seeds 42 `
  --horizon-days 84 `
  --search-simulations 24 `
  --search-depth 12 `
  --max-episode-seconds 300
```

Repetir el mismo comando con `--resume` omite episodios completos. Los errores
también se conservan; `--retry-errors` permite reintentarlos sin tocar los
resultados válidos.

```powershell
py -3.12 -B -m evaluacion_comparativa.runner aggregate `
  --run-dir (Join-Path $results 'piloto_42')
```

Cada episodio se escribe de manera atómica en `episodes/`. `aggregate.json` y
`episodes_valid.csv` se reconstruyen sólo a partir de episodios completos con
manifiesto correcto y huella de parámetros sin cambios. `incomplete_pairs.json`
enumera bloques a los que les falte alguna política seleccionada.

## Interpretación

`frozen-systems` responde cuál sistema congelado funciona mejor bajo la
configuración declarada, aunque sus cadencias y capacidades difieran. No es una
comparación pura de algoritmos. Una comparación algorítmica bajo capacidades
idénticas requeriría reentrenar las políticas, operación fuera del alcance de
este evaluador.

La integración y los comandos específicos para Agente GA están documentados en
`GA_INTEGRATION.md`. Se clasifica como capacidad extendida: recibe la observación
completa y puede emitir ráfagas de hasta seis órdenes por decisión.
