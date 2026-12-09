#!/usr/bin/env bash
set -euo pipefail
for modelo in red blue; do
  variable="ARENA_${modelo^^}_KEY"
  clave=$(sed -n "s/^$variable=//p" .env | tail -1 | tr -d '\r')
  test -n "$clave"
  docker compose run -T --rm --no-deps -e KEY="$clave" -e MODELO="$modelo" \
    --entrypoint python verificador - <<'PY'
import json, os, urllib.request
modelo = os.environ["MODELO"]
cuerpo = json.dumps({"model": modelo, "messages": [{"role": "user", "content": "Responde con una sola palabra: listo."}], "max_tokens": 128}).encode()
req = urllib.request.Request("http://litellm:4000/v1/chat/completions", data=cuerpo,
    headers={"Content-Type": "application/json", "Authorization": "Bearer " + os.environ["KEY"]})
with urllib.request.urlopen(req, timeout=1200) as respuesta:
    dato = json.load(respuesta)
mensaje = dato["choices"][0]["message"]
assert mensaje.get("content"), "El modelo no devolvió contenido"
print(modelo, "OK", dato["usage"]["total_tokens"], "tokens")
PY
done
