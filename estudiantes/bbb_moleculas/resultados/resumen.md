# Resultados (media ± desviación entre semillas)

Datos tras limpieza: {'filas_csv': 2050, 'validos': 2039, 'invalidos': 11, 'contradictorios_eliminados': 29, 'finales': 1928, 'duplicados_eliminados': 82, 'positivos': 1474, 'scaffolds_distintos': 1012}

| modelo | split | ROC-AUC | PR-AUC | MCC | bal. acc. |
|---|---|---|---|---|---|
| LR (descriptores) | azar | 0.844 ± 0.037 | 0.928 ± 0.025 | 0.531 ± 0.080 | 0.745 ± 0.052 |
| LR (descriptores) | scaffold | 0.842 ± 0.055 | 0.927 ± 0.031 | 0.502 ± 0.119 | 0.746 ± 0.060 |
| LR (descriptores) | scaffold_det | 0.659 ± 0.000 | 0.676 ± 0.000 | 0.250 ± 0.000 | 0.620 ± 0.000 |
| LR (huella) | azar | 0.917 ± 0.023 | 0.968 ± 0.011 | 0.667 ± 0.085 | 0.815 ± 0.057 |
| LR (huella) | scaffold | 0.889 ± 0.030 | 0.955 ± 0.015 | 0.577 ± 0.111 | 0.756 ± 0.076 |
| LR (huella) | scaffold_det | 0.685 ± 0.000 | 0.743 ± 0.000 | 0.228 ± 0.000 | 0.605 ± 0.000 |
| RF (descriptores) | azar | 0.894 ± 0.030 | 0.955 ± 0.016 | 0.638 ± 0.043 | 0.809 ± 0.037 |
| RF (descriptores) | scaffold | 0.873 ± 0.058 | 0.947 ± 0.022 | 0.571 ± 0.138 | 0.776 ± 0.069 |
| RF (descriptores) | scaffold_det | 0.690 ± 0.005 | 0.716 ± 0.011 | 0.249 ± 0.043 | 0.604 ± 0.024 |
| RF (huella) | azar | 0.922 ± 0.029 | 0.966 ± 0.018 | 0.687 ± 0.069 | 0.831 ± 0.056 |
| RF (huella) | scaffold | 0.901 ± 0.038 | 0.956 ± 0.016 | 0.644 ± 0.117 | 0.819 ± 0.071 |
| RF (huella) | scaffold_det | 0.686 ± 0.009 | 0.731 ± 0.011 | 0.283 ± 0.040 | 0.630 ± 0.020 |
| TPSA+MW (LR) | azar | 0.836 ± 0.029 | 0.935 ± 0.016 | 0.496 ± 0.087 | 0.718 ± 0.049 |
| TPSA+MW (LR) | scaffold | 0.842 ± 0.048 | 0.933 ± 0.020 | 0.474 ± 0.177 | 0.733 ± 0.092 |
| TPSA+MW (LR) | scaffold_det | 0.691 ± 0.000 | 0.741 ± 0.000 | 0.239 ± 0.000 | 0.612 ± 0.000 |
| mayoritaria | azar | 0.500 ± 0.000 | 0.764 ± 0.003 | 0.000 ± 0.000 | 0.500 ± 0.000 |
| mayoritaria | scaffold | 0.500 ± 0.000 | 0.749 ± 0.056 | 0.000 ± 0.000 | 0.500 ± 0.000 |
| mayoritaria | scaffold_det | 0.500 ± 0.000 | 0.544 ± 0.000 | 0.000 ± 0.000 | 0.500 ± 0.000 |

split `scaffold_det`: estilo MoleculeNet, determinista; su desviación es solo la del modelo.
Semillas: 10. Las semillas comparten datos: la desviación es indicativa, no un IC formal.
