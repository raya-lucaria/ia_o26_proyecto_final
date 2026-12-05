"""Contratos de entrada y salida compartidos por los scripts 01-06.

Aquí vive todo lo que más de un script necesita leer igual: el orden canónico de
moléculas, el checksum de la lista, los splits congelados y el manifest de
matrices. Ningún script guarda estado: todo pasa por disco.

Las rutas se derivan de una raíz de datos que se puede cambiar por argumento. Eso
permite correr el pipeline completo contra datos sintéticos en `sintetico/` sin
tocar `datos/`, y así respetar el invariante de que `datos/splits.json` nunca se
regenera.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

CARPETA = Path(__file__).resolve().parent.parent

# Butina recibe un cutoff de DISTANCIA, no de similitud. Tanimoto 0.6 de
# similitud es 0.4 de distancia. Equivocarlo cambia los clusters por completo y
# con ellos los splits, que son congelados.
TANIMOTO_CORTE = 0.6
BUTINA_CORTE_DISTANCIA = 1.0 - TANIMOTO_CORTE

ECFP4_RADIO = 2
ECFP4_BITS = 2048

N_FOLDS_EXTERNOS = 5
N_FOLDS_INTERNOS = 3


class ErrorDeChecksum(RuntimeError):
    """El checksum de una matriz no cuadra con la lista de moléculas.

    Es un error, no un aviso: significa que la matriz se calculó sobre un orden
    o un conjunto de moléculas distinto del que el pipeline está usando ahora.
    Seguir adelante produciría números sin sentido que nadie detectaría.
    """


@dataclass(frozen=True)
class Rutas:
    """Las rutas de una corrida. `raiz` es `datos/` en real y `sintetico/` en pruebas."""

    raiz: Path

    @property
    def splits(self) -> Path:
        return self.raiz / "splits.json"

    @property
    def moleculas(self) -> Path:
        return self.raiz / "moleculas.parquet"

    @property
    def descriptores(self) -> Path:
        return self.raiz / "descriptores.parquet"

    @property
    def descriptores_manifest(self) -> Path:
        """Checksum de la lista de moléculas del parquet de descriptores.

        Va al lado del parquet y no en `manifests/`, que es sólo para matrices
        de representaciones. El motivo de que exista es el mismo: sin él, un
        parquet calculado sobre otra lista de moléculas se carga en silencio y
        el probing aprende a predecir el descriptor de otra molécula.
        """
        return self.raiz / "descriptores.manifest.json"

    @property
    def embeddings(self) -> Path:
        return self.raiz / "embeddings"

    @property
    def manifests(self) -> Path:
        """Carpeta de manifests: UN ARCHIVO POR MATRIZ, `<nombre>.manifest.json`.

        Por qué uno por matriz y no un `manifest.json` único: con dos personas en
        dos máquinas, el archivo único da conflicto de merge en cada push, porque
        los dos lo editan para añadir su matriz. Archivos separados no chocan
        nunca: cada quien crea el suyo.

        No van bajo la raíz de datos (`datos/` está en .gitignore y no se
        subirían). Van a `manifests/` de la carpeta, que SÍ se versiona, igual
        que `resultados/`. Los del sandbox a `manifests/sintetico/` para no
        mezclarse con los de verdad.
        """
        return self._versionado("manifests")

    def manifest_de(self, nombre: str) -> Path:
        return self.manifests / f"{nombre}.manifest.json"

    @property
    def resultados(self) -> Path:
        """Los resultados NO van bajo la raíz de datos: `datos/` está en
        .gitignore y no se subirían. Van a `resultados/` de la carpeta, que sí
        se versiona, y los del sandbox a `resultados/sintetico/` para no
        mezclarse con los de la primera fase (`resultados/resumen.md`).
        """
        return self._versionado("resultados")

    def _versionado(self, sub: str) -> Path:
        """Dónde va una salida que SÍ se versiona (`manifests/`, `resultados/`).

        - Raíz `datos/`  -> `<carpeta>/<sub>`, la corrida de verdad.
        - Raíz `sintetico/` -> `<carpeta>/<sub>/sintetico`, para no mezclar el
          sandbox con lo real ni con `resultados/resumen.md` de la primera fase.
        - Raíz FUERA del proyecto (los tests, que usan `tmp_path`) -> bajo la
          propia raíz. Sin esto un test escribiría dentro de la carpeta del
          repo, y un test que ensucia el proyecto es un test que no se puede
          correr dos veces seguidas con confianza.
        """
        if self.raiz.name == "datos":
            return CARPETA / sub
        try:
            self.raiz.resolve().relative_to(CARPETA.resolve())
        except ValueError:
            return self.raiz / sub
        return CARPETA / sub / self.raiz.name

    def matriz(self, nombre: str) -> Path:
        return self.embeddings / f"{nombre}.npy"


def rutas_reales() -> Rutas:
    return Rutas(CARPETA / "datos")


def rutas_sinteticas() -> Rutas:
    return Rutas(CARPETA / "sintetico")


# --------------------------------------------------------------- orden canónico


# La fórmula escrita para que la lea un humano. Se guarda en cada manifest, de
# modo que dentro de un año se pueda reproducir el hash sin leer este archivo.
FORMULA_CHECKSUM = "sha256('\\n'.join(inchikeys_en_orden))"


def checksum_moleculas(inchikeys) -> str:
    """ÚNICA definición del checksum de la lista de moléculas en todo el repo.

    Si necesitas este hash en cualquier script, IMPÓRTALO de aquí. No lo vuelvas
    a escribir: dos definiciones que difieran en un carácter dan hashes distintos
    sobre la misma lista, y el síntoma no es un error claro sino una matriz
    perfectamente correcta rechazada por checksum. Eso ya pasó en este proyecto,
    entre esta función y la que tenía dentro `03_embed_chemberta.py`.

    Depende del ORDEN, no sólo del conjunto: dos matrices con las mismas
    moléculas en orden distinto tienen que dar checksums distintos, porque
    alinearlas por índice sería un error silencioso.

    **Ésta es la fórmula que traía `03_embed_chemberta.py`**: une con `\\n` y NO
    pone separador final. Hubo antes otra aquí, que añadía el `\\n` también
    después de la última clave. Se adoptó la de ese archivo porque ya está
    escrita dentro de su manifest, en el campo `checksum_formula`, mientras que
    lo que consumía la otra (el sandbox y sus manifests) se regenera en segundos.

    Las dos son igual de seguras: ninguna de las dos distingue `["a\\nb"]` de
    `["a", "b"]`. Da igual, porque una InChIKey sólo lleva mayúsculas y guiones,
    así que nunca contiene un salto de línea.

    `tests/test_checksum.py` fija su valor para una lista conocida: si alguien
    cambia esta función, ese test truena en el acto.
    """
    return hashlib.sha256("\n".join(inchikeys).encode("utf-8")).hexdigest()


def verificar_orden_canonico(inchikeys) -> None:
    """El orden canónico es InChIKey ordenado, sin repetidos."""
    lista = list(inchikeys)
    if len(set(lista)) != len(lista):
        raise ValueError("hay InChIKeys repetidas: 01_limpia.py debió deduplicar")
    if lista != sorted(lista):
        raise ValueError("las moléculas no están ordenadas por InChIKey")


# ------------------------------------------------------------------- manifest


# Los manifests los escriben dos personas con dos convenciones de nombres de
# campo: los míos en español, los de `03_embed_chemberta.py` en inglés. En lugar
# de reescribir el archivo de nadie, se leen las dos grafías. El orden de cada
# tupla es "primero la mía, luego la suya".
CLAVES_CHECKSUM = ("checksum_moleculas", "molecule_list_checksum")
CLAVES_N_MOLECULAS = ("n_moleculas", "n_molecules")


def _campo(entrada: dict, claves: tuple[str, ...], nombre_matriz: str):
    for k in claves:
        if k in entrada:
            return entrada[k]
    raise KeyError(
        f"el manifest de «{nombre_matriz}» no trae ninguno de los campos "
        f"{list(claves)}. Campos presentes: {sorted(entrada)}"
    )


def leer_manifest(rutas: Rutas) -> dict:
    """Lee TODOS los `manifests/*.manifest.json` y devuelve nombre -> entrada.

    El nombre de la matriz sale del campo `name`/`nombre` si está, y si no del
    nombre del archivo. Así un manifest escrito a mano sigue funcionando.
    """
    carpeta = rutas.manifests
    if not carpeta.is_dir():
        raise FileNotFoundError(
            f"falta la carpeta {carpeta}. Corre 03_embed.py antes que 04_base.py."
        )
    manifests: dict[str, dict] = {}
    for ruta in sorted(carpeta.glob("*.manifest.json")):
        entrada = json.loads(ruta.read_text(encoding="utf-8"))
        nombre = entrada.get("nombre") or entrada.get("name") or ruta.name.removesuffix(".manifest.json")
        if nombre in manifests:
            raise ValueError(
                f"dos manifests declaran la matriz «{nombre}» en {carpeta}"
            )
        manifests[nombre] = entrada
    if not manifests:
        raise FileNotFoundError(
            f"{carpeta} no tiene ningún *.manifest.json. Corre 03_embed.py."
        )
    return manifests


def escribir_manifest(rutas: Rutas, nombre: str, entrada: dict) -> Path:
    """Escribe el manifest de UNA matriz. Nunca toca los de las demás."""
    rutas.manifests.mkdir(parents=True, exist_ok=True)
    ruta = rutas.manifest_de(nombre)
    ruta.write_text(
        json.dumps({"nombre": nombre, **entrada}, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return ruta


def entrada_manifest(
    *,
    checksum: str,
    n_moleculas: int,
    n_columnas: int,
    revision_modelo: str,
    pooling: str | None,
    capa: str | None,
    nota: str = "",
) -> dict:
    """Una entrada de manifest. `pooling` y `capa` van en None si no aplican."""
    return {
        "checksum_moleculas": checksum,
        "formula_checksum": FORMULA_CHECKSUM,
        "n_moleculas": n_moleculas,
        "n_columnas": n_columnas,
        "revision_modelo": revision_modelo,
        "pooling": pooling,
        "capa": capa,
        "nota": nota,
    }


def matriz_en_cache(rutas: Rutas, nombre: str, checksum_esperado: str) -> bool:
    """¿Ya existe esta matriz, con el checksum correcto?

    CLAUDE.md: nada de recalcular lo que ya está en `embeddings/`. Si el `.npy`
    está y su checksum cuadra con la lista de moléculas actual, se carga. Si el
    checksum NO cuadra, devuelve False: la matriz es de otras moléculas y hay que
    recalcularla, no reutilizarla.
    """
    if not rutas.manifest_de(nombre).is_file() or not rutas.matriz(nombre).is_file():
        return False
    try:
        entrada = leer_manifest(rutas).get(nombre)
    except (OSError, ValueError, KeyError, FileNotFoundError):
        return False
    if not entrada:
        return False
    try:
        return _campo(entrada, CLAVES_CHECKSUM, nombre) == checksum_esperado
    except KeyError:
        return False


def cargar_matriz(rutas: Rutas, nombre: str, checksum_esperado: str) -> np.ndarray:
    """Carga una matriz y FALLA si su checksum no cuadra con la lista actual.

    Este es el punto donde el invariante del checksum se hace cumplir. No hay
    camino alternativo para cargar una matriz sin pasar por aquí.
    """
    manifest = leer_manifest(rutas)
    if nombre not in manifest:
        raise KeyError(
            f"falta el manifest de la matriz «{nombre}»: se esperaba "
            f"{rutas.manifest_de(nombre)}.\n"
            f"Manifests encontrados en {rutas.manifests}: {sorted(manifest)}.\n"
            "Una matriz sin manifest no se carga: sin él no hay forma de saber "
            "sobre qué lista de moléculas se calculó."
        )
    entrada = manifest[nombre]
    declarado = _campo(entrada, CLAVES_CHECKSUM, nombre)
    if declarado != checksum_esperado:
        raise ErrorDeChecksum(
            f"la matriz «{nombre}» se calculó sobre otra lista de moléculas.\n"
            f"  manifest dice : {declarado}\n"
            f"  lista actual  : {checksum_esperado}\n"
            f"  fórmula usada : {entrada.get('formula_checksum') or entrada.get('checksum_formula') or 'no declarada'}\n"
            f"  esperada      : {FORMULA_CHECKSUM}\n"
            "Si las fórmulas difieren, el problema es la fórmula, no la matriz: "
            "importa `comun.checksum_moleculas` en el script que la escribió."
        )
    ruta = rutas.matriz(nombre)
    if not ruta.is_file():
        raise FileNotFoundError(f"el manifest lista «{nombre}» pero falta {ruta}")
    X = np.load(ruta)
    if X.shape[0] != _campo(entrada, CLAVES_N_MOLECULAS, nombre):
        raise ErrorDeChecksum(
            f"«{nombre}» tiene {X.shape[0]} filas y el manifest dice "
            f"{_campo(entrada, CLAVES_N_MOLECULAS, nombre)}"
        )
    return X


# --------------------------------------------------------------- descriptores


def escribir_descriptores(rutas: Rutas, claves, nombres, D) -> Path:
    """Escribe `descriptores.parquet` MÁS su checksum, en una sola operación.

    Los dos archivos se escriben aquí y sólo aquí, para que no exista un parquet
    de descriptores sin checksum al lado. Es el mismo invariante que el de las
    matrices: el dato y la prueba de sobre qué moléculas se calculó van juntos.
    """
    import pandas as pd

    claves = list(claves)
    nombres = list(nombres)
    D = np.asarray(D)
    if D.shape != (len(claves), len(nombres)):
        raise ValueError(
            f"D tiene forma {D.shape} y se esperaba "
            f"({len(claves)}, {len(nombres)})"
        )
    verificar_orden_canonico(claves)
    rutas.raiz.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(D, columns=nombres).assign(inchikey=claves).to_parquet(
        rutas.descriptores, index=False
    )
    rutas.descriptores_manifest.write_text(
        json.dumps(
            {
                "archivo": rutas.descriptores.name,
                "checksum_moleculas": checksum_moleculas(claves),
                "checksum_formula": FORMULA_CHECKSUM,
                "n_moleculas": len(claves),
                "descriptores": nombres,
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    return rutas.descriptores


def cargar_descriptores(rutas: Rutas, checksum_esperado: str, claves_esperadas):
    """Carga los descriptores y FALLA si no son de ESTAS moléculas, en este orden.

    Tres comprobaciones, no una: el checksum declarado, el número de filas y la
    columna de InChIKey contra la lista actual. La tercera parece redundante con
    la primera, y no lo es: el checksum vive en un archivo aparte y podría
    quedarse viejo si alguien reescribiera el parquet a mano.
    """
    if not rutas.descriptores.is_file():
        raise FileNotFoundError(
            f"falta {rutas.descriptores}. Lo escribe `src/01b_descriptores.py` "
            "a partir de moleculas.parquet (o `src/sintetico.py` en el sandbox)."
        )
    if not rutas.descriptores_manifest.is_file():
        raise FileNotFoundError(
            f"falta {rutas.descriptores_manifest}, el checksum de "
            f"{rutas.descriptores.name}.\n"
            "Un parquet de descriptores sin checksum no se carga: sin él no hay "
            "forma de saber sobre qué lista de moléculas se calculó. Vuelve a "
            "correr `src/01b_descriptores.py`, que escribe los dos archivos."
        )
    import pandas as pd

    entrada = json.loads(rutas.descriptores_manifest.read_text(encoding="utf-8"))
    declarado = entrada.get("checksum_moleculas")
    if declarado != checksum_esperado:
        raise ErrorDeChecksum(
            "los descriptores se calcularon sobre otra lista de moléculas.\n"
            f"  descriptores.manifest.json dice: {declarado}\n"
            f"  lista actual                   : {checksum_esperado}\n"
            f"  fórmula declarada              : {entrada.get('checksum_formula')}\n"
            f"  esperada                       : {FORMULA_CHECKSUM}"
        )
    tabla = pd.read_parquet(rutas.descriptores)
    claves_esperadas = list(claves_esperadas)
    if entrada.get("n_moleculas") != len(claves_esperadas):
        raise ErrorDeChecksum(
            f"el manifest de descriptores dice {entrada.get('n_moleculas')} "
            f"moléculas y hay {len(claves_esperadas)}"
        )
    if len(tabla) != len(claves_esperadas):
        raise ErrorDeChecksum(
            f"{rutas.descriptores.name} tiene {len(tabla)} filas y hay "
            f"{len(claves_esperadas)} moléculas"
        )
    # El orden canónico se comprueba contra la lista real, no sólo contra el
    # checksum: si las filas estuvieran permutadas, el probing aprendería a
    # predecir el descriptor de otra molécula y daría R² bajo sin fallar nunca.
    if list(tabla["inchikey"]) != claves_esperadas:
        raise ErrorDeChecksum(
            f"{rutas.descriptores.name} no está en el orden canónico por "
            "InChIKey de moleculas.parquet"
        )
    nombres = [c for c in tabla.columns if c != "inchikey"]
    return nombres, {c: tabla[c].to_numpy() for c in nombres}


# --------------------------------------------------------------------- splits


def escribir_splits(rutas: Rutas, splits: dict, *, permitir_sobrescribir=False) -> None:
    """Escribe los splits UNA vez. Falla con error claro si ya existen.

    El invariante es que los splits no se regeneran: si alguien vuelve a correr
    02_splits.py por costumbre, tiene que estrellarse, no sobrescribir en
    silencio un archivo del que dependen todos los números ya reportados.
    """
    if rutas.splits.exists() and not permitir_sobrescribir:
        raise FileExistsError(
            f"{rutas.splits} ya existe y los splits NUNCA se regeneran.\n"
            "Si de verdad quieres unos nuevos, bórralo a mano y asume que todos "
            "los resultados anteriores dejan de ser comparables."
        )
    rutas.splits.parent.mkdir(parents=True, exist_ok=True)
    rutas.splits.write_text(
        json.dumps(splits, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def cargar_splits(rutas: Rutas, checksum_esperado: str) -> dict:
    """Carga los splits congelados y comprueba que son de ESTAS moléculas."""
    if not rutas.splits.is_file():
        raise FileNotFoundError(
            f"falta {rutas.splits}. Corre 02_splits.py una vez y no vuelvas a correrlo."
        )
    splits = json.loads(rutas.splits.read_text(encoding="utf-8"))
    if splits.get("checksum_moleculas") != checksum_esperado:
        raise ErrorDeChecksum(
            "los splits se calcularon sobre otra lista de moléculas.\n"
            f"  splits.json dice: {splits.get('checksum_moleculas')}\n"
            f"  lista actual    : {checksum_esperado}"
        )
    return splits


@dataclass
class Contexto:
    """Todo lo que un script necesita leer de disco antes de calcular."""

    rutas: Rutas
    claves: list[str]
    y: np.ndarray
    checksum: str
    splits: dict
    folds: list[list[int]]
    grupos: np.ndarray  # id de cluster por molécula, para los folds internos

    @property
    def n(self) -> int:
        return len(self.claves)


def cargar_contexto(rutas: Rutas) -> Contexto:
    """Carga moléculas y splits, y comprueba los invariantes de los dos.

    Cualquier script que calcule algo entra por aquí. Si los invariantes del
    orden canónico, del checksum o de la partición están roes, se estrella aquí
    y no más adelante con números ya calculados.
    """
    import pandas as pd

    if not rutas.moleculas.is_file():
        raise FileNotFoundError(
            f"falta {rutas.moleculas}. Corre 01_limpia.py, o genera el sandbox "
            "con `python -m src.sintetico`."
        )
    tabla = pd.read_parquet(rutas.moleculas)
    claves = list(tabla["inchikey"])
    verificar_orden_canonico(claves)
    checksum = checksum_moleculas(claves)

    splits = cargar_splits(rutas, checksum)
    folds = [list(map(int, f)) for f in splits["folds_externos"]]
    validar_particion(folds, len(claves))

    if "clusters" in splits:  # real: lista de clusters con índices de moléculas
        grupos = np.full(len(claves), -1, dtype=int)
        for gid, miembros in enumerate(splits["clusters"]):
            grupos[list(map(int, miembros))] = gid
    elif "cluster" in tabla.columns:  # sandbox sintético
        grupos = np.asarray(tabla["cluster"])
    else:
        raise ValueError("no hay clusters ni en splits.json ni en la tabla de moléculas")
    if (grupos == -1).any():
        raise ValueError("hay moléculas sin cluster asignado")

    return Contexto(
        rutas=rutas,
        claves=claves,
        y=np.asarray(tabla["etiqueta"], dtype=int),
        checksum=checksum,
        splits=splits,
        folds=folds,
        grupos=grupos,
    )


def argumento_raiz(descripcion: str):
    """Parser común: `--raiz datos` (real) o `--raiz sintetico` (sandbox)."""
    import argparse

    ap = argparse.ArgumentParser(description=descripcion)
    ap.add_argument(
        "--raiz",
        default="sintetico",
        choices=("datos", "sintetico"),
        help="de dónde leer. `sintetico` corre contra matrices aleatorias.",
    )
    return ap


def rutas_de(nombre: str) -> Rutas:
    return rutas_reales() if nombre == "datos" else rutas_sinteticas()


def validar_particion(folds: list[list[int]], n: int) -> None:
    """Los folds externos tienen que ser una partición exacta de 0..n-1.

    Suma completa y sin intersecciones. Si esto no se cumple, hay moléculas que
    nunca se evalúan o que se evalúan dos veces, y la media entre folds deja de
    significar lo que dice significar.
    """
    vistos: set[int] = set()
    for i, fold in enumerate(folds):
        s = set(fold)
        if len(s) != len(fold):
            raise ValueError(f"el fold externo {i} tiene índices repetidos")
        solapado = vistos & s
        if solapado:
            raise ValueError(
                f"el fold externo {i} se solapa con uno anterior en "
                f"{len(solapado)} índices, p. ej. {sorted(solapado)[:5]}"
            )
        vistos |= s
    if vistos != set(range(n)):
        faltan = set(range(n)) - vistos
        sobran = vistos - set(range(n))
        raise ValueError(
            f"los folds externos no cubren el dataset: faltan {len(faltan)} "
            f"índices y sobran {len(sobran)}"
        )
