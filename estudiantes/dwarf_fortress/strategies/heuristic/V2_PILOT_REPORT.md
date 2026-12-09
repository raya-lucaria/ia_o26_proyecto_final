# Reporte del piloto de heurística extendida V2

**Estado:** piloto de desarrollo terminado. No se seleccionó una versión
definitiva ni se ejecutó una evaluación final.

## Integridad y condiciones

- Rama: `ariadna/heuristica-v2`, con base `6c00c85`.
- Intérprete: Python 3.12.4 mediante `py -3.12`.
- Diseño: 5 políticas × 4 escenarios × 3 semillas = **60 episodios**.
- Escenarios: `scarce_food`, `scarce_drinks`, `container_shortage` y
  `combined_scarcity`.
- Semillas: `1009, 1013, 1019`, tomadas de
  `DEVELOPMENT_SEEDS[:3]`. Son disjuntas de las semillas declaradas de
  validación (`2003, 2011, 2017, 2027`) y prueba final
  (`3001, 3011, 3019, 3023`).
- Horizonte: 168 días; decisión diaria; dificultad normal; enemigos
  desactivados; `randomized_start=False`.
- Los resultados originales están en el directorio ignorado
  `results/v2_initial_pilot/` (`results.json`, 109824 bytes; `episodes.csv`,
  16996 bytes), fuera de los archivos versionados.

La configuración de V1 se cargó directamente desde
`selected_parameters_v1.json`; la serialización de `HeuristicParameters`
coincidió exactamente con el JSON. V1 se ejecutó mediante
`PortableSimulator`, con la clase original `AdaptiveScorePolicy` y únicamente
`WAIT`, `BREW` y `MAKE_BARREL`. El SHA-256 del archivo de parámetros fue
`b28b458b41a117e2f34d9701234dde...` (completo en `results.json`). Los hashes
Git de `policy.py`, `test_policy.py`, `selected_parameters_v1.json` y
`V1_HANDOFF.md` fueron iguales antes y después del trabajo.

## Diagnóstico de V1

V1 resuelve la hidratación cuando observa suficientes plantas y contenedores,
pero su contrato portable no expone existencias de comida, granjas, semillas,
reservas naturales, trabajadores ni colas reales. Tampoco permite producir
comida o ampliar capacidad agrícola. Por eso, en este piloto V1 sobrevivió 168
días en `scarce_drinks` y `container_shortage`, pero solo 29 días en
`scarce_food` y 24 en `combined_scarcity`.

En escasez combinada aparece además una frontera de factibilidad específica de
V1: comienza con cuatro plantas y V1 exige conservar una planta y disponer de
cinco por orden antes de considerar `BREW`. El simulador real auditado puede
iniciar una elaboración con entre una y cinco plantas disponibles. Conservar
intacta la decisión V1 impidió a V2A/V2B elaborar a tiempo en dos semillas; en
la tercera se encoló una orden demasiado tarde y quedó pendiente al morir. La
recolección eliminó el déficit alimentario, pero no la deshidratación.

## Diseño matemático

Las candidatas originales de bebidas y barriles se obtienen proyectando la
observación completa al esquema portable y llamando al código V1 sin
modificarlo. Las candidatas nuevas conservan la misma forma:

```text
score(a) = 4.0 urgencia(a) + 2.0 beneficio_futuro(a)
           - 0.75 costo_recursos(a) - 3.0 sobreproducción(a)
```

Para alimentos:

```text
demanda_diaria = población × 7/84
objetivo = demanda_diaria × 42 días
efectivo = FOOD + PLANT + cosecha_futura + recolección_pendiente
déficit = max(0, objetivo - efectivo)
```

La urgencia combina 65 % del déficit normalizado y 35 % de criticidad bajo 14
días de reserva, modulada por la fracción del déficit que cubre la acción. El
beneficio futuro es la producción esperada útil dividida por el objetivo. La
producción esperada de recolección usa el punto medio real del intervalo
uniforme `[1, 3]` del simulador multiplicado por `soil_factor` y respeta
`natural_reserves.wild_food`.

El costo laboral combina trabajo requerido por trabajador disponible (50 %),
fracción ocupada (30 %) y presión de cola (20 %). Los tiempos usados son los
del simulador auditado: 1.5 días para `GATHER_FOOD`, 2 para `GATHER_WOOD` y
`build_days=4` para expansión. La penalización de sobreproducción incluye
exceso sobre 1.3 veces el objetivo y órdenes observadas pendientes.

