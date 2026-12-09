# Diagnóstico y recomendación para la siguiente prueba real

## Evidencia disponible

Se inspeccionaron íntegramente los documentos de Hermy, el runner y los siete
registros recuperados en la rama de evidencia. Los siete comparten el mismo
patrón relevante de inventario: 15 unidades MEAT, 15 FISH, 30 PLANT, 60 DRINK,
15 BARREL y 3 WOOD. Solo una transición real de 1200 ticks está verificada; fue
una decisión `WAIT`, sin cambio de inventario ni órdenes. No existe todavía una
transición de producción completada.

Los registros también confirman dos talleres designados en etapa 0/3 con
trabajos de construcción suspendidos, y una tala pendiente. Son acciones
manuales de preparación, no decisiones de la heurística ni producción.

## Discrepancias principales

1. Los conteos de objetos no prueban acceso. V2C necesita recursos disponibles,
   no solo existentes o sin banderas.
2. El runner distingue talleres terminados para la máscara de acciones, pero no
   entrega a V2C todos los talleres pendientes, suspendidos y bloqueadores.
3. Las órdenes manager se observan, pero el estado de trabajos, suspensión,
   trabajador y finalización es incompleto.
4. La política usa rendimientos y tiempos auditados del simulador. No existe
   una calibración real que justifique reutilizarlos como hechos de DF.
5. `GATHER_FOOD`, `GATHER_WOOD` y `EXPAND_FARM` son designaciones aproximadas,
   no equivalentes a producción terminada.
6. Agricultura, reservas naturales, presión laboral y factores de economía no
   están disponibles con el contrato actual.

Por estas razones, el snapshot real registrado permite reproducir V1 (`WAIT`),
pero V2C directa y V2C adaptada quedan correctamente como
`insufficient_observation`. Ejecutar V2C rellenando ceros o valores normales
habría convertido ausencia de medición en falsa evidencia.

## Resultado de la prueba de humo

La prueba ejecutó nueve tareas: tres políticas sobre el estado real registrado,
escasez sintética de bebidas y falta sintética de contenedores.

- V1 portable: 3/3 decisiones disponibles y deterministas.
- V2C directa: disponible solo en los dos controles con contrato completo.
- V2C adaptada: mismo resultado y misma acción que V2C directa en esos dos
  controles; bloqueó el estado real incompleto sin seleccionar `WAIT`.
- En escasez de bebidas, las tres seleccionaron `BREW`.
- En falta de contenedores, las tres seleccionaron `MAKE_BARREL`.
- BREW y MAKE_BARREL se etiquetaron como “admitida para envío de orden”, nunca
  como trabajo iniciado o producción completada.
- La reanudación no repitió tareas y el analizador generó CSV y reporte.

Esto prueba coherencia del contrato, no supervivencia ni mejora en el juego.

## Casos controlados preparados

El protocolo completo contiene siete estados: uno real registrado y seis
sintéticos identificados explícitamente para comida, bebida, contenedores,
inaccesibilidad, talleres incompletos y una orden BREW bloqueada. En el último,
V1 vuelve a proponer BREW porque su memoria no observa la cola; V2C adaptada
respeta la orden pendiente y espera. En escasez alimentaria V2C propone
`GATHER_FOOD`, pero la interfaz la conserva como acción `not_admitted` porque la
semántica real solo es una designación aproximada.

No se justifica multiplicar estos estados: solo existe un patrón real de stock
y ninguna transición productiva. El máximo de cuatro horas queda implementado,
pero una evaluación extensa debe esperar datos nuevos y mecánicamente distintos.

## Siguiente prueba supervisada recomendada

1. Confirmar `test2`, pausa, IDs 80–86 y hash/copia del baseline.
2. Terminar un Still y verificar etapa máxima; observar un barril vacío y
   plantas que el trabajo pueda reservar.
3. Capturar antes: órdenes manager, trabajos con suspensión/material/trabajador,
   inventario por tipo y contenedor, talleres y reloj.
4. Solicitar una única orden BREW elegida por la política, sin afirmar éxito.
5. Avanzar un intervalo corto y supervisado; capturar orden aceptada, trabajo
   iniciado o bloqueado, consumo de plantas, contenedor y bebida producida.
6. Solo después de una finalización verificable, calibrar tiempos/rendimiento y
   decidir si V2C puede emitir una acción real. No cambiar sus parámetros.

No se ejecutó Dwarf Fortress, no se conectó DFHack y no se emitieron comandos de
mutación durante este trabajo.

