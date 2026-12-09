# Bot para niveles lineales de Geometry Dash

Proyecto final de Inteligencia Artificial O26.

## Objetivo

Desarrollar un agente autónomo capaz de resolver niveles lineales de Geometry Dash mediante la combinación de modelos matemáticos, aprendizaje automático y exploración adaptativa.

El problema se plantea como un sistema dinámico discreto en el que las decisiones del agente modifican el estado del jugador. A partir de su posición, velocidad, gravedad, modo de juego y obstáculos cercanos, el agente determina si debe mantener o liberar el botón de salto.

## Integrantes

- franpt0510
- chenix1
- mnavbao

## Metodología

El desarrollo del proyecto se dividió en diferentes etapas:

1. Modelado matemático de la dinámica del juego y de las condiciones de colisión.
2. Generación de trayectorias mediante algoritmos de búsqueda de estados seguros.
3. Entrenamiento de políticas neuronales mediante Behavioral Cloning.
4. Experimentación con aprendizaje por refuerzo, PPO, DAgger y Double DQN.
5. Calibración de los modelos físicos a partir de observaciones del juego real.
6. Exploración adaptativa y refinamiento de las políticas mediante experiencias autónomas.

Las demostraciones empleadas para el aprendizaje se obtienen mediante algoritmos matemáticos o exploración autónoma, sin depender de partidas realizadas por jugadores humanos.

## Arquitectura

El sistema utiliza un puente local desarrollado en C++ mediante Geode. Este puente comunica Geometry Dash con Python a través de una conexión TCP local.

El agente recibe información sobre el jugador y los objetos cercanos. Las observaciones se procesan mediante políticas neuronales especializadas para cubo, nave y determinadas mecánicas adicionales.

La versión final, Adaptive V4.2, combina estas políticas con un controlador matemático y un algoritmo de exploración que conserva soluciones parciales, registra alternativas y evalúa candidatos antes de aprobar modificaciones en los pesos neuronales.

El agente utiliza información del estado interno del juego, por lo que no constituye un sistema de Computer Vision.

## Cómo correrlo

### Requisitos

- Windows de 64 bits.
- Python 3.12, correspondiente al entorno utilizado en los experimentos finales.
- Git.
- Geometry Dash 2.2091 para Windows.
- Geode compatible con la versión indicada.
- Mod GD RL Bridge compilado para el SDK Geode 6.1.0.
- Visual Studio con herramientas de C++ y Geode CLI, si se desea compilar el puente.

El entrenamiento puede ejecutarse en CPU; no requiere obligatoriamente una GPU NVIDIA.

### Instalación

Clonar el repositorio y entrar a la carpeta `estudiantes/bot_geometry_dash`.

Crear el entorno mediante `python -m venv .venv`.

Instalar las dependencias mediante:

`.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt`

El archivo de dependencias incluye el índice correspondiente a la distribución CPU de PyTorch.

### Modelos preentrenados

Los modelos y las experiencias de entrenamiento se distribuyen por separado debido a las restricciones de tamaño y almacenamiento del repositorio.

- Archivo: GD_final_models.zip
- Descarga: https://drive.google.com/file/d/1Yt8DGQEJ0a7AFotH6uIAgKay_y2sw3ZP/view?usp=sharing
- SHA256: 0512959EAFDE40859F2A825C64042A3C53BB314EBD6F59907A3CAB39DEBE3153

Extraer el archivo ZIP dentro de `estudiantes/bot_geometry_dash`, de forma que los archivos entrenados queden en la carpeta `modelos/`.

El checkpoint de referencia para la ejecución final es `live_v42_mixed_379a0b271622`.

### Configuración del puente

Compilar el código de `geode_bridge/` mediante `geode build`, con el SDK correspondiente configurado, o instalar una copia compatible del mod previamente compilado.

Configurar el mod en Geometry Dash:

| Parámetro | Valor |
|---|---|
| Enable Bridge | ON |
| Synchronous Step Mode | ON |
| Instant Auto-Restart | OFF |
| TCP Port | 5555 |
| Time Scale | 1.0 |
| Lookahead Range | 600 |
| Max Objects | 24 |

Todas las pruebas deben realizarse en copias locales de niveles y en un entorno offline.

### Entrenamiento

Abrir una copia local de un nivel compatible en Geometry Dash y ejecutar desde PowerShell:

`powershell -ExecutionPolicy Bypass -File .\train_portable.ps1 -Level "nivel_nuevo" -SourceId "live_v42_mixed_379a0b271622" -Minutes 90 -Attempts 300`

El parámetro Level identifica los archivos de salida. El parámetro SourceId identifica el modelo utilizado como punto de partida.

Para continuar el entrenamiento del mismo nivel, utilizar el identificador de la sesión anterior y agregar el parámetro `-Resume`.

Los resultados y modelos se almacenan en `modelos/`. Los registros de ejecución se almacenan en `datos/logs/`.

El entrenamiento puede detenerse mediante Ctrl + C. Se debe permitir que el programa termine su rutina de guardado antes de cerrar Geometry Dash.

### Evaluación

Para medir el rendimiento del agente sin entrenar ni reproducir las intervenciones almacenadas:

`powershell -ExecutionPolicy Bypass -File .\eval_portable.ps1 -Level "evaluacion" -SourceId "live_v42_mixed_379a0b271622" -Episodes 5`

### Pruebas

Ejecutar:

`powershell -ExecutionPolicy Bypass -File .\check_portable.ps1`

Las pruebas offline verifican los modelos matemáticos, las dependencias y componentes del protocolo. La conexión con Geometry Dash debe comprobarse adicionalmente mediante una evaluación real.

### Docker

Ejecutar `docker compose up --build` desde la carpeta del proyecto.

Docker ejecuta la demostración de los modelos matemáticos y la resolución de escenarios simulados. El entrenamiento en Geometry Dash requiere la aplicación nativa de Windows y se ejecuta fuera del contenedor.

## Resultados

Durante el desarrollo se obtuvo una solución completa para una copia local de Stereo Madness mediante exploración autónoma.

En un segundo nivel experimental, la versión Adaptive V4 presentó los siguientes resultados:

| Métrica | Resultado |
|---|---:|
| Política neuronal inicial | 6.03 % |
| Política híbrida inicial | 10.52 % |
| Política neuronal después de una promoción aprobada | 22.58 % |
| Mejor recorrido mediante exploración | 49.24 % |

Estos resultados corresponden a experimentos históricos y no implican que la política neuronal pueda completar consistentemente cualquier nivel.

Se distingue entre descubrir una trayectoria exitosa, incorporar conocimientos a los pesos neuronales y generalizar dichos conocimientos a niveles no utilizados durante el entrenamiento.

## Limitaciones

El agente final se concentra en cubo y nave, con soporte experimental para gravedad invertida y orbes.

Aunque el simulador matemático incluye otros modos y mecánicas, estos todavía no están completamente integrados en el entrenador del juego real.

La exploración puede estancarse y la aprobación de nuevos modelos no garantiza una mejora uniforme en todos los niveles.

## Uso responsable

El proyecto tiene fines académicos. No debe utilizarse para obtener completaciones oficiales, estadísticas, recompensas o posiciones en las clasificaciones del juego.

## Trabajo futuro

- Ampliar el soporte de modos de juego y mecánicas.
- Mejorar la calibración física.
- Reducir el costo de exploración en niveles largos.
- Evaluar la generalización con conjuntos independientes de niveles.
- Investigar métodos de percepción visual que permitan sustituir parte de la información proporcionada por el puente.