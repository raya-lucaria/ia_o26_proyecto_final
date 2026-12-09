# Datos: qué verificamos y cómo

Verificado el 2026-11-20 contra la API de Zenodo, PyPI, npm y las páginas oficiales.
Lo que no se pudo confirmar dice «sin verificar».

## D1. Alfabeto estático LSM (21 letras)

| campo | valor |
|---|---|
| Registro | https://zenodo.org/records/10067509 (el DOI 10.5281/zenodo.10067508 es el concepto y resuelve a esta misma versión; es la única) |
| Título y autoría en Zenodo | «Mexican Sign Language Alphabet (static signs only)», creador: Ricardo Morfín |
| Licencia | CC BY 4.0 (hay que atribuir) |
| Archivo | `MSL-ABC.7z`, **4,810.9 MB**, md5 `d263efa295467f90a8a8ae93bb643f26` |
| Contenido | 279,716 JPG (~18 KB cada uno, ~5.0 GB descomprimido) |
| Clases | A B C D E F G H I L M N O P R S T U V W Y |

Listamos el contenido **sin descargar el archivo**: Zenodo acepta peticiones por rangos, así que
bajamos solo el encabezado (32 bytes) y el final (16 MB) donde 7z guarda el índice, y lo leímos con
`bsdtar -tvf`.

Estructura real (difiere un poco de la descripción: la carpeta es `lsm-abc-A`, no `lss-abc-A`):

```
MSL-ABC/<grupo>/<train|test>/<Letra>/S<participante>-<Letra>-<código>-<n>.jpg
```

- **Sí hay id de participante** en el nombre: `S1` a `S20`. Eso permite validación agrupada por participante.
- Prueba oficial: participantes **18 y 20** en los tres grupos. Entrenamiento: los otros 18.
- `<código>`: grupo A usa `4`, grupo C usa `5`, el grupo B usa `1`, `2` y `3` (probablemente un eje de rotación cada uno; sin verificar).
- Imágenes por grupo: A 83,264 train / 9,439 test; B 84,019 / 8,841; C 84,814 / 9,339. ~4,600 imágenes por participante en el grupo A.

Descarga verificada el 2026-11-20: el md5 coincide con el publicado. Todas las fotos son de 360 × 360.
En `lsm-abc-A/test` (9,439 fotos), MediaPipe detectó la mano en el 99.8 % (la letra D es la peor, 97.1 %)
y marcó todas como «Left».

Zenodo limita cada descarga a unos 0.6 MB/s (4.8 GB tardan más de 2 horas). Si la computadora se
duerme, se cortan las conexiones: conviene correrla con `caffeinate` y conectada a la corriente.

**Problema práctico:** es un solo 7z de 4.8 GB, así que no se puede bajar «un subconjunto» directamente.
Eso afecta el plan de Docker (sección 11 del plan); ver DECISIONES.md.

## D2. Alfabeto dinámico LSM (J, K, Ñ, Q, X, Z)

| campo | valor |
|---|---|
| Registro | https://zenodo.org/records/19154645 (v2; la v1 14689869 pesa 3.6 GB) |
| Autoría | Jesús Antonio Navarrete-López, Irvin Hussein López-Nava |
| Licencia | CC BY 4.0 |
| Archivos | `MSL-dynamic-signs-frontal.7z` 291.9 MB (md5 `f21cf359fe6297debdc686feff4650cc`), `MSL-dynamic-signs-perfil.7z` 289.4 MB (md5 `3a4a2152eaa3cf3b790143dae8247193`) |
| Nombres | `S<IdSujeto>-<Letra>-<Vista>-<Repetición>`; `train` = primeros 18 participantes, `test` = 2 restantes |
| Complementa | artículo DOI 10.1007/978-3-031-96255-4_11 (título y congreso sin verificar: Springer pide login) |

## D3. Dataset externo (solo prueba cruzada)

Mendeley Data, «Mexican Sign Language's Dactylology and Ten First Numbers», v1 (2023-05-30):
personas 1–5 (DOI 10.17632/5s4mt7xrd9.1) y 6–11 (DOI 10.17632/67htnzmwbb.1). Autoría: Mario Rodriguez,
Outmane Oubram (UAEM), Bassam Ali (UADY), Noureddine Lakouari (INAOE).

- Licencia: **CC BY-NC 3.0** (no comercial). Sirve para un proyecto escolar, pero hay que atribuir y
  no redistribuir los datos (de todas formas no se suben).
- Tamaño total y cómo identifican persona y letra en los nombres: sin verificar. La API da un enlace
  de descarga por archivo, sin login aparente.

## P1. Palabras: UAEMex «Mexican sign language dataset»

- Cita: Espejel, J.; Domínguez, L. Y.; Cervantes, J.; Cervantes, J. (2023). *Mexican sign language
  dataset*. Mendeley Data, V1. doi:10.17632/6rj76z6y3n.1 (Universidad Autónoma del Estado de México).
- Licencia: CC BY 4.0, verificada en la API pública de Mendeley (`data_licence`).
- Contenido verificado con la API: 31,417 archivos y 2.03 GB, de los cuales 31,415 son JPG, más
  `classes.xlsx` y un `.mov`. El zip en caché pesa 1,885,633,282 bytes.
- Estructura: `MSLwords1/<clase>/<persona><clase>/<cuadro>.jpg`. Son 249 clases y 11 personas
  (01–11); hay 2,447 carpetas de persona y clase, no 2,739, porque faltan algunas. Las personas 10
  y 11 tienen menos señas (163 y 86 carpetas).
- Unos 12 cuadros por seña. Fondo y ropa negros. **Las caras vienen pixeladas en el dataset.**
- `classes.xlsx` da el nombre en inglés de cada clase (número = carpeta). **Supuesto sin
  confirmar:** que el número del xlsx corresponde a la carpeta; se revisará con señas obvias
  (YO apunta al pecho, TÚ al frente).
- Detección: con el umbral por omisión (0.5), PoseLandmarker encuentra el cuerpo en 47 % de los
  cuadros y con 0.2 en 74 % (150 cuadros de prueba). El extractor usa 0.2 y toma la mediana de
  los hombros de cada seña.
- **Prueba final:** las personas 10 y 11, fijadas por regla (las dos con número más alto) antes
  de ver resultados.

## P2. Palabras: MX-ITESO-100

- Cita: Martínez Sánchez, V. H. (2026). *ITESO-MX-100*. Mendeley Data, V1. doi:10.17632/g45jkzys4f.1.
  Artículo: «Exploring a Novel Mexican Sign Language Lexicon Video Dataset», *Multimodal
  Technologies and Interaction* 7(8):83 (2023), doi:10.3390/mti7080083.
- Licencia: CC BY 4.0, verificada en la API.
- El artículo describe 100 señas, 5,000 videos y 3 personas. **Lo publicado en Mendeley son 49
  carpetas (de «Abrir» a «Él»):** 2,159 videos (2,107 MP4 y 52 MOV) que pesan 10.73 GB.
- No dice quién es quién. Teníamos la hipótesis de que el sufijo del archivo (`12`, `12_1`,
  `12_2`) era la persona. **Es falsa:** 1,854 de los 2,159 videos no tienen sufijo,
  y van numerados del 1 al ~52 por palabra. Como no sabemos quién es quién, ITESO se usa solo
  para entrenar, para el avatar y para P3; no se puede evaluar por persona con él.
- Bajamos los 2,159 videos (36 fallaron la primera vez y bajaron al reintentar). Cada uno tiene 75 cuadros a 15 fps
  (5 s), y la seña ocupa poco más de un segundo. MediaPipe ve el cuerpo en el 100 % de los
  cuadros y las dos manos en el 48 %, mucho mejor que en UAEMex.
- Videos de teléfono en condiciones no controladas. El extractor los baja a 15 cuadros por
  segundo y a 960 px de lado mayor.

## P3. Palabras: shorts de CONADIS

- Fuente: los shorts públicos del canal de YouTube de CONADIS (@ConadisGobMx): saludos, «atención» y
  casos de emergencia en LSM, cada uno con el nombre de la seña en el título.
