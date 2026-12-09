# B6: comparación reproducible con cámara

## Modelo identificado

El archivo local `modelos/palabras.json` tiene SHA-256
`70eae6361b4dde1a4528e0cd545726af32537baeca1d9ed322305c82d98ee1a1`:
P9 compacto público con umbral 0.30, según LEEME 2.2. No es un modelo
reentrenado con las tandas recientes de p1. La adaptación del navegador tampoco
se usa en esta prueba: se clasifica fuera de la página con pesos fijos.

## Captura

1. Con el servidor local encendido, abrir `http://localhost:8000/web/b6.html`.
2. Usar p1, buena luz y manos y torso visibles. Encender la cámara.
3. Iniciar cada intento con el botón. Mantener dos segundos de reposo, hacer
   la seña indicada y volver dos segundos al reposo antes de terminar el intento.
4. La lista fija pide BUENOS-DIAS, GORDO y ALTO, cinco veces cada una. Después
   pide cinco parejas BUENOS-DIAS → ALTO, con una pausa natural y manos abajo
   entre ambas. Conservar cada intento, salga como salga.
5. Descargar al completar los 20 intentos y guardar en `datos/evaluaciones/`.
   Se puede descargar una tanda parcial, pero no cuenta como protocolo completo.

Se guardan puntos de cuerpo/manos, recortes, aspecto y tiempos de captura; no
video. La extracción busca recortes con estado fuera de seña para no favorecer
una de las dos reglas. Esto aísla la comparación de cortes sobre puntos iguales;
no reproduce las decisiones de recortes dependientes del estado de cada regla.
P4 sigue reservada. Este formato de diagnóstico no se importa al entrenamiento.

## Reproducción

Desde `estudiantes/lsm_manos`, ejecutar con el nombre exacto descargado:

```sh
node herramientas/comparar_b6.mjs datos/evaluaciones/b6_p1_FECHA.json
```

El resultado muestra por intento ambas secuencias de salidas, los tiempos de
cierre, la diferencia respecto al número de señas esperadas y si quedó una
seña abierta. Incluye SHA-256 del modelo y de la captura. La regla anterior
corresponde a `67b9022^`: inicio fuerte 0.5, bajada 1.25 y cierre de cuatro
cuadros; la actual usa los parámetros del código de la rama evaluada.

## Regla fijada antes de la captura

Para comprobar la integración en p1, exigir los 20 intentos completos sin errores
de captura. Comparar en cada regla: intentos individuales sin salida, salidas
extra por intento individual, parejas con cantidad distinta de dos y señas
abiertas al terminar. La actual debe reducir la suma de esos errores, sin
aumentar los individuales sin salida ni las parejas con cantidad incorrecta.
En reconocimiento, contar coincidencia exacta de toda la secuencia de glosas
con la referencia (un «no sé» falla); la actual no debe acertar menos intentos.
Reportar ambos valores incluso si no pasa; no cambiar umbrales con esta tanda.

Un resultado con dos salidas para una pareja no demuestra por sí solo cortes
correctos: una omisión y una fragmentación pueden compensarse. Por eso estos
conteos son una comprobación de integración, y no deben etiquetarse como
medición definitiva de fusiones ni cerrar B6 automáticamente. Si los conteos
son favorables, revisar los límites con anotaciones temporales independientes
y completar la validación con más personas antes de afirmar generalización.

Los 15 registros manuales previos de p1 se conservan como diagnóstico: 0/15
primeras predicciones correctas, cinco «no sé» y posibles fragmentaciones
anotadas en cuatro intentos. El primero tenía adaptación previa. No contienen
los puntos necesarios para esta comparación y no se mezclan con la tanda nueva.

## Resultado de la captura de p1 (7 de diciembre, hora de México)

Archivo `b6_p1_2026-12-08T02-53-34.152Z.json`: la fecha del nombre es UTC.
Se conservó íntegro en `datos/evaluaciones/`, fuera de Git. Contiene los 20
intentos previstos y cero errores de captura registrados. La huella y las salidas
por intento están en `resultados/b6_camara_p1_20261207.json`.

