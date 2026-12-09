# Reproducibilidad

Ejecutar desde `estudiantes/dwarf_fortress/` con PowerShell y Python 3.12.4.
Los comandos siguientes analizan resultados existentes; no lanzan nuevas
simulaciones salvo que se quite explícitamente `--analyze-only`.

```powershell
$env:PYTHONPATH = "simulator;."
py -3.12 -B -m real_game.v2c_calibration.analyze_offline --input real_game/results/v2c_calibration_offline
py -3.12 -B -m real_game.v2c_calibration.nightly_pipeline --output real_game/results/v2c_transfer_nightly --analyze-only
py -3.12 -B -m real_game.v2c_calibration.survival_nightly --output real_game/results/v2c_hybrid_survival_nightly --analyze-only
py -3.12 -B -m real_game.v2c_calibration.capability_confirmation --output real_game/results/v2c_capability_confirmation --analyze-only
```

Regeneración del paquete (solo a partir de originales inmutables):

```powershell
py -3.12 -B -m real_game.v2c_calibration.prepare_publication
py -3.12 -B -m real_game.v2c_calibration.prepare_publication --verify
```

Pruebas pertinentes:

```powershell
py -3.12 -B -m unittest real_game.v2c_calibration.test_calibration real_game.v2c_calibration.test_nightly_variants real_game.v2c_calibration.test_survival_nightly real_game.v2c_calibration.test_capability_variant
```

Validador oficial, desde la raíz del repositorio:

```powershell
$env:PYTHONUTF8 = "1"
py -3.12 herramientas/revisar.py estudiantes/dwarf_fortress
```

El respaldo íntegro de los resultados originales está en
`C:\Users\Ariadna Quijano\ProyectosIA\ia_o26_result_backups\v2c_calibracion_real_20261208`.
Ese respaldo contiene 48 archivos, 16,978,046 bytes y fue verificado archivo
por archivo con SHA-256 contra los originales.

