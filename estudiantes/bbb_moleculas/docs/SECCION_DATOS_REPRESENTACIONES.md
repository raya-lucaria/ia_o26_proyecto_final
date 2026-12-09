# Datos y representaciones moleculares

## 1. Conjunto de datos: B3DB (subconjunto de clasificación)

Para evaluar la permeabilidad a través de la barrera hematoencefálica (BBB) se utilizó el conjunto **B3DB** (subconjunto de clasificación binaria `BBB+` / `BBB−`, proveniente de `theochem/B3DB`), en lugar de MoleculeNet BBBP. B3DB reúne un mayor número de compuestos compilados de múltiples fuentes y permite estratificar por incertidumbre experimental mediante valores de $\log\text{BB}$. Además, BBBP no puede usarse como validación externa independiente porque forma parte de las fuentes agregadas en B3DB (solapamiento medido con el mismo estándar de limpieza del proyecto: 1,823 de 1,959 claves de BBBP, es decir 93.1 %, con `scripts/solape_bbbp_b3db.py`). Por ello, la única evidencia de generalización del protocolo son los folds externos agrupados por estructura.

### Limpieza y estandarización (`src/01_limpia.py`, `src/limpieza.py`)

Cada molécula se procesó con RDKit (versión `2026.09.3` del entorno fijado) siguiendo una secuencia estricta:

1. **Lectura de SMILES** y descarte de cadenas no parseables.
2. **Selección del fragmento mayor** (`LargestFragmentChooser`) para eliminar sales y mezclas.
3. **Neutralización de cargas** (`Uncharger`).
4. **Canonicalización de tautómeros** (`TautomerEnumerator().Canonicalize`) sobre la molécula ya neutra, de modo que dos tautómeros de un mismo compuesto generen la misma `InChIKey`.
5. **Verificación de ida y vuelta**: se vuelve a parsear el SMILES canónico resultante (`Chem.MolFromSmiles`) para garantizar que ninguna transformación produzca valencias inválidas aguas abajo.

| Paso | Moléculas | Cambio |
|---|---:|---:|
| Filas originales del TSV de B3DB | 7,807 | — |
| Tras estandarización (fragmento mayor, neutralización, tautómero canónico) | 7,804 | −3 |
| InChIKeys distintas (eliminación de duplicados exactos) | 7,286 | −518 |
| Descartadas por etiquetas contradictorias (`BBB+` y `BBB−`) | 26 | −26 (0.36 %) |
| **Tabla final limpia** | **7,260** | — |

**Política de conflictos de etiqueta:** cuando una misma `InChIKey` aparece en B3DB con etiquetas opuestas (`BBB+` y `BBB−`), se descarta por completo en lugar de resolverla por mayoría. Para esos 26 compuestos (0.36 % de las claves únicas) no existe una etiqueta consensuada y conservar una de ellas introduciría ruido de anotación indistinguible de un error del modelo.

### Tamaño efectivo de muestra ($n_{\text{efectivo}} \approx 4{,}000$)

Aunque la tabla final contiene **7,260 `InChIKey`s distintas**, el número de esqueletos químicos únicos (primer bloque de la `InChIKey`, que ignora estereoquímica y estado de protonación) es de **3,981** (4,644 filas comparten esqueleto con al menos otra). Los estereoisómeros y formas protonadas cuentan como filas separadas, por lo que el tamaño efectivo de muestra está cerca de **3,981** y no de 7,260.

- **Sin fuga entre folds:** al calcularse ECFP4 sin estereoquímica, los estereoisómeros tienen distancia de Tanimoto 0 y caen en el mismo cluster de Butina. De los 3,981 esqueletos, **3,980 caen íntegros en un único fold externo**; el único caso dividido corresponde a dos filas (`GQPLMRYTRLFLPF-…-N` y `-O`, óxido nitroso y su forma protonada) que comparten la misma etiqueta.
- **Ruido conocido:** 109 esqueletos (338 filas) presentan etiquetas distintas entre sus variantes de `InChIKey` completa y sobreviven al filtro de conflictos; constituyen un piso de ruido conocido del conjunto.

### Orden canónico y checksum

Todas las matrices de representaciones comparten exactamente el mismo orden de filas: **orden lexicográfico ascendente por `InChIKey`**. Para evitar comparaciones silenciosas sobre matrices desalineadas, la lista ordenada de moléculas se sella mediante `comun.checksum_moleculas`:

```
sha256("\n".join(inchikeys_en_orden))
= 3575e74c8e95cbdc0d29bf6dbd035d7d9c3e4505571e06880b068dc0bc85be21
```

Cada representación se acompaña de su propio archivo `manifests/<nombre>.manifest.json` que registra este checksum (junto con la revisión del modelo, dimensiones y parámetros). El pipeline aborta explícitamente si el checksum de alguna matriz no coincide.

