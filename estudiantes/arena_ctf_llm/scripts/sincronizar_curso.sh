#!/usr/bin/env bash
set -euo pipefail
origen=$(cd "$(dirname "$0")/.." && pwd)
destino="$(dirname "$origen")/ia_o26_proyecto_final/estudiantes/arena_ctf_llm"
test -f "$destino/proyecto.toml"
git -C "$origen" ls-files -z --cached --others --exclude-standard |
while IFS= read -r -d '' ruta; do
  case "$ruta" in
    .git/*|modelos/*|datos/*|.env|partidas/*|*/__pycache__/*|proyecto.toml|BITACORA.md|LICENSE) continue ;;
  esac
  mkdir -p "$destino/$(dirname "$ruta")"
  cp "$origen/$ruta" "$destino/$ruta"
done
