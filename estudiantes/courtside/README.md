# COURTSIDE — Tennis Predictive Analytics

COURTSIDE es una aplicación de inteligencia artificial
para la predicción probabilística de partidos de tenis
profesional de los circuitos ATP y WTA.

Proyecto final de Inteligencia Artificial O26 — ITAM.

## Objetivo

Estimar el comportamiento de un partido de tenis antes
de que comience, utilizando información histórica de los
jugadores, sus enfrentamientos estadísticos, la superficie
y el formato del encuentro.

El sistema busca comunicar la incertidumbre de las
predicciones mediante probabilidades e intervalos
predictivos, en lugar de proporcionar únicamente
estimaciones puntuales.

## Cómo correrlo

### Requisitos

- Docker.
- Docker Compose.
- Conexión a Internet durante la construcción inicial.

Desde la carpeta estudiantes/courtside, ejecutar:

    docker compose up --build

Abrir en el navegador:

http://localhost:8500

Los datos históricos, modelos entrenados y recursos
gráficos se descargan automáticamente durante la
construcción de la imagen.

No es necesario entrenar los modelos, instalar Python
manualmente ni configurar llaves de API.

Para detener la aplicación:

    docker compose down

## Funcionalidades

- Predicción de la probabilidad de victoria.
- Distribución de marcadores por sets.
- Distribución del número total de sets.
- Predicción de aces por jugador.
- Predicción de dobles faltas.
- Predicción de juegos ganados.
- Predicción del total de juegos.
- Predicción de la duración del encuentro.
- Intervalos predictivos nominales del 70% y 90%.
- Comparación de perfiles estadísticos de jugadores.
- Visualización de la evaluación de los modelos.

El usuario puede seleccionar el circuito, los jugadores,
la superficie, el formato del encuentro y el nivel
de cobertura de los intervalos.

## Datos

Se utilizaron registros históricos de partidos
profesionales de tenis recopilados por Jeff Sackmann.

El conjunto original comprende 62,056 partidos
entre 2015 y mayo de 2026.

Después de la limpieza y validación se conservaron
59,404 encuentros, equivalentes a 118,808 observaciones
desde la perspectiva individual de los jugadores.

Los modelos se desarrollaron de manera independiente
para ATP y WTA.

La información utilizada por la aplicación corresponde
a una fotografía histórica de los datos disponibles.
No se consulta información deportiva en tiempo real.

## Metodología

### Ingeniería de características

Se construyeron variables predictivas relacionadas con:

- Ranking y puntos de ranking.
- Edad y características físicas.
- Rendimiento histórico reciente.
- Estadísticas de servicio.
- Rendimiento por superficie.
- Historial competitivo.
- Ratings Elo generales y por superficie.

Se utilizaron ventanas históricas de partidos y una
separación temporal de 21 días basada en las fechas
de inicio de los torneos para reducir el riesgo de
incorporar información futura.

### Predicción del ganador

Se implementó un ensamble compuesto por regresión
logística y Histogram Gradient Boosting.

Las probabilidades de ambos jugadores se ajustan
simétricamente para mantener consistencia al
intercambiar su posición en la interfaz.

### Predicción de estadísticas

Se utilizaron modelos de regresión cuantílica
mediante Histogram Gradient Boosting.

Los cuantiles estimados corresponden a:

- 0.05
- 0.15
- 0.50
- 0.85
- 0.95

Estos permiten construir intervalos predictivos
nominales del 70% y 90%, además de una estimación
central basada en la mediana.

Se aplicaron ajustes de calibración utilizando
exclusivamente el conjunto de validación.

### Predicción de marcadores

Se utilizaron modelos de clasificación condicional
para estimar la distribución de marcadores por sets,
considerando el formato del partido y la probabilidad
de victoria de cada jugador.

## Evaluación

La separación de datos se realizó cronológicamente:

