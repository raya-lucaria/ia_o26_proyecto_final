# Tarea: fundidos de entrada y salida con ffmpeg

**Para:** mayelmais · **Revisa:** gennmtz · **Tamaño:** un módulo nuevo y sus pruebas (≈ 100 líneas).

## Qué y por qué

Genevieve edita los videos de una artista con ffmpeg (`src/genevieve/edits.py`): recorte, duración, color, volumen, texto, subtítulos. Le falta algo que se nota mucho en un reel: **el fundido**. Hoy cada clip empieza y termina con un corte seco. Un fundido hace aparecer la imagen desde negro y el sonido desde silencio al inicio, y lo apaga al final.

Esta tarea crea **solo la función que arma los filtros de ffmpeg** para eso, con sus pruebas. **No toca `edits.py` ni ningún otro archivo existente.** Conectarla a la edición es un paso aparte que hará gennmtz después de revisarla.

## Reglas (no negociables)

1. Solo se crean estos dos archivos, más los dos cambios pequeños del paso «Cierre»:
   - `estudiantes/genevieve/src/genevieve/fades.py`
   - `estudiantes/genevieve/tests/test_fundidos.py`
2. **No se modifica ningún otro archivo del proyecto** y no se agregan dependencias: ffmpeg ya viene en el proyecto (`imageio-ffmpeg`).
3. Nada fuera de `estudiantes/genevieve/`: el check del curso rechaza el PR.
4. Comentarios y mensajes de error en español, como el resto del proyecto. Cada constante y cada función llevan un comentario que explica el porqué.
5. Sin caras ni datos personales en las capturas o evidencias.

## Qué debe hacer `src/genevieve/fades.py`

```python
from dataclasses import dataclass

DEFAULT_FADE_SECONDS = 0.5   # medio segundo: se nota sin robarle tiempo a la obra
MAX_FADE_SECONDS = 1.0       # más de un segundo ya se siente lento en un reel


class FadeError(ValueError):
    """Una duración imposible (cero, negativa o no numérica)."""


@dataclass(frozen=True)
class Fades:
    seconds: float       # los segundos de fundido que de verdad se usan (ya con topes)
    video: str           # filtro para -vf; "null" si no hay fundido
    audio: str | None    # filtro para -af; "anull" si no hay fundido; None si el clip no tiene audio


def fade_filters(duration: float, seconds: float = DEFAULT_FADE_SECONDS, has_audio: bool = True) -> Fades:
    ...
```

Comportamiento exacto de `fade_filters`:

| Caso | Resultado |
|---|---|
| `duration` es 0, negativa, `NaN`, infinita o no es número | lanza `FadeError` con un mensaje en español (p. ej. «la duración del clip debe ser mayor que cero») |
| `seconds` negativo, `NaN` o no es número | lanza `FadeError` |
| tope | los segundos que se usan son `min(seconds, MAX_FADE_SECONDS, duration / 2)`: el fundido de entrada y el de salida nunca se enciman |
| segundos usados = 0 | `video="null"`, `audio="anull"` (o `None` si `has_audio=False`), `seconds=0.0` |
| caso normal | `video = "fade=t=in:st=0:d=S,fade=t=out:st=F:d=S"` |
|  | `audio = "afade=t=in:st=0:d=S,afade=t=out:st=F:d=S"` (o `None` si `has_audio=False`) |

Donde `S` son los segundos usados y `F = duration - S` (el momento en que empieza el fundido de salida). Los dos números se escriben **con 3 decimales** (`f"{x:.3f}"`), por ejemplo `fade=t=in:st=0:d=0.500,fade=t=out:st=9.500:d=0.500` para un clip de 10 s.

`st=0` va así, sin decimales.

## Qué deben probar `tests/test_fundidos.py` (con pytest)

Como mínimo estas 8 pruebas, con nombres en español (`test_…`):

1. Clip de 10 s con el valor por defecto: los filtros de video y audio son exactamente los de la tabla (`d=0.500`, `st=9.500`).
2. Pedir 3 s en un clip de 10 s usa el tope de 1 s (`seconds == 1.0`).
3. Clip de 0.6 s y 0.5 s pedidos: se usan 0.3 s (la mitad del clip) y la salida empieza en `st=0.300`.
4. `has_audio=False` → `audio is None`, y el video sigue igual.
5. `seconds=0` → `video == "null"` y `audio == "anull"`.
6. `duration` en 0, negativa, `float("nan")` y `float("inf")` → `FadeError` (una prueba con `pytest.mark.parametrize`).
7. `seconds` negativo → `FadeError`.
8. **Prueba real con ffmpeg:** genera un clip de prueba de 2 s (color sólido con un tono de audio) y aplícale los filtros. Comprueba que ffmpeg termina sin error y que el primer fotograma sale casi negro, mientras uno del centro no. Para el ejecutable usa `imageio_ffmpeg.get_ffmpeg_exe()` y trabaja en `tmp_path`. Un clip de prueba se genera así:

   ```text
   ffmpeg -f lavfi -i color=c=white:s=320x240:d=2 -f lavfi -i sine=frequency=440:duration=2 -shortest prueba.mp4
   ```

   Aplicar los filtros es `-vf <fades.video> -af <fades.audio>`. Para revisar el brillo de un fotograma, sácalo con `-ss <segundo> -frames:v 1 cuadro.png` y ábrelo con Pillow (`Image.open(...).convert("L")`): su promedio debe ser bajo (< 30) en el segundo 0 y alto (> 200) en el segundo 1.

## Cómo correr las pruebas

Desde `estudiantes/genevieve/`, con Python 3.11 o superior:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
.venv/bin/python -m pytest -q tests/test_fundidos.py
```

Deben pasar todas. Después, la suite completa no debe cambiar: `.venv/bin/python -m pytest -q`. Hoy fallan 2 pruebas de `test_conoce.py`; eso ya pasaba antes y no es parte de esta tarea. `.venv/` está en `.gitignore`: no se sube.

## Cierre (en el mismo PR)

1. En `proyecto.toml`: `equipo = ["gennmtz", "mayelmais"]`.
2. En `BITACORA.md`, una fila al final:

   ```markdown
   | 2026-12-09 | mayelmais | Fundidos de entrada y salida con ffmpeg (fades.py) y sus pruebas | src/genevieve/fades.py |
   ```

3. Revisar con la herramienta del curso, desde la raíz del repositorio: `python3 herramientas/revisar.py estudiantes/genevieve` → debe decir «✅ Todo en orden».
4. Commit y push a una rama, y pull request **hacia `main` de gennmtz/ia_o26_proyecto_final** (no al repositorio del profesor) con el título `Fundidos de entrada y salida con ffmpeg`.

## Qué revisa gennmtz antes de aceptar

- Solo cambian `fades.py`, `test_fundidos.py`, `proyecto.toml` y `BITACORA.md`.
- Las 8 pruebas pasan, y la suite completa no tiene fallas nuevas.
- Los topes funcionan: nunca más de 1 s, y nunca más de la mitad del clip.
- El código se entiende y está comentado en español.