- Permiso: el equipo tiene autorización por escrito de CONADIS para usarlos (fecha: pendiente de
  anotar). Condición: en el repo no puede haber caras ni video, solo puntos. Por eso los videos se
  quedan en `datos/crudos/conadis/videos/` y los puntos en `datos/secuencias_conadis.npz`, los dos
  fuera de Git; en el repo solo está `resultados/conadis_anotaciones.json`.
- De los 43 shorts se usan los 9 cuyo título es una sola palabra del vocabulario: BUENAS-TARDES,
  POR-FAVOR, NOS-VEMOS, BUENAS-NOCHES, BUENOS-DIAS, GRACIAS (dos), POLICIA y BOMBERO. Los demás son
  frases («pasa y siéntate») o palabras que el modelo no tiene (HOLA, SISMO…).
- Videos de 1080×1080 a 30 fps, de 2.6 a 4.4 s, una intérprete (alias A; nunca se guarda su
  nombre, aunque aparezca en el título). Cada seña empieza y termina en reposo. Una plantilla rosa
  tapa arriba un logo y abajo las manos en reposo, así que cada video se recorta a la intérprete
  y se toma solo el tramo de la seña (anotados por un agente y revisados por otro).
- Reproducir: `pip install yt-dlp`; bajar cada `url` del manifiesto con
  `yt-dlp -f "bv*[ext=mp4][height<=1080]" -o "datos/crudos/conadis/videos/%(id)s.%(ext)s" <url>` y luego
  `python -m lsm.palabras.extraer conadis resultados/conadis_anotaciones.json datos/secuencias_conadis.npz`.
- Uso: para el avatar (misma prioridad que ITESO, encima de las fotos de UAEMex). Una sola persona y
  una repetición por seña: no sirve para evaluar por persona. Desde P18 (2026-12-09, pasó) también entrena, junto con
  las sesiones de p1 y p2 y los canales B y C (`resultados/p18_mas_datos.json`).

## P4. Palabras: CICESE «Mexican Sign Language Glosses (Dynamic Signs)»

- Fuente: Zenodo, https://doi.org/10.5281/zenodo.18330565 (CICESE, Ensenada; publicado el
  2026-01-21). Licencia CC BY 4.0: se puede usar citando la fuente. Un .7z de 2.67 GB (md5
  eb2d79005661728a2e94150f4b8d8bdd) con un video MP4 por glosa y sujeto, de frente y con fondo verde.
- 119 glosas, sobre todo médicas y de emergencia, y 12 sujetos: 0 es intérprete profesional, 11 es
  una persona sorda y 1–10 son personas que no señan e imitaron un video modelo. Cada sujeto hizo
  cada glosa una vez; en 27 glosas falta el sujeto 11 y en 7 el 0.
- Error del dataset: la carpeta TEMPERATURA trae 10 copias exactas de los videos de FIEBRE
  (FIEBRE_*.mp4, mismo md5); `extraer.muestras_cicese` salta todo video con el nombre de otra
  glosa. Algunos archivos escriben la Ñ como «NY» (DAÑAR/DANYAR_0.mp4).
- Qué entra (`src/lsm/palabras/cicese_glosas.csv`): 17 glosas «exacta», con el mismo nombre que una
  nuestra con datos (entre ellas GRACIAS, POR-FAVOR, NOS-VEMOS, YO, SORDO y BONITO de T5), y 3
  «comprobada» (AYUDA → AYUDAR, CARRO → COCHE, BRAZOS → BRAZO). Para comprobarlas, el modelo de la
  página de antes de N16 (sin el CICESE) pone la glosa candidata en su top-5 en ≥ 92 % de sus videos; las «rechazadas» quedan en
  ≤ 8 % (BOMBEROS, COMO, ROSTRO). ESTAR queda como «nueva» porque el modelo no tiene ejemplos, igual
  que HOLA, que viene en el dataset y no está en el vocabulario. `resultados/cicese_revision.json`.
- Calidad: mediana de 30 cuadros por seña a 15 fps (de 7 a 138), alguna mano en el 90 % de los
  cuadros y cuerpo en el 100 %. El modelo de la página de antes de N16 (sin el CICESE, huella `70eae6361b4dde1a`), que nunca vio a estas personas, acierta
  0.123 en las 17 glosas exactas eligiendo entre las 280, y 0.576 eligiendo solo entre ellas.
- Los videos (se ven las caras) se quedan en `datos/crudos/cicese/videos/` y los puntos en
  `datos/secuencias_cicese.npz`, los dos fuera de Git. Reproducir: bajar el .7z de Zenodo,
  descomprimirlo en `datos/crudos/cicese/videos/` y correr
  `python -m lsm.palabras.extraer cicese datos/crudos/cicese/videos datos/secuencias_cicese.npz`.
- Desde N16, el modelo de la página entrena también con estos puntos (`exportar modelo ... --cicese`;
  `resultados/n16_modelo_pagina.json`), así que ya no sirven para medirlo como personas nuevas.

## P5. Palabras: videos de un canal de enseñanza de LSM (alias B)

- Fuente: videos públicos de YouTube de un canal de enseñanza de LSM, usados con autorización por escrito de su
  dueña (fecha: pendiente de anotar), con la misma condición que CONADIS: en el repo no hay caras ni video, solo
  `resultados/canal_lsm_anotaciones.json`. Los videos se quedan en `datos/crudos/canal_lsm/` y los puntos en
  `datos/secuencias_canal.npz`, los dos fuera de Git. La intérprete es la alias B; nunca se escribe su nombre.
- Cada video enseña varias señas: aparece la palabra en pantalla y la intérprete la hace dos veces. Se anota solo
  la primera (de que la mano sube a justo antes de la repetición) y se descartan el saludo, el título, las
  explicaciones y la despedida. Los cortes son a mano (hoja de contacto cada 0.25 s y velocidad de la punta del
  índice) y los revisó una integrante del equipo en video.
- Video de pronombres (626×360, 30 fps): YO, TÚ, ÉL, ELLA, NOSOTROS, USTEDES y ELLOS/ELLAS (la misma seña para
  las dos glosas). ELLA son dos partes: señalar a un lado y el índice en la barbilla. En NOSOTROS la mano queda
  casi fuera del cuadro. Los posesivos (MI, TU, SU, NUESTRO) no se anotaron porque no están en el vocabulario.
- Video de partes del cuerpo (626×360, 29 fps): CABEZA, CARA, OJOS, NARIZ, BOCA, OREJAS, BRAZO y PIES. Aquí las
  señas que solo señalan (ojo, nariz, oreja) no se repiten: la intérprete se queda quieta varios segundos mientras
  sale el letrero, así que el tramo es la subida más 1 s quieta. En las que se mueven, la repetición se buscó con la
  altura de la mano (palmaditas de CABEZA), la vuelta del dedo (CARA, BOCA) o por dónde va la mano sobre el otro
  brazo (BRAZO). BOCA son vueltas seguidas sin pausa (se tomó la primera); BRAZO, 4 pasadas (se tomaron 2); PIES
  se hace de frente y luego de lado (se tomó la de frente). Las otras 15 partes del cuerpo del video no están en
  el vocabulario.
