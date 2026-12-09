# Protocolo propuesto

## Preguntas separadas

1. **Sistemas congelados:** cada política conserva observaciones, acciones y
   frecuencia originales. Este análisis compara sistemas completos; no aísla
   el efecto del algoritmo.
2. **Capacidades portables comunes:** sólo políticas que aceptan
   `portable-v1` y las cinco acciones compartidas. Cambiar una frecuencia
   entrenada se etiqueta como prueba fuera de distribución. Una conclusión
   algorítmica definitiva exigiría reentrenamiento y queda fuera de este
   trabajo.
3. **Oráculos:** UCT y PUCT se informan aparte porque clonan estado interno y
   RNG. Nunca se presentan como estrategias transferibles.
4. **Capacidades extendidas:** Agente C se informa aparte porque usa observación
   completa y trece macroacciones.

## Piloto antes del benchmark

Usar exclusivamente semillas de depuración/desarrollo conocidas, nunca las
reservadas. Ejecutar por bloques completos:

- `scarce_food`, `scarce_drinks`, `container_shortage` y
  `combined_scarcity`;
- horizontes de 84 y 168 días;
- cadencia nativa para la comparación de sistemas;
- UCT/PUCT con el mismo número de simulaciones y profundidad;
- al menos WAIT y threshold en cada condición portable.

Elegir el horizonte antes de congelar la evaluación: si la mayoría de políticas
alcanza el límite, aumentar el horizonte o conservar escenarios no saturados.
No seleccionar modelos, umbrales ni semillas a partir del futuro benchmark
final.

## Congelación

Antes de seleccionar la nueva lista final:

- exigir preflight verde y smoke con el checkpoint real;
- congelar commits, blobs de fuente, SHA-256 de modelos, dependencias,
  escenarios, horizonte, cadencia y presupuestos;
- elegir las nuevas semillas mediante un procedimiento independiente y
  mantenerlas bloqueadas;
- crear un run nuevo; nunca añadir modelos a un manifiesto ya iniciado.

## Análisis

- supervivencia restringida y fracción censurada;
- mediana, media y diferencias pareadas por escenario/semilla;
- déficits de alimento e hidratación, además de su interpretación condicionada
  por el tiempo sobrevivido;
- producción, rechazos y órdenes pendientes;
- CPU, pared, RSS y transiciones de búsqueda;
- intervalos de confianza por remuestreo de bloques escenario/semilla cuando el
  número de semillas sea suficiente.

Un agregado con `paired_comparison_complete=false` no se usa para conclusiones
pareadas. Los resultados finales de grupos distintos no se combinan en una sola
clasificación.
