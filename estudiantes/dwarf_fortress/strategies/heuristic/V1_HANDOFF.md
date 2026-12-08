# Entrega propuesta: heurística portable v1

**Estado:** funcional en el simulador compartido y validada en el split
independiente existente. No se ejecutó la prueba final. No existe todavía un
adaptador capaz de ejecutar sus acciones en Dwarf Fortress real.

## Punto de entrada

El cargador compartido puede importar la política como:

```text
strategies.heuristic.policy:AdaptiveScorePolicy
```

La configuración recomendada está en `selected_parameters_v1.json`. El ejemplo
`examples/use_selected_v1.py` muestra cómo cargarla mediante `load_policy`,
reiniciarla, pedir una acción, aplicarla a `PortableSimulator` y notificar la
transición.

Desde `estudiantes/dwarf_fortress/`:

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = "$PWD;$PWD\simulator"
py -3.12 -B strategies/heuristic/examples/use_selected_v1.py
```

Para construirla directamente:

```python
import json
from pathlib import Path
from strategies.heuristic.policy import AdaptiveScorePolicy

parameters = json.loads(
    Path("strategies/heuristic/selected_parameters_v1.json")
    .read_text(encoding="utf-8")
)
policy = AdaptiveScorePolicy(parameters)
```

## Algoritmo

La política recibe sólo la observación portable. Estima demanda diaria a partir
de población y bebida, calcula una reserva objetivo y genera hasta cinco
alternativas deterministas: `WAIT`, `BREW(1)`, `BREW(2)`, `MAKE_BARREL(1)` y
`MAKE_BARREL(2)`. Sólo puntúa acciones soportadas cuyos campos e insumos
observables cumplen sus filtros de factibilidad.

Para cada acción elegible calcula:

```text
score = 4.0 * urgencia
      + 2.0 * beneficio_futuro
      - 0.75 * costo_recursos
      - 3.0 * sobreproduccion
