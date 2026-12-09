# Sincronización del 29 de noviembre de 2026

## Historial que se integra

La copia local partía del import inicial `32f5884`, con el commit local `b8618f2` de V1 recurrente y cambios adicionales sin confirmar. Se guardaron estos últimos en `2638152` antes de mezclar. La rama remota estaba en `7683144`:

- PR #1, `17abe17`: mandos y benchmarks reproducibles MiniZero/Albatross.
- PR #2, `7683144`: juego de lucha, físicas, menús, escenarios y grabación de tráiler, incluyendo a su vez los cambios del PR #1.

Los dos merges contienen múltiples commits de desarrollo; no son únicamente dos cambios pequeños.

## Cambios recibidos de GitHub

- Pantalla de título con combate de CPUs, preparación de cuatro lugares, selección de ocho luchadores, rondas, pausa y resultados. CPU fácil, normal y difícil.
- Ocho escenarios: plataforma, coliseo, azotea, trajineras, templo, cenote, volcán y barranca. Plataformas móviles, agua/lava, cuerdas y peligros según el escenario.
- Render URP, materiales PBR y texturas procedurales, sombras, atmósfera, reflejos del agua, partículas, audio, música y cámara.
- Físicas de pelea: agarres al escenario, colgarse, trepar, impulsarse desde bordes, lanzamientos sobre la cabeza, aturdimiento, KO de 3 s al jugar, hitstop y cámara lenta.
- Teclado completo o dividido, mandos con Input System 1.19, vibración y giro para lanzar. Configuración de gráficos y controles desde Unity.
- MiniZero con red y búsqueda, red sola, v2 y v3 como rivales experimentales de duelo en la plataforma. Benchmarks y protocolos reproducibles, redes congeladas, experimentos Albatross y selección train/validation/test. Albatross sigue siendo experimental y no se ofrece como CPU jugable.
- Herramientas de rendimiento, capturas y secuencias de tráiler (`--gf-reel`).

## Avances locales que se suben

| Área | Cambios |
| --- | --- |
| Modelos jugables | `Champion.onnx`: V1 densa 512×3 con 526 observaciones, entrenada hasta 5.000.011 decisiones. `Lstm128.onnx`: variante recurrente 512×2 con LSTM de 128 unidades, validación de 32.834 decisiones. |
| Memoria recurrente | Perfiles control/LSTM y evaluador que detecta la memoria del checkpoint y la reinicia por agente al terminar la ronda. |
| Giro y agarres | Menor velocidad y aceleración de giro. La carga se guía con fuerzas y torque limitados a partir de su movimiento real, sin sumar rotación directamente a todos los cuerpos agarrados. |
| Pruebas de combate | Comprobación de estabilidad cargando un rival y un bloque; retención del agarre, verticalidad, velocidad angular y ausencia de lanzamientos involuntarios. |
| Geometría de entrenamiento | `--gf-spawn-radius` permite cambiar la separación inicial; `.75` produce 1,5 m en duelo. El evaluador añade `--half-size`, `--spawn-radius` y `--base-port`. |
| Entrenamiento cronometrado | Guardado inicial, checkpoints periódicos por segundos, registro de guardados y final por presupuesto de tiempo, pasos o `max_steps`. |
| Análisis V1 | Perfil 512×3 de 25 minutos; preparación y evaluación de checkpoints, evaluación paralela de rivales, métricas de combate y gráficas. |
| Evidencia | Informes, métricas, gráficas, logs, eventos y checkpoints finales de cuatro experimentos locales, descritos en `results/README.md`. Los modelos intermedios omitidos están inventariados en el manifiesto de resultados y permanecen locales. |

## Resoluciones de integración

- El menú anterior `PlayHud` se sustituye por `GameHud` y `MatchDirector`. La selección local de redes se integra en la preparación de lugares: **IA V1** y **LSTM** tienen nombres distintos.
- Se conserva la carga de roles MiniZero y se validan las políticas ONNX por su propio nombre, en lugar de comprobar únicamente que exista Champion.
- El radio de aparición se aplica en `Stage.Spawn`, que sustituye al cálculo antiguo dentro de `Arena`; se respetan las ubicaciones específicas de los escenarios que sobrescriben ese método.
- Se mantiene el protocolo de IA: 526 observaciones, ocho ramas de controles y decisiones a 25 Hz. Los modelos V3 históricos siguen sin ser compatibles.
- Los timers generados por ML-Agents se excluyen de Git, igual que cachés, entornos y ejecutables.

## Continuar probando

1. Abre `/Users/camilacepeda/Codigos/gangfight` con Unity **6000.3.18f1**. Si el Editor estaba abierto antes de la sincronización, ciérralo y vuelve a abrirlo para cargar los paquetes nuevos.
2. Espera la importación de URP/Input System. Abre **GangFight → Abrir arena jugable**, pulsa Play y entra en **Jugar**.
3. Elige primero **Plataforma de Pruebas**, un lugar **Teclado** y otro **IA V1**; deja vacíos los demás. Después repite contra **LSTM**. Cambia el tipo de cada lugar con sus flechas; Enter cambia de luchador, no de controlador.
4. Para revisar los cambios de pelea, prueba CPU normal/difícil en los otros escenarios: agarres, lanzamiento, colgarse y trepar. Para MiniZero usa únicamente dos lugares y la plataforma.
5. Si faltan materiales/pipeline, usa **GangFight → Configurar gráficos y controles**. Para jugar fuera del Editor usa **GangFight → Compilar → macOS** y abre `builds/macOS/GangFight.app`.

Teclado completo: **WASD** mover, **Espacio** saltar, **J/L** tocar para golpear o mantener para agarrar, **I** alzar/trepar, **K** cabezazo, **coma** patada, **E** girar, **Esc** pausa. Con mando: stick, A, LT/RT, Y, RB, X, B y Start respectivamente.

La física de pelea está activa durante las partidas jugables y puede alterar la respuesta de modelos entrenados con la física de entrenamiento. Las métricas históricas no acreditan su fuerza en los ocho escenarios. Para comparaciones de entrenamiento utiliza la plataforma sin `--gf-brawl`, ventilador 0, semillas y geometría equivalentes.

El inventario exhaustivo de rutas remotas y locales está en [archivos_sincronizacion_2026-11-29.txt](archivos_sincronizacion_2026-11-29.txt).

## Verificación de esta integración

- 71 pruebas de Python correctas.
- Reglas .NET: `GANGFIGHT_RULES_OK` y `GANGFIGHT_MINIZERO_OPTIONS_OK`.
- Comprobaciones MiniZero .NET: `GANGFIGHT_MINIZERO_CHECKS_OK`.
- ONNX Checker valida Champion y Lstm128, con 526 entradas; la recurrente recibe además su estado de memoria.
- Compilación macOS ARM64 terminada con `GANGFIGHT_BUILD_OK`.
- Ejecutable combinado: `GANGFIGHT_SMOKE_OK`, `GANGFIGHT_COMBAT_OK`, `GANGFIGHT_OBSERVATIONS_V4_OK` y `GANGFIGHT_BRAWL_OK`.
- Inferencia nativa: Champion emitió 98 decisiones con 89 comandos distintos; Lstm128 emitió 85 con 79 distintos. Esto verifica ejecución, no fuerza competitiva.
- Mando virtual en Unity: `GANGFIGHT_CONTROLLER_OK`. No se probó un mando físico ni se completó una revisión visual interactiva.

La evidencia está en `results/sync-2026-11-29/`. El ejecutable actualizado queda en `builds/macOS/GangFight.app`; las compilaciones siguen siendo archivos locales excluidos de Git.
