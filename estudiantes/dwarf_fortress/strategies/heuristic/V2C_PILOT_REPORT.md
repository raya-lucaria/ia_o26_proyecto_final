# Reporte del piloto V2C: hidratación en escasez combinada

**Estado:** V2C implementada y piloto pareado de desarrollo terminado. No se
realizó optimización masiva, selección definitiva ni evaluación final.

## Integridad experimental

- Rama: `ariadna/heuristica-v2`, basada en `6c00c85`.
- Python: 3.12.4 mediante `py -3.12`.
- Comparación: V2B contra V2C, 2 políticas × 4 escenarios × 3 semillas =
  **24 episodios**.
- Semillas: `1009, 1013, 1019`, las mismas tres semillas de desarrollo del
  piloto anterior. Son disjuntas de validación (`2003, 2011, 2017, 2027`) y
  prueba final (`3001, 3011, 3019, 3023`).
- Configuración idéntica: horizonte 168 días, decisión diaria, dificultad
  normal, enemigos desactivados e inicio fijo (`randomized_start=False`).
- V1, V2A, V2B, simulador, estrategias ajenas, `BITACORA.md` y `main` no se
  modificaron.
- La evidencia previa se conservó. Los resultados originales nuevos están en
  el directorio ignorado `results/v2c_initial_pilot/`: `results.json` (47313
  bytes) y `episodes.csv` (9087 bytes).

## Diagnóstico de la deshidratación anterior

Las trazas V2B de `combined_scarcity` mostraron:

| Semilla | Supervivencia | Causa | Déficit comida | Déficit hidratación | Comida producida | Bebidas producidas | Acciones BREW | Estado BREW final |
|---:|---:|---|---:|---:|---:|---:|---:|---|
| 1009 | 23 | deshidratación | 0 | 21 | 11 | 0 | 0 | ninguna |
| 1013 | 23 | deshidratación | 0 | 24 | 11 | 0 | 0 | ninguna |
| 1019 | 26 | deshidratación | 0 | 34 | 19 | 0 | 1 | una pendiente |

El problema no era hambre: V2B eliminó el déficit alimentario antes de morir.
Tampoco faltaba inicialmente infraestructura o capacidad física:

- el escenario comienza con un Still;
- hay siete enanos y, antes de bajas, trabajadores suficientes;
- existen dos barriles; nueve bebidas ocupan uno y queda otro vacío;
- hay cuatro plantas y el agua está desactivada;
- `BREW` tiene prioridad 2, detrás de `HARVEST`/`PLANT` pero delante de las
  órdenes de barril, construcción y recolección.

La causa primaria fue una restricción conservadora heredada de V1. Su filtro
calcula órdenes posibles como
`floor((plantas - reserva_de_1) / 5)`. Con cuatro plantas obtiene cero y no
puntúa `BREW`. Las semillas 1009 y 1013 murieron antes de la primera cosecha:
completaron cero cosechas y produjeron cero bebidas. En 1019 se cosecharon siete
plantas, se consumieron cinco para una orden, pero esta apareció demasiado
tarde y seguía pendiente al morir; el tiempo de producción y la competencia
laboral fueron causas secundarias en ese episodio, no el bloqueo inicial.

La falta de madera o barriles tampoco explica el rescate inicial, pues ya había
un barril vacío. Sí afecta la producción sostenible posterior: V2C acabó
recolectando madera y fabricando un barril adicional por episodio combinado.

## Mecánica exacta auditada

`SurvivalSimulator.apply_action` acepta y crea una orden `BREW` siempre que la
acción y cantidad sean válidas y la cola global no exceda su límite. No exige
plantas, barril, Still ni trabajador al **encolar**.

Al **iniciar** el trabajo, `_start_job` exige simultáneamente:

1. un hueco libre de Still;
2. al menos una planta `MUSHROOM_HELMET_PLUMP` disponible;
3. un barril vacío, accesible, no prohibido, no reservado y con capacidad ≥5;
4. un trabajador disponible mediante el planificador.

El insumo real es:

```text
plantas_usadas = min(5, plantas_disponibles, floor(capacidad_barril / 5))
```

Por tanto admite lotes parciales de 1 a 5 plantas. Al completar el trabajo,
`_finish_job` produce exactamente:

```text
bebidas = 5 × plantas_usadas
```

y recupera el mismo número de semillas. El trabajo base requiere `brew_days=2`
antes de los modificadores de habilidad, fatiga, estrés y dificultad.

Las pruebas confirmaron directamente que una planta produce 5 bebidas, cuatro
producen 20 y recuperan cuatro semillas. También confirmaron que órdenes sin
plantas, barril o Still se aceptan pero quedan bloqueadas hasta cumplir los
prerrequisitos.

## Diseño de V2C

