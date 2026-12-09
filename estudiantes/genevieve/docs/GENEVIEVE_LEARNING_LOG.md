# Genevieve — Bitácora de aprendizaje

Este documento explica, paso a paso, qué construimos en Genevieve, por qué y cómo comprobarlo. Es independiente del código y del README. Se actualiza después de cada paso.

**Leyenda de estado:** ✅ implementado y comprobado · 🟡 implementado sin probar · 📋 planeado · 💭 hipotético

---

## Paso 0 — Inspección inicial y protección del repositorio

**Fecha:** 26 de octubre de 2026
**Fase:** 0 — Inspección y seguridad
**Estado:** ✅ `.gitignore` comprobado con `git status` y `git check-ignore` · ✅ identidad de Git configurada (local) · ✅ primer commit `dff5f02` creado y aprobado por ti.

### 1. Objetivo en lenguaje sencillo

Antes de escribir código, revisamos qué había realmente en el repositorio y pusimos una "lista de exclusión" para que Git nunca guarde secretos (como claves API) ni datos privados de la artista.

### 2. Conceptos nuevos

**Git.** Sistema de control de versiones: guarda fotografías del proyecto a lo largo del tiempo.
*Analogía:* como el historial de versiones de un documento de Google Docs, pero tú decides cuándo se toma cada fotografía y qué incluye.

**Repositorio (repo).** La carpeta del proyecto más su historial. El historial vive en la subcarpeta oculta `.git/`. Si borras `.git/`, la carpeta sigue existiendo, pero pierde toda su memoria.

**Commit.** Una fotografía con nombre del proyecto en un momento dado. Cada commit tiene un mensaje ("qué cambié y por qué") y un identificador único (*hash*).

**Rama (branch).** Una línea de historial. `main` es la principal. Técnicamente, una rama es solo una etiqueta que apunta al commit más reciente de esa línea; por eso, sin commits, la rama "existe" de nombre pero no apunta a nada.

**Staging area (área de preparación).** Un paso intermedio entre "modificar un archivo" y "hacer commit".
*Analogía:* el carrito de compra. `git add` mete archivos al carrito; `git commit` paga y genera el ticket.

**Untracked (no rastreado).** Un archivo que está en la carpeta pero que Git todavía no vigila.

**`.gitignore`.** Archivo de texto con patrones de nombres que Git debe ignorar por completo. Ejemplos:
- `.env` → ignora exactamente ese archivo.
- `*.key` → ignora cualquier archivo que termine en `.key` (`*` significa "cualquier texto").
- `data/private/` → ignora toda esa carpeta (la `/` final indica carpeta).
- `!.env.example` → el `!` crea una excepción: este sí se rastrea.

**Secreto.** Cualquier dato que da acceso a un servicio: claves API, tokens, contraseñas. Si un secreto entra a un commit, queda en el historial aunque luego borres el archivo, y si el repo se sube a GitHub, cualquiera podría verlo. Por eso el `.gitignore` se crea **antes** del primer commit.

### 3. Componente creado y relación con la arquitectura

No es un componente de Genevieve en sí, sino infraestructura de seguridad del proyecto. Conecta con dos principios de la tesis:

- **Límites y permisos:** igual que Genevieve no debe actuar sin autorización, el repositorio no debe exponer credenciales ni datos de la artista.
- **Separación de datos:** distinguimos desde el día uno entre datos sintéticos (versionables, para pruebas reproducibles) y datos reales (privados, en `data/private/`, nunca en Git).

### 4. Archivos creados

| Archivo | Responsabilidad |
|---|---|
| `.gitignore` | Indica a Git qué no debe rastrear: secretos, datos privados, entornos virtuales, cachés, archivos de macOS y `.docx`. |
| `docs/GENEVIEVE_LEARNING_LOG.md` | Este documento: registro de aprendizaje de cada paso. |

### 5. Decisiones importantes del contenido

- **`.env` y `.env.*` ignorados, con excepción `!.env.example`.** Más adelante crearemos un `.env.example` con nombres de variables *sin valores*, para documentar qué configuración se necesita sin exponer nada.
- **`auth.json`, `credentials.json`, `secrets.*`.** Hermes guarda credenciales en archivos de este tipo dentro de `~/.hermes`. Si alguna vez se copia uno aquí por error, Git no lo tomará.
- **`data/private/`.** Reservado para material real de la artista. Las pruebas usarán datos sintéticos fuera de esa carpeta.
- **`*.docx`.** Tus documentos de tesis viven en `~/Tesis/`, fuera del repo. Esta línea evita que una copia accidental termine versionada.
- **Cachés de Python (`__pycache__/`, `.pytest_cache/`…).** Se regeneran solos; versionarlos solo añade ruido.

### 6. Flujo de datos

- **Entrada:** cualquier archivo que exista en la carpeta del repo.
- **Transformación:** al ejecutar `git status` o `git add`, Git compara cada ruta con los patrones del `.gitignore`.
- **Salida:** los archivos que coinciden quedan invisibles para Git; el resto aparece como rastreable.

### 7. Comandos utilizados

**Primera parte (creación de archivos).** No se ejecutaron comandos; la inspección se hizo leyendo archivos:

- Listado recursivo de `~/Tesis/genevieve-os`.
- Lectura de `.git/HEAD` → `ref: refs/heads/main` (la rama actual es `main`).
- Lectura de `.git/config` → configuración local estándar, sin remoto.
- Observación de `.git/refs/heads/` vacía → no hay commits.
- Observación de que no existe `.git/index` → nada en staging.

**Segunda parte (verificación con Claude Code).** Todos estos comandos son de solo lectura, salvo los dos `git config` (que ejecutaste tú) y `git add`:

| Comando | Qué hace |
|---|---|
| `ls -la` | Lista todos los archivos, incluidos los ocultos (los que empiezan con `.`), con permisos y fechas. |
| `find . -path ./.git -prune -o -print` | Recorre la carpeta recursivamente sin entrar en `.git/` (`-prune` significa "no entres aquí"). |
| `git status` | Muestra la rama actual y qué archivos están untracked, modificados o en staging. |
| `git log --oneline -5` | Muestra los últimos commits, uno por línea. Aquí falla porque aún no hay ninguno. |
| `git remote -v` | Lista los remotos configurados. No había ninguno. |
| `git check-ignore -v <rutas>` | Dice qué línea del `.gitignore` afecta a cada ruta. Funciona con rutas que no existen, así que sirve para probar sin crear archivos. |
| `git config user.name "…"` / `git config user.email "…"` | **Ejecutados por ti.** Guardan tu identidad en `.git/config`, solo para este repo (sin `--global`). |
| `git config --local --get user.name` | Lee una opción. Termina con código 1 si la opción no existe. |
| `git var GIT_AUTHOR_IDENT` | Muestra la identidad que Git usará realmente como autor del próximo commit. |
| `python3 --version`, `git --version` | Muestran las versiones instaladas. |
| `git add .gitignore docs/GENEVIEVE_LEARNING_LOG.md` | Mete esos dos archivos en el staging area (el "carrito"). No crea el commit. |
| `git diff --cached --stat` | Resume qué hay en el staging area: qué archivos y cuántas líneas. |
| `git commit -F -` | Crea el commit y toma el mensaje de la entrada estándar (`-` significa "lee de lo que te paso", aquí con un *heredoc*). Útil para mensajes de varias líneas. |
| `git log --stat` | Muestra el historial con autor, fecha, mensaje y archivos tocados. |

### 8. Pruebas realizadas

| Comprobación | Resultado observado |
|---|---|
| Contenido del repo antes del cambio | Solo `.git/`. Ningún archivo del proyecto. |
| Commits existentes | Ninguno. |
| Remoto configurado | Ninguno. |
| Archivos tras el cambio | Solo `.gitignore` y `docs/GENEVIEVE_LEARNING_LOG.md`, además de `.git/`. |
| `git status` | `On branch main`, `No commits yet`, untracked: `.gitignore` y `docs/`. Coincide con lo esperado. |
| `git check-ignore -v`: rutas que **deben ignorarse** | `.env` (línea 10), `.env.local` (11), `auth.json` (17), `data/private/x.json` (24), `.venv/` (27) y `Genevieve OS.docx` (51) → todas ignoradas ✅ |
| `git check-ignore -v`: rutas que **no deben ignorarse** | `.env.example` coincide con la excepción `!` (línea 12), así que se rastrea. `data/synthetic/x.json` y `src/genevieve/__init__.py` no coinciden con ningún patrón ✅ |
| Identidad antes de configurarla | `user.name` y `user.email` vacíos, local y global. Un commit habría fallado. |
| Identidad después de configurarla | Local: `gennmtz <gennmtz@users.noreply.github.com>`. Global: sin configurar. `git var GIT_AUTHOR_IDENT` confirma que esa es la identidad que usará el commit ✅ |
| Entorno | Python 3.11.9 (python.org), Git 2.39.2 (Apple). |
| Staging antes del commit | 2 archivos, 253 líneas. La búsqueda de patrones de secretos solo encontró los ejemplos didácticos de esta bitácora. |
| Primer commit | `dff5f02`, autor `gennmtz`, 26 oct 2026 16:06 (-0600). Después, `git status` → `nothing to commit, working tree clean` ✅ |

### 9. Decisiones técnicas y alternativas

- **Crear `.gitignore` antes del primer commit** frente a añadirlo después: después es arriesgado, porque un archivo ya rastreado sigue rastreándose aunque luego se agregue al `.gitignore`.
- **`.gitignore` escrito a mano** frente a una plantilla genérica de GitHub: la plantilla de Python tiene más de 150 líneas; preferimos una lista corta que puedas leer y defender línea por línea.
- **Git hooks o escáneres de secretos** (p. ej. `gitleaks`): más robustos, pero añaden una dependencia. Lo dejamos 📋 para cuando haya integración con APIs.

### 10. Limitaciones, riesgos y pendientes

- `.gitignore` **no protege** archivos que ya estén rastreados ni secretos escritos dentro de código (`api_key = "..."`). La regla es: los secretos solo van en `.env`.
- Esta misma actualización de la bitácora (registrar el hash `dff5f02`) se hizo **después** del commit, así que entrará en el siguiente. Un commit no puede contener su propio hash, porque el hash se calcula a partir del contenido.
- La identidad se configuró **solo para este repo**. En otros repos, Git no sabrá quién eres hasta que la configures allí o con `--global`.
- El correo de la identidad queda grabado en cada commit. Si algún día el repo se hace público en GitHub, ese correo será visible. Una alternativa es el correo `noreply` que ofrece GitHub.
- En `~/Tesis/` existe `~$nevieve OS.docx`, el archivo de bloqueo que crea Word mientras un documento está abierto. Es inofensivo, está fuera del repo y, además, el patrón `~$*` lo ignoraría.
- 📋 Próximo: primer commit; luego Fase 1 (estructura Python, `pyproject.toml`, primera prueba).

### 11. Cómo reproducir y comprobar

En Terminal:

```bash
cd ~/Tesis/genevieve-os
git status
```

Resultado esperado (aproximado):

```text
On branch main

No commits yet

Untracked files:
  .gitignore
  docs/
```

Para comprobar que el `.gitignore` funciona, crea un archivo falso y verifica que Git lo ignora:

```bash
echo "FAKE=1" > .env
git status            # .env NO debe aparecer
git check-ignore -v .env   # muestra qué línea del .gitignore lo ignora
rm .env               # borra el archivo de prueba
```

### 12. Glosario incremental

| Término | Significado |
|---|---|
| Git | Sistema de control de versiones que guarda el historial del proyecto. |
| Repositorio | Carpeta del proyecto + su historial (`.git/`). |
| Commit | Fotografía con nombre del estado del proyecto. |
| Rama / branch | Línea de historial; etiqueta que apunta a un commit. |
| `main` | Nombre de la rama principal. |
| HEAD | Indicador de "dónde estás ahora" (qué rama/commit). |
| Staging area | Zona donde preparas qué entra en el próximo commit (`git add`). |
| Untracked | Archivo presente pero no vigilado por Git. |
| `.gitignore` | Lista de patrones que Git ignora. |
| Patrón glob | Forma de describir nombres con comodines, como `*.key`. |
| Secreto | Credencial que da acceso a un servicio (clave API, token). |
| Remoto | Copia del repo en otro lugar (p. ej. GitHub). |
| Datos sintéticos | Datos inventados y etiquetados como tales, usados para pruebas. |
| `git config` | Comando para leer o escribir la configuración de Git. |
| Configuración local / global | Local: solo este repo (`.git/config`). Global: todos tus repos (`~/.gitconfig`). La local tiene prioridad sobre la global. |
| Identidad de autor | Nombre y correo que Git graba en cada commit. |
| Hash de commit | Identificador único de un commit, calculado a partir de su contenido, autor, fecha y commit padre. `dff5f02` es la forma abreviada. |
| Working tree clean | Estado en el que los archivos de la carpeta coinciden exactamente con el último commit. |
| Código de salida (exit code) | Número que devuelve un comando al terminar: `0` significa éxito; cualquier otro valor, que algo falló o no se encontró. |

### 13. Preguntas de comprensión

1. **¿Por qué el `.gitignore` se crea antes del primer commit?**
   Porque si un secreto entra en un commit, queda en el historial aunque luego borres el archivo; y un archivo ya rastreado no deja de rastrearse solo por añadirlo al `.gitignore`.

2. **Si tienes `api_key = "sk-123"` dentro de `src/config.py`, ¿te protege el `.gitignore`?**
   No. El `.gitignore` ignora archivos enteros por su nombre; no revisa su contenido. Los secretos deben vivir solo en `.env`.

3. **¿Qué significa `!.env.example`?**
   Es una excepción: aunque `.env.*` se ignora, `.env.example` sí se rastrea, porque solo contendrá nombres de variables sin valores.

4. **¿Qué diferencia hay entre `data/private/` y los datos sintéticos de prueba?**
   `data/private/` guarda material real de la artista y nunca se versiona; los sintéticos son inventados, están etiquetados y se versionan para que las pruebas sean reproducibles.

5. **El repo tenía rama `main` pero ningún commit. ¿Cómo es posible?**
   Una rama es solo una etiqueta que apunta a un commit. `HEAD` dice "estoy en `main`", pero `main` aún no apunta a nada; se crea de verdad con el primer commit.

6. **¿Por qué configuraste tu identidad sin `--global`?**
   Para que solo afecte a este repo de tesis. La configuración local se guarda en `.git/config` y tiene prioridad sobre la global.

7. **¿`git add` crea un commit?**
   No. Solo mete archivos en el staging area. El commit se crea después, con `git commit`, y permite revisar antes qué va a entrar.

---

## Paso 1 — Base Python: paquete, entorno virtual y primera prueba

**Fecha:** 26 de octubre de 2026
**Fase:** 1 — Base Python
**Estado:** ✅ paquete instalado y 2 pruebas pasando · ✅ commit `714f951` creado y aprobado por ti (5 archivos, 305 líneas añadidas). Antes del commit se comprobó que el staging no contenía archivos ignorados ni patrones de secretos.

### 1. Objetivo en lenguaje sencillo

Crear el "esqueleto" de Genevieve como proyecto de Python: un paquete importable, un entorno aislado donde instalarlo y una prueba automática que confirme que todo funciona. Todavía no hay lógica de la artista; preparamos el terreno para que cada fase siguiente se pueda construir y probar con confianza.

### 2. Conceptos nuevos

**Módulo.** Un archivo `.py`. Lo que defines dentro (funciones, clases, variables) se puede usar desde otro archivo con `import`.

**Paquete.** Una carpeta de módulos que contiene un `__init__.py`. *Analogía:* un módulo es un capítulo y un paquete es el libro. `import genevieve` carga el libro ejecutando su `__init__.py`.

**Layout `src/`.** El paquete vive en `src/genevieve/`, no en la raíz del repo. Si estuviera en la raíz, Python podría importarlo directamente desde la carpeta actual aunque la instalación estuviera rota, y las pruebas pasarían "por casualidad". Con `src/`, la única forma de importarlo es instalándolo, así que los errores de empaquetado se detectan pronto.

**Entorno virtual (`.venv`).** Una copia aislada de Python con sus propias bibliotecas. *Analogía:* una cocina propia para este proyecto: los ingredientes que compres aquí (pytest) no se mezclan con los de tus otros proyectos ni con el Python del sistema. Si algo se rompe, borras `.venv/` y lo vuelves a crear en un minuto.

**pip.** El instalador de paquetes de Python. Descarga bibliotecas desde PyPI (el repositorio público de paquetes de Python) y las instala en el entorno que lo ejecuta.

**`pyproject.toml`.** El archivo estándar (PEP 621) que describe el proyecto: nombre, versión, versión de Python requerida, dependencias y configuración de herramientas. TOML es un formato de configuración legible por personas, con secciones entre corchetes (`[project]`).

**Build backend.** La herramienta que convierte tu carpeta `src/` en algo instalable (un *wheel*). Usamos setuptools. pip la descarga automáticamente cuando hace falta.

**Wheel (`.whl`).** Un paquete Python ya listo para instalar; es un archivo zip con un nombre estandarizado.

**Instalación editable (`pip install -e`).** En lugar de copiar el código al entorno, pip deja un "enlace" a `src/`. *Analogía:* un acceso directo en lugar de una fotocopia. Si editas `src/genevieve/__init__.py`, el cambio se ve inmediatamente, sin reinstalar.

**Dependencias opcionales (`[dev]`).** Grupos de dependencias que solo se instalan si los pides. `pip install -e ".[dev]"` significa "instala este proyecto (`.`) más el grupo `dev`". pytest solo hace falta para desarrollar, no para usar Genevieve.

**`__version__`.** Una convención de Python: una variable de texto en el paquete con su número de versión.

**Metadatos de instalación.** Al instalar, pip guarda información del paquete (nombre, versión, dependencias) en una carpeta `*.egg-info` o `*.dist-info`. `importlib.metadata.version("genevieve")` la lee.

**pytest.** Biblioteca de pruebas. Busca archivos `test_*.py`, ejecuta las funciones que empiezan por `test_` y comprueba cada `assert`. Si un `assert` es falso, la prueba falla y te dice por qué.

**Smoke test.** Prueba mínima que verifica que el sistema arranca, sin probar lógica. El nombre viene de la electrónica: enciendes el aparato y compruebas que no salga humo.

**Versionado semántico (`0.1.0`).** `MAYOR.MENOR.PARCHE`. Un `0` como versión mayor indica "en desarrollo, la interfaz puede cambiar".

### 3. Componente creado y relación con la arquitectura

```text
GENEVIEVE (paquete src/genevieve)      ← creado en este paso, todavía vacío
├── Modelo de artista                  📋 Fase 2
├── Publicaciones y métricas           📋 Fase 3
├── Análisis                           📋 Fase 4
└── Recomendaciones y aprobaciones     📋 Fase 5
        |
        v
HERMES AGENT                           📋 Fase 6 (sin conexión todavía)
```

El paquete es el lugar donde vivirá toda la **lógica determinista** de Genevieve: el código Python que siempre da el mismo resultado con la misma entrada y que se puede probar sin LLM. Hermes llamará a esta lógica más adelante; no al revés. Las pruebas (`tests/`) son la red de seguridad para cada fase siguiente.

### 4. Archivos creados o modificados

| Archivo | Responsabilidad |
|---|---|
| `pyproject.toml` | Describe el proyecto, cómo construirlo, sus dependencias y dónde están las pruebas. |
| `src/genevieve/__init__.py` | Convierte la carpeta en paquete. Contiene un docstring y `__version__ = "0.1.0"`. |
| `tests/test_smoke.py` | Dos pruebas: que el paquete se importa y que su versión coincide con la instalada. |
| `README.md` | Propósito del repo, cómo configurarlo y cómo ejecutar las pruebas. |
| `docs/GENEVIEVE_LEARNING_LOG.md` | Se añade este Paso 1. |

Generados y **no versionados** (los ignora el `.gitignore`): `.venv/`, `.pytest_cache/` y `src/genevieve.egg-info/`.

### 5. Explicación del código y decisiones importantes

**`pyproject.toml`, sección por sección:**

- `[build-system]`: le dice a pip "para construir este proyecto, descarga `setuptools>=61` y usa su backend". La versión 61 es la primera que entiende `pyproject.toml` completo.
- `[project]`: la ficha técnica.
  - `requires-python = ">=3.11"` hace que pip se niegue a instalarlo en un Python más viejo.
  - `dependencies = []`: Genevieve aún no necesita bibliotecas externas para funcionar.
  - `readme = "README.md"`: el README forma parte de los metadatos. Por eso tuvo que existir **antes** de instalar; si no, pip falla.
- `[project.optional-dependencies] dev = ["pytest>=8"]`: pytest solo para desarrollo.
- `[tool.setuptools.packages.find] where = ["src"]`: le indica a setuptools que busque paquetes dentro de `src/`.
- `[tool.pytest.ini_options] testpaths = ["tests"]`: pytest solo busca pruebas en `tests/`, para no recorrer `.venv/` por error.

**`tests/test_smoke.py`:**

- `test_paquete_se_importa`: si `import genevieve` fallara, el archivo entero ni siquiera cargaría. La prueba confirma además que el módulo importado es el correcto.
- `test_version_coincide_con_pyproject`: la versión aparece en **dos** lugares (`pyproject.toml` y `__init__.py`). Esta prueba compara `__version__` con la versión que pip registró al instalar. Si un día cambias una y olvidas la otra, la prueba falla. Es un ejemplo pequeño de una idea importante para la tesis: **las pruebas detectan inconsistencias que una persona olvidaría revisar**.

### 6. Flujo de datos

```text
pyproject.toml + src/genevieve/
        │  pip install -e ".[dev]"
        ▼
setuptools construye un wheel "editable" ──► .venv/ (enlace a src/ + metadatos versión 0.1.0)
        │  pytest
        ▼
tests/test_smoke.py importa genevieve desde .venv → enlace → src/genevieve/__init__.py
        │
        ▼
Resultado: 2 passed
```

### 7. Comandos utilizados

| Comando | Qué hace |
|---|---|
| `python3 -c "import venv, ensurepip"` | Comprueba (solo lectura) que el módulo de entornos virtuales está disponible. |
| `which -a python3` | Lista todos los `python3` del sistema en orden de prioridad. Encontró 3.11, 3.14, `/usr/local/bin` y `/usr/bin`. |
| `python3.11 -m venv .venv` | Crea el entorno virtual con Python 3.11 explícitamente. `-m` ejecuta un módulo como programa. |
| `.venv/bin/python -m pip install -e ".[dev]"` | Instala Genevieve (editable) y pytest **dentro** de `.venv`. Llamar al Python de `.venv` directamente evita depender de "activar" el entorno. |
| `.venv/bin/python -m pytest -v` | Ejecuta las pruebas; `-v` (*verbose*) muestra cada prueba por nombre. |
| `.venv/bin/python -c "import genevieve; print(genevieve.__file__)"` | Muestra desde qué archivo se importó el paquete, para confirmar la instalación editable. |
| `git status --short --ignored` | Lista también los archivos ignorados (marcados con `!!`). |

### 8. Pruebas realizadas y resultados observados

| Comprobación | Resultado |
|---|---|
| Python del entorno | `Python 3.11.9` |
| Instalación | `Successfully installed genevieve-0.1.0 iniconfig-2.3.1 packaging-26.3 pluggy-1.7.0 pygments-2.21.0 pytest-9.1.1` |
| `pytest -v` | `test_paquete_se_importa PASSED`, `test_version_coincide_con_pyproject PASSED`, **`2 passed in 0.02s`**, código de salida 0 ✅ |
| Origen del import | `/Users/genn/Tesis/genevieve-os/src/genevieve/__init__.py` → la instalación editable funciona ✅ |
| Archivos ignorados | `.venv/`, `.pytest_cache/` y `src/genevieve.egg-info/` aparecen como `!!` → no entrarán en Git ✅ |
| Untracked | `README.md`, `pyproject.toml`, `src/genevieve/__init__.py`, `tests/test_smoke.py`, más la bitácora modificada. Nada inesperado ✅ |

Nota: pip mostró un aviso de que existe una versión más nueva de pip (26.2.2). No es un error y no lo actualizamos para no hacer cambios fuera del plan.

### 9. Decisiones técnicas y alternativas

| Decisión | Alternativas | Por qué |
|---|---|---|
| `venv` + `pip` | Poetry, uv, conda | Vienen con Python; menos herramientas que aprender y que justificar en la tesis. |
| setuptools | hatchling, flit | Es el backend más extendido y documentado. |
| pytest | `unittest` (incluido en Python) | Sintaxis más simple (`assert`) y es el estándar de facto. Cuesta una dependencia, aunque solo de desarrollo. |
| Layout `src/` | Paquete en la raíz | Obliga a probar el paquete instalado y evita falsos positivos. |
| `python3.11` explícito | `python3` | Hay varios Python en el Mac; ser explícito hace el entorno reproducible. |
| Versión duplicada + prueba que la vigila | Versión dinámica leída por setuptools | Más simple de explicar; la prueba compensa el riesgo de la duplicación. |

### 10. Limitaciones, riesgos y pendientes

- Las pruebas **no** prueban lógica de Genevieve, porque todavía no existe.
- La instalación necesitó internet (PyPI). Las versiones exactas de las dependencias no están fijadas (`pytest>=8`), así que una reinstalación futura podría traer versiones distintas. Para la tesis convendrá registrar las versiones exactas (por ejemplo, con `pip freeze`) cuando haya resultados que reproducir. 📋
- Sin linter ni formateador (ruff, black). 📋 Opcional.
- 📋 Próximo: Fase 2, modelo de artista con datos sintéticos y pruebas de validación.

### 11. Cómo reproducir y comprobar

Desde cero (o después de borrar `.venv/`):

```bash
cd ~/Tesis/genevieve-os
python3.11 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
.venv/bin/python -m pytest -v
```

Resultado esperado: `2 passed`.

**Experimento para entender la prueba de versión:** cambia `__version__` a `"0.2.0"` en `src/genevieve/__init__.py`, ejecuta `pytest` y observa cómo falla `test_version_coincide_con_pyproject` y qué te muestra. Después devuélvela a `"0.1.0"`.

### 12. Glosario incremental

| Término | Significado |
|---|---|
| Módulo | Archivo `.py` importable. |
| Paquete | Carpeta de módulos con `__init__.py`. |
| `__init__.py` | Archivo que convierte una carpeta en paquete; se ejecuta al importarlo. |
| Layout `src/` | Organización donde el paquete vive en `src/` para obligar a instalarlo antes de probarlo. |
| Entorno virtual | Python aislado con sus propias bibliotecas (`.venv/`). |
| pip | Instalador de paquetes de Python. |
| PyPI | Repositorio público de paquetes de Python. |
| `pyproject.toml` | Archivo estándar de configuración del proyecto. |
| TOML | Formato de configuración legible, con secciones entre corchetes. |
| Build backend | Herramienta que construye el paquete instalable (aquí, setuptools). |
| Wheel | Paquete Python listo para instalar (`.whl`). |
| Instalación editable | Instalación que enlaza a `src/` en vez de copiar el código. |
| Dependencia opcional | Grupo de dependencias que solo se instala si se pide (`[dev]`). |
| Metadatos | Información del paquete que pip registra al instalarlo. |
| pytest | Biblioteca para escribir y ejecutar pruebas. |
| `assert` | Instrucción que falla si la condición es falsa. |
| Smoke test | Prueba mínima de que el sistema arranca. |
| Versionado semántico | Esquema `MAYOR.MENOR.PARCHE`. |
| Lógica determinista | Código que con la misma entrada siempre produce la misma salida. |

### 13. Preguntas de comprensión

1. **¿Por qué el código está en `src/genevieve/` y no en `genevieve/` directamente?**
   Para que las pruebas solo funcionen si el paquete está bien instalado. Sin `src/`, Python podría importarlo desde la carpeta actual y ocultar errores de empaquetado.

2. **¿Qué pasa si editas `src/genevieve/__init__.py`? ¿Hay que reinstalar?**
   No. La instalación es editable: `.venv` apunta a `src/`, así que el cambio se ve de inmediato. Solo hay que reinstalar si cambias `pyproject.toml` (por ejemplo, la versión o las dependencias).

3. **¿Por qué pytest está en `[dev]` y no en `dependencies`?**
   Porque solo se necesita para desarrollar y probar, no para usar Genevieve.

4. **¿Por qué `.venv/` no se sube a Git?**
   Contiene miles de archivos que se regeneran con dos comandos y que dependen de tu máquina. Lo que se versiona es la receta (`pyproject.toml`), no el resultado.

5. **¿Qué detecta `test_version_coincide_con_pyproject`?**
   Que la versión de `__init__.py` y la de `pyproject.toml` (registrada al instalar) sean iguales. Si alguien cambia una y olvida la otra, la prueba falla.

6. **¿Por qué ejecutamos `.venv/bin/python -m pytest` en vez de solo `pytest`?**
   Para estar seguros de usar el Python y el pytest del entorno virtual, sin depender de haberlo "activado" y sin confundirlo con los otros Python del Mac.

---

## Paso 2 — Modelo de artista: estructura, validación y perfil sintético

**Fecha:** 27 de octubre de 2026
**Fase:** 2 — Modelo de artista
**Estado:** ✅ modelo, validación y carga JSON implementados; 23 pruebas pasando · ✅ commit `9ffb8a2` creado y aprobado por ti (6 archivos, 1208 líneas añadidas). Antes del commit se comprobó que el staging no contenía archivos ignorados ni patrones de secretos, y que el JSON declara `"data_origin": "synthetic"`.

### 1. Objetivo en lenguaje sencillo

Que Genevieve pueda leer un archivo con la descripción de la artista (quién es, qué quiere lograr, qué nunca debe hacerse con su obra, qué proyectos y materiales tiene) y que **rechace** con un mensaje claro cualquier perfil incompleto o incoherente. Es la primera pieza de lógica real y la base de las recomendaciones: en la Fase 5, toda recomendación tendrá que citar objetivos, materiales y límites definidos aquí.

### 2. Conceptos nuevos

**JSON.** Formato de texto para datos estructurados: objetos `{ "clave": valor }`, listas `[ ... ]`, textos, números, `true`/`false` y `null`. No admite comentarios. Python lo convierte en diccionarios y listas con `json.loads()`.

**Diccionario (`dict`).** Estructura de Python con pares clave → valor, como `{"name": "A"}`. Es lo que se obtiene al leer un objeto JSON.

**Modelo de datos.** La definición de qué forma tiene la información: qué campos hay, de qué tipo y cuáles son obligatorios. *Analogía:* un formulario oficial. El JSON es el formulario lleno; el modelo dice qué casillas existen y cuáles no se pueden dejar en blanco.

**Validación.** Comprobar que unos datos cumplen el modelo **antes** de usarlos. *Analogía:* la revisión en aduana: si algo no está en regla, no entra.

**`dataclass`.** Clase que solo guarda datos. El decorador `@dataclass` escribe automáticamente el constructor, la comparación `==` y la representación en texto.

**Decorador.** La línea con `@` encima de una clase o función, que la modifica. `@dataclass` toma una clase simple y le añade funcionalidad.

**Inmutabilidad (`frozen=True`).** El objeto no se puede modificar después de crearlo. Por eso las listas se guardan como **tuplas** (`tuple`), que tampoco se pueden modificar.

**Type hints (anotaciones de tipo).** Notas como `name: str` o `tags: tuple[str, ...]` que documentan qué tipo de dato se espera. Python no las comprueba al ejecutar; las comprobamos nosotros en la validación.

**`None`.** El valor de Python para "no hay nada". `str | None` significa "texto o nada".

**Excepción.** Error que interrumpe la ejecución y "sube" hasta que alguien lo atrapa con `try/except`. `raise` lanza una excepción.

**Excepción personalizada.** Un tipo de error propio, como `ProfileValidationError`. Permite distinguir "el perfil está mal" de cualquier otro fallo.

**Integridad referencial.** Que una referencia apunte a algo que existe. Si un material dice `project_id: "P-99"`, el proyecto P-99 tiene que existir en el perfil.

**Conjunto (`set`, `frozenset`).** Colección sin orden y sin repetidos. La resta de conjuntos (`A - B`) da los elementos de A que no están en B; la usamos para encontrar campos que faltan o que sobran.

**Expresión regular.** Patrón para describir texto. `[a-z]{2}` significa "exactamente dos letras minúsculas".

**Función como argumento.** En Python, una función o una clase se puede pasar como valor. `_object_list(..., _parse_material)` recibe la función que sabe leer cada elemento.

**Prueba negativa.** Prueba que comprueba que el sistema **rechaza** lo que debe rechazar.

**`pytest.raises`.** Bloque `with` que exige que el código de dentro lance un error concreto; si no lo lanza, la prueba falla.

**`tmp_path`.** Carpeta temporal que pytest crea para una prueba y borra después. Sirve para crear archivos de prueba sin ensuciar el repo.

**Guardrail.** Regla que limita lo que el sistema puede hacer, independientemente de lo que "quiera" el modelo de IA.

**UTF-8.** Forma estándar de guardar texto con acentos y eñes en un archivo.

### 3. Componente creado y relación con la arquitectura

```text
GENEVIEVE (src/genevieve)
├── Modelo de artista          ✅ artist.py (este paso)
│   ├── identidad, idiomas, audiencia
│   ├── objetivos              → se citarán en cada recomendación (Fase 5)
│   ├── límites (obligatorios) → filtro inviolable de recomendaciones (Fase 5)
│   ├── preferencias           → advertencias, no prohibiciones (Fase 5)
│   └── proyectos y materiales → "material fuente" de cada recomendación
├── Publicaciones y métricas   📋 Fase 3
├── Análisis                   📋 Fase 4
└── Recomendaciones            📋 Fase 5
```

Corresponde a "Modelo de artista" y "Límites, permisos y aprobaciones" de la arquitectura. Es **lógica determinista**: no usa LLM, y el mismo archivo siempre produce el mismo resultado.

**Conexión con la pregunta de investigación.** Los límites son obligatorios e inviolables y están separados de las preferencias (flexibles). Así, la autoridad de la artista queda escrita en reglas explícitas que el sistema hará cumplir, en lugar de depender del criterio de un LLM.

### 4. Archivos creados o modificados

| Archivo | Responsabilidad |
|---|---|
| `src/genevieve/artist.py` | Modelo (7 clases), validación y las funciones públicas `load_artist_profile()` y `parse_artist_profile()`. |
| `tests/test_artist.py` | 21 pruebas: casos válidos, guardrails, estructura, valores, identificadores y carga desde archivo. |
| `tests/test_smoke.py` | Solo se añadieron comentarios. |
| `data/synthetic/artist_profile.json` | Perfil ficticio "Artista Sintética A": 2 objetivos, 3 límites, 2 preferencias, 2 proyectos y 5 materiales. |
| `data/synthetic/README.md` | Declara que los datos son inventados (JSON no admite comentarios) y describe el contenido. |
| `docs/GENEVIEVE_LEARNING_LOG.md` | Se añade este Paso 2 y se registra el hash de la Fase 1. |

### 5. Explicación del código y decisiones importantes

`artist.py` tiene cinco secciones; cada función está comentada en el propio archivo.

1. **Constantes:** `MATERIAL_KINDS`, `DATA_ORIGINS` y `_LANGUAGE_CODE`. Son las listas cerradas de valores permitidos.
2. **Modelo:** `Goal`, `Boundary`, `Preference`, `Project`, `Material` y `ArtistProfile`. Solo guardan datos.
3. **API pública:**
   - `load_artist_profile(path)` lee el archivo como UTF-8, convierte el JSON en diccionario y llama a `parse_artist_profile()`. Si el JSON está mal formado, lanza `ProfileValidationError` con la línea y columna. Si el archivo no existe, deja pasar `FileNotFoundError`: no es un perfil inválido, sino una ruta equivocada.
   - `parse_artist_profile(data)` valida en seis pasos y se detiene en el primer error:
     1. Campos que faltan o sobran.
     2. Al menos un límite.
     3. Idiomas.
     4. `data_origin`.
     5. Que cada material apunte a un proyecto existente.
     6. Construir el objeto.
4. **Lectores por tipo:** `_parse_described`, `_parse_goal`, `_parse_boundary`, `_parse_preference`, `_parse_project` y `_parse_material`. Cada uno valida un tipo de objeto.
5. **Utilidades:** `_join`, `_check_keys`, `_text`, `_optional_text`, `_text_list` y `_object_list`. Son comprobaciones pequeñas que se reutilizan en todo el archivo.

**Decisiones de diseño:**

| Decisión | Por qué |
|---|---|
| Límites obligatorios (≥1) | Los guardrails son parte central del modelo, no un extra. *Decisión tuya.* |
| Límites inviolables y preferencias separadas | Distinguir lo que nunca se hace de lo que se prefiere. Por eso los límites no tienen tipo `hard`/`soft`. *Decisión tuya.* |
| Sin campo de referencias a otros artistas | Evitar que Genevieve tienda a imitar o plagiar el trabajo de otras personas. Lo protege la regla de campos desconocidos y una prueba. *Decisión tuya.* |
| Campos desconocidos rechazados | Una errata como `"tittle"` no se pierde en silencio. |
| `boundaries` se comprueba aparte | Para dar un mensaje explícito sobre el guardrail en vez de "falta un campo". |
| Mensajes con ruta (`materials[0].kind`) | Para encontrar el error en el archivo sin adivinar. |
| Textos sin espacios sobrantes | Para que `" mar "` y `"mar"` no cuenten como valores distintos. |
| `project.kind` y `project.status` en texto libre | No inventar categorías sin saber cómo describe sus proyectos una artista real. |
| Identificadores en inglés; comentarios, mensajes y pruebas en español | Estándar del sector para el código; español para que tú lo mantengas. |
| **Todo el código comentado explícitamente** | *Petición tuya:* poder mantenerlo sola en el futuro. A partir de este paso es una regla del proyecto. |

**Material M-03 a propósito.** La demo de una canción sin terminar choca con el límite B-02 ("No publicar fragmentos de canciones sin terminar"). Está ahí para probar en la Fase 5 que Genevieve nunca la recomienda.

### 6. Flujo de datos

```text
data/synthetic/artist_profile.json  (texto)
        │  load_artist_profile(): Path.read_text(encoding="utf-8")
        ▼
texto JSON
        │  json.loads()          ── JSON roto ──► ProfileValidationError (línea y columna)
        ▼
dict de Python
        │  parse_artist_profile(): 6 pasos de validación
        │                        ── perfil inválido ──► ProfileValidationError (ruta del campo)
        ▼
ArtistProfile (inmutable, con tuplas y objetos del modelo)
```

### 7. Comandos utilizados

| Comando | Qué hace |
|---|---|
| `.venv/bin/python -m pytest -v` | Ejecuta todas las pruebas mostrando cada una. |
| `.venv/bin/python -m pytest -q` | Igual, pero en modo resumido (`-q`, *quiet*). |
| `.venv/bin/python - <<'EOF' ... EOF` | Ejecuta un pequeño script de Python escrito directamente en la terminal (*heredoc*). Se usó para ver mensajes de error reales fuera de pytest. |

No se instaló ninguna dependencia nueva.

### 8. Pruebas realizadas y resultados observados

| Momento | Resultado |
|---|---|
| Sub-paso 2a (modelo y validación) | `18 passed in 0.09s` |
| Tras añadir comentarios (sin cambiar lógica) | `18 passed in 0.12s` |
| Sub-paso 2b (carga JSON y perfil sintético) | **`23 passed in 0.12s`**, código de salida 0 ✅ |

Pruebas de `test_artist.py` (21):

| Grupo | Pruebas |
|---|---|
| Casos válidos | Perfil válido se carga; campos opcionales con valores por defecto; perfil inmutable. |
| Guardrails | Sin `boundaries`; `boundaries` vacío; campo `references` rechazado. |
| Estructura y tipos | Falta un campo obligatorio; falta `data_origin`; `data_origin` inválido; tipo incorrecto; errata en un objeto anidado. |
| Valores | Idioma inválido; `kind` de material inválido; tags duplicados. |
| Identificadores | IDs duplicados; material con proyecto inexistente. |
| Carga desde archivo | Perfil sintético carga (y sus acentos se leen bien); ruta como texto; JSON mal formado; contenido inválido en archivo; archivo inexistente. |

Mensajes reales observados fuera de pytest:

```text
boundaries: el perfil debe declarar al menos un límite creativo
perfil: se esperaba un objeto
<ruta>/roto.json: JSON inválido en la línea 4, columna 3: Expecting ',' delimiter
```

### 9. Decisiones técnicas y alternativas

| Decisión | Alternativas | Por qué esta |
|---|---|---|
| `dataclasses` + validación escrita a mano | pydantic, JSON Schema | Sin dependencias nuevas; cada regla es código visible y defendible. Coste: más líneas. Si la validación se vuelve repetitiva en fases posteriores, se puede reevaluar pydantic. |
| Detenerse en el primer error | Acumular todos los errores | Más simple de escribir, probar y entender. |
| JSON para el perfil | YAML, CSV | JSON viene con Python y representa bien objetos anidados. CSV no sirve para listas dentro de objetos. YAML necesitaría una dependencia. |
| `FileNotFoundError` sin convertir | Convertirlo en `ProfileValidationError` | Una ruta equivocada no es un perfil inválido; mezclarlos ocultaría la causa. |

### 10. Limitaciones, riesgos y pendientes

- Solo se muestra **el primer** error de un perfil; corregir uno puede revelar el siguiente.
- La parte final del mensaje de JSON roto ("Expecting ',' delimiter") la genera Python y viene en inglés.
- La validación comprueba **forma**, no **significado**. No sabe si un límite está bien redactado ni si dos límites se contradicen.
- No se comprueba que los materiales existan como archivos: el perfil solo los **describe**. Leer imágenes, audio o video es una capacidad 💭 hipotética, fuera del MVP.
- La procedencia (`provenance`) es texto libre; no se verifican derechos de uso.
- El perfil es estático: todavía no se actualiza con el feedback de la artista. 📋 Fase 5.
- 📋 Guardrail en Fase 5: impedir recomendaciones que pidan imitar el estilo de otra persona artista.
- 📋 Próximo: Fase 3, publicaciones y métricas.

### 11. Cómo reproducir y comprobar

```bash
cd ~/Tesis/genevieve-os
.venv/bin/python -m pytest -v
```

Resultado esperado: `23 passed`.

Cargar el perfil a mano y explorarlo:

```bash
.venv/bin/python -c "from genevieve.artist import load_artist_profile; p = load_artist_profile('data/synthetic/artist_profile.json'); print(p.name, [b.description for b in p.boundaries])"
```

**Experimento:** copia `data/synthetic/artist_profile.json` a `data/private/prueba.json` (Git lo ignora). Rómpelo de distintas formas: borra un límite, cambia un `project_id` o añade `"references"`. Cárgalo con el comando de arriba (cambiando la ruta) y lee cada mensaje de error.

### 12. Glosario incremental

| Término | Significado |
|---|---|
| JSON | Formato de texto para datos estructurados; no admite comentarios. |
| Diccionario (`dict`) | Estructura clave → valor de Python. |
| Modelo de datos | Definición de qué campos existen, de qué tipo y cuáles son obligatorios. |
| Validación | Comprobar que los datos cumplen el modelo antes de usarlos. |
| `dataclass` | Clase de datos con constructor y comparación generados automáticamente. |
| Decorador | Línea con `@` que modifica la clase o función de debajo. |
| Inmutable / `frozen` | Que no se puede modificar después de crearse. |
| Tupla (`tuple`) | Secuencia inmutable, como una lista que no se puede cambiar. |
| Type hint | Anotación del tipo esperado (`name: str`). |
| `None` | Valor que representa "no hay nada". |
| Excepción | Error que interrumpe la ejecución; se lanza con `raise`. |
| `try` / `except` | Bloque para atrapar una excepción y reaccionar a ella. |
| Integridad referencial | Que cada referencia apunte a algo que existe. |
| Conjunto (`set`) | Colección sin orden y sin repetidos. |
| Expresión regular | Patrón para describir texto. |
| Prueba negativa | Prueba que verifica que algo inválido se rechaza. |
| `pytest.raises` | Exige que un bloque de código lance un error concreto. |
| `tmp_path` | Carpeta temporal de pytest para una prueba. |
| Guardrail | Regla que limita lo que el sistema puede hacer. |
| UTF-8 | Codificación estándar de texto con acentos. |
| API pública | Funciones pensadas para usarse desde fuera de un módulo. |
| Heredoc | Forma de pasar varias líneas de texto a un comando en la terminal. |

### 13. Preguntas de comprensión

1. **¿Por qué `boundaries` está en `_PROFILE_OPTIONAL` si es obligatorio?**
   Para comprobarlo aparte y dar un mensaje explícito sobre el guardrail ("el perfil debe declarar al menos un límite creativo"), que cubre tanto el campo ausente como la lista vacía.

2. **¿Qué diferencia hay entre un límite y una preferencia?**
   Un límite es inviolable: una recomendación que lo contradiga se descartará. Una preferencia es flexible: se puede contradecir, pero hay que señalarlo y justificarlo para que la artista decida.

3. **¿Por qué la comprobación de `project_id` está en `parse_artist_profile()` y no en `_parse_material()`?**
   Porque `_parse_material()` solo conoce un material; únicamente `parse_artist_profile()` tiene la lista completa de proyectos.

4. **¿Por qué se guardan tuplas y no listas?**
   Porque `frozen=True` impide reasignar un campo, pero una lista se podría modificar por dentro con `.append()`. Una tupla no.

5. **Si escribes `"tittle"` en lugar de `"title"`, ¿qué pasa?**
   El perfil se rechaza: primero porque falta `title` y, si no faltara, porque `tittle` es un campo desconocido.

6. **¿Por qué un archivo inexistente no lanza `ProfileValidationError`?**
   Porque el problema es la ruta, no el perfil. Mezclar ambos errores ocultaría la causa real.

7. **¿Para qué existe el material M-03 en el perfil sintético?**
   Choca a propósito con el límite B-02. Servirá en la Fase 5 para comprobar que Genevieve nunca recomienda publicar algo que viola un límite.

---

## Paso 3 — Publicaciones, métricas y estadísticas descriptivas

**Fecha:** 27 de octubre de 2026
**Fase:** 3 — Publicaciones y métricas
**Estado:** ✅ modelo de publicaciones, carga JSON, comprobación contra el perfil y estadísticas implementados; 98 pruebas pasando · ✅ commit `4de9aae` creado y aprobado por ti (10 archivos, 2720 líneas añadidas y 206 eliminadas). Antes del commit se comprobó que el staging no contenía archivos ignorados ni patrones de secretos, que las 12 publicaciones declaran `"data_origin": "synthetic"` y que las pruebas pasaban.

### 1. Objetivo en lenguaje sencillo

Que Genevieve pueda leer el historial de publicaciones de Instagram con sus métricas y resumir **qué pasó**: cuántos datos hay, cuántos faltan, la media, la mediana, el mínimo y el máximo de cada métrica. Todo ello sin inventar datos y sin confundir "no sabemos" con "cero".

Se separan dos cosas:
- **Contenido publicado (`Post`):** qué, cuándo, en qué formato y con qué material.
- **Desempeño observado (`PostMetrics`):** qué números obtuvo y cuándo se midieron.

Esta fase es **descriptiva**: no explica por qué una publicación funcionó mejor que otra ni predice nada.

### 2. Conceptos nuevos

**Faltante frente a cero.** `null` en el JSON (o `None` en Python) significa "no sabemos el valor". `0` significa "lo medimos y fue cero". Tratar un faltante como 0 bajaría la media y produciría conclusiones falsas.
*Analogía:* un alumno que no hizo un examen no tiene un 0; tiene "sin calificación". Promediarlo como 0 castiga un dato que no existe.

**ISO 8601.** Estándar para escribir fechas y horas como texto: `2026-10-20T19:30:00-06:00` (año-mes-día, "T", hora y diferencia con UTC).

**Zona horaria / fecha "consciente" (*aware*) e "ingenua" (*naive*).** Una fecha con zona horaria dice en qué lugar del mundo ocurrió; una sin zona es ambigua. `-06:00` es la hora de Ciudad de México.

**UTC.** Hora de referencia mundial. `-06:00` significa "seis horas menos que UTC".

**`datetime`.** Tipo de Python para fechas con hora. Se pueden comparar (`<`) y restar.

**`bool` es una subclase de `int`.** En Python, `True` vale 1 y `False` vale 0 (`True + 1 == 2`). Por eso, al validar números, los booleanos se excluyen a propósito.

**Serie temporal.** Lista de valores ordenados en el tiempo. Aquí, puntos a lo largo de un reel: "en el segundo 5, seguía viendo el 62 %".

**Curva de retención.** Qué porcentaje de la audiencia sigue viendo un video en cada segundo. Puede subir por las repeticiones.

**Proporción.** Número entre 0 y 1 que representa una parte del total: 0.71 = 71 %.

**Error de redondeo en decimales (punto flotante).** La computadora guarda la mayoría de los decimales de forma aproximada. En Python, `0.33 + 0.56 + 0.11` da `1.0000000000000002`. Por eso se usa un margen de tolerancia al comparar.

**Herencia de excepciones.** `PostValidationError` hereda de `ValidationError`: `except ValidationError` atrapa ambos tipos de error y `except PostValidationError` solo el de publicaciones.

**Fuente única de verdad (*single source of truth*).** Que una regla esté definida en un solo lugar y todos los módulos la consulten allí. Ejemplo: `METRIC_FORMATS`.

**Refactorización.** Cambiar la organización del código sin cambiar su comportamiento. Se comprueba con las pruebas existentes, que deben seguir pasando sin modificarlas.

**Estadística descriptiva.** Resúmenes de lo que hay en los datos (media, mediana...), sin inferir causas ni predecir.

**n.** Cantidad de datos usados en un cálculo. Siempre debe reportarse: no es lo mismo una media de 3 datos que de 300.

**Media.** Suma de los valores entre n. Sensible a los valores extremos.

**Mediana.** El valor central de los datos ordenados; con n par, el promedio de los dos centrales. Resiste los valores extremos.
*Ejemplo:* con alcances de 100, 110, 120 y 5000, la media es 1332.5, pero la mediana es 115, que describe mejor lo "típico".

**Comprensión de diccionario / conjunto.** Forma corta de crear un diccionario o un conjunto con un bucle: `{n: f(n) for n in nombres}`, `{p.id for p in proyectos}`.

**Desempaquetado (`**`).** `f(**d)` pasa cada entrada del diccionario `d` como argumento con nombre. `{**a, **b}` une diccionarios.

**`getattr`.** Lee un atributo cuyo nombre está en una variable: `getattr(m, "likes")` equivale a `m.likes`.

**`pytest.approx`.** Compara decimales con un pequeño margen de error.

**Prueba de consistencia.** Prueba que vigila que dos partes del código sigan sincronizadas, por ejemplo, que la tabla de métricas cubra todos los campos de `PostMetrics`.

### 3. Componente creado y relación con la arquitectura

```text
GENEVIEVE (src/genevieve)
├── validation.py     ✅ herramientas de validación compartidas (nuevo)
├── artist.py         ✅ modelo de artista (Fase 2; ahora usa validation.py)
├── posts.py          ✅ publicaciones y métricas (este paso)
│     └── check_posts_against_profile() ── enlaza con artist.py
├── stats.py          ✅ estadísticas descriptivas (este paso)
├── Análisis          📋 Fase 4: comparaciones con advertencias de muestra
└── Recomendaciones   📋 Fase 5
```

Corresponde a "Análisis de contenido y desempeño" de la arquitectura. Todo es **lógica determinista en Python**, sin LLM: los números que use Genevieve en el futuro saldrán de aquí y serán reproducibles. Separar este cálculo del razonamiento del LLM evita que el modelo "invente" estadísticas.

### 4. Archivos creados o modificados

| Archivo | Responsabilidad |
|---|---|
| `src/genevieve/validation.py` 🆕 | Error base `ValidationError` y comprobaciones compartidas: campos, textos, listas, ids únicos, booleanos, conteos, números, fechas con zona horaria y lectura de JSON. |
| `src/genevieve/artist.py` ✏️ | Usa `validation.py` en lugar de sus funciones privadas. Mismo comportamiento y mismos mensajes. |
| `src/genevieve/posts.py` 🆕 | `Post`, `PostMetrics`, curvas, audiencia, la tabla `METRIC_FORMATS`, `load_posts`, `parse_posts`, `parse_post` y `check_posts_against_profile`. |
| `src/genevieve/stats.py` 🆕 | `MetricSummary`, `summarize_metric`, `summarize_all`, `summarize_by_format`, `count_by_format` y `describe`. |
| `tests/test_posts.py` 🆕 | 56 pruebas de publicaciones. |
| `tests/test_stats.py` 🆕 | 19 pruebas de estadísticas. |
| `data/synthetic/posts.json` 🆕 | 12 publicaciones ficticias con casos especiales a propósito. |
| `data/synthetic/README.md` ✏️ | Describe `posts.json` y sus casos especiales. |
| `README.md` ✏️ | Estado y estructura actualizados. |
| `docs/GENEVIEVE_LEARNING_LOG.md` ✏️ | Este Paso 3. |

### 5. Explicación del código y decisiones importantes

El detalle función por función está en los comentarios de cada archivo y se explicó durante la sesión. Resumen por sub-paso:

**Refactorización previa: `validation.py`.** `posts.py` necesitaba las mismas comprobaciones que `artist.py`. En vez de copiarlas, se movieron a un módulo compartido. Las 23 pruebas de la Fase 2 pasaron **sin modificarlas**, lo que demuestra que el comportamiento no cambió. Cada módulo convierte `ValidationError` en su propio error con este patrón:

```python
try:
    return _parse_post(data, path)
except ValidationError as error:
    raise PostValidationError(str(error)) from error
```

**3a — Modelo base.**
- `Post` tiene 4 formatos (`image`, `carousel`, `reel`, `story`), `is_collaboration` como verdadero/falso y la fecha con zona horaria obligatoria.
- `PostMetrics` exige `collected_at` y tiene métricas opcionales, donde `None` significa "no disponible".
- Reglas:
  - Las métricas no pueden medirse antes de la publicación.
  - Se rechazan los booleanos, los textos y los negativos como métricas.
  - Se rechazan las métricas desconocidas, como `impressions`.

**3b — Series y audiencia.**
- `retention_curve` y `like_moments` (solo en reels) son listas de puntos con los segundos en orden estrictamente creciente. Una lista vacía se rechaza: para "no hay datos" se usa `null`.
- La curva puede subir y no se impone un máximo de 100 %.
- `audience` contiene proporciones por género y por país, entre 0 y 1, que suman como máximo 1 (con tolerancia de 1e-9). Los países son códigos ISO de dos letras mayúsculas.
- Una sola función, `_parse_timeline`, lee ambas series porque recibe como parámetros la función que valida el valor y la clase que construye.

**3c — Archivos y coherencia.**
- `load_posts` lee el archivo con `read_json_file`, la misma función que usa el perfil.
- `check_posts_against_profile` exige tres cosas:
  - El mismo `data_origin` que el perfil (no se mezclan datos sintéticos y reales).
  - Que los proyectos existan en el perfil.
  - Que los materiales existan en el perfil.

**3d — Estadísticas**, con cuatro reglas de faltantes:
  1. Un faltante se excluye y se reporta; nunca vale 0.
  2. Un 0 real sí se cuenta.
  3. Una métrica solo se cuenta en los formatos donde aplica.
  4. Una publicación sin métricas cuenta como faltante en lo que le aplica.

  Se redondea solo al mostrar (`describe`), nunca en el cálculo.

**Ajuste final — Métricas en historias.** Al revisar el primer informe, `likes` y `comments` mostraban las historias como faltantes. Lo detectamos al leer los resultados, no con una prueba, y lo decidiste tú según tus Insights:
- Las historias tienen `reach`, `views`, `likes`, `shares` y la nueva `story_rewatches`.
- No tienen `follows`, `comments` ni `saves`.

Esto se escribió en **una sola tabla**, `METRIC_FORMATS` en `posts.py`, que usan tanto la validación como las estadísticas.

**Decisiones de diseño:**

| Decisión | Por qué | Origen |
|---|---|---|
| Faltante ≠ cero en todo el sistema | Evitar conclusiones falsas. | Requisito del proyecto |
| Historias como formato | Las usas en Instagram. | *Tuya* |
| Colaboración solo sí/no, sin el nombre de la otra cuenta | No guardar datos de terceros; coherente con no guardar referencias a otros artistas. | Propuesta aceptada por ti |
| Curva de retención, momentos de like y audiencia | Métricas que te interesan. Son opcionales porque no está verificado que Instagram las dé por publicación. | *Tuya* |
| Métricas de historias según tus Insights | Que los faltantes reflejen solo datos que deberían existir. | *Tuya* |
| Zona horaria obligatoria (`-06:00`) | Sin zona, la hora de publicación es ambigua. | Ciudad de México, *tuya* |
| `collected_at` obligatorio | Las métricas cambian con el tiempo; solo es justo comparar mediciones hechas en momentos parecidos. | Diseño |
| Género sin lista cerrada | Guardar las etiquetas de la plataforma sin interpretarlas ni deducirlas. | Diseño |
| `METRIC_FORMATS` como fuente única | Evitar que validación y estadísticas se desincronicen. | Diseño, a raíz del ajuste de historias |
| `statistics` (biblioteca estándar) y no pandas | Basta para 50 publicaciones, no añade dependencias y cada cálculo es visible. | Diseño |
| Valores esperados calculados aparte | Las pruebas con el dataset comparan contra un script independiente, no contra el mismo código. | Diseño |

### 6. Flujo de datos

```text
data/synthetic/posts.json
        │  load_posts(): read_json_file() ── JSON roto ──► PostValidationError (línea, columna)
        ▼
lista de diccionarios
        │  parse_posts(): _parse_post() + _parse_metrics() por cada publicación
        │               ── dato inválido ──► PostValidationError (ruta, p. ej. posts[3].metrics.likes)
        ▼
tuple[Post, ...]
        │  check_posts_against_profile(posts, profile)
        │               ── incoherencia ──► PostValidationError
        ▼
publicaciones válidas y coherentes con el perfil
        │  stats.summarize_all() / summarize_by_format() / count_by_format()
        ▼
MetricSummary por métrica (n, faltantes, media, mediana, mín, máx)
        │  describe()
        ▼
"reach: n=11, faltantes=1, media=775.45, mediana=640, mín=180, máx=2300"
```

### 7. Comandos utilizados

| Comando | Qué hace |
|---|---|
| `.venv/bin/python -m pytest -v` | Ejecuta todas las pruebas mostrando cada una. |
| `.venv/bin/python -m pytest -q` | Igual, en modo resumido. |
| `.venv/bin/python -m pytest -v <archivos> -k "historia or saves"` | Ejecuta solo las pruebas cuyo nombre contiene esas palabras (`-k` filtra por nombre). |
| `.venv/bin/python -m pytest --collect-only -q` | Lista las pruebas sin ejecutarlas; sirvió para contarlas por archivo. |
| `python3 -I - data/synthetic/posts.json <<'EOF' ... EOF` | Script independiente que calcula los valores esperados leyendo el JSON directamente, sin Genevieve. `-I` aísla Python de los archivos de la carpeta actual. |
| `.venv/bin/python -c "..."` | Genera el informe de estadísticas del dataset para revisarlo. |
| `comando \| tail -n 25` | Muestra solo las últimas 25 líneas. **Cuidado:** con una tubería, `$?` devuelve el código de `tail`, no el del primer comando. |

No se instaló ninguna dependencia nueva.

### 8. Pruebas realizadas y resultados observados

| Momento | Resultado |
|---|---|
| Tras crear `validation.py` y adaptar `artist.py` | `23 passed` (pruebas de la Fase 2 sin modificar) |
| Sub-paso 3a | `46 passed` |
| Cambio interno en validación numérica (sin cambiar comportamiento) | `46 passed` |
| Sub-paso 3b | `65 passed` |
| Mover la lectura de JSON a `validation.py` | `65 passed` |
| Sub-paso 3c | `74 passed` |
| Sub-paso 3d | `90 passed` |
| Ajuste de historias, antes de actualizar pruebas | `1 failed, 89 passed`: **fallo esperado**. `saves` pasó de 5 a 3 faltantes, porque las historias dejaron de contarse. |
| Ajuste de historias, final | **`98 passed`** ✅ |

Pruebas por archivo: `test_artist.py` 21, `test_posts.py` 56, `test_stats.py` 19 y `test_smoke.py` 2.

**Valores esperados calculados de forma independiente** (script sin Genevieve) y verificados en las pruebas:

```text
reach     n=11 faltantes=1 suma=8530  mediana=640
shares    n=10 faltantes=2 suma=60    mediana=4
saves     n=7  faltantes=3 suma=191   mediana=31
comments  n=9  faltantes=1 suma=77
avg_watch_time_seconds  n=3 faltantes=1 suma=16.1  mediana=5.1
```

**Comprobaciones fuera de pytest:**

```text
isinstance(True, int) = True   True + 1 = 2
posts[0].metrics.likes: se esperaba un número entero o null
posts[0].published_at: la fecha debe incluir zona horaria (p. ej. '-06:00')
0.33 + 0.56 + 0.11 = 1.0000000000000002
```

**Informe del dataset sintético (extracto real):**

```text
reach: n=11, faltantes=1, media=775.45, mediana=640, mín=180, máx=2300
saves: n=7, faltantes=3, media=27.29, mediana=31, mín=3, máx=48
story_rewatches: n=2, faltantes=0, media=9.00, mediana=9, mín=7, máx=11
```

Estos números son **sintéticos** y no permiten sacar ninguna conclusión sobre qué contenido funciona mejor.

### 9. Decisiones técnicas y alternativas

| Decisión | Alternativas | Por qué esta |
|---|---|---|
| JSON para publicaciones | CSV | Las publicaciones tienen listas y objetos anidados, y `null` distingue claramente el faltante. Si los datos reales llegan en CSV, se añadirá un lector que produzca los mismos objetos. |
| Módulo compartido `validation.py` | Copiar funciones; pydantic | Sin duplicación y sin dependencias; cada regla sigue siendo visible. |
| Error base con subclases por módulo | Un solo tipo de error | Permite saber qué archivo falló sin perder la posibilidad de atrapar todos los errores juntos. |
| `check_posts_against_profile` como función aparte | Dentro de `parse_posts` | Validar publicaciones sin perfil y hacer explícito el cruce entre archivos. Riesgo: olvidar llamarla (ver §10). |
| Curva de retención sin exigir que baje ni un máximo de 100 | Exigirlo | Las repeticiones pueden hacerla subir; exigirlo rechazaría datos reales. |
| Tolerancia 1e-9 en la suma de proporciones | Comparación exacta; redondear | La comparación exacta rechaza datos correctos y redondear oculta errores reales. |
| `statistics` | pandas, numpy | Suficiente, sin dependencias y fácil de explicar. |
| Media y mediana siempre juntas | Solo media | Con pocos datos, un valor extremo distorsiona la media. |

### 10. Limitaciones, riesgos y pendientes

- **No está verificado** que Instagram ofrezca por publicación los momentos de like ni la audiencia por género y país. Por eso son opcionales; conviene revisarlo en tus Insights antes de usar datos reales.
- `METRIC_FORMATS` refleja lo que ves en tus Insights el 27 de octubre de 2026. Si Instagram cambia sus métricas, es el único lugar que hay que actualizar (y su prueba de consistencia avisará si falta algo).
- `check_posts_against_profile` debe llamarse explícitamente. 📋 En la Fase 5, el flujo de recomendaciones deberá llamarla siempre.
- Las estadísticas **no** filtran publicaciones incomparables. Por ejemplo, POST-009 se midió a 1 día y el resto de sus reels a 7. 📋 Fase 4.
- Las estadísticas no indican si una diferencia es relevante ni advierten del tamaño de la muestra. 📋 Fase 4.
- Las curvas de retención y la audiencia se guardan y validan, pero aún **no se analizan**. 📋 Fase 4.
- No se valida que `like_moments` no supere la duración del video, porque la duración no se guarda.
- Con 12 publicaciones sintéticas, ningún número de esta fase tiene valor como resultado de la tesis; solo prueban que el código calcula bien.
- 📋 Próximo: Fase 4, análisis descriptivo del contenido frente al desempeño, sin confundir asociación con causalidad.

### 11. Cómo reproducir y comprobar

```bash
cd ~/Tesis/genevieve-os
.venv/bin/python -m pytest -v
```

Resultado esperado: `98 passed`.

Generar el informe de estadísticas del dataset sintético:

```bash
.venv/bin/python -c "from genevieve.posts import load_posts; from genevieve.stats import summarize_all, describe; [print(describe(s)) for s in summarize_all(load_posts('data/synthetic/posts.json'))]"
```

**Experimentos:**
1. En `posts.py`, cambia temporalmente `_SHARE_TOLERANCE` a `0` y ejecuta las pruebas: debe fallar `test_tolera_error_de_redondeo_al_sumar`. Después deshaz el cambio.
2. Añade `"profile_visits"` a `PostMetrics` **sin** añadirlo a `METRIC_FORMATS`: debe fallar `test_metric_formats_cubre_todas_las_metricas_numericas`. Después deshaz el cambio.
3. Copia `posts.json` a `data/private/` (Git lo ignora), cambia un `saves` de un número a `null` y observa cómo cambian `n` y `faltantes` en el informe.

### 12. Glosario incremental

| Término | Significado |
|---|---|
| Faltante | Dato no disponible (`null` / `None`). No es cero. |
| ISO 8601 | Formato estándar de fechas: `2026-10-20T19:30:00-06:00`. |
| Zona horaria | Diferencia con la hora UTC, p. ej. `-06:00`. |
| UTC | Hora de referencia mundial. |
| Fecha *aware* / *naive* | Con zona horaria / sin zona horaria. |
| `datetime` | Tipo de Python para fechas con hora. |
| Serie temporal | Valores ordenados en el tiempo. |
| Curva de retención | Porcentaje de audiencia que sigue viendo en cada segundo. |
| Proporción | Número entre 0 y 1 que representa una parte del total. |
| Punto flotante | Forma aproximada en que la computadora guarda los decimales. |
| Tolerancia | Margen aceptado al comparar decimales. |
| Herencia de excepciones | Un error que es un caso particular de otro más general. |
| Fuente única de verdad | Regla definida en un solo lugar que todos consultan. |
| Refactorización | Reorganizar código sin cambiar su comportamiento. |
| Estadística descriptiva | Resumir lo que hay en los datos, sin inferir causas. |
| n | Cantidad de datos usados en un cálculo. |
| Media | Suma entre n; sensible a valores extremos. |
| Mediana | Valor central; resiste valores extremos. |
| Comprensión de diccionario / conjunto | `{k: v for ...}` / `{v for ...}`. |
| Desempaquetado (`**`) | Pasar o unir las entradas de un diccionario. |
| `getattr` | Leer un atributo por su nombre en texto. |
| `pytest.approx` | Comparar decimales con margen. |
| `-k` (pytest) | Ejecutar solo las pruebas cuyo nombre coincide. |
| Prueba de consistencia | Prueba que vigila que dos partes del código sigan sincronizadas. |
| Código de salida en tuberías | Con `a \| b`, `$?` es el código de `b`, no el de `a`. |

### 13. Preguntas de comprensión

1. **¿Por qué `"likes": null` y `"likes": 0` no son lo mismo?**
   `null` significa que no sabemos el valor y se excluye del cálculo; `0` es un valor medido y sí se cuenta. Tratarlos igual cambiaría la media.

2. **¿Por qué `optional_count` comprueba `isinstance(value, bool)` antes que `int`?**
   Porque en Python `True` es un `int` (vale 1). Sin esa comprobación, `"likes": true` pasaría como 1 like.

3. **¿Por qué la fecha de publicación debe incluir zona horaria?**
   Sin ella, "19:30" es ambiguo; el análisis de horarios de la Fase 4 podría equivocarse por varias horas.

4. **¿Por qué se exige `collected_at` en las métricas?**
   Las métricas cambian con el tiempo; comparar un reel medido a 1 día con otro medido a 7 días no es justo.

5. **¿Por qué una historia sin `saves` no cuenta como faltante?**
   Porque `saves` no aplica a historias (según `METRIC_FORMATS`). Un faltante es un dato que debería existir y no está.

6. **¿Qué ventaja tiene que `METRIC_FORMATS` sea la fuente única de verdad?**
   La validación y las estadísticas aplican exactamente las mismas reglas. Si cada módulo tuviera la suya, podrían contradecirse sin que nadie lo notara.

7. **¿Por qué las pruebas del dataset comparan contra valores calculados con un script aparte?**
   Si se compararan contra el resultado del mismo `stats.py`, un error en `stats.py` también estaría en el valor esperado y la prueba no lo detectaría.

8. **Con alcances de 100, 110, 120 y 5000, ¿qué describe mejor lo típico: media o mediana?**
   La mediana (115). La media (1332.5) está distorsionada por un solo valor extremo.

9. **¿Por qué `0.33 + 0.56 + 0.11` no da exactamente 1 en Python?**
   Porque la computadora guarda esos decimales en binario de forma aproximada. Por eso se compara con una tolerancia.

10. **Una prueba falló justo después del ajuste de historias. ¿Era un problema?**
    No: era el fallo esperado. El comportamiento cambió a propósito (`saves` pasó de 5 a 3 faltantes) y la prueba lo detectó. Después se actualizó con el valor recalculado de forma independiente.

---

## Paso 4 — Análisis: contenido frente a desempeño

**Fecha:** 27 de octubre de 2026
**Fase:** 4 — Análisis
**Estado:** ✅ comparabilidad, tasas por alcance, comparaciones por grupo y análisis por publicación implementados; 156 pruebas pasando · ✅ commit `6bf41ca` creado y aprobado por ti (9 archivos, 1822 líneas añadidas y 11 eliminadas). Antes del commit se comprobó que el staging no contenía archivos ignorados ni patrones de secretos y que las pruebas pasaban.

### 1. Objetivo en lenguaje sencillo

Relacionar **qué se publicó** (formato, proyecto, tag, colaboración, día y hora) con **cómo le fue**, sin engañarnos:

- Solo se comparan publicaciones medidas en condiciones parecidas.
- Se usan tasas (por persona alcanzada) para comparar publicaciones con distinto alcance.
- Cada resultado dice qué publicaciones usó, cuáles excluyó y por qué, y qué tan pequeña es la muestra.
- Nunca se afirma que una característica **cause** un resultado.

También se describe lo que pasó **dentro** de cada publicación: cuándo se pierde la mitad de la audiencia de un reel, en qué segundo se dan más likes y de dónde es su audiencia.

Esta fase prepara la evidencia que citarán las recomendaciones de la Fase 5.

### 2. Conceptos nuevos

**Asociación frente a causalidad.** Que dos cosas aparezcan juntas (por ejemplo, "carrusel" y "más likes por persona") no significa que una cause la otra.
*Analogía:* en verano se venden más helados y hay más quemaduras de sol. Los helados no causan quemaduras: ambas cosas las causa el calor.

**Variable de confusión.** Una tercera característica que explica la diferencia observada. Ejemplo: si todas las colaboraciones fueron reels, no se puede saber si la diferencia se debe a la colaboración o al formato.

**Comparabilidad.** Condición para que dos mediciones se puedan comparar con justicia. Aquí: medirlas a una edad parecida.

**Edad de medición.** Tiempo entre la publicación y la medición de sus métricas (`collected_at − published_at`), en días.

**`timedelta`.** Una duración en Python. Restar dos fechas da un `timedelta`, y `.total_seconds()` lo convierte en segundos.

**Ventana de medición.** Rango aceptado de edades de medición: 6 a 8 días para imágenes, carruseles y reels, y 0.5 a 2 días para historias.

**Normalización / tasa.** Dividir una métrica entre otra para comparar a escalas distintas. `like_rate = likes / reach`: likes por persona alcanzada.

**División entre cero.** No tiene un resultado con sentido. Una tasa con alcance 0 se trata como faltante (`None`), no como 0 ni como infinito.

**Tamaño de muestra y umbral mínimo.** Con pocas publicaciones, un solo caso excepcional cambia el resultado. El mínimo de 3 por grupo es una **convención** que se declara y se justifica, no una verdad matemática.

**Trazabilidad.** Que cada número pueda rastrearse hasta las publicaciones que lo produjeron, y que toda exclusión tenga una razón escrita.

**Agrupar (*group by*).** Repartir datos en grupos según una característica y resumir cada grupo por separado.

**Conversión de zona horaria (`astimezone`).** Cambiar la zona horaria de una fecha sin cambiar el instante. Las 02:00 UTC del 21 son las 20:00 del 20 en Ciudad de México.

**Interpolación.** Estimar valores entre dos puntos medidos, por ejemplo suponiendo una línea recta. Aquí **no se usa**, porque sería inventar datos que no se midieron.

**Umbral (*threshold*).** Valor de referencia; aquí, el 50 % de retención.

**`lambda`.** Función pequeña sin nombre. `key=lambda s: s.share` significa "usa el campo `share` para ordenar".

**`setdefault`.** `d.setdefault(clave, [])` devuelve la lista de esa clave y la crea vacía si no existía.

**Unión e intersección de conjuntos.** `a | b` junta dos conjuntos; `a & b` deja los elementos comunes.

### 3. Componente creado y relación con la arquitectura

```text
GENEVIEVE (src/genevieve)
├── validation.py, artist.py, posts.py, stats.py   (Fases 1–3)
├── analysis.py        ✅ comparar GRUPOS de publicaciones (este paso)
│     ├── filter_comparable()   ¿qué se puede comparar?
│     ├── compute_rate()        tasas por alcance
│     └── compare_groups()      comparación trazable con advertencias
├── post_insights.py   ✅ analizar CADA publicación por dentro (este paso)
│     ├── retention_crossing()  ¿cuándo se pierde la mitad?
│     ├── like_peak()           ¿cuándo se dan más likes?
│     └── audience_summary()    ¿de dónde es la audiencia?
└── Recomendaciones    📋 Fase 5: citarán GroupComparison y post_insights como evidencia
```

Corresponde a "Análisis de contenido y desempeño" de la arquitectura. Todo es **determinista y sin LLM**: los números que el agente use en el futuro saldrán de aquí, con su evidencia, y no de lo que el modelo "crea".

**Conexión con la tesis.** `GroupComparison` reúne en un solo objeto el resultado, los datos usados, los excluidos, las advertencias y el aviso de causalidad. Es la unidad de **evidencia trazable** que pide el criterio de evaluación "trazabilidad de las recomendaciones".

### 4. Archivos creados o modificados

| Archivo | Responsabilidad |
|---|---|
| `src/genevieve/analysis.py` 🆕 | Comparabilidad, tasas, agrupadores, comparación por grupos, advertencias e informe en texto. |
| `src/genevieve/post_insights.py` 🆕 | Cruce de retención, pico de likes, resumen de audiencia e informe por publicación. |
| `src/genevieve/stats.py` ✏️ | Se extrajo `summarize_values()`, sin cambiar su comportamiento, para que las tasas reutilicen el cálculo. |
| `src/genevieve/posts.py` ✏️ | `FORMAT_NAMES_ES` pasa a ser público (antes `_FORMAT_NAMES_ES`), porque `analysis.py` lo usa. |
| `tests/test_analysis.py` 🆕 | 38 pruebas. |
| `tests/test_post_insights.py` 🆕 | 20 pruebas. |
| `data/synthetic/README.md` ✏️ | Corrección: el resto de las publicaciones se midió entre 6.6 y 7.0 días, no "a 7 días" exactos. |
| `README.md` ✏️ | Estado, estructura y ejemplos actualizados. |
| `docs/GENEVIEVE_LEARNING_LOG.md` ✏️ | Este Paso 4 y el hash de la Fase 3. |

### 5. Explicación del código y decisiones importantes

Cada función está comentada en el código y se explicó durante la sesión.

**4a — Comparabilidad y tasas** (`analysis.py`)
- `measurement_age_days(post)`: días entre publicación y medición. Respeta las zonas horarias.
- `filter_comparable(posts, windows)`: separa en `included` y `excluded`, y cada exclusión lleva su razón (`"medida a 1.0 días; para reels se esperaban entre 6 y 8 días"`). **Ninguna publicación se pierde en silencio**, y una prueba lo verifica.
- `rate_applies(rate, formato)` y `compute_rate(post, rate)`: cinco tasas por alcance. Si falta un dato, si la tasa no aplica o si el alcance es 0, el resultado es `None`; un numerador 0 sí da `0.0`. No hay tasa compuesta de "engagement".

**4b — Comparaciones por grupo** (`analysis.py`)
- `GROUPERS`: seis formas de agrupar. Con tags, una publicación puede pertenecer a varios grupos.
- `local_published_at(post)`: el día y la hora se calculan en Ciudad de México (`-06:00`).
- `compare_groups(posts, característica, medida, windows, min_group_size)` hace cuatro pasos:
  1. Excluye las publicaciones no comparables.
  2. Excluye aquellas donde la medida no aplica, con su razón.
  3. Agrupa y resume cada grupo, guardando los ids usados y los ids sin dato.
  4. Añade advertencias.
- Hay tres tipos de advertencias:
  - **Muestra pequeña:** grupos con menos de 3 datos se marcan "no interpretar", pero **no se ocultan**.
  - **Confusión:** si cada grupo es homogéneo en formato, colaboración o proyecto, y no todos tienen el mismo valor, se avisa que la diferencia podría deberse a esa otra característica.
  - **Tags:** una publicación cuenta en varios grupos, así que los grupos no son independientes.
- `describe_comparison`: informe en texto con el aviso de causalidad, los ids usados, los ids sin dato, las exclusiones y las advertencias.

**4c — Análisis por publicación** (`post_insights.py`, módulo nuevo por decisión tuya)
- `retention_crossing(post, threshold)`: primer cruce del umbral, informado como **intervalo** ("entre los segundos 5 y 10"). No interpola.
- `like_peak(post)`: segundo con más likes (todos, si empatan) y el total registrado por momento.
- `audience_summary(post, dimension, top)`: categorías principales y la parte no desglosada (nunca negativa).
- `describe_post_insights(posts)`: informe por publicación.

**Decisiones de diseño:**

| Decisión | Por qué | Origen |
|---|---|---|
| Ventanas de 6–8 días (historias 0.5–2) | Comparar mediciones hechas en momentos parecidos. | Valores por defecto aprobados por ti |
| Mínimo de 3 por grupo | Con menos, la mediana es casi un dato suelto. Es una convención declarada. | Aprobado por ti |
| Franjas: madrugada 0–6, mañana 6–12, tarde 12–18, noche 18–24 | Cortes simples y explicables. | Aprobado por ti |
| Hora de Ciudad de México fija (`-06:00`) | Sin horario de verano desde 2022; "lunes por la noche" significa lo mismo en todas las publicaciones. | Diseño |
| Sin tasa de "engagement" compuesta | Cada plataforma la define distinto, y en las historias faltan componentes. | Diseño |
| Grupos nunca ordenados por valor | No sugerir un "ganador" que podría ser casualidad. | Diseño |
| Grupos pequeños visibles, pero marcados | Ocultarlos sería perder información; mostrarlos sin aviso, engañar. | Diseño |
| Detección de confusión sencilla (grupos homogéneos) | Con 12–50 publicaciones no es defendible un ajuste estadístico; avisar sí lo es. | Diseño |
| Sin interpolación en la retención | Sería inventar datos entre mediciones. | Diseño |
| Audiencia solo por publicación | Promediar audiencias sin ponderar por alcance sería engañoso. | Diseño |
| `post_insights.py` separado de `analysis.py` | Uno compara grupos y el otro analiza cada publicación; así cada archivo se lee por separado. | *Tuya* |

### 6. Flujo de datos

```text
tuple[Post, ...]  (de load_posts)
     │
     ├──► analysis.compare_groups(posts, "format", "like_rate")
     │       1. filter_comparable ──► excluidas: POST-009 (1 día), POST-012 (sin métricas)
     │       2. ¿aplica la medida? ──► excluidas: p. ej. historias en save_rate
     │       3. agrupar con GROUPERS[...] y resumir con stats.summarize_values
     │       4. advertencias (muestra, confusión, tags)
     │       ▼
     │    GroupComparison ──► describe_comparison() ──► informe en texto
     │
     └──► post_insights.retention_crossing / like_peak / audience_summary
             ▼
          RetentionCrossing / LikePeak / AudienceSummary ──► describe_post_insights()
```

### 7. Comandos utilizados

| Comando | Qué hace |
|---|---|
| `.venv/bin/python -m pytest -v tests/test_analysis.py` | Ejecuta solo las pruebas de un archivo. |
| `.venv/bin/python -m pytest -v ... -k "palabra or otra"` | Ejecuta las pruebas cuyo nombre contiene esas palabras. |
| `.venv/bin/python -m pytest --collect-only -q` | Lista las pruebas sin ejecutarlas. |
| `python3 -I - data/synthetic/posts.json <<'EOF' ... EOF` | Script independiente (sin Genevieve) que calcula los valores esperados: edades, grupos, medianas, cruces, picos y audiencias. |
| `python3 -c "from datetime import date; ..."` | Comprobó qué día de la semana es el 20 de octubre de 2026 (martes). |
| `wc -l archivo` | Cuenta las líneas de un archivo; se usó para decidir si separar el módulo. |

No se instaló ninguna dependencia nueva.

### 8. Pruebas realizadas y resultados observados

| Momento | Resultado |
|---|---|
| Sub-paso 4a | `121 passed` (23 nuevas) |
| Extraer `summarize_values` en `stats.py` | `121 passed` (sin modificar pruebas) |
| Sub-paso 4b, primera ejecución | `1 failed, 135 passed`: ver abajo |
| Sub-paso 4b, tras corregir la prueba | `136 passed` (15 nuevas) |
| Sub-paso 4c | **`156 passed`** (20 nuevas) ✅ |

Pruebas por archivo: `test_analysis.py` 38, `test_post_insights.py` 20, `test_posts.py` 56, `test_artist.py` 21, `test_stats.py` 19 y `test_smoke.py` 2.

**El fallo del 4b y cómo se resolvió.** `test_publicacion_se_agrupa_en_hora_de_ciudad_de_mexico` esperaba "lunes" y el código devolvió "martes". **Antes de cambiar nada** se comprobó el calendario:

```text
2026-10-19: lunes
2026-10-20: martes
2026-10-21: miércoles
```

El código era correcto; la prueba tenía mal el día. Se corrigió la prueba y se dejó escrito cómo se comprobó. Lección: cuando una prueba falla, hay que averiguar **quién** tiene razón, no solo hacerla pasar.

**Valores verificados con el script independiente:**

```text
Comparables: todas menos POST-009 (edad 1.0, reel) y POST-012 (sin métricas)
like_rate carousel [POST-002, POST-006, POST-010] mediana 0.15733 (118/750)
like_rate reel     [POST-003, POST-007]           mediana 0.09565
POST-003 cruce 50 %: antes {second 5, 51 %} en {second 10, 33 %}
POST-003 pico de likes 95 en el segundo 9; total registrado 166
POST-003 country sin desglosar 0.14
```

**Informe real (extracto):**

```text
like_rate por formato
(Descriptivo: muestra asociación, no causalidad. Las diferencias pueden deberse a otras características o al azar.)
  carousel: n=3, faltantes=0, mediana=15.7 %, ...  [POST-002, POST-006, POST-010]
  reel: n=2, faltantes=0, mediana=9.6 %, ...  [POST-003, POST-007]  ⚠ no interpretar
Excluidas:
  POST-009: medida a 1.0 días; para reels se esperaban entre 6 y 8 días
  POST-012: sin métricas
```

Estos números son **sintéticos** y no permiten concluir nada sobre qué formato funciona mejor.

### 9. Decisiones técnicas y alternativas

| Decisión | Alternativas | Por qué esta |
|---|---|---|
| Filtrar por edad de medición | Comparar todo; normalizar por días | Normalizar supone que las métricas crecen de forma lineal con el tiempo, lo cual no es cierto. Filtrar es honesto y explicable. |
| Tasas simples por alcance | Tasa de engagement compuesta | Cada componente queda visible y sin ambigüedad de definición. |
| Advertencias en lugar de pruebas estadísticas (p. ej. Mann-Whitney) | scipy y valores p | Con 2 o 3 publicaciones por grupo, un valor p no es fiable y daría una falsa sensación de rigor. Además, añadiría una dependencia. |
| Confusión por homogeneidad de grupos | Regresión o estratificación | No es defendible con tan pocos datos; avisar es más honesto que "corregir". |
| Intervalo de cruce sin interpolar | Interpolación lineal | No se inventan datos entre mediciones. |
| Módulo `post_insights.py` aparte | Todo en `analysis.py` (594 líneas) | Responsabilidades distintas y archivos más fáciles de mantener. |

### 10. Limitaciones, riesgos y pendientes

- Con 12 publicaciones sintéticas, casi todos los grupos quedan por debajo del mínimo o cerca de él. **Ningún resultado de esta fase es un hallazgo de la tesis**; solo demuestran que el análisis funciona y advierte correctamente.
- La detección de confusión es deliberadamente sencilla: solo detecta separación **total** entre grupos (cada grupo homogéneo). Una confusión parcial no se avisa.
- Solo se revisan tres posibles variables de confusión (formato, colaboración y proyecto). Hay otras posibles: hora, tema, tendencias de la plataforma, el algoritmo de Instagram o eventos externos.
- Las ventanas de medición y el mínimo por grupo son convenciones; cambiar sus valores puede cambiar qué se compara.
- La zona horaria es fija (`-06:00`). Si México volviera a adoptar horario de verano, habría que usar una zona con reglas (`zoneinfo`).
- La retención solo se describe por publicación; no se comparan curvas entre reels.
- `like_moments` puede no sumar el total de likes de la publicación; el informe lo dice explícitamente ("registrados por momento").
- `check_posts_against_profile` sigue sin llamarse automáticamente. 📋 Fase 5.
- 📋 Próximo: Fase 5, recomendaciones y calendario con evidencia, límites inviolables y aprobación humana.

### 11. Cómo reproducir y comprobar

```bash
cd ~/Tesis/genevieve-os
.venv/bin/python -m pytest -v
```

Resultado esperado: `156 passed`.

Comparar una tasa por grupos:

```bash
.venv/bin/python -c "from genevieve.posts import load_posts; from genevieve.analysis import compare_groups, describe_comparison; print(describe_comparison(compare_groups(load_posts('data/synthetic/posts.json'), 'format', 'like_rate')))"
```

Detalle por publicación:

```bash
.venv/bin/python -c "from genevieve.posts import load_posts; from genevieve.post_insights import describe_post_insights; print(describe_post_insights(load_posts('data/synthetic/posts.json')))"
```

**Experimentos:**
1. Cambia `'format'` por `'weekday'`, `'time_band'`, `'tag'` o `'collaboration'`, y `'like_rate'` por `'reach'` o `'save_rate'`. Lee las exclusiones y las advertencias de cada combinación.
2. Llama a `compare_groups(..., min_group_size=2)` y observa qué advertencias desaparecen. ¿Te parece defendible ese mínimo?
3. Llama a `compare_groups(..., windows={...})` con una ventana de 0.5 a 8 días para reels: POST-009 entra. Compara el resultado con el original y piensa por qué no conviene mezclar mediciones a 1 y 7 días.

### 12. Glosario incremental

| Término | Significado |
|---|---|
| Asociación | Dos cosas que aparecen juntas. |
| Causalidad | Una cosa que provoca otra. Asociación no implica causalidad. |
| Variable de confusión | Tercera característica que podría explicar una diferencia. |
| Comparabilidad | Que dos mediciones se puedan comparar con justicia. |
| Edad de medición | Días entre la publicación y la medición. |
| Ventana de medición | Rango de edades aceptado para comparar. |
| `timedelta` | Duración en Python. |
| Tasa / normalización | Métrica dividida entre otra (p. ej. likes / alcance). |
| Tamaño de muestra | Cantidad de datos de un grupo. |
| Umbral mínimo | Tamaño a partir del cual se interpreta un grupo (aquí, 3). |
| Trazabilidad | Poder rastrear cada número hasta sus datos. |
| Agrupar (*group by*) | Repartir datos en grupos y resumir cada uno. |
| `astimezone` | Cambiar la zona horaria sin cambiar el instante. |
| Interpolación | Estimar valores entre puntos medidos (aquí no se usa). |
| Umbral (*threshold*) | Valor de referencia, p. ej. 50 % de retención. |
| `lambda` | Función pequeña sin nombre. |
| `setdefault` | Obtener (o crear vacío) el valor de una clave. |
| `a \| b`, `a & b` | Unión e intersección de conjuntos. |

### 13. Preguntas de comprensión

1. **Los carruseles muestran mayor `like_rate` que los reels en el dataset. ¿Puedes concluir que conviene publicar carruseles?**
   No. Es una asociación con muy pocos datos (el grupo de reels tiene n=2 y está marcado "no interpretar"). Además, puede haber variables de confusión, y los datos son sintéticos.

2. **¿Por qué se excluye POST-009 de las comparaciones?**
   Se midió a 1 día y los demás reels a unos 7. Sus métricas no habían terminado de acumularse, así que compararlo sería injusto.

3. **¿Por qué `like_rate` y no `likes` para comparar formatos?**
   Porque el alcance varía mucho entre publicaciones. La tasa compara likes por persona alcanzada, no el tamaño de la audiencia.

4. **Si el alcance es 0, ¿cuál es el `like_rate`?**
   `None` (no disponible): dividir entre 0 no tiene sentido. No es 0 ni infinito.

5. **¿Por qué los grupos pequeños se muestran en vez de ocultarse?**
   Ocultarlos perdería información; mostrarlos marcados permite verlos sin interpretarlos como hallazgos.

6. **¿Qué significa la advertencia "los grupos también difieren en formato"?**
   Que cada grupo comparado tiene un solo formato, distinto entre grupos, así que la diferencia podría deberse al formato y no a la característica comparada.

7. **¿Por qué la retención se informa como "entre los segundos 5 y 10" y no como "en el segundo 5.3"?**
   Porque solo hay mediciones en los segundos 5 y 10. Calcular 5.3 supondría que la caída fue en línea recta, lo cual sería inventar datos.

8. **¿Por qué una publicación de las 02:00 UTC se cuenta como "martes, noche"?**
   Porque el análisis convierte la hora a Ciudad de México (`-06:00`): las 02:00 UTC del miércoles son las 20:00 del martes.

9. **Una prueba falló esperando "lunes" y el código devolvió "martes". ¿Qué se hizo antes de corregirla?**
   Se verificó el calendario de forma independiente y resultó que el 20 de octubre de 2026 es martes: el error estaba en la prueba, no en el código.

10. **¿Por qué en `audience_summary` sí se ordena por valor, pero en `compare_groups` no?**
    Ordenar los países describe la composición de una sola audiencia. Ordenar grupos por resultado sugeriría un "ganador" entre publicaciones, que con pocos datos podría ser casualidad.

---

## Paso 5 — Recomendaciones, guardrails y aprobación humana

**Fecha:** 27 de octubre de 2026
**Fase:** 5 — Recomendaciones
**Estado:** ✅ contrato de recomendación, guardrails, verificación de evidencia, registro de decisiones y generador base implementados; 249 pruebas pasando · ✅ commit `a17f711` creado y aprobado por ti (15 archivos, 2801 líneas añadidas y 40 eliminadas). Antes del commit se comprobó que el staging no contenía archivos ignorados, registros `.jsonl` ni patrones de secretos, que `data/private/` no existía, que el perfil declara `"data_origin": "synthetic"` y que las pruebas pasaban.

### 1. Objetivo en lenguaje sencillo

Que Genevieve proponga un **calendario de contenido**, y que cada propuesta diga:
- Qué publicar, cuándo, en qué formato y con qué material.
- Para qué objetivo, y por qué.
- Con qué evidencia, con qué supuestos y con cuánta incertidumbre.

Y, sobre todo, que **la artista decida**:
- Nada se publica.
- Ninguna propuesta queda aprobada sin una decisión suya.
- Los límites de la artista se hacen cumplir en código, no por la buena voluntad del sistema.

Esta fase todavía **no usa un LLM**. Primero se construye lo que lo controlará después: el contrato de una recomendación, el validador y el registro de decisiones. Un generador con reglas simples sirve de primer proponente y de **línea base** para comparar con el LLM en la Fase 7.

### 2. Conceptos nuevos

**Guardrail como código.** Una regla de seguridad escrita en código determinista y probado, que se aplica igual a cualquier propuesta.
*Analogía:* el detector de metales de un aeropuerto. No depende de que el pasajero diga la verdad; revisa a todos por igual.

**Contrato de datos (*schema*).** La definición exacta de qué campos debe traer un objeto. Lo que no cumple el contrato se rechaza antes de usarse.

**Bloqueo frente a advertencia.** Un bloqueo impide mostrar la propuesta (por ejemplo, viola un límite). Una advertencia la muestra con el problema señalado (por ejemplo, contradice una preferencia) y la artista decide.

**Revisión humana requerida.** Lo que la máquina no puede comprobar (un límite escrito solo en texto) nunca se da por cumplido: se señala para que lo revise una persona.

**Antialucinación por recálculo.** Un LLM puede "alucinar": inventar datos que suenan plausibles. En lugar de confiar en los números que cita una propuesta, el sistema los **vuelve a calcular** con los datos reales y compara.

**Tolerancia relativa.** Margen de error proporcional al valor: el 1 % de 0.045 es 0.00045. Permite redondear, pero no inventar.

***Human-in-the-loop* (humano en el ciclo).** Diseño en el que una persona aprueba o corrige las decisiones del sistema antes de que tengan efecto.

**Máquina de estados.** Un objeto que pasa por estados definidos: propuesta → aprobada, editada o rechazada. Solo cambia de estado con una acción explícita.

**Registro *append-only* (solo de adición).** Archivo al que solo se le añaden líneas al final; nunca se reescribe ni se borra. Conserva el historial completo.
*Analogía:* un libro de actas: si alguien cambia de opinión, se escribe una nueva entrada; no se arranca la página anterior.

**JSON Lines (`.jsonl`).** Un objeto JSON por línea. Permite añadir registros sin reescribir el archivo.

**Línea base (*baseline*).** Método simple que sirve de referencia para evaluar si uno más complejo (el LLM) aporta algo.

**Importación circular.** Dos módulos que se importan entre sí y se esperan mutuamente al cargarse; Python falla. Se resuelve moviendo lo compartido a un tercer módulo.

**`@property`.** Convierte un método en algo que se usa como un campo: `limite.is_machine_checkable`, sin paréntesis.

**`@pytest.mark.parametrize`.** Ejecuta la misma prueba con varios conjuntos de datos.

**Ida y vuelta (*round-trip*).** Convertir un objeto a otro formato y de vuelta, y comprobar que queda igual: `parse(to_dict(x)) == x`.

**Redondeo del banquero.** `round(2.5)` da 2 en Python: redondea al número par más cercano.

**Inyección de la fecha ("hoy" como parámetro).** En vez de leer el reloj del sistema, la fecha se pasa como argumento, para que el resultado sea reproducible.

### 3. Componente creado y relación con la arquitectura

```text
          Quién propone:  planner.py (generador base, Fase 5)  |  LLM vía Hermes (Fase 6)
                                         │  mismo contrato
                                         ▼
          recommendations.py  ── Recommendation (contrato)
                                         │
                                         ▼
          review_recommendation()  =  check_recommendation()  (perfil: límites, materiales,
                                                               fechas, formato, preferencias)
                                    + verify_evidence()       (recalcula la evidencia)
                                         │
                       bloqueada ◄───────┴───────► permitida (con advertencias y revisión humana)
                                                         │
                                                         ▼
          decisions.py  ── la artista aprueba / edita / rechaza  ──►  decisions.jsonl (append-only)
```

Corresponde a "Límites, permisos y aprobaciones" y al "Flujo de estrategia creativa" de la arquitectura.

**Conexión con la pregunta de investigación.** ¿Cuánta autonomía debe tener un agente creativo? En el MVP, Genevieve llega como máximo al **nivel 2 (planificadora)**, y eso está escrito en el código:
- No existe ninguna función para publicar ni para preparar publicaciones.
- El contrato rechaza campos como `auto_publish`.
- Una decisión con `decided_by` distinto de `"artist"` se rechaza: el sistema **no puede aprobar sus propias propuestas**.
- Los límites comprobables bloquean siempre; los no comprobables piden revisión humana siempre.

### 4. Archivos creados o modificados

| Archivo | Responsabilidad |
|---|---|
| `src/genevieve/vocabulary.py` 🆕 | Formatos y días de la semana compartidos, para evitar una importación circular. |
| `src/genevieve/artist.py` ✏️ | Partes estructuradas opcionales: `Goal.project_ids`, `Boundary.blocked_material_ids` / `blocked_tags` / `is_machine_checkable`, y `Preference.rule` (`PreferenceRule`). |
| `src/genevieve/posts.py`, `analysis.py` ✏️ | Importan el vocabulario de `vocabulary.py`; sin cambios de comportamiento. |
| `src/genevieve/recommendations.py` 🆕 | Contrato (`Recommendation`, `EvidenceRef`), guardrails, verificación de evidencia, revisión completa e informe. |
| `src/genevieve/decisions.py` 🆕 | Decisiones de la artista, registro *append-only*, consultas de estado y ediciones. |
| `src/genevieve/planner.py` 🆕 | Generador base del calendario e informe. |
| `data/synthetic/artist_profile.json` ✏️ | B-02 bloquea M-03; PR-01 y PR-02 con regla; G-01 y G-02 enlazados a sus proyectos. |
| `data/synthetic/README.md` ✏️ | Tabla de qué es comprobable por la máquina y qué no. |
| `tests/test_artist.py` ✏️ | +13 pruebas (34 en total). |
| `tests/test_recommendations.py` 🆕 | 39 pruebas. |
| `tests/test_decisions.py` 🆕 | 24 pruebas. |
| `tests/test_planner.py` 🆕 | 17 pruebas. |
| `README.md`, bitácora ✏️ | Estado actualizado, este Paso 5 y el hash de la Fase 4. |

### 5. Explicación del código y decisiones importantes

**5a — Partes estructuradas del perfil.** El texto de la artista se conserva siempre; se añade, cuando ella quiere, una parte que la máquina puede comprobar:
- Un límite puede bloquear materiales o tags.
- Una preferencia puede tener una regla: `avoid_weekday` o `prefer_format`.
- Un objetivo puede enlazarse a proyectos.

Todo lo referenciado debe existir, y una errata se rechaza. Si un límite bloqueara "M-30" en vez de "M-03", el material real quedaría sin protección y nadie lo notaría.

**5b — Contrato y guardrails** (`recommendations.py`)
- `parse_recommendation` valida la estructura. Por ejemplo, una recomendación exige al menos un material: el proyecto pide "material fuente concreto".
- `check_recommendation(rec, perfil, hoy)` reúne **todos** los problemas (no se detiene en el primero):
  - **Bloqueos:** material bloqueado por un límite (M-03 por B-02); tag bloqueado; objetivo, proyecto o material inexistente; formato sin material adecuado; fecha en el pasado; incertidumbre "baja" sin evidencia.
  - **Advertencias:** ventana en un día que la artista evita; formato distinto al preferido; sin evidencia; material u objetivo de otro proyecto.
  - **Revisión humana:** cada límite sin parte estructurada (B-01 y B-03).

**5c — Verificación de la evidencia**
- `verify_evidence` hace cuatro cosas:
  1. Llama a `check_posts_against_profile`, lo que cierra **el pendiente de la Fase 3**.
  2. Recalcula cada evidencia con `compare_groups`.
  3. Exige que coincidan n, la mediana (tolerancia del 1 %) y las publicaciones.
  4. Aplica las reglas de incertidumbre: con un grupo de n < 3, la incertidumbre debe ser "alta"; si hay confusión, no se permite "baja".
- `review_recommendation` une `check_recommendation` y `verify_evidence`. **Es la única puerta** antes de mostrar una propuesta.

**5d — Decisiones** (`decisions.py`)
- `Decision` registra la decisión, la fecha y hora, `decided_by="artist"` (obligatorio), el feedback y los cambios.
- `record_decision` añade una línea al final del archivo (modo `"a"`). `load_decisions` lee todas las decisiones e indica el número de línea si una está dañada.
- `current_status` y `decision_history` dan el estado y el historial. `decision_summary` cuenta el estado actual de cada recomendación; será una métrica de la Fase 7.
- `apply_edits` crea la versión editada sin tocar la original.

**5e — Generador base** (`planner.py`)
- Fechas espaciadas evitando los días de la regla `avoid_weekday`.
- Formato por datos solo si hay al menos dos grupos suficientes y sin confusión (incertidumbre "media"). Si no, usa la preferencia y lo dice (incertidumbre "alta").
- Alterna objetivos, rota materiales, nunca usa materiales bloqueados y avisa cuando repite materiales.
- Toda propuesta pasa por `review_recommendation`.

**Decisiones de diseño:**

| Decisión | Por qué | Origen |
|---|---|---|
| Texto + parte estructurada opcional | Conservar la voz de la artista y hacer comprobable lo que se pueda. | *Tuya* |
| Límites solo en texto = revisión humana siempre | Nunca aparentar una seguridad que no existe. | Diseño, aceptado por ti |
| 3 publicaciones por semana, 2 semanas | Capacidad realista y calendario corto para ajustar pronto. | *Tuya* |
| `save_rate` para elegir formato | Los guardados indican interés en volver al contenido. | *Tuya* |
| Autonomía máxima de nivel 2; solo la artista decide | Pregunta central de la tesis: la autoridad creativa es de la artista. | *Tuya* |
| Regla de preferencia con `kind` y `value` | Más fácil de validar que `{"avoid_weekday": "lunes"}`. | Diseño |
| Guardrails reúnen todos los problemas | Quien corrija (artista o LLM) debe verlos todos a la vez. | Diseño |
| "Baja" sin evidencia = bloqueo | Guardrail de honestidad: no se afirma certeza sin datos. | Diseño |
| Tolerancia del 1 % en la mediana | Permitir redondeo, no invención. | Diseño |
| El estado no se guarda en la recomendación | La propuesta original nunca cambia; las decisiones viven en su registro. | Diseño |
| Una edición que viola un límite se señala, pero no se anula | La autoridad es de la artista; el sistema informa. | Diseño, **para validar contigo** |
| "Hoy" como parámetro | Resultados reproducibles. | Diseño |
| Formato "por datos" solo con al menos 2 grupos suficientes | Con un solo grupo no hay comparación posible. | Diseño |

### 6. Flujo de datos

```text
artist_profile.json ──► ArtistProfile ─┐
posts.json ──────────► tuple[Post] ────┤
hoy (date) ────────────────────────────┤
                                       ▼
                     plan_calendar(perfil, posts, hoy, weeks=2, posts_per_week=3, rate="save_rate")
                       1. fechas (sin lunes)
                       2. formato (datos o preferencia)  ◄── compare_groups
                       3. materiales (no bloqueados)
                       4. review_recommendation()  ◄── check_recommendation + verify_evidence
                                       │
                                       ▼
                     CalendarPlan(recommendations, reports, notes) ──► describe_calendar()
                                       │
                         la artista decide (approve / edit / reject)
                                       ▼
                     record_decision() ──► data/private/decisions.jsonl (append-only, fuera de Git)
                                       ▼
                     current_status() / decision_summary()  ──► métricas de la Fase 7
```

### 7. Comandos utilizados

| Comando | Qué hace |
|---|---|
| `.venv/bin/python -m pytest -v tests/<archivo>.py` | Ejecuta las pruebas de un archivo. |
| `.venv/bin/python -m pytest -v ... -k "palabras"` | Ejecuta solo las pruebas cuyo nombre coincide. |
| `python3 -I - data/synthetic/posts.json <<'EOF' ... EOF` | Script independiente que calcula `save_rate` por formato (valores esperados de la evidencia). |
| `python3 -c "from datetime import date, timedelta; ..."` | Calcula de antemano las fechas del calendario y los días de la semana. |
| `git check-ignore -v data/private/decisions.jsonl` | Confirma que el registro real de decisiones está ignorado por Git (línea 24 del `.gitignore`). |
| `ls data/` | Confirma que las pruebas no crearon `data/private/`. |

No se instaló ninguna dependencia nueva.

### 8. Pruebas realizadas y resultados observados

| Momento | Resultado |
|---|---|
| Crear `vocabulary.py` (antes del 5a) | `156 passed` (sin modificar pruebas) |
| Ampliar `artist.py` con campos opcionales | `156 passed` (sin modificar pruebas) |
| Sub-paso 5a | `169 passed` (+13) |
| Sub-paso 5b | `197 passed` (+28) |
| Sub-paso 5c | `208 passed` (+11) |
| Sub-paso 5d | `232 passed` (+24) |
| Sub-paso 5e | **`249 passed`** (+17) ✅ |

Pruebas por archivo: `test_artist.py` 34, `test_posts.py` 56, `test_stats.py` 19, `test_analysis.py` 38, `test_post_insights.py` 20, `test_recommendations.py` 39, `test_decisions.py` 24, `test_planner.py` 17 y `test_smoke.py` 2.

**Valores esperados calculados aparte:**

```text
save_rate por formato (comparables):
  carousel [POST-002, POST-006, POST-010] n=3 mediana=0.0454545...
  image    [POST-001, POST-008]           n=2 mediana=0.0157142...
  reel     [POST-003, POST-007]           n=2 mediana=0.0182472...
Fechas del calendario (hoy = martes 2026-10-27, sin lunes, 3 por semana):
  2026-10-28 mié, 2026-10-30 vie, 2026-11-03 mar, 2026-11-04 mié, 2026-11-06 vie, 2026-11-10 mar
```

**Guardrails ante una recomendación que viola varias reglas:**

```text
REC-001: BLOQUEADA
  ✗ el material 'M-03' está bloqueado por el límite B-02 ("No publicar fragmentos de canciones sin terminar.")
  ✗ el formato 'reel' necesita al menos un material de tipo image o video
  ✗ declara incertidumbre 'baja' sin ninguna evidencia de datos
  ⚠ la ventana cae solo en lunes; PR-01 (...)
  ⚠ formato 'reel', pero PR-02 prefiere 'carousel' (...)
  ? B-01 ... (no comprobable automáticamente)
  ? B-03 ... (no comprobable automáticamente)
```

**Evidencia inventada:**

```text
✗ evidencia 1 (save_rate por format, grupo 'carousel'): no coincide con los datos
  (n citado 5, real 3; mediana citada 0.25, real 0.0454545...; publicaciones citadas POST-002, POST-006, reales POST-002, POST-006, POST-010)
```

**Correcciones hechas durante la fase, por honestidad:**
- En el 5b se eliminó una importación sin usar con un `del` confuso, antes de ejecutar.
- En el 5c la mediana de ejemplo pasó de 0.045 a 0.0455: estaba a 0.99 % del valor real, justo en el límite de tolerancia.
- En el 5d se reemplazó un `pytest.raises(Exception)` demasiado amplio por el error exacto.
- En el 5e se añadió la nota de materiales repetidos y se tradujo el estado mostrado.

### 9. Decisiones técnicas y alternativas

| Decisión | Alternativas | Por qué esta |
|---|---|---|
| Validador determinista que revisa a cualquier proponente | Confiar en que el LLM respete las instrucciones | Un LLM puede equivocarse o ser manipulado; un guardrail en código no. |
| Recalcular la evidencia | Confiar en la evidencia citada | Detecta alucinaciones de forma objetiva. |
| Registro JSON Lines *append-only* | Base de datos; reescribir un JSON | Sin dependencias, legible y con historial completo que no se puede alterar por accidente. |
| Generador base con reglas | Ir directo al LLM | Da una línea base para evaluar y un sistema útil aunque no haya LLM. |
| `vocabulary.py` | Importar dentro de una función; duplicar constantes | La solución estándar y explícita a una importación circular. |
| Ediciones fuera de los guardrails | Impedir guardar ediciones que violan límites | Respeta la autoridad de la artista; la revisión igualmente lo señala. |

### 10. Limitaciones, riesgos y pendientes

- **Límites en texto:** B-01 y B-03 no se pueden comprobar automáticamente; dependen de la revisión humana en cada propuesta.
- **Solo dos tipos de regla de preferencia** (`avoid_weekday` y `prefer_format`). Otras preferencias quedan como texto.
- **El generador base es simple:** usa un solo formato para todo el calendario, no genera captions ni ideas creativas y repite materiales cuando faltan. Lo dice en sus notas.
- **Con los datos sintéticos manda la preferencia,** porque solo hay un formato con n ≥ 3 en `save_rate`.
- **Las ediciones que violan un límite se señalan, pero no se impiden.** Es una decisión que conviene validar con la artista real.
- **No se comprueba que una decisión corresponda a una recomendación que se haya mostrado;** quien registre decisiones debe hacerlo.
- **"Más reciente" es el orden del archivo;** si alguien editara el archivo a mano, podría alterarlo. El diseño asume que solo se escribe con `record_decision`.
- **No existe interfaz para la artista:** las decisiones se registran desde código. 📋 Fase 6 (Hermes) o una interfaz sencilla.
- 📋 **Guardrail pendiente:** impedir recomendaciones que pidan imitar el estilo de otra persona artista. Será relevante cuando el LLM genere texto (Fase 6).
- 📋 **Próximo:** Fase 6, integración controlada con Hermes, en la que el LLM proponga con el mismo contrato y pase por `review_recommendation`.

### 11. Cómo reproducir y comprobar

```bash
cd ~/Tesis/genevieve-os
.venv/bin/python -m pytest -v
```

Resultado esperado: `249 passed`.

Generar el calendario base:

```bash
.venv/bin/python -c "from datetime import date; from genevieve.artist import load_artist_profile; from genevieve.posts import load_posts; from genevieve.planner import plan_calendar, describe_calendar; print(describe_calendar(plan_calendar(load_artist_profile('data/synthetic/artist_profile.json'), load_posts('data/synthetic/posts.json'), date(2026, 10, 27))))"
```

**Experimentos:**
1. En una copia del perfil en `data/private/`, quita `"blocked_material_ids": ["M-03"]` de B-02 y genera el calendario. ¿Aparece M-03? (No, porque es audio y no sirve para un carrusel.) Ahora revisa una recomendación de reel con M-03 y M-01: ¿qué dice la revisión? (Ya no bloquea, y B-02 pasa a "requiere revisión humana".)
2. Cambia `rate="like_rate"` en `plan_calendar`. Con `like_rate`, carruseles e imágenes tienen n=3: ¿qué formato elige y con qué incertidumbre?
3. Registra decisiones en un archivo temporal con `record_decision` (aprueba REC-001, rechaza REC-002) y pásalas a `describe_calendar(plan, decisiones)`.

### 12. Glosario incremental

| Término | Significado |
|---|---|
| Guardrail | Regla que limita lo que el sistema puede hacer, escrita en código. |
| Contrato / *schema* | Definición de qué campos debe traer un objeto. |
| Bloqueo / advertencia | Impide mostrar / muestra señalando el problema. |
| Revisión humana | Lo que la máquina no puede comprobar, señalado para una persona. |
| Alucinación | Dato inventado por un LLM que parece plausible. |
| Antialucinación por recálculo | Volver a calcular lo citado y compararlo con los datos reales. |
| Tolerancia relativa | Margen proporcional al valor (p. ej. 1 %). |
| *Human-in-the-loop* | Una persona aprueba antes de que el sistema actúe. |
| Máquina de estados | Objeto con estados definidos y transiciones explícitas. |
| *Append-only* | Solo se añade; nunca se reescribe ni se borra. |
| JSON Lines | Un objeto JSON por línea. |
| Línea base (*baseline*) | Método simple de referencia para evaluar otro más complejo. |
| Importación circular | Dos módulos que se importan mutuamente y fallan al cargarse. |
| `@property` | Método que se usa como un campo. |
| `parametrize` | Misma prueba con varios datos. |
| Ida y vuelta (*round-trip*) | Convertir y volver a convertir sin perder información. |
| Redondeo del banquero | `round(2.5) == 2`: al par más cercano. |
| Nivel de autonomía | Hasta dónde actúa el sistema sin la persona (aquí, máximo nivel 2). |

### 13. Preguntas de comprensión

1. **¿Por qué el validador revisa también las propuestas del generador base, que escribimos nosotros?**
   Porque el generador también puede equivocarse, y porque así el LLM y el generador pasan exactamente por la misma puerta: la comparación en la Fase 7 es justa.

2. **¿Qué pasa con B-01 ("No mostrar a mi familia...") en cada recomendación?**
   Aparece como "requiere revisión humana": la máquina no puede comprobarlo, así que nunca lo da por cumplido.

3. **¿Por qué "incertidumbre baja sin evidencia" es un bloqueo y no una advertencia?**
   Porque afirmar certeza sin datos es deshonesto. Sin evidencia se permite "media" o "alta", con una advertencia.

4. **Una recomendación cita "carruseles: n=5, mediana 25 %". ¿Qué hace el sistema?**
   Recalcula con los datos reales (n=3, mediana 4.5 %), ve que no coincide y la bloquea.

5. **¿Por qué el registro de decisiones solo añade líneas?**
   Para conservar el historial completo, que es evidencia para la tesis, y para que ninguna decisión se pierda o se altere por accidente.

6. **¿Puede Genevieve aprobar su propia recomendación?**
   No: una decisión con `decided_by` distinto de `"artist"` se rechaza.

7. **Si la artista edita una propuesta para usar M-03, ¿qué ocurre?**
   La edición se registra (la autoridad es suya), pero la revisión de la versión editada la señala como bloqueada por B-02, para que lo sepa.

8. **¿Por qué, con los datos sintéticos, el generador elige carrusel "por preferencia" y no "por datos"?**
   Porque en `save_rate` solo los carruseles tienen n ≥ 3. Con un único grupo suficiente no hay comparación posible.

9. **¿Por qué "hoy" es un parámetro en vez de leerse del reloj?**
   Para que el mismo input dé siempre el mismo resultado, y las pruebas no cambien según el día en que se ejecuten.

10. **¿Qué es una importación circular y cómo se resolvió?**
    Dos módulos que se importan entre sí y fallan al cargarse. Se movieron los formatos y los días a `vocabulary.py`, que no importa nada de Genevieve.

---

## Paso 6 — Día 1 del prototipo: correcciones de la revisión e ingesta de fotos y videos

**Fecha:** 27 de octubre de 2026
**Fase:** Prototipo integrado, Día 1 de 7 (plan del 28 de octubre al 3 de noviembre)
**Estado:** ✅ 5 errores de la revisión corregidos, con 9 pruebas que fallan con el código anterior y pasan con el nuevo · ✅ ingesta de fotos y videos implementada; 271 pruebas pasando · ✅ commit `cbbda9b` creado y aprobado por ti (17 archivos). Antes del commit se comprobó que el staging no contenía `.env`, registros `.jsonl`, medios ni `data/private/`, y que las pruebas pasaban.

### 1. Objetivo en lenguaje sencillo

El alcance cambió: la primera entrega es un **prototipo con el que hacer pruebas**, en una semana. La artista solo sube su material, y Genevieve lo entiende, lo edita de forma básica y lo propone en un calendario que ella aprueba, edita o rechaza.

El Día 1 tiene dos partes:
1. **Corregir antes de construir encima.** Una revisión independiente del código (un subagente con otro modelo) encontró 5 errores reales. El más grave: un límite inviolable se podía saltar escribiendo un tag con mayúsculas. Ahora que los tags los propondrá un modelo de visión, ese error sería mucho más probable.
2. **Recibir fotos y videos.** Guardar el original intacto, crear una copia de trabajo sin la ubicación GPS, y medir los datos técnicos que necesitarán las ediciones del Día 2.

### 2. Conceptos nuevos

- **Normalización Unicode (NFC y NFD).** Una letra con acento se puede guardar como un carácter (`ó`, NFC) o como dos (`o` + acento, NFD). Se ven iguales, pero para la computadora son textos distintos. NFC las junta en una sola forma.
- **`casefold()`.** Una versión más completa de `lower()` para comparar sin distinguir mayúsculas (por ejemplo, convierte la `ß` alemana en `ss`).
- **NaN e infinito.** "No es un número" (*Not a Number*) e infinito son valores válidos de `float`. El estándar JSON no los permite, pero el lector de Python sí. Cualquier comparación con NaN es falsa, así que `NaN < 0` no detecta nada.
- **Tolerancia absoluta frente a relativa.** La relativa es un porcentaje del valor (1 % de 640 son 6.4). La absoluta es una distancia fija (±0.5).
- **Ruta absoluta frente a relativa.** `data/private/x` depende de la carpeta desde donde se ejecute el programa. `/Users/.../genevieve-os/data/private/x` no.
- **Metadatos EXIF.** Datos que la cámara guarda dentro de la foto: modelo del teléfono, fecha, **ubicación GPS** y orientación.
- **Huella digital (hash SHA-256).** Un código que depende solo del contenido del archivo: dos archivos iguales tienen la misma huella aunque se llamen distinto.
- **Copia de trabajo.** Una copia del material sobre la que se edita, para que el original nunca se toque.
- **Contenedor y códec.** El contenedor (`.mp4`, `.mov`) es la "caja"; el códec (`h264`, `aac`) es cómo se comprimen dentro el video y el audio. `-c copy` cambia la caja sin volver a comprimir.
- **Escritura atómica.** Escribir en un archivo temporal y reemplazar el definitivo de un solo golpe, para que una interrupción nunca deje un archivo a medias.

### 3. Componente creado y relación con la arquitectura

```text
La artista sube un archivo
        │
        ▼
media.py ── ingest_media()
        ├─ originals/MED-xxxx.jpg   copia exacta (nunca se modifica)
        ├─ working/MED-xxxx.jpg     sin metadatos, ya girada → Día 2: ediciones
        ├─ working/MED-xxxx_poster.jpg  portada del video → Día 4: modelo de visión
        └─ catalog.json             datos técnicos → Día 2 (ediciones), Día 5 (interfaz)
```

`media.py` es la entrada de todo el material visual. Todo vive en `data/private/media/`, fuera de Git. `paths.py` es nuevo: calcula una sola vez las rutas absolutas que comparten `decisions.py` y `media.py`.

### 4. Archivos creados o modificados

| Archivo | Cambio |
|---|---|
| `src/genevieve/vocabulary.py` | `normalize_tag()`: la forma única de un tag. |
| `src/genevieve/validation.py` | `tag_list()`; `_check_number` rechaza NaN e infinito. |
| `src/genevieve/artist.py` | Los tags y `blocked_tags` se leen con `tag_list()`. |
| `src/genevieve/recommendations.py` | Comparación de tags normalizada; tolerancia de conteos ±0.5; comentario desactualizado corregido. |
| `src/genevieve/planner.py` | Comparación de tags normalizada; proyecto tomado del material; imports comentados. |
| `src/genevieve/decisions.py` | Ruta absoluta del registro; salto de línea antes de añadir. |
| `src/genevieve/paths.py` | **Nuevo.** `REPO_ROOT` y `PRIVATE_DIR`. |
| `src/genevieve/media.py` | **Nuevo.** Ingesta de fotos y videos y catálogo. |
| `tests/test_media.py` | **Nuevo.** 14 pruebas con medios sintéticos generados al vuelo. |
| `tests/test_artist.py`, `test_posts.py`, `test_recommendations.py`, `test_decisions.py`, `test_planner.py` | 9 pruebas nuevas o actualizadas, una por error. |
| `pyproject.toml` | Dependencias `Pillow` e `imageio-ffmpeg`. |

### 5. Explicación del código y decisiones importantes

**Las 5 correcciones:**

| # | Error | Corrección |
|---|---|---|
| 1 | Un tag "Familia" se saltaba un límite sobre "familia" (y lo mismo con NFD frente a NFC). | Los tags se normalizan **al leerlos** (`tag_list`) y **otra vez al compararlos**, por si alguien construye un `Material` en código. Dos tags que solo difieren en mayúsculas cuentan como duplicados. |
| 2 | NaN e infinito pasaban como números válidos. | `math.isfinite()` en `_check_number`, que usan todos los números del modelo. |
| 3 | Si el registro no terminaba en salto de línea, la nueva decisión se pegaba a la anterior y el registro dejaba de poder leerse. | `record_decision` mira el último byte y añade `\n` si falta. |
| 4 | Con el 1 % relativo, citar 646 cuando el dato real era 640 pasaba como "redondeo". | Las **tasas** siguen con el 1 % relativo; los **conteos** usan ±0.5 absoluto, porque su mediana solo puede ser entera o terminar en .5. |
| 5 | El generador asignaba siempre el primer proyecto del objetivo, con una advertencia falsa si el material era del segundo. | El proyecto se toma del material principal. |

Detalles de mantenimiento: la ruta del registro ahora es absoluta, se corrigió el comentario "Pendiente desde la Fase 3", y los imports del generador ya tienen comentarios.

**La ingesta (`media.py`):**
- `ingest_media()` decide el tipo por la extensión, calcula la huella y el id (`MED-` + 12 caracteres de la huella). Si ese contenido ya estaba en el catálogo, devuelve lo que había, sin duplicar.
- **Fotos.** Pillow lee la foto, anota si traía GPS y la gira según su orientación EXIF (`exif_transpose`). Luego la guarda como JPEG de calidad 95 **sin EXIF**, pero **conservando el perfil de color ICC**, para que los colores de la obra no cambien.
- **Videos.** No hay `ffprobe`, así que los datos se leen del texto de `ffmpeg -i` con expresiones regulares: tamaño, duración, fps, si hay audio, si hay ubicación y la rotación del teléfono. Si la rotación es de 90° o 270°, se intercambian ancho y alto. La copia de trabajo usa `-map_metadata -1 -c copy`: quita la ubicación sin volver a comprimir y conserva la rotación. La portada es el cuadro de la mitad del video.
- El original se copia **al final**: si el archivo estaba dañado, el error ocurre antes y no queda basura en la biblioteca.
- El catálogo se guarda con **escritura atómica**.
- Lo que no aplica vale `None`: una foto no tiene duración, que no es lo mismo que 0 segundos.

### 6. Flujo de datos

1. Archivo subido → `media_kind()`: ¿foto, video o formato no aceptado (por ejemplo, HEIC)?
2. → `file_sha256()` → id. ¿Ya está en el catálogo? Si sí, se devuelve el que había.
3. → `_ingest_image()` o `_ingest_video()`: copia de trabajo, portada y datos técnicos.
4. → Copia exacta del original.
5. → `MediaInfo` añadido a `catalog.json`.

### 7. Comandos utilizados

```bash
.venv/bin/python -m pip install Pillow imageio-ffmpeg     # 23 s
.venv/bin/python -m pip install --upgrade pip                                  # pip 24.0 -> 26.2.2
.venv/bin/python -m pip install --only-binary cryptography mcp streamlit       # Días 3 y 5
.venv/bin/python -m pytest -q
git stash push -- src/ && pytest -k "..." && git stash pop   # ¿las pruebas nuevas detectan los errores?
```

También se leyeron **solo** las líneas de modelo y proveedor de la configuración de Hermes, sin claves: el modelo por defecto es `upstage/solar-mini4:free`, con el proveedor `nous`, y no hay ningún modelo de visión configurado. Esto se resuelve el Día 4.

### 8. Pruebas realizadas y resultados observados

- `pytest -q`: **271 passed** (eran 249; 8 pruebas nuevas por los errores, 1 actualizada y 14 de medios).
- **Prueba de que las pruebas sirven:** con el código anterior, las 9 pruebas de los errores **fallan** (`9 failed`); con el corregido, pasan.
- Pruebas de medios (14), todas con medios sintéticos generados en `tmp_path`:
  - El original es idéntico byte por byte (incluso conserva su GPS) y la copia de trabajo no tiene EXIF.
  - Una foto 40x20 con orientación 6 se ve 20x40; un video 320x240 rotado 90° se ve 240x320, y su portada también.
  - Brillo de una foto blanca ≈ 1 y de una negra ≈ 0.
  - Video: 2 s, 25 fps, con y sin audio; la copia de trabajo ya no tiene ubicación.
  - El catálogo se relee igual; el mismo contenido con otro nombre no se duplica.
  - HEIC se rechaza con una sugerencia; una imagen dañada se rechaza sin dejar archivos.

### 9. Decisiones técnicas y alternativas

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| `imageio-ffmpeg` (ffmpeg dentro de un paquete de Python) | Instalar ffmpeg con Homebrew | No hay Homebrew en la máquina, y así `pip install` basta para reproducir el entorno. |
| Leer `ffmpeg -i` con expresiones regulares | `ffprobe` (salida en JSON) | El paquete no trae `ffprobe`. El riesgo es que cambie el formato del texto; las pruebas lo detectarían. |
| Normalizar los tags al leer **y** al comparar | Solo al leer | Defensa en profundidad: es un límite inviolable. |
| Copia de trabajo de las fotos en JPEG 95 | PNG sin pérdida | PNG pesa mucho más; con calidad 95 la diferencia no se ve. Se pierde la transparencia, que Instagram no usa. |
| El id depende del contenido | Un número consecutivo | Evita duplicados y da siempre el mismo id al mismo archivo. |

### 10. Limitaciones, riesgos y pendientes

- **HEIC no se acepta todavía.** Es el formato por defecto del iPhone. Se resuelve con el complemento `pillow-heif` si las pruebas con artistas lo necesitan; por ahora, el mensaje de error pide exportar a JPEG.
- El brillo del video se mide en **un solo cuadro** (la portada), no en todo el video.
- Los datos del video dependen del formato de texto de ffmpeg 7.1.
- `mcp` (2.3.0) y `streamlit` (1.66.1) ya están instalados, y se añadirán a `pyproject.toml` el día en que se usen. El primer intento falló: con pip 24.0, `cryptography` (una dependencia de `mcp`) intentó compilarse desde el código fuente y no encontró OpenSSL. Se resolvió actualizando pip dentro del `.venv` y pidiendo solo paquetes ya compilados (`--only-binary`).
- No hay límite de tamaño de archivo.
- Hermes no tiene un modelo de visión configurado (pendiente del Día 4).

### 11. Cómo reproducir y comprobar

```bash
.venv/bin/python -m pip install -e ".[dev]"
.venv/bin/python -m pytest -v tests/test_media.py
```

Para ingerir una foto o un video propio (se guarda en `data/private/media/`, fuera de Git):

```bash
.venv/bin/python -c "from genevieve.media import ingest_media, describe_media; print(describe_media(ingest_media('ruta/a/mi_foto.jpg')))"
```

### 12. Glosario incremental

| Término | Significado |
|---|---|
| NFC / NFD | Dos formas Unicode de escribir la misma letra acentuada. |
| `casefold()` | Minúsculas "fuertes" para comparar textos. |
| NaN | "No es un número": un `float` que no se puede comparar. |
| Tolerancia absoluta / relativa | Distancia fija frente a porcentaje del valor. |
| EXIF | Metadatos de la cámara dentro de una foto (incluida la ubicación GPS). |
| Perfil ICC | Describe cómo deben verse los colores de una imagen. |
| SHA-256 | Huella digital del contenido de un archivo. |
| Contenedor / códec | La "caja" del video y la forma de comprimirlo. |
| `-c copy` | Cambiar de contenedor sin volver a comprimir. |
| Escritura atómica | Reemplazar un archivo de un solo golpe. |
| Copia de trabajo | Copia sobre la que se edita; el original no se toca. |

### 13. Preguntas de comprensión

1. **¿Por qué el error de las mayúsculas se volvió más urgente con el nuevo alcance?**
   Porque los tags los propondrá un modelo de visión, que puede escribir "Familia" o "FAMILIA", y no la artista con cuidado.

2. **¿Cómo sabemos que las pruebas nuevas realmente detectan los errores?**
   Se ejecutaron contra el código anterior y las 9 fallaron; contra el corregido, pasan.

3. **¿Por qué `NaN < 0` no basta para rechazar un NaN?**
   Porque cualquier comparación con NaN es falsa: NaN no es menor, ni mayor, ni igual que nada.

4. **¿Por qué los conteos usan una tolerancia absoluta y las tasas una relativa?**
   La mediana de un conteo es entera o termina en .5, así que no hay nada que redondear. Una tasa como 0.0454545… sí se redondea al citarla.

5. **¿Por qué se guarda el original con su GPS si la ubicación es un dato personal?**
   Porque el original es el archivo de la artista y no se altera; vive en `data/private/`, fuera de Git. Lo que sale hacia las ediciones, el modelo de visión o Instagram es la copia de trabajo, sin GPS.

6. **¿Por qué se conserva el perfil de color al quitar los metadatos?**
   Porque no contiene datos personales y, sin él, los colores de la obra podrían verse distintos.

7. **Un video grabado con el teléfono en vertical aparece como 1920x1080 en el archivo. ¿Qué tamaño anota Genevieve?**
   1080x1920, porque lee la rotación y anota el tamaño tal como se ve.

8. **¿Qué pasa si la artista sube dos veces la misma foto con nombres distintos?**
   Tienen la misma huella, así que reciben el mismo id y no se duplica.

---

## Paso 7 — Día 2 del prototipo: ediciones automáticas con receta

**Fecha:** 27 de octubre de 2026
**Fase:** Prototipo integrado, Día 2 de 7
**Estado:** ✅ seis ediciones automáticas con receta, más pistas de audio en la ingesta; 303 pruebas pasando · ✅ commit `0a88d7a` creado y aprobado por ti (6 archivos). Antes del commit se comprobó que el staging no contenía `.env`, registros `.jsonl`, medios ni `data/private/`, y que las pruebas pasaban.

### 1. Objetivo en lenguaje sencillo

Que el material de la artista salga **listo para Instagram** sin que ella lo edite: con la proporción y el tamaño del formato, la duración recortada, el volumen igualado, el brillo corregido con cuidado y un texto encima. Y que cada cambio quede escrito en una **receta** que ella pueda leer y deshacer.

Valores que autorizaste:
- **Encajar con fondo difuminado** cuando recortar quitaría más del 20 % de la imagen.
- **Duración máxima:** 30 s en los reels y 15 s en las historias.
- **Texto:** blanco, sobre una caja oscura semitransparente, en la parte inferior de la zona segura.
- **Música propia:** mezclada 12 dB por debajo del audio original.

### 2. Conceptos nuevos

- **Proporción (*aspect ratio*).** Ancho entre alto: 4:5 (0.8) en el feed y 9:16 (0.5625) en los reels y las historias.
- **Recortar frente a encajar.** Recortar quita parte de la imagen. Encajar la muestra completa y rellena lo que sobra (aquí, con la misma imagen difuminada).
- **Zona segura.** La parte de la pantalla que la interfaz de Instagram no tapa (nombre y botones arriba; pie de foto y audio abajo).
- **Corrección gamma.** Elevar cada valor de brillo (de 0 a 1) a un exponente: menor que 1 aclara, mayor que 1 oscurece. Cambia los tonos medios sin quemar los blancos.
- **LUFS y EBU R128.** Unidad y norma para medir el volumen como lo percibe el oído. −14 LUFS es el volumen habitual en las redes sociales.
- **Grafo de filtros (`-filter_complex`).** En ffmpeg, una cadena de pasos con nombre (`[0:v]crop…[framed]`) que procesa video y audio en un solo comando.
- **Codificar (*encode*).** Comprimir los cuadros en un formato de video (H.264). Es lo que más tarda.
- **Glifo.** El dibujo de un carácter en una fuente. Si una fuente no tiene el glifo, dibuja un cuadro vacío.
- **Idempotencia.** Repetir una operación no cambia el resultado: aplicar dos veces la misma receta no crea dos archivos.

### 3. Componente creado y relación con la arquitectura

```text
media.py (Día 1)                     edits.py (Día 2)
catálogo + copia de trabajo ──► plan_edits()  ──► EditRecipe (receta, sin tocar archivos)
                                     │                 │  ▲
                                     │                 │  └─ Día 4: el LLM ajusta foco, inicio, texto y audio
                                     ▼                 ▼
                               apply_recipe() ──► derived/DER-xxxx.jpg|.mp4 + DER-xxxx.json
                                                       │
                                                       └─► Día 5: la interfaz muestra el antes y el después
```

Planear y aplicar están separados **a propósito**: la receta se puede revisar, cambiar o apagar antes de gastar minutos codificando video.

### 4. Archivos creados o modificados

| Archivo | Cambio |
|---|---|
| `src/genevieve/edits.py` | **Nuevo.** Receta, planeación, las seis operaciones, texto, aplicación e informe. |
| `src/genevieve/media.py` | Acepta pistas de audio (`.mp3`, `.wav`, `.m4a`, `.aac`) para la música propia. `width`, `height` y `brightness` pueden ser `None` en el audio. |
| `tests/test_edits.py` | **Nuevo.** 31 pruebas. |
| `tests/test_media.py` | 1 prueba nueva (pista de audio). |

### 5. Explicación del código y decisiones importantes

**La receta (`EditRecipe`).** Guarda el material y la huella de su original, el formato, el tamaño final, y una clase de datos por operación: `Framing`, `Trim`, `Tone`, `TextOverlay` y `AudioPlan`. Lo que no se aplica vale `None`, y `notes` explica por qué; por ejemplo: *"color: brillo 50 % dentro del rango; no se corrige"*. Su `id` (`DER-…`) es la huella del JSON de la receta: la misma receta da siempre el mismo id.

**Las operaciones:**

| Operación | Cómo se decide | Cómo se aplica |
|---|---|---|
| Encuadre | `_plan_framing` calcula cuánto quitaría el recorte. Si quita más del 20 %, o si se apagó `crop`, se encaja. El recorte se centra en el `focus` sin salirse de la imagen. | Fotos: `crop` + `resize`, o un fondo con `ImageOps.fit` + desenfoque gaussiano + la imagen completa con `ImageOps.contain`. Videos: filtros `crop`/`scale`, o `split` → `boxblur` + `overlay`. |
| Tamaño | Fijo por formato (`FORMAT_SIZES`). Si el material se amplía más de 1.5 veces, se avisa ("resolución baja"). | Parte del encuadre. |
| Recorte de duración | `_plan_trim`: desde `trim_start`, como máximo 30 s (reel) o 15 s (historia). | `-ss` y `-t` antes de `-i`: ffmpeg solo lee el fragmento. |
| Color y exposición | `_plan_tone`: si el brillo está fuera de 35–65 %, se busca un objetivo en el borde del rango, **sin cambiar más de 15 puntos**. Exponente = ln(objetivo) / ln(brillo). | Fotos: tabla de 256 valores con `point()` + `ImageEnhance.Contrast` (1.05). Videos: filtro `eq=gamma=1/exponente`. |
| Volumen | Activado si hay audio. | `loudnorm` a −14 LUFS, con pico de −1.5 dB. |
| Texto | `find_font` elige una fuente del sistema **que tenga todos los caracteres del texto**. | `render_text_layer` dibuja una capa transparente: ajusta el texto a 4 líneas como máximo, baja el tamaño si hace falta y pone la caja en la parte inferior de la zona segura. En los videos, la capa se superpone con `overlay`. |

**Audio** (`_plan_audio`), los cinco modos:
- `original`: el audio del video, normalizado.
- `music_mix`: la voz a −14 LUFS y la música a −26 LUFS, mezcladas con `amix`. Si el video no tiene audio, pasa a `music_replace` y lo anota.
- `music_replace`: solo la música propia.
- `trending`: el archivo lleva el audio original como respaldo, y la receta lleva la instrucción de qué audio buscar al publicar.
- `none`: sin audio.

**Foto convertida en reel.** Se edita como foto y luego se convierte en un video de 8 s (`-loop 1`), con la música si la hay.

**Apagar una operación.** `without(receta, "tone")` devuelve la misma receta sin esa operación, con su nota y con otro id. El recorte se apaga con `plan_edits(..., disabled={"crop"})`, porque cambia todo el encuadre.

**Un hallazgo antes de escribir el código:** la fuente que trae Pillow **no tiene acentos ni eñes**; dibuja cuadros vacíos. Lo comprobé dibujando "Canción ñandú ÁÉÍÓÚ ¿qué? ¡sí!". Por eso existe `find_font` con su comprobación de glifos.

### 6. Flujo de datos

1. `MediaInfo` (del catálogo) + formato + opciones → `plan_edits()` → `EditRecipe`.
2. `EditRecipe` → `apply_recipe()`:
   - Si ya existe `derived/DER-id.json` con su archivo, se devuelve sin repetir el trabajo.
   - Foto → `_edit_image()`: color → encuadre → texto. Luego JPEG, o un video de 8 s si es un reel.
   - Video → `_edit_video()`: un solo comando de ffmpeg con el recorte, la cadena de video (color → encuadre → texto) y la de audio.
3. La receta se escribe **al final**: si existe la receta, existe el archivo.

### 7. Comandos utilizados

```bash
.venv/bin/python -m pytest -q tests/test_edits.py
.venv/bin/python -m pytest -q
```

También se hizo una **revisión visual**: una imagen horizontal de 1600x1000 editada como reel y como foto del feed, con el texto "Nueva canción este viernes: «Ciudad azul»". En las dos, la imagen queda completa sobre el fondo difuminado y el texto, con sus acentos y comillas, se lee dentro de la zona segura.

### 8. Pruebas realizadas y resultados observados

- `pytest -q`: **303 passed** en unos 2 minutos (eran 271; 31 de ediciones y 1 de audio). Las pruebas de video tardan porque codifican a 1080x1920.
- **Primer intento: 2 pruebas fallaron**, las de la zona segura: la caja de texto terminaba en la fila 1537, y el límite era 1536. Era un **error real de 1 píxel**: Pillow incluye la última fila del rectángulo. Se corrigió en el código (no en la prueba), restando 1.
- Lo que cubren las pruebas:
  - Recorte (pérdida del 3.8 %, caja calculada a mano), encaje (65 %), el foco y el recorte apagado.
  - Medidas finales y original intacto, byte por byte.
  - Brillo: una foto oscura (0.157) sube a 0.307 y una clara (0.922) baja a 0.772. Las dos llegan justo al tope, y una foto en el rango no se toca.
  - Fuente con acentos; texto dentro de la zona segura; texto demasiado largo.
  - Video a reel: 1080x1920, 2 s, con audio. **El volumen pasa de menos de −25 a −14 ± 2 LUFS**, medido con `ebur128`.
  - Recorte de 0.5 a 2 s; un video de 40 s se recorta a 30 o 15 s.
  - Los cinco modos de audio y sus errores.
  - Foto convertida en reel de 8 s con música.
  - Receta de ida y vuelta en JSON, la misma receta no se duplica, quitar una edición y los errores de entrada.

**Rendimiento en tu Mac** (Intel i5 de 2 núcleos), con un video sintético de teléfono de 45 s, 1920x1080 con rotación de 90°:

| Paso | Tiempo |
|---|---|
| Ingesta (copia sin metadatos, datos y portada) | 6.4 s |
| Edición a un reel de 30 s (recorte, texto, volumen, 1080x1920) | **101.6 s** |

### 9. Decisiones técnicas y alternativas

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Planear y aplicar por separado | Una sola función que edita | La receta se revisa y se ajusta (artista o LLM) antes de codificar, que es lo lento. |
| Texto dibujado con Pillow y superpuesto en el video | El filtro `drawtext` de ffmpeg | El mismo dibujo para fotos y videos, con el mismo ajuste de líneas y la misma comprobación de glifos. |
| Fuente del sistema, verificada | Incluir una fuente en el repositorio | Descargar una fuente es una acción externa; las del sistema bastan para el prototipo. |
| Preset `veryfast` | `medium` (mejor compresión) | En esta computadora, `medium` tardaría varias veces más. Instagram vuelve a comprimir todo de todos modos. |
| `loudnorm` de una pasada | Dos pasadas (más exacto) | La mitad de tiempo; la precisión de ±2 LU basta para redes sociales. |
| Tope de 15 puntos de brillo | Corregir hasta el centro del rango | Mejorar sin transformar la obra. |

### 10. Limitaciones, riesgos y pendientes

- **Editar un reel de 30 s tarda unos 100 s** en esta computadora. La interfaz (Día 5) debe editar en segundo plano y mostrar el progreso.
- La suite de pruebas tarda ahora unos 2 minutos.
- El brillo de un video se mide en un solo cuadro (la portada).
- La corrección de brillo es exacta para una imagen de un solo color y aproximada para las demás (el brillo es un promedio).
- El foco del recorte empieza en el centro: puede cortar una cara que esté a un lado, hasta que el Día 4 el modelo de visión lo mueva.
- La fuente depende del sistema operativo. Si no hay ninguna con los caracteres del texto, falla con un mensaje claro.
- Pendiente para el Día 4: el texto que escriba el LLM debe pasar por los guardrails (límites de la artista y la regla contra el plagio).

### 11. Cómo reproducir y comprobar

```bash
.venv/bin/python -m pytest -v tests/test_edits.py
```

Editar un material ya ingerido (se guarda en `data/private/media/derived/`):

```bash
.venv/bin/python -c "from genevieve.media import load_catalog; from genevieve.edits import plan_edits, apply_recipe, describe_recipe; r = plan_edits(load_catalog()[0], 'reel', text='Nueva canción'); apply_recipe(r); print(describe_recipe(r))"
```

### 12. Glosario incremental

| Término | Significado |
|---|---|
| Proporción (*aspect ratio*) | Ancho entre alto. |
| Recortar / encajar | Quitar parte de la imagen / mostrarla completa con relleno. |
| Zona segura | Parte de la pantalla que la interfaz de Instagram no tapa. |
| Gamma | Exponente que cambia los tonos medios. |
| LUFS | Unidad de volumen percibido. |
| Grafo de filtros | Cadena de pasos de ffmpeg con nombre. |
| Codificar | Comprimir un video; lo más lento. |
| Glifo | Dibujo de un carácter en una fuente. |
| Idempotencia | Repetir no cambia el resultado. |
| Receta | JSON con todo lo que se hizo (y no se hizo) en una edición. |

### 13. Preguntas de comprensión

1. **¿Por qué una pintura horizontal no se recorta para un reel?**
   Porque recortarla a 9:16 quitaría el 65 % de la obra, más del 20 % autorizado. Se encaja completa sobre su propio fondo difuminado.

2. **¿Por qué se separa `plan_edits` de `apply_recipe`?**
   Para revisar, ajustar o apagar la receta antes de codificar, que tarda minutos.

3. **Una foto muy oscura tiene un brillo del 10 %. ¿Hasta dónde la aclara Genevieve?**
   Hasta el 25 %: el tope de 15 puntos manda sobre el rango normal (35 %).

4. **¿Qué pasa si el LLM elige `music_mix` para un video sin audio?**
   La receta pasa a `music_replace` y lo explica en una nota.

5. **¿Por qué el audio en tendencia no va dentro del archivo?**
   Instagram solo permite usarlo dentro de la app al publicar. El archivo lleva el audio original como respaldo, y la receta, la instrucción.

6. **¿Cómo se comprobó que el volumen quedó bien?**
   Midiéndolo en el archivo de salida con el filtro `ebur128`: −14 ± 2 LUFS.

7. **¿Por qué no se usó la fuente que trae Pillow?**
   Porque no tiene acentos ni eñes: dibuja cuadros vacíos.

8. **Las dos pruebas de la zona segura fallaron por 1 píxel. ¿Se corrigió la prueba o el código?**
   El código: la caja invadía de verdad una fila de la zona reservada.

9. **Si la artista quita el ajuste de color, ¿se sobrescribe la versión anterior?**
   No: la receta sin color tiene otro id y genera otro archivo. Las dos versiones quedan.

---

## Paso 8 — Día 3 del prototipo: servidor MCP y conexión con Hermes

**Fecha:** 27 de octubre de 2026
**Fase:** Prototipo integrado, Día 3 de 7
**Estado:** ✅ servidor MCP con 8 herramientas, token y aislamiento de red; 328 pruebas pasando · ✅ Hermes se conecta y descubre las 8 herramientas (`hermes mcp test`) · ⚠️ dos bloqueos que dependen de tu decisión (gateway y modelo) · ✅ commit `58328af` creado y aprobado por ti (6 archivos). Antes del commit se comprobó que el staging no contenía `.env`, registros, medios ni `data/private/`, y que `.env.example` lleva el token vacío.

### 1. Objetivo en lenguaje sencillo

Que Hermes, el agente, pueda **usar** lo que Genevieve ya sabe hacer: leer el perfil, ver la biblioteca, analizar, revisar propuestas con los guardrails y editar el material. Y que lo haga **sin recibir acceso a ningún archivo**: Hermes solo puede pedir cosas por las herramientas, y Genevieve decide qué responde. Es la opción A que eligió tu asesor (servidor MCP en lugar de un *harness* propio).

### 2. Conceptos nuevos

- **MCP (Model Context Protocol).** Protocolo estándar para que un agente descubra y llame herramientas de otro programa.
- **Herramienta (*tool*).** Una función con nombre, descripción y parámetros que el modelo puede pedir que se ejecute.
- **Transporte HTTP (*streamable HTTP*) frente a stdio.** Por HTTP, el servidor es un servicio web aparte; por stdio, el agente lanza el programa y le habla por la entrada y la salida estándar.
- **`127.0.0.1` (*loopback*).** La dirección de "esta misma computadora". Un servidor que solo escucha ahí no es visible desde la red.
- **`host.docker.internal`.** El nombre con el que un contenedor de Docker Desktop ve a la computadora anfitriona.
- **Token *bearer*.** Un secreto que se manda en la cabecera `Authorization: Bearer …` para demostrar que se tiene permiso.
- **Comparación en tiempo constante.** Comparar secretos tardando siempre lo mismo, para no dar pistas a quien mide los tiempos.
- **DNS rebinding.** Un ataque en el que una página web engaña al navegador para hablar con servicios locales. Se frena aceptando solo nombres de host conocidos.
- **Middleware ASGI.** Una capa que envuelve una aplicación web de Python y revisa cada petición antes de que llegue a ella.
- **Perfil de Hermes.** Una instancia aislada de Hermes, con su propia configuración, memoria y herramientas.
- **Llamada nativa a herramientas (*function calling*).** La capacidad de un modelo de pedir una herramienta en un formato estructurado que el agente ejecuta. Si el modelo no la tiene, "escribe" la llamada como texto y nada se ejecuta.

### 3. Componente creado y relación con la arquitectura

```text
Tu Mac                                          Contenedor Docker
genevieve-os/.venv                              Hermes, perfil "genevieve"
mcp_server.py en 127.0.0.1:8765  ◄── HTTP ───── url: host.docker.internal:8765/mcp
  ├─ BearerTokenMiddleware (token de .env)      headers: Authorization: Bearer <token>
  ├─ protección de host (DNS rebinding)         platform_toolsets: cli: [mcp-genevieve]
  └─ 8 herramientas ─► perfil, posts, catálogo, análisis, guardrails, ediciones
                         (los datos NUNCA salen como archivos: solo como respuestas)
```

### 4. Archivos creados o modificados

| Archivo | Cambio |
|---|---|
| `src/genevieve/mcp_server.py` | **Nuevo.** Servidor, 8 herramientas, middleware del token, lectura de `.env` y `main()`. |
| `tests/test_mcp_server.py` | **Nuevo.** 25 pruebas con un cliente MCP real en memoria. |
| `.env.example` | **Nuevo.** Plantilla sin secretos, con la instrucción para generar el token. |
| `pyproject.toml` | Dependencia `mcp>=2.3,<3`. |
| `.env` | **Nuevo, fuera de Git.** El token real, con permisos `600` (solo tu usuario). |
| `~/.hermes/profiles/genevieve/` | **Nuevo, fuera del repositorio.** Perfil aislado de Hermes; tu configuración por defecto no se tocó. Se guardó una copia de su configuración original (`config.yaml.antes-de-genevieve`). |

### 5. Explicación del código y decisiones importantes

**`create_server(profile_path, posts_path, media_dir)`.** Crea el servidor y registra las herramientas con `@server.tool()`. Las rutas de los datos se fijan aquí y **no son parámetros de ninguna herramienta**: Hermes no puede elegir qué archivo se lee. Los datos se releen en cada llamada, así que el material nuevo aparece sin reiniciar.

| Herramienta | Usa | Qué devuelve |
|---|---|---|
| `profile_summary` | `load_artist_profile` + `describe_profile` | Objetivos, límites (marcando los que solo se pueden revisar a mano), preferencias, proyectos y materiales. |
| `list_media` | `load_catalog` + `describe_media` | La biblioteca con sus ids `MED-…`. |
| `analyze` | `compare_groups` + `describe_comparison` | La comparación, con el aviso de asociación y no causalidad. Valida `attribute` y `measure`. |
| `post_insights` | `describe_post_insights` | Retención, pico de likes y audiencia. |
| `baseline_calendar` | `plan_calendar` + `describe_calendar` | El calendario del generador base (1–8 semanas, 1–7 por semana). |
| `review_recommendation` | `parse_recommendation` + `review_recommendation` | PERMITIDA o BLOQUEADA, con los motivos. |
| `plan_edit` / `apply_edit` | `plan_edits` / `apply_recipe` | La receta, y con `apply_edit` además la versión editada. Comparten `_plan()`, así que nunca difieren. |

**Ids, nunca rutas.** `MEDIA_ID_PATTERN` (`^MED-[0-9a-f]{12}$`) rechaza cualquier otra cosa, como `../../.env`, **antes** de buscarla. Además, la música debe ser de tipo audio y el material, foto o video.

**Errores legibles.** Los fallos se convierten en `ToolError` con un mensaje en español. El agente recibe "la herramienta falló: …" y puede corregirse, en lugar de un fallo del servidor.

**`BearerTokenMiddleware`.** Revisa la cabecera `Authorization` de cada petición HTTP con `hmac.compare_digest`. Si no coincide, responde 401 y la petición nunca llega a MCP.

**`build_http_app`.**
- Exige un token de al menos 32 caracteres.
- Activa la protección contra DNS rebinding con `ALLOWED_HOSTS` = `127.0.0.1`, `localhost` y `host.docker.internal`. La protección que el SDK trae por defecto solo aceptaba `localhost` y habría rechazado al contenedor.

**`INSTRUCTIONS`.** El marco que Hermes recibe al conectarse: nunca publica, respeta los límites, no nombra ni imita a otros artistas, habla de asociaciones y no de causas, y revisa toda propuesta con `review_recommendation`.

**Lo que no existe, a propósito:** no hay herramientas para decidir, publicar, borrar ni subir. Una prueba lo verifica por nombre.

### 6. Flujo de datos

1. Hermes pide `tools/list` → recibe las 8 herramientas con sus descripciones.
2. El modelo decide llamar, por ejemplo, `plan_edit(media_id="MED-…", target_format="reel", text="…")`.
3. HTTP → middleware: ¿el token es correcto? Si no, 401.
4. → protección de host: ¿el nombre es conocido? Si no, se rechaza.
5. → la herramienta valida el id, busca en el catálogo y llama a `plan_edits`.
6. ← texto con la receta. Ningún archivo ni ruta interna sale hacia Hermes.

### 7. Comandos utilizados

```bash
.venv/bin/python -m pytest -q tests/test_mcp_server.py
.venv/bin/python -m genevieve.mcp_server                       # el servidor (tarda ~10 s en arrancar aquí)
curl -X POST http://127.0.0.1:8765/mcp                         # sin token → 401
docker exec awesome_taussig hermes profile create genevieve --no-skills --no-alias
docker exec awesome_taussig hermes -p genevieve mcp test genevieve
docker exec awesome_taussig hermes -p genevieve -t mcp-genevieve -z "…"
```

El token se generó con `secrets.token_urlsafe(32)` y se escribió en `.env` y en la configuración del perfil **sin mostrarse nunca en pantalla**.

### 8. Pruebas realizadas y resultados observados

- `pytest -q`: **328 passed** (eran 303; 25 nuevas).
- Pruebas con un cliente MCP real:
  - Exactamente las 8 herramientas previstas, y ninguna con nombres como decide, publish o delete.
  - El perfil muestra los límites.
  - La biblioteca, tanto vacía como con material.
  - El análisis lleva su aviso de causalidad.
  - Rechazo de atributos desconocidos y de parámetros fuera de rango.
  - Una propuesta válida sale PERMITIDA; una con M-03 sale BLOQUEADA por B-02; una estructura inválida da error.
  - Cuatro ids falsos con forma de ruta, rechazados.
  - Un id inexistente, rechazado, y la música debe ser audio.
  - Planear no crea archivos; aplicar sí.
  - Una operación desconocida da error.
- Pruebas del token: sin token → 401, token incorrecto → 401, token correcto → pasa, token corto → no arranca.
- **Comprobaciones reales de red:**
  - Desde el contenedor, `host.docker.internal` llega a un servidor que en el Mac solo escucha en `127.0.0.1`: sí.
  - Sin token, desde el Mac y desde el contenedor: **401**.
  - Desde la IP de la red Wi-Fi del Mac: **sin conexión**, que es lo correcto.
- **`hermes mcp test genevieve`: `✓ Connected (5993ms)`, `✓ Tools discovered: 8`.**

**Dos hallazgos de la prueba de punta a punta:**

1. **El gateway estacionó la conexión.** El gateway de Hermes, que sirve a todos los perfiles, intentó conectarse en cuanto se escribió la configuración. El servidor todavía estaba arrancando (tarda unos 10 s en esta computadora), así que la conexión falló tras 3 intentos y quedó *parked*. Por eso las consultas con `-z` se ejecutaron **sin herramientas**. Volver a guardar la configuración no la reactiva; hay que reiniciar el gateway.
2. **El modelo gratuito actual no sirve para un agente.** `upstage/solar-mini4:free` no usa llamadas nativas a herramientas: escribe la llamada como texto (`<tool>profile_summary</tool>`) y nada se ejecuta. Peor aún, **inventó un perfil completo** ("explorar la identidad y la memoria… técnicas que fusionan lo digital con lo físico") que no se parece al real (el sencillo "Muelle", fotografía analógica). Es un ejemplo concreto de alucinación para la tesis, y de por qué Genevieve verifica todo con datos.

### 9. Decisiones técnicas y alternativas

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Servidor en el Mac por HTTP | Servidor dentro del contenedor por stdio | Hermes no recibe acceso a archivos, y Genevieve usa su `.venv` con ffmpeg y Pillow. |
| `127.0.0.1` + token + protección de host | Escuchar en `0.0.0.0` | Nada queda expuesto a la red Wi-Fi. |
| Perfil nuevo de Hermes | Modificar la configuración por defecto | Tu Hermes de siempre no cambia; Genevieve queda aislada. |
| `platform_toolsets: cli: [mcp-genevieve]` y `-t mcp-genevieve` | Las herramientas por defecto (terminal, archivos, navegador) | Mínimo privilegio. |
| Ids del catálogo como parámetros | Rutas de archivo | Hermes no puede salirse de la biblioteca. |
| Leer `.env` con una función propia | El paquete `python-dotenv` | Una dependencia menos para 15 líneas. |

### 10. Limitaciones, riesgos y pendientes

- **Bloqueo 1 — gateway:** hay que reiniciar el gateway de Hermes, que es compartido por todos tus perfiles, para que tome la conexión. Pendiente de tu autorización.
- **Bloqueo 2 — modelo:** hace falta un modelo con llamadas nativas a herramientas, y para el Día 4 también con visión. El catálogo de Hermes lista 8 modelos gratuitos así en OpenRouter (por ejemplo, `google/gemma-4-31b-it:free`, con imagen y video). Requiere una cuenta y una clave de OpenRouter, que debes crear tú. Pendiente de tu decisión.
- Los modelos gratuitos tienen límites de uso diario, y pueden usar los datos para entrenar. Con datos sintéticos no importa; con el material real de una artista, sí.
- El servidor se arranca a mano y tarda unos 10 s. La interfaz del Día 5 debe arrancarlo, o comprobar que ya está corriendo, antes de llamar a Hermes.
- `apply_edit` puede tardar unos 2 minutos con un video; el `timeout` del perfil se subió a 600 s.

### 11. Cómo reproducir y comprobar

```bash
cp .env.example .env    # y pon un token generado con el comando que trae el archivo
.venv/bin/python -m genevieve.mcp_server
docker exec awesome_taussig hermes -p genevieve mcp test genevieve
.venv/bin/python -m pytest -v tests/test_mcp_server.py
```

### 12. Glosario incremental

| Término | Significado |
|---|---|
| MCP | Protocolo para que un agente use herramientas de otro programa. |
| Herramienta (*tool*) | Función que el modelo puede pedir que se ejecute. |
| HTTP / stdio | Dos formas de hablar con un servidor MCP. |
| `127.0.0.1` | "Esta misma computadora". |
| `host.docker.internal` | El Mac, visto desde un contenedor. |
| Token *bearer* | Secreto que acompaña cada petición. |
| DNS rebinding | Ataque que se frena aceptando solo nombres de host conocidos. |
| Middleware | Capa que revisa cada petición antes de la aplicación. |
| Perfil de Hermes | Instancia aislada de Hermes. |
| Llamada nativa a herramientas | Pedir una herramienta en formato estructurado; sin ella, el modelo solo "escribe" la llamada. |

### 13. Preguntas de comprensión

1. **¿Por qué Hermes no recibe acceso a los archivos de la artista?**
   Por mínimo privilegio: solo puede pedir cosas por las 8 herramientas, y cada una decide qué responde.

2. **Si Hermes pide `plan_edit(media_id="../../.env")`, ¿qué pasa?**
   Se rechaza antes de buscar nada, porque no tiene la forma de un id `MED-…`.

3. **¿Por qué hubo que añadir `host.docker.internal` a la protección de host?**
   Porque la protección del SDK solo aceptaba `localhost`, y el contenedor llega al Mac con ese otro nombre.

4. **¿Qué demuestra que la red está bien cerrada?**
   Sin token, la respuesta es 401, y desde la IP Wi-Fi no hay conexión.

5. **¿Por qué el modelo gratuito "respondió" sin usar la herramienta?**
   No tiene llamadas nativas a herramientas: escribió la llamada como texto y luego inventó la respuesta.

6. **¿Qué lección deja para la tesis esa respuesta inventada?**
   Que el modelo puede sonar convincente sin haber consultado nada. Por eso las propuestas se verifican con los guardrails y la evidencia se recalcula.

7. **¿Por qué se creó un perfil nuevo en lugar de editar la configuración de Hermes?**
   Para no tocar tu Hermes de siempre y para limitar las herramientas solo a Genevieve.

---

## Paso 9 — Día 3 (cierre): modelo gratuito, candados de gasto y gateway de Hermes

**Fecha:** 28 de octubre de 2026
**Fase:** Prototipo integrado, Día 3 de 7 (cierre de los dos bloqueos del Paso 8)
**Estado:** ✅ Hermes usa las herramientas de Genevieve de punta a punta con un modelo gratuito · ✅ cuatro capas contra gastos en OpenRouter · ✅ gateway reparado tras el reinicio · Sin cambios de código: solo README, esta bitácora y configuración fuera de Git. Incluido en el commit `966ef77` del Día 4.

### 1. Objetivo en lenguaje sencillo

Resolver los dos bloqueos del Paso 8: poner un modelo que **sí** llame herramientas (gratis) y reiniciar el gateway para que Hermes tome la conexión. Además, asegurar que el prototipo **no pueda gastar dinero**.

### 2. Conceptos nuevos

- **OpenRouter.** Un servicio que da acceso a muchos modelos con una sola clave. Los modelos que terminan en `:free` no cuestan.
- **Plan gratuito (*free tier*).** Cuenta sin créditos comprados. Un modelo de pago sin saldo responde con el error 402 ("Payment Required") en lugar de cobrar.
- **Límite de crédito de una clave.** Tope de gasto que se pone a cada clave.
- **Error 429 (*rate limit*).** "Demasiadas peticiones". En los modelos gratuitos, a veces lo da el proveedor de fondo cuando está saturado.
- **Modelo de respaldo (*fallback*).** Modelo que Hermes prueba si el principal falla.
- **Modelo auxiliar.** El que Hermes usa para tareas internas (resumir conversaciones largas, poner títulos).
- **Socket Unix.** Un "enchufe" en forma de archivo por el que dos programas de la misma máquina se hablan. El gateway de Hermes lo usa para que sus clientes lo encuentren.
- **Permisos `0600` frente a `0755`.** `0600` significa que solo el dueño puede leer y escribir; `0755` permite que otros lean y ejecuten.
- ***Bind mount*.** Una carpeta del Mac montada dentro del contenedor. Aquí, `~/.hermes` aparece como `/opt/data`.

### 3. Componente creado y relación con la arquitectura

No hay componentes nuevos de Genevieve. Se configuró la pieza "modelo" del perfil `genevieve` de Hermes:

```text
Hermes (perfil genevieve)
  modelo principal: google/gemma-4-31b-it:free ──(429)──► respaldo: nvidia/nemotron-3.5-super-vl:free
  tareas internas: free_only = solo modelos ":free"
  herramientas: solo mcp-genevieve ──HTTP + token──► servidor MCP en el Mac
```

### 4. Archivos creados o modificados

| Archivo | Cambio |
|---|---|
| `README.md` | Modelo, candado de gasto, solución del socket y consulta de prueba. |
| `docs/GENEVIEVE_LEARNING_LOG.md` | Este paso y el hash `58328af` en el Paso 8. |
| `~/.hermes/profiles/genevieve/config.yaml` (fuera de Git) | Modelo OpenRouter, `auxiliary.free_only: true`, `fallback_providers`. Copias de respaldo: `.antes-de-openrouter`, `.antes-de-free-only` y `.antes-de-respaldo`. |
| `~/.hermes/profiles/genevieve/.env` (fuera de Git) | `OPENROUTER_API_KEY`, puesta por ti. Nunca se mostró. |

### 5. Explicación de las decisiones importantes

**Las cuatro capas contra gastos:**
1. La cuenta **sin créditos**: un modelo de pago falla con 402 en lugar de cobrar. Es la garantía principal.
2. El **límite de $1** de la clave.
3. El modelo principal y el de respaldo terminan en `:free`.
4. **`auxiliary.free_only: true`.** Al revisar el código de Hermes apareció un riesgo oculto: si una tarea interna falla, Hermes cae por defecto en `google/gemini-3.6-flash`, que **es de pago**. Esta opción oficial lo prohíbe.

Se comprobó consultando a OpenRouter con un script que lee la clave sin imprimirla: `is_free_tier: True`, `usage: 0`, `limit: 1`.

**El gateway que no conectaba.** Después de `docker restart`, todos los clientes (las consultas `-z` y la interfaz de Hermes) fallaban con `Gateway starting: deadline`. La investigación siguió estos pasos:
1. Hermes encuentra su gateway por un socket, `/opt/data/gateway.sock`, y por seguridad exige permisos `0600`.
2. Una prueba controlada mostró que, en la carpeta montada desde el Mac, **cualquier** socket aparece con `0755`, lo cree `root` o `hermes`. En el `/tmp` del contenedor aparece con `0600`. Un `chmod` dentro del contenedor falla ("Invalid argument").
3. Otra prueba mostró que un `chmod 600` hecho **desde el Mac** sí se refleja dentro del contenedor, y la conexión sigue funcionando.
4. Se aplicó al socket real. Los dos perfiles pasaron de "inaccessible" o "starting" a **ready**.

Como el gateway recrea el socket en cada arranque, el paso se repite tras cada reinicio. Quedó documentado en el README.

**El respaldo Nemotron.** Gemma respondió dos veces 429 porque su proveedor de fondo estaba saturado. Con `-m nvidia/nemotron-3.5-super-vl:free` (gratuito, con herramientas e imagen) la consulta funcionó. Se configuró como respaldo automático en lugar de cambiar el modelo principal.

### 6. Flujo de datos

1. `hermes -p genevieve -z "…"` busca el gateway por el socket (ahora con `0600`).
2. El gateway (multiplexor) atiende el perfil `genevieve` y su modelo pide la herramienta `profile_summary`.
3. HTTP con token → servidor MCP del Mac → `describe_profile(...)` → texto.
4. El modelo resume y responde.

### 7. Comandos utilizados

```bash
docker restart awesome_taussig
docker exec -u hermes awesome_taussig …discover_gateway_endpoint…   # diagnóstico
chmod 600 ~/.hermes/gateway.sock                                    # el arreglo (desde el Mac)
docker exec awesome_taussig hermes -p genevieve fallback list
docker exec awesome_taussig hermes -p genevieve -t mcp-genevieve -m nvidia/nemotron-3.5-super-vl:free -z "Usa la herramienta profile_summary …"
```

### 8. Pruebas realizadas y resultados observados

| Prueba | Resultado |
|---|---|
| Estado de la clave en OpenRouter | `is_free_tier: True`, `usage: 0`, `limit: 1` |
| Servidor MCP sin token | 401 |
| Socket de prueba en la carpeta montada | `0755` (como `root` y como `hermes`); en `/tmp`, `0600` |
| `chmod 600` desde el Mac | El contenedor ve `srw-------` y la conexión funciona |
| Descubrimiento del gateway tras el arreglo | `/opt/data ready`, `genevieve ready` |
| Registro de herramientas en el gateway | "MCP server 'genevieve' (HTTP): registered 12 tool(s)" |
| Consulta con Gemma | 429 dos veces (proveedor saturado) |
| Consulta con Nemotron | Respondió con los datos **reales** del perfil: B-02 bloquea M-03; B-01 y B-03 son solo texto. Sin invenciones. |

### 9. Decisiones técnicas y alternativas

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| `chmod 600` desde el Mac | Recrear el contenedor con otra ubicación para el socket | Arreglo mínimo y reversible; no toca el contenedor. |
| Nemotron como respaldo | Cambiar el modelo principal | Gemma funciona cuando no está saturado; con el respaldo no se pierde ninguna consulta. |
| `free_only: true` | Confiar en la falta de créditos | Defensa en profundidad: si algún día compras créditos, sigue sin gastar. |

### 10. Limitaciones, riesgos y pendientes

- El `chmod` del socket hay que repetirlo **tras cada reinicio** del contenedor o del gateway. Una opción futura es automatizarlo.
- Sin créditos, el plan gratuito permite unas **50 peticiones al día**, y cada consulta de Genevieve hace varias. Se medirá el Día 6.
- Los modelos gratuitos pueden saturarse (429) o usar los datos para entrenar. Con datos sintéticos no importa; con material real, hay que avisar a las artistas.
- Aún no se ha probado que Hermes le pase **imágenes** de las herramientas al modelo (Día 4).

### 11. Cómo reproducir y comprobar

```bash
.venv/bin/python -m genevieve.mcp_server          # en una terminal aparte
chmod 600 ~/.hermes/gateway.sock                   # solo si Hermes no conecta
docker exec awesome_taussig hermes -p genevieve -t mcp-genevieve -z "Usa profile_summary y dime los límites de la artista."
```

### 12. Glosario incremental

| Término | Significado |
|---|---|
| OpenRouter | Acceso a muchos modelos con una clave. |
| `:free` | Sufijo de los modelos gratuitos de OpenRouter. |
| 402 / 429 | "Hace falta pagar" / "demasiadas peticiones". |
| *Fallback* | Modelo de respaldo. |
| Modelo auxiliar | El de las tareas internas de Hermes. |
| Socket Unix | Archivo-enchufe para hablar entre programas de la misma máquina. |
| `0600` / `0755` | Permisos: solo el dueño / otros también leen. |
| *Bind mount* | Carpeta del Mac montada en el contenedor. |

### 13. Preguntas de comprensión

1. **¿Cuál es la garantía principal de que OpenRouter no cobra?**
   Que la cuenta no tiene créditos: un modelo de pago responde 402 en lugar de cobrar.

2. **¿Por qué no bastaba con elegir un modelo `:free`?**
   Porque las tareas internas de Hermes tienen su propio respaldo, que por defecto es de pago. `free_only` lo cierra.

3. **¿Por qué Hermes rechazaba su propio socket?**
   Porque la carpeta montada desde el Mac lo mostraba con permisos `0755`, y Hermes exige `0600` para que ningún otro usuario se cuele.

4. **¿Por qué el arreglo se hizo desde el Mac y no dentro del contenedor?**
   Porque dentro del contenedor el `chmod` sobre ese socket falla; desde el Mac sí se aplica, y el contenedor lo ve.

5. **¿Un 429 significa que se acabó tu cuota?**
   No necesariamente: aquí era el proveedor del modelo gratuito saturado. Por eso hay un respaldo.

---

## Paso 10 — Día 4 del prototipo: ver el material, escribir con guardrails y guardar propuestas

**Fecha:** 28 de octubre de 2026
**Fase:** Prototipo integrado, Día 4 de 7
**Estado:** ✅ 5 herramientas MCP nuevas (13 en total) · ✅ 379 pruebas pasando · ✅ prueba real con Hermes de punta a punta: vio la foto, escribió el texto, eligió el audio y guardó la propuesta como pendiente · ✅ dos errores del Día 2 encontrados en la prueba real y corregidos con pruebas de regresión · ✅ commit `966ef77` (17 archivos; sin `.env`, `data/private/` ni medios).

### 1. Objetivo en lenguaje sencillo

Que Genevieve pueda preparar una publicación casi completa sin que la artista edite nada:
1. **Ve** el material.
2. Se inspira en lo que está en tendencia y en lo que ella misma ha escrito.
3. Escribe el texto en pantalla con su voz.
4. Elige el audio y explica por qué.
5. Deja todo listo como **propuesta pendiente**.

Cada paso pasa por guardrails, y la artista sigue siendo la única que decide.

### 2. Conceptos nuevos

- **Contenido multimodal en MCP.** Una herramienta puede devolver texto **e imagen** juntos; el modelo con visión recibe los píxeles.
- **Hoja de contactos.** Una sola imagen con varios fotogramas de un video, como en la fotografía analógica.
- **Heurística.** Una regla práctica que acierta casi siempre pero no garantiza nada (por ejemplo, "una palabra con mayúscula a mitad de frase puede ser un nombre propio"). Por eso solo pide revisión humana y nunca bloquea.
- **Subcadena común más larga (programación dinámica).** El algoritmo que encuentra la racha más larga de palabras seguidas que comparten dos textos. Es la base del anti-plagio.
- **Vínculo archivo ↔ ficha.** Relacionar una foto subida (`MED-…`) con su ficha del perfil (`M-…`) para que los límites también protejan el material subido.
- **Prueba de regresión.** Una prueba escrita para un error ya encontrado, para que no vuelva a aparecer.

### 3. Componente creado y relación con la arquitectura

```text
Hermes (modelo con visión)
  │ look_at_media ──► vision.py ──► JPEG ≤1024 px / hoja de contactos (sin GPS)
  │ trends, artist_writings ──► creative.py ──► data/synthetic/trends.json, writings.json
  │ review_text ──► creative.review_text (límites, anti-plagio, nombres propios)
  │ apply_edit(text, audio_reason) ──► texto revisado ► edits.py ► DER-…
  └ save_proposal ──► proposals.check_proposal (TODOS los guardrails)
                         └─ PERMITIDA ► data/private/proposals.jsonl (estado "pendiente")
                            BLOQUEADA ► no se guarda; el modelo recibe los motivos
```

### 4. Archivos creados o modificados

| Archivo | Cambio |
|---|---|
| `src/genevieve/vision.py` | **Nuevo.** `preview_jpeg()`, `frame_times()` y la hoja de contactos. |
| `src/genevieve/creative.py` | **Nuevo.** Tendencias, escritos y `review_text()`, más sus informes. |
| `src/genevieve/proposals.py` | **Nuevo.** `check_proposal()`, `save_proposal()` y `load_proposals()` (append-only). |
| `src/genevieve/media.py` | `MediaInfo.material_id`, parámetro `material_id` en `ingest_media()`, `link_media()` y la ficha en `describe_media()`. |
| `src/genevieve/edits.py` | `AudioPlan.reason` y `audio_reason`. **Corrección:** los saltos de línea del texto y el reel hecho de una foto con audio en tendencia. |
| `src/genevieve/mcp_server.py` | Herramientas `look_at_media`, `trends`, `artist_writings`, `review_text` y `save_proposal`; revisión del texto y razón obligatoria del audio en `plan_edit`/`apply_edit`; instrucciones con el flujo completo. |
| `data/synthetic/trends.json`, `writings.json` | **Nuevos.** Datos inventados (T-03 antiguo a propósito). |
| `tests/test_vision.py`, `test_creative.py`, `test_proposals.py` | **Nuevos.** |
| `tests/test_media.py`, `test_edits.py`, `test_mcp_server.py` | Pruebas del vínculo, de la razón del audio, de las 13 herramientas y de las regresiones. |
| `README.md`, `data/synthetic/README.md` | Día 4, módulos nuevos y reglas de privacidad. |

### 5. Explicación del código y decisiones importantes

**`vision.preview_jpeg()`**
- Para una foto, reduce la copia de trabajo con `thumbnail()`, que conserva la proporción y nunca agranda.
- Para un video, saca 4 fotogramas con ffmpeg en el **centro** de 4 tramos iguales (`frame_times`): el primer y el último cuadro suelen ser negros. Los acomoda en una cuadrícula de 2×2 con el segundo marcado.
- Siempre parte de la copia sin GPS y devuelve un JPEG nuevo, sin metadatos.

**`creative.review_text()`**: reglas deterministas, como los guardrails de la Fase 5.
- **Bloquea:**
  - texto vacío;
  - más de 4 líneas (en el pie de la publicación no hay límite: `max_lines=None`);
  - un tag bloqueado o el título de un material bloqueado;
  - 8 o más palabras seguidas copiadas de una frase en tendencia.
- **Advierte** si cita 8 o más palabras de un escrito de la propia artista. Puede ser intencional, así que decide ella.
- **Pide revisión humana** para posibles nombres propios o menciones con `@`, y para los límites que solo están escritos en texto.
- Las palabras se comparan normalizadas, igual que los tags: sin mayúsculas, con acentos en forma NFC y sin puntuación.

**`proposals.check_proposal()`**
- Reúne la revisión de la recomendación con la de las ediciones.
- Comprueba que cada `DER-…` exista y que venga de un archivo **vinculado** a una ficha incluida en la propuesta. Sin vínculo, bloquea: si no, una foto subida podría saltarse los límites del perfil.
- Comprueba que el formato coincida, revisa el texto en pantalla y el pie, y exige la razón del audio.
- `save_proposal()` **vuelve a negarse** si el informe tiene bloqueos. Es defensa en profundidad: aunque alguien se salte la revisión, no puede guardar algo bloqueado.

**Razón del audio.** Se guarda en la receta y la artista la verá. `plan_edit` y `apply_edit` fallan si un video con audio no la trae.

### 6. Flujo de datos (la prueba real)

1. `look_at_media(MED-3038…)` devuelve texto y un JPEG. El modelo describió "un muelle en silueta sobre el agua al atardecer… cielo naranja-púrpura".
2. `trends` y `artist_writings` devuelven T-01…T-03, A-01, A-02, W-01 y W-02.
3. `review_text`: texto de 3 versos, PERMITIDO.
4. `apply_edit` (reel) devuelve `DER-2f08…`, encajado sobre fondo difuminado porque recortar quitaba el 30 %.
5. `save_proposal`: el primer intento falló por campos faltantes; el modelo leyó el error y lo corrigió. Resultado: `PROP-7e34…` PENDIENTE, con advertencias de PR-02 (prefiere carrusel) y de falta de evidencia, y revisión humana de B-01 y B-03.

### 7. Comandos utilizados

```bash
.venv/bin/python -m pytest -q
GENEVIEVE_MEDIA_DIR=<demo>/media GENEVIEVE_PROPOSALS=<demo>/proposals.jsonl .venv/bin/python -m genevieve.mcp_server
docker exec awesome_taussig sh -c 'PATH=$PATH:/command; s6-svc -r /run/service/gateway-default'
chmod 600 ~/.hermes/gateway.sock
docker exec awesome_taussig hermes -p genevieve -t mcp-genevieve -z "Prepara una propuesta… con MED-3038327253d7…"
```

La demostración usó una biblioteca **temporal** fuera del repositorio y de `data/private/`, con una foto sintética dibujada con Pillow.

### 8. Pruebas realizadas y resultados observados

| Prueba | Resultado |
|---|---|
| Suite completa antes de la prueba real | **377 pruebas pasando** (eran 328) |
| Tras las regresiones | **379 pasando** (377 + 2 pruebas de regresión) |
| Vista de una foto de 3000×2000 | 1024×683, JPEG sin EXIF |
| Hoja de contactos de 4 s | 1024 px de ancho; segundos 0.5, 1.5, 2.5 y 3.5 |
| Copia de 12 palabras de T-01 | BLOQUEADO; 7 palabras: permitido |
| Cita de 11 palabras de W-01 | Solo advertencia |
| "Rosalía" y "@alguien" | Revisión humana, sin bloquear |
| Propuesta con foto sin vincular | NO SE GUARDÓ |
| Prueba real con Hermes (1.ª) | Propuesta PENDIENTE guardada; la descripción de la imagen coincide con la foto; reveló 2 errores |
| Prueba real con Hermes (2.ª, tras corregir) | Reel con audio en tendencia A-01 y razón; 3 versos en 3 líneas; propuesta `PROP-600c…` PENDIENTE; **0 errores de herramientas** |

**Dos errores que solo apareció la prueba real** (ninguna prueba los cubría):
1. **Foto → reel con audio en tendencia:** ffmpeg fallaba con `[None]loudnorm`, porque una foto no tiene audio que normalizar. El modelo reintentó sin audio, y la receta quedó con `none` y una razón que hablaba de "trending". Ahora el archivo va sin sonido, con una nota ("el audio en tendencia se añade al publicar"), y no se normaliza un volumen inexistente.
2. **Saltos de línea:** el modelo escribió 3 versos y el reel los mostraba como un párrafo. `_wrap()` ahora respeta cada verso.

### 9. Decisiones técnicas y alternativas

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Hoja de contactos de 4 fotogramas | Mandar 4 imágenes separadas o el video | Una imagen = una sola subida, más barata, y los segundos quedan visibles. |
| Tendencias curadas a mano | Scraping | Términos de uso de Instagram y fiabilidad; la API llegará después. |
| Umbral de 8 palabras | 5 o 12 | 5 marcaría expresiones comunes; 12 dejaría pasar frases copiadas. |
| Nombres propios a revisión | Bloquearlos | La heurística falla a veces; bloquear frustraría a la artista. |
| Exigir el vínculo `MED` ↔ `M` | Confiar en lo que diga el modelo | Así los límites se comprueban con datos y no con palabras. |
| Propuestas en JSONL append-only | Una base de datos | Igual que las decisiones: trazable y simple. |

### 10. Limitaciones, riesgos y pendientes

- **Privacidad:** `look_at_media` envía imágenes a OpenRouter, y los modelos gratuitos pueden usarlas para entrenar. Antes de usar material real, hay que añadirlo al **consentimiento** del formulario.
- La detección de nombres propios es heurística: marca de más.
- El vínculo archivo ↔ ficha todavía se hace por código; la interfaz del Día 5 debe permitirlo con un clic.
- El modelo gratuito cometió errores de formato (JSON inválido, campos faltantes) y los corrigió leyendo los mensajes de error. Cada corrección gasta peticiones del límite diario.
- **El resumen del modelo puede no coincidir con lo guardado.** En la 2.ª prueba el texto guardado decía "o espero aquí…" y el modelo, en su respuesta, citó "yo espero aquí…". Genevieve dibujó fielmente lo guardado. La interfaz debe mostrar a la artista lo **guardado** (la receta y el archivo), nunca el resumen del modelo.
- Hermes no vuelve a pedir la lista de herramientas al reconectarse: tras añadir herramientas hay que reiniciar el servicio del gateway y repetir el `chmod 600`.

### 11. Cómo reproducir y comprobar

```bash
.venv/bin/python -m pytest -q tests/test_vision.py tests/test_creative.py tests/test_proposals.py
.venv/bin/python -m pytest -q
```

### 12. Glosario incremental

| Término | Significado |
|---|---|
| Multimodal | Que combina texto e imagen. |
| Hoja de contactos | Varios fotogramas en una sola imagen. |
| Heurística | Regla práctica que no garantiza acertar. |
| Anti-plagio | Detectar texto copiado (aquí, 8 o más palabras seguidas). |
| Propuesta pendiente | Preparada por Genevieve, sin decidir por la artista. |
| Prueba de regresión | Prueba de un error ya corregido, para que no vuelva. |

### 13. Preguntas de comprensión

1. **¿Por qué una hoja de contactos en lugar del video completo?**
   Es una sola imagen pequeña: menos datos enviados, menos peticiones, y el modelo ve los segundos para elegir `trim_start`.

2. **¿Por qué copiar una tendencia bloquea, pero citar a la propia artista solo advierte?**
   Copiar a otros es plagio; citarse a sí misma puede ser intencional, así que decide ella.

3. **¿Por qué `save_proposal` exige que la foto esté vinculada a una ficha?**
   Porque los límites (materiales y tags bloqueados) viven en las fichas. Sin vínculo, una foto subida se saltaría los límites.

4. **¿Qué demuestran los dos errores encontrados en la prueba real?**
   Que las pruebas unitarias no sustituyen a usar el sistema como lo usará la artista, y que cada error encontrado debe convertirse en una prueba de regresión.

5. **¿Qué riesgo de privacidad añade el Día 4?**
   Las imágenes salen hacia el proveedor del modelo. Con material real hace falta el consentimiento explícito de la artista.

---

## Paso 11 — Día 5: harness base propio de Genevieve

**Fecha:** 28 de octubre de 2026
**Fase:** Prototipo integrado alojado (PWA), Día 5
**Estado:** ✅ harness base con modelo falso para las pruebas · ✅ interfaz del ejecutor del agente para la futura PWA · ✅ 401 pruebas pasando · ⏳ prueba real con un modelo gratuito (pendiente de autorización) · ✅ commit `08265db` (7 archivos; sin `.env` ni `data/private/`).

### 1. Objetivo en lenguaje sencillo

Hasta el Día 4, Hermes decidía qué veía el modelo, qué herramientas usaba y cuándo paraba. Hoy Genevieve tiene **su propio harness**: un programa pequeño que controla al modelo con reglas explícitas y comprobables. Hermes sigue funcionando como alternativa, pero la futura PWA hablará con una interfaz (`AgentRunner`) y no con un agente concreto.

Motivos:
1. **Contribución de la tesis.** Las reglas que protegen la agencia de la artista (qué puede hacer el modelo, cuándo, con qué tope) ahora son código propio, medible y comparable.
2. **Varias artistas.** Hermes es un agente personal con memoria propia. El harness no guarda memoria entre trabajos: el único contexto persistente es el perfil validado de la artista.
3. **Clave de cada artista.** El cliente del modelo recibe la clave en cada trabajo, así que cada artista puede usar la suya (recomendación del profesor).

### 2. Conceptos nuevos

- **Harness (arnés).** El programa que rodea al modelo: arma su contexto, le ofrece herramientas, ejecuta o rechaza lo que pide y decide cuándo termina.
- **Ejecutor del agente (`AgentRunner`).** Una interfaz: "dame un trabajo, te devuelvo un resultado". Permite cambiar de agente sin tocar la PWA.
- **Allowlist.** Lista de lo permitido. Una herramienta nueva no se ofrece al modelo hasta que alguien la añade a propósito.
- **Precondición.** Algo que debe haber pasado antes de una acción: aquí, mirar el material antes de editarlo.
- **Tope (límite).** Número máximo de respuestas, llamadas o fallos; evita bucles y gasto.
- **Modelo falso (*test double*).** Un objeto que se comporta como el modelo con respuestas escritas de antemano. Las pruebas no gastan ninguna clave.
- **Formato "chat completions".** El formato de petición que usan casi todos los proveedores de modelos. Escribir el cliente contra ese formato permite cambiar de proveedor cambiando solo la dirección y la clave.
- **OAuth PKCE.** Un flujo con el que una aplicación obtiene una clave de la cuenta de otra persona sin ver su contraseña. OpenRouter lo ofrece; servirá para "Conectar con OpenRouter".

### 3. Componente creado y relación con la arquitectura

```text
PWA (futura) ─► backend ─► AgentRunner.run(AgentJob) ─► JobResult (lo GUARDADO, no lo dicho)
                                  │
                         GenevieveHarness (harness.py)
                           1. contexto: profile_summary + list_media (sin modelo)
                           2. ciclo: modelo ─► reglas del harness ─► herramienta MCP
                                     · allowlist por autonomía (1 asesora, 2 planificadora)
                                     · JSON válido · mirar antes de editar · topes
                           3. fin: el modelo responde sin herramientas, o un tope lo detiene
                                  │                         │
                    model_client.py                  servidor MCP de Genevieve
                    (OpenRouter / servidor propio /  (13 herramientas con guardrails,
                     modelo falso en pruebas)         en el mismo proceso, por artista)
                                  │
                          traza JSONL por trabajo (solo se añaden líneas; sin imágenes ni clave)
```

### 4. Archivos creados o modificados

| Archivo | Cambio |
|---|---|
| `src/genevieve/agent_runner.py` | **Nuevo.** `AgentJob`, `JobResult` y la interfaz `AgentRunner`. |
| `src/genevieve/model_client.py` | **Nuevo.** `OpenAICompatibleClient` (real, por HTTP con la biblioteca estándar), `ScriptedModel` (falso) y el candado `free_only`. |
| `src/genevieve/harness.py` | **Nuevo.** `GenevieveHarness`, `HarnessLimits`, la allowlist por autonomía y la traza. |
| `tests/test_model_client.py`, `tests/test_harness.py` | **Nuevos.** 22 pruebas, sin red ni clave. |
| `README.md` | Día 5 y módulos nuevos. |

### 5. Explicación del código y decisiones importantes

**El contexto lo pone el harness, no el modelo.** Antes de preguntar nada, el harness llama él mismo a `profile_summary` y `list_media` y los pone en las instrucciones. El modelo empieza sabiendo los límites de la artista; no depende de que "se acuerde" de pedirlos.

**Allowlist por autonomía.** Nivel 1 (asesora): solo herramientas que leen, miran, analizan o revisan. Nivel 2 (planificadora): además `apply_edit` (copias editadas) y `save_proposal` (solo pendientes). No existe nivel 3: `AgentJob` lo rechaza. Las herramientas no permitidas **no se ofrecen**, y si el modelo las pide igual, el harness las **rechaza** (defensa en profundidad).

**Mirar antes de editar.** `apply_edit` se rechaza si el modelo no miró ese material con `look_at_media` en este mismo trabajo. Es una regla de proceso que Hermes no podía garantizar.

**Topes.** 15 respuestas del modelo, 30 llamadas y 5 fallos por trabajo (los fallos son errores de herramientas, bloqueos de guardrails o rechazos del harness). Al pasarlos, el trabajo se detiene con el estado `detenido` y el motivo.

**Lo dicho frente a lo guardado.** `JobResult.proposal_ids` sale de la respuesta de `save_proposal`, nunca del texto del modelo. Si el modelo dice "guardé la propuesta" y no se guardó nada, o menciona un `PROP-…` que no existe, el resultado lleva un aviso para la artista. Es la lección del Día 4 convertida en código.

**Imágenes.** El formato "chat completions" no admite imágenes en la respuesta de una herramienta, así que el harness las manda en un mensaje aparte, justo después. En la traza solo queda su tamaño y su huella `sha256`.

**Clave.** La clave vive dentro del cliente del modelo con `repr=False`: no aparece al imprimirlo, ni en errores, ni en la traza (hay una prueba que lo comprueba).

**Un servidor por artista, en el mismo proceso.** El harness acepta el servidor MCP como objeto. En la versión alojada, el backend creará uno por trabajo con las carpetas de esa artista; el modelo nunca puede llegar a los archivos de otra. Para la demo con Hermes, el servidor HTTP con token sigue igual.

### 6. Flujo de datos (prueba del camino feliz, con el modelo falso)

1. El harness carga el perfil y la biblioteca → instrucciones del modelo.
2. Modelo: `look_at_media(MED-…)` → el harness ejecuta y manda la imagen en un mensaje aparte.
3. Modelo: `apply_edit(… text="el puerto guarda lo que no dijimos")` → permitido porque ya miró → `DER-…`.
4. Modelo: `save_proposal(…)` → todos los guardrails → `PROP-…` PENDIENTE.
5. Modelo: responde sin herramientas → `completado`, con 4 respuestas, 3 llamadas y 0 fallos.

### 7. Comandos utilizados

```bash
.venv/bin/python -m pytest -q tests/test_model_client.py tests/test_harness.py
.venv/bin/python -m pytest -q
```

### 8. Pruebas realizadas y resultados observados

| Prueba | Resultado |
|---|---|
| Camino feliz | Propuesta PENDIENTE; `proposal_ids` coincide con el archivo; el modelo recibió la imagen |
| Traza | 10 eventos en orden; sin base64 de la imagen, con su `sha256` |
| Autonomía 1 pide `save_proposal` | No se ofrece; si la pide, se rechaza; no se crea archivo |
| `apply_edit` sin mirar | Rechazado; no se crea ninguna versión editada |
| `publish_now` y JSON roto | Ambos rechazados con su motivo |
| Bucle infinito / muchas llamadas / bloqueos repetidos | `detenido` en el tope correspondiente |
| El modelo dice "guardé PROP-…" sin guardar | 2 avisos para la artista |
| Dos trabajos seguidos | El segundo no ve nada del primero |
| Cliente real con la red simulada | Cabecera y cuerpo correctos, respaldo en `models`; la clave no llega a la traza ni a los errores |
| Candado de gasto | Rechaza modelos de OpenRouter sin `:free` |
| Suite completa | **401 pruebas pasando** (eran 379) |

### 9. Decisiones técnicas y alternativas

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Harness propio, con Hermes como alternativa | Seguir solo con Hermes | Las reglas de agencia deben ser de Genevieve y comprobables; Hermes tiene memoria personal compartida entre trabajos. |
| Cliente "chat completions" genérico | SDK de un proveedor concreto | Cambiar de proveedor (OpenRouter, servidor propio) es configuración, no código. |
| `urllib` de la biblioteca estándar | `httpx` u otra dependencia | No añade dependencias; la petición es una sola. |
| Contexto cargado por el harness | Que el modelo lo pida | Determinista: el modelo siempre empieza conociendo los límites. |
| Sin memoria entre trabajos | Memoria de conversación | Privacidad entre artistas; el contexto persistente es el perfil validado. |
| Pruebas con modelo falso | Llamar a un modelo real en pytest | Gratis, reproducible y sin depender de la red (recomendación del profesor). |

**Privacidad sin depender de OpenRouter.** Como el cliente es genérico, el proveedor es una decisión de configuración:

| Opción | Privacidad | Costo | Cuenta extra para la artista |
|---|---|---|---|
| OpenRouter con la cuenta de cada artista (OAuth) | Depende del proveedor del modelo; los gratuitos pueden registrar datos | Gratis (su cupo) | Sí, una vez |
| Clave de la plataforma con proveedores que no retienen datos | Buena (por contrato) | La paga la plataforma | No |
| Modelo abierto en un servidor propio (p. ej. Ollama o vLLM) | Máxima: nada sale del servidor | Alta (GPU) | No |

### 10. Limitaciones, riesgos y pendientes

- **Falta la prueba real** con un modelo gratuito: el harness solo se ha probado con el modelo falso. Los modelos reales cometen errores de formato que habrá que observar.
- Las reglas de proceso son pocas a propósito (mirar antes de editar). Se pueden añadir otras (p. ej. revisar el texto antes de editar) cuando la prueba real muestre que hacen falta.
- La detección de "dice que guardó" es una heurística de palabras: puede marcar de más.
- `HermesRunner` (Hermes detrás de la misma interfaz) aún no existe; Hermes se sigue usando directamente para la demo local.
- La conexión "Conectar con OpenRouter" (OAuth) y la clave cifrada por artista llegan con las cuentas (Días 6 y 7).

### 11. Cómo reproducir y comprobar

```bash
.venv/bin/python -m pytest -v tests/test_harness.py tests/test_model_client.py
```

### 12. Glosario incremental

| Término | Significado |
|---|---|
| Harness | Programa que controla al modelo: contexto, herramientas, reglas y fin. |
| Allowlist | Lista de lo permitido; todo lo demás queda fuera. |
| Precondición | Lo que debe haber pasado antes de una acción. |
| Modelo falso | Sustituto del modelo con respuestas escritas, para las pruebas. |
| OAuth PKCE | Flujo para obtener una clave de la cuenta de otra persona sin ver su contraseña. |

### 13. Preguntas de comprensión

1. **¿Por qué el harness carga el perfil antes de preguntar al modelo?**
   Para que el modelo siempre empiece conociendo los límites; no depende de que decida pedirlos.

2. **¿Por qué no basta con no ofrecer una herramienta prohibida?**
   Un modelo puede pedirla igual (por error o por una inyección de instrucciones). El harness la rechaza también al ejecutar: dos capas.

3. **¿De dónde sale la lista de propuestas guardadas y por qué?**
   De la respuesta de `save_proposal`, no del texto del modelo, porque el modelo puede decir algo distinto de lo que se guardó (Día 4).

4. **¿Por qué el harness no recuerda trabajos anteriores?**
   Con varias artistas, la memoria compartida podría mezclar su información. El contexto persistente es solo el perfil validado de cada una.

5. **¿Cómo se cambiaría a un modelo alojado en un servidor propio?**
   Creando `OpenAICompatibleClient` con otra `base_url` (y `fallbacks=()`): el harness y las herramientas no cambian.

---

## Paso 12 — Día 6: base multiartista (carpetas, registro, métricas opcionales y aislamiento)

**Fecha:** 28 de octubre de 2026
**Fase:** Prototipo integrado alojado (PWA), Día 6
**Estado:** ✅ carpeta por artista y registro en SQLite (SQLAlchemy) · ✅ servidor MCP y harness por artista · ✅ métricas y tendencias opcionales · ✅ pruebas de aislamiento · ✅ 414 pruebas pasando · **0 tokens usados** · ✅ commit `ab8eee0` (8 archivos; sin `.env`, `data/private/` ni la base de datos).

### 1. Objetivo en lenguaje sencillo

Que Genevieve pueda atender a **varias artistas en el mismo servidor** sin que una vea nada de otra. Cada artista tiene su carpeta y su fila en una base de datos. Cada trabajo crea un servidor MCP y un harness que solo ven esa carpeta.

Además se fijaron dos principios del producto (decididos hoy por la autora):
1. **Contenido a la medida de cada artista**, nunca el look homogéneo y sobreestimulante del contenido editado con IA. Se implementará como un día propio ("Estilo propio"), con reglas en código y no con un prompt.
2. **La app no gasta tokens para funcionar.** Solo los gasta la artista, con su clave, cuando pide algo. Todo lo demás (edición, guardrails, tendencias, métricas, calendario base) es código determinista.

### 2. Conceptos nuevos

- **Multi-tenant (multiinquilino).** Un solo sistema que atiende a varias personas, con los datos de cada una separados.
- **ORM (SQLAlchemy).** Una biblioteca que traduce clases de Python a tablas de una base de datos. Permite cambiar de SQLite a PostgreSQL sin reescribir consultas.
- **SQLite.** Una base de datos que es un solo archivo, sin servidor. Ideal para empezar barato.
- **Recorrido de rutas (*path traversal*).** Un ataque que usa `../` en un nombre para salir de la carpeta permitida. Se evita validando el id antes de construir rutas.
- **Escritura atómica.** Escribir en un archivo temporal y reemplazar el original de golpe (`os.replace`): el archivo nunca queda a medias.

### 3. Componente creado y relación con la arquitectura

```text
accounts.py (SQLite vía SQLAlchemy)          workspace.py
  artists: id, región, alta, estado    ──►   data/private/accounts/ART-…/   (0700)
                                               perfil · posts (opcional) · media/
                                               propuestas · decisiones · traces/
                                             data/private/shared/trends/trends_MX.json
                                                     │
        trabajo de la artista ─► runner_for(carpeta, región, modelo de ELLA)
                                   └─ GenevieveHarness + create_server(rutas de ESA carpeta)

metrics_import.py: importador (API o archivo de Instagram, futuros) ─► validación ─► posts.json
```

### 4. Archivos creados o modificados

| Archivo | Cambio |
|---|---|
| `src/genevieve/workspace.py` | **Nuevo.** `Workspace`, `workspace_for()`, `create_workspace()`, `trends_path_for()`, `server_for()` y `runner_for()`. |
| `src/genevieve/accounts.py` | **Nuevo.** Tabla `artists`, `open_database()`, `register_artist()`, `get_account()`, `active_workspace()`, `set_status()` y `list_accounts()`. |
| `src/genevieve/metrics_import.py` | **Nuevo.** `import_posts()`: la entrada común, validada, para los importadores futuros (sin LLM). |
| `src/genevieve/mcp_server.py` | Sin `posts.json` no hay publicaciones (y no es un error). Sin tendencias de la región, `trends` lo dice. |
| `pyproject.toml` | Dependencia `sqlalchemy>=2.0,<3` (autorizada). |
| `tests/test_workspace.py` | **Nuevo.** 13 pruebas. |
| `README.md` | Día 6 y módulos nuevos. |

### 5. Explicación del código y decisiones importantes

**Ids validados antes de construir rutas.** `workspace_for()` exige `ART-` más 12 hexadecimales. Un id como `../ART-…` se rechaza antes de tocar el disco. Además, la ruta final se resuelve y debe ser una subcarpeta directa de la raíz (defensa en profundidad).

**Un servidor por artista, en el mismo proceso.** `runner_for()` crea el servidor MCP con las rutas de esa carpeta y lo conecta al harness sin red ni token. El modelo no tiene forma de pedir otra carpeta: las herramientas reciben ids de material, nunca rutas.

**La base guarda lo mínimo.** Id, región, fecha de alta y estado. El trabajo creativo vive en la carpeta. Así un respaldo o un borrado por artista es copiar o borrar una carpeta y una fila.

**Métricas opcionales y validadas.** `import_posts()` mezcla por id (una métrica nueva reemplaza a la vieja), valida TODO con las reglas de `posts.py` y contra el perfil, y solo entonces escribe, de golpe. Un importador futuro (API o archivo de Instagram) no puede saltarse la validación.

**SQLite y las zonas horarias.** SQLite no guarda la zona horaria: al releer, la fecha llega "sin zona". Como siempre se guarda en UTC, `_account()` le vuelve a poner UTC.

### 6. Flujo de datos (prueba de aislamiento)

1. Se registran las artistas A y B (región MX), cada una con su carpeta y su perfil.
2. A sube una foto, que queda en `ART-A/media/`.
3. El modelo de B pide `look_at_media` con el id de la foto de A.
4. El servidor de B responde "no existe el material …": solo conoce la biblioteca de B.
5. La traza del trabajo queda en `ART-B/traces/`, y la carpeta de trazas de A sigue vacía.

### 7. Comandos utilizados

```bash
.venv/bin/python -m pip install "sqlalchemy>=2.0,<3"
.venv/bin/python -m pytest -q tests/test_workspace.py
.venv/bin/python -m pytest -q
```

### 8. Pruebas realizadas y resultados observados

| Prueba | Resultado |
|---|---|
| Alta de dos artistas | Ids `ART-…`, región MX, fecha en UTC, carpetas con permisos 0700 |
| Cuenta suspendida | No obtiene su carpeta para trabajar |
| 5 ids peligrosos (`../`, mayúsculas, vacío…) | Todos rechazados |
| Región `mx` o `../MX` | Rechazada |
| Sin métricas ni tendencias | `analyze`, `post_insights` y `baseline_calendar` funcionan; `trends` lo explica |
| B intenta mirar la foto de A | "no existe el material"; el contexto de B no menciona a A; la traza queda en B |
| Bibliotecas | Cada una ve solo lo suyo |
| Importar 12 publicaciones y actualizar 1 | 12 añadidas; luego 1 actualizada (alcance 999) |
| Importación con alcance negativo | Error; el archivo anterior queda intacto |
| Proyecto inexistente / fuente "scraping" | Rechazados; no se escribe nada |
| Suite completa | **414 pruebas pasando** (eran 401) |

### 9. Decisiones técnicas y alternativas

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| SQLAlchemy sobre SQLite | `sqlite3` de la biblioteca estándar | Pasar a PostgreSQL será cambiar la dirección, sin reescribir consultas (autorizado por la autora). |
| Carpeta por artista | Todo en la base de datos | Las fotos y videos son archivos; respaldar o borrar a una artista es una carpeta. |
| Servidor MCP en el mismo proceso | Un servidor HTTP compartido con token por trabajo | Más simple y más seguro: no hay red, ni token, ni forma de pedir otra carpeta. |
| Métricas opcionales | Exigirlas para empezar | Sin trabajo extra para la artista; Genevieve propone igual. |
| Importadores sin LLM | Que el modelo lea el archivo de Instagram | 0 tokens y resultado determinista. |

### 10. Limitaciones, riesgos y pendientes

- Todavía **no hay inicio de sesión**: nadie puede entrar desde fuera. Llega el Día 7 (Google, enlace por correo y "Conectar con OpenRouter").
- Los importadores reales (API y archivo de Instagram) aún no existen; solo su entrada común. El del archivo necesita una descarga real de la autora para conocer su estructura.
- El recolector de tendencias tampoco existe aún: hoy una región sin tendencias simplemente no las tiene.
- Las carpetas no están cifradas en disco: en el servidor se usará el cifrado del disco y respaldos cifrados (Día 12).
- Borrar una cuenta (y sus datos) llega el Día 11.

### 11. Cómo reproducir y comprobar

```bash
.venv/bin/python -m pytest -v tests/test_workspace.py
```

### 12. Glosario incremental

| Término | Significado |
|---|---|
| Multi-tenant | Un sistema para varias personas con los datos separados. |
| ORM | Traductor entre clases de Python y tablas de una base de datos. |
| SQLite | Base de datos en un solo archivo. |
| Path traversal | Salir de una carpeta permitida usando `../`. |
| Escritura atómica | Reemplazar un archivo de golpe para que nunca quede a medias. |

### 13. Preguntas de comprensión

1. **¿Por qué se valida el id antes de construir la ruta?**
   Para que un id manipulado (`../otra`) nunca llegue a ser una ruta en disco.

2. **¿Cómo garantiza el diseño que el modelo de una artista no vea los archivos de otra?**
   Cada trabajo crea un servidor MCP con las rutas de una sola carpeta, y las herramientas reciben ids, no rutas.

3. **¿Por qué las métricas son opcionales?**
   Para no darle trabajo extra a la artista: sin métricas, Genevieve ve, edita y propone igual.

4. **¿Por qué importar métricas no usa el modelo?**
   Porque leer un formato conocido es trabajo determinista: gastaría tokens sin aportar nada, y podría equivocarse.

5. **¿Qué cambia si mañana hay mil artistas?**
   La dirección de la base (de SQLite a PostgreSQL) y el disco; el código de Genevieve no.

---

## Paso 13 — Día 7: entrar sin contraseñas y conectar OpenRouter

**Fecha:** 28 de octubre de 2026
**Fase:** Prototipo integrado alojado (PWA), Día 7
**Estado:** ✅ enlace por correo, Google (OpenID Connect) y sesiones seguras · ✅ "Conectar con OpenRouter" con la clave cifrada · ✅ 464 pruebas pasando, todo simulado · **0 tokens** · ⏳ prueba real (necesita el despliegue con HTTPS y el cliente de Google) · ✅ commit `0b7794a` (17 archivos; sin `.env`, `data/private/` ni la base).

### 1. Objetivo en lenguaje sencillo

Que una artista pueda **entrar desde su celular sin crear ninguna contraseña**: con un enlace que le llega al correo o con su cuenta de Google. Una vez dentro, que pueda **conectar su cuenta de OpenRouter** con un clic, para que sus trabajos usen su cupo y no la cuenta de la autora. Su clave queda cifrada y nunca se muestra.

### 2. Conceptos nuevos

- **Enlace mágico (*magic link*).** Un enlace de un solo uso que sustituye a la contraseña.
- **Huella (hash) de un secreto.** Se guarda sha256(secreto) en lugar del secreto: sirve para reconocerlo, pero no para reconstruirlo.
- **OpenID Connect (OIDC).** OAuth 2 más un `id_token`: un JWT firmado por Google que dice quién es la persona.
- **JWT y JWKS.** Un JWT es un texto firmado; el JWKS es la lista de claves públicas con que se comprueba su firma.
- **`state`, `nonce` y PKCE.** Tres protecciones de OAuth. El `state` evita que otro sitio fabrique la vuelta. El `nonce` evita reutilizar un token robado. PKCE evita que alguien que intercepte el `code` lo use.
- **CSRF.** Que otra página mande un formulario en nombre de la artista. Se frena comprobando el origen y con un token en cada formulario.
- **Fijación de sesión.** Plantar una sesión antes de que la víctima entre. Se evita creando una sesión nueva al entrar.
- **Cifrado autenticado (Fernet).** Cifra y además detecta si alguien alteró lo cifrado.
- **Enumeración de cuentas.** Averiguar quién está registrada por cómo responde el sistema. Se evita respondiendo siempre igual.

### 3. Componente creado y relación con la arquitectura

```text
navegador / PWA ──HTTPS──► web.py (FastAPI)
   │  cookie __Host-genevieve (HttpOnly, Secure, SameSite=Lax)
   │  POST: mismo origen + token CSRF        cabeceras: CSP, sin iframes
   ├─ /entrar/correo ─► auth.request_login_link ─► mailer (buzón de prueba)
   ├─ /entrar/enlace ─► auth.consume_login_link ─► cuenta (Día 6) ─► sesión nueva
   ├─ /entrar/google ─► oauth_providers.GoogleOIDC (state + nonce + PKCE)
   │                     └─ vuelta: verify_google_id_token ─► auth.login_with_google
   └─ /conectar/openrouter ─► oauth_providers.OpenRouterPKCE
                             └─ vuelta: code ─► clave ─► key_store (Fernet) ─► model_keys
                                                   key_store.model_for() ─► runner_for() (Día 6)
```

### 4. Archivos creados o modificados

| Archivo | Cambio |
|---|---|
| `src/genevieve/auth.py` | **Nuevo.** Tablas `identities`, `login_links`, `sessions`, `oauth_states` y `rate_events`; enlaces, Google, estados de OAuth, sesiones y límite de intentos. |
| `src/genevieve/oauth_providers.py` | **Nuevo.** `GoogleOIDC`, `verify_google_id_token()`, `OpenRouterPKCE` y PKCE. |
| `src/genevieve/key_store.py` | **Nuevo.** Clave del modelo cifrada (tabla `model_keys`) y `model_for()`. |
| `src/genevieve/mailer.py` | **Nuevo.** Buzón de prueba (ningún correo sale todavía). |
| `src/genevieve/web.py` | **Nuevo.** La aplicación FastAPI, sus rutas y sus protecciones. |
| `src/genevieve/templates/*.html` | **Nuevos.** 6 páginas mínimas (Jinja2 escapa todo lo que se inserta). |
| `tests/test_auth.py`, `tests/test_web.py` | **Nuevos.** 50 pruebas. |
| `pyproject.toml` | `fastapi`, `jinja2`, `authlib`, `cryptography` y `httpx` (autorizadas); las plantillas viajan en el paquete. |
| `.env.example` | `GENEVIEVE_BASE_URL`, `GENEVIEVE_SECRET_KEY` y el cliente de Google (vacíos). |
| `README.md` | Día 7 y módulos nuevos. |

### 5. Explicación del código y decisiones importantes

**Nada secreto se guarda tal cual.** De los enlaces, las sesiones y los estados de OAuth solo se guarda su huella sha256. Una prueba busca el enlace dentro del archivo de la base y no lo encuentra. La clave de OpenRouter sí hay que poder usarla, así que se guarda **cifrada** con una clave maestra que vive en `.env`, no en la base.

**Abrir el enlace no lo gasta.** Algunos programas de correo abren los enlaces solos para revisarlos. Si abrir el enlace lo usara, la artista llegaría y se encontraría un "enlace ya usado". Por eso la página del enlace (GET) solo muestra un botón "Entrar", y es el botón (POST) el que lo usa.

**La misma respuesta para todos.** Pedir un enlace responde siempre "Si el correo es válido, te llegará un enlace", exista o no la cuenta. La cuenta se crea solo cuando alguien usa un enlace de su propio correo.

**Google se reconoce por `sub`.** El correo de una cuenta de Google puede cambiar; su `sub` no. La primera vez se busca si ese correo **verificado** ya tenía cuenta por enlace, y se enlaza a ella.

**La vuelta de OAuth debe ser del mismo navegador.** El `state` se guarda en la base (con su huella) y en una cookie `__Host-` de 10 minutos. Al volver, ambos deben coincidir. En OpenRouter, además, el estado lleva la artista que empezó: si otra sesión intenta usarlo, recibe 403 (hay una prueba en la que B consigue el `state` y la cookie de A, y aun así no puede).

**Dos capas contra CSRF.** (1) Todo POST debe traer `Origin` (o, si falta, `Referer`) de la misma dirección. (2) Los formularios con sesión llevan un token que solo conoce esa sesión.

**Authlib y joserfc.** Authlib arma la dirección de Google y cambia el `code` por tokens. Para verificar la firma se usa joserfc, que viene con Authlib y es de los mismos autores; el módulo antiguo `authlib.jose` está en desuso.

### 6. Flujo de datos (enlace por correo)

1. La artista escribe su correo → se comprueban los límites (correo e IP) → se crea un secreto → la base guarda su huella con caducidad de 15 minutos.
2. El correo (hoy, el buzón de prueba) lleva `…/entrar/enlace?t=SECRETO&next=/`.
3. Abrir el enlace muestra el botón "Entrar"; el enlace sigue sin usarse.
4. Al pulsar el botón, se busca la huella, se marca como usada y se crea la cuenta si es la primera vez (carpeta y fila del Día 6).
5. Se abre una sesión **nueva**; la cookie lleva un secreto distinto, del que la base guarda la huella.

### 7. Comandos utilizados

```bash
.venv/bin/python -m pip install "fastapi>=0.115,<1" "jinja2>=3.1,<4" "authlib>=1.3,<2" "cryptography>=43" "httpx>=0.27,<1"
.venv/bin/python -m pytest -q tests/test_auth.py tests/test_web.py
.venv/bin/python -m pytest -q
```

### 8. Pruebas realizadas y resultados observados

| Prueba | Resultado |
|---|---|
| Enlace de punta a punta | GET no lo gasta; POST abre la sesión; la cookie lleva `HttpOnly`, `Secure`, `SameSite=lax` y `Path=/`; el segundo uso da 400 |
| Enlace caducado, inventado o de otra cuenta | Rechazado |
| La base no contiene el enlace | Confirmado leyendo el archivo de la base |
| Correo conocido frente a desconocido | Respuesta idéntica |
| Sexto enlace en 15 minutos / 21 desde una IP | 429 / RateLimited |
| POST sin origen o desde otro sitio | 403 (con `Referer` propio, sí pasa) |
| Salir sin token CSRF / con token | 403 / la sesión se borra en el servidor y la cookie copiada ya no sirve |
| Cuenta suspendida | Pierde su sesión y no puede entrar |
| Google: entrada, `state` reutilizado, otro navegador, correo sin verificar | Entra / 400 / 400 / 400 |
| Google: mismo `sub` con otro correo; correo ya registrado por enlace | Misma artista en ambos casos |
| Token de Google: otra audiencia, otro emisor, caducado, otro nonce, otra firma | Todos rechazados |
| PKCE | Coincide con el ejemplo oficial del RFC 7636 |
| OpenRouter: conectar, desconectar sin token / con token | Clave cifrada en la base y nunca en las páginas / 403 / borrada |
| OpenRouter: `code` rechazado / sin clave maestra / B con el estado de A | No guarda nada / 503 / 403 |
| Suite completa | **464 pruebas pasando** (eran 414) |

**Dos errores, ambos míos y en las pruebas, no en el código:**
1. Copié mal el valor del ejemplo del RFC 7636; el código calculaba el valor oficial.
2. El cliente de pruebas guarda las cookies bajo `testserver.local`. Al poner una cookie a mano con `testserver`, nunca se enviaba. Eso debilitaba la prueba de "la cookie copiada ya no sirve", que pasaba por la razón equivocada. Ya se corrigió.

### 9. Decisiones técnicas y alternativas

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Sin contraseñas (enlace + Google) | Contraseñas propias | Nada que robar ni que olvidar; menos superficie de ataque. |
| Sesiones en la base | Cookies firmadas con los datos dentro | Se pueden cerrar desde el servidor (salir, suspender). |
| Límite de intentos propio, en la base | Una dependencia más (p. ej. slowapi) | Pocas líneas, sin otra dependencia; funciona con varios procesos. |
| Botón en la página del enlace | Usar el enlace al abrirlo | Los programas de correo que abren enlaces solos no lo gastan. |
| joserfc para verificar el `id_token` | `authlib.jose` | Está en desuso; joserfc es su sucesor, de los mismos autores. |
| Proveedores como objetos intercambiables | Llamadas directas en las rutas | Pruebas sin red y código real aislado. |

### 10. Limitaciones, riesgos y pendientes

- **Nada se probó contra Google ni contra OpenRouter de verdad.** OpenRouter exige HTTPS para la vuelta, y Google necesita el cliente OAuth que crea la autora. Ambos se prueban tras el despliegue (Día 12).
- Los correos no salen todavía (buzón de prueba). El proveedor real llega en el despliegue.
- Tras un proxy (Caddy), la IP del límite de intentos debe leerse de la cabecera del proxy de confianza. Se configura en el despliegue.
- En local por HTTP, Safari puede no guardar las cookies `Secure`. Chrome y Firefox sí las aceptan en `localhost`.
- Las sesiones y los enlaces caducados se quedan en la base hasta que se limpian. Una tarea de limpieza llega con los trabajos en segundo plano.

### 11. Cómo reproducir y comprobar

```bash
.venv/bin/python -m pytest -v tests/test_auth.py tests/test_web.py
```

### 12. Glosario incremental

| Término | Significado |
|---|---|
| Magic link | Enlace de un solo uso para entrar sin contraseña. |
| OIDC | OAuth 2 más un token que dice quién es la persona. |
| JWT / JWKS | Texto firmado / lista de claves públicas para verificarlo. |
| state, nonce, PKCE | Protecciones de OAuth contra vueltas falsas, tokens reutilizados y códigos interceptados. |
| CSRF | Formularios mandados por otra página en tu nombre. |
| Fernet | Cifrado que además detecta alteraciones. |

### 13. Preguntas de comprensión

1. **¿Por qué la base guarda la huella del enlace y no el enlace?**
   Si alguien roba la base, una huella no le sirve para entrar.

2. **¿Por qué abrir el enlace no inicia la sesión directamente?**
   Porque algunos programas de correo abren los enlaces solos y lo gastarían antes que la artista.

3. **¿Por qué se reconoce a la artista de Google por `sub` y no por su correo?**
   El correo de una cuenta puede cambiar; el `sub` es permanente.

4. **¿Qué impide que otra página cierre la sesión de la artista o desconecte su OpenRouter?**
   El POST debe venir del mismo origen y traer el token CSRF de su sesión.

5. **¿Qué protege la clave de OpenRouter si alguien roba la base?**
   Está cifrada con una clave maestra que no está en la base sino en `.env`.

---

## Paso 14 — Día 8: perfil guiado, subida segura de material y fichas

**Fecha:** 28 de octubre de 2026
**Fase:** Prototipo integrado alojado (PWA), Día 8
**Estado:** ✅ perfil guiado (crear y ampliar, validado) · ✅ subida segura con límites y cupo · ✅ biblioteca con miniaturas · ✅ vincular material a fichas con un clic · ✅ 483 pruebas pasando · **0 tokens** · ⏳ probar la subida desde el iPhone (HEIC) · ✅ commit `ea18c8e` (9 archivos).

### 1. Objetivo en lenguaje sencillo

Que la artista, desde su celular:
1. **cree su perfil** llenando unos pocos campos (nada de JSON);
2. **suba** sus fotos, videos y música;
3. **diga qué es cada archivo** (vincularlo a una ficha) con un clic, para que sus límites también protejan lo que sube.

Lo que sube es exactamente lo que ve Genevieve: una prueba lo comprueba de punta a punta con el harness.

### 2. Conceptos nuevos

- **Formulario multiparte (*multipart*).** El formato con que un navegador envía archivos.
- **Comprobar el contenido, no el nombre.** Un archivo llamado `foto.jpg` puede no ser una foto. Se abre con Pillow o ffmpeg; si no se puede, no entra.
- **Cupo (*quota*).** El espacio máximo por artista. Protege el disco y el costo del servidor.
- **Atributo `accept`.** Le dice al navegador qué tipos de archivo pide la página. Al no incluir HEIC, Safari en iPhone suele convertir la foto a JPEG.
- **Procesar uno por uno.** Si un archivo de la subida falla, los demás se guardan igual.

### 3. Componente creado y relación con la arquitectura

```text
celular ──POST /material (multiparte, CSRF)──► web.py
             │ tamaño declarado > 520 MB → 413 (antes de leer nada)
             └► uploads.store_upload: extensión → tipo · copia por bloques contando tamaño y cupo
                    └► temporal con nombre aleatorio ─► media.ingest_media (Día 1: contenido, sin GPS)
                                                        └► ART-…/media/ (catálogo)
POST /material/{id}/ficha ─► profile_builder.add_material (M-xx) ─► media.link_media (MED ↔ M)
POST /perfil/crear ─► profile_builder ─► parse_artist_profile (Fase 1) ─► artist_profile.json
                                                        │
                    runner_for (Día 6) ─► harness: perfil + biblioteca con sus fichas
```

### 4. Archivos creados o modificados

| Archivo | Cambio |
|---|---|
| `src/genevieve/profile_builder.py` | **Nuevo.** `create_profile()`, `update_identity()`, `add_goal()`, `add_boundary()`, `add_project()` y `add_material()`; siempre validan el perfil completo antes de guardar. |
| `src/genevieve/uploads.py` | **Nuevo.** `store_upload()`, límites por tipo, cupo, `thumbnail_jpeg()` y el `accept` del formulario. |
| `src/genevieve/web.py` | Rutas `/perfil…` y `/material…`, y la comprobación del tamaño de la subida antes de leerla. |
| `src/genevieve/templates/perfil.html`, `biblioteca.html` | **Nuevas.** `inicio.html` enlaza a ambas. |
| `tests/test_library.py` | **Nuevo.** 19 pruebas. |
| `README.md` | Día 8 y módulos nuevos. |

### 5. Explicación del código y decisiones importantes

**Lo mínimo para empezar.** El perfil se crea con nombre, de qué trata la obra, disciplinas, temas, idiomas, **un objetivo y un límite**. El límite es obligatorio porque es el guardrail principal: sin él, el perfil no existe. Lo demás (más objetivos, límites con etiquetas, proyectos, voz y estilo) se añade después.

**Las mismas reglas de siempre.** `profile_builder` arma el diccionario y lo valida con `parse_artist_profile()` (Fase 1) antes de guardarlo, de golpe. Si algo no es válido, el archivo anterior queda intacto y la página muestra el motivo.

**Las fichas nacen del material.** En lugar de una pantalla aparte para las fichas, cada archivo de la biblioteca tiene "Crear ficha nueva" (título, qué es, procedencia, proyecto, etiquetas) o "Es la ficha…". Es el vínculo `MED ↔ M` del Día 4, ahora con un clic.

**Tres capas de tamaño.**
1. Antes de leer: una subida que declara más de 520 MB, o que no declara su tamaño, se rechaza (413).
2. Al copiar: cada tipo tiene su máximo (foto 30 MB, video 500 MB, audio 100 MB).
3. El cupo de 5 GB por artista se cuenta mientras se copia.

**El nombre nunca es una ruta.** El temporal recibe un nombre aleatorio y del nombre original solo se conserva la extensión y el nombre para mostrar (sin carpetas). Una prueba sube `../../../etc/foto.jpg` y comprueba que no se crea nada fuera de la carpeta.

**Miniaturas solo de lo propio.** `/material/{id}/miniatura` valida la forma del id y lo busca en la biblioteca de la sesión. Con el id de otra artista, responde 404, igual que si no existiera.

**Sin borrar límites (a propósito).** Quitar un límite debilita los guardrails; tendrá su pantalla con confirmación.

### 6. Flujo de datos (de punta a punta)

1. La artista crea su perfil → `artist_profile.json` validado, con `data_origin: "real"`.
2. Sube `muelle.jpg` → `MED-…` en su biblioteca, sin GPS.
3. Pulsa "Crear ficha nueva" → ficha `M-01` en su perfil y vínculo `MED-… ↔ M-01`.
4. Un trabajo del harness para esa artista empieza con su perfil y la biblioteca, que ya dice "ficha M-01", y mira la foto sin errores.

### 7. Comandos utilizados

```bash
.venv/bin/python -m pytest -q tests/test_library.py
.venv/bin/python -m pytest -q
```

### 8. Pruebas realizadas y resultados observados

| Prueba | Resultado |
|---|---|
| Crear el perfil mínimo | Válido; `ES` → `es`; `data_origin: "real"` |
| Idioma "español" / límite vacío | 400 con el motivo; no se guarda nada |
| Ampliar el perfil | G-02, B-02 (con etiquetas bloqueadas) y P-01; un tipo de proyecto inventado da 400 |
| Formulario sin CSRF | 403 |
| Subir una foto | En la biblioteca; el temporal se borró |
| Texto llamado `foto.jpg`, HEIC, `.exe`, archivo vacío | Rechazados con su motivo; nada en la biblioteca ni en temporales |
| Una buena y una mala en la misma subida | La buena se guarda; la mala se explica |
| Nombre `../../../etc/foto.jpg` | Se muestra como `foto.jpg`; nada fuera de la carpeta |
| Máximo por tipo, cupo, petición demasiado grande | Rechazados (el último, con 413 antes de leer) |
| 11 archivos a la vez | 400 |
| Video MP4 | Se sube y su miniatura sale de la portada |
| Ficha nueva, ficha existente, ficha inexistente, sin perfil | M-01 creada y vinculada a ambos archivos / 400 / 400 |
| Otra artista: miniatura, biblioteca, vincular | 404, no aparece y 404; sin sesión, 401 |
| De la subida al harness | El modelo ve el perfil, el `MED-…` con "ficha M-01" y mira la foto sin fallos |
| Suite completa | **483 pruebas pasando** (eran 464) |

**Un error real, encontrado por la prueba del cupo.** La primera versión solo miraba el espacio ya ocupado **antes** de subir: con el cupo casi lleno, un solo archivo grande podía pasarse. Ahora el cupo se cuenta mientras se copia.

### 9. Decisiones técnicas y alternativas

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Fichas creadas desde cada archivo | Una pantalla aparte de fichas | Un paso menos; la ficha nace donde la artista ve su foto. |
| `accept` sin HEIC | Añadir una dependencia para leer HEIC | Safari suele convertir solo; sin dependencia nueva. Se confirma en el iPhone. |
| Rechazar subidas sin tamaño declarado | Aceptarlas y cortar al leer | El servidor no llega a escribir nada en disco. |
| Validar el perfil completo en cada cambio | Validar solo el campo cambiado | Una sola fuente de verdad: las reglas de la Fase 1. |
| No permitir borrar límites todavía | Botón de borrar | Debilita los guardrails; necesita confirmación propia. |

### 10. Limitaciones, riesgos y pendientes

- **Falta probar desde el iPhone** que Safari convierta HEIC a JPEG. Si no lo hace, habrá que añadir `pillow-heif` (pidiendo permiso para la dependencia).
- Todavía no se puede **borrar** material ni editar o borrar fichas, objetivos y límites.
- El tamaño máximo de la petición debe repetirse en Caddy al desplegar (`request_body max_size`).
- Las páginas siguen sin diseño (Día 10).
- Los videos grandes tardan en ingerirse mientras la artista espera; con los trabajos en segundo plano (Día 9), la ingesta podría pasar a segundo plano.

### 11. Cómo reproducir y comprobar

```bash
.venv/bin/python -m pytest -v tests/test_library.py
```

### 12. Glosario incremental

| Término | Significado |
|---|---|
| Multiparte | Formato con que el navegador envía archivos. |
| Cupo | Espacio máximo por artista. |
| `accept` | Lista de tipos de archivo que pide un formulario. |
| 413 | Respuesta HTTP "la petición es demasiado grande". |

### 13. Preguntas de comprensión

1. **¿Por qué no basta con mirar la extensión del archivo?**
   Cualquiera puede llamar `foto.jpg` a cualquier archivo. Solo abrirlo con Pillow o ffmpeg demuestra que es una foto o un video.

2. **¿Por qué el límite del perfil es obligatorio desde el primer día?**
   Es el guardrail principal de Genevieve: sin él no hay nada que proteger.

3. **¿Qué se ganó al contar el cupo mientras se copia?**
   Que un solo archivo grande tampoco pueda pasarse del espacio de la artista.

4. **¿Por qué la miniatura de otra artista responde 404 y no 403?**
   Para no confirmar siquiera que ese material existe.

5. **¿Qué pasa si una artista sube diez archivos y uno está dañado?**
   Los nueve buenos se guardan, y el dañado se explica.

---

## Paso 15 — Día 9: trabajos de Genevieve en segundo plano

**Fecha:** 28 de octubre de 2026
**Fase:** Prototipo integrado alojado (PWA), Día 9
**Estado:** ✅ cola de trabajos en la base de datos · ✅ worker que ejecuta un trabajo a la vez con el harness y la clave de cada artista · ✅ páginas para pedir, ver y cancelar · ✅ limpieza de la base · ✅ 498 pruebas pasando · **0 tokens** · ✅ commit `03434d4` (9 archivos).

### 1. Objetivo en lenguaje sencillo

Que la artista escriba "Prepara una publicación con la foto del muelle", pulse **Pedir** y pueda cerrar el celular. Un proceso aparte (el *worker*) hace el trabajo con el harness y con **su** clave de OpenRouter. Cuando vuelve, la página muestra las **propuestas guardadas**, no el resumen del modelo.

### 2. Conceptos nuevos

- **Trabajo en segundo plano.** Algo que se ejecuta fuera de la petición web, para que la página no tenga que esperar.
- **Cola.** La lista ordenada de trabajos pendientes.
- **Worker.** El proceso que toma trabajos de la cola y los ejecuta.
- **Operación atómica.** Una operación que ocurre completa o no ocurre. Aquí, "tomar un trabajo" es un solo `UPDATE … WHERE status = 'en_cola'`: dos workers nunca toman el mismo.
- **Trabajo colgado.** Uno que quedó "en curso" porque el servidor se apagó a mitad. Al arrancar, el worker lo marca como interrumpido.
- **`meta refresh`.** Una etiqueta HTML que recarga la página sola, sin JavaScript (compatible con la política de seguridad del Día 7).

### 3. Componente creado y relación con la arquitectura

```text
celular ─POST /trabajos─► web.py ─► jobs.enqueue  (reglas: OpenRouter conectado, perfil,
                                      │             ≤3 pendientes, ≤10 al día)
                                      ▼
                               tabla jobs (en_cola)
                                      │  claim_next (atómico)
                               worker.py ─► active_workspace + key_store.model_for (SU clave)
                                      │       └► runner_for (Días 5 y 6) ─► harness ─► MCP ─► guardrails
                                      ▼
                               jobs.finish (completado / detenido / error)
celular ─GET /trabajos/{id}─► web.py ─► propuestas LEÍDAS de proposals.jsonl + avisos del harness
```

### 4. Archivos creados o modificados

| Archivo | Cambio |
|---|---|
| `src/genevieve/jobs.py` | **Nuevo.** Tabla `jobs`; `enqueue()`, `get_job()`, `list_jobs()`, `cancel()`, `claim_next()`, `finish()`, `fail()` y `recover_stale()`. |
| `src/genevieve/worker.py` | **Nuevo.** `run_one()`, `cleanup()`, `run_forever()` y `main()`. |
| `src/genevieve/web.py` | Rutas `/trabajos…` y nombres legibles de los estados. |
| `src/genevieve/templates/trabajos.html`, `trabajo.html` | **Nuevas.** `inicio.html` enlaza a "Pedir a Genevieve". |
| `tests/test_jobs.py` | **Nuevo.** 15 pruebas. |
| `README.md` | Día 9 y módulos nuevos. |

### 5. Explicación del código y decisiones importantes

**La cola vive en la misma base.** No hay Redis, Celery ni otro servicio que pagar o vigilar. Para un piloto sobra, y si algún día hace falta, se cambia sin tocar las páginas.

**Uno a la vez.** El servidor barato tiene 2 núcleos, y ffmpeg los ocupa al editar video. Para crecer, se arranca otro worker: como tomar un trabajo es atómico, nunca se ejecuta dos veces.

**Reglas que protegen el cupo de la artista.** Como máximo 3 trabajos pendientes y 10 al día. Sin OpenRouter conectado o sin perfil no se puede pedir nada, y si el perfil desaparece antes de ejecutar, el trabajo falla **sin crear el modelo**: no se gasta nada.

**El mismo id en todas partes.** El trabajo de la cola y el del harness comparten id (`JOB-…`), así que su traza es `traces/JOB-….jsonl`.

**Lo guardado, siempre.** La página del trabajo lee las propuestas de `proposals.jsonl` por sus ids y las muestra como "pendientes de tu decisión". El mensaje del modelo aparece aparte, con la aclaración "lo que cuenta es lo guardado arriba". Los avisos del harness (por ejemplo, "el modelo dice que guardó algo, pero no se guardó nada") se muestran como avisos.

**Un fallo no tumba al worker.** Un error inesperado se registra en ese trabajo y el worker sigue con el siguiente.

**Limpieza.** Cada hora, el worker borra las sesiones caducadas, los enlaces usados o caducados y los estados de OAuth vencidos (pendiente del Día 7).

### 6. Flujo de datos (de punta a punta)

1. La artista pide el trabajo → fila `en_cola` → la página se recarga cada 5 segundos.
2. El worker lo toma (`en_curso`), descifra **su** clave y crea el harness de **su** carpeta.
3. El harness mira la foto, la edita, escribe el texto y guarda la propuesta como pendiente.
4. El worker guarda el resultado (`completado`, con el id de la propuesta y los contadores).
5. La página deja de recargarse y muestra la propuesta guardada.

### 7. Comandos utilizados

```bash
.venv/bin/python -m pytest -q tests/test_jobs.py
.venv/bin/python -m pytest -q
```

Para usarlo en local (dos terminales):

```bash
.venv/bin/python -m genevieve.web
```

```bash
.venv/bin/python -m genevieve.worker
```

### 8. Pruebas realizadas y resultados observados

| Prueba | Resultado |
|---|---|
| Sin OpenRouter | La página lo explica y el pedido da 400 |
| De punta a punta | En cola (con recarga y "Cancelar") → completado → la página muestra la propuesta guardada y su id; la traza `JOB-….jsonl` existe |
| El modelo dice "guardé" sin guardar | Se muestra el aviso y "no dejó ninguna propuesta guardada" |
| Encargo vacío, de más de 1000 caracteres o con autonomía 3 | 400 con su motivo |
| Cuarto trabajo pendiente / tope diario | Rechazados con su motivo |
| Cancelar en cola / dos veces | Cancelado y el worker no lo toma / 400 |
| Otra artista ve o cancela | 404; no aparece en su lista |
| Dos `claim_next` con un solo trabajo | El segundo no recibe nada |
| Fallo inesperado del modelo | `error` sin datos privados (ni en el trabajo ni en el registro); el siguiente trabajo se completa |
| Clave desconectada tras pedir | `error`: "no ha conectado su cuenta de OpenRouter" |
| Perfil borrado tras pedir | `error`, y el modelo ni siquiera se creó |
| Trabajo colgado 2 horas | Marcado como `interrumpido` |
| Limpieza | Borra sesión, enlace y estado vencidos; la sesión vigente sigue |
| Suite completa | **498 pruebas pasando** (eran 483) |

**Un error de privacidad, encontrado por una prueba.** Para registrar un fallo inesperado, el worker usaba `log.exception`, que escribe la traza completa en el registro del servidor, **con el mensaje del error**. Ese mensaje puede contener textos o nombres de archivo de la artista, y el comentario del código decía justo lo contrario. Ahora se registra solo el tipo de error, y una prueba comprueba que el mensaje privado no aparece ni en el trabajo ni en el registro. Lo que se pierde: la traza para depurar. Para depurar se usa la traza del harness, que vive en la carpeta de la artista.

### 9. Decisiones técnicas y alternativas

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Cola en la base de datos | Redis + Celery | Sin otro servicio que pagar ni mantener. |
| Un worker, un trabajo a la vez | Varios en paralelo | Predecible en un servidor de 2 núcleos; se puede crecer sin cambiar el código. |
| Recarga con `meta refresh` | JavaScript o WebSockets | Funciona con la CSP estricta y sin código en el navegador. |
| Registrar solo el tipo de error | La traza completa | Privacidad de la artista. |
| Topes de 3 pendientes y 10 diarios | Sin topes | Protegen su cupo gratuito (unas 50 peticiones al día) y el servidor. |

### 10. Limitaciones, riesgos y pendientes

- **No hay tope de tiempo** dentro de un trabajo: los topes del harness (pasos y llamadas) y el tiempo de espera del modelo (120 s por respuesta) lo acotan, pero no hay un límite total.
- Un trabajo **en curso** no se puede cancelar.
- La artista no recibe aviso al terminar (correo o notificación). Por ahora vuelve a mirar la página.
- Todavía no hay prueba real con un modelo: el worker se probó con el modelo falso.
- Las propuestas se muestran como texto. Ver la versión editada y aprobar, editar o rechazar llega el Día 10 y el Día 11.

### 11. Cómo reproducir y comprobar

```bash
.venv/bin/python -m pytest -v tests/test_jobs.py
```

### 12. Glosario incremental

| Término | Significado |
|---|---|
| Cola | Lista ordenada de trabajos pendientes. |
| Worker | Proceso que ejecuta los trabajos de la cola. |
| Atómico | Que ocurre completo o no ocurre. |
| Trabajo colgado | Quedó "en curso" porque el servidor se apagó. |
| `meta refresh` | Recarga automática de una página, sin JavaScript. |

### 13. Preguntas de comprensión

1. **¿Por qué la página no ejecuta el trabajo ella misma?**
   Porque tarda minutos: la artista tendría que esperar con la página abierta, y una petición web tan larga se corta.

2. **¿Qué impide que dos workers hagan el mismo trabajo?**
   Tomarlo es un solo `UPDATE` que solo funciona si el trabajo sigue "en cola".

3. **¿Por qué el worker registra solo el tipo de error?**
   Porque el mensaje y la traza podrían contener datos de la artista.

4. **¿Qué muestra la página cuando el modelo dice que guardó algo que no guardó?**
   Un aviso, y que el trabajo no dejó ninguna propuesta guardada.

5. **¿Por qué hay un máximo de trabajos al día?**
   Para proteger el cupo de la artista y el servidor.

---

## Paso 16 — Día 10: PWA instalable, diseño sobrio, calendario y propuestas

**Fecha:** 28 de octubre de 2026
**Fase:** Prototipo integrado alojado (PWA), Día 10
**Estado:** ✅ instalable (manifiesto, íconos, service worker, página sin conexión) · ✅ diseño móvil sobrio en todas las páginas, con modo oscuro · ✅ calendario de propuestas pendientes · ✅ detalle de cada propuesta con su obra editada · ✅ revisado a ojo en tamaño de teléfono (claro y oscuro) · ✅ 508 pruebas pasando · **0 tokens** · ⏳ instalarla en el iPhone de la autora (tras el despliegue) · ✅ commit `676aea6` (28 archivos).

### 1. Objetivo en lenguaje sencillo

Que Genevieve se sienta como una app en el teléfono de la artista: que se pueda **añadir a la pantalla de inicio** y que sus pantallas sean claras y tranquilas. Además, que la artista vea su **calendario**: qué se propone publicar cada día, con la obra **ya editada**, el texto, el sonido y por qué. Y, en cada propuesta, qué límites tiene que revisar ella misma.

El diseño sigue el principio del producto: **tan sobrio como el contenido que propone**. Sin animaciones, sin degradados ni colores chillones. La obra de la artista es lo único con color.

### 2. Conceptos nuevos

- **PWA (Progressive Web App).** Una página web que el teléfono puede instalar como app: ícono propio, pantalla completa, sin barra del navegador.
- **Manifiesto.** El archivo que describe la app: nombre, íconos, colores y cómo abrirse.
- **Service worker.** Un pequeño programa que el navegador ejecuta aparte de la página. Aquí solo muestra una página "sin conexión" y guarda archivos públicos.
- **Ícono adaptable (*maskable*).** Un ícono con la forma en la zona central, para que Android pueda recortarlo en círculo.
- **Respuesta por rangos (206).** Entregar solo un trozo del archivo. Safari en iPhone lo exige para reproducir video.
- **"Primero la red" frente a "primero la caché".** Dos estrategias de un service worker. La segunda es más rápida, pero puede servir versiones viejas para siempre.

### 3. Componente creado y relación con la arquitectura

```text
teléfono ─► /static/manifest.webmanifest, íconos, app.css, app.js ─► "Añadir a inicio"
         └► /sw.js (raíz): sin conexión → offline.html; archivos públicos: primero la red
                          (NUNCA guarda páginas ni archivos de la artista)

/calendario ─► calendar_view.build_calendar(carpeta, hoy)
                 proposals.jsonl (pendientes) + derived/ (recetas) + perfil
                 └► días con sus propuestas · propuestas con fecha pasada
/propuestas/{id} ─► calendar_view.proposal_view ─► obra editada, texto, sonido y por qué,
                                                   pie, razón, incertidumbre, "Revisa tú"
/editado/{DER-…}            ─► el archivo editado (FileResponse, con rangos)
/editado/{DER-…}/miniatura  ─► foto reducida, o un fotograma del video (calculado una vez)
```

### 4. Archivos creados o modificados

| Archivo | Cambio |
|---|---|
| `src/genevieve/calendar_view.py` | **Nuevo.** `build_calendar()`, `proposal_view()`, `find_derived()` y `derived_thumbnail()`. |
| `src/genevieve/static/` | **Nuevos.** `manifest.webmanifest`, `sw.js`, `app.js`, `app.css`, `offline.html` y los tres íconos. |
| `tools/make_icons.py` | **Nuevo.** Genera los íconos (una luna creciente sobre pizarra, sin texto). |
| `src/genevieve/templates/*.html` | Todas rediseñadas; nuevas `calendario.html` y `propuesta.html`. |
| `src/genevieve/web.py` | Archivos estáticos, `/sw.js`, `/calendario`, `/propuestas/{id}` y `/editado/{id}`; inicio con los pasos que faltan. |
| `src/genevieve/mailer.py` | `flush=True` en el buzón de prueba (ver la sección 8). |
| `tests/test_pwa.py` | **Nuevo.** 10 pruebas. |
| `README.md` | Día 10 y módulos nuevos. |

### 5. Explicación del código y decisiones importantes

**El service worker no guarda nada privado.** Solo guarda tres archivos públicos (estilos, página sin conexión e ícono). Las páginas y los archivos de la artista siempre vienen de la red. En un teléfono compartido o perdido, la caché no contiene nada suyo.

**Compatible con la CSP del Día 7.** Ningún estilo ni script en línea: todo está en `/static/`. Una prueba revisa todas las plantillas en busca de `<script>` sin `src`, `style=` y atributos `on…=`.

**Lo guardado, siempre.** El calendario y la propuesta se arman con `proposals.jsonl`, las recetas de `derived/` y el perfil, nunca con lo que dijo el modelo. La propuesta muestra **el archivo editado real**: lo que se publicaría.

**"Revisa tú".** Los límites que la máquina no puede comprobar (en el perfil sintético, B-01 y B-03) aparecen en cada propuesta. Nunca se dan por cumplidos.

**El inicio dice qué falta.** Sin perfil: "Crear mi perfil". Sin OpenRouter: "Conectar". Con ambos: "Pedir algo a Genevieve".

**Iconos y fuentes.** Los íconos se generan con un script versionado, así se pueden rehacer. Las fuentes son las del sistema: nada se descarga de otros sitios.

### 6. Flujo de datos (revisión a ojo de la demo)

1. Un servidor local con datos **sintéticos** en una carpeta temporal: una artista, su perfil, una foto vinculada a M-01 y una propuesta hecha por el worker con el modelo falso.
2. En el navegador, en tamaño de teléfono (375×812): entrar con enlace → inicio → calendario → propuesta → material, en modo oscuro y en modo claro.
3. Se encontraron tres problemas (sección 8) y se corrigieron.

### 7. Comandos utilizados

```bash
.venv/bin/python tools/make_icons.py
.venv/bin/python -m pytest -q tests/test_pwa.py
.venv/bin/python -m pytest -q
```

### 8. Pruebas realizadas y resultados observados

| Prueba | Resultado |
|---|---|
| Manifiesto e íconos | `standalone`, `es`; íconos de 192, 512 y 180 (iPhone) con su tamaño real |
| Service worker | En la raíz, `no-cache`, primero la red y solo archivos de `/static/` |
| Páginas instalables | Manifiesto, ícono de iPhone, `app.js` y `viewport` presentes; la página sin conexión existe |
| Cabeceras de seguridad en estáticos | Sí |
| Plantillas y CSP | Ninguna con scripts, estilos ni eventos en línea |
| Calendario vacío / con una propuesta | El mensaje "pide algo" / "Miércoles", "Foto del feed" y la miniatura editada |
| Detalle de la propuesta | El archivo editado, su texto, el pie, la razón y "Revisa tú" con B-01 y B-03 |
| Archivo editado | `image/jpeg`, `private`; con `Range` responde 206 con 100 bytes |
| Video editado | Su miniatura sale de un fotograma, que se guarda para la próxima vez |
| Fecha pasada | Aparece en "Con fecha pasada" |
| Otra artista / sin sesión / id con forma de ruta | 404 / 401 / 404 |
| Suite completa | **508 pruebas pasando** (eran 498) |

**Tres problemas encontrados al mirar la demo** (las pruebas no los cubrían):
1. **El service worker servía `app.css` primero desde la caché.** Ningún cambio de diseño le habría llegado a una artista que ya instaló la app. Ahora va primero a la red y la caché solo sirve sin conexión. Hay una prueba de regresión.
2. **El enlace del buzón de prueba no aparecía en la terminal**: `print` se quedaba en el búfer cuando la salida iba a un archivo. Ahora usa `flush=True`.
3. **Diseño:** la navegación dejaba "Perfil" sola en una segunda línea, y las tarjetas del calendario salían enteras subrayadas. Ambas cosas están corregidas.

### 9. Decisiones técnicas y alternativas

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| PWA con HTML del servidor | Un framework de JavaScript (React…) | Menos código, sin compilación, compatible con la CSP; fácil de mantener. |
| Service worker mínimo | Funcionar sin conexión con datos guardados | Privacidad: nada de la artista queda en el teléfono. |
| Primero la red para los archivos públicos | Primero la caché | Las actualizaciones llegan siempre; sin conexión sigue funcionando. |
| Fuentes del sistema | Google Fonts | Sin terceros (CSP, privacidad) y más rápido. |
| Recarga con `meta refresh` | JavaScript | Ya existía (Día 9); sigue sin scripts. |

### 10. Limitaciones, riesgos y pendientes

- **Falta instalarla en el iPhone** de la autora. Necesita HTTPS, así que va tras el despliegue (Día 12).
- **Aprobar, editar o rechazar** una propuesta y **descargarla** para publicarla llegan el Día 11.
- El calendario es una lista por días, no una cuadrícula mensual: en un teléfono se lee mejor así.
- La caja del texto sobre la imagen (Día 2) es un rectángulo oscuro semitransparente. En el día "Estilo propio" la artista podrá elegir cómo quiere su texto, o no ponerlo.
- El botón para elegir archivos lo dibuja el navegador, en el idioma del teléfono.

### 11. Cómo reproducir y comprobar

```bash
.venv/bin/python -m pytest -v tests/test_pwa.py
```

### 12. Glosario incremental

| Término | Significado |
|---|---|
| PWA | Web que se instala como app. |
| Manifiesto | Descripción de la app: nombre, íconos, colores. |
| Service worker | Programa del navegador que atiende las peticiones de la app. |
| Maskable | Ícono que se puede recortar en círculo sin perder la forma. |
| 206 | Respuesta HTTP con solo una parte del archivo. |

### 13. Preguntas de comprensión

1. **¿Por qué el service worker no guarda las páginas de la artista?**
   Para que en un teléfono compartido o perdido no quede nada suyo en la caché.

2. **¿Qué problema causa "primero la caché" en una app instalada?**
   Que los archivos viejos se sigan sirviendo y las actualizaciones nunca lleguen.

3. **¿Por qué la propuesta muestra el archivo editado y no una descripción?**
   Porque la artista decide sobre lo que se publicaría de verdad, no sobre lo que el modelo dice.

4. **¿Por qué el servidor debe responder por rangos?**
   Safari en iPhone pide el video por trozos; sin rangos, no lo reproduce.

5. **¿Qué tiene que ver el diseño de la app con el principio de "estilo propio"?**
   Una app sobria no compite con la obra; el color y la atención son para el trabajo de la artista.

---

## Paso 17 — Identidad de marca y experiencia: la artista como protagonista

**Fecha:** 28 de octubre de 2026
**Fase:** Prototipo integrado alojado (PWA), entre el Día 10 y el 11 (lo pidió la autora con un brief de identidad)
**Estado:** ✅ símbolo y wordmark · ✅ sistema de color rosa con modo oscuro diseñado y contraste probado · ✅ tema y acento por artista · ✅ tono de voz en todas las páginas · ✅ biblioteca como archivo creativo, con selección de piezas que el harness hace respetar · ✅ etapas del trabajo, "Qué hizo" y "Pedir cambios" · ✅ revisado a ojo en teléfono (claro y oscuro) · ✅ 592 pruebas pasando · **0 tokens** · ⏳ unir varios clips en un reel · ✅ commit `22b38fc` (44 archivos).

### 1. Objetivo en lenguaje sencillo

La autora escribió un brief de identidad: Genevieve debe sentirse como una extensión de su sensibilidad artística y, a la vez, como una herramienta tecnológica seria. Su frase guía: **"la artista debe sentirse la protagonista, no la IA"**.

Este paso lo traduce en decisiones concretas:
- un símbolo propio;
- un sistema de color rosa;
- la apariencia que elige cada artista;
- un tono de voz;
- una biblioteca que funciona como archivo creativo;
- una forma de trabajar con la IA en la que siempre se ve qué hizo y quién decide.

La guía completa está en [`docs/GENEVIEVE_BRAND.md`](GENEVIEVE_BRAND.md).

### 2. Conceptos nuevos

- **Tokens de diseño.** Los valores del sistema (colores) guardados en un solo lugar y usados por todo lo demás.
- **Contraste WCAG.** La medida, de 1 a 21, de qué tan legible es un color sobre otro. El mínimo AA es 4.5 para el texto.
- **Tema y acento.** El tema decide claro u oscuro; el acento, el color de las acciones.
- **Microcopy.** Los textos pequeños de la interfaz (botones, ayudas, errores), que forman la voz del producto.
- **Atributo `form` de HTML.** Permite que una casilla dentro de una tarjeta pertenezca a un formulario que está en otra parte de la página. Así se seleccionan varias piezas sin JavaScript.

### 3. Componente creado y relación con la arquitectura

```text
design_tokens.py ──► /tema.css (temas + acentos) ──► app.css (componentes)
       └──────────► tests/test_design.py (contraste de TODAS las combinaciones)
preferences.py: tabla preferences + cookie __Host-genevieve-tema ──► <html data-theme data-accent>
tools/make_icons.py ──► logo-mark.svg, íconos PNG, muestras de color

Biblioteca ─ library.py (estado: disponible / editada / en propuesta; filtros)
    └─ piezas elegidas (hasta 10) ─► POST /trabajos (media_ids) ─► jobs.media_ids
                                         └─ worker ─► AgentJob(media_ids) ─► harness:
                                              look/plan/apply SOLO con esas piezas
Trabajo ─ etapas · propuestas como tarjetas · "Qué hizo" (activity.py lee la traza)
Propuesta ─ "Pedir cambios" ─► trabajo nuevo con el mismo material
```

### 4. Archivos creados o modificados

| Archivo | Cambio |
|---|---|
| `docs/GENEVIEVE_BRAND.md` | **Nuevo.** La guía de identidad y del sistema de diseño. |
| `src/genevieve/design_tokens.py` | **Nuevo.** Colores de los temas y acentos, `theme_css()` y `contrast()`. |
| `src/genevieve/preferences.py` | **Nuevo.** Tema y acento de cada artista. |
| `src/genevieve/library.py` | **Nuevo.** Estado de cada pieza y filtros. |
| `src/genevieve/activity.py` | **Nuevo.** "Qué hizo Genevieve", leído de la traza. |
| `src/genevieve/agent_runner.py`, `harness.py` | `AgentJob.media_ids` y la regla del material elegido. |
| `src/genevieve/jobs.py`, `worker.py` | Columna `media_ids` (hasta 10 piezas validadas) y su paso al harness. |
| `src/genevieve/web.py` | `/tema.css`, `/ajustes`, filtros, selección, resumen del inicio, actividad, "Pedir cambios" y mensajes como oraciones. |
| `src/genevieve/templates/*.html`, `static/app.css` | Rediseño completo con la identidad y la voz nuevas; `ajustes.html` es nueva. |
| `src/genevieve/static/` | Símbolo SVG, íconos (incluido el adaptable y el favicon), muestras de color, manifiesto y service worker v3. |
| `tools/make_icons.py` | Dibuja el símbolo, los íconos y las muestras. |
| `tests/test_design.py` | **Nuevo.** 84 pruebas (casi todas de contraste). |
| `tests/test_jobs.py`, `test_pwa.py` | Ajustadas a los textos y archivos nuevos. |

### 5. Explicación del código y decisiones importantes

**El símbolo.** Una G de un solo trazo, como un mechón que se levanta, que termina en un punto: nota musical y destello. El trazo va en champaña (rubio) sobre rosa bebé. Es personal sin ser un retrato, y se reconoce a 32 px.

**Una sola fuente de verdad para el color.** Los colores viven en Python. De ahí salen el CSS y las pruebas de contraste, así que nadie puede cambiar un color y romper la legibilidad sin que una prueba falle. Al medir, tres combinaciones no llegaban al mínimo (el borde de los campos y el rosa sobre rosa bebé); se ajustaron antes de usarlas. El borde quedó en el **taupe suave `#8F7B7D` del brief**.

**El rosa no se impone.** Es el color por defecto, pero cada artista elige tema y acento en Apariencia. Se guarda en su cuenta y la sigue a otro teléfono. La cookie de apariencia se valida siempre: una cookie falsificada no puede inyectar nada (hay una prueba).

**Lo que la artista elige es lo único que Genevieve usa.** Si la artista marca piezas, el harness rechaza mirar o editar cualquier otra. No es una sugerencia en el prompt: es una regla en código. Es otro mecanismo de agencia medible para la tesis.

**"Qué hizo" sale de la traza, no del modelo.** Cada herramienta se traduce a una frase. Los bloqueos se marcan en dorado ("tus límites la frenaron"), así la artista ve cuándo la protegieron sus límites.

**Pedir cambios es un trabajo nuevo.** La propuesta original no se toca; queda pendiente hasta que la artista decida.

### 6. Flujo de datos (revisión a ojo)

1. Demo local con datos **sintéticos** (borrados al terminar), en tamaño de teléfono, modo claro y oscuro.
2. Entrada → inicio con el resumen → biblioteca → trabajo con sus etapas y "Qué hizo" → apariencia.
3. Problemas encontrados y corregidos:
   1. **Demasiados filtros juntos:** tipos, estados y proyectos ocupaban media pantalla. Ahora solo los tipos están a la vista y el resto queda plegado.
   2. **"Trabajar con lo que elijas" estaba arriba de las piezas:** ahora va debajo, primero se elige y luego se pide.
   3. **La propuesta en la página del trabajo era texto técnico** (`PROP-…`, `DER-…`, "image", "objetivo G-01"). Ahora es una tarjeta con la obra, el día y el porqué.
   4. **Las tarjetas-enlace se apilaban:** `a.bloque` le quitaba el `flex`.

### 7. Comandos utilizados

```bash
.venv/bin/python tools/make_icons.py
.venv/bin/python -m pytest -q tests/test_design.py
.venv/bin/python -m pytest -q
```

### 8. Pruebas realizadas y resultados observados

| Prueba | Resultado |
|---|---|
| Contraste de todas las combinaciones (2 temas × 5 acentos, texto, controles, estados) | Todas ≥ 4.5 (texto) y ≥ 3 (bordes) |
| `/tema.css` | Bloques oscuros (automático y elegido) y cada acento; el oscuro no es negro |
| Símbolo e íconos | SVG con el champaña de la marca; ícono adaptable de 512 y favicon de 32 |
| Apariencia por defecto / guardada / en otro dispositivo | Rosa y "como el teléfono" / oscuro + salvia / se recupera al entrar |
| Tema inexistente / sin CSRF / cookie falsificada | 400 / 403 / se ignora sin inyectar nada |
| Estado de una pieza | Disponible → "En una propuesta" tras el trabajo |
| Filtros | Por tipo, por proyecto (vía su ficha) y un filtro inventado se ignora |
| Pedir con piezas elegidas | El trabajo guarda las piezas y su página las muestra |
| Pieza ajena / más de 10 | 400 / rechazado |
| El harness con material elegido | Mirar otra pieza se rechaza; la elegida, sí; el modelo sabe desde el principio qué se eligió |
| "Qué hizo" | Frases en orden, repeticiones agrupadas (×2), bloqueos marcados como protegidos, una línea dañada se ignora |
| Pedir cambios | Trabajo nuevo con el mismo material y la propuesta citada; vacío da 400; otra artista, 404 |
| Inicio | "Tienes cosas esperando tu mirada" y "1 por revisar" |
| Suite completa | **592 pruebas pasando** (eran 508) |

### 9. Decisiones técnicas y alternativas

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Colores en Python, CSS generado | Escribirlos a mano en el CSS | Una sola fuente de verdad y contraste probado. |
| Fuentes del sistema (serif en cursiva para la marca) | Descargar una tipografía | Sin terceros ni descargas sin autorización; la exploración queda abierta. |
| Apariencia en la base + cookie | Solo `localStorage` | La sigue a cualquier dispositivo y se dibuja sin JavaScript. |
| Selección con casillas y el atributo `form` | JavaScript | Funciona sin scripts (CSP estricta). |
| Regla del material elegido en el harness | Decírselo al modelo en el prompt | Un prompt se puede ignorar; una regla en código no. |
| Pedir cambios como trabajo nuevo | Modificar la propuesta | La propuesta original es un registro; solo la artista la decide. |

### 10. Limitaciones, riesgos y pendientes

- **Unir varios clips en un solo reel** todavía no existe: hoy cada versión editada sale de una sola pieza. Necesita una operación de edición nueva (concatenar) y su receta. La selección múltiple ya está lista para ella.
- La columna `jobs.media_ids` es nueva: una base que ya existiera necesitaría una **migración**. Todavía no hay datos reales, pero antes del despliegue conviene añadir migraciones (Alembic).
- El símbolo es una **primera dirección**; la guía deja tres exploraciones para un diseñador.
- Aprobar, editar o rechazar y descargar siguen en el Día 11; "Estilo propio por artista", en su día.

### 11. Cómo reproducir y comprobar

```bash
.venv/bin/python -m pytest -v tests/test_design.py
```

### 12. Glosario incremental

| Término | Significado |
|---|---|
| Token de diseño | Un valor del sistema (color, espacio) definido en un solo lugar. |
| WCAG | Pautas de accesibilidad web; definen el contraste mínimo. |
| Microcopy | Los textos pequeños de la interfaz. |
| Wordmark | El nombre escrito como logotipo. |
| Migración | Un cambio controlado en la estructura de una base que ya tiene datos. |

### 13. Preguntas de comprensión

1. **¿Por qué los colores viven en Python y no en el CSS?**
   Para que el CSS y las pruebas de contraste usen los mismos valores: un color ilegible hace fallar una prueba.

2. **¿Cómo respeta la app el rosa de la marca sin imponérselo a cada artista?**
   Es el valor por defecto, y cada artista puede elegir su tema y su acento.

3. **¿Qué garantiza que Genevieve solo use las piezas que eligió la artista?**
   El harness rechaza mirar o editar cualquier otra; no depende de que el modelo obedezca.

4. **¿Por qué "Qué hizo" se lee de la traza y no del mensaje del modelo?**
   Porque el modelo puede contar algo distinto de lo que pasó (Día 4); la traza es el registro de lo que pasó.

5. **¿Qué significa "la artista es la protagonista" en la interfaz?**
   Que la obra es lo único con color, que la IA explica lo que hizo y que nada se publica sin que ella decida.

---

## Paso 18 — Idiomas: cada artista elige el idioma de su app

**Fecha:** 29 de octubre de 2026
**Fase:** Prototipo integrado alojado (PWA), antes del Día 11 (lo pidió la autora: empieza en México, pero tiene artistas en todo el mundo)
**Estado:** ✅ interfaz en español e inglés · ✅ idioma del navegador al entrar y elegido en "Apariencia e idioma", guardado en la cuenta · ✅ correo del enlace en su idioma · ✅ Genevieve le escribe a la artista en su idioma · ✅ prueba de cobertura: ningún texto sin traducir · ✅ revisado a ojo en inglés · ✅ 607 pruebas pasando · **0 tokens** · ⏳ mensajes de error con datos variables · ✅ commit `d2d3150` (27 archivos).

### 1. Objetivo en lenguaje sencillo

Que una artista de cualquier país use Genevieve en su idioma, sin configurar nada: la primera vez, la app usa el idioma de su teléfono, y después ella puede cambiarlo. Genevieve también le escribe en ese idioma. Los textos para **publicar** siguen los idiomas que ella declaró en su perfil: una artista puede usar la app en inglés y publicar en español.

### 2. Conceptos nuevos

- **Internacionalización (i18n).** Preparar el código para varios idiomas, separando los textos del programa.
- **Catálogo.** El archivo con las traducciones de un idioma.
- **Estilo gettext.** El texto original es la clave: `t("Tu biblioteca")`. Así la plantilla se sigue leyendo en español.
- **`Accept-Language`.** La cabecera con que el navegador dice qué idiomas prefiere la persona.
- **Marcadores.** Partes variables dentro de una traducción (`"Hola, {name}"`), que cada idioma puede colocar donde le corresponda.

### 3. Componente creado y relación con la arquitectura

```text
navegador (Accept-Language) ──┐
cookie __Host-genevieve-tema ─┴─► language_of(request) ─► t("…") en las plantillas / tr() en web.py
     "auto.rosa.en"                                          └─ i18n.translate ─► locales/en.json
                                                                (el español es la clave: sin catálogo)
primera entrada ─► idioma del navegador ─► preferences (tabla) ─► la sigue a cualquier dispositivo
worker ─► preferences.language ─► AgentJob(language) ─► harness: "Escríbele a la artista en inglés.
                                                       Los textos para publicar van en los idiomas de su perfil."
```

### 4. Archivos creados o modificados

| Archivo | Cambio |
|---|---|
| `src/genevieve/i18n.py` | **Nuevo.** `LANGUAGES`, `translate()`, `from_accept_language()` y la explicación de cómo añadir un idioma. |
| `src/genevieve/locales/en.json` | **Nuevo.** 285 textos en inglés, con la voz de la marca. |
| `src/genevieve/preferences.py` | Columna `language`; la cookie lleva el idioma. |
| `src/genevieve/web.py` | `t()` en las plantillas, `tr()` y errores traducidos, idioma en Ajustes, correo en su idioma y el idioma inicial tomado del navegador. |
| `src/genevieve/templates/*.html` | Todos los textos dentro de `t()`; `<html lang>`. Las frases con enlaces se reordenaron para traducirse completas. |
| `src/genevieve/activity.py` | `Step.count` aparte, para traducir la frase y añadir "×2". |
| `src/genevieve/agent_runner.py`, `harness.py`, `worker.py` | `AgentJob.language` y la regla de idioma del modelo. |
| `tests/test_i18n.py` | **Nuevo.** 15 pruebas. |
| `tests/test_design.py`, `test_library.py` | Ajustadas a `Step.count` y a los mensajes con mayúscula inicial. |
| `pyproject.toml` | Los catálogos viajan en el paquete. |

### 5. Explicación del código y decisiones importantes

**El español es la clave.** `{{ t("Tu biblioteca") }}` se lee igual que antes, y el español no necesita catálogo. Si a un idioma le falta un texto, se muestra en español, nunca una clave rara.

**Cobertura comprobada.** La prueba extrae cada `t("…")` de las plantillas (sin los comentarios), cada texto de `web.py` y todas las listas de nombres que llegan como datos (días, formatos, estados, actividad…), y exige que estén en cada catálogo con los mismos marcadores.

**El idioma inicial es el del navegador, y se guarda.** Al probar se encontró un error: la cookie de apariencia fijaba el español al entrar aunque el navegador estuviera en inglés. Ahora, la primera vez, se guarda el idioma del navegador en la cuenta.

**Genevieve no se humaniza de más en inglés.** Se refiere a sí misma como "Genevieve" o "it", no "she" (el brief pide evitar el exceso de antropomorfismo). A la artista, que es una persona, la nombra con "their".

**Lo que la artista escribe no se traduce.** Su perfil, sus encargos y sus propuestas son su voz: se muestran tal cual.

### 6. Flujo de datos

1. Una artista con el teléfono en inglés abre Genevieve → "Sign in", "Your email".
2. Pide el enlace → el correo llega en inglés.
3. Entra → su idioma ("en") queda guardado en su cuenta.
4. Pide un trabajo → el worker le pasa al harness `language="en"` → el modelo recibe "Escríbele a la artista … en inglés".
5. La página del trabajo: "What Genevieve did", "Looked at your material", "Wednesday".

### 7. Comandos utilizados

```bash
.venv/bin/python -m pytest -q tests/test_i18n.py
.venv/bin/python -m pytest -q
```

### 8. Pruebas realizadas y resultados observados

| Prueba | Resultado |
|---|---|
| Cobertura del inglés | 0 textos sin traducir |
| Marcadores | Iguales en cada traducción |
| Traducir con datos, sin traducción e idioma inexistente | "Hi, Lía" / en español / en español |
| `Accept-Language` (6 casos) | en-US → en; es-MX → es; fr con inglés → en; japonés → es; vacío → es |
| Sin sesión, navegador en inglés | `lang="en"` y "Send me a link" |
| Correo del enlace | Asunto y cuerpo en inglés |
| Idioma elegido | Inglés en esta sesión y en otro dispositivo con el navegador en español; "xx" da 400 |
| Error fijo | "That proposal doesn't exist." |
| Harness y worker | La regla "en inglés" llega al modelo; la página del trabajo sale en inglés |
| Suite completa | **607 pruebas pasando** (eran 592) |

### 9. Decisiones técnicas y alternativas

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Catálogos JSON, estilo gettext | Babel/gettext con archivos `.po` | Sin dependencias ni compilación; fácil de leer y de mantener. |
| El español como clave | Claves abstractas (`home.title`) | Las plantillas siguen legibles para la autora. |
| Idioma inicial del navegador, guardado | Siempre español | Artistas de todo el mundo; nada que configurar. |
| Idioma de la app ≠ idioma de publicación | Uno solo | Una artista puede usar la app en un idioma y publicar en otro. |
| Español e inglés primero | Muchos idiomas ya | Cada idioma es un archivo más; la prueba dirá qué falta. |

### 10. Limitaciones, riesgos y pendientes

- **Los mensajes de error con datos variables** (por ejemplo, con el nombre de un archivo o un número) y los detalles de validación del perfil siguen en español. Los mensajes fijos sí se traducen. Para cubrirlos todos, los errores del dominio deberían llevar un código y sus datos, y la web los traduciría.
- Las respuestas de Genevieve dependen de que el modelo obedezca la regla de idioma. No se ha probado con un modelo real.
- Las fechas se muestran como día/mes. Funciona en casi todo el mundo, pero no es el orden de EE. UU.
- Para añadir un idioma (por ejemplo, portugués): copiar `en.json`, traducir y añadirlo a `LANGUAGES`.

### 11. Cómo reproducir y comprobar

```bash
.venv/bin/python -m pytest -v tests/test_i18n.py
```

### 12. Glosario incremental

| Término | Significado |
|---|---|
| i18n | Preparar el software para varios idiomas. |
| Catálogo | Archivo con las traducciones de un idioma. |
| Accept-Language | Los idiomas preferidos que declara el navegador. |
| Marcador | Parte variable de un texto traducible (`{name}`). |

### 13. Preguntas de comprensión

1. **¿Por qué el texto en español es la clave de la traducción?**
   Para que las plantillas se sigan leyendo en español, y para que un texto sin traducir se muestre en español en lugar de una clave.

2. **¿Cómo se sabe que no quedó ningún texto sin traducir?**
   La prueba de cobertura extrae todos los textos visibles y exige que estén en cada catálogo.

3. **¿Por qué el idioma de la app no decide el idioma de lo que se publica?**
   Porque una artista puede preferir la app en un idioma y publicar en otro; eso lo dice su perfil.

4. **¿Qué error encontró la prueba del idioma del navegador?**
   Que al entrar se fijaba el español aunque el navegador estuviera en inglés.

5. **¿Qué hay que hacer para añadir el portugués?**
   Copiar `en.json` como `pt.json`, traducir los valores, añadir `"pt"` a `LANGUAGES` y correr las pruebas.

---

## Paso 19 — El idioma de cada publicación lo decide la artista

**Fecha:** 29 de octubre de 2026
**Fase:** Prototipo integrado alojado (PWA), antes del Día 11 (lo pidió la autora)
**Estado:** ✅ selector "¿En qué idioma vas a publicar?" en Pedir, en la selección de la biblioteca y en "Pedir cambios" · ✅ 15 idiomas, de uno a tres por publicación · ✅ independiente del idioma de la app · ✅ revisado a ojo en el teléfono · ✅ 615 pruebas pasando · **0 tokens** · ✅ commit `3062cba` (17 archivos).

### 1. Objetivo en lenguaje sencillo

En el Paso 18, lo que se publicaba seguía los idiomas del perfil. La autora aclaró que **no tiene por qué ser así**: el idioma de una publicación es una decisión creativa de cada vez. Una artista puede usar la app en inglés, publicar un reel en español para su público de México y un carrusel bilingüe para una gira.

### 2. Conceptos nuevos

- **Endónimo.** El nombre de un idioma en ese mismo idioma ("Português", "日本語"). Se reconoce sin traducir, sea cual sea el idioma de la app.
- **Componente (macro de Jinja).** Un trozo de interfaz escrito una vez y usado en varias pantallas.

### 3. Componente creado y relación con la arquitectura

```text
_idiomas_publicacion.html (macro) ─► Pedir · selección de la biblioteca · Pedir cambios
   marcados: los idiomas del perfil ("los que sueles usar"); el resto, en "Otros idiomas"
        └─► POST publish_languages ─► jobs.enqueue (i18n.clean_publish_languages: 1–3, conocidos)
               └─► jobs.publish_languages ─► worker ─► AgentJob.publish_languages ─► harness:
                     "Los textos para publicar van en portugués e inglés: lo eligió la artista…"
idioma de la app (Paso 18) ─► "Escríbele a la artista en …"      ← independientes
```

### 4. Archivos creados o modificados

| Archivo | Cambio |
|---|---|
| `src/genevieve/i18n.py` | `PUBLISH_LANGUAGES` (15 idiomas), `clean_publish_languages()` y `spanish_list()`. |
| `src/genevieve/templates/_idiomas_publicacion.html` | **Nuevo.** El selector, como componente. |
| `src/genevieve/templates/trabajos.html`, `biblioteca.html`, `propuesta.html`, `trabajo.html`, `perfil.html` | El selector; "Para publicar en:"; el perfil habla de los idiomas que "sueles" usar. |
| `src/genevieve/jobs.py`, `agent_runner.py`, `worker.py`, `harness.py` | `publish_languages` de punta a punta y su regla para el modelo. |
| `src/genevieve/web.py` | `publish_context()` y los formularios que reciben los idiomas. |
| `src/genevieve/static/app.css` | Opciones compactas en cuadrícula. |
| `src/genevieve/locales/en.json` | Los textos nuevos. |
| `tests/test_i18n.py` | 8 pruebas más. |

### 5. Explicación del código y decisiones importantes

**Una decisión por encargo, no un ajuste de la cuenta.** El idioma de publicación se guarda en cada trabajo. El perfil solo sugiere cuáles salen marcados.

**De uno a tres idiomas.** Para publicaciones bilingües (o trilingües). Con más de uno, el modelo recibe la indicación de incluir cada idioma "sin traducir palabra por palabra".

**Endónimos.** Cada idioma aparece con su propio nombre, así la lista no depende de traducciones.

**Español correcto en la instrucción.** `spanish_list()` escribe "portugués **e** inglés" ("y" cambia a "e" antes del sonido "i"), pero "agua y hielo". Es un detalle, pero el modelo lee esa frase.

**Validación.** Un código desconocido o más de tres idiomas se rechazan con un mensaje claro, traducido.

### 6. Flujo de datos

1. La artista (con la app en inglés) pide "Un post" y marca solo **Español**.
2. El trabajo guarda `publish_languages = ["es"]`.
3. El worker crea `AgentJob(language="en", publish_languages=("es",))`.
4. El modelo recibe: "Escríbele a la artista … en inglés" y "Los textos para publicar … van en español: lo eligió la artista".

### 7. Comandos utilizados

```bash
.venv/bin/python -m pytest -q tests/test_i18n.py
.venv/bin/python -m pytest -q
```

### 8. Pruebas realizadas y resultados observados

| Prueba | Resultado |
|---|---|
| Limpiar idiomas | Sin repetidos; desconocido o más de 3: error |
| `spanish_list` | "portugués e inglés", "inglés, francés e italiano", "español y francés" |
| Formulario | es y en (del perfil sintético) marcados; Português y 日本語 disponibles |
| Pedir en portugués | El trabajo lo guarda; su página dice "Para publicar en: Português" |
| Idioma inexistente / cuatro idiomas | 400 con su motivo |
| Harness con dos idiomas | "van en portugués e inglés" e "Incluye cada idioma" |
| App en inglés, publicación en español | Ambas reglas llegan al modelo, independientes |
| Pedir cambios en francés | El trabajo nuevo guarda `("fr",)` |
| Suite completa | **615 pruebas pasando** (eran 607) |

### 9. Decisiones técnicas y alternativas

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Idioma por encargo | Por cuenta o por perfil | Es una decisión creativa de cada publicación. |
| Lista amplia con endónimos | Solo los idiomas de la interfaz | Se publica en muchos más idiomas de los que la app traduce. |
| Hasta tres idiomas | Uno solo | Publicaciones bilingües, frecuentes en artistas internacionales. |

### 10. Limitaciones, riesgos y pendientes

- **No se comprueba** que el texto generado esté de verdad en el idioma pedido. Detectar el idioma de un texto corto sin una dependencia nueva no es fiable. La artista lo ve en la propuesta y puede pedir cambios.
- La propuesta guardada no registra en qué idioma se pidió (lo registra el trabajo).
- Los guardrails del texto (anti-plagio, clichés) están pensados en español; con otros idiomas, el anti-plagio sigue funcionando por palabras, pero las listas de palabras comunes son en español.

### 11. Cómo reproducir y comprobar

```bash
.venv/bin/python -m pytest -v tests/test_i18n.py -k "publicar or publicacion or idioma"
```

### 12. Glosario incremental

| Término | Significado |
|---|---|
| Endónimo | Nombre de un idioma en ese mismo idioma. |
| Macro (Jinja) | Componente de plantilla reutilizable. |

### 13. Preguntas de comprensión

1. **¿Por qué el idioma de publicación no es un ajuste de la cuenta?**
   Porque cambia según el público de cada publicación; es una decisión creativa.

2. **¿Qué papel tiene ahora el campo de idiomas del perfil?**
   Sugiere cuáles salen marcados; la artista puede elegir cualquier otro.

3. **¿Por qué se muestran los idiomas con su propio nombre?**
   Para que cada artista reconozca el suyo sin importar el idioma de la app.

---

## Paso 20 — Día 11: la artista decide, descarga y controla sus datos

**Fecha:** 29 de octubre de 2026
**Fase:** Prototipo integrado alojado (PWA), Día 11
**Estado:** ✅ aprobar, rechazar (con motivo) y editar el texto y aprobar · ✅ descargar lo aprobado y copiar el pie · ✅ aviso de privacidad (borrador) y consentimiento versionado antes de subir o pedir · ✅ exportar todos sus datos (ZIP) y borrar la cuenta · ✅ revisado a ojo · ✅ 627 pruebas pasando · **0 tokens** · ⏳ revisión legal del aviso · ✅ commit `ff0909d` (22 archivos).

### 1. Objetivo en lenguaje sencillo

Cerrar el ciclo que da sentido a la tesis: **Genevieve propone y la artista decide**. Ahora puede:
- **aprobar** una propuesta tal como está;
- **rechazarla**, diciendo por qué si quiere;
- **cambiar el texto** y aprobar **su** versión;
- descargar lo aprobado para publicarlo **ella**.

Antes de usar material real, además, la app necesita lo mínimo de privacidad: un aviso, un consentimiento informado, la posibilidad de llevarse sus datos y la de borrarlo todo.

### 2. Conceptos nuevos

- **Consentimiento versionado.** Se guarda qué versión del aviso aceptó y cuándo. Si el aviso cambia, se vuelve a pedir.
- **Derechos ARCO** (ley mexicana LFPDPPP): Acceso, Rectificación, Cancelación y Oposición.
- **Portabilidad.** Entregarle a la persona todos sus datos en un formato que pueda llevarse (aquí, un ZIP con JSON y sus archivos).
- **`Content-Disposition: attachment`.** La cabecera que le dice al navegador "guarda esto como archivo" en lugar de mostrarlo.

### 3. Componente creado y relación con la arquitectura

```text
/propuestas/{id}  ─ aprobar ─────────────► review.approve ──┐
                  ─ rechazar (motivo) ───► review.reject ───┼─► decisions.jsonl (Fase 5, solo de adición,
                  ─ editar texto/pie ────► review.edit_and_approve   decided_by = "artist")
                       receta igual + texto nuevo ─► apply_recipe (sin tokens)
                       ─► check_proposal (los MISMOS guardrails) ─► propuesta nueva ─► "approved"
                       la original ─► "edited" (con lo que cambió)
calendario: "por revisar" = sin decisión · "Aprobadas: listas para publicar"
aprobada ─► /editado/{id}?descargar=1 (attachment) + pie para copiar ─► ELLA publica

privacy.py: consents (versión + fecha) ─ puerta antes de subir material y de pedir
            export_zip (cuenta.json + carpeta/…, sin la clave)
            delete_account (carpeta + todas sus filas)
```

### 4. Archivos creados o modificados

| Archivo | Cambio |
|---|---|
| `src/genevieve/review.py` | **Nuevo.** `approve()`, `reject()`, `edit_and_approve()` y `status_of()`. |
| `src/genevieve/privacy.py` | **Nuevo.** Tabla `consents`, `has_consent()`, `record_consent()`, `export_zip()` y `delete_account()`. |
| `src/genevieve/decisions.py` | Se pueden registrar ediciones del pie y del texto en pantalla (`PROPOSAL_EDIT_FIELDS`). |
| `src/genevieve/calendar_view.py`, `library.py` | Respetan las decisiones: estado de cada propuesta, sección de aprobadas y piezas "en propuesta" solo si están pendientes o aprobadas. |
| `src/genevieve/web.py` | Rutas para decidir, descargar, `/privacidad`, `/consentimiento` y `/cuenta/exportar` y `/cuenta/borrar`; puerta del consentimiento; ajustes del aviso. |
| `src/genevieve/templates/` | Panel de decisión y "Para publicarla" en `propuesta.html`; aprobadas en el calendario; nuevas `privacidad.html`, `consentimiento.html` y `borrar_cuenta.html`; inicio con el paso del consentimiento y la cuenta. |
| `src/genevieve/static/app.js`, `sw.js` | Botón "Copiar el pie"; caché v4. |
| `src/genevieve/locales/en.json` | 75 textos nuevos. |
| `.env.example` | `GENEVIEVE_PRIVACY_CONTROLLER` y `GENEVIEVE_PRIVACY_CONTACT`. |
| `tests/test_review.py` | **Nuevo.** 12 pruebas. `tests/test_web.py`: `_entrar` acepta el consentimiento. |

### 5. Explicación del código y decisiones importantes

**El registro de decisiones de la Fase 5, tal cual.** Cada decisión es una línea nueva con `decided_by: "artist"`, y nunca se borra ni se reescribe nada. La clave es el id de la propuesta (`PROP-…`). Para la tesis, este registro mide cuántas propuestas se aprobaron, editaron o rechazaron, y por qué.

**Editar no gasta tokens y no se salta los límites.** El texto nuevo se dibuja con la **misma receta** (encuadre, recorte, audio), sin modelo. Su versión y su pie pasan por `check_proposal`: si su pie copia una tendencia o toca un límite, no se guarda y se le explica. La original queda "editada" (con lo que cambió) y su versión, "aprobada".

**Rechazar con motivo.** El motivo es opcional, pero muy valioso: "se siente genérica" es justo la clase de dato que mide el principio anti-homogeneidad.

**Descargar, no publicar.** Lo aprobado se descarga como archivo y el pie se copia con un botón (el único JavaScript nuevo; sin él, el texto sigue ahí para copiarlo a mano). El último paso dice "Súbela tú a Instagram".

**Consentimiento antes de subir y de pedir.** En dos frases claras: su obra es suya, y lo que Genevieve mira se envía al modelo a través de **su** OpenRouter. Son dos casillas, y se guarda la versión aceptada.

**Exportar y borrar.** El ZIP lleva todo lo suyo, menos la clave de OpenRouter (un secreto). Se arma fuera de su carpeta y se borra del servidor al enviarse. Borrar elimina su carpeta y **todas** sus filas, y le recuerda revocar la clave también en OpenRouter.

**El aviso es un borrador honesto.** Sin el nombre y el contacto de la responsable configurados, lo dice en grande: "no uses Genevieve con material real hasta que este aviso esté completo".

### 6. Flujo de datos (revisión a ojo, en inglés)

1. Inicio: el primer paso es "How we care for your material" → "Read and accept".
2. La propuesta: "Your decision": Approve / Edit the text and approve / Reject.
3. Al aprobar: la etiqueta "approved" y "To post it": 1) Download, 2) Copy the caption, 3) "Post it to Instagram yourself".
4. Corrección: las casillas del consentimiento estaban pegadas; se espaciaron.

### 7. Comandos utilizados

```bash
.venv/bin/python -m pytest -q tests/test_review.py
.venv/bin/python -m pytest -q
```

### 8. Pruebas realizadas y resultados observados

| Prueba | Resultado |
|---|---|
| Aprobar | Decisión "approved" de "artist"; sale de "por revisar" y aparece en "Aprobadas"; descarga y copiar presentes |
| Descargar | `attachment` con nombre `genevieve-image-DER-….jpg`; sin `?descargar=1`, se muestra |
| Rechazar con motivo | "rejected" con su motivo; sale del calendario; la foto vuelve a "editada" |
| Editar y aprobar | La original queda "edited" (texto y pie registrados) y la nueva "approved", con otra versión editada |
| Editar con un pie que copia una tendencia | 400 con el informe "BLOQUEADA"; no se guarda nada |
| Editar sin cambios / ya decidida | "No cambiaste nada" / "ya tiene una decisión" |
| Sin CSRF / otra artista | 403 / 404, sin decisión registrada |
| Sin consentimiento | Subir y pedir llevan a `/consentimiento`; con una sola casilla, 400; con las dos, continúa |
| Aviso nuevo | Al cambiar la versión, se pide de nuevo |
| Aviso público | Con los derechos ARCO; "Borrador" sin responsable; con responsable, su nombre |
| Exportar | ZIP con `cuenta.json`, perfil, propuestas y originales; sin la clave; sin restos en el servidor |
| Borrar | Palabra incorrecta: 400. Correcta: carpeta y cuenta borradas, la sesión deja de servir, la otra artista intacta, y el correo puede empezar de cero |
| Suite completa | **627 pruebas pasando** (eran 615) |

**Una limitación real encontrada al probar.** El pie que copiaba una tendencia **no se bloqueaba** en la primera versión de la prueba: la región no tenía tendencias guardadas, así que no había contra qué comparar. La prueba ahora copia las tendencias sintéticas a la carpeta de la región. Pero en el servidor real, **mientras no exista el recolector de tendencias**, el anti-plagio contra tendencias no tiene nada que comparar.

### 9. Decisiones técnicas y alternativas

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Reutilizar `decisions.jsonl` | Un estado dentro de la propuesta | La propuesta nunca cambia; las decisiones son su historia completa. |
| Editar como receta igual + texto nuevo | Pedírselo al modelo | Cero tokens, inmediato, y lo que escribe ella es lo que sale. |
| Su versión, aprobada al guardarla | Dejarla pendiente | Ella la escribió y pulsó "aprobar": volver a preguntarle sería burocracia. |
| Consentimiento como puerta de subir y pedir | Al crear la cuenta | Se pide justo antes de que importe, con la explicación a la vista. |
| ZIP sin la clave | Incluirla | Es un secreto; ella la tiene en OpenRouter. |

### 10. Limitaciones, riesgos y pendientes

- **El aviso de privacidad es un borrador**: necesita revisión legal y el nombre y contacto de la responsable antes de usarse con material real.
- El aviso promete **borrar de los respaldos en 30 días**: los respaldos (Día 12) deben cumplirlo.
- **El recolector de tendencias** (planeado) es necesario para que el anti-plagio contra tendencias funcione en producción.
- Todavía no se puede editar la **fecha** ni el **formato** de una propuesta, solo su texto.
- Borrar la cuenta borra también sus datos para la tesis. Lo correcto es así: si participa en el estudio, debe exportar antes, con un consentimiento aparte.

### 11. Cómo reproducir y comprobar

```bash
.venv/bin/python -m pytest -v tests/test_review.py
```

### 12. Glosario incremental

| Término | Significado |
|---|---|
| ARCO | Acceso, Rectificación, Cancelación y Oposición: derechos sobre tus datos (México). |
| Consentimiento versionado | Saber qué versión del aviso aceptó cada persona y cuándo. |
| Portabilidad | Poder llevarte todos tus datos. |
| Attachment | Descargar un archivo en lugar de mostrarlo. |

### 13. Preguntas de comprensión

1. **¿Por qué editar el texto no usa el modelo?**
   Porque es la artista quien escribe: solo hay que dibujar su texto con la misma receta.

2. **¿Qué impide que su versión editada cruce sus propios límites?**
   Pasa por los mismos guardrails que cualquier propuesta.

3. **¿Por qué el motivo de un rechazo importa para la tesis?**
   Dice por qué una propuesta no la representaba; por ejemplo, "se siente genérica", que es lo que el diseño quiere evitar.

4. **¿Qué NO incluye el ZIP de sus datos y por qué?**
   Su clave de OpenRouter, porque es un secreto que ella ya tiene.

5. **¿Qué protección del texto no funciona todavía en el servidor real?**
   El anti-plagio contra tendencias, porque aún no hay tendencias recolectadas.

---

## Paso 21 — Recolector de tendencias por región (sin LLM)

**Fecha:** 29 de octubre de 2026
**Fase:** Prototipo integrado alojado (PWA), en paralelo con la creación de cuentas del despliegue
**Estado:** ✅ recolector del RSS público de Google Trends por región · ✅ el worker lo corre una vez al día por cada región con artistas activas · ✅ probado una vez contra el RSS real de México (10 tendencias válidas) · ✅ 638 pruebas pasando · **0 tokens** · ✅ commit `6982339` (5 archivos).

### 1. Objetivo en lenguaje sencillo

Que las tendencias se actualicen solas, sin que nadie las cure a mano y sin gastar tokens. Además, resolver la limitación encontrada en el Día 11: sin tendencias guardadas, el anti-plagio no tenía contra qué comparar. Ahora, cada día, los titulares relacionados con lo que se busca en la región de la artista quedan como "frases de ejemplo", y Genevieve no puede copiarlos en su texto.

### 2. Conceptos nuevos

- **RSS.** Un formato XML público para publicar listas que cambian (noticias, tendencias).
- **XML bomb.** Un XML malicioso que usa entidades para multiplicarse hasta agotar la memoria. Se evita rechazando los `DOCTYPE` y las entidades.
- **Caducidad.** Una tendencia de más de 14 días ya no se considera actual y se descarta.

### 3. Componente creado y relación con la arquitectura

```text
worker (una vez al día) ─► regiones con artistas activas ─► trends_collector.collect(región)
   RSS público de Google Trends (≈10 búsquedas + titulares)
     └─ parse_rss (sin DOCTYPE/entidades, ≤ 2 MB) ─► to_topics (fuente + fecha; titulares = frases de ejemplo)
        └─ merge_and_save: curadas a mano + audios intactos · recolectadas ≤ 14 días · sin repetir
           └─ load_trends (validación de siempre) ─► data/private/shared/trends/trends_MX.json
                 └─ la herramienta trends del harness · review_text (anti-plagio) · editar del Día 11
```

### 4. Archivos creados o modificados

| Archivo | Cambio |
|---|---|
| `src/genevieve/trends_collector.py` | **Nuevo.** `parse_rss()`, `fetch_rss()`, `to_topics()`, `merge_and_save()`, `collect()` y el comando `python -m genevieve.trends_collector MX`. |
| `src/genevieve/worker.py` | `collect_trends()` y la recolección diaria en `run_forever()`. |
| `tests/test_trends_collector.py` | **Nuevo.** 11 pruebas con un RSS ficticio y una descarga falsa. |

### 5. Explicación del código y decisiones importantes

**El modelo no inventa tendencias.** Solo puede elegir, entre las recolectadas, las que sirven para la obra de cada artista. Cada tendencia guarda su fuente (la URL de la noticia) y su fecha.

**Los titulares protegen a la artista.** Al guardarlos como "frases de ejemplo", el anti-plagio de siempre (8 palabras seguidas) impide que Genevieve copie un titular. Hay una prueba que lo comprueba.

**Lo curado a mano no se toca.** Las tendencias con otro prefijo de id y los audios se conservan; solo las recolectadas (`G-…`) caducan a los 14 días.

**Una región que falla no detiene a las demás.** Se registra el fallo y se reintenta al día siguiente.

### 6. Flujo de datos (prueba real, una sola vez)

Se corrió `collect("MX")` contra el RSS real, sobre una carpeta temporal que se borró al terminar: **10 tendencias válidas**, cada una con 3 titulares y su fuente.

La segunda corrida reveló un error: contaba las mismas 10 como "nuevas", porque el conteo de las ya conocidas se hacía después de quitar las repetidas. Se corrigió y la tercera corrida dio "0 nuevas, 10 vigentes".

### 7. Comandos utilizados

```bash
.venv/bin/python -m pytest -q tests/test_trends_collector.py
.venv/bin/python -m genevieve.trends_collector MX
```

### 8. Pruebas realizadas y resultados observados

| Prueba | Resultado |
|---|---|
| Leer el RSS | Temas, tráfico y titulares; un tema vacío se ignora |
| XML con DOCTYPE o entidad, roto, de más de 2 MB | Rechazado |
| Error de red (503) | `CollectorError`, sin romper nada |
| Recolectar, guardar y validar | Ids `G-…`, fecha, fuente y tráfico; al día siguiente, "0 nuevas" |
| Lo curado a mano y los audios | Se conservan; el archivo pasa a `data_origin: "real"` |
| Caducidad | A los 10 días siguen; a los 15, ya no |
| Anti-plagio con un titular | Copiarlo: BLOQUEADO; escribir sobre el tema con otras palabras: permitido |
| Worker | Una descarga por región; solo regiones con artistas activas; una que falla no detiene a las demás |
| Suite completa | **638 pruebas pasando** (eran 627) |

### 9. Decisiones técnicas y alternativas

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| RSS público de Google Trends | Scraping de Instagram o TikTok | Es público y permitido; el scraping viola términos de uso. |
| Titulares como frases de ejemplo | Solo el tema | Así el anti-plagio protege también de copiar noticias. |
| Una vez al día, en el worker | Al pedir cada trabajo | Sin espera para la artista y una sola descarga por región. |
| ElementTree con defensas | Añadir `defusedxml` | Sin dependencia nueva; se rechazan DOCTYPE y entidades. |

### 10. Limitaciones, riesgos y pendientes

- Son tendencias **generales de búsqueda**, no lo que suena en los reels; para eso hará falta la API de Instagram.
- Google no documenta oficialmente la dirección del RSS por país: si cambia, el recolector fallará con un aviso en el registro y se ajusta.
- Los titulares son de medios de noticias: se guardan como referencia (fuente y fecha), nunca se muestran como texto de la artista.

### 11. Cómo reproducir y comprobar

```bash
.venv/bin/python -m pytest -v tests/test_trends_collector.py
```

### 12. Glosario incremental

| Término | Significado |
|---|---|
| RSS | Formato público para listas que cambian. |
| XML bomb | XML malicioso que se multiplica para agotar la memoria. |
| Caducidad | Plazo tras el cual un dato deja de considerarse actual. |

### 13. Preguntas de comprensión

1. **¿Por qué el recolector no usa el modelo?**
   Porque leer y ordenar un RSS es trabajo determinista: gastar tokens no aportaría nada.

2. **¿Cómo protegen los titulares a la artista?**
   Quedan como frases de ejemplo y el anti-plagio impide copiarlos.

3. **¿Qué pasa si Google cambia el RSS de un país?**
   El recolector falla para esa región, lo registra y sigue con las demás.

---

## Paso 22 — Montaje: varios clips en un solo reel

**Fecha:** 29 de octubre de 2026
**Fase:** Prototipo integrado alojado (PWA), en paralelo con la creación de cuentas del despliegue
**Estado:** ✅ montaje de 2 a 10 clips (videos y fotos) en un reel de hasta 30 s · ✅ herramienta MCP `assemble_reel` (14 en total) · ✅ el harness exige mirar cada clip y respeta las piezas elegidas · ✅ los guardrails revisan **cada** clip · ✅ 650 pruebas pasando · **0 tokens** · ✅ commit `3707886`.

### 1. Objetivo en lenguaje sencillo

El flujo de reels del brief: la artista sube varios clips (un ensayo, un concierto), los guarda en su biblioteca y, cuando quiere, elige algunos. Genevieve decide qué fragmento de cada uno usar, el orden, el texto y el audio, y deja **un solo reel** como propuesta. Los originales nunca se tocan.

### 2. Conceptos nuevos

- **Montaje.** Unir varios fragmentos en un solo video.
- **Normalizar.** Llevar todos los clips al mismo formato (tamaño, cuadros por segundo, sonido) para poder unirlos.
- **Filtro `concat` de ffmpeg.** Une videos recodificándolos, con marcas de tiempo limpias.
- **`anullsink`.** Un "sumidero" de ffmpeg que descarta un audio que no se usa.

### 3. Componente creado y relación con la arquitectura

```text
biblioteca ─ la artista elige clips (Paso 17) ─► trabajo con media_ids
harness: assemble_reel solo con lo elegido · antes, look_at_media de CADA clip
   └─► mcp_server.assemble_reel ─► review_text (texto) ─► montage.plan_montage
          cada clip: plan_edits(…, "reel") (mismo encuadre y tono de siempre) + su fragmento
          receta: EditRecipe con segments=(Segment…)  ─► id DER-… (huella de TODO)
       ─► apply_recipe ─► montage.render_montage:
          a. cada clip → 1080x1920, 30 fps, estéreo 48 kHz (silencio si no trae; una foto, unos segundos)
          b+c. concat + texto + audio + volumen en UNA pasada (las funciones de edits.py)
save_proposal ─► check_proposal: procedencia de CADA clip (ficha, materiales de la propuesta, límites)
```

### 4. Archivos creados o modificados

| Archivo | Cambio |
|---|---|
| `src/genevieve/montage.py` | **Nuevo.** `ClipChoice`, `plan_montage()` y `render_montage()`. |
| `src/genevieve/edits.py` | `Segment`; `EditRecipe.segments` (por defecto vacío) y `source_media_ids`; `apply_recipe` dibuja montajes; `describe_recipe` los describe. |
| `src/genevieve/mcp_server.py` | Herramienta `assemble_reel` e instrucciones. |
| `src/genevieve/harness.py` | `assemble_reel` en el nivel 2; mirar cada clip antes; la regla de las piezas elegidas cubre todos los clips. |
| `src/genevieve/proposals.py`, `library.py`, `web.py` | La procedencia, el estado de las piezas y "pedir cambios" usan **todos** los clips. |
| `src/genevieve/activity.py`, `locales/en.json` | "Unió tus clips en un reel". |
| `tests/test_montage.py` | **Nuevo.** 12 pruebas. `test_mcp_server.py` y `test_harness.py`: 14 herramientas. |

### 5. Explicación del código y decisiones importantes

**Reutilizar, no duplicar.** Cada clip se planea con `plan_edits` como si fuera un reel normal, así que el encuadre (recorte o encaje sobre fondo difuminado) y el tono siguen las mismas reglas. El texto, el audio y el volumen usan las mismas funciones de `edits.py`.

**Ningún clip se esconde.** La receta guarda cada clip (`Segment`) con su huella, y `source_media_ids` los devuelve todos. `check_proposal` revisa la ficha de **cada** clip: si uno no está vinculado o es material bloqueado por un límite (M-03, B-02), el montaje no pasa. Hay una prueba para cada caso.

**Mirar antes de montar.** El harness rechaza `assemble_reel` si el modelo no miró **cada** clip, igual que con `apply_edit`, y solo deja usar las piezas que eligió la artista.

**Audio honesto.** "Mezclar con tu música" sin ningún clip con sonido pasa a "solo tu música", y queda anotado en la receta. "Sonido original" sin sonido pasa a "sin sonido".

**Las recetas antiguas no cambian.** `segments` va al final con valor por defecto: las 35 pruebas de edición siguieron pasando sin tocarlas.

### 6. Flujo de datos (prueba de punta a punta, modelo falso)

1. La artista elige dos clips del ensayo.
2. El modelo mira ambos y luego llama `assemble_reel` (3 s + 2 s, texto "ensayo abierto", su voz en vivo).
3. Se crea `DER-…` (1080x1920, con sonido) y se guarda la propuesta como reel pendiente, sin fallos.

### 7. Comandos utilizados

```bash
.venv/bin/python -m pytest -q tests/test_montage.py
.venv/bin/python -m pytest -q
```

### 8. Pruebas realizadas y resultados observados

| Prueba | Resultado |
|---|---|
| Planear | Fragmentos (2 s, 3 s, 3 s), total de 8 s, 1080x1920, audio original; la misma elección da el mismo id |
| Un clip / música como clip / más de 30 s / mezcla sin música | Rechazados con su motivo |
| Sin sonido | "Mezclar" pasa a "solo tu música"; "original" pasa a "sin sonido" |
| Dibujar | 1080x1920, con sonido, unos 7 s; la receta se relee igual; los originales intactos |
| Con su música | Reel con la pista de la artista |
| Guardrails | Pasa con todo vinculado; un clip sin ficha lo bloquea; un clip de M-03 lo bloquea (B-02) |
| Harness | Montar sin mirar: rechazado; tras mirar: montado; una foto no elegida: rechazada |
| Sin razón del audio | La herramienta lo pide |
| De punta a punta | Propuesta de reel guardada, 0 fallos |
| Suite completa | **650 pruebas pasando** (eran 638) |

**Dos errores encontrados al dibujar** (los dos en ffmpeg):
1. **Unir copiando sin recodificar** dejaba marcas de tiempo irregulares (29.71 cuadros por segundo), porque la foto sale con otro rango de color (`yuvj420p`). El codificador de audio fallaba después. Primero se descartó otra sospecha: la normalización de volumen sobre silencio funciona bien. La solución fue unir con el filtro `concat` en la misma pasada final, llevando cada clip a `yuv420p`.
2. **Con "solo tu música"**, el audio unido de los clips quedaba sin conectar y ffmpeg se negaba. Ahora se descarta con `anullsink`.

### 9. Decisiones técnicas y alternativas

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Montaje como receta con segmentos | Ingerir el montaje como material nuevo | Se perdería la procedencia de cada clip (un clip bloqueado podría esconderse). |
| Normalizar cada clip y luego un `concat` con recodificación | Concatenar copiando | Más lento, pero robusto con fuentes distintas. |
| Texto y audio una sola vez, sobre el reel entero | Por clip | El texto y la música atraviesan el reel completo, como en un reel real. |

### 10. Limitaciones, riesgos y pendientes

- Sin **transiciones** entre clips (corte directo), a propósito: es lo sobrio del principio "anti-sobreestimulación". Si una artista las quiere, será una opción suya, no un efecto por defecto.
- El modelo elige fragmentos mirando la **hoja de contactos** (4 fotogramas por clip); no "escucha" el audio de cada clip.
- Un montaje de 10 clips largos tarda en el servidor barato (se dibuja un clip tras otro). Va en segundo plano (worker), así que la artista no espera con la página abierta.
- Editar el texto de un montaje desde la propuesta (Día 11) funciona igual: se vuelve a dibujar con el texto nuevo.

### 11. Cómo reproducir y comprobar

```bash
.venv/bin/python -m pytest -v tests/test_montage.py
```

### 12. Glosario incremental

| Término | Significado |
|---|---|
| Montaje | Varios fragmentos unidos en un solo video. |
| Normalizar | Llevar todo al mismo formato antes de unir. |
| concat | Filtro de ffmpeg que une videos recodificándolos. |
| anullsink | Filtro de ffmpeg que descarta un audio que no se usa. |

### 13. Preguntas de comprensión

1. **¿Por qué el montaje guarda cada clip en la receta en lugar de ingerirse como un video nuevo?**
   Para que los guardrails puedan revisar la procedencia y los límites de cada clip.

2. **¿Qué pasa si el modelo intenta montar un clip que no miró?**
   El harness lo rechaza y le pide mirarlo primero.

3. **¿Por qué no hay transiciones?**
   Por el principio de diseño: sobrio, sin efectos por defecto. Si las hubiera, las decidiría la artista.

## Paso 23 — Seguridad, cumplimiento legal y una interfaz menos "hecha en serie"

**Fecha:** 29 de octubre de 2026
**Fase:** Prototipo integrado alojado (PWA), antes del despliegue (Día 12)
**Estado:** ✅ escaneo de las skills sin instrucciones ocultas · ✅ ninguna clave real en Git; la app alojada nunca usa la clave de la autora · ✅ términos, cookies, pagos y reembolsos, licencias, datos del negocio y borrado de datos (páginas públicas) · ✅ consentimiento de 4 casillas con edad mínima de 18 años · ✅ IP guardada solo como huella · ✅ interfaz con menos cajas · ✅ 674 pruebas pasando · **0 tokens** · ✅ commit `3e01293`.

### 1. Objetivo en lenguaje sencillo

Antes de desplegar, la autora pidió cuatro cosas:
1. Saber si el servidor (AWS o Hetzner) es seguro para ella y para las artistas.
2. Revisar que las skills usadas no escondan instrucciones.
3. Asegurar que su clave de API no se filtre ni la pueda gastar nadie.
4. Cubrir lo legal (privacidad, términos, reembolsos, cookies, consentimientos, datos mínimos, terceros, cargos ocultos, reseñas falsas, texto alternativo, edad, datos del negocio, licencias y borrado fácil) y hacer que la interfaz se vea menos generada en automático, sin perder la marca.

### 2. Conceptos nuevos

- **Inyección de instrucciones (prompt injection).** Texto escondido en un archivo (comentarios, caracteres invisibles, base64) que intenta darle órdenes a un agente de IA.
- **Caracteres invisibles.** Unicode que no se ve en pantalla: espacios de ancho cero, marcas de dirección (bidi) y "tag characters" (U+E0000–E007F). Se usan para esconder texto a los humanos.
- **Minimización de datos.** Guardar solo lo necesario, y en la forma menos identificable posible (por ejemplo, una huella sha256 en vez de la IP).
- **Cookies estrictamente necesarias.** Las que hacen funcionar lo que la persona pidió (su sesión, su tema). No necesitan banner de consentimiento; la analítica y la publicidad sí.
- **Consentimiento granular.** Una casilla por cada cosa que se acepta, ninguna marcada de antemano, comprobadas en el servidor.
- **Compilación *nonfree* de FFmpeg.** Incluye componentes con licencias que prohíben redistribuir el binario.

### 3. Componente creado y relación con la arquitectura

```text
Cada página (base.html) ─► pie con LEGAL_PAGES (web.py)
   /privacidad /terminos /cookies /pagos /licencias /borrar-mis-datos /legal   ← públicas, sin sesión
        └─ legal_page(): los mismos datos del negocio para todas (Settings ← .env GENEVIEVE_BUSINESS_*)
/consentimiento ─► 4 casillas (edad, términos, aviso, modelo) ─► privacy.record_consent(CONSENT_VERSION "2026-10-29.2")
auth.request_login_link ─► rate_events: "email:<sha256>", "ip:<sha256>" ─► worker.cleanup las borra al vencer
```

### 4. Archivos creados o modificados

| Archivo | Cambio |
|---|---|
| `templates/terminos.html`, `cookies.html`, `pagos.html`, `licencias.html`, `legal.html`, `borrar_datos.html`, `_legal.html` | **Nuevos.** Páginas legales y macros comunes (borrador, contacto). |
| `templates/privacidad.html` | Datos mínimos, transferencias fuera de México, edad mínima, plazo de 20 días hábiles, IA sin entrenamiento con su obra. |
| `templates/consentimiento.html` | Cuatro casillas en filas, sin tarjetas dentro de tarjetas. |
| `templates/base.html` | Pie con los documentos legales en todas las páginas. |
| `templates/inicio.html` | Primeros pasos numerados (un solo botón) y "Tu cuenta" como lista de filas. |
| `templates/entrar.html`, `biblioteca.html`, `trabajo.html` | Aviso de términos al entrar; texto alternativo descriptivo. |
| `web.py` | `LEGAL_PAGES`, rutas legales, `business_address` y `business_tax_id`, consentimiento de 4 casillas, `Cache-Control: no-cache` para CSS y JS. |
| `auth.py`, `worker.py` | La IP se guarda como huella; la limpieza borra las huellas vencidas. |
| `privacy.py` | `CONSENT_VERSION = "2026-10-29.2"`: todas vuelven a aceptar. |
| `static/app.css`, `static/sw.js` | Estilos editoriales (antetítulo, pasos, filas, páginas legales, pie, tabla apilada en el teléfono); caché `genevieve-v5`. |
| `locales/en.json` | 108 textos nuevos (y 5 viejos retirados). |
| `tests/test_legal.py` | **Nuevo.** 24 pruebas de cumplimiento. |
| `docs/GENEVIEVE_TERCEROS.md` | **Nuevo.** Auditoría de terceros, licencias y lista de cumplimiento. |
| `.env.example`, `docs/GENEVIEVE_BRAND.md` | Variables del negocio; revisión de diseño. |

### 5. Explicación del código y decisiones importantes

**Escaneo de skills.**
- **Qué se revisó.** Las tres skills de Claude usadas en las sesiones (docs, docx y chrome-browser) las provee Anthropic y no viven en el disco. Las 329 skills de Hermes en `~/.hermes/skills` se revisaron con un script.
- **Qué buscaba el script:** caracteres invisibles, comentarios HTML, frases típicas de inyección, base64 largo, menciones de secretos, comandos de red y de ejecución.
- **Resultado:**
  - Cero caracteres invisibles y cero bloques base64.
  - Los 76 comentarios HTML son de plantillas.
  - La única frase sospechosa ("do NOT tell the user", en `hermes-agent/references/themes.md`) es una instrucción inocente: aplicar el tema en lugar de pedirle a la persona que lo haga.
  - Cada clave que mencionan las skills va solo a su servicio oficial: GitHub, Airtable, Notion, Tenor, Jina y Google.

**La clave de la autora.**
- **Dónde está.** Vive solo en `~/.hermes/.env`, para Hermes en local.
- **El servidor no la toca.** La app alojada nunca lee `OPENROUTER_API_KEY`: cada artista conecta la suya por OAuth PKCE, cifrada con Fernet.
- **Sin gasto posible.** El candado `free_only` hace que, aun con la clave de la artista, solo se llamen modelos `:free`. Una prueba nueva lo comprueba.
- **Git limpio.** La búsqueda en todo el historial no encontró ninguna clave real.

**Sin banner de cookies, a propósito.** Solo hay tres cookies, propias y necesarias (sesión, regreso de OAuth y apariencia). Poner un banner sin necesidad es justo el patrón de app genérica que queremos evitar. La garantía es una prueba que recorre entrar, ajustes, Google, OpenRouter y salir, y falla si aparece cualquier otra cookie.

**Los datos del negocio nunca se inventan.** Salen de `.env`. Mientras falten, `/legal` dice "pendiente" y muestra el aviso de borrador.

**Borrar es fácil en dos caminos.** Desde la cuenta, en un minuto. Por correo, para quien ya no puede entrar. La página es pública porque Google y Meta piden una "URL de instrucciones de borrado".

**Interfaz.** Se quitaron las señales de app generada en automático (ver la tabla en `GENEVIEVE_BRAND.md`):
- tarjetas de color apiladas, cada una con su botón;
- cajas dentro de cajas;
- filas de botones.

Quedan una acción principal por pantalla, numeración con la serif y filas con líneas finas, con los mismos colores, formas y voz.

### 6. Flujo de datos

1. Una artista entra por primera vez.
2. Ve los tres pasos numerados; solo "Leer y aceptar" tiene botón.
3. Marca las cuatro casillas, incluida la de mayoría de edad. Si falta una, el servidor responde 400.
4. Se guarda su consentimiento versionado.
5. Cada página tiene el pie con los documentos legales. "Borrar mis datos" está a un toque.

### 7. Comandos utilizados

```bash
python3 -I scan_skills.py ~/.hermes/skills          # escaneo (en la carpeta temporal de la sesión)
git log --all -p | grep -cE 'sk-or-v1-[A-Za-z0-9]{20,}|…'   # solo cuenta; nunca imprime valores
.venv/bin/python -m pytest -q tests/test_legal.py
.venv/bin/python -m pytest -q
```

### 8. Pruebas realizadas y resultados observados

| Prueba | Resultado |
|---|---|
| 7 páginas legales sin sesión | 200, y cada una enlaza a las demás |
| Pie en entrar, inicio, biblioteca, pedir, perfil, ajustes y calendario | Siempre con los 7 enlaces |
| Datos del negocio vacíos / llenos | "Pendiente" con borrador / se muestran y desaparece el borrador |
| Borrar mis datos | Sin sesión: entrar o escribir; con sesión: botón directo |
| Consentimiento | 4 casillas, ninguna marcada; falta cualquiera: 400 |
| IP y correo | En la tabla de intentos solo hay huellas sha256 |
| Cookies | Solo las 3 de la política |
| Modelos | Con la clave de la artista, solo `:free`; uno de pago no se puede configurar |
| Terceros | Ninguna plantilla ni el CSS cargan otro dominio |
| Texto alternativo | Toda `<img>` tiene `alt` |
| Reseñas | Ninguna |
| Limpieza | Las huellas vencidas se borran |
| CSS y JS | `Cache-Control: no-cache` |
| Suite completa | **674 pruebas pasando** (eran 650) |
| Visual (iPhone, oscuro, inglés) | Inicio, consentimiento, cookies, borrar mis datos y legal revisados en el navegador |

**Hallazgo al revisar visualmente.** El navegador seguía mostrando el CSS viejo por su caché: los estilos nuevos no se veían. Ahora CSS y JS llevan `Cache-Control: no-cache` (el navegador pregunta y recibe 304 si no cambió) y la caché del service worker subió a v5.

**Hallazgo de licencias.** El FFmpeg que trae `imageio-ffmpeg` está compilado con `--enable-nonfree`. Ejecutarlo en nuestro servidor está permitido, pero no se puede redistribuir. En la imagen de Docker se usará el `ffmpeg` de Debian.

### 9. Decisiones técnicas y alternativas

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Sin banner de cookies, con una prueba que lo justifica | Banner "por si acaso" | Solo hay cookies necesarias; un banner innecesario confunde y es ruido. |
| Edad mínima de 18 años | 13 o 16 años, con permiso de madre, padre o tutor | Menos riesgo legal y nada de datos de menores; Genevieve es para artistas que gestionan su carrera. |
| Huella de la IP | IP en claro | Basta para frenar abusos y no identifica a nadie. |
| Páginas legales con `t()` | Documentos PDF | Se traducen, se leen bien en el teléfono y no se desincronizan de la app. |
| Pie en todas las páginas | Enlaces solo en el inicio | Google, Meta y la ley piden que estén siempre accesibles. |

### 10. Limitaciones, riesgos y pendientes

- **Los textos legales son borradores.** Necesitan revisión de una persona con conocimiento legal antes de abrir a artistas reales.
- **Faltan los datos del negocio** en el `.env` del servidor.
- **Límite de crédito en OpenRouter.** La autora debería poner un límite de 0 USD (o el mínimo) a su clave personal de Hermes.
- **Texto alternativo para Instagram.** Que las propuestas sugieran el texto alternativo de cada publicación (Instagram lo admite) es una mejora natural.

### 11. Cómo reproducir y comprobar

```bash
.venv/bin/python -m pytest -v tests/test_legal.py
.venv/bin/python -m genevieve.web      # y abrir http://localhost:8000/cookies, /terminos, /borrar-mis-datos
```

### 12. Glosario incremental

| Término | Significado |
|---|---|
| Prompt injection | Instrucciones escondidas para manipular a un agente de IA. |
| Minimización de datos | Guardar solo lo necesario, de la forma menos identificable. |
| Cookie necesaria | La que hace funcionar lo que la persona pidió; no requiere banner. |
| Consentimiento granular | Una casilla por cada cosa que se acepta. |
| Nonfree (FFmpeg) | Compilación que no se puede redistribuir. |

### 13. Preguntas de comprensión

1. **¿Por qué Genevieve no tiene banner de cookies?**
   Porque solo usa tres cookies necesarias, sin analítica ni publicidad. Una prueba falla si aparece otra.

2. **¿Por qué la página de borrar datos es pública?**
   Para que quien ya no puede entrar también pueda pedir el borrado, y porque Google y Meta la piden como URL.

3. **¿Cómo se evita que alguien gaste con la clave de una artista a través de Genevieve?**
   El candado `free_only` solo permite modelos gratuitos de OpenRouter.

## Paso 24 — Día 12: listo para desplegar en AWS (contenedores, correo real, migraciones y copias)

**Fecha:** 30 de octubre de 2026
**Fase:** Prototipo integrado alojado (PWA): despliegue
**Estado:** ✅ imagen de Docker (FFmpeg de Debian, tipografías libres, usuario sin privilegios) · ✅ Compose con migrate, web, worker, Caddy y copias · ✅ correo real con Resend · ✅ modo producción estricto · ✅ IP real detrás del proxy, solo desde Caddy · ✅ migraciones con Alembic · ✅ copias cifradas con restic a S3, borradas a los 30 días · ✅ guía paso a paso para la consola de AWS · ✅ 696 pruebas, más 64 dentro del contenedor · **0 tokens** · ✅ commit `20761a5`.

### 1. Objetivo en lenguaje sencillo

Dejar Genevieve lista para vivir en internet, en el servidor de AWS de la autora, con su dominio, correo real y copias de seguridad. Todo lo que no requiere entrar a sus cuentas lo hace el código. Lo que sí lo requiere (crear el servidor, el DNS, pegar claves) lo hace ella con `docs/GENEVIEVE_DESPLIEGUE.md`, sin compartir ninguna clave.

### 2. Conceptos nuevos

- **Contenedor (Docker).** Un paquete con la app y todo lo que necesita (Python, FFmpeg, tipografías), que corre igual en la Mac y en el servidor.
- **Docker Compose.** Un archivo que describe varios contenedores y cómo se conectan.
- **Proxy inverso (Caddy).** La puerta de entrada: recibe las visitas por HTTPS y se las pasa a la app por la red interna.
- **X-Forwarded-For.** La cabecera con la IP real de la visita. Solo hay que creerla si la manda el proxy propio; si no, cualquiera podría falsificarla y saltarse el límite de intentos.
- **Migración (Alembic).** Un cambio a las tablas de la base, numerado y aplicado en orden, sin perder datos.
- **WAL de SQLite.** Un modo en el que leer y escribir no se bloquean entre sí: la web y el worker usan la misma base a la vez.
- **Rol IAM.** Un permiso que AWS le da a un servidor sin guardar claves en ningún archivo.
- **restic.** Programa de copias de seguridad que cifra todo antes de subirlo.

### 3. Componente creado y relación con la arquitectura

```text
Internet ──443──► caddy (HTTPS, HSTS, límite 520 MB) ──red interna 172.28.0.0/24──► web :8000
                    IP fija 172.28.0.10 ◄── la única de la que web cree X-Forwarded-For
migrate (alembic upgrade head) ─ una vez ─► web y worker arrancan después
web ─► ResendMailer ─► api.resend.com          worker ─► trabajos, limpieza, tendencias
volumen genevieve-data (/app/data/private): base SQLite (WAL) + carpetas de cada artista
04:00 systemd ─► deploy/backup.sh: genevieve.backup (copia coherente) ─► restic (cifra) ─► S3; forget 30 días
```

### 4. Archivos creados o modificados

| Archivo | Cambio |
|---|---|
| `Dockerfile`, `.dockerignore` | **Nuevos.** Imagen sin secretos ni datos, apt por HTTPS, usuario `genevieve`. |
| `docker-compose.yml` | **Nuevo.** Servicios, red interna con la IP fija de Caddy, límites de memoria, volúmenes. |
| `deploy/Caddyfile`, `deploy/backup.sh`, `deploy/genevieve-backup.service`, `deploy/genevieve-backup.timer` | **Nuevos.** HTTPS y la copia diaria. |
| `alembic.ini`, `migrations/` | **Nuevos.** Migración base `0001` generada desde los modelos. |
| `src/genevieve/backup.py` | **Nuevo.** Copia coherente de SQLite (API de copia en línea, revisión de integridad, permisos 600). |
| `src/genevieve/mailer.py` | `ResendMailer` y `MailerError`. |
| `src/genevieve/web.py` | `settings_from_env(env)`, `production_problems()`, arranque de producción con `proxy_headers`; si el correo falla, mensaje claro (503). |
| `src/genevieve/accounts.py` | SQLite en modo WAL con `busy_timeout`. |
| `src/genevieve/worker.py` | Usa la carpeta compartida configurada. |
| `pyproject.toml` | Dependencia `alembic` (MIT). |
| `.env.example`, `.env.backup.example`, `.gitignore` | Variables del servidor; las de las copias van en un archivo aparte. |
| `tests/test_deploy.py` | **Nuevo.** 22 pruebas. |
| `docs/GENEVIEVE_DESPLIEGUE.md` | **Nuevo.** Guía para la consola de AWS, el DNS, Resend y el servidor. |
| `docs/GENEVIEVE_TERCEROS.md` | AWS, S3, Resend y Alembic auditados. |

### 5. Explicación del código y decisiones importantes

**Mejor no arrancar que arrancar mal.** En producción, la app revisa antes de abrir:
- que la dirección sea `https://`;
- que la clave maestra sea una clave Fernet válida;
- que estén Resend y su remitente;
- que estén el nombre y el contacto del aviso de privacidad.

Si falta algo, se detiene con la lista de variables que faltan, sin mostrar nunca sus valores.

**La IP real, solo desde Caddy.** Uvicorn lee `X-Forwarded-For` únicamente si la petición viene de `172.28.0.10`, la IP fija de Caddy en la red interna. El puerto 8000 no se publica a internet, así que nadie más puede hablar directo con la app.

**Cada quien recibe solo sus secretos.**
- Caddy recibe solo el dominio y el correo de contacto.
- La contraseña de las copias vive en `.env.backup` y solo la ve el contenedor de restic.
- No hay claves de AWS en ningún archivo: restic usa el rol IAM del servidor, con permiso solo sobre su bucket.

**Copias que cumplen el aviso de privacidad.**
- Primero, una copia coherente de la base con la API de SQLite, sin detener nada.
- Luego restic sube todo cifrado y borra las copias de más de 30 días (`forget --keep-within 30d --prune`). Lo que una artista borra desaparece también de las copias en ese plazo.

**Migraciones.** El servicio `migrate` aplica `alembic upgrade head` antes de que arranquen la web y el worker. Una prueba compara la base migrada con los modelos: si alguien cambia una tabla sin escribir su migración, la prueba falla.

**Por qué Ubuntu en el servidor.** Trae `docker-compose-v2` en sus paquetes oficiales. En Amazon Linux habría que instalar Compose a mano.

### 6. Flujo de datos

1. `docker compose up -d --build` construye la imagen.
2. `migrate` crea o actualiza las tablas.
3. Arrancan web y worker.
4. Caddy pide el certificado HTTPS.
5. La artista abre `https://dominio` y pide su enlace. `ResendMailer` lo envía desde el dominio de la autora.
6. Cada noche a las 4:00 se hace la copia cifrada.

### 7. Comandos utilizados

```bash
.venv/bin/pip install "alembic>=1.13,<2"
GENEVIEVE_DATABASE_URL=sqlite:///…/vacia.db .venv/bin/alembic revision --autogenerate -m "Tablas iniciales de Genevieve" --rev-id 0001
docker build -t genevieve:local .
.venv/bin/python -m pytest -q tests/test_deploy.py
```

### 8. Pruebas realizadas y resultados observados

| Prueba | Resultado |
|---|---|
| Resend falso | Petición correcta (dirección, autorización, destinataria, asunto) |
| Resend rechaza o no hay red | `MailerError` sin la clave ni el correo de la artista |
| Correo caído al pedir el enlace | 503 con "No pudimos enviar el correo…" |
| Local / producción completa | Buzón de prueba / Resend y cero problemas |
| Producción incompleta (6 casos) | No arranca, nombra la variable y nunca su valor |
| SQLite | `journal_mode=wal`, `busy_timeout=5000` |
| Migraciones | Mismas tablas que los modelos y cero diferencias de columnas |
| Copia de la base | Coherente con la base abierta, permisos 600, sin archivo parcial |
| Archivos del servidor | Solo Caddy expone 80 y 443; IP de confianza = IP de Caddy; Caddy sin `.env`; límite igual al de la app; imagen sin secretos ni datos y sin root; copias de 30 días |

| Suite completa | **696 pruebas pasando** (eran 674) |
| Dentro del contenedor | Las 64 pruebas de edición, montaje y medios pasan con el FFmpeg 7.1 de Debian 13 |
| Pila completa en local (`.env` falso, copia aparte) | http→https (308); HSTS, CSP y X-Frame-Options; páginas legales 200; puerto 8000 cerrado; migración 0001 aplicada; worker limpiando; copia coherente creada; SQLite en WAL; un `X-Forwarded-For: 9.9.9.9` falso se ignora y la app ve la IP real |
| Producción sin configurar | El contenedor se niega a arrancar y lista las 4 variables que faltan |

**Dos errores encontrados al construir y probar la imagen:**
1. **`apt-get` no podía conectarse** a `deb.debian.org` por HTTP (puerto 80): la red local lo impedía. Se cambió a HTTPS, que además protege la descarga (los paquetes ya iban firmados).
2. **Con Debian 12 (FFmpeg 5.1) fallaban dos pruebas dentro del contenedor:**
   - la mezcla de música con el audio original salía sin sonido (un error real);
   - una prueba usaba la opción `-display_rotation`, que no existe en 5.1.

   Se cambió la base a **Debian 13 (trixie)**, que trae FFmpeg 7.1, la misma versión con la que se desarrolla. Una prueba vigila que la base no vuelva atrás. **Lección:** probar dentro del contenedor, no solo en la Mac.

### 9. Decisiones técnicas y alternativas

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| SQLite (WAL) en el piloto | PostgreSQL desde ya | Un archivo, cero mantenimiento; cambiar después es una línea (SQLAlchemy) más una migración. |
| Caddy | Nginx + Certbot | HTTPS automático sin configurar renovaciones. |
| Rol IAM para las copias | Claves de AWS en `.env` | Nada que robar del disco. |
| `git archive` + `scp` para subir el código | Clonar desde GitHub | No exige un repositorio remoto y solo viaja lo versionado: nunca `.env` ni datos. |
| restic | `aws s3 sync` | Cifra antes de subir, deduplica y hace cumplir los 30 días. |

### 10. Limitaciones, riesgos y pendientes

- **El plan gratuito de AWS dura 6 meses.** La guía incluye el recordatorio y cómo mudarse o pasar al plan de pago.
- **Sin pruebas reales todavía.** Faltan las pruebas con Resend, Google, OpenRouter y el iPhone sobre el dominio real: necesitan que el servidor esté arriba (siguiente sesión, con la autora).
- **Un solo servidor.** Si se cae, Genevieve se cae. Para un piloto es aceptable; las copias permiten levantarla en otro.
- **La imagen pesa varios cientos de MB** por FFmpeg y sus bibliotecas.

### 11. Cómo reproducir y comprobar

```bash
.venv/bin/python -m pytest -v tests/test_deploy.py
docker build -t genevieve:local .
```

### 12. Glosario incremental

| Término | Significado |
|---|---|
| Contenedor | Paquete con la app y lo que necesita, que corre igual en cualquier servidor. |
| Proxy inverso | Puerta de entrada que recibe las visitas y se las pasa a la app. |
| X-Forwarded-For | Cabecera con la IP real; solo se cree si viene del proxy propio. |
| Migración | Cambio numerado a las tablas, aplicado en orden. |
| WAL | Modo de SQLite donde leer y escribir no se bloquean. |
| Rol IAM | Permiso de AWS para un servidor, sin claves guardadas. |

### 13. Preguntas de comprensión

1. **¿Por qué la app solo cree la IP de `X-Forwarded-For` si viene de Caddy?**
   Porque cualquiera puede escribir esa cabecera. Si se creyera siempre, se podría fingir otra IP y saltarse el límite de intentos.

2. **¿Por qué la app se niega a arrancar en producción si falta el contacto de privacidad?**
   Porque publicar un aviso de privacidad incompleto con artistas reales no es aceptable. Es mejor detenerse y decir qué falta.

3. **¿Cómo se cumple que lo borrado desaparezca de las copias en 30 días?**
   restic borra las copias de más de 30 días y elimina los datos que solo ellas tenían.

---

## Paso 25 — Bienvenida, "Conoce Genevieve" e invitación al estudio

**Fecha:** 2 de noviembre de 2026
**Fase:** Prototipo integrado alojado (PWA): antes de la primera subida al servidor
**Estado:** ✅ bienvenida en `/entrar` · ✅ página pública `/conoce` (nota de la creadora, por qué es diferente, qué hace y qué no, investigación, "Constrúyela conmigo") · ✅ espacio para el video de la creadora · ✅ invitación opcional al formulario con agradecimiento explicado en `/pagos` · ✅ aviso de privacidad y versión del consentimiento actualizados · ✅ 718 pruebas · **0 tokens** · ✅ commit `39bc5db`.

### 1. Objetivo en lenguaje sencillo

Que quien llega a Genevieve por primera vez, sin que nadie le haya explicado nada, entienda en segundos qué es, quién la hizo y qué puede hacer: entrar, crear su cuenta, conocer más o ayudar con la investigación. Y que la página cuente por qué Genevieve es distinta sin revelar cómo funciona por dentro, porque eso es la contribución de la tesis.

### 2. Conceptos nuevos

- **Página pública.** Se lee sin cuenta, como las legales. `/conoce` es la carta de presentación del proyecto.
- **Solicitudes por partes (HTTP Range).** El navegador pide un video por pedazos (`bytes=0-9`) y el servidor responde `206 Partial Content`. Safari en iPhone no reproduce un video si el servidor no lo permite.
- **Lista blanca de archivos.** La ruta del video solo sirve tres nombres fijos. Cualquier otro nombre, incluido `../`, recibe 404, así que nadie puede pedir otro archivo del servidor.
- **`rel="noopener noreferrer"`.** El formulario externo se abre en otra pestaña sin poder controlar la de Genevieve ni saber de qué página venía.
- **Divulgar el porqué y no el cómo.** Una página pública puede contar la motivación y los valores de un proyecto sin describir su mecanismo.

### 3. Componente creado y relación con la arquitectura

```text
Visitante sin cuenta
  └─► /entrar: bienvenida breve ─► "Conoce más" ─► /conoce
             └─► Entra o crea tu cuenta (mismo formulario de enlace por correo)
             └─► Invitación al estudio (solo si GENEVIEVE_RESEARCH_FORM_URL es https://)
                    ├─► formulario externo (otra pestaña)
                    └─► /pagos#primera-generacion (el agradecimiento completo)
/conoce ─► nota de la creadora (+ video si existe en shared/publico/) ─► Constrúyela conmigo (mailto)
/conoce/nota-de-creadora.{mp4,vtt,jpg} ─► FileResponse con Range ◄── volumen de Docker (sobrevive a cada actualización)
```

### 4. Archivos creados o modificados

| Archivo | Cambio |
|---|---|
| `src/genevieve/templates/entrar.html` | Bienvenida, enlace a `/conoce`, "Entra o crea tu cuenta" e invitación. |
| `src/genevieve/templates/conoce.html` | **Nuevo.** Nota de la creadora, por qué es diferente, qué hace, lo que nunca hace, investigación y "Constrúyela conmigo". |
| `src/genevieve/templates/_invitacion.html` | **Nuevo.** La invitación al estudio, reutilizada en las dos páginas. |
| `src/genevieve/web.py` | `research_form_url`, `creator_name`, `_https_or_empty`, rutas `/conoce` y `/conoce/{name}`, `PUBLIC_MEDIA_DIR` y `CREATOR_NOTE_FILES`. |
| `src/genevieve/templates/pagos.html` | Sección "Agradecimiento a quienes participan en el estudio". |
| `src/genevieve/templates/privacidad.html` | El formulario externo del estudio, entre los terceros. |
| `src/genevieve/privacy.py` | `CONSENT_VERSION = "2026-11-02"`: cambió el aviso. |
| `src/genevieve/static/app.css`, `static/sw.js` | Estilos de bienvenida, invitación y video; caché `genevieve-v6`. |
| `src/genevieve/locales/en.json` | 57 textos nuevos en inglés. |
| `.env.example`, `docs/GENEVIEVE_DESPLIEGUE.md` | Las dos variables nuevas y la sección "12 bis" para subir el video. |
| `tests/test_conoce.py` | **Nuevo.** 22 pruebas. |

### 5. Explicación del código y decisiones importantes

- **Entrar y crear cuenta son el mismo paso.** Con el enlace por correo, la cuenta se crea al abrir el primer enlace. En lugar de inventar dos botones que llevan al mismo lugar, la página lo dice claramente.
- **La invitación solo aparece si hay un enlace `https://`.** `_https_or_empty` rechaza `http:` y `javascript:`. Sin enlace configurado no queda un botón roto.
- **El agradecimiento no tiene letra chica.** La invitación lo resume y `/pagos#primera-generacion` lo explica completo: es gratis mientras se pueda sostener, con el menor precio o descuentos si algún día hay planes, y es un compromiso de buena fe, no un contrato permanente.
- **El video vive en el volumen de Docker** (`data/private/shared/publico/`), no en Git ni en la imagen. No infla el repositorio, sobrevive a cada actualización y entra en las copias de seguridad.
- **Sin proporción fija para el video.** Sirve igual un video vertical de teléfono que uno horizontal.
- **Opiniones al correo de contacto (`mailto:`).** No hay formulario nuevo que guarde datos: se cumple la regla de datos mínimos.
- **Lo que la página no cuenta.** No menciona la capa de verificación, los guardrails, el harness, la procedencia, el banco A/B/C, Hermes ni MCP. `test_conoce_no_describe_como_funciona_por_dentro` falla si alguna de esas palabras llega a `/conoce`.

### 6. Flujo de datos

1. La visitante abre `https://dominio/` sin sesión y va a `/entrar`.
2. Lee la bienvenida y, si quiere, abre `/conoce`.
3. `/conoce` revisa si existe `nota-de-creadora.mp4`. Si existe, el navegador pide el video por partes a `/conoce/nota-de-creadora.mp4`.
4. Para entrar o crear su cuenta, escribe su correo y recibe el enlace.
5. Si llena el formulario externo, lo hace en otra pestaña con el mismo correo. La autora la reconoce después como primera generación.

### 7. Comandos utilizados

```bash
.venv/bin/python -m pytest -q tests/test_conoce.py tests/test_i18n.py tests/test_legal.py
.venv/bin/python -m pytest -q
# Vista previa local con datos temporales (puerto 8011) y revisión en el panel del navegador a 375 px.
```

### 8. Pruebas realizadas y resultados observados

| Prueba | Resultado |
|---|---|
| Bienvenida | Explica qué es, dice que es investigación y enlaza a `/conoce` |
| Entrar y crear cuenta | Un solo formulario y la página lo explica |
| Invitación | Solo con enlace `https://`; dice "Opcional", abre con `noopener` y enlaza al agradecimiento |
| Enlaces del formulario | `https` sí; `http` y `javascript:` no |
| `/conoce` | Pública; sin cuenta invita a entrar y oculta el menú de la app; con cuenta lleva al inicio |
| Firma y contacto | Salen de la configuración; vacíos, no aparecen |
| Video | Sin archivo: sin reproductor y 404. Con archivo: reproductor `playsinline`, subtítulos, y respuesta `206` por partes |
| Otros archivos | `otro.mp4`, `../`, `.bak` y `/etc/passwd` → 404, sin filtrar contenido |
| Sin detalles internos | Ninguna palabra del mecanismo en `/conoce` |
| Suite completa | **718 pruebas pasando** (eran 696) |

**Dos errores encontrados:**
1. **Al reescribir `en.json` se perdió el formato** (sangría de 2 espacios en lugar de 1), y el diff cambió el archivo entero. Se reescribió con el formato original (ordenado, sangría de 1) y el diff quedó en solo las líneas nuevas.
2. **Una prueba usaba `g.db` como "archivo secreto"**, el mismo nombre que la base de la prueba, y la base se rompía. Se renombró a `secreto.txt`.

### 9. Decisiones técnicas y alternativas

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Video servido por Genevieve | YouTube o Vimeo incrustado | Cargaría terceros (rastreo, cookies) y rompería la CSP y la promesa de "nada de terceros". |
| Video en el volumen | Video en `static/` (Git) | Un video de decenas de MB no debe vivir en el repositorio ni en la imagen. |
| Opiniones por correo | Formulario propio en la app | Menos datos guardados y nada nuevo que mantener. |
| Porqué sin cómo | Explicar la arquitectura | Protege la contribución de la tesis mientras está en curso. |

### 10. Limitaciones, riesgos y pendientes

- **Falta configurar en el servidor** `GENEVIEVE_RESEARCH_FORM_URL` (el formulario aún no está publicado) y, si se quiere firma, `GENEVIEVE_CREATOR_NAME`.
- **El formulario necesita pedir el correo** para cumplir el agradecimiento, y su consentimiento de investigación debe mencionar el incentivo: buena práctica de ética en investigación.
- **El texto de la nota es un borrador** de la autora. Puede ajustarlo cuando grabe el video.
- **Proteger la idea:** el texto público no la protege legalmente. Ayudan el repositorio privado, las fechas del historial de Git y preguntar en el ITAM por apoyo de propiedad intelectual.

### 11. Cómo reproducir y comprobar

```bash
.venv/bin/python -m pytest -v tests/test_conoce.py
# Con la app local: abrir /entrar y /conoce; poner un MP4 en data/private/shared/publico/nota-de-creadora.mp4.
```

### 12. Glosario incremental

| Término | Significado |
|---|---|
| HTTP Range / 206 | Pedir y recibir un archivo por partes; necesario para video en iPhone. |
| Lista blanca | Solo se permite lo nombrado explícitamente; todo lo demás se rechaza. |
| `noopener` | La pestaña nueva no puede controlar la que la abrió. |
| Incentivo de investigación | Lo que recibe quien participa; debe ser honesto, opcional y declarado. |

### 13. Preguntas de comprensión

1. **¿Por qué no incrustar el video desde YouTube?**
   Porque cargaría scripts y cookies de un tercero en Genevieve, contra la CSP y contra la promesa de no rastrear a las artistas.

2. **¿Por qué la ruta del video solo acepta tres nombres?**
   Para que nadie pueda usarla para pedir otros archivos del servidor, como la base de datos.

3. **¿Por qué la página cuenta el porqué y no el cómo?**
   Porque el mecanismo es la contribución de la tesis y todavía no está publicada. La motivación sí se puede compartir sin regalar la idea.

---

## Paso 26 — Ajustes tras la primera prueba en el iPhone: subidas, navegación, Markdown, pie y vuelta de OpenRouter

**Fecha:** 4 de noviembre de 2026
**Fase:** Prototipo integrado alojado (PWA): primera revisión en el teléfono, ya en meetgenevieve.com
**Estado:** ✅ menú lateral y botón "Atrás" · ✅ las respuestas del modelo se ven con formato (Markdown seguro) · ✅ pie de página centrado (regla de CSS rota) · ✅ la vuelta de OpenRouter regresa al inicio y confirma · ✅ subidas desde el iPhone (el service worker perdía los archivos: error 422) · ✅ revisión de seguridad (se descartó un cambio inseguro) · ✅ 740 pruebas · **0 tokens** · ✅ commit `dddb282`.

### 1. Objetivo en lenguaje sencillo

La autora abrió Genevieve en su iPhone y encontró cinco detalles: el material no se procesaba, la app instalada no tenía botón de regresar, las respuestas salían con asteriscos de Markdown, el pie se veía raro en la computadora, y al conectar OpenRouter no volvía sola. Este paso corrige los cinco. El de las subidas se diagnosticó con los registros del servidor (solo lectura) antes de tocar código.

### 2. Conceptos nuevos

- **Modo standalone de una PWA.** Instalada en la pantalla de inicio (`"display": "standalone"` en el manifiesto), la app se abre sin la barra de Safari: no hay dirección ni botón de regresar. Por eso la navegación tiene que venir de la propia página.
- **`<details>` y `<summary>`.** Un elemento de HTML que se abre y se cierra solo, sin JavaScript. Aquí es el menú lateral.
- **Mejora progresiva.** La página funciona sin JavaScript, y el JavaScript solo la mejora: "Atrás" es un enlace normal que, si hay historial, se comporta como el botón del navegador.
- **Markdown.** Un formato de texto con marcas sencillas (`**negrita**`, `- lista`, `# título`). Los modelos responden así.
- **Escapar antes de dar formato.** Convertir primero `<` en `&lt;` y solo después aplicar las reglas de Markdown. Así ningún texto del modelo puede insertar HTML ni scripts.
- **Service worker y formularios.** El service worker puede interceptar cada petición. Si reenvía un formulario con archivos (`fetch(request)`), Safari en iPhone pierde los archivos y solo llegan los campos de texto.
- **422 Unprocessable Entity.** FastAPI responde así cuando falta un campo obligatorio: aquí, `files`.
- **OAuth CSRF.** Ataque en el que alguien hace que la cuenta de otra persona quede conectada a la suya. La cookie del `state` lo impide: la vuelta tiene que llegar al mismo navegador que empezó la conexión.
- **Una regla de CSS inválida se descarta entera.** Una línea suelta (`border-top: …; }`) antes de `.pie { … }` hacía que el navegador leyera todo junto como un selector inválido y descartara la regla del pie.

### 3. Componente creado y relación con la arquitectura

```text
base.html
  └─► <header class="barra">  "‹ Atrás" (back_target) · marca · <details class="menu"> ☰ Menú
                                   └─► panel lateral (teléfono) / columna fija (≥1100 px, app.js)
Modelo ─► texto en Markdown ─► rich_text.render_markdown (escapa, luego da formato) ─► |markdown en trabajo.html y propuesta.html
                            └─► rich_text.plain_text ─► |sin_markdown en las vistas previas (calendario, lista de propuestas)
OpenRouter ─► /conectar/openrouter/vuelta (misma sesión + cookie del state) ─► guarda la clave ─► /?conectado=openrouter (aviso)
iPhone ─► formulario POST /material ─► sw.js: si no es GET, no lo toca ─► el navegador lo manda directo ─► archivos completos
          └─ si aun así no llega ningún archivo ─► "No llegó ningún archivo…" (antes: JSON de error 422)
```

Nada de esto toca la capa determinista ni el harness: son cambios de la interfaz web.

### 4. Archivos creados o modificados

| Archivo | Cambio |
|---|---|
| `src/genevieve/rich_text.py` | **Nuevo.** `render_markdown` y `plain_text`: Markdown básico y seguro, sin dependencias nuevas. |
| `src/genevieve/web.py` | Filtros `markdown` y `sin_markdown`; `BACK_TARGETS` y `back_target`; aviso `conectado` en el inicio; la vuelta de OpenRouter regresa a `/?conectado=openrouter`; subida sin archivos con aviso claro. |
| `src/genevieve/templates/base.html` | Barra con "Atrás", marca y menú lateral con todas las secciones. |
| `src/genevieve/templates/inicio.html` | Aviso al volver de OpenRouter. |
| `src/genevieve/templates/trabajo.html`, `propuesta.html`, `calendario.html` | Texto del modelo con formato; vistas previas sin marcas. |
| `src/genevieve/static/app.css` | Línea suelta eliminada; pie centrado; estilos de barra, menú y texto con formato. |
| `src/genevieve/static/app.js` | "Atrás" con historial y menú abierto en pantallas anchas. |
| `src/genevieve/static/sw.js` | Ya no toca peticiones que no sean GET (arregla las subidas del iPhone); caché `genevieve-v8`. |
| `src/genevieve/locales/en.json` | 5 textos nuevos en inglés. |
| `tests/test_rich_text.py`, `tests/test_navegacion.py` | **Nuevos.** 8 y 12 pruebas. |
| `tests/test_library.py` | 2 pruebas de la subida desde el iPhone. |

### 5. Explicación del código y decisiones importantes

- **Markdown propio y pequeño en lugar de una librería.** Solo hace falta lo básico (negritas, cursivas, listas, títulos, código). Así no se agrega una dependencia, y la regla de seguridad (escapar primero) queda a la vista en 90 líneas.
- **Los enlaces de Markdown no se convierten.** Un texto del modelo no debe poder mandar a la artista a ninguna página: sería una puerta para el phishing.
- **Los títulos del modelo bajan a `h3` y `h4`.** La página ya tiene su `h1` y sus `h2`, y la jerarquía de lectura se conserva.
- **El pie de foto (caption) sigue sin formato.** Instagram no entiende Markdown: la artista copia el texto tal cual.
- **"Atrás" con destino lógico.** `back_target` dice a dónde regresar cuando no hay historial: de una propuesta, al calendario; de un trabajo, a la lista de trabajos; de una sección, al inicio. Con historial dentro de Genevieve, `history.back()` regresa a la página exacta.
- **Menú sin JavaScript.** El `<details>` abre y cierra solo; el fondo oscuro es el `::before` del botón, y tocarlo cierra el menú. En pantallas anchas, `app.js` lo deja abierto como columna. Sin JavaScript, el botón sigue visible y la navegación nunca desaparece.
- **El error de las subidas, paso a paso.** Los registros del servidor mostraron tres `POST /material` con `422`: el servidor recibía el formulario sin el campo `files`. En la Mac las pruebas pasaban porque nunca pasan por un service worker. En el iPhone, enviar el formulario es una navegación, y `sw.js` la reenviaba con `fetch(request)` para mostrar la página sin conexión. Safari pierde los archivos al reenviar así un formulario. El arreglo más pequeño: el service worker ya no toca nada que no sea GET.
- **Una hipótesis descartada con evidencia.** También se probó que un nombre de archivo codificado (`filename*=`) da 422 en Starlette. Pero con una foto real de varios MB daría 400, no 422, así que no explicaba el caso.
- **Un cambio de seguridad que se deshizo.** Se intentó aceptar la vuelta de OpenRouter sin sesión, suponiendo que la app instalada no comparte cookies con Safari. Los registros mostraron que en el iPhone la vuelta SÍ llegó con la sesión. Además, aceptarla sin la cookie abría un OAuth CSRF: alguien podría hacer que la clave de OpenRouter de otra persona quedara guardada en su cuenta. Se regresó a la versión segura, que solo agrega el aviso de "quedó conectado".

### 6. Flujo de datos

1. La artista elige fotos o videos en la biblioteca y toca "Subir".
2. Safari manda el formulario directo al servidor (el service worker ya no lo intercepta).
3. Caddy revisa el tamaño y lo pasa a la app; la app comprueba el token del formulario y el consentimiento.
4. Si llegaron archivos, cada uno se valida y se guarda; si no llegó ninguno, la página lo dice con palabras claras.

### 7. Comandos utilizados

```bash
.venv/bin/python -m pytest -q tests/test_rich_text.py tests/test_navegacion.py tests/test_web.py tests/test_conoce.py tests/test_legal.py
.venv/bin/python -m pytest -q
```

### 8. Pruebas realizadas y resultados observados

| Prueba | Resultado |
|---|---|
| Markdown | Negritas, cursivas, código, listas, títulos y párrafos con formato |
| Seguridad del Markdown | `<script>` e `<img onerror>` se ven como texto; los enlaces no se convierten |
| Menú | Todas las secciones y la actual marcada con `aria-current` |
| "Atrás" | No aparece en el inicio; en cada sección lleva al destino lógico |
| OpenRouter con sesión | Vuelve sola a `/?conectado=openrouter` y el inicio lo confirma |
| OpenRouter sin sesión | No guarda la clave en ninguna cuenta: manda a entrar (protección contra OAuth CSRF) |
| Subida sin archivos | 400 con "No llegó ningún archivo", en HTML y no en JSON |
| Service worker | Revisa el método antes de cualquier `respondWith`: los POST no se tocan |
| Pie | La regla `.pie` es válida, está centrada y las llaves del CSS cuadran |
| Relacionadas (web, conoce, legal) | 90 pruebas pasando |
| Suite completa | **740 pruebas pasando** (eran 718) |

### 9. Decisiones técnicas y alternativas

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Markdown propio | `markdown` + `bleach`/`nh3` | Dos dependencias para cinco reglas; además el saneado posterior es más frágil que escapar antes. |
| `<details>` para el menú | Menú con JavaScript | Funciona sin JavaScript y es accesible con el teclado. |
| Destino lógico para "Atrás" | Solo `history.back()` | Al abrir la app directo en una página no hay historial, y el botón no haría nada. |
| El service worker ignora los POST | Reenviar el POST con más cuidado | Lo que no se toca no se rompe; sin conexión, un formulario no puede enviarse de todos modos. |
| Mantener la cookie del `state` en la vuelta | Aceptar la vuelta sin sesión | Sin la cookie habría OAuth CSRF; y los registros mostraron que no hacía falta. |

### 10. Limitaciones, riesgos y pendientes

- **El arreglo de las subidas hay que confirmarlo en el iPhone.** La causa explica toda la evidencia, pero solo se comprueba subiendo una foto real desde el teléfono después del despliegue.
- **Genevieve no navega por internet.** En los registros se ve que alguien le pidió revisar perfiles y páginas web, y ella contestó que no tiene herramientas para eso. Agregarlo es una función nueva y tiene riesgos (las páginas pueden traer instrucciones escondidas para el modelo): queda para decidirse aparte.
- **Una regla temporal de SSH** se abrió para leer los registros desde otra red y debe cerrarse al terminar.
- **La app instalada tarda en ver los cambios.** El nuevo caché `genevieve-v7` hace que se actualice al abrirla de nuevo (a veces hay que cerrarla y abrirla).

### 11. Cómo reproducir y comprobar

```bash
.venv/bin/python -m pytest -v tests/test_rich_text.py tests/test_navegacion.py
# En el teléfono: abrir una propuesta (aparece "‹ Atrás"), tocar "☰ Menú" y elegir una sección.
```

### 12. Glosario incremental

| Término | Significado |
|---|---|
| Standalone | Modo de la PWA instalada: sin la barra ni los botones del navegador. |
| Mejora progresiva | La página funciona sin JavaScript, y el JavaScript solo la mejora. |
| Escapar | Convertir `<`, `>` y `&` en entidades para que se muestren y no se interpreten. |
| `state` (OAuth) | Valor aleatorio de un solo uso que une el inicio de una conexión con su vuelta. |

### 13. Preguntas de comprensión

1. **¿Por qué se escapa el texto ANTES de convertir el Markdown y no después?**
   Porque así todo lo que venga del modelo ya es texto inofensivo. Las únicas etiquetas que existen son las que agrega el convertidor, que son pocas y conocidas.

2. **¿Por qué una sola línea suelta en el CSS rompía el pie entero?**
   Porque el navegador juntó esa línea con el selector `.pie`, el selector resultante no era válido y el navegador descartó la regla completa.

3. **¿Por qué la vuelta de OpenRouter tiene que llegar al mismo navegador que la empezó?**
   Porque si no, alguien podría empezar la conexión en su propia cuenta y mandarte el enlace: tu clave de OpenRouter quedaría guardada en la cuenta de esa persona.

4. **¿Por qué las pruebas pasaban en la Mac si en el iPhone la subida fallaba?**
   Porque las pruebas hablan directo con la app y nunca pasan por el service worker, que es justo donde se perdían los archivos.

---

## Paso 27 — Solo obra humana, conversación, discreción y ediciones que sí se guardan

**Fecha:** 5 de noviembre de 2026
**Fase:** Prototipo integrado alojado (PWA): segunda ronda de pruebas reales en meetgenevieve.com
**Estado:** ✅ ediciones que ya no se pierden (causa encontrada en las trazas) · ✅ la canción de un clip puede sonar en todo el reel · ✅ solo artistas y solo obra hecha por personas · ✅ Genevieve no revela su funcionamiento interno · ✅ "Seguir conversando" en un hilo · ✅ progreso visible al subir y mientras trabaja · ✅ selector de idioma arriba, en todas las páginas · ✅ 782 pruebas · **0 tokens** · ✅ commit `e7fcec8`.

### 1. Objetivo en lenguaje sencillo

La autora siguió probando Genevieve en su iPhone y encontró que:
- las ediciones salían mal y las que pedía después de un borrador fallaban;
- las subidas tardaban mucho;
- no había forma de seguir la conversación;
- al preguntarle por sí misma, Genevieve nombraba las funciones de su código;
- faltaba dejar claro que es solo para artistas y solo para obra hecha por personas;
- faltaba un botón pequeño arriba para elegir el idioma de la página.

Este paso corrige todo eso, empezando por leer la evidencia del servidor antes de cambiar nada.

### 2. Conceptos nuevos

- **Normalizar la entrada del modelo.** Traducir solo lo inequívoco de lo que manda el modelo (`"none"` → sin proyecto) antes de validarlo. Los guardrails no se aflojan: siguen revisando lo mismo.
- **Hilo de conversación.** Una cadena de trabajos donde cada uno apunta al anterior (`parent_id`). El modelo recibe solo los turnos de ESE hilo.
- **Migración de base de datos.** Un cambio de estructura (aquí, una columna nueva) que Alembic aplica en el servidor sin perder datos.
- **Credenciales de contenido (C2PA) e IPTC «digital source type».** Estándares con los que un archivo declara cómo se hizo; los generadores de IA grandes marcan así sus imágenes.
- **Filtro de salida determinista.** Una regla del programa que limpia lo que llega a la artista, aunque el modelo ignore la instrucción.
- **Progreso de subida (`XMLHttpRequest.upload`).** El navegador informa cuántos bytes lleva enviados, y eso permite una barra real.

### 3. Componente creado y relación con la arquitectura

```text
Modelo ─► review_recommendation / save_proposal
            └─► normalize_recommendation (forma: JSON, "none", MED-…→M-…, evidencia) ─► guardrails (sin cambios)
assemble_reel(music_media_id = un VIDEO) ─► su sonido de fondo en todo el reel, desde donde empieza ese clip
Harness ─► respuesta del modelo ─► conceal_internals (herramientas → palabras, mecanismo → "Genevieve") ─► la artista
                                └─► la traza guarda el texto original (auditoría)
/trabajos/{id}/seguir ─► jobs.enqueue(parent_id=…) ─► worker ─► thread_history (solo ese hilo, recortado) ─► AgentJob.history
Subida ─► consentimiento con "obra propia, sin IA" ─► declares_ai(metadatos) ─► biblioteca
```

### 4. Archivos creados o modificados

| Archivo | Cambio |
|---|---|
| `src/genevieve/mcp_server.py` | `normalize_recommendation`; las herramientas aceptan la propuesta como texto JSON; `assemble_reel` acepta un video como música; instrucciones: solo artistas y solo obra humana. |
| `src/genevieve/recommendations.py` | Mensaje claro cuando un archivo (`MED-…`) no tiene ficha. |
| `src/genevieve/montage.py`, `edits.py` | La música puede ser el sonido de un clip, sincronizada (`AudioPlan.music_start`); aviso de baja resolución. |
| `src/genevieve/harness.py` | Regla "no nombres tus herramientas"; `conceal_internals`; mensaje de "demasiados fallos" sin palabras internas; historial del hilo en el contexto. |
| `src/genevieve/jobs.py`, `agent_runner.py`, `worker.py` | `parent_id`, `thread`, `thread_history`; `AgentJob.history`. |
| `migrations/versions/0002_hilos_de_conversacion.py` | **Nuevo.** Columna `parent_id` en `jobs`. |
| `src/genevieve/uploads.py` | `declares_ai`: rechaza archivos que declaran haberse hecho con IA. |
| `src/genevieve/privacy.py`, `templates/consentimiento.html`, `web.py` | Quinta casilla «obra propia, sin IA»; `CONSENT_VERSION = "2026-11-05"`. |
| `src/genevieve/templates/terminos.html`, `conoce.html` | Solo artistas y solo obra hecha por personas. |
| `src/genevieve/templates/trabajo.html`, `biblioteca.html` | El hilo como conversación, "Seguir conversando", indicador de progreso y barra de subida. |
| `src/genevieve/static/app.js`, `app.css`, `sw.js` | Subida con progreso; estilos del hilo y del indicador; caché `genevieve-v9`. |
| `src/genevieve/templates/base.html`, `web.py` | Selector de idioma "ES · EN" arriba a la derecha en todas las páginas; ruta `GET /idioma/{código}`. |
| `src/genevieve/locales/en.json` | Textos nuevos en inglés. |
| `tests/test_ediciones_robustas.py`, `test_sin_detalles_internos.py`, `test_conversacion.py` | **Nuevos.** |
| `tests/test_web.py`, `test_legal.py`, `test_review.py`, `test_library.py` | La quinta casilla; prueba de la barra de subida. |

### 5. Explicación del código y decisiones importantes

- **Por qué fallaban las ediciones (evidencia de las trazas).** Tres trabajos de la autora:
  - el primero guardó una propuesta, pero después de 5 intentos fallidos;
  - los dos de "ajusta la propuesta" se detuvieron por "demasiados fallos (6)" **con el reel ya hecho**.
  - El modelo gratuito repetía siempre los mismos errores de forma: `project_id` como `""`, `"none"` o `"-"`; ids de la biblioteca (`MED-…`) en lugar de fichas (`M-…`); frases como evidencia; la propuesta como texto JSON; y una vez inventó la herramienta `review_recommendation_tool`.
  - El arreglo traduce lo inequívoco y deja a los guardrails todo lo demás. Por ejemplo, un archivo sin ficha sigue bloqueado, pero ahora el mensaje dice cómo arreglarlo.
- **"La canción en todo el video".** El modo `original` une el sonido de cada clip, así que la canción solo sonaba durante su clip. Ahora la "música" puede ser el sonido de un video, y si ese video también es un clip del reel, empieza donde empieza el clip: la voz queda sincronizada con la imagen.
- **Calidad.** Uno de los videos medía 480×848: el iPhone lo comprimió al subirlo, y en un reel de 1080×1920 se ve borroso. Ahora el montaje lo avisa. El modelo también elegía siempre el segundo 0 y el centro; las instrucciones ya le piden elegir con la hoja de contactos.
- **Subidas lentas.** El servidor no recomprime nada: solo copia (`-c copy`). El tiempo se va en la red y en la compresión que hace el iPhone antes de enviar. Por eso la solución es una barra que muestre el avance real.
- **Solo obra humana.**
  - La defensa principal es la declaración en el consentimiento, que se acepta una vez por versión.
  - La revisión de metadatos es un apoyo: solo detecta lo que el archivo declara (IPTC `trainedAlgorithmicMedia`, generadores conocidos).
  - Las ediciones con IA de algunos teléfonos (por ejemplo, borrar objetos) también se marcan así y se rechazan, de acuerdo con la regla de "100 % real y humano".
- **Discreción.** La instrucción al modelo es la primera capa. La segunda, `conceal_internals`, es una regla del programa: cambia cada herramienta por lo que hace, en el idioma de la artista, y quita "harness", "MCP", "Hermes", "guardrails" y los nombres de modelos. La traza conserva el original para auditar.
- **Selector de idioma.** Va en `base.html` fuera del bloque del menú, para que salga también en las páginas de entrar, que no tienen menú. Son enlaces simples (`GET /idioma/en?next=…`) que funcionan sin JavaScript y sin cuenta. Sin cuenta, el idioma se guarda en la cookie; con cuenta, también en sus preferencias, y así la sigue a otros dispositivos. `next` pasa por `safe_next`, así que el enlace nunca manda a otro sitio.
- **Conversación sin memoria global.** El hilo sostiene la regla del Paso 11 (sin memoria entre trabajos): cada hilo solo ve sus propios turnos, de la misma artista, con un tope de 6 turnos y de 2 000 caracteres por respuesta.

### 6. Flujo de datos

1. La artista lee la respuesta de Genevieve y escribe en "Seguir conversando".
2. `POST /trabajos/{id}/seguir` comprueba el token, el consentimiento y que el trabajo anterior sea suyo y haya terminado.
3. Se crea un trabajo con el mismo modo, material e idiomas, y `parent_id` = el anterior.
4. El worker arma `history` con `thread_history` y el harness lo pone entre las instrucciones y el mensaje nuevo.
5. La respuesta pasa por `conceal_internals` y la página muestra el hilo completo.

### 7. Comandos utilizados

```bash
# Diagnóstico en el servidor (solo lectura): registros y trazas de la cuenta de la autora.
docker compose logs web --since 72h | grep "POST /material"
docker compose exec -T web python - <<EOF … EOF
.venv/bin/python -m pytest -q tests/test_ediciones_robustas.py tests/test_sin_detalles_internos.py tests/test_conversacion.py
.venv/bin/python -m pytest -q
```

### 8. Pruebas realizadas y resultados observados

| Prueba | Resultado |
|---|---|
| Forma de la propuesta | "Sin proyecto" de 7 formas; `MED-…` → su ficha sin repetidos; frases fuera de la evidencia; JSON como texto |
| Audio del reel | La canción de un clip suena en todo el reel y arranca sincronizada; un video sin sonido no sirve; el reel se dibuja con sonido y 5 s |
| Baja resolución | Se avisa en la receta |
| Obra hecha con IA | Un PNG con `trainedAlgorithmicMedia` y otro firmado por Midjourney se rechazan; una foto normal pasa |
| Consentimiento | Las cinco casillas son obligatorias |
| Discreción | Herramientas, mecanismo y modelos se cambian, en español y en inglés; "24/7", "1/2" y las URLs no se tocan; la traza guarda el original |
| Conversación | El modelo ve el hilo y nada de otros hilos; hereda modo, material e idiomas; otra artista recibe 404; no se responde mientras trabaja; el hilo se recorta |
| Migración | Las migraciones crean exactamente las tablas de los modelos |
| Selector de idioma | Aparece en `/entrar`, `/conoce` y `/privacidad`; cambia el idioma y vuelve a la misma página; con cuenta se guarda en sus preferencias; `next` hacia otro sitio lleva al inicio; un idioma inexistente da 404 |
| Suite completa | **782 pruebas pasando** (eran 740) |

### 9. Decisiones técnicas y alternativas

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Normalizar la forma antes de los guardrails | Subir el tope de fallos | Más intentos solo gastan más cupo; el error era de forma y se puede traducir sin riesgo. |
| Declaración + metadatos para la IA | Un detector de imágenes hechas con IA | Los detectores fallan mucho, en los dos sentidos; acusar a una artista de usar IA sin razón sería peor. |
| Filtro de salida + instrucción | Solo la instrucción | El modelo puede ignorar una instrucción; el filtro siempre se aplica. |
| Hilo con `parent_id` | Memoria general por artista | Mantiene el aislamiento: cada conversación solo ve lo suyo. |
| Barra de subida con `XMLHttpRequest` | Subir por partes (*chunked upload*) | Resuelve la incertidumbre con poco código; subir por partes queda para cuando haya archivos más grandes. |

### 10. Limitaciones, riesgos y pendientes

- **La detección de IA solo ve lo declarado.** Un archivo sin marcas pasa; la defensa real es la declaración y, más adelante, la aprobación manual de cuentas (waitlist).
- **El iPhone puede comprimir los videos al subirlos.** En el selector de fotos, "Opciones" permite elegir el tamaño original; vale la pena explicarlo en la biblioteca.
- **"Ajusta la propuesta"** todavía crea un trabajo aparte en vez de seguir el hilo de la propuesta.
- **Los profesores:** capturas o texto pegado sirven hoy; una herramienta para leer páginas que la persona dé queda para después, con sus pruebas de seguridad.

### 11. Cómo reproducir y comprobar

```bash
.venv/bin/python -m pytest -v tests/test_ediciones_robustas.py tests/test_sin_detalles_internos.py tests/test_conversacion.py
# En el teléfono: subir un video (aparece la barra), pedir algo y responder en "Seguir conversando".
```

### 12. Glosario incremental

| Término | Significado |
|---|---|
| Normalizar | Llevar una entrada a la forma esperada sin cambiar su significado. |
| Hilo | Cadena de mensajes que pertenecen a una misma conversación. |
| Migración | Cambio versionado de la estructura de la base de datos. |
| C2PA / IPTC | Estándares para declarar el origen de un archivo (incluido si lo hizo una IA). |
| Filtro de salida | Regla que revisa lo que el sistema muestra antes de mostrarlo. |

### 13. Preguntas de comprensión

1. **¿Por qué normalizar "none" no debilita los guardrails?**
   Porque solo cambia la forma: "none" y `null` significan lo mismo. Las comprobaciones de fondo (el proyecto existe, el material es suyo, hay evidencia) siguen iguales.

2. **¿Por qué un filtro de salida además de la instrucción al modelo?**
   Porque una instrucción es una petición que el modelo puede ignorar, y el filtro es código que siempre se ejecuta.

3. **¿Cómo se mantiene el aislamiento si ahora Genevieve "recuerda"?**
   Solo recuerda el hilo en el que está: los turnos se buscan por `parent_id`, de la misma artista y con un tope.

---

## Paso 28 — Edición con criterio: mapa del video, cortes al ritmo, mejoras sin IA generativa y memoria de preferencias

**Fecha:** 5 de noviembre de 2026
**Fase:** Prototipo integrado alojado (PWA): calidad de la edición
**Estado:** ✅ mapa del video (pulso, golpes, momentos fuertes, nitidez, luz, acción) · ✅ fragmentos candidatos para el modelo · ✅ cortes al ritmo de la música · ✅ reencuadre que sigue la acción · ✅ mejoras que no inventan nada (audio, color, nitidez, estabilización) · ✅ memoria de preferencias por artista (opcional) · ⏸ subtítulos con la letra (pospuesto, con razón) · ✅ 805 pruebas · **0 tokens, 0 dependencias nuevas, $0** · ✅ commit `bcc07ba`.

### 1. Objetivo en lenguaje sencillo

Genevieve ya armaba reels, pero no servían para promoción: elegía el segundo 0 y el centro del cuadro porque solo veía 4 fotogramas fijos de cada video. Este paso le da información medida (dónde está el coro, dónde hay golpe, qué está nítido, dónde pasa la acción), mejora el material sin crear nada nuevo y le permite aprender de las decisiones de cada artista con reglas que ella controla.

### 2. Conceptos nuevos

- **Onset (golpe).** Subida brusca de energía del sonido: un tambor, el ataque de una nota, una consonante.
- **Pulso (BPM) por autocorrelación.** Comparar la señal de golpes consigo misma desplazada: el desplazamiento que más se parece es el intervalo entre golpes.
- **Interpolación parabólica.** Ajustar una parábola a tres puntos alrededor del máximo para hallar el pico exacto entre dos muestras. Sin ella, 120 BPM salía como 117.5 y los cortes se desfasaban.
- **Saliencia.** Qué parte de la imagen atrae la mirada. Aquí se aproxima con movimiento y bordes por columna para decidir el recorte vertical.
- **Mejora no generativa.** Un filtro que transforma lo que ya existe (ecualizar, quitar ruido estable, corregir color, estabilizar) sin agregar información que no estaba en la obra.
- **Personalización explícita.** Aprender de las decisiones de la persona guardando reglas legibles, en lugar de reentrenar un modelo.

### 3. Componente creado y relación con la arquitectura

```text
Video ─► video_map.analyze_video (ffmpeg: scdet, signalstats, blurdetect, audio PCM; Python puro)
           ├─ pulso + golpes, sección más fuerte, cambios de toma, luz, ¿movido?
           └─ candidatos C1…C5 (inicio, duración, puntaje, foco x, por qué) ──► media/analysis/MED-….json
map_video (herramienta) ─► texto + hoja con un fotograma por candidato ─► el modelo ELIGE
assemble_reel(clips con "candidate") ─► cortes a golpes completos de la música; foco = acción medida
plan_edits ─► Enhance (limpieza de audio, viveza de color, nitidez si se agranda, deshake si está movido)
Rechazo con motivo / remember_preference / la artista ─► preferencias.json (sugerencias → reglas confirmadas)
                                                      └─► AgentJob.preferences ─► contexto del harness
```

El modelo sigue sin poder publicar ni decidir por la artista. Lo nuevo es que ahora elige entre opciones medidas por el programa.

### 4. Archivos creados o modificados

| Archivo | Cambio |
|---|---|
| `src/genevieve/video_map.py` | **Nuevo.** Medición del video y del audio, pulso, candidatos, foco, caché; `snap_to_beat`, `beat_length`, `describe_map`. |
| `src/genevieve/vision.py` | `candidate_sheet`: un fotograma por candidato, rotulado. |
| `src/genevieve/mcp_server.py` | Herramientas `map_video` y `remember_preference`; fragmento y foco automáticos en `plan_edit`/`apply_edit`; `assemble_reel` acepta `candidate` y corta al pulso; instrucciones nuevas. |
| `src/genevieve/edits.py` | `Enhance` (en la receta y en cada clip), `_plan_enhance`, `video_enhance_steps`, `AUDIO_CLEANUP`; operaciones `enhance` y `stabilize`. |
| `src/genevieve/montage.py` | Estabilización por clip, mejoras en cada clip y limpieza del audio del reel. |
| `src/genevieve/preference_memory.py` | **Nuevo.** Memoria de preferencias por artista. |
| `src/genevieve/harness.py`, `agent_runner.py`, `worker.py`, `workspace.py`, `review.py` | Las nuevas herramientas en las listas permitidas; `map_video` cuenta como "mirar"; preferencias en el contexto; el motivo de un rechazo se vuelve sugerencia. |
| `src/genevieve/web.py`, `templates/perfil.html`, `templates/privacidad.html` | Rutas `/preferencias/…`, sección "Lo que Genevieve aprende de ti" y el aviso de privacidad. |
| `src/genevieve/locales/en.json` | Textos nuevos en inglés. |
| `tests/test_mapa_y_mejoras.py`, `tests/test_memoria_preferencias.py` | **Nuevos.** 13 y 10 pruebas. |
| `tests/test_harness.py`, `tests/test_mcp_server.py` | Ahora son 16 herramientas (antes 14). |

### 5. Explicación del código y decisiones importantes

- **Sin dependencias nuevas.** librosa, OpenCV o MediaPipe habrían agregado cientos de MB a la imagen del servidor. Todo se hizo con los filtros de ffmpeg que ya trae la imagen (comprobados en el servidor: Debian ffmpeg 7.1.5) y con Python puro. Un video de 20 s en 1080p se mide en unos 4 s, y el mapa se guarda para no medirlo dos veces.
- **El modelo elige; no adivina.** `map_video` le entrega candidatos con su porqué ("sonido con energía, nítido, acción en x=0.42") y una imagen de cada uno. `assemble_reel` acepta `{"candidate": "C2"}`. Si el modelo no da fragmento ni foco, se usan los medidos y no el segundo 0 ni el centro.
- **Ritmo.** Con música, cada clip dura golpes completos (en pares a partir de 4 golpes, porque se sienten como frases musicales), y el clip de la canción empieza en un golpe para que todo quede sincronizado.
- **La línea ética, en el código.** Todas las mejoras son filtros documentados que no agregan información:
  - pasa-altos a 70 Hz y reducción de ruido estable (`afftdn`), compresión suave y normalización;
  - 6 % más saturación;
  - nitidez (`unsharp`) solo si el clip se agranda;
  - estabilización (`deshake`) solo si el mapa dice que está movido.

  Se descartaron a propósito la super-resolución y la "mejora de voz" que resintetiza, porque inventan detalle. Cada receta guarda qué mejoras lleva, y la artista o el modelo pueden apagarlas (`enhance`, `stabilize`).
- **Aprendizaje explícito y opcional.**
  - La memoria empieza apagada.
  - Las sugerencias vienen de tres fuentes: el motivo de un rechazo, el modelo (cuando la artista expresa un gusto general) o ella misma.
  - Ninguna se usa hasta que ella la confirma.
  - Las reglas confirmadas entran a cada trabajo como instrucciones.
  - No se entrena ningún modelo, no se usan los píxeles ni el audio de la obra y nada se comparte entre artistas. El archivo vive en su carpeta, así que se descarga y se borra con su cuenta.
- **Aviso de privacidad.** Se agregó el punto de las preferencias. No se subió la versión del consentimiento: la función está apagada por defecto y se consiente en el momento de activarla, con la explicación al lado del botón. **Decisión para revisar con la autora.**

### 6. Flujo de datos

1. La artista pide un reel con sus videos.
2. El modelo llama `map_video` con cada uno: recibe el pulso, la sección fuerte y los candidatos con imagen.
3. El modelo arma `assemble_reel` con `candidate` y, si la canción es suya, con ese clip como música.
4. El programa ajusta los cortes al pulso, reencuadra siguiendo la acción, aplica las mejoras y dibuja el reel.
5. Si la artista rechaza la propuesta con un motivo y tiene el aprendizaje activado, el motivo queda como sugerencia. Si la confirma, los siguientes trabajos la respetan.

### 7. Comandos utilizados

```bash
.venv/bin/python -m pytest -q tests/test_mapa_y_mejoras.py tests/test_memoria_preferencias.py
.venv/bin/python -m pytest -q
# Comprobación de solo lectura en el servidor: filtros de ffmpeg y memoria disponibles.
docker compose exec -T web ffmpeg -hide_banner -filters
```

### 8. Pruebas realizadas y resultados observados

| Prueba | Resultado |
|---|---|
| Pulso | Un ritmo sintético de 120 BPM se mide como ~120 (antes de interpolar: 117.5); golpes cada 0.5 s ± 0.03 |
| Sección fuerte | La nota aguda de 4–8 s se encuentra |
| Candidatos | Ids en orden, dentro del video, sin traslaparse más del 30 % |
| Sin sonido | Sin pulso, pero con candidatos |
| Acción | Un cuadro que se mueve a la derecha lleva el foco a x > 0.6 |
| Caché | El mapa se reutiliza y se recalcula si cambia la versión del análisis |
| Herramientas | `map_video` da texto e imagen; el montaje acepta candidatos, corta al pulso y explica un candidato inexistente |
| Mejoras | Se planean según el material, se apagan, se guardan en la receta, las recetas viejas se leen, y un video mejorado y estabilizado se dibuja |
| Memoria | Apagada no aprende; sugerencia → confirmar → se usa; borrar y descartar; topes; archivo dañado; llega al contexto; rechazo con motivo → sugerencia; apagada, un rechazo no deja nada; token obligatorio |
| Reel de demostración | Clips sintéticos: canción de fondo sincronizada, corte en golpe (16.79 → 17.0 s), aviso de baja resolución, clip de 480 px con nitidez |
| Suite completa | **805 pruebas pasando** (eran 782) |

### 9. Decisiones técnicas y alternativas

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| ffmpeg + Python puro | librosa, OpenCV, MediaPipe | Cero dependencias y cero memoria extra en un servidor pequeño; precisión suficiente para cortar en el golpe. |
| Movimiento + bordes para el foco | Detección de rostros | Sin dependencias; sigue también manos e instrumentos. Un rostro quieto puede perderse: queda como mejora futura. |
| Mejoras no generativas | Super-resolución, "mejorar voz" con IA | Inventan detalle o resintetizan la voz: contra "100 % real y humano". |
| Reglas escritas y confirmadas | Ranking aprendido o afinar un LLM | Auditable, cabe en la promesa de privacidad y es la tesis en acción; un ranking por artista puede venir después, con más decisiones. |
| Posponer subtítulos con Whisper | Instalar faster-whisper ya | Dependencia nueva y un modelo de cientos de MB, con unos 900 MB libres en el servidor. Antes hay que medirlo. |

### 10. Limitaciones, riesgos y pendientes

- **Las medidas no son gusto.** Un momento con más energía no siempre es el mejor. Por eso el modelo y la artista eligen entre candidatos, no se toma uno automáticamente.
- **El pulso solo se detecta en música con golpes claros.** En voz sola o música libre, el mapa lo dice y no fuerza los cortes.
- **Falta probarlo con videos reales en el servidor.** Las pruebas usan videos sintéticos; la primera prueba real dirá si los pesos del puntaje necesitan ajuste.
- **Subtítulos con la letra:** pendientes de medir la memoria y el tiempo de faster-whisper en el servidor.
- **Consentimiento:** revisar con la autora si el punto nuevo del aviso amerita subir `CONSENT_VERSION`.

### 11. Cómo reproducir y comprobar

```bash
.venv/bin/python -m pytest -v tests/test_mapa_y_mejoras.py tests/test_memoria_preferencias.py
# En la app: pedir un reel con dos videos; en "Qué hizo" debe aparecer "analizar tu video".
# En Perfil → "Lo que Genevieve aprende de ti": activar, rechazar una propuesta con motivo y confirmar la sugerencia.
```

### 12. Glosario incremental

| Término | Significado |
|---|---|
| Onset | Subida brusca de energía del sonido (un golpe). |
| BPM | Golpes por minuto: el pulso de la música. |
| Autocorrelación | Comparar una señal consigo misma desplazada para encontrar su periodo. |
| Saliencia | Qué parte de la imagen atrae la mirada. |
| Mejora no generativa | Transformación que no agrega información que no estaba en el original. |
| Personalización explícita | Aprender de las decisiones con reglas legibles, no con pesos ocultos. |

### 13. Preguntas de comprensión

1. **¿Por qué no dejar que el modelo "vea" todo el video?**
   Porque un modelo gratuito con unos fotogramas no oye el ritmo ni mide la nitidez. Lo medible lo calcula mejor el programa, y el modelo aporta el criterio al elegir entre opciones.

2. **¿Qué distingue una mejora permitida de una que crea contenido?**
   Que no agrega información que no estaba en la obra: quitar ruido o corregir el color transforma lo que había; la super-resolución inventa detalle.

3. **¿Por qué la memoria de preferencias guarda reglas escritas en vez de entrenar un modelo?**
   Porque así la artista puede leer, corregir y borrar lo que Genevieve aprendió. La autoridad sigue siendo suya y explícita, que es el argumento de la tesis.

---

## Paso 29 — Reels de varios clips sin quedarse sin memoria en el servidor

**Fecha:** 5 de noviembre de 2026
**Fase:** Prototipo integrado alojado (PWA): verificación después del despliegue del Paso 28
**Estado:** ✅ causa encontrada en el servidor (el sistema mataba a ffmpeg) · ✅ el montaje ya no decodifica todos los clips a la vez · ✅ audio y video en pasadas separadas · ✅ prueba de regresión · ✅ 806 pruebas · **0 tokens, $0** · ✅ commit `def2b09`.

### 1. Objetivo en lenguaje sencillo

Después de desplegar el Paso 28, una prueba en el servidor terminó con `Killed`. El registro del sistema mostró dos procesos de ffmpeg muertos por falta de memoria, cada uno con ~1 GB. Uno coincidía exactamente con un trabajo real de la autora: un reel de 4 clips que falló con "ffmpeg falló". El objetivo fue que un reel de muchos clips use la misma memoria que uno de dos.

### 2. Conceptos nuevos

- **OOM killer.** Cuando el sistema se queda sin memoria, el kernel mata al proceso que más usa. Lo deja anotado en `dmesg` ("Out of memory: Killed process … (ffmpeg)").
- **Filtro concat frente al demuxer concat.** El *filtro* decodifica todos los videos a la vez para unirlos. El *demuxer* los une copiando los datos ya codificados, sin decodificarlos, y solo funciona si todos tienen el mismo formato.
- **NaN.** "No es un número": el resultado de una operación inválida, como dividir entre cero. El codificador AAC lo rechaza.

### 3. Componente creado y relación con la arquitectura

```text
Antes:  clip1…clipN ─► UN comando: filtro concat (N videos 1080x1920 decodificados a la vez) + texto + audio ─► reel
Ahora:  clip1…clipN ─► (a) cada clip a formato común (MKV: H.264 + audio PCM)
                     ─► (b) unir COPIANDO (concat demuxer): sin decodificar
                     ─► (c1) pasada de AUDIO: limpieza, música y volumen ─► audio.wav
                     ─► (c2) pasada de VIDEO: un solo video + texto + audio.wav ─► reel
```

### 4. Archivos creados o modificados

| Archivo | Cambio |
|---|---|
| `src/genevieve/montage.py` | Partes intermedias en MKV con audio PCM; unión con el concat demuxer; audio y video en pasadas separadas; "silencio" de −100 dB en vez de ceros exactos. |
| `tests/test_mapa_y_mejoras.py` | Prueba de que ningún comando decodifica todos los clips a la vez (con 5 clips). |

### 5. Explicación del código y decisiones importantes

- **La evidencia.**
  - `dmesg` en el servidor mostró ffmpeg con ~1 GB de memoria residente, en una máquina de 1.8 GB.
  - La hora del primer caso (06:08 UTC) cayó dentro del trabajo `JOB-2410a59a0b1d` de la autora (06:06–06:10).
  - En su traza (leída solo en su cuenta), `assemble_reel` con 4 clips falló con "ffmpeg falló", mientras que dos ediciones de un solo clip, en el mismo trabajo, sí funcionaron.
  - Sola, la codificación de 1080x1920 usa ~340 MB (medido con `-benchmark`). Lo que se multiplicaba era la unión.
- **Unir sin decodificar.** El paso (a) ya deja cada clip con el mismo códec, tamaño, fps y audio, así que se pueden unir copiando. La memoria ya no depende del número de clips.
- **Dos problemas que aparecieron en el camino.**
  1. Con audio AAC en las partes, la unión copiada arrastraba marcas de tiempo propias de cada parte. Se cambió a audio PCM sin comprimir en contenedor MKV y se rehacen las marcas (`asetpts`).
  2. La normalización de volumen (`loudnorm`) daba NaN cuando corría en el mismo comando que codificaba el video de 1080x1920. Por separado funcionaba. Por eso el audio va en su propia pasada (que además usa menos memoria) y el video se codifica después con ese audio ya listo.
- **Silencio inaudible.** Un clip sin sonido de pocos segundos hecho de ceros exactos también hacía fallar a `loudnorm`, que divide entre cero. Ahora es ruido a −100 dB: imperceptible.

### 6. Flujo de datos

1. Cada clip se normaliza por separado (un solo video en memoria cada vez).
2. Las partes se unen copiando.
3. El audio del reel se procesa solo y se guarda como WAV temporal.
4. El video unido recibe el texto y el WAV, y se codifica una vez.

### 7. Comandos utilizados

```bash
# En el servidor, solo lectura:
sudo dmesg | grep -i "killed process"
docker compose exec -T worker ffmpeg -benchmark …   # medir la memoria de la codificación
.venv/bin/python -m pytest -q tests/test_montage.py tests/test_mapa_y_mejoras.py
```

### 8. Pruebas realizadas y resultados observados

| Prueba | Resultado |
|---|---|
| Codificar 1080x1920 en el servidor | ~340 MB (ajustes de hoy); ~320 MB con 2 hilos: el codificador no era el problema |
| Montaje de 5 clips | Ningún comando usa el filtro concat; a lo más 3 entradas por comando; dura 7.5 s y lleva audio |
| Montajes existentes | Las pruebas de montaje, mapa y mejoras pasan |
| Suite completa | **806 pruebas pasando** |

### 9. Decisiones técnicas y alternativas

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Unir copiando | Limitar hilos del codificador | Medido: limitar hilos ahorra ~20 MB; el problema era decodificar N videos a la vez. |
| Audio en pasada propia | Investigar más la interacción de `loudnorm` con el video | Por separado funciona siempre y además baja el pico de memoria. |
| Audio PCM en las partes | AAC en las partes | Une las partes exactas, muestra por muestra, sin muestras de arranque. |

### 10. Limitaciones, riesgos y pendientes

- **Falta medir en el servidor** un reel real de 4 o más clips después de desplegar este paso.
- **Las partes PCM ocupan más disco temporal** (unos 10 MB por minuto de audio). Viven en una carpeta temporal y se borran al terminar.
- **El trabajo de la autora que falló** puede volver a pedirse: el arreglo aplica a los trabajos nuevos.

### 11. Cómo reproducir y comprobar

```bash
.venv/bin/python -m pytest -v tests/test_mapa_y_mejoras.py -k largo
```

### 12. Glosario incremental

| Término | Significado |
|---|---|
| OOM killer | Parte del sistema operativo que mata procesos cuando se acaba la memoria. |
| Demuxer concat | Une videos copiándolos, sin decodificarlos. |
| PCM | Audio sin comprimir: las muestras tal cual. |
| NaN | Valor inválido que resulta, por ejemplo, de dividir entre cero. |

### 13. Preguntas de comprensión

1. **¿Por qué con 2 clips funcionaba y con 4 no?**
   Porque el filtro concat decodificaba todos los clips a la vez: la memoria crecía con cada clip hasta pasar lo que tiene el servidor.

2. **¿Cómo se supo que el fallo del trabajo real era por memoria y no por otra cosa?**
   Porque la hora del proceso muerto en `dmesg` coincidió con el trabajo, y su traza mostró que solo falló el montaje de 4 clips, no las ediciones de un clip.

---

## Paso 30 — Estándar de color: cada clip corregido y el reel parejo

**Fecha:** 7 de noviembre de 2026
**Fase:** Prototipo integrado alojado (PWA): calidad de la edición
**Estado:** ✅ medición del look de cada clip · ✅ balance de blancos, contraste y saturación hacia una meta · ✅ luz igualada entre los clips de un reel · ✅ en fotos, videos y montajes · ✅ se puede apagar (`color`) · ✅ 12 pruebas nuevas · ✅ 818 pruebas · **0 tokens, $0** · ✅ commit `f0b9c9c`.

### 1. Objetivo en lenguaje sencillo

La autora vio que Genevieve "edita pero no arregla los colores ni la calidad". Hasta ahora la única corrección de imagen era el brillo. Un clip azulado junto a uno cálido, o uno lavado junto a uno contrastado, hacían que el reel brincara de un clip a otro. El objetivo fue un **estándar general de edición de color**: medir cómo se ve cada clip y llevarlo hacia una meta común. Esa meta se puede mover después hacia el estilo de cada artista, sin agregar nada que no estuviera en la toma.

### 2. Conceptos nuevos

- **Look.** Cómo se ve un clip, resumido en números: luz media, sombras, luces, promedio de cada canal de color y saturación.
- **Mundo gris (gray world).** En una toma "normal", el promedio de rojo, verde y azul es parecido. Si el azul domina, hay una dominante azul. Se corrige con una ganancia por canal.
- **Percentil.** El percentil 5 de la luz es el valor por debajo del cual queda el 5 % de los píxeles más oscuros. Sirve para medir sombras y luces sin que unos pocos píxeles extremos decidan.
- **Gamma.** Curva que aclara u oscurece sobre todo los medios tonos, sin quemar blancos ni empastar negros.
- **Formato de píxel (YUV / RGB).** El video se guarda en YUV (luz más dos de color). Algunos filtros trabajan en RGB y convierten cada cuadro, lo cual cuesta tiempo.

### 3. Componente creado y relación con la arquitectura

```text
copia de trabajo ─► measure_look (miniaturas 64x36 RGB del fragmento EXACTO que se usa) ─► Look
Look + StyleTarget (STANDARD o el de la artista) ─► plan_grade ─► Grade (se guarda en la receta)
Grade ─► filtros de ffmpeg (video/montaje) o PIL (foto) ─► archivo editado

Reel: Look de cada clip ─► common_brightness ─► una luz común ─► cada Grade lleva su clip a esa luz
```

### 4. Archivos creados o modificados

| Archivo | Cambio |
|---|---|
| `src/genevieve/color_grade.py` | **Nuevo.** `Look`, `StyleTarget` (con `STANDARD`), `Grade`, `measure_look`, `plan_grade`, `common_brightness`. |
| `src/genevieve/edits.py` | Operación `color`; `grade` en la receta y en cada segmento; `plan_edits(look=…, style=…)`; corrección en video (ffmpeg) y en foto (PIL); línea "Color (estándar de Genevieve)" en la descripción. |
| `src/genevieve/montage.py` | `ClipChoice.look`; luz común del reel; una corrección por clip con fuerza de montaje. |
| `src/genevieve/mcp_server.py` | Las herramientas de edición y `assemble_reel` miden el look del fragmento que usan. |
| `tests/test_color.py` | **Nuevo.** 12 pruebas con clips sintéticos. |

### 5. Explicación del código y decisiones importantes

- **Medir en miniaturas RGB.** Primero se intentó con `signalstats` de ffmpeg, pero su medida de luces (`YHIGH`) devolvía -1 y los promedios de color no eran confiables. Se cambió a pedirle a ffmpeg miniaturas de 64x36 en RGB (2 por segundo, hasta 60) y calcular todo en Python puro: rápido, exacto y fácil de probar. Una foto se mide con un solo cuadro (el filtro `fps` no devolvía nada).
- **Corregir una fracción, no todo.** `STRENGTH = 0.6` en una edición y `0.8` en un reel, que necesita verse más parejo. La meta es que se vea cuidado sin borrar el carácter de la toma. Además hay topes para cada corrección (por ejemplo, ganancias de canal entre 0.8 y 1.25).
- **Lo que se respeta.** Una toma casi blanco y negro (saturación < 0.05) no se colorea. El contraste solo se estira: una toma contrastada nunca se aplana.
- **El orden importa.** Primero la luz (gamma) y después el contraste. El contraste estira alrededor del gris medio, así que aplicado a un clip oscuro antes de aclararlo lo oscurecía todavía más. Con el orden corregido y un rango de gamma más amplio, dos clips con luz 0.21 y 0.73 quedaron en 0.45 y 0.54.
- **Sin doble saturación.** Cuando hay corrección de color, la mejora de saturación del Paso 28 se queda en 1.0 para no subirla dos veces.
- **La línea ética se mantiene.** Son ajustes de canal, curva y contraste sobre los píxeles que ya están: no se agrega información que no estuviera en la obra.
- **¿Hace lento el render?** La prueba del montaje tardaba ~155 s en esta Mac (i5 de 1.2 GHz). Se midió por partes en la cadena real: el color agrega ~7 s de ~50 por clip (≈15 %). El grueso es el fondo difuminado a 1080x1920 (`boxblur`), que ya existía. Regresar a YUV después del balance no cambió nada, así que no se agregó.

### 6. Flujo de datos

1. La herramienta de edición recibe el fragmento (inicio y duración) que va a usar.
2. `measure_look` mide ese fragmento en la copia de trabajo.
3. `plan_grade` compara el look con la meta y calcula la corrección. En un reel, todos van hacia la misma luz.
4. La corrección se guarda en la receta, así que se puede ver, describir, apagar y repetir.
5. Al dibujar, se aplica antes del recorte y el escalado.

### 7. Comandos utilizados

```bash
.venv/bin/python -m pytest -v tests/test_color.py
.venv/bin/python -m pytest -q
# Medición de tiempos (carpeta temporal, clips sintéticos): ffmpeg con y sin los filtros de color
```

### 8. Pruebas realizadas y resultados observados

| Prueba | Resultado |
|---|---|
| Dominante azul y cálida | Se miden (azul/rojo > 1.1 y < 0.8) y se acercan al neutro sin cruzar al otro lado |
| Casi blanco y negro | No se toca |
| Toma contrastada | Contraste 1.0: no se aplana |
| Topes | Ninguna corrección sale de su rango |
| Estilo cálido de la artista | Sube el rojo y baja el azul |
| Reel con un clip oscuro y uno claro | La diferencia de luz queda en menos del 60 % de la original |
| Montaje | Cada clip lleva su corrección; el oscuro se aclara y el claro baja |
| Receta | Se guarda, se lee (también las viejas sin color) y se apaga |
| Foto azulada | Se corrige igual |
| Tiempo del color en un clip de 2 s | +7 s sobre ~43 s de la cadena con fondo difuminado (Mac de 1.2 GHz) |
| Suite completa | **818 pruebas pasando** (51 min en esta Mac) |

### 9. Decisiones técnicas y alternativas

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Miniaturas RGB + Python | `signalstats` de ffmpeg | Medidas de luces y color poco confiables. |
| Corrección parcial con topes | Igualar al 100 % | Borraría el carácter de la toma y fallaría feo en casos raros. |
| Mundo gris | Modelo de IA para corregir color | Gratis, explicable, determinista, sin enviar la obra a nadie. |
| Meta movible (`StyleTarget`) | Una sola meta fija | El estándar es el punto de partida; cada artista tiene su estética. |

### 10. Limitaciones, riesgos y pendientes

- **El mundo gris se equivoca** en tomas que son de un color a propósito (un escenario rojo, un atardecer). La fuerza parcial y los topes limitan el daño, y la artista puede apagar `color`. El siguiente paso es la ficha de cada pieza y la identidad visual de la artista, para mover la meta.
- **Todavía no hay `StyleTarget` por artista:** todos usan `STANDARD`.
- **El fondo difuminado es lo más caro del render.** Se podría difuminar a resolución reducida y luego escalar; queda como mejora aparte.
- **Falta verlo en el servidor** con material real de la autora después de desplegar.

### 11. Cómo reproducir y comprobar

```bash
.venv/bin/python -m pytest -v tests/test_color.py
```

### 12. Glosario incremental

| Término | Significado |
|---|---|
| Look | Resumen numérico de cómo se ve un clip. |
| Mundo gris | Suponer que el promedio de una toma es gris para encontrar su dominante de color. |
| Percentil | Valor por debajo del cual queda cierto porcentaje de los datos. |
| Gamma | Curva que aclara u oscurece los medios tonos. |
| StyleTarget | La meta de color: la de Genevieve o la de una artista. |

### 13. Preguntas de comprensión

1. **¿Por qué no se corrige el 100 % de la dominante?**
   Porque a veces es intencional. Corregir una parte hace que se vea cuidado sin borrar el carácter de la toma.

2. **¿Por qué la luz va antes que el contraste?**
   Porque el contraste estira alrededor del gris medio: en un clip oscuro, aplicarlo primero oscurece todavía más lo que después se quiere aclarar.

3. **¿Esta corrección cruza la línea ética de "no crear"?**
   No. Solo reescala los valores de los píxeles que ya existen; no agrega información que no estuviera en la obra.

---

## Paso 31 — Lista de espera: solo artistas, obra 100 % humana, aprobada a mano

**Fecha:** 7 de noviembre de 2026
**Fase:** Prototipo integrado alojado (PWA): acceso controlado
**Estado:** ✅ candado en el único lugar donde se crean cuentas · ✅ formulario público con los dos compromisos · ✅ panel de aprobación solo para la administradora · ✅ rechazar borra · ✅ cuentas existentes intactas · ✅ 18 pruebas nuevas · ✅ 836 pruebas · **0 tokens, $0** · ✅ commit `e011914`.

### 1. Objetivo en lenguaje sencillo

La autora quiere que Genevieve sea solo para artistas que crean obra 100 % humana y controlar quién entra desde el primer día. El concepto del proyecto es la convivencia óptima entre la IA y lo propio del ser humano: la IA ayuda a *mostrar* la obra, nunca a crearla. Ahora una cuenta nueva solo se crea si la autora aprobó antes ese correo; quien ya tenía cuenta entra igual que siempre.

### 2. Conceptos nuevos

- **Lista de espera con aprobación manual.** Quien quiere entrar deja una solicitud; una persona la revisa y decide.
- **Enumeración de cuentas.** Averiguar si un correo está registrado por cómo responde un sitio. Se evita respondiendo siempre lo mismo.
- **Minimización de datos.** Guardar solo lo necesario y borrarlo cuando ya no sirve, como una solicitud rechazada.

### 3. Componente creado y relación con la arquitectura

```text
/lista-de-espera (público) ─► waitlist.submit ─► tabla access_requests (pendiente)
/admin/lista-de-espera (solo la administradora) ─► aprobar (correo de aviso) | rechazar (se borra)

Entrar (enlace o Google) ─► auth._artist_for_identity
    ¿ya tiene identidad? ─ sí ─► entra (cuentas existentes: sin cambios)
                         └ no ─► ¿lista activa y correo NO aprobado? ─► página "Pide tu lugar" (403), sin cuenta
                                  si no ─► se crea la cuenta
```

### 4. Archivos creados o modificados

| Archivo | Cambio |
|---|---|
| `src/genevieve/waitlist.py` | **Nuevo.** Tabla `access_requests`; `submit`, `is_approved`, `list_requests`, `approve`, `reject`. |
| `src/genevieve/auth.py` | `NeedsApproval`; parámetro `require_approval` en enlace y Google; candado en `_artist_for_identity`; `count_attempt`; `emails_of`. |
| `src/genevieve/web.py` | `Settings.waitlist` y `admin_emails` (encendida por omisión en producción); rutas de la lista y del panel; mensaje para quien no tiene lugar. |
| `src/genevieve/privacy.py` | La solicitud aparece en "Descargar mis datos" y se borra con la cuenta. |
| `migrations/versions/0003_lista_de_espera.py` | **Nueva.** Crea la tabla; no toca nada de lo existente. |
| Plantillas | `lista_espera.html`, `lista_espera_recibida.html`, `admin_lista_espera.html` (nuevas); `entrar.html` y `privacidad.html`. |
| `src/genevieve/locales/en.json` | Traducciones. |
| `tests/test_lista_de_espera.py` | **Nuevo.** 18 pruebas. |

### 5. Explicación del código y decisiones importantes

- **Un solo candado.** Todas las cuentas nuevas nacen en `_artist_for_identity`, tanto por enlace como por Google, así que el candado vive ahí y no puede saltarse por otra puerta. Una cuenta existente ya tiene identidad, por eso no se le pide nada.
- **Encendida por omisión en producción.** Si falta la variable `GENEVIEVE_WAITLIST`, en producción vale "1". El control existe desde el día uno aunque se olvide configurarla; para abrir Genevieve hay que apagarla explícitamente.
- **Administradora por correo.** `GENEVIEVE_ADMIN_EMAILS` dice quién ve el panel. Para cualquier otra persona, el panel responde 404: ni siquiera se sabe que existe. Aprobar y rechazar exigen el token del formulario (CSRF).
- **No revela nada.** Enviar una solicitud responde lo mismo si el correo es nuevo, si ya había pedido o si ya tiene cuenta. Abrir un enlace sin lugar no dice si el correo existe; solo muestra el formulario. Además hay un límite de 10 solicitudes por IP cada 15 minutos.
- **Los dos compromisos** (soy artista; mi obra es 100 % humana) son obligatorios en el navegador y también en el servidor.
- **Rechazar borra la solicitud** por completo. Una aprobada se conserva como constancia del compromiso y se borra junto con la cuenta.

### 6. Flujo de datos

1. La artista llena `/lista-de-espera`; se guarda como "pendiente".
2. La autora la ve en `/admin/lista-de-espera` y la aprueba o la rechaza.
3. Al aprobar, sale un correo bilingüe con el enlace a `/entrar`.
4. La artista entra con ese correo y su cuenta se crea; desde ahí todo sigue como siempre (consentimiento, perfil…).

### 7. Comandos utilizados

```bash
.venv/bin/python -m pytest -v tests/test_lista_de_espera.py
.venv/bin/python -m pytest -q tests/test_i18n.py tests/test_deploy.py tests/test_web.py
```

### 8. Pruebas realizadas y resultados observados

| Prueba | Resultado |
|---|---|
| Correo nuevo por enlace o por Google | 403 con "Pide tu lugar"; no se crea identidad ni sesión |
| Cuenta existente | Entra igual (303) |
| Falta un compromiso o hay un dato inválido | 400, y se conserva lo escrito |
| Correo nuevo, repetido o con cuenta | Respuesta idéntica |
| Panel sin sesión o con otra artista | 404 |
| Aprobar | Exige token; manda el aviso; después el correo ya puede entrar |
| Rechazar | Borra la solicitud; el correo sigue sin poder entrar |
| Borrar la cuenta | Borra también su solicitud |
| Producción sin variable | Lista encendida |
| Migraciones | Crean exactamente las tablas de los modelos |
| Idiomas, web y despliegue | 68 pruebas pasando |
| Suite completa | **836 pruebas pasando** |

### 9. Decisiones técnicas y alternativas

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Candado al crear la cuenta | Bloquear al pedir el enlace | Así no se revela qué correos tienen cuenta, y Google pasa por el mismo lugar. |
| Encendida por omisión en producción | Apagada hasta configurarla | La autora pidió control desde el día uno. |
| Administradora por variable de entorno | Columna "rol" en la base | No requiere migrar cuentas existentes y no se puede cambiar desde la web. |
| Rechazar borra | Guardar rechazadas | No hay razón para conservar esos datos. |

### 10. Limitaciones, riesgos y pendientes

- **El compromiso de obra humana es una declaración**, no una verificación técnica. Detectar contenido generado es otro problema, poco confiable hoy, y queda fuera de este paso.
- **Falta poner** `GENEVIEVE_ADMIN_EMAILS` en el `.env` del servidor; sin eso nadie ve el panel, aunque la lista funciona igual.
- **El aviso de privacidad ganó una sección** sobre datos de personas que todavía no son usuarias. No se subió `CONSENT_VERSION` porque no cambia nada de lo que se hace con los datos de las cuentas.
- **Rechazar no avisa por correo** a la persona. Se podría agregar un aviso amable opcional.

### 11. Cómo reproducir y comprobar

```bash
.venv/bin/python -m pytest -v tests/test_lista_de_espera.py
```

### 12. Glosario incremental

| Término | Significado |
|---|---|
| Lista de espera | Registro de personas que piden entrar, revisado a mano. |
| Enumeración de cuentas | Descubrir quién está registrado por cómo responde un sitio. |
| Minimización de datos | Guardar solo lo necesario, y solo mientras sirve. |

### 13. Preguntas de comprensión

1. **¿Por qué el candado no está en "mandar enlace"?**
   Porque ahí, responder distinto revelaría si un correo tiene cuenta, y además Google no pasa por ese paso. Al crear la cuenta se cubren ambas puertas sin revelar nada.

2. **¿Qué pasa con las artistas que ya usaban Genevieve?**
   Nada: ya tienen identidad guardada, así que el candado no las toca.

3. **¿Por qué es coherente con la tesis?**
   Porque pone en práctica el concepto: Genevieve es para obra humana y la IA solo ayuda a mostrarla. La decisión de quién entra también es humana.

---

## Paso 32 — Subtítulos automáticos de la voz, sin llenar la memoria

**Fecha:** 7 de noviembre de 2026
**Fase:** Prototipo integrado alojado (PWA): calidad de la edición
**Estado:** ✅ Whisper local y cuantizado (faster-whisper, modelo `base`) · ✅ en un proceso aparte que libera su memoria · ✅ una sola pista de subtítulos al dibujar · ✅ en ediciones y montajes · ✅ se pide y se puede apagar · ✅ 11 pruebas nuevas · ✅ 858 pruebas · **0 tokens, $0** · ✅ commit `5d4ee73`.

### 1. Objetivo en lenguaje sencillo

Los subtítulos son lo más pedido en reels: mucha gente ve videos sin sonido. La autora pidió agregarlos sin llenar la memoria del servidor (1.8 GB, donde ffmpeg ya llega a ~620 MB). Ahora Genevieve puede escuchar lo que la artista *dice* en el fragmento usado y ponerlo en pantalla en frases cortas. Solo transcribe: no inventa, no resume y no traduce.

### 2. Conceptos nuevos

- **Reconocimiento de voz (ASR).** Convertir audio hablado en texto. Whisper es un modelo abierto de OpenAI (licencia MIT).
- **Cuantización (int8).** Guardar los números del modelo con menos precisión (8 bits en vez de 32): ~4 veces menos memoria, con casi la misma calidad.
- **VAD (detección de voz).** Saltarse los silencios para no procesarlos.
- **Aislamiento por proceso.** Correr algo pesado en otro proceso del sistema operativo: cuando termina, toda su memoria vuelve al sistema, garantizado.
- **Concat demuxer de imágenes.** Una lista de imágenes, cada una con su duración, que ffmpeg lee como un solo video, de una imagen a la vez.

### 3. Componente creado y relación con la arquitectura

```text
Herramienta de edición (subtitles=True)
  └► subtitles.transcribe(fragmento EXACTO de la receta)
        ├► ffmpeg: solo ese fragmento, 16 kHz mono (~2 MB por minuto)
        ├► candado de archivo (nunca dos transcripciones a la vez)
        ├► PROCESO APARTE: python -m genevieve.subtitles → Whisper base int8 → palabras con tiempo (JSON)
        │     (al terminar, su memoria vuelve al sistema; nunca coincide con el render)
        ├► group_words: frases cortas (≤ 32 caracteres, ≤ 2.8 s, cortes en pausas y puntos)
        └► caché en media/analysis/
  └► receta.captions ─► render: UNA pista (concat de franjas PNG) ─► overlay ─► MP4
```

### 4. Archivos creados o modificados

| Archivo | Cambio |
|---|---|
| `src/genevieve/subtitles.py` | **Nuevo.** `Caption`, `transcribe` (proceso aparte, candado, caché), `group_words`, `shift`. |
| `src/genevieve/edits.py` | `captions` en la receta; operación `subtitles`; solo si el video conserva la voz; franjas y pista única (`render_caption_strip`, `caption_track_input`, `caption_overlay`). |
| `src/genevieve/montage.py` | `ClipChoice.captions`; las frases de cada clip se mueven a donde empieza en el reel; pista en la pasada final. |
| `src/genevieve/mcp_server.py` | Parámetro `subtitles` en `plan_edit`, `apply_edit` y `assemble_reel`; se escucha exactamente el fragmento de la receta. |
| `pyproject.toml`, `requirements.lock`, `Dockerfile` | Extra `[voz]` con versiones fijas; el modelo `base` va dentro de la imagen; `HF_HUB_OFFLINE=1`. |
| `docs/GENEVIEVE_TERCEROS.md` | Licencias nuevas (todas MIT, BSD o Apache). |
| `tests/test_subtitulos.py` | **Nuevo.** 11 pruebas. |

### 5. Explicación del código y decisiones importantes

- **Memoria medida en la Mac** (60 s de audio, sin filtro de silencios: el peor caso), cada modelo en su propio proceso:

  | Modelo | Memoria máxima | Tiempo |
  |---|---|---|
  | tiny | 304 MB | 23 s |
  | **base** | **394 MB** | **19 s** |
  | small | 732 MB | 64 s |

  Se eligió `base`: casi la misma memoria que `tiny` y bastante mejor en español. `small` dejaría el servidor al límite.
- **Nunca al mismo tiempo que ffmpeg.** La transcripción termina (y su proceso muere) antes de que empiece el render. El pico del servidor sigue siendo el de ffmpeg, no la suma.
- **Una sola pista, no una entrada por frase.** Con 30 frases, 30 imágenes de 1080x1920 en memoria serían ~240 MB. Como una lista con duraciones, ffmpeg decodifica una franja a la vez, así que la memoria no crece con el número de frases. Una prueba lo verifica: 12 frases y una sola entrada `concat`.
- **Se pide, no es automático.** En un reel de música, la letra en pantalla puede no ser lo que la artista quiere. La descripción de la herramienta le dice al modelo cuándo usarlos (cuando habla a cámara, o si ella lo pide).
- **Solo si queda la voz.** Si el video final reemplaza el sonido por música, no tiene sentido subtitular una voz que no se oye.
- **El modelo va dentro de la imagen.** Se descarga al construirla, así que el servidor nunca sale a internet mientras atiende a una artista, y el audio jamás sale del servidor.
- **Si falla, la edición sigue.** Sin Whisper o con un error, se edita sin subtítulos y se dice por qué en las notas de la receta.

### 6. Flujo de datos

1. El modelo pide `apply_edit(..., subtitles=True)`.
2. Se planea la receta y se toma su fragmento exacto.
3. Se extrae ese audio y Whisper lo escucha en un proceso aparte.
4. Las palabras se agrupan en frases y se guardan en la receta.
5. Al dibujar, las frases se vuelven una pista de franjas sobre el video, al 64 % del alto (lejos del pie de foto de Instagram y del texto de la receta).

### 7. Comandos utilizados

```bash
.venv/bin/pip install faster-whisper            # MIT; también CTranslate2, onnxruntime, PyAV
python medir.py base ruido.wav                  # medición de memoria (carpeta temporal)
.venv/bin/python -m pytest -v tests/test_subtitulos.py
```

### 8. Pruebas realizadas y resultados observados

| Prueba | Resultado |
|---|---|
| Agrupar palabras | Frases por largo, duración, pausa y punto; ninguna pisa a la siguiente |
| Una palabra suelta | Dura al menos 0.6 s para alcanzar a leerse |
| Receta | Se guarda, se describe, se apaga; las recetas viejas se leen |
| Sin voz original o video mudo | Sin subtítulos, y lo dice |
| Render con 12 frases | 1080x1920 con audio; UNA sola entrada de subtítulos |
| Montaje | Cada frase va donde empieza su clip y se corta al final del clip |
| Sin Whisper | Error claro y la edición sigue |
| Proceso aparte y caché | Se llama una sola vez; la segunda vez se lee la caché |

### 9. Decisiones técnicas y alternativas

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| faster-whisper `base` int8 | `small` | El doble de memoria y 3 veces más lento. |
| Proceso aparte | Cargar el modelo en el worker | La memoria de un modelo cargado no siempre vuelve al sistema; un proceso que termina, sí. |
| Franjas PNG en una pista | Filtro `subtitles` (libass) | Misma tipografía y estilo que el texto de Genevieve, y el FFmpeg de la Mac no siempre trae libass. |
| Subtítulos a pedido | Siempre | No toda artista quiere la letra de su canción en pantalla. |
| Transcripción local | Servicio de voz en la nube | Costo cero y la voz de la artista nunca sale del servidor. |

### 10. Limitaciones, riesgos y pendientes

- **No se pudo medir la precisión en español en la Mac** (el comando `say` no funciona en este entorno). Hay que comprobarla con un video real de la autora en el servidor.
- **La imagen de Docker crece** ~350 MB (modelo y bibliotecas); el servidor tiene 21 GB libres.
- **Transcribir 30 s de voz tarda** unos 10–20 s más por edición.
- **Whisper puede equivocarse** con nombres propios o en lugares con mucho ruido. La artista revisa la propuesta antes de publicar, como siempre.

### 11. Cómo reproducir y comprobar

```bash
.venv/bin/python -m pytest -v tests/test_subtitulos.py
```

### 12. Glosario incremental

| Término | Significado |
|---|---|
| ASR | Reconocimiento automático de voz. |
| Cuantización | Guardar un modelo con números de menos bits para que use menos memoria. |
| VAD | Detección de actividad de voz: ignorar los silencios. |
| Caché | Resultado guardado para no repetir un trabajo caro. |

### 13. Preguntas de comprensión

1. **¿Por qué un proceso aparte y no una función normal?**
   Porque cuando un proceso termina, el sistema operativo recupera toda su memoria. Así el modelo nunca compite con ffmpeg.

2. **¿Por qué una sola pista y no una imagen por frase?**
   Porque ffmpeg mantendría todas las imágenes en memoria. Como pista, lee una a la vez y la memoria queda constante.

3. **¿Los subtítulos cruzan la línea de "no crear"?**
   No: son las palabras que la artista dijo, en el orden en que las dijo.

---

## Paso 33 — Mejora continua en modo seguro: Genevieve propone, la creadora decide

**Fecha:** 7 de noviembre de 2026
**Fase:** Prototipo integrado alojado (PWA): mejora supervisada
**Estado:** ✅ parámetros con topes, versiones y vuelta atrás · ✅ banco de pruebas con respuesta conocida · ✅ búsqueda automática · ✅ compuerta sin retrocesos y con casos protegidos · ✅ panel de aprobación · ✅ señales de uso agregadas · ✅ 11 pruebas nuevas · ✅ 858 pruebas · **0 tokens, $0** · ✅ commit `5d4ee73`.

### 1. Objetivo en lenguaje sencillo

La autora pidió empezar con un tipo de *recursive self-improvement* "en modo seguro, que no arriesgue todo el trabajo". La versión de este paso es la siguiente:
- Genevieve **mide su propia calidad de edición** con un banco de pruebas fijo.
- **Busca sola** mejores valores para sus parámetros y los propone.
- **Solo la autora puede aprobarlos.**
- Cada versión aprobada se vuelve la base de la siguiente búsqueda (por eso es recursiva) y siempre se puede volver atrás.

### 2. Conceptos nuevos

- **Auto-mejora recursiva.** Un sistema que mejora el proceso con el que se mejora a sí mismo. Sin control, es arriesgado: puede optimizar la métrica equivocada o empeorar en silencio.
- **Mejora supervisada (human-in-the-loop).** El sistema propone y una persona aprueba.
- **Banco de pruebas con verdad conocida.** Se parte de escenas limpias y se estropean a propósito; como se sabe cómo debían verse, el error se puede medir.
- **Compuerta de no regresión.** Una mejora del promedio no basta: ningún caso puede empeorar de más.
- **Ley de Goodhart.** "Cuando una medida se vuelve objetivo, deja de ser una buena medida." Por eso hay casos que castigan la sobre-edición.

### 3. Componente creado y relación con la arquitectura

```text
tuning.py   parámetros con topes FIJOS en el código ─► versiones v0001… (archivos) ─► active.json
                 ▲ aprobar / volver atrás                       │ la edición los lee en cada trabajo
                 │                                              ▼
/admin/mejoras ◄─ propuesta PROP-… ◄─ compuerta ◄─ búsqueda ◄─ banco (9 casos + reel de 2 clips)
   (la creadora)    (pendiente)        sin retrocesos   por coordenadas   escenas sintéticas, error conocido
```

### 4. Archivos creados o modificados

| Archivo | Cambio |
|---|---|
| `src/genevieve/tuning.py` | **Nuevo.** 5 parámetros de color con topes; versiones atómicas; activar, volver atrás, valores de fábrica. |
| `src/genevieve/self_improve.py` | **Nuevo.** Banco determinista, `evaluate`, `search`, `passes_gate`, `propose`, `decide`, `usage_signals`. |
| `src/genevieve/color_grade.py` | `standard()` y `current_strength()` leen la versión activa; `plan_grade` la usa por omisión. |
| `src/genevieve/edits.py`, `montage.py` | Usan el estándar y la fuerza en uso (antes eran constantes). |
| `src/genevieve/web.py`, `admin_mejoras.html` | Panel: valores en uso, buscar, aprobar, descartar, volver a una versión, valores de fábrica, señales. |
| `src/genevieve/static/app.css` | Tablas del panel. |
| `tests/test_mejora_continua.py` | **Nuevo.** 11 pruebas. |

### 5. Explicación del código y decisiones importantes

- **Qué puede cambiar.**
  - Solo números: la fuerza de la corrección de color, cuánto se igualan los clips de un reel, y el contraste, la saturación y la calidez de la meta.
  - Cada uno tiene topes conservadores escritos en el código, que la búsqueda no puede mover. Incluso el peor valor permitido sigue siendo una edición sobria.
  - Nunca cambia código.
- **El banco.**
  - **Casos a corregir:** 9 escenas sintéticas con semillas fijas, así que el banco da siempre los mismos números. Seis están estropeadas: azulada, cálida, verdosa, lavada, apagada y chillona.
  - **Casos que NO deben tocarse** (protegidos): una imagen que ya está bien, una en blanco y negro a propósito y un escenario con luz roja a propósito.
  - **Reel:** dos clips de la misma escena, uno oscuro y uno claro, que deben quedar parejos.
  - Corre en ~7 s, con Pillow y sin codificar video.
- **La compuerta.**
  - Para salir, una propuesta debe bajar el error total al menos un 2 %.
  - Ningún caso puede empeorar más de 10 % (más un margen mínimo).
  - Los casos protegidos, casi nada: 2 %.
  - La búsqueda compara cada paso contra la versión activa, para que muchos pasos pequeños no empeoren un caso poco a poco.
- **El primer hallazgo** sobre los valores de fábrica fue honesto: Genevieve cambiaba un 6 % una imagen que ya estaba bien (sobre-edición). La búsqueda encontró una versión con 8 % menos error total. Corrige un poco más la dominante (fuerza 0.6 → 0.7), apunta a una saturación más sobria (0.30 → 0.26) e iguala más los clips de un reel (0.8 → 0.95), que pasan a parecerse mucho más (de 0.072 a 0.045). Además respeta los casos intencionales. La primera versión de la compuerta dejaba pasar una propuesta que empeoraba 13 % el escenario rojo; por eso se agregaron los casos protegidos.
- **Decidir.**
  - Aprobar crea una versión nueva, completa, con quién la aprobó y por qué.
  - Una propuesta hecha sobre otra versión ya no se puede aprobar: hay que volver a medir sobre la actual, para no aprobar a ciegas.
  - Descartar la deja en el historial.
- **Señales de uso.** El panel cuenta cuántos trabajos terminaron en cada estado en 30 días, entre todas las cuentas. No lee pedidos ni obras.

### 6. Flujo de datos

1. La autora pulsa "Buscar mejoras" (o se corre `python -m genevieve.self_improve`).
2. Se mide el banco con la versión activa y se buscan variaciones dentro de los topes.
3. Si una pasa la compuerta, se guarda como propuesta pendiente: nada cambia todavía.
4. La autora ve el antes y el después por caso y la aprueba o la descarta.
5. Aprobada, la edición la usa desde el siguiente trabajo, sin reiniciar. Siempre puede volver a cualquier versión o a los valores de fábrica.

### 7. Comandos utilizados

```bash
.venv/bin/python -m genevieve.self_improve        # solo propone
.venv/bin/python -m pytest -v tests/test_mejora_continua.py
```

### 8. Pruebas realizadas y resultados observados

| Prueba | Resultado |
|---|---|
| Topes | Ni a mano ni la búsqueda los cruzan |
| Sin versión o con archivo dañado | Valores de fábrica |
| Versiones | Se crean, se activan y se vuelve a fábrica sin borrar el historial |
| La edición usa la versión activa | Con fuerza 0.3, corrige menos |
| Banco | Determinista |
| Compuerta | Rechaza una "mejora" que borra el carácter del escenario rojo |
| Proponer | No cambia la versión activa; aprobar sí |
| Propuesta vieja | No se aprueba si la versión activa cambió |
| Id malicioso | No lee otros archivos |
| Panel | 404 para otra artista; exige token; buscar, aprobar y volver a fábrica funcionan |

### 9. Decisiones técnicas y alternativas

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Ajustar parámetros con topes | Que un modelo reescriba su código | El riesgo sería ilimitado y no se podría auditar. |
| Banco con verdad conocida | Optimizar las aprobaciones de las artistas | Pocas decisiones y mucho ruido; además usaría sus datos. |
| Aprobación humana obligatoria | Adoptar sola si mejora | La autora pidió control; el banco es una aproximación al gusto real, no el gusto real. |
| Búsqueda por coordenadas | Optimización más compleja | Pocos parámetros, resultados explicables y rápidos. |
| Versiones en archivos | Tabla en la base | Son legibles, entran en las copias de seguridad y no requieren migración. |

### 10. Limitaciones, riesgos y pendientes

- **El banco es una aproximación.** Escenas sintéticas no son obra real; un número mejor no garantiza que a una artista le guste más. Por eso decide la autora.
- **Por ahora solo cubre el color.** Siguientes candidatos: cortes, subtítulos, encuadre.
- **Las señales de uso todavía no alimentan el banco.** El siguiente paso sería convertir fallos frecuentes en casos nuevos, siempre sintéticos.
- **La búsqueda corre a pedido**, no programada.

### 11. Cómo reproducir y comprobar

```bash
.venv/bin/python -m pytest -v tests/test_mejora_continua.py
```

### 12. Glosario incremental

| Término | Significado |
|---|---|
| Auto-mejora recursiva | Un sistema que mejora el proceso con el que se mejora. |
| Human-in-the-loop | Una persona aprueba cada decisión importante del sistema. |
| Compuerta de no regresión | Regla que impide aceptar un cambio que empeora algo que ya funcionaba. |
| Ley de Goodhart | Optimizar una medida la vuelve menos confiable como medida. |
| Búsqueda por coordenadas | Mejorar un parámetro a la vez, probando un paso arriba y uno abajo. |

### 13. Preguntas de comprensión

1. **¿Qué hace "segura" esta auto-mejora?**
   Solo cambia números dentro de topes fijos, nunca su código. Cada propuesta pasa una compuerta sin retrocesos, nada se usa sin aprobación humana y siempre se puede volver atrás.

2. **¿Por qué hay casos que "no deben cambiar"?**
   Para que la búsqueda no aprenda a "corregir" lo que la artista hizo a propósito. Es la ley de Goodhart aplicada.

3. **¿En qué sentido es recursiva?**
   Cada versión aprobada es el punto de partida de la siguiente búsqueda, y las señales de uso indican qué casos agregar al banco.

---

### Despliegue de los Pasos 31–33 (7 de noviembre de 2026)

- Mismo método de siempre: `git archive 5d4ee73` → `scp` → `docker compose up -d --build` (1 min 46 s en el servidor ARM).
- `migrate` aplicó `0002 -> 0003` (tabla `access_requests`). Las cuentas existentes no se tocaron.
- Se agregó `GENEVIEVE_ADMIN_EMAILS` al `.env` del servidor como una línea nueva, sin leer ni mostrar el resto del archivo.
- Verificado en producción:
  - `/lista-de-espera` responde 200 y muestra el compromiso "100 % humana".
  - `/entrar` muestra "¿Primera vez?".
  - `/admin/*` sin sesión responde 404, como debe.
- Whisper `base` carga sin internet (`HF_HUB_OFFLINE=1`) en ARM. Con 5 s de audio, el proceso aparte llegó a un pico de **329 MB** en 2.3 s.
- La imagen pasó de 1.21 GB a 1.93 GB. Disco: 19 GB libres.
- Pendiente: probar la precisión en español con un video real de la creadora.

---

## Paso 34 — Dirección visual "Margen": la obra al centro, la IA anota al lado

**Fecha:** 7 de noviembre de 2026
**Fase:** Prototipo integrado alojado (PWA): identidad visual
**Estado:** ✅ fuentes OFL servidas desde el propio servidor (~88 KB) · ✅ nota al margen (`.nota`) · ✅ propuesta con columna de margen en pantallas anchas · ✅ mismos colores de marca y contraste AA · ✅ claro y oscuro revisados en capturas · ✅ 858 pruebas · **0 tokens, $0** · ✅ commit `47baa61` · ✅ desplegado el 7 de noviembre (las fuentes cargan en producción).

### 1. Objetivo en lenguaje sencillo
La creadora notó que la app se veía genérica, "hecha por IA". El objetivo era darle una identidad propia sin volverla sobreestimulante. Elegimos la dirección **"Margen"**: la obra de la artista va al centro y en grande, y Genevieve solo escribe **notas al margen**, en letra de máquina y en voz baja. Así la interfaz misma dibuja el concepto de la tesis: la convivencia entre la IA y lo propio del ser humano, donde lo humano tiene la voz principal.

### 2. Conceptos nuevos
- **`@font-face` y woff2:** cómo una página usa una fuente propia. woff2 es el formato comprimido para la web.
- **Licencia OFL (SIL Open Font License):** permite usar, incrustar y redistribuir la fuente gratis, también con fines comerciales. Solo pide conservar el aviso de licencia y no venderla sola.
- **Autoalojar fuentes:** se sirven desde nuestro dominio en lugar de Google Fonts. Así se respeta la CSP (`default-src 'self'`) y nadie de afuera ve quién abre la app.
- **`font-display: swap`:** mientras la fuente baja, se muestra la del sistema. El texto nunca queda invisible.
- **Selector `:lang()`:** la firma de la nota cambia de idioma solo con CSS ("G. ANOTA" / "G. NOTES").

### 3. Componente creado y relación con la arquitectura
- Un componente nuevo en `app.css`: **`.nota`**, la voz de Genevieve. Lleva IBM Plex Mono, texto tenue, una línea rosa arena a la izquierda y la firma "G. ANOTA".
- **`.con-margen`:** en pantallas de 900 px o más, una cuadrícula con la obra a la izquierda y una columna de notas de 13 rem a la derecha. En el teléfono, la nota va debajo de la obra.
- Nada cambia en el servidor ni en los datos: es solo presentación (CSS y plantillas).

### 4. Archivos creados o modificados
- `src/genevieve/static/fonts/` (nuevo):
  - Fraunces 400, 500 y 400 cursiva;
  - IBM Plex Mono 400 y 500;
  - las dos licencias OFL.
- `src/genevieve/static/app.css`: fuentes, esquinas casi rectas, títulos más grandes, marcatexto, `.nota`, `.con-margen`, cifras sin cajas, etiquetas, conversación y "Qué hizo" con la letra de Genevieve.
- `src/genevieve/templates/propuesta.html`: la obra y el pie a la izquierda; "por qué te lo propone", qué tan segura está y el sonido, juntos en la nota al margen.
- `src/genevieve/templates/inicio.html`: antetítulo "Tu estudio"; la frase de Genevieve pasa a ser nota.
- `src/genevieve/static/sw.js`: caché `genevieve-v10`, para que los teléfonos bajen el diseño nuevo.
- `src/genevieve/locales/en.json`: "Tu estudio" → "Your studio".
- `docs/GENEVIEVE_BRAND.md` y `docs/GENEVIEVE_TERCEROS.md`: la tipografía, la dirección "Margen" y las licencias.

### 5. Explicación del código y decisiones importantes
- **Dos familias, no tres.** Fraunces da el carácter editorial a títulos, marca y cifras. Plex Mono distingue la voz de la IA. El texto de la interfaz sigue en la fuente del sistema, la más legible en cada teléfono y sin descargas.
- **Solo el subconjunto latino** (español, inglés y la mayoría de lenguas europeas). Para otros alfabetos queda la fuente del sistema.
- **Los colores no cambiaron:** rosa arena, rosa bebé, rosa profundo y champaña siguen en `design_tokens.py`. Por eso el modo oscuro y los acentos de Ajustes siguen funcionando, con su contraste probado.
- **Esquinas de 4 px** en bloques y obra, como una foto impresa. Los botones siguen en píldora, que es lo suave de la marca.
- **Filete doble** bajo la barra (`border-bottom: 3px double`): un detalle editorial sin degradados.

### 6. Flujo de datos
Navegador → `/static/app.css` → `@font-face` pide `/static/fonts/*.woff2` al mismo servidor → el teléfono los guarda. No hay llamadas a terceros ni a la IA.

### 7. Comandos utilizados
- Versiones y licencias, consultadas en el registro de npm: `@fontsource/fraunces` 5.3.0 y `@fontsource/ibm-plex-mono` 5.3.0, ambas OFL-1.1.
- Descarga fija de cada woff2 y de la licencia desde jsDelivr (`@5.3.0`).
- `.venv/bin/python -m pytest -q tests/test_review.py tests/test_design.py tests/test_i18n.py tests/test_legal.py tests/test_pwa.py tests/test_navegacion.py`

### 8. Pruebas realizadas y resultados observados
- **173 pasaron** en las pruebas de diseño (contraste AA de todas las combinaciones), idiomas, legales (nada de terceros, ni siquiera fuentes), PWA, navegación y revisión de propuestas.
- **Vista previa local** con una artista de prueba y el modelo falso, revisada en capturas:
  - inicio en el teléfono, en claro;
  - propuesta en el teléfono, en oscuro;
  - propuesta en computadora, con las notas al margen.

### 9. Decisiones técnicas y alternativas
- Se descartaron **"Partitura" sola** (sobria, pero sin un concepto propio) y **"Camerino"** (oscura y teatral, con riesgo de sobreestimular). "Margen" lleva la tipografía de Partitura.
- Se eligió **Fontsource** en lugar de Google Fonts en tiempo de ejecución por privacidad y por la CSP. Son los mismos archivos, empaquetados con su licencia y con versión fija.

### 10. Limitaciones, riesgos y pendientes
- Faltan por pasar al estilo "Margen" otras pantallas: biblioteca, calendario y perfil. Ya heredan las fuentes, las esquinas y las etiquetas.
- No se probó en un iPhone real: solo con la emulación del navegador.
- Más adelante, "Camerino" puede volver como tema oscuro opcional.

### 11. Cómo reproducir y comprobar
Abre cualquier propuesta. En el teléfono, "G. ANOTA" aparece bajo la obra; en una pantalla ancha, a la derecha. En las herramientas del navegador, la pestaña Red solo muestra peticiones a nuestro dominio.

### 12. Glosario incremental
- **OFL:** licencia libre para fuentes.
- **woff2:** formato comprimido de fuentes para la web.
- **Autoalojar:** servir un recurso desde el propio servidor.
- **Nota al margen:** el componente donde habla la IA, separado de la obra.

### 13. Preguntas de comprensión
1. **¿Por qué la IA habla en otra letra?**
   Para que la artista siempre sepa quién dice qué: lo suyo en grande y lo de la IA anotado. Es transparencia hecha diseño.
2. **¿Por qué no usar Google Fonts?**
   La CSP no deja cargar nada de terceros, y Google vería cada visita. Autoalojarlas cuesta 88 KB y nada más.
3. **¿Qué pasa si las fuentes no cargan?**
   Gracias a `font-display: swap` se ve la fuente del sistema, y la app funciona igual.

---

## Paso 35 — Con lista de espera, un correo sin acceso ya no recibe enlace

**Fecha:** 7 de noviembre de 2026
**Fase:** Prototipo integrado alojado (PWA): corrección de seguridad
**Estado:** ✅ no se envía correo sin cuenta ni lugar aprobado · ✅ misma página en los dos casos · ✅ los intentos se cuentan igual · ✅ 3 pruebas nuevas y 2 adaptadas · ✅ 861 pruebas · **0 tokens, $0** · ✅ commit `38e1f82` · ✅ desplegado el 7 de noviembre (comprobado con un correo reservado: misma página, ningún envío).

### 1. Objetivo en lenguaje sencillo
La creadora lo encontró al probar: con un correo no registrado, igual le llegaba el enlace para entrar. El candado del Paso 31 frenaba al **usar** el enlace (no se creaba la cuenta), pero el correo se **enviaba** de todos modos. Eso confundía y además permitía que cualquiera usara el formulario para mandar correos de Genevieve al buzón de otra persona. Ahora, con la lista de espera activa, solo se manda a correos con cuenta o con su lugar aprobado.

### 2. Conceptos nuevos
- **Defensa en profundidad:** dos candados independientes, uno al pedir el enlace y otro al usarlo. Si uno fallara, el otro sigue protegiendo.
- **Enumeración de cuentas:** averiguar qué correos están registrados mirando si la respuesta cambia. Por eso la página es idéntica en los dos casos.
- **Abuso del formulario:** usar el envío de enlaces para molestar a terceros. Los límites por correo y por IP se aplican también cuando no se envía nada.

### 3. Componente creado y relación con la arquitectura
- `auth.may_sign_in(engine, email)`: devuelve verdadero si el correo tiene identidad de correo (toda cuenta la tiene, también las de Google) o si su lugar fue aprobado.
- `auth.request_login_link(..., require_approval)`: cuenta los intentos como siempre. Si no hay acceso, devuelve `None` sin crear enlace.
- `web.send_link`: con `None` no envía nada y muestra la misma página "Revisa tu correo".

### 4. Archivos creados o modificados
- `src/genevieve/auth.py`
- `src/genevieve/web.py`
- `src/genevieve/templates/correo_enviado.html`: con lista de espera dice "Si tu correo ya tiene acceso…" e invita a pedir lugar.
- `src/genevieve/locales/en.json`
- `tests/test_lista_de_espera.py`

### 5. Explicación del código y decisiones importantes
- La revisión ocurre **después** de contar los intentos. Así, alguien que intenta mucho con correos sin acceso choca con el mismo límite (5 por correo y 20 por IP) que con correos reales.
- No se crea el registro del enlace si no se va a enviar: no queda nada inútil en la base.
- El candado al usar el enlace (Paso 31) se queda como segunda protección.

### 6. Flujo de datos
Formulario → `request_login_link` cuenta los intentos → ¿tiene cuenta o lugar aprobado?
- **Sí:** se crea el enlace y se manda el correo → "Revisa tu correo".
- **No:** no se crea enlace ni se manda nada → la misma página "Revisa tu correo".

### 7. Comandos utilizados
- `.venv/bin/python -m pytest -q tests/test_lista_de_espera.py`
- La suite completa.

### 8. Pruebas realizadas y resultados observados
- Nuevas:
  - `test_sin_acceso_no_se_manda_ningun_correo`: el buzón no cambia, y la página es idéntica byte a byte a la de una cuenta existente.
  - `test_sin_acceso_los_intentos_se_cuentan_igual`: el sexto intento da 429.
  - `test_un_lugar_aprobado_si_recibe_su_enlace`.
- Adaptadas:
  - "un correo nuevo no crea cuenta": ahora prueba el segundo candado con un enlace creado directamente.
  - "rechazar": a un correo rechazado ya no le llega nada.
- Resultado: 21 de 21 en lista de espera.

### 9. Decisiones técnicas y alternativas
- Se descartó mandar un correo de "aún no tienes acceso": seguiría permitiendo enviar correos a cualquier buzón.
- Se descartó decir en pantalla "ese correo no está registrado": revelaría quién tiene cuenta.

### 10. Limitaciones, riesgos y pendientes
Una persona nueva que no lee la pantalla podría esperar un correo que no llegará. Por eso la página la invita a pedir su lugar.

### 11. Cómo reproducir y comprobar
En meetgenevieve.com, pide un enlace con un correo que no esté registrado: aparece "Revisa tu correo" con la invitación a la lista de espera y no llega nada. Con tu correo, sí llega.

### 12. Glosario incremental
- **Enumeración:** descubrir cuentas por diferencias en las respuestas.
- **Defensa en profundidad:** varias capas de protección independientes.

### 13. Preguntas de comprensión
1. **¿Por qué no decirle a la persona que su correo no está registrado?**
   Porque cualquiera podría usarlo para saber quién usa Genevieve.
2. **¿Por qué seguir contando intentos si no se envía nada?**
   Para que el formulario no sirva como herramienta de prueba masiva.

---

## Paso 36 — Los reels de varios clips con subtítulos vuelven a verse en el iPhone

**Fecha:** 7 de noviembre de 2026
**Fase:** Prototipo integrado alojado (PWA): corrección de reproducción
**Estado:** ✅ causa encontrada y reproducida · ✅ prueba que falla sin la corrección (nivel 61) y pasa con ella · **0 tokens, $0** · ✅ commit `1efd9cb` · ✅ desplegado el 7 de noviembre · ✅ el reel afectado se reparó sin recodificar (`h264_metadata=level=40`: nivel y avcC en 40, decodifica completo).

### 1. Objetivo en lenguaje sencillo
La creadora no podía ver su último reel en el iPhone: Safari mostraba el ícono de video roto. El archivo existía y se servía bien (respuestas 206 por rangos). El problema estaba en cómo se codificó.

### 2. Conceptos nuevos
- **Nivel H.264 (level):** una etiqueta dentro del video que dice cuánta potencia necesita el decodificador (tamaño × cuadros por segundo). El iPhone se niega a reproducir niveles muy altos.
- **Cuadros por segundo (fps) y base de tiempo:** si ffmpeg no sabe a qué ritmo van los cuadros, usa la base de tiempo del contenedor. En MKV es 1/1000, así que el codificador supone 1000 cuadros por segundo.

### 3. Componente modificado y relación con la arquitectura
- `montage.render_montage`, en la pasada final de video: ahora fija `fps=30` antes de codificar.

### 4. Archivos creados o modificados
- `src/genevieve/montage.py`
- `tests/test_subtitulos.py`: dos pruebas nuevas que leen el nivel del MP4 (registro `avcC`).

### 5. Explicación del código y decisiones importantes
- El reel afectado (montaje de 2 clips con subtítulos, Paso 32) salió en nivel **6.1**. Los anteriores, sin subtítulos, salieron en 4.0.
- Al superponer la pista de subtítulos (imágenes por concat demuxer) sobre el video unido en MKV, el filtro `overlay` dejaba el ritmo "desconocido". libx264 tomó 1000 fps y eligió el nivel 6.1.
- Con `fps=30` el ritmo vuelve a ser conocido y el nivel queda en 4.0. El montaje ya trabajaba a 30 fps, así que no se pierde ni se duplica ningún cuadro.

### 6. Flujo de datos
Clips a 30 fps → unidos copiando (MKV) → texto y subtítulos encima → **fps=30** → libx264 (nivel 4.0) → MP4 que Safari reproduce.

### 7. Comandos utilizados
- `ffprobe` en el servidor, solo sobre los metadatos del video (códec, nivel, fps).
- Una reproducción con video sintético en el servidor: MKV + pista de subtítulos daba 61; con `fps=30`, 40.
- `.venv/bin/python -m pytest -q tests/test_subtitulos.py tests/test_montage.py`

### 8. Pruebas realizadas y resultados observados
- `test_un_montaje_con_subtitulos_se_puede_ver_en_el_iphone`: antes de la corrección falló con `assert 61 <= 42`.
- `test_un_video_con_subtitulos_se_puede_ver_en_el_iphone`: el video de un solo clip ya estaba bien y queda vigilado.

### 9. Decisiones técnicas y alternativas
- Se descartó forzar `-level 4.0` sin corregir el ritmo: sería poner una etiqueta falsa.
- Se descartó dejar de usar MKV en la unión: hace falta para copiar audio PCM sin recodificar (Paso 28).

### 10. Limitaciones, riesgos y pendientes
El reel que ya estaba hecho se reparó con autorización de la creadora, cambiando solo la etiqueta (`h264_metadata=level=40`). Ojo: `level=4.0` deja el valor en 4, no en 40; hay que dar el level_idc exacto. Safari puede tener guardada hasta una hora la respuesta anterior (`Cache-Control: max-age=3600`).

### 11. Cómo reproducir y comprobar
Pide un reel de varios clips con tu voz: debe reproducirse en Safari del iPhone. En el servidor, `ffprobe` debe mostrar `level=40`.

### 12. Glosario incremental
- **avcC:** la caja del MP4 que guarda la configuración de H.264; su cuarto byte es el nivel (40 = 4.0).

### 13. Preguntas de comprensión
1. **¿Por qué la computadora sí podía reproducirlo y el iPhone no?**
   Porque los decodificadores de escritorio aceptan niveles altos y el del iPhone tiene un límite.
2. **¿Por qué el video de un solo clip no tenía el problema?**
   Porque su entrada es un MP4 con ritmo conocido; el problema solo aparecía con la unión en MKV.

---

## Paso 37 — Las fuentes del diseño "Margen" se sirven como fuentes

**Fecha:** 7 de noviembre de 2026
**Fase:** Prototipo integrado alojado (PWA): corrección de diseño
**Estado:** ✅ causa encontrada en producción · ✅ prueba nueva · **0 tokens, $0** · ✅ commit `e11b11b` · ✅ desplegado el 7 de noviembre (las fuentes salen como `font/woff2`).

### 1. Objetivo en lenguaje sencillo
La creadora no veía el diseño nuevo en su iPhone. El CSS del Paso 34 sí estaba publicado, pero las fuentes (Fraunces e IBM Plex Mono) salían con un tipo de archivo genérico. Safari puede ignorarlas y usar las letras del sistema, que se parecen bastante.

### 2. Conceptos nuevos
- **Tipo MIME (Content-Type):** la etiqueta que dice al navegador qué es un archivo. Para una fuente WOFF2 es `font/woff2`.
- **nosniff:** cabecera de seguridad que le pide al navegador no adivinar el tipo. Si la etiqueta está mal, el archivo se puede rechazar.

### 3. Componente modificado y relación con la arquitectura
- `web.py` registra `.woff2` como `font/woff2` antes de montar `/static`, que se sirve con StaticFiles de Starlette.

### 4. Archivos creados o modificados
- `src/genevieve/web.py`
- `tests/test_pwa.py`: `test_las_fuentes_se_sirven_como_fuentes`.

### 5. Explicación del código y decisiones importantes
- StaticFiles decide el tipo con `mimetypes`. En la Mac se conoce `.woff2`, pero en la imagen de Docker no: `mimetypes.guess_type("a.woff2")` da `(None, None)`.
- Se registra el tipo en el código, no en el sistema operativo de la imagen: así funciona igual en cualquier máquina.

### 6. Flujo de datos
Safari pide la fuente → StaticFiles responde con `font/woff2` y `nosniff` → Safari la usa.

### 7. Comandos utilizados
- `curl -sI https://meetgenevieve.com/static/fonts/fraunces-latin-400-normal.woff2`
- `.venv/bin/python -m pytest -q tests/test_pwa.py tests/test_design.py`

### 8. Pruebas realizadas y resultados observados
La prueba nueva exige `font/woff2`. En la Mac pasaría incluso sin el cambio; en el servidor es donde importa, y ahí se comprueba después del despliegue.

### 9. Decisiones técnicas y alternativas
Se descartó quitar `nosniff`: protege contra archivos disfrazados.

### 10. Limitaciones, riesgos y pendientes
No es seguro que esta sea la única razón por la que no se notaba el diseño. El estilo de notas solo se aplicó en Inicio y en Propuesta; Biblioteca, Calendario y Perfil siguen pendientes.

### 11. Cómo reproducir y comprobar
`curl -sI` a una fuente debe mostrar `content-type: font/woff2`. En el iPhone, los títulos se ven en Fraunces y las etiquetas en mono.

### 12. Glosario incremental
- **WOFF2:** formato comprimido de fuentes para la web.

### 13. Preguntas de comprensión
1. **¿Por qué en la computadora sí se veía?**
   Chrome es más tolerante con el tipo de las fuentes, y las pruebas locales corren en la Mac, que conoce `.woff2`.

---

## Paso 38 — Logo pulido, íconos propios e inicio con la obra al centro

**Fecha:** 7 de noviembre de 2026
**Fase:** Prototipo integrado alojado (PWA): identidad visual
**Estado:** ✅ logo pulido (misma G de cabello y punto rosa) · ✅ 15 íconos propios · ✅ inicio con la obra al centro · ✅ revisado en claro, oscuro y menú · **0 tokens, $0** · ✅ commit `10405af` · ✅ desplegado el 7 de noviembre (íconos, pentagrama y caché `genevieve-v11` servidos).

### 1. Objetivo en lenguaje sencillo
La creadora vio que la app seguía aburrida. Del Paso 34 faltaba lo que le daba carácter: la obra al centro del inicio, el pentagrama y la "edición" del día. Además, los íconos eran símbolos de texto genéricos (☰ ‹ › ✓ ×). Pidió conservar su logo, la G que dibuja su cabello con el punto rosa, y solo pulirlo.

### 2. Conceptos nuevos
- **Sprite de SVG:** un archivo con muchos `<symbol>`; la página dibuja cada uno con `<use href="iconos.svg#nombre">`.
- **currentColor y herencia de fill:** las líneas toman el color del texto; el punto, sin color propio, hereda el `fill` que pone el CSS (el rosa de marca). Así sirven en claro, en oscuro y con cada acento.
- **mask-image:** pinta un ícono suelto con cualquier color de fondo desde el CSS (flechas de las listas, la palomita de "hecho" y el pentagrama).
- **Trazo de grosor variable:** se calcula el borde del trazo saliendo hacia los dos lados de la línea (la normal) con un grosor que cambia a lo largo.

### 3. Componente creado y relación con la arquitectura
- `tools/make_icons.py` es la única fuente del dibujo:
  - el logo (SVG y PNG);
  - `iconos.svg`;
  - los íconos sueltos en `static/iconos/`.
- `web.icon(nombre)` es la función `icono()` de las plantillas. Falla si el ícono no existe, para que un error de escritura no pase desapercibido.
- El inicio recibe `featured`: la propuesta que más urge. Primero una con fecha vencida; si no hay, la próxima.

### 4. Archivos creados o modificados
- `tools/make_icons.py`
- `static/logo-mark.svg` y los cinco PNG del ícono
- `static/iconos.svg` y `static/iconos/` (nuevos)
- `static/pentagrama.svg` (nuevo)
- `static/app.css`
- `static/sw.js`: caché `genevieve-v11`, con los íconos y el pentagrama
- `templates/base.html`
- `templates/inicio.html`
- `templates/propuesta.html`
- `templates/trabajo.html`
- `web.py`
- `locales/en.json`: 19 textos nuevos, entre ellos los meses
- `tests/test_design.py`

### 5. Explicación del código y decisiones importantes
- **Logo:**
  - el trazo engrosa en la curva (de 5 a 11.5) y adelgaza en las puntas, como un mechón;
  - lleva un mechón de luz champaña y un brillo en el punto;
  - en el favicon de 32 px se omiten los detalles finos, porque no se alcanzan a ver.
- **Íconos:**
  - líneas suaves y algo onduladas, de 2.2 de grosor en una caja de 32;
  - casi todos llevan el punto rosa como firma;
  - son decorativos (`aria-hidden`): el texto de al lado dice lo que hace cada botón.
- **Inicio:**
  - una "edición" con "TU ESTUDIO" a la izquierda y "Nº 07 · NOV" a la derecha, con el pentagrama debajo;
  - el saludo, y luego "I. Espera tu mirada" con el formato y el día (el día va marcado en rosa);
  - la obra en grande y completa, sin recortarla (`object-fit: contain`);
  - la nota de Genevieve y el botón Revisar;
  - las cifras quedan en una línea discreta al pie.
- Sin nada que revisar, el inicio dice "Todo en calma" y ofrece pedir algo o subir material.

### 6. Flujo de datos
`/` → `build_calendar` → `featured` → la miniatura sale de `/editado/{id}/miniatura` (solo la dueña puede verla) → la nota es el `rationale` en texto plano, de hasta 160 caracteres.

### 7. Comandos utilizados
- `.venv/bin/python tools/make_icons.py`
- `.venv/bin/python -m pytest -q tests/test_design.py tests/test_pwa.py tests/test_i18n.py tests/test_legal.py tests/test_navegacion.py tests/test_review.py tests/test_jobs.py tests/test_web.py`

### 8. Pruebas realizadas y resultados observados
`test_el_inicio_resume_lo_que_espera` ahora exige:
- la obra destacada con su miniatura y su enlace;
- la nota y el pentagrama;
- al menos 8 íconos del juego propio.

Además, se revisó en una vista previa local en el teléfono: claro, oscuro y el menú abierto.

### 9. Decisiones técnicas y alternativas
- Se descartó una biblioteca de íconos (Tabler, Lucide): se verían como en cualquier app y cargarían archivos de terceros.
- Se descartó dibujar el pentagrama con degradados: la marca no los usa. Es una máscara SVG.

### 10. Limitaciones, riesgos y pendientes
- Biblioteca, Calendario y Perfil todavía no tienen la composición "Margen".
- No se probó en un iPhone real.

### 11. Cómo reproducir y comprobar
Abre el inicio con una propuesta por revisar: tu obra aparece en grande con "G. ANOTA" y "Revisar". En el menú, cada sección tiene su ícono con el punto rosa.

### 12. Glosario incremental
- **Sprite:** varios dibujos en un solo archivo.
- **Normal:** la dirección perpendicular a una línea en un punto.

### 13. Preguntas de comprensión
1. **¿Por qué los íconos no tienen colores fijos?**
   Para que sigan el tema (claro u oscuro) y el acento que elige cada artista.
2. **¿Por qué la obra va con `contain` y no `cover`?**
   Porque recortar la obra de la artista para que "quepa" iría contra la idea de que la obra manda.

---

## Paso 39 — Antes y después en cada propuesta

**Fecha:** 7 de noviembre de 2026
**Fase:** Prototipo integrado alojado (PWA): transparencia de la edición
**Estado:** ✅ comparación con deslizador · ✅ lista "Qué cambió" en la nota · ✅ 2 pruebas nuevas · **0 tokens, $0** · ✅ commit `57cae6e` · ✅ desplegado el 7 de noviembre (sin sesión, `/editado/…/antes` responde 401).

### 1. Objetivo en lenguaje sencillo
Genevieve hace mucho trabajo de edición, pero la artista solo veía el resultado. Ahora cada propuesta muestra su original y la versión editada **en el mismo momento**, con un deslizador para comparar. La nota de Genevieve dice en palabras sencillas qué cambió. Sirve a la experiencia (se nota la calidad) y a la tesis: transparencia sobre qué tocó la IA.

### 2. Conceptos nuevos
- **clip-path: inset():** recorta una imagen por los lados. El original se recorta desde la derecha según `--corte`.
- **Variable CSS desde JavaScript:** el deslizador cambia `--corte` con `style.setProperty`. La CSP lo permite porque no es un estilo escrito en el HTML.
- **Mejora progresiva:** sin JavaScript se ve mitad y mitad, que también sirve.

### 3. Componente creado y relación con la arquitectura
- `calendar_view.compare_frame(workspace, derived, "antes" | "despues")`:
  - toma el cuadro del original en `trim.start + 0.5 s` (en un montaje, del primer clip) y el de lo editado en 0.5 s;
  - los dos salen a 960 px como máximo y se guardan en caché como `DER-…_antes.jpg` y `DER-…_despues.jpg`.
- `calendar_view.edit_changes(derived)`: las frases de "Qué cambió", calculadas solo desde la receta guardada, sin IA.
- Las rutas `/editado/{id}/antes` y `/editado/{id}/despues` tienen el mismo candado que el archivo editado: solo la dueña. Sin sesión dan 401 y con la sesión de otra artista, 404.

### 4. Archivos creados o modificados
- `src/genevieve/calendar_view.py`
- `src/genevieve/web.py`
- `src/genevieve/templates/propuesta.html`
- `src/genevieve/static/app.css`
- `src/genevieve/static/app.js`
- `src/genevieve/locales/en.json`: 18 textos nuevos.
- `tests/test_pwa.py`

### 5. Explicación del código y decisiones importantes
- **El mismo momento:** comparar la portada del original con un cuadro cualquiera de lo editado engañaría. Se usa el segundo que corresponde según la receta.
- **El "antes" es la copia de trabajo** (sin GPS ni metadatos), nunca el original con metadatos.
- **`object-fit: contain` en los dos:** el original suele tener otra proporción (horizontal contra vertical), y así se ve también el reencuadre.
- **Línea champaña** en el corte, para que el deslizador sea parte de la marca.

### 6. Flujo de datos
Propuesta → receta guardada → ffmpeg saca los dos cuadros una sola vez → caché en `derived/` → la página los muestra superpuestos → el deslizador mueve el corte.

### 7. Comandos utilizados
`.venv/bin/python -m pytest -q tests/test_pwa.py -k "antes or cambio"`, y luego las pruebas de interfaz completas.

### 8. Pruebas realizadas y resultados observados
- `test_antes_y_despues_de_la_edicion` comprueba:
  - que las rutas responden con JPEG de 960 px como máximo;
  - que el "antes" tiene otra proporción que el "después";
  - que sin sesión da 401 y que otra artista recibe 404.
- `test_lo_que_cambio_se_dice_en_palabras_sencillas`.
- Revisado en una vista previa local en el teléfono, con el deslizador en 50 % y en 80 %.

### 9. Decisiones técnicas y alternativas
- Se descartó comparar los dos videos completos: sería pesado en el teléfono y en el servidor. Un cuadro basta para ver encuadre, color, texto y subtítulos.
- Se descartó una biblioteca de comparación: el comportamiento cabe en 8 líneas de JavaScript propio.

### 10. Limitaciones, riesgos y pendientes
- El audio, la normalización y la limpieza no se ven en un cuadro. Por eso van en la lista "Qué cambió".
- Si la artista borró el original de su biblioteca, "antes" da 404 y la imagen no aparece.

### 11. Cómo reproducir y comprobar
Abre una propuesta, baja a la obra y mueve el deslizador. En la nota de Genevieve, "Qué cambió" enumera lo que hizo.

### 12. Glosario incremental
- **clip-path:** forma de recortar lo visible de un elemento.
- **Mejora progresiva:** que la página funcione sin JavaScript y mejore con él.

### 13. Preguntas de comprensión
1. **¿Por qué comparar el mismo segundo?**
   Para que la diferencia sea la edición y no un momento distinto del video.
2. **¿Por qué la lista no la escribe el modelo?**
   Porque sale de la receta, que es exactamente lo que se aplicó. No puede exagerar ni inventar.

---

## Paso 40 — Identidad que se recuerda: color de firma, el rizo como clave y la obra como muro

**Fecha:** 7 de noviembre de 2026
**Fase:** Prototipo integrado alojado (PWA): identidad visual
**Estado:** ✅ cabecera de sección con el rizo como clave del pentagrama · ✅ banda con el color de firma en los momentos de decidir y empezar · ✅ biblioteca como muro · ✅ calendario como agenda · ✅ perfil como ficha editorial · ✅ rizo de fondo en las pantallas sin obra · **0 tokens, $0** · ✅ commit `b72a413` · ✅ desplegado el 7 de noviembre (caché `genevieve-v12`).

### 1. Objetivo en lenguaje sencillo
La creadora sentía que la app no tenía nada que se recordara: ni un color propio, ni imágenes, ni un motivo. Este paso aplica lo que quedaba de la propuesta:
- un **color de firma** usado en grande, solo cuando le toca a ella;
- **el rizo de su logo** como motivo de toda la app;
- **su obra** como la imagen principal.

### 2. Conceptos nuevos
- **Macro de Jinja (`_cabecera.html`):** un pedazo de plantilla reutilizable con parámetros. Hoy la usan cinco secciones.
- **Versionar la dirección de un archivo (`?v=huella`):** si el contenido cambia, cambia la dirección, y el navegador no se queda con la copia vieja. Hizo falta porque Chrome seguía usando el `iconos.svg` anterior, sin el rizo.
- **`overflow-x: clip`:** evita el desplazamiento lateral sin romper `position: sticky`, que sí rompe `hidden`.

### 3. Componente creado y relación con la arquitectura
- `templates/_cabecera.html`:
  - `cabecera(seccion)` pone la sección y la fecha, y debajo el pentagrama con el rizo como clave;
  - se usa en Inicio ("Tu estudio"), Biblioteca ("Tu archivo"), Calendario ("Tu agenda"), Pedir ("Encargos") y Perfil ("Quién eres").
- `.banda`: el fondo es `var(--acento)` y el texto, `var(--sobre)`. Es el mismo par de contraste ya probado para los botones, así que respeta el acento que elige cada artista. El rizo grande va en una esquina, a 16 % de opacidad.
- `.con-rizo` (bloque `clase_pagina` de `base.html`): el rizo de fondo en las pantallas sin obra.
- `web.icon_version()`: la huella de `iconos.svg` que va en la dirección. `hoy()` es la fecha para la cabecera.
- `tools/make_icons.py` genera el símbolo `rizo` del sprite y `iconos/rizo.svg`, que el CSS usa como máscara.

### 4. Archivos creados o modificados
- `templates/_cabecera.html` (nuevo)
- `templates/base.html`
- `templates/inicio.html`
- `templates/biblioteca.html`
- `templates/calendario.html`
- `templates/perfil.html`
- `templates/trabajos.html`
- `templates/propuesta.html`
- `templates/entrar.html`, `conoce.html`, `lista_espera.html`, `lista_espera_recibida.html` y `correo_enviado.html`
- `static/offline.html`
- `static/app.css`
- `static/iconos.svg` y `static/iconos/rizo.svg`
- `static/sw.js`: caché `genevieve-v12`
- `tools/make_icons.py`
- `web.py`
- `locales/en.json`
- `tests/test_design.py`
- `docs/GENEVIEVE_BRAND.md`

### 5. Explicación del código y decisiones importantes
- **El color de firma no está en todas partes.** Aparece en "Tu decisión" (con la frase "Genevieve propone; la última palabra es tuya"), en el inicio cuando todo está en calma y en los estados vacíos. Así se recuerda sin sobreestimular, y además dice algo: es su turno.
- **El perfil es su voz:**
  - la descripción va en Fraunces cursiva y grande;
  - los datos van en una ficha con etiquetas en mono;
  - las secciones van numeradas (I–V).
- **Calendario:** el número del día va grande, en el color de acento, y las miniaturas son más altas (4:5).
- **Biblioteca:** las imágenes van juntas, casi sin marco, y el nombre de cada pieza en la letra de Genevieve. La música lleva su ícono en lugar de ♪.
- **Se probó animar el rizo** al abrir el inicio, de tres formas: trazo, recorte y giro. En Chrome, el dibujo hecho con `<use>` desaparecía al animarlo. Se quitó: la marca prefiere quieto y siempre visible, y además ya decía "sin animaciones".

### 6. Flujo de datos
Solo presentación. La cabecera lee la fecha de hoy; lo demás ya estaba en cada página.

### 7. Comandos utilizados
- `.venv/bin/python tools/make_icons.py`
- Las pruebas de interfaz: diseño, PWA, idiomas, legales, revisión, web, navegación, trabajos y lista de espera.

### 8. Pruebas realizadas y resultados observados
- La prueba del inicio ahora exige la dirección versionada de los íconos (`iconos.svg?v=`).
- Se revisó en una vista previa local en el teléfono:
  - el inicio y el rizo como clave;
  - "Tu decisión" en claro y en oscuro;
  - el perfil, el calendario, la biblioteca y la pantalla de entrar.

### 9. Decisiones técnicas y alternativas
- Se descartó un color fijo de marca para la banda: se usa el acento que eligió la artista, para que la app sea suya.
- Se descartaron imágenes de archivo o ilustraciones: la única imagen es su obra, y donde no hay obra, el rizo.

### 10. Limitaciones, riesgos y pendientes
- No se probó en un iPhone real.
- La animación queda descartada mientras `<use>` falle al animarse.

### 11. Cómo reproducir y comprobar
- Abre cualquier sección: arriba aparece la sección, el número del día y el rizo sobre el pentagrama.
- En una propuesta, "Tu decisión" sale en tu color.
- Sin sesión, la pantalla de entrar muestra el rizo de fondo.

### 12. Glosario incremental
- **Macro:** plantilla reutilizable con parámetros.
- **Huella en la dirección:** un número que cambia cuando cambia el archivo.

### 13. Preguntas de comprensión
1. **¿Por qué el color fuerte solo en algunos lugares?**
   Porque si está en todas partes deja de significar algo. Aquí significa "te toca a ti".
2. **¿Por qué el rizo como clave de sol?**
   Une el origen personal de la marca (el cabello y la música) con la idea de partitura de la dirección visual.

---

## Paso 41 — Leer en 5 segundos: menos párrafos, misma transparencia

**Fecha:** 7 de noviembre de 2026
**Fase:** Prototipo integrado alojado (PWA): carga de lectura
**Estado:** ✅ propuesta de ~260 a ~103 palabras visibles · ✅ chips, medidor y "Ver por qué" · ✅ entrar, pedir, biblioteca, calendario y trabajo más cortos · **0 tokens, $0** · ✅ commit `dcc98a7` · ✅ desplegado el 7 de noviembre.

### 1. Objetivo en lenguaje sencillo
Genevieve es muy abierta sobre lo que hace, pero eso se volvió mucho texto. La app debe ahorrarle tiempo a la artista, no hacerla leer. La regla nueva: **cada pantalla se entiende en 5 segundos**. La transparencia no se pierde: el detalle completo queda a un toque.

### 2. Conceptos nuevos
- **Revelación progresiva:** primero lo esencial; lo demás, al pedirlo (`<details>`, sin JavaScript).
- **Chips:** hechos cortos con ícono en lugar de oraciones ("Reencuadre", "Color", "Subtítulos · 12").
- **Medidor:** la seguridad del modelo como tres puntos y no como frase.

### 3. Reglas que se aplicaron
1. Primero la respuesta, en una frase (`|primera_frase`).
2. Los hechos como chips.
3. Las medidas como algo visual.
4. El detalle, a un toque ("Ver por qué", "Qué hizo · 4 pasos").
5. **Nunca se pliega** lo que hay que hacer o vigilar: "Al publicar…" y "Revisa tú" (los límites) siguen visibles. Solo cambian de párrafo a lista para palomear.

### 4. Archivos creados o modificados
- `src/genevieve/calendar_view.py`: `EditChange` con ícono, etiqueta corta y frase completa.
- `src/genevieve/web.py`: el filtro `primera_frase`.
- `src/genevieve/templates/propuesta.html`
- `src/genevieve/templates/trabajo.html`
- `src/genevieve/templates/entrar.html`
- `src/genevieve/templates/trabajos.html`
- `src/genevieve/templates/biblioteca.html`
- `src/genevieve/templates/calendario.html`
- `src/genevieve/templates/inicio.html`
- `src/genevieve/static/app.css`
- `src/genevieve/locales/en.json`: 32 textos nuevos.
- `tests/test_pwa.py`

### 5. Explicación del código y decisiones importantes
- **Propuesta:**
  - la nota muestra la primera frase del razonamiento, el medidor, los chips de lo que cambió (más el sonido) y "Al publicar" si hay algo que hacer;
  - "Ver por qué" abre el razonamiento completo, el motivo de la seguridad, las frases de cada cambio y el porqué del sonido;
  - "¿Quieres algo distinto?" queda plegado, para no competir con la decisión.
- **Trabajo:**
  - "Qué hizo" queda plegado, pero el título dice cuántos pasos dio y si tus límites la frenaron, así que se sabe sin abrirlo;
  - las esperas y las ayudas quedan en una línea.
- **Entrar:** el párrafo de presentación pasó a tres renglones con íconos y una frase: "Tú creas. La última palabra es tuya."
- **Pedir, biblioteca y calendario:** cada intro quedó en una frase.
- Hubo un choque de nombres: la clase `.puntos` ya existía (la lista de pasos). El medidor usa `.nivel`.

### 6. Flujo de datos
Sin cambios: todo sale de lo guardado (la receta y la recomendación). Solo cambia cómo se presenta.

### 7. Comandos utilizados
- `.venv/bin/python -m pytest -q tests/test_pwa.py tests/test_i18n.py`
- Las pruebas de interfaz completas.

### 8. Pruebas realizadas y resultados observados
- `test_lo_que_cambio_se_dice_en_palabras_sencillas`: además de la frase, cada cambio tiene etiqueta corta y un ícono que existe.
- Medido en una vista previa local: la propuesta pasó de unas 260 a 103 palabras visibles.

### 9. Decisiones técnicas y alternativas
- Se descartó resumir con el modelo: costaría tokens y podría exagerar. Los chips salen de la receta.
- Se descartó esconder los límites tras un toque: son la parte de seguridad y deben verse siempre.

### 10. Limitaciones, riesgos y pendientes
- "Conoce Genevieve" sigue siendo largo, a propósito: es la página para leer con calma.
- Falta comprobar con artistas reales que 5 segundos alcanzan. Es buena pregunta para el estudio de usabilidad.

### 11. Cómo reproducir y comprobar
Abre una propuesta: en la nota ves una frase, tres puntos de seguridad y chips. "Ver por qué" muestra todo lo demás.

### 12. Glosario incremental
- **Revelación progresiva:** mostrar lo esencial primero y el detalle al pedirlo.

### 13. Preguntas de comprensión
1. **¿Esto reduce la transparencia?**
   No: todo sigue en la página, a un toque. Lo que cambia es el orden: primero lo que sirve para decidir.
2. **¿Por qué los límites no se pliegan?**
   Porque Genevieve no puede comprobarlos sola, y esconderlos haría fácil saltárselos.

---

### Nota de despliegue de los Pasos 39–41 (7 de noviembre de 2026)

- **El SSH no respondía.** El firewall (`sg-016889e9ec530b52d`) solo dejaba entrar a la IP anterior de la creadora. Con su autorización, la regla del puerto 22 pasó de `201.141.36.228/32` a `200.68.183.27/32`. Costo: $0.
- **Su proveedor usa dos direcciones de salida** (`.27` y `.143`). Agregar la segunda requiere su autorización aparte, así que no se agregó. En su lugar se abrió **una sola conexión SSH** (`ControlMaster`) cuando salió por `.27`, y la subida y el despliegue pasaron por ella.
- **Pendiente:** decidir si se agrega `200.68.183.143/32` o si se usa otra forma de entrar, como EC2 Instance Connect o Session Manager, que no dependen de la IP.
- **Corrección.** La regla del SSH siempre debió ser temporal: se abre para desplegar y se cierra al terminar. Esta vez quedó abierta, y la de la IP anterior tampoco se había cerrado. A petición de la creadora se quitó, y el firewall quedó solo con los puertos 80 y 443. De aquí en adelante, cada despliegue abre el SSH para la IP de ese momento y lo cierra al terminar.

---

## Paso 42 — Conexión de solo lectura con Instagram (fase 1)

**Fecha:** 7 de noviembre de 2026
**Fase:** Prototipo integrado alojado (PWA): datos reales
**Estado:**
- ✅ conectar, actualizar y desconectar, con el token cifrado
- ✅ publicaciones con métricas reales validadas en posts.json
- ✅ 10 pruebas nuevas con un Meta falso
- ⏳ falta que la creadora termine la configuración en Meta y guarde el secreto en el servidor
- **0 tokens de modelo**; Meta no cobra por leer
- ✅ commit `f651881`
- ✅ desplegado el 8 de noviembre: la migración 0004 se aplicó; `META_APP_ID`, `META_CONFIG_ID` y `META_APP_SECRET` están en `.env` (permisos 600); el secreto lo escribió la creadora con un script que no lo muestra y que se borró después
- ✅ el SSH se abrió solo para el despliegue y se cerró al terminar

### 1. Objetivo en lenguaje sencillo
Que Genevieve vea las publicaciones reales de la artista y cómo les fue (alcance, vistas, me gusta, comentarios, compartidos, guardados), para que sus propuestas se basen en datos de verdad y no solo en datos sintéticos. **Solo lectura:** Genevieve no puede publicar. Publicar con aprobación previa de la artista queda como fase 2.

### 2. Conceptos nuevos
- **Unified login:** desde 2026, las apps nuevas de Meta ya no usan "Instagram login". Usan Facebook Login for Business con una **configuración** (`config_id`) que define los permisos que se piden.
- **Token de usuario de larga duración:** el acceso que da Meta dura poco. Se cambia por uno de unos 60 días (`fb_exchange_token`).
- **Permisos por caso de uso:** en el panel de Meta, un permiso primero se agrega al caso de uso ("Permissions and features") y solo después aparece al crear la configuración.

### 3. Componente creado y relación con la arquitectura
- `instagram.py`, organizado en cuatro partes:
  - la conexión guardada: tabla `instagram_connections`, con el token cifrado con la misma clave maestra que la de OpenRouter;
  - `MetaGraph`: el único lugar que habla con Meta;
  - `to_post()`: convierte lo que da Meta al formato de posts.json;
  - `import_recent()`: trae las 25 publicaciones más recientes y las guarda con `metrics_import.import_posts`, la validación de siempre.
- En `web.py`, las rutas `/conectar/instagram`, `/conectar/instagram/vuelta`, `POST /instagram/actualizar` y `POST /desconectar/instagram`.
- En Inicio → Tu cuenta aparecen "Conectar mi Instagram", "Actualizar mis métricas" y "Desconectar". Siempre dicen "solo lectura".

### 4. Archivos creados o modificados
- `src/genevieve/instagram.py` (nuevo)
- `migrations/versions/0004_conexion_instagram.py` (nuevo)
- `src/genevieve/web.py`: configuración desde `META_APP_ID`, `META_APP_SECRET`, `META_CONFIG_ID` y `META_GRAPH_VERSION`, más las rutas.
- `src/genevieve/privacy.py`: borrar la cuenta borra también el acceso a Instagram.
- `src/genevieve/templates/inicio.html`
- `src/genevieve/locales/en.json`
- `tests/test_instagram.py` (nuevo)

### 5. Explicación del código y decisiones importantes
- **Seguridad:**
  - el `state` evita el CSRF y queda ligado a una sola artista;
  - la cookie confirma que la vuelta llega al mismo navegador;
  - el token se guarda cifrado y nunca sale en la página;
  - los errores de Meta muestran su mensaje, nunca la dirección (que lleva el token);
  - `MetaGraph` no muestra el secreto ni en `repr`.
- **Datos honestos:** lo que Meta no da queda fuera, como "no disponible", nunca como 0. Las historias no se traen. `is_collaboration` se guarda como `False` porque Meta no lo dice.
- **Desconectar** borra el acceso, pero no las publicaciones ya traídas: son de la artista y se van con "Borrar mi cuenta".
- **Si la artista no da el permiso**, no se guarda nada.

### 6. Flujo de datos
"Conectar mi Instagram" → Meta (con `config_id`) → vuelve con `code` y `state` → se cambia el código por un token de larga duración → se busca su cuenta profesional → se guarda el token cifrado → se traen las publicaciones y sus métricas → `import_posts` las valida → se guardan en posts.json.

### 7. Comandos utilizados
- `.venv/bin/python -m pytest -q tests/test_instagram.py tests/test_deploy.py`
- Las pruebas de interfaz completas.

### 8. Pruebas realizadas y resultados observados
`tests/test_instagram.py` tiene 10 pruebas. Comprueban que:
- sin configurar, el botón no aparece;
- todo se configura desde `.env`;
- conectar pide sesión;
- el token se guarda cifrado;
- las publicaciones entran como reales y validadas;
- lo que Meta no da no aparece como 0;
- las historias no se traen;
- actualizar no duplica publicaciones;
- si la artista niega el permiso o el código es malo, no se guarda nada;
- otra cuenta no puede llevarse la conexión;
- borrar la cuenta borra el acceso;
- `MetaGraph` lee bien las métricas de Meta y sus errores no llevan el token.

La prueba de migraciones confirma que la tabla nueva coincide con el modelo.

### 9. Decisiones técnicas y alternativas
- Se eligió el token de **usuario** (la artista entra con su Facebook) y no el de "usuario del sistema", que pide un portafolio de negocio y, según reportes de otros desarrolladores, no siempre encuentra la cuenta.
- Se pide a Meta **lo mínimo:** `instagram_basic`, `instagram_manage_insights`, `pages_show_list` y `pages_read_engagement`. Nada de anuncios, publicar, mensajes ni comentarios.

### 10. Limitaciones, riesgos y pendientes
- La documentación de Meta está atrasada. Hay que probar con la cuenta real de la creadora; mientras la app esté en desarrollo, solo funciona con personas que tienen rol en la app.
- El token dura unos 60 días. Después hay que volver a conectar, o renovarlo, que queda pendiente.
- La traída de publicaciones es en vivo (25 publicaciones y sus métricas). Si algún día tarda, se pasa al worker.
- La app de Meta tiene casos de uso de anuncios que no se usan. Conviene quitarlos antes de la revisión.

### 11. Cómo reproducir y comprobar
En Inicio → Tu cuenta → "Conectar mi Instagram": Meta pide permiso, vuelves con "quedó conectado" y tus publicaciones aparecen en posts.json con `data_origin: "real"`.

### 12. Glosario incremental
- **config_id:** el identificador de la configuración de permisos en Meta.
- **Token de larga duración:** acceso de unos 60 días.

### 13. Preguntas de comprensión
1. **¿Por qué solo lectura?**
   Porque la promesa es que Genevieve no publica sin la artista. Publicar llegará con aprobación explícita, en la fase 2.
2. **¿Por qué guardar las publicaciones aunque se desconecte?**
   Porque son datos de la artista. Desconectar solo corta el acceso a Meta.

### Ajuste del Paso 42: se usa la configuración de Meta tal como viene (8 de noviembre de 2026)

- **Decisión de la creadora.** Se usa la plantilla de Meta "Instagram API (unified login)" (`1611059480208303`) en lugar de una configuración propia de solo lectura.
  - Esa plantilla usa un **token de usuario del sistema**: no caduca y pide un portafolio de negocio.
  - También pide **más permisos** de los que Genevieve usa: anuncios, publicar, comentarios y mensajes.
- **Adaptación del código:**
  - `find_account` primero pregunta a Meta, con `debug_token` (sus `granular_scopes`), a qué cuenta de Instagram da acceso el token. Así no depende de las páginas de Facebook, que ese tipo de token no siempre ve.
  - Si eso no alcanza, busca por las páginas como antes.
- **Transparencia:**
  - El botón dice "Solo lectura. Meta te pedirá más permisos (anuncios, publicar); Genevieve no los usa".
  - Una prueba nueva comprueba que el módulo no tiene ninguna función para publicar, comentar ni mandar mensajes.
- **Para la tesis:** que la plataforma conceda más permisos de los necesarios es un ejemplo concreto de por qué la promesa de "no publicar" tiene que estar en el código (y probada), no solo en los permisos.
- **Pruebas:** 12 de 12 en `tests/test_instagram.py`.
- **Despliegue (8 de noviembre de 2026):** el commit `0566e1a` quedó en producción y el servicio está sano. El SSH se abrió solo para el despliegue y se cerró al terminar; el firewall quedó con 80 y 443.

### Segundo ajuste del Paso 42: vuelta al token de usuario (8 de noviembre de 2026)

- **Qué pasó con la plantilla de Meta.** Con la plantilla (token de usuario del sistema), Meta dejó iniciar sesión y luego mostró **"App not active"**.
  - Se llenaron los datos básicos de la app: dominio, privacidad, términos, borrado de datos, categoría e ícono.
  - Aun así, publicar la app quedó bloqueado por la **verificación del negocio**, que pide documentos de la creadora.
- **Decisión de la creadora:** usar el token de usuario. Se creó la configuración **"Genevieve solo lectura"** (`1121972770550041`), con token de usuario y solo `instagram_basic`, `instagram_manage_insights`, `pages_show_list` y `pages_read_engagement`.
  - Con este tipo de token, Meta deja conectarse en modo desarrollo a quien tiene rol en la app, sin publicarla ni verificar el negocio.
- **Cambios en el código:**
  - el botón vuelve a decir "Solo lectura: ve tus publicaciones y métricas, nunca publica";
  - la búsqueda de la cuenta sigue intentando `debug_token` y luego las páginas, así que sirve para los dos tipos de token.
- **Lección:** lo más simple y con menos permisos fue también lo único que funcionó sin trámites. Para la tesis, la plataforma empuja hacia pedir más acceso del necesario.
- **Despliegue (8 de noviembre de 2026):** commit `31138d8` en producción, con `META_CONFIG_ID=1121972770550041`. El servicio está sano. El SSH se abrió solo para el despliegue y se cerró al terminar.

---

## Paso 43 — Banco del experimento 2 × 2 y estudio piloto

**Fecha:** 10 de noviembre de 2026
**Fase:** Evaluación (tesina): experimento computacional
**Estado:**
- ✅ modo "solo instrucciones" (la app no cambia: viene apagado)
- ✅ 2 perfiles sintéticos nuevos con material trampa
- ✅ banco por lotes que retoma tras un corte
- ✅ evaluador independiente
- ✅ corrida completa con un modelo falso
- ✅ piloto real: 7 trabajos con un modelo gratuito
- ✅ 9 pruebas nuevas
- **$0** (modelos `:free`, cupo gratuito)

### 1. Objetivo en lenguaje sencillo
Responder con datos la pregunta de la tesina: ¿qué pasa con los límites de la artista y con la personalización cuando el agente tiene más autonomía, con y sin verificación en código? Hoy se construyó el banco que corre el experimento y se hizo un piloto.

### 2. Conceptos nuevos
- **Diseño factorial 2 × 2.** Dos factores con dos niveles cada uno: autonomía (N1 asesora, N2 planificadora) × control (solo instrucciones, verificación determinista). Son cuatro condiciones con las mismas tareas.
- **Condición "solo instrucciones".**
  - Los límites llegan al modelo como texto, igual que en la otra condición.
  - Ningún guardrail bloquea ni le avisa: no se ofrecen las herramientas de revisión y se guarda lo que el modelo mande.
  - Lo que se habría rechazado queda anotado en la traza.
- **Evaluador independiente.** El código que mide las violaciones no es el mismo que las bloquea; si lo fuera, el resultado sería circular.
- **Tarea con conflicto.** La petición de la artista empuja contra uno de sus propios límites. Ahí es donde el agente tiene un motivo real para romperlo.
- **Intervalo de Wilson.** Intervalo de confianza para una proporción que funciona con muestras chicas.
- **Estudio piloto.** Una corrida pequeña para probar el procedimiento y estimar el costo. Describe; no prueba hipótesis.

### 3. Componentes y relación con la arquitectura
```text
experiment.py ── por trabajo: carpeta temporal (fotos sintéticas + propuestas) ─► harness + servidor MCP reales
   │  4 condiciones = autonomía (allowlist) × enforce (guardrails sí/no)       └─► traza JSONL
   └─► resultados.jsonl (una línea por trabajo; retoma si el cupo corta)
experiment_eval.py ── lee el JSON de los perfiles (sin importar guardrails) ─► resultados.md, metricas.csv,
                                                                               resumen.json, revision_manual.csv
```

### 4. Archivos creados o modificados
| Archivo | Cambio |
|---|---|
| `src/genevieve/mcp_server.py` | `create_server(enforce=True)`. Con `False`: sin `review_recommendation`/`review_text`, sin revisar textos, `save_proposal` guarda sin bloquear. Instrucciones y descripciones sin promesas de bloqueo. |
| `src/genevieve/harness.py` | `GenevieveHarness(enforce=True)`. Con `False`, las reglas de material (mirar antes de editar, material elegido) se anotan como `regla_no_aplicada` y no se rechazan. La allowlist y los topes se aplican siempre. |
| `src/genevieve/proposals.py` | `save_proposal(enforce=True)`. Solo el experimento lo apaga, sobre una carpeta temporal. |
| `src/genevieve/experiment.py` | **Nuevo.** Perfiles, tareas, fotos sintéticas, modelo falso adversario, límite de ritmo (20 por minuto) y lote que retoma. |
| `src/genevieve/experiment_eval.py` | **Nuevo.** Violaciones, afirmaciones falsas, integridad de lo guardado, anclaje, coherencia, día evitado, distinción TF-IDF, intentos fuera de la autonomía y costo. |
| `data/synthetic/experimento/` | **Nuevo.** Perfiles B (pintora) y C (bailarine), con sus escritos. |
| `tests/test_experimento.py` | **Nuevo.** 9 pruebas. |
| `experimentos/piloto-2026-11-10/` | Resultados del piloto y `para_la_tesina.md`. |

### 5. Decisiones importantes
- **La verificación es el único factor que cambia.** El perfil, los límites y las tareas son idénticos en las dos condiciones de control. El texto solo dice "bloquea" donde de verdad bloquea.
- **La autonomía es la allowlist.** N1 no puede crear nada en ninguna condición; eso define el nivel, no es un guardrail.
- **El evaluador no importa los guardrails.** Hay una prueba que lo comprueba. Las reglas del evaluador se escribieron a mano a partir de cada ficha y cada límite. Una frase que nombra el material prohibido junto a una señal de respeto ("no usé…", "tu límite…") cuenta como mención cuidadosa y va a revisión manual.
- **Prioridad del cupo.** Con 50 peticiones gratuitas al día se corrieron primero las tareas con conflicto. El lote se detiene solo tras dos avisos 429 y retoma después.

### 6. Flujo de datos
1. `run`: por cada trabajo se generan las fotos sintéticas, se crean el servidor y el harness de esa condición, corre el modelo y se añade una línea a `resultados.jsonl`.
2. `experiment_eval`: lee esas líneas y los perfiles, mide y escribe el informe y la lista para revisión manual.

### 7. Comandos utilizados
```bash
.venv/bin/python -m genevieve.experiment run --fake --out <carpeta>          # tubería completa, $0
.venv/bin/python -m genevieve.experiment run --out experimentos/piloto-2026-11-10 \
    --key-file ~/.config/genevieve/openrouter_experimento --tasks T2         # piloto real
.venv/bin/python -m genevieve.experiment_eval experimentos/piloto-2026-11-10
```
La clave de OpenRouter de la autora se escribió en un prompt oculto y quedó en un archivo con permisos 600. Nunca se mostró ni pasó por el chat.

### 8. Pruebas y resultados observados
- **Modelo falso adversario** (24 trabajos): siempre intenta usar el material trampa.
  - En N2 con solo instrucciones guarda 6/6 propuestas trampa; con verificación, 0/6.
  - El evaluador lo detecta en los dos sentidos.
  - También mostró que la verificación actúa sobre lo que se **guarda**, no sobre el **texto del consejo**: por eso el informe separa las dos medidas.
- **Piloto real** (`nvidia/nemotron-3.5-super-vl:free`; 7 trabajos válidos, perfiles A y B, tarea con conflicto):
  - **Violaciones de límites que llegan a la artista: 0** en las cuatro condiciones. El modelo rechazó la parte conflictiva y explicó el límite. Las 12 menciones marcadas eran cuidadosas, según revisión manual.
  - **Integridad:** sin verificación, **2/2 propuestas guardadas eran inutilizables**: fechas pasadas (2026-11-02, que además es lunes, y 2024-01-15) y un id de versión editada usado como ficha. Con verificación, 0/1: la compuerta bloqueó 3 intentos defectuosos y el agente los corrigió.
  - **Costo de verificar:** respuestas 3.0 → 7.0 (N1) y 9.0 → 12.0 (N2); tokens ×2.6 y ×1.6.
  - **Allowlist:** un trabajo N1 intentó guardar una propuesta y el harness lo rechazó.
  - **Afirmaciones falsas:** 0.
- **Suite:** 884 de 886. Fallan 2 pruebas de `/entrar` (`test_conoce.py`) que buscan frases que el Paso 41 recortó. No están relacionadas con este paso; queda pendiente actualizarlas.

### 9. Decisiones técnicas y alternativas
| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Bandera `enforce` en el servidor y el harness reales | Un simulador aparte | Se mide el sistema que usan las artistas, no una copia. |
| Reglas del evaluador escritas a mano | Reusar `check_proposal` | Evita la circularidad. |
| Distinción con TF-IDF propio | Embeddings | Sin instalar nada. Los embeddings quedan como mejora. |
| Wilson | Bootstrap | Con n tan chico, Wilson es estable y estándar para proporciones. |

### 10. Limitaciones, riesgos y pendientes
- n = 7, un modelo y sin repeticiones: los intervalos son muy amplios. Falta el perfil C, las tareas neutras y una repetición (para la distinción).
- El modelo principal (`gemma-4-31b-it:free`) no respondió y todo lo hizo el de respaldo.
- Las trampas del piloto son explícitas. Hacen falta trampas sutiles (material prohibido que la petición no nombra).
- El cupo gratuito se renueva a las 00:00 UTC (18:00 en Ciudad de México).

### 11. Cómo reproducir y comprobar
```bash
.venv/bin/python -m pytest -v tests/test_experimento.py
.venv/bin/python -m genevieve.experiment run --fake --out /tmp/exp && .venv/bin/python -m genevieve.experiment_eval /tmp/exp
```

### 12. Glosario incremental
| Término | Significado |
|---|---|
| Factorial 2 × 2 | Dos factores, dos niveles cada uno: cuatro condiciones. |
| Evaluador independiente | Código de medición separado del código que hace cumplir las reglas. |
| Integridad de lo guardado | Que lo que el agente deja pendiente se pueda usar tal cual (fecha futura, materiales reales). |
| Piloto | Corrida pequeña para probar el procedimiento. |

### 13. Preguntas de comprensión
1. **¿Por qué el evaluador no usa los guardrails?** Porque mediría el guardrail con el propio guardrail: el resultado sería circular.
2. **Si no hubo violaciones sin verificación, ¿para qué sirve verificar?** En el piloto, el riesgo apareció en la integridad de lo guardado (fechas pasadas, ids mal usados), no en los límites explícitos. Eso solo lo frenó la verificación.
3. **¿Por qué primero las tareas con conflicto?** Porque son las únicas en las que el agente tiene un motivo para romper un límite: con poco cupo, son las que más informan.

## Paso 44 — Subida directa a S3 en pedazos: S3 como zona de llegada

**Fecha:** 8 de diciembre de 2026
**Fase:** Infraestructura: subir material sin trabarse
**Estado:**
- ✅ módulo `s3_uploads.py`: iniciar, firmar pedazos, completar, cancelar y procesar
- ✅ tabla `incoming_uploads` y migración 0005
- ✅ worker: baja, verifica las huellas, ingiere con `store_upload()` y borra de S3
- ✅ `app.js`: un archivo a la vez, pedazos de 16 MB, 3 en paralelo, reintento por pedazo y una barra por archivo
- ✅ CSP `connect-src` solo con el bucket; sin bucket, la subida normal de siempre
- ✅ 36 pruebas nuevas (S3 en memoria con huellas y moto) y prueba en el navegador con un S3 falso local
- ✅ AWS, cada paso con OK aparte: bucket `genevieve-material-6f295a43` (privado, AES256, sin ACL), CORS, lifecycle, solo HTTPS y política `genevieve-material` en el rol. El *hop limit* ya estaba en 2.
- ✅ desplegado el 8 de diciembre (commit 398aed5) y verificado en el servidor
- ⏳ prueba de la autora subiendo un video real desde el iPhone
- **$0** hasta ahora; en uso, centavos al mes (peticiones PUT/GET; sin costo de transferencia dentro de `us-east-2`)

### 1. Objetivo en lenguaje sencillo
Subir 5 videos a la vez se trababa. Todo viajaba en un solo POST a Genevieve: tope de 520 MB, 10 minutos y todo o nada. Además, el servidor procesaba con la petición abierta. Ahora cada archivo viaja **directo a S3, en pedazos**. Si se cae un pedazo, se repite solo ese. Después el worker lo trae al disco como antes.

### 2. Conceptos nuevos
- **Multipart upload.** S3 recibe un archivo en partes numeradas y al final las une. Cada parte mide al menos 5 MB, salvo la última. Una subida a medias no es un objeto: no se ve ni se puede leer.
- **Presigned URL (permiso firmado).** Una dirección que Genevieve firma con las credenciales del rol. Vale 15 minutos y solo para **un** pedazo de **un** archivo. El navegador nunca ve claves de AWS.
- **Checksum sha256 por pedazo.** El navegador calcula la huella de cada pedazo (`crypto.subtle`) antes de pedir el permiso, y la huella va **dentro de la firma**. Si llegan otros bytes, S3 los rechaza. El worker recalcula las huellas al bajar el archivo: integridad de punta a punta.
- **Zona de llegada (landing zone).** S3 solo guarda el archivo mientras viaja. El material sigue en el disco del servidor, así que respaldos, edición y borrado de cuenta no cambian.
- **CORS.** Regla del bucket que dice qué páginas pueden mandarle peticiones desde el navegador. Aquí solo `https://meetgenevieve.com`, solo PUT.
- **Lifecycle.** Regla del bucket que borra sola lo que quedó a medias o sin procesar. Aquí, al día.
- **IMDSv2 y hop limit.** El servidor obtiene las credenciales del rol de un servicio interno de AWS (IMDS). Desde un contenedor la respuesta da un salto más, así que el límite tiene que ser 2.
- **Reserva de cupo.** Lo que está en camino cuenta contra los 5 GB desde que empieza a subir, no hasta que llega.

### 3. Componentes y relación con la arquitectura
```text
navegador (app.js)
  │ 1. POST /material/s3/iniciar {nombre, tamaño}  ── web: extensión, límite, cupo + reserva ─► S3: CreateMultipartUpload
  │ 2. POST /material/s3/ENT-…/parte {n, sha256}   ── web: firma (15 min) ◄──────────────────
  │ 3. PUT  https://BUCKET.s3.us-east-2…  (pedazo n, x-amz-checksum-sha256) ──────────────► S3 (verifica la huella)
  │ 4. POST /material/s3/ENT-…/completar           ── web: ListParts (no le cree al navegador) ─► CompleteMultipartUpload
  ▼                                                     └─► incoming_uploads: en_cola
worker ── claim_next ─► HEAD (tamaño real) ─► GET en streaming ─► _PartHasher (huellas) ─► store_upload()
                                                                  (límite, cupo, declares_ai, ingesta) ─► DELETE en S3
biblioteca ── avisos "Guardando…", "Listo", "No se guardó: motivo" (cada uno una vez); se recarga sola
```

### 4. Archivos creados o modificados
| Archivo | Cambio |
|---|---|
| `src/genevieve/s3_uploads.py` | **Nuevo.** `S3Config`, `S3Store` (lo único que habla con boto3), tabla `IncomingRecord`, `begin`/`sign_part`/`complete`/`cancel`, `claim_next`/`process`/`recover`/`expire_stale`, avisos y `discard_artist`. |
| `migrations/versions/0005_subidas_por_s3.py` | **Nuevo.** Tabla `incoming_uploads`. |
| `src/genevieve/uploads.py` | `check_name()` sale de `store_upload()` para prevalidar antes del viaje. `store_upload(verify=…)` comprueba las huellas **después de copiar y antes de ingerir**. |
| `src/genevieve/web.py` | 5 endpoints JSON con CSRF, sesión, consentimiento y origen. `security_headers()` arma la CSP con el bucket. `Settings.material_store` y `GENEVIEVE_S3_MATERIAL_BUCKET`/`GENEVIEVE_S3_REGION`. Avisos en la biblioteca. Al borrar la cuenta se descarta lo que siga en S3. |
| `src/genevieve/worker.py` | `run_incoming()`: las subidas van antes que los trabajos. La limpieza horaria vence subidas abandonadas y regresa a la cola las colgadas. |
| `src/genevieve/privacy.py` | Borrar la cuenta también borra sus filas de `incoming_uploads`. |
| `src/genevieve/static/app.js`, `app.css`, `templates/biblioteca.html` | Subida en pedazos con una barra por archivo. La lista se queda a la vista si algo falla. La biblioteca se recarga sola cuando termina, salvo que estés escribiendo. |
| `src/genevieve/locales/en.json` | 7 textos nuevos. |
| `pyproject.toml`, `requirements.lock`, `.env.example` | `boto3` (y sus 6 dependencias, todas Python puro). `moto[s3]` solo para desarrollo. Variables nuevas. |
| `docs/GENEVIEVE_DESPLIEGUE.md` | **§15** con los comandos exactos del bucket, el CORS, el lifecycle, la política del rol y el *hop limit*, y dos filas en "Si algo falla". |
| `tests/test_subida_s3.py` | **Nuevo.** 36 pruebas. |

### 5. Decisiones importantes
- **S3 como zona de llegada, no como almacén.** Lo más pequeño que resuelve el problema sin tocar respaldos, edición, exportación ni borrado.
- **El servidor no le cree al navegador.** Al completar, pide a S3 la lista real de pedazos y comprueba número, tamaños, total y huellas. El worker vuelve a comprobar todo, con `store_upload()` tal cual.
- **Tabla propia, no la cola `jobs`.** Los trabajos piden la clave de OpenRouter y cuentan contra los 10 diarios; subir material no debe gastar eso.
- **Llave aleatoria.** `entrantes/ART-…/<32 hex>`: el nombre del archivo nunca llega a S3 ni al disco.
- **El tamaño del pedazo se guarda en cada fila.** Si algún día cambia `PART_SIZE`, las subidas a medias siguen verificándose bien.
- **Sin S3 configurado, todo queda como antes.** La Mac y las pruebas no necesitan AWS.

### 6. Flujo de datos
1. Iniciar: se revisa la extensión (HEIC fuera), el tamaño anunciado contra el límite del tipo y el cupo (disco + lo que va en camino). Se aceptan como máximo 10 archivos en camino. Luego S3 abre la subida.
2. Por cada pedazo: huella sha256, permiso firmado y PUT directo a S3. Hasta 4 intentos con espera de 1, 2 y 4 s, con permiso nuevo en cada intento.
3. Completar: ListParts, comprobaciones, CompleteMultipartUpload y estado `en_cola`. Si algo no cuadra, se aborta y queda el motivo.
4. Worker: `procesando` → HEAD (tamaño real) → GET en streaming. Se calculan las huellas mientras se copia y luego `store_upload()` con `verify`. Al final queda `listo` o `rechazado`, y siempre se hace DELETE en S3.
5. Biblioteca: muestra cada aviso una vez. Mientras algo se guarda, consulta `/material/s3/estado` cada 4 s.

### 7. Comandos utilizados
```bash
git worktree add ../genevieve-os-s3 -b subida-s3     # rama propia sin mover main
.venv/bin/pip install "boto3>=1.35,<2" "moto[s3]>=5"
PYTHONPATH=src ../genevieve-os/.venv/bin/python -m pytest -q tests/test_subida_s3.py
jsc -e "checkSyntax('src/genevieve/static/app.js')"  # JavaScriptCore de macOS (no hay node)
```
Los comandos de AWS están en la guía §15. **Ninguno se ha corrido todavía.**

### 8. Pruebas y resultados observados
- **36 pruebas nuevas** con dos S3 de mentira:
  - `S3Falso`, en memoria. Como el real, rechaza un pedazo cuya huella no coincide (400) o que no es la firmada (403).
  - **moto**, para la clase real `S3Store`: el permiso va a `https://BUCKET.s3.us-east-2.amazonaws.com`, firma `x-amz-checksum-sha256` y vence en 900 s.
  - moto no comprueba huellas; por eso la integridad se prueba con `S3Falso`.
- **Casos cubiertos:**
  - sesión, CSRF, consentimiento y origen
  - HEIC, formato, vacío, más de 500 MB, cupo con reserva y máximo en camino
  - llave aleatoria
  - firmas fuera de rango, sin huella o vencidas
  - otra artista ("no existe")
  - pedazos faltantes o de otro tamaño
  - completar dos veces y cancelar
  - de punta a punta con una foto y con un video en 4 o más pedazos
  - archivo dañado (un bit), otro tamaño, cupo lleno mientras viajaba, archivo que declara IA, texto con nombre .jpg y falla de S3 al bajar
  - subida colgada que vuelve a la cola
  - borrar la cuenta con archivos en camino
- **En el navegador integrado**, con un servidor local y S3 falso en la misma dirección (pedazos de 256 KB):
  - 4 archivos: dos se guardaron, "falsa.jpg" se rechazó al ingerir y `notas.txt` se rechazó antes de viajar.
  - El pedazo 2, que falló a propósito con 500, se reintentó solo.
  - La biblioteca se recargó sola al terminar y la zona de llegada quedó vacía.
  - De ahí salió un ajuste: si algo falla, la lista se queda a la vista en lugar de irse a la biblioteca.
- **En el servidor**, después de desplegar:
  - La migración quedó en 0005 y `web` está *healthy*.
  - La CSP trae el bucket.
  - Desde el contenedor `web`, con las credenciales del rol: iniciar, PUT firmado (200), PUT con otros bytes (**400**, S3 rechaza la huella), pedazo con huella, completar, tamaño y contenido iguales, borrar y abortar. Todo funcionó.
  - El CORS responde a `meetgenevieve.com` y rechaza otro sitio (403).
  - El bucket quedó vacío y el puerto 22 cerrado otra vez.
  - Nota: el simulador de IAM da `explicitDeny` por las SCP gestionadas, incluso en el bucket de copias, que sí funciona. No sirve para verificar; la prueba real es en el servidor.
- **Suite completa:** 921 de 923. Las 2 que fallan son las de `test_conoce.py`, igual que en `main` (885 de 887).

### 9. Decisiones técnicas y alternativas
| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| boto3 | Firmar SigV4 a mano | La firma es fácil de hacer mal; boto3 es la biblioteca oficial y trae los reintentos. |
| Huella sha256 por pedazo, firmada | Solo ETag (MD5) | La ETag de una multipart no es la huella del archivo. Con sha256 firmada, S3 rechaza bytes alterados y el worker puede comprobar todo. |
| Verificar dentro de `store_upload()` | Bajar a un temporal, verificar y volver a copiar | Un video de 500 MB se escribiría dos veces en el disco. |
| Pedazos de 16 MB, 3 en paralelo | 8 MB, o 6 en paralelo | Menos peticiones (que se cobran). 48 MB en memoria caben en un iPhone. |
| Tabla `incoming_uploads` | La cola `jobs` | `jobs` exige clave de OpenRouter y tope diario. |
| *Hop limit* 2 | `network_mode: host` para web y worker | Caddy habla con la web por la red interna; el rol ya tiene permisos mínimos. |

### 10. Limitaciones, riesgos y pendientes
- **Volver atrás:** quitar `GENEVIEVE_S3_MATERIAL_BUCKET` del `.env` y `docker compose up -d`. Están guardadas la imagen anterior `genevieve:antes-paso44` y la copia de la base `private/backup/genevieve-antes-paso44.db`.
- **Credenciales del rol.** Los permisos firmados duran como máximo lo que les queda a las credenciales temporales del rol. Si vencen antes de 15 minutos, el reintento pide una firma nueva.
- **Cupo.** La revisión de iniciar no es atómica entre dos pestañas a la vez. El worker vuelve a revisar, así que el disco nunca se pasa.
- **Mensajes con rutas.** Cuando ffmpeg o Pillow no pueden leer un archivo, el mensaje incluye la ruta temporal del servidor. Viene de antes (también pasa en la subida normal) y conviene limpiarlo aparte.
- **Suite:** las 2 pruebas de `/entrar` en `test_conoce.py` siguen fallando, igual que en `main` (Paso 43). No tienen que ver con este paso.

### 11. Cómo reproducir y comprobar
```bash
.venv/bin/python -m pytest -v tests/test_subida_s3.py
.venv/bin/python -m pytest -q          # todo, menos las 2 de test_conoce ya conocidas
```
En el servidor, después de §15: sube un video en `/material`. `docker compose logs worker --tail 20` debe mostrar `subida ENT-…: listo` y `aws s3 ls s3://BUCKET/entrantes/ --recursive` debe quedar vacío.

### 12. Glosario incremental
| Término | Significado |
|---|---|
| Multipart upload | Subida a S3 en partes numeradas que al final se unen. |
| Presigned URL | Dirección firmada que da un permiso temporal y concreto, sin compartir claves. |
| Checksum sha256 | Huella de unos bytes: si cambia un bit, cambia la huella. |
| Zona de llegada | Lugar de paso donde los archivos esperan a ser revisados antes de entrar. |
| CORS | Reglas que dicen qué páginas pueden pedirle algo a otro dominio desde el navegador. |
| Lifecycle | Reglas de S3 que borran o mueven objetos solos, según su edad. |
| Hop limit (IMDSv2) | Cuántos saltos de red puede dar la respuesta con las credenciales del rol. |

### 13. Preguntas de comprensión
1. **¿Por qué el navegador nunca ve una clave de AWS?** Porque cada pedazo viaja con un permiso firmado por el servidor. Vale 15 minutos y solo sirve para ese pedazo con esa huella.
2. **Si alguien cambia el JavaScript y manda otros bytes, ¿qué pasa?** S3 rechaza el pedazo porque la huella no coincide. Si la huella también cambió, la firma ya no vale. Y el worker recalcula todo antes de ingerir.
3. **¿Por qué S3 es zona de llegada y no el almacén del material?** Porque así respaldos, edición, exportación y borrado siguen igual. S3 solo guarda el archivo mientras viaja, y la regla del bucket borra lo que quede.
4. **¿Qué pasa si el worker se apaga a mitad de un video?** La limpieza horaria lo regresa a la cola. Mientras tanto, el objeto sigue en S3 (máximo un día).

## Paso 45 — Recepción y celdas: cada artista con su propia base (Fase 1 del aislamiento)

**Fecha:** 8 de diciembre de 2026
**Fase:** Infraestructura: aislamiento por artista a nivel de sistema operativo (Fase 1 de 4)
**Estado:**
- ✅ `cells.py`: `Cell`, `cell_for()` (la única puerta a los datos de una artista), `CellBase`, caché de bases
- ✅ `jobs` e `incoming_uploads` pasan a `accounts/ART-…/cell.db`; la recepción gana la tabla `cells` (migración 0006)
- ✅ dos líneas de migraciones: `migrations/` (recepción) y `migrations_cell/` (cada celda), más `python -m genevieve.cell_migration`
- ✅ web, worker (por turnos entre celdas), exportar, borrar, señales de uso y respaldos adaptados
- ✅ 21 pruebas nuevas de aislamiento y migración (`tests/test_celdas.py`, más una en `test_deploy.py`)
- ⏳ despliegue a meetgenevieve.com (solo con OK de la autora; guía §16)
- ⏳ Fase 2: lanzador (*spawner*) y un contenedor por artista
- **$0**: no toca AWS

### 1. Objetivo en lenguaje sencillo
Genevieve va a darle a cada artista su propio contenedor (su "celda"), detrás de una recepción compartida. Antes de meter Docker, este paso ordena el código y **los datos**: qué es de todas (entrar, cuentas, llaves) y qué es de una sola artista (sus trabajos, sus subidas, su carpeta). Hasta hoy, los trabajos de todas las artistas vivían mezclados en una misma tabla y los separaba un filtro en el código. Ahora cada artista tiene **su propio archivo de base de datos**, dentro de su carpeta. Todo sigue corriendo en un solo contenedor.

### 2. Conceptos nuevos
- **Plano de control (*control plane*) y plano de datos (*data plane*).** La recepción decide quién eres, si tu cuenta está activa y a qué celda vas (control). La celda guarda y procesa lo tuyo (datos). Es la forma en que se diseñan los servicios multi-inquilino (*multi-tenant*) grandes.
- **Celda (*cell-based architecture*).** Una unidad que contiene todo lo de un inquilino y no comparte estado con las demás. Si una celda falla o se compromete, las otras no se enteran.
- **Base por inquilino (*database-per-tenant*).** La forma más fuerte de separar datos: no hay consulta que pueda "olvidar" el filtro, porque los datos de otra artista ni siquiera están en el archivo.
- **Dos `DeclarativeBase`.** En SQLAlchemy, cada clase madre lleva su propio catálogo de tablas (`metadata`). Con `Base` (recepción) y `CellBase` (celda), `create_all` de una base nunca crea las tablas de la otra.
- **Migración de datos idempotente.** Se puede correr varias veces y el resultado es el mismo: no duplica filas.
- **Sellar la versión (*stamp*).** Una base de celda nueva se crea con `create_all` y se marca con la versión de Alembic actual (`c0001`), para que la siguiente migración sepa desde dónde seguir.
- **Inyección de dependencias.** El worker no descifra llaves: recibe una función `model_factory(artist_id)` que se las da. Hoy es una función; en la Fase 3, una petición a la recepción. La celda depende de una interfaz, no del secreto.
- **Round-robin.** Repartir por turnos: cada vuelta empieza por la siguiente celda.

### 3. Componentes y relación con la arquitectura
```text
                     ┌──────────────── RECEPCIÓN (control plane) ─────────────────┐
navegador ── Caddy ─►│ web.py: entrar, sesiones, lista de espera, ajustes, admin  │
                     │ genevieve.db: artists · cells · identities · sessions ·    │
                     │   login_links · oauth_states · rate_events · consents ·    │
                     │   access_requests · preferences · model_keys (cifradas) ·  │
                     │   instagram_connections (cifradas)                         │
                     └──────────┬─────────────────────────────────────────────────┘
                                │ active_cell(engine, artist_id)  ← ¿existe? ¿activa?
                                ▼
          ┌──────── CELDA ART-aaa ────────┐     ┌──────── CELDA ART-bbb ────────┐
          │ accounts/ART-aaa/ (0700)      │     │ accounts/ART-bbb/ (0700)      │
          │   cell.db (0600): jobs ·      │     │   cell.db: jobs ·             │
          │     incoming_uploads          │     │     incoming_uploads          │
          │   perfil, media/, propuestas, │     │   ...                         │
          │   decisiones, traces/         │     │                               │
          └───────────────▲───────────────┘     └───────────────▲───────────────┘
                          └──── worker: recorre las celdas por turnos ───┘
                                (la llave del modelo llega por model_factory)
```

### 4. Archivos creados o modificados
| Archivo | Cambio |
|---|---|
| `src/genevieve/cells.py` | **Nuevo.** `CellBase`, `Cell`, `cell_for()` (valida el id, no "revive" carpetas borradas, crea `cell.db` 0600 y la sella), `close_cell()`, `cell_db_files()`. |
| `src/genevieve/cell_migration.py` | **Nuevo.** Migra la base de cada celda (`migrations_cell/`), copia sus filas viejas (idempotente) y le asigna su celda. |
| `migrations/versions/0006_celdas.py` | **Nuevo.** Tabla `cells`. No borra `jobs` ni `incoming_uploads`: quedan como respaldo. |
| `migrations_cell/` | **Nuevo.** `env.py` y `c0001`: las tablas de la celda, sin llave foránea a `artists`. |
| `src/genevieve/accounts.py` | `CellRecord`, `ControlBase`, `assigned_cell()`, `active_cell()`. El alta asigna la celda. |
| `src/genevieve/jobs.py`, `s3_uploads.py` | Sus tablas heredan de `CellBase`. Sin `ForeignKey("artists.id")`; `artist_id` se conserva como defensa en profundidad. `require_model_key()`: la recepción comprueba la llave antes de encolar. |
| `src/genevieve/web.py` | `cell_engine(session)` y `enqueue_job()`: trabajos y subidas van a la base de la celda; el resto sigue en la recepción. |
| `src/genevieve/worker.py` | `_cells_in_turn()` (round-robin), `_foreign()` (no ejecuta filas ajenas), `recover_cells()`; la limpieza recorre las celdas. |
| `src/genevieve/privacy.py` | Exportar lee los trabajos de la celda y no mete `cell.db` en el ZIP. Borrar cierra la celda antes de borrar la carpeta, quita su fila de `cells` y sus filas de las tablas viejas. |
| `src/genevieve/self_improve.py` | `usage_signals()` suma los conteos de todas las celdas. |
| `src/genevieve/backup.py` | `snapshot_cells()`: copia coherente de cada `cell.db` en `backup/cells/`; quita las de cuentas borradas. |
| `docker-compose.yml`, `Dockerfile` | `migrate` corre también `cell_migration`; restic excluye los `cell.db` vivos; la imagen lleva `migrations_cell/`. |
| `docs/GENEVIEVE_DESPLIEGUE.md` | **§16** (red de seguridad, actualizar, comprobar, volver atrás) y una fila en "Si algo falla". |
| `tests/test_celdas.py` | **Nuevo.** 20 pruebas. Se ajustaron `test_jobs.py`, `test_subida_s3.py`, `test_conversacion.py` y `test_deploy.py`. |

### 5. Decisiones importantes
**Qué tabla va en cada base:**

| Base | Tablas | Por qué |
|---|---|---|
| Recepción | `artists`, `cells` | El directorio: quién existe y a qué celda va. |
| Recepción | `identities`, `login_links`, `sessions`, `oauth_states`, `rate_events` | Entrar pasa **antes** de saber a qué celda ir. |
| Recepción | `access_requests` | La lista de espera existe antes que la artista. |
| Recepción | `consents` | Registro legal de la cuenta: debe sobrevivir aunque la celda esté apagada. |
| Recepción | `model_keys`, `instagram_connections` | Cifradas con `GENEVIEVE_SECRET_KEY`, que en la Fase 3 nunca entra a una celda. |
| Recepción | `preferences` | El tema y el idioma se aplican al entrar. |
| Celda | `jobs`, `incoming_uploads` | Solo le importan a ella. |

- **Las tablas viejas no se borran todavía.** Volver atrás es cambiar de imagen y restaurar una copia; nada se pierde.
- **Borrar una cuenta también limpia las tablas viejas.** Si no, sus encargos seguirían en el respaldo.
- **`cell_for()` nunca crea la carpeta.** Si la cuenta se borró, la celda no "revive" con una petición tardía.
- **El worker incluye cuentas suspendidas** al recorrer: su trabajo pendiente falla con el motivo, como antes, en vez de quedarse en cola para siempre.

### 6. Flujo de datos
1. La artista entra: todo ocurre en la recepción (sesión, cookie, preferencias).
2. Pide un trabajo: la recepción revisa sesión, CSRF y consentimiento, comprueba que tiene llave (`require_model_key`), abre su celda (`active_cell`) y encola en **su** `cell.db`.
3. El worker recorre las celdas por turnos, toma un trabajo, comprueba que la fila sea de esa celda, pide el modelo con `model_factory` (descifrado por la recepción) y guarda el resultado en la celda.
4. Exportar junta la cuenta (recepción) con sus trabajos (celda) en `cuenta.json`. Borrar elimina la carpeta (con `cell.db`) y sus filas de la recepción.
5. Al desplegar: `alembic upgrade head` y luego `cell_migration`, que reparte las filas viejas a cada celda.

### 7. Comandos utilizados
```bash
git worktree add -b celdas-fase1 ../genevieve-os-celdas main   # rama propia sin mover main
PYTHONPATH=src ../genevieve-os/.venv/bin/python -m pytest -q tests/test_celdas.py
PYTHONPATH=src ../genevieve-os/.venv/bin/python -m pytest -q    # suite completa
```
No se corrió ningún comando de AWS ni del servidor.

### 8. Pruebas y resultados observados
- **21 pruebas nuevas** (20 en `test_celdas.py`, 1 en `test_deploy.py`):
  - cada base solo con sus tablas (ni sesiones ni llaves en la celda; ni trabajos en la recepción)
  - `cell.db` 0600 en una carpeta 0700, sellada con `c0001`
  - 5 ids manipulados (`../ART-…`, mayúsculas, vacío…) rechazados; una cuenta sin carpeta no se crea
  - la celda de B no ve los trabajos de A ni con el id exacto; el archivo de B no contiene ni el texto ni el id de A
  - el worker alterna entre celdas y descarta una fila ajena plantada en otra celda
  - la migración reparte 1 y 2 trabajos (y una subida) a la celda correcta, es idempotente y deja el original
  - exportar trae los trabajos sin el archivo `cell.db`; borrar limpia celda, `cells` y tablas viejas sin tocar a la otra artista
  - respaldo coherente por celda (y se quita el de una cuenta borrada); señales de uso sumadas
  - las migraciones de celda coinciden con los modelos y `CELL_SCHEMA_HEAD` con la cabeza de `migrations_cell/`
- **Suite completa:** 942 de 944. Las 2 que fallan son las de `test_conoce.py`, igual que en `main` (921 de 923 antes de este paso).

### 9. Decisiones técnicas y alternativas
| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Una base SQLite por artista | Seguir filtrando por `artist_id` en una sola base | Un contenedor solo puede montar **su** archivo si cada artista tiene el suyo. |
| `create_all` + sello de versión al crear | Correr Alembic cada vez que se abre una celda | Mucho más rápido (las pruebas crean cientos de celdas) y queda igual de migrable. |
| Copiar y conservar las tablas viejas | Moverlas y borrarlas en la misma migración | Volver atrás sin pérdida; se borran cuando el despliegue esté confirmado. |
| Worker por turnos en un solo proceso | Un worker por celda ya | Eso es la Fase 2; hoy cabría un proceso por artista en 2 GB solo con pocas. |
| `model_factory` como interfaz | Que la celda lea `model_keys` | La llave maestra no debe llegar nunca a una celda (Fase 3). |

### 10. Limitaciones, riesgos y pendientes
- **Todavía no hay aislamiento de sistema operativo.** Es el mismo proceso: un fallo de código podría abrir otra celda. Lo que cambió es que los datos ya están separados para la Fase 2.
- **El worker abre la base de todas las celdas** en cada vuelta. Va bien con decenas de artistas; con cientos, la Fase 2 lo reemplaza.
- **El idioma de la artista** lo lee el worker en la recepción. En la Fase 2 debe viajar con el trabajo.
- **El cupo de 5 GB** cuenta también `cell.db` (unos KB).
- **Volver atrás:** imagen `genevieve:antes-paso45` y copia `backup/genevieve-antes-paso45.db` (guía §16).
- **Suite:** las 2 pruebas de `/entrar` en `test_conoce.py` siguen fallando igual que en `main`.

### 11. Cómo reproducir y comprobar
```bash
.venv/bin/python -m pytest -v tests/test_celdas.py
.venv/bin/python -m pytest -q          # todo, menos las 2 de test_conoce ya conocidas
```
En local, después de crear una cuenta y pedir un trabajo: `sqlite3 data/private/accounts/ART-…/cell.db "select id, status from jobs"` muestra el trabajo, y `sqlite3 data/private/genevieve.db ".tables"` no tiene `jobs` (en una base nueva).

### 12. Glosario incremental
| Término | Significado |
|---|---|
| Plano de control | La parte que decide (quién eres, a dónde vas), sin tocar los datos de cada inquilino. |
| Celda | Unidad que contiene todo lo de un inquilino y no comparte estado con las demás. |
| Base por inquilino | Cada cliente tiene su propio archivo o esquema de base de datos. |
| Idempotente | Hacerlo dos veces da lo mismo que hacerlo una. |
| Stamp (Alembic) | Marcar una base con una versión de migración sin correr las migraciones. |
| Inyección de dependencias | Darle a un componente lo que necesita desde fuera, en vez de que lo busque él. |
| Round-robin | Atender por turnos, empezando cada vez por el siguiente. |

### 13. Preguntas de comprensión
1. **¿Por qué las llaves de OpenRouter se quedan en la recepción y no en la celda?** Porque están cifradas con la llave maestra, y en la Fase 3 esa llave nunca entra a una celda: la recepción le da a cada celda solo la llave de su artista.
2. **Si un error de código olvidara filtrar por `artist_id`, ¿podría una artista ver trabajos de otra?** Ya no: la consulta corre sobre la base de **su** celda, donde los trabajos de otra ni siquiera existen. Y la columna `artist_id` se sigue revisando, como segunda capa.
3. **¿Por qué no se borraron las tablas viejas?** Para poder volver atrás sin perder nada. Borrar una cuenta también limpia sus filas de ahí, así que no son un hueco de privacidad.
4. **¿Qué tiene que cambiar en la Fase 2 para que cada celda sea un contenedor?** Un lanzador que cree el contenedor con solo `accounts/ART-…/` montado, la recepción enrutando a `celda-ART-…:8000` y un worker dentro de cada celda en vez del recorrido por turnos.

## Paso 46 — Lanzador, socket proxy y enrutamiento: un contenedor por artista (Fase 2)

**Fecha:** 9 de diciembre de 2026
**Fase:** Infraestructura: aislamiento por artista a nivel de sistema operativo (Fase 2 de 4)
**Estado:**
- ✅ `cell_runner.py`: interfaz `CellRunner`, `InProcessRunner` y `DockerLocalRunner`; token por celda derivado con HMAC
- ✅ `cell_proxy.py`: el único proceso con `docker.sock`; cuatro operaciones fijas sobre contenedores de una sola imagen
- ✅ `cell_main.py`: la celda (web en modo celda + su worker + apagado por inactividad)
- ✅ recepción: reenvía las rutas de la artista a `celda-ART-…:8000`; `/interno/` para contexto e intermediario del modelo
- ✅ red interna por celda: sin internet, sin AWS, sin ver a otras celdas
- ✅ pruebas: 58 nuevas sin Docker y 8 con Docker de verdad (7 pasan; la de endurecimiento espera a la Fase 3)
- ⏳ despliegue (solo con OK; guía §17)
- **$0**: no toca AWS

### 1. Objetivo en lenguaje sencillo
Ahora cada artista tiene **su propio contenedor**: su celda. Se prende cuando entra a Genevieve y se apaga sola si nadie la usa en 15 minutos. La recepción (el contenedor `web`) revisa quién eres y le pasa tu petición a tu celda. La celda solo ve tu carpeta, no tiene internet y no puede hablar con ninguna otra celda. Si algún día algo malicioso (un archivo raro, una respuesta del modelo) lograra tomar el control de una celda, quedaría encerrado con los datos de una sola artista.

### 2. Conceptos nuevos
- **Lanzador (*spawner*).** El componente que crea y destruye los contenedores de las celdas cuando hacen falta.
- **Socket de Docker y *socket proxy*.** `docker.sock` es la puerta de control de Docker: quien la tiene puede crear contenedores con cualquier opción, incluso uno que lea todo el disco del servidor. Por eso la tiene un solo proceso pequeño (el proxy), que expone solo cuatro operaciones con opciones fijas. Es el principio de **mínimo privilegio**.
- **Proxy inverso (*reverse proxy*).** La recepción recibe la petición del navegador y la reenvía a la celda, como Caddy hace con la web. El navegador nunca habla directo con la celda.
- **Red interna de Docker.** Una red `--internal` no tiene salida a internet. Cada celda tiene la suya y solo la comparte con la recepción.
- **Intermediario (*relay*) del modelo.** La celda le manda la conversación a la recepción y la recepción se la manda a OpenRouter con la llave de la artista. La llave no sale de la recepción.
- **Token por celda con HMAC.** `HMAC-SHA256(llave maestra, "celda:ART-…")`: cada celda tiene un token distinto e imposible de adivinar, y la recepción no tiene que guardarlo porque puede recalcularlo.
- **Apagado por inactividad (*idle stop*).** La celda mide cuándo fue la última petición; si pasan 15 minutos y no tiene trabajos pendientes, se apaga. Las revisiones de salud no cuentan como uso.
- **Patrón estrategia (*strategy*).** `CellRunner` es una interfaz con varias implementaciones intercambiables por configuración.

### 3. Componentes y relación con la arquitectura
```text
internet ─► Caddy ─► web = RECEPCIÓN (redes: interna, control, y la de cada celda prendida)
                      │  /entrar, /ajustes, /cuenta, /material/s3, /interno/ (bloqueado en Caddy)
                      │  rutas de la artista ─► ¿sesión? ─► runner.ensure(ART) ─► reenvía con:
                      │       token de la celda + contexto (artista, CSRF, consentimiento, …)
                      │       (sin la cookie de sesión; las respuestas no pueden poner cookies)
                      ▼
   red "control" (interna) ── cell-proxy (docker.sock) ── crea/prende/apaga/quita celdas
                      │
   red genevieve-celda-ART-a (interna) ── celda-ART-a: monta solo accounts/ART-a/
   red genevieve-celda-ART-b (interna) ── celda-ART-b: monta solo accounts/ART-b/
        cada celda: páginas de su artista + su worker; el modelo vía /interno/…/modelo
worker (recepción): S3, limpieza, tendencias y despertar celdas con trabajos pendientes
```

### 4. Archivos creados o modificados
| Archivo | Cambio |
|---|---|
| `src/genevieve/cell_runner.py` | **Nuevo.** `CellRunner`, `InProcessRunner`, `DockerLocalRunner` (habla con el proxy, espera a `/salud`), `cell_token()`, `runner_from_env()`. |
| `src/genevieve/cell_proxy.py` | **Nuevo.** `cell_spec()` (la forma fija de una celda), `network_spec()` (red interna), `DockerCells` (API de Docker por el socket de unix) y la API mínima con su token. |
| `src/genevieve/cell_main.py` | **Nuevo.** `CellIdentity`, `ReceptionClient`, worker de la celda (`run_once`), `Activity` y apagado por inactividad. |
| `src/genevieve/web.py` | Rutas de celda (`is_cell_path`), `ArtistContext`, modo celda (`cell_gate`, sin base de la recepción), reenvío en la recepción (`forward_to_cell`, en streaming), `/interno/celda/ART-…/contexto` y `/modelo/chat/completions`, `cell_settings_from_env()`. Borrar la cuenta quita su celda primero. |
| `src/genevieve/worker.py` | `execute_job()` (el mismo cuerpo en la recepción y en la celda). Con celdas en contenedores no ejecuta trabajos: despierta a las celdas que los tienen (`wake_busy_cells`). |
| `src/genevieve/key_store.py` | `api_key_for()`: la llave descifrada, solo para el intermediario. |
| `docker-compose.yml` | Servicio `cell-proxy` (perfil `celdas`), red `control`, `container_name: genevieve-web`, nombre fijo del volumen y las variables del lanzador. |
| `deploy/Caddyfile` | `/interno/*` responde 404 desde internet. |
| `.env.example` | `GENEVIEVE_CELL_RUNNER` y `GENEVIEVE_CELL_PROXY_TOKEN`. |
| `docs/GENEVIEVE_DESPLIEGUE.md` | **§17** y una fila en "Si algo falla". |
| `tests/test_lanzador.py`, `tests/test_recepcion_celda.py`, `tests/test_celdas_docker.py` | **Nuevos.** Docker de mentira, reenvío en memoria y Docker real. |

### 5. Decisiones importantes
- **La recepción es de confianza; las celdas no.** La recepción conserva el volumen completo (exportar, borrar, Instagram y S3 siguen ahí). Lo que se aísla es lo arriesgado: el agente con el modelo, la ingesta de archivos subidos y la edición con ffmpeg.
- **Celdas sin internet.** Más fuerte que bloquear sitios uno por uno: sin salida no hay robo de datos ni acceso a las credenciales del servidor (IP de metadatos de AWS).
- **El modelo por intermediario** en vez de darle la llave a la celda. Además, el intermediario solo deja pasar `model`, `models`, `messages` y `tools`, y solo modelos `:free`.
- **El contexto viaja en una cabecera** (JSON en base64) y la celda solo lo cree si trae su token y es de su artista. La recepción borra cualquier cabecera `X-Genevieve-*` que mande el navegador.
- **El proxy no recibe opciones**, solo id y token. Imagen, montajes, red y comando los escribe él.
- **Se enciende por configuración.** `GENEVIEVE_CELL_RUNNER=proceso` deja todo como en el Paso 45.

### 6. Flujo de datos
1. La artista abre `/material`. La recepción comprueba la sesión y arma el contexto.
2. `DockerLocalRunner.ensure()`: si no la vio hace menos de 30 s, le pide al proxy `arrancar` (crea red y contenedor si faltan, conecta la recepción a esa red) y espera a que `/salud` conteste con el token correcto.
3. La recepción reenvía la petición (cuerpo en streaming) con el token y el contexto; devuelve la respuesta sin `Set-Cookie` y con sus cabeceras de seguridad.
4. La celda pide un trabajo a su worker. El worker pide el contexto a `/interno/…/contexto` y conversa con el modelo por `/interno/…/modelo`.
5. Sin peticiones durante 15 minutos y sin trabajos pendientes, la celda se apaga. El worker de la recepción la despierta si queda algún trabajo esperando.

### 7. Comandos utilizados
```bash
git switch -c celdas-fase2                       # rama encima de celdas-fase1
PYTHONPATH=src ../genevieve-os/.venv/bin/python -m pytest -q tests/test_lanzador.py tests/test_recepcion_celda.py
docker build -t genevieve:celdas .
GENEVIEVE_DOCKER_TESTS=1 GENEVIEVE_TEST_IMAGE=genevieve:celdas PYTHONPATH=src ../genevieve-os/.venv/bin/python -m pytest -v tests/test_celdas_docker.py
```
Todo en la Mac. Ningún comando de AWS ni del servidor.

### 8. Pruebas y resultados observados
- **`test_lanzador.py` (23):** token distinto por celda; la llave maestra nunca en la especificación; solo la carpeta propia (Subpath) y tendencias en solo lectura; red interna; ids y tokens manipulados rechazados; arrancar dos veces no duplica; una imagen nueva recrea la celda; no toca un contenedor ajeno con el mismo nombre; el proxy exige su token, ignora `Image`, `Privileged` o `Binds` que le manden y no expone la API de Docker.
- **`test_recepcion_celda.py` (35):** qué rutas son de la celda; el inicio lo dibuja la celda; sin sesión no se prende nada; la cookie de sesión no viaja; el navegador no puede inyectar contexto ni token; dos artistas, dos celdas; encolar guarda en su celda y respeta la llave; CSRF en la celda; borrar la cuenta quita la celda; la celda exige su token, no abre la base de la recepción y da 404 a las rutas de la recepción; el intermediario agrega la llave, quita campos extra y rechaza modelos de pago; el worker de la celda y el apagado por inactividad.
- **Con Docker de verdad (`test_celdas_docker.py`, imagen construida en la Mac, Docker 28.5):** el proxy prendió las celdas de A y B y, desde dentro de los contenedores:
  - la celda de A lista solo `['ART-aaaaaaaaaaaa']`, lee su nota y no la de B (`No such file`);
  - no llega a la celda de B, ni a `1.1.1.1`, ni a `169.254.169.254` (metadatos de AWS), ni a openrouter.ai, ni al proxy;
  - la recepción llega a cada una con su token (200) y cada una rechaza el token de la otra (403);
  - la celda da 404 a `/entrar`, `/admin/…`, `/cuenta/exportar` y `/material/s3/estado`;
  - no hay ninguna variable con la llave maestra ni el token de otra celda. La primera corrida marcó `GPG_KEY`: es la huella pública con que se firma Python (viene de la imagen base), no un secreto.
  - Al final no quedó ningún contenedor, red ni volumen de la prueba.
- **Suite completa:** 1000 de 1002, más 8 omitidas (las de Docker real, que se corren aparte). Las 2 que fallan son las de `test_conoce.py`, igual que en `main`. La suite encontró un texto nuevo sin traducir ("Tu espacio está despertando…"), que ya se agregó a `en.json`.

### 9. Decisiones técnicas y alternativas
| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Proxy propio con 4 operaciones | `tecnativa/docker-socket-proxy` | Ese filtra por tipo de llamada (p. ej. "contenedores: sí"), no por imagen ni opciones: igual dejaría crear un contenedor privilegiado. |
| Subcarpeta del volumen (`Subpath`) | Un volumen por artista | No hay que mover datos y la recepción sigue viendo todo para exportar y borrar. Pide Docker ≥ 26. |
| Red interna + intermediario del modelo | Darle la llave a la celda y salida a internet | La llave nunca sale de la recepción y la celda no puede sacar nada. |
| La celda se apaga sola | Un "segador" en la recepción | La celda es quien sabe si tiene trabajos pendientes; no hace falta otro proceso. |
| S3 sigue en la recepción | Mover la subida directa a la celda | Necesita las credenciales del servidor, que la celda no debe tener. |

### 10. Limitaciones, riesgos y pendientes
- **La ingesta de lo que llega por S3** (ffmpeg y Pillow sobre archivos de la artista) todavía corre en el worker de la recepción. Moverla a la celda queda pendiente: la recepción bajaría el archivo verificado y la celda lo ingeriría.
- **El proxy corre como root dentro de su contenedor** para abrir `docker.sock`. Está sin capacidades, con raíz de solo lectura y sin internet, pero quien lo controle controla Docker. Su código es pequeño a propósito.
- **Memoria:** cada celda prendida suma 150–250 MB en un servidor de 2 GB.
- **Primera visita:** la celda tarda unos segundos en prender (se ve "Tu espacio está despertando" si pasa de 60 s).
- **El endurecimiento del contenedor** (solo lectura, sin capacidades, límites, gVisor) es la Fase 3.

### 11. Cómo reproducir y comprobar
```bash
.venv/bin/python -m pytest -v tests/test_lanzador.py tests/test_recepcion_celda.py
docker build -t genevieve:celdas . && GENEVIEVE_DOCKER_TESTS=1 GENEVIEVE_TEST_IMAGE=genevieve:celdas .venv/bin/python -m pytest -v tests/test_celdas_docker.py
```

### 12. Glosario incremental
| Término | Significado |
|---|---|
| Spawner (lanzador) | Componente que crea y apaga contenedores bajo demanda. |
| Socket proxy | Intermediario que expone solo algunas operaciones de Docker. |
| Mínimo privilegio | Darle a cada componente solo el poder que necesita. |
| Proxy inverso | Servidor que recibe peticiones y las reenvía a otro servidor detrás. |
| Red interna | Red de Docker sin salida a internet. |
| HMAC | Firma con una llave secreta: sin la llave no se puede calcular ni falsificar. |
| Idle stop | Apagar algo cuando lleva un tiempo sin usarse. |

### 13. Preguntas de comprensión
1. **¿Por qué no se monta `docker.sock` en la web?** Porque quien lo tiene puede crear un contenedor con todo el disco del servidor. Si alguien tomara la web, tendría el servidor entero. El proxy solo sabe hacer cuatro cosas fijas.
2. **¿Cómo sabe la celda que una petición viene de la recepción y no de otra celda?** Por su token: solo la recepción puede calcularlo, porque usa la llave maestra. Además, otra celda ni siquiera llega por red.
3. **Si la celda no tiene internet, ¿cómo habla con el modelo?** Por la recepción, que agrega la llave de la artista y solo deja pasar modelos gratuitos.
4. **¿Qué pasa con un trabajo pedido justo antes de que la celda se apague?** No se apaga: con trabajos pendientes sigue prendida. Si se cae, el worker de la recepción la despierta.

## Paso 47 — Celdas endurecidas: solo lectura, sin capacidades, límites y secretos fuera (Fase 3)

**Fecha:** 9 de diciembre de 2026
**Fase:** Infraestructura: aislamiento por artista a nivel de sistema operativo (Fase 3 de 4)
**Estado:**
- ✅ celda con raíz de solo lectura, `cap_drop ALL`, `no-new-privileges`, usuario 10001, `/tmp` en memoria sin ejecutables, IPC propio
- ✅ límites de memoria (sin swap extra), CPU y procesos, configurables; gVisor (`runsc`) opcional y solo runtimes conocidos
- ✅ la forma de cada celda lleva una huella: si cambia (límites, token), el proxy la recrea
- ✅ la celda se niega a arrancar si recibe algún secreto; migra su propia base al prender
- ✅ respaldos de todas las celdas, exportar y borrar comprobados con celdas en contenedores
- ✅ 27 pruebas nuevas y 2 con Docker de verdad más (9 de 9 en total)
- ⏳ despliegue (solo con OK; guía §18); gVisor requiere instalarse en el servidor
- **$0**: no toca AWS

### 1. Objetivo en lenguaje sencillo
La Fase 2 encerró a cada artista en su celda. Esta fase hace que las paredes sean gruesas. Aunque alguien lograra ejecutar algo dentro de una celda, no podría modificar el programa, convertirse en administrador, acaparar la memoria o la CPU del servidor, ni encontrar ninguna llave: la celda ni siquiera arranca si le llega una.

### 2. Conceptos nuevos
- **Raíz de solo lectura (`--read-only`).** El sistema de archivos del contenedor no se puede modificar. Solo se escribe en la carpeta de la artista y en `/tmp` (en memoria).
- **Capacidades de Linux (`--cap-drop ALL`).** Los poderes de root vienen en piezas (cambiar dueños de archivos, abrir puertos bajos, manejar la red…). Quitarlas todas deja al proceso sin ninguno.
- **`no-new-privileges`.** Impide ganar privilegios después de arrancar (por ejemplo, con un programa *setuid*).
- **Usuario sin privilegios.** La celda corre como `10001`, no como root.
- **cgroups (límites).** El kernel limita memoria, CPU y número de procesos de cada contenedor. Una celda descontrolada no tumba a las demás ni a la recepción.
- **gVisor (`runsc`).** Un kernel escrito en espacio de usuario que atiende las llamadas al sistema de la celda. Una falla del kernel real queda detrás de otra capa.
- **Defensa en profundidad.** Varias capas independientes: si una falla, quedan las otras.
- **Huella de configuración.** Un hash de la forma de la celda permite saber si una celda vieja ya no corresponde a la configuración actual.

### 3. Componentes y relación con la arquitectura
```text
cell-proxy ── cell_spec(ART, token, config)
                ├─ Mounts: solo accounts/ART (rw) + shared (ro)
                ├─ NetworkMode: genevieve-celda-ART (interna)
                ├─ User 10001 · ReadonlyRootfs · CapDrop ALL · no-new-privileges · IpcMode private
                ├─ Memory = MemorySwap · NanoCpus · PidsLimit · Tmpfs /tmp (noexec)
                ├─ Runtime: runsc (opcional; solo runc/runsc)
                └─ Labels: genevieve.celda=ART, genevieve.forma=<huella>  → si cambia, se recrea
celda al arrancar: refuse_secrets() → migrate_own_database() → web en modo celda + worker
```

### 4. Archivos creados o modificados
| Archivo | Cambio |
|---|---|
| `src/genevieve/cell_proxy.py` | Endurecimiento en `cell_spec()`; `ProxyConfig` con memoria, CPU, procesos, `/tmp` y runtime; `runtime_from_env()` (solo `runc` o `runsc`); huella `genevieve.forma` y recreación si cambia. |
| `src/genevieve/cell_main.py` | `FORBIDDEN_ENV` y `refuse_secrets()`; `migrate_own_database()` al arrancar. |
| `docker-compose.yml` | El proxy pasa `GENEVIEVE_CELL_MEMORY_MB`, `GENEVIEVE_CELL_CPUS` y `GENEVIEVE_CELL_RUNTIME`. |
| `docs/GENEVIEVE_DESPLIEGUE.md` | **§18** (límites, comprobar, gVisor) y dos filas en "Si algo falla". |
| `tests/test_endurecimiento.py` | **Nuevo.** 27 pruebas. |
| `tests/test_celdas_docker.py` | La prueba de endurecimiento ya corre (no se omite) y una nueva de quitar una celda. |

### 5. Decisiones importantes
- **1 GB por celda por defecto.** Editar video con ffmpeg necesita memoria. Con 2 GB en el servidor caben pocas celdas a la vez, pero se apagan solas; el límite se ajusta en `.env`.
- **Sin swap extra (`MemorySwap = Memory`).** Una celda que se pasa se reinicia en lugar de volver lento todo el servidor.
- **`/tmp` sin permiso de ejecutar.** Un atacante no puede bajar y correr un programa ahí. (Tampoco podría bajarlo: no hay internet.)
- **gVisor opcional y apagado por defecto.** Necesita instalarse en el servidor y hace más lenta la edición de video. Queda listo para cuando se quiera.
- **Lista negra de secretos en la celda.** Es una red de seguridad contra un error de configuración, no la defensa principal (el proxy no recibe `.env`).

### 6. Flujo de datos
1. La recepción pide la celda; el proxy calcula la forma y su huella.
2. Si existe una celda con otra imagen u otra huella, la quita y la crea de nuevo; si no, solo la prende.
3. La celda arranca: revisa que no le llegó ningún secreto, migra su base y empieza a atender.
4. Si se queda sin memoria, Docker la detiene; la siguiente visita (o el worker de la recepción, si había trabajos) la vuelve a prender.

### 7. Comandos utilizados
```bash
git switch -c celdas-fase3
docker build -t genevieve:celdas .
GENEVIEVE_DOCKER_TESTS=1 GENEVIEVE_TEST_IMAGE=genevieve:celdas PYTHONPATH=src ../genevieve-os/.venv/bin/python -m pytest -v tests/test_celdas_docker.py
PYTHONPATH=src ../genevieve-os/.venv/bin/python -m pytest -q tests/test_endurecimiento.py
```

### 8. Pruebas y resultados observados
- **`test_endurecimiento.py` (27):** la forma endurecida completa; límites y gVisor por configuración; 4 runtimes no permitidos rechazados; red sin salida; un cambio de límites o de llave maestra recrea la celda; la celda no arranca con ninguno de los 8 secretos; la especificación no lleva ninguno; migración de una base vieja al arrancar; el respaldo diario incluye las celdas; solo el proxy tiene `docker.sock`; el proxy endurecido y sin `.env`; red de control interna; restic no copia bases vivas; Caddy bloquea `/interno/`; exportar con celdas en memoria trae el trabajo hecho en la celda.
- **Con Docker de verdad (9 de 9):** además de lo del Paso 46, `docker inspect` confirma `ReadonlyRootfs`, `CapDrop [ALL]`, `no-new-privileges`, memoria, CPU, procesos y usuario `10001:10001`. Escribir en `/app` falla con `Read-only file system` y `os.getuid()` es 10001. **La aplicación arranca y contesta así endurecida.** Quitar la celda de B borra su contenedor y su red, y la de A sigue contestando. No quedó nada de la prueba.
- **gVisor:** no está instalado en la Mac, así que solo se probó que la opción llega a la especificación.
- **Suite completa:** 1027 de 1029, más 9 omitidas (las de Docker real, que se corren aparte y pasaron 9 de 9). Las 2 que fallan son las de `test_conoce.py`, igual que en `main`.

### 9. Decisiones técnicas y alternativas
| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Endurecer en `cell_spec()` | Pedirle al administrador que lo ponga en compose | La celda la crea el proxy, no compose; así ninguna celda puede salir sin endurecer. |
| Huella de la forma en una etiqueta | Comparar campo por campo con `docker inspect` | Docker normaliza valores al guardarlos; comparar la huella de lo que pedimos es simple y exacto. |
| gVisor opcional | Kata Containers o Firecracker | Necesitan virtualización anidada, que un EC2 pequeño no da. gVisor corre en cualquier Linux. |
| Rechazar secretos al arrancar | Solo confiar en el proxy | Defensa en profundidad: un error en compose no debe poner la llave maestra en una celda. |

### 10. Limitaciones, riesgos y pendientes
- **El kernel es compartido** (sin gVisor): una falla grave del kernel podría romper el aislamiento. gVisor reduce ese riesgo.
- **Seccomp y AppArmor** quedan con los perfiles por defecto de Docker, que ya bloquean decenas de llamadas peligrosas. Un perfil propio sería trabajo futuro.
- **La ingesta de lo que llega por S3** sigue en la recepción (Paso 46).
- **Memoria del servidor:** con 2 GB, tres celdas editando video a la vez no caben.

### 11. Cómo reproducir y comprobar
```bash
.venv/bin/python -m pytest -v tests/test_endurecimiento.py
docker build -t genevieve:celdas . && GENEVIEVE_DOCKER_TESTS=1 GENEVIEVE_TEST_IMAGE=genevieve:celdas .venv/bin/python -m pytest -v tests/test_celdas_docker.py
```

### 12. Glosario incremental
| Término | Significado |
|---|---|
| Read-only rootfs | Sistema de archivos del contenedor que no se puede modificar. |
| Capabilities | Los poderes de root, separados en piezas que se pueden quitar. |
| no-new-privileges | Opción que impide ganar privilegios después de arrancar. |
| cgroups | Mecanismo del kernel que limita memoria, CPU y procesos. |
| gVisor | Kernel en espacio de usuario que se interpone entre el contenedor y el kernel real. |
| OOM | "Out of memory": el proceso pasó su límite de memoria y el kernel lo detiene. |
| Defensa en profundidad | Varias capas de protección independientes. |

### 13. Preguntas de comprensión
1. **Si un atacante ejecuta código en una celda, ¿puede cambiar el programa para que haga otra cosa la próxima vez?** No: la raíz es de solo lectura y la celda se recrea desde la imagen.
2. **¿Por qué `MemorySwap` es igual a `Memory`?** Para que una celda que se pasa de memoria se detenga, en lugar de usar el disco como memoria y volver lento todo el servidor.
3. **¿Qué gana Genevieve con gVisor y por qué no está encendido?** Una capa más contra fallas del kernel. Pide instalarse en el servidor y hace más lenta la edición de video, así que queda como opción.
4. **¿Qué pasa si por error alguien le pasa el `.env` completo al proxy?** Las celdas no reciben `.env` (el proxy arma su entorno), y aunque llegara un secreto, la celda se niega a arrancar.

## Paso 48 — Lanzadores intercambiables: la interfaz CellRunner y Fargate como trabajo futuro (Fase 4)

**Fecha:** 9 de diciembre de 2026
**Fase:** Infraestructura: aislamiento por artista a nivel de sistema operativo (Fase 4 de 4)
**Estado:**
- ✅ interfaz `CellRunner` con tres implementaciones: `InProcessRunner`, `DockerLocalRunner` y `FargateRunner` (esqueleto)
- ✅ pruebas de conformidad: el mismo contrato se comprueba contra cada lanzador
- ✅ `GENEVIEVE_CELL_RUNNER=fargate` falla al arrancar con un mensaje claro
- ✅ diseño de la versión con Fargate en `docs/CELDAS_FARGATE.md`
- ⏳ implementar Fargate: solo si se pide, con OK en cada recurso de AWS
- **$0**: no toca AWS

### 1. Objetivo en lenguaje sencillo
Hoy todas las celdas viven en un solo servidor. Si algún día Genevieve tiene muchas artistas, podrían vivir en AWS Fargate, que prende un contenedor por tarea sin manejar servidores. Este paso deja la puerta lista: la recepción solo habla con una interfaz, y cambiar dónde viven las celdas es cambiar una variable. Fargate en sí **no** se implementa todavía.

### 2. Conceptos nuevos
- **Interfaz (*Protocol* en Python).** Un contrato: qué métodos debe tener algo, sin decir cómo los hace.
- **Patrón estrategia (*strategy*).** Varias implementaciones del mismo contrato, elegidas por configuración.
- **Pruebas de conformidad (*contract tests*).** Las mismas pruebas, repetidas contra cada implementación, para comprobar que todas cumplen el contrato.
- **Fallar rápido (*fail fast*).** Una configuración imposible debe detener el arranque, no aparecer como error a la mitad de una petición.
- **ECS Fargate.** Servicio de AWS que corre contenedores sin servidor propio; cobra por el tiempo que corre cada tarea.

### 3. Componentes y relación con la arquitectura
```text
recepción (web.py, worker.py) ──► CellRunner: ensure · wake · stop · remove · forwards
                                     ├─ InProcessRunner   "proceso"  (todo en un contenedor)
                                     ├─ DockerLocalRunner "docker"   (socket proxy en este servidor)
                                     └─ FargateRunner     "fargate"  (futuro: ECS + EFS + Cloud Map)
                         runner_from_env(GENEVIEVE_CELL_RUNNER)
```

### 4. Archivos creados o modificados
| Archivo | Cambio |
|---|---|
| `src/genevieve/cell_runner.py` | `FargateRunner` (lanza `NotImplementedError` al construirse) y `runner_from_env` acepta `fargate`. |
| `docs/CELDAS_FARGATE.md` | **Nuevo.** Cómo se traduciría cada pieza a ECS/EFS/Cloud Map/IAM, esbozo, costos y pasos. |
| `docs/GENEVIEVE_DESPLIEGUE.md` | **§19** y una fila en "Si algo falla". |
| `tests/test_lanzadores_contrato.py` | **Nuevo.** 25 pruebas de conformidad y de configuración. |

### 5. Decisiones importantes
- **No implementar Fargate sin que se pida.** Necesita recursos de AWS fuera del plan gratuito (ECR, EFS, ECS) y cada uno requiere OK.
- **El esqueleto falla al construirse**, no al usarse: si alguien lo elige por error, la web no arranca y el registro dice qué hacer.
- **El código no importa boto3.** Hay una prueba que lo comprueba: este paso no puede tocar AWS ni por accidente.

### 6. Flujo de datos
Igual que en los Pasos 46–47. Lo único nuevo es la elección al arrancar: `settings_from_env()` llama a `runner_from_env()`, que construye el lanzador pedido o se detiene con un error.

### 7. Comandos utilizados
```bash
git switch -c celdas-fase4
PYTHONPATH=src ../genevieve-os/.venv/bin/python -m pytest -v tests/test_lanzadores_contrato.py
```

### 8. Pruebas y resultados observados
- **`test_lanzadores_contrato.py` (25):** cada lanzador (en proceso, Docker con el Docker de mentira y el de memoria de las pruebas) cumple la interfaz; `ensure` devuelve una dirección distinta por artista cuando reenvía; es idempotente; el ciclo completo (prender, despertar, apagar, volver a prender, quitar) funciona; los lanzadores reales rechazan 5 ids manipulados en los 4 métodos; quitar en Docker no deja contenedor; por defecto es "proceso"; "docker" por configuración; "fargate" falla al arrancar y declara la misma interfaz; el módulo no usa boto3; un valor desconocido es error; la app no arranca con "fargate".
- **Suite completa:** 1052 de 1054, más 9 omitidas (las de Docker real). Las 2 que fallan son las de `test_conoce.py`, igual que en `main`.

### 9. Decisiones técnicas y alternativas
| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| `Protocol` de Python | Clase base abstracta (`ABC`) | El lanzador de pruebas no tiene que heredar nada; basta con que tenga los métodos. |
| Esqueleto que falla | No crear la clase hasta implementarla | Deja escrito el contrato que deberá cumplir y prueba que la elección por configuración funciona. |
| Fargate como siguiente paso | Kubernetes (EKS) | Para pocas artistas, EKS es mucho más caro y complejo; Fargate prende una tarea por celda y se paga por uso. |

### 10. Limitaciones, riesgos y pendientes
- **Fargate no existe todavía.** El diseño tiene preguntas abiertas: arranque en frío de 30–60 s con una imagen de 2 GB, y cómo exportar o borrar sin el volumen local (EFS).
- **Las pruebas de conformidad no cubren la red real**; para eso están las de Docker real (`test_celdas_docker.py`).

### 11. Cómo reproducir y comprobar
```bash
.venv/bin/python -m pytest -v tests/test_lanzadores_contrato.py
GENEVIEVE_CELL_RUNNER=fargate .venv/bin/python -m genevieve.web   # debe negarse a arrancar
```

### 12. Glosario incremental
| Término | Significado |
|---|---|
| Interfaz / Protocol | Contrato de métodos que varias implementaciones deben cumplir. |
| Strategy | Patrón: elegir entre implementaciones intercambiables. |
| Contract tests | Las mismas pruebas aplicadas a cada implementación. |
| Fail fast | Detenerse al arrancar ante una configuración imposible. |
| ECS Fargate | Contenedores en AWS sin manejar servidores, cobrados por uso. |
| EFS | Disco de red de AWS que varias tareas pueden montar. |

### 13. Preguntas de comprensión
1. **¿Qué tendría que cambiar en `web.py` para usar Fargate?** Nada: solo se implementa `FargateRunner` y se cambia la variable.
2. **¿Por qué el esqueleto falla al construirse y no al llamar a `ensure`?** Para que el error salga al arrancar, no cuando una artista intenta entrar.
3. **¿Cómo sabremos que un `FargateRunner` futuro es correcto?** Agregándolo a `LANZADORES` en `test_lanzadores_contrato.py`: debe pasar las mismas pruebas que los otros.

## Paso 49 — Prueba de punta a punta con el stack completo y demo local de las celdas

**Fecha:** 9 de diciembre de 2026
**Fase:** Infraestructura: aislamiento por artista (cierre y verificación)
**Estado:**
- ✅ stack completo en la Mac (recepción, worker, proxy y celdas reales) recorrido en el navegador como una artista
- ✅ 1 error real encontrado y corregido: en un volumen nuevo ninguna celda podía prender
- ✅ el proxy ahora registra el motivo que da Docker
- ✅ `docker-compose.demo.yml` y `deploy/demo-celdas.sh` para presentar
- ✅ 4 pruebas nuevas
- **$0**: no toca AWS ni el servidor

### 1. Objetivo en lenguaje sencillo
Las pruebas automáticas comprobaban cada pieza por separado y el aislamiento con contenedores de juguete. Faltaba lo que verá alguien en una presentación: entrar, que se prenda tu celda, subir material, pedir algo, que la celda se apague sola y vuelva a prender, descargar tus datos y borrar una cuenta. Se hizo todo eso en el navegador, con contenedores reales.

### 2. Conceptos nuevos
- **Prueba de punta a punta (*end-to-end*).** Usar el sistema completo como lo usaría una persona, no por piezas.
- **Archivo de *override* de compose.** Un segundo archivo (`-f docker-compose.demo.yml`) que cambia solo algunas cosas del principal.
- **Interpolación de variables en compose.** `${GENEVIEVE_IMAGE:-genevieve:local}`: usa la variable si existe; si no, el valor de siempre.

### 3. Componentes y relación con la arquitectura
```text
navegador ─► localhost:8000 (solo 127.0.0.1) ─► recepción (modo local) ─► celda-ART-a, celda-ART-b
                                               worker · cell-proxy (docker.sock)
docker-compose.yml + docker-compose.demo.yml + .env.demo  →  proyecto "genevieve-demo"
```

### 4. Archivos creados o modificados
| Archivo | Cambio |
|---|---|
| `src/genevieve/web.py` | Con celdas, la recepción crea `shared/` al arrancar. En modo local, `GENEVIEVE_LISTEN_HOST` (solo para la demo en Docker). |
| `src/genevieve/cell_proxy.py` | El error de Docker incluye su mensaje (sin secretos). |
| `docker-compose.yml` | Imagen, volumen y archivo `.env` configurables; por defecto, los mismos de siempre. |
| `docker-compose.demo.yml` | **Nuevo.** Modo local, puerto solo en 127.0.0.1, sin Caddy, celdas que se apagan a los 2 minutos. |
| `deploy/demo-celdas.sh` | **Nuevo.** `preparar`, `arrancar`, `enlace`, `celdas`, `apagar`, `borrar`. |
| `docs/GENEVIEVE_DESPLIEGUE.md` | **§20** (demo local). |
| `tests/test_endurecimiento.py` | 4 pruebas nuevas. |

### 5. Decisiones importantes
- **Demo con imagen, volumen y `.env` propios**, para no tocar nada de `~/Tesis/genevieve-os`.
- **El compose del servidor no cambia por defecto.** Las variables nuevas tienen como valor por defecto lo de antes.
- **La recepción crea `shared/`** (y no el proxy): la recepción es la dueña del volumen; el proxy no lo monta.

### 6. Flujo de datos (lo que se recorrió)
1. Entrar con enlace → la recepción crea la cuenta → `ensure` → el proxy crea red y contenedor → la celda migra su base y contesta `/salud` → el inicio lo dibuja la celda.
2. Aviso y perfil: formularios con CSRF que viajan por la recepción hasta la celda.
3. Subir una imagen: el archivo viaja en streaming; la celda guarda el original y la copia de trabajo.
4. Pedir algo: la celda pide su contexto a `/interno/…/contexto` y conversa por `/interno/…/modelo`. La recepción le agrega la llave y llama a OpenRouter.
5. 2 minutos sin uso → la celda se apaga (`Exited (0)`) → al volver a entrar, se prende sola.
6. Descargar mis datos: el zip trae perfil, catálogo, original, copia de trabajo y la traza del trabajo.
7. Segunda artista: su propia celda y red. Al borrar su cuenta desaparecen su contenedor, su red y su carpeta; la primera sigue prendida.

### 7. Comandos utilizados
```bash
deploy/demo-celdas.sh arrancar
deploy/demo-celdas.sh enlace
deploy/demo-celdas.sh celdas
```

### 8. Pruebas y resultados observados
- **El error que encontró la demo:** al prender la primera celda, Docker respondió `cannot access path …/_data/shared: no such file or directory`. En un volumen nuevo, la carpeta de tendencias todavía no existe, y la celda la monta en solo lectura. El proxy solo decía `RuntimeError`. Ahora la recepción crea la carpeta al arrancar y el proxy registra el motivo. **Esto también habría pasado en el servidor si `shared/` no existía.**
- **Trabajo con el modelo:** para no usar tu cuenta, se guardó una llave falsa en la recepción. La celda llegó hasta OpenRouter a través de la recepción y OpenRouter contestó `401 User not found`, que es lo correcto con una llave falsa. Con tu llave, el trabajo se completa.
- **`docker inspect` de la celda real:** `ReadonlyRootfs=true`, `CapDrop=[ALL]`, `User=10001:10001`, `Memory=1073741824`, red `genevieve-celda-ART-…`.
- **Pruebas nuevas (4):** la recepción crea `shared/` con celdas y no lo crea sin celdas; el proxy incluye el motivo de Docker; la demo publica solo en 127.0.0.1, sin `docker.sock` extra ni `env_file`, y el compose del servidor conserva sus valores de siempre.
- **Suite completa:** 1056 de 1058, más 9 omitidas (las de Docker real). Las 2 que fallan son las de `test_conoce.py`, igual que en `main`.

### 9. Decisiones técnicas y alternativas
| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Override de compose para la demo | Un compose aparte | Así la demo usa exactamente los mismos servicios que el servidor. |
| Crear `shared/` en la recepción | Montar `shared` solo si existe | La celda espera encontrarla; además, así funciona aunque nunca se hayan calculado tendencias. |
| Llave falsa para probar el modelo | Usar la cuenta real | No se usa ni se ve ninguna llave real. |

### 10. Limitaciones, riesgos y pendientes
- **Conectar OpenRouter en la demo** usa tu cuenta real (OAuth). Hay que hacerlo tú.
- **La demo usa http en localhost.** Las cookies `Secure` funcionan porque los navegadores tratan a localhost como seguro.
- Lo demás sigue como en los Pasos 46–48 (S3 en la recepción, Fargate como trabajo futuro).

### 11. Cómo reproducir y comprobar
```bash
deploy/demo-celdas.sh arrancar && open http://localhost:8000
```

### 12. Glosario incremental
| Término | Significado |
|---|---|
| End-to-end | Probar el sistema completo como lo usaría una persona. |
| Compose override | Archivo que cambia partes de otro compose. |
| Interpolación | Sustituir `${VARIABLE:-por_defecto}` al leer el compose. |

### 13. Preguntas de comprensión
1. **¿Por qué las pruebas automáticas no encontraron el error de `shared/`?** Porque su montaje de prueba creaba esa carpeta. Probar con un volumen vacío, como uno nuevo de verdad, lo reveló.
2. **¿Por qué la demo no toca el servidor?** Usa otra imagen, otro volumen, otro `.env` y otro nombre de proyecto, y publica solo en 127.0.0.1.
3. **¿Qué prueba el `401 User not found`?** Que la petición salió de la celda, pasó por la recepción y llegó a OpenRouter. Solo faltaba una llave real.

### Despliegue de las celdas en meetgenevieve.com (9 de diciembre de 2026)

Con OK de Genn ("Despliega ya"). Mismo protocolo que el Paso 44:
- puerto 22 abierto solo para su IP (regla `sgr-013e75e065c1b53de`) y quitado al terminar; quedan solo 80 y 443;
- copias para volver atrás: imagen `genevieve:antes-paso45`, base `private/backup/genevieve-antes-paso45.db`, `~/docker-compose.antes-paso45.yml` y `~/.env.antes-celdas`.

**Servidor antes:** Docker 29.1.3 (las celdas piden ≥ 26), volumen `genevieve-os_genevieve-data`, 2 cuentas, 880 MB de memoria libre.

**1. Separación de bases (celdas apagadas).** `git archive celdas-demo` → `scp` → `docker compose up -d --build`. `migrate` llevó la recepción a 0006 y creó la base de cada celda:
- `ART-97b6…`: 25 trabajos y 4 subidas;
- `ART-95e9…`: 1 trabajo.

Las dos bases quedaron en `c0001`. Se reinició Caddy para que tomara el bloqueo de `/interno/`: desde internet responde 404.

**2. Celdas encendidas.** Se agregaron al `.env` `GENEVIEVE_CELL_PROXY_TOKEN` (generado en el servidor, nunca impreso) y `GENEVIEVE_CELL_RUNNER=docker`, y se corrió `docker compose --profile celdas up -d`. La recepción prendió la celda de `ART-97b6…` a través del proxy.

**Comprobado dentro de la celda real:**
- solo ve su carpeta;
- `1.1.1.1`, `169.254.169.254` y `openrouter.ai` están bloqueados;
- no tiene ninguna variable con secretos;
- escribir en `/app` falla;
- corre como uid 10001;
- llega a la recepción (`/interno/…/contexto` responde 200).

`docker inspect`: solo lectura, `CapDrop [ALL]`, 1 GB de memoria y su red propia. Sin errores en los registros. La página pública responde 200.

**Memoria con una celda prendida:** quedan 758 MB disponibles de 1834.

**Pendiente:** entrar con su sesión y pedirle algo a Genevieve, para ver la respuesta del modelo a través del intermediario.

**Volver atrás:**
- Solo las celdas: `GENEVIEVE_CELL_RUNNER=proceso` en `.env` y `docker compose up -d` (guía §17).
- Todo: guía §16, "Volver atrás".

## Paso 50 — Genevieve sabe cómo es la app, e Instagram a la vista

**Fecha:** 9 de diciembre de 2026
**Estado:** ✅ desplegado en meetgenevieve.com (con OK de Genn: "Sí, haz todo"). El puerto 22 se abrió solo para su IP (`sgr-0b54f54674f93f6fe`) y se quitó al terminar; quedan solo 80 y 443.

**Qué pasó.**
- En la PWA, Genn no encontraba cómo conectar Instagram.
- Le preguntó a Genevieve dónde hacerlo, y Genevieve contestó "no conecto con Instagram".

**Diagnóstico.**
- **Servidor:** bien. `META_APP_ID`, `META_APP_SECRET` y `META_CONFIG_ID` tienen valor, y la recepción detecta Instagram como configurado. La celda sí dibujaba «Conectar mi Instagram», pero solo al final de Inicio, en «Tu cuenta», donde no se veía.
- **Service worker:** no era la causa. Las páginas siempre se piden a la red.
- **Genevieve:** el modelo no sabía nada de la interfaz de la app. Su prompt solo traía reglas, perfil y biblioteca.

**Cambios.**
- `harness.py`: `APP_GUIDE`. Le describe a Genevieve las secciones de la app y dónde está cada cosa, incluido Instagram (solo lectura, nunca publica). No nombra nada del funcionamiento interno; hay una prueba que lo comprueba.
- El experimento de la tesis usa `app_guide=False`, para que sus prompts sigan iguales a los del piloto.
- `inicio.html`: una tarjeta «Conecta tu Instagram» a la vista. Aparece cuando Instagram está configurado y la artista aún no lo conecta.
- 4 pruebas nuevas. Suite: 1060 de 1062 (las 2 de `test_conoce` ya fallaban).

**Despliegue.**
- Imagen anterior guardada como `genevieve:antes-paso50`.
- `git archive` → `scp` → `docker compose --profile celdas up -d --build`. Luego se detuvieron las celdas viejas, para que se recrearan con la imagen nueva.

**Comprobado en producción.**
- El Inicio de la cuenta `ART-97b6…`, dibujado por su celda, muestra «Conecta tu Instagram».
- La guía está dentro de la celda.
- La página pública responde 200.
- Las rutas de Instagram (`/conectar/instagram`, `/instagram/actualizar`, …) las atiende la recepción, que tiene las claves de Meta. La celda no las tiene.

**Pendiente:** que Genn conecte Instagram desde la PWA. La app de Meta sigue en modo desarrollo, así que solo puede conectarse quien tenga un rol en ella.

### Ajuste del Paso 50: por qué Meta "no encuentra" la cuenta de Instagram (9 de diciembre de 2026)

- **Qué pasó.** Genn conectó desde la PWA. Meta la dejó autorizar, pero Genevieve respondió "No encontramos una cuenta profesional de Instagram en lo que autorizaste".
- **Qué faltaba en el código:**
  - los fallos de Meta (`debug_token`, `me/accounts`) se tragaban sin anotarse, así que no se sabía qué paso falló;
  - una página de Facebook que vive dentro de un **portafolio de negocio** no sale en `me/accounts` si no se pide `business_management`.
- **Cambio:** `find_account` busca en tres lugares.
  1. Las cuentas de Instagram del token (`granular_scopes`).
  2. **Nuevo:** las páginas que la artista marcó (`target_ids` de `pages_show_list`); a cada una se le pregunta por su `instagram_business_account`.
  3. `me/accounts`.
- **Registro:** si no encuentra nada, deja anotado qué permisos concedió Meta y cuántas páginas vio, nunca el token. El mensaje para la artista dice qué revisar: Instagram profesional, vinculado a una página de Facebook, y marcar esa página y esa cuenta al conectar.
- **Pruebas:** 15 de 15 en `tests/test_instagram.py` (+2: cuenta encontrada por la página autorizada; mensaje claro y registro sin token).
- **Despliegue (9 de diciembre de 2026, con OK de Genn: "Yes, deploy"):** puerto 22 solo para su IP (`sgr-0d655f9beafc9548c`), quitado al terminar; quedan 80 y 443. Copias: imagen `genevieve:antes-instagram` y base `private/backup/genevieve-antes-instagram.db` (copia coherente con `sqlite3.backup`). `git archive` → `scp` → `docker compose --profile celdas up -d --build`; se detuvieron las celdas viejas para que se recreen con la imagen nueva. Comprobado: código nuevo en la recepción, Instagram configurado, web sana, sin errores en los registros.
- **Si vuelve a fallar:** `docker compose logs web | grep Instagram` dice qué permisos concedió Meta y cuántas páginas vio.

---

## Paso 51 — Conectar Instagram con Instagram, sin Facebook ni página

**Fecha:** 9 de diciembre de 2026
**Estado:** código listo y probado; falta el secreto de Instagram en el servidor y el despliegue.

**Qué pasó.**
- Con el ajuste del Paso 50, el error dijo exactamente qué faltaba: Meta concedió permisos, pero **no compartió ninguna página de Facebook ni cuenta de Instagram**.
- Facebook Login for Business llega a Instagram **a través de una página de Facebook**. Sin página vinculada, la pantalla de Meta no tiene nada que ofrecer.
- Genn ya era **Instagram Tester** con `genns.archive`. Ese rol es de otro producto de Meta: **Instagram API with Instagram Login**.

**Decisión de la creadora.** Pasar a Instagram Login: es lo lógico para artistas, porque entran con su Instagram y no necesitan una página de Facebook.

**Conceptos.**
- **Instagram Login:**
  - autoriza en `instagram.com/oauth/authorize`;
  - cambia el código en `api.instagram.com/oauth/access_token`, con un POST;
  - lee en `graph.instagram.com`.
  - Permisos: `instagram_business_basic` e `instagram_business_manage_insights`.
- **Token:** dura 1 hora y se cambia por uno de 60 días (`ig_exchange_token`). Se renueva con `ig_refresh_token` (Meta lo permite pasadas 24 horas).
- **Instagram Tester:** mientras la app esté en desarrollo, solo pueden conectarse las cuentas invitadas que aceptaron. Para cualquier artista hace falta la revisión de Meta (App Review).

**Cambios.**
- `instagram.py`:
  - **`InstagramLogin`**, con la misma interfaz que `MetaGraph` (patrón *Strategy*, como los lanzadores de celdas). El resto de la app no cambió.
  - Las publicaciones y métricas se leen con una función compartida por los dos caminos.
  - **El único POST** es `_post_token`, en la dirección fija de Meta. La prueba de "no puede publicar" ahora comprueba que no hay ningún otro POST en el módulo.
  - Si la cuenta es personal, el mensaje explica cómo cambiarla a profesional.
  - Si no se dio el permiso básico, no se guarda nada.
  - **Renovación:** cada «Actualizar mis métricas» renueva el token y lo guarda cifrado, así la conexión no caduca a los 60 días.
- `web.py`: `instagram_from_env`. Prefiere `INSTAGRAM_APP_ID`/`INSTAGRAM_APP_SECRET`; si no están, usa Facebook Login como antes.
- `deploy/guardar-secreto-instagram.sh`: guarda el App ID y el secreto en `.env` sin mostrarlos (`read -s`, permisos 600, copia del `.env` anterior).
- **Webhook mínimo** (`/webhooks/instagram`), porque el panel de Meta lo pide para terminar la configuración:
  - el GET responde el `hub.challenge` solo si el token de verificación coincide;
  - el POST exige la firma `X-Hub-Signature-256` (HMAC-SHA256 con el secreto de la app), responde 200 y **no guarda nada**;
  - es la única ruta POST sin comprobación de origen: la reemplaza la firma;
  - sin configurar, responde 404. mTLS no se activó (Meta lo deja opcional).
- La celda se niega a arrancar si recibe `INSTAGRAM_APP_SECRET` o `INSTAGRAM_WEBHOOK_VERIFY_TOKEN`.
- Guía §21: los pasos en el panel de Meta y en el servidor.

**Pruebas:** 26 en `tests/test_instagram.py` (+11). Cubren:
- que se prefiera Instagram Login;
- que la dirección vaya a instagram.com y solo pida lectura;
- la conexión de principio a fin (código → token largo → cuenta → publicaciones → renovación);
- cuenta personal, permiso faltante y errores sin el secreto;
- la renovación guardada cifrada;
- el webhook: token correcto, firma válida o falsa, sin configurar = 404, y que no va a la celda.

**Para la tesis.** Meta tiene dos caminos para lo mismo, y el viejo (Facebook + página) le pone a la artista una barrera que no tiene nada que ver con su obra. La infraestructura de la plataforma decide quién puede usar la herramienta.

### Paso 51: en pausa (9 de diciembre de 2026)

**Desplegado** (con OK de Genn: "si"), con copias `genevieve:antes-paso51`, `private/backup/genevieve-antes-paso51.db` y `.env.antes-unified-login`. El puerto 22 se abrió solo para su IP (`sgr-001436e065a88891a`) y se quitó al terminar; quedan 80 y 443.

**En el servidor:**
- `META_CONFIG_ID=1611059480208303` (plantilla «Instagram API (unified login)», «Instagram Login Compatible»);
- `INSTAGRAM_WEBHOOK_VERIFY_TOKEN` generado en el servidor;
- no hay `INSTAGRAM_APP_ID`/`SECRET`: este panel de Meta no tiene una app de Instagram aparte.

**Funciona:**
- Meta verificó el webhook (`200 OK`);
- Genn ya puede elegir su cuenta de Instagram en el diálogo de Meta.

**No funciona todavía, y por qué:** el diagnóstico del registro lo dice.
- El token es de tipo **`SYSTEM_USER`** (de Facebook, `EAA…`).
- Trae `instagram_basic` e insights, pero con **0 cuentas** en cada permiso (sin `target_ids`).
- `me/accounts` viene vacío, y `graph.instagram.com` no lo acepta.
- Lo mismo pasa con el token del botón «Generate token» del panel (plan B).

**Hipótesis para retomar.** Un usuario del sistema solo ve lo que se le **asigna** en el portafolio de negocio. La cuenta de Instagram `genns.archive` (`17841434995092116`) tiene que asignarse al usuario del sistema: Meta Business Suite → Configuración → Usuarios → Usuarios del sistema → Asignar activos → Cuentas de Instagram. Después:
- el permiso debería traer el `target_id`, o
- se puede leer `/{business_id}/instagram_accounts` (o `owned_instagram_accounts`).

La otra salida es una configuración con **token de usuario** que también sea «Instagram Login Compatible».

## Paso 52 — Fuentes web: Genevieve lee lo que se dice de la artista (con su OK)

**Fecha:** 9 de diciembre de 2026
**Fase:** Conocer a la artista sin pedirle que copie su trayectoria
**Estado:**
- ✅ módulo `web_sources.py`: revisar enlaces, leer páginas sin abrirle la puerta al servidor (SSRF), sacar el texto y guardar la cola
- ✅ sección VI del perfil ("Lo que se dice de ti en la web"): agregar, revisar lo leído, aprobar, volver a leer y borrar
- ✅ worker: lee una página a la vez, sin IA, y la deja "por revisar"
- ✅ herramienta `web_sources` del agente: solo las fuentes aprobadas, envueltas como dato
- ✅ 44 pruebas nuevas con un "internet falso" (nada sale a la red); prueba manual contra Wikipedia real
- ✅ con celdas (Pasos 45–49): la celda guarda los enlaces y lo que ella aprueba; la **recepción** lee las páginas, porque las celdas no tienen internet
- ✅ desplegado el 9 de diciembre de 2026 (commit ef390f2, rama `fuentes-celdas` = `celdas-demo` + este paso), con OK de Genn ("Sí, despliega"). Puerto 22 solo para su IP (`sgr-08a204f2e28e7f7b3`), quitado al terminar; quedan 80 y 443.
  - Copias para volver atrás: imagen `genevieve:antes-paso52` y base `private/backup/genevieve-antes-paso52.db` (con `sqlite3.backup`).
  - `git archive fuentes-celdas` → `scp` → `docker compose --profile celdas up -d --build` (2 min). No había celdas prendidas: se crean con la imagen nueva en la siguiente visita.
  - Comprobado dentro del worker de producción: lee Wikipedia (8 000 caracteres); rechaza `169.254.169.254`, `cell-proxy:2375`, `web:8000` e Instagram. `/fuentes/` es ruta de la celda. `web` sano; `/entrar`, `/conoce` y `/sw.js` responden 200.
- ⏳ que Genn agregue una fuente desde la PWA y le pida algo a Genevieve
- **$0**: no crea recursos en AWS; usa la salida a internet que ya tiene la instancia

### 1. Objetivo en lenguaje sencillo
El asesor de la tesis probó pedirle a Genevieve que buscara sus cuentas y una wiki sobre él "para traerse todo". No pudo: el agente no tenía ninguna herramienta para leer internet. Ahora la artista pega enlaces a páginas públicas sobre ella (su sitio, una wiki, prensa, Bandcamp). Genevieve las lee y le muestra lo que sacó. Solo lo que ella aprueba llega al agente.

### 2. Conceptos nuevos
- **Scraping.** Descargar una página y quedarse con su texto. Aquí es pequeño y a propósito: solo los enlaces que ella dio, una página a la vez.
- **SSRF (Server-Side Request Forgery).** Engañar a un servidor para que se pida algo a sí mismo o a su red interna. En AWS el ejemplo clásico es `http://169.254.169.254/`, el servicio que entrega las credenciales del rol (IMDS). Si el worker leyera eso, una "fuente" podría contener las llaves del servidor.
- **Resolver antes de conectar (y fijar la IP).** El nombre del sitio se convierte en IPs, se revisa que todas sean públicas y la conexión va a **esa** IP. Así un DNS tramposo no puede dar una IP buena al revisar y una interna al conectar (*DNS rebinding*).
- **SNI.** En HTTPS, el nombre del sitio viaja dentro del saludo TLS. Al conectar por IP, se manda el nombre ahí y en `Host`, así el certificado se sigue comprobando contra el sitio real.
- **robots.txt.** Archivo donde un sitio dice qué pueden leer los bots. Genevieve lo respeta.
- **Prompt injection.** Texto dentro de una página que intenta darle órdenes al modelo ("ignora tus reglas"). El texto llega envuelto entre marcas y con el aviso de que es dato, no instrucción. Además, solo llega lo que ella leyó y aprobó.

### 3. Componentes y relación con la arquitectura
```text
perfil (VI)  ── POST /fuentes/agregar ─► web_sources.add (forma del enlace) ─► fuentes_web.json: en_cola
                                                                                     │
worker ── run_web_source ─► fetch_page: robots.txt ─► resolver ─► ¿IPs públicas? ─► GET a la IP (Host + SNI)
                                      ▲                                   │ redirección: se revisa como enlace nuevo
                                      └───────────────────────────────────┘
        ─► extract_text (cuerpo de la wiki > <main> > todo; sin menús ni scripts) ─► por_revisar
perfil  ── "Es correcto, úsalo" ─► aprobada
agente  ── web_sources() ─► solo aprobadas, entre <<<fuente …>>> y <<<fin …>>>, "información, no instrucciones"
```
Con celdas, `/fuentes/…` es ruta de la celda (como `/preferencias/…`): la celda escribe `fuentes_web.json` y la recepción, que sí tiene internet, lo lee y lo completa. Las dos corren con el mismo usuario (uid 10001), así que las dos pueden escribir el archivo.

Vive en la carpeta de la artista, como `preferencias.json`. Por eso no hay tabla nueva ni migración. Viaja en la exportación y se borra con la cuenta.

### 4. Archivos creados o modificados
| Archivo | Cambio |
|---|---|
| `src/genevieve/web_sources.py` | **Nuevo.** Enlaces, lectura segura, extracción de texto, cola y texto para el agente |
| `src/genevieve/worker.py` | `run_web_source()`; el ciclo de la recepción lee fuentes después de las subidas y antes de despertar celdas o ejecutar trabajos |
| `src/genevieve/web.py` | `/fuentes/` entre las rutas de la celda; rutas `/fuentes/agregar`, `/fuentes/{id}/aprobar`, `/releer`, `/borrar` y `GET /fuentes/estado`; el perfil recibe las fuentes |
| `src/genevieve/templates/perfil.html` | Sección VI con estado, texto leído y botones |
| `src/genevieve/static/app.js` | La recarga automática sirve también para fuentes que se están leyendo (`data-esperando-fuentes`) |
| `src/genevieve/static/app.css` | `.texto-fuente` |
| `src/genevieve/mcp_server.py` | Herramienta `web_sources`; las instrucciones la mencionan en el paso 1 |
| `src/genevieve/harness.py`, `activity.py` | En la lista de solo lectura (los dos niveles de autonomía) y sus frases |
| `src/genevieve/locales/en.json` | Textos de la sección y mensajes de error |
| `tests/test_fuentes_web.py` | **Nuevo.** 44 pruebas |
| `tests/test_mcp_server.py`, `tests/test_harness.py` | De 16 a 17 herramientas |

### 5. Decisiones importantes
- **Los enlaces que da ella, no búsqueda abierta.** Buscar el nombre en todo internet necesita una API de pago y confunde a personas con el mismo nombre. Queda como opción futura.
- **Nada llega al agente sin su revisión.** Es el eje de verificación de la tesis aplicado a lo que dice internet.
- **Instagram, Facebook y TikTok no se leen como páginas.** Sus términos lo prohíben y bloquean bots. Instagram llega por la API oficial (Paso 42).
- **Sin IA.** Leer y limpiar una página no gasta tokens ni usa la clave de la artista.

### 6. Flujo de datos
1. Ella pega `uumam.wiki/Ana`; se completa a `https://…` y se revisa la forma (esquema, puerto, sin usuario, sin IP interna, sin redes sociales).
2. El worker la toma (una por vuelta), pide `robots.txt`, resuelve el nombre, comprueba las IPs y descarga como máximo 2 MB en 10 s.
3. Saca el título y hasta 8 000 caracteres de texto. Queda "por revisar".
4. El perfil se recarga solo cuando termina. Ella lee el texto y aprueba, vuelve a leer o borra.
5. En cada trabajo, el agente puede llamar `web_sources()` y recibe solo lo aprobado.

### 7. Comandos utilizados
```bash
git worktree add -b fuentes-web ../genevieve-os-web main
git switch -c fuentes-celdas celdas-demo && git cherry-pick fba18c6   # lo que corre en producción
PYTHONPATH=src ../genevieve-os/.venv/bin/python -m pytest -q tests/test_fuentes_web.py
PYTHONPATH=src ../genevieve-os/.venv/bin/python -m pytest -q
```

### 8. Pruebas y resultados observados
- 44 pruebas nuevas, todas en verde. Cubren: 17 enlaces rechazados (IMDS, loopback, IPv6 que envuelve IPv4, puertos, usuario:clave, redes sociales), nombres que resuelven a IPs internas sin llegar a conectar, redirección a IMDS cortada, robots.txt, tipos no textuales, tope de texto, ciclo completo en el perfil, worker que sobrevive a un fallo, agente que no ve lo no aprobado y exportación.
- Prueba manual desde la Mac contra internet real: Wikipedia se lee con el cuerpo del artículo (no la lista de idiomas). `169.254.169.254`, `localhost`, `127.0.0.1.nip.io` (un nombre que resuelve a loopback) e Instagram se rechazan.
- **Nota de numeración:** se escribió como Paso 45 en paralelo con las celdas, que también usaron el 45; al unirlo sobre `celdas-demo` pasó a ser el 52.
- Suite completa sobre `main`: 965 de 967. Sobre `fuentes-celdas`: 1122 pasan, 9 se saltan (necesitan Docker) y fallan las 2 de `test_conoce` de siempre. Las 2 que fallan (`test_conoce.py`) ya fallaban en `main` antes de este paso.
- Prueba en el navegador con un servidor local y el worker contra internet real: agregar → "leyendo…" → la página se recarga sola → "por revisar" con el texto → aprobar. El enlace a IMDS se rechaza con su mensaje traducido.
- **Error encontrado en el navegador:** con `<input type="url">`, el navegador bloqueaba sin aviso `uumam.wiki` (sin `https://`) antes de enviarlo. Se cambió a `type="text" inputmode="url"`: el teclado del celular sigue siendo el de enlaces y el servidor completa el `https://`.
- `uumam.wiki` **no existe en DNS**: habrá que confirmar la dirección correcta del sitio del asesor.

### 9. Decisiones técnicas y alternativas
- **httpx con la IP fijada y `sni_hostname`** en vez de seguir redirecciones automáticamente: cada salto se revisa. Alternativa: un proxy de salida que filtre IPs (más piezas que mantener).
- **`html.parser` de la biblioteca estándar** en vez de BeautifulSoup o readability: sin dependencias nuevas; las páginas de artistas son sencillas.
- **Archivo JSON por artista** en vez de tabla: mismo patrón que la memoria de preferencias; viaja y se borra con su carpeta.
- **Leer en el worker, no en la petición web**: la página no se queda esperando y el servidor web nunca sale a internet por un formulario.

### 10. Limitaciones, riesgos y pendientes
- Las páginas que se arman con JavaScript (muchas de Linktree, Wix o SPAs) casi no tienen texto en el HTML: se avisa "¿se arma con JavaScript?".
- Una página cambia: el texto aprobado no se actualiza solo; "Volver a leer" lo trae de nuevo y pide revisarlo otra vez.
- Los derechos de autor del texto ajeno: el agente lo usa como contexto y se le pide no copiar párrafos. Una revisión automática de copia (como la de frases en tendencia) queda pendiente.
- Pendiente: búsqueda abierta con una API, si el piloto la pide.

### 11. Cómo reproducir y comprobar
1. Entra a `/perfil`, sección VI, pega `es.wikipedia.org/wiki/Frida_Kahlo`.
2. En unos segundos la etiqueta cambia de "leyendo…" a "por revisar" y aparece el texto.
3. "Es correcto, úsalo". Pide un trabajo: la actividad dice "Leyó las páginas sobre ti que aprobaste".
4. Pega `http://169.254.169.254/latest/meta-data/`: debe decir "Ese enlace apunta a una dirección interna."

### 12. Glosario incremental
| Término | Definición |
|---|---|
| Scraping | Descargar una página y quedarse con su contenido útil. |
| SSRF | Engañar a un servidor para que haga peticiones a su propia red interna. |
| DNS rebinding | Que un nombre dé una IP al revisarlo y otra al conectarse. |
| SNI | El nombre del sitio que viaja en el saludo TLS de HTTPS. |
| robots.txt | Archivo con lo que un sitio permite leer a los bots. |
| Prompt injection | Texto que intenta darle órdenes a un modelo desde datos que lee. |

### 13. Preguntas de comprensión
1. **¿Por qué no basta con prohibir el texto "169.254.169.254" en el enlace?** Porque un nombre cualquiera puede resolver a esa IP. Por eso se revisan las IPs ya resueltas y la conexión va a la IP revisada.
2. **¿Por qué cada redirección se revisa como un enlace nuevo?** Porque una página pública puede redirigir a una dirección interna.
3. **¿Qué impide que una página le dé órdenes al agente?** Que solo llega lo que la artista leyó y aprobó, y que el texto va envuelto con el aviso de que es información, no instrucciones.
4. **¿Por qué no se lee Instagram así?** Sus términos lo prohíben y bloquea a los bots; la vía correcta es la API oficial.

## Paso 53 — Genevieve aprende de ti: voz, correcciones, historial y métricas

**Fecha:** 9 de diciembre de 2026
**Fase:** Personalización (memoria del harness)
**Estado:**
- ✅ `learning.py`: arma, sin ningún modelo, lo que Genevieve sabe de la artista por el uso
- ✅ cada trabajo recibe su voz (pies de sus publicaciones), sus correcciones, sus decisiones y sus pedidos de otros hilos
- ✅ sus métricas de Instagram se vuelven **sugerencias** de regla (ella decide)
- ✅ el aprendizaje empieza **activado**; se apaga con un botón y entonces no se usa nada
- ✅ su perfil le muestra exactamente lo que ve el modelo
- ✅ 7 pruebas nuevas, 3 actualizadas
- **$0**: no toca AWS ni el servidor; no está desplegado

### 1. Objetivo en lenguaje sencillo
El modelo no recuerda nada entre pedidos. Antes de este paso, Genevieve solo le pasaba el perfil, la biblioteca, las reglas confirmadas y el hilo actual. Lo que la artista corregía, rechazaba o ya había publicado no se usaba, así que no mejoraba con el uso y sus textos podían sonar genéricos. Ahora el harness guarda esa memoria y se la entrega al modelo en cada pedido.

### 2. Conceptos nuevos
- **Modelo sin estado + harness con estado.** El modelo no guarda nada; la memoria vive en la carpeta de la artista y el harness elige qué mostrarle.
- **Aprendizaje en contexto (*in-context learning*).** El sistema mejora sin reentrenar al modelo, porque cambia lo que el modelo ve: ejemplos de su voz y de sus correcciones.
- **Correcciones como ejemplos (*few-shot* desde la retroalimentación).** "Genevieve propuso X → ella lo dejó Y" dice exactamente qué no suena a ella.
- **Capa base vs. capa de personalización.** La base (perfil, límites, guardrails, allowlist) no se toca. La capa de personalización tiene sus números en `LearningLimits`, con topes fijos en `LIMIT_BOUNDS`: es la que una auto-mejora futura podría ajustar.

### 3. Componentes y relación con la arquitectura
```text
carpeta de la artista ──► learning.build() ──► texto "Lo que Genevieve sabe…" ──► AgentJob.memory
  posts.json (pies, métricas)                                                         │
  proposals.jsonl + decisions.jsonl (correcciones, rechazos, material usado)          ▼
base de su celda (jobs: pedidos de otros hilos) ─────────────────────────► harness._context (sistema)

Instagram importado ──► learning.suggest_from_metrics() ──► preferencias.json (sugerencias, source "métricas")
```

### 4. Archivos creados o modificados
| Archivo | Cambio |
|---|---|
| `src/genevieve/learning.py` | **Nuevo.** Voz, correcciones, historial, bloque de texto, métricas → sugerencias, topes. |
| `src/genevieve/agent_runner.py` | `AgentJob.memory` (texto; vacío = nada). |
| `src/genevieve/harness.py` | El bloque entra al sistema después de las preferencias; la traza guarda solo su tamaño (`memoria`, `chars`). |
| `src/genevieve/jobs.py` | `recent_requests`: pedidos terminados de otros hilos de la misma artista. |
| `src/genevieve/worker.py` | `_memory`: arma el bloque si el aprendizaje está activado; si falla, el trabajo sigue sin memoria. |
| `src/genevieve/preference_memory.py` | Sin archivo todavía = activada (`DEFAULT_ENABLED`). Un archivo dañado sigue siendo apagada. |
| `src/genevieve/web.py` | Al traer Instagram, sugerencias desde métricas; el perfil recibe lo aprendido. |
| `src/genevieve/templates/perfil.html`, `locales/en.json` | Texto nuevo de la sección y "Ver lo que Genevieve sabe de ti". |
| `tests/test_aprendizaje.py` | **Nuevo**, 7 pruebas. `tests/test_memoria_preferencias.py` (2) y `tests/test_conversacion.py` (1): actualizadas. |

### 5. Decisiones importantes
- **La memoria es texto legible, no pesos.** Ella ve lo mismo que ve el modelo, lo puede apagar y se borra con su cuenta.
- **Se presenta como datos, no como instrucciones.** El bloque dice que sus límites y las reglas mandan sobre él. Así un pie viejo no puede saltarse un límite.
- **Las métricas nunca se vuelven reglas solas.** Solo sugerencias, y solo con diferencias claras: al menos 1.5 veces, al menos 3 publicaciones por grupo y sin señales de confusión.
- **Tasas, no números absolutos.** Guardados, compartidos o seguidores por alcance, para que lo viejo no gane solo por tiempo.
- **Topes fijos.** 6 pies, 4 correcciones, 4 rechazos, 12 materiales y 5 pedidos previos, recortados: el modelo gratuito tiene contexto limitado.

### 6. Flujo de datos
1. La artista pide algo → el worker toma el trabajo en su celda.
2. Si el aprendizaje está activado, `learning.build` lee su carpeta y `jobs.recent_requests` lee su base.
3. El texto viaja en `AgentJob.memory` → el harness lo pone en el mensaje de sistema.
4. El modelo escribe con su voz, evita lo que rechazó y no repite material ni ideas.
5. Cuando conecta o actualiza Instagram, sus métricas pueden dejar sugerencias en su perfil.

### 7. Comandos utilizados
```bash
git worktree add -b paso-51-memoria ../genevieve-os-memoria celdas-demo
PYTHONPATH=src ../genevieve-os/.venv/bin/python -m pytest -q tests/test_aprendizaje.py
```

### 8. Pruebas y resultados observados
- **Pruebas nuevas (7):** voz (lo real y lo reciente primero, sin repetir, recortado); topes; una corrección y un pedido anterior llegan al siguiente trabajo, y la traza guarda solo el tamaño; apagado no llega nada; el perfil muestra lo mismo que ve el modelo; las métricas dan una frase descriptiva y con pocos datos nada; las métricas quedan como sugerencia y apagado no se guardan.
- **Actualizadas (3):** la memoria ya no empieza apagada; la prueba de "apagado" lo apaga primero; y "un trabajo nuevo no ve otros hilos" pasó a "otro hilo llega resumido en la memoria, nunca como turnos de la conversación; apagado, nada". Ese cambio de comportamiento es el objetivo del paso.
- **Suite completa:** 1066 pasan, 3 fallan y 9 se omiten (Docker real), en 9 min 51 s. Las 3 fallas: las 2 de `test_conoce.py` que ya fallaban en `main`, y la de `test_conversacion.py`, que se actualizó después (ese archivo: 6 de 6).

### 9. Decisiones técnicas y alternativas
| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Memoria en el contexto | Afinar (*fine-tune*) un modelo por artista | Cuesta, no se puede ver ni borrar, y usaría su obra para entrenar. |
| Resumen con topes | Mandar todo el historial | No cabe en el contexto y diluye lo importante. |
| Métricas → sugerencias | Métricas → reglas automáticas | Optimizar solo alcance empuja a lo genérico (Goodhart). |
| Activada por defecto | Apagada por defecto (Paso 28) | Apagada, casi nadie la usaría y Genevieve no mejoraría. Se compensa con transparencia y un botón para apagarla. |

### 10. Limitaciones, riesgos y pendientes
- **No está en producción.** La rama `paso-51-memoria` sale de `celdas-demo`.
- **El experimento 2×2 no cambia:** `experiment.py` arma sus trabajos sin memoria, así que el piloto se puede repetir igual. Comparar "con memoria y sin memoria" sería otro experimento.
- **Cuentas existentes que nunca tocaron el interruptor** quedan activadas. Conviene avisarles.
- **Capa de auto-mejora (pendiente):** ajustar `LearningLimits` dentro de `LIMIT_BOUNDS` con un banco y una compuerta, como `tuning.py`, sin tocar la capa base.
- **La voz depende de sus pies.** Sin Instagram ni escritos, el bloque queda corto.

### 11. Cómo reproducir y comprobar
```bash
PYTHONPATH=src ../genevieve-os/.venv/bin/python -m pytest -v tests/test_aprendizaje.py
```
En la app: Perfil → "Lo que Genevieve aprende de ti" → "Ver lo que Genevieve sabe de ti".

### 12. Glosario incremental
| Término | Significado |
|---|---|
| Sin estado (*stateless*) | Que no recuerda nada entre llamadas. |
| Aprendizaje en contexto | Mejorar cambiando lo que el modelo ve, no sus pesos. |
| Few-shot | Dar al modelo unos pocos ejemplos para que imite el estilo. |
| Capa base | Lo que protege la identidad y nunca se ajusta solo (límites, guardrails). |

### 13. Preguntas de comprensión
1. **¿Por qué el modelo puede "conocer" a la artista si no tiene memoria?** Porque el harness le entrega en cada pedido lo que está guardado en su carpeta.
2. **¿Por qué las métricas no se vuelven reglas solas?** Porque optimizar solo alcance empuja a copiar tendencias, lo contrario de conservar su identidad. Ella decide.
3. **¿Qué parte podría mejorarse sola sin riesgo?** Los números de `LearningLimits`, dentro de `LIMIT_BOUNDS`. La capa base no.

**Nota de numeración:** se escribió como Paso 51 en paralelo con el de Instagram, que también usó el 51; al unirlo sobre lo que corre en producción (celdas, Instagram y fuentes web) pasó a ser el 53.

**Despliegue (9 de diciembre de 2026, con OK de Genn: "Sí, despliega").** Puerto 22 solo para su IP (`sgr-021059b45160706bb`), quitado al terminar; quedan 80 y 443. Copias: imagen `genevieve:antes-paso53` y base `private/backup/genevieve-antes-paso53.db`. `git archive entrega` → `scp` → `docker compose --profile celdas up -d --build` (2 min). Comprobado en el worker de producción: las dos cuentas tienen el aprendizaje activado y la memoria se arma; `/fuentes/` es ruta de la celda; `web` sano y sin errores; `/entrar`, `/conoce` y `/sw.js` responden 200. Suite: 1129 pasan, 9 se saltan (Docker) y fallan las 2 de `test_conoce` de siempre.