| Medida | Anterior | Actual |
|---|---:|---:|
| Individuales sin salida | 0 | 0 |
| Salidas extra en los 15 individuales | 28 | 25 |
| Parejas con cantidad distinta de dos (de 5) | 4 | 4 |
| Intentos con seña abierta al terminar | 3 | 3 |
| Suma de errores fijada en el protocolo | 35 | 32 |
| Secuencias de glosas completamente correctas (de 20) | 0 | 0 |
| Total de salidas (25 señas esperadas) | 63 | 57 |

Pasa el criterio de conteos de esta comprobación: baja la suma y no empeoran
omisiones, parejas ni coincidencia exacta. No implica buen reconocimiento: no
hay ningún intento con toda su secuencia correcta y persisten salidas extra.
Los intentos 7, 13 y 19 terminan con una seña abierta en ambas reglas. Esto
puede incluir actividad espuria o reposo insuficiente; no se descartan ni se
asume su causa a partir del conteo. Tampoco se llama «fusión» a una diferencia
de cantidad sin revisar límites independientes.

B6 sigue abierta: falta anotar límites temporales de referencia y revisar los
fallos sobre estos puntos, además de evaluar otras personas. Esta tanda ya es
evidencia exploratoria usada; no reutilizarla como confirmación independiente
si se ajusta la regla a partir de sus fallos.

## Diagnóstico temporal de la misma captura

`herramientas/diagnosticar_b6.mjs` reproduce el marco de 90 cuadros, el respaldo
de hombros y los cortes, sin clasificar ni entrenar. El resultado versionado es
`resultados/b6_diagnostico_p1_20261207.json`; sus tiempos son segundos relativos
al primer cuadro de cada intento. La captura está en `datos/evaluaciones/B6/`.

| Motivo observado | Anterior | Actual |
|---|---:|---:|
| Cortes totales | 63 | 57 |
| Cortes por máximo de 150 cuadros | 6 | 6 |
| Cierres cuyos últimos cuadros no tienen ninguna mano detectada | 56 | 49 |
| Cierres con manos detectadas abajo en todos los cuadros de cierre | 0 | 0 |

Los dos motivos de cierre por reposo de la tabla no cubren las ventanas mixtas.
En la actual quedan dos cierres mixtos, además de los seis por máximo. «Sin
manos» describe los puntos del detector, no demuestra una falla del detector:
las manos también pueden haberse bajado fuera del encuadre.

Los cinco intentos BUENOS-DIAS y la última pareja tienen un corte por máximo.
El tiempo desde el inicio detectado hasta ese corte va de 3.603 a 4.458 s:
el límite usa cuadros, no segundos, e incluye el margen previo. Tras ese corte,
el código actual puede volver a iniciar aunque la mano siga arriba. B11 aborda
ese reinicio, pero estaba pendiente de integración al producir esta captura.
Es una causa mecánica identificada que conviene comprobar sobre esta misma
entrada antes de pedir nuevas grabaciones. No prueba que explique cada salida extra.

Los intentos 8, 9, 11 y 12 tienen una sola salida con ambas reglas. GORDO da
«no sé» o MOTO; ALTO da «no sé» o AVION. Aquí la cantidad de cortes coincide
con la referencia, pero el reconocimiento sigue fallando. No se puede aislar
la calidad del clip sin límites temporales independientes.

Siguiente paso: contrastar B11 sobre esta captura como diagnóstico exploratorio
y medir por separado el modelo con CICESE cuando esté publicado. Conservar este
resultado P9 como referencia; ni el cambio de modelo ni el ajuste con esta tanda
constituyen una confirmación nueva ni cierran B6.

## Comprobación de B11 sin una captura adicional

