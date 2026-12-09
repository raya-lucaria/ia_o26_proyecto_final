# Reporte técnico consolidado de la heurística V2C

## 1. Problema

La estrategia administra inventarios y capacidad productiva en el simulador de
supervivencia del proyecto. En cada decisión diaria debe elegir una acción que
mantenga comida y bebida suficientes para la población sin saturar la cola de
trabajo, consumir plantas que todavía se necesitan como alimento ni invertir en
infraestructura innecesaria. El objetivo experimental es maximizar los días
hasta la primera muerte, con censura al horizonte configurado.

El problema difícil aparece en `combined_scarcity`: hay poca comida, plantas,
semillas, madera, bebidas y barriles. Las plantas sirven como alimento y como
insumo de cerveza. Elaborar demasiado pronto protege la hidratación pero puede
agravar el hambre; esperar puede dejar a la fortaleza sin bebida antes de que
termine la elaboración.

## 2. Evolución de la estrategia

### V1

V1 opera sobre la interfaz portable y únicamente selecciona `WAIT`, `BREW` o
`MAKE_BARREL`. Introdujo la función de puntuación ponderada y memoria limitada
de órdenes, pero no puede responder directamente a escasez de alimentos ni
invertir en granjas. En el piloto comparable de 12 episodios por política obtuvo
97.25 días medios.

### V2A

V2A conserva las decisiones de bebidas y barriles y añade `GATHER_FOOD`. La
recolección depende de reservas silvestres observadas, déficit proyectado y
disponibilidad laboral. Alcanzó 114.67 días medios en sus 12 episodios del
piloto.

### V2B

V2B añade `EXPAND_FARM` y `GATHER_WOOD`. La expansión se limita por semillas,
capacidad deseada, máximo de parcelas y órdenes pendientes. La madera solo se
recolecta cuando existe un déficit que puede bloquear barriles. V2B alcanzó
132.00 días medios y 9/12 horizontes, pero en `combined_scarcity` seguía
fallando por hidratación.

### V2C

V2C conserva las decisiones alimentarias de V2B y reemplaza únicamente el
candidato de elaboración. Usa el rendimiento real del simulador de cinco
bebidas por planta, permite lotes parciales de una a cinco plantas y considera
la preencolación cuando una cosecha está lista o en recolección. También estima
el tiempo de espera por recursos, trabajos prioritarios y dos días de
elaboración. La V2C original alcanzó 168 días en 12/12 episodios del piloto, sin
déficit de hidratación, rechazos ni órdenes pendientes finales.

### V2C optimizada

La búsqueda acotada evaluó 200 configuraciones y 3200 episodios de desarrollo.
La configuración definitiva es `cfg_9038ea8ed0d9`, con hash de parámetros
`9038ea8ed0d96282988f455b7726db9fb38824dc0ff0da66221a45c584d13823`.
El constructor público `FinalHeuristicV2C` carga una copia versionada y valida
ese hash; no consulta resultados locales.

## 3. Observaciones y acciones

V2C requiere la observación completa `simulator_full_v0.2`:

- tiempo y población viva;
- inventario disponible de comida, plantas, semillas, madera y piedra;
- bebidas accesibles, barriles totales, vacíos y reservados;
- talleres, parcelas y construcciones pendientes;
- trabajadores disponibles, ocupados y lesionados;
- trabajos en cola, ejecución o espera de trabajador;
- etapas agrícolas, semillas y rendimiento esperado;
- dificultad, economía, factores de suelo y madera;
- reservas naturales de comida, árboles y piedra.

El espacio de acciones definitivo es `WAIT`, `BREW`, `MAKE_BARREL`,
`GATHER_FOOD`, `EXPAND_FARM` y `GATHER_WOOD`. Las cantidades candidatas están
acotadas. La política emite una acción por decisión diaria y usa un orden fijo
para desempatar.

