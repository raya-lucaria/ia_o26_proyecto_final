# Evidencia de evaluación exploratoria a 168 días

Esta carpeta consolida 3 corridas terminadas del simulador. No contiene nuevas simulaciones, entrenamiento ni modificaciones de políticas. La evaluación es exploratoria en simulación; no es una prueba final independiente ni una evaluación en Dwarf Fortress real.

## Integridad

- Episodios válidos: **720 de 720**.
- Bloques completos: **80**; cada bloque contiene 9 políticas.
- Duplicados por `job_id` o por política, escenario, semilla de entorno y semilla de política: **0**.
- Todos los episodios tienen `status=complete`, parámetros sin cambios, manifiesto correcto y CSV/agregado coherente.
- Configuración científica equivalente entre corridas: **sí**.
- Versiones de evaluador, commit y entorno idénticas entre corridas: **no**; diferencias: evaluator_source_sha256, repository.head.

Las diferencias intencionales entre manifiestos incluyen `run_id`, `manifest_id`, hora de creación, conjunto de estrategias, grupos y preflight específico. Los campos científicos y el simulador coinciden; diferencias de evaluador, commit o host se registran por separado como procedencia.

Discrepancia de dependencia: `policy_value` y `neural_guided_mcts` declaraban PyTorch 2.6.0, pero la corrida registró PyTorch 2.15.0+cpu. Sus episodios terminaron y sus parámetros permanecieron sin cambios, pero esta diferencia limita la reproducibilidad exacta respecto de la rama original. No se oculta ni se corrige en esta consolidación.

## Resultados globales

| Política | Grupo | Cadencia (días) | n | Media | Mediana | DE | Censura | Alimento no cubierto | Hidratación no cubierta | Bebidas | Pared (s/episodio) | Pendientes |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `wait` | portable | 1 | 80 | 36.15 | 29.00 | 20.76 | 0 | 30.48 | 18.40 | 0.00 | 0.0645 | 0.01 |
| `portable_threshold` | portable | 1 | 80 | 99.61 | 60.50 | 67.59 | 0.487 | 52.00 | 0.00 | 78.25 | 0.1170 | 0.45 |
| `adaptive_score_v1` | portable | 1 | 80 | 98.47 | 107.50 | 70.09 | 0.500 | 30.48 | 6.80 | 56.25 | 0.1210 | 0.01 |
| `neural_v3_controlled` | portable | 1 | 80 | 60.64 | 24.00 | 62.98 | 0.250 | 44.14 | 4.88 | 49.56 | 0.1124 | 6.17 |
| `policy_value` | portable | 7 | 80 | 100.39 | 107.50 | 68.24 | 0.500 | 39.70 | 4.22 | 72.56 | 0.0391 | 0.11 |
| `pure_mcts` | oracle | 7 | 80 | 102.14 | 114.00 | 66.63 | 0.500 | 51.49 | 2.14 | 47.75 | 17.8327 | 0.05 |
| `neural_guided_mcts` | oracle | 7 | 80 | 101.79 | 113.50 | 66.90 | 0.500 | 46.98 | 3.06 | 72.81 | 7.2522 | 0.14 |
| `agente_c` | extended | 2 | 80 | 83.25 | 51.50 | 65.70 | 0.237 | 30.73 | 11.38 | 67.62 | 0.0822 | 15.35 |
| `agente_ga` | extended | 1 | 80 | 162.56 | 168.00 | 21.20 | 0.938 | 11.95 | 0.00 | 109.94 | 0.2264 | 9.20 |

El orden de la tabla es por familia y nombre de política, no por desempeño. La media está restringida al horizonte de 168 días. Las métricas de alimentación e hidratación son días-enano no cubiertos por episodio; su tasa normalizada por días-enano vivos está en los CSV porque los conteos brutos dependen del tiempo sobrevivido.

## Resultados por escenario

