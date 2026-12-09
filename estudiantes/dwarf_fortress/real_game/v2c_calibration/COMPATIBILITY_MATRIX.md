# Matriz de compatibilidad V2C–DFHack

Fuentes inspeccionadas: `FinalHeuristicV2C`, `extended_policy.py`,
`v2c_policy.py`, `dwarf_sim.real_probe`, `dwarf_sim.portable`, el runner de
Alondra en `ca633717`, sus registros y el paquete de evidencia de Hermy. Esta
matriz describe lo que el código realmente observa; no presupone equivalencia
con las mecánicas del simulador.

## Observaciones

| Concepto | DFHack/runner actual | V2C definitiva | Compatibilidad y decisión del adaptador |
|---|---|---|---|
| `MEAT`, `FISH` | Tipos separados, unidades y banderas `forbidden`, `in_job`, `rotten` | `FOOD.available` agregado | Se conservan separados. Solo se agregan cuando cada categoría tiene accesibilidad explícitamente medida; `unflagged` no se convierte en accesible. |
| `PLANT` | Total y unidades sin banderas; accesibilidad de ruta desconocida | `PLANT.available`; también es alimento e insumo de bebida | Parcial. Sin accesibilidad verificada V2C queda bloqueada. |
| `DRINK` | Unidades totales observadas; `drink_units_accessible` es `null` | Prefiere bebida accesible y usa total como respaldo en el simulador | Insuficiente para transferencia rigurosa. El diagnóstico puede estimar reserva sobre el total, marcado como no accesible. |
| Barriles | Total, ocupación por número de pilas y “vacío sin banderas” | `empty_available` y, si no hay vacío, contenedores accesibles, no prohibidos ni reservados | Parcial. Vacío sin banderas no prueba acceso; no se promueve a `empty_available`. |
| Órdenes manager | ID, tipo, reacción, cantidad total y restante | Agregados `queued`, `running` y lista de trabajos | Parcial. BREW/MAKE_BARREL pueden reconocerse, pero el snapshot registrado no contiene estados completos. |
| Trabajos | El runner lista ID y tipo, con tope de 500 | Estado `waiting_worker`, competencia laboral y trabajos agrícolas prioritarios | Incompatible. No se capturan suspensión, trabajador, material bloqueante ni finalización. |
| Taller existente | El probe general registra tipo de edificio y etapa, pero no subtipo | No basta por sí solo | No habilita acciones. |
| Taller terminado | `FACILITIES_LUA` cuenta Still/Carpenter solo si `build_stage == max_build_stage` | `infrastructure.completed` | Compatible para presencia terminada; no prueba permisos, material o capacidad efectiva. |
| Taller pendiente/suspendido | Confirmado en Hermy por inspección: etapa 0/3 y trabajos suspendidos | `infrastructure.pending` y colas | No está expuesto completamente por el runner. Debe permanecer desconocido salvo medición explícita. |
| Población | IDs de ciudadanos y estado vivo | Población viva | Compatible para conteo; necesidades reales individuales no se observan. |
| Trabajo disponible | Profesión y ausencia de trabajo no prueban permisos; el runner no expone permisos | `available_workers`, `working`, presión de cola | Incompatible. |
| Agricultura | Solo parcelas terminadas totales en `FACILITIES_LUA` | Etapas vacía/plantando/creciendo/lista/cosechando, semillas y rendimiento | Incompatible con los registros actuales. |
| Recursos naturales | No se observan reservas de comida silvestre ni árboles alcanzables | `wild_food`, `trees`, factores de suelo y madera | Incompatible. |
| Dificultad/economía | No existe una traducción verificada a `normal/abundant/scarce` del simulador | Factores de rendimiento del simulador | Incompatible sin calibración; el adaptador no usa un valor por defecto. |
| Consumo | No medido en los registros | Tasas fijas seleccionadas de comida y bebida | Solo estimación del modelo; nunca se etiqueta como consumo real observado. |
| Producción | Una orden enviada no implica inicio o finalización | Rendimientos y duraciones deterministas del simulador | No transferible todavía. Requiere transición real antes/después. |
| Cadencia | Un día son 1200 ticks; un día verificado tardó aproximadamente siete minutos | Decisión diaria | La cadencia coincide conceptualmente. La ejecución real debe ser acotada, supervisada y reanudable. |

Variables del simulador sin observación real directa confirmada: accesibilidad
de ruta, reserva alimentaria realmente consumible, permisos laborales,
trabajador asignado, historial de trabajos completados, duración de producción,
rendimiento de cosecha/elaboración, etapas agrícolas completas, recursos
naturales alcanzables, factores de economía/suelo/madera y dificultad
equivalente.

## Acciones

| Acción V2C | Estado real | Semántica verificable |
|---|---|---|
| `WAIT` | Admitida | No envía orden ni designación. El avance temporal es una operación separada. |
| `BREW` | Admitida de forma parcial | Envía una orden manager solo con Still terminado. No confirma comienzo ni bebida producida. |
| `MAKE_BARREL` | Admitida de forma parcial | Envía una orden manager solo con Carpenter terminado. No confirma barril producido. |
| `GATHER_FOOD` | Aproximación no equivalente | `getplants` designa por especie; no representa cantidad de trabajos completados. Sin site-plan se reporta como no admitida. |
| `GATHER_WOOD` | Aproximación no equivalente | Designa árboles; no implica tala, acarreo ni madera disponible. |
| `EXPAND_FARM` | Aproximación no equivalente | Quickfort designa/construye según blueprint y cursor autorizados; no implica capacidad terminada. |

El adaptador devuelve la acción seleccionada junto con su factibilidad. Si la
acción no está admitida, la conserva en el reporte y no la sustituye por
`WAIT`.

