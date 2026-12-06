# Bitácora de COURTSIDE

## Registro de actividades y evidencias

| fecha | login | qué hice | evidencia |
|---|---|---|---|
| 2026-12-05 | Nayavvv | Experimenté con diferentes configuraciones de ratings Elo generales y por superficie para mejorar la predicción del ganador. | reports/winner_optimization.csv |
| 2026-12-05 | Nayavvv | Evalué diferentes hiperparámetros de Histogram Gradient Boosting para los circuitos ATP y WTA. | reports/winner_hyperparameters.csv |
| 2026-12-05 | Nayavvv | Comparé distintas ponderaciones de regresión logística y gradient boosting para seleccionar el ensamble definitivo. | reports/winner_ensemble.csv |
| 2026-12-05 | Nayavvv | Comparé configuraciones de regresión cuantílica considerando cobertura, amplitud e interval score. | reports/quantile_optimization.csv |
| 2026-12-05 | Nayavvv | Calibré los intervalos predictivos del 70% y 90% utilizando los datos de validación de 2024. | reports/final_interval_validation.csv |
| 2026-12-05 | Nayavvv | Evalué el predictor de victoria sobre partidos de 2025 y comparé su desempeño con los modelos de referencia. | reports/final_winner_test.csv |
| 2026-12-05 | Nayavvv | Evalué la cobertura, amplitud, error absoluto medio e interval score de las predicciones estadísticas. | reports/final_quantile_test.csv |
| 2026-12-05 | Nayavvv | Evalué la distribución de marcadores por sets para los diferentes circuitos y formatos de partido. | reports/final_score_test.csv |
| 2026-12-05 | Nayavvv | Analicé la calibración de las probabilidades de victoria sobre el conjunto de prueba. | reports/final_calibration_test.csv |

## Repositorio de desarrollo

El desarrollo original de COURTSIDE, incluyendo los
notebooks de experimentación, se encuentra en:

https://github.com/Nayavvv/courtside
