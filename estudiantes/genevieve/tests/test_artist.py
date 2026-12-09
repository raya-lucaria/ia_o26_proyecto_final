"""Pruebas del modelo de artista (src/genevieve/artist.py).

Todos los datos son sintéticos: no corresponden a ninguna persona real.

Cómo funcionan estas pruebas:
    - pytest ejecuta cada función cuyo nombre empieza con "test_".
    - Una prueba pasa si termina sin errores y falla si un `assert` es
      falso o si ocurre un error inesperado.
    - Casi todas siguen el mismo patrón: tomar un perfil válido, romper
      UNA sola cosa y comprobar que se rechaza con el mensaje correcto.
      Romper una sola cosa garantiza que sabemos qué regla se probó.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_artist.py
"""

# json sirve para escribir archivos JSON de prueba.
import json

# re.escape() se usa en _falla_con() (ver más abajo).
import re

# Error que lanza Python al intentar modificar un dataclass congelado.
from dataclasses import FrozenInstanceError

# Path sirve para construir rutas de archivo.
from pathlib import Path

import pytest

# Lo que vamos a probar, importado desde el paquete instalado.
from genevieve.artist import (
    ArtistProfile,
    Boundary,
    Material,
    PreferenceRule,
    ProfileValidationError,
    load_artist_profile,
    parse_artist_profile,
)

# Ruta del perfil sintético, calculada a partir de este archivo:
#   __file__        -> .../genevieve-os/tests/test_artist.py
#   .parent         -> .../genevieve-os/tests
#   .parent.parent  -> .../genevieve-os
# Así la prueba funciona sin importar desde qué carpeta se ejecute pytest.
PERFIL_SINTETICO = Path(__file__).parent.parent / "data" / "synthetic" / "artist_profile.json"


def _perfil_valido() -> dict:
    """Perfil sintético válido. Cada prueba recibe una copia nueva.

    Es una función (y no una variable global) para que cada llamada
    construya un diccionario nuevo: si una prueba lo modifica, no
    afecta a las demás.
    """
    return {
        "id": "artist-synthetic-01",
        "name": "Artista Sintética A",
        "description": "Cantautora y fotógrafa ficticia creada para pruebas.",
        "disciplines": ["cantautora", "fotografía"],
        "themes": ["memoria", "mar"],
        "languages": ["es", "en"],
        "target_audience": "Personas de 18 a 30 años interesadas en folk.",
        "goals": [{"id": "G-01", "description": "Promocionar el sencillo de diciembre."}],
        "boundaries": [{"id": "B-01", "description": "No mostrar a mi familia."}],
        "preferences": [{"id": "PR-01", "description": "Prefiero no publicar los lunes."}],
        "projects": [
            {
                "id": "P-01",
                "title": "Sencillo de diciembre",
                "kind": "song",
                "status": "in_progress",
                "description": "Canción sobre la memoria y el mar.",
            }
        ],
        "materials": [
            {
                "id": "M-01",
                "kind": "image",
                "title": "Retrato en el muelle",
                "provenance": "Foto propia, sesión sintética de octubre.",
                "description": "Retrato a contraluz.",
                "project_id": "P-01",  # Apunta al proyecto P-01 de arriba.
                "tags": ["retrato", "mar"],
            }
        ],
        "data_origin": "synthetic",
    }


def _falla_con(data: dict, fragmento: str) -> None:
    """Comprueba que el perfil se rechaza y que el mensaje contiene `fragmento`.

    `with pytest.raises(...)` significa: "el código de dentro DEBE lanzar
    este error; si no lo lanza, la prueba falla".

    `match` busca el fragmento dentro del mensaje de error, pero lo
    interpreta como expresión regular, donde "[", "]" y "." tienen un
    significado especial. re.escape() los convierte en texto literal para
    poder buscar, por ejemplo, "materials[0].kind" tal cual.
    """
    with pytest.raises(ProfileValidationError, match=re.escape(fragmento)):
        parse_artist_profile(data)


# --- Casos válidos ----------------------------------------------------------
# Comprueban que un perfil correcto se acepta y se convierte bien.


