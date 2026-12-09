"""Markdown sencillo y seguro para los textos que escribe el modelo.

El modelo responde con Markdown (**negritas**, listas, títulos con #). Sin
convertirlo, la artista ve los asteriscos tal cual. Este módulo convierte solo
lo básico y nada más:

    # Título, ## Subtítulo       → <h3>, <h4> (nunca compiten con el h1 de la página)
    - punto, * punto, • punto     → lista con viñetas
    1. paso                       → lista numerada
    **negrita**, *cursiva*, `código`
    línea en blanco               → párrafo nuevo; salto simple → <br>

Seguridad: PRIMERO se escapa todo el HTML (markupsafe.escape) y después se
aplican las reglas sobre el texto ya escapado. Así un "<script>" del modelo se
muestra como texto y nunca se ejecuta. Los enlaces NO se convierten: un texto
del modelo no debe poder mandar a la artista a ninguna página.

No usa dependencias nuevas: es poco código y está probado en tests/test_rich_text.py.
"""

import re

from markupsafe import Markup, escape

_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
_BULLET = re.compile(r"^\s*[-*•]\s+(.*)$")
_NUMBERED = re.compile(r"^\s*\d{1,3}[.)]\s+(.*)$")
_BOLD = re.compile(r"\*\*(.+?)\*\*|__(.+?)__")
# Cursiva: un solo * o _ que no esté pegado a letras (así "a_b_c" no cambia).
_ITALIC = re.compile(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])|(?<!\w)_(?!\s)(.+?)(?<!\s)_(?!\w)")
_CODE = re.compile(r"`([^`]+)`")


def _inline(text: str) -> str:
    """Negritas, cursivas y código dentro de una línea YA escapada."""
    text = _CODE.sub(r"<code>\1</code>", text)
    text = _BOLD.sub(lambda m: f"<strong>{m.group(1) or m.group(2)}</strong>", text)
    return _ITALIC.sub(lambda m: f"<em>{m.group(1) or m.group(2)}</em>", text)


def render_markdown(text: str | None) -> Markup:
    """Convierte el Markdown básico de `text` en HTML seguro para la plantilla."""
    if not text:
        return Markup("")
    html: list[str] = []
    paragraph: list[str] = []
    list_tag: str | None = None

    def close_paragraph() -> None:
        if paragraph:
            html.append("<p>" + "<br>".join(paragraph) + "</p>")
            paragraph.clear()

    def close_list() -> None:
        nonlocal list_tag
        if list_tag:
            html.append(f"</{list_tag}>")
            list_tag = None

    for raw in str(text).replace("\r\n", "\n").split("\n"):
        line = str(escape(raw.rstrip()))
        if not line.strip():
            close_paragraph()
            close_list()
            continue
        heading = _HEADING.match(line)
        bullet = _BULLET.match(line)
        numbered = _NUMBERED.match(line)
        if heading:
            close_paragraph()
            close_list()
            # # → h3 y ## o más → h4: la página ya tiene su h1 y sus h2.
            tag = "h3" if len(heading.group(1)) == 1 else "h4"
            html.append(f"<{tag}>{_inline(heading.group(2))}</{tag}>")
        elif bullet or numbered:
            close_paragraph()
            tag = "ul" if bullet else "ol"
            if list_tag != tag:
                close_list()
                html.append(f"<{tag}>")
                list_tag = tag
            html.append(f"<li>{_inline((bullet or numbered).group(1))}</li>")
        else:
            close_list()
            paragraph.append(_inline(line.strip()))
    close_paragraph()
    close_list()
    return Markup('<div class="texto-rico">' + "".join(html) + "</div>")


def plain_text(text: str | None) -> str:
    """El mismo texto sin marcas de Markdown, para vistas previas cortas (listas, calendario)."""
    if not text:
        return ""
    text = re.sub(r"^\s*#{1,6}\s+", "", str(text), flags=re.MULTILINE)
    text = re.sub(r"^\s*(?:[-*•]|\d{1,3}[.)])\s+", "", text, flags=re.MULTILINE)
    text = _BOLD.sub(lambda m: m.group(1) or m.group(2), text)
    text = _ITALIC.sub(lambda m: m.group(1) or m.group(2), text)
    text = _CODE.sub(r"\1", text)
    return " ".join(text.split())
