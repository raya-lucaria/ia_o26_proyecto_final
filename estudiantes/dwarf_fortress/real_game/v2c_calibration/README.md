# Calibración offline de FinalHeuristicV2C

Interfaz experimental estricta para comparar V1, V2C directa y V2C adaptada
sobre los mismos estados. No modifica la política final ni sus parámetros, no
se conecta a DFHack y no produce evidencia de supervivencia.

Archivos principales:

- `adapter.py`: conserva desconocidos y bloquea decisiones incompletas.
- `cases.py`: un estado real registrado y seis controles sintéticos marcados.
- `offline_evaluation.py`: checkpoint incremental, reanudación y límite.
- `analyze_offline.py`: tablas pareadas y reporte automático.
- `COMPATIBILITY_MATRIX.md`: contrato real frente al contrato V2C.
- `DIAGNOSIS_REPORT.md`: resultados, limitaciones y siguiente prueba.
- `protocol.json`: protocolo congelado; no usa semillas finales.

Desde `estudiantes/dwarf_fortress/` en PowerShell:

```powershell
$env:PYTHONPATH = "simulator;."
```

## Pruebas

```powershell
py -3.12 -B -m unittest real_game.test_runner real_game.test_site_actions real_game.v2c_calibration.test_calibration strategies.heuristic.test_v2c_final.FinalPolicyTests -v
```

## Prueba de humo

El destino debe ser nuevo:

```powershell
py -3.12 -B -m real_game.v2c_calibration.offline_evaluation --smoke --max-seconds 60 --output real_game/results/v2c_calibration_smoke
py -3.12 -B -m real_game.v2c_calibration.analyze_offline --output real_game/results/v2c_calibration_smoke
```

## Evaluación offline preparada

No se ejecutó todavía. Tiene 21 tareas y un límite acumulado de cuatro horas:

```powershell
py -3.12 -B -m real_game.v2c_calibration.offline_evaluation --max-seconds 14400 --output real_game/results/v2c_calibration_offline
```

Reanudación sin repetir tareas terminadas:

```powershell
py -3.12 -B -m real_game.v2c_calibration.offline_evaluation --resume --max-seconds 14400 --output real_game/results/v2c_calibration_offline
```

Análisis:

```powershell
py -3.12 -B -m real_game.v2c_calibration.analyze_offline --output real_game/results/v2c_calibration_offline
```

Los resultados se guardan bajo `real_game/results/`, ignorado por Git. El
checkpoint JSON es autoritativo. Cada tarea se escribe atómicamente con temporal
único y reintentos acotados. Una reanudación valida el hash del protocolo.

## Última evaluación de transferencia

`variants.py` contiene las envolturas parcial, híbrida e híbrida protegida;
`nightly_cases.py` congela las divisiones y perturbaciones; y
`nightly_pipeline.py` ejecuta y analiza el protocolo incremental. Consulte
`NIGHTLY_PROTOCOL.md` para los criterios de selección y los comandos exactos.

La evaluación sigue siendo offline: nunca debe presentarse como supervivencia
en Dwarf Fortress. El conjunto reservado no se abre si ninguna candidata
supera desarrollo y validación.
