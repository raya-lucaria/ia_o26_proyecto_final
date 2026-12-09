# Proyecto: permeabilidad BBB, comparación de representaciones

## Invariantes, nunca violar
- Los splits viven en datos/splits.json. NUNCA se regeneran. Se cargan, no se
  recalculan.
- El orden de moléculas es InChIKey ordenado. Toda matriz lo sigue.
- Toda matriz se acompaña de un manifest con el checksum de la lista de moléculas.
- El checksum de la lista de moléculas tiene UNA sola definición en todo el repo:
  `comun.checksum_moleculas`. Ningún otro archivo vuelve a escribir la fórmula;
  se importa de ahí. Es `sha256("\n".join(inchikeys))`, sin salto de línea final,
  y `tests/test_checksum.py` fija su valor para una lista conocida, de modo que
  cambiarla truene al instante en vez de aparecer como una matriz rechazada.
- Los manifests van UNO POR MATRIZ, en `manifests/<representacion>.manifest.json`.
  Nunca un archivo único: con dos personas en dos máquinas, el archivo único da
  conflicto de merge en cada push, porque los dos lo editan para añadir su matriz.
- El control de pesos sin entrenar se llama `<modelo>_aleatorio`, por ejemplo
  `chemberta_aleatorio`. Ni `encoder_aleatorio` (no dice de qué modelo es el
  control, y si algún día se añadiera otro modelo habría dos controles sin forma
  de distinguirlos; hoy el alcance es un solo modelo fundacional) ni
  `chemberta_random` (el
  código y los nombres van en español).
- La validación cruzada es anidada. Hiperparámetros sólo en el loop interno.
- La matriz de stacking P contiene SÓLO predicciones out-of-fold. Una predicción de
  un modelo que vio esa molécula en entrenamiento es un bug.
- Nunca se reporta una media sola. Siempre valores por fold y su dispersión.
- ECFP4 y el predictor de clase mayoritaria aparecen en TODAS las tablas.
- No se toca nada fuera de estudiantes/bbb_moleculas/.
- Ningún archivo supera 5 MB; la carpeta completa, 50 MB. datos/ y modelos/ están
  en .gitignore y no se suben.

## Recursos de la máquina
Estas reglas vivían en un `CLAUDE.md` suelto de la carpeta del Escritorio, fuera
del repo. Se traen aquí para que sigan aplicándose ahora que se trabaja desde el
clon. Son restricciones de la máquina de santilopq (8 núcleos lógicos).

- Deja 2 núcleos libres: n_jobs=-2 en scikit-learn, nunca -1.
- Mordred: calc.pandas(mols, nproc=<núcleos-2>), nunca el default.
- Fija OMP_NUM_THREADS=1 y OPENBLAS_NUM_THREADS=1 cuando uses joblib con
  varios procesos, para no multiplicar hilos de BLAS por procesos.
- Procesa Mordred en bloques de 500 moléculas, escribiendo a disco cada
  bloque, para que una interrupción no obligue a recalcular todo.
- Nada de recalcular lo que ya está en embeddings/: si el .npy existe y su
  checksum cuadra, se carga.

Dónde está implementada cada una, y una trampa de semántica en la segunda, en
«Auditoría de las reglas de recursos», más abajo.

## Estilo
- numpy, scikit-learn, pandas. Ningún framework de deep learning fuera de
  03_embed.py.
- Cada script lee de disco y escribe a disco. Sin estado oculto entre scripts.
- Cada script corre solo: python src/04_base.py
- Código y comentarios en español; nombres de archivo y columnas en español.

---

## Qué correr el sábado por la mañana

Primero, la comprobación de que nada se rompió por la noche. Si esto pasa, el
pipeline está entero y sólo faltan los datos reales:

    cd estudiantes\bbb_moleculas
    set PY=C:\Users\santi\venvs\bbb_moleculas\Scripts\python.exe
    %PY% -m pytest tests -q
    %PY% -m src.sintetico
    %PY% src\04_base.py  --raiz sintetico
    %PY% src\05_stack.py --raiz sintetico
    %PY% src\06_probe.py --raiz sintetico
    %PY% figures\01_benchmark.py --raiz sintetico

Las tres señales de que la estadística sigue sana, en esa salida:
`mayoritaria` ROC-AUC **0.500 exacto**, `chemberta_aleatorio` peso de stacking
**0.000 en los cinco folds**, y su probing R² **negativo**. Si alguna de las tres
se mueve, hay una fuga y no se sigue adelante.

