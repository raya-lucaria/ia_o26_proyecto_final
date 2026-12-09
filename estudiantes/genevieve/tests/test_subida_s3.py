"""Pruebas de la subida directa a S3 en pedazos (src/genevieve/s3_uploads.py, Paso 44).

Dos S3 de mentira:
    - S3Falso (aquí abajo): un S3 en memoria que, como el real, RECHAZA un pedazo
      cuya huella sha256 no coincide y recuerda la huella de cada pedazo. Sirve
      para probar todo el camino: navegador → S3 → web → worker → biblioteca.
    - moto: simula la API real de S3 para probar la clase S3Store (las llamadas
      de boto3, la dirección de los permisos firmados). moto no comprueba
      huellas; por eso la integridad se prueba con S3Falso.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_subida_s3.py
"""

import base64
import hashlib
import io
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, quote, urlsplit

import pytest
from cryptography.fernet import Fernet
from PIL import Image, PngImagePlugin

from genevieve import cells, s3_uploads, uploads, worker
from genevieve.mailer import OutboxMailer
from genevieve.media import load_catalog
from genevieve.web import Settings, create_app, security_headers, settings_from_env
from genevieve.workspace import workspace_for

from test_edits import _video
from test_web import BASE, GoogleFalso, OpenRouterFalso, _cliente, _csrf, _entrar

BUCKET = "genevieve-material-prueba"
ORIGEN = f"https://{BUCKET}.s3.us-east-2.amazonaws.com"


# --- Un S3 en memoria -------------------------------------------------------


class S3Falso:
    """Lo mismo que S3Store, en memoria. Comprueba huellas como el S3 real."""

    origin = ORIGEN

    def __init__(self):
        self.abiertas = {}   # upload_id -> {"key": ..., "parts": {n: (bytes, huella)}}
        self.objetos = {}    # key -> bytes
        self.abortadas, self.borradas = [], []
        self.falla_al_bajar = False

    def start(self, key):
        upload_id = f"U{len(self.abiertas) + 1}"
        self.abiertas[upload_id] = {"key": key, "parts": {}}
        return upload_id

    def sign_part(self, key, upload_id, number, checksum):
        return f"{ORIGEN}/{key}?uploadId={upload_id}&partNumber={number}&huella={quote(checksum, safe='')}"

    def put(self, url, data, huella):
        """Lo que hace el navegador con un permiso firmado. Devuelve el código HTTP."""
        consulta = parse_qs(urlsplit(url).query)
        if huella != consulta["huella"][0]:
            return 403   # la huella va en la firma: otra huella no vale
        if base64.b64encode(hashlib.sha256(data).digest()).decode() != huella:
            return 400   # S3 recalcula la huella y rechaza bytes que no coinciden
        self.abiertas[consulta["uploadId"][0]]["parts"][int(consulta["partNumber"][0])] = (data, huella)
        return 200

    def parts(self, key, upload_id):
        partes = self.abiertas[upload_id]["parts"]
        return [s3_uploads.Part(n, len(d), f'"{n}"', h) for n, (d, h) in sorted(partes.items())]

    def complete(self, key, upload_id, parts):
        partes = self.abiertas.pop(upload_id)["parts"]
        self.objetos[key] = b"".join(partes[p.number][0] for p in parts)

    def abort(self, key, upload_id):
        self.abiertas.pop(upload_id, None)
        self.abortadas.append(key)

    def size(self, key):
        if key not in self.objetos:
            raise s3_uploads.StorageError("S3 head_object: NoSuchKey")
        return len(self.objetos[key])

    def open(self, key):
        if self.falla_al_bajar:
            raise s3_uploads.StorageError("S3 get_object: ClientError")
        return io.BytesIO(self.objetos[key])

    def delete(self, key):
        self.objetos.pop(key, None)
        self.borradas.append(key)


def _huella(datos: bytes) -> str:
    return base64.b64encode(hashlib.sha256(datos).digest()).decode()


def _jpeg(size=(400, 300), ruido=False) -> bytes:
    imagen = Image.effect_noise(size, 80).convert("RGB") if ruido else Image.new("RGB", size, (90, 110, 140))
    buffer = io.BytesIO()
    imagen.save(buffer, "JPEG", quality=95)
    return buffer.getvalue()