- Limpieza de manos al extraer (`extraer.py`, solo para el canal). Revisado cuadro por cuadro dibujando los puntos
  sobre el video:
  - En los pronombres MediaPipe ve manos en el estampado de la blusa, y con **más** confianza que la mano real (en
    YO, a 0.5 solo queda la falsa): subir la confianza no sirve. Lo que las separa es el color bajo los huesos de
    la mano (`fraccion_de_piel`, YCrCb): mediana 1.00 en las reales y 0.21–0.36 en las falsas; se quitan las que
    tienen menos de 0.5 (el valle del histograma). Ese rango fijo falló en otros videos del canal con otra luz
    (en Interrogativas hasta la cara quedaba fuera y no pasaba ninguna mano real; en Días y Meses, 31 %), así que
    un punto también cuenta como piel si queda a ±10 (en Cr y Cb) del color de las mejillas de ella en ese video
    (`color_de_la_cara`). Con la unión pasan 98–100 % de las manos reales en ocho videos y ninguna de las 163
    manos falsas de la blusa (la más alta, 0.49). Para otro dataset hay que volver a medirlo.
  - `acomodar_manos`, por seña: se quita la mano que queda a más de 1 ancho de hombros de las dos muñecas cuando la
    pose ve las dos (en PIES, el dibujo del pie de la orilla del video era la «mano izquierda»); dos manos casi
    encimadas son la misma; y si la pose no ve la muñeca izquierda (en los pronombres la mano izquierda está abajo,
    fuera del cuadro) solo hay una mano, la derecha (B es diestra), y si quedan dos (la cara o el cuello también
    son piel) se queda la que sigue de donde iba.
  - Por seña, en el manifiesto (2026-12-07): `tapar` pinta de gris cajas del cuadro antes de MediaPipe, y
    `manos_juntas` apaga la regla de las encimadas. En PIES el dibujo del pie tiene color de piel y MediaPipe, que
    busca máximo dos manos, lo tomaba por mano en todos los cuadros: le quitaba el lugar a la segunda mano real y
    `acomodar_manos` lo quitaba después, ya sin ella (dos manos en 0 % de los cuadros). Con el dibujo tapado y
    `manos_juntas` (una mano va sobre la otra), dos manos en 39 %; en los demás cuadros una mano tapa a la otra.
    La regla de las encimadas no se cambió para todo el canal: en sus 268 señas, la distancia punto a punto de los
    pares que quita va de 0.22 a 1.96 palmas, sin un corte limpio entre «la misma mano dos veces» y «dos manos».
  - Acercamiento (2026-12-07, **apagado** por omisión; `extraer canal ... --acercamiento` lo prende): un segundo detector
    mira la zona de la persona ampliada al doble (1.2 anchos de hombro a cada lado y desde 0.6 arriba de la nariz) y agrega
    las manos que el cuadro entero no vio. PIES pasa de 39 % a 86 % de cuadros con dos manos (con una zona de 1.8 y 1.0,
    79 % y el dibujo de la nariz entraba como mano en NARIZ; con 0.8 y 0.3, 61 %), y en todo el canal de 26 % a 29 %. Pero
    ese porcentaje cuenta copias de la misma mano: con acercamiento hay más confusiones (78 contra 58 con la primera medida;
    36 copias contra 24 que quita la limpieza final) y manos deformes en CAMIONETA. AYUDAR casi no cambia. La integrante
    decide mirando `web/revision_manos.html` (N23 de `docs/NOTAS_ESTUDIO.md`).
  - `limpiar_confusiones`, el último paso (2026-12-07, **encendida** por omisión; `--sin-limpieza` la apaga y
    `extraer limpiar` la aplica a un .npz ya extraído): sigue a cada mano por su posición y su forma para que cada ranura
    siga a la misma mano todo el clip. Quita copias (la misma mano en las dos ranuras; se queda la detección más
    completa) y regresa a su ranura los tramos en que una mano sale del otro color: en medio de su pista,
    de hasta 4 cuadros, o hasta 15 si la pose lo apoya; al principio o al final de la pista, también
    (la mano izquierda que sube sale roja hasta que la pose ve su muñeca:
    TECHO, MESA, PARED, ABRAZAR, LEER). Una aparición de hasta 4 cuadros del otro lado del cuerpo pasa al otro brazo
    si la muñeca que estima la pose está junto a ella; si no, se quita. Si la ranura destino está ocupada decide la
    pose, o se queda la detección más completa si las dos están juntas; si no se puede decidir, la mano se quita
    (mejor un hueco, que el avatar rellena, que el brazo equivocado). No toca las señas `manos_juntas` (PIES).
    Cambia 283 cuadros de 60 señas sin acercamiento y 298 de 60 con él. De los 124 grupos de cuadros que cambia,
    revisados en video (el primero, el de en medio y el último de cada grupo): 113 bien, 7 dudosos (manos juntas
    en AUTOBÚS, BARCO y POR-FAVOR, desenfoque en BICICLETA, el puño en AÑO) y 4 manos falsas a las que solo les
    cambia el color (los dibujos de HACER y BIEN, una raya en TÍA, el codo en ROPERO). No quita manos falsas del
    lado correcto del cuerpo ni dibujos que duran toda la seña (en HACER la mano izquierda real sigue roja 16
    cuadros), ni arregla las manos deformes que agrega el acercamiento (CAMIONETA). Una mano falsa de pocos cuadros
    del lado contrario se queda si la otra mano está cerca del centro del cuerpo (no se sabe cuál es cuál).
  - En el avatar, el clip del canal gana a los de ITESO, CONADIS y UAEMex, pero no a las grabaciones propias
    (`animaciones.PRIORIDAD`, decisión del equipo del 2026-12-07): 20 glosas que usaban ITESO pasan al canal.
    Desde el 2026-12-08 (revisión de la integrante) el canal C (P7) va antes que B y que las grabaciones propias (ver
    «Prioridad de los clips del avatar», al final) y siete glosas tienen el clip fijado en `animaciones.CLIP_FIJO`,
    que gana a cualquier prioridad. AYUDAR y CONSTRUIR vuelven a ITESO porque los clips de B no sirven: en AYUDAR
    MediaPipe ve la mano izquierda en 31 % de los cuadros del clip (en ITESO, en todos), y en CONSTRUIR las muñecas
    recorren la mitad que en ITESO (0.8 y 0.6 m contra 1.4 y 1.5 m). CARPINTERO usa el canal D (P8). PAPA, MAYO y
    PANTALÓN usan el canal C, y BLUSA también sale del C porque se quitó de B. Un clip fijado de B o de C se usa
    entero, sin el recorte del reposo (`sin_reposo_largo`, pensado para los videos de ITESO de 5 s), porque su corte
    ya es la seña (`animaciones.CANALES_CORTADOS_A_LA_SENA`). El D no, porque su corte trae 1.2 s de reposo al inicio.
    Los clips del canal que no están fijados se siguen recortando.
  - Resultado: en los pronombres queda solo la mano derecha (69–91 % de los cuadros; antes había dos manos en
    hasta 87 %), y las señas del cuerpo pierden sus segundas manos falsas. NOSOTROS se queda con mano en 12 % de
    los cuadros (la mano va casi fuera del cuadro): no sirve para el avatar ni aporta para entrenar.
  - En el avatar el canal ya no usa `sin_mano_ajena` (en los pronombres la pose pone el brazo derecho fuera del
    cuadro y quitaría la mano real) y respeta el brazo que le dio `extraer.py` (`con_lado_de_la_pose`), en vez
    del seguimiento por continuidad, que mandaba la mano real al brazo izquierdo cuando entraba sola.
  - Se probó y no funcionó: confirmar cada mano con un recorte ampliado (a 0.5 se pierden las reales), la quiralidad
    3D (las falsas también salen «derechas») y quedarse con la pista que más se mueve (la falsa tiembla y suma más
    recorrido que la real quieta). Queda un detalle en YO: al inicio, 5 cuadros toman el antebrazo mientras la mano
    sube borrosa.
- Los otros videos del canal (2026-12-06): agentes revisaron los 44 restantes con una foto por segundo y encontraron
  146 glosas del vocabulario con letrero propio; la integrante eligió qué cortar, con indicaciones por seña (palabras
  compuestas como «Comedor» = MESA + COMER + SILLAS, frases, dónde empieza o termina). Ocho agentes cortaron 260
  señas con la misma regla y ella revisó cada una en video: **252 aprobadas** (8 rehechas en una segunda pasada) y 8
  descartadas (en «descartadas» del manifiesto, con el motivo: «Hasta luego» es HASTA y no NOS-VEMOS, dibujos que
  tapan las manos, señas que no se separan de la de al lado). MESA tiene dos señas en el canal y se guardan las dos.
  En total el canal da 268 señas de 173 glosas; tras la limpieza, la mediana de cuadros con mano es 0.97 y solo 3
  señas tienen mano en menos de la mitad de sus cuadros (NOSOTROS del video de pronombres, YO de Bebidas y ESCUCHAR).
