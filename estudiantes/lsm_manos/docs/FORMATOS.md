# Formatos entre Python y la página

Python genera estos archivos y la página web los lee. Los que van en `modelos/` no se suben a git: se generan con los comandos del README.

## `modelos/animaciones.json`: de las glosas a las manos del avatar

Python (`lsm.palabras.animaciones`) elige, para cada glosa, la repetición más representativa: el medoide, es decir, la grabación más parecida en promedio a las demás de esa glosa. En UAEMex (fotos sueltas, donde MediaPipe a veces voltea la mano) se elige, entre el medoide y las repeticiones casi igual de típicas que sí se mueven, la más creíble: la de menos giros bruscos, muñeca doblada más de 70° y mano ausente (`mas_plausible`, N12). No se promedian grabaciones porque el promedio emborrona la seña. El orden de los orígenes es una sola tabla, `animaciones.PRIORIDAD`: el canal C, nuestras grabaciones de webcam (`propio`, pasadas de 30 a 15 fps), el canal B, los videos de ITESO y CONADIS (y el corpus22) y al final las fotos de UAEMex, que se estiran a 30 cuadros (detalles en `docs/DATOS.md`, «Prioridad de los clips del avatar»); al estirarlas, el giro de la mano se interpola con slerp y la forma en su propio marco, para que la mano no se encoja.

`revisar_animaciones.py` reporta `clips_por_origen` y
`duracion_mediana_cuadros_por_origen` en su JSON y en la terminal. Que se
pasaron las sesiones propias no se comprueba con `clips_por_origen.propio`:
desde la prioridad del 2026-12-08 el canal C va antes que lo propio y, con los
`.npz` de los canales, solo BUENAS-TARDES y POR-FAVOR (de p4) eligen un clip
propio; sin las sesiones p4, ninguna. Lo comprueba `--min-glosas-propias` del
generador, que cuenta las glosas con grabación propia entre las candidatas
aunque gane otro clip (el canal C o `CLIP_FIJO`). La duración propia conserva
la variación de las grabaciones al pasar de 30 a 15 fps; solo UAEMex usa 30
cuadros fijos.

La regeneración local con once sesiones está documentada en
`resultados/b12_sesiones_595.json` (nombres, alias, recuentos y huellas, sin
puntos corporales) y `resultados/revisar_animaciones_b12_595.json` (huella del
modelo y métricas). Produjo 36 glosas de origen propio sobre 263. La versión
publicada anteriormente usa 485 repeticiones y tiene otra huella; para publicar
la nueva hay que distribuir su `animaciones.json` y actualizar la huella de
`lsm.descargar_modelos` en el mismo cambio.
`resultados/b12_p4_11_glosas.json` confirma que las 11 glosas de la sesión p4
eligen clips propios en el modelo nuevo (con la prioridad de entonces). Con la
del 2026-12-08 ya no: de esas 11, ADIOS, BUENAS-NOCHES, BUENOS-DIAS, EL, ELLA,
GRACIAS, NOS-VEMOS, TU y YO salen del canal C, y solo BUENAS-TARDES y
POR-FAVOR siguen propias.
**Animación nueva del 2026-12-09** (huella `c4a974f601c9e81d`, 280 glosas): es la vista previa que revisó la
integrante con el código de la ronda 5 de N18 (prioridad canal C > propias > canal B > datasets, clips fijados
a mano, canales B–F y p5–p9). No sale idéntica del generador: el origen de cada glosa y las diferencias están en
`resultados/animaciones_2026-12-09_origenes.json`. Para publicarla, Alexis pone el archivo en `modelos/` y corre
`lsm.publicar_demo`; la huella de `lsm.descargar_modelos` ya es la nueva.

Antes, la demo pública se comprobó con la huella `d081e13767e4d78e`: aún usa la
versión de 485 repeticiones, pero ya tiene 36 glosas propias y las 11 de p4.
El modelo local de 595 repeticiones lleva la huella `9056b0d56920f681`.

