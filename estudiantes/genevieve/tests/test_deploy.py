"""Pruebas del despliegue (Día 12): producción, correo real, base, copias y archivos del servidor.

Nada sale a internet: Resend es FALSO (httpx.MockTransport) y las bases son
archivos temporales. Las claves que aparecen son inventadas.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_deploy.py
"""

# re: revisar los archivos del servidor. sqlite3: leer las copias.
import re
import sqlite3
from pathlib import Path

import httpx
import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from cryptography.fernet import Fernet
from sqlalchemy import create_engine, inspect, text

from genevieve import backup, uploads
from genevieve.accounts import Base, open_database
from genevieve.mailer import Email, MailerError, OutboxMailer, ResendMailer
from genevieve.web import create_app, production_problems, settings_from_env

from test_web import _cliente

RAIZ = Path(__file__).resolve().parents[1]
CLAVE_RESEND = "re_CLAVE_FALSA_DE_PRUEBA_123456"


def _entorno_produccion(**cambios):
    """Un .env de producción completo (valores inventados); cambios quita o cambia variables."""
    env = {
        "GENEVIEVE_ENV": "production", "GENEVIEVE_BASE_URL": "https://genevieve.ejemplo.mx",
        "GENEVIEVE_SECRET_KEY": Fernet.generate_key().decode(), "RESEND_API_KEY": CLAVE_RESEND,
        "GENEVIEVE_MAIL_FROM": "Genevieve <hola@genevieve.ejemplo.mx>",
        "GENEVIEVE_PRIVACY_CONTROLLER": "Responsable de prueba", "GENEVIEVE_PRIVACY_CONTACT": "hola@ejemplo.mx",
    }
    env.update(cambios)
    return {k: v for k, v in env.items() if v is not None}


# --- Correo real con Resend ------------------------------------------------------


def test_resend_envia_el_correo_correcto():
    vistas = []

    def resend_falso(peticion: httpx.Request) -> httpx.Response:
        vistas.append(peticion)
        return httpx.Response(200, json={"id": "correo-1"})

    correo = ResendMailer(CLAVE_RESEND, "Genevieve <hola@ejemplo.mx>", transport=httpx.MockTransport(resend_falso))
    correo.send(Email("artista@ejemplo.mx", "Tu enlace", "Abre esto"))
    (peticion,) = vistas
    assert str(peticion.url) == "https://api.resend.com/emails"
    assert peticion.headers["authorization"] == f"Bearer {CLAVE_RESEND}"
    cuerpo = peticion.read().decode()
    assert '"to":["artista@ejemplo.mx"]' in cuerpo.replace(" ", "") and "Tu enlace" in cuerpo


@pytest.mark.parametrize("falla", ["rechazo", "red"])
def test_un_fallo_de_resend_nunca_muestra_la_clave(falla):
    def resend_falso(peticion):
        if falla == "red":
            raise httpx.ConnectError("sin red")
        return httpx.Response(403, json={"message": "The domain is not verified"})

    correo = ResendMailer(CLAVE_RESEND, "Genevieve <hola@ejemplo.mx>", transport=httpx.MockTransport(resend_falso))
    with pytest.raises(MailerError) as error:
        correo.send(Email("artista@ejemplo.mx", "Asunto", "Cuerpo"))
    assert CLAVE_RESEND not in str(error.value) and "artista@ejemplo.mx" not in str(error.value)
    assert CLAVE_RESEND not in repr(correo)


def test_si_el_correo_falla_la_artista_ve_un_mensaje_claro(tmp_path):
    class CorreoCaido(OutboxMailer):
        def send(self, email):
            raise MailerError("Resend respondió 500")

    ajustes = settings_from_env({"GENEVIEVE_BASE_URL": "https://testserver",
                                 "GENEVIEVE_DATABASE_URL": f"sqlite:///{tmp_path / 'g.db'}",
                                 "GENEVIEVE_DATA_ROOT": str(tmp_path / "cuentas")})
    ajustes.mailer = CorreoCaido()
    respuesta = _cliente(create_app(ajustes)).post("/entrar/correo", data={"email": "a@ejemplo.mx", "next": "/"})
    assert respuesta.status_code == 503 and "No pudimos enviar el correo" in respuesta.text