- Revisión del 2026-12-08: BLUSA y PANTALÓN (video de ropa) pasan a «descartadas», porque la integrante prefiere
  las del canal C (P7): BLUSA se hace distinto en B y de PANTALÓN se queda la de C. Quedan **266 señas de 171
  glosas**. Las señas que siguen en ese video cambian de número (FALDA, VESTIDO, ROPA-INTERIOR y PIJAMA pasan de
  `/03`–`/06` a `/01`–`/04`); `web/revision_manos/` y los `*_sin_limpiar.npz` y `*_limpia.npz` siguen con los
  números de antes. `datos/secuencias_canal.npz` se volvió a extraer con el código actual (la copia anterior quedó
  en `datos/secuencias_canal_antes_correcciones.npz`). Contra `datos/secuencias_canal_limpia.npz`, 262 de las 266
  señas salen idénticas y las otras 4 son los 15 cuadros que cambia la regla `PEDAZO` del canal C (BIEN, PAPA,
  ANARANJADO y OREJAS). El archivo anterior era en realidad la extracción sin la limpieza de confusiones (igual,
  byte por byte, a `secuencias_canal_sin_limpiar.npz`): contra él cambian 64 señas, 298 cuadros (283 de la
  limpieza y 15 de `PEDAZO`).
- Uso: para el avatar (desde el 2026-12-08, después del canal C y de las grabaciones propias y antes que ITESO,
  CONADIS, el corpus22 y UAEMex; ver «Prioridad de los clips del avatar» y arriba las glosas de `CLIP_FIJO`). Para
  que la página los use hay que regenerar `modelos/animaciones.json` agregando `datos/secuencias_canal.npz` a
  `--secuencias`: es la extracción sin opciones, ya limpia; no las `*_sin_limpiar.npz`. Una persona y una repetición
  por seña: no sirve para evaluar el reconocimiento. Para entrenar: solo, en P15, no se demostró que ayudara;
  junto con las sesiones de p1 y p2, CONADIS y el canal C, P18 pasó (2026-12-09), así que entra a la receta de la página.
- Reproducir: `yt-dlp --js-runtimes node -f 134 -o "datos/crudos/canal_lsm/%(id)s.%(ext)s" <url>` y luego
  `python -m lsm.palabras.extraer canal resultados/canal_lsm_anotaciones.json datos/secuencias_canal.npz` (con la limpieza
  y sin acercamiento). Las cuatro versiones de `web/revision_manos.html` salen de extraer con `--sin-limpieza` (con y sin
  `--acercamiento`, en `datos/secuencias_canal_sin_limpiar.npz` y `datos/secuencias_canal_acercamiento_sin_limpiar.npz`),
  de `extraer limpiar` sobre cada una (`datos/secuencias_canal_limpia.npz` y `datos/secuencias_canal_acercamiento_limpia.npz`)
  y de `python -m lsm.palabras.revision_manos`, que escribe solo puntos en `web/revision_manos/`. El generador se niega si
  una base ya está limpia. Para que salgan los mismos archivos hacen falta los videos en `datos/crudos/canal_lsm/`: sin
  ellos los tiempos de cada cuadro son aproximados (cambian `t0` y `dt` en 66 de los 110 archivos de seña e `indice.json`)
  y la página ya no pone el video debajo de los puntos.

## P6. Palabras: corpus de 22 señas de la Universidad de Guadalajara (corpus22, solo validación)

- Fuente: «22 señas del vocabulario conversacional cotidiano de la LSM», Rafael Becerra Aguayo y Auria Lucia
  Jiménez Gutiérrez (Universidad de Guadalajara), Zenodo, https://doi.org/10.5281/zenodo.23744039 (publicado el
  2026-10-28). Licencia CC BY 4.0: se puede usar citando la fuente. Es el corpus del artículo que cita el README
  (doi:10.3390/app162211248). Dos zips, verificados con su md5: `DataSet_5_SIGNERS.zip` (45 MB, md5
  03ddbec46c180f9dfb65c85159b48c40) y `Supplementary_Materials.zip` (9.6 MB, md5
  c9e74ba5d68df530d945948470406972; las particiones y resultados de las 1,440 corridas del artículo, sin puntos).
- Son puntos de MediaPipe (Hand y Pose Landmarker en modo video), sin video ni caras, de 5 personas que el corpus
  llama S1–S5 (aquí c22_01 a c22_05). Cada clip trae sus puntos normalizados (menos el punto medio de los hombros
  y entre su ancho), el origen y la escala para deshacerlo, qué se detectó en cada cuadro y cuántos cuadros son.
- Qué entra: 9 de sus 22 señas son glosas nuestras: AYUDAR, BIEN, CASA, COMER, EL, GRACIAS, TU, YO y
  COMO-PREGUNTA (su «cómo»; que sea la pregunta es suposición). Las otras 13 (AHORA, HOLA, NO…) no están en el
  vocabulario. Son 687 señas, muy desbalanceadas: c22_01 360 (40 por glosa), c22_02 63, c22_03 69, c22_04 46
  (no tiene TU ni YO) y c22_05 149. No hay duplicados exactos entre ellas. El `conteo_persona_clase.csv` del zip
  no cuadra con los archivos en 7 celdas de nuestras glosas (por ejemplo, BIEN de S5: dice 12 y hay 19); se usan
  los archivos.
- Conversión (`importar_corpus22`): deshace la normalización como dice el LEEME del zip y arma cada clip como una
  repetición de una sesión de `web/grabar.html`, que pasa por `importar_propios` igual que nuestras grabaciones.
  Da los mismos puntos (glosas, cuadros y coordenadas, diferencia 0) que el convertidor `corpus22_a_sesion.py`
  del zip que se descargó el 2026-12-07; el .npz que sale de nuestras sesiones y el que sale de las suyas son
  iguales. De la pose vienen ojos, hombros, codos y muñecas; la nariz no, así que N15 (`nariz=True`) no aplica.
- Proporción del video: no viene en el corpus. Se usa 16:9 para las cinco personas. La forma de las manos estima
  1.81, 2.0, 1.95, 1.81 y 1.78, pero la curva es casi plana cerca de 16:9 y 2.0 es el tope de la búsqueda; 4:3
  queda peor en las cinco. Las sesiones del zip ya traían 16:9 (aunque su LEEME dice que el aspecto se estimó).
  Casi no importa: con lo estimado, el top-1 del modelo publicado cambia a lo más 2 señas por persona y el macro
  queda igual (`resultados/corpus22_validacion.json`).
- Cómo viene: mediana de 60 a 73 cuadros por seña (de 4 a 150; en T5, 88), alguna mano en 62–78 % de los cuadros
  (c22_01: 95 %; en T5, 92 %) y hombros en casi todos. El video no está en espejo (el hombro izquierdo de la
  persona queda a la derecha de la imagen, como en nuestra webcam). c22_01 sale zurda; da igual, porque la entrada
  se espeja según la mano dominante. El encuadre cambia de un clip a otro de la misma persona (el centro de los
  hombros se mueve 0.58–0.85 anchos de hombro; en T5, 0.11–0.24), así que, como en CONADIS y el canal, no se usa el
  centro de respaldo por persona (`conjunto.centros_por_persona`).
- ¿Se cruza con otros datos? Son personas de la Universidad de Guadalajara: no son las de la prueba final (p4,
  uaemex-10 y 11), ni p1 y p2, ni el CICESE (Ensenada). ITESO también es de Guadalajara y no dice quién es quién,
  así que no se puede descartar del todo que alguien salga en los dos.
