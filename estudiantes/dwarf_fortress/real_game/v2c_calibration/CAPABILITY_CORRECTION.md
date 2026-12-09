# Corrección dirigida por capacidades

## Diagnóstico

En los registros de horizonte máximo de la evaluación de 810 trayectorias, la
híbrida protegida acumuló 7754 abstenciones: 7649 `action_incompatible`, 65
`external_intervention_required` y 40 `insufficient_information`.

La causa principal fue aplicar el contrato de ejecución real a observaciones
completas del simulador. FinalV2C seleccionaba `GATHER_FOOD`, `GATHER_WOOD` o
`EXPAND_FARM`; el simulador implementa esas acciones exactamente, pero
`ACTION_COMPATIBILITY` las clasifica correctamente como designaciones
aproximadas para DFHack. El adaptador las anulaba y el evaluador enviaba un WAIT
de transporte. La proyección contenía los campos exactos; no fue la causa. Las
65 intervenciones procedieron de controles de contenedor u orden y las 40
insuficiencias, principalmente, de prohibir preencolado sin planta disponible
aunque V2C observaba una cosecha próxima.

El arranque sin talleres también reveló una limitación distinta: FinalV2C puede
`WAIT`, elaborar, fabricar barriles, recolectar comida/madera y ampliar granjas,
pero no puede emitir `BUILD_STILL` ni `BUILD_CARPENTER`. El simulador sí admite
ambas acciones. Sin Still, ninguna de las políticas comparadas podía recuperar
la producción de bebidas.

## Variante consciente de capacidades

`SimulatorCapabilityV2C` conserva sin cambios la puntuación y decisión de
FinalV2C cuando existe la infraestructura. Solo cuando falta añade candidatos
`BUILD_STILL_1` y `BUILD_CARPENTER_1`. Urgencia, beneficio futuro, costo de
piedra/trabajo y sobreproducción se combinan con los pesos definitivos ya
congelados. No se añadieron hiperparámetros ni umbrales buscados.

`CapabilityAwareHybrid` exige elegir explícitamente un contrato:

- `simulator_complete`: conserva todas las acciones exactas del simulador y las
  inversiones puntuadas.
- `dfhack_protected`: no habilita acciones de construcción ni designaciones
  aproximadas. Después de rechazar una propuesta intenta V1 solo si esa
  alternativa puede verificarse; en otro caso conserva la abstención.

## Piloto

El piloto pareado ejecutó 48 trayectorias: seis condiciones, dos dificultades,
una semilla y cuatro políticas, a 168 días. Hubo cero acciones rechazadas.

- En todas las condiciones con observaciones completas e infraestructura, la
  nueva variante igualó exactamente la supervivencia de FinalV2C.
- Sin talleres/granja, normal: FinalV2C, V1 y la híbrida anterior sobrevivieron
  26 días; la variante nueva llegó a 168 días.
- Sin talleres/granja, brutal: las referencias sobrevivieron 19 días; la nueva
  variante alcanzó 36 días.
- La nueva variante construyó Still y, cuando fue necesario, Carpenter; después
  volvió a las decisiones definitivas sin abstenciones.

La mejora solo está demostrada en el simulador. FinalV2C continúa como política
principal hasta completar la confirmación.

## Confirmación preparada

El protocolo usa diez semillas nuevas 6201–6210, seis condiciones priorizadas,
tres dificultades y horizontes 168/336. Son 720 trayectorias físicas y 1440
registros, con límite acumulado de 2700 segundos y reanudación mediante
checkpoint.

Desde `estudiantes/dwarf_fortress/`:

```powershell
$env:PYTHONPATH = "simulator;."; py -3.12 -B -m real_game.v2c_calibration.capability_confirmation --max-seconds 2700 --output real_game/results/v2c_capability_confirmation
```
