# Evidencia de calibración y transferencia de V2C

Paquete publicable de la calibración real de la heurística. Conserva resultados
positivos y negativos y distingue tres clases de evidencia:

- **tareas de compatibilidad**: 21 + 40 + 169 decisiones offline;
- **trayectorias físicas simuladas**: 810 + 48 + 720;
- **registros experimentales**: 3240 + 48 + 1440; los registros de horizontes
  menores pueden derivarse de una misma trayectoria física.

`TECHNICAL_REPORT.md` contiene el análisis consolidado y
`PRESENTATION_GUIDE.md` la guía de defensa e integración. `phases/` reproduce
las vistas originales ligeras; no contiene checkpoints, logs ni cachés.
`generated/original_sources_manifest.json` registra también los hashes de los
originales excluidos, por lo que la trazabilidad no depende de publicarlos.

La estrategia seleccionada es `v2c_capability_aware` en el simulador. En
DFHack sigue siendo una candidata experimental: la construcción de talleres y
la supervivencia no fueron validadas en el videojuego.