V2C hereda V2B sin modificarla. Conserva exactamente sus puntuaciones de
`GATHER_FOOD`, `EXPAND_FARM`, `GATHER_WOOD`, barriles y espera; reemplaza solo
las candidatas `BREW` conservadoras por una candidata parcial basada en la
mecánica auditada.

La forma ponderada permanece:

```text
score = 4.0 × urgencia + 2.0 × beneficio_futuro
        - 0.75 × costo_recursos - 3.0 × sobreproducción
```

Para una orden:

```text
demanda_diaria = población × 7/84
bebidas_esperadas = 5 × min(5, plantas, ceil(déficit_bebidas / 5))
espera = espera_recurso + retraso_laboral + brew_days
bebidas_proyectadas = max(0, bebidas_actuales - demanda_diaria × espera)
reserva_proyectada = bebidas_proyectadas / demanda_diaria
```

La urgencia combina 55 % del déficit respecto al objetivo de 56 días y 45 % de
criticidad de la reserva proyectada bajo 14 días; luego se modula por la parte
del déficit que cubre el lote. El beneficio futuro es la producción útil sobre
el objetivo.

El costo de recursos combina:

- 45 % fracción de plantas comprometida;
- 35 % riesgo de dejar comida por debajo de 14 días, incluyendo recolección
  pendiente y cosecha futura observada;
- 20 % trabajo, ocupación y presión de cola.

La espera laboral cuenta `PLANT` y `HARVEST`, que tienen prioridad superior, y
considera si caben en paralelo con los trabajadores disponibles. La
sobreproducción conserva el límite V1 de 1.3 veces el objetivo.

### Límites contra acumulación

- Máximo una orden `BREW` observada en cola o ejecución.
- Una sola orden por decisión; se eliminó `BREW_2` en V2C.
- Con plantas disponibles, la orden usa el lote parcial inmediatamente viable.
- Sin plantas, V2C solo preencola si existe una loseta `ready` o `harvesting`;
  no preencola por cultivos aún `growing` con tiempo desconocido.
- La espera observable de planta o barril debe ser ≤4 días.
- Sin Still o fuerza laboral futura observable, no crea candidata.
- Las respuestas rechazadas siguen reconciliando la memoria heredada.

Estos límites son deliberadamente más estrictos que `apply_action`: el
simulador acepta órdenes indefinidamente bloqueables, pero la política no debe
acumularlas.

## Parámetros

Los pesos V1 y los parámetros alimentarios V2B permanecieron sin cambios. V2C
fijó antes del piloto: 5 bebidas por planta, máximo 5 plantas por trabajo,
máximo 1 `BREW` pendiente, reserva alimentaria de seguridad de 14 días, espera
máxima de preencolado de 4 días y mezcla de urgencia 0.55/0.45. No hubo búsqueda
de parámetros. El registro completo está en `v2c_pilot_parameters.json`.

V2C requiere la observación completa del simulador y **no tiene compatibilidad
confirmada con DFHack**.

## Pruebas

Se ejecutaron las 32 pruebas anteriores y 18 pruebas V2C nuevas:

```powershell
py -3.12 -B -m unittest `
  estudiantes.dwarf_fortress.strategies.heuristic.test_policy `
  estudiantes.dwarf_fortress.strategies.heuristic.test_extended_policy `
  estudiantes.dwarf_fortress.strategies.heuristic.test_v2c_policy -v