@pytest.fixture
def s3():
    return S3Falso()


@pytest.fixture
def app(tmp_path, s3):
    return create_app(Settings(base_url=BASE, database_url=f"sqlite:///{tmp_path / 'g.db'}",
                               data_root=tmp_path / "accounts", master_key=Fernet.generate_key().decode(),
                               google=GoogleFalso(), openrouter=OpenRouterFalso(), mailer=OutboxMailer(),
                               material_store=s3))


@pytest.fixture
def artista(app):
    cliente = _cliente(app)
    _entrar(cliente)
    artist_id = re.search(r"ART-[0-9a-f]{12}", cliente.get("/").text).group(0)
    return cliente, artist_id, workspace_for(artist_id, app.state.settings.data_root)


def _iniciar(cliente, nombre, tamano, csrf=None):
    return cliente.post("/material/s3/iniciar", json={"csrf_token": csrf if csrf is not None else _csrf(cliente),
                                                      "name": nombre, "size": tamano})


def _subir_por_s3(cliente, s3, nombre, datos, completar=True):
    """Lo que hace app.js: iniciar, firmar y subir cada pedazo, completar."""
    csrf = _csrf(cliente)
    inicio = _iniciar(cliente, nombre, len(datos), csrf)
    assert inicio.status_code == 200, inicio.text
    info = inicio.json()
    for numero in range(1, info["parts"] + 1):
        pedazo = datos[(numero - 1) * info["part_size"]: numero * info["part_size"]]
        firma = cliente.post(f"/material/s3/{info['id']}/parte",
                             json={"csrf_token": csrf, "number": numero, "checksum": _huella(pedazo)})
        assert firma.status_code == 200, firma.text
        assert s3.put(firma.json()["url"], pedazo, _huella(pedazo)) == 200
    if completar:
        fin = cliente.post(f"/material/s3/{info['id']}/completar", json={"csrf_token": csrf})
        assert fin.status_code == 200, fin.text
    return info


def _trabajar(app, s3):
    return worker.run_incoming(app.state.engine, s3, app.state.settings.data_root)


# --- Configuración, CSP y página --------------------------------------------


def test_sin_bucket_no_hay_subida_directa(tmp_path):
    assert settings_from_env({"GENEVIEVE_BASE_URL": BASE}).material_store is None
    assert "connect-src" not in security_headers()["Content-Security-Policy"]


def test_bucket_desde_el_entorno():
    store = settings_from_env({"GENEVIEVE_S3_MATERIAL_BUCKET": BUCKET}).material_store
    assert store.origin == ORIGEN and store.config.region == "us-east-2"
    with pytest.raises(SystemExit):
        settings_from_env({"GENEVIEVE_S3_MATERIAL_BUCKET": "Nombre Malo"})


def test_la_csp_permite_solo_el_bucket(artista):
    cliente, _, _ = artista
    csp = cliente.get("/material").headers["content-security-policy"]
    assert f"connect-src 'self' {ORIGEN}" in csp
    assert "default-src 'self'" in csp


def test_la_biblioteca_activa_la_subida_directa(artista):
    cliente, _, _ = artista
    assert 'data-s3="1"' in cliente.get("/material").text


def test_sin_bucket_la_biblioteca_usa_la_subida_normal(tmp_path):
    app = create_app(Settings(base_url=BASE, database_url=f"sqlite:///{tmp_path / 'g.db'}",
                              data_root=tmp_path / "accounts", google=GoogleFalso(),
                              openrouter=OpenRouterFalso(), mailer=OutboxMailer()))
    cliente = _cliente(app)
    _entrar(cliente)
    assert "data-s3" not in cliente.get("/material").text
    assert cliente.post("/material/s3/iniciar", json={"csrf_token": _csrf(cliente), "name": "a.jpg",
                                                      "size": 10}).status_code == 404


# --- Iniciar: se revisa ANTES de que viaje un byte ---------------------------


def test_iniciar_pide_sesion_csrf_y_consentimiento(app, s3):
    cliente = _cliente(app)
    assert cliente.post("/material/s3/iniciar", json={"name": "a.jpg", "size": 10}).status_code == 401
    _entrar(cliente, consentir=False)
    respuesta = _iniciar(cliente, "a.jpg", 10)
    assert respuesta.status_code == 403 and respuesta.json()["redirect"].startswith("/consentimiento")
    _entrar(cliente)
    assert _iniciar(cliente, "a.jpg", 10, csrf="otro").status_code == 403
    assert not s3.abiertas


