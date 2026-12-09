# Compilar para Docker y ejecutar sin instalar Unity

El objetivo de entrega es que quien prueba el juego solo necesite **Docker**, sin instalar Unity Hub, Unity Editor, Python ni herramientas de entrenamiento en su computadora.

## Entrega recomendada: imagen con el juego ya compilado

El proyecto se compila una vez en la máquina de desarrollo o en CI. El resultado se incorpora a una imagen de ejecución. Quien recibe la imagen descarga y ejecuta el contenedor; no compila Unity ni necesita activar el Editor.

Hay que distinguir dos operaciones:

| Operación | Contenido necesario | Qué necesita quien lo ejecuta |
|---|---|---|
| Construir una imagen con un ejecutable ya compilado | Dockerfile y carpeta completa de la compilación Linux | Docker; el ejecutable debe entregarse previamente |
| Ejecutar una imagen ya preparada | Imagen de ejecución que incluye el juego | Docker; no Unity Editor |
| Compilar el proyecto desde `Assets`, `Packages` y `ProjectSettings` dentro de Docker | Imagen con Unity Editor 6000.3.18f1, módulo del destino y activación válida | Docker y la configuración de activación; el Editor se descarga dentro de la imagen |

Para cumplir el objetivo de **no descargar el Editor en la computadora de destino**, se recomienda entregar la imagen de ejecución ya preparada. Encapsular el Editor en Docker evita instalarlo directamente en el host, pero no elimina su descarga ni su activación.

## Ver y jugar

Un contenedor Linux no abre automáticamente una ventana del juego en el escritorio de Windows o macOS. Para usar únicamente Docker y el navegador, la entrega debe incluir además una pantalla virtual y un acceso web al escritorio (por ejemplo noVNC). El juego corre dentro del contenedor y el navegador muestra su pantalla y envía teclado/ratón: es visualización remota local, no una compilación Unity WebGL ni multijugador.

La alternativa es una compilación WebGL servida por un contenedor HTTP, que ejecutaría el juego en el navegador. Es un artefacto distinto; alojar una compilación nativa en HTTP no la convierte en WebGL.

Un contenedor de pruebas sin gráficos no sirve como demostración visual. Tampoco un jugador Linux dentro de Docker se convierte en un `.exe` de Windows o un `.app` de macOS.

## Qué está disponible actualmente

El repo ya incluye [`training/docker/Dockerfile`](../training/docker/Dockerfile). Contiene Python y `mlagents-learn`, y su etapa `gangfight` copia el jugador desde `builds/Linux/`. **No contiene Unity Editor, no compila el código fuente y no incluye una pantalla web del juego.** `.dockerignore` excluye los scripts y assets de Unity de ese contexto.

Ese flujo sigue siendo válido para entrenamiento con una compilación Linux previamente entregada:

```sh
docker build --platform linux/amd64 -f training/docker/Dockerfile -t gangfight:local .
```

El comando requiere que exista `builds/Linux/GangFight.x86_64` junto con sus archivos de datos. Esa carpeta no se obtiene solamente con clonar el repo. No se publica aquí un comando `docker pull` para una imagen jugable inexistente.

## Preparación de la entrega en desarrollo o CI

1. Compilar el código actualizado con los dos recursos de AlphaTemp incluidos. El menú **GangFight → Compilar → Linux jugable** genera `builds/Linux-play/`; el menú Linux para entrenamiento genera `builds/Linux/`.
2. Conservar la carpeta completa del jugador, no solo el ejecutable.
3. Empaquetarla en una imagen Linux de ejecución. Si se requiere juego visual desde cualquier sistema con Docker, añadir pantalla virtual, renderizado y acceso web; publicar el puerto únicamente en `127.0.0.1` para una demostración local.
4. Verificar arranque, controles y una partida en la arquitectura de destino antes de distribuir la imagen. La versión x86-64 requiere emulación en Apple Silicon; el README registra una limitación anterior de Mono en esa combinación.
5. Entregar la imagen como archivo de Docker o publicarla en un registro, junto con su comando de ejecución y su versión. Quien la recibe solo necesita Docker y, para la opción visual web, un navegador.

**Estado verificado:** el Docker de entrenamiento existe; la imagen de ejecución visual de AlphaTemp todavía no está construida ni publicada. En el Mac de desarrollo se verificaron los módulos Mac y Web del Editor, sin Linux Build Support, y no se encontró el comando Docker. No se ha probado un contenedor jugable. Este documento describe la entrega requerida y no afirma que ya funcione.

## Si se necesita compilar desde fuente con Docker

GameCI publica imágenes `unityci/editor` especializadas para compilación por línea de comandos. Se necesita una imagen que corresponda a Unity 6000.3.18f1 y al destino, y una activación compatible. Los requisitos del contenedor son distintos de los del jugador final; no se deben incorporar cuentas, contraseñas ni archivos de licencia a la imagen distribuida.

Fuentes: [imágenes de Unity para Docker de GameCI](https://game.ci/docs/docker/docker-images/) y [activación del Editor en GameCI](https://game.ci/docs/github/activation/).
