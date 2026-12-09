# Permeabilidad de la barrera hematoencefálica: comparación de representaciones moleculares (B3DB)

Dada una molécula en formato SMILES, predecir si puede atravesar la barrera hematoencefálica.
Proyecto final de IA (ITAM, otoño 2026). Equipo: `militomtzc-lang` y `santilopq`.

La pregunta de fondo: ¿los modelos fundacionales moleculares (ChemBERTa-77M-MTR) producen mejores representaciones que las huellas y descriptores clásicos? Se compara bajo un solo protocolo, con apilamiento y probing para explicar el resultado.

## Cómo correrlo

```bash
docker compose up --build
```

Y luego abre <http://localhost:8000>. (Es la app: pega un SMILES y muestra la molécula y la predicción. Ver «La app».)

### Reproducir el benchmark

Los splits son **congelados** y se versionan en `congelados/splits.json`. La ruta de trabajo del pipeline es
`datos/splits.json`, y `datos/` no se sube (es la convención de la plantilla y `herramientas/revisar.py` la exige),
así que lo primero es restaurar esa copia:

```bash
cp congelados/splits.json datos/splits.json
```

Nunca se corre `src/02_splits.py` para obtenerla: ese script los **recalcula**, y los splits congelados son los que
sostienen todos los números reportados. Falla a propósito si `datos/splits.json` ya existe.

Con los splits en su sitio, y una vez que `datos/moleculas.parquet` y las matrices de `datos/embeddings/` existen
(`src/01_limpia.py`, `src/03_embed.py` y `src/03_embed_chemberta.py`):

```bash
python src/01b_descriptores.py --raiz datos   # descriptores RDKit para el probing
python src/04_base.py         --raiz datos
python src/05_stack.py        --raiz datos
python src/06_probe.py        --raiz datos
```

## La app

`docker compose up --build` y abre <http://localhost:8000>. No hay que descargar nada: los pesos (`app/pesos/`) y las
moléculas de entrenamiento (`app/entrenamiento.csv`) van en el repo. También responde JSON en
`/api/prediccion?smiles=CCO`.

Estandariza el SMILES igual que `src/01_limpia.py`, calcula su ECFP4 contada y promedia la probabilidad de **los cinco
modelos de los folds externos**; no hay un modelo entrenado con todo B3DB. Muestra:

- **Probabilidad media**, y BBB+ si llega a 0.68, la media de los `umbral_interno` de `ecfp4` en
  `resultados/base_por_fold.csv`.
- **Desviación entre los cinco modelos.**
- **Similitud Tanimoto máxima** (ECFP4 binaria) con las moléculas de B3DB. En test, la mediana bajo Butina es ~0.49.

Límites:

- Demo académica, no apta para uso clínico. Entrenada en B3DB, **sin validación externa**.
- El ROC-AUC por fold (0.914, 0.915, 0.879, 0.891, 0.850) es de cada modelo por separado. El promedio de los cinco y
  su umbral medio no se han evaluado: toda molécula de B3DB la vieron cuatro de ellos.
- La desviación mide desacuerdo entre modelos que comparten gran parte del entrenamiento. No es un intervalo de
  confianza, y puede ser pequeña en una predicción equivocada.
- ECFP4 se calcula sin estereoquímica: dos estereoisómeros reciben la misma predicción.

`python scripts/entrenar_app.py` regenera los pesos, y sólo los escribe si reproducen esos cinco ROC-AUC.

## Resultados (B3DB)

**Respuesta corta:** en este protocolo, ChemBERTa-77M-MTR **no** supera a las representaciones clásicas. `ecfp4` y
`mordred_imputado` quedan por encima de él en los cinco folds, y empatan entre sí. En el fold 2 el margen de `ecfp4`
sobre ChemBERTa es de sólo 0.0008 (0.8789 contra 0.8781): en la práctica, un empate.

Regresión logística L2 sobre cada matriz, 7260 moléculas, cinco folds externos por cluster de Butina. Media ± desviación
entre folds; la accuracy balanceada usa el umbral elegido dentro del train.

