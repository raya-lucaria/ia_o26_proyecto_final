"""Embeddings de ChemBERTa-77M-MTR: mean-pooling de la última capa, con manifest.

Entrada: tabla de moléculas YA en orden canónico (InChIKey ordenado), con columnas
`inchikey` y `smiles` (parquet o csv; los nombres se pueden cambiar con --col-*).
Salida: <out>/chemberta.npy (n x 384, float32; carpeta ignorada) y <manifests>/chemberta.manifest.json
(carpeta `manifests/`, que sí se commitea).

Uso (entorno `molfm`, desde estudiantes/bbb_moleculas):
    python src/03_embed_chemberta.py --molecules data/b3db_clean.parquet --out datos/embeddings --limit 50
    python src/03_embed_chemberta.py --molecules data/b3db_clean.parquet --out datos/embeddings
    python src/03_embed_chemberta.py --molecules data/b3db_clean.parquet --out datos/embeddings --random-init

--random-init usa el MISMO encoder con pesos aleatorios (semilla fija): es la fila de control
del probing (experimento 3). --limit N procesa solo N moléculas (prueba rápida; el checksum
del manifest se calcula sobre esas N, así que no sirve como matriz real).

Las matrices NO se suben al repo (límite 5 MB por archivo): se comparten por Drive/AirDrop y
se verifican con matrix_sha256 y molecule_list_checksum del manifest. El manifest sí se commitea.
"""
import argparse
import datetime
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np

from src.comun import FORMULA_CHECKSUM, checksum_moleculas

MODEL_ID = "DeepChem/ChemBERTa-77M-MTR"
MAX_LEN = 512

# El checksum de la lista de moléculas se IMPORTA de `src/comun.py`, que es la
# única definición de la fórmula en todo el repo.
#
# LA FÓRMULA NO CAMBIA: `comun.checksum_moleculas` es exactamente el
# `sha256("\n".join(inchikeys))` que este archivo calculaba por su cuenta. Lo que
# cambia es de dónde sale. `comun` tenía otra variante (un `\n` también después
# de la última clave) y sobre la misma lista daban hashes distintos, así que
# `comun.cargar_matriz` rechazaba por checksum una matriz perfectamente correcta.
# Se adoptó ÉSTA, la de aquí, y se tiró la otra.
#
# Consecuencia práctica para quien lea esto: el `molecule_list_checksum` que
# escribe este script sigue valiendo lo mismo que antes del cambio.
CHECKSUM_FORMULA = FORMULA_CHECKSUM


def leer_tabla(ruta, col_key, col_smiles):
    ruta = Path(ruta)
    if ruta.suffix == ".parquet":
        import pandas as pd
        df = pd.read_parquet(ruta)
    else:
        import pandas as pd
        df = pd.read_csv(ruta)
    keys = df[col_key].astype(str).tolist()
    if keys != sorted(keys):
        sys.exit("ERROR: la tabla no está ordenada por InChIKey (orden canónico). No la reordeno en silencio.")
    if len(set(keys)) != len(keys):
        sys.exit("ERROR: InChIKeys repetidos en la tabla.")
    return keys, df[col_smiles].astype(str).tolist()


def cargar_modelo(random_init, seed):
    import torch
    from huggingface_hub import snapshot_download
    from transformers import AutoConfig, AutoModel, AutoTokenizer

    ruta = snapshot_download(MODEL_ID)
    revision = Path(ruta).name  # carpeta snapshots/<hash de la revisión>
    tok = AutoTokenizer.from_pretrained(ruta)
    if random_init:
        torch.manual_seed(seed)
        modelo = AutoModel.from_config(AutoConfig.from_pretrained(ruta))
    else:
        modelo = AutoModel.from_pretrained(ruta)
    dispositivo = "mps" if torch.backends.mps.is_available() else "cpu"
    modelo = modelo.to(dispositivo).eval()
    return tok, modelo, dispositivo, revision


