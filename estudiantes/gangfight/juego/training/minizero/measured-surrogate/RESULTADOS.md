# Medición inicial: modelo simplificado

Estos resultados corresponden únicamente a `surrogate-v1`. No son victorias medidas en Unity.

| Método | Rival simplificado | G / P / E-tiempo | Decisión media (ms) |
|---|---|---:|---:|
| uniform-macro | passive | 0 / 27 / 13 | 0.0000 |
| uniform-macro | random | 21 / 17 / 2 | 0.0000 |
| uniform-macro | chase | 0 / 38 / 2 | 0.0000 |
| uniform-macro | edge | 0 / 39 / 1 | 0.0000 |
| policy | passive | 0 / 0 / 40 | 0.0028 |
| policy | random | 29 / 0 / 11 | 0.0028 |
| policy | chase | 0 / 38 / 2 | 0.0027 |
| policy | edge | 0 / 23 / 17 | 0.0027 |
| search | passive | 0 / 0 / 40 | 0.1145 |
| search | random | 29 / 0 / 11 | 0.1065 |
| search | chase | 0 / 38 / 2 | 0.0993 |
| search | edge | 0 / 15 / 25 | 0.1006 |

Los rivales chase y edge de este modelo son aproximaciones; no son los bots de Unity.
Pesos congelados y hashes de fuentes en summary.json. Intervalos del score por bootstrap de semillas pareadas; son exploratorios con 20 pares por celda.
E-tiempo agrupa doble caída y límite de 30 segundos. No se cuenta como victoria.
La latencia se midió con Mono en CPU y no representa el costo del Editor ni de PhysX.
