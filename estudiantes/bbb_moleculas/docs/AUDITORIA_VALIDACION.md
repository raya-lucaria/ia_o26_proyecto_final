# Auditoria de la validacion (resultados de 34ed0c5, repo en 574fbbe) - 8 dic

Script: `scripts/auditoria_validacion.py` (solo lee el repo; escribe en `~/auditoria_salida/`).
Corrido en la Mac de Emilio con el entorno `molfm`, usando ecfp4 (recalculada), chemberta y
chemberta_aleatorio. **No incluye Mordred** (esa matriz no estaba en esa maquina). Para correrlo,
`congelados/splits.json` debe copiarse a `datos/splits.json` (ver observacion 1).

## Que se verifico y resultado

| Prueba | Resultado |
|---|---|
| Butina recalculado desde cero vs `congelados/splits.json` | 2,681 clusters, identicos |
| Clusters partidos entre folds externos | 0 |
| Folds | 5 x 1,452; positivos 65.4-65.5 % en cada uno |
| InChIKeys repetidas entre folds | 0 (esqueletos de 14 car. compartidos: 1) |
| Pipeline real (`apilado.construir_p_del_fold`), AUC por fold de ecfp4 y chemberta | identico a `base_por_fold.csv` (ecfp4 .914/.915/.879/.891/.850; chemberta .910/.896/.878/.865/.815) |
| AUC interno vs externo | ecfp4 .883 vs .890; chemberta .871 vs .873; aleatorio .830 vs .834 |
| Etiquetas barajadas (1 permutacion global, semilla 12345), pipeline completo, 5 folds | AUC medio ecfp4 .498, chemberta .503, aleatorio .496, stack .493 |
| Lectura del codigo (nested CV, folds internos por cluster, P out-of-fold, NNLS solo sobre `p_train`, umbral elegido en OOF, imputacion y escalado dentro del Pipeline) | sin errores encontrados |

## Hallazgo para presentar (no es fuga)

Similitud maxima de cada molecula de test al train (Tanimoto ECFP4): 28 % < 0.4, 22 % 0.4-0.5,
31 % 0.5-0.6, 9 % 0.6-0.7, 10 % >= 0.7. Butina a 0.6 no impide vecinos >= 0.6 entre clusters distintos.

AUC por cubeta (predicciones de los 5 folds):

| similitud al train | n | chemberta | aleatorio | ecfp4 | stack (3 reps) |
|---|---:|---:|---:|---:|---:|
| < 0.4 | 2043 | .775 | .788 | .792 | .797 |
| 0.4-0.5 | 1597 | .826 | .780 | .840 | .833 |
| 0.5-0.6 | 2262 | .912 | .860 | .919 | .917 |
| 0.6-0.7 | 663 | .963 | .944 | .982 | .967 |
| >= 0.7 | 695 | .966 | .901 | .972 | .964 |

El rendimiento sube con la cercania al entrenamiento. En moleculas nuevas (< 0.4) ChemBERTa no
supera a las huellas ni al control aleatorio.

## Observaciones

1. `comun.rutas_reales()` busca `datos/splits.json`, pero los splits viven en `congelados/` y
   `datos/` esta en `.gitignore`: un clon limpio no corre 04/05/06 sin copiar el archivo. No se
   modifico `src/`; es decision de Santiago.
2. La C se elige con los mismos folds internos que generan `p_train` (documentado); no se midio
   optimismo.
3. Probing: Mordred contiene los descriptores RDKit objetivo, asi que R2 ~ 0.998 es casi tautologico.
4. Las diferencias entre representaciones (~0.01 AUC) son del orden de la dispersion entre folds;
   ecfp4 > chemberta en los 5 folds (de +.001 a +.035). En el fold 2 el margen es de solo 0.0008
   (0.8789 contra 0.8781): en la practica, un empate.

## Limitaciones

Solo 3 de las 5 matrices; una sola permutacion (no 20); la tabla por cubeta usa el stack de 3
representaciones, no el de 5. Si cambian los resultados antes del congelamiento, hay que volver a
correr el script.
