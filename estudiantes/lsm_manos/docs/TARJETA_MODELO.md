# Tarjeta del modelo: Manos que hablan (LSM ⇄ español)

Al 2026-12-09. Cada número sale de un archivo de `resultados/`, que se cita junto a él. Si un número no tiene
archivo, no está en esta tarjeta.

La página usa tres piezas:

| pieza | archivo | huella (SHA-256, 16 caracteres) | tamaño |
|---|---|---|---|
| Red de **palabras** (señas → texto) | `modelos/palabras.json` | `63bfee09bb5b1e9c` (N25) | 6,371,969 bytes |
| Red de **letras** (deletreo, opcional) | `modelos/pesos.json` | `b04b3006304726b0` | 1,045,360 bytes |
| **Avatar** (voz → señas): clips, no es un modelo entrenado | `modelos/animaciones.json` | `c4a974f601c9e81d` | 8,483,806 bytes |

`make modelos` (`src/lsm/descargar_modelos.py`) baja estas piezas y revisa estas mismas huellas.

---

## 1. Para qué es

**Uso previsto.** Es un proyecto escolar y una demostración. Sirve para que una persona oyente y una persona que
seña la LSM se comuniquen con palabras sueltas, frente a una webcam y en el navegador:
- **Señas → texto:** la persona seña una palabra a la vez y la página escribe la glosa. Si no está segura, dice
  «no sé» y ofrece sus 3 mejores opciones.
- **Voz → señas:** la persona habla o escribe en español y un avatar 3D hace las señas que conoce. Las demás las
  deletrea.

**Fuera de su alcance.** No debe usarse:
- en situaciones médicas, legales o de emergencia;
- para reemplazar a un intérprete;
- para evaluar a una persona (por ejemplo, calificar si seña «bien»).

Además, no traduce frases (sección 6).

---

## 2. Los modelos

**Palabras** (`src/lsm/palabras/modelos.py`, `MODELO_PAGINA`):
- **Arquitectura:** un ensamble de 6 GRU (3 semillas, hacia adelante y al revés), 3 TCN y una regresión ridge, con
  una sola capa softmax. Todo está escrito desde cero en NumPy, y la página lo corre en JavaScript.
- **Entrada:** 16 momentos de la seña. En cada uno van las muñecas en el marco de los hombros y la forma de cada
  mano, sacadas con MediaPipe.
- **Salida:** 280 glosas.
- **Receta:** la «A» que eligió P18, reentrenada con entrenamiento + validación (N25,
  `resultados/n25_modelo_pagina.json`).
- **«No sé»:** temperatura 1.15 y umbral 0.3, de su P5 con la misma receta (`resultados/p5_no_se_pagina_a.json`).

**Letras** (`src/lsm/exportar.py`):
- **Red y datos:** una red densa 60–256–128–21, entrenada con la partición oficial de entrenamiento de D1
  (18 participantes), con la configuración que eligió E2.
- **Qué reconoce:** las 21 letras estáticas. Las 6 letras con movimiento (J, K, Ñ, Q, X, Z) no.
- **En la página:** viene apagada; se enciende con la casilla «Deletrear» (sección 5).

**Voz → señas** (`web/texto_a_glosas.js`):
- No hay red. El texto se busca en `web/vocabulario.json`: 285 glosas con sus sinónimos, que tradujo el equipo.
- Lo que no está en el vocabulario se deletrea.
- El avatar toma cada glosa de **un** clip real (prioridad de los clips en `docs/DATOS.md`).

---

## 3. Con qué datos se entrenó

### Red de palabras (N25)

Son **6430 señas de 280 glosas** (`resultados/n25_modelo_pagina.json`). Detalle, licencias y permisos en
`docs/DATOS.md`.

| datos | señas | personas | licencia o permiso |
|---|---|---|---|
| UAEMex, personas 01–09 (fotos, caras pixeladas en el dataset) | 2198 | 9 | CC BY 4.0 |
| MX-ITESO-100 (videos de teléfono) | 2159 | 3 según el artículo; lo publicado no dice quién es quién | CC BY 4.0 |
| CICESE (videos de frente, fondo verde) | 239 | 12: una intérprete profesional, una persona sorda y 10 personas que no señan e imitaron un video | CC BY 4.0 |
| CONADIS (shorts públicos, intérprete alias A) | 9 | 1 | autorización por escrito; en el repo solo puntos |
| Canal de enseñanza B (videos públicos) | 265 | 1 | autorización por escrito de su dueña; en el repo solo puntos |
| Canal de enseñanza C (shorts públicos) | 108 | 1 | autorización por escrito de su dueña (2026-12-08); en el repo solo puntos |
| Grabaciones del equipo con `web/grabar.html` (p1 y p2, 13 sesiones) | 760 | 2 | propias |
| Grabaciones de 5 personas más (p5 a p9) | 692 | 5 | propias, con alias |

**Unas 34 personas en total.** Entre todos los datos, solo una persona está registrada como sorda (CICESE, sujeto
11). Los datasets no dicen quién es señante nativo.