def embeber(smiles, tok, modelo, dispositivo, batch=64):
    """Mean-pooling sobre tokens con attention_mask=1 (incluye <s> y </s>) de la última capa."""
    import torch

    orden = np.argsort([len(s) for s in smiles])  # agrupa por longitud: menos padding
    salida = np.zeros((len(smiles), modelo.config.hidden_size), dtype=np.float32)
    truncadas = 0
    with torch.no_grad():
        for i in range(0, len(orden), batch):
            idx = orden[i:i + batch]
            enc = tok([smiles[j] for j in idx], padding=True, truncation=True,
                      max_length=MAX_LEN, return_tensors="pt")
            truncadas += int(sum(len(tok(smiles[j])["input_ids"]) > MAX_LEN for j in idx))
            enc = {k: v.to(dispositivo) for k, v in enc.items()}
            h = modelo(**enc).last_hidden_state
            m = enc["attention_mask"].unsqueeze(-1).to(h.dtype)
            emb = (h * m).sum(1) / m.sum(1).clamp(min=1)
            salida[idx] = emb.float().cpu().numpy()  # se escribe en la posición ORIGINAL
    return salida, truncadas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--molecules", required=True)
    ap.add_argument("--out", default="datos/embeddings")
    ap.add_argument("--manifests", default="manifests")
    ap.add_argument("--col-key", default="inchikey")
    ap.add_argument("--col-smiles", default="smiles")
    ap.add_argument("--random-init", action="store_true")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()

    keys, smiles = leer_tabla(a.molecules, a.col_key, a.col_smiles)
    if a.limit:
        keys, smiles = keys[:a.limit], smiles[:a.limit]
    tok, modelo, disp, revision = cargar_modelo(a.random_init, a.seed)
    print(f"{len(smiles)} moléculas | dispositivo {disp} | revisión {revision} | random_init={a.random_init}")
    X, truncadas = embeber(smiles, tok, modelo, disp)

    # comprobaciones: forma, NaN y que el padding no cambie el resultado
    assert X.shape == (len(smiles), modelo.config.hidden_size), X.shape
    assert np.isfinite(X).all(), "hay NaN/inf en los embeddings"
    muestra = list(range(min(5, len(smiles))))
    solos, _ = embeber([smiles[j] for j in muestra], tok, modelo, disp, batch=1)
    dif = float(np.abs(solos - X[muestra]).max())
    print(f"invarianza al padding (máx |dif|, 5 moléculas): {dif:.2e}")
    if dif > 1e-3:
        sys.exit("ERROR: el padding cambia los embeddings; revisar máscara/pooling.")

    # Patrón de nombres del control aleatorio: `<modelo>_aleatorio`. Antes era
    # `chemberta_random`; se cambió porque el CLAUDE.md pide nombres en español y
    # porque al añadir MoLFormer y SELFormer habrá tres controles aleatorios y
    # hay que poder distinguir de qué modelo es cada uno.
    nombre = "chemberta_aleatorio" if a.random_init else "chemberta"
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    npy = out / f"{nombre}.npy"
    np.save(npy, X)
    import torch, transformers
    manifest = {
        "name": nombre, "file": npy.name, "shape": list(X.shape), "dtype": "float32",
        "model_id": MODEL_ID, "model_revision": revision, "random_init": a.random_init,
        "seed": a.seed if a.random_init else None,
        "pooling": "mean over attention-masked tokens (incl. <s>, </s>)",
        "layer": "last_hidden_state", "max_length": MAX_LEN, "n_truncated": truncadas,
        "molecule_list_checksum": checksum_moleculas(keys), "checksum_formula": CHECKSUM_FORMULA,
        "n_molecules": len(keys), "limit_used": a.limit or None,
        "matrix_sha256": hashlib.sha256(npy.read_bytes()).hexdigest(),
        "padding_invariance_maxdiff": dif, "device": disp,
        "torch": torch.__version__, "transformers": transformers.__version__,
        "created": datetime.date.today().isoformat(),
    }
    man = Path(a.manifests)
    man.mkdir(parents=True, exist_ok=True)
    (man / f"{nombre}.manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Guardado {npy} {X.shape}; truncadas: {truncadas}")


if __name__ == "__main__":
    main()