Se reprodujo el mismo archivo, con el mismo modelo P9 público y sin adaptación,
usando `web/segmentador.js` de B11, commit
`c87828db5997eee0ff8706e19e8bed252d973fe5` (PR #64). El cuarto argumento
opcional del comparador permite cargar ese módulo desde una copia aislada;
no se reemplazó el segmentador de la página local.

```sh
git show c87828db5997eee0ff8706e19e8bed252d973fe5:estudiantes/lsm_manos/web/segmentador.js > /private/tmp/segmentador-b11.mjs
node herramientas/comparar_b6.mjs datos/evaluaciones/B6/b6_p1_2026-12-08T02-53-34.152Z.json modelos/palabras.json /private/tmp/segmentador-b11.mjs
```

Resultados en `resultados/b6_camara_p1_b11_20261207.json`, columna `actual`:

| Medida | Actual sin B11 | Actual con B11 |
|---|---:|---:|
| Salidas extra individuales | 25 | 20 |
| Individuales sin salida | 0 | 0 |
| Parejas con cantidad incorrecta | 4 | 4 |
| Intentos con seña abierta al terminar | 3 | 3 |
| Costo de conteos | 32 | 27 |
| Secuencias totalmente correctas | 0/20 | 0/20 |
| Total de salidas | 57 | 51 |

La mejora de B11 se verifica en esta captura; persisten cortes y confusiones.

Desde el 2026-12-09, B11 está en main (PR #64). La columna «actual» de
`resultados/b6_diagnostico_p1_20261207.json` y de `b6_camara_p1_20261207.json` es el
segmentador de antes de B11; el segmentador de la página es el de `b6_camara_p1_b11_20261207.json`.
No permite afirmar que B6 esté cerrada ni reemplaza la revisión por un compañero
del PR #64. Esta misma tanda no servirá como confirmación de futuras reglas.

La comparación con CICESE queda preparada con el argumento de modelo del mismo
comando. Antes de ejecutarla debe verificarse SHA-256
`26e80bdb414cd0d00eac14eab317909ed4904536e687f6cda5dd7cc5e00bd29e`,
según `resultados/n16_modelo_pagina.json` del PR #72. En la consulta al cierre de
este avance, la demo pública seguía devolviendo `70eae6361b4dde1a…` y la carpeta
de modelos del Drive contenía un `palabras.json` antiguo de 24,611,714 bytes.
No se sustituyen los pesos ni se atribuyen resultados a CICESE sin el archivo correcto.

Para la siguiente captura independiente, congelar antes modelo, segmentador y
sus huellas, conservar las mismas medidas y registrar referencias temporales
de inicio/fin independientes de los cortes automáticos. Evaluar también otras
personas y mantener fuera p4 y UAEMex-10/11, reservadas para B1. Las referencias
no deben obtenerse copiando los cortes del algoritmo. La fecha UTC del nombre
de la captura no cambia la fecha local de realización (7 de diciembre).

## Revisión B6 del 9 de diciembre con main y receta CICESE

La referencia se volvió a ejecutar sobre la misma captura y con el segmentador
de `main` en `0ffd746`, que ya incluye B11. Está en
`resultados/b6_p1_p9_actual_20261209.json`; el resumen ahora se calcula en el
comparador y el reporte guarda las huellas de `en_vivo.js`, `secuencias.js` y
`gru.js`, además del modelo, el segmentador y los puntos de entrada.

La revisión B9 detectó que el modelo público sigue siendo el P9 anterior,
aunque `main` espera N16. En el Drive consultado tampoco se encontró el nuevo
archivo. Por ello se reconstruyó la receta N16 con el exportador, los cuatro
NPZ oficiales verificados y la calibración P5 con CICESE. No se añadió
`--propios` ni se ejecutó la prueba final. El exportador excluye las personas
reservadas antes de entrenar.

**La reconstrucción no reproduce el artefacto N16 esperado.** Tiene SHA-256
`a8ba0aec917c61d078e1d014e36aed3addaff80f0f9471f6554c2368c56fefb5`
y 6,371,783 bytes; la referencia de Nadia tiene `82e90217ee2b7b3c…` y
6,371,828 bytes. No se ha determinado la causa ni demostrado equivalencia
numérica. Su procedencia está en `resultados/b6_reconstruccion_cicese_20261209.json`.
Se conserva fuera de Git en `datos/b6_receta_cicese/palabras.json` y no se puso
en `modelos/palabras.json` ni se publicó.

La comparación exploratoria de esta reconstrucción está en
`resultados/b6_p1_cicese_reconstruido_20261209.json`. No es una verificación del
archivo N16 que se espera publicar, ni debe citarse como su resultado oficial.

| Medida, parámetros actuales con B11 | P9 anterior | Receta CICESE reconstruida |
|---|---:|---:|
| Individuales sin salida | 0 | 0 |
| Salidas extra individuales | 20 | 20 |
| Parejas con cantidad incorrecta | 4/5 | 4/5 |
| Intentos con seña abierta al terminar | 3 | 3 |
| Costo de conteos | 27 | 27 |
| Secuencias totalmente correctas | 0/20 | 0/20 |
| Total de salidas | 51 | 51 |

Los tiempos y cantidades de corte no cambian al cambiar los pesos del
clasificador, porque la segmentación depende de los puntos y de su regla.
Las palabras predichas sí cambian, pero no aparece una secuencia completa
correcta. El umbral efectivo en la página es 0.3 en ambas corridas: N16 guarda
0 en el archivo y `TraductorEnVivo` usa el respaldo 0.3.

**B6 sigue abierta.** Para completar la comparación del artefacto N16 se
necesita el archivo de Nadia con la huella correcta o una comprobación que
explique la diferencia de reconstrucción. Después faltan la evaluación de
límites temporales independientes, la integración de cámara y otras personas.
Esta captura ya es diagnóstico de desarrollo; no volver a llamarla confirmación
independiente ni cambiar el umbral para mejorar sus resultados.

## Candidato temporal del 2026-12-09

`web/segmentador_tiempo.js` ensaya un máximo de 5,000 ms desde el inicio
detectado, en vez del máximo de 150 cuadros. Se eligió esa duración como
equivalencia de cinco segundos a 30 cuadros/s, sin barrer parámetros en la
captura. Exige tiempos finitos estrictamente crecientes y mantiene el reposo
obligatorio de B11. Las pruebas sintéticas cubren 15, 30 y 60 cuadros/s.
La página sigue usando el máximo de 150 cuadros; no importa este candidato.

```bash
node herramientas/comparar_b6.mjs \
  datos/evaluaciones/B6/b6_p1_2026-12-08T02-53-34.152Z.json \
  modelos/palabras.json web/segmentador_tiempo.js \
  > resultados/b6_p1_tiempo_experimental_20261209.json
```

Con el P9 local, la columna `actual` da 20 extras individuales, cuatro parejas
con cantidad incorrecta, tres intentos abiertos, costo 27, 51 salidas y cero
secuencias exactas: los mismos conteos que la referencia P9 con B11.
Cambian algunos tiempos de salida, pero no hay mejora demostrada; no se adopta.
En este reporte `anterior` significa los parámetros anteriores aplicados a la
misma clase temporal, no el código histórico completo. Se guardan las huellas
del módulo experimental y de su implementación base para poder reproducirlo.

## Ensayos de ausencia del 2026-12-09

Se fijaron por separado `B6_POSE_PROTOCOLO.md` y `B6_AUSENCIA_PROTOCOLO.md`
antes de medir cada candidato. Ambos usan P9 local, los mismos puntos y la
columna `actual` del comparador; no entrenan ni usan las personas reservadas.
Los módulos `segmentador_pose.js` y `segmentador_ausencia.js` no se importan
desde la página de producción. No se barrieron valores para escoger el mejor.

| Conteo | Producción con B11 | Veto con Pose | Ausencia sostenida 200 ms |
|---|---:|---:|---:|
| Individuales sin salida | 0 | 0 | 0 |
| Extras individuales | 20 | 20 | 9 |
| Parejas con cantidad incorrecta | 4 | 4 | 2 |
| Intentos abiertos al acabar | 3 | 3 | 4 |
| Costo de conteos | 27 | 27 | 15 |
| Secuencias exactas | 0/20 | 0/20 | 0/20 |
| Salidas totales | 51 | 51 | 36 |

El veto de Pose solo intervino en 22 cuadros y no cambia los conteos.
La espera de ausencia reduce 11 extras y dos parejas incorrectas, pero añade
un intento abierto (el 20, BUENOS-DIAS → ALTO). Por eso **no pasa** la regla
fijada, aunque baja el costo. No se permite quitar ese intento, prolongarlo
artificialmente, vaciar la seña al terminar la captura ni cambiar el criterio
después de ver el resultado. La cantidad correcta no distingue por sí sola
una omisión de una fusión; no se afirma que estos sean límites correctos.

Los diagnósticos con tiempos están en
`resultados/b6_p1_pose_diagnostico_20261209.json` y
`resultados/b6_p1_ausencia_diagnostico_20261209.json`; los reportes completos
con predicciones son `b6_p1_pose_experimental_20261209.json` y
`b6_p1_ausencia_experimental_20261209.json` en `resultados/`.
Para reproducir, sustituir el módulo en los comandos anteriores:

```bash
node herramientas/diagnosticar_b6.mjs \
  datos/evaluaciones/B6/b6_p1_2026-12-08T02-53-34.152Z.json web/segmentador_ausencia.js
node herramientas/resumir_ensayos_b6.mjs \
  resultados/b6_p1_p9_actual_20261209.json \
  resultados/b6_p1_pose_experimental_20261209.json \
  resultados/b6_p1_ausencia_experimental_20261209.json \
  > resultados/b6_ensayos_p1_20261209.json
```

El resumen rechaza modelos o capturas diferentes y conserva las razones de
rechazo. Estos ensayos son desarrollo, no confirmación independiente.
Antes de otra decisión hacen falta límites reales anotados, especialmente
para el intento 20 y los reposos entre las parejas. Una captura con manos y
torso visibles, reposo al principio y al final y tiempos anotados permitiría
separar pérdidas de detección, falsos inicios y fusiones. Repetir después con
otras personas y el modelo oficial congelado. B6 sigue abierta.

Revisión posterior del intento 20: el segundo segmento sí cerró; una detección
de mano de un solo cuadro abrió un tercero a 272 ms del final del archivo.
El candidato acabó con dos de los cinco cuadros de reposo contados. El detalle
de las cinco parejas y los límites de esta conclusión están en
`B6_INTENTO20.md`, con evidencia en `resultados/b6_p1_parejas_inspeccion_20261209.json`.
No se cambia el criterio ni se adopta el candidato por esta explicación.

Para la siguiente captura, `web/b6.html` ya permite marcas humanas de inicio y
fin por otra persona y conserva las anulaciones. `B6_OBSERVADOR.md` describe
el flujo y el revisor de calidad sin modelo. No se añaden marcas retrospectivas
a las capturas existentes ni se cierra B6 con esta herramienta.

## Cierre de B6 como mejora parcial (2026-12-09)

Por tiempo, la captura observada de `B6_OBSERVADOR.md` no se hará antes de la
entrega. B6 se **cierra como mejora parcial**: lo que hay se reporta tal como
está, sin convertirlo en una confirmación que no se hizo.

**Lo que queda adoptado.** La regla del 2026-12-02 (`subir: 1.1`, inicio fuerte
0.6, `bajar: 1.15` y cierre de cinco cuadros), elegida con UAEMex 01–04 y
comprobada sin reajuste en 05–06: el costo estructural bajó 180 → 154 y 105 → 88,
y las fusiones 30 → 28 y 8 → 6. Además, B11: tras un corte por máximo hay que
esperar el reposo antes de aceptar otra seña. Ambas están en `web/segmentador.js`.
En la captura p1 del 7 de diciembre, la regla actual bajó el costo de conteos
35 → 32 frente a la anterior. Las dos reglas dieron 0/20 secuencias exactas.

**Lo que se probó y no se adopta.** Cada idea se fijó antes de medirla y
ninguna pasó su regla previa: el máximo temporal de cinco segundos, el veto de
reposo con Pose y la ausencia sostenida de 200 ms. Esta última bajó los extras
de 20 a 9, pero dejó un intento abierto más. Sus módulos no se cargan en la página.

**Lo que no se comprobó (límites que hay que declarar).**

- No hay límites de inicio y fin observados por una persona en ninguna captura
  con cámara. Por eso no se puede separar una omisión de una fusión, ni decir si
  la detección de un cuadro del intento 20 fue un gesto real o un falso positivo.
- La única captura con cámara es de una persona (p1), ya usada para desarrollar.
  No hay otras personas ni confirmación independiente.
- No se hizo la corrida de cámara falsa de Chrome con la regla actual sobre
  01–06 que pedía el criterio del README, ni se midió el efecto de la regla
  actual en el reconocimiento con cámara. La simulación en vivo
  (`resultados/simulacion_vivo.json`) es de antes de esta regla.
- Las comparaciones con cámara usaron el modelo P9. No se repitieron con N25:
  el segmentador no depende de los pesos, pero las predicciones sí.

**Qué significa para el resto.** La página no cambia: sigue con la regla actual
y B11. B6 ya no bloquea congelar el modelo ni la prueba final (B1). Su
resultado no se usa para elegir el modelo ni el umbral. Si alguien retoma el
trabajo, el siguiente paso es el de `B6_OBSERVADOR.md`: una captura con
observador, otras personas y el modelo congelado, con la regla fijada antes.
