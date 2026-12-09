# Evidencia pública de la heurística V2C

Esta carpeta reúne la evidencia compacta y versionable del trabajo individual
publicado en `c12264b`. Los datos proceden de resultados terminados y no se
ejecutaron episodios nuevos para construir el paquete.

## Cobertura

| Fase | Registros | Trayectorias físicas |
|---|---:|---:|
| Pilotos V2A, V2B y V2C | 84 | 84 |
| Optimización | 3200 | 3200 |
| Generalización | 240 | 240 |
| Sostenibilidad | 360 | 120 |
| Ablación | 200 | 200 |
| Robustez | 240 | 240 |
| Evaluación final | 360 | 360 |
| **Total** | **4684** | **4444** |

Los 360 registros de sostenibilidad corresponden a observaciones en los hitos
336, 1680 y 3360 de 120 trayectorias. `source_trajectory_id` conserva esta
relación y `derived_from_max_horizon` identifica los registros derivados.

## Contenido

- `parameters/`: parámetros exactos de V1, V2B, V2C original y V2C definitiva.
- `protocols/`: protocolos congelados y manifiesto de optimización.
- `pilots/`, `optimization/`, `research/` y `final/`: registros por episodio,
  rankings, resúmenes y comparaciones pareadas.
- `graphs/`: gráficas SVG producidas por los analizadores.
- `source_reports/`: reportes generados durante cada etapa.
- `summary/`: inventario experimental y tablas globales combinadas.
- `REPORTE_TECNICO.md`: explicación consolidada y resultados.
- `GUIA_PRESENTACION.md`: material para defender el trabajo individual.
- `REPRODUCIBILIDAD.md`: uso, comandos y límites de integración.
- `MANIFEST.json` y `MANIFEST.sha256`: tamaños y hashes del paquete.

Los checkpoints locales no se publican porque duplican los CSV y aumentan el
tamaño. Los registros CSV conservan la evidencia necesaria por episodio. Los
resultados describen el simulador aproximado, no supervivencia comprobada en
Dwarf Fortress.
