# Evaluación nocturna de supervivencia simulada

Compara V1 seleccionada, `FinalHeuristicV2C` y la híbrida protegida sin alterar
ninguna política ni parámetro. Las nueve condiciones, diez semillas nuevas,
tres dificultades y cuatro horizontes producen 810 trayectorias físicas y 3240
registros. Los horizontes menores son prefijos exactos de cada trayectoria de
3360 días.

La proyección usada por la híbrida contiene únicamente campos exactos del
simulador y está marcada como no equivalente a DFHack. Cuando la híbrida se
abstiene, el evaluador envía un WAIT de transporte para avanzar el reloj y lo
registra por separado. La pérdida parcial de información no se mezcla con
supervivencia: rompería el contrato completo de V2C definitiva. Su evidencia
válida continúa siendo la evaluación offline de 169 tareas.

## Inicio independiente

Desde `estudiantes/dwarf_fortress/`:

```powershell
powershell -ExecutionPolicy Bypass -File real_game/v2c_calibration/start_survival_nightly.ps1
```

## Estado y logs

```powershell
$run = Get-Content real_game/results/v2c_hybrid_survival_nightly/run_metadata.json -Raw | ConvertFrom-Json
Get-Process -Id $run.pid -ErrorAction SilentlyContinue
Get-Content real_game/results/v2c_hybrid_survival_nightly/progress.json -Raw
Get-Content $run.stdout_log -Tail 20
Get-Content $run.stderr_log -Tail 20
```

## Reanudación

```powershell
powershell -ExecutionPolicy Bypass -File real_game/v2c_calibration/start_survival_nightly.ps1 -Resume
```

Las trayectorias incluidas en `completed_trajectories` no se repiten.

## Análisis

```powershell
$env:PYTHONPATH = "simulator;."
py -3.12 -B -m real_game.v2c_calibration.survival_nightly --analyze-only --output real_game/results/v2c_hybrid_survival_nightly
```

Los resultados principales son `checkpoint.json`, `progress.json`,
`analysis/episodes.csv`, `analysis/summary.csv`, `analysis/paired.csv`,
`analysis/survival.svg` y `analysis/REPORT.md`. Todos permanecen bajo el
directorio ignorado `real_game/results/`.
