# Genevieve: terceros, licencias y cumplimiento

Este documento audita **todo lo que no escribimos nosotros**: dependencias de software, servicios externos, tipografías, imágenes y música. También resume cómo cumple Genevieve cada punto legal de la lista de revisión.

Última revisión: 29 de octubre de 2026 (Paso 23 de la bitácora). Revísalo cada vez que entre una dependencia o un servicio nuevo.

## 1. En el navegador de la artista: nada de terceros

- **No hay SDKs de terceros.** No usamos analítica, píxeles de anuncios, mapas de calor, chat de soporte, CDN, Google Fonts ni reCAPTCHA.
- **La CSP lo impide.** La cabecera `default-src 'self'` (en `web.py`) solo deja cargar recursos de Genevieve.
- **Una prueba lo vigila.** `tests/test_legal.py::test_nada_se_carga_de_terceros` falla si una plantilla o el CSS cargan algo de otro dominio.
- **JavaScript propio y mínimo.** `static/app.js` registra el service worker y tiene el botón "copiar texto".
- **Cookies.** Solo hay tres, todas propias y necesarias (ver la sección 5).

## 2. Dependencias de Python en producción

Versiones instaladas el 29 de octubre de 2026.

| Paquete | Versión | Licencia | Para qué |
|---|---|---|---|
| fastapi | 0.162.0 | MIT | Servidor web |
| starlette | 1.10.0 | BSD-3-Clause | Base de FastAPI |
| uvicorn | 0.54.0 | BSD-3-Clause | Servidor HTTP |
| pydantic | 2.14.1 | MIT | Validación (FastAPI) |
| python-multipart | 0.0.32 | Apache-2.0 | Subida de archivos |
| jinja2 | 3.1.6 | BSD-3-Clause | Plantillas HTML |
| sqlalchemy | 2.1.6 | MIT | Base de datos |
| authlib | 1.9.1 | BSD-3-Clause | Entrar con Google (OIDC) |
| joserfc | 1.7.7 | BSD-3-Clause | Verificar la firma de los tokens |
| cryptography | 48.0.1 | Apache-2.0 o BSD-3-Clause | Cifrar la clave de OpenRouter (Fernet) |
| httpx | 0.28.1 | BSD-3-Clause | Peticiones HTTP |
| itsdangerous | 2.2.0 | BSD-3-Clause | Dependencia de Starlette |
| anyio | 4.15.1 | MIT | Dependencia de Starlette |
| mcp | 2.3.0 | MIT | Servidor MCP (alternativa local con Hermes) |
| pillow | 13.0.0 | MIT-CMU (HPND) | Fotos y texto sobre la imagen |
| imageio-ffmpeg | 0.6.0 | BSD-2-Clause (el envoltorio) | Trae un binario de FFmpeg |
| alembic | 1.20.1 | MIT | Migraciones de la base (Día 12) |
| faster-whisper | 1.2.1 | MIT | Subtítulos: transcribir la voz en el servidor (Paso 32) |
| ctranslate2 | 4.8.5 | MIT | Motor que corre Whisper cuantizado (int8) |
| onnxruntime | 1.23.2 | MIT | Filtro de silencios (Silero VAD) de faster-whisper |
| av (PyAV) | 18.1.0 | BSD-3-Clause | Leer audio en faster-whisper |
| tokenizers / huggingface_hub | 0.23.3 / 2.4.0 | Apache-2.0 | Texto del modelo y descarga del modelo al construir la imagen |
| Modelo Whisper "base" (Systran/faster-whisper-base) | — | MIT (OpenAI Whisper) | Se descarga al construir la imagen; corre local, sin enviar audio a nadie |
| Fraunces (vía @fontsource/fraunces) | 5.3.0 | SIL OFL 1.1 | Títulos y marca; servida desde `static/fonts/` (Paso 34) |
| IBM Plex Mono (vía @fontsource/ibm-plex-mono) | 5.3.0 | SIL OFL 1.1 | Notas de Genevieve; servida desde `static/fonts/` (Paso 34) |

Todas son licencias permisivas. Permiten usarlas en un servicio comercial siempre que se conserven sus avisos de copyright.

### Atención: el FFmpeg de `imageio-ffmpeg`

- **Cómo está compilado.** El binario que trae `imageio-ffmpeg` (FFmpeg 7.1) usa `--enable-gpl --enable-nonfree`.
- **En tu servidor está bien.** Ejecutarlo en nuestro propio servidor no es "distribuirlo", así que la GPL no nos obliga a nada más.
- **Lo que no se puede es redistribuirlo.** Una compilación *nonfree* no se puede redistribuir: no se puede publicar una imagen de Docker que lo incluya.
- **Hecho en el Día 12.** El `Dockerfile` instala el `ffmpeg` de Debian, que es GPL y redistribuible, y lo usa mediante `IMAGEIO_FFMPEG_EXE=/usr/bin/ffmpeg`. La imagen de Docker se construye en el servidor y no se publica.

## 3. Servicios externos

| Servicio | Qué recibe | Cuándo | Quién paga |
|---|---|---|---|
| OpenRouter y el proveedor del modelo | Las fotos y los textos que Genevieve necesita mirar | Solo cuando la artista pide algo | La artista, con su propia cuenta. Genevieve solo usa modelos `:free`, con el candado `free_only` en `model_client.py`, así que el costo es 0 |
| Google (OIDC) | La identidad de quien entra con Google | Al entrar | Gratis |
| Servidor: AWS EC2 (Día 12) | Todo, en un disco cifrado | Siempre | Créditos del plan gratuito de AWS |
| Copias: AWS S3 (Día 12) | Copias **cifradas con restic** antes de salir del servidor; AWS no puede leerlas | Cada noche; se borran a los 30 días | Créditos del plan gratuito de AWS |
| Resend | El correo de la artista y el enlace para entrar | Al pedir el enlace | Plan gratuito |
| Google Trends (RSS público) | Nada de la artista: solo se descarga la lista por país | Una vez al día | Gratis |

