# Bitácora

Una fila por entrada. La evidencia es un link (https://…) o un archivo de esta carpeta
(por ejemplo `evidencia/2026-11-20-prueba.png`). Sin evidencia, la fila no cuenta.
Lo que ya queda en GitHub (commits, PRs, issues) no hace falta copiarlo aquí.
No subas caras ni datos personales: el repo es público.

| fecha | login | qué hice | evidencia |
|---|---|---|---|
| 2026-12-02 | militomtzc-lang | Script de descarga de BBBP en SMILES; 2050 moléculas verificadas | scripts/descargar_datos.py |
| 2026-12-02 | militomtzc-lang | Limpieza de BBBP (1928 moléculas), splits azar/scaffold y primera tabla de resultados con 10 semillas | resultados/resumen.md |
| 2026-12-04 | santilopq | Entorno Python 3.12 con 29 paquetes instalados con `--require-hashes`; los 29 hashes contrastados contra PyPI por un canal que no pasa por la inspección TLS local, sin discrepancias | requirements-lock.txt |
| 2026-12-04 | santilopq | Protocolo congelado de la segunda fase: dataset B3DB, splits por Butina a Tanimoto 0.6, orden canónico por InChIKey con checksum, ROC-AUC y accuracy balanceada por fold | README.md |
| 2026-12-04 | santilopq | Pipeline 04→05→06 corriendo entero contra matrices sintéticas: benchmark, stacking NNLS y probing lineal. El encoder aleatorio saca peso exactamente 0.000 en los cinco folds y R² −0.017 | resultados/sintetico/stack_pesos_por_fold.csv |
| 2026-12-04 | santilopq | 32 tests sobre datos con resultado conocido: particiones de folds, checksums, desempeño de azar, imputación dentro del fold y que ningún cluster de Butina se parte entre folds. Los 32 pasan | tests/test_apilado.py |
| 2026-12-04 | santilopq | Tres figuras generadas y revisadas a ojo: benchmark con dispersión por fold, peso de stacking contra AUC en solitario, y heatmap de probing con escala divergente | figures/01_benchmark.png |
| 2026-12-05 | militomtzc-lang | Embeddings de ChemBERTa-77M-MTR (mean-pooling de la última capa, 7260×384) y control con pesos aleatorios, sobre B3DB limpio; checksum de moléculas idéntico al de santilopq | manifests/chemberta.manifest.json |
| 2026-12-05 | militomtzc-lang | Diagnóstico de checksum distinto al regenerar la tabla: RDKit 2026.03.1 vs 2026.09.3 del lock; con 2026.09.3 coincide (3575e74c…) | manifests/chemberta_aleatorio.manifest.json |
| 2026-12-05 | militomtzc-lang | Revisión del stacking: los folds internos al azar inflan p_train (AUC interno 0.908 vs 0.880 agrupado en BBBP); parche con StratifiedGroupKFold por cluster | src/apilado.py |
| 2026-12-05 | santilopq | Faltaba el paso que escribe los descriptores RDKit: `06_probe.py` nunca había corrido sobre datos reales, sólo contra el sandbox, que se los fabricaba. Escrito `01b_descriptores.py` con los 10 de `src.datos.DESCRIPTORES` y checksum de moléculas al lado del parquet | src/01b_descriptores.py |
| 2026-12-05 | santilopq | Probing sobre B3DB real: el control sin entrenar `chemberta_aleatorio` da R² **+0.844**, no negativo. Acierta lo que se cuenta (HeavyAtoms +0.994, MolWt +0.980) y falla donde hace falta química (HBD +0.598, RotB +0.652), que es justo donde el preentrenado mejora (0.974 y 0.866). Criterio del control enmendado en CLAUDE.md | resultados/probing_media.csv |