Estas tres valen **sólo para `--raiz sintetico`**. En datos reales el criterio es
otro, y por qué cambió está en «Enmienda al control aleatorio», más abajo. No se
aplican las tres al sandbox y las de abajo a los datos reales por descuido: son
dos controles distintos porque `chemberta_aleatorio` mide dos cosas distintas en
cada sitio.

Y después, los datos de verdad. Esto **no se ha corrido nunca**:

    %PY% scripts\descargar_b3db.py          <- necesita tu OK, baja 2.6 MB
    %PY% src\01_limpia.py                   <- mira el informe de supervivientes
    %PY% src\02_splits.py                   <- UNA sola vez, jamás dos
    %PY% src\03_embed.py                    <- Mordred tarda; va por bloques
    %PY% src\04_base.py  --raiz datos
    %PY% src\05_stack.py --raiz datos
    %PY% src\06_probe.py --raiz datos

---

## Estado

Una casilla por script. Marcada sólo si el script **corrió** y escribió su salida.
Escrito pero no ejecutado NO cuenta como marcado.

### Infraestructura

- [x] Entorno: Python 3.12.10, venv en `C:\Users\santi\venvs\bbb_moleculas`,
      fuera de la carpeta y fuera de OneDrive. 29 paquetes instalados con
      `--require-hashes`; RDKit, Butina y mordredcommunity verificados.
- [x] `requirements.txt` — las 4 líneas de militomtzc-lang intactas, 6 añadidas
- [x] `requirements-lock.txt` — 29 hashes sha256 cp312, los 29 contrastados
      contra PyPI por canal externo sin discrepancias
- [x] `requirements-embed.txt` — escrito, **sin instalar ni fijar versiones**.
      Lleva las versiones sin pinar a propósito: fijar números que no salieron de
      un resolvedor sería inventarlos. Se pinan cuando se instale.
- [x] `CLAUDE.md` — este archivo
- [x] `README.md` — sección de protocolo congelado y sección de entorno

### Pipeline

Los cuatro primeros están **escritos pero NO ejecutados**: no hay datos reales en
la máquina. Los tres últimos han corrido enteros contra el sandbox sintético.

- [ ] `scripts/descargar_b3db.py` — escrito, **no ejecutado** (bajar los datos
      necesita el OK de santilopq). Verifica tamaño exacto (2 635 683 B) y blob
      sha1 de git (`ae21ca40…`), leídos de la API de GitHub el 2026-12-04, que es
      un endpoint distinto del que sirve el contenido. `SHA256_ESPERADO` está
      vacío a propósito: se pega tras la primera descarga.
- [ ] `src/01_limpia.py` — escrito, no ejecutado. Detecta las columnas de SMILES
      y etiqueta por lista de candidatos y **falla imprimiendo las columnas
      reales** si no las encuentra, en lugar de adivinar el esquema de B3DB.
- [ ] `src/02_splits.py` — escrito, no ejecutado. Comprueba que `splits.json` no
      existe ANTES de calcular Butina.
- [ ] `src/03_embed.py` — escrito, no ejecutado. ECFP4 contada 2048 bits en
      uint16; Mordred en bloques de 500 con cache por bloque y `nproc=6`; hueco
      de ChemBERTa documentado, no implementado.
- [x] `src/04_base.py` — corrió contra `sintetico`. 400 moléculas, folds de
      [86, 74, 80, 84, 76]. ROC-AUC: mordred_sin_nan 0.910 ± 0.043, ecfp4
      0.890 ± 0.049, mordred_imputado 0.887 ± 0.050, chemberta 0.867 ± 0.048,
      chemberta_aleatorio 0.483 ± 0.048, mayoritaria 0.500 ± 0.000.
- [x] `src/05_stack.py` — corrió. Pesos: mordred_sin_nan 0.808 ± 0.227, ecfp4
      0.123 ± 0.204, mordred_imputado 0.082 ± 0.136, chemberta 0.023 ± 0.051,
      **chemberta_aleatorio 0.000 ± 0.000, exactamente cero en los cinco folds**.
      Stack ROC-AUC 0.907 ± 0.044.
- [x] `src/06_probe.py` — corrió. R² medio: mordred_sin_nan +0.401,
      mordred_imputado +0.400, ecfp4 +0.399, chemberta +0.370,
      **chemberta_aleatorio −0.017**.

### Tests

- [x] `src/comun.py` — contratos de disco: orden canónico, checksum, splits,
      manifest. Probado por `test_checksum.py` y `test_splits.py`.