def test_iniciar_desde_otro_sitio_se_rechaza(artista):
    cliente, _, _ = artista
    respuesta = cliente.post("/material/s3/iniciar", headers={"origin": "https://otro.sitio"},
                             json={"csrf_token": _csrf(cliente), "name": "a.jpg", "size": 10})
    assert respuesta.status_code == 403


@pytest.mark.parametrize("nombre, tamano, motivo", [
    ("foto.heic", 1000, "HEIC"),
    ("notas.txt", 1000, "formato no aceptado"),
    ("foto.jpg", 0, "vacío"),
    ("video.mp4", 501 * uploads.MB, "500 MB"),
])
def test_iniciar_rechaza_lo_que_no_podria_entrar(artista, s3, nombre, tamano, motivo):
    cliente, _, _ = artista
    respuesta = _iniciar(cliente, nombre, tamano)
    assert respuesta.status_code == 400 and motivo in respuesta.json()["error"]
    assert not s3.abiertas


def test_el_cupo_cuenta_lo_que_viene_en_camino(artista, s3, monkeypatch):
    cliente, _, _ = artista
    monkeypatch.setattr(uploads, "STORAGE_QUOTA_BYTES", 15 * uploads.MB)
    assert _iniciar(cliente, "a.mp4", 10 * uploads.MB).status_code == 200
    # Lo primero todavía no llega al disco, pero ya cuenta: 10 + 10 > 15.
    respuesta = _iniciar(cliente, "b.mp4", 10 * uploads.MB)
    assert respuesta.status_code == 400 and "espacio" in respuesta.json()["error"]


def test_maximo_de_archivos_en_camino(artista, monkeypatch):
    cliente, _, _ = artista
    monkeypatch.setattr(s3_uploads, "MAX_IN_FLIGHT", 2)
    assert _iniciar(cliente, "a.jpg", 10).status_code == 200
    assert _iniciar(cliente, "b.jpg", 10).status_code == 200
    assert "en camino" in _iniciar(cliente, "c.jpg", 10).json()["error"]


def test_la_llave_es_aleatoria_y_no_lleva_el_nombre(artista, s3):
    cliente, artist_id, _ = artista
    _iniciar(cliente, "mi concierto secreto.mp4", 1000)
    llave = next(iter(s3.abiertas.values()))["key"]
    assert re.fullmatch(rf"entrantes/{artist_id}/[0-9a-f]{{32}}", llave)


# --- Firmar pedazos -----------------------------------------------------------


def test_firmar_valida_numero_y_huella(artista):
    cliente, _, _ = artista
    csrf = _csrf(cliente)
    info = _iniciar(cliente, "a.jpg", 1000, csrf).json()
    firmar = lambda **datos: cliente.post(f"/material/s3/{info['id']}/parte", json={"csrf_token": csrf, **datos})
    assert firmar(number=2, checksum=_huella(b"x")).status_code == 400      # solo hay 1 pedazo
    assert firmar(number=0, checksum=_huella(b"x")).status_code == 400
    assert firmar(number=1, checksum="no-es-base64").status_code == 400
    assert firmar(number=1, checksum=_huella(b"x"), csrf_token="otro").status_code == 403
    assert "url" in firmar(number=1, checksum=_huella(b"x")).json()


def test_otra_artista_no_toca_mi_subida(app, artista):
    cliente, _, _ = artista
    info = _iniciar(cliente, "a.jpg", 1000).json()
    otra = _cliente(app)
    _entrar(otra, "b@ejemplo.mx")
    csrf = _csrf(otra)
    for paso, datos in (("parte", {"number": 1, "checksum": _huella(b"x")}), ("completar", {}), ("cancelar", {})):
        respuesta = otra.post(f"/material/s3/{info['id']}/{paso}", json={"csrf_token": csrf, **datos})
        assert respuesta.status_code == 400 and "no existe" in respuesta.json()["error"]