- Modelo publicado (`modelos/palabras.json`, sin adaptar, top-1 entre las 280 glosas): 0.239, 0.349, 0.406,
  0.413 y 0.282 de c22_01 a c22_05 (macro por persona 0.338). Reproduce la medición que venía en el LEEME del zip
  (0.24, 0.35, 0.41, 0.41, 0.28), y la red con la entrada que arma Python desde el .npz da exactamente lo mismo
  que la tubería de la página. El CICESE entrena 5 de estas 9 glosas (AYUDAR, CASA, EL, GRACIAS y YO); BIEN y
  COMO-PREGUNTA solo vienen de ITESO.
- Uso: **solo validación**, junto con T5 (`src/lsm/palabras/experimentos/validacion.py`, desde N20; decidido el
  2026-12-07). El LEEME del zip pide usarlo para una sola cosa (entrenar, validar o examinar), así que nunca
  entrena ni sirve de examen. Antes de esto solo se había usado para medir el modelo publicado.
- Avatar (2026-12-08): la integrante lo puso con los datasets en la prioridad de los clips (`animaciones.PRIORIDAD`,
  igual que ITESO y CONADIS). Sacar un clip para el avatar no toca la validación: no cambia el `.npz` ni lo que lee
  `validacion.py`. El generador ya lo lee bien (su dataset `corpus22`, sus personas `corpus22-c22_01`…, su 16:9 y
  c22_01 zurda, que se espeja), pero **hoy no da ningún clip**: solo trae los puntos de la imagen, no los 3D
  («world») de las manos, y la forma de la mano del avatar sale de esos. Sin el filtro, sus clips salían con mano en
  0 % de los cuadros (la página pone la mano relajada todo el clip), así que `candidatos_por_glosa` deja fuera los
  clips sin puntos 3D (`tiene_forma_3d`; en los demás orígenes no quita ninguno). Tampoco ganaría hoy en ninguna de
  sus 9 glosas: AYUDAR está fijada en ITESO, CASA la trae el canal B y las otras siete (COMO-PREGUNTA incluida, que
  nadie del equipo grabó) el canal C. Para usarlo habría que armar la forma de la mano con los puntos de la imagen,
  como ya se hace con las letras, y averiguar a cuántos cuadros por segundo se grabó (el corpus no lo dice; el
  avatar lo reproduciría a 15).
- Los zips y los puntos se quedan en `datos/crudos/corpus22/` y `datos/secuencias_corpus22.npz`, fuera de Git.
  Reproducir: bajar los dos zips de Zenodo, descomprimir las carpetas `Interprete_*/{ayudar,bien,casa,comer,el,`
  `gracias,tu,yo,como}` de `DataSet_5_SIGNERS.zip` en `datos/crudos/corpus22/zenodo/extraido/` y correr
  `python -m lsm.palabras.importar_corpus22 datos/crudos/corpus22/zenodo/extraido --sesiones
  datos/crudos/corpus22/sesiones` (los pasos de la medición están en `revisar_corpus22.py`).

## P7. Palabras: shorts de un segundo canal de enseñanza de LSM (alias C)

- Fuente: shorts públicos (videos verticales cortos) de otro canal de YouTube de enseñanza de LSM, usados con
  autorización por escrito de su dueña (2026-12-08), con la misma condición que el canal B y CONADIS: en el repo
  solo está `resultados/canal_c_anotaciones.json`, sin caras, video, títulos ni nombres (ni el del canal). Los
  videos se quedan en `datos/crudos/canal_c/` y los puntos en `datos/secuencias_canal_c.npz`, fuera de Git. La
  intérprete es la alias C; en dos shorts tiene el pelo claro y otro fondo, y la integrante confirmó (2026-12-08)
  que es la misma persona.
- Qué hay: **108 señas de 86 glosas en 80 shorts** (casi todos de 720×1280, 30 fps): familia, verbos, colores,
  tiempo, meses, días de la semana, saludos, pronombres y ropa. Son las 88 señas de 69 glosas en 60 shorts que
  quedaron después de la revisión del 2026-12-08, más 20 de los 22 shorts que al principio no se pudieron bajar
  (YouTube pidió iniciar sesión) y que se bajaron el mismo día (ver abajo). `sin_bajar` del manifiesto quedó vacío.
- Cortes: la regla del canal B (la primera vez que se hace la seña, de que sube la mano a justo antes de repetirla
  o bajarla; en las quietas, la subida más ~1 s; fuera las letras y números que se muestran antes). Cuando la seña
  repite su movimiento sin pausa, el corte lleva los mismos ciclos que la misma seña en B: dos toques en TIO, PRIMO
  y SOBRINO, un giro en los meses (como los 12 de B), un trayecto en MUJER y HIJO, dos cierres en APRENDER y
  ANARANJADO, dos veces en ADIOS; si B no la tiene, los dos primeros ciclos (BEBE). La nota de cada seña dice hasta
  dónde iría con todas las vueltas. 20 glosas salen dos o más veces (los días, AZUL, la familia, NOS-VEMOS) y se
  guardan todas.
  Descartadas (en el manifiesto, con el motivo): «Hasta pronto» y «Hasta luego» (son HASTA, no NOS-VEMOS, como en
  B), ELLA y GRACIAS del short de familia, GRACIAS de ropa (incompleta), ARREGLAR y ESCRIBIR (MediaPipe no sigue la
  mano que se mueve: no sirven para el avatar), una canción de comida (no enseña señas: ninguna se ve clara como
  COMER) y, por la revisión de la integrante, BUENAS-TARDES y «Señor» (no es HOMBRE). «Naranja» sí va como
  ANARANJADO.
- Revisión de los cortes (2026-12-08): la integrante revisó los 90 cortes con la detección final, en una página
  local con el video, y se corrigieron 25 con la regla del proyecto: la seña va desde que empieza su movimiento (no
  mientras solo enseña la configuración de la mano, la letra o la seña anterior) hasta que acaba el movimiento
  completo, y si el movimiento se hace dos o tres veces seguidas es la misma seña, no una repetición. En esas señas
  esto reemplaza la regla de igualar los ciclos con B. Donde ella dio el cuadro de la página en que empieza la seña
  (NOVIO, LUNES, MIÉRCOLES, VIERNES, SÁBADO y DOMINGO del short de la semana, ELLA y ELLAS) se tomó ese tiempo; en
  las demás se miraron hojas de contacto y la trayectoria de la mano: los doce meses empiezan justo antes del primer
  giro y llevan todos sus giros (tres en la mayoría y dos en MAYO; en ABRIL, tres vueltas, y en MARZO, tres
  golpecitos); BLANCO lleva sus dos pasadas, ABUELO sus tres vueltas de la mejilla a la barbilla, MARTES la media
  vuelta final, CAFÉ empieza con la mano de abajo ya puesta y ELLOS, después del barrido a la altura del pecho, lleva
  los dos barridos iguales señalando hacia abajo (acaba en 11.33 s, cuando termina el segundo). Cada nota dice qué
  cambió. Al volver a extraer, solo cambian esas 25 señas; las otras 63 salen idénticas.
- Los 22 shorts que faltaban (2026-12-08): se bajaron después y dos agentes los cortaron directamente con esa regla
  corregida (hojas de contacto y trayectoria de la mano). Salen **20 señas de 20 glosas, una por short**: LIMPIAR,
  ESCUCHAR, ORDENAR, CLARO, AZUL, COLORES, DORMIR, DAR, CORRER, CERRAR, CALLAR, BORRAR, BAILAR, AYUDAR, ABRIR, AYER,
  LUNES, NOS-VEMOS, GRACIAS y BUENAS-NOCHES (17 glosas que C no tenía). Llevan `espejo` 16 de ellos: si la mano que
  hace la seña sale del lado derecho de la imagen y, en los cuatro de seña simétrica (CLARO, DAR, CORRER y CERRAR),
  porque son de la misma serie (mismo fondo y logo) que los demás volteados. No se cortaron «Hasta luego» (es HASTA,
  como decidió la integrante) ni la canción de comida; dentro de los cortados tampoco CIELO (no está en el
  vocabulario), la segunda forma de ESCUCHAR ni las otras dos formas de ABRIR (la nota dice dónde están). Dudas
  anotadas: el final de ORDENAR (3.0 s, o 2.5 s si apartar la O no es parte de la seña), CORRER (las dos O van al
  centro y regresan a la vez; el de B son puños que suben y bajan alternados), cuál forma de ESCUCHAR usar y
  BUENAS-NOCHES (de sus 3.27 s, unos 1.4 s no son movimiento de la seña: la mano abajo esperando y la G quieta con
  su letrero, como en la BUENAS-TARDES que se descartó; falta que la integrante decida si se descarta). Al
  volver a extraer el canal completo, las 88 señas de antes salen idénticas (puntos de cuerpo y manos, cuadro por
  cuadro; la copia anterior es `datos/secuencias_canal_c_antes_22.npz`).
