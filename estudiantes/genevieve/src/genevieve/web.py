"""Aplicación web de Genevieve (Día 7): entrar, salir y conectar OpenRouter.

Es el backend de la futura PWA. Hoy tiene páginas mínimas, sin diseño
(el diseño llega el Día 10), para probar el flujo de seguridad.

Rutas:
    GET  /                              inicio (pide sesión)
    GET  /idioma/{es,en}?next=…         cambiar el idioma de la página y volver a ella
    GET  /entrar                        formulario para entrar
    POST /entrar/correo                 manda el enlace por correo
    GET  /entrar/enlace?t=…             página con el botón "Entrar" (NO gasta el enlace)
    POST /entrar/enlace                 usa el enlace y abre la sesión
    GET  /entrar/google                 va a Google
    GET  /entrar/google/vuelta          vuelve de Google
    POST /salir                         cierra la sesión
    GET  /perfil                        perfil guiado (crear o ver y ampliar)          [Día 8]
    POST /perfil/crear | /perfil/objetivo | /perfil/limite | /perfil/proyecto
    GET  /material                      biblioteca y formulario de subida              [Día 8]
    POST /material                      subir fotos, videos o música
    POST /material/{id}/ficha           vincular a una ficha existente o crear una nueva
    GET  /material/{id}/miniatura       miniatura (solo del material propio)
    GET  /trabajos                      pedir un trabajo a Genevieve y ver los anteriores [Día 9]
    POST /trabajos                      ponerlo en la cola (lo ejecuta worker.py)
    GET  /trabajos/{id}                 estado y propuestas GUARDADAS de un trabajo
    POST /trabajos/{id}/seguir          seguir la conversación (un trabajo nuevo en el mismo hilo)
    POST /preferencias/…                memoria de preferencias: activar, agregar, confirmar, borrar
    POST /trabajos/{id}/cancelar        cancelar mientras está en cola
    GET  /calendario                    propuestas pendientes por día                  [Día 10]
    GET  /propuestas/{id}               la propuesta guardada, con su versión editada
    GET  /editado/{id}                  el archivo editado (foto o video, con rangos para iPhone)
    GET  /editado/{id}/miniatura        su miniatura
    GET  /sw.js, /static/…              PWA: service worker, manifiesto, íconos y estilos
    GET  /tema.css                      colores de los temas y acentos (design_tokens.py)
    GET  /ajustes, POST /ajustes        tema (claro, oscuro, como el teléfono) y color de acento
    POST /propuestas/{id}/cambios       pedir a Genevieve cambios sobre una propuesta
    POST /propuestas/{id}/aprobar | /rechazar | /editar   la artista decide        [Día 11]
    GET  /consentimiento, POST          aceptar aviso, términos y edad mínima antes de subir o pedir
    GET  /cuenta/exportar               ZIP con todos sus datos
    GET  /cuenta/borrar, POST           borrar su cuenta (definitivo)
    GET  /privacidad /terminos /cookies /pagos /licencias /legal /borrar-mis-datos
                                        páginas legales, públicas
    GET  /conectar/openrouter           va a OpenRouter (pide sesión)
    GET  /conectar/openrouter/vuelta    vuelve de OpenRouter y guarda la clave cifrada
    POST /desconectar/openrouter        borra la clave

Protecciones de esta capa (las de los datos están en auth.py y key_store.py):
    - Cookie de sesión "__Host-": solo HTTPS, solo este sitio, sin acceso
      desde JavaScript (HttpOnly) y sin viajar a otros sitios (SameSite=Lax).
    - Toda petición que cambia algo (POST) debe venir de esta misma
      dirección (cabecera Origin o Referer). Así otra página no puede
      mandar formularios en nombre de la artista.
    - Además, los formularios con sesión llevan un token contra CSRF.
    - Tras entrar, solo se redirige a rutas internas (safe_next).
    - Al volver de Google u OpenRouter, el "state" debe coincidir con el
      de la cookie del MISMO navegador que empezó (contra CSRF de OAuth).
    - Cabeceras de seguridad en todas las respuestas (CSP, sin iframes...).
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# hmac.compare_digest: comparar secretos en tiempo constante.
import functools
import base64
import hashlib
import hmac
import json

# re: comprobar la forma de los ids que llegan en las direcciones.
import re

# date: "hoy", para el calendario.
from datetime import date, datetime

# logging: registrar fallos del servidor (sin datos de las artistas).
import logging

# mimetypes: el tipo de cada archivo estático. La imagen de Docker no sabe que .woff2 es una
# fuente y la mandaba como application/octet-stream; con nosniff, Safari puede negarse a usarla
# y dibujar todo con las letras del sistema (Paso 37).
import mimetypes

mimetypes.add_type("font/woff2", ".woff2")

# os: leer la configuración del entorno. secrets: el nonce de Google.
import os
import secrets

# dataclass: la configuración. field: ocultar la clave maestra en repr().
from dataclasses import dataclass, field

# Path representa una ruta de archivo.
from pathlib import Path

# quote: poner "next" dentro de una dirección. urlsplit: revisar direcciones.
from urllib.parse import quote, urlsplit

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response, StreamingResponse
from starlette.concurrency import run_in_threadpool
# BaseModel: la forma de los pedidos JSON de la subida por S3 (Paso 44).
from pydantic import BaseModel
# httpx: la recepción reenvía a las celdas y hace de intermediaria del modelo (Paso 46).
import httpx

# BackgroundTask: borrar el ZIP exportado después de enviarlo.
from starlette.background import BackgroundTask
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from markupsafe import Markup

# pass_context: una función de plantilla que puede leer la petición (para saber el idioma).
from jinja2 import pass_context

# auth y key_store se importan ANTES de open_database(): así sus tablas
# quedan registradas y se crean junto con la de artistas.
from genevieve import auth, instagram, key_store, self_improve, tuning, waitlist, web_sources
from genevieve import (activity, calendar_view, design_tokens, i18n, jobs, learning, library, preferences, privacy,
                       preference_memory, profile_builder, review, rich_text, s3_uploads, uploads)
from genevieve.accounts import DEFAULT_DATABASE_URL, AccountError, active_cell, active_workspace, get_account, open_database
from genevieve import cell_runner
from genevieve.cell_main import Activity, CellIdentity
from genevieve.cells import cell_for
from genevieve.model_client import DEFAULT_TIMEOUT, OPENROUTER_BASE_URL
from genevieve.artist import parse_artist_profile
from genevieve.mcp_server import MEDIA_ID_PATTERN
from genevieve.media import MediaError, link_media, load_catalog
from genevieve.validation import ValidationError
from genevieve.mailer import Email, Mailer, MailerError, OutboxMailer, ResendMailer
from genevieve.oauth_providers import GoogleOIDC, GoogleProvider, OpenRouterPKCE, OpenRouterProvider, new_code_verifier
from genevieve.paths import REPO_ROOT
from genevieve.workspace import DEFAULT_DATA_ROOT, DEFAULT_SHARED_ROOT, trends_path_for, workspace_for

log = logging.getLogger("genevieve.web")

SESSION_COOKIE = "__Host-genevieve"
OAUTH_COOKIE = "__Host-genevieve-oauth"
SESSION_MAX_AGE = int(auth.SESSION_LIFETIME.total_seconds())
OAUTH_MAX_AGE = int(auth.OAUTH_STATE_LIFETIME.total_seconds())

# Métodos que no cambian nada: no necesitan la comprobación de origen.
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
# El webhook de Instagram no viene de un navegador: en vez del origen, se exige la firma de Meta.
INSTAGRAM_WEBHOOK_PATH = "/webhooks/instagram"
WEBHOOK_MAX_BYTES = 1024 * 1024

# Lista de espera (Paso 31): solicitudes por dirección IP en cada ventana de 15 minutos,
# y lo que ve quien abre un enlace sin tener todavía su lugar.
WAITLIST_PER_IP = 10
NO_PLACE_YET = ("Genevieve está abierta por ahora solo para artistas aprobadas. Tu correo todavía no tiene lugar: "
                "pide el tuyo aquí abajo y te escribo cuando esté listo.")

def security_headers(upload_origin: str | None = None) -> dict[str, str]:
    """Cabeceras de seguridad de todas las respuestas.

    upload_origin: la dirección del bucket de la zona de llegada (Paso 44). Si existe,
    connect-src permite que el navegador le mande los pedazos; a ningún otro sitio.
    """
    connect = f"; connect-src 'self' {upload_origin}" if upload_origin else ""
    return {
        # Solo se cargan recursos de este sitio; nada de scripts de terceros,
        # nadie puede meter la página en un iframe y los formularios solo van aquí.
        "Content-Security-Policy": ("default-src 'self'; img-src 'self' data:; object-src 'none'; "
                                    f"base-uri 'none'; frame-ancestors 'none'; form-action 'self'{connect}"),
        "X-Frame-Options": "DENY",
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "same-origin",
    }


SECURITY_HEADERS = security_headers()


class S3Begin(BaseModel):
    """Pedido para iniciar una subida por S3: el archivo que se va a mandar."""

    csrf_token: str = ""
    name: str = ""
    size: int = 0


class S3Sign(BaseModel):
    """Pedido de permiso para un pedazo: su número (desde 1) y su huella sha256 en base64."""

    csrf_token: str = ""
    number: int = 0
    checksum: str = ""


class S3Token(BaseModel):
    """Pedidos que solo llevan el token del formulario (completar, cancelar)."""

    csrf_token: str = ""

# Cómo se muestra cada estado de un trabajo.
JOB_STATUS_NAMES = {
    "en_cola": "En cola", "en_curso": "Genevieve está trabajando…", "completado": "Listo",
    "detenido": "Se detuvo", "error": "No se pudo completar", "cancelado": "Cancelado",
    "interrumpido": "Se interrumpió",
}

TEMPLATES = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))

# Las páginas legales, en el orden en que aparecen en el pie de cada página y en su índice.
LEGAL_PAGES = (
    ("/privacidad", "Privacidad"), ("/terminos", "Términos"), ("/cookies", "Cookies"),
    ("/pagos", "Pagos y reembolsos"), ("/licencias", "Licencias"),
    ("/borrar-mis-datos", "Borrar mis datos"), ("/legal", "Quién está detrás"),
)

def _appearance(request: Request) -> preferences.Appearance:
    """El tema y el acento de quien mira la página (validados; ver preferences.py)."""
    return preferences.from_cookie(request.cookies.get(preferences.COOKIE))


def language_of(request: Request) -> str:
    """El idioma de quien mira: el que eligió (cookie) o, si no, el de su navegador."""
    chosen = _appearance(request).language
    return chosen or i18n.from_accept_language(request.headers.get("accept-language"))


def tr(request: Request, text: str, **values) -> str:
    """Traduce un texto de web.py al idioma de quien mira (ver i18n.py)."""
    return i18n.translate(language_of(request), text, **values)


@pass_context
def _t(context, text: str, **values) -> str:
    """t("Texto en español") en las plantillas: el texto en el idioma de quien mira."""
    return tr(context["request"], text, **values)


# Disponibles en todas las plantillas: base.html usa appearance y language en <html>.
TEMPLATES.env.globals["appearance"] = _appearance
TEMPLATES.env.globals["language"] = language_of
TEMPLATES.env.globals["t"] = _t
TEMPLATES.env.globals["legal_pages"] = LEGAL_PAGES
# Idiomas de la interfaz, para el selector de arriba (base.html).
TEMPLATES.env.globals["app_languages"] = i18n.LANGUAGES
# Los textos del modelo vienen en Markdown: |markdown los muestra con formato (seguro)
# y |sin_markdown los deja en texto plano para vistas previas cortas.
TEMPLATES.env.filters["markdown"] = rich_text.render_markdown
TEMPLATES.env.filters["sin_markdown"] = rich_text.plain_text


def first_sentence(text: str, limit: int = 140) -> str:
    """|primera_frase (Paso 41): la primera oración, para leer la idea en un vistazo."""
    text = (text or "").strip()
    match = re.match(r"(.+?[.!?…])(\s|$)", text, re.S)
    sentence = match.group(1) if match else text
    return sentence if len(sentence) <= limit else sentence[:limit].rsplit(" ", 1)[0] + "…"


TEMPLATES.env.filters["primera_frase"] = first_sentence

# Navegación: a dónde lleva "Atrás" desde cada sección cuando no hay historial
# (por ejemplo, en la app instalada en el iPhone, que no tiene botón de regresar).
# El primer prefijo que coincide gana; la sección raíz de cada una regresa al inicio.
BACK_TARGETS = (
    ("/trabajos/", "/trabajos"),
    ("/propuestas/", "/calendario"),
    ("/material/", "/material"),
    ("/ajustes", "/perfil"),
)


def back_target(path: str) -> str | None:
    """La página "anterior" lógica de `path`; None en el inicio (no hay a dónde regresar)."""
    if path == "/":
        return None
    for prefix, target in BACK_TARGETS:
        if path.startswith(prefix):
            return target
    return "/"


TEMPLATES.env.globals["back_target"] = back_target

# Íconos propios (Paso 38): icono("menu") dibuja el <symbol id="menu"> de /static/iconos.svg.
# Son decorativos (aria-hidden): el texto de al lado dice lo que hace cada botón.
@functools.cache
def icon_names() -> frozenset[str]:
    """Los nombres de los íconos que existen (se leen una vez del archivo)."""
    return frozenset(re.findall(r'<symbol id="([a-z-]+)"', (STATIC_DIR / "iconos.svg").read_text(encoding="utf-8")))


@functools.cache
def icon_version() -> str:
    """Huella corta de iconos.svg (Paso 40). Va en la dirección (?v=…): si el dibujo cambia,
    la dirección cambia y ningún navegador se queda con la versión vieja guardada."""
    return hashlib.sha256((STATIC_DIR / "iconos.svg").read_bytes()).hexdigest()[:10]


def icon(name: str) -> Markup:
    if name not in icon_names():
        raise ValueError(f"no existe el ícono {name!r}")
    return Markup(f'<svg class="icono" aria-hidden="true" focusable="false">'
                  f'<use href="/static/iconos.svg?v={icon_version()}#{name}"></use></svg>')


TEMPLATES.env.globals["icono"] = icon
# hoy(): la fecha de hoy para las cabeceras de sección ("Nº 07 · NOV").
TEMPLATES.env.globals["hoy"] = date.today

# El CSS de los temas se genera una vez, al cargar, desde design_tokens.
THEME_CSS = design_tokens.theme_css()

# Archivos públicos de la PWA (estilos, íconos, manifiesto, service worker).
STATIC_DIR = Path(__file__).parent / "static"

# La nota de la creadora en /conoce: archivos públicos opcionales dentro de la carpeta
# compartida del servidor (en el volumen de Docker, así que sobreviven a cada actualización).
PUBLIC_MEDIA_DIR = "publico"
CREATOR_NOTE_FILES = {"nota-de-creadora.mp4": "video/mp4", "nota-de-creadora.vtt": "text/vtt",
                      "nota-de-creadora.jpg": "image/jpeg"}

# Forma exacta del id de una versión editada.
DERIVED_ID_PATTERN = re.compile(r"^DER-[0-9a-f]{12}$")

# --- Recepción y celdas (Paso 46) --------------------------------------------
#
# Rutas que atiende la CELDA de la artista (sus páginas y su trabajo). Todo lo
# demás (entrar, lista de espera, ajustes, cuenta, conexiones, legales, S3) es
# de la recepción. Con un lanzador que reenvía (Docker), la recepción manda
# estas rutas al contenedor de la artista; en un solo proceso, las atiende aquí.
CELL_EXACT_PATHS = frozenset({"/", "/perfil", "/material", "/trabajos", "/calendario"})
CELL_PATH_PREFIXES = ("/perfil/", "/material/", "/trabajos/", "/propuestas/", "/preferencias/", "/editado/",
                      "/fuentes/")  # fuentes web (Paso 52): la celda las guarda; la recepción las lee
# La subida directa a S3 firma con las credenciales del servidor: se queda en la recepción.
RECEPTION_ONLY_PREFIXES = ("/material/s3/",)


def is_cell_path(path: str) -> bool:
    if path.startswith(RECEPTION_ONLY_PREFIXES):
        return False
    return path in CELL_EXACT_PATHS or path.startswith(CELL_PATH_PREFIXES)


@dataclass(frozen=True)
class ArtistContext:
    """Lo que la recepción sabe de la artista y su celda necesita para dibujar sus páginas.

    Viaja en la cabecera X-Genevieve-Contexto (JSON en base64) en cada petición
    reenviada. Nada secreto: ni llaves ni tokens de terceros.
    """

    artist_id: str
    csrf_token: str
    region: str
    model_connected: bool
    has_consent: bool
    instagram_enabled: bool
    instagram: instagram.Connection | None = None

    def encode(self) -> str:
        ig = self.instagram
        data = {"artist_id": self.artist_id, "csrf_token": self.csrf_token, "region": self.region,
                "model_connected": self.model_connected, "has_consent": self.has_consent,
                "instagram_enabled": self.instagram_enabled,
                "instagram": None if ig is None else {
                    "username": ig.username, "connected_at": ig.connected_at.isoformat(),
                    "last_import_at": ig.last_import_at.isoformat() if ig.last_import_at else None}}
        return base64.urlsafe_b64encode(json.dumps(data).encode("utf-8")).decode("ascii")

    @classmethod
    def decode(cls, value: str) -> "ArtistContext":
        data = json.loads(base64.urlsafe_b64decode(value.encode("ascii")))
        ig = data.get("instagram")
        connection = None if ig is None else instagram.Connection(
            str(ig["username"]), datetime.fromisoformat(ig["connected_at"]),
            datetime.fromisoformat(ig["last_import_at"]) if ig.get("last_import_at") else None)
        return cls(str(data["artist_id"]), str(data["csrf_token"]), str(data["region"]),
                   bool(data["model_connected"]), bool(data["has_consent"]), bool(data["instagram_enabled"]),
                   connection)


@dataclass(frozen=True)
class CellSession(auth.SessionInfo):
    """La "sesión" dentro de una celda: la armó la recepción y llegó con el token de la celda."""

    context: ArtistContext | None = None


# Cabeceras que no se copian al reenviar (las de una sola conexión, y las que se vuelven a calcular).
HOP_BY_HOP = frozenset({"connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailer",
                        "transfer-encoding", "upgrade", "host"})


@dataclass
class Settings:
    """Configuración de la aplicación.

    base_url: la dirección pública (p. ej. "https://genevieve.mx"). Se usa
        para los enlaces de los correos y para comprobar el origen.
    master_key: la clave maestra Fernet (GENEVIEVE_SECRET_KEY). Sin ella,
        no se puede conectar OpenRouter.
    google: None = el botón "Entrar con Google" no aparece.
    """

    base_url: str
    database_url: str = DEFAULT_DATABASE_URL
    data_root: Path = DEFAULT_DATA_ROOT
    master_key: str = field(default="", repr=False)
    google: GoogleProvider | None = None
    openrouter: OpenRouterProvider = field(default_factory=OpenRouterPKCE)
    # Instagram de solo lectura (Paso 42): None = el botón "Conectar Instagram" no aparece.
    instagram: instagram.InstagramProvider | None = None
    # Webhook de Instagram (Paso 51): Meta lo pide al configurar Instagram Login.
    # Genevieve no usa los avisos: solo verifica y responde. Vacío = la ruta responde 404.
    instagram_webhook_token: str = field(default="", repr=False)
    instagram_webhook_secrets: tuple[str, ...] = field(default=(), repr=False)
    mailer: Mailer = field(default_factory=OutboxMailer)
    # Aviso de privacidad (Día 11): quién es responsable de los datos y cómo contactarla.
    # Sin configurar, el aviso lo dice claramente (es un borrador).
    privacy_controller: str = ""
    privacy_contact: str = ""
    # Datos del negocio (páginas legales): domicilio y RFC o equivalente. Vacíos hasta
    # que existan; mientras tanto, /legal muestra "pendiente" en lugar de inventarlos.
    business_address: str = ""
    business_tax_id: str = ""
    shared_root: Path = DEFAULT_SHARED_ROOT
    # Página de entrada y "Conoce Genevieve": el formulario de perfil del estudio (opcional;
    # vacío = la invitación no aparece) y el nombre de la creadora para firmar su nota.
    research_form_url: str = ""
    creator_name: str = ""
    # Lista de espera (Paso 31): con True, una cuenta nueva solo se crea si la creadora
    # aprobó ese correo. admin_emails: quiénes ven el panel para aprobar (en minúsculas).
    waitlist: bool = False
    admin_emails: frozenset[str] = frozenset()
    # Subida directa a S3 (Paso 44): None = la biblioteca usa la subida normal.
    material_store: s3_uploads.S3Store | None = None
    # Celdas (Paso 46). runner: quién prende las celdas (en proceso por defecto).
    # cell: solo en el contenedor de una celda; None = esta es la recepción.
    runner: cell_runner.CellRunner = field(default_factory=cell_runner.InProcessRunner)
    cell: CellIdentity | None = None
    # Solo para las pruebas: a dónde va el intermediario del modelo en vez de OpenRouter.
    model_relay_transport: httpx.BaseTransport | None = None

    @property
    def s3_enabled(self) -> bool:
        """¿La biblioteca ofrece la subida directa? (la celda lo sabe por su entorno)."""
        return self.material_store is not None or (self.cell is not None and self.cell.s3_enabled)

    @property
    def origin(self) -> str:
        parts = urlsplit(self.base_url)
        return f"{parts.scheme}://{parts.netloc}"


def safe_next(target: str | None) -> str:
    """A dónde ir después de entrar: SOLO una ruta interna; si no, al inicio.

    Rechaza "https://otro.sitio", "//otro.sitio" (que el navegador lee como
    otro sitio) y "\\otro.sitio". Así nadie usa Genevieve para mandar a la
    artista a una página falsa.
    """
    if not target or not target.startswith("/") or target.startswith("//") or "\\" in target:
        return "/"
    parts = urlsplit(target)
    if parts.scheme or parts.netloc:
        return "/"
    return target


def create_app(settings: Settings) -> FastAPI:
    """Crea la aplicación con su configuración (las pruebas pasan proveedores falsos)."""
    # docs_url=None: sin páginas automáticas de documentación en producción.
    app = FastAPI(title="Genevieve", docs_url=None, redoc_url=None, openapi_url=None)
    # La celda no tiene base de la recepción: solo la suya (cells.cell_for).
    cell_mode = settings.cell is not None
    engine = None if cell_mode else open_database(settings.database_url)
    app.state.engine, app.state.settings = engine, settings
    app.state.activity = Activity()
    runner = settings.runner
    if runner.forwards:
        # Cada celda monta las tendencias (solo lectura). En un volumen nuevo esa carpeta aún no
        # existe y Docker no podría prender ninguna celda (Paso 49).
        settings.shared_root.mkdir(parents=True, exist_ok=True)
    store = settings.material_store
    headers = security_headers(store.origin if store is not None else None)

    # --- Capas que envuelven todas las peticiones ---------------------------

    if cell_mode:
        @app.middleware("http")
        async def cell_gate(request: Request, call_next):
            """En la celda: solo la recepción, con el token de ESTA celda, y solo rutas de la artista."""
            identity = settings.cell
            token_ok = hmac.compare_digest(identity.token.encode(),
                                           request.headers.get(cell_runner.TOKEN_HEADER, "").encode())
            if not token_ok or request.headers.get(cell_runner.ARTIST_HEADER) != identity.artist_id:
                return Response(status_code=403)
            if request.url.path == "/salud":
                return Response("ok", media_type="text/plain")
            if not is_cell_path(request.url.path):
                return Response(status_code=404)
            raw = request.headers.get(cell_runner.CONTEXT_HEADER)
            try:
                context = ArtistContext.decode(raw) if raw else None
            except (ValueError, KeyError, TypeError):
                context = None
            request.state.cell_context = context if context and context.artist_id == identity.artist_id else None
            app.state.activity.touch()
            return await call_next(request)

    elif runner.forwards:
        # transport: solo las pruebas lo cambian (para hablar con una celda en memoria).
        cell_client = httpx.AsyncClient(timeout=httpx.Timeout(connect=10.0, read=900.0, write=900.0, pool=10.0),
                                        transport=getattr(runner, "transport", None))

        @app.middleware("http")
        async def forward_to_cell(request: Request, call_next):
            """En la recepción: las rutas de la artista van a SU celda (con sesión válida)."""
            if not is_cell_path(request.url.path):
                return await call_next(request)
            session = await run_in_threadpool(current, request)
            if session is None:
                return await call_next(request)   # la ruta local la manda a /entrar
            try:
                context = await run_in_threadpool(context_for, session)
                base = await run_in_threadpool(runner.ensure, session.artist_id)
            except (AccountError, cell_runner.RunnerError) as error:
                log.warning("celda de %s: %s", session.artist_id, type(error).__name__)
                return _error(request, "Tu espacio está despertando. Vuelve a intentarlo en un momento.", 503)
            headers = {k: v for k, v in request.headers.items()
                       if k.lower() not in HOP_BY_HOP and k.lower() != "cookie"
                       and not k.lower().startswith("x-genevieve-")}
            # A la celda solo viaja la cookie de apariencia (idioma y tema), nunca la de sesión.
            appearance = request.cookies.get(preferences.COOKIE)
            if appearance:
                headers["cookie"] = f"{preferences.COOKIE}={appearance}"
            headers.update({cell_runner.TOKEN_HEADER: cell_runner.cell_token(settings.master_key, session.artist_id),
                            cell_runner.ARTIST_HEADER: session.artist_id,
                            cell_runner.CONTEXT_HEADER: context.encode()})
            url = f"{base}{request.url.path}" + (f"?{request.url.query}" if request.url.query else "")
            try:
                upstream = await cell_client.send(cell_client.build_request(
                    request.method, url, headers=headers,
                    content=None if request.method in SAFE_METHODS else request.stream()), stream=True)
            except httpx.HTTPError as error:
                log.warning("celda de %s: no contestó (%s)", session.artist_id, type(error).__name__)
                return _error(request, "Tu espacio está despertando. Vuelve a intentarlo en un momento.", 503)
            # La celda no puede poner cookies en el navegador de la artista.
            out = [(k, v) for k, v in upstream.headers.multi_items()
                   if k.lower() not in HOP_BY_HOP and k.lower() != "set-cookie"]
            response = StreamingResponse(upstream.aiter_raw(), status_code=upstream.status_code,
                                         background=BackgroundTask(upstream.aclose))
            response.raw_headers = [(k.lower().encode("latin-1"), v.encode("latin-1")) for k, v in out]
            return response

    @app.middleware("http")
    async def protect(request: Request, call_next):
        """Comprueba el origen de los POST y añade las cabeceras de seguridad."""
        # /interno/ no es de navegadores: lo usan las celdas, con su token (y Caddy no lo deja pasar).
        if (request.method not in SAFE_METHODS and not request.url.path.startswith("/interno/")
                and request.url.path != INSTAGRAM_WEBHOOK_PATH
                and not _same_origin(request, settings.origin)):
            response: Response = _error(request, "Petición rechazada: no viene de Genevieve.", 403)
        elif request.method == "POST" and request.url.path == "/material" and not _size_ok(request):
            # Se rechaza ANTES de leer el cuerpo: un archivo gigante no llega a ocupar disco.
            response = _error(request, tr(request, "La subida es demasiado grande (máximo {mb} MB por vez).",
                                          mb=uploads.MAX_REQUEST_BYTES // uploads.MB), 413)
        else:
            response = await call_next(request)
        for name, value in headers.items():
            response.headers[name] = value
        # Estilos y scripts: el navegador puede guardarlos, pero debe preguntar si cambiaron
        # (responde 304 si no). Así un cambio de diseño llega siempre, también a la app instalada.
        if request.url.path.startswith("/static/") and request.url.path.endswith((".css", ".js")):
            response.headers.setdefault("Cache-Control", "no-cache")
        return response

    # --- Funciones internas -------------------------------------------------

    def current(request: Request) -> auth.SessionInfo | None:
        if cell_mode:
            # En la celda, la sesión la comprobó la recepción y llega en el contexto.
            context = getattr(request.state, "cell_context", None)
            return None if context is None else CellSession(context.artist_id, context.csrf_token, context)
        return auth.get_session(engine, request.cookies.get(SESSION_COOKIE))

    def context_for(session: auth.SessionInfo) -> ArtistContext:
        """Lo que la recepción sabe de la artista de esta sesión (o lo que llegó a la celda)."""
        if isinstance(session, CellSession) and session.context is not None:
            return session.context
        account = get_account(engine, session.artist_id)
        return ArtistContext(
            artist_id=session.artist_id, csrf_token=session.csrf_token, region=account.region,
            model_connected=key_store.has_model_key(engine, session.artist_id),
            has_consent=privacy.has_consent(engine, session.artist_id),
            instagram_enabled=settings.instagram is not None and bool(settings.master_key),
            instagram=instagram.connection_of(engine, session.artist_id))

    def start_session(request: Request, artist_id: str, target: str) -> RedirectResponse:
        """Abre una sesión NUEVA y pone su cookie (contra la fijación de sesión).

        También le devuelve su apariencia e idioma guardados. La primera vez,
        su idioma es el de su navegador, y queda guardado en su cuenta.
        """
        token = auth.create_session(engine, artist_id)
        response = RedirectResponse(safe_next(target), status_code=303)
        response.set_cookie(SESSION_COOKIE, token, max_age=SESSION_MAX_AGE, path="/",
                            secure=True, httponly=True, samesite="lax")
        response.delete_cookie(OAUTH_COOKIE, path="/", secure=True, httponly=True, samesite="lax")
        appearance = preferences.get_appearance(engine, artist_id)
        if appearance.language is None:
            appearance = preferences.save_appearance(engine, artist_id, appearance.theme, appearance.accent,
                                                     i18n.from_accept_language(request.headers.get("accept-language")))
        set_appearance_cookie(response, appearance)
        return response

    def set_appearance_cookie(response: Response, appearance: preferences.Appearance) -> None:
        """La apariencia de la artista viaja con ella a cada dispositivo donde entra."""
        response.set_cookie(preferences.COOKIE, appearance.cookie_value, max_age=SESSION_MAX_AGE, path="/",
                            secure=True, httponly=True, samesite="lax")

    def check_csrf(session: auth.SessionInfo, token: str) -> bool:
        return hmac.compare_digest(session.csrf_token.encode(), (token or "").encode())

    def oauth_redirect(url: str, state: str) -> RedirectResponse:
        """Manda al proveedor y recuerda el state en una cookie de ESTE navegador."""
        response = RedirectResponse(url, status_code=303)
        response.set_cookie(OAUTH_COOKIE, state, max_age=OAUTH_MAX_AGE, path="/",
                            secure=True, httponly=True, samesite="lax")
        return response

    def same_browser(request: Request, state: str) -> bool:
        cookie = request.cookies.get(OAUTH_COOKIE, "")
        return bool(state) and hmac.compare_digest(cookie.encode(), state.encode())

    def workspace_of(session: auth.SessionInfo):
        """La carpeta de la artista de ESTA sesión (nunca otra)."""
        if cell_mode:
            # La celda solo conoce a su artista (y solo tiene montada su carpeta).
            if session.artist_id != settings.cell.artist_id:
                raise AccountError("sesión de otra artista")
            return workspace_for(session.artist_id, settings.data_root)
        return active_workspace(engine, session.artist_id, settings.data_root)[1]

    def cell_engine(session: auth.SessionInfo):
        """La base de la CELDA de la artista de ESTA sesión (Paso 45).

        La recepción (engine) sabe quién es y si su cuenta está activa; sus
        trabajos y subidas viven en la base de su celda, nunca en la compartida.
        """
        if cell_mode:
            return cell_for(workspace_of(session).artist_id, settings.data_root).engine
        return active_cell(engine, session.artist_id, settings.data_root)[1].engine

    def enqueue_job(session: auth.SessionInfo, *args, **kwargs) -> jobs.Job:
        """Encola en SU celda, después de que la recepción comprobó que tiene llave de modelo."""
        jobs.require_model_key(context_for(session).model_connected)
        return jobs.enqueue(cell_engine(session), session.artist_id, *args, **kwargs)

    # --- Lo que las celdas le piden a la recepción (Paso 46) --------------------

    if not cell_mode:
        relay = httpx.Client(timeout=DEFAULT_TIMEOUT, transport=settings.model_relay_transport)

        def from_cell(request: Request, artist_id: str) -> bool:
            """¿Lo pide la celda de ESTA artista? (su token, en cabecera o como "Bearer")."""
            presented = (request.headers.get(cell_runner.TOKEN_HEADER)
                         or request.headers.get("authorization", "").removeprefix("Bearer "))
            return cell_runner.token_matches(settings.master_key, artist_id, presented)

        def active_account(artist_id: str):
            try:
                account = get_account(engine, artist_id)
            except (AccountError, ValueError):
                return None
            return account if account.status == "activa" else None

        @app.get("/interno/celda/{artist_id}/contexto")
        def cell_context(request: Request, artist_id: str):
            if not from_cell(request, artist_id) or (account := active_account(artist_id)) is None:
                return JSONResponse({"error": "no autorizado"}, 403)
            return JSONResponse({"region": account.region,
                                 "language": preferences.get_appearance(engine, artist_id).language,
                                 "model_connected": key_store.has_model_key(engine, artist_id)})

        @app.post("/interno/celda/{artist_id}/modelo/chat/completions")
        def cell_model(request: Request, artist_id: str, body: dict):
            """Intermediario del modelo: la celda manda la conversación; aquí se agrega SU llave.

            Así la llave de OpenRouter nunca entra a la celda (que además no tiene internet).
            Solo pasan los campos que usa Genevieve y solo modelos gratuitos (candado de gasto).
            """
            if not from_cell(request, artist_id) or active_account(artist_id) is None:
                return JSONResponse({"error": "no autorizado"}, 403)
            allowed = {k: body[k] for k in ("model", "models", "messages", "tools") if k in body}
            models = [allowed.get("model"), *(allowed.get("models") or [])]
            if not models[0] or any(not isinstance(m, str) or not m.endswith(":free") for m in models):
                return JSONResponse({"error": "solo se permiten modelos gratuitos"}, 400)
            try:
                api_key = key_store.api_key_for(engine, settings.master_key, artist_id)
            except key_store.KeyStoreError as error:
                return JSONResponse({"error": str(error)}, 400)
            try:
                upstream = relay.post(f"{OPENROUTER_BASE_URL}/chat/completions", json=allowed,
                                      headers={"Authorization": f"Bearer {api_key}"})
            except httpx.HTTPError as error:
                return JSONResponse({"error": f"no se pudo hablar con el modelo ({type(error).__name__})"}, 502)
            return Response(upstream.content, status_code=upstream.status_code, media_type="application/json")

    # --- PWA: archivos públicos ----------------------------------------------

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/sw.js")
    def service_worker():
        # Servido desde la raíz para que pueda atender a todo el sitio ("scope" /).
        # no-cache: el navegador comprueba siempre si hay una versión nueva.
        return FileResponse(STATIC_DIR / "sw.js", media_type="text/javascript",
                            headers={"Cache-Control": "no-cache"})

    @app.get("/tema.css")
    def theme_stylesheet():
        return Response(THEME_CSS, media_type="text/css", headers={"Cache-Control": "no-cache"})

    # --- Inicio y entrar con enlace ------------------------------------------

    @app.get("/", response_class=HTMLResponse)
    def home(request: Request, conectado: str = ""):
        session = current(request)
        if session is None:
            return RedirectResponse("/entrar", status_code=303)
        workspace = workspace_of(session)
        data = profile_builder.load_profile_data(workspace)
        days, past = calendar_view.build_calendar(workspace, date.today())
        recent = jobs.list_jobs(cell_engine(session), session.artist_id, limit=5)
        return TEMPLATES.TemplateResponse(request, "inicio.html", {
            "artist_id": session.artist_id, "csrf_token": session.csrf_token,
            "name": data.get("name") if data else None, "has_profile": data is not None,
            "model_connected": context_for(session).model_connected,
            # Lo que espera a la artista: propuestas por revisar y trabajos en marcha.
            "to_review": sum(len(d.proposals) for d in days) + len(past),
            "next_day": days[0] if days else None,
            # Paso 38: la obra al centro del inicio. La que más urge: primero una cuya fecha
            # ya pasó; si no, la próxima del calendario.
            "featured": past[0] if past else (days[0].proposals[0] if days else None),
            "today": date.today(),
            "working": [j for j in recent if j.is_active],
            "pieces": len(load_catalog(workspace.media_dir)),
            "has_consent": context_for(session).has_consent,
            # Al volver de OpenRouter: confirmar que quedó conectada, sin que tenga que adivinar.
            "just_connected": conectado == "openrouter",
            # Instagram de solo lectura (Paso 42).
            "instagram_enabled": context_for(session).instagram_enabled,
            "instagram": context_for(session).instagram,
            "instagram_notice": {"instagram": "Listo: tu Instagram quedó conectado y trajimos tus publicaciones.",
                                 "instagram-actualizado": "Listo: tus publicaciones y métricas están al día.",
                                 "instagram-sin-datos": "Tu Instagram quedó conectado, pero no pudimos traer tus publicaciones todavía. Prueba con Actualizar."}.get(conectado)})

    @app.get("/idioma/{code}")
    def choose_language(request: Request, code: str, next: str = "/"):
        """El selector de idioma de arriba: cambia el idioma y vuelve a la misma página.

        Sin cuenta, solo se guarda en la cookie. Con cuenta, también en sus preferencias,
        para que la siga a cualquier dispositivo. Es un GET a propósito (un enlace simple
        que funciona sin JavaScript); lo peor que puede hacer un enlace ajeno es cambiar el
        idioma de la página, nada más.
        """
        if code not in i18n.LANGUAGES:
            return _error(request, "Ese idioma no está disponible.", 404)
        current_look = _appearance(request)
        session = current(request)
        if session is not None:
            saved = preferences.get_appearance(engine, session.artist_id)
            appearance = preferences.save_appearance(engine, session.artist_id, saved.theme, saved.accent, code)
        else:
            appearance = preferences.clean(current_look.theme, current_look.accent, code)
        response = RedirectResponse(safe_next(next), status_code=303)
        set_appearance_cookie(response, appearance)
        return response

    @app.get("/entrar", response_class=HTMLResponse)
    def login_page(request: Request, next: str = "/", borrada: str = ""):
        if borrada == "1":
            return _login_form(request, settings, "/", notice=tr(request, "Tu cuenta y todos tus datos se borraron."))
        return _login_form(request, settings, safe_next(next))

    @app.post("/entrar/correo", response_class=HTMLResponse)
    def send_link(request: Request, email: str = Form(""), next: str = Form("/")):
        ip = request.client.host if request.client else "desconocida"
        try:
            token = auth.request_login_link(engine, email, ip, require_approval=settings.waitlist)
        except auth.RateLimited as error:
            return _error(request, _sentence(str(error)), 429)
        except auth.AuthError as error:
            return _login_form(request, settings, safe_next(next), str(error), 400)
        if token is None:
            # Sin cuenta ni lugar aprobado: no se manda ningún correo, pero la página es
            # la misma (nadie puede averiguar qué correos están registrados).
            return TEMPLATES.TemplateResponse(request, "correo_enviado.html", {"waitlist": settings.waitlist})
        link = f"{settings.base_url}/entrar/enlace?t={token}&next={quote(safe_next(next))}"
        try:
            settings.mailer.send(Email(
                to=auth.normalize_email(email), subject=tr(request, "Tu enlace para entrar a Genevieve"),
                body=tr(request, "Para entrar, abre este enlace (caduca en 15 minutos y sirve una vez):") + f"\n{link}\n\n"
                     + tr(request, "Si no lo pediste, ignora este correo.")))
        except MailerError as error:
            # Se registra el motivo (sin el correo de la artista) y se le pide reintentar.
            log.error("no se pudo enviar el enlace: %s", error)
            return _error(request, "No pudimos enviar el correo. Intenta de nuevo en unos minutos.", 503)
        return TEMPLATES.TemplateResponse(request, "correo_enviado.html", {"waitlist": settings.waitlist})

    @app.get("/entrar/enlace", response_class=HTMLResponse)
    def confirm_link(request: Request, t: str = "", next: str = "/"):
        return TEMPLATES.TemplateResponse(request, "confirmar_enlace.html",
                                          {"token": t, "next": safe_next(next)})

    @app.post("/entrar/enlace")
    def use_link(request: Request, t: str = Form(""), next: str = Form("/")):
        try:
            artist_id = auth.consume_login_link(engine, t, settings.data_root, require_approval=settings.waitlist)
        except auth.NeedsApproval:
            return waitlist_page(request, notice=NO_PLACE_YET, status=403)
        except (auth.AuthError, AccountError) as error:
            return _error(request, _sentence(str(error)), 400)
        return start_session(request, artist_id, next)

    # --- Entrar con Google ---------------------------------------------------

    @app.get("/entrar/google")
    def google_start(request: Request, next: str = "/"):
        if settings.google is None:
            return _error(request, "El inicio con Google no está disponible.", 404)
        verifier, nonce = new_code_verifier(), secrets.token_urlsafe(16)
        state = auth.create_oauth_state(engine, "google", {
            "verifier": verifier, "nonce": nonce, "next": safe_next(next)})
        return oauth_redirect(settings.google.authorization_url(state, nonce, verifier), state)

    @app.get("/entrar/google/vuelta")
    def google_back(request: Request, state: str = "", code: str = ""):
        if settings.google is None:
            return _error(request, "El inicio con Google no está disponible.", 404)
        if not same_browser(request, state):
            return _error(request, "La vuelta de Google no corresponde a este navegador.", 400)
        try:
            data = auth.pop_oauth_state(engine, state, "google")
            claims = settings.google.fetch_claims(code, data["verifier"], data["nonce"])
            artist_id = auth.login_with_google(engine, claims, settings.data_root, require_approval=settings.waitlist)
        except auth.NeedsApproval:
            return waitlist_page(request, notice=NO_PLACE_YET, status=403)
        except (auth.AuthError, AccountError) as error:
            return _error(request, _sentence(str(error)), 400)
        return start_session(request, artist_id, data["next"])

    # --- Lista de espera (Paso 31) --------------------------------------------

    def waitlist_page(request: Request, notice: str | None = None, error: str | None = None,
                      form: dict | None = None, status: int = 200) -> HTMLResponse:
        return TEMPLATES.TemplateResponse(request, "lista_espera.html", {
            "notice": tr(request, notice) if notice else None, "error": tr(request, error) if error else None,
            "disciplines": waitlist.DISCIPLINES, "form": form or {}, "max_statement": waitlist.MAX_STATEMENT},
            status_code=status)

    @app.get("/lista-de-espera", response_class=HTMLResponse)
    def waitlist_form(request: Request):
        return waitlist_page(request)

    @app.post("/lista-de-espera", response_class=HTMLResponse)
    def waitlist_submit(request: Request, email: str = Form(""), artist_name: str = Form(""),
                        discipline: str = Form(""), link: str = Form(""), statement: str = Form(""),
                        es_artista: str = Form(""), obra_humana: str = Form("")):
        form = {"email": email, "artist_name": artist_name, "discipline": discipline, "link": link,
                "statement": statement}
        ip = request.client.host if request.client else "desconocida"
        try:
            normalized = auth.normalize_email(email)
            auth.count_attempt(engine, f"espera:{auth.hash_secret(ip)}", WAITLIST_PER_IP)
            waitlist.submit(engine, normalized, artist_name, discipline, link, statement,
                            es_artista == "1", obra_humana == "1")
        except auth.RateLimited as error:
            return _error(request, _sentence(str(error)), 429)
        except (auth.AuthError, waitlist.WaitlistError) as error:
            return waitlist_page(request, error=_sentence(str(error)), form=form, status=400)
        # La misma respuesta siempre: no revela si el correo ya tenía solicitud o cuenta.
        return TEMPLATES.TemplateResponse(request, "lista_espera_recibida.html", {})

    def admin_session(request: Request):
        """La sesión si es de la administradora; si no, None (y su página responde 404: no existe)."""
        session = current(request)
        if session is None or not settings.admin_emails:
            return None
        return session if auth.emails_of(engine, session.artist_id) & settings.admin_emails else None

    @app.get("/admin/lista-de-espera", response_class=HTMLResponse)
    def waitlist_admin(request: Request):
        session = admin_session(request)
        if session is None:
            return _error(request, "No existe esa página.", 404)
        return TEMPLATES.TemplateResponse(request, "admin_lista_espera.html", {
            "csrf_token": session.csrf_token, "pending": waitlist.list_requests(engine),
            "approved_count": len(waitlist.list_requests(engine, waitlist.APPROVED)),
            "disciplines": waitlist.DISCIPLINES, "enabled": settings.waitlist})

    @app.post("/admin/lista-de-espera/{request_id}/{decision}")
    def waitlist_decide(request: Request, request_id: str, decision: str, csrf_token: str = Form("")):
        session = admin_session(request)
        if session is None or decision not in ("aprobar", "rechazar"):
            return _error(request, "No existe esa página.", 404)
        if not check_csrf(session, csrf_token):
            return _error(request, "Falta el token del formulario.", 403)
        if decision == "rechazar":
            waitlist.reject(engine, request_id)
        else:
            approved = waitlist.approve(engine, request_id)
            if approved is not None:
                try:
                    settings.mailer.send(Email(
                        to=approved.email, subject="Ya tienes tu lugar en Genevieve · Your place in Genevieve is ready",
                        body=(f"Hola, {approved.artist_name}:\n\nYa puedes entrar a Genevieve con este correo:\n"
                              f"{settings.base_url}/entrar\n\n"
                              f"Hi {approved.artist_name},\n\nYou can now sign in to Genevieve with this email:\n"
                              f"{settings.base_url}/entrar\n")))
                except MailerError as error:
                    # La aprobación ya quedó; solo el aviso falló (se registra sin el correo).
                    log.error("no se pudo avisar de una aprobación: %s", error)
        return RedirectResponse("/admin/lista-de-espera", status_code=303)

    # --- Mejora continua en modo seguro (Paso 33) -------------------------------

    def admin_email(session) -> str:
        return sorted(auth.emails_of(engine, session.artist_id) & settings.admin_emails)[0]

    def improvements_page(request: Request, session, notice: str | None = None, error: str | None = None,
                          status: int = 200) -> HTMLResponse:
        root = settings.shared_root
        return TEMPLATES.TemplateResponse(request, "admin_mejoras.html", {
            "csrf_token": session.csrf_token, "notice": tr(request, notice) if notice else None,
            "error": tr(request, error) if error else None,
            "parameters": tuning.PARAMETERS, "values": tuning.active_values(root),
            "active": tuning.active_version(root), "history": list(reversed(tuning.versions(root))),
            "pending": self_improve.list_proposals(root), "signals": self_improve.usage_signals(engine, settings.data_root)},
            status_code=status)

    @app.get("/admin/mejoras", response_class=HTMLResponse)
    def improvements_view(request: Request):
        session = admin_session(request)
        if session is None:
            return _error(request, "No existe esa página.", 404)
        return improvements_page(request, session)

    @app.post("/admin/mejoras/{action}", response_class=HTMLResponse)
    def improvements_action(request: Request, action: str, csrf_token: str = Form(""), target: str = Form("")):
        session = admin_session(request)
        if session is None or action not in ("buscar", "aprobar", "descartar", "usar", "fabrica"):
            return _error(request, "No existe esa página.", 404)
        if not check_csrf(session, csrf_token):
            return _error(request, "Falta el token del formulario.", 403)
        root = settings.shared_root
        try:
            if action == "buscar":
                found = self_improve.propose(root)
                return improvements_page(request, session, notice=(
                    "Encontré una mejora: revísala abajo antes de aprobarla." if found else
                    "No encontré una mejora que pase la compuerta: la versión actual se queda."))
            if action in ("aprobar", "descartar"):
                self_improve.decide(target, action == "aprobar", admin_email(session), root)
            elif action == "usar":
                tuning.activate(target, root)
            else:
                tuning.factory_reset(root)
        except tuning.TuningError as error:
            return improvements_page(request, session, error=_sentence(str(error)), status=400)
        return RedirectResponse("/admin/mejoras", status_code=303)

    # --- Salir ---------------------------------------------------------------

    @app.post("/salir")
    def logout(request: Request, csrf_token: str = Form("")):
        session = current(request)
        if session is not None and not check_csrf(session, csrf_token):
            return _error(request, "Falta el token del formulario.", 403)
        auth.delete_session(engine, request.cookies.get(SESSION_COOKIE))
        response = RedirectResponse("/entrar", status_code=303)
        response.delete_cookie(SESSION_COOKIE, path="/", secure=True, httponly=True, samesite="lax")
        return response

    # --- Perfil guiado (Día 8) -----------------------------------------------

    def publish_context(workspace) -> dict:
        """Lo que necesita el selector de idiomas de publicación (ver _idiomas_publicacion.html)."""
        data = profile_builder.load_profile_data(workspace)
        profile_languages = [code for code in (data or {}).get("languages", []) if code in i18n.PUBLISH_LANGUAGES]
        return {"publish_options": i18n.PUBLISH_LANGUAGES,
                "publish_defaults": profile_languages or [i18n.DEFAULT_LANGUAGE],
                "max_publish": i18n.MAX_PUBLISH_LANGUAGES}

    def profile_page(request: Request, session: auth.SessionInfo, error: str | None = None,
                     status: int = 200) -> HTMLResponse:
        data = profile_builder.load_profile_data(workspace_of(session))
        return TEMPLATES.TemplateResponse(request, "perfil.html", {
            "profile": parse_artist_profile(data) if data is not None else None,
            "csrf_token": session.csrf_token, "error": tr(request, _sentence(error)) if error else None,
            "project_kinds": profile_builder.PROJECT_KINDS,
            # Lo que Genevieve aprendió de ella (memoria de preferencias, Paso 28).
            "memory": preference_memory.load(workspace_of(session)),
            # Páginas públicas sobre ella que Genevieve lee y ella aprueba (Paso 52).
            "sources": web_sources.load(workspace_of(session)),
            "sources_waiting": web_sources.has_queued(workspace_of(session)),
            # Lo que Genevieve sabe de ella por el uso, tal como lo ve el modelo (Paso 53).
            "learned": learning.describe_for_artist(workspace_of(session))}, status_code=status)

    def consent_needed(session: auth.SessionInfo, next_path: str):
        """Si no ha aceptado el aviso vigente, la respuesta que la lleva a aceptarlo; si no, None."""
        if context_for(session).has_consent:
            return None
        return RedirectResponse(f"/consentimiento?next={quote(safe_next(next_path))}", status_code=303)

    def guarded(request: Request, csrf_token: str):
        """La sesión de un formulario, o la respuesta que hay que dar si no vale."""
        session = current(request)
        if session is None:
            return None, RedirectResponse("/entrar", status_code=303)
        if not check_csrf(session, csrf_token):
            return None, _error(request, "Falta el token del formulario.", 403)
        return session, None

    @app.get("/perfil", response_class=HTMLResponse)
    def profile_view(request: Request):
        session = current(request)
        if session is None:
            return RedirectResponse("/entrar?next=/perfil", status_code=303)
        return profile_page(request, session)

    def profile_action(request: Request, csrf_token: str, action) -> Response:
        """Ejecuta un cambio del perfil; si no es válido, vuelve al formulario con el motivo."""
        session, refusal = guarded(request, csrf_token)
        if refusal is not None:
            return refusal
        try:
            action(workspace_of(session))
        except ValidationError as error:
            return profile_page(request, session, str(error), 400)
        return RedirectResponse("/perfil", status_code=303)

    @app.post("/perfil/crear")
    def profile_create(request: Request, csrf_token: str = Form(""), name: str = Form(""),
                       description: str = Form(""), disciplines: str = Form(""), themes: str = Form(""),
                       languages: str = Form("es"), goal: str = Form(""), boundary: str = Form(""),
                       voice: str = Form(""), visual_style: str = Form("")):
        return profile_action(request, csrf_token, lambda ws: profile_builder.create_profile(
            ws, name=name, description=description, disciplines=disciplines, themes=themes,
            languages=languages, goal=goal, boundary=boundary, voice=voice, visual_style=visual_style))

    @app.post("/perfil/objetivo")
    def profile_goal(request: Request, csrf_token: str = Form(""), description: str = Form("")):
        return profile_action(request, csrf_token, lambda ws: profile_builder.add_goal(ws, description))

    @app.post("/perfil/limite")
    def profile_boundary(request: Request, csrf_token: str = Form(""), description: str = Form(""),
                         blocked_tags: str = Form("")):
        return profile_action(request, csrf_token,
                              lambda ws: profile_builder.add_boundary(ws, description, blocked_tags))

    @app.post("/perfil/proyecto")
    def profile_project(request: Request, csrf_token: str = Form(""), title: str = Form(""),
                        kind: str = Form("other"), description: str = Form("")):
        return profile_action(request, csrf_token,
                              lambda ws: profile_builder.add_project(ws, title, kind, description))

    # --- Material (Día 8) ----------------------------------------------------

    def library_page(request: Request, session: auth.SessionInfo, messages=(), error: str | None = None,
                     status: int = 200) -> HTMLResponse:
        workspace = workspace_of(session)
        data = profile_builder.load_profile_data(workspace)
        profile = parse_artist_profile(data) if data is not None else None
        # Filtros de la dirección (?tipo=video&estado=disponible&proyecto=P-01); lo desconocido se ignora.
        query = request.query_params
        filters = {"kind": query.get("tipo", "") if query.get("tipo", "") in library.KIND_NAMES else "",
                   "state": query.get("estado", "") if query.get("estado", "") in library.STATE_NAMES else "",
                   "project_id": query.get("proyecto", "")}
        everything = library.pieces(workspace)
        return TEMPLATES.TemplateResponse(request, "biblioteca.html", {
            "pieces": library.filter_pieces(everything, **filters), "total": len(everything),
            "filters": filters, "kind_names": library.KIND_NAMES, "state_names": library.STATE_NAMES,
            "profile": profile, "materials": profile.materials if profile else (),
            "projects": profile.projects if profile else (), "csrf_token": session.csrf_token,
            "accept": uploads.ACCEPT, "max_selected": jobs.MAX_SELECTED_MEDIA,
            "model_connected": context_for(session).model_connected,
            "messages": list(messages) + upload_notices(request, session),
            "s3": settings.s3_enabled, "s3_parallel": s3_uploads.PARALLEL_PARTS,
            "waiting_uploads": settings.s3_enabled and s3_uploads.has_waiting(cell_engine(session), session.artist_id),
            "error": tr(request, _sentence(error)) if error else None,
            **publish_context(workspace)}, status_code=status)

    def upload_notices(request: Request, session: auth.SessionInfo) -> list[str]:
        """Cómo van (o cómo terminaron) los archivos que llegaron por S3."""
        found = []
        for notice in s3_uploads.notices(cell_engine(session), session.artist_id):
            if notice.status == "en_camino":
                found.append(tr(request, "Guardando en tu biblioteca: {name}", name=notice.name))
            elif notice.status == s3_uploads.DONE:
                found.append(tr(request, "Listo: {name}", name=notice.name))
            else:
                found.append(tr(request, "No se guardó: {reason}", reason=tr(request, notice.message or "")))
        return found

    @app.get("/material", response_class=HTMLResponse)
    def library_view(request: Request):
        session = current(request)
        if session is None:
            return RedirectResponse("/entrar?next=/material", status_code=303)
        return library_page(request, session)

    @app.post("/material", response_class=HTMLResponse)
    def upload(request: Request, csrf_token: str = Form(""), files: list[UploadFile] = File([])):
        session, refusal = guarded(request, csrf_token)
        if refusal is not None:
            return refusal
        if (gate := consent_needed(session, "/material")) is not None:
            return gate
        # Sin archivos (p. ej., el navegador los perdió en el camino): un aviso claro, no un error técnico.
        if not files:
            return library_page(request, session, error="No llegó ningún archivo. Vuelve a elegirlos y súbelos otra vez.",
                                status=400)
        if len(files) > uploads.MAX_FILES_PER_UPLOAD:
            return library_page(request, session, error=f"Sube como máximo {uploads.MAX_FILES_PER_UPLOAD} "
                                                         "archivos a la vez.", status=400)
        workspace, messages, failed = workspace_of(session), [], False
        # Cada archivo se procesa por separado: si uno falla, los demás se guardan igual.
        for upload_file in files:
            try:
                info = uploads.store_upload(workspace, upload_file.filename, upload_file.file)
                messages.append(tr(request, "Listo: {name}", name=info.original_name))
            except uploads.UploadError as error:
                messages.append(tr(request, "No se guardó: {reason}", reason=tr(request, str(error))))
                failed = True
        return library_page(request, session, messages, status=400 if failed else 200)

    # --- Subida directa a S3 (Paso 44): JSON para app.js -----------------------

    def s3_guarded(request: Request, csrf_token: str):
        """Como guarded(), pero responde en JSON (lo lee app.js, no una persona)."""
        if store is None:
            return None, JSONResponse({"error": tr(request, "La subida directa no está disponible.")}, 404)
        session = current(request)
        if session is None:
            return None, JSONResponse({"error": tr(request, "Tu sesión terminó. Vuelve a entrar."),
                                       "redirect": "/entrar?next=/material"}, 401)
        if not check_csrf(session, csrf_token):
            return None, JSONResponse({"error": tr(request, "Falta el token del formulario.")}, 403)
        if not privacy.has_consent(engine, session.artist_id):
            return None, JSONResponse({"error": tr(request, "Primero acepta el aviso de privacidad."),
                                       "redirect": "/consentimiento?next=/material"}, 403)
        return session, None

    def s3_action(request: Request, csrf_token: str, action) -> JSONResponse:
        """Ejecuta un paso de la subida; un motivo claro si no se puede."""
        session, refusal = s3_guarded(request, csrf_token)
        if refusal is not None:
            return refusal
        try:
            return JSONResponse(action(session))
        except s3_uploads.IncomingError as error:
            # Mismo formato que la subida normal (sin poner en mayúscula el nombre del archivo).
            return JSONResponse({"error": tr(request, "No se guardó: {reason}", reason=tr(request, str(error)))}, 400)
        except s3_uploads.StorageError as error:
            log.warning("subida por S3: %s", error)
            error = tr(request, "No se pudo hablar con el almacenamiento. Inténtalo en un momento.")
            return JSONResponse({"error": error}, 502)

    @app.post("/material/s3/iniciar")
    def s3_begin(request: Request, body: S3Begin):
        def action(session):
            incoming = s3_uploads.begin(cell_engine(session), store, workspace_of(session), session.artist_id,
                                        body.name, body.size)
            return {"id": incoming.id, "part_size": incoming.part_size, "parts": incoming.part_count}
        return s3_action(request, body.csrf_token, action)

    @app.post("/material/s3/{incoming_id}/parte")
    def s3_sign(request: Request, incoming_id: str, body: S3Sign):
        return s3_action(request, body.csrf_token, lambda session: {"url": s3_uploads.sign_part(
            cell_engine(session), store, session.artist_id, incoming_id, body.number, body.checksum)})

    @app.post("/material/s3/{incoming_id}/completar")
    def s3_complete(request: Request, incoming_id: str, body: S3Token):
        def action(session):
            incoming = s3_uploads.complete(cell_engine(session), store, session.artist_id, incoming_id)
            return {"message": tr(request, "Ya llegó: {name}. Genevieve lo está guardando en tu biblioteca.",
                                  name=incoming.name)}
        return s3_action(request, body.csrf_token, action)

    @app.post("/material/s3/{incoming_id}/cancelar")
    def s3_cancel(request: Request, incoming_id: str, body: S3Token):
        def action(session):
            s3_uploads.cancel(cell_engine(session), store, session.artist_id, incoming_id)
            return {}
        return s3_action(request, body.csrf_token, action)

    @app.get("/material/s3/estado")
    def s3_status(request: Request):
        """¿Quedan archivos por guardar? app.js recarga la biblioteca cuando ya no."""
        session = current(request)
        if session is None or store is None:
            return JSONResponse({"waiting": False})
        return JSONResponse({"waiting": s3_uploads.has_waiting(cell_engine(session), session.artist_id)})

    @app.post("/material/{media_id}/ficha")
    def link(request: Request, media_id: str, csrf_token: str = Form(""), mode: str = Form(""),
             material_id: str = Form(""), title: str = Form(""), description: str = Form(""),
             provenance: str = Form(""), project_id: str = Form(""), tags: str = Form("")):
        session, refusal = guarded(request, csrf_token)
        if refusal is not None:
            return refusal
        workspace = workspace_of(session)
        info = _own_media(workspace, media_id)
        if info is None:
            return _error(request, "No existe ese material en tu biblioteca.", 404)
        try:
            data = profile_builder.load_profile_data(workspace)
            if data is None:
                raise ValidationError("primero crea tu perfil")
            if mode == "existente":
                known = {m["id"] for m in data.get("materials", [])}
                if material_id not in known:
                    raise ValidationError(f"no existe la ficha {material_id!r} en tu perfil")
            elif mode == "nueva":
                material_id = profile_builder.add_material(
                    workspace, kind=info.kind, title=title, description=description,
                    provenance=provenance, project_id=project_id or None, tags=tags)
            else:
                raise ValidationError("elige una ficha existente o crea una nueva")
            link_media(info.id, material_id, workspace.media_dir)
        except (ValidationError, MediaError) as error:
            return library_page(request, session, error=str(error), status=400)
        return RedirectResponse("/material", status_code=303)

    @app.get("/material/{media_id}/miniatura")
    def thumbnail(request: Request, media_id: str):
        session = current(request)
        if session is None:
            return Response(status_code=401)
        workspace = workspace_of(session)
        info = _own_media(workspace, media_id)
        jpeg = uploads.thumbnail_jpeg(info, workspace.media_dir) if info is not None else None
        if jpeg is None:
            return Response(status_code=404)
        # private: el navegador puede guardarla, pero ningún servidor intermedio.
        return Response(jpeg, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})

    # --- Trabajos (Día 9) ----------------------------------------------------

    def jobs_page(request: Request, session: auth.SessionInfo, error: str | None = None,
                  status: int = 200) -> HTMLResponse:
        return TEMPLATES.TemplateResponse(request, "trabajos.html", {
            "jobs": jobs.list_jobs(cell_engine(session), session.artist_id), "csrf_token": session.csrf_token,
            "model_connected": context_for(session).model_connected,
            "has_profile": workspace_of(session).has_profile, "max_task": jobs.MAX_TASK_LENGTH,
            "status_names": JOB_STATUS_NAMES, "error": tr(request, _sentence(error)) if error else None,
            **publish_context(workspace_of(session))}, status_code=status)

    def job_page(request: Request, session: auth.SessionInfo, job: jobs.Job, error: str | None = None,
                 status: int = 200) -> HTMLResponse:
        # Las propuestas se leen del registro de la artista: lo guardado, no lo dicho.
        workspace = workspace_of(session)
        # Cada propuesta, como la ve la artista (obra editada, formato, día y porqué).
        proposals = [view for pid in job.proposal_ids
                     if (view := calendar_view.proposal_view(workspace, pid)) is not None]
        catalog = {item.id: item for item in load_catalog(workspace.media_dir)}
        return TEMPLATES.TemplateResponse(request, "trabajo.html", {
            "job": job, "proposals": proposals, "csrf_token": session.csrf_token,
            "error": tr(request, _sentence(error)) if error else None,
            "status_names": JOB_STATUS_NAMES,
            "selected": [catalog[m] for m in job.media_ids if m in catalog],
            # Qué hizo Genevieve, leído de la traza (no de lo que dice el modelo).
            "activity": activity.read_activity(workspace.traces_dir / f"{job.id}.jsonl"),
            # La conversación hasta aquí (solo de este hilo) y el largo máximo para seguirla.
            "thread": jobs.thread(cell_engine(session), session.artist_id, job.id), "max_task": jobs.MAX_TASK_LENGTH,
            "publish_options": i18n.PUBLISH_LANGUAGES}, status_code=status)

    @app.get("/trabajos", response_class=HTMLResponse)
    def jobs_view(request: Request):
        session = current(request)
        if session is None:
            return RedirectResponse("/entrar?next=/trabajos", status_code=303)
        return jobs_page(request, session)

    @app.post("/trabajos")
    def jobs_create(request: Request, csrf_token: str = Form(""), task: str = Form(""),
                    autonomy: int = Form(2), media_ids: list[str] = Form([]),
                    publish_languages: list[str] = Form([])):
        session, refusal = guarded(request, csrf_token)
        if refusal is not None:
            return refusal
        if (gate := consent_needed(session, "/trabajos")) is not None:
            return gate
        workspace = workspace_of(session)
        if not workspace.has_profile:
            return jobs_page(request, session, "Primero cuéntale a Genevieve quién eres: crea tu perfil.", 400)
        # El material elegido debe ser de SU biblioteca.
        own = {item.id for item in load_catalog(workspace.media_dir)}
        if any(m not in own for m in media_ids):
            return jobs_page(request, session, "Elegiste material que no está en tu biblioteca.", 400)
        try:
            job = enqueue_job(session, task, autonomy, media_ids=tuple(media_ids),
                               publish_languages=tuple(publish_languages))
        except jobs.JobError as error:
            return jobs_page(request, session, str(error), 400)
        return RedirectResponse(f"/trabajos/{job.id}", status_code=303)

    @app.get("/trabajos/{job_id}", response_class=HTMLResponse)
    def job_view(request: Request, job_id: str):
        session = current(request)
        if session is None:
            return RedirectResponse("/entrar", status_code=303)
        try:
            job = jobs.get_job(cell_engine(session), session.artist_id, job_id)
        except jobs.JobError as error:
            return _error(request, _sentence(str(error)), 404)
        return job_page(request, session, job)

    @app.post("/trabajos/{job_id}/seguir")
    def job_follow_up(request: Request, job_id: str, csrf_token: str = Form(""), task: str = Form("")):
        """Seguir la conversación: un trabajo nuevo que responde a este, con lo mismo elegido."""
        session, refusal = guarded(request, csrf_token)
        if refusal is not None:
            return refusal
        if (gate := consent_needed(session, f"/trabajos/{job_id}")) is not None:
            return gate
        try:
            parent = jobs.get_job(cell_engine(session), session.artist_id, job_id)
        except jobs.JobError as error:
            return _error(request, _sentence(str(error)), 404)
        try:
            # Mismo modo, mismo material y mismos idiomas: es la misma conversación.
            job = enqueue_job(session, task, parent.autonomy, media_ids=parent.media_ids,
                               publish_languages=parent.publish_languages, parent_id=parent.id)
        except jobs.JobError as error:
            return job_page(request, session, parent, str(error), 400)
        return RedirectResponse(f"/trabajos/{job.id}", status_code=303)

    @app.post("/trabajos/{job_id}/cancelar")
    def job_cancel(request: Request, job_id: str, csrf_token: str = Form("")):
        session, refusal = guarded(request, csrf_token)
        if refusal is not None:
            return refusal
        try:
            jobs.get_job(cell_engine(session), session.artist_id, job_id)
        except jobs.JobError as error:
            return _error(request, _sentence(str(error)), 404)
        try:
            jobs.cancel(cell_engine(session), session.artist_id, job_id)
        except jobs.JobError as error:
            return job_page(request, session, jobs.get_job(cell_engine(session), session.artist_id, job_id), str(error), 400)
        return RedirectResponse(f"/trabajos/{job_id}", status_code=303)

    # --- Calendario y propuestas (Día 10) -------------------------------------

    @app.get("/calendario", response_class=HTMLResponse)
    def calendar(request: Request):
        session = current(request)
        if session is None:
            return RedirectResponse("/entrar?next=/calendario", status_code=303)
        workspace = workspace_of(session)
        days, past = calendar_view.build_calendar(workspace, date.today())
        return TEMPLATES.TemplateResponse(request, "calendario.html", {
            "days": days, "past": past, "approved": calendar_view.approved_views(workspace)})

    def proposal_page(request: Request, session: auth.SessionInfo, proposal_id: str,
                      error: str | None = None, status: int = 200) -> HTMLResponse:
        # Se busca en el registro de ESTA artista: la de otra "no existe".
        workspace = workspace_of(session)
        view = calendar_view.proposal_view(workspace, proposal_id)
        if view is None:
            return _error(request, "No existe esa propuesta.", 404)
        return TEMPLATES.TemplateResponse(request, "propuesta.html", {
            "view": view, "audio_names": calendar_view.AUDIO_NAMES, "csrf_token": session.csrf_token,
            "changes": {d.id: calendar_view.edit_changes(d) for d in view.derived},
            "error": tr(request, _sentence(error)) if error else None, **publish_context(workspace)},
            status_code=status)

    @app.get("/propuestas/{proposal_id}", response_class=HTMLResponse)
    def proposal_detail(request: Request, proposal_id: str):
        session = current(request)
        if session is None:
            return RedirectResponse("/entrar", status_code=303)
        return proposal_page(request, session, proposal_id)

    @app.post("/propuestas/{proposal_id}/cambios")
    def proposal_changes(request: Request, proposal_id: str, csrf_token: str = Form(""),
                         changes: str = Form(""), publish_languages: list[str] = Form([])):
        """La artista pide cambios con sus palabras: es un trabajo nuevo, con el mismo material."""
        session, refusal = guarded(request, csrf_token)
        if refusal is not None:
            return refusal
        if (gate := consent_needed(session, f"/propuestas/{proposal_id}")) is not None:
            return gate
        workspace = workspace_of(session)
        view = calendar_view.proposal_view(workspace, proposal_id)
        if view is None:
            return _error(request, "No existe esa propuesta.", 404)
        if not changes.strip():
            return _error(request, "Escribe qué te gustaría cambiar.", 400)
        media_ids = tuple(dict.fromkeys(m for d in view.derived for m in d.recipe.source_media_ids))
        task = (f"Ajusta la propuesta {proposal_id} con estos cambios que pido: {changes.strip()}\n"
                "Guarda el resultado como una propuesta nueva; la anterior sigue pendiente hasta que yo decida.")
        try:
            job = enqueue_job(session, task, media_ids=media_ids,
                               publish_languages=tuple(publish_languages))
        except jobs.JobError as error:
            return _error(request, _sentence(str(error)), 400)
        return RedirectResponse(f"/trabajos/{job.id}", status_code=303)

    # --- Memoria de preferencias (Paso 28) ---------------------------------------
    # Todo con su token de formulario y de vuelta al perfil. La artista decide cada paso.

    def memory_action(request: Request, csrf_token: str, action) -> Response:
        session, refusal = guarded(request, csrf_token)
        if refusal is not None:
            return refusal
        action(workspace_of(session))
        return RedirectResponse("/perfil#aprendizaje", status_code=303)

    @app.post("/preferencias/activar")
    def memory_toggle(request: Request, csrf_token: str = Form(""), enabled: str = Form("")):
        return memory_action(request, csrf_token, lambda ws: preference_memory.set_enabled(ws, enabled == "1"))

    @app.post("/preferencias/agregar")
    def memory_add(request: Request, csrf_token: str = Form(""), text: str = Form("")):
        return memory_action(request, csrf_token, lambda ws: preference_memory.add_rule(ws, text))

    @app.post("/preferencias/{preference_id}/confirmar")
    def memory_accept(request: Request, preference_id: str, csrf_token: str = Form("")):
        return memory_action(request, csrf_token, lambda ws: preference_memory.accept(ws, preference_id))

    @app.post("/preferencias/{preference_id}/borrar")
    def memory_forget(request: Request, preference_id: str, csrf_token: str = Form("")):
        return memory_action(request, csrf_token, lambda ws: preference_memory.forget(ws, preference_id))

    # --- Fuentes web (Paso 52) ---------------------------------------------------
    # Ella pega un enlace; el worker lo lee; ella revisa y aprueba. Nada llega al agente sin su OK.

    @app.post("/fuentes/agregar")
    def source_add(request: Request, csrf_token: str = Form(""), url: str = Form("")):
        session, refusal = guarded(request, csrf_token)
        if refusal is not None:
            return refusal
        try:
            web_sources.add(workspace_of(session), url)
        except web_sources.SourceError as error:
            return profile_page(request, session, str(error), 400)
        return RedirectResponse("/perfil#fuentes", status_code=303)

    def source_action(request: Request, csrf_token: str, action) -> Response:
        session, refusal = guarded(request, csrf_token)
        if refusal is not None:
            return refusal
        action(workspace_of(session))
        return RedirectResponse("/perfil#fuentes", status_code=303)

    @app.post("/fuentes/{source_id}/aprobar")
    def source_approve(request: Request, source_id: str, csrf_token: str = Form("")):
        return source_action(request, csrf_token, lambda ws: web_sources.approve(ws, source_id))

    @app.post("/fuentes/{source_id}/releer")
    def source_reread(request: Request, source_id: str, csrf_token: str = Form("")):
        return source_action(request, csrf_token, lambda ws: web_sources.reread(ws, source_id))

    @app.post("/fuentes/{source_id}/borrar")
    def source_remove(request: Request, source_id: str, csrf_token: str = Form("")):
        return source_action(request, csrf_token, lambda ws: web_sources.remove(ws, source_id))

    @app.get("/fuentes/estado")
    def source_status(request: Request):
        """¿Queda alguna fuente por leer? (la página se recarga sola cuando terminan)."""
        session = current(request)
        if session is None:
            return JSONResponse({"error": "sin sesión"}, status_code=401)
        return JSONResponse({"waiting": web_sources.has_queued(workspace_of(session))})

    @app.get("/ajustes", response_class=HTMLResponse)
    def settings_view(request: Request):
        session = current(request)
        if session is None:
            return RedirectResponse("/entrar?next=/ajustes", status_code=303)
        return TEMPLATES.TemplateResponse(request, "ajustes.html", {
            "csrf_token": session.csrf_token, "current": preferences.get_appearance(engine, session.artist_id),
            "theme_names": design_tokens.THEME_NAMES, "accent_names": design_tokens.ACCENT_NAMES,
            "accents": design_tokens.ACCENTS, "languages": i18n.LANGUAGES,
            "current_language": language_of(request)})

    @app.post("/ajustes")
    def settings_save(request: Request, csrf_token: str = Form(""), theme: str = Form(""), accent: str = Form(""),
                      language: str = Form("")):
        session, refusal = guarded(request, csrf_token)
        if refusal is not None:
            return refusal
        try:
            # Sin idioma en el formulario, se conserva el que tenía.
            appearance = preferences.save_appearance(engine, session.artist_id, theme, accent, language or None)
        except ValueError as error:
            return _error(request, _sentence(str(error)), 400)
        response = RedirectResponse("/ajustes", status_code=303)
        set_appearance_cookie(response, appearance)
        return response

    # --- La artista decide (Día 11) -----------------------------------------------

    def decide(request: Request, proposal_id: str, csrf_token: str, action) -> Response:
        session, refusal = guarded(request, csrf_token)
        if refusal is not None:
            return refusal
        workspace = workspace_of(session)
        if calendar_view.proposal_view(workspace, proposal_id) is None:
            return _error(request, "No existe esa propuesta.", 404)
        try:
            target = action(workspace) or proposal_id
        except ValidationError as error:
            return proposal_page(request, session, proposal_id, error=str(error), status=400)
        return RedirectResponse(f"/propuestas/{target}", status_code=303)

    @app.post("/propuestas/{proposal_id}/aprobar")
    def proposal_approve(request: Request, proposal_id: str, csrf_token: str = Form("")):
        return decide(request, proposal_id, csrf_token, lambda ws: review.approve(ws, proposal_id))

    @app.post("/propuestas/{proposal_id}/rechazar")
    def proposal_reject(request: Request, proposal_id: str, csrf_token: str = Form(""), reason: str = Form("")):
        return decide(request, proposal_id, csrf_token, lambda ws: review.reject(ws, proposal_id, reason))

    @app.post("/propuestas/{proposal_id}/editar")
    def proposal_edit(request: Request, proposal_id: str, csrf_token: str = Form(""),
                      caption: str = Form(""), screen_text: str = Form("")):
        def action(workspace):
            region = context_for(current(request)).region
            return review.edit_and_approve(workspace, proposal_id, caption=caption, screen_text=screen_text,
                                           trends_path=trends_path_for(region, settings.shared_root))
        return decide(request, proposal_id, csrf_token, action)

    # --- Privacidad y cuenta (Día 11) ----------------------------------------------

    # --- Páginas legales (públicas: se leen sin cuenta) ---------------------------
    # Todas reciben los mismos datos del negocio, para que nunca se contradigan.

    def legal_page(request: Request, template: str):
        return TEMPLATES.TemplateResponse(request, template, {
            "controller": settings.privacy_controller, "contact": settings.privacy_contact,
            "address": settings.business_address, "tax_id": settings.business_tax_id,
            "version": privacy.CONSENT_VERSION, "signed_in": current(request) is not None})

    @app.get("/privacidad", response_class=HTMLResponse)
    def privacy_notice(request: Request):
        return legal_page(request, "privacidad.html")

    @app.get("/terminos", response_class=HTMLResponse)
    def terms(request: Request):
        return legal_page(request, "terminos.html")

    @app.get("/cookies", response_class=HTMLResponse)
    def cookies_policy(request: Request):
        return legal_page(request, "cookies.html")

    @app.get("/pagos", response_class=HTMLResponse)
    def payments_policy(request: Request):
        return legal_page(request, "pagos.html")

    @app.get("/licencias", response_class=HTMLResponse)
    def licenses(request: Request):
        return legal_page(request, "licencias.html")

    @app.get("/legal", response_class=HTMLResponse)
    def legal_index(request: Request):
        return legal_page(request, "legal.html")

    # --- Conoce Genevieve (pública) --------------------------------------------------
    # Para quien llega sin contexto: qué es, quién la hizo y que es un proyecto de
    # investigación. La nota en video de la creadora es opcional: se muestra solo si
    # el archivo existe en la carpeta pública del servidor (ver CREATOR_NOTE_FILES).

    def creator_note_file(name: str) -> Path | None:
        path = settings.shared_root / PUBLIC_MEDIA_DIR / name
        return path if path.is_file() else None

    @app.get("/conoce", response_class=HTMLResponse)
    def about(request: Request):
        return TEMPLATES.TemplateResponse(request, "conoce.html", {
            "has_video": creator_note_file("nota-de-creadora.mp4") is not None,
            "has_captions": creator_note_file("nota-de-creadora.vtt") is not None,
            "has_poster": creator_note_file("nota-de-creadora.jpg") is not None,
            "research_form_url": settings.research_form_url, "creator_name": settings.creator_name,
            # Opiniones y sugerencias: al mismo correo de contacto del aviso de privacidad.
            "contact": settings.privacy_contact, "signed_in": current(request) is not None})

    @app.get("/conoce/{name}")
    def creator_note(name: str):
        # Solo los tres nombres fijos: nadie puede pedir otro archivo del servidor.
        media_type = CREATOR_NOTE_FILES.get(name)
        path = creator_note_file(name) if media_type else None
        if path is None:
            return Response(status_code=404)
        # FileResponse responde por partes (Range): el iPhone lo necesita para reproducir video.
        return FileResponse(path, media_type=media_type, headers={"Cache-Control": "public, max-age=3600"})

    @app.get("/borrar-mis-datos", response_class=HTMLResponse)
    def deletion_instructions(request: Request):
        # Pública a propósito: quien ya no puede entrar también debe poder pedir el borrado
        # (y es la "URL de instrucciones de borrado" que piden Google y Meta).
        return legal_page(request, "borrar_datos.html")

    @app.get("/consentimiento", response_class=HTMLResponse)
    def consent_view(request: Request, next: str = "/"):
        session = current(request)
        if session is None:
            return RedirectResponse("/entrar", status_code=303)
        return TEMPLATES.TemplateResponse(request, "consentimiento.html", {
            "csrf_token": session.csrf_token, "next": safe_next(next), "error": None})

    @app.post("/consentimiento")
    def consent_save(request: Request, csrf_token: str = Form(""), next: str = Form("/"),
                     acepto_aviso: str = Form(""), acepto_modelo: str = Form(""),
                     acepto_terminos: str = Form(""), mayor_de_edad: str = Form(""),
                     obra_propia: str = Form("")):
        session, refusal = guarded(request, csrf_token)
        if refusal is not None:
            return refusal
        # Cada casilla es un consentimiento distinto: ninguna viene marcada y todas
        # se comprueban aquí (no basta el "required" del navegador).
        if not (acepto_aviso and acepto_modelo and acepto_terminos and mayor_de_edad and obra_propia):
            return TEMPLATES.TemplateResponse(request, "consentimiento.html", {
                "csrf_token": session.csrf_token, "next": safe_next(next),
                "error": tr(request, "Para continuar, marca las cinco casillas.")}, status_code=400)
        privacy.record_consent(engine, session.artist_id)
        return RedirectResponse(safe_next(next), status_code=303)

    @app.get("/cuenta/exportar")
    def account_export(request: Request):
        session = current(request)
        if session is None:
            return RedirectResponse("/entrar", status_code=303)
        workspace = workspace_of(session)
        # El ZIP se arma junto a su carpeta (no dentro, para no incluirse a sí mismo) y se borra al enviarse.
        destination = settings.data_root / f".export-{session.artist_id}-{secrets.token_hex(4)}.zip"
        privacy.export_zip(engine, session.artist_id, workspace, destination)
        return FileResponse(destination, media_type="application/zip",
                            filename=f"genevieve-{date.today().isoformat()}.zip",
                            background=BackgroundTask(destination.unlink, missing_ok=True),
                            headers={"Cache-Control": "no-store"})

    @app.get("/cuenta/borrar", response_class=HTMLResponse)
    def account_delete_view(request: Request):
        session = current(request)
        if session is None:
            return RedirectResponse("/entrar", status_code=303)
        return TEMPLATES.TemplateResponse(request, "borrar_cuenta.html", {
            "csrf_token": session.csrf_token, "word": tr(request, "BORRAR"), "error": None})

    @app.post("/cuenta/borrar")
    def account_delete(request: Request, csrf_token: str = Form(""), confirm: str = Form("")):
        session, refusal = guarded(request, csrf_token)
        if refusal is not None:
            return refusal
        word = tr(request, "BORRAR")
        if confirm.strip() != word:
            return TEMPLATES.TemplateResponse(request, "borrar_cuenta.html", {
                "csrf_token": session.csrf_token, "word": word,
                "error": tr(request, "Escribe {word} para confirmar.", word=word)}, status_code=400)
        # Lo que siga en la zona de llegada (S3) se descarta antes de borrar la cuenta.
        s3_uploads.discard_artist(cell_engine(session), store, session.artist_id)
        # Su celda se apaga y se quita ANTES de borrar su carpeta (Paso 46).
        try:
            runner.remove(session.artist_id)
        except cell_runner.RunnerError as error:
            log.warning("no se pudo quitar la celda de %s (%s)", session.artist_id, type(error).__name__)
        privacy.delete_account(engine, session.artist_id, workspace_of(session))
        response = RedirectResponse("/entrar?borrada=1", status_code=303)
        for cookie in (SESSION_COOKIE, preferences.COOKIE):
            response.delete_cookie(cookie, path="/", secure=True, httponly=True, samesite="lax")
        return response

    def own_derived(request: Request, derived_id: str):
        """(carpeta, versión editada) de ESTA artista, o (None, respuesta de error)."""
        session = current(request)
        if session is None:
            return None, None, Response(status_code=401)
        if not DERIVED_ID_PATTERN.match(derived_id or ""):
            return None, None, Response(status_code=404)
        workspace = workspace_of(session)
        derived = calendar_view.find_derived(workspace, derived_id)
        if derived is None:
            return None, None, Response(status_code=404)
        return workspace, derived, None

    @app.get("/editado/{derived_id}")
    def derived_file(request: Request, derived_id: str):
        workspace, derived, refusal = own_derived(request, derived_id)
        if refusal is not None:
            return refusal
        media_type = "image/jpeg" if derived.recipe.output_kind == "image" else "video/mp4"
        # ?descargar=1: se guarda como archivo (para que ELLA lo suba a Instagram).
        download = request.query_params.get("descargar") == "1"
        name = f"genevieve-{derived.recipe.target_format}-{derived.id}{Path(derived.output_path).suffix}"
        # FileResponse responde por rangos (206): Safari en iPhone lo exige para reproducir video.
        return FileResponse(workspace.media_dir / derived.output_path, media_type=media_type,
                            filename=name if download else None,
                            content_disposition_type="attachment" if download else "inline",
                            headers={"Cache-Control": "private, max-age=3600"})

    @app.get("/editado/{derived_id}/antes")
    @app.get("/editado/{derived_id}/despues")
    def derived_compare(request: Request, derived_id: str):
        """Antes y después (Paso 39): el original y lo editado, del mismo momento."""
        workspace, derived, refusal = own_derived(request, derived_id)
        if refusal is not None:
            return refusal
        which = request.url.path.rsplit("/", 1)[1]
        try:
            jpeg = calendar_view.compare_frame(workspace, derived, which)
        except (OSError, MediaError):
            # El original ya no está (p. ej. se borró de la biblioteca): no hay "antes".
            return Response(status_code=404)
        return Response(jpeg, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})

    @app.get("/editado/{derived_id}/miniatura")
    def derived_thumbnail(request: Request, derived_id: str):
        workspace, derived, refusal = own_derived(request, derived_id)
        if refusal is not None:
            return refusal
        return Response(calendar_view.derived_thumbnail(workspace, derived), media_type="image/jpeg",
                        headers={"Cache-Control": "private, max-age=3600"})

    # --- Conectar OpenRouter -------------------------------------------------

    @app.get("/conectar/openrouter")
    def openrouter_start(request: Request):
        session = current(request)
        if session is None:
            return RedirectResponse("/entrar?next=/conectar/openrouter", status_code=303)
        if not settings.master_key:
            return _error(request, "Conectar OpenRouter no está disponible todavía.", 503)
        verifier = new_code_verifier()
        state = auth.create_oauth_state(engine, "openrouter",
                                        {"verifier": verifier, "artist_id": session.artist_id})
        callback = f"{settings.base_url}/conectar/openrouter/vuelta?state={quote(state)}"
        return oauth_redirect(settings.openrouter.authorization_url(callback, verifier), state)

    @app.get("/conectar/openrouter/vuelta")
    def openrouter_back(request: Request, state: str = "", code: str = ""):
        session = current(request)
        if session is None:
            return RedirectResponse("/entrar", status_code=303)
        if not same_browser(request, state):
            return _error(request, "La vuelta de OpenRouter no corresponde a este navegador.", 400)
        try:
            data = auth.pop_oauth_state(engine, state, "openrouter")
            # El estado se creó para UNA artista: otra sesión no puede usarlo.
            if data["artist_id"] != session.artist_id:
                return _error(request, "Esta conexión se empezó desde otra cuenta.", 403)
            api_key = settings.openrouter.exchange_code(code, data["verifier"])
        except auth.AuthError as error:
            return _error(request, _sentence(str(error)), 400)
        key_store.save_model_key(engine, settings.master_key, session.artist_id, api_key)
        # Vuelve al inicio con un aviso: así la artista sabe que quedó conectada.
        response = RedirectResponse("/?conectado=openrouter", status_code=303)
        response.delete_cookie(OAUTH_COOKIE, path="/", secure=True, httponly=True, samesite="lax")
        return response

    # --- Instagram de solo lectura (Paso 42) -----------------------------------

    def instagram_redirect_uri() -> str:
        # Debe coincidir EXACTAMENTE con la registrada en el panel de Meta.
        return f"{settings.base_url}/conectar/instagram/vuelta"

    def instagram_import(session: auth.SessionInfo) -> str | None:
        """Trae las publicaciones; devuelve un error en palabras sencillas, o None si salió bien."""
        try:
            instagram.import_recent(engine, settings.master_key, session.artist_id, workspace_of(session),
                                    settings.instagram)
        except (instagram.InstagramError, ValidationError) as error:
            return _sentence(str(error))
        # Lo que dicen sus métricas queda como SUGERENCIA en su perfil (Paso 53); ella decide.
        learning.suggest_from_metrics(workspace_of(session))
        return None

    @app.get("/conectar/instagram")
    def instagram_start(request: Request):
        session = current(request)
        if session is None:
            return RedirectResponse("/entrar?next=/conectar/instagram", status_code=303)
        if settings.instagram is None or not settings.master_key:
            return _error(request, "Conectar Instagram no está disponible todavía.", 503)
        state = auth.create_oauth_state(engine, "instagram", {"artist_id": session.artist_id})
        return oauth_redirect(settings.instagram.authorization_url(instagram_redirect_uri(), state), state)

    @app.get("/conectar/instagram/vuelta")
    def instagram_back(request: Request, state: str = "", code: str = "", error: str = ""):
        session = current(request)
        if session is None:
            return RedirectResponse("/entrar", status_code=303)
        if settings.instagram is None or not settings.master_key:
            return _error(request, "Conectar Instagram no está disponible todavía.", 503)
        if not same_browser(request, state):
            return _error(request, "La vuelta de Instagram no corresponde a este navegador.", 400)
        try:
            data = auth.pop_oauth_state(engine, state, "instagram")
        except auth.AuthError as problem:
            return _error(request, _sentence(str(problem)), 400)
        if data["artist_id"] != session.artist_id:
            return _error(request, "Esta conexión se empezó desde otra cuenta.", 403)
        if error or not code:
            # La artista dijo que no (o Meta no dio permiso): no se guarda nada.
            return _error(request, "No se conectó tu Instagram: no se dio el permiso.", 400)
        try:
            token = settings.instagram.exchange_code(code, instagram_redirect_uri())
            account = settings.instagram.find_account(token)
        except instagram.InstagramError as problem:
            return _error(request, _sentence(str(problem)), 400)
        instagram.save_connection(engine, settings.master_key, session.artist_id, account.ig_user_id,
                                  account.username, token)
        problem = instagram_import(session)
        response = RedirectResponse("/?conectado=instagram" if problem is None else "/?conectado=instagram-sin-datos",
                                    status_code=303)
        response.delete_cookie(OAUTH_COOKIE, path="/", secure=True, httponly=True, samesite="lax")
        return response

    @app.get(INSTAGRAM_WEBHOOK_PATH)
    def instagram_webhook_verify(request: Request):
        """Meta verifica la dirección: si el token coincide, se le devuelve su challenge."""
        params = request.query_params
        token, challenge = params.get("hub.verify_token", ""), params.get("hub.challenge", "")
        if (not settings.instagram_webhook_token or params.get("hub.mode") != "subscribe"
                or not hmac.compare_digest(token.encode(), settings.instagram_webhook_token.encode())
                or not challenge.isdigit() or len(challenge) > 64):
            return Response(status_code=403 if settings.instagram_webhook_token else 404)
        return Response(challenge, media_type="text/plain")

    @app.post(INSTAGRAM_WEBHOOK_PATH)
    async def instagram_webhook_event(request: Request):
        """Avisos de Meta. Genevieve no los usa: comprueba la firma, responde 200 y no guarda nada."""
        if not settings.instagram_webhook_secrets:
            return Response(status_code=404)
        body = await request.body()
        if len(body) > WEBHOOK_MAX_BYTES:
            return Response(status_code=413)
        signature = request.headers.get("x-hub-signature-256", "")
        expected = [f"sha256={hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()}"
                    for secret in settings.instagram_webhook_secrets if secret]
        if not any(hmac.compare_digest(signature.encode(), item.encode()) for item in expected):
            return Response(status_code=403)
        log.info("Instagram: aviso de Meta recibido y descartado (%d bytes)", len(body))
        return Response("ok", media_type="text/plain")

    @app.post("/instagram/actualizar")
    def instagram_refresh(request: Request, csrf_token: str = Form("")):
        session = current(request)
        if session is None:
            return RedirectResponse("/entrar", status_code=303)
        if not check_csrf(session, csrf_token):
            return _error(request, "Falta el token del formulario.", 403)
        if settings.instagram is None:
            return _error(request, "Conectar Instagram no está disponible todavía.", 503)
        problem = instagram_import(session)
        if problem is not None:
            return _error(request, problem, 400)
        return RedirectResponse("/?conectado=instagram-actualizado", status_code=303)

    @app.post("/desconectar/instagram")
    def instagram_disconnect(request: Request, csrf_token: str = Form("")):
        session = current(request)
        if session is None:
            return RedirectResponse("/entrar", status_code=303)
        if not check_csrf(session, csrf_token):
            return _error(request, "Falta el token del formulario.", 403)
        # Se borra el acceso. Las publicaciones ya traídas se quedan: son suyas y puede
        # borrarlas con "Borrar mi cuenta" o pedirlo.
        instagram.delete_connection(engine, session.artist_id)
        return RedirectResponse("/", status_code=303)

    @app.post("/desconectar/openrouter")
    def openrouter_disconnect(request: Request, csrf_token: str = Form("")):
        session = current(request)
        if session is None:
            return RedirectResponse("/entrar", status_code=303)
        if not check_csrf(session, csrf_token):
            return _error(request, "Falta el token del formulario.", 403)
        key_store.delete_model_key(engine, session.artist_id)
        return RedirectResponse("/", status_code=303)

    return app


def _sentence(text: str) -> str:
    """Un mensaje como oración: primera letra en mayúscula (sin tocar las demás) y punto final."""
    text = text.strip()
    if not text:
        return text
    text = text[0].upper() + text[1:]
    return text if text[-1] in ".!?" else text + "."


def _size_ok(request: Request) -> bool:
    """¿La subida declara su tamaño y cabe en el máximo? (sin tamaño declarado, no)."""
    declared = request.headers.get("content-length", "")
    return declared.isdigit() and int(declared) <= uploads.MAX_REQUEST_BYTES


def _own_media(workspace, media_id: str):
    """El material con ese id en la biblioteca de ESTA artista, o None.

    El id se valida antes de buscarlo: nunca se usa como ruta.
    """
    if not MEDIA_ID_PATTERN.match(media_id or ""):
        return None
    return next((item for item in load_catalog(workspace.media_dir) if item.id == media_id), None)


def _same_origin(request: Request, origin: str) -> bool:
    """¿La petición viene de esta misma dirección? (cabecera Origin o, si falta, Referer)."""
    sent = request.headers.get("origin")
    if sent is not None:
        return sent == origin
    referer = request.headers.get("referer", "")
    return referer == origin or referer.startswith(origin + "/")


def _login_form(request: Request, settings: Settings, target: str, error: str | None = None,
                status: int = 200, notice: str | None = None) -> HTMLResponse:
    return TEMPLATES.TemplateResponse(request, "entrar.html", {
        "next": target, "error": tr(request, _sentence(error)) if error else None, "notice": notice,
        "google_enabled": settings.google is not None,
        "research_form_url": settings.research_form_url, "waitlist": settings.waitlist}, status_code=status)


def _error(request: Request, message: str, status: int) -> HTMLResponse:
    """Página de error, con el mensaje en el idioma de quien mira.

    Los mensajes fijos se traducen con el catálogo; los que llevan datos
    variables (p. ej. un nombre de archivo) se quedan en español por ahora.
    """
    return TEMPLATES.TemplateResponse(request, "error.html", {"message": tr(request, message)}, status_code=status)


# --- Arranque: local y producción --------------------------------------------
#
# GENEVIEVE_ENV elige el modo:
#   - "local" (por defecto): en esta computadora, correos de prueba en la terminal.
#   - "production": en el servidor, detrás de Caddy. Correo real con Resend y
#     comprobaciones estrictas: si falta algo importante, NO arranca (mejor
#     no arrancar que arrancar inseguro o con un aviso de privacidad vacío).

PRODUCTION = "production"


def instagram_from_env(env: dict[str, str]) -> instagram.InstagramProvider | None:
    """Cómo se conecta Instagram. Primero la entrada directa con Instagram (Paso 51: sin
    Facebook ni página); si no está configurada, Facebook Login for Business (Paso 42)."""
    version = env.get("META_GRAPH_VERSION", instagram.DEFAULT_GRAPH_VERSION)
    if env.get("INSTAGRAM_APP_ID") and env.get("INSTAGRAM_APP_SECRET"):
        return instagram.InstagramLogin(env["INSTAGRAM_APP_ID"], env["INSTAGRAM_APP_SECRET"], version)
    if env.get("META_APP_ID") and env.get("META_APP_SECRET"):
        return instagram.MetaGraph(env["META_APP_ID"], env["META_APP_SECRET"], env.get("META_CONFIG_ID", ""), version)
    return None


def settings_from_env(env: dict[str, str] | None = None) -> Settings:
    """Configuración desde .env y el entorno (nunca imprime secretos).

    env: solo para las pruebas; normalmente se lee .env + os.environ.
    """
    from genevieve.mcp_server import read_env_file

    if env is None:
        env = {**read_env_file(REPO_ROOT / ".env"), **os.environ}
    base_url = env.get("GENEVIEVE_BASE_URL", "http://localhost:8000").rstrip("/")
    google = None
    if env.get("GOOGLE_CLIENT_ID") and env.get("GOOGLE_CLIENT_SECRET"):
        google = GoogleOIDC(env["GOOGLE_CLIENT_ID"], env["GOOGLE_CLIENT_SECRET"],
                            f"{base_url}/entrar/google/vuelta")
    if env.get("GENEVIEVE_ENV", "local") == PRODUCTION:
        # Correo real. Si falta la clave, la comprobación de producción lo dice.
        mailer: Mailer = (ResendMailer(env["RESEND_API_KEY"], env["GENEVIEVE_MAIL_FROM"])
                          if env.get("RESEND_API_KEY") and env.get("GENEVIEVE_MAIL_FROM") else OutboxMailer())
    else:
        # En local, el enlace del correo de prueba aparece en la terminal.
        mailer = OutboxMailer(echo=True)
    return Settings(
        base_url=base_url,
        database_url=env.get("GENEVIEVE_DATABASE_URL", DEFAULT_DATABASE_URL),
        data_root=Path(env.get("GENEVIEVE_DATA_ROOT", DEFAULT_DATA_ROOT)),
        master_key=env.get("GENEVIEVE_SECRET_KEY", ""),
        privacy_controller=env.get("GENEVIEVE_PRIVACY_CONTROLLER", ""),
        privacy_contact=env.get("GENEVIEVE_PRIVACY_CONTACT", ""),
        business_address=env.get("GENEVIEVE_BUSINESS_ADDRESS", ""),
        business_tax_id=env.get("GENEVIEVE_BUSINESS_TAX_ID", ""),
        google=google,
        instagram=instagram_from_env(env),
        instagram_webhook_token=env.get("INSTAGRAM_WEBHOOK_VERIFY_TOKEN", ""),
        instagram_webhook_secrets=tuple(env[k] for k in ("INSTAGRAM_APP_SECRET", "META_APP_SECRET") if env.get(k)),
        mailer=mailer,
        shared_root=Path(env.get("GENEVIEVE_SHARED_ROOT", DEFAULT_SHARED_ROOT)),
        research_form_url=_https_or_empty(env.get("GENEVIEVE_RESEARCH_FORM_URL", "")),
        creator_name=env.get("GENEVIEVE_CREATOR_NAME", "").strip(),
        # En producción la lista de espera está ENCENDIDA salvo que se apague explícitamente:
        # el control es desde el día uno, aunque falte alguna variable.
        waitlist=env.get("GENEVIEVE_WAITLIST", "1" if env.get("GENEVIEVE_ENV", "local") == PRODUCTION else "0") == "1",
        admin_emails=frozenset(e.strip().lower() for e in env.get("GENEVIEVE_ADMIN_EMAILS", "").split(",") if e.strip()),
        material_store=_material_store(env),
        runner=cell_runner.runner_from_env(env, env.get("GENEVIEVE_SECRET_KEY", "")),
    )


def cell_settings_from_env(env: dict[str, str] | None = None) -> Settings:
    """Configuración DENTRO de una celda (Paso 46): sin base de la recepción y sin secretos.

    Solo recibe su identidad (id y token), la dirección pública (para comprobar
    el origen de los formularios) y dónde está montada su carpeta.
    """
    env = os.environ if env is None else env
    return Settings(
        base_url=env.get("GENEVIEVE_BASE_URL", "http://localhost:8000").rstrip("/"),
        database_url="",
        data_root=Path(env.get("GENEVIEVE_DATA_ROOT", DEFAULT_DATA_ROOT)),
        shared_root=Path(env.get("GENEVIEVE_SHARED_ROOT", DEFAULT_SHARED_ROOT)),
        cell=CellIdentity.from_env(env),
    )


# Nombre de bucket válido en S3: 3–63 caracteres, minúsculas, números, puntos y guiones.
BUCKET_PATTERN = re.compile(r"^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$")
REGION_PATTERN = re.compile(r"^[a-z]{2}-[a-z]+-\d$")


def _material_store(env: dict[str, str]) -> s3_uploads.S3Store | None:
    """La zona de llegada en S3 (Paso 44), si GENEVIEVE_S3_MATERIAL_BUCKET está configurada."""
    bucket = env.get("GENEVIEVE_S3_MATERIAL_BUCKET", "").strip()
    if not bucket:
        return None
    region = env.get("GENEVIEVE_S3_REGION", "us-east-2").strip()
    if not BUCKET_PATTERN.match(bucket) or not REGION_PATTERN.match(region):
        raise SystemExit("GENEVIEVE_S3_MATERIAL_BUCKET o GENEVIEVE_S3_REGION no tienen un formato válido.")
    return s3_uploads.S3Store(s3_uploads.S3Config(bucket, region))


def _https_or_empty(url: str) -> str:
    """Solo acepta un enlace https:// (nunca javascript: ni http:); si no, ninguno."""
    url = url.strip()
    return url if url.startswith("https://") and " " not in url else ""


