# Compilar y abrir GangFight en otra computadora

## Camino recomendado: Unity en la computadora del profesor

1. Descargar o clonar la rama `alpha-temp` de `https://github.com/ozycepeda/GangFight` (después de integrar su PR bastará `main`). En una clonación existente guardar primero el trabajo propio, cambiar a la rama y ejecutar `git pull --ff-only`.
2. Instalar Unity Hub y el Editor **6000.3.18f1**, indicado en `ProjectSettings/ProjectVersion.txt`. Añadir el soporte de compilación del sistema de destino desde las instalaciones del Hub.
3. En Hub, **Add / Añadir proyecto desde disco** y seleccionar la carpeta que contiene `Assets`, `Packages` y `ProjectSettings`. Abrirla con esa versión. Esperar la importación de paquetes y la compilación de scripts.
4. Para probar sin exportar: **GangFight → Abrir arena jugable**, pulsar Play y hacer clic dentro de Game. Para AlphaTemp elegir **Plataforma**, dos luchadores (los otros lugares vacíos) y la CPU **AlphaTemp**. No necesita Python, entrenador, GPU de IA ni descargar pesos adicionales: los dos modelos van en Resources.
5. Para generar una aplicación, usar el menú según el equipo donde se jugará:

| Destino | Menú | Salida |
|---|---|---|
| Windows de 64 bits | GangFight → Compilar → Windows | `builds/Windows/GangFight.exe` |
| macOS Apple Silicon | GangFight → Compilar → macOS | `builds/macOS/GangFight.app` |
| Linux de 64 bits | GangFight → Compilar → Linux jugable | `builds/Linux-play/GangFight.x86_64` |

Para Windows y Linux hay que distribuir **la carpeta completa** de la compilación, incluidos datos, bibliotecas y ejecutable; un `.exe` solo no basta. En macOS se distribuye el paquete `.app` completo. Una compilación para un sistema no funciona automáticamente en otro. El menú macOS actual genera ARM64: para un Mac Intel se necesita ajustar y verificar ese destino antes de compilar.

La compilación requiere el Editor instalado y activado. El tiempo depende de la computadora, de la primera importación y del destino; no se promete un tiempo fijo.

## Qué hace el Docker existente

Sí existe [`training/docker/Dockerfile`](../training/docker/Dockerfile). Parte de Python y contiene `mlagents-learn`; **no contiene Unity Editor y no compila el proyecto**. Su etapa `gangfight` copia una compilación Linux ya existente desde `builds/Linux/`. Además, `.dockerignore` excluye los scripts y assets de Unity del contexto de esa imagen.

Ese contenedor sirve para entrenar o evaluar sin gráficos un jugador Linux que ya se construyó con **GangFight → Compilar → Linux para entrenamiento**. No es el camino recomendado para mostrar el juego interactivo al profesor, ni convierte una compilación Linux en una aplicación de Windows o macOS.

Si el profesor sí quiere el entrenador en Docker, primero debe compilar ese jugador Linux y después, desde la raíz del repo:

```sh
docker build --platform linux/amd64 -f training/docker/Dockerfile -t gangfight:local .
```

La ejecución en AMD64 de un Mac ARM requiere emulación y el README registra una limitación previa de Mono en ese escenario. Para jugar en clase, usar el Editor o la aplicación nativa evita esa ruta. No se construyó ni ejecutó la imagen Docker como parte de esta publicación; se verificaron su contenido y sus requisitos.
