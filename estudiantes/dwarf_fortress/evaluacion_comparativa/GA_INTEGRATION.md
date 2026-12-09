# Integración de Agente GA

## Procedencia e integridad

`agente_ga` incorpora sin modificaciones la clase `AgenteGA` de Ben:

- referencia: `origin/main`;
- commit de procedencia: `39322ceef9bc108a66dd5417ef47a1b78a831298`;
- ruta: `estudiantes/dwarf_fortress/ga/agente_ga.py`;
- blob Git: `30e02cb4d31322bd25895833c676954d57c80a59`;
- SHA-256 del archivo: `b7af3cc8fbf05cbaf049acf6fd1193e2a2b77ef498181e4f94583a72a3ad358d`;
- tamaño: 12 867 bytes.

El archivo es autocontenido y usa solamente la biblioteca estándar. El genoma
de 19 valores está embebido y congelado; no se carga ni se sustituye ningún
checkpoint externo. El evaluador incluye el diccionario efectivo del genoma en
la huella de parámetros antes y después de cada episodio para detectar cambios.

## Contrato y clasificación

La política se registra como `agente_ga`, grupo `extended`, con cadencia nativa
de un día. No cumple `portable-v1`: lee tiempo, población, inventario,
almacenamiento, infraestructura terminada y pendiente, producción en cola y en
curso, dificultad y factores de suelo, piedra y madera.

Puede devolver `WAIT` o una ráfaga de hasta seis órdenes. Sus tipos de orden son
`BREW`, `MAKE_BARREL`, `GATHER_FOOD`, `EXPAND_FARM`, `BUILD_STILL`,
`MINE_STONE`, `GATHER_WOOD`, `BUILD_CARPENTER` y `BUILD_STORAGE`. El simulador
común ya admite listas de acciones y tiene `max_actions_per_step=6`; por ello no
se modificó el simulador ni se restringió el agente.

La evaluación compara sistemas congelados. Agente GA no debe compararse como si
tuviera las mismas capacidades que una política portable: posee más observación
y más acciones. No usa clonación del estado o del RNG y, por tanto, no es un
oráculo.

## Condiciones originales y solapamiento

Según el encabezado del archivo de procedencia, el genoma se evolucionó en
`combined_scarcity`, dificultad `hard`, enemigos desactivados y horizonte de
3360 días. Se usó población 40, torneo 3, cruce uniforme con probabilidad 0.9,
mutación gaussiana por gen con probabilidad 0.15 y elitismo 2; la maratón tuvo
una corrida principal de 40 generaciones y dos rondas de selección.

Las semillas de entrenamiento fueron `0–899`; las validaciones documentadas
usaron `2000–2031` y `2032–2095`, y la prueba documentada usó `1000–1031`.
Las veinte semillas de esta evaluación (`42`, `211`, `223`, `227`, `229`,
`233`, `239`, `241`, `251`, `257`, `263`, `269`, `271`, `277`, `281`, `283`,
`293`, `307`, `311`, `313`) se solapan por completo con entrenamiento. Los
resultados serán exploratorios y no constituyen una evaluación independiente
fuera de muestra.

## Ejecución futura de 80 episodios

Ejecutar desde la raíz de `dwarf_fortress_evaluacion`. La ausencia de
`--randomized-start` conserva el inicio fijo y la ausencia de `--decision-days`
conserva la cadencia nativa de un día.

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = "$PWD\estudiantes\dwarf_fortress;$PWD\estudiantes\dwarf_fortress\simulator"
$results = Join-Path $HOME 'ProyectosIA\dwarf_fortress_evaluacion_resultados'
$models = Join-Path $HOME 'ProyectosIA\dwarf_fortress_evaluacion_modelos'

python -B -m evaluacion_comparativa.runner run `
  --artifact-root $models `
  --output-root $results `
  --run-id exploratorio_168_ga_v1 `
  --strategies agente_ga `
  --scenarios scarce_food scarce_drinks container_shortage combined_scarcity `
  --seeds 42 211 223 227 229 233 239 241 251 257 263 269 271 277 281 283 293 307 311 313 `
  --policy-seeds 0 `
  --horizon-days 168 `
  --comparison-mode frozen-systems `
  --difficulty normal `
  --enemies off `
  --search-simulations 96 `
  --search-depth 12 `
  --max-episodes 80 `
  --max-wall-seconds 3600 `
  --max-episode-seconds 300 `
  --max-memory-mb 1024 `
  --max-decisions 10000
```

El comando puede repetirse agregando `--resume`; los episodios completos se
omiten y no se duplican. `search-simulations` y `search-depth` no son consumidos
por Agente GA, pero se fijan a los valores de los manifiestos anteriores para
mantener la configuración científica común.

## Consolidación futura sin alterar la evidencia publicada

Después de verificar que la corrida contenga 80 episodios válidos, crear una
evidencia nueva. El consolidator exige bloques completos, ausencia de episodios
duplicados, configuraciones científicas y simulador compatibles, y la presencia
de los baselines históricos. Diferencias esperables de commit y huella del
evaluador se registran como procedencia y no se ocultan.

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = "$PWD\estudiantes\dwarf_fortress;$PWD\estudiantes\dwarf_fortress\simulator"
$results = Join-Path $HOME 'ProyectosIA\dwarf_fortress_evaluacion_resultados'
$models = Join-Path $HOME 'ProyectosIA\dwarf_fortress_evaluacion_modelos'
$output = Join-Path $PWD 'estudiantes\dwarf_fortress\evaluacion_comparativa\evidence\exploratory_168_v2'

python -B estudiantes/dwarf_fortress/evaluacion_comparativa/consolidate_results.py `
  --run (Join-Path $results 'nocturno_168_disponibles_v1') `
  --run (Join-Path $results 'nocturno_168_alondra_v1') `
  --run (Join-Path $results 'exploratorio_168_ga_v1') `
  --pilot-run (Join-Path $results 'piloto_84_disponibles_v1') `
  --model-root $models `
  --repo-root $PWD `
  --output $output
```

El destino `exploratory_168_v2` debe no existir antes de consolidar. El proceso
lee las corridas originales y escribe una carpeta independiente; nunca modifica
`exploratory_168_v1` ni los resultados externos.
