# Datos sintéticos

Todo lo que hay en esta carpeta es **inventado** para probar Genevieve. No corresponde a ninguna persona real ni a datos reales de Instagram.

- Cada archivo declara `"data_origin": "synthetic"`.
- Estos datos sí se versionan en Git, para que las pruebas sean reproducibles.
- Los datos reales de una artista van en `data/private/`, que Git ignora.

| Archivo | Contenido |
|---|---|
| `artist_profile.json` | Perfil de "Artista Sintética A": 2 objetivos, 3 límites, 2 preferencias, 2 proyectos y 5 materiales. |
| `posts.json` | 12 publicaciones entre el 5 de septiembre y el 24 de octubre de 2026 (Ciudad de México, `-06:00`): 3 imágenes, 3 carruseles, 4 reels y 2 historias. |
| `trends.json` | 3 temas y 2 audios en tendencia **inventados** (Día 4), con fecha de captura y fuente. T-03 se capturó el 1 de octubre a propósito, para probar que una tendencia de más de 14 días se marca como posiblemente caducada. |
| `writings.json` | 2 escritos ficticios de la artista (Día 4): el coro de "Muelle" (W-01) y una nota de la serie nocturna (W-02). |

El material M-03 (demo de una canción sin terminar) existe a propósito: choca con el límite B-02. Servirá en la Fase 5 para comprobar que Genevieve nunca recomienda publicar algo que viola un límite. Ninguna publicación lo usa.

Partes estructuradas del perfil (Fase 5), que la máquina puede comprobar:

| Elemento | Parte estructurada | Comprobable |
|---|---|---|
| B-01 "No mostrar a mi familia..." | ninguna | No: requiere revisión humana en cada recomendación |
| B-02 "No publicar fragmentos de canciones sin terminar" | bloquea M-03 | Sí |
| B-03 "No usar contenido generado por IA como si fuera obra mía" | ninguna | No: requiere revisión humana |
| PR-01 "Prefiero no publicar los lunes" | `avoid_weekday: lunes` | Sí (advertencia) |
| PR-02 "Prefiero carruseles..." | `prefer_format: carousel` | Sí (advertencia) |
| G-01, G-02 | proyectos P-01 y P-02 | Sí |

B-01 y B-03 se dejaron sin parte estructurada a propósito: así se prueba que un límite que la máquina no puede comprobar nunca se da por cumplido en silencio.

Casos especiales incluidos a propósito en `posts.json`:

| Publicación | Caso | Para qué sirve |
|---|---|---|
| POST-001, 005, 009 | `follows` y/o `saves` en `null` | Probar que un faltante no se trata como 0. |
| POST-004, 011 | Historias con `reach`, `views`, `likes`, `shares` y `story_*` (sin `follows`, `comments` ni `saves`, que no aplican a historias). POST-011 tiene `shares: null`. | Probar qué métricas aplican a historias. |
| POST-008 | `follows: 0`, `shares: 0` | Ceros **reales**, medidos: deben contarse. |
| POST-009 | Métricas medidas 1 día después de publicar (el resto de imágenes, carruseles y reels, entre 6.6 y 7.0 días; historias, 1 día) | No es comparable con los demás reels; servirá en la Fase 4. |
| POST-012 | `metrics: null` | Publicación reciente, aún sin medir. |
| POST-007 | `is_collaboration: true` y curva de retención que sube del segundo 5 al 8 | Colaboración y repeticiones del reel. |
| POST-003, 006, 011 | Audiencia por género y/o país | Datos agregados de audiencia. |
| POST-004, 008 | Sin proyecto ni materiales | Publicaciones personales. |

Los números son inventados y **no permiten sacar ninguna conclusión** sobre qué funciona mejor.