| representación | ROC-AUC | F0 | F1 | F2 | F3 | F4 | accuracy balanceada |
|---|---|---|---|---|---|---|---|
| stack NNLS (las cinco) | 0.898 ± 0.023 | 0.928 | 0.910 | 0.897 | 0.892 | 0.866 | 0.807 ± 0.028 |
| `mordred_imputado` | 0.891 ± 0.019 | 0.917 | 0.901 | 0.887 | 0.884 | 0.867 | 0.804 ± 0.021 |
| `ecfp4` | 0.890 ± 0.027 | 0.914 | 0.915 | 0.879 | 0.891 | 0.850 | 0.801 ± 0.031 |
| `mordred_sin_nan` | 0.884 ± 0.024 | 0.920 | 0.893 | 0.879 | 0.870 | 0.858 | 0.797 ± 0.033 |
| `chemberta` | 0.873 ± 0.037 | 0.910 | 0.896 | 0.878 | 0.865 | 0.815 | 0.783 ± 0.030 |
| `chemberta_aleatorio` | 0.834 ± 0.010 | 0.847 | 0.842 | 0.832 | 0.828 | 0.822 | 0.775 ± 0.016 |
| `mayoritaria` | 0.500 ± 0.000 | 0.500 | 0.500 | 0.500 | 0.500 | 0.500 | 0.500 ± 0.000 |

![Benchmark: ROC-AUC y accuracy balanceada por representación](figures/01_benchmark.png)

| representación | peso en el stack | R² medio del probing | ROC-AUC sin vecinos ≥ 0.6 en train |
|---|---|---|---|
| `mordred_imputado` | 0.385 ± 0.134 | 0.998 ± 0.005 | 0.869 ± 0.014 |
| `ecfp4` | 0.040 ± 0.017 | 0.941 ± 0.008 | 0.861 ± 0.023 |
| `mordred_sin_nan` | 0.215 ± 0.104 | 0.997 ± 0.007 | 0.860 ± 0.020 |
| `chemberta` | 0.250 ± 0.042 | 0.952 ± 0.004 | 0.847 ± 0.036 |
| `chemberta_aleatorio` | 0.121 ± 0.076 | 0.844 ± 0.007 | 0.817 ± 0.007 |
| `mayoritaria` | no entra | no aplica | 0.500 ± 0.000 |

- **Benchmark.** `mordred_imputado` y `ecfp4` difieren en 0.002 de media, y cuál gana cambia según el fold: no hay
  ganador. ChemBERTa queda 0.017 por debajo de `ecfp4`, con diferencias por fold de 0.001 a 0.035.
- **Stacking.** Combinar las cinco mejora a `mordred_imputado` en cuatro de cinco folds, 0.007 de media. El peso no mide
  calidad en solitario: `ecfp4` empata en el primer puesto y recibe el peso menor, mientras que ChemBERTa recibe el
  segundo mayor ([figura](figures/02_peso_vs_auc.png)). No sabemos por qué. La redundancia
  con Mordred no basta para explicarlo: las predicciones de ChemBERTa se parecen más a las de `mordred_imputado` que las
  de `ecfp4` (0.870 ± 0.014 contra 0.836 ± 0.022; correlación de Pearson out-of-fold, media de los cinco folds) y
  aun así ChemBERTa recibe más peso.
- **Qué aporta el preentrenamiento.** ChemBERTa supera a su versión sin entrenar en 0.039 de media y en cuatro de cinco
  folds. El probing muestra dónde: donadores de hidrógeno (R² 0.598 → 0.974), logP (0.688 → 0.963) y enlaces rotables
  (0.652 → 0.866). El tamaño ya lo recupera el modelo sin entrenar ([figura](figures/03_probing.png)).

Límites:

- Las diferencias entre las primeras representaciones son menores que la dispersión entre folds. Son cinco folds y no
  se hizo una prueba de significancia.