- Limpieza, la de B con lo que cambia en estos videos (revisado dibujando las manos sobre los cuadros):
  - **Espejo**: en 50 shorts (34 de la primera tanda y 16 de los 22) la mano que hace la seña sale del lado derecho
    de la imagen; en los demás, del
    izquierdo, como una diestra sin espejo (de enero a marzo firma con la mano de la izquierda de la imagen y de
    abril a diciembre con la de la derecha: esos parecen guardados en espejo). Esos videos llevan `espejo` y
    `extraer.py` voltea cada cuadro antes de MediaPipe, después de `tapar` (las cajas van en coordenadas del video).
    Así la mano dominante queda en la ranura derecha, como suponen la limpieza (`DOMINANTE_CANAL`) y el avatar
    (que elige la mano dominante por persona). Medido con los 93 cortes de antes de la revisión: sin voltearlos la
    limpieza movía 143 manos contra 53 y en las señas de una mano la dominante quedaba en la ranura izquierda. La
    integrante confirmó el volteo (2026-12-08).
  - **Piel**: el filtro de B (rango fijo y color de las mejillas) sirve sin cambios: con los cortes corregidos quita
    50 detecciones, casi todas falsas (como el emoji junto a la palabra en NOVIO, en 22 cuadros). Pierde unos pocos cuadros de manos
    reales con luz de color (2 de BIEN con pared turquesa, 3 de la palma sobre la blusa azul en AZUL); bajar el
    umbral a 0.3 dejaría entrar textos de la parte de abajo (0.31–0.41). En los 20 cortes nuevos quita 15 más y solo
    2 son falsas (en la blusa); las otras 13 son manos reales: la palma de abajo de canto o tapada por la otra mano
    (BORRAR 6 cuadros, LIMPIAR 3, con 0.39–0.50) y manos borrosas al moverse (BAILAR 2, AZUL de azul cielo 1,
    GRACIAS 1). Tampoco ahí se bajó el umbral.
  - **Tapar**: el dibujo del pantalón en PANTALON (daba una mano falsa en la ranura del otro brazo); en los siete
    días del short de días de la semana, la esquina de abajo a la derecha, donde asoma el antebrazo que descansa y
    MediaPipe lo tomaba por mano izquierda (hasta en 82 % de los cuadros; el filtro de piel solo lo quitaba a veces);
    y en PAPA, MAMA y HERMANA del short de familia, la panza descubierta, donde MediaPipe veía una mano chica junto
    al ombligo y la ponía como la otra mano (con una caja solo sobre el ombligo aparecía en la orilla de la caja).
    No se tapa en BEBE, que mece los brazos a esa altura. Tapar los emojis de ADULTO y ABUELO, como proponían los
    cortes, no hace falta con la detección final, y en ADULTO la caja gris agregaba una mano falsa junto a ella.
    En los 20 cortes nuevos no hizo falta tapar nada: ningún letrero, logo, palabra ni emoji dio manos falsas. En
    BAILAR la palabra roza la mano, pero taparla taparía también la mano.
  - **Acercamiento** (por video, `acercamiento` en el manifiesto): solo en los dos donde la intérprete sale lejos.
    En ESPOSO, sin él MediaPipe veía una sola mano al juntarse las dos; con él se ve también la que agarra la
    muñeca. En PANTALON se ven las dos manos en la cadera. Mirado en los cuadros, cada color sigue a la misma mano
    y no aparecen copias. En los de cámara cerca agrega copias de la misma mano y en el de familia casi no cambia.
    En los nuevos se probó en siete (BAILAR, AYUDAR, ABRIR, CLARO, BORRAR, LIMPIAR y GRACIAS): solo cambia BAILAR
    (las dos manos de 49 % a 59 % de los cuadros) y ahí agrega cambios de lado y copias, así que no se usa.
  - `manos_juntas` en AMAR (las manos cruzadas sobre el pecho) y en AZUL del short de azul cielo (la A se desliza
    apoyada sobre la palma; sin la marca, la limpieza quitaba la palma, que es real, en los dos últimos cuadros).
  - `acomodar_manos` tiene una regla nueva (`PEDAZO`): sin la otra muñeca y con dos manos, si una es un pedazo de la
    otra (4 o más veces más chica y dentro de ella) se queda la entera cuando su tamaño sigue al de la mano anterior.
    Arregla 3 cuadros (el final de BIEN, donde quedaba una manita en la punta de los dedos).
    En B cambia 15 de sus 7601 cuadros (BIEN, PAPA, ANARANJADO y OREJAS), todos hacia la mano entera;
    `datos/secuencias_canal.npz` se regeneró el 2026-12-08 (ver P5).
    En los 20 cortes nuevos, el acomodo quita 13 manos: 7 son la misma mano dos veces (LUNES, BUENAS-NOCHES) y 6 son
    manos reales en la orilla del cuadro al final de CLARO y de ABRIR (3 y 3), porque la pose pone esa muñeca apenas
    fuera del cuadro y la regla de la muñeca que no se ve deja solo la dominante. Con las marcas del manifiesto no se
    arregla.
  - La limpieza de confusiones (encendida, como en B) cambia 53 manos en 19 señas (sobre todo tramos cortos en la
    ranura del otro brazo y copias de la misma mano; de ellas, 5 en 3 de las señas nuevas: copias en BAILAR y DORMIR
    y el cruce de las manos en CLARO). Al final quedan dos cuadros con señal de confusión: BEBE en cuna y uno de AZUL
    de azul cielo, donde la pose duda de qué brazo es la palma (mirado en el cuadro, está bien).
  - Resultado: ninguna seña tiene la mano dominante (la de la ranura derecha, en el `.npz` final) en menos de la
    mitad de los cuadros; las que menos, BAILAR (0.62: las manos van muy abajo, borrosas y en la orilla, y falta
    alguna en 20 de sus 39 cuadros), LEER (0.64), ESPOSO (0.72) y COMER (0.73: la mano entra tarde).
