# Estrategia (b): algoritmo genético

Evoluciona los **números** de una política de reglas para mantener viva a la colonia en `combined_scarcity/hard` durante 10 años: la misma configuración, las mismas semillas y el mismo código de episodio que la estrategia (a) en [`../rl/`](../rl/), para que las dos queden en la misma tabla.

Hay dos agentes. [`agente_ga.py`](agente_ga.py) se evolucionó solo para `combined_scarcity/hard`, y de él trata casi todo este documento. [`agente_ga_multi.py`](agente_ga_multi.py) es la segunda versión, evolucionada para los 8 escenarios: sobrevive 10 años en **732 de 768** partidas de prueba, contra **615** del primero ([ver abajo](#la-segunda-versión-agente_ga_multipy)).

## Qué evoluciona y qué diseñamos nosotros

La política decide **según lo necesario en el momento**. Para cada tipo de orden hay un nivel que la dispara y un nivel objetivo, y la cantidad que pide es lo que falta para llegar al objetivo, descontando lo que ya está pendiente. En cada paso emite **todas** las órdenes que hagan falta, de modo que la ráfaga puede ser de 0 a 6 órdenes, o WAIT si no falta nada. El **ritmo de decisión también es un gen**: cada individuo se evalúa con su propio `decision_days`.

| Lo diseñamos nosotros | Lo encuentra la evolución |
|---|---|
| Qué órdenes existen y qué mide cada una (días de bebida, días de comida, barriles vacíos, parcelas, semillas…) | Los 19 números: umbrales, metas, topes y días de inicio |
| Descontar lo pendiente y no pedir lo físicamente imposible ahora (fermentar sin barril vacío, barriles sin madera, construir sin piedra) | El ritmo de decisión (1–14 días) |
| El recorte a 6 órdenes por paso (con 7 el simulador rechaza el paso entero) | |

La población inicial es **aleatoria** (uniforme en los rangos). Que una política aleatoria de esta familia ya sea más competente que acciones al azar es mérito de la estructura, no de la evolución, y así hay que reportarlo.

### Genes

| Gen | Tipo | Rango | Qué controla |
|---|---|---|---|
| `ritmo` | entero | 1–14 | cada cuántos días decide (`decision_days`) |
| `brew_disparo` | real | 0–90 | fermenta si quedan menos de X días de bebida |
| `brew_extra` | real | 0–90 | …y pide lo que falta para llegar a disparo + X días |
| `brew_max` | entero | 1–6 | tandas máximas por paso |
| `brew_min_plantas` | entero | 1–10 | solo fermenta si hay al menos X plantas |
| `barriles_meta` | entero | 0–8 | barriles vacíos (contando pendientes) que mantiene |
| `madera_meta` | entero | 0–12 | madera (contando pendientes) que mantiene |
| `piedra_meta` | entero | 0–10 | piedra (contando pendientes) que mantiene |
| `comida_disparo` | real | 0–60 | recolecta si quedan menos de X días de comida |
| `comida_extra` | real | 0–60 | …y pide lo que falta para llegar a disparo + X días |
| `comida_pend_max` | entero | 1–8 | …pero con a lo más X órdenes de recolección pendientes |
| `granja_inicio` | entero | 0–120 | día desde el que amplía la granja |
| `granja_lote` | entero | 1–8 | parcelas por ampliación (una ampliación a la vez) |
| `granja_max` | entero | 6–120 | parcelas totales máximas (se empieza con 6) |
| `granja_semillas` | entero | 0–10 | amplía solo si hay al menos X semillas |
| `alambiques_meta` | entero | 1–4 | alambiques totales (se empieza con 1) |
| `alambiques_inicio` | entero | 0–200 | día desde el que construye alambiques |
| `carpinterias_meta` | entero | 1–3 | carpinterías totales (se empieza con 1) |
| `almacen_disparo` | real | 0.5–1.1 | amplía el almacén de comida si está lleno en esta fracción (>1: nunca) |

## Un hallazgo del simulador: comer plantas devuelve semillas

En el motor, los enanos comen comida silvestre (FOOD) antes que plantas (PLANT), y **cada planta comida devuelve 1 semilla** (`simulator/dwarf_sim/engine.py`, `_take_food`). En `combined_scarcity` las semillas son el cuello de botella: se empieza con 4, y fuera de eso solo vuelven al fermentar o al comer plantas. Recolectar mucha comida silvestre corta esa fuente y la granja no arranca.

Lo encontramos al comprobar si la familia podía expresar al mejor heurístico. Escrito como genoma, `nocap_1_3` escapa 10 de 16 con `comida_pend_max = 1`, pero **0 de 16 con 2 o 3**. Por eso ese tope es un gen y no una constante.

## Aptitud y protocolo

- **Aptitud:** promedio de (días sobrevividos + 200 por cada año completo), con los días topados en 3360. Es la misma meta de la estrategia (a).
- **Entrenamiento (semillas 0–899):** en cada generación se sortean K semillas (16 por defecto), las mismas para todos los individuos, para compararlos con justicia, y distintas en cada generación, para no sobreajustar. La élite también se reevalúa, así que un individuo con suerte no se perpetúa.
- **Validación (2000–2031):** cada generación se evalúa al mejor; si supera el récord (más escapes y, a igualdad, mayor mediana), se guarda en ese momento.
- **Prueba (1000–1031), una sola vez al final:** el récord y el mejor de la última generación contra `nocap_1_3` y `nocap_1_1` decidiendo cada 7 días (los mejores heurísticos) y el agente C (el mejor de RL). Se reportan dos pruebas pareadas por semilla: de signos sobre los días y de McNemar exacta sobre los escapes. La segunda importa porque la de signos cuenta cualquier ventaja de días aunque ninguno escape.
- **Validación ampliada (2032–2095), solo en la maratón:** las corridas eligen su récord mirando muchas veces las mismas 32 semillas de validación, y eso premia la suerte (en RL, la tabla "récord" de A bajó de 13/32 en validación a 5/32 en prueba). Por eso el ganador final se elige entre los candidatos de todas las corridas en 64 semillas que nadie ha visto, y solo entonces se evalúa en prueba.
- **Operadores:** élite de 2, torneo de 3, cruce uniforme (prob. 0.9) y mutación gaussiana por gen (prob. 0.15, desviación del 15 % del rango; en los enteros el salto mínimo es 1).

"Escapar" significa llegar al tope de 10 años con los 7 enanos originales vivos; es un dato censurado por la derecha.

## El primer agente ganador: `agente_ga.py`

[`agente_ga.py`](agente_ga.py) es el ganador de la maratón en un solo archivo autocontenido: solo biblioteca estándar, el genoma incrustado y la política de reglas. No necesita `ga/runs/` (que está en `.gitignore`) ni el resto de `ga/`. Decide **cada día** (`decision_days=1`).

En las semillas de prueba 1000–1031 escapa **28/32** (mediana 3360 días, media 2946), contra 20/32 del mejor heurístico (`nocap_1_3`, cada 7 días) y 16/32 del agente C de RL. El docstring del archivo trae cómo se evolucionó, las pruebas pareadas y las limitaciones.

```bash
# Desde estudiantes/dwarf_fortress/: reproducir el resultado en prueba (~3 min)
python3 ga/agente_ga.py
python3 ga/agente_ga.py --semillas 2032 2033 2034      # otras semillas

# Con el CLI del simulador (ojo: --decision-days 1)
PYTHONPATH=simulator:ga python3 -m dwarf_sim run --policy agente_ga:AgenteGA \
    --scenario combined_scarcity --difficulty hard --years 10 \
    --decision-days 1 --seed 1000 --out <carpeta>
```

## La segunda versión: `agente_ga_multi.py`

```bash
# Desde estudiantes/dwarf_fortress/, sin opciones: reproduce la prueba completa
# (24 entornos x 32 semillas; ~2 min con 8 núcleos)
python3 ga/agente_ga_multi.py
```

También es un solo archivo, solo con biblioteca estándar. Decide **cada 2 días** (`decision_days=2`).

### Por qué la hicimos

Al medir `agente_ga.py` fuera de `combined_scarcity/hard` aparecieron tres debilidades:

- **`labor_shortage`:** nunca llega a 10 años; casi siempre muere de sed. Solo trabajan 3 enanos y la granja crece sin considerarlo. En el simulador, sembrar y cosechar tienen prioridad sobre fermentar, así que una granja grande acapara la mano de obra. Con solo limitarlo a 4 parcelas por trabajador, sobrevivió 42 de 42 partidas de entrenamiento.
- **`scarce_food`:** muere de hambre alrededor de los días 60–85 en parte de las semillas.
- **`combined_scarcity/brutal`:** muere siempre, cerca del día 50.

### Qué cambió

| | `agente_ga.py` | `agente_ga_multi.py` |
|---|---|---|
| Se evolucionó en | `combined_scarcity/hard` | 8 escenarios × {normal, hard, brutal}, con el mismo peso |
| Genes | 19 | 44 |
| Fases | los mismos números siempre | números propios para el arranque (hasta el día 29 en el ganador) |
| Granja | tope fijo de parcelas | además, tope por trabajador y ampliación según las semillas |
| Fermentado | según la bebida | además, respeta una reserva de comida, salvo urgencia |
| Episodios de evolución | 10 años | 1 año (3 en `labor_shortage`), con más semillas; se valida a 10 años |

La corrida duró una noche: 282 generaciones de 64 individuos en 10 rondas. La primera ronda empezó con mitad descendientes del campeón anterior y mitad aleatorios, la segunda fue toda aleatoria y las demás mezclaron a los mejores.

### Cuánto mejoró

Partidas que llegan a 10 años con los 7 enanos originales, sin enemigos, en semillas de prueba nuevas (3000–3031) y con el simulador oficial:

| Entorno | `agente_ga.py` | `agente_ga_multi.py` |
|---|---|---|
| `labor_shortage` (3 dificultades) | 0/96 | **96/96** |
| `scarce_food` (3 dificultades) | 75/96 | **96/96** |
| `combined_scarcity/normal` | 32/32 | 32/32 |
| `combined_scarcity/hard` | **28/32** | 26/32 |
| `combined_scarcity/brutal` | 0/32 | **4/32** |
| `dry_site/brutal` | **32/32** | 30/32 |
| Los otros 14 entornos | 448/448 | 448/448 |
| **Total** | **615/768 (80 %)** | **732/768 (95 %)** |

Las partidas perdidas bajan de 153 a 36, y la media pasa de 2782 a 3210 días. Pareando por entorno y semilla, el nuevo escapa donde el anterior no en 123 partidas, y al revés en 6 (McNemar exacta, p ≈ 2·10⁻²⁹).

### Limitaciones

- La mejora viene casi toda de `labor_shortage` y `scarce_food`. En `combined_scarcity/hard` no mejora al agente anterior: gana 2 semillas y pierde 4 (p = 0.69, no se distingue del azar).
- `combined_scarcity/brutal` sigue casi sin resolverse, y en `dry_site/brutal` aparecen 2 muertes por hambre (días 788 y 3164) que el anterior no tenía.
- Se entrenó y se midió sin enemigos: los ataques matan al azar y no hay órdenes de defensa. La dificultad `easy` no entró en la prueba.
- Fue una sola corrida, sin réplicas. La validación llegó a 96 % en los primeros 10 minutos y osciló entre 94 % y 98 % el resto de la noche, así que más horas con estos mismos genes probablemente ayuden poco.

### Protocolo y código

- **Semillas:** entrenamiento 0–899, validación 2100–2107, selección final 2300–2399 y 2200–2231, y prueba 3000–3031, que no intervino en la evolución ni en la selección.
- **Aptitud:** premia sobre todo llegar al horizonte, y además los días sobrevividos y pasar poca hambre y sed. La fórmula está en el docstring de [`multi/evolucion_multi.py`](multi/evolucion_multi.py).

```bash
python3 ga/multi/prueba_multi.py                        # invariantes (~1 min)
python3 ga/multi/evolucion_multi.py --cierre 09:05      # evolucionar hasta esa hora (+ ~20 min de selección y prueba)
python3 ga/multi/evolucion_multi.py --cierre 09:05 --reanudar   # tras un corte
```

## Uso

Desde `estudiantes/dwarf_fortress/`:

```bash
python3 ga/prueba.py                                   # invariantes (~1 min)
python3 ga/evolucion.py --out ga/runs/principal        # corrida completa
python3 ga/evolucion.py --out ga/runs/principal --reanudar   # tras un corte
python3 ga/evaluar_ga.py ga/runs/principal             # prueba sin terminar la corrida
python3 ga/maraton.py --base ga/runs/maraton           # maratón nocturna (ver abajo)
```

### Maratón

`maraton.py` encadena:

1. La corrida principal desde población aleatoria.
2. Si la principal termina antes de `--continuar-antes` (07:00 por defecto), se encadenan rondas que siguen mejorando hasta el cierre. La decisión se toma una sola vez, con la hora en que terminó la principal. La población inicial de cada ronda mezcla a los mejores de todas las corridas anteriores (récords y mejores de su última generación) con cruces mutados de ellos y unos cuantos aleatorios. En las rondas se usan 24 semillas por generación en vez de 16, para distinguir mejor entre individuos buenos.
3. Ninguna generación termina después de `--cierre` (09:35).
4. La fase final: validación ampliada y una sola evaluación en prueba (`final/seleccion.json` y `final/resultado.json`).

Tras un corte, `python3 ga/maraton.py --base ga/runs/maraton --reanudar` reanuda la principal y las rondas que ya existan, sin repetirlas. `--sin-prueba` omite la evaluación en prueba (para probar la maratón).

La evaluación usa por defecto `cpu_count - 2` procesos (`--procesos`). Cada generación se guarda de forma atómica en `ga/runs/<corrida>/`: `progreso.json` (población, aptitudes, historia y estado del generador aleatorio, lo que permite reanudar exactamente) y `mejor.json` (el récord en validación). Al final, `resultado.json` guarda la evaluación en prueba. `ga/runs/` está en `.gitignore`.

## Archivos

| Archivo | Qué hace |
|---|---|
| `agente_ga.py` | el agente ganador en `combined_scarcity/hard`, autocontenido |
| `agente_ga_multi.py` | la segunda versión, para todos los escenarios, autocontenida |
| [`real/`](real/README.md) | adaptador para usar la segunda versión con el Dwarf Fortress real (sin probar aún con el juego abierto) |
| `multi/politica_multi.py` | los 44 genes, operadores y política de la segunda versión |
| `multi/trabajo_multi.py` | episodios de la segunda versión: simulación rápida y oficial |
| `multi/evolucion_multi.py` | su evolución nocturna, selección y prueba final |
| `multi/prueba_multi.py` | comprueba que reproduce al agente anterior y que la simulación rápida coincide con la oficial |
| `politica.py` | genes, operadores genéticos y `PoliticaGenetica` (contrato de políticas del simulador) |
| `trabajo.py` | un episodio por tarea para el Pool; reusa `rl/runner.py` |
| `evolucion.py` | el bucle evolutivo |
| `evaluar_ga.py` | la evaluación en prueba contra las referencias |
| `maraton.py` | la corrida principal, las rondas de mejora, la validación ampliada y la prueba final |
| `prueba.py` | invariantes y la comprobación de expresividad |
