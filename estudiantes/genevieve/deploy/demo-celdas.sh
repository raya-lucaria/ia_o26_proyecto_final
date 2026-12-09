#!/bin/bash
# Demo local de las celdas (Paso 49). Solo en esta computadora; no toca el servidor ni AWS.
#
#   deploy/demo-celdas.sh preparar   crea .env.demo con valores de prueba (una sola vez)
#   deploy/demo-celdas.sh arrancar   construye la imagen y levanta recepción, worker y proxy
#   deploy/demo-celdas.sh enlace     muestra el último enlace para entrar (modo local: no se manda correo)
#   deploy/demo-celdas.sh celdas     qué celdas existen, su estado y su endurecimiento
#   deploy/demo-celdas.sh apagar     apaga todo (los datos de la demo se quedan en su volumen)
#   deploy/demo-celdas.sh borrar     apaga todo y BORRA los datos de la demo (volumen genevieve-demo-data)
set -euo pipefail
cd "$(dirname "$0")/.."
dc() { docker compose -p genevieve-demo --env-file .env.demo -f docker-compose.yml -f docker-compose.demo.yml \
         --profile celdas "$@" 2> >(grep -v 'variable is not set' >&2); }
quitar_celdas() { docker ps -aq --filter label=genevieve.celda | xargs -r docker rm -f >/dev/null
                  docker network ls -q --filter label=genevieve.celda | xargs -r docker network rm >/dev/null; }

case "${1:-}" in
  preparar)
    [ -f .env.demo ] && { echo ".env.demo ya existe"; exit 0; }
    python3 - <<'PY'
import base64, os, secrets
lines = ["# Demo local de las celdas. Valores de prueba solo para esta computadora.",
         "GENEVIEVE_ENV_FILE=.env.demo", "GENEVIEVE_IMAGE=genevieve:demo",
         "GENEVIEVE_DATA_VOLUME=genevieve-demo-data", "GENEVIEVE_BASE_URL=http://localhost:8000",
         "GENEVIEVE_CELL_RUNNER=docker",
         "GENEVIEVE_SECRET_KEY=" + base64.urlsafe_b64encode(os.urandom(32)).decode(),
         "GENEVIEVE_CELL_PROXY_TOKEN=" + secrets.token_hex(32)]
open(".env.demo", "w").write("\n".join(lines) + "\n"); os.chmod(".env.demo", 0o600)
PY
    echo "listo: .env.demo (permisos 600; no se sube a git)";;
  arrancar)
    [ -f .env.demo ] || "$0" preparar
    docker build -q -t genevieve:demo . >/dev/null
    dc up -d
    echo "Abre http://localhost:8000 y pide un enlace; luego: deploy/demo-celdas.sh enlace";;
  enlace)
    dc logs web | grep -o 'http://localhost:8000/entrar/enlace[^ ]*' | tail -1;;
  celdas)
    docker ps -a --filter label=genevieve.celda \
      --format 'table {{.Names}}\t{{.Status}}\t{{.Networks}}'
    for c in $(docker ps -q --filter label=genevieve.celda); do
      docker inspect "$c" --format '{{.Name}}: solo-lectura={{.HostConfig.ReadonlyRootfs}} sin-capacidades={{.HostConfig.CapDrop}} usuario={{.Config.User}} memoria={{.HostConfig.Memory}}'
    done;;
  apagar)
    dc down; quitar_celdas;;
  borrar)
    dc down; quitar_celdas; docker volume rm genevieve-demo-data;;
  *)
    sed -n 2,10p "$0"; exit 1;;
esac