V1 no es equivalente en interfaz: recibe la proyección portable y solo puede
emitir tres acciones. Por ello, las comparaciones contra V1 miden conjuntamente
la lógica y la ampliación del espacio de observación/acción.

## 4. Función de puntuación

Para cada acción factible distinta de espera se calcula

\[
S(a)=w_U U(a)+w_F F(a)-w_C C(a)-w_O O(a).
\]

La configuración definitiva usa

\[
(w_U,w_F,w_C,w_O)=(4.0,2.0,0.75,3.0),
\]

y `WAIT` recibe el sesgo fijo 0.05. Gana la acción factible con mayor
puntuación; el orden declarado resuelve empates de forma determinista.

### Urgencia, U

Mide la escasez actual y la proximidad a una reserva crítica. Para elaborar,
sea `D` la demanda diaria, `T=max(25,28D)` el objetivo, `B` las bebidas y
`delta=max(0,T-B)` el déficit. Con espera estimada `tau`, la reserva proyectada
es

\[
R'=\frac{\max(0,B-D\tau)}{D}.
\]

La escasez normalizada es `s=clip(delta/T)` y la criticidad
`c=clip((21-R')/21)`. Si el lote produce `Y` bebidas, la cobertura `k` ajusta la
urgencia:

\[
U_{brew}=(0.4s+0.6c)(0.5+0.5k).
\]

Comida, granja, barriles y madera usan medidas análogas ligadas al déficit que
cada acción puede aliviar.

### Beneficio futuro, F

Representa la fracción del déficit que cubrirá la producción esperada. Para
elaborar, `F=min(Y,delta)/T`. Para expandir la granja se usa el rendimiento de
un ciclo, y para recolectar se usa el rendimiento esperado limitado por la
reserva natural. Este término favorece acciones cuyo efecto persiste más allá
del día actual.

### Costo de recursos, C

Combina consumo de insumos y competencia laboral. En `BREW` pondera fracción de
plantas consumidas (0.45), riesgo de reducir la reserva alimentaria (0.35) y
costo laboral (0.20). El costo laboral considera duración, fracción ocupada de
la fuerza de trabajo y presión de cola. Las otras acciones aplican el mismo
principio con sus recursos relevantes.

### Sobreproducción, O

Penaliza exceder la reserva objetivo multiplicada por su margen y suma presión
por trabajos ya pendientes. Evita llenar barriles, recolectar comida o ampliar
granjas cuando la producción existente ya cubre la necesidad.

## 5. Administración de recursos y producción

La demanda se expresa en unidades por persona y día. La política estima
reservas de comida y bebida a partir de población, inventario y producción
futura. La configuración final usa 28 días como objetivo de bebida, 21 como
nivel crítico, 42 como objetivo alimentario y 7 como nivel crítico de comida.

Antes de puntuar se descartan acciones inválidas: falta de taller, trabajadores,
recursos naturales, semillas o capacidad; límites de cola alcanzados; inversión
sin brecha; o producción que ya supera el objetivo. Los límites definitivos son
dos recolecciones de comida, una expansión, una recolección de madera y una
elaboración pendiente para la lógica V2C. Las listas internas de memoria de V1
se reconcilian con cambios observados y expiran en cuatro decisiones.

La granja se dimensiona con demanda, duración del cultivo, rendimiento esperado
y margen 1.3. Nunca solicita más parcelas que semillas utilizables o el máximo
del simulador. La madera se conserva solo si existe una dependencia probable de
barriles; la reserva final seleccionada es cero porque la búsqueda favoreció
recolección bajo demanda.

## 6. Selección de parámetros

La optimización modificó únicamente umbrales y límites con efecto mecánico:
reservas críticas y objetivo, márgenes de sobreproducción, trabajos pendientes,
capacidad agrícola, reserva de madera, presión de cola, reserva alimentaria para
elaborar, espera de preencolado y reparto de urgencia. No modificó rendimientos,
costos ni duraciones del simulador.

