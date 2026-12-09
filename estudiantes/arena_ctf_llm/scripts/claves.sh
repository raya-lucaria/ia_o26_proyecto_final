#!/usr/bin/env bash
set -euo pipefail
for equipo in red blue; do
  variable="ARENA_${equipo^^}_KEY"
  if grep -Eq "^$variable=.+$" .env; then continue; fi
  clave=$(docker compose exec -T litellm python - "$equipo" <<'PY'
import json, os, sys, urllib.request
equipo = sys.argv[1]
headers = {"Authorization": "Bearer " + os.environ["LITELLM_MASTER_KEY"],
           "Content-Type": "application/json"}
payload = {"models": [equipo], "key_alias": "arena-" + equipo, "tpm_limit": 24000}
req = urllib.request.Request("http://localhost:4000/key/generate",
                             data=json.dumps(payload).encode(), headers=headers)
with urllib.request.urlopen(req, timeout=30) as respuesta:
    print(json.load(respuesta)["key"])
PY
)
  printf '\n%s=%s\n' "$variable" "$clave" >> .env
done
