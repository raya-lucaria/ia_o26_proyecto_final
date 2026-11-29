# Respuesta Albatross: objetivos completos y estados emparejados

8/8 episodios de recolección aceptados. 18 estados de entrenamiento y 6 de validación; seis objetivos por estado. 4,096 actualizaciones SGD, 64 duelos finales. Duración total 107.9 s.

La arquitectura se mantiene en 705 parámetros. El contador de 24 episodios heredados no aumenta: esta etapa destila objetivos offline y registra sus actualizaciones aparte. Proxy, respuesta anterior y crítico permanecen congelados.

## Qué cambió en los objetivos

Cada estado examina las 16 acciones propias contra las 16 del rival: 256 pares PhysX y horizonte 0.4 s. Se usa el mismo crítico congelado (respuesta anterior a τ=5) para todas las temperaturas. Con la matriz completa se calculan seis mejores respuestas suavizadas, τ rival=0,1,2,5,8,10 y τ propia=10. Ya no se renormaliza la masa del rival sobre cuatro candidatos. No se fuerza diversidad si las utilidades favorecen la misma acción.

## Ajuste a objetivos retenidos

| Datos | Modelo | KL de política ↓ | MSE valor ↓ | Regret de utilidad argmax ↓ | Acciones distintas τ1/τ8 |
|---|---|---:|---:|---:|---:|
| train | initial-response | 0.237415 | 0.001483 | 0.022855 | 0 / 18 |
| train | candidate-frozen | 0.042166 | 0.000266 | 0.017353 | 2 / 18 |
| validation | initial-response | 0.218969 | 0.000666 | 0.015609 | 0 / 6 |
| validation | candidate-frozen | 0.029817 | 0.000452 | 0.006748 | 0 / 6 |

Objetivos train: distinta acción óptima entre τ1/τ8 en 0/18 estados; variación total media entre distribuciones objetivo 0.000886.

Objetivos validation: distinta acción óptima entre τ1/τ8 en 0/6 estados; variación total media entre distribuciones objetivo 0.000621.

La validación retiene todas las posiciones y todos los estados de la semilla 68004; no se usa para elegir checkpoint. Solo representa una semilla y los estados de un episodio están correlacionados. Regret significa pérdida respecto a la mejor utilidad de esta matriz con bootstrap; no equivale a probabilidad de ganar.

## Duelos con semillas nuevas

| Variante | Rival | Victorias / derrotas / empates |
|---|---|---|
| candidate-fixed | proxy-tau1 | 1 / 6 / 1 |
| candidate-fixed | proxy-tau8 | 4 / 4 / 0 |
| candidate-oracle | proxy-tau1 | 3 / 4 / 1 |
| candidate-oracle | proxy-tau8 | 6 / 1 / 1 |
| parent-fixed | proxy-tau1 | 4 / 2 / 2 |
| parent-fixed | proxy-tau8 | 3 / 2 / 3 |
| parent-oracle | proxy-tau1 | 4 / 2 / 2 |
| parent-oracle | proxy-tau8 | 3 / 2 / 3 |

Totales (victorias / derrotas / empates): parent-fixed: 7 / 4 / 5; parent-oracle: 7 / 4 / 5; candidate-fixed: 5 / 10 / 1; candidate-oracle: 9 / 5 / 2.

## Comparación emparejada de candidata frente a anterior

fixed: mejor en 3, peor en 7, igual en 6 duelos; diferencia media de puntuación -0.2500 (victoria 1, empate 0.5, derrota 0).
oracle: mejor en 6, peor en 5, igual en 5 duelos; diferencia media de puntuación +0.0312 (victoria 1, empate 0.5, derrota 0).

## Conclusión de esta corrida

La KL en validación cambió de 0.218969 a 0.029817. El MSE de valor cambió de 0.000666 a 0.000452: mejorar el ajuste de política no implica mejorar el valor ni el juego.

Los objetivos completos cambiaron de acción argmax entre τ=1 y τ=8 en 0/24 estados revisados. No se debe forzar diversidad sin diferencias de utilidad. Este diagnóstico mide la señal de adaptación presente en el objetivo, no la capacidad total de la arquitectura.

La candidata no se promueve automáticamente: un mejor ajuste no basta para acreditar fuerza. Antes de ampliar capacidad, conviene contrastar diversidad de estados/rivales y calidad del horizonte/crítico; esos factores no quedan identificados causalmente por este ensayo.

## Límites e interpretación

Esta prueba cambia conjuntamente cobertura de acciones, construcción de objetivos en el mismo estado, crítico congelado y entrenamiento por destilación. No aísla cuál de esos cambios causa las diferencias. Una mejora de ajuste al crítico no demuestra que el crítico ordene correctamente acciones a largo plazo.

La candidata se conserva por separado, sin promoción automática ni reemplazo del rival del juego. Oracle recibe información privilegiada solo para diagnóstico. El objetivo primario es candidate-oracle frente a parent-oracle, manteniendo el rival proxy y las semillas. No se selecciona el modelo por los duelos finales. Los porcentajes de corridas anteriores no son directamente comparables.

Fallos de replay: 0; presupuestos agotados: 0. Los episodios rechazados no aportan matrices. El presupuesto activo por matriz es 16 s y la ejecución cede control entre pares; el horizonte permanece en 0.4 s. No se comparan latencias de entrenamiento con el antiguo presupuesto de 2 s.

Los estados de validación contienen objetivos para todas las temperaturas, pero sus trayectorias se generaron contra τ=8. El conjunto de evaluación usa cuatro semillas nuevas con ambas posiciones; es una muestra exploratoria. Los próximos experimentos deben reservar nuevas semillas.

## Corrección de truncamiento

Se omiten raíces cuyo horizonte alcanzaría el límite temporal del duelo. La primera corrida incluía ocho matrices del tick 240 que se convertían enteramente en cero al terminar por tiempo; se conserva como diagnóstico. Esta repetición usa semillas nuevas y vuelve a partir de la respuesta anterior a ambas corridas, sin seleccionar por resultados finales.