def test_una_subida_vencida_ya_no_se_firma(app, artista):
    cliente, artist_id, _ = artista
    info = _iniciar(cliente, "a.jpg", 1000).json()
    manana = datetime.now(timezone.utc) + timedelta(days=2)
    with pytest.raises(s3_uploads.IncomingError, match="venció"):
        s3_uploads.sign_part(_celda(app, artist_id), app.state.settings.material_store, artist_id, info["id"], 1,
                             _huella(b"x"), now=manana)
    assert s3_uploads.expire_stale(_celda(app, artist_id), manana) == 1


def test_s3_rechaza_un_pedazo_con_otra_huella(artista, s3):
    cliente, _, _ = artista
    csrf = _csrf(cliente)
    info = _iniciar(cliente, "a.jpg", 5, csrf).json()
    url = cliente.post(f"/material/s3/{info['id']}/parte",
                       json={"csrf_token": csrf, "number": 1, "checksum": _huella(b"12345")}).json()["url"]
    assert s3.put(url, b"54321", _huella(b"12345")) == 400
    assert s3.put(url, b"54321", _huella(b"54321")) == 403


# --- Completar ------------------------------------------------------------------


def test_completar_sin_todos_los_pedazos_se_descarta(artista, s3):
    cliente, _, _ = artista
    csrf = _csrf(cliente)
    info = _iniciar(cliente, "a.jpg", 1000, csrf).json()
    respuesta = cliente.post(f"/material/s3/{info['id']}/completar", json={"csrf_token": csrf})
    assert respuesta.status_code == 400 and "faltan pedazos" in respuesta.json()["error"]
    assert s3.abortadas and not s3.objetos
    assert "faltan pedazos" in cliente.get("/material").text


def test_completar_con_otro_tamano_se_descarta(artista, s3):
    cliente, _, _ = artista
    datos = _jpeg()
    csrf = _csrf(cliente)
    info = _iniciar(cliente, "a.jpg", len(datos) + 10, csrf).json()   # anuncia 10 bytes de más
    url = cliente.post(f"/material/s3/{info['id']}/parte",
                       json={"csrf_token": csrf, "number": 1, "checksum": _huella(datos)}).json()["url"]
    s3.put(url, datos, _huella(datos))
    respuesta = cliente.post(f"/material/s3/{info['id']}/completar", json={"csrf_token": csrf})
    assert "no coincide" in respuesta.json()["error"] and not s3.objetos


def test_completar_dos_veces_encola_una(artista, s3):
    cliente, _, _ = artista
    info = _subir_por_s3(cliente, s3, "a.jpg", _jpeg())
    otra_vez = cliente.post(f"/material/s3/{info['id']}/completar", json={"csrf_token": _csrf(cliente)})
    assert otra_vez.status_code == 400


def test_cancelar(artista, s3):
    cliente, _, _ = artista
    info = _subir_por_s3(cliente, s3, "a.jpg", _jpeg(), completar=False)
    respuesta = cliente.post(f"/material/s3/{info['id']}/cancelar", json={"csrf_token": _csrf(cliente)})
    assert respuesta.status_code == 200 and s3.abortadas and not s3.abiertas


# --- De punta a punta: navegador → S3 → worker → biblioteca ------------------------


def test_de_punta_a_punta_una_foto(app, artista, s3):
    cliente, artist_id, workspace = artista
    datos = _jpeg()
    _subir_por_s3(cliente, s3, "atardecer.jpg", datos)
    pagina = cliente.get("/material").text
    assert "Guardando en tu biblioteca: atardecer.jpg" in pagina and "data-esperando-subidas" in pagina
    assert cliente.get("/material/s3/estado").json() == {"waiting": True}

    terminada = _trabajar(app, s3)
    assert terminada.status == s3_uploads.DONE
    assert terminada.sha256 == hashlib.sha256(datos).hexdigest()
    assert [m.original_name for m in load_catalog(workspace.media_dir)] == ["atardecer.jpg"]
    # Ya no está en la zona de llegada, ni hay temporales en el disco.
    assert not s3.objetos and s3.borradas
    assert not list((workspace.root / "uploads").iterdir())
    # El aviso aparece UNA vez.
    assert "Listo: atardecer.jpg" in cliente.get("/material").text
    assert "Listo: atardecer.jpg" not in cliente.get("/material").text
    assert cliente.get("/material/s3/estado").json() == {"waiting": False}


