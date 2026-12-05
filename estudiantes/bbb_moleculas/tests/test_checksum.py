"""Una matriz cuyo checksum no cuadra hace FALLAR el pipeline, no pasa en silencio.

Es el invariante que protege contra el error más caro del proyecto: usar una
matriz calculada sobre otra lista de moléculas, o sobre la misma lista en otro
orden. Alineada por índice, una matriz así produce números perfectamente
plausibles y completamente falsos.
"""
import numpy as np
import pytest

from src import comun


@pytest.fixture
def sandbox(tmp_path):
    """Un `embeddings/` mínimo con una matriz y su manifest correcto."""
    rutas = comun.Rutas(tmp_path)
    claves = ["AAAAAAAAAAAAAA-BBBBBBBBBB-N", "CCCCCCCCCCCCCC-DDDDDDDDDD-N"]
    checksum = comun.checksum_moleculas(claves)

    rutas.embeddings.mkdir(parents=True)
    np.save(rutas.matriz("ecfp4"), np.zeros((2, 8), dtype=np.uint8))
    comun.escribir_manifest(rutas, "ecfp4", comun.entrada_manifest(
        checksum=checksum, n_moleculas=2, n_columnas=8,
        revision_modelo="prueba", pooling=None, capa=None,
    ))
    return rutas, claves, checksum


# ---------------------------------------------------- la fórmula, fijada

# Valor fijado a mano para una lista corta y conocida. NO se calcula llamando a
# `checksum_moleculas`: si se calculara, el test pasaría con cualquier fórmula y
# no serviría de nada. Está escrito aquí para que, si alguien cambia la fórmula,
# truene ESTE test con un mensaje claro en lugar de aparecer semanas después
# como un rechazo misterioso de una matriz correcta.
#
# La fórmula es sha256("\n".join(claves)), sin salto de línea final, y se puede
# reproducir en una terminal:
#     python -c "import hashlib;print(hashlib.sha256('AAA\nBBB\nCCC'.encode()).hexdigest())"
LISTA_FIJADA = ["AAA", "BBB", "CCC"]
CHECKSUM_FIJADO = "9eff15d4ec499811308de2f7a8f76093458a611b99cab794041c78c607e44429"


def test_la_formula_del_checksum_esta_fijada():
    """Si este test truena, alguien cambió `comun.checksum_moleculas`.

    No lo "arregles" pegando el valor nuevo sin pensar: cambiar la fórmula
    invalida TODOS los manifests y splits ya escritos, incluidos los de
    `03_embed_chemberta.py`. Si el cambio es deliberado, hay que regenerarlos.
    """
    assert comun.checksum_moleculas(LISTA_FIJADA) == CHECKSUM_FIJADO


def test_la_formula_declarada_coincide_con_la_implementada():
    """`FORMULA_CHECKSUM` es lo que se escribe en cada manifest. Si describe una
    fórmula distinta de la que corre, el manifest miente."""
    import hashlib

    esperado = hashlib.sha256("\n".join(LISTA_FIJADA).encode("utf-8")).hexdigest()
    assert comun.FORMULA_CHECKSUM == "sha256('\\n'.join(inchikeys_en_orden))"
    assert comun.checksum_moleculas(LISTA_FIJADA) == esperado


def test_el_checksum_depende_del_orden():
    """Dos matrices con las MISMAS moléculas en otro orden no son la misma cosa.

    Si el checksum sólo dependiera del conjunto, alinear por índice dos matrices
    ordenadas distinto pasaría la comprobación y mezclaría moléculas.
    """
    a = comun.checksum_moleculas(["AAA", "BBB"])
    b = comun.checksum_moleculas(["BBB", "AAA"])
    assert a != b


def test_el_separador_evita_colisiones():
    """["ab", "c"] y ["a", "bc"] no pueden dar el mismo checksum."""
    assert comun.checksum_moleculas(["ab", "c"]) != comun.checksum_moleculas(["a", "bc"])


def test_cargar_matriz_correcta_funciona(sandbox):
    rutas, _claves, checksum = sandbox
    X = comun.cargar_matriz(rutas, "ecfp4", checksum)
    assert X.shape == (2, 8)


def test_checksum_que_no_cuadra_hace_fallar(sandbox):
    rutas, _claves, _checksum = sandbox
    otro = comun.checksum_moleculas(["OTRA", "LISTA"])
    with pytest.raises(comun.ErrorDeChecksum, match="otra lista de moleculas|otra lista de moléculas"):
        comun.cargar_matriz(rutas, "ecfp4", otro)


def test_matriz_ausente_del_manifest_falla(sandbox):
    rutas, _claves, checksum = sandbox
    with pytest.raises(KeyError):
        comun.cargar_matriz(rutas, "chemberta", checksum)


def test_manifest_que_miente_sobre_las_filas_falla(sandbox):
    """El manifest dice 2 filas pero el .npy trae 5: también es un fallo."""
    rutas, _claves, checksum = sandbox
    np.save(rutas.matriz("ecfp4"), np.zeros((5, 8), dtype=np.uint8))
    with pytest.raises(comun.ErrorDeChecksum, match="filas|manifest"):
        comun.cargar_matriz(rutas, "ecfp4", checksum)


def test_la_cache_no_reutiliza_una_matriz_de_otras_moleculas(sandbox):
    """CLAUDE.md pide no recalcular lo que ya está. Pero si el checksum NO
    cuadra, hay que recalcular: reutilizar sería exactamente el bug."""
    rutas, _claves, checksum = sandbox
    assert comun.matriz_en_cache(rutas, "ecfp4", checksum) is True
    otro = comun.checksum_moleculas(["OTRA", "LISTA"])
    assert comun.matriz_en_cache(rutas, "ecfp4", otro) is False
    assert comun.matriz_en_cache(rutas, "no_existe", checksum) is False


def test_los_splits_de_otras_moleculas_fallan(tmp_path):
    rutas = comun.Rutas(tmp_path)
    comun.escribir_splits(rutas, {
        "checksum_moleculas": comun.checksum_moleculas(["AAA"]),
        "folds_externos": [[0]],
    })
    with pytest.raises(comun.ErrorDeChecksum):
        comun.cargar_splits(rutas, comun.checksum_moleculas(["BBB"]))
