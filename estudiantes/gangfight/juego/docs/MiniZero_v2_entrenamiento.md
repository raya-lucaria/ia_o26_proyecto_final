# MiniZero v2: entrenamiento inicial con física real

La v1 quedó como referencia congelada: su red entrenada en el modelo planar tendía a quedarse quieta al ejecutarse en PhysX. Por eso la v2 empieza con pesos nuevos, semilla 42, y aprende de los contactos y resultados del propio juego. La v1 y sus resultados se conservan para futuras comparaciones.

Esta primera etapa es **Monte Carlo actor-critic episódico**, con una red compartida de política y valor. No utiliza objetivos de MCTS ni autojuego adversarial: todavía no es el bucle de entrenamiento AlphaZero. Mantiene la interfaz compacta de MiniZero (24 características, 16 unidades ocultas y 16 macros) para poder comparar e incorporar posteriormente búsqueda y autojuego, tras calibrar el modelo de transición.

## Corrida realizada

Se ejecutaron 512 episodios en Unity 6000.3.18f1 sobre Apple M3, con PhysX en modo Script dentro de Play para recibir callbacks de contacto. Paso físico 0.02 s, macroacción de 0.2 s, dos luchadores, ventilador 0. El rival de entrenamiento fue pasivo. La distancia inicial siguió un currículo fijado antes de evaluar:

| Episodios | Separación inicial | Límite |
|---|---|---|
| 1–128 | 1.0 m | 12 s |
| 129–256 | 1.8 m | 12 s |
| 257–512 | Aparición normal, aproximadamente 3.7 m | 12 s |

Las acciones se muestrean de la política durante el episodio, manteniendo los pesos congelados hasta terminar. Se calculan retornos descontados con gamma 0.97 y se hace una pasada de actualización en orden inverso. Tasa 0.005, coeficiente de entropía 0.02, sin replay. El contador de episodios y cuatro checkpoints quedan guardados. El trabajo completo, incluida la evaluación, tardó aproximadamente 35.3 segundos en esta máquina; no incluye la importación de scripts ni arranque del Editor.

La recompensa por macro es +0.12 por impacto propio, +0.15 por KO al rival, −0.15 por KO propio, +0.04 por metro de acercamiento y −0.002 por el paso. Al terminar añade +1 por victoria, −1 por derrota o −0.10 por empate/corte temporal. La recompensa por macro y los retornos se recortan a [−1,1]. Los impactos provienen de eventos reales, no del modelo planar. El acercamiento es una ayuda de aprendizaje; debe revisarse por posibles estrategias que aumenten la recompensa sin mejorar el combate.

## Evaluación y límites

Tras entrenar se congelaron los pesos, se verificó su hash antes y después de evaluar y se exportaron como `V2Seed42.txt`, separados de `Seed41.txt`. Se comparó red sola v1 frente a red sola v2, con argmax y sin actualizaciones, en tres escenarios de 20 rondas: pasivo cercano, pasivo a distancia normal y perseguidor a distancia normal. Cada escenario usa diez semillas nuevas 32001–32010 con ambos asientos; las semillas de entrenamiento fueron 100001–100512. El límite de evaluación es 30 s.

| Rival | Victorias v1 | Victorias v2 | Impactos v1 | Impactos v2 |
|---|---:|---:|---:|---:|
| Pasivo cercano | 0/20 | 16/20 | 0 | 342 |
| Pasivo normal | 0/20 | 16/20 | 0 | 153 |
| Perseguidor normal | 3/20 | 8/20 | 0 | 358 |

La v2 consiguió impactos en las 60 rondas; la v1 en ninguna. Esto supera el objetivo inicial de dejar de permanecer inmóvil, pero no demuestra dominio del juego: hay derrotas y empates, una sola semilla de entrenamiento, pocas semillas de evaluación, y el rival pasivo comparte familia con el entrenamiento. El perseguidor es una prueba de transferencia inicial, no una validación amplia. Los impactos también pueden repetirse en un mismo combate: no son rivales distintos derrotados.

Los datos completos por episodio y ronda, parámetros, checkpoints y hashes están en [el archivo de resultados](../training/minizero/physx-v2-seed42/RESULTADOS.md). Esta evaluación se considera consumida para futuras decisiones: las próximas pruebas finales deben usar otras semillas. No se cambiaron hiperparámetros después de observar estos resultados.

## Uso y reproducción

En la escena Play con dos luchadores, el botón **V2 (red)*** selecciona `minizero-v2-policy`. La v1 conserva sus botones y pesos. La v2 actual actúa sin búsqueda.

El menú **GangFight → Entrenamiento → Entrenar MiniZero v2 en fisica real** ejecuta la corrida y evaluación completas en una escena temporal y restaura la escena guardada. Rechaza escenas sin título con contenido o cambios sin guardar. **Detener MiniZero v2** conserva resultados parciales; todavía no implementa reanudación. Una corrida existente no se sobrescribe: para repetir, conserva sus archivos y cambia explícitamente el identificador de salida/recurso en el código. Un mismo seed no garantiza reproducción idéntica de PhysX entre versiones o plataformas.

Desde la raíz del proyecto, el colector valida finalización, hashes y emparejamiento y prepara el archivo compacto:

```sh
python3 training/minizero/collect_v2.py
```

El siguiente paso propuesto es entrenar con varias semillas y rivales, incorporar una validación separada para elegir checkpoints y reservar semillas finales nuevas. Para acercarnos a AlphaZero habrá que calibrar la búsqueda con la física real, generar políticas objetivo a partir de visitas y entrenar mediante autojuego. La v1 seguirá siendo el benchmark histórico y la v2 esta referencia de aprendizaje real sin búsqueda.
