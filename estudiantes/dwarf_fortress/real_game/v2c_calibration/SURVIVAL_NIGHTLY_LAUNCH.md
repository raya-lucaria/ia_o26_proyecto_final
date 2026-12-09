# Registro de lanzamiento nocturno

- Inicio comprobado: 8 de diciembre de 2026, 00:37 (America/Mexico_City).
- PID inicial: `25156`.
- Proceso: Python 3.12 oculto e independiente de la sesión de Codex.
- Presupuesto acumulado: 14 400 segundos.
- Plan: 810 trayectorias físicas y 3240 registros lógicos.
- Primera comprobación: 10 trayectorias y 40 registros guardados en 5.84 s;
  proceso activo y `stderr.log` vacío.

Directorio autoritativo:

`real_game/results/v2c_hybrid_survival_nightly/`

Archivos de control y logs:

- `run_metadata.json`: PID, estado y rutas de logs.
- `manifest.json`: protocolo y hashes congelados.
- `checkpoint.json`: resultados autoritativos y trayectorias completadas.
- `progress.json`: vista ligera de progreso.
- `stdout.log` y `stderr.log`: logs persistentes del primer proceso.

Los comandos de consulta, reanudación y análisis están en
`SURVIVAL_NIGHTLY.md`. Si el proceso ya terminó, `run_metadata.json` contiene el
estado final y `analysis/REPORT.md` el reporte regenerable.