| Escenario | Política | Media | Mediana | DE | Censura |
|---|---|---:|---:|---:|---:|
| `scarce_food` | `wait` | 32.80 | 29.50 | 6.43 | 0 |
| `scarce_food` | `portable_threshold` | 32.80 | 29.50 | 6.43 | 0 |
| `scarce_food` | `adaptive_score_v1` | 32.80 | 29.50 | 6.43 | 0 |
| `scarce_food` | `neural_v3_controlled` | 23.45 | 23.00 | 1.28 | 0 |
| `scarce_food` | `policy_value` | 32.80 | 29.50 | 6.43 | 0 |
| `scarce_food` | `pure_mcts` | 32.80 | 29.50 | 6.43 | 0 |
| `scarce_food` | `neural_guided_mcts` | 32.80 | 29.50 | 6.43 | 0 |
| `scarce_food` | `agente_c` | 32.80 | 29.50 | 6.43 | 0 |
| `scarce_food` | `agente_ga` | 146.25 | 168.00 | 38.68 | 0.750 |
| `scarce_drinks` | `wait` | 16.70 | 17.00 | 1.66 | 0 |
| `scarce_drinks` | `portable_threshold` | 163.25 | 168.00 | 21.24 | 0.950 |
| `scarce_drinks` | `adaptive_score_v1` | 168.00 | 168.00 | 0.00 | 1 |
| `scarce_drinks` | `neural_v3_controlled` | 16.70 | 17.00 | 1.66 | 0 |
| `scarce_drinks` | `policy_value` | 168.00 | 168.00 | 0.00 | 1 |
| `scarce_drinks` | `pure_mcts` | 168.00 | 168.00 | 0.00 | 1 |
| `scarce_drinks` | `neural_guided_mcts` | 168.00 | 168.00 | 0.00 | 1 |
| `scarce_drinks` | `agente_c` | 16.70 | 17.00 | 1.66 | 0 |
| `scarce_drinks` | `agente_ga` | 168.00 | 168.00 | 0.00 | 1 |
| `container_shortage` | `wait` | 70.00 | 70.00 | 0.73 | 0 |
| `container_shortage` | `portable_threshold` | 168.00 | 168.00 | 0.00 | 1 |
| `container_shortage` | `adaptive_score_v1` | 168.00 | 168.00 | 0.00 | 1 |
| `container_shortage` | `neural_v3_controlled` | 168.00 | 168.00 | 0.00 | 1 |
| `container_shortage` | `policy_value` | 168.00 | 168.00 | 0.00 | 1 |
| `container_shortage` | `pure_mcts` | 168.00 | 168.00 | 0.00 | 1 |
| `container_shortage` | `neural_guided_mcts` | 168.00 | 168.00 | 0.00 | 1 |
| `container_shortage` | `agente_c` | 121.10 | 154.00 | 42.82 | 0 |
| `container_shortage` | `agente_ga` | 168.00 | 168.00 | 0.00 | 1 |
| `combined_scarcity` | `wait` | 25.10 | 25.00 | 1.74 | 0 |
| `combined_scarcity` | `portable_threshold` | 34.40 | 34.50 | 11.87 | 0 |
| `combined_scarcity` | `adaptive_score_v1` | 25.10 | 25.00 | 1.74 | 0 |
| `combined_scarcity` | `neural_v3_controlled` | 34.40 | 34.50 | 11.87 | 0 |
| `combined_scarcity` | `policy_value` | 32.75 | 31.00 | 8.38 | 0 |
| `combined_scarcity` | `pure_mcts` | 39.75 | 45.00 | 11.32 | 0 |
| `combined_scarcity` | `neural_guided_mcts` | 38.35 | 41.00 | 9.52 | 0 |
| `combined_scarcity` | `agente_c` | 162.40 | 168.00 | 25.04 | 0.950 |
| `combined_scarcity` | `agente_ga` | 168.00 | 168.00 | 0.00 | 1 |

## Comparaciones pareadas

Cada par comparte escenario, semilla de entorno y semilla de política. Una victoria significa más días de supervivencia restringida que el baseline; un empate significa igualdad exacta. No se calcularon intervalos de confianza: los 20 valores de semilla pueden solaparse con datos de entrenamiento anteriores y no constituyen una muestra final independiente.

