# Reporte técnico final: calibración y transferencia V2C

## Alcance y evidencia

El objetivo fue transferir la heurística V2C optimizada a observaciones reales
sin modificar sus parámetros congelados ni atribuir al videojuego capacidades
que solo existen en el simulador. La evidencia consolidada comprende 230 tareas
offline de compatibilidad (21 iniciales, 40 de piloto y 169 de transferencia),
1578 trayectorias físicas simuladas y 4728 registros de supervivencia. Los
3240 registros nocturnos proceden de 810 trayectorias de 3360 días y sus
prefijos; los 1440 confirmatorios proceden de 720 trayectorias de 336 días y el
prefijo de 168. Por ello los registros derivados no son muestras independientes.

## Evolución de la política

1. **V1 portable** observa un contrato pequeño y solo decide `WAIT`, `BREW` y
   `MAKE_BARREL`.
2. **FinalHeuristicV2C** usa observaciones completas del simulador y añade
   `GATHER_FOOD`, `EXPAND_FARM` y `GATHER_WOOD`. Es la configuración congelada
   `cfg_9038ea8ed0d9`.
3. **V2C híbrida protegida** proyecta mediciones de DFHack, comprueba
   accesibilidad, talleres, contenedores y órdenes, y se abstiene cuando no
   puede justificar una acción. Fue mejor en seguridad offline, pero su contrato
   de DFHack se aplicó indebidamente a acciones exactas del simulador.
4. **V2C consciente de capacidades** separa explícitamente dos contratos.
   `simulator_complete` conserva todas las capacidades exactas de V2C y puntúa
   `BUILD_STILL`/`BUILD_CARPENTER` solo cuando falta infraestructura.
   `dfhack_protected` mantiene las restricciones reales y solo intenta V1 como
   alternativa verificable; no habilita construcciones ni designaciones no
   autorizadas.

## Función de puntuación

Para cada acción válida se calcula

\[
S(a)=4.0\,U(a)+2.0\,B(a)-0.75\,C(a)-3.0\,O(a),
\]

donde `U` es urgencia inmediata, `B` beneficio futuro, `C` costo normalizado de
recursos y trabajo, y `O` penalización por sobreproducción. `WAIT` conserva un
sesgo de 0.05. Las reservas objetivo son 28 días de bebida y 42 de alimento;
los umbrales críticos son 21 y 7 días. Se usan 1/12 unidades por persona y día,
25 bebidas esperadas por elaboración, cinco plantas máximas por elaboración y
un rendimiento de cinco bebidas por planta. El preencolado admite como máximo
un día de espera de recursos, una orden `BREW` pendiente y preserva siete días
de alimento. Todos estos valores son los de la configuración definitiva; no se
reoptimizaron durante la calibración.

Las inversiones de arranque reutilizan la misma ecuación y pesos. Solo aparecen
si falta el taller, no existe una orden equivalente, hay piedra y trabajadores
observables y la inversión habilita una necesidad real. No constituyen una
copia de reglas de otra estrategia ni nuevos hiperparámetros buscados.

## Compatibilidad observacional y de acciones

El simulador entrega inventario accesible, población, trabajo, producción
encolada/en ejecución, agricultura por etapa, infraestructura terminada,
reservas naturales y contenedores. DFHack aporta conteos de MEAT, FISH, PLANT y
DRINK, talleres y órdenes, pero los conteos no marcados no prueban siempre
accesibilidad o reserva; tampoco una orden enviada prueba producción terminada.

| Acción | Simulador | Interfaz DFHack disponible |
|---|---|---|
| WAIT | exacta | admitida |
| BREW | exacta | envío admitido con comprobaciones; no prueba finalización |
| MAKE_BARREL | exacta | envío admitido con comprobaciones |
| GATHER_FOOD / GATHER_WOOD / EXPAND_FARM | exactas | designaciones aproximadas, no autorizadas automáticamente |
| BUILD_STILL / BUILD_CARPENTER | exactas en la variante | no implementadas ni validadas en DFHack |

