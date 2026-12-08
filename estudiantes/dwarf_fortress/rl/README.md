# Estrategia (a): aprendizaje por refuerzo tabular

Esqueleto de entrenamiento para el agente que mantiene vivo el fuerte. Importa
`simulator/` en **solo lectura**: nada de este paquete escribe en el simulador,
que es la base de evaluacion compartida del equipo.

```
simlink.py    pone simulator/ en sys.path (solo lectura)
features.py   observacion -> indice tabular discreto
actions.py    10 macro-acciones (una decision por paso)
shaping.py    bonus anual + potencial, SOLO en el ciclo de entrenamiento
agents.py     Q-learning, SARSA, Monte Carlo
runner.py     un episodio, implementacion unica
stats.py      mediana/IQR, bootstrap, prueba de signos (sin scipy)
train.py      ciclo de entrenamiento + CLI
evaluate.py   agentes vs baselines en semillas de prueba
```

## Correr

```bash
cd estudiantes/dwarf_fortress/rl

python3 train.py --agent qlearning --episodes 20000 --year-bonus 200
python3 train.py --agent sarsa     --episodes 20000 --year-bonus 200
python3 train.py --agent montecarlo --episodes 20000 --year-bonus 200

python3 evaluate.py runs/qlearning_q.pkl runs/sarsa_q.pkl
```

Solo biblioteca estandar. Si quieres graficas o DQN, haz un venv aparte:
matplotlib del sistema esta roto (compilado contra numpy 1.x, hay numpy 2.0.2)
y no hay torch ni scipy. **No toques el Python del sistema.**

## Las cuatro decisiones de diseno, y por que

### 1. `gamma = 1`

La recompensa nativa es **+1 por dia en que todos los enanos originales viven**,
y el episodio termina en la primera muerte. Con `r=+1` por paso el retorno
descontado `(1-gamma^n)/(1-gamma)` se satura:

| gamma | n=200 | n=500 | n=1680 |
|---|---:|---:|---:|
| 0.99 | 86.6 | 99.3 | 100.0 |
| 0.999 | 181 | 394 | 813 |
| **1.0** | **200** | **500** | **1680** |

Con `gamma=0.99`, sobrevivir 500 dias y sobrevivir 1680 valen 99.3 contra 100:
indistinguibles. El agente no tendria ningun incentivo para pasar del primer
ano. Sin descuento, `Q(s,a)` es exactamente *dias esperados de vida restante*,
que ademas se puede imprimir y leer.

### 2. `terminated` no es `truncated`

- **muerte** (`terminated`) -> objetivo `= r`. El futuro vale 0.
- **tope del horizonte** (`truncated`) -> objetivo `= r + Q(s',·)`, **con bootstrap**.

Si tratas el tope como muerte, le ensenas que llegar al ano 5 es tan malo como
morir y aprende a no llegar. Es el error mas facil de cometer en supervivencia
con horizonte finito. `runner.py` calcula la accion siguiente siempre que *no*
haya muerte, para que SARSA tambien bootstrapee en truncacion.

### 3. Una macro-accion por paso, cada 7 dias

El espacio literal es inviable para tabular: hasta 6 ordenes simultaneas de 9
tipos con `quantity` 1..30. Pero `apply_action` **solo encola trabajos** con
prioridad fija por tipo, la cola persiste hasta 120, y el agente no controla
prioridades ni asignacion de trabajadores. Su unico poder real es *que ordenes
mete y cuando*, asi que una orden por paso basta.

`--decision-days 7` da tres cosas a la vez:

1. acorta la cadena de credito de 1680 pasos a **240**;
2. `step()` construye **dos observaciones completas por paso** incluso con los
   logs apagados, y ese diccionario anidado es el cuello de botella real del
   entrenamiento, no la simulacion: una septima parte de las llamadas;
3. si acabas queriendo descuento, `gamma=0.99` semanal equivale a 0.9986 diario.

`PLANT` y `HARVEST` no son accionables: `farm_auto_plant` los encola solo.

### 4. Estado en *dias de reserva*, no en unidades

La demanda del simulador es `7/84 * demand_dificultad` por enano-dia, o sea
**una unidad cada ~12 dias** en `normal` (8.9 en `brutal`). Normalizar por
poblacion y por demanda hace que los estados generalicen cuando cambia la
dificultad o mueren enanos.

`5 x 5 x 4 x 4 x 4 = 1600 estados x 10 acciones = 16.000 entradas Q.`

Con 240 pasos por episodio, 20.000 episodios dan 4,8M de transiciones. Los
cortes bajos tienen resolucion fina porque la sed mata en 8 dias
(`thirst_death_days`) y ahi esta el acantilado. `features.py` trae candidatos
para ampliar (`plant_days`, `stills`, `wood`, `stone`) sin rehacer nada.

## El bonus anual

`--year-bonus 200 --year-mode additive` (por defecto) suma 200 puntos por cada
ano de juego (336 dias) completado. **Vive en el ciclo de entrenamiento, no en
el entorno**: `POLICY_CONTRACT.md` dice explicitamente *"An agent must not
modify the primary reward to suit its algorithm"*, asi que transformamos la
recompensa despues de recibirla y evaluamos siempre con dias crudos.

