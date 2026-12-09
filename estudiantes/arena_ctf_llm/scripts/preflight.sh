#!/usr/bin/env bash
# Revisa que el host tenga lo necesario para levantar el sandbox.
# Sale con 1 si falta algo obligatorio.
set -uo pipefail

ok=0
pasa()  { printf "  [OK]    %s\n" "$1"; }
falla() { printf "  [FALLA] %s\n" "$1"; ok=1; }
aviso() { printf "  [AVISO] %s\n" "$1"; }

echo "Preflight del host"

command -v docker >/dev/null && pasa "Docker: $(docker --version | cut -d, -f1)" || falla "Docker no está instalado"
docker compose version >/dev/null 2>&1 && pasa "Compose: $(docker compose version --short)" || falla "Docker Compose v2 no está disponible"

if command -v nvidia-smi >/dev/null; then
  pasa "GPU: $(nvidia-smi --query-gpu=name --format=csv,noheader | head -1)"
else
  falla "nvidia-smi no encontrado: sin driver NVIDIA"
fi

if docker info 2>/dev/null | grep -qi nvidia; then
  pasa "NVIDIA Container Toolkit registrado en Docker"
else
  aviso "No se ve el runtime nvidia en 'docker info'; revisa NVIDIA Container Toolkit"
fi

mem_gb=$(awk '/MemTotal/ {printf "%d", $2/1024/1024}' /proc/meminfo)
if (( mem_gb >= 100 )); then pasa "Memoria total: ${mem_gb} GB"; else aviso "Memoria total: ${mem_gb} GB (el plan asume ~118 GB para GPU)"; fi

libre_gb=$(df -BG --output=avail . | tail -1 | tr -dc '0-9')
if (( libre_gb >= 70 )); then pasa "Disco libre: ${libre_gb} GB"; else falla "Disco libre: ${libre_gb} GB (se necesitan ~70 GB para los pesos)"; fi

if command -v tailscale >/dev/null && tailscale status >/dev/null 2>&1; then
  pasa "Tailscale conectado: $(tailscale ip -4 2>/dev/null | head -1)"
else
  aviso "Tailscale no está conectado en este host"
fi

[[ -f .env ]] && pasa ".env presente" || falla "Falta .env (cp .env.example .env)"
[[ -d modelos/red && -d modelos/blue ]] && pasa "Pesos en modelos/red y modelos/blue" || aviso "Faltan pesos: corre 'make modelos'"

exit $ok