def production_problems(settings: Settings) -> list[str]:
    """Lo que impide arrancar en producción. Lista vacía = todo bien.

    Los mensajes nombran la variable que falta, nunca su valor.
    """
    from cryptography.fernet import Fernet

    problems = []
    if not settings.base_url.startswith("https://"):
        problems.append("GENEVIEVE_BASE_URL debe empezar con https:// (las cookies de sesión solo viajan por HTTPS)")
    try:
        Fernet(settings.master_key.encode())
    except (ValueError, TypeError):
        problems.append("GENEVIEVE_SECRET_KEY falta o no es una clave Fernet válida")
    if not isinstance(settings.mailer, ResendMailer):
        problems.append("faltan RESEND_API_KEY o GENEVIEVE_MAIL_FROM: sin correo nadie podría entrar")
    if not (settings.privacy_controller and settings.privacy_contact):
        problems.append("faltan GENEVIEVE_PRIVACY_CONTROLLER o GENEVIEVE_PRIVACY_CONTACT (el aviso de privacidad "
                        "no puede publicarse incompleto)")
    return problems


def main() -> None:
    """Arranca el servidor web: en esta computadora, o en el servidor detrás de Caddy."""
    import uvicorn

    settings = settings_from_env()
    if os.environ.get("GENEVIEVE_ENV", "local") != PRODUCTION:
        # Local: solo esta computadora puede abrirla. GENEVIEVE_LISTEN_HOST=0.0.0.0 solo para la demo
        # en Docker (docker-compose.demo.yml), donde las celdas llegan a la recepción por la red de Docker
        # y el puerto se publica únicamente en 127.0.0.1.
        uvicorn.run(create_app(settings), host=os.environ.get("GENEVIEVE_LISTEN_HOST", "127.0.0.1"), port=8000,
                    log_level="info")
        return
    problems = production_problems(settings)
    if problems:
        raise SystemExit("Genevieve no arranca en producción:\n- " + "\n- ".join(problems))
    # Producción: escucha dentro de la red de Docker (el puerto 8000 NO se publica a internet;
    # solo Caddy llega a él). proxy_headers: la IP real de la persona y el "https" vienen en
    # las cabeceras X-Forwarded-*, y solo se creen si llegan desde la IP fija de Caddy.
    uvicorn.run(create_app(settings), host="0.0.0.0", port=8000, log_level="info",
                proxy_headers=True, forwarded_allow_ips=os.environ.get("GENEVIEVE_TRUSTED_PROXY", "127.0.0.1"))


if __name__ == "__main__":
    main()