```json
{
  "fps": 15,
  "cuerpo_indices": [0, 2, 5, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 23, 24],
  "glosas": {
    "COMER": {
      "origen": "uaemex-03/190",
      "cuadros": [
        {
          "cuerpo": [[x, y, z], ...],
          "manos": [ [[x, y, z] × 21] o null,  [[x, y, z] × 21] o null ]
        }
      ]
    }
  },
  "letras": {
    "A": { "mano": [[x, y, z] × 21] }
  },
  "letras_con_movimiento": ["J", "K", "Ñ", "Q", "X", "Z"]
}
```

**Ejes y unidades:** metros, en el sistema del avatar, no en el de la imagen.
- Origen en el punto medio de los hombros.
- **x** apunta a la izquierda de la persona, que es la derecha de quien la mira de frente. **y** apunta hacia arriba. **z** apunta hacia la cámara, hacia quien mira.
- Las manos se guardan ya escaladas y colocadas: el punto 0 de cada mano (la muñeca) coincide con la muñeca del brazo correspondiente (índices 15 y 16 del cuerpo).

**`cuerpo`:** los puntos de PoseLandmarker que indica `cuerpo_indices`, en ese orden.
- 0 nariz; 2 y 5 ojos; 7 y 8 orejas; 9 y 10 boca.
- 11 y 12 hombros; 13 y 14 codos; 15 y 16 muñecas; 23 y 24 caderas.
- En MediaPipe, los índices impares son el lado izquierdo de la persona.

**`manos`:**
- `manos[0]` es la mano del brazo izquierdo y `manos[1]` la del derecho. Vale `null` en los cuadros donde no se vio y no se pudo rellenar: los huecos de hasta 6 cuadros con mano a los dos lados y los volteos de MediaPipe (hasta 3 cuadros que giran más de 60° y regresan) se rellenan girando la mano de un lado al otro (N12).
- Los 21 puntos siguen el orden de MediaPipe Hands.

**`letras`:** forma estática de la mano dominante para el deletreo.
- Se calcula con el medoide de D1, centrado en la muñeca, con la palma (‖p9 − p0‖) escalada a 0.09 m y los mismos ejes de arriba, como mano derecha.
- El avatar la coloca en la muñeca derecha, frente al pecho.
- Las letras de `letras_con_movimiento` no están en D1: la página las hace con la forma base más un trazo programado, y lo indica en pantalla.

## `modelos/palabras.json`: la red que reconoce palabras

Es un ensamble (experimentos P8 y P9): varias GRU, varias TCN y una cabeza lineal, con una sola capa de salida.

```json
{
  "tipo": "ensamble",
  "T": 16, "D": 126,
  "glosas": ["ABRAZAR", ...],
  "extracciones": ["normal", "recortes", "filtrada"],
  "grus": [
    {"params": {"W_z": [[...]], "U_z": [[...]], "b_z": [...], ...},
     "estandar": {"media": [...], "desv": [...]},
     "geometria": true, "invertir": false}
  ],
  "tcns": [
    {"params": {"c0.W0": [[...]], "c0.W1": [[...]], "c0.W2": [[...]], "c0.b": [...], "c1.W0": ..., "c2.b": [...]},
     "estandar": {"media": [...], "desv": [...]},
     "geometria": true, "invertir": false}
  ],
  "lineal": {"estandar": {"media": [...], "desv": [...]}, "geometria": true, "tramos": [2, 3]},
  "params": {"V": {"forma": [280, 3978], "float16": "base64..."}, "c": [...]},
  "pesos": "float16",
  "temperatura": 1.7,
  "umbral": 0.35,
  "features": {"version": 3}
}
```

