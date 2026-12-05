# Predicción de paso de la barrera hematoencefálica (BBBP)

Dada una molécula en formato SMILES, predecir si puede atravesar la barrera hematoencefálica.
Proyecto final de IA (ITAM, otoño 2026). Equipo: `militomtzc-lang` y `santilopq`.

## Cómo correrlo

```bash
docker compose up --build
```

Y luego abre <http://localhost:8000>. (Por ahora es el ejemplo de la plantilla; la app llega después del baseline.)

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

## Datos y modelos

- **BBBP** (Blood-Brain Barrier Penetration), de MoleculeNet: ~2 050 moléculas en SMILES con etiqueta binaria `p_np`
  (el CSV trae 2 050 filas; el artículo menciona 2 039 porque RDKit no puede leer ~11 SMILES).
- Fuente: <https://deepchemdata.s3-us-west-1.amazonaws.com/datasets/BBBP.csv> (Wu et al., MoleculeNet, 2018; original: Martins et al., 2012).
- Descarga (no se sube al repo; va en `datos/`, que está ignorado):

```bash
python scripts/descargar_datos.py
```

- Protocolo: *scaffold split* 80/10/10 con ROC-AUC, comparado contra separación al azar.
- Límites: dataset pequeño, etiquetas de fuentes distintas y ruido en los compuestos moderadamente activos.

## Cómo funciona

1. `src/datos.py`: limpia BBBP (SMILES inválidos, fragmento mayor, neutralizar, canonicalizar, deduplicar y quitar
   duplicados con etiquetas contradictorias: de 2 050 filas quedan 1 928) y calcula huellas Morgan y descriptores RDKit.
2. `src/evaluar.py`: compara tres separaciones 80/10/10: al azar, scaffold aleatorizado (con semilla) y scaffold
   determinista estilo MoleculeNet. Modelos: mayoritaria, TPSA+MW, regresión logística y random forest sobre huellas
   y descriptores. Métricas: ROC-AUC, PR-AUC, MCC y accuracy balanceada (umbral elegido en validación).
3. Pendiente: app web que dibuja la molécula y muestra la predicción con su incertidumbre; red sobre grafos opcional.

Para reproducir la tabla (necesita `pip install -r requirements.txt` y haber descargado los datos):

```bash
python -m src.evaluar --semillas 10   # escribe resultados/resultados.csv y resultados/resumen.md
```

## Resultados preliminares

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

### Dataset

**B3DB**, subconjunto de clasificación, de <https://github.com/theochem/B3DB>. **No** MoleculeNet BBBP: ése queda
como validación externa, y es el que usan `src/datos.py` y `src/evaluar.py` de la primera fase.

### Splits

Clustering de **Butina a Tanimoto 0.6 sobre ECFP4**, cinco folds externos por cluster y tres internos para tuning.
Se escriben **una sola vez** a `datos/splits.json` y de ahí sólo se leen; `src/02_splits.py` falla con error si el
archivo ya existe. Nota de implementación: `Butina.ClusterData` recibe un cutoff de *distancia*, así que Tanimoto
0.6 es `cutoff = 0.4`.

### Orden canónico

Moléculas ordenadas por **InChIKey**, con checksum de la lista. Toda matriz sigue ese orden y se acompaña de su
propio `manifests/<representacion>.manifest.json` con revisión del modelo, pooling, capa y checksum. Una matriz cuyo
checksum no cuadre hace fallar el pipeline; no pasa en silencio.

El checksum es `sha256("\n".join(inchikeys))` y se calcula en un solo sitio, `comun.checksum_moleculas`: cualquier
script que lo necesite lo importa de ahí. Un manifest por matriz, y no uno compartido, para que dos personas puedan
añadir cada una la suya sin pisarse en el merge.

### Métricas

**ROC-AUC y accuracy balanceada**, por fold externo y con su dispersión. Nunca una media sola. ECFP4 y el predictor
de clase mayoritaria aparecen en todas las tablas como referencia.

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