- Sin vecinos cercanos en train (última columna) el ROC-AUC baja entre 0.017 y 0.029 en las cinco matrices.
- El R² de Mordred es casi tautológico: sus columnas contienen los descriptores que se predicen.
- Los controles no detectan fuga de etiquetas por las vías probadas; su alcance y lo que no cubren están en
  `docs/CONTROLES_ANTIFUGA.md`, `docs/CONTROLES_MORDRED.md` y `docs/AUDITORIA_VALIDACION.md`.
- La conclusión vale para ChemBERTa-77M-MTR con embeddings fijos y un clasificador lineal, no para todos los modelos
  fundacionales ni para un modelo reajustado (*fine-tuning*).

Valores por fold en `resultados/`: `base_por_fold.csv`, `stack_metricas_por_fold.csv`, `stack_pesos_por_fold.csv`,
`probing_por_fold.csv` y `auc_por_similitud.csv`.

## Datos y modelos (primera fase, BBBP)

- **BBBP** (Blood-Brain Barrier Penetration), de MoleculeNet: ~2 050 moléculas en SMILES con etiqueta binaria `p_np`
  (el CSV trae 2 050 filas; el artículo menciona 2 039 porque RDKit no puede leer ~11 SMILES).
- Fuente: <https://deepchemdata.s3-us-west-1.amazonaws.com/datasets/BBBP.csv> (Wu et al., MoleculeNet, 2018; original: Martins et al., 2012).
- Descarga (no se sube al repo; va en `datos/`, que está ignorado):

```bash
python scripts/descargar_datos.py
```

- Protocolo: *scaffold split* 80/10/10 con ROC-AUC, comparado contra separación al azar.
- Límites: dataset pequeño, etiquetas de fuentes distintas y ruido en los compuestos moderadamente activos.

## Cómo funciona (primera fase, BBBP)

1. `src/datos.py`: limpia BBBP (SMILES inválidos, fragmento mayor, neutralizar, canonicalizar, deduplicar y quitar
   duplicados con etiquetas contradictorias: de 2 050 filas quedan 1 928) y calcula huellas Morgan y descriptores RDKit.
2. `src/evaluar.py`: compara tres separaciones 80/10/10: al azar, scaffold aleatorizado (con semilla) y scaffold
   determinista estilo MoleculeNet. Modelos: mayoritaria, TPSA+MW, regresión logística y random forest sobre huellas
   y descriptores. Métricas: ROC-AUC, PR-AUC, MCC y accuracy balanceada (umbral elegido en validación).
3. `main.py` y `app/`: app web que dibuja la molécula y muestra la predicción con su incertidumbre.

Para reproducir la tabla (necesita `pip install -r requirements.txt` y haber descargado los datos):

```bash
python -m src.evaluar --semillas 10   # escribe resultados/resultados.csv y resultados/resumen.md
```

## Resultados preliminares (primera fase, BBBP)

Ver `resultados/resumen.md`. Resumen: con huellas, el AUC cae de ~0.92 (azar) a ~0.69 (scaffold determinista), y bajo
ese split un modelo de solo TPSA + peso molecular iguala al random forest. El scaffold aleatorizado es mucho más
benigno (~0.90). El scaffold determinista depende del orden de filas del CSV (desempate) y tiene una sola partición,
así que su desviación solo refleja la aleatoriedad del modelo.

## Protocolo congelado (segunda fase)

Esta fase pregunta si los modelos fundacionales moleculares producen mejores representaciones que las huellas
clásicas. Tres resultados: un benchmark de varias representaciones bajo un solo protocolo, *stacked generalization*
para ver cuáles usa de verdad el meta-aprendiz, y probing lineal de cada embedding contra descriptores clásicos, que
es lo que explica el benchmark en lugar de sólo reportarlo.

Las cuatro decisiones de abajo están **congeladas**: no se cambian para que salgan mejores números.

### Alcance real

Tres familias de representaciones, cinco matrices:

| familia | matrices | columnas |
|---|---|---|
| huella estructural | `ecfp4` | 2048 (contada) |
| descriptores | `mordred_sin_nan`, `mordred_imputado` | 898 y 1613 |
| modelo fundacional | `chemberta`, `chemberta_aleatorio` | 384 cada una |