**La clave de OpenRouter de la autora nunca está en el servidor.**
- La app alojada usa solo la clave de cada artista, obtenida por OAuth PKCE y cifrada con Fernet.
- Ninguna ruta lee `OPENROUTER_API_KEY` del entorno.
- La clave personal de la autora solo existe en `~/.hermes/.env`, para Hermes en local, y nunca entra a Git: `.gitignore` excluye `.env`, `auth.json`, `*.key` y `*.pem`.
- La revisión del 29 de octubre de 2026 buscó claves reales en todo el historial de Git (`sk-or-v1-…`, `sk-ant-…`, `AIza…`, `GOCSPX-…`, `re_…`) y no encontró ninguna. Solo aparecen las claves falsas de las pruebas.

## 4. Tipografías, imágenes y música

- **Tipografías de la interfaz.** Son las del sistema de cada dispositivo (`system-ui`, `ui-serif`). No se descargan ni se distribuyen, así que no hay licencia que cumplir.
- **Tipografía del texto sobre la obra** (`edits.FONT_CANDIDATES`):
  - En producción (Linux): **DejaVu Sans Bold**, con licencia libre (Bitstream Vera y dominio público) que permite usarla en obras publicadas.
  - Para los idiomas que DejaVu no cubre: **Noto Sans**, con licencia SIL OFL 1.1.
  - En la Mac de desarrollo se usa Arial, solo para pruebas locales.
  - La imagen de Docker instalará `fonts-dejavu-core` y `fonts-noto-core`.
- **Imágenes de la interfaz.** El símbolo, los íconos y las muestras de color los genera `tools/make_icons.py` y son obra original del proyecto. No hay fotos de banco ni imágenes generadas por IA.
- **Música.** Genevieve no incluye música de terceros.
  - Los audios en tendencia solo se *sugieren*: la artista los añade dentro de Instagram, con su biblioteca y sus licencias.
  - La música que sube la artista es responsabilidad suya, como dicen los términos de uso.

## 5. Lista de cumplimiento

| Punto | Estado | Dónde |
|---|---|---|
| Aviso de privacidad | Hecho (borrador para revisión legal) | `/privacidad` |
| Términos de uso | Hecho (borrador para revisión legal) | `/terminos` |
| Política de reembolso | Hecho: no hay cobros; si algún día los hay, se publica antes | `/pagos` |
| Política de cookies | Hecho | `/cookies` |
| Banner de cookies | **No hace falta**: solo hay cookies necesarias, sin analítica ni publicidad. Una prueba comprueba que no aparezca ninguna otra | `test_solo_las_cookies_de_la_politica` |
| Consentimientos en formularios | Cuatro casillas separadas, ninguna marcada de antemano, comprobadas en el servidor y versionadas (`CONSENT_VERSION`) | `/consentimiento` |
| Datos mínimos | Sin nombre legal, teléfono, fecha de nacimiento ni dirección. La IP y el correo se guardan solo como huella, 15 minutos. Se quita el GPS de las fotos | `auth.py`, `media.py` |
| Auditoría de SDKs de terceros | Ninguno en el navegador; dependencias del servidor auditadas arriba | Este documento |
| Cargos ocultos | Ninguno: gratis, y solo modelos gratuitos con la clave de la artista | `/pagos`, `test_con_la_clave_de_la_artista_solo_modelos_gratuitos` |
| Reseñas falsas | No hay reseñas ni testimonios; una prueba lo vigila | `test_no_hay_resenas_ni_testimonios` |
| Texto alternativo | Toda `<img>` lleva `alt`; las miniaturas usan el nombre de la ficha | `test_toda_imagen_tiene_texto_alternativo` |
| Edad mínima | 18 años o más, confirmado en el consentimiento | `/consentimiento`, `/terminos` |
| Datos del negocio | Espacio listo; se llena desde `.env` (`GENEVIEVE_BUSINESS_*`) y muestra "pendiente" mientras tanto | `/legal` |
| Licencias de imágenes y tipografías | Documentadas | `/licencias` y este documento |
| Solicitud de borrado fácil | Desde la cuenta en un minuto, o por correo sin poder entrar. Página pública | `/borrar-mis-datos` |

## 6. Lo que falta, fuera del código

1. **Revisión legal.** Una persona con conocimiento legal debe revisar el aviso, los términos y la política de pagos antes de abrir Genevieve a artistas reales (LFPDPPP 2025 y, para artistas de la UE, el RGPD).
2. **Llenar los datos del negocio** en el `.env` del servidor: `GENEVIEVE_PRIVACY_CONTROLLER`, `GENEVIEVE_PRIVACY_CONTACT`, `GENEVIEVE_BUSINESS_ADDRESS` y `GENEVIEVE_BUSINESS_TAX_ID`.
3. **Límite de gasto en tu cuenta de OpenRouter.** Para tu clave personal (la de Hermes), pon en OpenRouter un límite de crédito de 0 USD, o el mínimo que uses. Aunque alguien la obtuviera, no podría gastar.
4. **Instagram (Meta).** Cuando se conecte la API, Meta pedirá la URL de la política de privacidad y la de instrucciones de borrado. Ya existen: `/privacidad` y `/borrar-mis-datos`.
