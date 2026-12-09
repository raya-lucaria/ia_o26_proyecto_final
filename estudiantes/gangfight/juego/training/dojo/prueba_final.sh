#!/bin/sh
# Evaluación final de Jaguar. Se corre una sola vez, con la red ya elegida y semillas que no se usaron antes.
# uso: prueba_final.sh red.bin carpeta_de_salida
set -e
cd "$(dirname "$0")/../.."
"${PYTHON:-.venv/bin/python}" training/dojo/torneo.py "$2" --a "red:$1" --b \
  bot:brawler:1 bot:brawler:2 bot:brawler:3 bot:genetic:Duelo bot:genetic:Grupo bot:chase bot:edge bot:random bot:passive \
  bot:minizero-v3-policy vieja:V5/NN_V5_10M vieja:V4/NN_V4_10M vieja:V4/NN18860266 vieja:V4/OZY_NN \
  --jugador "${JUGADOR:-builds/macOS-training/GangFight.app/Contents/MacOS/GangFight}" --escenarios todos --rondas 900 --calor "${CALOR:-1}" --procesos 5 --arenas 45 --semilla "${SEMILLA:-9001}"