- `pesos` dice cómo vienen las matrices de todos los `params` (las W y U de las GRU, las de las TCN y V):
  - `"float16"`: cada matriz es `{"forma": [filas, columnas], "float16": "..."}`, sus números en float16 little-endian, fila tras fila, en base64. Los vectores (sesgos, `c`) y las `estandar` siguen como listas. `web/gru.js` (`descompactar`, que `senas.js` llama al cargar) y `lsm/palabras/pagina.py` lo decodifican a los mismos números exactos.
  - Sin el campo: las matrices vienen como listas de listas (el formato de antes, que la página sigue leyendo). En el ejemplo de arriba las de las GRU y TCN se muestran así por brevedad.
  - Con float16 el modelo pasa de 24.6 MB a 6.4 MB y ninguna predicción top-1 cambia en las señas de UAEMex 01–09 (`resultados/compresion_modelo.json`; esas personas están en su entrenamiento, así que mide fidelidad, no generalización). int8 con escala por fila daba 3.4 MB pero cambiaba 3 predicciones de 2198.
  - `python -m lsm.palabras.exportar modelo` ya escribe float16; `python -m lsm.palabras.exportar compactar entrada salida` convierte uno viejo sin reentrenar.

- La entrada x (T × D) es la de `lsm/palabras/secuencias.py`. `web/secuencias.js` la reproduce y una prueba de paridad compara las dos.
- Cada GRU lee x (o x con la geometría de las manos, `secuencias.con_geometria`, si `geometria`; al revés en el tiempo si `invertir`), estandarizada con su `estandar`, y da su resumen [h_T; h̄]. Sus `params` no traen V ni c.
- Cada TCN (`redneuronal/convolucional.py`) lee x igual y da su resumen [media; máximo] en el tiempo de la última capa. Las capas `c0`, `c1`, `c2` tienen dilatación 1, 2 y 4; `Wj` multiplica el momento t + (j − 1)·dilatación.
- La cabeza lineal (`lineal`, puede ser `null`) resume x en el tiempo (`modelos.resumen_temporal` con esos `tramos`) y lo estandariza.
- La salida es ŷ = softmax((V r + c)/τ), donde r son los resúmenes de las GRU, en orden, luego los de las TCN y al final el de la cabeza lineal. Es exactamente el ensamble de Python (ver `modelos.combinar`): los pesos de cada miembro ya vienen multiplicados en V y c. La adaptación de la página reentrena solo V y c.
- `extracciones`: el modelo se entrenó con esas extracciones de cada seña (`conjunto.EXTRACCIONES`). La página extrae la seña de cada manera (las manos de la cámara, las mismas más las que halla en recortes cuando falta una mano cuya muñeca se ve, y la filtrada), calcula r en cada una y usa su promedio: como la salida es lineal en r, es lo mismo que promediar los logits, que es lo que hace Python. Si falta o trae una sola, se usa la extracción normal.
- `temperatura` (τ) y `umbral` salen de `resultados/p5_no_se*.json`, y la página dice «no sé» si max ŷ < umbral. Los números del ejemplo son ilustrativos.

## `web/vocabulario.json`: del texto a las glosas

Se genera de `src/lsm/palabras/vocabulario.csv`:

```json
{ "glosas": { "COMER": { "tema": "verbos", "sinonimos": ["comer", "como", "come"] } } }
```

## Sesión descargada por `web/grabar.html`

El botón de descarga serializa el objeto de sesión que construye `web/grabar.js`. Incluye puntos
de MediaPipe, no imágenes ni video:

```json
{
  "version": 1,
  "alias": "p1",
  "inicio": "2026-11-27T20:32:00.000Z",
  "aspecto": 1.3333,
  "muestras": [
    {
      "glosa": "COMER",
      "cuadros": [
        {
          "cuerpo": [[x, y, z, visibilidad], ... 33 puntos],
          "manos": [ [[x, y, z], ... 21 puntos] o null, mano derecha o null ],
          "cuerpo3d": [[x, y, z], ... 33 puntos],
          "manos3d": [ [[x, y, z], ... 21 puntos] o null, mano derecha o null ],
          "t": 0
        }
      ]
    }
  ]
}
```

`aspecto` es el ancho del video dividido entre su alto. Cada muestra es una repetición ya cortada
de una glosa; `cuadros` conserva el orden temporal. Las dos entradas de `manos` y `manos3d`
corresponden a los lados izquierdo y derecho del cuerpo. `importar_propios.py` lee esos cuatro
campos por cuadro y el aspecto, y convierte las muestras a las matrices del dataset propio.