`chemberta_aleatorio` es el mismo ChemBERTa-77M-MTR con los pesos **sin entrenar**, no una sexta representación:
es el baseline contra el que se mide qué aporta el preentrenamiento. Y `mayoritaria` (clase mayoritaria) aparece en
todas las tablas como piso.

Eso es todo lo que hay. **No** se comparan MoLFormer, SELFormer ni CheMeleon, y no se promete hacerlo: con un solo
modelo fundacional, la conclusión se enuncia sobre ChemBERTa-77M-MTR y no sobre «los modelos fundacionales
moleculares» en general.

### Representaciones: dos detalles que afectan la lectura

- **El filtro de columnas de `mordred_sin_nan` se calculó sobre TODAS las moléculas**, no sobre el train de cada
  fold: `representaciones.py` hace `tabla.loc[:, ~tabla.isna().any(axis=0)]` sobre la tabla completa, y de 1613
  columnas quedan 898. Es una decisión de protocolo deliberada (así el conjunto de columnas no depende de los
  splits y las dos variantes de Mordred son comparables entre sí), y **no mira las etiquetas**, así que no es fuga
  de etiqueta. Pero sí usa los valores de las moléculas de test para decidir qué columnas existen, y eso hay que
  declararlo en lugar de que se descubra leyendo el código. La variante sin ese problema es `mordred_imputado`, que
  conserva las 1613 e imputa dentro del loop interno.
- `mordred_imputado` se guarda en disco **con sus NaN dentro**; los rellena un `SimpleImputer(strategy="median")`
  dentro del `Pipeline`, una vez por fold interno. Efecto secundario: el imputador descarta las columnas que están
  enteras en NaN en el train de ese fold, así que 1613 es un máximo y el número que ve el modelo varía por fold.

### Dataset

**B3DB**, subconjunto de clasificación, de <https://github.com/theochem/B3DB>. **No** MoleculeNet BBBP, que es el
que usan `src/datos.py` y `src/evaluar.py` de la primera fase.

BBBP **no es validación externa de este trabajo**, y decirlo sería un error: los dos conjuntos se solapan en gran
medida (medido con el estándar de limpieza del proyecto: 1823 de 1959 moléculas distintas de BBBP, es decir 93.1 %, aparecen también en B3DB limpio), porque B3DB se construyó agregando fuentes
y BBBP es una de ellas. Un modelo entrenado en B3DB evaluado en BBBP estaría viendo mayormente moléculas que ya
conoce, y el número saldría alto sin medir generalización. Mientras no haya un conjunto realmente independiente, la
única evidencia de generalización de este proyecto son los **folds externos por cluster de Butina**, y así hay que
leerla.

La cifra se reproduce con `scripts/solape_bbbp_b3db.py`, que aborta si la tabla limpia no da el checksum `3575e74c…`. Con las mismas moléculas, 93.4 % sin quitar las de etiqueta en conflicto y 96.4 % por esqueleto (primer bloque de la InChIKey).

#### Etiquetas en conflicto: se descartan (política confirmada)

Una misma molécula aparece a veces en B3DB marcada como BBB+ **y** como BBB−, porque el dataset agrega fuentes que
no coinciden. Esas InChIKeys **se descartan**, no se resuelven por mayoría. Confirmado el 2026-12-05 y **no se
cambia**: la tabla, los splits y las cinco matrices ya están construidos con esta política, así que tocarla ahora
invalidaría el checksum y obligaría a recalcularlo todo.

El razonamiento: para esa molécula no hay respuesta correcta, y quedarse con una de las dos metería ruido que
después se lee como error del modelo. La alternativa razonable era votación por mayoría de las filas.

El costo exacto, del informe de `src/01_limpia.py`:

| paso | moléculas |
|---|---|
| filas del TSV | 7807 |
| estandarizadas (fragmento mayor, neutralizar, tautómero canónico) | 7804 |
| InChIKeys distintas | 7286 |
| **descartadas por etiquetas en conflicto** | **26** |
| **finales** | **7260** |