V2B estima la producción de una loseta con el punto medio configurado de
`harvest_yield_min/max`, `soil_factor` y el factor de economía del simulador.
El número deseado de losetas cubre un ciclo de `crop_growth_days` con margen
1.15, limitado por semillas más cultivos activos y `max_farm_tiles`:

```text
tiles_objetivo = ceil(demanda_diaria × días_crecimiento
                      / rendimiento_esperado × 1.15)
```

Las colas se limitan a 2 órdenes de comida, 2 de expansión y 1 de madera.
V2A/V2B envían una sola acción por decisión; una acción puede contener cantidad
2. Los empates se rompen con un orden estable, por lo que el comportamiento es
determinista.

## Acciones y observaciones

| Política | Observación | Acciones |
|---|---|---|
| WAIT | portable v1 | `WAIT` |
| portable_threshold | portable v1 | `WAIT`, `BREW`, `MAKE_BARREL` |
| V1 | portable v1 original | `WAIT`, `BREW`, `MAKE_BARREL` |
| V2A | completa del simulador v0.2 | anteriores + `GATHER_FOOD` |
| V2B | completa del simulador v0.2 | V2A + `EXPAND_FARM`, `GATHER_WOOD` |

V2 usa población viva, inventario disponible, bebidas y contenedores,
semillas/losetas/etapas agrícolas, producción acumulada y futura, colas y
trabajos en curso, trabajadores disponibles/ocupados, suelo, economía y
reservas naturales. La configuración de episodio aporta tiempos, rendimientos
y límites de capacidad.

No se incluyeron `MINE_STONE`, `BUILD_STILL`, `BUILD_CARPENTER` ni
`BUILD_STORAGE`: los escenarios ya tienen Still y Carpenter, la expansión
cuesta cero piedra y el almacenamiento inicial de 200 unidades no limita este
piloto. Añadir esas órdenes habría competido por trabajadores sin un beneficio
identificado. `GATHER_WOOD` estuvo disponible solo ante una carencia proyectada
de insumo para barriles, pero no fue necesario en los 60 episodios.

Estas variantes **no tienen compatibilidad confirmada con DFHack**. Dependen de
observaciones y acciones extendidas que el adaptador de solo lectura no ofrece.

## Parámetros fijados

Los pesos y parámetros de bebidas/barriles son exactamente los de V1. Los
parámetros nuevos, fijados antes del piloto y sin búsqueda masiva, son: reserva
alimentaria objetivo 42 días; reserva crítica 14; factor de sobreproducción
1.3; margen agrícola 1.15; máximo pendiente 2/2/1 para comida/granja/madera;
reserva de madera 1; escala de presión de cola 2.0. El registro completo está
en `v2_pilot_parameters.json`.

## Pruebas

Comando:

```powershell
py -3.12 -B -m unittest `
  estudiantes.dwarf_fortress.strategies.heuristic.test_policy `
  estudiantes.dwarf_fortress.strategies.heuristic.test_extended_policy -v
```

Resultado: **32/32 pruebas correctas** en 0.175 s: las 15 pruebas originales de
V1 y 17 nuevas. La cobertura nueva comprueba proyección, igualdad exacta de las
puntuaciones V1, fórmula ponderada, selección y límites de recolección,
agotamiento de reservas, exceso de comida, semillas, expansión, colas,
justificación de madera, competencia laboral, determinismo, integración y
métricas del evaluador.

## Resultados globales

| Política | Supervivencia media | Mediana | Censura | Déficit comida | Déficit hidratación | Comida producida | Bebidas producidas | Inversiones/ep. | Pendientes finales (total) | Rechazos | CPU total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| WAIT | 34.67 | 27.5 | 0/12 | 26.33 | 19.08 | 11.58 | 0.00 | 0.00 | 0 | 0 | 0.328 s |
| portable_threshold | 98.67 | 105.5 | 6/12 | 44.67 | 0.00 | 66.92 | 80.00 | 0.00 | 3 | 0 | 0.938 s |
| V1 | 97.25 | 98.5 | 6/12 | 26.33 | 6.58 | 67.33 | 56.25 | 0.00 | 0 | 0 | 0.891 s |
| V2A | 114.67 | 143.0 | 6/12 | 25.08 | 6.58 | 82.75 | 62.50 | 0.00 | 7 | 0 | 0.625 s |
| V2B | **132.00** | **168.0** | **9/12** | **3.67** | 6.58 | **100.00** | 75.00 | 1.00 | 7 | 0 | 0.859 s |

La corrida completa consumió 3.70 s de pared y 3.70 s de CPU. Los siete
trabajos finales de V2A/V2B no representan acumulación de órdenes de
recolección: seis eran trabajos automáticos `PLANT` (dos por episodio combinado)
y uno era `BREW` en la semilla 1019.

