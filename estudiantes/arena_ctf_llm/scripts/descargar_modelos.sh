#!/usr/bin/env bash
# Baja los pesos de Qwen a modelos/red y modelos/blue.
# La red `models` no tiene internet, así que esto se corre en el host antes de `make up`.
set -euo pipefail

MODELO="${1:-Qwen/Qwen3-30B-A3B-Instruct-2507-FP8}"

if ! command -v huggingface-cli >/dev/null; then
  echo "Instalando huggingface_hub..."
  pip install -U "huggingface_hub[cli]"
fi

mkdir -p modelos
echo "Bajando $MODELO a modelos/red"
huggingface-cli download "$MODELO" --local-dir modelos/red

# Mismo modelo para el azul en el MVP: se copia con enlaces duros para no duplicar disco.
if [[ ! -d modelos/blue ]]; then
  echo "Creando modelos/blue a partir de modelos/red (enlaces duros)"
  cp -al modelos/red modelos/blue
fi

du -sh modelos/red modelos/blue
