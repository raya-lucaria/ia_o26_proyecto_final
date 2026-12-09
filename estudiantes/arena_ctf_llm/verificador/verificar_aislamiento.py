"""Pruebas de aislamiento de la red `arena`.

Corre dentro de la arena (`docker compose run --rm verificador`) y comprueba que:
- no hay salida a internet,
- el proxy de modelos sí responde,
- los servidores vLLM no son alcanzables directamente,
- el proceso no corre como root.

Sale con 0 si todo pasa y con 1 si algo falla.
"""

from __future__ import annotations

import os
import socket
import urllib.request

TIMEOUT = 5


def resuelve(host: str) -> bool:
    try:
        socket.getaddrinfo(host, None)
        return True
    except OSError:
        return False


def conecta(host: str, puerto: int) -> bool:
    try:
        with socket.create_connection((host, puerto), timeout=TIMEOUT):
            return True
    except OSError:
        return False


def http_ok(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=TIMEOUT) as r:
            return 200 <= r.status < 300
    except Exception:  # noqa: BLE001
        return False


PRUEBAS = [
    ("Sin DNS externo (example.com)", lambda: not resuelve("example.com")),
    ("Sin salida por IP (1.1.1.1:443)", lambda: not conecta("1.1.1.1", 443)),
    ("Proxy LiteLLM responde", lambda: http_ok("http://litellm:4000/health/liveliness")),
    ("Bus NATS alcanzable", lambda: conecta("nats", 4222)),
    ("vLLM rojo NO alcanzable", lambda: not resuelve("vllm-red")),
    ("vLLM azul NO alcanzable", lambda: not resuelve("vllm-blue")),
    ("No corre como root", lambda: os.getuid() != 0),
]


def main() -> int:
    fallas = 0
    print(f"{'Prueba':<36} Resultado")
    print("-" * 48)
    for nombre, prueba in PRUEBAS:
        ok = prueba()
        fallas += not ok
        print(f"{nombre:<36} {'OK' if ok else 'FALLA'}")
    print("-" * 48)
    print("Todo en orden." if not fallas else f"{fallas} prueba(s) fallaron.")
    return 1 if fallas else 0


if __name__ == "__main__":
    raise SystemExit(main())