- [x] `src/apilado.py` — construcción out-of-fold y NNLS. Las dos partes han
      corrido ya: el NNLS en los tests y la construcción out-of-fold en los
      cinco folds del sandbox.
- [x] `src/particion.py` — Butina y reparto de clusters. Verificado a mano sobre
      12 moléculas: los análogos de cafeína caen juntos, los de aspirina juntos,
      y la sal sódica de aspirina estandariza a la InChIKey correcta
      (`BSYNRYMUTXBXSQ-UHFFFAOYSA-N`).
- [x] `tests/test_apilado.py` — conservación de la suma de pesos al duplicar
      columna, equivalencia de predicciones y no-mejora del AUC. 4 tests, pasan.
      Desviación observada: exactamente 0.0 en los cuatro, con el número de
      condición saltando de 5.25 a 7.9e15 al duplicar.
- [x] `tests/test_particion.py` — 4 tests. El importante: **ningún cluster se
      parte entre folds**, sobre 40 clusters de tamaños desiguales y 600
      moléculas. También que un fold de una sola clase es un error al construir
      el split, no una excepción horas después dentro de `04_base.py`.
- [x] `tests/test_azar.py` — 6 tests. Ruido puro: ROC-AUC medio 0.552
      (por fold [0.447, 0.574, 0.487, 0.618, 0.632]) y R² medio −0.005. Cada uno
      lleva su control POSITIVO (AUC 0.916, R² 0.981), porque un test que sólo
      comprueba "sale cero" pasaría también si la función devolviera siempre cero.
- [x] `tests/test_checksum.py` — 8 tests. Checksum que no cuadra, manifest que
      miente sobre el número de filas, matriz ausente, splits de otras moléculas
      y cache que no se reutiliza: todos fallan, ninguno pasa en silencio.
- [x] `tests/test_splits.py` — 7 tests. Solape, hueco, repetidos, índice fuera de
      rango, sobrescritura de splits y orden canónico.
- [x] `tests/test_nan.py` — 3 tests. Que la mediana de la imputación sale del
      train del fold y NO del dataset completo (se comparan las dos y se
      comprueba además que son distintas, para que el test mida algo).

**32 tests, los 32 pasan**, en 32 s (la mayor parte es Butina de verdad sobre
moléculas de verdad en `test_particion.py`).

    C:\Users\santi\venvs\bbb_moleculas\Scripts\python.exe -m pytest tests -q

### Figuras

Las tres renderizan contra datos sintéticos y se han mirado una por una.

- [x] `figures/01_benchmark.py` — un solo eje, porque las dos métricas ya
      comparten el rango [0, 1]. Dispersión mostrada dos veces: barra de error y
      un punto por fold encima.
- [x] `figures/02_peso_vs_auc.py` — un solo color y etiquetas directas en columna
      a la derecha con líneas guía. Cinco series no pasan el gate de contraste
      por pares de la paleta (su tope para formas dispersas es tres), así que la
      identidad la carga el texto, no el color.
- [x] `figures/03_probing.py` — escala DIVERGENTE con límites simétricos, porque
      R² cruza el cero. El cero cae en gris neutro; una escala secuencial haría
      que "cero" y "muy negativo" se leyeran como grados de lo mismo.

### Curso

- [x] `Dockerfile` / `compose.yaml` — **verificado el 2026-12-04**.
      `docker compose up -d --build` construyó la imagen (**1.2 GB**: casi todo
      es rdkit, que `requirements.txt` instala aunque `main.py` no lo use) y
      `http://localhost:8000` respondió **HTTP 200** con el texto de la
      plantilla. El contenedor se bajó después con `docker compose down`.
      Dato útil: dentro del contenedor, `pip install -r requirements.txt`
      funcionó **sin** `--use-feature=truststore`. La inspección TLS de Kaspersky
      afecta a pip en Windows, no al de la imagen Linux.
      **Pendiente de santilopq**: la app real (dibuja la molécula, predice con
      incertidumbre) se hace el domingo. La plantilla queda funcionando.
- [ ] `proyecto.toml` — SIN TOCAR. `tema` sigue describiendo el proyecto viejo
      (BBBP + red sobre grafos). santilopq eligió "redacto y tú apruebas", así
      que aquí está el borrador y el archivo no se cambia hasta su visto bueno:

      > Comparar si los modelos fundacionales moleculares producen mejores
      > representaciones que las huellas clásicas para predecir permeabilidad de
      > la barrera hematoencefálica (B3DB), bajo un único protocolo con splits
      > por cluster de Butina: benchmark de representaciones (unidad 9),
      > generalización apilada con meta-aprendiz NNLS para ver cuáles usa de
      > verdad, y probing lineal de cada embedding contra descriptores clásicos
      > para explicar el resultado en lugar de sólo reportarlo.

      `estado` sigue en "propuesta" y `demo` vacío: al pasar a "entrega" el
      verificador exige `demo` no vacío y convierte el Dockerfile en error, no
      aviso. Se cambian cuando exista la app del domingo.