def test_perfil_valido_se_carga():
    perfil = parse_artist_profile(_perfil_valido())

    # Es del tipo correcto.
    assert isinstance(perfil, ArtistProfile)
    assert perfil.name == "Artista Sintética A"
    # Las listas del JSON se convirtieron en tuplas.
    assert perfil.languages == ("es", "en")
    # Los objetos anidados se convirtieron en clases del modelo.
    # Comparar con == funciona porque @dataclass genera la comparación.
    assert perfil.boundaries == (Boundary(id="B-01", description="No mostrar a mi familia."),)
    assert isinstance(perfil.materials[0], Material)
    assert perfil.materials[0].project_id == "P-01"
    assert perfil.materials[0].tags == ("retrato", "mar")
    assert perfil.data_origin == "synthetic"


def test_campos_opcionales_tienen_valores_por_defecto():
    data = _perfil_valido()
    # Quitamos los campos opcionales (del borra una clave del diccionario).
    for clave in ("target_audience", "preferences", "projects", "materials"):
        del data[clave]

    perfil = parse_artist_profile(data)

    # Los textos opcionales ausentes quedan en None y las listas en ().
    # visual_style nunca estuvo en el perfil de prueba, así que también es None.
    assert perfil.target_audience is None
    assert perfil.visual_style is None
    assert perfil.preferences == ()
    assert perfil.projects == ()
    assert perfil.materials == ()


def test_perfil_es_inmutable():
    perfil = parse_artist_profile(_perfil_valido())
    # frozen=True: intentar cambiar un campo debe lanzar FrozenInstanceError.
    with pytest.raises(FrozenInstanceError):
        perfil.name = "Otro nombre"


# --- Límites (guardrails) ---------------------------------------------------


def test_rechaza_perfil_sin_boundaries():
    data = _perfil_valido()
    del data["boundaries"]
    _falla_con(data, "boundaries: el perfil debe declarar al menos un límite creativo")


def test_rechaza_boundaries_vacio():
    data = _perfil_valido()
    data["boundaries"] = []
    _falla_con(data, "boundaries: el perfil debe declarar al menos un límite creativo")


def test_rechaza_campo_references():
    # Decisión de diseño: el perfil no guarda referencias a otras personas
    # artistas, para no empujar a Genevieve a imitar su trabajo.
    # No hay código especial para esto: lo rechaza la regla general de
    # "campos desconocidos". Esta prueba documenta y protege la decisión.
    data = _perfil_valido()
    data["references"] = ["Otra artista"]
    _falla_con(data, "perfil: campos desconocidos: references")


# --- Estructura y tipos -----------------------------------------------------


def test_rechaza_campo_obligatorio_faltante():
    data = _perfil_valido()
    del data["name"]
    _falla_con(data, "perfil: faltan campos obligatorios: name")


def test_rechaza_data_origin_faltante():
    data = _perfil_valido()
    del data["data_origin"]
    _falla_con(data, "perfil: faltan campos obligatorios: data_origin")


def test_rechaza_data_origin_invalido():
    data = _perfil_valido()
    data["data_origin"] = "inventado"
    _falla_con(data, "data_origin: 'inventado' no es válido")


def test_rechaza_tipo_incorrecto():
    data = _perfil_valido()
    # Un texto donde se esperaba una lista de textos.
    data["themes"] = "memoria"
    _falla_con(data, "themes: se esperaba una lista")


def test_rechaza_errata_en_objeto_anidado():
    data = _perfil_valido()
    # Simula una errata: renombra "title" a "tittle".
    # .pop("title") quita la clave y devuelve su valor, que guardamos en "tittle".
    data["projects"][0]["tittle"] = data["projects"][0].pop("title")
    # Se detecta primero que falta "title" (los faltantes se revisan antes
    # que los desconocidos).
    _falla_con(data, "projects[0]: faltan campos obligatorios: title")


# --- Valores ----------------------------------------------------------------


def test_rechaza_idioma_invalido():
    data = _perfil_valido()
    data["languages"] = ["es", "Español"]
    # [1] porque "Español" está en la segunda posición (se cuenta desde 0).
    _falla_con(data, "languages[1]: 'Español' no es un código de idioma")


def test_rechaza_kind_de_material_invalido():
    data = _perfil_valido()
    data["materials"][0]["kind"] = "pintura"
    _falla_con(data, "materials[0].kind: 'pintura' no es válido")