- Uso: para el avatar, antes que cualquier otro origen (persona `canal-C` en `animaciones.PRIORIDAD`; decisión de la
  integrante, 2026-12-08, ver «Prioridad de los clips del avatar»): si C trae la glosa, gana a las grabaciones propias
  y al canal B. Con los `.npz` del 2026-12-08, C da 84 glosas: de sus 86, AYUDAR sigue fijada en ITESO y BUSCAR sigue
  en B, porque su único clip de C no pasa el filtro de mano levantada (`MINIMO_ARRIBA`). Antes, con B antes que C y las
  propias antes que los dos, C solo llenaba lo que no traían ni B ni las propias (ADULTO, ESPOSO, BEBE, LLORAR, BLUSA,
  ORDENAR, CLARO, CALLAR y BORRAR). Además, `animaciones.CLIP_FIJO` fija cuatro glosas en clips de C: elige ese clip
  entre los de C de la glosa, sin el filtro de mano levantada, y lo usa entero:
  - PAPA: la integrante pidió una sola mano, y las grabaciones propias levantaban las dos. Se eligió el short suelto
    (`Zav7eyTr6po/00`): la mano en P sube de abajo directo a la barbilla y la otra se queda abajo. MediaPipe la ve en un
    solo cuadro y la limpieza lo quita, así que en el avatar sale sin mano izquierda. El otro PAPÁ de C viene de la
    frase «Tengo papá»: empieza con la mano ya en el pecho y pone el índice en los labios. El de B
    (`TzfEPqQtYFc/04`, el que ganaba sin fijar cuando B iba antes que C) también es de una mano, pero empieza donde
    acaba de deletrear la P, a un lado de la cara, y la mano cruza de lado hasta la barbilla: ese movimiento viene del
    deletreo. La integrante confirmó el short suelto de C (2026-12-08).
  - MAYO: la integrante pidió que gane la de C.
  - PANTALÓN: va fijado porque se hace a la altura de la cadera, y el filtro de mano levantada (`MINIMO_ARRIBA`,
    pensado para las fotos de UAEMex) lo quitaría. Se usa entero (19 cuadros): el recorte del reposo lo dejaba en 9,
    y en el avatar la mano izquierda no hacía la bajada.
  - CORRER: la integrante la eligió sobre la de B, que se hace distinto.
  Con la prioridad nueva, las glosas de los 25 cortes corregidos en la revisión ya salen de C (con B antes, solo
  llegaba MAYO). Si C trae la glosa dos veces y los dos clips empatan en reposo y encuadre, el medoide no decide (los
  dos suman la misma distancia y ganaba el primero del `.npz`): gana el short de una sola seña sobre el corte de una
  frase o de un video con varias (`animaciones.CANALES_DE_SHORTS`, en `elegir_candidato`), como eligió la integrante
  en PAPÁ. Así salen de su short los siete días (LUNES también, no del video de la semana), APRENDER, BEBE, ESPOSO,
  FAMILIA, HERMANO, MUJER, NIÑO y NOS-VEMOS (el de la frase «mujer bonita» acaba borroso). El único empate que queda
  es YO, con sus dos clips de videos con varias señas: decide el orden del `.npz` y sale la Y de los pronombres
  (`5z9sla0NaA4/00`). MAMÁ sale de la frase porque su corte acaba en reposo. CLARO y BORRAR ya los vio la integrante
  en la página (2026-12-08: se ven bien), aunque CLARO tiene las dos manos solo en 8 de sus 14 cuadros (MediaPipe ve
  una sola cuando se cruzan, cuadros 5–7, y el acomodo quita la de la orilla en los 3 últimos) y BORRAR pierde la
  palma en 6 de 27 (filtro de piel). AYUDAR sigue fijado en ITESO (`iteso-0/Ayudar/32`): comparados en los cuadros, el
  de ITESO tiene la seña más completa (la A sobre la palma sube hasta la barbilla y regresa; las muñecas suben media
  anchura de hombros) aunque MediaPipe pierde una mano en 6 de los 20 cuadros de la seña; el de C es más nítido (la A
  se ve en todos los cuadros) pero el corte dura 0.6 s, el movimiento es corto y casi todo hacia la cámara, y la palma
  no se ve en los 3 primeros cuadros. Para que la página lo use hay que agregar `datos/secuencias_canal_c.npz` a
  `--secuencias` al regenerar `modelos/animaciones.json`. Una persona y una muestra por aparición: no sirve para
  evaluar el reconocimiento. Desde P18 (2026-12-09, pasó) entrena junto con las sesiones de p1 y p2, CONADIS y el
  canal B (las 108 señas del manifiesto del PR #80).
- Reproducir: bajar cada short (`yt-dlp --js-runtimes node -f "bv*[ext=mp4]" -o "datos/crudos/canal_c/%(id)s.%(ext)s"
  https://www.youtube.com/shorts/<id>`; si YouTube pide iniciar sesión, como pasó con 22, hacen falta las cookies de
  una sesión, con permiso de la integrante) y `python -m lsm.palabras.extraer canal resultados/canal_c_anotaciones.json
  datos/secuencias_canal_c.npz` (el manifiesto dice su carpeta de videos). Para limpiar aparte un .npz extraído con
  `--sin-limpieza`: `python -m lsm.palabras.extraer limpiar entrada.npz salida.npz --manifiesto
  resultados/canal_c_anotaciones.json`.

## Vocabulario

`src/lsm/palabras/vocabulario.csv` asigna a cada clase una glosa en español y sinónimos (para la
voz). Lo tradujimos nosotros desde los nombres en inglés de UAEMex y los nombres en español de
ITESO, así que puede tener errores. Las glosas que aparecen en los dos datasets se unen; la
misma glosa puede tener variantes regionales distintas.

## Herramientas

- MediaPipe Python `mediapipe==1.2.3` (Apache 2.0, publicado el 2026-11-11), con ruedas `py3` para
  macOS arm64, Linux x86_64/aarch64 y Windows.
- Web: `@mediapipe/tasks-vision@1.2.3` (Apache 2.0).
- Modelo `hand_landmarker.task`: 7.8 MB (más de 5 MB, **nunca va al repo**). La página oficial lo
  enlaza en https://huggingface.co/litert-community/MediaPipe-HandLandmarker-Full ; también responde
  `storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task`.
  Licencia del modelo: sin verificar (falta leer la tarjeta del modelo).
- Modelo `pose_landmarker_full.task`: 9,398,198 bytes, bajado de
  `storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/latest/pose_landmarker_full.task`.
  También va en `modelos/` y nunca al repo.
- Lateralidad: según la documentación, izquierda y derecha son las del sujeto, y una imagen reflejada
  invierte la etiqueta. Hay que probarlo con la cámara en modo espejo.

## Trabajo previo (pendiente de leer)

- Gortarez-Pelayo, Navarrete-López, López-Nava, «Enhancing Keypoint Selection for Hand Model in
  Recognition of Mexican Sign Language Alphabet», *Computación y Sistemas*: **no lo encontramos todavía**
  (ni URL ni DOI); no citaremos su F1 hasta leerlo.
- daktilos.cicese.mx: el certificado TLS del sitio falló al consultarlo; sin verificar.

## P8. Palabras: un video de un diccionario de señas (alias D, solo CARPINTERO)

- **Qué es:** un solo video público de un canal de YouTube con un diccionario de señas, usado con autorización
  por escrito de su dueña, con la misma condición que los canales B y C y que CONADIS: en el repo no hay caras,
  video, títulos ni nombres; solo `resultados/canal_d_anotaciones.json` y, fuera del repo, los puntos
  (`datos/secuencias_canal_d.npz`; el video en `datos/crudos/canal_d/`). El intérprete es «alias D».
- **Por qué uno solo:** las señas del canal son venezolanas y pueden cambiar respecto a la LSM. La integrante eligió
  solo este video para CARPINTERO, porque el clip del canal B se veía mal; el tramo (de 0 a 3 s) lo dio ella.
- **Limpieza:** la misma del canal. El dibujo del carpintero junto al intérprete no se detecta como mano (tapándolo
  sale igual), así que no se tapa; sin acercamiento (solo agregaba una mano en un cuadro); la limpieza de
  confusiones no cambia ningún cuadro. Revisado dibujando las manos sobre los cuadros.
- **En el avatar:** `animaciones.CLIP_FIJO` fija CARPINTERO en este clip (antes estaba en `REPETICION_FIJA`; ahora
  gana a cualquier otra fuente). En `animaciones.PRIORIDAD` el canal D va al final, debajo de UAEMex: solo entra por
  `CLIP_FIJO` y por su cuenta no le gana a ningún otro origen. Para usarlo hay que agregar
  `datos/secuencias_canal_d.npz` a `--secuencias`; sin él, el generador avisa y decide la regla normal (el clip del
  canal B).

## Prioridad de los clips del avatar

`modelos/animaciones.json` toma cada glosa de un solo clip. Si varios orígenes traen la glosa, decide una sola tabla,
`animaciones.PRIORIDAD` (orden de la integrante, 2026-12-08, al revisar la ronda 4 del avatar):

1. Canal C (P7).
2. Nuestras grabaciones (`propio`, con las sesiones p4 de la prueba final por el acuerdo B1: el avatar no entrena la
   red).
3. Canal B (P5).
4. Datasets de video continuo, empatados: ITESO (P2), CONADIS (P3, solo en `CONADIS_EN_AVATAR`) y el corpus22 (P6,
   que hoy no da clips porque no trae puntos 3D de las manos).
5. UAEMex (P1, fotos sueltas).
6. Canal D (P8): solo por `CLIP_FIJO`.

Por encima de la tabla, `animaciones.CLIP_FIJO` fija el clip de siete glosas que la integrante eligió mirando el
avatar (PAPA, MAYO, PANTALÓN y CORRER del C; AYUDAR y CONSTRUIR de ITESO; CARPINTERO del D). Con la misma prioridad
deciden el reposo, el encuadre, el short de una sola seña (si quedan dos clips del C; ver P7) y el medoide. Antes
(decisión del equipo, 2026-12-07) iban las propias, luego el canal (B antes que C), los datasets y UAEMex. Con el
cambio, en la vista previa de la ronda 5 pasan al canal C 71 glosas: 42 que salían de B y 29 de grabaciones propias (4
de ellas de p4). Las grabaciones propias quedan solo en BUENAS-TARDES y POR-FAVOR, pero siguen contando para
`--min-glosas-propias`, que cuenta las glosas con grabación propia aunque gane otro clip.

En la página, la tabla de señalar (`web/senalar.js`, N17) solo corrige los clips con que se midió
(`ORIGENES_PROBADOS` y el campo `origenes` de cada entrada). Antes daba por medidos todos los canales y corregía
también los del C sin haberlos medido; ahora del C solo corrige TU, EL y ELLOS, que pasan la prueba «con los datos de
verdad» de `tests/web/senalar.test.mjs`. YO, ELLA, ELLAS, USTEDES y NOSOTROS del C salen como en el clip: YO (mano
en Y), USTEDES (mano plana, palma arriba) y ELLAS (con la marca de mujer) se hacen con otra forma que la de la tabla,
y en ELLA y NOSOTROS la corrección no llega (ELLA: el señalar al lado dura tres cuadros y no tiene ventana; NOSOTROS:
la punta queda a 8.6 mm del pecho en la mediana). Sin la tabla, la punta de esos clips queda lejos del cuerpo
(YO a ~3 cm del pecho, ELLA a ~16 cm de la barbilla): hay que enseñárselos a la integrante, y si los quiere como
antes, fijar en `CLIP_FIJO` los clips del B (o la grabación propia de YO), que la tabla sí corrige.

## P9. Palabras: un video de cada uno de dos canales más (alias E y F, solo CONSTRUIR y DEPORTE)

- **Qué es:** un solo video público de cada canal, usado con autorización de sus dueños (confirmada por la integrante
  el 2026-12-08), con la misma condición que los canales B, C y D y que CONADIS: en el repo no hay caras, video,
  títulos ni nombres; solo `resultados/canal_e_anotaciones.json` y `canal_f_anotaciones.json` y, fuera del repo, los
  puntos (`datos/secuencias_canal_e.npz`, `secuencias_canal_f.npz`; videos en `datos/crudos/canal_e/` y `canal_f/`).
- **CONSTRUIR (E):** el intérprete hace la seña completa dos veces (de frente y luego de lado); se corta la primera,
  de 0.13 a 1.55 s, con acercamiento (agrega manos reales que el cuadro entero no veía, sin copias). En el canal B
  CONSTRUIR es otra forma (las manos se apilan) y casi no se movía; el de ITESO metía un brazo en la panza.
- **DEPORTE (F):** de 24 a 27 s, como lo dio la integrante, con `manos_juntas` (al cruzarse, la regla de las encimadas
  quitaba la mano izquierda, que era la bien detectada).
- **En el avatar:** `animaciones.CLIP_FIJO` fija CONSTRUIR y DEPORTE en estos clips; en la tabla `PRIORIDAD`, los
  canales E y F (como el D) van al final y solo entran por el clip fijado.

## P10. Avatar: grabaciones de cinco personas nuevas (p5–p9), solo como clips

- Sesiones de `web/grabar.html` del 2026-12-08 de cinco personas nuevas (alias p5 a p9; ninguna reservada). Quedan 692
  repeticiones de 32 glosas: p5–p8, las 11 de T5 y las 21 de los propios viejos; p9, solo las 11 de T5. Se quitaron
  3 repeticiones de p6 cortadas o mal etiquetadas y un archivo duplicado.
- Desde P18 son la validación del reconocedor (ver P11), así que
  **no entran a ningún `.npz` de entrenamiento**: se importan aparte, a `datos/secuencias_p5p9_avatar.npz`, solo para
  pasarlas a `animaciones --secuencias` como grabaciones propias (no entrenan nada).

## P11. Palabras: grabaciones de 5 personas nuevas (p5 a p9: validaron P18 y desde N25 entrenan el modelo de la página)

- **Qué es:** sesiones de `web/grabar.html` de 5 personas nuevas y distintas, grabadas el 2026-12-08 (la integrante
  confirmó que no son nadie del equipo ni del corpus22). En el repo solo van sus alias (p5 a p9); los JSON se quedan
  fuera de Git (`datos/propios_p5p9_validacion/`) y los puntos en `datos/secuencias_p5p9_validacion.npz`.
- **Qué hay:** 22 sesiones, **692 señas**: p5, p7 y p8, 160 cada una, y p6, 157 (32 glosas × 5: las 11 de T5 y las 21 del
  dataset propio anterior: días, enero a junio, familia, ADIOS, COMER, DORMIR y YO); p9, 55 (solo las 11 de T5).
  Todas pasan `revisar_sesion` (5 repeticiones por glosa, ninguna cortada a 150 cuadros, ninguna vacía, cuerpo en todos
  los cuadros) y las 32 glosas están en la red.
- **Revisión (con monitos, sin correr la red):** un archivo venía duplicado (`… (1).json`, idéntico) y se borró. En la
  sesión `sesion_p6_2026-12-08-23-08` p6 hizo una pausa entre BUENAS y TARDES y la página la cortó en dos: las
  repeticiones 2 y 13 (BUENAS-TARDES) solo traen BUENAS (26 y 19 cuadros; las completas, 72–83) y la 3 (con etiqueta
  BUENAS-NOCHES) es la mitad TARDES de la 2. Las tres están en `importar_propios.DESCARTADAS` con su motivo. La
  primera repetición de cada sesión suele ser algo más larga (la persona se acomoda) y los cuadros por segundo cambian
  entre sesiones (23–37): no se quitó nada por eso.
- **Uso:** **solo validación**, desde P18 (`experimentos/validacion.py`: `ARCHIVOS_P18`, `es_validacion_p18`), junto
  con el corpus22, que sigue siendo solo validación por su LEEME. Ahí las sesiones de T5 de p1 y p2 dejan de validar
  y P18 las probó en el entrenamiento y pasó, así que entran a la receta de la página (`datos/secuencias_p1p2_entrenamiento.npz`, las 13 sesiones de p1 y p2: 760
  señas). N20 y P17 no cambian (T5 + corpus22). También sirven de clips para el avatar, que no entrena la red.
  Ninguna está reservada para la prueba final. **Desde N25 (2026-12-09) entrenan el modelo de la página**: P18 ya
  eligió con ellas, y el modelo final se reentrena con entrenamiento + validación (`experimentos/n25_pagina_a.py`).
  Desde ahí ya no sirven para medir ese modelo.
- **Reproducir:** `python -m lsm.palabras.importar_propios datos/propios_p5p9_validacion/*.json --salida
  datos/secuencias_p5p9_validacion.npz` y, para P18, `python -m lsm.palabras.importar_propios datos/propios/*.json
  datos/propios_t5_validacion/*.json --salida datos/secuencias_p1p2_entrenamiento.npz`. Los canales que usa P18 son
  `datos/secuencias_conadis.npz` (9 señas), `datos/secuencias_canal.npz` (266, la extracción ya limpia) y
  `datos/secuencias_canal_c.npz` (108: el manifiesto del PR #80, con los 22 shorts que faltaban).
  Las huellas de los 10 archivos están en `p18_mas_datos.HUELLAS` y en `docs/P18_INSTRUCCIONES.md`.