La búsqueda fue reproducible, con semilla fija, máximo de 200 configuraciones,
checkpoint incremental y ranking lexicográfico: supervivencia media, fracción
que alcanza el horizonte, hidratación, alimentación, acciones rechazadas,
órdenes bloqueadas y uso de recursos. V2C original quedó en posición 68. De las
200 configuraciones, 108 alcanzaron el horizonte en sus 16 episodios.

En desarrollo, la configuración definitiva logró 168 días en 16/16 episodios,
cero déficit de hidratación y tasa alimentaria 0.002976, frente a 0.011798 de
V2C original.

## 7. Metodología experimental

Las decisiones se tomaron diariamente, con inicio fijo y enemigos desactivados.
Los cuatro escenarios fueron `scarce_food`, `scarce_drinks`,
`container_shortage` y `combined_scarcity`. Las métricas de déficit se
normalizaron por días-enano vivos para no favorecer episodios cortos.

Las familias de semillas fueron separadas:

- desarrollo de optimización: 1009, 1013, 1019 y 1021;
- generalización: 4101–4110;
- sostenibilidad: 4201–4210;
- ablación: 4301–4310;
- robustez: 4401–4410;
- evaluación final independiente: 4901–4910.

La evaluación final permaneció cerrada hasta congelar `cfg_9038ea8ed0d9`. Sus
resultados no se usaron para reajustar parámetros.

Sostenibilidad ejecutó una trayectoria determinista de 3360 días por combinación
y registró hitos exactos en 336 y 1680. Una prueba comparó esos prefijos con
corridas independientes y confirmó equivalencia. Así, 360 registros provienen
de 120 trayectorias sin triplicar simulaciones.

## 8. Resultados verificados

### Pilotos

| Política | Episodios | Supervivencia media | Horizontes |
|---|---:|---:|---:|
| V1 | 12 | 97.25 | 6 |
| V2A | 12 | 114.67 | 6 |
| V2B | 12 | 132.00 | 9 |
| V2C original | 12 | 168.00 | 12 |

El salto V2B–V2C se concentró en hidratación: V2B tuvo 6.58 días-enano de
déficit medio y V2C cero. V2C no tuvo rechazos ni órdenes pendientes finales.

### Generalización, fase A

`cfg_9038ea8ed0d9` alcanzó 168 días en 40/40 episodios, déficit de hidratación
cero, tasa alimentaria 0.002466, cero rechazos y cero órdenes bloqueadas. Fue la
primera del ranking; `cfg_3ebbb61fe303` y `cfg_41046c8b9cc6` pasaron a B.

### Sostenibilidad, fase B

La ganadora y `cfg_3ebbb61fe303` alcanzaron todos los hitos. La media de 1792
días refleja el conjunto equilibrado de horizontes 336, 1680 y 3360. La ganadora
tuvo tasa alimentaria 0.000285 frente a 0.000466 y mantuvo déficit de hidratación
cero. La tercera candidata alcanzó 97.5% de los hitos.

### Ablación, fase C

| Variante | Supervivencia media | Fracción de horizonte | Déficit alimentario |
|---|---:|---:|---:|
| Completa | 168.000 | 1.000 | 0.005676 |
| Sin beneficio futuro | 168.000 | 1.000 | 0.007377 |
| Sin sobreproducción | 165.875 | 0.975 | 0.007256 |
| Sin costo de recursos | 165.725 | 0.975 | 0.009417 |
| Sin urgencia | 142.025 | 0.725 | 0.032866 |

La ablación respalda conservar los cuatro componentes. Urgencia tiene el mayor
efecto, pero beneficio futuro también reduce déficit y evitó la orden pendiente
observada al retirarlo.

### Robustez, fase D

En `hard` y `brutal`, la candidata logró 140.79 días medios y 76.25% de
horizontes. V2C original obtuvo 132.75 y 65%; V1, 94.75 y 48.75%. Las V2C usan
un espacio de acciones mayor, por lo que esta diferencia no es atribuible solo
a los pesos.