## Supervivencia por escenario

| Política | scarce_food | scarce_drinks | container_shortage | combined_scarcity |
|---|---:|---:|---:|---:|
| WAIT | 29.00 (0/3) | 16.00 (0/3) | 69.67 (0/3) | 24.00 (0/3) |
| portable_threshold | 29.00 (0/3) | 168.00 (3/3) | 168.00 (3/3) | 29.67 (0/3) |
| V1 | 29.00 (0/3) | 168.00 (3/3) | 168.00 (3/3) | 24.00 (0/3) |
| V2A | 98.67 (0/3) | 168.00 (3/3) | 168.00 (3/3) | 24.00 (0/3) |
| V2B | **168.00 (3/3)** | 168.00 (3/3) | 168.00 (3/3) | 24.00 (0/3) |

Cada celda muestra media de días y episodios censurados. V2A produjo 50.33
unidades de comida en promedio en `scarce_food`, pero todavía murió de hambre
a los 91, 87 y 118 días. V2B completó cuatro expansiones por episodio en ese
escenario, produjo 119.33 unidades y llegó censurada al horizonte en los tres.
En `combined_scarcity`, V2A/V2B elevaron la comida producida de 2.33 (V1) a
13.67 y redujeron el déficit alimentario de 23 a 0, pero mantuvieron 26.33 días-
enano de déficit hídrico y la muerte por deshidratación alrededor del día 24.

## Comparaciones pareadas

| Comparación | Mejora/empate/empeora | Diferencia media | Mediana | Diferencia en scarce_food | Diferencia en combined_scarcity |
|---|---:|---:|---:|---:|---:|
| V2A − V1 | 3 / 9 / 0 | +17.42 d | 0 d | +69.67 d | 0 d |
| V2B − V1 | 3 / 9 / 0 | +34.75 d | 0 d | +139.00 d | 0 d |
| V2B − V2A | 3 / 9 / 0 | +17.33 d | 0 d | +69.33 d | 0 d |

El valor descriptivo bilateral de la prueba de signos fue 0.25 en las tres
comparaciones: solo existen tres pares no empatados. No es evidencia suficiente
para una afirmación general. Las nueve igualdades muestran conservación del
desempeño en bebidas, contenedores y escasez combinada, pero esta última es una
igualdad en fracaso, no un éxito.

No se atribuye automáticamente la mejora a la puntuación. V2A/V2B tienen
observaciones y acciones que V1 no posee. En particular, el salto de V2B en
`scarce_food` coincide con completar `EXPAND_FARM`; el piloto no separa el
efecto del vocabulario del efecto de priorización.

## Problemas y limitaciones

- Solo hay tres semillas de desarrollo por escenario; la censura a 168 días
  oculta diferencias posteriores.
- El simulador es una aproximación no calibrada del juego real.
- La preservación deliberada del filtro V1 de elaboración impide aprovechar
  los 1–4 insumos que el simulador sí admite al iniciar `BREW`.
- `GATHER_FOOD` produce `FOOD`, no plantas elaborables. Resuelve hambre pero no
  el cuello de botella hídrico combinado.
- La expansión y el crecimiento no producen antes del umbral de muerte por sed
  en el inicio combinado; no se observó inversión agrícola allí.
- Políticas distintas consumen sorteos aleatorios distintos, por lo que la
  misma semilla no garantiza una corriente exógena idéntica.
- Los costos temporales medidos son de este equipo y esta corrida corta.

## Recomendación

Continuar con **V2B como base de investigación**, sin declararla definitiva.
Es la única variante que resolvió los tres episodios de `scarce_food`, preservó
los dos escenarios ya resueltos y no produjo rechazos. Sin embargo, no cumple
todavía el objetivo combinado. El siguiente cambio acotado debería estudiar
una regla simulator-only para elaborar con una pila parcial o preencolar
`BREW` cuando la hidratación es crítica, manteniendo V1 intacta y realizando
una ablación que separe cambio de acción, observación y puntuación. Esa tarea
pertenece a una iteración posterior; no se ejecutó aquí.

## Archivos creados

- `extended_policy.py`: V2A/V2B y puntuaciones auditables.
- `extended_evaluation.py`: evaluación de contratos portable/completo y
  métricas ampliadas.
- `pilot_v2.py`: piloto fijo, auditoría de semillas e interfaces.
- `v2_pilot_parameters.json`: parámetros preregistrados del piloto.
- `test_extended_policy.py`: 17 pruebas nuevas.
- `V2_PILOT_REPORT.md`: este reporte.

