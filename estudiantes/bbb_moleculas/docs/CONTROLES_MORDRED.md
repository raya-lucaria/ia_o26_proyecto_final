# Controles con Mordred: permutación de etiquetas y AUC por similitud (8 dic)

Cierra los pendientes 1 y 2 de la sección 3 de `docs/CONTROLES_ANTIFUGA.md`. Corrido por santilopq con
Claude Code el 2026-12-08, en la máquina que tiene las matrices de Mordred.
**No modifica ningún resultado de `34ed0c5`**: los dos scripts sólo leen lo existente y fallan si su
archivo de salida ya existe.

## 1. Qué se corrió y con qué

| | |
|---|---|
| Scripts | `scripts/controles_mordred.py` (~6 min), `scripts/auc_por_similitud.py` (~2 min) |
| Salidas | `resultados/controles_mordred.csv` (315 filas), `resultados/auc_por_similitud.csv` (90 filas) |
| Moléculas | B3DB limpio, n = 7260, checksum de la lista `3575e74c…` |
| Splits | `congelados/splits.json`, sin regenerar; se exige que `datos/splits.json` sea idéntico byte a byte |
| Modelo | `apilado._ajustar`, el `Pipeline` de `04_base.py`: mediana → escalado → logística L2 |
| Versiones | Python 3.12.10, RDKit 2026.9.3, scikit-learn 1.9.1, numpy 2.5.5, scipy 1.18.1, pandas 3.1.2 |

Las matrices no están en git. Identidad de los archivos usados:

| Matriz | Forma | Bytes | SHA256 del archivo |
|---|---|---:|---|
| `mordred_sin_nan.npy` | 7260 × 898 | 26078048 | `6bf1989a20611eacd198d41ee5c251b3abf6b781aaefa2f90d15c8901516e097` |
| `mordred_imputado.npy` | 7260 × 1613 | 46841648 | `cc22c8dbd9c4688180510558a102c60a011e94b777d3a1ffcb56a5c76e55df36` |

El checksum de la lista de moléculas (`comun.checksum_moleculas`) coincide con los dos manifests. Como
el `.npy` no lleva InChIKeys, se compararon además sus valores con los 15 bloques originales de
Mordred, que sí las llevan: mismas filas, mismo orden, mismos valores.

## 2. Permutación de etiquetas

20 permutaciones × 5 folds externos, C = 0.01 fija. Se permutan sólo las etiquetas de train, con una
permutación independiente por fold (semilla `[0, permutación, fold]`, la misma para todas las
representaciones); el test se evalúa con las etiquetas reales. La mediana de `mordred_imputado` se
calcula con el train de cada fold. **Umbral: |media − 0.50| ≤ 0.02**, el publicado en `574fbbe` antes
de esta corrida.

| Representación | ROC-AUC media | Desv. est. | Mín–máx | Corridas | Cumple |
|---|---:|---:|---:|---:|---|
| mordred_sin_nan | 0.4943 | 0.0639 | 0.379–0.663 | 100 | **Sí** |
| mordred_imputado | 0.4943 | 0.0578 | 0.379–0.616 | 100 | **Sí** |
| ecfp4 (referencia) | 0.4869 | 0.0396 | 0.400–0.623 | 100 | Sí |
| mayoritaria | 0.5000 | 0 | — | — | por construcción |

Media de las 20 permutaciones en cada fold, y control positivo con el mismo código y las etiquetas
reales:

| Representación | Etiquetas de train | F0 | F1 | F2 | F3 | F4 | Media |
|---|---|---:|---:|---:|---:|---:|---:|
| mordred_sin_nan | permutadas | 0.488 | 0.501 | 0.494 | 0.504 | 0.485 | 0.494 |
| mordred_sin_nan | reales | 0.920 | 0.899 | 0.879 | 0.870 | 0.858 | 0.885 |
| mordred_imputado | permutadas | 0.497 | 0.503 | 0.485 | 0.501 | 0.485 | 0.494 |
| mordred_imputado | reales | 0.917 | 0.895 | 0.887 | 0.884 | 0.867 | 0.890 |
| ecfp4 | permutadas | 0.487 | 0.482 | 0.489 | 0.495 | 0.482 | 0.487 |
| ecfp4 | reales | 0.875 | 0.882 | 0.837 | 0.837 | 0.853 | 0.857 |

- Las filas «reales» usan C = 0.01 fija y **no** sustituyen al benchmark, que elige C por fold.
- `ecfp4` no estaba en el encargo: se añadió porque CLAUDE.md la exige en todas las tablas. Emilio
  obtuvo 0.4928 ± 0.0388 con otro script y otras permutaciones.
- La media de `ecfp4` cumple, pero queda por debajo de 0.50 más de lo que sugiere su error estándar
  (0.013 frente a ~0.004, con las 20 medias por permutación). No tenemos explicación verificada.

## 3. ROC-AUC por similitud máxima test → train

Similitud Tanimoto sobre ECFP4 binaria (la del clustering de Butina) entre cada molécula de test y su
vecina más parecida de train. C por fold leída de `resultados/tuning_c.csv`. Comprobación previa: el AUC
del fold completo reproduce `resultados/base_por_fold.csv` en las 25 celdas, con diferencia 0.