# --- Modo producción estricto -----------------------------------------------------


def test_local_usa_el_buzon_de_prueba():
    ajustes = settings_from_env({})
    assert isinstance(ajustes.mailer, OutboxMailer) and ajustes.mailer.echo


def test_produccion_completa_arranca_con_resend():
    ajustes = settings_from_env(_entorno_produccion())
    assert isinstance(ajustes.mailer, ResendMailer)
    assert production_problems(ajustes) == []


@pytest.mark.parametrize("cambio, motivo", [
    ({"GENEVIEVE_BASE_URL": "http://genevieve.ejemplo.mx"}, "https://"),
    ({"GENEVIEVE_SECRET_KEY": None}, "GENEVIEVE_SECRET_KEY"),
    ({"GENEVIEVE_SECRET_KEY": "no-es-fernet"}, "GENEVIEVE_SECRET_KEY"),
    ({"RESEND_API_KEY": None}, "RESEND_API_KEY"),
    ({"GENEVIEVE_MAIL_FROM": None}, "GENEVIEVE_MAIL_FROM"),
    ({"GENEVIEVE_PRIVACY_CONTACT": None}, "GENEVIEVE_PRIVACY_CONTACT"),
])
def test_produccion_incompleta_no_arranca(cambio, motivo):
    entorno = _entorno_produccion(**cambio)
    problemas = production_problems(settings_from_env(entorno))
    assert any(motivo in p for p in problemas), problemas
    # Los mensajes nombran la variable, nunca su valor.
    for valor in (entorno.get("GENEVIEVE_SECRET_KEY"), entorno.get("RESEND_API_KEY")):
        if valor:
            assert not any(valor in p for p in problemas)


# --- La base en el servidor --------------------------------------------------------


def test_sqlite_en_modo_wal(tmp_path):
    motor = open_database(f"sqlite:///{tmp_path / 'g.db'}")
    with motor.connect() as conexion:
        assert conexion.execute(text("PRAGMA journal_mode")).scalar() == "wal"
        assert conexion.execute(text("PRAGMA busy_timeout")).scalar() == 5000


def test_las_migraciones_crean_exactamente_las_tablas_de_los_modelos(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'migrada.db'}"
    monkeypatch.setenv("GENEVIEVE_DATABASE_URL", url)
    command.upgrade(Config(str(RAIZ / "alembic.ini")), "head")
    motor = create_engine(url)
    # Las mismas tablas que crearía la app...
    from genevieve import web  # noqa: F401  (registra todas las tablas en Base.metadata)
    from genevieve.privacy import LEGACY_CELL_TABLES
    # ...más las dos que pasaron a las celdas (Paso 45): siguen en la base de la
    # recepción como respaldo para volver atrás, hasta que una migración las quite.
    tablas = set(inspect(motor).get_table_names()) - {"alembic_version"}
    assert tablas == set(Base.metadata.tables) | set(LEGACY_CELL_TABLES)
    # ...y ninguna diferencia de columnas: si alguien cambia un modelo sin migración, falla aquí.
    with motor.connect() as conexion:
        diferencias = compare_metadata(MigrationContext.configure(conexion), Base.metadata)
    sobrantes = {d[1].name for d in diferencias if d[0] == "remove_table"}
    assert sobrantes == set(LEGACY_CELL_TABLES)
    # Los índices de esas tablas también "sobran"; cualquier OTRA diferencia es un error.
    otras = [d for d in diferencias if d[0] not in ("remove_table", "remove_index")]
    assert otras == []


def test_las_migraciones_de_celda_coinciden_con_sus_modelos(tmp_path):
    from alembic.script import ScriptDirectory

    from genevieve import cell_migration, cells
    base = tmp_path / "cell.db"
    cell_migration.upgrade_cell(base)
    motor = create_engine(f"sqlite:///{base}")
    assert set(inspect(motor).get_table_names()) - {"alembic_version"} == {"jobs", "incoming_uploads"}
    with motor.connect() as conexion:
        assert compare_metadata(MigrationContext.configure(conexion), cells.CellBase.metadata) == []
    # Una base de celda creada por la app (create_all) queda marcada con la última migración.
    cabeza = ScriptDirectory.from_config(cell_migration.cell_alembic_config(base)).get_current_head()
    assert cells.CELL_SCHEMA_HEAD == cabeza


