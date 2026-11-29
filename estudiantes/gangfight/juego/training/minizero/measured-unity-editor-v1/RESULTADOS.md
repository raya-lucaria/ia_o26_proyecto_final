# MiniZero v1: medición en la física real de Unity

Ámbito: `unity-editor-physx-v1`. Pesos congelados; 1v1; ventilador 0; 30 s por ronda; dos asientos por semilla.
G = victorias, P = derrotas, E = doble eliminación, T = límite de tiempo.

| Método | Rival | G / P / E / T | Victorias | Selección media / p95 (ms) |
|---|---|---:|---:|---:|
| minizero-random | passive | 1 / 37 / 0 / 2 | 2.5% | <0.001 / <0.001 |
| minizero-random | random | 35 / 5 / 0 / 0 | 87.5% | <0.001 / <0.001 |
| minizero-random | chase | 13 / 26 / 0 / 1 | 32.5% | <0.001 / <0.001 |
| minizero-random | edge | 5 / 34 / 1 / 0 | 12.5% | <0.001 / <0.001 |
| minizero-policy | passive | 0 / 0 / 0 / 40 | 0.0% | 0.008 / 0.012 |
| minizero-policy | random | 40 / 0 / 0 / 0 | 100.0% | 0.007 / 0.012 |
| minizero-policy | chase | 10 / 30 / 0 / 0 | 25.0% | 0.008 / 0.013 |
| minizero-policy | edge | 0 / 40 / 0 / 0 | 0.0% | 0.008 / 0.012 |
| minizero | passive | 0 / 0 / 0 / 40 | 0.0% | 0.217 / 0.233 |
| minizero | random | 40 / 0 / 0 / 0 | 100.0% | 0.185 / 0.218 |
| minizero | chase | 6 / 32 / 0 / 2 | 15.0% | 0.201 / 0.227 |
| minizero | edge | 3 / 36 / 0 / 1 | 7.5% | 0.203 / 0.226 |

## Efecto de la búsqueda sobre la misma red

Diferencia del score (G=1, E/T=0,5, P=0): búsqueda menos red sola. Bootstrap de 5000 remuestreos de semillas completas, conservando ambos asientos.

| Rival | Diferencia de score | Intervalo pareado exploratorio del 95 % |
|---|---:|---:|
| passive | +0.000 | [+0.000, +0.000] |
| random | +0.000 | [+0.000, +0.000] |
| chase | -0.075 | [-0.250, +0.087] |
| edge | +0.087 | [+0.000, +0.212] |

## Qué acciones tomó

| Método | Decisiones quieto | Decisiones totales | Quieto | Impactos de ataques propios |
|---|---:|---:|---:|---:|
| minizero-random | 399 | 6463 | 6.2% | 171 |
| minizero-policy | 9521 | 9573 | 99.5% | 0 |
| minizero | 10220 | 10430 | 98.0% | 0 |

La red eligió casi siempre quedarse quieta. Ganar contra el bot aleatorio no demuestra una estrategia ofensiva: ese rival se expulsa con frecuencia.
La red y la búsqueda registraron cero impactos de ataques propios; pueden existir contactos o agarres acreditados como expulsiones.
En 160 rondas por método, las macros aleatorias ganaron 54, la red sola 50 y la búsqueda 49. No se ajustaron los pesos después de observar este conjunto.

La selección cronometra búsqueda/red/elección de macro. Excluye captura de observaciones, física y escritura del registro. No equivale a FPS ni a latencia total del juego.
El muestreo inicial es pequeño: 20 semillas por rival. No se atribuye superioridad general a partir de este piloto.
Las caídas propias, máximos de latencia, decisiones >200 ms y los hashes están en los JSON por celda y matrix.json.
Estos resultados pertenecen a PhysX; los resultados del modelo simplificado se conservan en otra carpeta.
