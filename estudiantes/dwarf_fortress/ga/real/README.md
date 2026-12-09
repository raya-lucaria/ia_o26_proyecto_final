# El agente GA en el Dwarf Fortress real

`agente_ga_real.py` conecta a [`../agente_ga_multi.py`](../agente_ga_multi.py) con capturas reales de DFHack. El agente y su genoma no cambian. Responde a las recomendaciones para el GA de `real_game/evidence/findings.md` (PR #14).

**Estado: verificado en DFHack 53.17-r1 y Dwarf Fortress 53.17 en Silvia.** `LUA_EXTRA`, la vista previa de GA Multi, las designaciones de talleres y un ciclo completo de 2,400 ticks fueron contrastados con el juego real. La evidencia está en `real_game/evidence/`; el snapshot nocturno conserva 22 entradas observadas y una entrada `advancing_unconfirmed`. Esto no es un resultado de supervivencia hasta la muerte: los siete enanos seguían vivos en la última observación disponible.

## Probarlo sin el juego

Desde `estudiantes/dwarf_fortress/`:

```bash
python3 ga/real/agente_ga_real.py                # qué decide con la captura de ejemplo
python3 ga/real/agente_ga_real.py captura.json   # con otra captura de dwarf_sim.real_probe
python3 ga/real/prueba_real.py                   # pruebas (segundos)
```

Con la captura real (7 enanos, 60 bebidas, 15 barriles ocupados y ningún taller), y contando 0 maderas porque pueden estar en la carreta, pide talar 3 árboles (dos talleres y un barril), 8 parcelas y 1 de piedra. Reporta como bloqueados la carpintería, el alambique y el barril: falta material.

## Qué hace con cada recomendación

| Recomendación | Qué hace |
|---|---|
| Separar materiales y obras bloqueadas de las designaciones | No cuenta los materiales que siguen en la carreta. Un taller cuenta como terminado solo en su última etapa. Las obras suspendidas no se vuelven a pedir y salen en `bloqueos`. |
| Tipo de trabajo, suspensión, posición y trabajador | Los pide `LUA_EXTRA`, de solo lectura. Si faltan, lo dice en `avisos`. |
| Estados de cada orden | Diario: `enviada` → `designada` (se ve en el juego) → `iniciada` (la trabaja un enano) → `completada` (apareció el producto). Tras 14 días sin verse pasa a `vencida` y se puede pedir de nuevo. |
| Decir qué falta | `bloqueos` lista la acción y lo que le falta. |

## Qué agrega a las decisiones del agente

- **Primer alambique y primera carpintería desde el día 0.** En el simulador siempre vienen dados, y el genoma no construye alambiques antes del día 84.
- **Madera para un barril** si no hay ninguno vacío.

Donde ya hay talleres decide lo mismo que `AgenteGAMulti`: mismos días en 96 episodios de 2 años. Sin talleres ni granja al empezar, partidas que llegan a 10 años en el simulador (`convenient`, sin agua, 32 semillas):

| Bebidas al inicio | Dificultad | `AgenteGAMulti` | `AgenteGAReal` |
|---|---|---|---|
| 60 | normal y hard | 32/32 | 32/32 |
| 60 | brutal | 0/32 | 32/32 |
| 40 o 20 | normal, hard y brutal | 0/32 | 32/32 |

Con las 60 bebidas de la captura real y dificultad normal, la regla es margen de seguridad. Con menos, es indispensable.

## Runner integrado en la rama de Silvia

`real_game/runner.py` ya incluye `ga_multi` en la rama `codex/silvia-real-genetic`.
`runner_pr14.patch` se conserva como referencia del PR #14. El procedimiento
vigente está en [SILVIA_RUN.md](../../real_game/SILVIA_RUN.md).

Vista previa, que no cambia nada en el juego (PowerShell, desde `estudiantes/dwarf_fortress`):

```powershell
python -u -m real_game.runner --policy ga_multi --allow-approximation --out real_game/results/ga_multi_preview.json
```

La vista previa permite comparar `observation` y `before_ga_details` con
el juego y muestra las acciones propuestas aunque falte un plan de sitio.
Para ejecutar en una copia desechable, usa `--advance-ticks 2400` para
avanzar dos días por decisión. El runner deriva el diario
`<nombre_del_informe>.adapter.json` de `--out` y lo actualiza durante el
ensayo. Usa un nombre de informe nuevo al restaurar la partida.

Si el envío de una ráfaga falla a la mitad, el diario no registra esa ráfaga. Hay que revisar el juego antes de seguir, como ya pide `HERMY_RUN.md`.

## Supuestos que conviene verificar en el juego

- Que un objeto sin banderas es alcanzable.
- Dificultad `normal` y terreno promedio: no hay equivalente medible.
- Solo los plump helmets cuentan como planta y semilla, igual que en el simulador. Las otras especies se ignoran.
- Las parcelas se suponen vacías, porque no se mide qué está sembrado. Eso hace que amplíe menos la granja.
- Una orden de recolectar o minar no rinde lo mismo que en el simulador. `getplants -n` limita por especie, no por total.
