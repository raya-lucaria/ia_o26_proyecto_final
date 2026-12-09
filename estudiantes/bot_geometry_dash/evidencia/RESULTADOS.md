# Resultados experimentales

## Stereo Madness

El agente consiguió descubrir una trayectoria completa mediante exploración autónoma en una copia local del nivel.

La solución encontrada no equivale a una política neuronal capaz de completar consistentemente el nivel. Durante esta sesión no se aprobaron nuevas actualizaciones neuronales.

Evidencia: [Historial de intentos](resultados_stereo_madness.csv).

## Segundo nivel experimental

Durante el desarrollo se observaron mejoras progresivas mediante diferentes métodos de entrenamiento y exploración.

| Experimento | Mejor progreso |
|---|---:|
| Adaptive V3 | 35.91 % |
| Adaptive V4 | 49.24 % |

La versión V4 consiguió aprobar una actualización neuronal.

| Política | Antes de V4 | Después de la promoción |
|---|---:|---:|
| Neuronal | 6.03 % | 22.58 % |
| Híbrida | 10.52 % | 37.86 % y 49.24 % en dos pruebas |

La mejora de la política neuronal indica que parte del conocimiento adquirido mediante exploración pudo incorporarse a los pesos del modelo.

Sin embargo, estas evaluaciones corresponden al mismo nivel utilizado durante el entrenamiento y no permiten demostrar por sí solas generalización a niveles desconocidos.

Evidencia: [Resultados de Adaptive V4](resultados_adaptive_v4.csv).

## Versión final

Adaptive V4.2 incorpora correcciones para conservar experiencias, recuperar recorridos, detectar intervenciones pendientes y reducir la repetición de intentos improductivos.

Evidencia: [Resultados de Adaptive V4.2](resultados_adaptive_v42.csv).

## Interpretación

El proyecto distingue tres conceptos:

- Exploración: encontrar una secuencia de decisiones que permita avanzar.
- Aprendizaje: incorporar conocimientos a los parámetros de una política.
- Generalización: utilizar dichos conocimientos en niveles distintos de los empleados durante el entrenamiento.

La resolución de un nivel mediante exploración no se considera automáticamente una demostración de aprendizaje generalizado.