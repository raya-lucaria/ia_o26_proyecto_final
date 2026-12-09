#!/bin/sh
# Copia de seguridad diaria de Genevieve (Día 12). La llama el temporizador de systemd
# (deploy/genevieve-backup.timer) a las 4:00 hora del servidor.
#
# 1. Copia coherente de la base (sin detener la app): python -m genevieve.backup
# 2. restic sube data/private CIFRADO al bucket S3 y borra las copias de más de 30 días.
#
# Si falla, sale con error y systemd lo registra (journalctl -u genevieve-backup).
set -eu
cd "$(dirname "$0")/.."
docker compose exec -T web python -m genevieve.backup
docker compose --profile backup run --rm backup
echo "copia de seguridad terminada: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
