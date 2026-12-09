# Genevieve

Prototipo de tesis: un agente de estrategia creativa centrado en la artista. Comprende su obra, analiza su desempeño en Instagram y propone un calendario de contenido trazable, siempre con aprobación humana.

**Estado:** Fases 1 a 5 implementadas y probadas:
- Modelo de artista con validación, incluidos límites, preferencias y objetivos comprobables por la máquina.
- Publicaciones y métricas de Instagram con validación.
- Estadísticas descriptivas.
- Análisis descriptivo y trazable: comparabilidad, tasas por alcance, comparaciones por grupo con advertencias, y retención, likes y audiencia por publicación.
- Recomendaciones con guardrails (límites inviolables, verificación de la evidencia por recálculo), registro de decisiones de la artista y un generador base del calendario.

**En construcción: prototipo integrado (plan de 7 días).** Día 1 listo: correcciones de una revisión independiente del código e ingesta de fotos, videos y música (original intacto, copia de trabajo sin ubicación GPS, datos técnicos y portada). Día 2 listo: ediciones automáticas con receta trazable y reversible (encuadre, tamaño, duración, volumen, color con tope y texto en la zona segura). Día 3: servidor MCP con 8 herramientas para Hermes (solo en 127.0.0.1, con token); Hermes ya se conecta, las descubre y las usa de punta a punta con un modelo gratuito de OpenRouter. Día 4: Genevieve **ve** el material (foto reducida u hoja de contactos de 4 fotogramas), se inspira en tendencias curadas y en los escritos de la artista, revisa cada texto con guardrails (anti-plagio, límites, nombres propios), explica por qué eligió cada audio y guarda propuestas completas como **pendientes** (13 herramientas MCP). Día 5: **harness propio** de Genevieve (`harness.py`): carga el perfil validado, ofrece solo las herramientas permitidas por el nivel de autonomía, exige mirar el material antes de editarlo, detiene bucles con topes, no guarda memoria entre trabajos y deja una traza por trabajo. La futura PWA hablará con la interfaz `AgentRunner`, no con un agente concreto. Las pruebas usan un modelo falso: no gastan ninguna clave. Día 6: **base multiartista**: una carpeta por artista (`data/private/accounts/ART-…`, permisos 0700) y un registro en SQLite con SQLAlchemy; cada trabajo crea un servidor MCP y un harness que solo ven esa carpeta. Las métricas y las tendencias son opcionales. Principios del producto: contenido a la medida de cada artista (nunca el look homogéneo de la IA) y la app no gasta tokens para funcionar. Día 7: **entrar sin contraseñas** (enlace por correo o Google) con sesiones seguras, y **"Conectar con OpenRouter"**, que guarda la clave de cada artista cifrada (`web.py`, FastAPI). Todo está probado con proveedores simulados; la prueba real llega con el despliegue. Día 8: **perfil guiado** (unos pocos campos, validado con las reglas de siempre), **subida segura** de fotos, videos y música (contenido comprobado, límites por tipo, cupo de 5 GB por artista) y **fichas con un clic** desde la biblioteca. Día 9: **trabajos en segundo plano**: la artista pide algo, un *worker* lo ejecuta con el harness y su clave, y la página muestra las propuestas **guardadas** (cola en la misma base, sin servicios extra). Día 10: **PWA instalable** (manifiesto, íconos, service worker que nunca guarda datos de la artista), **diseño sobrio y móvil** con modo oscuro, y **calendario** con cada propuesta y su obra ya editada. **Identidad** (ver [`docs/GENEVIEVE_BRAND.md`](docs/GENEVIEVE_BRAND.md)): símbolo propio, sistema de color rosa con contraste probado, tema y acento por artista, biblioteca como archivo creativo con selección de piezas que el harness hace respetar, "Qué hizo Genevieve" y "Pedir cambios". **Idiomas**: cada artista usa la app en su idioma (español e inglés; el del navegador al entrar y el que elija después), y Genevieve le escribe en ese idioma. El **idioma de cada publicación** lo elige la artista en cada encargo (uno a tres, de 15 idiomas), sin depender del idioma de la app. Día 11: **la artista decide** (aprobar, rechazar con motivo o editar el texto y aprobar, sin gastar tokens y con los mismos guardrails), **descarga** lo aprobado para publicarlo ella, y la app tiene **aviso de privacidad, consentimiento, exportar datos y borrar la cuenta**. Las **tendencias** se recolectan solas cada día por región (Google Trends, sin LLM), y sus titulares quedan protegidos por el anti-plagio. **Montaje**: Genevieve puede unir de 2 a 10 clips elegidos por la artista en un solo reel (herramienta `assemble_reel`), revisando los límites de cada clip.