Hay dos modos y la diferencia importa:

- **`additive`** — el bonus se queda. Cambia el objetivo a `dias + 200*anos`.
  Es lo intuitivo, pero **no es invariante**: reordena preferencias entre
  distribuciones estocasticas, favoreciendo cruzar la frontera de ano sobre
  apostar a una cola larga. Eso es justo lo que quieres para asignar credito,
  pero significa que la politica optima del problema moldeado puede no ser la
  del original.
- **`potential`** — el bonus es `Phi(s) = 200 * anos(s)` con `Phi(terminal)=0`,
  o sea *potential-based shaping* puro (Ng, Harada & Russell 1999). **Preserva
  demostrablemente la politica optima**; el moldeado neto por episodio
  telescopa a 0 y solo reubica el credito hacia dentro del episodio. Al morir
  pierdes el potencial acumulado, lo que castiga morir justo despues de cruzar
  un ano.

Corre los dos y reportalo: es la forma barata de mostrar que entiendes la
diferencia entre moldear el credito y cambiar el objetivo.

`--potential-k` anade un potencial sobre dias de reserva, tambien
potential-based y por tanto invariante, con rendimientos decrecientes
(`cap_days`) para que acumular 300 dias de cerveza no valga mas que 60.

## Protocolo experimental

Esto decide si el proyecto vale algo:

- **Tres conjuntos de semillas, disjuntos.** `TRAIN = range(0,900)` genera los
  episodios de entrenamiento; `VAL = range(2000,2032)` se usa en las
  evaluaciones periodicas y **con el se elige el record**; `TEST =
  range(1000,1032)` se toca **una sola vez**, al final. Elegir el checkpoint con
  las semillas de prueba sesga hacia arriba el numero reportado: es el maximo de
  muchas evaluaciones sobre las mismas 32 semillas. Siempre greedy
  (`epsilon=0`).
- **Las mismas semillas de prueba para el genetico** (estrategia b), o la
  comparacion a-vs-b no significa nada.
- **`enemies=off`.** Con enemigos encendidos la politica es irrelevante: en
  `hostile_site` 59 de 60 corridas mueren por `enemy_attack`, la politica que
  no hace nada le gana a la sensata, y la prueba de signos da p=0.34. Los raids
  son exogenos (`ENEMIES[e] * hazard_embark * hazard_dificultad / 336`, sin
  leer poblacion, produccion ni riqueza) y **no existe ninguna accion
  defensiva** en el contrato. Encendidos tambien rompen el pareo por semilla,
  porque cada politica consume el RNG en otro orden y el calendario de eventos
  se desplaza.
- **Mediana, IQR y fraccion en el tope. Nunca solo la media.** Las
  distribuciones son bimodales y censuradas por la derecha: con `[50, 50, 55,
  1680, 1680]` la media (703) no describe nada.
- **Baselines obligatorios**, incluido `investor_nocap`. `InvestorPolicy` trae
  `FARM_TILES < 8` escrito a mano en `policies.py:49` y ese tope es justo lo
  que lo limita; comparar contra el `investor` con tope es ganarle a un
  baseline mutilado.

### Escenario y dificultad

**Resumen: entrena en `combined_scarcity/hard` a 10 anos.** Es la configuracion
mas dificil que todavia tiene margen. Todo lo que esta por encima esta resuelto
por un heuristico sin aprendizaje, y todo lo que esta por debajo es un piso
donde ninguna politica importa.

Como llegamos ahi, todo con `enemies=off`:

1. **`convenient` (el default) da senal cero**: `wait`, que literalmente no hace
   nada, sobrevive los 5 anos completos incluso en `brutal`, 12/12 semillas.
2. **Los baselines del simulador enganan.** `InvestorPolicy` trae `FARM_TILES < 8`
   escrito a mano. Sin ese tope (`investor_nocap`), un heuristico de 15 lineas
   llega al **tope duro del simulador, 10 anos**, en `dry_site` normal, hard y
   brutal (10/10 y 12/12 semillas). La dificultad aparente de `dry_site` era el
   tope de 8 parcelas, no el escenario.
3. **El entorno es un acantilado, no una rampa** (10 anos, 16 semillas):

   | config | `threshold` | `nocap(1,1)` | `nocap(1,3)` |
   |---|---|---|---|
   | combined_scarcity / normal | 70 | 3360, 9/10 escapan | |
   | **combined_scarcity / hard** | 48, 0 escapan | 52, 6/16 | **65, 7/16** |
   | combined_scarcity / brutal | 25, 0 | 24, 1/16 | 25, 1/16 |
   | combined_scarcity/brutal + dry | 22 | 23 | 23 |
   | combined_scarcity/brutal + mountain + scarce | 22 | 22 | 23 |
   | dry_site/brutal + economy scarce | 35 | 35 | 35 |

   De `brutal` hacia abajo todas las politicas mueren entre 22 y 25 dias: es
   piso. Entrenar en la configuracion *literalmente* mas dificil da un agente
   indistinguible de `wait`.