def test_rechaza_tags_duplicados():
    data = _perfil_valido()
    data["materials"][0]["tags"] = ["mar", "mar"]
    _falla_con(data, "materials[0].tags[1]: valor duplicado 'mar'")


# --- Identificadores y referencias ------------------------------------------


def test_rechaza_ids_duplicados():
    data = _perfil_valido()
    # dict(...) crea una copia del primer material; al añadirla hay dos "M-01".
    data["materials"].append(dict(data["materials"][0]))
    _falla_con(data, "materials[1].id: id duplicado 'M-01'")


def test_rechaza_material_con_proyecto_inexistente():
    data = _perfil_valido()
    # P-99 no existe en "projects": la referencia está rota.
    data["materials"][0]["project_id"] = "P-99"
    _falla_con(data, "materials[0].project_id: el proyecto 'P-99' no existe")


# --- Carga desde archivo JSON -----------------------------------------------


def test_perfil_sintetico_se_carga_desde_json():
    # Prueba de principio a fin: archivo real del repo -> ArtistProfile.
    perfil = load_artist_profile(PERFIL_SINTETICO)

    # Debe declararse como sintético para no confundirlo con datos reales.
    assert perfil.data_origin == "synthetic"
    # Contenido esperado según data/synthetic/README.md.
    assert len(perfil.goals) == 2
    assert len(perfil.boundaries) == 3
    assert len(perfil.preferences) == 2
    assert len(perfil.projects) == 2
    assert len(perfil.materials) == 5
    # Los acentos se leyeron bien (comprueba la codificación UTF-8).
    assert perfil.name == "Artista Sintética A"


def test_load_acepta_ruta_como_texto():
    # str() convierte el Path en texto: load_artist_profile acepta ambos.
    perfil = load_artist_profile(str(PERFIL_SINTETICO))
    assert perfil.id == "artist-synthetic-01"


def test_load_rechaza_json_mal_formado(tmp_path):
    # tmp_path es una carpeta temporal que pytest crea para esta prueba y
    # borra después. Sirve para crear archivos sin ensuciar el repo.
    archivo = tmp_path / "roto.json"
    # A este JSON le falta la llave de cierre "}".
    archivo.write_text('{"id": "a"', encoding="utf-8")

    with pytest.raises(ProfileValidationError, match="JSON inválido en la línea 1"):
        load_artist_profile(archivo)


def test_load_valida_el_contenido_del_archivo(tmp_path):
    # Un JSON bien formado pero con un perfil inválido debe rechazarse
    # igual que con parse_artist_profile(): la validación es la misma.
    archivo = tmp_path / "sin_limites.json"
    data = _perfil_valido()
    del data["boundaries"]
    # json.dumps() convierte el diccionario en texto JSON.
    # ensure_ascii=False escribe los acentos tal cual, sin códigos é.
    archivo.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    with pytest.raises(ProfileValidationError, match="al menos un límite creativo"):
        load_artist_profile(archivo)


def test_load_archivo_inexistente_lanza_file_not_found(tmp_path):
    # Un archivo que no existe NO es un perfil inválido: es una ruta
    # equivocada. Por eso se espera el error estándar de Python.
    with pytest.raises(FileNotFoundError):
        load_artist_profile(tmp_path / "no_existe.json")


# --- Partes estructuradas (Fase 5, sub-paso 5a) -----------------------------


def test_limite_solo_texto_sigue_siendo_valido_pero_no_comprobable():
    # El perfil base de estas pruebas no tiene partes estructuradas.
    limite = parse_artist_profile(_perfil_valido()).boundaries[0]
    assert limite.blocked_material_ids == ()
    assert limite.is_machine_checkable is False


def test_limite_que_bloquea_un_material():
    data = _perfil_valido()
    data["boundaries"][0]["blocked_material_ids"] = ["M-01"]
    limite = parse_artist_profile(data).boundaries[0]
    assert limite.blocked_material_ids == ("M-01",)
    assert limite.is_machine_checkable is True


def test_limite_que_bloquea_un_tag():
    data = _perfil_valido()
    data["boundaries"][0]["blocked_tags"] = ["familia"]
    assert parse_artist_profile(data).boundaries[0].is_machine_checkable is True