### Evaluación final independiente

| Política | Episodios | Supervivencia media | Horizonte | Hidratación | Alimentación |
|---|---:|---:|---:|---:|---:|
| V2C optimizada | 120 | 147.725 | 0.8167 | 0 | 0.018841 |
| V2C original | 120 | 144.775 | 0.7750 | 0.000016 | 0.026766 |
| V1 | 120 | 94.483 | 0.4750 | 0.008820 | 0.041630 |

Frente a V2C original, la optimizada ganó 14 pares, empató 92 y perdió 14. La
diferencia media fue +2.95 días, con menores déficits normalizados de hidratación
(-0.000058) y comida (-0.011983). Ninguna política emitió acciones rechazadas.
La optimizada terminó con 15 órdenes pendientes en 120 episodios, frente a 17
de V2C original.

Por dificultad, V2C optimizada obtuvo 165.825 días en normal, 152.45 en hard y
124.90 en brutal. V2C original obtuvo 165.825, 141.80 y 126.70. Por tanto, la
mejora no es uniforme: la optimizada fue mejor en hard, empató la media normal y
quedó 1.8 días debajo en brutal, aunque mantuvo hidratación cero.

Por escenario, la optimizada alcanzó 168 días en `scarce_drinks` y
`container_shortage`, 145.13 en `scarce_food` y 109.77 en
`combined_scarcity`. Este último sigue siendo el principal cuello de botella.

## 9. Justificación de la configuración definitiva

La selección se hizo antes de abrir las semillas finales. La candidata ganó A
por menor déficit alimentario entre las configuraciones que preservaron
supervivencia e hidratación, y ganó B por sostener todos los horizontes con la
menor tasa alimentaria. La ablación respaldó la estructura completa. La
evaluación final confirmó una ventaja pequeña pero reproducible en promedio
frente a V2C original, sobre todo en dificultad hard y escasez combinada, sin
sacrificar hidratación.

## 10. Complejidad computacional

En cada decisión, la política proyecta inventario y población, inspecciona un
número constante de tipos de recursos, recorre la lista visible de trabajos y,
para bebida, los contenedores. Si `N` es la población observada, `I` los tipos de
inventario, `J` los trabajos y `C` los contenedores, el costo temporal es

\[
O(N+I+J+C).
\]

El número de acciones candidatas es constante y el máximo usa un recorrido de
tamaño fijo. La memoria temporal es `O(N+I)` por la proyección portable; los
puntajes y memorias de órdenes están acotados por parámetros. Con `H` decisiones
diarias, el costo de política por episodio es `O(H(N+I+J+C))`. Esta cota no
incluye la actualización interna del simulador.

En la evaluación final, 120 episodios de V2C optimizada consumieron 13.51 s de
pared y 12.94 s de CPU en la máquina de ejecución. V2C original consumió 15.43 s
y 14.45 s. Estos tiempos son mediciones locales, no garantías de rendimiento en
otras máquinas.

## 11. Limitaciones y trabajo futuro

- El simulador es una aproximación no calibrada completamente con el juego.
- V2C depende de observaciones extendidas ausentes en el adaptador DFHack.
- `combined_scarcity` y `scarce_food` todavía producen muertes, especialmente en
  brutal.
- El ranking lexicográfico establece prioridades de diseño; no estima
  significancia causal de cada parámetro.
- Las trayectorias de sostenibilidad comparten prefijos derivados y no son 360
  corridas independientes.
- La evaluación final tiene diez semillas por escenario y dificultad; permite
  comparación pareada, pero no cubre todas las configuraciones posibles.

Las mejoras futuras deberían validar primero observaciones y ejecución de
órdenes en una partida desechable mediante DFHack, y después estudiar políticas
que anticipen mejor la escasez alimentaria extrema. No corresponde reajustar la
configuración usando las semillas finales ya abiertas.