El **corpus22** (Universidad de Guadalajara, CC BY 4.0) nunca entrena: solo sirvió de validación.

### Red de letras

D1, «Mexican Sign Language Alphabet (static signs only)» (Zenodo 10067509, CC BY 4.0). Se usan las fotos de 18 de
sus 20 participantes; la mano se detectó en el 98.7 % de las fotos (`docs/NOTAS_ESTUDIO.md`, hito 2).

### Avatar

Un clip por glosa, 280 en total. Así se reparten:
- 88 del canal B y 84 del canal C;
- 92 de UAEMex (fotos sueltas);
- 7 de ITESO;
- 6 de grabaciones propias;
- 1 de cada uno de tres canales más (D, E y F, un video cada uno, con autorización de sus dueños).

Entre ellos hay 4 clips de UAEMex 10 y 11 y 2 de p4, que están reservadas para la prueba final de la red. El avatar
no entrena la red, así que no la tocan (como acordó el equipo para p4, B1 en `docs/DATOS.md`). Cuentas del
`animaciones.json` de la huella de arriba (campo `origen` de cada glosa).

---

## 4. Cómo se separaron los datos

- **Siempre por persona**, nunca al azar entre señas. Al azar, la misma persona queda en entrenamiento y en
  evaluación, y se mide otra cosa: en ITESO, con personas conocidas, la GRU acierta 0.974
  (`resultados/p6_personas_conocidas.json`).
- **Prueba final (B1)**, fijada antes de ver resultados (`src/lsm/palabras/reservados.py`): UAEMex 10 y 11, las
  sesiones de webcam p4 y los participantes 18 y 20 de D1. **No se ha abierto.** Se abrirá una sola vez, al final,
  con el modelo congelado (`src/lsm/palabras/experimentos/b1_prueba_final.py`).
- **Validación:**
  - para elegir la receta de P18: p5–p9 y el corpus22, 10 personas que la red no había visto;
  - antes de P18: las sesiones T5 de p1 y p2.
- **Regla del curso:** la validación elige y la prueba reporta. Ya elegida la receta, el modelo final se reentrena
  con entrenamiento + validación. Por eso p5–p9 y T5 ahora entrenan, y **la red de palabras publicada ya no tiene
  una validación propia**: la respalda P18 y su cifra limpia será la prueba final.

---

## 5. Métricas

### Palabras (señas → texto)

La métrica es el **top-1 con personas que el modelo no vio**, entre todas las glosas. El azar es 1/280.

| qué se midió | resultado | archivo |
|---|---|---|
| P18: la receta A contra la anterior, en 10 personas nuevas (p5–p9 webcam y corpus22) | top-1 medio **0.444 → 0.725**; p5–p9 de 0.30–0.47 a 0.83–0.96; corpus22 casi igual | `resultados/p18_mas_datos.json` |
| P5 de N25: el modelo de la página en UAEMex 01–09, dejando una persona fuera | **0.366** respondiendo a todo | `resultados/p5_no_se_pagina_a.json` |
| «No sé» con umbral 0.3 (mismo P5) | responde al **41.6 %** y acierta el **56.7 %** de lo que responde | `resultados/p5_no_se_pagina_a.json` |
| Calibración (mismo P5) | ECE 0.071 sin calibrar y 0.088 calibrado | `resultados/p5_no_se_pagina_a.json` |
| ¿Distingue una seña que no conoce? (mismo P5) | AUROC **0.52**, casi el azar | `resultados/p5_no_se_pagina_a.json` |
| P9: confirmación de la arquitectura, una sola vez en UAEMex 07–09 | 0.211 → **0.309** | `resultados/p9_confirmacion.json` |
| Página contra Python con el modelo publicado | la misma glosa en 220 de 220 señas | `resultados/n25_paridad_pagina.json` |
| Tubería completa simulada (segmentador y cámara falsa, UAEMex 07–09, que ya se habían usado: exploratorio) | 0.212 en «cuadros» y 0.158 simulando la cámara | `resultados/simulacion_vivo_vocabulario_t5.json` |

**Cómo leerlas:**
- **El 0.725 de P18** mide la *receta*, no el archivo publicado. Además, p5–p9 grabaron las mismas 32 glosas, con
  la misma página, que p1 y p2. Para las otras ~250 glosas no hay ninguna medida con webcam.
- **El P5 se hizo con UAEMex** (fotos, ropa negra), no con webcam. El umbral 0.3 se eligió con las mismas 9
  personas con que se reporta, así que es exploratorio.

### Letras

La métrica es el **F1 macro por participante nuevo**, en 6 pliegues de D1. El azar es 0.004.

| qué se midió | resultado | archivo |
|---|---|---|
| E1: red 60–128–64–21 sin ajustar | 0.932 ± 0.021 (SVM 0.931, logística 0.870) | `resultados/e1_baselines.json` |
| E2: la configuración elegida (60–256–128–21) | 0.942 ± 0.022, **sesgado hacia arriba** (se eligió con esos pliegues) | `resultados/e2_ajuste.json` |
| E8: adaptación con 20 fotos por letra | 0.939 → 0.944 en promedio; el peor participante, 0.824 → 0.863 | `resultados/e8_adaptacion.json` |
| Con webcam: señas de palabra que la regla de deletreo convertiría en letras | 57.5 % de 650 señas | `resultados/letras_falsas_webcam.json` |

