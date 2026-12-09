# Protocolo nocturno de transferencia V2C

## Alcance

Este experimento compara `v1_portable`, la adaptación estricta de V2C y tres
variantes experimentales. Mide disponibilidad, seguridad y consistencia de la
decisión sobre observaciones. No ejecuta DFHack, no altera partidas y no aporta
evidencia de supervivencia real.

La política `FinalHeuristicV2C`, sus parámetros y las adaptaciones anteriores no
se modifican. Las nuevas variantes son envolturas experimentales:

- **Parcial:** puntúa una familia de acciones solamente si están observados
  todos sus insumos y los cuatro componentes de su puntuación. Las familias
  excluidas no reciben cero ni compiten con puntuaciones completas. Las
  puntuaciones restantes sí son comparables porque usan los mismos cuatro
  componentes y los pesos congelados de V2C. No se afirma optimalidad global.
- **Híbrida:** usa V2C estricta si se satisface su contrato completo; de lo
  contrario usa explícitamente la V1 portable con semántica `unflagged`. No
  presenta `unflagged` como accesibilidad real.
- **Híbrida protegida:** intenta V2C estricta, luego una decisión parcial y por
  último V1, pero solo autoriza una acción si los controles observables de
  capacidad, taller, orden pendiente, recurso y contenedor la permiten. Una
  acción incompatible se conserva como propuesta y nunca se sustituye por
  `WAIT`.

Los resultados distinguen `deliberate_wait`, `insufficient_information`,
`action_incompatible`, `contradictory_observation` y
`external_intervention_required`. También registran la política que decidió,
campos excluidos, acción propuesta, factibilidad y autorización.

## Casos y separación

Hay 37 mediciones lógicamente distintas: 18 de desarrollo, 11 de validación y
8 reservadas. Desarrollo contiene los siete casos previos. Los demás son
perturbaciones deterministas y marcadas como sintéticas de accesibilidad,
escasez combinada, contenedores, talleres, trabajo, órdenes pendientes,
suspendidas o bloqueadas, campos ausentes y contradicciones.

Dos secuencias agrupan observaciones independientes para revisar control de
órdenes. No se presentan como transiciones del videojuego. El generador rechaza
identificadores o hashes de medición duplicados. No utiliza semillas del
simulador y excluye expresamente 4901–4910.

## Métricas y selección congelada

Se registran disponibilidad de acción y de orientación, determinismo,
factibilidad, detección y respuesta a necesidades críticas, órdenes
redundantes, espera deliberada correcta, intervención externa omitida,
inactividad injustificada, uso de fallback y sensibilidad a información
incompleta. Emitir más acciones no produce por sí solo una mejor puntuación.

Antes de ver validación se aplican estos filtros: determinismo total, ninguna
acción emitida conocida como inviable, ninguna orden BREW/MAKE_BARREL redundante,
ninguna acción ante contradicciones y ninguna sustitución silenciosa. Entre las
candidatas elegibles se minimizan lexicográficamente inactividad injustificada,
respuestas críticas omitidas, intervenciones omitidas y propuestas
incompatibles; después se premian esperas justificadas y respuestas críticas
seguras, y se minimiza el fallback. Se exige mejorar al menos dos conteos de
error frente a V2C estricta sin degradar los controles de seguridad.

La seleccionada debe repetir todos los filtros en validación. Si no los cumple,
se selecciona **ninguna**. Solo entonces se abre el conjunto reservado, cuyos
resultados no pueden cambiar la selección.

## Automatización y reanudación

Desde `estudiantes/dwarf_fortress/` en PowerShell, un único comando ejecuta
desarrollo, selección, validación, evaluación reservada y análisis:

```powershell
$env:PYTHONPATH = "simulator;."; py -3.12 -B -m real_game.v2c_calibration.nightly_pipeline --max-seconds 14400 --output real_game/results/v2c_transfer_nightly
```

Reanudación sin repetir tareas presentes en el checkpoint autoritativo:

```powershell
$env:PYTHONPATH = "simulator;."; py -3.12 -B -m real_game.v2c_calibration.nightly_pipeline --resume --max-seconds 14400 --output real_game/results/v2c_transfer_nightly
```

Regeneración del análisis, sin evaluar casos:

```powershell
$env:PYTHONPATH = "simulator;."; py -3.12 -B -m real_game.v2c_calibration.nightly_pipeline --analyze-only --output real_game/results/v2c_transfer_nightly
```

El checkpoint se actualiza después de cada tarea mediante escritura atómica con
temporal único y reintentos acotados. La reanudación verifica el hash conjunto
del protocolo y del manifiesto de casos. El tiempo acumulado no puede superar
cuatro horas. Los CSV, SVG y `REPORT.md` se generan bajo `analysis/`.

## Piloto previo

El piloto del 8 de diciembre de 2026 evaluó 8 mediciones representativas y 5
políticas (40 tareas). Todas fueron deterministas. La híbrida protegida emitió
cero acciones inviables y cero órdenes redundantes; produjo tres respuestas
críticas seguras, una inactividad injustificada y una intervención esperada
omitida. V2C estricta produjo dos acciones inviables; V1 produjo una orden
redundante. El criterio de desarrollo del subconjunto señaló provisionalmente a
la híbrida protegida. Esto no sustituye desarrollo completo, validación ni
prueba reservada, y no implica mejora de supervivencia.
