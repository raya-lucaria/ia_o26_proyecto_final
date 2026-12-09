# Guía individual de presentación e integración

## Explicación intuitiva

La estrategia convierte cada necesidad observable en cuatro preguntas: ¿qué
tan urgente es?, ¿cuánto ayudará después?, ¿qué recursos/trabajo consume? y
¿producirá de más? Puntúa solo acciones cuyo contrato puede verificarse y elige
la mayor. La última corrección no cambia los parámetros: separa lo que el
simulador puede ejecutar de lo que DFHack autoriza realmente.

## Pseudocódigo fiel

```text
observar reservas, población, producción, trabajo e infraestructura
generar candidatos factibles de V2C
para cada candidato:
    S = 4*urgencia + 2*beneficio - 0.75*costo - 3*sobreproducción
si modo == simulator_complete y falta infraestructura:
    añadir BUILD_STILL/BUILD_CARPENTER solo con recursos, trabajo y sin duplicado
elegir el candidato de mayor puntuación (WAIT tiene sesgo 0.05)
si modo == dfhack_protected:
    proteger la acción con accesibilidad, taller, contenedor y órdenes observadas
    si no es ejecutable, probar explícitamente una alternativa V1 verificable
    si tampoco lo es, devolver una abstención tipada; nunca sustituirla en silencio
```

## Ejemplo verificable

En el control de arranque sin talleres, con hidratación crítica, piedra y mano
de obra observables y sin orden `BUILD_STILL`, el candidato de inversión recibe
`urgencia=0.4151836735`, `beneficio=0.64`, `costo=0.2342857143` y
`sobreproducción=0`. Su puntuación es:

`4×0.4151836735 + 2×0.64 − 0.75×0.2342857143 = 2.765020408`.

Supera al mejor candidato ordinario registrado (`EXPAND_FARM`, 1.40959), por lo
que el modo de simulador elige `BUILD_STILL_1`. La acción no se habilita en el
modo DFHack.

## Resultados que conviene mostrar

- 21 tareas iniciales: V1 7/7 disponible; V2C 6/7 y una incompatibilidad.
- 169 tareas: la híbrida protegida mejoró seguridad offline, pero eso no prueba
  supervivencia.
- 810 trayectorias: la restricción incorrecta produjo 7754 abstenciones y una
  caída de supervivencia media a 657.77 días frente a 1839.82 de V2C final.
- 720 trayectorias confirmatorias: consciente de capacidades 232.389 días y
  63.89% de censura a 336 días; V2C final 221.017/61.11%; cero abstenciones y
  rechazos en la variante seleccionada.

## Uso exacto

Desde `estudiantes/dwarf_fortress/`, con `simulator` y `.` en `PYTHONPATH`:

```python
from real_game.v2c_calibration.capability_variant import CapabilityAwareHybrid

policy = CapabilityAwareHybrid("simulator_complete")
policy.reset(observation, config)
action = policy.act(observation)
```

Para una medición real:

```python
policy = CapabilityAwareHybrid("dfhack_protected")
decision = policy.decide_measurement(measurement)
```

Alondra debe integrar únicamente la segunda forma en el runner real, conservar
el estado explícito de `decision_status`, revisar `excluded_actions` y ejecutar
solo acciones admitidas. `GATHER_*`, `EXPAND_FARM` y `BUILD_*` no deben enviarse
automáticamente. Una orden `BREW`/`MAKE_BARREL` enviada debe comprobarse después;
no equivale a producción completada.

## Preguntas previsibles

**¿Por qué no usar siempre V2C final?** Porque exige campos completos del
simulador que DFHack no garantiza y propone acciones sin ejecución real
confirmada.

**¿La híbrida protegida fue un fracaso?** No: mejoró seguridad de interfaz y
reveló el conflicto de contratos. Sí tuvo una regresión cuantificada al usarse
como política del simulador, que se conserva como evidencia negativa.

**¿Se reoptimizaron pesos para la corrección?** No. Se reutilizaron exactamente
4, 2, 0.75 y 3, junto con los parámetros congelados de V2C.

**¿Por qué la construcción es válida?** Solo en el simulador: esas acciones
existen en su espacio real. En DFHack permanecen no admitidas.

**¿Los 1440 registros son 1440 corridas?** No. Son dos horizontes derivados de
720 trayectorias físicas.

**¿Qué falta para afirmar transferencia real?** Una prueba supervisada que
confirme accesibilidad, envío, inicio y finalización de cada orden y que valide
las designaciones/construcciones en una partida controlada.

