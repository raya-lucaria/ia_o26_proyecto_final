"""Genera una tabla y una gráfica reproducibles desde resultados/*.json.

Uso: PYTHONPATH=src python -m lsm.palabras.resumir_resultados
No entrena redes ni carga los datos reservados. No compara barras de cohortes distintas.
"""

import argparse
import json
from pathlib import Path
from xml.sax.saxutils import escape


def leer(carpeta, nombre):
    return json.loads((carpeta / nombre).read_text(encoding="utf-8"))


def porcentaje(valor):
    return f"{100 * valor:.1f} %"


def resumen(carpeta):
    p1 = leer(carpeta, "p1_palabras.json")
    p4 = leer(carpeta, "p4_adaptacion.json")
    p5 = leer(carpeta, "p5_no_se_pagina.json")
    p8 = leer(carpeta, "p8_mejoras.json")
    p9 = leer(carpeta, "p9_confirmacion.json")
    holm = leer(carpeta, "p8_holm.json")
    candidato = p9["candidato_congelado"]["variante"]
    confirmacion = p9["confirmacion"]["07_09"]
    a = p8["variantes"]["base_3_semillas"]["resumen"]["top1"]["media"]
    b = p8["variantes"]["geo_apagar_6+lineal_aumento"]["resumen"]["top1"]["media"]
    c = confirmacion["p8_referencia"]["resumen"]["top1"]
    d = confirmacion[candidato]["resumen"]["top1"]
    barras = [("P8, 01–09", [("3 GRU base", a), ("P8 completo", b)]),
              ("P9, confirmación 07–09", [("P8 referencia", c), ("P9 congelado", d)])]
    punto = p5["umbral_operacion"]
    lineas = [
        "# Resumen automático para la presentación", "",
        "Generado desde los JSON versionados de `resultados/`. Top-1 es la fracción de señas",
        "cuya primera predicción coincide con la glosa. Cada bloque usa sus propias personas;",
        "no se comparan directamente porcentajes de cohortes distintas.", "",
        "| Etapa | Personas | Resultado | Interpretación |", "|---|---|---:|---|",
        f"| P1, GRU sola | UAEMex 01–09 | {porcentaje(p1['modelos']['gru']['resumen']['top1']['media'])} | Validación por persona; línea base |",
        f"| P8, 3 GRU base | UAEMex 01–09 | {porcentaje(a)} | Comparador del ensamble |",
        f"| P8, ensamble completo | UAEMex 01–09 | {porcentaje(b)} | Selección exploratoria |",
        f"| P9, referencia P8 | UAEMex 07–09 | {porcentaje(c)} | Comparación en confirmación |",
        f"| P9, receta congelada | UAEMex 07–09 | {porcentaje(d)} | Confirmación, una vez |",
        "", f"P8: {holm['numero_pruebas']} comparaciones pareadas exploratorias; "
        f"{sum(v['significativa_holm_005'] for v in holm['comparaciones'].values())} "
        "con p < 0.05 tras Holm. La mejora observada no prueba por sí sola que cada paso sea significativo.",
        "", f"P4, piloto de cuatro glosas con p1 y p2: top-1 medio sin adaptación "
        f"{porcentaje(p4['top1_medio_por_k']['0'])}; con cinco ejemplos "
        f"{porcentaje(p4['top1_medio_por_k']['5'])}. No extrapolar a las 280 glosas.",
        "", f"«No sé» operativo: umbral {punto['umbral']:.2f}; en la validación P5 calibrada "
        f"respondió al {porcentaje(punto['cobertura'])} y acertó el "
        f"{porcentaje(punto['exactitud'])} de lo respondido. Falta medirlo en vivo.",
        "", "Prueba final UAEMex 10/11 y D1 18/20: **pendiente**. No se cargó ni ejecutó al crear este reporte.",
        "", "![Comparaciones con las mismas personas](comparacion_modelos.svg)", "",
    ]
    return "\n".join(lineas), grafica(barras)


def grafica(bloques):
    """SVG estático, dos paneles para no sugerir una comparación entre cohortes."""
    ancho, alto = 720, 320
    partes = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{ancho}" height="{alto}" viewBox="0 0 {ancho} {alto}">',
              '<rect width="100%" height="100%" fill="white"/>',
              '<style>text{font-family:Arial,sans-serif;fill:#1d2630} .titulo{font-size:17px;font-weight:bold} .etiqueta{font-size:14px}</style>']
    for grupo, (titulo, filas) in enumerate(bloques):
        x0 = 25 + grupo * 355
        partes.append(f'<text x="{x0}" y="32" class="titulo">{escape(titulo)}</text>')
        for i, (nombre, valor) in enumerate(filas):
            y = 78 + i * 95
            partes.append(f'<text x="{x0}" y="{y}" class="etiqueta">{escape(nombre)} · {porcentaje(valor)}</text>')
            partes.append(f'<rect x="{x0}" y="{y + 12}" width="300" height="30" rx="4" fill="#e5eaf0"/>')
            partes.append(f'<rect x="{x0}" y="{y + 12}" width="{300 * valor:.1f}" height="30" rx="4" fill="{("#3178c6", "#136f63")[i]}"/>')
        partes.append(f'<text x="{x0}" y="290" class="etiqueta">Escala: 0–100 % top-1</text>')
    return "\n".join(partes + ["</svg>", ""])


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--resultados", type=Path, default=Path("resultados"))
    args = ap.parse_args()
    tabla, imagen = resumen(args.resultados)
    (args.resultados / "resumen_para_presentacion.md").write_text(tabla, encoding="utf-8")
    (args.resultados / "comparacion_modelos.svg").write_text(imagen, encoding="utf-8")
    print("escritos resultados/resumen_para_presentacion.md y comparacion_modelos.svg")


if __name__ == "__main__":
    main()