| Tramo | n | Positivas | n por fold (F0..F4) |
|---|---:|---:|---|
| < 0.6 | 5902 | 63.6 % | 1131, 1144, 1205, 1210, 1212 |
| ≥ 0.6 | 1358 | 73.6 % | 321, 308, 247, 242, 240 |

Los porcentajes ≥ 0.6 por fold (22.11, 21.21, 17.01, 16.67, 16.53) son los mismos que midió Emilio.

Media ± desviación entre los cinco folds:

| Representación | Todo el test | < 0.6 | ≥ 0.6 | (< 0.6) − todo |
|---|---:|---:|---:|---:|
| mordred_imputado | 0.891 ± 0.019 | 0.869 ± 0.014 | 0.971 ± 0.019 | −0.023 ± 0.005 |
| ecfp4 | 0.890 ± 0.027 | 0.861 ± 0.023 | 0.974 ± 0.017 | −0.029 ± 0.006 |
| mordred_sin_nan | 0.884 ± 0.024 | 0.860 ± 0.020 | 0.967 ± 0.025 | −0.024 ± 0.006 |
| chemberta | 0.873 ± 0.037 | 0.847 ± 0.036 | 0.959 ± 0.026 | −0.026 ± 0.006 |
| chemberta_aleatorio | 0.834 ± 0.010 | 0.817 ± 0.007 | 0.926 ± 0.038 | −0.017 ± 0.004 |
| mayoritaria | 0.500 | 0.500 | 0.500 | 0 |

Valores por fold:

| Representación | < 0.6 (F0..F4) | ≥ 0.6 (F0..F4) |
|---|---|---|
| mordred_imputado | 0.888, 0.873, 0.869, 0.866, 0.848 | 0.983, 0.997, 0.970, 0.961, 0.947 |
| ecfp4 | 0.879, 0.881, 0.854, 0.867, 0.825 | 0.985, 0.996, 0.968, 0.969, 0.951 |
| mordred_sin_nan | 0.893, 0.860, 0.859, 0.849, 0.839 | 0.984, 0.997, 0.969, 0.954, 0.932 |
| chemberta | 0.879, 0.865, 0.859, 0.845, 0.787 | 0.984, 0.988, 0.957, 0.936, 0.932 |
| chemberta_aleatorio | 0.826, 0.821, 0.819, 0.810, 0.811 | 0.960, 0.961, 0.907, 0.931, 0.871 |

Lectura:
- En las 25 celdas el AUC es mayor en el tramo ≥ 0.6, entre 0.10 y 0.11 de media.
- Sobre moléculas sin vecino ≥ 0.6 en train, el AUC es entre 0.017 y 0.029 menor que el reportado. Es
  la cifra que conviene citar como límite.
- El orden de las medias es el mismo en el tramo < 0.6 que en el test completo. La distancia entre
  `mordred_imputado` y `ecfp4` ahí (0.008) cambia de signo según el fold: no permite declarar ganador.

## 4. Qué NO cubre

- **La permutación no detecta etiquetas metidas en las características.** Con una matriz artificial
  cuya única columna es la propia etiqueta, este mismo código da 1.000 con etiquetas reales y 0.51 de
  media con permutadas, y por tanto «cumple». Lo que comprueba es que el ajuste y la evaluación no
  usan las etiquetas reales de train o de test por otra vía. Que las matrices no contienen etiquetas
  se apoya en cómo se construyen (sólo desde el SMILES), no en esta prueba. La sección 2 de
  `docs/CONTROLES_ANTIFUGA.md` se lo atribuía a la permutación y se corrigió el 8 dic.
- La permutación usa C fija: no pasa por la elección de C, el umbral ni el stacking NNLS.
- El script original de Emilio (`07_controles.py`) no está en el repo: se siguió el protocolo escrito,
  no se comparó el código. Cómo generó él las permutaciones puede diferir.
- `mordred_sin_nan` descarta columnas mirando los NaN de las 7260 moléculas, test incluido. No usa
  etiquetas y es una decisión congelada del protocolo, pero ninguna de estas pruebas la evalúa.
- El AUC por tramo es descriptivo, no causal: los dos tramos difieren también en proporción de
  positivas y en qué moléculas contienen. El tramo ≥ 0.6 tiene sólo entre 59 y 98 negativas por fold.
- El corte 0.6 es el de Butina. No se midieron cortes más estrictos con Mordred.

## 5. Conclusión

El umbral fijado de antemano **se cumple** en las dos matrices de Mordred. No se detecta fuga de
etiquetas por esta vía, con el alcance limitado de la sección 4. La similitud residual entre folds sí
acompaña a un AUC más alto, y queda cuantificada en la sección 3.

## Reproducir

Hacen falta las matrices en `datos/embeddings/`, `datos/moleculas.parquet` y una copia de
`congelados/splits.json` en `datos/splits.json`. Desde `estudiantes/bbb_moleculas`:

    python scripts/controles_mordred.py --salida otra_ruta.csv
    python scripts/auc_por_similitud.py --salida otra_ruta.csv