- [ ] `python3 herramientas/revisar.py estudiantes/bbb_moleculas` — **NO SE PUEDE
      CORRER EN ESTA MÁQUINA**. No es que falle: no se puede. `revisar.py` llama
      a `git rev-parse --show-toplevel` y lista los archivos con `git ls-files`,
      y aquí no hay git instalado ni repositorio. Hay que correrlo donde esté el
      clon de verdad.

      Lo que sí se ha comprobado a mano, leyendo `revisar.py` entero:
      - Carpeta `estudiantes/bbb_moleculas` (minúsculas: el verificador compara
        `carpeta.parent.name != "estudiantes"` de forma exacta, y Windows no
        distingue mayúsculas, así que esto ya se corrigió una vez).
      - Nombre `bbb_moleculas` casa con `^[a-z0-9_]{3,30}$`.
      - Lo que se subiría: **47 archivos, 0.48 MB** (tope 50 MB). El archivo más
        grande es `figures/03_probing.png` con **171 KB** (tope 5 MB).
      - Ninguna carpeta prohibida dentro: el venv vive en
        `C:\Users\santi\venvs\bbb_moleculas`, fuera del proyecto.
      - `README.md` tiene encabezado "## Cómo correrlo", `BITACORA.md` tiene la
        tabla con sus cuatro columnas, y `proyecto.toml` sigue en
        `estado = "propuesta"`, que no exige `demo` ni Dockerfile.

- [x] `LICENSE` — MIT, elegida por santilopq el 2026-12-04. Titulares del
      copyright: `militomtzc-lang and santilopq`, 2026.
      Van los **logins de GitHub**, no los nombres legales, porque el asistente
      no los sabe y ponerlos inventados en un aviso de copyright sería peor que
      no ponerlos. Si queréis vuestros nombres reales, es cambiar esa línea.
      Esto era un error bloqueante del verificador (`revisar.py` exige `LICENSE`
      en cualquier `estado`), así que ya no lo es.

- [ ] El título del `README.md` todavía dice "(BBBP)". El dataset principal es
      B3DB y BBBP se queda como validación externa; conviene arreglarlo antes de
      la entrega, aunque el verificador no lo mire.

---

## Decisiones de protocolo

Tomadas el 2026-12-04. Congeladas: no se cambian para que salgan mejores números.

### NaN de Mordred: las dos variantes

Mordred entra **dos veces** en el benchmark, como dos representaciones distintas:

- `mordred_sin_nan` — se descarta toda columna con algún NaN en el dataset
  completo. La decisión no depende de los splits.
- `mordred_imputado` — todas las columnas, con la mediana calculada **dentro del
  loop interno**. Si la imputación se sale del loop interno, contamina.

Las dos aparecen como filas separadas en todas las tablas. Así la duda queda
medida en lugar de elegida.

### P_test: reentrenar en el train externo

Dentro de cada fold externo, una vez ajustado el NNLS sobre `P_train`, cada modelo
base se **reentrena sobre los cuatro folds completos** y predice el fold de test
una vez. No se promedian los tres modelos internos.

Limitación que hay que decir en voz alta, no esconder: el modelo que genera
`P_test` se entrenó con más datos que los que generaron `P_train`, así que las
columnas no vienen exactamente de la misma distribución. Se elige igual porque es
lo estándar y porque el número reportado es "una regresión logística", no la media
de tres.

### Test de columna duplicada: sólo conservación de la suma

El NNLS con columnas idénticas tiene solución **no única**: si el óptimo da peso
*w* a la columna única, cualquier par (*a*, *b*) con *a* + *b* = *w* y ambos ≥ 0 es
igual de óptimo. Cuál devuelve el solver depende de su pivoteo.

El test comprueba, como condición obligatoria:

1. Que la suma de los pesos de las dos columnas duplicadas coincide, dentro de
   tolerancia, con el peso de la columna original.
2. Que las predicciones del stack original y del duplicado son equivalentes.
3. Que duplicar no mejora el desempeño.

