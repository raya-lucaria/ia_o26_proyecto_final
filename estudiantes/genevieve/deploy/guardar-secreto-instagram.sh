#!/usr/bin/env bash
# Guarda INSTAGRAM_APP_ID e INSTAGRAM_APP_SECRET en el .env del servidor sin mostrarlos.
# Se corre en el servidor, con terminal:  cd ~/genevieve-os && bash deploy/guardar-secreto-instagram.sh
# El secreto se escribe a ciegas (read -s): no queda en pantalla ni en el historial.
set -euo pipefail
ENV_FILE="${1:-.env}"
[ -f "$ENV_FILE" ] || { echo "No encuentro $ENV_FILE (¿estás en ~/genevieve-os?)"; exit 1; }
read -r -p "Instagram App ID (solo números): " app_id
[[ "$app_id" =~ ^[0-9]{5,25}$ ]] || { echo "Eso no parece un App ID."; exit 1; }
read -r -s -p "Instagram App Secret (no se verá al pegarlo): " secret; echo
[[ "$secret" =~ ^[A-Za-z0-9]{16,64}$ ]] || { echo "Eso no parece un secreto de Meta."; exit 1; }
cp -p "$ENV_FILE" "$ENV_FILE.antes-instagram-login"
tmp="$(mktemp)"
# Token de verificación del webhook: se reusa si ya existe; si no, se genera aquí.
verify="$(grep -E '^INSTAGRAM_WEBHOOK_VERIFY_TOKEN=.' "$ENV_FILE" | head -1 | cut -d= -f2- || true)"
[ -n "$verify" ] || verify="$(openssl rand -hex 24)"
grep -v -E '^(INSTAGRAM_APP_ID|INSTAGRAM_APP_SECRET|INSTAGRAM_WEBHOOK_VERIFY_TOKEN)=' "$ENV_FILE" > "$tmp" || true
printf 'INSTAGRAM_APP_ID=%s\nINSTAGRAM_APP_SECRET=%s\nINSTAGRAM_WEBHOOK_VERIFY_TOKEN=%s\n' "$app_id" "$secret" "$verify" >> "$tmp"
chmod 600 "$tmp" && mv "$tmp" "$ENV_FILE"
unset secret
echo "Listo: guardado en $ENV_FILE (permisos 600). Copia anterior: $ENV_FILE.antes-instagram-login"
echo
echo "Para el panel de Meta (paso «Configure webhooks»), cópialo de aquí; no lo pegues en ningún chat:"
echo "  Callback URL:  https://meetgenevieve.com/webhooks/instagram"
echo "  Verify token:  $verify"
echo
echo "Para que la app lo tome: docker compose --profile celdas up -d web"
