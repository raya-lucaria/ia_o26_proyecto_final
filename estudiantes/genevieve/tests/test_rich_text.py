"""Pruebas del Markdown sencillo (genevieve/rich_text.py).

Comprueban que lo que escribe el modelo se ve con formato y que el formato
nunca abre la puerta a HTML ni a enlaces.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_rich_text.py
"""

from genevieve.rich_text import plain_text, render_markdown


def test_negritas_cursivas_y_codigo():
    html = render_markdown("Una **idea** con *calma* y `#hashtag`")
    assert "<strong>idea</strong>" in html and "<em>calma</em>" in html and "<code>#hashtag</code>" in html


def test_listas_titulos_y_parrafos():
    html = render_markdown("# Plan\nIntro\nsegunda línea\n\n- uno\n- dos\n\n1. primero\n2. segundo")
    assert "<h3>Plan</h3>" in html
    assert "<p>Intro<br>segunda línea</p>" in html
    assert "<ul><li>uno</li><li>dos</li></ul>" in html
    assert "<ol><li>primero</li><li>segundo</li></ol>" in html


def test_subtitulos_nunca_compiten_con_la_pagina():
    assert "<h4>Detalle</h4>" in render_markdown("### Detalle")


def test_el_html_del_modelo_se_muestra_como_texto():
    html = render_markdown('**hola** <script>alert(1)</script> <img src=x onerror="y">')
    assert "<script>" not in html and "<img" not in html
    assert "&lt;script&gt;" in html and "<strong>hola</strong>" in html


def test_los_enlaces_no_se_convierten():
    html = render_markdown("[gana premios](https://malo.example) y javascript:alert(1)")
    assert "<a" not in html and "href" not in html


def test_guiones_bajos_dentro_de_palabras_no_cambian():
    assert "<em>" not in render_markdown("archivo_de_prueba.jpg")


def test_vacio_y_ninguno():
    assert render_markdown("") == "" and render_markdown(None) == ""


def test_texto_plano_para_vistas_previas():
    assert plain_text("## Idea\n- Un **reel** con *luz*") == "Idea Un reel con luz"
