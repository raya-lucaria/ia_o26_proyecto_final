# Verificación en limpio, 6 de diciembre de 2026

Se clonó la rama `entrega` de `josemalfavaun/ia_o26_proyecto_final` tal como está en GitHub (commit `deeb00a`), sin
ningún archivo local, y se corrió todo desde cero con `npm ci`.

| Qué | Resultado |
|---|---|
| `npx tsc --noEmit` | Sin errores |
| `npx vitest run` | 118 archivos, 859 pruebas, todas pasan |
| `npm run build` | Compila |
| `python3 herramientas/revisar.py estudiantes/doom_bash_ia` | «Todo en orden» |

Después se integró la rama `ia-m0-m2` (10 commits de `ricardolimonada03-source`: memoria probabilística de los
enemigos, una ruta de A\* propia en el minimapa y cambios a `proyecto.toml`, README e informe escritos sobre el estado
del 24 de noviembre). Hubo 5 conflictos: `INFORME.md`, `README.md`, `AiRuntime.ts`, `RaycastEnemySystem.ts` y
`RaycastScene.ts`. Criterio al resolverlos:

- Donde las dos versiones hacían lo mismo (la ruta de A\* en el minimapa), se conservó la que ya estaba en `entrega`
  (línea verde, `navigationRoutes`) y se descartó la segunda.
- La memoria probabilística se conservó, apagada por omisión: solo actúa con `?memoria=1`. Sin ese parámetro,
  `RaycastEnemySystem` se comporta igual que antes.
- `INFORME.md` y `README.md` conservan el estado actual (MCTS, acechador, red neuronal, M4 y M5 hechos y medidos), no el
  del 24 de noviembre.
- `proyecto.toml` conserva el título y un `tema` que describe lo que sí existe.

Resultado de la integración: `tsc --noEmit` sin errores; 120 archivos y 883 pruebas, todas pasan (las 24 pruebas nuevas
son de la memoria probabilística); `npm run build` compila; `eslint` sin avisos en los archivos tocados;
`revisar.py` en verde, tanto con `estado = "propuesta"` como con `estado = "entrega"` y una URL en `demo`. Único aviso
(no bloquea): `ricardolimonada03-source` no tiene filas en la bitácora.

Docker no se corrió en esta verificación en clon limpio. Se corrió después, en la computadora de José, con el
resultado de `evidencia/2026-12-06-docker-compose.md`; la corrida anterior es la del 26 de noviembre
(`evidencia/2026-11-26-docker-y-estudio.md`).