### Estratos de incertidumbre

Para analizar si los errores se concentran cerca de la frontera experimental de clasificación ($\log\text{BB} = -1.0$), `estrato_incertidumbre` asigna a cada compuesto uno de cuatro estratos según la distancia $d = |\log\text{BB} - (-1.0)|$:

- `sin_logbb`: filas sin valor numérico de $\log\text{BB}$ (mayoría en B3DB, provenientes de ensayos categóricos).
- `dudosa`: $d < 0.3$ (moléculas pegadas al umbral, susceptibles de cambiar de clase entre mediciones).
- `intermedia`: $0.3 \le d < 1.0$.
- `clara`: $d \ge 1.0$.

---

## 2. Representaciones moleculares

Se comparan tres familias de representaciones (cinco matrices de tamaño $7{,}260 \times D$), más el predictor de clase mayoritaria como piso de referencia en todas las tablas. No se incluyen modelos 3D ni otros modelos fundacionales (p. ej. MoLFormer, SELFormer o CheMeleon), por lo que las conclusiones sobre modelos fundacionales se acotan a **ChemBERTa-77M-MTR**.

### 2.1. Huella estructural: `ecfp4` ($7{,}260 \times 2{,}048$)
- **Qué es:** huella circular de Morgan (ECFP4) **contada** (no binaria), radio 2, plegada a 2,048 bits en formato `uint16`, calculada con RDKit (`GetMorganGenerator`).
- **Por qué se eligió:** es el estándar clásico de quimioinformática desde 2010 y el baseline directo contra el que se mide si un modelo fundacional aporta información nueva. Se usa la versión contada porque distingue cuántas veces aparece una subestructura (p. ej., un anillo aromático frente a cuatro), información que la huella binaria colapsa.

### 2.2. Descriptores fisicoquímicos: `mordred_sin_nan` ($7{,}260 \times 898$) y `mordred_imputado` ($7{,}260 \times 1{,}613$)
- **Qué son:** descriptores moleculares 2D calculados con `mordredcommunity` v2.1.0 (`ignore_3D=True`, 1,613 descriptores en total). Se generan dos variantes:
  - `mordred_sin_nan`: descarta las columnas que presentan algún `NaN` en la tabla completa, quedando **898** descriptores.
  - `mordred_imputado`: conserva las **1,613** columnas en disco con sus `NaN` y las imputa con la mediana (`SimpleImputer(strategy="median")`) dentro del `Pipeline` en cada fold interno de entrenamiento (descartando columnas que queden enteramente `NaN` en ese fold).
- **Por qué se eligieron:** representan explícitamente la química física clásica (peso molecular, área superficial polar, lipofilicidad, donadores/aceptores de puentes de hidrógeno, etc.). Si las representaciones aprendidas convergen al espacio de descriptores clásicos, Mordred funciona como referencia directa de ese espacio.
- **Nota de protocolo:** en `mordred_sin_nan`, la selección de las 898 columnas sin `NaN` se realizó sobre toda la tabla (`tabla.loc[:, ~tabla.isna().any(axis=0)]`) para mantener un conjunto fijo de columnas comparable entre folds; aunque no utiliza etiquetas, sí inspecciona qué valores faltan en moléculas de prueba. `mordred_imputado` evita por completo esa decisión usando imputación estrictamente dentro de cada fold interno.

### 2.3. Modelo fundacional: `chemberta` ($7{,}260 \times 384$)
- **Qué es:** embeddings extraídos de **`DeepChem/ChemBERTa-77M-MTR`** (revisión fija `66b895cab8adebea0cb59a8effa66b2020f204ca` en Hugging Face), un Transformer preentrenado mediante regresión multitarea sobre propiedades moleculares a partir de SMILES. Se toma la última capa oculta (`last_hidden_state`) y se aplica **mean-pooling** sobre los tokens válidos según `attention_mask` (incluyendo `<s>` y `</s>`), con `max_length=512` (0 moléculas truncadas) y precisión `float32`.
- **Por qué se eligió:** es un modelo fundacional compacto, bien documentado y de referencia habitual en química computacional, además de estar preentrenado con un objetivo supervisado de propiedades fisicoquímicas (MTR).

### 2.4. Control sin entrenar: `chemberta_aleatorio` ($7{,}260 \times 384$)
- **Qué es:** exactamente la misma arquitectura y tokenizador de `ChemBERTa-77M-MTR` (misma revisión y protocolo de mean-pooling), pero con los **pesos inicializados aleatoriamente** (`random_init=true`, `seed=0`), sin preentrenamiento.
- **Por qué se eligió:** no constituye una sexta representación, sino el **control experimental** indispensable para aislar cuánto del desempeño (y de la información decodificable en el probing) proviene del preentrenamiento químico y cuánto de la mera estructura del tokenizador SMILES y la proyección aleatoria de la arquitectura Transformer.