**No** se comprueba que una de las copias reciba peso cercano a cero, ni como test
informativo: depende del algoritmo, no del código.

Condición de validez del test: ambos ajustes usan la **misma** `X`, la **misma**
`y`, las mismas restricciones y la misma llamada al solver. La matriz duplicada se
construye como `np.hstack([X, X[:, [j]]])` desde esa misma `X`; no se regeneran
datos entre los dos ajustes.

### Imputación de Mordred: dentro del pipeline, no en disco

Consecuencia de la decisión de las dos variantes, resuelta el 2026-12-04.
`mordred_imputado` se guarda en `embeddings/` **con sus NaN dentro**. Quien los
rellena es un `Pipeline` de scikit-learn (`SimpleImputer(strategy="median")` →
`StandardScaler` → regresión logística) que se ajusta una vez por fold interno.

Va como `Pipeline` y no como tres pasos sueltos por una razón concreta: con los
pasos sueltos, la tentación de imputar una vez sobre todo el dataset "para no
repetir trabajo" está a una línea, y eso es exactamente la fuga que el protocolo
prohíbe. El pipeline hace que la mediana no pueda salir de otro sitio que del
`fit`. `tests/test_nan.py` lo comprueba comparando las dos medianas posibles.

Efecto secundario que hay que saber: `SimpleImputer` **descarta** las columnas
que están enteras en NaN en el train del fold, avisando. Es consistente dentro de
cada fold, así que no es fuga; pero significa que "1613 columnas" es un máximo y
que el número real que ve el modelo puede variar de un fold a otro.

### Enmienda al control aleatorio (2026-12-05)

Decidida por santilopq el 2026-12-05, al correr el pipeline sobre B3DB real por
primera vez. **El criterio viejo no se violó: estaba mal especificado**, y queda
escrito aquí con los números de las dos corridas para que se vea que la enmienda
es razonada y no que el umbral se movió porque no gustaba el resultado.

Criterio viejo: `chemberta_aleatorio` con peso de stacking **0.000 en los cinco
folds** y probing R² **negativo**. Se cumplió exacto en el sandbox y se rompió en
datos reales:

| | sandbox sintético | B3DB real |
|---|---|---|
| ROC-AUC de `chemberta_aleatorio` | **0.483** | **0.834** |
| peso de stacking | 0.000 ± 0.000 | 0.121 ± 0.076 (tras ampliar la rejilla de C, 34ed0c5) |
| probing R² medio | −0.017 | **+0.844** |

Por qué cambia, y no es una fuga: en el sandbox la matriz de
`chemberta_aleatorio` es **ruido por construcción**, así que ahí 0.000 y R²
negativo son lo correcto. En datos reales, un transformer **sin entrenar** con
mean-pooling no es ruido: es una **proyección aleatoria del conteo de tokens del
SMILES**, y por tanto codifica composición, tamaño y heteroátomos, que predicen
permeabilidad BBB de verdad. Es un **baseline de características aleatorias**, no
un control de ruido.

El probing lo confirma celda por celda, y esto es la evidencia, no la
interpretación: `chemberta_aleatorio` acierta lo que se cuenta —`HeavyAtoms`
+0.994, `MolWt` +0.980, `FracCSP3` +0.923— y falla donde hace falta química:
`HBD` +0.598, `RotB` +0.652, `MolLogP` +0.688. El ChemBERTa preentrenado mejora
**justo ahí**: `HBD` 0.598 → 0.974, `RotB` 0.652 → 0.866, `MolLogP` 0.688 →
0.963. Eso es lo que compra el preentrenamiento, y se ve mejor en el probing que
en el AUC, donde la diferencia es de sólo +0.039 (0.873 contra 0.834).

Criterio nuevo para datos reales, las dos condiciones a la vez:

1. `chemberta_aleatorio` queda **por debajo** del ChemBERTa preentrenado en
   ROC-AUC. Se cumple en la media, 0.834 contra 0.873, y en los folds 0 a 3. En
   el fold 4 queda por encima (0.822 contra 0.815): **no** se cumple en los cinco por
   separado.
2. Su peso de stacking es el **menor de los cinco, en la media entre folds**.
   **NO se cumple con los resultados de 34ed0c5** (rejilla de C ampliada): el peso
   del aleatorio es 0.121 ± 0.076 y el menor es `ecfp4` (0.040 ± 0.017).
   `chemberta_aleatorio` es el peso menor solo en el fold 4; en los folds 0 a 3 el
   menor es `ecfp4`. Con la rejilla anterior sí se cumplía (0.115 contra 0.163 de
   `mordred_sin_nan`); ver la enmienda del 8 de diciembre más abajo.

