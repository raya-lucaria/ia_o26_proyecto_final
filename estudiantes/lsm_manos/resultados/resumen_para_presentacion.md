# Resumen automático para la presentación

Generado desde los JSON versionados de `resultados/`. Top-1 es la fracción de señas
cuya primera predicción coincide con la glosa. Cada bloque usa sus propias personas;
no se comparan directamente porcentajes de cohortes distintas.

| Etapa | Personas | Resultado | Interpretación |
|---|---|---:|---|
| P1, GRU sola | UAEMex 01–09 | 14.6 % | Validación por persona; línea base |
| P8, 3 GRU base | UAEMex 01–09 | 17.5 % | Comparador del ensamble |
| P8, ensamble completo | UAEMex 01–09 | 27.6 % | Selección exploratoria |
| P9, referencia P8 | UAEMex 07–09 | 21.1 % | Comparación en confirmación |
| P9, receta congelada | UAEMex 07–09 | 30.9 % | Confirmación, una vez |

P8: 23 comparaciones pareadas exploratorias; 0 con p < 0.05 tras Holm. La mejora observada no prueba por sí sola que cada paso sea significativo.

P4, piloto de cuatro glosas con p1 y p2: top-1 medio sin adaptación 83.3 %; con cinco ejemplos 96.7 %. No extrapolar a las 280 glosas.

«No sé» operativo: umbral 0.30; en la validación P5 calibrada respondió al 41.9 % y acertó el 55.4 % de lo respondido. Falta medirlo en vivo.

Prueba final UAEMex 10/11 y D1 18/20: **pendiente**. No se cargó ni ejecutó al crear este reporte.

![Comparaciones con las mismas personas](comparacion_modelos.svg)