`t` (desde el 2026-12-03, N10) son los milisegundos desde el primer cuadro de la muestra, redondeados:
el primero vale 0. La cámara no entrega exactamente 30 cuadros por segundo (a veces se salta
alguno), así que `t` da el ritmo real de la seña; sirve, por ejemplo, para que el avatar mueva una
grabación propia a su velocidad verdadera en vez de suponer 30 fps. Las sesiones anteriores no lo
traen, y `importar_propios.py` no lo usa.

**Sesiones de la prueba final (B1, desde el 2026-12-07).** Las sesiones con alias p4, o cuyo archivo
empieza con `sesion_p4_`, están reservadas (la lista está en `src/lsm/palabras/reservados.py`).
`importar_propios.py` las rechaza si vienen con las demás, porque `datos/secuencias_propias.npz` es de
entrenamiento. Se guardan en otra carpeta (por ejemplo `datos/propios_prueba_final/`) y se convierten
aparte, solas:
`importar_propios datos/propios_prueba_final/*.json --prueba-final`, que escribe
`datos/secuencias_prueba_final.npz` (con `--salida`, el nombre tiene que decir `prueba_final`, y sin
`--prueba-final` ese nombre se rechaza, para no pisar el archivo de las p4). Ese
archivo sirve para correr la prueba final una vez y para los clips del avatar (`animaciones --secuencias`
lo acepta junto a los demás; el avatar no entrena la red). `exportar modelo` falla antes de entrenar si
le llega algo reservado.

## Calibración y diagnóstico de cámara (2026-12-01)

`exportar recalibrar entrada salida --no-se resultados/p5_no_se_pagina.json` actualiza
solo `temperatura` y `umbral`. Para el resultado P5 de la página, el operativo es 0.30;
los pesos compactos se conservan. Recalibrar una copia local no actualiza la demo pública
ni las huellas de descarga: su publicación debe coordinarse con Alexis.

La simulación del navegador agrega `decisionesRecortes`, un mapa por motivo con
`cuadros` y `busquedas`. Permite distinguir el reposo de una mano ausente durante
la seña. El segmentador publicado inicia con dos cuadros por encima de la línea 1.1 o uno
por encima de 0.6; termina tras cinco cuadros bajo 1.15. Todas las alturas son
relativas al marco corporal. `cuadrosFuertes` permite comparar persistencia del inicio.

`segmentador_seleccion_validacion.json` contiene un diagnóstico con puntos extraídos
y marco fijo. 01–04 elige y 05–06 comprueba; estas últimas ya se usaron antes, por lo
que no constituye una evaluación independiente ni mide exactitud en cámara.

### Captura B6 con observador (extensión aditiva de versión 1)

La sesión mantiene `version: 1`, `tipo: "captura_b6"`, `alias`, `inicio`,
`errores` e `intentos`. Cada intento conserva `esperadas`, `aspecto` y `cuadros`.
Si se declara observador presencial, agrega:

```json
{
  "observacion": {"tipo": "observador_presencial", "alias": "obs1"},
  "marcasObservador": [
    {"indice": 0, "glosa": "COMER", "tipo": "inicio", "t": 2100},
    {"indice": 0, "glosa": "COMER", "tipo": "fin", "t": 3100}
  ],
  "marcasAnuladas": []
}
```

`indice` empieza en cero y sigue `esperadas`; inicio y fin se alternan. `t` usa
el mismo reloj monotónico en ms que `cuadros[].t`, no la hora UTC. La lista de
anuladas guarda `{marca, anuladaEn}` con la marca original y el tiempo de anulación.
Si se graba sin observador estos campos no se añaden. Los archivos anteriores
siguen siendo legibles y se avisa que no tienen límites observados.
Las marcas aceptadas deben tener tiempos crecientes dentro del intervalo capturado.
Son declaraciones humanas con latencia, no salidas del segmentador.
`revisar_captura_b6.mjs` genera la auditoría sin `palabras.json`; no entrena ni
descarta intentos. Flujo y límites en `B6_OBSERVADOR.md`.
