# Bitácora de Desarrollo - Bot Geometry Dash

## Bitácora de Reuniones y Revisiones

### 23 de Noviembre
- **Actividad:** Reunión inicial de alineación del equipo de desarrollo.
- **Detalles:** Definición de la temática del proyecto final. Evaluamos la viabilidad de modelar niveles lineales de Geometry Dash como un sistema dinámico discreto dado su carácter determinista.
- **Acuerdos:** Estructuramos la metodología en tres fases clave: análisis matemático de la simulación limpia, entrenamiento por imitación de la política óptima obtenida, y refinamiento mediante aprendizaje por refuerzo para acoplar las físicas e hitboxes reales.
- **Participantes:** @franpt0510, @chenix1 y @mnavbao.

## Registro de trabajo

| fecha | login | qué hice | evidencia |
|---|---|---|---|
| 2026-11-23 | mnavbao | Reunion inicial del equipo: definimos el tema y el enfoque en tres fases. | https://github.com/mnavbao/ia_o26_proyecto_final/blob/main/estudiantes/bot_geometry_dash/README.md |
| 2026-11-30 | mnavbao | Modelo matematico del cubo (dinamica, obstaculos, recursion hacia atras) y primer codigo. | https://github.com/mnavbao/ia_o26_proyecto_final/blob/main/estudiantes/bot_geometry_dash/gd_cubo.py |
| 2026-11-30 | mnavbao | Pads y orbes en el cubo, con un estado ampliado (pulsacion nueva y orbes usados). | https://github.com/mnavbao/ia_o26_proyecto_final/blob/main/estudiantes/bot_geometry_dash/gd_cubo.py |
| 2026-12-02 | mnavbao | Orbes y pads de gravedad (azul y verde) y modo nave; modulo de modos y subida a GitHub. | https://github.com/mnavbao/ia_o26_proyecto_final/blob/main/estudiantes/bot_geometry_dash/gd_modos.py |
| 2026-12-02 | mnavbao | Todos los modos (bola, ovni, onda, robot, araña), portales de gravedad y tamaño; pruebas y subida a GitHub. | https://github.com/mnavbao/ia_o26_proyecto_final/blob/main/estudiantes/bot_geometry_dash/gd_modos.py |
| 2026-12-07 | mnavbao | Objetos nuevos en el modelo: sierras, objetos moviles, rampas, modo dual y portales de teletransporte; plan para leer niveles nuevos y calibrar la fisica. | https://github.com/mnavbao/ia_o26_proyecto_final/blob/main/estudiantes/bot_geometry_dash/gd_niveles.py |
| 2026-12-07 | mnavbao | Orbes de dash, negro y de araña, pads de araña, altura variable del tunel y objetos que se mueven en horizontal; 60 pruebas con mutaciones. | https://github.com/mnavbao/ia_o26_proyecto_final/blob/main/estudiantes/bot_geometry_dash/test_gd_modos.py |

| 2026-12-09 | franpt0510 | Experimentación con exploración adaptativa y recuperación de trayectorias en un segundo nivel. Se alcanzó el 49.24 % mediante búsqueda autónoma. | evidencia/resultados_adaptive_v4.csv |
| 2026-12-09 | franpt0510 | Evaluación de candidatos neuronales y aprobación de una actualización que aumentó el progreso neuronal del 6.03 % al 22.58 %. | evidencia/resultados_adaptive_v4.csv |
| 2026-12-09 | franpt0510 | Corrección del estancamiento de la búsqueda, conservación de experiencias y desarrollo de Adaptive V4.2. | train_live_adaptive_v42.py |
| 2026-12-09 | franpt0510 | Preparación de lanzadores portátiles de entrenamiento, evaluación y verificación de dependencias. | train_portable.ps1 |