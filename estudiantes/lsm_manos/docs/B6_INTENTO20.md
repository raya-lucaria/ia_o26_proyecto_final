# B6: revisión de las parejas y del intento 20

Revisión del 2026-12-09 sobre los puntos originales de p1, sin añadir cuadros,
sin vaciar colas al terminar y sin modificar ninguna regla. No hay video ni
anotaciones humanas del inicio y fin de las señas. Los límites de abajo son
eventos del algoritmo y no se presentan como límites reales.

## Qué queda abierto en el intento 20

La pareja esperada es BUENOS-DIAS → ALTO. El candidato de ausencia sostenida
cierra dos segmentos y después abre un tercero:

| Evento del candidato | Cuadro (desde 1) | Tiempo desde el inicio |
|---|---:|---:|
| Primer inicio | 41 | 994 ms |
| Primer cierre, por máximo de 150 cuadros | 186 | 5,452 ms |
| Segundo inicio | 217 | 6,325 ms |
| Segundo cierre, por reposo | 302 | 8,643 ms |
| Tercer inicio: una sola detección consecutiva de mano | 311 | 8,864 ms |
| Fin del archivo | 322 | 9,136 ms |

Tras el cuadro 311 no hay detección de manos en los once cuadros restantes.
La ausencia comienza en el 312 y dura 247 ms hasta el final. El candidato
espera 200 ms antes de contar reposo: al acabar lleva dos cuadros contados de
los cinco requeridos. Faltan tres cuadros de reposo admitido, **si continuara**;
no existen en el archivo y no se inventan ni se estima su tiempo.

Por tanto, la cola abierta es un tercer segmento iniciado después del segundo
cierre. No significa que el segundo segmento jamás cerró. Tampoco demuestra
que la tercera detección sea falsa: podría ser un movimiento real o una
detección errónea. Los puntos solos no permiten distinguirlos.

La regla de producción también abre ese tercer segmento en el cuadro 311,
pero lo cierra en el 316 (8,987 ms), porque no espera los 200 ms. La comparación
con clasificación ya guardada en `b6_p1_ausencia_experimental_20261209.json`
produce BUENOS-DIAS en el primer cierre y «no sé» en el segundo; la cola no
se clasifica. Producción tiene cinco salidas en este intento, incluida COMER
en el último cierre. Tener dos salidas no demuestra que la segunda sea ALTO
ni que los límites de los segmentos coincidan con las señas reales.

## Las otras parejas

| Intento | Cierres producción | Cierres candidato | Pendiente candidato |
|---|---:|---:|---|
| 16 | 3 | 3 | No |
| 17 | 3 | 2 | No |
| 18 | 3 | 3 | No |
| 19 | 2 | 2 | Sí |
| 20 | 5 | 2 | Sí |

En el 19 ambas reglas ya tenían cola abierta. En 16 y 18 siguen tres cierres
para dos glosas esperadas. Hay inicios con una sola detección consecutiva de
mano también en otras parejas, pero la falta posterior de puntos puede ser
una pérdida del detector. No se eliminan esos inicios ni se selecciona una
regla más exigente con esta revisión para hacer pasar el criterio.

## Conclusión y siguiente comprobación

El aumento de abiertos 3→4 está localizado en una detección aislada cerca del
fin del intento 20, no en una ausencia de segundo cierre. Esto explica el
mecanismo, pero **no cambia el rechazo del candidato** ni cierra B6.

Para verificar límites reales se necesita una nueva observación con tiempos
anotados: registrar inicio y final de cada seña y el reposo entre ambas, con
manos y torso visibles. La página B6 ya pide dos segundos de reposo al principio
y al final. Si hay detecciones al acabar, anotarlas; no borrar intentos fallidos.
Una revisión observada o un video local con consentimiento puede dar esa
referencia, sin subir caras al repo. Después corresponde confirmar con otras
personas y la versión oficial congelada del modelo. No se han ejecutado las
personas reservadas ni entrenado ningún modelo en esta revisión.

## Reproducir

```bash
node herramientas/inspeccionar_b6.mjs \
  datos/evaluaciones/B6/b6_p1_2026-12-08T02-53-34.152Z.json \
  16 17 18 19 20 > resultados/b6_p1_parejas_inspeccion_20261209.json
```

El reporte guarda huellas de la captura y del código, todos los inicios y
cierres, y los últimos quince cuadros con el estado de ambas reglas. No lee
pesos ni vuelve a clasificar las señas. La prueba sintética verifica que una
cola de este tipo queda pendiente sin forzar su cierre y que los puntos de
entrada permanecen intactos.