4. **En `combined_scarcity/hard` la fuga es decisional, no loteria.** Con 7
   variantes de heuristico sobre 24 semillas, la union de semillas que escapan a
   10 anos es **18/24** y la interseccion es **vacia**: ninguna semilla es
   "ganable por naturaleza". El mejor heuristico fijo saca 11/24. Ese hueco
   entre 46% y >=75% es justo lo que una politica dependiente del estado puede
   capturar y un umbral fijo no.

5. **En escasez extrema invertir menos gana.** Lote de 1 parcela escapa en
   11/24; lote de 8 con 6 alambiques en 2/24. Expandir agresivamente desperdicia
   trabajo escasisimo. Por eso `actions.py` tiene `EXPAND_FARM` x1 y x4.

**El puzzle real de `combined_scarcity` son las semillas.** Se arranca con 4,
plantar gasta 1 por parcela, y *solo* el fermentado las devuelve (5 PLANT -> 25
bebidas + 5 SEEDS). Pero fermentar exige un barril vacio, los barriles exigen
madera, y la madera regenera a 2 por estacion. Por eso `seeds` es un feature.

### Configuracion para escasez extrema

```bash
python3 train.py --agent qlearning --episodes 15000 \
  --scenario combined_scarcity --difficulty hard --years 10 \
  --decision-days 2 --buckets tight --feature-set scarce
```

- **`--buckets tight`**: se arranca con 13.1 dias de bebida y de comida. Los
  cortes `wide` empiezan en 15, asi que todo el episodio cabria en un bucket.
- **`--feature-set scarce`**: cambia `season` por `seeds`. Casi ningun episodio
  dura lo bastante para cambiar de estacion, y las semillas atan.
- **`--decision-days 2`** y no 7: la mayoria de los episodios se deciden en los
  primeros ~50 dias. Con 7 el agente tendria ~7 decisiones antes de morir.

### Exploracion guiada (solo Q-learning)

```bash
python3 train.py ... --guide nocap_1_3 --guide-prob 0.5
```

Q-learning es **off-policy**: aprende el valor de la politica greedy sin importar
que politica genero los datos. Asi que al explorar puede tomar la propuesta de
un heuristico en vez de una accion uniforme, y lo aprendido sigue siendo
valido. En un problema donde la fuga es un camino estrecho, explorar al azar
casi nunca lo encuentra. La evaluacion nunca usa la guia (`selftest.py` lo
verifica).

Esto **no** vale igual para SARSA: SARSA aprende el valor de la politica de
comportamiento, guia incluido. Es otra diferencia concreta entre ambos que se
puede reportar.

### Guardado incremental y records

Cortar `train.py` en cualquier momento no pierde nada:

| archivo | se reescribe | contiene |
|---|---|---|
| `<agente>_q.pkl` | en cada evaluacion | la tabla viva |
| `<agente>_progress.json` | en cada evaluacion | curva, historial, record actual |
| `<agente>_best_q.pkl` | en cada **nuevo record** | la tabla del record |
| `<agente>_best.json` | en cada **nuevo record** | el record y el anterior |
| `<agente>_result.json` | al terminar | prueba final en TEST |
| `train.log` | continuo | la salida completa |

Record = mas escapes en VAL, desempatando por mediana; en un problema bimodal
la fraccion que llega al horizonte es la metrica que importa. Cada record se
marca en el log con el anterior:

```
*** NUEVO RECORD en ep 4000: esc 9/32, mediana 61d  (antes: esc 6/32, mediana 52d en ep 2000)
```

Las escrituras son atomicas (archivo temporal + `rename`), asi que un corte a
media escritura no deja un JSON roto.

## Prediccion honesta

Como el retorno es exactamente la longitud del episodio y no hay senal por
paso, el genetico optimiza directamente la cantidad correcta y es probable que
iguale o supere a Q-learning tabular con el mismo computo. La ventaja
estructural del TD -- asignar credito paso a paso -- esta casi anulada por el
diseno de la recompensa.

Eso no es un problema, es el resultado: *cuando ayuda la asignacion de credito
por paso y cuando no* es un hallazgo defendible y mas interesante que "el RL
gano". Por eso `agents.py` incluye Monte Carlo: sin bootstrapping, es el
control que mide si el TD aporta algo.

## SARSA no es relleno

Este entorno es un **cliff-walking**: hay estados donde la politica greedy esta
bien pero un solo paso exploratorio es fatal ~8 dias despues. Q-learning valora
la continuacion greedy que no va a seguir y se acerca tranquilo al borde; SARSA
valora la politica epsilon-greedy real y se mantiene lejos.

Hipotesis concreta y falsable: **SARSA mantendra colchones de bebida y comida
sistematicamente mayores que Q-learning, y sobrevivira mas con `epsilon>0`.**
`train.py` ya imprime `colchon medio (dias de reserva)` para medirlo. Cuesta el
cambio de `max_a' Q(s',a')` por `Q(s',a'_elegida)`.