Lo que este criterio **sigue detectando**, que es lo que importa: si
`chemberta_aleatorio` igualara o superara al preentrenado, o si el meta-aprendiz
le diera el peso mayor, entonces el preentrenamiento no estaría aportando nada y
habría que mirar el pipeline. Las tres vías de fuga reales se verificaron
cerradas antes de correr: cero cruces de cluster en folds externos **y** en los
15 pares de folds internos, embeddings calculados sólo desde SMILES sin ver
etiquetas, y checksum de la lista de moléculas idéntico en las cinco matrices.

Dos cosas que NO prueba esta enmienda, y conviene no sobrevender en la entrega:

- Las filas de Mordred en el probing (**+0.998** y **+0.997**) son casi
  tautológicas: los 10 descriptores del probing están en Mordred o son
  combinaciones casi lineales de sus columnas. No se leen como «Mordred es mejor
  representación», se leen como control de que el probing funciona.
- Un R² alto de `chemberta_aleatorio` dice que la información está **presente y
  extraíble linealmente**, no que el modelo de clasificación la use bien.

### Enmienda del criterio anti-fuga (7-8 dic)

El 4 de dic se esperaba que `chemberta_aleatorio` rindiera como azar (AUC ~ 0.5),
calibrado sobre el sandbox sintético; con datos reales dio 0.834. El 5 de dic se
reemplazó por «AUC por debajo del preentrenado y menor peso de stacking de los
cinco». La primera condición se cumple (0.834 < 0.873); la segunda no: tras
ampliar la rejilla de C, el peso del aleatorio es 0.121 ± 0.076 y el menor es
`ecfp4` (0.040 ± 0.017); el aleatorio es el menor en 1 de 5 folds. Ambos
criterios se fijaron o modificaron después de ver resultados, y se retiran: miden
algo distinto a fuga, porque el control aleatorio es un baseline de
características aleatorias que codifica composición y tamaño, no ruido. Se
sustituyen por pruebas que sí pueden detectar fuga y cuyo umbral se fijó antes de
correrlas: (1) permutación de etiquetas, ROC-AUC en 0.49–0.50 para `ecfp4`,
`chemberta` y `chemberta_aleatorio`; (2) baseline de 11 conteos del SMILES, que
alcanza 0.823, a 0.011 del aleatorio; (3) similitud máxima test→train, con
16–22 % de las moléculas de test con un vecino ≥ 0.6 bajo Butina frente a 76 % en
un split al azar.

Límites, que no se pueden omitir: la permutación usó un pipeline simplificado
(regresión logística con C = 0.01, no el loop interno completo) y, al permutar
sólo las etiquetas de train, **no detecta etiquetas metidas en las matrices**.
Mordred se añadió el 8 de diciembre con el mismo umbral y lo cumple: 0.494 ± 0.064
(`mordred_sin_nan`) y 0.494 ± 0.058 (`mordred_imputado`). La similitud residual de
Butina acompaña a un AUC más alto: sin vecinos ≥ 0.6 en train, baja entre 0.017 y
0.029 en las cinco matrices (`docs/CONTROLES_MORDRED.md`). Una
auditoría posterior con el pipeline real (`docs/AUDITORIA_VALIDACION.md`, tres de
las cinco matrices) tampoco encontró señal con etiquetas barajadas, y mostró que
el AUC depende de la similitud al entrenamiento (0.78–0.80 por debajo de 0.4;
0.96–0.98 desde 0.6). Estas pruebas no encontraron fuga por esas vías; no
demuestran que no exista por otras. Detalle: `docs/CONTROLES_ANTIFUGA.md`.

### Conflictos de etiqueta en B3DB — CONFIRMADA (2026-12-05)

`01_limpia.py` **descarta** las InChIKeys que aparecen con etiquetas en conflicto
(la misma molécula marcada BBB+ y BBB−). Razón: no hay respuesta correcta para
esa molécula, y quedarse con una de las dos mete ruido que después se lee como
error del modelo. La alternativa razonable era votación por mayoría de las filas.

Confirmada por santilopq el 2026-12-05, y **ya no se puede cambiar sin recalcular
todo**: la tabla, los splits congelados y las cinco matrices se construyeron con
esta política, así que tocarla mueve el checksum de la lista de moléculas.

