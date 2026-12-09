# Controles anti-fuga: resultados, lectura y pendientes (8 dic)

Para Santiago y su Claude. Lo escribieron Emilio (militomtzc-lang) y su Claude. **Este documento no
modifica README.md, CLAUDE.md ni src/**: son de Santiago y las propuestas de texto de abajo se
ofrecen para que las revise y las pegue si le sirven.

## Procedencia (leer primero)
- Los tres controles los corrio otra herramienta (Antigravity) con un script, `07_controles.py`, en la
  Mac de Emilio, **fuera del repo**. Claude revisó los RESULTADOS, no el codigo del script linea por linea.
- Si quieres reutilizarlo (por ejemplo para Mordred), pidele el archivo a Emilio.
- Datos de entrada: `datos/moleculas.parquet` (n = 7260, inchikey ordenado), `congelados/splits.json`
  (`folds_externos`), matrices `chemberta`, `chemberta_aleatorio`; ECFP4 recalculado desde los SMILES.
  **Mordred no se evaluo** (sus matrices no estaban en la Mac de Emilio).

## 1. Resultados

### 1.1 Permutacion de etiquetas (20 permutaciones x 5 folds, regresion logistica C=0.01)
Etiquetas de train permutadas; AUC en test con etiquetas reales. Umbral fijado ANTES de correr:
|media - 0.50| <= 0.02.

| Representacion | ROC-AUC media | Desv. est. | Corridas | Cumple |
|---|---:|---:|---:|---|
| chemberta | 0.5015 | 0.0523 | 100 | Si |
| chemberta_aleatorio | 0.4913 | 0.0646 | 100 | Si |
| ecfp4 | 0.4928 | 0.0388 | 100 | Si |

### 1.2 Baseline de tokens del SMILES (11 conteos simples) frente al control aleatorio

| Modelo | F0 | F1 | F2 | F3 | F4 | Media +- SD |
|---|---:|---:|---:|---:|---:|---:|
| Tokens SMILES (C=0.01) | 0.833 | 0.820 | 0.810 | 0.813 | 0.805 | 0.816 +- 0.010 |
| Tokens SMILES (C=1.0) | 0.844 | 0.832 | 0.817 | 0.809 | 0.810 | 0.823 +- 0.014 |
| chemberta_aleatorio (C=0.01) | 0.847 | 0.842 | 0.832 | 0.827 | 0.822 | 0.834 +- 0.009 |

### 1.3 Similitud maxima test -> train (Tanimoto ECFP4)

| Split | Mediana (media de folds) | % >= 0.6 por fold (F0..F4) |
|---|---:|---|
| Butina (congelado) | ~0.49 | 22.11, 21.21, 17.01, 16.67, 16.53 |
| Azar estratificado | 1.000 | 75.62, 78.24, 75.14, 76.24, 76.93 |

En el split al azar mas de la mitad de las moleculas de test tienen un duplicado exacto en train
(estereoisomeros y formas protonadas con la misma huella sin estereoquimica). Eso es lo que el
split por clusters evita.

## 2. Lectura honesta
- **No se detecta fuga de etiquetas por estas vias.** No escribir "se descarta fuga": no se probo todo.
- Lo que SI cubre: que el ajuste y la evaluacion no usan las etiquetas reales por otra via (1.1; NO
  prueba que las matrices esten libres de etiquetas, corregido el 8 dic por santilopq: ver la seccion 4
  de `docs/CONTROLES_MORDRED.md`), que el AUC del
  control aleatorio se explica en gran parte por composicion y longitud del SMILES (1.2: 0.823 vs 0.834),
  y cuanta separacion real dan los clusters (1.3).
- Lo que NO cubre:
  - La permutacion uso un pipeline simplificado (C fija, sin validacion anidada, sin umbral, sin
    stacking). No pasa por `apilado.py`, asi que no cubre la ruta de NNLS.
  - Mordred, que es la representacion que mejor rinde, no se evaluo.
  - El 16-22% de moleculas de test con un vecino >= 0.6 en train es la similitud residual normal de
    Butina, pero PUEDE inflar levemente el AUC. Reportarlo como limite, no como "no es fuga".
- Matiz util: ChemBERTa queda +0.050 sobre el baseline de tokens (0.873 vs 0.823) y +0.039 sobre el
  aleatorio. El baseline de tokens es una referencia mas limpia del aporte del preentrenamiento.

## 3. Pendientes para Santiago (por prioridad; solo lo que falte, sin repetir)
1. Permutacion de etiquetas con las matrices de Mordred (las tienes tu). Mismo procedimiento que 1.1.
2. AUC de test por tramos de similitud maxima (< 0.6 y >= 0.6) para cuantificar el efecto residual.
3. Opcional, el control mas fuerte: 04 + 05 con etiquetas permutadas, el stack debe dar ~0.50. Hacerlo
   en una COPIA de trabajo del repo, porque 04/05 escriben en `resultados/` (versionado). Son ~14 min.
4. Decidir si el baseline de tokens entra como fila del benchmark.

## 4. Propuesta de enmienda del criterio (texto para pegar donde corresponda)
> **Enmienda del criterio anti-fuga (7-8 dic).** El 4 de dic se esperaba que `chemberta_aleatorio`
> rindiera como azar (AUC ~ 0.5), calibrado sobre el sandbox sintetico; con datos reales dio 0.834. El
> 5 de dic se reemplazo por "AUC por debajo del preentrenado y menor peso de stacking de los cinco". La
> primera condicion se cumple (0.834 < 0.873); la segunda no: tras ampliar la rejilla de C, el peso del
> aleatorio es 0.121 +- 0.076 y el menor es ecfp4 (0.040 +- 0.017); el aleatorio es el menor en 1 de 5
> folds. Ambos criterios se fijaron o modificaron despues de ver resultados, y se retiran: miden algo
> distinto a fuga, porque el control aleatorio es un baseline de caracteristicas aleatorias que
> codifica composicion y tamano, no ruido. Se sustituyen por pruebas que si detectan fuga y cuyo umbral
> se fijo antes de correrlas: (1) permutacion de etiquetas, ROC-AUC en 0.49-0.50 para ecfp4, chemberta
> y chemberta_aleatorio; (2) baseline de 11 conteos del SMILES, que alcanza 0.823, a 0.011 del
> aleatorio; (3) similitud maxima test->train, con 16-22% de las moleculas de test con un vecino >= 0.6
> bajo Butina frente a 76% en un split al azar. Limites: la permutacion uso un pipeline simplificado
> y no incluyo Mordred; la similitud residual de Butina puede inflar levemente el AUC.

## 5. Cifras desactualizadas encontradas en los textos (auditoria contra resultados/*.csv)

| Archivo | Linea | Dice | Valor actual (34ed0c5) |
|---|---:|---|---|
| BITACORA.md | 21 | mordred_imputado 0.890 +- 0.018; ecfp4 0.857 +- 0.021 | 0.891 +- 0.019; 0.890 +- 0.027 |
| CLAUDE.md | 336 | peso de chemberta_aleatorio 0.115 +- 0.072 | 0.121 +- 0.076 |
| CLAUDE.md | 360-361 | el peso del aleatorio es el menor de los cinco | el menor es ecfp4 (0.040 +- 0.017) |
| CLAUDE.md | 363-366 | el aleatorio es el menor en los folds 2, 3 y 4 | el menor es ecfp4 en los folds 0-3; el aleatorio solo en el 4 |

La fila de BITACORA es historica: basta una fila nueva que diga que esas cifras quedaron superadas por
`34ed0c5`. Las afirmaciones de CLAUDE.md si deben corregirse. Coinciden con los CSV: probing (R2 medio
de chemberta_aleatorio 0.844, HeavyAtoms 0.994, MolWt 0.980), tuning de C y el resto de BITACORA l.21.

## 6. Solape BBBP vs B3DB: es 93.1%, no 89.6%
Medido con el estandar del proyecto (`limpieza.estandarizar_mas_tautomero`): **1823 de 1959** moleculas
distintas de BBBP (2050 filas, 2039 estandarizadas) aparecen exactamente en B3DB limpio = **93.1%**
(93.4% sin quitar conflictos; 96.4% por esqueleto). El 89.6% de README.md l.119 salio de una
estandarizacion mas laxa. El script reproducible esta en la rama `solape-bbbp-b3db` del fork
(`scripts/solape_bbbp_b3db.py`) y aborta si la tabla limpia no da el checksum `3575e74c...`.
Verificacion independiente: en el sandbox de Claude la limpieza reprodujo 7286 claves, 26 conflictos,
7260 limpias y el checksum `3575e74c`.

## 7. Recomendaciones para la app (decide Santiago)
- Servir **ECFP4** (5 modelos de fold): empatado con mordred_imputado (0.890 vs 0.891, dentro del
  ruido), sin `mordredcommunity` en el contenedor, y el dominio de aplicabilidad por Tanimoto usa la
  misma huella.
- El check rechaza archivos de mas de 5 MB y las carpetas `datos/` y `modelos/`. Los 7260 vectores
  ECFP4 pesan ~30 MB: guardar los SMILES de entrenamiento (cientos de KB) y recalcular las huellas
  al arrancar. Los pesos de los 5 modelos van en otra carpeta (p. ej. `app/`).
- Para la demo con `demo = "no aplica"`: el curso lo permite solo "si asi se acordo" con el profesor;
  no esta confirmado.

## 8. Estado del calendario (8 dic, manana)
Entrega: miercoles 9 dic, 10:00. PR de la propuesta (#6) sigue abierto: no cerrarlo. La entrega es un
segundo PR (`Entrega: bbb_moleculas`) desde otra rama. Sin commits de nadie desde `34ed0c5` (5 dic).
Propuesta de hora: app hoy; congelar resultados 18:00; ensayo cronometrado 20:00; PR el miercoles 06:30.
