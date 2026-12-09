# Respuesta Albatross: objetivos completos y estados emparejados

8/8 episodios de recolección aceptados. 24 estados de entrenamiento y 8 de validación; seis objetivos por estado. 4,096 actualizaciones SGD, 64 duelos finales. Duración total 155.3 s.

La arquitectura se mantiene en 705 parámetros. El contador de 24 episodios heredados no aumenta: esta etapa destila objetivos offline y registra sus actualizaciones aparte. Proxy, respuesta anterior y crítico permanecen congelados.

## Qué cambió en los objetivos

Cada estado examina las 16 acciones propias contra las 16 del rival: 256 pares PhysX y horizonte 0.4 s. Se usa el mismo crítico congelado (respuesta anterior a τ=5) para todas las temperaturas. Con la matriz completa se calculan seis mejores respuestas suavizadas, τ rival=0,1,2,5,8,10 y τ propia=10. Ya no se renormaliza la masa del rival sobre cuatro candidatos. No se fuerza diversidad si las utilidades favorecen la misma acción.

## Ajuste a objetivos retenidos

| Datos | Modelo | KL de política ↓ | MSE valor ↓ | Regret de utilidad argmax ↓ | Acciones distintas τ1/τ8 |
|---|---|---:|---:|---:|---:|
| train | initial-response | 0.224038 | 0.017273 | 0.026059 | 0 / 24 |
| train | candidate-frozen | 0.041457 | 0.004192 | 0.027613 | 1 / 24 |
| validation | initial-response | 0.190896 | 0.007116 | 0.011568 | 1 / 8 |
| validation | candidate-frozen | 0.039870 | 0.008049 | 0.011297 | 0 / 8 |

Objetivos train: distinta acción óptima entre τ1/τ8 en 0/24 estados; variación total media entre distribuciones objetivo 0.000891.

Objetivos validation: distinta acción óptima entre τ1/τ8 en 0/8 estados; variación total media entre distribuciones objetivo 0.000587.

La validación retiene todas las posiciones y todos los estados de la semilla 66004; no se usa para elegir checkpoint. Solo representa una semilla y los estados de un episodio están correlacionados. Regret significa pérdida respecto a la mejor utilidad de esta matriz con bootstrap; no equivale a probabilidad de ganar.

## Duelos con semillas nuevas

| Variante | Rival | Victorias / derrotas / empates |
|---|---|---|
| candidate-fixed | proxy-tau1 | 3 / 5 / 0 |
| candidate-fixed | proxy-tau8 | 4 / 4 / 0 |
| candidate-oracle | proxy-tau1 | 6 / 2 / 0 |
| candidate-oracle | proxy-tau8 | 5 / 2 / 1 |
| parent-fixed | proxy-tau1 | 6 / 2 / 0 |
| parent-fixed | proxy-tau8 | 4 / 3 / 1 |
| parent-oracle | proxy-tau1 | 6 / 2 / 0 |
| parent-oracle | proxy-tau8 | 3 / 3 / 2 |

Totales (victorias / derrotas / empates): parent-fixed: 10 / 5 / 1; parent-oracle: 9 / 5 / 2; candidate-fixed: 7 / 9 / 0; candidate-oracle: 11 / 4 / 1.

## Comparación emparejada de candidata frente a anterior

fixed: mejor en 4, peor en 7, igual en 5 duelos; diferencia media de puntuación -0.2188 (victoria 1, empate 0.5, derrota 0).
oracle: mejor en 4, peor en 3, igual en 9 duelos; diferencia media de puntuación +0.0938 (victoria 1, empate 0.5, derrota 0).

## Conclusión de esta corrida

La KL en validación cambió de 0.190896 a 0.039870. El MSE de valor cambió de 0.007116 a 0.008049: mejorar el ajuste de política no implica mejorar el valor ni el juego.

Los objetivos completos cambiaron de acción argmax entre τ=1 y τ=8 en 0/32 estados revisados. No se debe forzar diversidad sin diferencias de utilidad. Este diagnóstico mide la señal de adaptación presente en el objetivo, no la capacidad total de la arquitectura.

La candidata no se promueve automáticamente: un mejor ajuste no basta para acreditar fuerza. Antes de ampliar capacidad, conviene contrastar diversidad de estados/rivales y calidad del horizonte/crítico; esos factores no quedan identificados causalmente por este ensayo.

## Límites e interpretación

Esta prueba cambia conjuntamente cobertura de acciones, construcción de objetivos en el mismo estado, crítico congelado y entrenamiento por destilación. No aísla cuál de esos cambios causa las diferencias. Una mejora de ajuste al crítico no demuestra que el crítico ordene correctamente acciones a largo plazo.

La candidata se conserva por separado, sin promoción automática ni reemplazo del rival del juego. Oracle recibe información privilegiada solo para diagnóstico. El objetivo primario es candidate-oracle frente a parent-oracle, manteniendo el rival proxy y las semillas. No se selecciona el modelo por los duelos finales. Los porcentajes de corridas anteriores no son directamente comparables.

Fallos de replay: 0; presupuestos agotados: 0. Los episodios rechazados no aportan matrices. El presupuesto activo por matriz es 16 s y la ejecución cede control entre pares; el horizonte permanece en 0.4 s. No se comparan latencias de entrenamiento con el antiguo presupuesto de 2 s.

Los estados de validación contienen objetivos para todas las temperaturas, pero sus trayectorias se generaron contra τ=8. El conjunto de evaluación usa cuatro semillas nuevas con ambas posiciones; es una muestra exploratoria. Los próximos experimentos deben reservar nuevas semillas.

## Limitación detectada después de ejecutar

Las ocho matrices del tick 240 son enteramente cero porque el horizonte cruza el límite de cinco segundos. Sus objetivos uniformes introducen una señal artificial de empate. No usar esta corrida como evidencia de que corregir los objetivos sea suficiente. La continuación v2 excluye esas raíces y utiliza semillas nuevas.