| Baseline | Política | Pares | Victorias | Empates | Derrotas | Diferencia media (días) |
|---|---|---:|---:|---:|---:|---:|
| `wait` | `portable_threshold` | 80 | 51 | 21 | 8 | 63.46 |
| `wait` | `adaptive_score_v1` | 80 | 40 | 40 | 0 | 62.33 |
| `wait` | `neural_v3_controlled` | 80 | 31 | 21 | 28 | 24.49 |
| `wait` | `policy_value` | 80 | 51 | 28 | 1 | 64.24 |
| `wait` | `pure_mcts` | 80 | 56 | 23 | 1 | 65.99 |
| `wait` | `neural_guided_mcts` | 80 | 56 | 23 | 1 | 65.64 |
| `wait` | `agente_c` | 80 | 32 | 48 | 0 | 47.10 |
| `wait` | `agente_ga` | 80 | 80 | 0 | 0 | 126.41 |
| `portable_threshold` | `wait` | 80 | 8 | 21 | 51 | -63.46 |
| `portable_threshold` | `adaptive_score_v1` | 80 | 9 | 60 | 11 | -1.14 |
| `portable_threshold` | `neural_v3_controlled` | 80 | 0 | 40 | 40 | -38.98 |
| `portable_threshold` | `policy_value` | 80 | 9 | 60 | 11 | 0.78 |
| `portable_threshold` | `pure_mcts` | 80 | 14 | 66 | 0 | 2.52 |
| `portable_threshold` | `neural_guided_mcts` | 80 | 12 | 60 | 8 | 2.17 |
| `portable_threshold` | `agente_c` | 80 | 20 | 20 | 40 | -16.36 |
| `portable_threshold` | `agente_ga` | 80 | 41 | 39 | 0 | 62.95 |

### AgenteGA frente a cada estrategia

La diferencia es `AgenteGA − comparador`; victoria y derrota se interpretan desde AgenteGA.

| Comparador | Pares | Victorias GA | Empates | Derrotas GA | Diferencia media (días) |
|---|---:|---:|---:|---:|---:|
| `wait` | 80 | 80 | 0 | 0 | 126.41 |
| `portable_threshold` | 80 | 41 | 39 | 0 | 62.95 |
| `adaptive_score_v1` | 80 | 40 | 40 | 0 | 64.09 |
| `neural_v3_controlled` | 80 | 60 | 20 | 0 | 101.92 |
| `policy_value` | 80 | 40 | 40 | 0 | 62.17 |
| `pure_mcts` | 80 | 40 | 40 | 0 | 60.42 |
| `neural_guided_mcts` | 80 | 40 | 40 | 0 | 60.77 |
| `agente_c` | 80 | 61 | 19 | 0 | 79.31 |

## Capacidades y alcance

- **Portables:** WAIT, portable threshold, AdaptiveScore v1, red neuronal v3 controlada y PolicyValue. Consumen contratos portables, pero PolicyValue decide cada 7 días mientras las demás lo hacen cada día.
- **Oráculos:** PureMCTS y NeuralGuidedMCTS clonan el estado interno y el RNG durante la búsqueda. No son transferibles como políticas observacionales al juego real.
- **Capacidades extendidas:** AgenteC observa estado interno más rico, dispone de 13 macroacciones y decide cada 2 días. AgenteGA usa la observación completa, nueve tipos de orden, ráfagas de hasta seis acciones y cadencia de 1 día.

Por estas diferencias, los resultados describen sistemas congelados completos. No aíslan el algoritmo ni justifican una clasificación definitiva. Comparar algoritmos bajo capacidades idénticas exigiría armonizar observaciones, acciones y cadencia y, probablemente, reentrenar; eso está fuera de esta evaluación.

## Procedencia

- Mecánicas del simulador: `d0894fcf415e8f6d37a0ede0edf63e8afe88b64c`.
- Interfaz portable: `a4aa7f5e821ea51bb59ce3757c8fa5faac2bef0a`.
- Evaluador: `7e2ef8dc434f3f56b70977b6bccba304942698b5975fc1a27d81f85f6a5c9245`.
- HEAD del repositorio durante las corridas: `c9cc0098ff5ddefca23d5cf025d1f90db0fa98a3`.
- `modelos/neural_network/mlp_v3_relative.pt`: SHA-256 `548709f188c95c75208cb754f14f8c1cdef88a3c3772fb8636b92a182593dc08`; usado por neural_v3_controlled.
- `modelos/neural_network/normalization_v3_relative.json`: SHA-256 `3a362941f4317788f3cabd2bd0837082729a3be2b246dfa3963741a056e42cec`; usado por neural_v3_controlled.
- `policy_value/model.pt`: SHA-256 `f5869834839fbf32a3794fa4f2d480b77ad61806391dc927848e7a36452c4fd5`; usado por neural_guided_mcts | policy_value.