| Periodo | Uso |
|---|---|
| 2015-2016 | Inicialización de historiales |
| 2017-2023 | Entrenamiento |
| 2024 | Validación, optimización y calibración |
| 2025 | Evaluación independiente |
| 2026 | Actualización de perfiles históricos |

### Predicción del ganador

Resultados sobre el conjunto de prueba de 2025:

| Métrica | ATP | WTA |
|---|---:|---:|
| Partidos evaluados | 2710 | 2566 |
| Accuracy | 65.94% | 65.74% |
| ROC-AUC | 0.7206 | 0.7222 |
| Log Loss | 0.6136 | 0.6157 |
| Brier Score | 0.2134 | 0.2134 |

El modelo final supera los modelos de referencia
evaluados para la predicción del ganador.

### Intervalos predictivos

Se evaluaron 20 combinaciones de circuito,
variable objetivo y nivel de cobertura.

En 19 de las 20 combinaciones se alcanzó o superó
la cobertura nominal.

Las 20 combinaciones obtuvieron un mejor interval
score que su modelo histórico de referencia.

La cobertura observada del intervalo del 90%
para la duración de partidos ATP fue de 89.41%,
ligeramente inferior al objetivo nominal.

Los resultados completos se encuentran en reports/
y en la pestaña Model & methodology de la aplicación.

## Arquitectura

- Python 3.12.
- Pandas y NumPy para procesamiento de datos.
- Scikit-learn para aprendizaje automático.
- Joblib para serialización de modelos.
- Streamlit para la interfaz.
- Plotly para visualización interactiva.
- Docker y Docker Compose para distribución.

El sistema contiene 57 componentes predictivos
entrenados para los circuitos ATP y WTA.

## Estructura del proyecto

    courtside/
    ├── app.py
    ├── src/
    │   ├── profiles.py
    │   ├── features.py
    │   └── predict.py
    ├── scripts/
    │   └── download_resources.py
    ├── reports/
    ├── assets/
    ├── .streamlit/
    ├── Dockerfile
    ├── compose.yaml
    ├── requirements.txt
    ├── DATA_LICENSE.md
    ├── BITACORA.md
    └── proyecto.toml

## Reproducibilidad

Los recursos externos corresponden a una versión
específica del repositorio de desarrollo:

https://github.com/Nayavvv/courtside

Commit de referencia:

871e310e7f4eb38123afe85ce26964003536340f

El repositorio de desarrollo contiene los notebooks,
los modelos entrenados, los datos procesados y
los recursos gráficos utilizados.

La aplicación fue probada mediante Docker en ARM64
y mediante emulación AMD64 con Rosetta.

También se verificó la construcción y ejecución
desde una clonación limpia del repositorio personal.

## Limitaciones

- Las predicciones no garantizan resultados reales.
- La aplicación no incorpora lesiones recientes,
  condiciones meteorológicas ni información en vivo.
- La separación temporal utiliza fechas de inicio
  de torneos como aproximación.
- Algunas estadísticas históricas contienen valores
  faltantes.
- Los intervalos pueden ser amplios, particularmente
  para la duración de los partidos.
- La cobertura empírica puede diferir de la nominal.
- Las predicciones marginales no constituyen una
  simulación conjunta del partido.
- La predicción de marcadores ATP al mejor de cinco
  no supera todas las referencias históricas.
- La primera construcción requiere acceso a Internet.

COURTSIDE tiene fines académicos y analíticos.
No constituye un sistema de recomendaciones de apuestas.

## Licencias

El código se distribuye bajo licencia MIT.

Los datos históricos y sus adaptaciones conservan
la licencia CC BY-NC-SA 4.0.

Las fotografías conservan sus respectivas licencias
y atribuciones individuales.

Consultar DATA_LICENSE.md para más información.

## Autoría

Nayavvv

Inteligencia Artificial O26
Instituto Tecnológico Autónomo de México (ITAM)
2026

## Demo pública

https://courtside-tennis.streamlit.app/

La aplicación también puede ejecutarse localmente
mediante Docker Compose.
