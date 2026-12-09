"""Utilidades de validación compartidas por los módulos de Genevieve.

artist.py (perfil de la artista) y posts.py (publicaciones) validan datos
de la misma forma: comprueban campos obligatorios y desconocidos, textos,
listas, números y fechas. Estas comprobaciones viven aquí para escribirlas
una sola vez. Si se corrige una regla, se corrige para todos los módulos.

Todas las funciones siguen el mismo contrato:
    - Reciben el diccionario (`data`), el nombre del campo (`key`) y la
      ruta del objeto dentro del archivo (`path`, p. ej. "posts[3]").
    - Devuelven el valor ya validado y limpio.
    - Si algo no cumple la regla, lanzan ValidationError con la ruta
      exacta del campo, p. ej. "posts[3].metrics.likes: ...".

Cada módulo convierte ValidationError en su propio tipo de error
(ProfileValidationError, PostValidationError) para que quien lo use sepa
qué archivo falló.
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# json: convierte texto en formato JSON en diccionarios y listas de Python.
import json

# math.isfinite() distingue los números normales de NaN e infinito.
import math

# datetime representa una fecha con hora (y, opcionalmente, zona horaria).
from datetime import datetime

# Path representa una ruta de archivo y permite leerlo con .read_text().
from pathlib import Path

# normalize_tag da la forma única de un tag (minúsculas, misma forma Unicode).
from genevieve.vocabulary import normalize_tag

# Herramientas de anotación de tipos (ver explicación en artist.py).
from typing import Any, Callable, TypeVar

# "Tipo comodín": object_list() devuelve una tupla del mismo tipo que
# produce la función `parse` que recibe.
T = TypeVar("T")


class ValidationError(ValueError):
    """Datos que no cumplen el modelo. El mensaje indica dónde y por qué.

    Es la clase base: ProfileValidationError y PostValidationError heredan
    de ella. Así, `except ValidationError` atrapa los errores de
    cualquier módulo, y `except PostValidationError` solo los de
    publicaciones.
    """


# --- Lectura de archivos ----------------------------------------------------


def read_json_file(path: str | Path) -> Any:
    """Lee un archivo JSON y devuelve su contenido (diccionarios y listas).

    path: ruta del archivo, como texto ("data/x.json") o como Path.

    Errores posibles:
      - FileNotFoundError: el archivo no existe. No lo convertimos en
        ValidationError porque el problema es la ruta, no los datos.
      - ValidationError: el texto no es JSON válido.

    Solo comprueba que sea JSON. Que el contenido cumpla el modelo lo
    comprueba después el módulo correspondiente (artist.py, posts.py).
    """
    # Path(path) acepta tanto texto como un Path ya construido.
    path = Path(path)

    # Leemos el archivo como texto. encoding="utf-8" es necesario para
    # leer bien acentos y eñes en cualquier sistema operativo.
    text = path.read_text(encoding="utf-8")

    # json.loads() convierte el texto en diccionarios y listas. Si el
    # texto no es JSON válido (por ejemplo, falta una coma), lanza
    # JSONDecodeError, que trae la línea y columna del problema.
    try:
        return json.loads(text)
    except json.JSONDecodeError as error:
        # Lo convertimos en nuestro propio error, con un mensaje en
        # español. "from error" conserva el error original para depurar.
        raise ValidationError(
            f"{path}: JSON inválido en la línea {error.lineno}, "
            f"columna {error.colno}: {error.msg}"
        ) from error


# --- Rutas y estructura -----------------------------------------------------


def join_path(path: str, key: str) -> str:
    """Construye la ruta de un campo para los mensajes de error.

    join_path("", "name")           -> "name"
    join_path("materials[0]", "id") -> "materials[0].id"
    """
    # Expresión condicional: "A if condición else B".
    return f"{path}.{key}" if path else key


def check_keys(
    data: Any,
    path: str,
    required: frozenset[str],
    optional: frozenset[str] = frozenset(),
    root_label: str = "raíz",
) -> None:
    """Comprueba que `data` sea un objeto, que no falten campos y que no sobren.

    root_label: nombre que aparece en el mensaje cuando el objeto está en
    la raíz del archivo (path vacío). El perfil usa "perfil".
    Devuelve None (nada) si todo está bien; si no, lanza el error.
    """
    # `path or root_label` devuelve path si no está vacío y root_label si lo está.
    where = path or root_label

    # isinstance(x, dict) comprueba si x es un diccionario (un objeto JSON).
    if not isinstance(data, dict):
        raise ValidationError(f"{where}: se esperaba un objeto")

    # data.keys() son los campos que llegaron. Restar conjuntos (A - B)
    # da los elementos de A que no están en B:
    #   obligatorios - llegados = los que faltan.
    missing = sorted(required - data.keys())
    if missing:
        raise ValidationError(f"{where}: faltan campos obligatorios: {', '.join(missing)}")

    #   llegados - obligatorios - opcionales = los que nadie esperaba.
    unknown = sorted(data.keys() - required - optional)
    if unknown:
        raise ValidationError(f"{where}: campos desconocidos: {', '.join(unknown)}")


def check_unique_ids(items: tuple[Any, ...], field: str) -> None:
    """Comprueba que ningún elemento repita su `id`.

    items: objetos ya construidos que tienen un atributo `id`.
    field: ruta de la lista, p. ej. "materials", para el mensaje.
    """
    # Recordamos los id vistos en un conjunto (set): buscar en él es rápido.
    seen: set[str] = set()
    for i, item in enumerate(items):
        if item.id in seen:
            raise ValidationError(f"{field}[{i}].id: id duplicado '{item.id}'")
        seen.add(item.id)


# --- Textos -----------------------------------------------------------------


def require_text(data: dict, key: str, path: str) -> str:
    """Lee un texto obligatorio y no vacío. Devuelve el texto sin espacios sobrantes.

    Supone que el campo existe: check_keys() ya lo comprobó antes.
    """
    value = data[key]
    # Falla si no es texto (p. ej. un número) o si solo tiene espacios.
    # .strip() quita espacios al inicio y al final: "  " -> "".
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{join_path(path, key)}: se esperaba un texto no vacío")
    return value.strip()


def optional_text(data: dict, key: str, path: str) -> str | None:
    """Como require_text(), pero si el campo no viene devuelve None.

    Si el campo viene, debe ser un texto no vacío: "" no se acepta.
    """
    return require_text(data, key, path) if key in data else None


def text_list(data: dict, key: str, path: str, min_items: int = 0) -> tuple[str, ...]:
    """Lee una lista de textos no vacíos y sin duplicados. Devuelve una tupla.

    min_items: cuántos elementos se exigen como mínimo (0 = puede estar vacía).
    Si el campo no viene, se trata como lista vacía.
    """
    field = join_path(path, key)
    # .get(key, []) devuelve el valor del campo o [] si no existe.
    value = data.get(key, [])
    if not isinstance(value, list):
        raise ValidationError(f"{field}: se esperaba una lista")

    items: list[str] = []
    for i, item in enumerate(value):
        if not isinstance(item, str) or not item.strip():
            raise ValidationError(f"{field}[{i}]: se esperaba un texto no vacío")
        # Duplicados: si ya guardamos ese mismo texto, es un error.
        if item.strip() in items:
            raise ValidationError(f"{field}[{i}]: valor duplicado '{item.strip()}'")
        items.append(item.strip())

    if len(items) < min_items:
        raise ValidationError(f"{field}: se necesita al menos {min_items} elemento(s)")
    # tuple() convierte la lista en tupla para que no se pueda modificar.
    return tuple(items)


def tag_list(data: dict, key: str, path: str) -> tuple[str, ...]:
    """Lee una lista de tags y los guarda en su forma única (normalize_tag).

    Igual que text_list(), pero "Familia" se guarda como "familia". Así,
    un límite que bloquea "familia" también bloquea "Familia" y "FAMILIA".
    Dos tags que solo difieren en mayúsculas cuentan como duplicados.
    """
    field = join_path(path, key)
    tags: list[str] = []
    for i, item in enumerate(text_list(data, key, path)):
        tag = normalize_tag(item)
        if tag in tags:
            raise ValidationError(f"{field}[{i}]: valor duplicado '{tag}' (sin distinguir mayúsculas)")
        tags.append(tag)
    return tuple(tags)


# --- Listas de objetos ------------------------------------------------------


def object_list(
    data: dict,
    key: str,
    path: str,
    parse: Callable[[Any, str], T],
    min_items: int = 0,
) -> tuple[T, ...]:
    """Lee una lista de objetos, cada uno con la función `parse`, y exige id únicos.

    parse: la función que sabe leer un elemento, p. ej. _parse_material.
           Recibe (data, path) y devuelve el objeto del modelo.
    min_items: cuántos elementos se exigen como mínimo.
    Si el campo no viene, se trata como lista vacía.
    """
    field = join_path(path, key)
    value = data.get(key, [])
    if not isinstance(value, list):
        raise ValidationError(f"{field}: se esperaba una lista")

    # Lee cada elemento con `parse`, pasándole su ruta (p. ej. "materials[2]").
    # La expresión entre paréntesis es un "generador": produce los
    # elementos uno a uno y tuple() los junta en una tupla.
    items = tuple(parse(item, f"{field}[{i}]") for i, item in enumerate(value))
    check_unique_ids(items, field)

    if len(items) < min_items:
        raise ValidationError(f"{field}: se necesita al menos {min_items} elemento(s)")
    return items


# --- Valores simples --------------------------------------------------------


def require_bool(data: dict, key: str, path: str) -> bool:
    """Lee un valor obligatorio que debe ser exactamente true o false.

    No se acepta "sí", "true" (como texto) ni 1: la ambigüedad es justo
    lo que queremos evitar.
    """
    value = data[key]
    if not isinstance(value, bool):
        raise ValidationError(f"{join_path(path, key)}: se esperaba true o false")
    return value


# Conteos y números: hay una versión obligatoria y otra opcional de cada
# uno. Las reglas son las mismas; solo cambia qué pasa si no hay valor.
# Para no repetir las reglas, ambas versiones llaman a una función
# interna (_check_count o _check_number) que recibe en `expected` el
# texto que debe aparecer en el mensaje de error.


def _check_count(value: Any, field: str, expected: str) -> int:
    """Comprueba que `value` sea un entero mayor o igual que cero."""
    # Cuidado: en Python, True y False son técnicamente enteros (1 y 0),
    # así que isinstance(True, int) es verdadero. Por eso los excluimos
    # a propósito antes de comprobar que sea un entero.
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError(f"{field}: se esperaba {expected}")
    if value < 0:
        raise ValidationError(f"{field}: no puede ser negativo ({value})")
    return value


def _check_number(value: Any, field: str, expected: str) -> float:
    """Comprueba que `value` sea un número (entero o decimal) mayor o igual que cero."""
    # (int, float) dentro de isinstance significa "int o float".
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(f"{field}: se esperaba {expected}")
    # El lector de JSON de Python acepta NaN ("no es un número") e
    # Infinity, aunque el estándar JSON no los permite. NaN es peligroso:
    # cualquier comparación con él es falsa (NaN < 0 es False), así que
    # pasaría la regla de "no negativo" sin que nada lo notara.
    # math.isfinite() es False para NaN, Infinity y -Infinity.
    if not math.isfinite(value):
        raise ValidationError(f"{field}: se esperaba un número finito, no {value}")
    if value < 0:
        raise ValidationError(f"{field}: no puede ser negativo ({value})")
    # float() convierte 7 en 7.0 para que el tipo sea siempre el mismo.
    return float(value)


def require_count(data: dict, key: str, path: str) -> int:
    """Lee un conteo obligatorio: un entero mayor o igual que cero.

    Supone que el campo existe: check_keys() ya lo comprobó antes.
    """
    return _check_count(data[key], join_path(path, key), "un número entero")


def optional_count(data: dict, key: str, path: str) -> int | None:
    """Lee un conteo opcional: un entero mayor o igual que cero, o None.

    None (o el campo ausente) significa "dato no disponible". NUNCA se
    convierte en 0: un dato faltante no es lo mismo que cero.
    """
    # data.get(key) devuelve None tanto si el campo no viene como si
    # viene como null.
    value = data.get(key)
    if value is None:
        return None
    return _check_count(value, join_path(path, key), "un número entero o null")


def require_number(data: dict, key: str, path: str) -> float:
    """Lee un número obligatorio mayor o igual que cero, p. ej. 7.5 segundos.

    Supone que el campo existe: check_keys() ya lo comprobó antes.
    """
    return _check_number(data[key], join_path(path, key), "un número")


def optional_number(data: dict, key: str, path: str) -> float | None:
    """Lee un número opcional mayor o igual que cero, o None si no está disponible."""
    value = data.get(key)
    if value is None:
        return None
    return _check_number(value, join_path(path, key), "un número o null")


def require_aware_datetime(data: dict, key: str, path: str) -> datetime:
    """Lee una fecha y hora en formato ISO 8601 que incluya zona horaria.

    Ejemplo válido: "2026-10-20T19:30:00-06:00" (Ciudad de México).
    Sin zona horaria, "19:30" sería ambiguo: no sabríamos de qué lugar.
    """
    value = data[key]
    field = join_path(path, key)
    if not isinstance(value, str):
        raise ValidationError(f"{field}: se esperaba una fecha en texto ISO 8601")
    # datetime.fromisoformat() convierte el texto en fecha. Si el texto no
    # tiene el formato correcto, lanza ValueError; lo atrapamos con
    # try/except para dar un mensaje propio.
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        raise ValidationError(
            f"{field}: '{value}' no es una fecha ISO 8601 "
            "(p. ej. '2026-10-20T19:30:00-06:00')"
        ) from None
    # tzinfo es la zona horaria. Si es None, la fecha es "ingenua" (naive):
    # no dice en qué lugar del mundo ocurrió.
    if parsed.tzinfo is None:
        raise ValidationError(f"{field}: la fecha debe incluir zona horaria (p. ej. '-06:00')")
    return parsed