# --- Copias de seguridad -----------------------------------------------------------


def test_copia_coherente_de_la_base(tmp_path):
    origen = tmp_path / "g.db"
    con = sqlite3.connect(origen)
    con.execute("CREATE TABLE t (x)")
    con.execute("INSERT INTO t VALUES (42)")
    con.commit()
    # La base sigue abierta (como en el servidor) mientras se copia.
    copia = backup.snapshot(f"sqlite:///{origen}", tmp_path / "copias")
    con.close()
    assert sqlite3.connect(copia).execute("SELECT x FROM t").fetchone() == (42,)
    assert copia.stat().st_mode & 0o777 == 0o600
    assert not (tmp_path / "copias" / "genevieve.db.parcial").exists()


def test_copia_falla_con_claridad(tmp_path):
    with pytest.raises(backup.BackupError, match="no existe"):
        backup.snapshot(f"sqlite:///{tmp_path / 'nada.db'}", tmp_path)
    with pytest.raises(backup.BackupError, match="solo aplica a SQLite"):
        backup.snapshot("postgresql://servidor/genevieve", tmp_path)


# --- Archivos del servidor ---------------------------------------------------------


def _leer(nombre):
    return (RAIZ / nombre).read_text(encoding="utf-8")


def _servicio(compose, nombre):
    """El bloque de un servicio en docker-compose.yml (hasta el siguiente servicio)."""
    return re.search(rf"\n  {nombre}:\n(.*?)(?=\n  \w[\w-]*:\n|\nvolumes:)", compose, re.S).group(1)


def test_solo_caddy_se_expone_a_internet():
    compose = _leer("docker-compose.yml")
    for nombre in ("migrate", "web", "worker"):
        assert "ports:" not in _servicio(compose, nombre), nombre
    assert "ports:" not in compose.split("services:")[0]  # el ancla común tampoco
    caddy = _servicio(compose, "caddy")
    assert re.findall(r'"(\d+):\d+"', caddy) == ["80", "443"]


def test_la_app_solo_cree_la_ip_que_manda_caddy():
    compose = _leer("docker-compose.yml")
    confiable = re.search(r"GENEVIEVE_TRUSTED_PROXY: (\S+)", compose).group(1)
    assert re.search(r"ipv4_address: (\S+)", _servicio(compose, "caddy")).group(1) == confiable


def test_los_secretos_no_llegan_a_quien_no_los_necesita():
    compose = _leer("docker-compose.yml")
    # Caddy no recibe el .env completo; las copias usan su propio archivo.
    assert "env_file" not in _servicio(compose, "caddy")
    assert "env_file: .env.backup" in _servicio(compose, "backup")
    assert "RESTIC" not in _leer(".env.example")


def test_caddy_limita_el_tamano_como_la_app():
    limite = re.search(r"max_size (\d+)MB", _leer("deploy/Caddyfile")).group(1)
    assert int(limite) * uploads.MB == uploads.MAX_REQUEST_BYTES


def test_la_imagen_no_lleva_secretos_ni_datos_y_no_corre_como_root():
    ignorados = _leer(".dockerignore").split()
    for patron in (".env", "data/private/", ".git/", "auth.json", "*.key", "*.pem"):
        assert patron in ignorados, patron
    dockerfile = _leer("Dockerfile")
    assert re.search(r"^USER genevieve$", dockerfile, re.M)
    # FFmpeg de Debian (redistribuible), no el "nonfree" de imageio-ffmpeg.
    assert "IMAGEIO_FFMPEG_EXE=/usr/bin/ffmpeg" in dockerfile and "apt-get install" in dockerfile
    # Debian 13: FFmpeg 7.1, la versión con la que se prueba (con la 5.1 falla la mezcla de música).
    assert "FROM python:3.11-slim-trixie" in dockerfile


def test_las_copias_cumplen_los_30_dias_del_aviso():
    respaldo = _servicio(_leer("docker-compose.yml"), "backup")
    assert "--keep-within 30d --prune" in respaldo
    # La base viva no se copia a medias: va la copia coherente de genevieve.backup.
    assert "--exclude /data/genevieve.db" in respaldo
    assert "python -m genevieve.backup" in _leer("deploy/backup.sh")
