# Guía individual para presentar V2C

## Explicación intuitiva

La política funciona como una lista de alternativas con una misma unidad de
comparación. Cada día pregunta:

1. ¿Qué tan urgente es esta acción?
2. ¿Cuánto déficit futuro cubre?
3. ¿Cuántos recursos y trabajadores compromete?
4. ¿Estoy produciendo o encolando más de lo necesario?

La urgencia y el beneficio suman; el costo y la sobreproducción restan. Antes de
puntuar, la política elimina acciones imposibles o redundantes. No intenta
predecir toda la partida: usa reservas, trabajos visibles y producción próxima
para tomar una decisión diaria explicable.

La idea central de V2C es reconocer que las plantas compiten entre alimento y
bebida. En vez de exigir un lote fijo de cinco plantas, permite elaborar con las
plantas disponibles, calcula la bebida real que producirán y penaliza el riesgo
alimentario. También puede preencolar una elaboración si la cosecha ya está
lista y llegará dentro del límite seleccionado.

## Pseudocódigo fiel

```text
al reiniciar:
    limpiar memoria de BREW y MAKE_BARREL
    guardar duraciones y límites del simulador

en cada decisión diaria:
    reconciliar memoria con bebidas y barriles observados
    puntajes = {WAIT: 0.05}

    proyectar la observación completa al contrato portable
    agregar candidatos MAKE_BARREL válidos de V1

    calcular demanda, reservas y producción futura de comida
    si hay comida silvestre, déficit y espacio en cola:
        puntuar GATHER_FOOD 1 o 2
    si semillas y capacidad justifican nuevas parcelas:
        puntuar EXPAND_FARM 1 o 2
    si faltará madera para barriles y hay árboles:
        puntuar GATHER_WOOD 1

    eliminar candidatos BREW conservadores heredados
    si existe alambique, trabajador, barril actual o próximo,
       plantas actuales o cosecha lista, déficit de bebida y espacio en cola:
        calcular lote parcial, rendimiento y espera
        puntuar BREW 1

    elegir el mayor puntaje con desempate por orden fijo
    registrar memoria solo para BREW o MAKE_BARREL
    devolver {type, quantity}; si no hay mejor opción, WAIT

después del paso:
    si una orden recordada fue rechazada, retirarla de memoria
```

## Ejemplo verificable

Se tomó la observación inicial determinista de `combined_scarcity`, semilla de
desarrollo 1009, sin avanzar el simulador. Hay 7 habitantes, 5 alimentos, 4
plantas, 4 semillas, 1 madera, 9 bebidas, 1 barril vacío, 6 parcelas y 12
unidades de comida silvestre.

La política definitiva genera estos candidatos:

| Acción | Urgencia | Beneficio | Costo | Sobreproducción | Puntaje |
|---|---:|---:|---:|---:|---:|
| WAIT | 0 | 0 | 0 | 0 | 0.050000 |
| GATHER_FOOD 1 | 0.232143 | 0.081633 | 0.107143 | 0 | 1.011480 |
| GATHER_FOOD 2 | 0.258673 | 0.163265 | 0.214286 | 0 | 1.200510 |
| BREW 1 | 0.472327 | 0.640000 | 0.478571 | 0 | 2.810378 |

Para `BREW 1`:

```text
4(0.4723265) + 2(0.64) - 0.75(0.4785714) - 3(0) = 2.8103776
```

El lote consume las 4 plantas disponibles, espera aproximadamente 2 días y
produce 20 bebidas. Su reserva proyectada es 13.43 días. Como 2.810378 es el
mayor puntaje, la acción elegida es `{"type": "BREW", "quantity": 1}`.

El ejemplo se reproduce con `FinalHeuristicV2C.score_actions()` y está cubierto
por las pruebas de mecánica, fórmula ponderada y determinismo.

## Resultados para mostrar

1. **Evolución del piloto:** V1 97.25 días, V2A 114.67, V2B 132.00 y V2C 168.00.
2. **Optimización controlada:** 200 configuraciones, 3200 episodios; 108 tuvieron
   16/16 horizontes. La configuración final fue primera en A y B.