Por esa última fila, el deletreo viene **apagado** en la página. Las letras con webcam nunca se midieron, y la
prueba con los participantes 18 y 20 sigue cerrada.

### Voz → señas

En la rama de N9 (PR #95, todavía sin unir): con 20 frases cotidianas que no se usaron para ajustar nada, el
**51.9 %** de las palabras sale con su seña correcta, y casi todas las demás se deletrean
(`resultados/cobertura_voz.json` en ese PR). Supone la transcripción perfecta, así que no mide el reconocimiento de
voz.

### Lo que todavía no se ha medido

- **La prueba final (B1)**, con el modelo congelado.
- **Personas reales usando la página:** señas → texto (N4), qué tanto se entiende el avatar (N5) y la trazabilidad
  de esas pruebas (B3). El protocolo está escrito (`docs/EVALUACION_HUMANA.md`), pero no hay resultados.

---

## 6. Límites

- **No es una traducción.** Trabaja palabra por palabra:
  - no sabe la gramática de la LSM, el uso del espacio ni la expresión de la cara;
  - no traduce frases en ninguna de las dos direcciones;
  - la página lo dice.
- **Vocabulario corto:** 280 glosas en la red y 285 en el vocabulario de voz.
  - Faltan palabras muy comunes, como HOLA o NO.
  - El vocabulario lo tradujo el equipo y puede tener errores o variantes regionales distintas.
- **Pocas personas, y casi ninguna sorda** (sección 3). El acierto cae con personas que el modelo no vio. La
  página intenta compensarlo con la adaptación (corregir una palabra reentrena la capa de salida en el navegador),
  pero esa adaptación del ensamble no se ha medido con personas.
- **Cámara y luz: no se midió cómo cambian el acierto.**
  - MediaPipe pierde las manos con ropa y fondo oscuros: en UAEMex, 27 % de los cuadros sin mano con el umbral por
    omisión y 15 % con 0.1 (P7, README).
  - Las grabaciones propias son de pocas webcams y cuartos.
- **El «no sé» casi no reconoce las señas que no conoce** (AUROC 0.52). Si alguien hace una seña fuera de las 280,
  lo más probable es que la página conteste otra palabra.
- **Voz → señas:**
  - confunde palabras con dos sentidos («quiero» de desear sale AMAR, «hace frío» sale HACER);
  - el avatar repite el clip de una sola persona por glosa;
  - 92 de sus 280 clips vienen de fotos sueltas (UAEMex) y se ven menos naturales;
  - no se ha medido si la gente le entiende (N5).

---

## 7. Privacidad

- **La cámara se procesa en el navegador.**
  - MediaPipe saca los puntos en la computadora de la persona.
  - La página no manda cuadros, puntos ni texto a ningún servidor. En `web/*.js` no hay envíos (POST, sockets ni
    `sendBeacon`).
  - Solo descarga cosas: MediaPipe y three.js de jsdelivr, y los modelos de la demo en GitHub Pages.
- **La adaptación vive en la memoria de la pestaña.** No se guarda (la página no usa `localStorage`) y se pierde al
  recargar.
- **La voz** usa el reconocimiento del navegador (Web Speech API). En Chrome, ese audio lo procesa el proveedor del
  navegador (Google), no este proyecto. Escribir el texto evita mandar audio.
- **En el repo no hay video ni caras.**
  - De los datasets y canales solo hay anotaciones.
  - Los puntos y los videos se quedan fuera de Git (`datos/`).
  - CONADIS y los canales lo pusieron como condición de su permiso.
  - A las intérpretes y a las personas que grabaron se les llama por alias (A–F, p1–p9); nunca se escribe su nombre.
- **Las grabaciones propias y las evaluaciones guardan solo puntos o respuestas, sin video.** Las grabaciones
  (`web/grabar.html`) son JSON de puntos y las evaluaciones (`web/evaluar.html`) son JSON de respuestas.

---

## 8. Atribución

Los datasets con CC BY 4.0 piden citar a sus autores:
- D1: Ricardo Morfín, Zenodo 10067509.
- UAEMex: Espejel et al., 2023, doi:10.17632/6rj76z6y3n.1.
- MX-ITESO-100: Martínez Sánchez, 2026, doi:10.17632/g45jkzys4f.1; artículo doi:10.3390/mti7080083.
- CICESE: doi:10.5281/zenodo.18330565.
- Corpus22: Becerra Aguayo y Jiménez Gutiérrez, doi:10.5281/zenodo.23744039.

MediaPipe tiene licencia Apache 2.0. La licencia de los archivos `.task` está **sin verificar**
(`docs/DATOS.md`, «Herramientas»).

Las citas completas están en `docs/DATOS.md`.