```

`WAIT` tiene sesgo `0.05`. La urgencia combina déficit respecto a 56 días de
reserva y criticidad bajo 14 días. El costo penaliza consumir plantas o madera
escasas. La sobreproducción penaliza exceso sobre 1.3 veces el objetivo y
órdenes que la memoria cree pendientes.

Como el simulador portable no informa su cola de órdenes, la política recuerda
por cuatro decisiones las órdenes enviadas, limita a dos las pendientes por
tipo y reconcilia la creencia cuando observa más bebidas o barriles. Una
respuesta rechazada elimina la creencia correspondiente.

## Compatibilidad

- **Simulador:** verificada contra `origin/research/neural-guided-mcts` en
  `c8b8e70`; el directorio compartido `simulator/` no presenta diferencias.
- **Contrato portable:** coincide con `origin/feat/portable-policy-contract`.
  La política sólo devuelve acciones válidas y sus pruebas cubren campos
  desconocidos, acciones no soportadas y determinismo.
- **`origin/main`:** el head remoto `400a0a7` no contiene todavía
  `dwarf_sim.portable` ni `strategies/heuristic`; son cambios de ramas aún no
  integradas, no eliminaciones atribuibles a ese commit. `main` no puede cargar
  esta entrega ni las estrategias portables de Alondra hasta reconciliar las
  ramas correspondientes.
- **Dwarf Fortress real:** `ReadOnlyDFHack` sólo observa. `reset` y `step`
  lanzan `NotImplementedError`, y `BREW`/`MAKE_BARREL` se anuncian como no
  soportadas. `dfhack_run.py` opera sobre el simulador, no sobre el juego.

Para probarla en una fortaleza, Alondra necesita primero un adaptador de
acciones ordinarias autorizado que implemente reset controlado, avance temporal
y envío verificable de órdenes en un save desechable. La compatibilidad Python
no implica capacidad actual de mutar el juego.

## Experimento de desarrollo

Condiciones: tres escenarios, semillas `1009, 1013, 1019, 1021`, horizonte de
168 días, 12 episodios por política y observación portable idéntica.

| Variante | Supervivencia media | Censurados | Déficit hidratación | Bebidas | Órdenes pendientes | Tiempo total |
|---|---:|---:|---:|---:|---:|---:|
| WAIT | 36.333 | 0/12 | 25.583 | 0.000 | 0 | 0.543 s |
| PortableThresholdPolicy | 123.000 | 8/12 | 0.000 | 108.333 | 4 | 1.806 s |
| Completa, reserva 1 | 120.000 | 8/12 | 9.250 | 75.000 | 0 | 1.666 s |
| Reserva 0 | 120.000 | 8/12 | 9.250 | 75.000 | 0 | 1.550 s |
| Reserva 2 | 69.167 | 4/12 | 15.500 | 33.333 | 0 | 1.142 s |
| Reserva 3 | 69.167 | 4/12 | 15.500 | 33.333 | 0 | 1.098 s |
| Sin urgencia | 120.000 | 8/12 | 9.250 | 75.000 | 0 | 1.830 s |
| Sin beneficio futuro | 120.000 | 8/12 | 9.250 | 75.000 | 0 | 1.936 s |
| Sin costo de recursos | 120.000 | 8/12 | 9.250 | 75.000 | 0 | 1.917 s |
| Sin sobreproducción | 120.000 | 8/12 | 9.250 | 75.000 | 0 | 1.823 s |
| Sin memoria de órdenes | 120.000 | 8/12 | 9.250 | 83.333 | 0 | 2.025 s |

No hubo acciones rechazadas. Reserva 0 y cada ablación individual fueron
conductualmente idénticas a la versión completa en los 12 pares. Reserva 2 y 3
impidieron elaborar bebida en `scarce_drinks`. Sin memoria cambió las decisiones
en cuatro episodios y produjo más bebida, sin mejorar las métricas oficiales.

Que las ablaciones empaten no prueba que los términos carezcan de valor general:
los filtros de factibilidad y los amplios empates hacen que las acciones
evaluadas no crucen sus fronteras de decisión en este conjunto pequeño.

## Validación independiente

Las candidatas quedaron registradas en `validation_candidates.json` antes de
usar semillas `2003, 2011, 2017, 2027`. Se validaron completa, reserva 0, una
ablación representativa y sin memoria, además de las dos referencias.

| Política | Supervivencia media | Censurados | Déficit hidratación | Rechazos | Bebidas | Órdenes pendientes | Tiempo total |
|---|---:|---:|---:|---:|---:|---:|---:|
| WAIT | 37.167 | 0/12 | 24.917 | 0 | 0.000 | 0 | 0.546 s |
| PortableThresholdPolicy | 123.000 | 8/12 | 0.000 | 0 | 105.000 | 4 | 1.909 s |
| Completa, reserva 1 | 120.250 | 8/12 | 8.833 | 0 | 75.000 | 0 | 1.793 s |
| Reserva 0 | 120.250 | 8/12 | 8.833 | 0 | 75.000 | 0 | 2.055 s |
| Sin beneficio futuro | 120.250 | 8/12 | 8.833 | 0 | 75.000 | 0 | 1.950 s |
| Sin memoria | 120.250 | 8/12 | 8.833 | 0 | 81.250 | 0 | 1.717 s |

La completa venció a WAIT en 8 pares y empató 4; la diferencia media fue
83.083 días. Frente al umbral ganó 2, perdió 2 y empató 8, con diferencia media
de -2.75 días. No hay evidencia para declarar superioridad sobre el umbral.

Por escenario, completa y umbral censuraron los ocho episodios de
`scarce_drinks` y `container_shortage`. En `combined_scarcity`, la completa
promedió 24.75 días y el umbral 33. La completa nunca elaboró allí: con cuatro
plantas observables, su filtro exige cinco antes de puntuar `BREW`. El umbral
encola una orden aun sin cinco plantas y puede aprovechar insumos posteriores.

## Selección propuesta

Se recomienda entregar **la política completa actual con reserva de una
planta**, sin modificar `policy.py`:

- reserva 0 no aportó mejora;
- reservas 2 y 3 dañaron desarrollo;
- las ablaciones son no identificables, no una prueba de redundancia general;
- quitar memoria aumentó producción sin mejorar supervivencia y puede duplicar
  órdenes que el adaptador no observa;
- conservar la clase ya probada reduce riesgo de integración hoy.

La alternativa estructural sería permitir encolar `BREW` antes de observar
cinco plantas. Puede mejorar `combined_scarcity`, pero cambia la política de
factibilidad y depende de las garantías del futuro adaptador real. No se
implementó y requiere decisión explícita.

## Evidencia y reproducción

Los artefactos están separados en
`evidence/controlled_v1_2026-12-05/`. Incluyen episodios, agregados, resultados,
manifiestos de desarrollo y validación, candidatos bloqueados y decisión.

```powershell
py -3.12 -B -m strategies.heuristic.experiments.controlled_v1 `
  --phase development `
  --parameters strategies/heuristic/initial_parameters.json `
  --output-dir strategies/heuristic/evidence/controlled_v1_2026-12-05

py -3.12 -B -m strategies.heuristic.experiments.controlled_v1 `
  --phase validation `
  --parameters strategies/heuristic/initial_parameters.json `
  --candidates strategies/heuristic/evidence/controlled_v1_2026-12-05/validation_candidates.json `
  --output-dir strategies/heuristic/evidence/controlled_v1_2026-12-05
```

## Limitaciones

- Sólo cuatro semillas por escenario y horizonte censurado a 168 días.
- El simulador es aproximado y no está calibrado como evidencia del juego real.
- `combined_scarcity` también contiene escasez de comida que esta política no
  puede resolver con su vocabulario de tres acciones.
- Las mismas semillas no garantizan eventos exógenos idénticos cuando las
  políticas consumen RNG de forma distinta.
- No se ejecutó la prueba final ni una fortaleza real.