def test_rechaza_limite_que_bloquea_material_inexistente():
    # Una errata ("M-10" en vez de "M-01") dejaría el material real sin
    # proteger: por eso se rechaza.
    data = _perfil_valido()
    data["boundaries"][0]["blocked_material_ids"] = ["M-10"]
    _falla_con(data, "boundaries[0].blocked_material_ids[0]: el material 'M-10' no existe")


def test_preferencia_con_regla():
    data = _perfil_valido()
    data["preferences"][0]["rule"] = {"kind": "avoid_weekday", "value": "lunes"}
    regla = parse_artist_profile(data).preferences[0].rule
    assert regla == PreferenceRule(kind="avoid_weekday", value="lunes")


def test_preferencia_sin_regla_es_valida():
    assert parse_artist_profile(_perfil_valido()).preferences[0].rule is None


def test_rechaza_tipo_de_regla_desconocido():
    data = _perfil_valido()
    data["preferences"][0]["rule"] = {"kind": "avoid_hour", "value": "20"}
    _falla_con(data, "preferences[0].rule.kind: 'avoid_hour' no es válido")


def test_rechaza_dia_mal_escrito_en_regla():
    # "Lunes" con mayúscula nunca coincidiría con "lunes": se rechaza
    # para que la regla no quede sin efecto en silencio.
    data = _perfil_valido()
    data["preferences"][0]["rule"] = {"kind": "avoid_weekday", "value": "Lunes"}
    _falla_con(data, "preferences[0].rule.value: 'Lunes' no es válido para 'avoid_weekday'")


def test_rechaza_formato_invalido_en_regla():
    data = _perfil_valido()
    data["preferences"][0]["rule"] = {"kind": "prefer_format", "value": "historia"}
    _falla_con(data, "preferences[0].rule.value: 'historia' no es válido para 'prefer_format'")


def test_rechaza_regla_incompleta():
    data = _perfil_valido()
    data["preferences"][0]["rule"] = {"kind": "avoid_weekday"}
    _falla_con(data, "preferences[0].rule: faltan campos obligatorios: value")


def test_objetivo_enlazado_a_proyecto():
    data = _perfil_valido()
    data["goals"][0]["project_ids"] = ["P-01"]
    assert parse_artist_profile(data).goals[0].project_ids == ("P-01",)


def test_rechaza_objetivo_con_proyecto_inexistente():
    data = _perfil_valido()
    data["goals"][0]["project_ids"] = ["P-99"]
    _falla_con(data, "goals[0].project_ids[0]: el proyecto 'P-99' no existe")


def test_perfil_sintetico_partes_estructuradas():
    perfil = load_artist_profile(PERFIL_SINTETICO)
    limites = {b.id: b for b in perfil.boundaries}
    # B-02 bloquea la demo sin terminar (M-03).
    assert limites["B-02"].blocked_material_ids == ("M-03",)
    # B-01 y B-03 son solo texto, a propósito: requieren revisión humana.
    assert limites["B-01"].is_machine_checkable is False
    assert limites["B-03"].is_machine_checkable is False
    assert [p.rule for p in perfil.preferences] == [
        PreferenceRule("avoid_weekday", "lunes"),
        PreferenceRule("prefer_format", "carousel"),
    ]
    assert [g.project_ids for g in perfil.goals] == [("P-01",), ("P-02",)]


# --- Tags en su forma única (sub-paso 5f) -----------------------------------
# Un límite sobre "familia" no puede saltarse escribiendo "Familia" o con
# otra forma Unicode del mismo acento.


def test_tags_se_guardan_en_minusculas_y_forma_unica():
    data = _perfil_valido()
    # "Canción": la "ó" escrita como DOS caracteres (o + acento, NFD).
    data["materials"][0]["tags"] = ["Retrato", "Canción"]
    data["boundaries"][0]["blocked_tags"] = ["FAMILIA"]
    perfil = parse_artist_profile(data)
    assert perfil.materials[0].tags == ("retrato", "canción")  # "ó" de UN carácter (NFC)
    assert perfil.boundaries[0].blocked_tags == ("familia",)


def test_tags_que_solo_difieren_en_mayusculas_son_duplicados():
    data = _perfil_valido()
    data["materials"][0]["tags"] = ["mar", "Mar"]
    _falla_con(data, "materials[0].tags[1]: valor duplicado 'mar' (sin distinguir mayúsculas)")