O sea que la política cuesta **26 moléculas, el 0.36 %**. Tres SMILES no sobrevivieron a la estandarización y 518
filas eran duplicados de una InChIKey ya vista.

#### n efectivo: 7260 filas no son 7260 estructuras

La tabla tiene **7260 InChIKeys distintas**, y es el número que usan los splits y las matrices. Pero sólo hay
**3981 esqueletos distintos** (primer bloque de la InChIKey, que ignora estereoquímica y protonación): 4644 de las
7260 claves comparten esqueleto con al menos otra. Los estereoisómeros y las formas protonadas de una misma
molécula cuentan como filas separadas, así que **el tamaño efectivo de muestra está más cerca de 3981 que de 7260**
y los intervalos calculados sobre 7260 observaciones independientes serían optimistas.

Esto **no** es fuga entre folds, y se comprobó: de los 3981 esqueletos, **3980 caen enteros en un solo fold
externo**. El único que se parte son dos filas (`GQPLMRYTRLFLPF-…-N` y `-O`, óxido nitroso y su forma protonada),
con la misma etiqueta. El motivo es que ECFP4 se calcula sin estereoquímica, así que los estereoisómeros tienen
huella idéntica, distancia de Tanimoto 0 y caen en el mismo cluster de Butina.

Dato relacionado que conviene decir: **109 esqueletos tienen etiquetas distintas entre sus claves**, cubriendo 338
filas. El filtro de conflictos de etiqueta trabaja sobre la InChIKey **completa**, así que estos pares sobreviven.
No se tocan —la tabla y los embeddings ya están construidos— pero son un suelo de ruido conocido.

### Splits

Clustering de **Butina a Tanimoto 0.6 sobre ECFP4**, cinco folds externos por cluster y tres internos para tuning.
Se escriben **una sola vez** a `datos/splits.json` y de ahí sólo se leen; `src/02_splits.py` falla con error si el
archivo ya existe. Nota de implementación: `Butina.ClusterData` recibe un cutoff de *distancia*, así que Tanimoto
0.6 es `cutoff = 0.4`.

### Orden canónico

Moléculas ordenadas por **InChIKey**, con checksum de la lista. Toda matriz sigue ese orden y se acompaña de su
propio `manifests/<representacion>.manifest.json` con revisión del modelo, pooling, capa y checksum. Una matriz cuyo
checksum no cuadre hace fallar el pipeline; no pasa en silencio.

#### `congelados/splits.json`: la excepción deliberada a la regla de `datos/`

La ruta de trabajo del pipeline es `datos/splits.json`, y `datos/` está en `.gitignore` porque la plantilla del
curso lo exige: `herramientas/revisar.py` tiene `datos` en `CARPETAS_PROHIBIDAS` y marca **error duro**, no aviso,
para cualquier archivo que se suba desde ahí.

Pero los splits son el único archivo de `datos/` que **tiene** que viajar con el repo: están congelados, todos los
números reportados cuelgan de ellos, y si cada máquina los recalculara los resultados dejarían de ser comparables
(`src/02_splits.py` falla a propósito si el archivo ya existe, justo para que nadie los regenere por costumbre).
Son 219 KB, muy por debajo del tope de 5 MB por archivo.

La solución es la copia versionada en **`congelados/splits.json`**, carpeta no prohibida, y el paso de copia
documentado en «Cómo correrlo». No se arregla con una negación en `.gitignore` porque la exclusión es de
directorio y la raíz del repo también lleva `datos/`: git no desciende en un directorio excluido, así que una
negación local no bastaría, y el `.gitignore` de la raíz está fuera de esta carpeta.

El checksum es `sha256("\n".join(inchikeys))` y se calcula en un solo sitio, `comun.checksum_moleculas`: cualquier
script que lo necesite lo importa de ahí. Un manifest por matriz, y no uno compartido, para que dos personas puedan
añadir cada una la suya sin pisarse en el merge.

### Métricas