## Resultados por fase

- **Compatibilidad inicial (21 tareas):** V1 estuvo disponible en 7/7 casos;
  V2C directa y adaptada en 6/7, con una acción no admitida. En el estado real
  registrado solo V1 pudo decidir.
- **Piloto de variantes (40 tareas):** verificó determinismo, exclusiones y
  estados explícitos antes de la selección.
- **Transferencia (169 tareas):** la híbrida protegida tuvo cero acciones
  inviables y redundantes en desarrollo/validación; respondió con seguridad a
  11/18 necesidades críticas de desarrollo y 6/11 de validación. Estas son
  pruebas offline, no supervivencia.
- **Nocturna (810 trayectorias, 3240 registros):** a 3360 días, V2C definitiva
  obtuvo supervivencia media 1839.819 y censura 0.5407; la híbrida protegida,
  657.770 y 0.1778; V1, 690.267 y 0.1889. La híbrida acumuló 7754 abstenciones
  frente a cero en las referencias.
- **Piloto de corrección (48 trayectorias):** a 168 días la variante consciente
  alcanzó media 136.667 y censura 0.75, frente a 123.417/0.6667 de V2C final,
  76.0/0.3333 de la híbrida y 73.333/0.3333 de V1; no hubo rechazos.
- **Confirmación (720 trayectorias, 1440 registros):** a 336 días,
  `v2c_capability_aware` alcanzó media 232.389 y censura 0.6389; V2C final,
  221.017/0.6111; híbrida protegida, 126.950/0.3167; V1,
  123.978/0.3000. La seleccionada tuvo déficit alimentario normalizado 0.07295,
  déficit hídrico 0.000549, cero rechazos y cero abstenciones. La híbrida tuvo
  3529 abstenciones confirmatorias.

Las tablas completas por condición y dificultad están en `phases/`; los
agregados globales verificables están en `generated/survival_global.csv`.

## Causa de la regresión y corrección

De las 7754 abstenciones nocturnas, 7649 fueron `action_incompatible`, 65
`external_intervention_required` y 40 `insufficient_information`. La causa
dominante fue el adaptador: anuló `GATHER_FOOD`, `GATHER_WOOD` y `EXPAND_FARM`
porque son aproximadas en DFHack, aunque eran acciones exactas y factibles en
el simulador. El evaluador convirtió la abstención en `WAIT` únicamente para
avanzar el reloj y la contabilizó por separado. La proyección completa no era
la causa principal.

El escenario sin talleres/granja reveló una capacidad distinta: V2C final no
puede construir `STILL` ni `CARPENTER`, aunque el simulador sí admite esas
acciones. La variante consciente agregó inversiones puntuadas y volvió a la
política congelada después de completar la infraestructura. La confirmación
mejoró precisamente esos escenarios sin retirar las restricciones de DFHack.

## Selección, límites y validez

La selección de `v2c_capability_aware` se fundamenta en la confirmación pareada
con semillas nuevas 6201–6210 y en conservar el comportamiento de V2C cuando el
contrato está completo. Es definitiva **para el simulador** y candidata para
integración real supervisada. No se afirma supervivencia real, construcción de
talleres en DFHack ni equivalencia entre observaciones simuladas y reales.

Las comparaciones no aíslan solo la puntuación: V1 tiene menor espacio de
acciones y observaciones. Los controles sintéticos miden compatibilidad, no
transiciones del juego. Los prefijos de horizonte no son trayectorias nuevas.
La interfaz real depende todavía de accesibilidad explícita, permisos de
designación, confirmación de trabajos y seguimiento antes/después de órdenes.

## Complejidad

La política recorre un conjunto constante de candidatos y agrega conteos sobre
las tablas observadas de órdenes, inventario, agricultura e infraestructura.
Con `J` órdenes y `R` entradas de recursos, el costo por decisión es
`O(J + R)` y la memoria adicional es `O(1)` salvo la observación recibida. La
cadencia es diaria en el simulador; el costo registrado se conserva por episodio
en los CSV originales.

