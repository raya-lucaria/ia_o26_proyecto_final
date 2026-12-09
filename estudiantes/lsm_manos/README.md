# Manos que hablan: traductor LSM ⇄ español con redes hechas desde cero

**Prueba final (B1, corrida una sola vez el 2026-12-09 con el modelo N25 publicado, huella
`63bfee09`):** top-1 de palabras **0.454** en UAEMex 10 (163 señas; IC 95 % 0.38–0.53),
**0.430** en UAEMex 11 (86; 0.33–0.54) y **0.636** en la webcam de p4 (55 señas, 11 glosas;
0.50–0.75); el azar es 0.004. Letras de D1, personas 18 y 20: exactitud **0.955** y **0.932**.
Los intervalos de Wilson son por seña y solo descriptivos: las señas de una misma persona no
son independientes. Con esas personas no se eligió nada; N7 se descartó antes de correrla.
([resultado](resultados/b1_prueba_final.json))

Avance del 2026-12-09: B3 incorpora trazabilidad del modelo y de la adaptación
en las pruebas manuales; el piloto disponible sigue incompleto
([auditoría](docs/B3_TRAZABILIDAD.md)). En B6 se ensayó un máximo temporal
de cinco segundos y un veto de reposo con Pose: no mejoraron los conteos.
Esperar 200 ms de ausencia baja los extras de 20 a 9, pero aumenta los
intentos abiertos de 3 a 4; tampoco pasa la regla y queda experimental
([evidencia](docs/B6_CAMARA.md)). B3 se cerró como mejora parcial: el «no sé» de N25
(umbral 0.3) se midió fuera de línea y en la prueba final, pero no en vivo con personas
([cierre y límites](docs/B3_TRAZABILIDAD.md#cierre-de-b3-como-mejora-parcial-2026-12-09)). B6 se cerró como mejora
parcial: queda la regla del 2 de diciembre con B11 y no hay límites observados
por una persona, ni otras personas, ni la corrida de cámara falsa de Chrome
([cierre y límites](docs/B6_CAMARA.md#cierre-de-b6-como-mejora-parcial-2026-12-09)).
La [captura observada de B6](docs/B6_OBSERVADOR.md) queda lista para quien la retome.

Un traductor bidireccional entre la Lengua de Señas Mexicana (LSM) y el español que corre
completo en el navegador:

- **Señas → texto (y voz):** la cámara ve a la persona señar. MediaPipe saca los puntos del
  cuerpo y de las dos manos, y un **ensamble de redes recurrentes (GRU) y convolucionales
  temporales escritas desde cero en NumPy** reconoce palabras de un vocabulario de 280 glosas. Con la casilla «Deletrear» marcada, la red
  densa de la unidad 10 reconoce las letras cuando la mano se queda quieta (apagada, toda seña va
  a la red de palabras: en 650 señas de palabra grabadas con webcam, la regla de deletreo sacaba
  letras falsas en 57.5 % de ellas; `resultados/letras_falsas_webcam.json`). La frase sale como subtítulo y se puede leer en voz alta.
- **Voz → señas:** la persona habla (o escribe) en español, el texto se convierte en glosas y
  un **avatar 3D** las seña con movimientos tomados de grabaciones reales. Las palabras que no
  conoce las deletrea. En 20 frases cotidianas que no se usaron para ajustar nada, el 51.9 % de las
  palabras sale con su seña correcta; casi todas las demás se deletrean y 4 salen con otra seña (antes de N9, 44.4 %;
  `resultados/cobertura_voz.json`, con la transcripción perfecta: no mide el reconocimiento de voz).

**Qué no es:** la LSM tiene su propia gramática (orden, uso del espacio, expresión facial).
Este sistema trabaja palabra por palabra (glosas) con un vocabulario limitado; no es una
traducción gramatical completa, y la página lo dice.

**Tarjeta del modelo:** [`docs/TARJETA_MODELO.md`](docs/TARJETA_MODELO.md) junta en un solo lugar para qué sirve y
para qué no, con qué datos y licencias se entrenó, cuántas personas, cada métrica con su json, sus límites y la
privacidad.

Además de reconocer, el sistema ataca el problema de fondo que medimos: **la exactitud cae con
personas que el modelo no vio.**
1. **Se adapta a quien lo usa.** Cuando la persona corrige una palabra, la página reentrena en
   el navegador la capa de salida del ensamble (matrices V y c) con descenso de gradiente.
   P4 en Python todavía es un piloto de una sola GRU con cuatro glosas; no mide esa adaptación
   del ensamble que usa la página.
2. **Dice «no sé».** En lugar de inventar una palabra, ofrece sus 3 mejores opciones. El umbral
   operativo es 0.30, elegido de la curva de validación por persona de P5 y guardado también en
   `modelos/palabras.json` al recalibrar con `resultados/p5_no_se_pagina.json`. Se eligió con
   datos de las mismas personas 01–09 usadas durante el desarrollo, así que su cobertura y
   exactitud no son una confirmación independiente ni una promesa para una cámara nueva.
   Desde N16 la página usa el mismo ensamble entrenado también con el CICESE. P5 se volvió a
   correr con esa receta (`resultados/p5_no_se_pagina_cicese.json`): la temperatura sale igual
   (1.22) y, como en u = 0.3 responde al 39.9 % (la regla pide 40 %), la regla da umbral 0 y la
   página usa su 0.3 de respaldo (`web/en_vivo.js`). En la página no cambia nada.
   Desde N25 la red entrena con la receta A que eligió P18 (también las 13 sesiones de p1 y p2 y los
   canales A, B y C) más p5–p9, que validaron P18: ya elegida la receta, el modelo final se reentrena
   con entrenamiento + validación (el corpus22 no, por su licencia). Su P5, con la misma receta
   (`resultados/p5_no_se_pagina_a.json`), da temperatura 1.15 y ahora sí umbral 0.3: en u = 0.3
   responde al 41.6 % y acierta el 56.7 % (personas 01–09 de UAEMex dejando una fuera).

> Estado: entrega (2026-12-09). Los números de este README salen de `resultados/*.json`. La demo pública
> sirve el código, el avatar y el modelo de palabras de esta entrega: N25, la receta A de P18 reentrenada
> también con p5–p9 (huella `63bfee09`; `make revisar-demo` verifica los 13 archivos). Con ese modelo se
> abrió la prueba final (B1) una sola vez: el resultado está al principio de este README y en
> [`resultados/b1_prueba_final.json`](resultados/b1_prueba_final.json).

## Cómo correrlo

Pruebas (Python 3.12+ y Node 20+):

```bash
make entorno     # crea .venv con numpy, pytest y las herramientas de comprobación
make pruebas     # gradientes contra diferencias finitas, paridad Python–JavaScript, etc.
make modelos     # descarga los cinco archivos de la demo y verifica tamaño y prefijo SHA-256
make resumen     # genera tabla Markdown y gráfica SVG desde resultados/*.json
```

Datos y modelos (no se suben al repo; `datos/` y `modelos/` están ignorados). Detalle en
[`docs/DATOS.md`](docs/DATOS.md):

```bash
export PYTHONPATH=src
# 1. Palabras: UAEMex (1.9 GB, CC BY 4.0) e ITESO-MX-100 (10.7 GB, CC BY 4.0)
.venv/bin/python -m lsm.palabras.descargar uaemex datos/crudos/uaemex --zip
.venv/bin/python -m lsm.palabras.descargar iteso datos/crudos/iteso
# 2. Puntos de cada seña (solo puntos: las fotos y videos se quedan locales)
.venv/bin/python -m lsm.palabras.extraer uaemex datos/crudos/uaemex datos/secuencias_uaemex.npz
.venv/bin/python -m lsm.palabras.extraer iteso datos/crudos/iteso datos/secuencias_iteso.npz
#    y la extracción de UAEMex que busca en recortes las manos que faltan (el modelo usa las dos)
.venv/bin/python -m lsm.palabras.extraer uaemex datos/crudos/uaemex datos/secuencias_uaemex_recortes.npz --recortes
# 3. Modelos para la página (P5 calibra el «no sé» del ensamble de palabras; tarda unas horas)
.venv/bin/python -m lsm.palabras.experimentos.p5_no_se datos/secuencias_uaemex.npz \
    --recortes datos/secuencias_uaemex_recortes.npz --iteso datos/secuencias_iteso.npz \
    --modelo pagina --salida resultados/p5_no_se_pagina.json
# (el CICESE, N16: bajarlo y extraerlo como dice docs/DATOS.md, P4 → datos/secuencias_cicese.npz;
#  el modelo de la página usa el P5 de su misma receta, con el CICESE: docs/P5_CICESE_INSTRUCCIONES.md)
.venv/bin/python -m lsm.palabras.experimentos.p5_no_se datos/secuencias_uaemex.npz \
    --recortes datos/secuencias_uaemex_recortes.npz --iteso datos/secuencias_iteso.npz \
    --cicese datos/secuencias_cicese.npz --modelo pagina --salida resultados/p5_no_se_pagina_cicese.json
.venv/bin/python -m lsm.palabras.exportar modelo modelos/palabras.json \
    --uaemex datos/secuencias_uaemex.npz --recortes datos/secuencias_uaemex_recortes.npz \
    --iteso datos/secuencias_iteso.npz --cicese datos/secuencias_cicese.npz
# Si ya tienes el modelo compacto, actualiza temperatura y umbral sin reentrenarlo:
.venv/bin/python -m lsm.palabras.exportar recalibrar modelos/palabras.json modelos/palabras.json \
    --no-se resultados/p5_no_se_pagina_cicese.json
# Desde N25 el modelo de la página es la receta A de P18 más p5–p9 (docs/N25_INSTRUCCIONES.md): un solo
# comando entrena el modelo y su P5 a la vez (~3–4 h en una M4) y escribe datos/n25/palabras.json
PYTHONPATH=src .venv/bin/python -m lsm.palabras.experimentos.n25_pagina_a correr
cp datos/n25/palabras.json modelos/palabras.json
# Avatar: las sesiones de grabar.html (carpeta «propios» del Drive) en datos/propios/, menos las
# p4 (prueba final, B1), que van en datos/propios_prueba_final/ y se convierten aparte
.venv/bin/python -m lsm.palabras.importar_propios datos/propios/*.json --salida datos/secuencias_propias.npz
.venv/bin/python -m lsm.palabras.importar_propios datos/propios_prueba_final/*.json --prueba-final
.venv/bin/python -m lsm.palabras.animaciones modelos/animaciones.json --letras datos/landmarks_d1.csv \
    --secuencias datos/secuencias_uaemex.npz datos/secuencias_iteso.npz datos/secuencias_propias.npz \
    datos/secuencias_prueba_final.npz --min-glosas-propias 36
.venv/bin/python -m lsm.exportar pesos modelos/pesos.json   # letras (ver docs/DATOS.md para D1)
```

El generador imprime cuántas glosas eligió de cada origen y, con
`--min-glosas-propias`, no reemplaza `animaciones.json` si faltan grabaciones
propias. Las 36 glosas son la cobertura medida en B12 con las sesiones completas,
p4 incluida (por eso va también `secuencias_prueba_final.npz`; el avatar no
entrena la red); si esta copia tiene menos JSON de `propios`, primero hay que
sincronizarlos desde Drive. Las grabaciones propias se pasan de 30 a 15 fps,
mientras que solo las fotos de UAEMex se estiran a 30 cuadros.

**Sesiones propias revisadas el 7 de diciembre.** Las siete sesiones locales de p1 suman
380 repeticiones de 38 glosas; las cinco de p2 suman 270. `revisar_sesion` aprobó las 12.
Las dos tandas nuevas de p1 (110 repeticiones, 11 glosas) coinciden por SHA-256 con sus
archivos del Drive; sus métricas están en
[`resultados/revision_propios_p1_dic05.json`](resultados/revision_propios_p1_dic05.json).
El `secuencias_propias.npz` local se regeneró con 650 repeticiones de p1 y p2 y **sin p4**;
el anterior, que mezclaba p4 y alias `p3t*`, quedó apartado en `datos/no_usar/`.
Los archivos `datos/` no se versionan ni se publican por este cambio. Desde N25 (2026-12-09) el modelo de la
página sí entrena con las 13 sesiones de p1 y p2 (`datos/secuencias_p1p2_entrenamiento.npz`, 760 señas). A p1 le falta `COMO-PREGUNTA` para cubrir
las 39 glosas de T5.

Los detectores de MediaPipe (`hand_landmarker.task` y `pose_landmarker_full.task`) van en
`modelos/` y se bajan del almacenamiento oficial de MediaPipe (ver `docs/DATOS.md`).

Demo local:

```bash
make demo        # abrir http://localhost:8000/web/ en Chrome (pide la cámara)
```

Para medir la demo con una persona, abre `web/evaluar.html` junto a `web/index.html`: el
formulario registra manualmente cada intento y descarga un JSON sin video. El protocolo está en
[`docs/EVALUACION_HUMANA.md`](docs/EVALUACION_HUMANA.md). Antes de importar una sesión nueva de
`web/grabar.html`, revisa sus repeticiones por glosa con
`PYTHONPATH=src .venv/bin/python -m lsm.palabras.revisar_sesion datos/propios/*.json`.
Para medir comprensión del avatar, usa `web/evaluar_avatar.html` con `web/voz.html`. Los comandos
`lsm.palabras.analizar_vivo` y `lsm.palabras.analizar_avatar` resumen sus JSON cuando haya
sesiones reales, separados por persona y fase o tipo de clip.

Para resumir las sesiones reales de señas → texto, guarda los JSON descargados en
`datos/evaluaciones/` y ejecuta desde esta carpeta:

```bash
PYTHONPATH=src .venv/bin/python -m lsm.palabras.analizar_vivo \
  datos/evaluaciones/evaluacion_*.json --salida resultados/humana_senas.json
```

El resumen informa top-1, top-3, cobertura (fracción respondida), exactitud entre las
respondidas y frecuencia de «no sé» antes y después de corregir,
por alias; en la media cada persona pesa igual. Revisa los registros antes de versionar
el resultado: todavía no hay sesiones humanas publicadas en `resultados/`.

Para la comprensión del avatar, coloca las respuestas descargadas en el mismo directorio
y resume por persona y por tipo de clip:

```bash
PYTHONPATH=src .venv/bin/python -m lsm.palabras.analizar_avatar \
  datos/evaluaciones/avatar_*.json --salida resultados/humana_avatar.json
```

El resumen separa glosas y deletreo, y calcula comprensión y naturalidad media de 1 a 5.
Revisa los comentarios antes de compartirlos para retirar datos personales. La evaluación
del avatar todavía no tiene respuestas reales publicadas.

Con Docker (probado con Docker 29.5; la imagen pesa ~200 MB y no lleva modelos):

```bash
docker compose up --build   # abre http://localhost:8000/web/
```

Al arrancar, el servidor descarga y verifica los modelos públicos que falten en `modelos/`.
El volumen es escribible y los archivos ya presentes se conservan, incluso si son una versión
propia de `animaciones.json`. `make docker` ejecuta el mismo comando.

### Demo pública

https://alexiscuevasheras.github.io/lsm-manos-demo/ (GitHub Pages, gratis y con HTTPS, que la
cámara exige). Es un repo público aparte porque los modelos no caben en este (límite de 5 MB por
archivo): el sitio copia `web/` junto a `modelos/`, así que las páginas leen `../modelos/` igual
que en local. Para volver a publicar cuando cambien los modelos o la página:

```bash
make publicar-demo   # = PYTHONPATH=src .venv/bin/python -m lsm.publicar_demo (usa gh)
make revisar-demo    # comprueba páginas y modelos publicados; guarda resultados/revision_demo_publica.json
```

Publica lo que haya en tu carpeta, con o sin commit (el mensaje del repo de la demo dice de qué
commit salió). `--solo-armar carpeta/` arma el sitio sin subirlo.
Corre `make revisar-demo` después de cada publicación, cuando GitHub Pages termine de actualizarse,
y antes del PR de entrega T4. La revisión pide las seis páginas HTML y los cinco modelos; comprueba
el tamaño y SHA-256 de los modelos contra `HUELLAS` en `lsm.descargar_modelos`. Si publicas modelos
nuevos, actualiza esas huellas verificadas antes de revisar la nueva versión.

**B3, cerrada como mejora parcial (2026-12-09):** el modelo N25 publicado guarda `umbral: 0.3`.
En la prueba final (solo descriptivo) UAEMex 10 y 11 responden al 48 % y 56 % y aciertan el 60 % y
58 % de lo que responden; la webcam de p4 responde al 93 % y solo evita el 20 % de sus fallos. No
hubo medición en vivo con personas (N4) y el «no sé» no distingue señas fuera del vocabulario
(AUROC 0.52). Detalle y límites en [`docs/B3_TRAZABILIDAD.md`](docs/B3_TRAZABILIDAD.md).

**Estado de entrega al curso:** `proyecto.toml` ya identifica los tres logins del equipo,
pero conserva `estado = "propuesta"` y `demo = ""`. Antes del PR de entrega hay que cambiar
esos campos, comprobar la URL pública y ejecutar `python3 ../../herramientas/revisar.py .`
desde `estudiantes/lsm_manos/`. El enlace de esta sección no sustituye el campo `demo`.

El modelo compacto ocupa 6.4 MB frente a 24.6 MB en listas; la fidelidad está medida en
`resultados/compresion_modelo.json`. Con la página actual, la simulación de la tubería completa
con fotos de UAEMex 07–09 da 21.2 % en modo «cuadros» y 15.8 % simulando la cámara, frente a
30.9 % del mismo modelo con los puntos de Python y los cortes del dataset
(`resultados/simulacion_vivo_vocabulario_t5.json`; la corrida histórica, 19.3 % y 12.0 %, está en
`resultados/simulacion_vivo.json`).

## Cómo funciona

| Pieza | Dónde | Qué hace |
|---|---|---|
| Red densa (unidad 10) | `src/redneuronal/red.py` | `z(l) = W(l) a(l−1) + b(l)`, retropropagación, ridge/lasso |
| GRU desde cero | `src/redneuronal/recurrente.py` | compuertas z, r; BPTT comprobada con diferencias finitas; Adam; abandono del resumen |
| TCN desde cero | `src/redneuronal/convolucional.py` | convoluciones temporales dilatadas (1, 2, 4) con residuales; resumen [media; máximo]; gradiente comprobado con diferencias finitas |
| Features de letras | `src/lsm/features.py` | mano centrada en la muñeca, escalada por la palma, espejo canónico |
| Features de señas | `src/lsm/palabras/secuencias.py` | 16 momentos × 126 números: muñecas en el marco de los hombros + forma de cada mano; la red les agrega ángulos de los dedos y distancias entre puntas |
| Modelo de palabras | `src/lsm/palabras/modelos.py` | ensamble (P9): 6 GRU (3 semillas, hacia adelante y al revés) + 3 TCN + regresión ridge sobre resúmenes en el tiempo, una sola capa softmax; entrenado con UAEMex (3 extracciones de cada seña, que se promedian al probar), ITESO y, desde N16, el CICESE; desde N25, también las sesiones de p1 y p2, los canales A, B y C y p5–p9 (receta A de P18); exportación compacta float16 de 6.37 MB sin cambios top-1 al compararla con el original (`resultados/compresion_modelo.json`; mide fidelidad en datos vistos, no generalización) |
| En el navegador | `web/secuencias.js`, `web/gru.js`, `web/red.js` | lo mismo que Python; pruebas de paridad a 1e-5 |
| Cámara | `web/camara.js`, `web/manos.js` | MediaPipe en cada cuadro; si falta una mano cuya muñeca se ve, la busca en 6 recortes (como `extraer.py --recortes`), salvo en reposo con el cuerpo bien detectado (`decisionRecortes`; B7 abajo) |
| En vivo | `web/segmentador.js`, `web/en_vivo.js`, `web/reproducir.js` | corta de reposo a reposo, «no sé», deletreo solo si se pide; sin cámara, reproduce una sesión de `grabar.html` por el mismo camino |
| Voz → señas | `web/texto_a_glosas.js`, `web/avatar.js` | texto → glosas (con lematización ligera desde N9: plurales, verbos conjugados y pronombre pegado) → avatar three.js con cinemática inversa para deletrear |
| Práctica guiada | `web/practicar.js`, `web/practica.js`, `web/descripcion_sena.js` | elige una palabra, el avatar la muestra con su descripción (forma, lugar, movimiento), la haces y ves qué entendió la red; cada intento se califica antes de adaptar la capa de salida |

**Extensiones fuera de las páginas de la unidad 10**, cada una derivada y probada:
- salida softmax con entropía cruzada (`δ(L) = ŷ − y`, en `docs/NOTAS_ESTUDIO.md`);
- la celda GRU con retropropagación en el tiempo;
- Adam con recorte del gradiente;
- la red convolucional temporal (TCN), el abandono (dropout) invertido y el promedio de pesos (SWA).

## Evaluación

Las evaluaciones de reconocimiento separan por persona: el modelo no se entrena con la persona
con la que se evalúa. Las excepciones están marcadas: P6 (diagnóstico con personas conocidas),
B7 y la compresión (modelos que ya vieron a 07–09). Hay personas reservadas para la prueba
final, fijadas antes de ver resultados: UAEMex 10 y 11, D1 18 y 20, y las sesiones de webcam p4
(B1). ITESO no tiene personas de prueba: no dice quién hizo cada video. Las personas 07–09 de
UAEMex no son una prueba independiente: participaron en la selección de P8, y P9 parte de esa
receta. Los «±» son la desviación estándar entre personas, no intervalos de confianza.

### La receta del curso, paso a paso

Así seguimos la receta de la unidad 9 del curso («La metodología», tabla «La receta, paso a paso»)
para las palabras. Cada fila apunta a dónde está la evidencia.

| Paso | Qué hicimos | Dónde | Estado |
|---|---|---|---|
| 0 · Uso | Una persona que el modelo no vio seña frente a su webcam, en el navegador, con un vocabulario de 280 glosas | inicio de este README | ✅ |
| 1 · Métrica y meta | Top-1 por persona nueva entre todas las glosas (y top-5); en la página, además, cuánto contesta y cuánto atina cuando contesta. No fijamos una cifra meta al empezar: la regla fue que un cambio entra solo si sube en validación con personas que no entrenan | tabla de resultados | ✅ métrica; sin cifra meta |
| 2 · Separar | Por persona, nunca al azar entre señas. La prueba final se fijó antes de ver resultados: UAEMex 10 y 11, D1 18 y 20 y las sesiones de webcam p4. Validación: T5 de p1 y p2 y, desde N20, el corpus de 22 señas (7 personas) | `src/lsm/palabras/reservados.py`, `src/lsm/palabras/experimentos/validacion.py` | ✅ |
| 3 · Benchmark | El azar: 1/249 = 0.004 en UAEMex y 1/11 = 0.091 en las 11 glosas compartidas de P3 | tabla de resultados | ✅ |
| 4 · Modelo simple | Antes de la GRU, P1 midió logística (0.114), SVM (0.105), red densa (0.105) y kNN (0.069); la GRU sola, 0.146 | P1 | ✅ |
| 5 · Analizar el error | Qué parte de la entrada importa (P2), personas conocidas contra nuevas (P6), manos perdidas por MediaPipe (P7), curvas de error y de aprendizaje | P2, P6, P7 | ✅ |
| 6 · Cambiar una cosa | Un cambio a la vez contra su referencia, con la misma validación. P9 eligió con las personas 01–06 y confirmó una sola vez con las 07–09 (0.211 → 0.309). P14 (CICESE) pasó: 0.173 → 0.427 en T5, p = 0.010. P15 (canal) no pasó: 0.427 → 0.468, p = 0.44 | P8–P15, `resultados/p14_cicese.json`, `resultados/p15_canal.json` | ✅ |
| 7 · Cerrar | Fijar todo, volver a entrenar con entrenamiento + validación (sin reservas) y abrir la prueba una sola vez | `src/lsm/palabras/experimentos/b1_prueba_final.py`: mide el `palabras.json` publicado, sin entrenar, en UAEMex 10 y 11, la sesión de webcam de p4 del 3 de diciembre y D1 18 y 20; exige `--ejecutar-final`, que el modelo sea el publicado y no sobrescribe | pendiente (B1) |

**Reservas.** El umbral del «no sé» (0.30) se eligió con las personas 01–09, las mismas con que
se reporta P5; la receta pide elegirlo en una parte de la validación y reportarlo en otra. La
prueba final lo reporta con personas que no se usaron para elegirlo (B3); no hubo sesiones en vivo.

### Resultados por experimento

- **Letras (D1):** E1–E3 y E8, en `resultados/e*.json`.
- **Palabras** (`resultados/p*.json`; azar con 249 glosas: 0.004):

  El README distingue la selección de modelos (P1–P10) de la tubería en vivo. P10 no encontró
  una receta que superara la regla de selección. En la simulación de la tubería completa con
  fotos de UAEMex 07–09 y Chrome falso, el modo «cuadros» obtuvo top-1 0.193 a 8.25 cuadros/s;
  al simular cámara en tiempo real (15 fotos/s), top-1 fue 0.120 a 13.86 cuadros/s y Chrome vio
  el 62 % de las fotos. `resultados/simulacion_vivo.json` separa esos modos y las etapas: con
  los puntos de Python y los cortes del dataset el modelo llega a 0.309; con los puntos del
  navegador y cortes exactos, 0.329 en «cuadros» y 0.258 simulando cámara. Con la página actual
  (después de los cambios del segmentador y los recortes) la tubería completa da 0.212 y 0.158
  (`resultados/simulacion_vivo_vocabulario_t5.json`). Las personas 07–09 ya se usaron en P9; esto no es
  una evaluación independiente ni una prueba con webcam física o usuarios. La simulación
  actualizada del segmentador elige reglas con 01–04 y valida sin reajuste con 05–06; mide
  cobertura de cortes, no exactitud de reconocimiento (`resultados/segmentador_seleccion_validacion.json`).

  | Experimento | Qué mide | Resultado (top-1) |
  |---|---|---|
  | P1, UAEMex | persona nueva, 249 glosas | GRU 0.146 ± 0.048 (top-5 0.339); logística 0.114, SVM 0.105, red densa 0.105, kNN 0.069 |
  | P1, + ITESO al entrenar | persona nueva de UAEMex, 280 glosas | GRU 0.110; no ayuda |
  | P1, piloto con datos propios | p1 y p2; cuatro glosas compartidas, 10 repeticiones por glosa y persona | GRU: p1 0.800, p2 0.950; modelo «pagina»: p1 0.875, p2 0.925 (`resultados/p1_palabras_con_propios.json`) |
  | P2 | qué parte importa (GRU) | sin la forma de la mano 0.052; solo la mano dominante 0.108; sin la posición 0.126; sin aumento 0.130; T=8 0.133; T=32 0.135 |
  | P3 | de un dataset al otro, 11 glosas compartidas (azar 0.091) | UAEMex → ITESO 0.344; ITESO → UAEMex 0.232 |
  | P4 | adaptación piloto con cuatro glosas de p1 y p2 | top-1 medio 0.833 sin adaptación y 0.967 con 5 ejemplos; resultado limitado a cuatro glosas, no extrapolable al vocabulario completo |
  | P5 | calibración y «no sé» | ECE de 0.367 a 0.029 con temperatura 2.47; ningún umbral llega a 90 % respondiendo al menos al 20 %; AUROC conocidas/desconocidas 0.566 |
  | P5, + ITESO al entrenar | calibración del modelo de la página | ECE de 0.433 a 0.017 con temperatura 2.78; AUROC 0.491 |
  | P5, ensamble de P9 + ITESO | el modelo de la página hasta N16 | acierta **0.350** (señas de UAEMex, personas nuevas; la GRU sola con ITESO, 0.110); ECE 0.052 sin calibrar, 0.063 calibrado (temperatura 1.22); con umbral operativo 0.3 responde al 42 % y acierta el 55 % de las respondidas; AUROC 0.519. Es una elección exploratoria, no una garantía en vivo. El 0.350 junta todas las señas; el 0.110 es la media por persona |
  | N16, P9 + ITESO + CICESE | el modelo de la página de N16 a N25; validación de T5 (p1 y p2, 220 señas, webcam) | top-1 0.177 → **0.427** (el publicado antes contra el nuevo; p1 0.127 → 0.336, p2 0.227 → 0.518); con el «no sé» del P5 corrido también con el CICESE (temperatura 1.22, igual que antes; la regla da umbral 0 y la página usa su 0.3) responde al 85.5 % y acierta el 46.8 % de las respondidas (antes 69.1 % y 18.4 %). La validación ya decidió P14, así que no es una medición independiente; la prueba final sigue pendiente (`resultados/n16_modelo_pagina.json`) |
  | N25, receta A de P18 + p5–p9 | el modelo de la página desde N25; su P5 con la misma receta (UAEMex 01–09, dejando una persona fuera) | acierta **0.366** respondiendo a todo (con la receta de N16, 0.353); temperatura 1.15; la regla operativa ahora sí elige el umbral 0.3: responde al 41.6 % y acierta el 56.7 % de las respondidas; ECE 0.071 sin calibrar y 0.088 calibrado; AUROC 0.521. Ya no queda validación para este modelo (p5–p9 entrenan y el corpus22 ya se usó): lo respalda P18, que midió la receta (0.444 → 0.725), y la cifra limpia será la prueba final (B1). La página y Python dan la misma glosa en las 220 señas de T5 (`resultados/n25_modelo_pagina.json`, `resultados/p5_no_se_pagina_a.json`, `resultados/n25_paridad_pagina.json`) |
  | P6 | diagnóstico con personas conocidas (división al azar) | UAEMex 0.121; ITESO 0.974; ITESO con 7 ejemplos por glosa 0.876 |
  | P7 | umbral de manos de MediaPipe 0.3 → 0.1 en UAEMex | cuadros sin mano de 26.9 % a 15.1 %; GRU de 0.107 a 0.146 (8 de 9 personas mejoran, Wilcoxon p = 0.008) |
  | P8 | mejoras a la GRU, UAEMex, mismas particiones que P1 | ensamble **0.276 ± 0.090 (top-5 0.493)** frente a 0.175 del ensamble base de 3 GRU; frente a la GRU individual de P1 (0.146) mejoran las 9 personas (Wilcoxon p cruda = 0.004). Por partes: geometría de la mano + 3 semillas 0.210; + apagar cuadros 0.230; + cabeza lineal 0.253; con 6 GRU y la cabeza lineal con aumento 0.276. Son comparaciones exploratorias por variantes contra su referencia inmediata: al corregir las 23 pruebas con Holm, ninguna conserva p < 0.05 (`resultados/p8_holm.json`); el p = 0.004 frente a P1 es crudo y tampoco prueba por sí solo una mejora confirmatoria |
  | P8, extracción | buscar manos en recortes ampliados | cuadros sin mano de 15.1 % a 3.9 %; el ensamble sube a 0.296, pero solo mejoran 5 de 9 personas (p = 0.16): no se adoptó así (P9 sí lo aprovecha) |
  | P9, selección (personas 01–06) | tres familias de ideas y su combinación, contra P8 en los mismos pliegues (0.309) | 3 extracciones de cada seña 0.377; + GRU con coseno, reemplazo y abandono + 3 TCN, en tercios: **0.405 (top-5 0.653)**, mejoran 6 de 6 |
  | P9, confirmación (personas 07–09, una vez) | el candidato congelado contra P8 | **0.211 → 0.309** (top-5 0.412 → 0.554); mejoran las 3 personas. En las 9 personas 0.276 → 0.373 (optimista: incluye las de selección) |
  | P18 | ¿entrenar también con las sesiones de p1 y p2 y los canales A, B y C? Validación nueva: p5–p9 y corpus22, 10 personas que la red no vio | **pasa A**: promedio de las 10 personas 0.444 → **0.725** (B, con lo nuevo a un tercio, 0.707); p5–p9 de 0.30–0.47 a 0.825–0.956; el corpus22 casi no cambia (de −1 a +9 puntos); celdas 121↑ 10↓, p ≈ 1e-5; guarda de UAEMex 0.395 → 0.401; en las glosas sin datos nuevos, 0.369 → 0.375 y la preferencia por lo nuevo 0.425 → 0.417. p5–p9 graban las mismas glosas con la misma página que p1 y p2; para las demás glosas con webcam no hay medida (`resultados/p18_mas_datos.json`) |

  El piloto propio de P1 y P4 evalúa solo las mismas cuatro glosas grabadas por p1 y p2;
  sus porcentajes no estiman la exactitud en las 280 glosas ni en señantes nuevos. Además,
  P4 adapta una GRU en Python, mientras que la página adapta la salida del ensamble: el
  resultado de P4 todavía no mide exactamente la adaptación de la demo.

  **Qué dicen juntos.** P6 no mide generalización: las mismas personas están en entrenamiento
  y en evaluación. Sirve para ubicar el error. En ITESO la GRU acierta casi todo, incluso con
  tan pocos ejemplos por glosa como UAEMex, así que la red y la entrada funcionan. En UAEMex
  no mejora con personas conocidas (0.121 contra 0.146 con nuevas): ahí el límite está en los
  datos, no en generalizar a personas. Dos diferencias que P6 no separa: UAEMex tiene 249 glosas
  contra 42, y cada persona hace cada seña una sola vez, mientras que en ITESO la misma persona
  la repite. P7 ataca la calidad directamente: con fondo y ropa negros MediaPipe perdía la mano
  en el 27 % de los cuadros; bajando su umbral de confianza la pierde en el 15 % y todos los
  modelos mejoran. Todos los números de la tabla salen ya de la extracción con umbral 0.1.
  P8 casi duplica el acierto con la misma extracción. Lo que más ayudó fue darle a la red
  información que no cambia entre personas: los ángulos de los dedos, cuadros sin mano en el
  aumento y, sobre todo, ensamblar varios modelos que se equivocan en cosas distintas.
  P9 separó elegir de medir: sus ideas se eligieron con las personas 01–06 y el modelo
  congelado se midió una sola vez con las 07–09, donde sube de 0.211 a 0.309. No es del todo
  independiente: la receta de partida, P8, se eligió con validación dejando una fuera en las 9
  personas, 07–09 incluidas. La cifra limpia será la prueba final con 10 y 11 (B1). Lo que más aportó fue usar
  varias extracciones de las mismas fotos: entrenar con las tres y promediarlas al probar.

  **Siguiente paso:** ampliar el dataset propio, grabado con `web/grabar.html` en las mismas
  condiciones que la demo. El piloto de cuatro glosas ya permitió correr P1 y P4; falta
  repetirlos con un vocabulario más amplio. La prueba final está preparada en
  `src/lsm/palabras/experimentos/p9_prueba_final.py`, pero las personas reservadas 10/11 de
  UAEMex y 18/20 de D1 se evalúan una sola vez, tras congelar la receta. De las sesiones p4
  (webcam), el modelo de la página publicado el 3 de diciembre ya se midió con las tres del 6 de
  diciembre (`resultados/p4_t5_sesiones.json`: top-1 0.227 entre 280 sin adaptar). Esa medición
  no entrenó ni eligió nada, pero ya no son datos sin ver para ese modelo; la sesión del 3 de
  diciembre (otras 11 glosas) nunca se ha medido. El script exige
  `--ejecutar-final` y se niega a sobrescribir el resultado.

### B13: curva por número de personas

Con UAEMex 01–06, cada persona quedó fuera una vez y se entrenó con 1, 2, 3 o 5 de las
otras, en conjuntos anidados y balanceados. Se fijó antes de correr una GRU pequeña de
la familia de P9 (32 unidades, 8 épocas, extracción normal); fueron 24 entrenamientos.

| Personas para entrenar | Top-1 medio en la persona excluida |
|---:|---:|
| 1 | 1.9 % |
| 2 | 3.7 % |
| 3 | 4.6 % |
| 5 | 8.3 % |

En los seis pliegues, entrenar con cinco personas supera a entrenar con una. El resultado de una persona incluye
98.2 % de las glosas de prueba en el entrenamiento, así que las clases faltantes explican
solo una parte del bajo acierto. La [gráfica](resultados/curva_personas.png) y los
[24 pliegues](resultados/curva_personas.json) conservan los valores por persona. Esta es
una curva exploratoria con una sola selección cíclica y pocas épocas; **no es comparable
en nivel absoluto** con el ensamble P9 ni usa las personas reservadas de la prueba final.

### B6: criterio para cerrar la evaluación del segmentador

La primera comparación con puntos extraídos (`resultados/segmentador_seleccion_validacion.json`)
eligió `subirEnUnCuadro: 0.5` con 01–04 y la evaluó en 05–06, sin MediaPipe ni Chrome.
En 05–06 obtuvo 78.2 % de cobertura, 23 eventos extra en 486 señas (4.7 %) y
error mediano de bordes de 3 cuadros; su comparador obtuvo 76.7 %, 20 eventos
(4.1 %) y 3 cuadros. Después, el diagnóstico continuo descrito abajo encontró una
regla nueva que reduce fragmentaciones y fusiones en 05–06; esta es la regla actual
de `web/segmentador.js` y aún no tiene esos números de cobertura con cámara falsa.

Antes de cerrar B6, repetir ambas reglas por la cámara falsa de Chrome sobre clips originales
de 01–06, sin retocar la regla durante la corrida. Criterio operativo propuesto: en 05–06, la
cobertura debe superar al comparador por al menos 1 punto porcentual, los eventos extra deben
ser ≤5 por cada 100 señas y el error mediano de bordes ≤3 cuadros. Se fija después de conocer
la simulación de puntos; por eso la corrida de cámara verifica la integración y no cuenta como
confirmación independiente. La nueva regla pasa el criterio de cortes sobre puntos,
pero aún falta la corrida de Chrome y comprobar el efecto en el reconocimiento.
B6 se cerró el 2026-12-09 como mejora parcial sin esa corrida: este criterio no se
cumplió y así se declara en [el cierre](docs/B6_CAMARA.md#cierre-de-b6-como-mejora-parcial-2026-12-09).

### Comparación con trabajos publicados

El estudio original de [MX-ITESO-100](https://doi.org/10.3390/mti7080083) reporta 99.12 %
en su evaluación de 100 gestos. Sus personas aparecen tanto en entrenamiento como en
validación; nuestro P1 y P9 separan a las personas evaluadas y cubren 249–280 glosas.
Por esas diferencias de participantes, vocabulario y protocolo, 99.12 % no es una meta
directamente comparable con nuestros porcentajes.

Otro [estudio de LSM con separación por señante](https://doi.org/10.3390/app162211248)
midió 22 señas de cinco personas: el mismo Transformer pasó de 96.1 % con división
aleatoria de clips a 63.1 % de media al dejar fuera a quien se evaluaba. Es evidencia
de que el protocolo cambia mucho la cifra, pero sus 22 señas y su corpus tampoco
permiten ordenar su modelo y el nuestro por exactitud. La comparación directa válida
para nuestras mejoras es P8 frente a P9 sobre las mismas personas 07–09.

## Créditos

Ver `docs/DATOS.md` para las citas completas de los datasets y de MediaPipe: D1, UAEMex, MX-ITESO-100,
los shorts de CONADIS y el canal de enseñanza de LSM (los dos con autorización de sus dueñas, solo
para el avatar), el CICESE y el corpus de 22 señas de la Universidad de Guadalajara.

- CICESE, «Mexican Sign Language Glosses (Dynamic Signs)», Zenodo,
  https://doi.org/10.5281/zenodo.18330565, licencia CC BY 4.0. Se usa para entrenar en P14
  (`resultados/p14_cicese.json`); los videos no se suben al repo.

### B7: rendimiento de búsqueda en recortes

La comparación está en `resultados/b7_recortes.json`. Se pasaron 40 señas por persona
de UAEMex 07–09 por la cámara falsa de Chrome, con el mismo modelo y las mismas
imágenes para ambas reglas. La regla actual redujo 8.3 % las búsquedas en recortes
por cuadro, mientras los FPS bajaron 1.4 % (21.32→21.03). El top-1 subió 3.3 puntos
(37.5→40.8 %) y la cobertura de cortes bajó 3.3 puntos (80.8→77.5 %).
El 40.8 % procede de personas que el modelo ya vio en sus pliegues de entrenamiento;
no mide generalización a señantes nuevos.

El criterio fijado pedía al menos 10 % más FPS, 20 % menos búsquedas y una caída
menor a un punto en top-1 y cobertura. La comparación no lo cumple. Aun así, la
regla nueva es la que está en la página (`decisionRecortes`, desde el 30 de noviembre); la
anterior sigue en `web/manos.js` como `decisionRecortesAnterior`. Es una medición exploratoria: 07–09 ya
habían participado en P9 y Chrome corrió sin interfaz; no equivale al rendimiento
en la cámara física de cada usuario.

### Diagnóstico continuo del segmentador (B6)

Sin fotos originales se puede reproducir el corte sobre los puntos ya extraídos:

```sh
PYTHONPATH=src .venv/bin/python -m lsm.palabras.diagnostico_cortes
```

Genera `resultados/diagnostico_cortes.json` con métricas por persona, usando solo
01–06. Conserva el estado entre clips de una misma persona. Una cuadrícula de doce
reglas usa 01–04 para elegir y 05–06 para comprobar sin reajustar. El costo de
selección es omisiones + fragmentaciones + 2 × fusiones; para aceptar, también debe
bajar en la comprobación, sin aumentar fusiones ni la mediana del error de bordes.

La regla elegida conserva `subir: 1.1`, cambia el inicio fuerte de 0.5 a 0.6,
`bajar` de 1.25 a 1.15 y espera cinco cuadros para terminar en vez de cuatro.
En 01–04 baja omisiones 77→69, fragmentaciones 43→29 y fusiones 30→28;
el costo estructural baja 180→154. En 05–06 mantiene 59 omisiones, baja
fragmentaciones 30→17 y fusiones 8→6; el costo baja 105→88. Las medianas
máximas de los errores de borde por persona no empeoran. La regla pasa el
criterio de cortes sobre puntos extraídos y está en `web/segmentador.js`.

Los errores de inicio y fin se calculan únicamente para parejas uno a uno, en
cuadros, respecto a los límites del clip original, no a anotaciones humanas del
movimiento. El flujo concatena los clips en el orden del NPZ y repite 15 veces sus
extremos: esa pausa artificial no garantiza manos abajo. Usa un marco corporal
fijo por persona. Es exploratorio porque 01–06 ya se usaron antes; 05–06 no son una
validación independiente pese a separar la búsqueda actual. No mide
exactitud de reconocimiento, FPS ni desempeño real con cámara.

### Cambios de la página del 2 de diciembre

`web/index.html` y `web/grabar.html` avisan si los hombros no aparecen en el encuadre
cuando hay manos a la vista: sin hombros, la posición de las manos no se normaliza bien.
`web/manos.js` y `web/camara.js` descartan detecciones de manos alejadas de ambos brazos,
por ejemplo una cara confundida con mano. El avatar limita el doblez de la muñeca,
mantiene en cuadro las manos levantadas y evita que atraviesen la cara o la otra mano;
también suaviza cinco cuadros para reducir el temblor. Son mejoras de presentación y
extracción: todavía falta medir su efecto en una evaluación humana de extremo a extremo.