**ROC-AUC y accuracy balanceada**, por fold externo y con su dispersión. Nunca una media sola. ECFP4 y el predictor
de clase mayoritaria aparecen en todas las tablas como referencia.

## Relación con trabajo previo

Dos preprints usan encoders moleculares **inicializados al azar** como control, que es exactamente el papel que
aquí juega `chemberta_aleatorio`:

- arXiv **2610.18651** (Sieben y Zimmermann, 2026; versión v2, 14 oct 2026, taller AI4Science de NeurIPS 2026) — *Does Pretraining Teach Chemical Language Models Chemistry?* Estudia modelos de lenguaje químico en 64 conjuntos de propiedades moleculares. Reporta que las ganancias del preentrenamiento no escalan, que el rendimiento se satura por debajo de los baselines de gradient boosting, que solo el preentrenamiento supervisado con descriptores fisicoquímicos mejora de forma consistente, y que algunos modelos preentrenados quedan peor que un codificador inicializado al azar.
- arXiv **2607.02140** (Karnysheva, Klakow y Lee, Universidad del Saarland; versión v2, 8 sep 2026) — *Probing Chemical Language Models: Effects of Pre-training and Fine-tuning*. Sondea 78 subestructuras moleculares en ocho modelos preentrenados y seis inicializados al azar. Reporta que el preentrenamiento mejora en general el conocimiento de la estructura molecular, sobre todo en las capas superiores, y que los modelos aleatorios ya codifican bien los anillos en la primera capa.

Ninguno de los dos prueba la pregunta de este trabajo (barrera hematoencefálica con splits por cluster ni el stacking con pesos); su lugar aquí es mostrar que el control con encoder aleatorio es una práctica ya usada, y que el primero apunta en la misma dirección que lo observado en este proyecto (el control aleatorio queda cerca del preentrenado: AUC 0.834 contra 0.873). No se afirma que los resultados coincidan más allá de eso.

## Entorno

Dos archivos, y no son intercambiables:

- `requirements.txt` — versiones fijas, portable entre plataformas. Es lo que usa el `Dockerfile`.
- `requirements-lock.txt` — las mismas versiones **más el hash sha256** de cada wheel, para
  `pip install --require-hashes`. Sólo sirve en la plataforma para la que se generó, porque los hashes son de wheels
  concretos.

La pila de `transformers` para ChemBERTa va aparte, en `requirements-embed.txt`, porque sus pines de numpy chocan
con los de la pila de cheminformática. Sólo `src/03_embed.py` la necesita.

Python **3.12**, igual que el `Dockerfile`, para que lo que corre en la máquina sea lo que corre en el contenedor.
`numpy==2.5.5` y `scipy==1.18.1` exigen 3.12 y no publican wheels para 3.11.

El entorno virtual vive **fuera** de esta carpeta por dos razones. La primera es que `herramientas/revisar.py` rechaza
un `.venv/` dentro de la carpeta de equipo. La segunda la aprendimos por las malas: esta carpeta está sincronizada con
OneDrive, y un venv son miles de archivos pequeños. Al borrar y recrear un venv dentro de OneDrive, la sincronización
resucitó archivos del venv viejo y dejó dos versiones de pip conviviendo en el mismo `site-packages`
(`pip-23.2.1.dist-info` y `pip-25.0.1.dist-info`), con pip inservible. Los paquetes del proyecto habían quedado bien;
sólo pip se rompió. **El venv no va en una carpeta sincronizada.** El de esta máquina está en
`C:\Users\santi\venvs\bbb_moleculas`.

En máquinas con inspección HTTPS local (antivirus que re-firma certificados), pip necesita leer el almacén de
certificados del sistema:

```bash
pip install --use-feature=truststore --require-hashes --only-binary=:all: -r requirements-lock.txt
```

No se desactiva la verificación TLS ni se usa `--trusted-host`.

## Reparto

- `militomtzc-lang`: datos, modelos y evaluación.
- `santilopq`: app, Docker y figuras.
- Los dos: revisión cruzada y ensayo de la presentación. Cada quien hace commits con su propia cuenta.