Coste exacto, medido ese día: **26 InChIKeys descartadas de 7286**, el 0.36 %.
La cadena completa es 7807 filas del TSV → 7804 estandarizadas (3 SMILES no
sobreviven) → 7286 InChIKeys distintas (518 filas eran duplicados) → **7260**
tras quitar las 26 conflictivas.

Lo que esta política NO resuelve, y está en el README: el filtro mira la
InChIKey **completa**, así que dos estereoisómeros con etiquetas opuestas
sobreviven los dos. Son 109 esqueletos, 338 filas.

### Umbral para la accuracy balanceada — CONFIRMADA (2026-12-05)

ROC-AUC no necesita umbral; la accuracy balanceada sí, y elegirlo mirando el fold
externo contamina la métrica. Confirmada por santilopq el 2026-12-05 e
implementada: se elige **dentro del train externo** y se reportan **las dos
columnas**.

- `bal_acc_interno` — umbral que maximiza la accuracy balanceada sobre las
  predicciones **out-of-fold** del train externo (`p_train`), aplicado tal cual
  al fold de test, sin reajustar. El fold externo no participa en la elección.
  Lo calcula `apilado.umbral_balanceado`, con los candidatos que devuelve
  `roc_curve`, que son exactamente los umbrales donde cambia la matriz de
  confusión.
- `bal_acc_05` — umbral neutro, **columna de control**. Si las dos difieren
  mucho, el umbral está sobreajustado y se ve en la tabla.
- `umbral_interno` — el valor elegido, guardado por fold y representación, para
  que la columna anterior sea auditable y no un número que aparece sin origen.

En el stack (`05_stack.py`) el umbral elegido sale del puntaje del NNLS sobre
`p_train` con los pesos ya fijados, y el de control es `0.5 · Σw`, porque el
puntaje del NNLS no es una probabilidad: vive en [0, Σw].

Desempate de `umbral_balanceado`: `roc_curve` entrega los umbrales en orden
descendente y `argmax` toma el primer máximo, así que un empate se lo lleva el
umbral **más alto**, el más conservador para declarar permeable. Es una
convención, no un resultado.

### Desempate de la rejilla de C — regla deliberada (2026-12-05)

En caso de empate en el AUC interno medio **se elige la C más pequeña**, es
decir la **regularización más fuerte**.

Cómo se implementa: la comparación en `apilado.elegir_c` es `>` estricta y
`REJILLA_C` se recorre en orden **ascendente**, así que el primer máximo gana y
los posteriores no lo desplazan. Eso ya era el comportamiento antes del
2026-12-05, pero era un **accidente del orden de iteración**: nadie lo había
elegido ni escrito, y habría cambiado en silencio si alguien reordenaba la
rejilla o ponía `>=`. Queda como regla: de dos modelos que empatan en la
métrica de tuning, se reporta el más simple.

Cuánto importa la regla se lee en `resultados/tuning_c.csv`, que guarda el AUC
interno medio de **cada** C y no sólo el argmax. Medido el 2026-12-05 sobre B3DB
real: la curva **NO es plana**, tiene pendiente clara y un máximo interior bien
definido, con una amplitud de 0.049 a 0.094 de AUC entre el mejor y el peor
valor de C. El desempate se activa en **4 de 25 celdas** (otra C a menos de
0.0005 de la ganadora), así que aquí es una regla de borde, no lo que decide el
resultado. Si alguna vez la curva sale plana, esta misma instrumentación lo
dirá; con sólo el argmax no se podría distinguir un caso del otro.

Dónde cae el máximo de cada representación, promediando los cinco folds:

| representación | C óptima | AUC interno | amplitud de la curva |
|---|---|---|---|
| ecfp4 | **1e-4** | 0.8835 | 0.086 |
| mordred_imputado | 0.01 | 0.8852 | 0.068 |
| mordred_sin_nan | 0.01 | 0.8845 | 0.091 |
| chemberta | 0.01 | 0.8707 | 0.094 |
| chemberta_aleatorio | 0.01 | 0.8298 | 0.049 |

**Por qué hacía falta extender la rejilla, con el número que lo prueba:** el
óptimo de `ecfp4` está en 1e-4, dos pasos por debajo del 0.01 que era el suelo
de la rejilla vieja. Con el suelo viejo, ECFP4 ajustaba a 0.8456 de AUC interno
en vez de 0.8835, y eso se trasladó al fold externo: **ECFP4 pasó de 0.857 a
0.890 de ROC-AUC sólo por poder regularizar más**. No era que las huellas fueran
peores; era que la rejilla no llegaba. Tiene sentido con 2048 columnas binarias
y 5808 moléculas de entrenamiento: necesita mucha más penalización que 384
columnas densas de ChemBERTa.