Todo funciona con datos sintéticos. El análisis describe asociaciones, no causas. **Autonomía máxima: nivel 2 (planificadora).** Nada se publica, y solo la artista aprueba, edita o rechaza. La conexión con Hermes es por MCP (ver abajo), con modelos gratuitos de OpenRouter.

La explicación detallada de cada paso está en [`docs/GENEVIEVE_LEARNING_LOG.md`](docs/GENEVIEVE_LEARNING_LOG.md). El contexto completo del proyecto (qué, por qué, cómo, estado y pendientes), escrito como prompt para abrir otras sesiones, está en [`docs/GENEVIEVE_CONTEXTO.md`](docs/GENEVIEVE_CONTEXTO.md).

## Requisitos

- Python 3.11 o superior.
- ffmpeg no hace falta instalarlo: viene dentro del paquete `imageio-ffmpeg`.

## Configuración

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
```

## Pruebas

```bash
.venv/bin/python -m pytest -v
```

## Estructura

```text
src/genevieve/
  vocabulary.py  formatos, días de la semana y forma única de los tags
  paths.py       rutas absolutas compartidas (raíz del repositorio, data/private/)
  validation.py  comprobaciones compartidas (campos, textos, números, fechas, JSON)
  artist.py      modelo de artista: identidad, objetivos, límites, proyectos, materiales
  posts.py       publicaciones de Instagram y sus métricas
  stats.py       estadísticas descriptivas (n, faltantes, media, mediana, mín, máx)
  analysis.py    comparar grupos: comparabilidad, tasas, advertencias de muestra y de confusión
  post_insights.py  dentro de cada publicación: retención, pico de likes, audiencia
  recommendations.py  contrato de recomendación, guardrails y verificación de evidencia
  decisions.py   decisiones de la artista y registro append-only (data/private/, fuera de Git)
  planner.py     generador base (sin LLM) del calendario de contenido
  media.py       ingesta de fotos, videos y música, y su catálogo (data/private/media/, fuera de Git)
  edits.py       ediciones automáticas para Instagram, cada una con su receta
  vision.py      lo que el modelo ve: foto reducida u hoja de contactos de un video
  creative.py    tendencias, escritos de la artista y guardrails del texto en pantalla
  proposals.py   propuestas completas, revisadas y guardadas como pendientes (data/private/, fuera de Git)
  mcp_server.py  servidor MCP: las herramientas que Hermes puede usar (sin decidir ni publicar)
  agent_runner.py  interfaz del ejecutor del agente (trabajo → resultado) para la futura PWA
  model_client.py  cliente del modelo: cualquier API "chat completions" (OpenRouter, servidor propio) y un modelo falso para pruebas
  harness.py     harness propio: contexto, allowlist por autonomía, reglas, topes y traza de cada trabajo
  workspace.py   carpeta de cada artista y su servidor MCP y harness (aislados)
  accounts.py    registro de artistas (SQLite con SQLAlchemy; PostgreSQL después)
  metrics_import.py  entrada común y validada de métricas de Instagram (opcional, sin LLM)
  auth.py        entrar sin contraseñas: enlaces por correo, Google, sesiones y límite de intentos
  oauth_providers.py  Google (OpenID Connect) y OpenRouter (PKCE), intercambiables por falsos en pruebas
  key_store.py   clave del modelo de cada artista, cifrada con Fernet
  mailer.py      envío de correos (hoy, buzón de prueba)
  web.py         aplicación web (FastAPI): rutas, cookies, CSRF y cabeceras de seguridad
  profile_builder.py  crear y ampliar el perfil desde formularios, siempre validado
  uploads.py     subida segura de material: límites, cupo y miniaturas
  jobs.py        cola de trabajos en la base de datos, con sus reglas
  worker.py      proceso que ejecuta los trabajos, uno a la vez (python -m genevieve.worker)
  calendar_view.py  calendario y detalle de propuestas, a partir de lo guardado
  design_tokens.py  colores de temas y acentos (genera /tema.css) y contraste WCAG
  preferences.py tema y color de acento de cada artista
  library.py     estado de cada pieza de la biblioteca y filtros
  activity.py    "qué hizo Genevieve", leído de la traza
  i18n.py        idiomas de la interfaz (catálogos en locales/, el español es la clave)
  review.py      la artista decide: aprobar, rechazar o editar y aprobar
  privacy.py     consentimiento versionado, exportar sus datos y borrar su cuenta
  trends_collector.py  tendencias diarias por región desde el RSS público de Google Trends (sin LLM)
  montage.py     montaje: varios clips (videos o fotos) en un solo reel, con su receta
  static/        PWA: manifiesto, service worker, estilos, íconos y página sin conexión
  templates/     páginas HTML mínimas (el diseño llega el Día 10)