3. **Generalización:** 40/40 horizontes, hidratación cero y menor déficit
   alimentario entre las candidatas.
4. **Sostenibilidad:** 120/120 hitos para la ganadora; los tres horizontes
   produjeron 120 registros por candidata.
5. **Ablación:** sin urgencia la media cae de 168.00 a 142.03; retirar costo o
   sobreproducción también causa muertes. Retirar beneficio futuro eleva el
   déficit y deja una orden pendiente.
6. **Evaluación final:** V2C optimizada 147.73 días y 81.67% de horizontes;
   original 144.78 y 77.50%; V1 94.48 y 47.50%.
7. **Matiz importante:** en brutal, V2C original tuvo 126.7 días y la optimizada
   124.9. La selección se sostiene por el conjunto de fases, no porque gane cada
   subconjunto.

## Preguntas probables y respuestas

### ¿Por qué no usar una regla fija de reservas?

Porque una misma planta puede alimentar o producir bebida y los trabajos
compiten por trabajadores. El puntaje hace explícito el beneficio, costo y cola
de cada alternativa. Una regla fija no distingue un lote parcial urgente de una
elaboración que agotaría comida.

### ¿Por qué el ranking es lexicográfico?

El objetivo principal es supervivencia. No sería aceptable reducir muertes solo
para ahorrar plantas. Entre configuraciones con supervivencia comparable se
priorizan horizonte, hidratación, alimentación, validez de órdenes y eficiencia.

### ¿Cómo evitas órdenes infinitas?

La observación cuenta trabajos en cola, ejecución y espera. Cada tipo tiene un
límite. BREW final permite uno pendiente; expansión y madera también uno;
recolección de comida permite dos. La memoria portable de cerveza y barriles
expira y se reconcilia con cambios observados.

### ¿Por qué elaborar parcialmente?

El simulador consume entre una y cinco plantas disponibles y produce cinco
bebidas por planta. V1 asumía lotes completos de cinco; en escasez combinada eso
impedía actuar con cuatro o menos plantas. V2C usa el rendimiento observado y no
inventa un lote fijo.

### ¿Qué demuestra la ablación?

Demuestra la contribución funcional de cada término dentro de esta política y
este simulador. No prueba causalidad universal. Urgencia es el componente más
crítico; costo y sobreproducción protegen recursos; beneficio futuro mejora el
balance aun cuando la supervivencia de 168 días empata.

### ¿La mejora frente a V1 es solo algorítmica?

No. V1 usa observaciones portables y tres acciones. V2C observa agricultura,
trabajo, reservas naturales e infraestructura y añade tres acciones. La
comparación sirve como referencia operativa, pero no aísla solo la fórmula.

### ¿Por qué elegir esta configuración si no gana siempre en brutal?

Fue seleccionada antes de abrir las semillas finales, ganó generalización y
sostenibilidad y mantuvo los cuatro componentes respaldados por ablación. En la
evaluación final mejora la media global, la fracción de horizonte y los déficits;
la pérdida pequeña en brutal se reporta como limitación.

### ¿Funciona en Dwarf Fortress real?

No está comprobado. El adaptador disponible es de solo lectura, carece de las
observaciones extendidas y no ejecuta órdenes. Los resultados son del simulador.

### ¿Cuál es la complejidad?

Por decisión es `O(N+I+J+C)`: población, tipos de inventario, trabajos y
contenedores visibles. El número de acciones candidatas es constante. La memoria
temporal principal es `O(N+I)` por la proyección de observación.

### ¿Qué harías después?

Primero construiría y validaría un adaptador DFHack en una partida desechable,
sin ajustar parámetros con las semillas finales. Después estudiaría anticipación
alimentaria para `combined_scarcity` y dificultad brutal.

## Por qué V2C definitiva sobre versiones anteriores

V2A resuelve parte de la comida, V2B añade producción sostenible, y V2C elimina
el bloqueo de hidratación mediante lotes parciales y espera proyectada. La
optimizada conserva supervivencia e hidratación de V2C original y usa menos
plantas, madera y déficit alimentario en el conjunto final. Su ventaja es
modesta frente a V2C original, pero fue consistente con el protocolo de selección
predefinido y no depende de información de la evaluación final.