```

Resultado: **50/50 correctas** en 0.199 s. Las nuevas pruebas cubren lotes de 1
y 4 plantas, rendimiento y semillas, preencolado, bloqueo por barril/Still,
fórmula ponderada, tiempo de elaboración, urgencia hídrica, riesgo alimentario,
límite pendiente, cosecha próxima, preservación de puntuaciones V2B,
determinismo y ausencia de duplicación inmediata.

## Resultados globales

| Política | Supervivencia media | Censura | Déficit comida | Déficit hidratación | Comida producida | Bebidas producidas | Inversiones/ep. | Pendientes finales | Rechazos | CPU total | Pared total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| V2B | 132.00 | 9/12 | 3.67 | 6.58 | 100.00 | 75.00 | 1.00 | 7 | 0 | 1.016 s | 1.005 s |
| V2C | **168.00** | **12/12** | 17.00 | **0.00** | 131.92 | 110.42 | 2.00 | **0** | 0 | 1.359 s | 1.429 s |

Los déficits son totales por episodio y no están ajustados por exposición. La
media alimentaria global de V2B parece menor en parte porque sus tres episodios
combinados terminaron alrededor del día 24, mientras V2C acumuló observaciones
durante 168 días. La corrida completa tomó 2.477 s de pared y 2.422 s de CPU.
V2C usó 33.8 % más CPU y 42.3 % más tiempo de pared que V2B, coherente con
simular más días y evaluar más componentes por decisión.

## Resultados por escenario

| Escenario | Política | Supervivencia | Censura | Déficit comida | Déficit hidratación | Comida producida | Bebidas producidas | Inversiones/ep. | Pendientes | Rechazos |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| combined_scarcity | V2B | 24.00 | 0/3 | 0.00 | 26.33 | 13.67 | 0.00 | 0 | 7 | 0 |
| combined_scarcity | V2C | **168.00** | **3/3** | 53.00 | **0.00** | 133.00 | 136.67 | 4 | 0 | 0 |
| scarce_food | V2B | 168.00 | 3/3 | 14.67 | 0.00 | 119.33 | 75.00 | 4 | 0 | 0 |
| scarce_food | V2C | 168.00 | 3/3 | 15.00 | 0.00 | 125.33 | 75.00 | 4 | 0 | 0 |
| scarce_drinks | V2B | 168.00 | 3/3 | 0.00 | 0.00 | 133.67 | 125.00 | 0 | 0 | 0 |
| scarce_drinks | V2C | 168.00 | 3/3 | 0.00 | 0.00 | 139.00 | 130.00 | 0 | 0 | 0 |
| container_shortage | V2B | 168.00 | 3/3 | 0.00 | 0.00 | 133.33 | 100.00 | 0 | 0 | 0 |
| container_shortage | V2C | 168.00 | 3/3 | 0.00 | 0.00 | 130.33 | 100.00 | 0 | 0 | 0 |

V2C conservó la supervivencia completa de V2B en los tres escenarios ya
resueltos. En `scarce_food`, el déficit medio cambió solo de 14.67 a 15.00 y la
comida producida aumentó. En `combined_scarcity`, los déficits alimentarios de
V2C fueron 102, 31 y 26 días-enano por semilla; pese a ello ningún enano murió
y la producción alimentaria media fue 133. Esto revela variabilidad importante
en la semilla 1009 y un intercambio real entre elaborar plantas y comerlas.

### Conducta en escasez combinada

Cada episodio V2C:

- completó 6 trabajos `BREW`;
- produjo 125, 145 y 140 bebidas;
- completó 4 expansiones agrícolas;
- fabricó 1 barril;
- recolectó 2–3 unidades de madera;
- terminó sin órdenes pendientes ni rechazos.

La primera elaboración parcial resolvió el horizonte corto de deshidratación.
La expansión, recolección y el barril adicional sostuvieron la producción hasta
el día 168. Se gastaron 25, 29 y 28 plantas en bebida, por lo que la penalización
alimentaria evitó una muerte pero no todo déficit de comida.

## Comparación pareada

V2C mejoró 3 pares, empató 9 y no empeoró ninguno. Las tres mejoras fueron
`combined_scarcity`: +145, +145 y +142 días. La diferencia media global fue
**+36.0 días** y la mediana 0 por los nueve empates censurados. La prueba de
signos bilateral descriptiva fue 0.25; con solo tres pares no empatados no
justifica una afirmación estadística general.

V2B y V2C comparten observación y tipos de acción. En este caso la diferencia
sí se concentra en factibilidad y puntuación de `BREW`, aunque sus trayectorias
posteriores divergen y por ello también cambian cosechas y sorteos aleatorios.

## Limitaciones y conclusión

- Solo se usaron tres semillas de desarrollo; no se abrió validación ni prueba
  final.
- Todos los episodios V2C quedaron censurados a 168 días; no se conoce su
  supervivencia posterior.
- El simulador es una aproximación no calibrada y los lotes parciales no están
  confirmados en DFHack real.
- V2C produjo más bebida y mostró déficit alimentario elevado en la semilla
  combinada 1009. El equilibrio bebida/comida aún requiere una ablación futura,
  no una optimización sobre estas mismas semillas.
- El costo alimentario acredita toda cosecha activa como producción futura sin
  descontarla por distancia temporal; puede subestimar el riesgo de hambre
  inmediata cuando una cosecha todavía está lejos.
- La comparación de déficit acumulado está confundida por la exposición muy
  distinta: V2B muere pronto y V2C alcanza el horizonte.
- Las corrientes aleatorias pueden divergir al cambiar las acciones.

**Conclusión provisional:** V2C resolvió el objetivo específico del piloto:
eliminó el déficit de hidratación, llevó los tres episodios combinados a 168
días y conservó las mejoras de supervivencia alimentaria de V2B en
`scarce_food`, sin rechazos ni trabajos pendientes. Debe mantenerse como
candidata provisional, con el costo alimentario de la semilla 1009 como asunto
principal antes de cualquier evaluación final.

## Archivos creados

- `v2c_policy.py`: política V2C y puntuación de elaboración parcial.
- `v2c_pilot_parameters.json`: parámetros y procedencia mecánica.
- `test_v2c_policy.py`: 18 pruebas específicas.
- `pilot_v2c.py`: piloto pareado fijo de 24 episodios.
- `V2C_PILOT_REPORT.md`: este reporte.