def test_de_punta_a_punta_un_video_en_varios_pedazos(app, artista, s3, tmp_path, monkeypatch):
    cliente, _, workspace = artista
    datos = _video(tmp_path / "ensayo.mp4", seconds=2).read_bytes()
    monkeypatch.setattr(s3_uploads, "PART_SIZE", max(1024, len(datos) // 4))
    info = _subir_por_s3(cliente, s3, "ensayo.mp4", datos)
    assert info["parts"] >= 4
    assert _trabajar(app, s3).status == s3_uploads.DONE
    (pieza,) = load_catalog(workspace.media_dir)
    assert pieza.kind == "video" and pieza.original_name == "ensayo.mp4"


def test_el_worker_rechaza_un_archivo_danado(app, artista, s3):
    cliente, _, workspace = artista
    _subir_por_s3(cliente, s3, "a.jpg", _jpeg())
    llave = next(iter(s3.objetos))
    original = s3.objetos[llave]
    s3.objetos[llave] = original[:-1] + bytes([original[-1] ^ 1])   # un bit cambiado, mismo tamaño
    terminada = _trabajar(app, s3)
    assert terminada.status == s3_uploads.REJECTED and "dañado" in terminada.message
    assert not load_catalog(workspace.media_dir) and not s3.objetos
    assert "dañado" in cliente.get("/material").text


def test_el_worker_rechaza_otro_tamano(app, artista, s3):
    cliente, _, _ = artista
    _subir_por_s3(cliente, s3, "a.jpg", _jpeg())
    llave = next(iter(s3.objetos))
    s3.objetos[llave] += b"extra"
    assert "no coincide" in _trabajar(app, s3).message


def test_el_worker_vuelve_a_revisar_el_cupo(app, artista, s3, monkeypatch):
    cliente, _, workspace = artista
    _subir_por_s3(cliente, s3, "a.jpg", _jpeg())
    monkeypatch.setattr(uploads, "STORAGE_QUOTA_BYTES", 1)   # se llenó mientras viajaba
    terminada = _trabajar(app, s3)
    assert terminada.status == s3_uploads.REJECTED and "espacio" in terminada.message
    assert not load_catalog(workspace.media_dir) and not s3.objetos


def test_el_worker_rechaza_lo_que_declara_ia(app, artista, s3):
    cliente, _, workspace = artista
    datos = PngImagePlugin.PngInfo()
    datos.add_text("XMP", "<Iptc4xmpExt:DigitalSourceType>http://cv.iptc.org/newscodes/digitalsourcetype/"
                          "trainedAlgorithmicMedia</Iptc4xmpExt:DigitalSourceType>")
    buffer = io.BytesIO()
    Image.new("RGB", (60, 60), "red").save(buffer, "PNG", pnginfo=datos)
    _subir_por_s3(cliente, s3, "ia.png", buffer.getvalue())
    terminada = _trabajar(app, s3)
    assert terminada.status == s3_uploads.REJECTED and "IA" in terminada.message
    assert not load_catalog(workspace.media_dir)


def test_el_worker_rechaza_lo_que_no_es_lo_que_dice(app, artista, s3):
    cliente, _, workspace = artista
    _subir_por_s3(cliente, s3, "foto.jpg", b"esto es texto, no una foto")
    terminada = _trabajar(app, s3)
    assert terminada.status == s3_uploads.REJECTED and "no se pudo leer" in terminada.message


def test_si_s3_falla_al_bajar_se_avisa_y_se_borra(app, artista, s3):
    cliente, _, _ = artista
    _subir_por_s3(cliente, s3, "a.jpg", _jpeg())
    s3.falla_al_bajar = True
    terminada = _trabajar(app, s3)
    assert terminada.status == s3_uploads.REJECTED and "no se pudo traer" in terminada.message
    assert not s3.objetos


def test_sin_nada_en_cola_el_worker_no_hace_nada(app, s3):
    assert _trabajar(app, s3) is None


def test_una_subida_colgada_vuelve_a_la_cola(app, artista, s3):
    cliente, artist_id, _ = artista
    _subir_por_s3(cliente, s3, "a.jpg", _jpeg())
    engine = _celda(app, artist_id)
    assert s3_uploads.claim_next(engine).status == s3_uploads.PROCESSING
    assert s3_uploads.recover(engine) == 0   # recién empezada: no está colgada
    assert s3_uploads.recover(engine, datetime.now(timezone.utc) + timedelta(hours=2)) == 1
    assert _trabajar(app, s3).status == s3_uploads.DONE


def test_borrar_la_cuenta_descarta_lo_que_va_en_camino(app, artista, s3):
    cliente, artist_id, _ = artista
    _subir_por_s3(cliente, s3, "a.jpg", _jpeg())                    # en cola, ya en S3
    _subir_por_s3(cliente, s3, "b.jpg", _jpeg(), completar=False)   # todavía subiendo
    respuesta = cliente.post("/cuenta/borrar", data={"csrf_token": _csrf(cliente), "confirm": "BORRAR"})
    assert respuesta.status_code == 303
    assert not s3.objetos and not s3.abiertas
    # Sus subidas vivían en la base de su celda (Paso 45): se fue con su carpeta.
    carpeta = app.state.settings.data_root / artist_id
    assert not carpeta.exists()
    with pytest.raises(cells.CellError):
        cells.cell_for(artist_id, app.state.settings.data_root)


def _celda(app, artist_id):
    """La base de la celda de una artista (Paso 45: ahí viven sus trabajos y subidas)."""
    return cells.cell_for(artist_id, app.state.settings.data_root).engine


def test_la_verificacion_de_huellas_por_pedazos():
    datos = bytes(range(256)) * 100
    lector = s3_uploads._PartHasher(io.BytesIO(datos), 1000)
    while lector.read(333):
        pass
    esperado = [_huella(datos[i:i + 1000]) for i in range(0, len(datos), 1000)]
    assert lector.finish() == esperado
    assert lector.whole.hexdigest() == hashlib.sha256(datos).hexdigest()


# --- La clase real S3Store, contra moto ------------------------------------------


@pytest.fixture
def moto_s3(monkeypatch):
    moto = pytest.importorskip("moto")
    for nombre in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"):
        monkeypatch.setenv(nombre, "prueba")
    monkeypatch.delenv("AWS_PROFILE", raising=False)
    with moto.mock_aws():
        store = s3_uploads.S3Store(s3_uploads.S3Config(BUCKET))
        store.client.create_bucket(Bucket=BUCKET, CreateBucketConfiguration={"LocationConstraint": "us-east-2"})
        yield store


def test_s3store_contra_moto(moto_s3):
    store = moto_s3
    llave = "entrantes/ART-000000000000/abc"
    upload_id = store.start(llave)
    pedazos = [b"a" * (5 * 1024 * 1024), b"b" * 100]
    # El permiso firmado va a la dirección regional del bucket y firma la huella.
    url = store.sign_part(llave, upload_id, 1, _huella(pedazos[0]))
    assert url.startswith(f"{ORIGEN}/{llave}?")
    consulta = parse_qs(urlsplit(url).query)
    assert "x-amz-checksum-sha256" in consulta["X-Amz-SignedHeaders"][0]
    assert consulta["X-Amz-Expires"] == [str(s3_uploads.SIGN_SECONDS)]
    for numero, pedazo in enumerate(pedazos, 1):
        store.client.upload_part(Bucket=BUCKET, Key=llave, UploadId=upload_id, PartNumber=numero, Body=pedazo)
    partes = store.parts(llave, upload_id)
    assert [(p.number, p.size) for p in partes] == [(1, len(pedazos[0])), (2, 100)]
    store.complete(llave, upload_id, [s3_uploads.Part(p.number, p.size, p.etag, None) for p in partes])
    assert store.size(llave) == len(pedazos[0]) + 100
    assert store.open(llave).read() == b"".join(pedazos)
    store.delete(llave)
    with pytest.raises(s3_uploads.StorageError):
        store.size(llave)


def test_s3store_abortar_contra_moto(moto_s3):
    upload_id = moto_s3.start("entrantes/ART-000000000000/x")
    moto_s3.abort("entrantes/ART-000000000000/x", upload_id)
    with pytest.raises(s3_uploads.StorageError):
        moto_s3.parts("entrantes/ART-000000000000/x", upload_id)