Los manifiestos exactos, commits y blobs fuente están en `manifests/`, `tables/policy_contracts.csv` y `tables/source_provenance.csv`. Los modelos no se incluyen.

## Solapamiento con semillas anteriores

- **`agente_c`:** solapamiento confirmado de 20 semillas: 42 211 223 227 229 233 239 241 251 257 263 269 271 277 281 283 293 307 311 313. Fuente `4f3a7e6caaf040ea50a18f45a99f80c8868dce29`, `estudiantes/dwarf_fortress/rl/agente_c.py`.
- **`agente_ga`:** solapamiento confirmado de 20 semillas: 42 211 223 227 229 233 239 241 251 257 263 269 271 277 281 283 293 307 311 313. Fuente `39322ceef9bc108a66dd5417ef47a1b78a831298`, `estudiantes/dwarf_fortress/ga/agente_ga.py`.
- Heurística v1 y red neuronal v3 documentan semillas 1009, 1013, 1019, 1021, 2003, 2011, 2017 y 2027; no se solapan con las 20 semillas exploratorias.
- PolicyValue y el checkpoint seleccionado de NeuralGuidedMCTS documentan demostraciones en 1000–1099; no se solapan con estas semillas. WAIT, threshold y PureMCTS no tienen entrenamiento.
- Esta comprobación sólo cubre semillas documentadas en los commits de procedencia. No demuestra independencia frente a decisiones manuales, pilotos no registrados u otras exposiciones del equipo.

## Piloto

El piloto de 84 días se conserva separado en `pilot/` y no entra en ninguna tabla ni gráfica de 168 días. Fuente: `piloto_84_disponibles_v1`.

## Reproducción

Desde la raíz del repositorio, en PowerShell:

```powershell
$results = Join-Path $HOME 'ProyectosIA/dwarf_fortress_evaluacion_resultados'
$models = Join-Path $HOME 'ProyectosIA/dwarf_fortress_evaluacion_modelos'
$output = Join-Path $PWD 'estudiantes/dwarf_fortress/evaluacion_comparativa/evidence/exploratory_168_v2_reproduced'
$env:PYTHONDONTWRITEBYTECODE = '1'
python -B estudiantes/dwarf_fortress/evaluacion_comparativa/consolidate_results.py `
  --run (Join-Path $results 'nocturno_168_disponibles_v1') `
  --run (Join-Path $results 'nocturno_168_alondra_v1') `
  --run (Join-Path $results 'exploratorio_168_ga_v1') `
  --pilot-run (Join-Path $results 'piloto_84_disponibles_v1') `
  --model-root $models `
  --repo-root $PWD `
  --output $output
```

El comando sólo lee resultados/modelos/respaldo y crea una carpeta derivada nueva. No ejecuta simulaciones.

## Limitaciones

- Evaluación exploratoria con 20 semillas y cuatro escenarios del simulador; no benchmark final ni réplica independiente.
- Las 20 semillas se solapan con rangos de entrenamiento documentados de agente_c, agente_ga. Sus resultados no son evaluaciones independientes fuera de muestra.
- Para las demás políticas no se encontró solapamiento con las semillas documentadas, pero no puede descartarse exposición manual o en pilotos no registrados.
- La censura al día 168 limita la interpretación del orden por supervivencia; las diferencias pareadas usan el valor restringido, no tiempos de muerte posteriores al horizonte.
- La misma semilla alinea el bloque, pero políticas distintas pueden consumir el RNG en órdenes diferentes. Las comparaciones pareadas no garantizan trayectorias exógenas idénticas.
- Las métricas nutricionales acumuladas dependen de la exposición. Se reportan conteos y tasas por día-enano vivo.
- Los costos de pared dependen del hardware, del sistema operativo y de la carga del host. Sirven para caracterizar estas corridas, no como benchmark universal.
- PyTorch 2.15.0+cpu no coincide con la versión 2.6.0 declarada por PolicyValue y PUCT.
