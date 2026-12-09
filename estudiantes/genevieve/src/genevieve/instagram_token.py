"""Conectar el Instagram de una artista con un token del panel de Meta (plan B, Paso 51).

En el panel de Meta, «Generate access tokens» da un token de Instagram para una cuenta
con rol de Instagram Tester. Este programa lo guarda cifrado como su conexión, igual
que si hubiera entrado por «Conectar mi Instagram», y trae sus publicaciones.

Uso (en el servidor, con terminal):
    docker compose exec web python -m genevieve.instagram_token ART-xxxxxxxxxxxx

El token se pega a ciegas (getpass): no se ve, no queda en el historial y no se imprime.
"""

from __future__ import annotations

import getpass
import sys

from genevieve import instagram
from genevieve.accounts import active_workspace, open_database
from genevieve.web import settings_from_env


def main(argv: list[str]) -> int:
    if len(argv) != 1 or not argv[0].startswith("ART-"):
        print("Uso: python -m genevieve.instagram_token ART-xxxxxxxxxxxx")
        return 2
    artist_id = argv[0]
    settings = settings_from_env()
    if not settings.master_key:
        print("Falta GENEVIEVE_SECRET_KEY: no se puede cifrar el token.")
        return 1
    engine = open_database(settings.database_url)
    workspace = active_workspace(engine, artist_id, settings.data_root)[1]
    token = getpass.getpass("Token de Instagram (no se verá al pegarlo): ").strip()
    if not token:
        print("No pegaste nada.")
        return 1
    kind = "Instagram (IG…)" if token.startswith("IG") else "Facebook (EAA…)" if token.startswith("EAA") else "desconocido"
    print(f"Recibí un token de {kind}, de {len(token)} caracteres.")
    # MetaGraph (unified login) sabe leer los dos tipos: los de Instagram en graph.instagram.com
    # y los de Facebook en graph.facebook.com. Sin Meta configurado, solo los de Instagram.
    reader = (settings.instagram if isinstance(settings.instagram, instagram.MetaGraph)
              else instagram.InstagramLogin("", "", getattr(settings.instagram, "version",
                                                            instagram.DEFAULT_GRAPH_VERSION)))
    try:
        account = reader.find_account(token)
    except instagram.InstagramError as error:
        print(f"Meta no aceptó el token: {error}")
        return 1
    instagram.save_connection(engine, settings.master_key, artist_id, account.ig_user_id, account.username, token)
    print(f"Conectado: @{account.username} → {artist_id} (token cifrado).")
    # Para traer publicaciones basta leer graph.instagram.com; renovar el token no necesita el secreto.
    try:
        report = instagram.import_recent(engine, settings.master_key, artist_id, workspace, reader)
    except Exception as error:  # noqa: BLE001 - se informa sin detalles internos
        print(f"Quedó conectado, pero no se pudieron traer las publicaciones: {type(error).__name__}: {error}")
        return 0
    print(f"Publicaciones traídas: {report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