## Notas operativas

Esto no son invariantes del proyecto, son consecuencias de la máquina y del
verificador. Si contradicen algo de arriba, manda lo de arriba.

### No se reescribe el trabajo de militomtzc-lang

`scripts/descargar_datos.py`, `src/datos.py`, `src/evaluar.py` y
`resultados/resumen.md` son su evidencia evaluada. Se importan, no se editan.
Puntos de reutilización ya identificados:

- `src.evaluar.metricas(y, p, umbral)` → ROC-AUC, PR-AUC, MCC y accuracy
  balanceada en una llamada.
- `src.datos.DESCRIPTORES` → 10 descriptores RDKit ya definidos, base para
  `06_probe.py`.
- `src.datos.estandarizar(smiles)` → fragmento mayor + neutralizar.

BBBP se queda como validación externa. El dataset principal es B3DB.

### `embeddings/` tiene que ir en .gitignore

Una matriz ECFP4 de 2048 bits en `float64` pesa 16 KB **por molécula**: mil
moléculas son 16 MB en un solo `.npy`, y el tope del verificador es 5 MB por
archivo. Mordred, con 1613 descriptores, es del mismo orden. Ninguna matriz real
cabe. Sólo se suben los manifests, que viven fuera de `embeddings/`, en
`manifests/<representacion>.manifest.json`, uno por matriz.

### Butina toma distancia, no similitud

`Butina.ClusterData(..., cutoff, isDistData=True)` espera un cutoff de
**distancia**. "Tanimoto 0.6" es `cutoff = 1 - 0.6 = 0.4`. Equivocarlo cambia los
clusters por completo y por tanto los splits, que son congelados. Va como
constante con nombre, nunca como literal suelto.

### Mordred devuelve NaN

Sobre la aspirina: 1455 valores numéricos de 1613, o sea 158 NaN en una molécula
normal. El patrón varía por molécula. Qué hacer con ellos es una decisión de
protocolo, no un detalle: si se imputa, la imputación va **dentro** del loop
interno o contamina.

### Auditoría de las reglas de recursos (2026-12-04)

Repasado archivo por archivo contra las cinco reglas de recursos:

- **`OMP_NUM_THREADS` / `OPENBLAS_NUM_THREADS` a 1.** `src/hilos.py` las escribe
  y hay que importarlo ANTES que numpy, porque OpenBLAS las lee al cargarse. Lo
  importan primero `01`–`06`, `src/sintetico.py` y `conftest.py`. Lo de
  `conftest.py` es el punto que faltaba: pytest lo importa antes que cualquier
  test, y es el único sitio desde el que se puede garantizar el orden.
- **`n_jobs=-2`, nunca `-1`.** `hilos.N_JOBS = -2` existe pero **hoy no se pasa a
  ninguna llamada, y es correcto que no se pase**: `LogisticRegression` con
  `lbfgs` sobre un problema binario ignora `n_jobs`, y `RidgeCV` ni siquiera lo
  acepta. No hay ninguna llamada de scikit-learn en el pipeline que paralelice.
  Escribir `n_jobs=-2` donde no hace nada sería decorar, no cumplir. La regla
  entra en vigor en cuanto aparezca un `GridSearchCV`, un `cross_val_score` o un
  `joblib.Parallel`.
  Ojo con la semántica, que es contraintuitiva: en scikit-learn `-2` significa
  "todos menos uno", así que deja UNO libre, no dos. Se usa porque CLAUDE.md lo
  pide explícitamente.
- **Mordred con `nproc` = núcleos − 2.** `hilos.nproc_mordred()` da 6 en esta
  máquina (8 lógicos) y `representaciones.py` lo pasa a `calc.pandas`.
- **Bloques de 500 escritos a disco.** `representaciones.mordred_por_bloques`.
  Cada bloque guarda las InChIKeys en el índice y al reanudar se comprueba que
  son las que tocan; si no, se recalcula en lugar de reutilizarse.
- **Nada de recalcular lo que ya está.** `comun.matriz_en_cache` y el chequeo por
  bloque. `03_embed.py --forzar` es la salida explícita.

### pip necesita truststore en esta máquina

Kaspersky intercepta HTTPS y re-firma los certificados, y el bundle de certifi que
pip trae no incluye su raíz. Toda instalación lleva
`--use-feature=truststore --timeout 180 --retries 5`. No se desactiva la
verificación TLS ni se usa `--trusted-host`.