tests/           pruebas con pytest
tools/           make_icons.py: genera el símbolo, los íconos y las muestras de color
data/synthetic/  datos inventados para pruebas (ver su README)
docs/            bitácora de aprendizaje y guía de identidad (GENEVIEVE_BRAND.md)
```

## Ejemplos de uso

Estadísticas de todas las métricas:

```bash
.venv/bin/python -c "from genevieve.posts import load_posts; from genevieve.stats import summarize_all, describe; [print(describe(s)) for s in summarize_all(load_posts('data/synthetic/posts.json'))]"
```

Comparar una tasa por formato (con publicaciones usadas, excluidas y advertencias):

```bash
.venv/bin/python -c "from genevieve.posts import load_posts; from genevieve.analysis import compare_groups, describe_comparison; print(describe_comparison(compare_groups(load_posts('data/synthetic/posts.json'), 'format', 'like_rate')))"
```

Detalle por publicación (retención, likes, audiencia):

```bash
.venv/bin/python -c "from genevieve.posts import load_posts; from genevieve.post_insights import describe_post_insights; print(describe_post_insights(load_posts('data/synthetic/posts.json')))"
```

Calendario base de 2 semanas, con su revisión de guardrails:

```bash
.venv/bin/python -c "from datetime import date; from genevieve.artist import load_artist_profile; from genevieve.posts import load_posts; from genevieve.planner import plan_calendar, describe_calendar; print(describe_calendar(plan_calendar(load_artist_profile('data/synthetic/artist_profile.json'), load_posts('data/synthetic/posts.json'), date(2026, 10, 27))))"
```

Ingerir una foto o un video (el original se guarda intacto en `data/private/media/`):

```bash
.venv/bin/python -c "from genevieve.media import ingest_media, describe_media; print(describe_media(ingest_media('ruta/a/mi_foto.jpg')))"
```

Editar el primer material de la biblioteca como reel (receta + versión editada en `data/private/media/derived/`):

```bash
.venv/bin/python -c "from genevieve.media import load_catalog; from genevieve.edits import plan_edits, apply_recipe, describe_recipe; r = plan_edits(load_catalog()[0], 'reel', text='Nueva canción'); apply_recipe(r); print(describe_recipe(r))"
```

## Conexión con Hermes (MCP)

1. Copia `.env.example` como `.env` y pon un token (el archivo dice cómo generarlo).
2. Arranca el servidor (solo escucha en esta computadora):

```bash
.venv/bin/python -m genevieve.mcp_server
```

3. El perfil `genevieve` de Hermes apunta a `http://host.docker.internal:8765/mcp` con ese token. Para comprobarlo:

```bash
docker exec awesome_taussig hermes -p genevieve mcp test genevieve
```

4. Modelo: `google/gemma-4-31b-it:free` en OpenRouter, con `nvidia/nemotron-3.5-super-vl:free` de respaldo. Ambos son gratuitos, y el perfil tiene `auxiliary.free_only: true` para que Hermes nunca caiga en un modelo de pago. La clave `OPENROUTER_API_KEY` va en `~/.hermes/profiles/genevieve/.env` (fuera de Git).

**Si Hermes no conecta después de reiniciar el contenedor o el gateway** (`Gateway starting: deadline`): Docker Desktop muestra el socket de control con permisos `0755` y Hermes lo rechaza por seguridad. Ciérralo desde el Mac:

```bash
chmod 600 ~/.hermes/gateway.sock
```

Consulta de prueba de punta a punta:

```bash
docker exec awesome_taussig hermes -p genevieve -t mcp-genevieve -z "Usa profile_summary y dime los límites de la artista."
```

## Reglas del repositorio

- Los secretos solo van en `.env`, que nunca se versiona.
- Los datos reales de la artista van en `data/private/`, que nunca se versiona. Las pruebas usan datos sintéticos.
- Las decisiones reales de la artista se registran en `data/private/decisions.jsonl` (solo se añaden líneas; nunca se borran).
- Las propuestas que prepara Genevieve se guardan en `data/private/proposals.jsonl`, siempre como `pendiente`: solo la artista decide.
- Las imágenes que mira el modelo (`look_at_media`) salen a OpenRouter. Con material real, la artista debe consentirlo antes.
- Las fotos y los videos de la artista van en `data/private/media/`. Las pruebas generan medios sintéticos al vuelo; no se guardan medios en Git.
- No existe ninguna función para publicar contenido.
