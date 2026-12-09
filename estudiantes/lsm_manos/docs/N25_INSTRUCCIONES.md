# Correr N25 en otra computadora: el modelo de la página con la receta A y su «no sé»

Instrucciones para que quien lo corra (una persona del equipo con una sesión de Claude Code) arme en otra
computadora el modelo nuevo de la página, **y solo entregue los resultados**. Aquí no se decide nada: P18 ya
eligió la receta A (`resultados/p18_mas_datos.json`) y el «no sé» se calibra con las reglas de P5 de siempre.
Los datos que entrenan quedaron fijados en el código el 2026-12-09, antes de entrenar
(`src/lsm/palabras/experimentos/n25_pagina_a.py`).

Si ya corriste P18 en esa Mac, casi todo está listo: el repo, Python y los datos ya están. Empieza en el
**paso 1** y sáltate lo que ya tengas. Si es una Mac nueva, empieza en el paso 0. El camino principal es una
**Mac con chip Apple (M1–M4)**; al final hay una nota para Linux y WSL. El bloque para pegarle a una sesión
nueva de Claude Code está en `docs/N25_PROMPT_CLAUDE.md`.

## Qué es

Son dos cosas, y el programa las hace **a la vez** (en paralelo), con un solo comando:

1. **El modelo de la página con la receta A** (1 entrenamiento, ~15 min en una M4). Entrena con UAEMex 01–09,
   ITESO, CICESE, todas las sesiones de p1 y p2, los canales A (CONADIS), B y C —la receta A de P18— y además
   con p5 a p9, que validaron P18: la regla del curso dice que, ya elegida la receta, el modelo final se
   reentrena con entrenamiento + validación. El corpus22 **no** entra (su licencia permite un solo uso y ya se
   usó).
2. **El «no sé» (P5) con la misma receta** (18 entrenamientos, uno tras otro, ~3–4 h). Las reglas y las 9
   personas que deciden son las mismas del P5 con el CICESE (UAEMex 01–09); solo cambia con qué entrena cada
   pliegue.

Al terminar, el programa le pone al modelo la temperatura y el umbral de su P5 y escribe tres archivos:
`datos/n25/palabras.json` (el modelo), `resultados/p5_no_se_pagina_a.json` y `resultados/n25_modelo_pagina.json`.

## Reglas (para la persona y para su sesión de Claude)

1. **No cambiar el código, las reglas ni los datos.** No «arreglar» nada. Si algo falla, parar y reportar el
   error tal cual, con el comando que se corrió.
2. **Solo los 9 archivos de datos de la tabla del paso 2**, comprobados con su sha256. El programa también los
   comprueba y se niega a correr si alguno es distinto.
3. **Nada de la prueba final.** Nunca usar las sesiones p4, ni uaemex-10 ni uaemex-11. El código quita
   uaemex-10 y 11 y se niega a seguir si ve algo reservado; si sale un error que hable de datos «reservados»,
   parar y reportarlo.
4. **Nada de GitHub.** Sin commits, push, PR ni comentarios. `datos/` nunca se sube a GitHub.
5. **No interpretar ni recomendar.** Solo correr y entregar los números tal como salen del paso 5.
6. **Si se interrumpe, volver a correr el mismo comando.** Lo que ya terminó se salta.
7. **No borrar `datos/n25`** hasta que el equipo confirme que le llegó todo.

## Lo que necesitas

| | |
|---|---|
| Computadora | Mac con chip Apple. **Conectada a la corriente** y sin suspenderse mientras corre. |
| Memoria | Cada entrenamiento usa ~1.5–2.5 GB, y van dos a la vez: **6 GB libres** como mínimo. Cierra lo pesado (el navegador con muchas pestañas, por ejemplo). |
| Disco | ~2 GB libres si los datos ya están; ~3 GB si hay que bajarlos. |
| Python | El mismo de P18: 3.12 o más nuevo (de preferencia **3.13**), con `requirements-p18.txt`. |
| Tiempo | **Unas 3 a 4 horas** (lo largo es P5; el modelo termina en ~15–20 min). Es una estimación con los tiempos de P18 en la M4; puede variar. Se puede parar y retomar. |

## Paso 0 · computadora nueva desde cero (sáltalo si ya corriste P18 ahí)

1. Abre la Terminal (Aplicaciones → Utilidades → Terminal).
2. Git: escribe `git --version`. Si la Mac ofrece instalar las «herramientas de línea de comandos» (Command
   Line Tools), acepta y espera a que termine; luego vuelve a escribir `git --version`.
3. Python: escribe `python3 --version`. Si dice 3.12 o más nuevo, sigue. Si dice 3.9 (el que trae la Mac) o
   no existe, instala Python 3.13 con **una** de estas dos formas:
   - el instalador de https://www.python.org/downloads/macos/ («macOS 64-bit universal2 installer»); queda
     como `python3.13`;
   - o, si ya tienes Homebrew: `brew install python@3.13`.
   En lo que sigue, `PYTHON` es `python3.13` (o `python3` si ya era 3.12 o más nuevo).
4. El repo es público, así que no hace falta iniciar sesión en GitHub:
   ```
   cd ~
   git clone https://github.com/alexiscuevasheras/ia_o26_proyecto_final.git
   ```

## Paso 1 · el código

```
cd ~/ia_o26_proyecto_final
git status --short
git fetch origin
git switch nadia/n25-pagina-receta-a
git pull
git merge-base --is-ancestor 061960be5b00f2eb68835726b32e91313383ba98 HEAD && echo "los datos fijados están"
git diff --quiet 061960be5b00f2eb68835726b32e91313383ba98 HEAD -- estudiantes/lsm_manos/src && echo "el código no cambió desde entonces"
shasum -a 256 estudiantes/lsm_manos/src/lsm/palabras/experimentos/n25_pagina_a.py
```

- `git status --short` no debe mostrar archivos modificados (las líneas con `M`). Las que empiezan con `??`
  (por ejemplo `datos/` o `.venv/`) están bien: no se suben.
- Tienen que salir las dos frases y la huella
  `33aaafc6756785e02f5edbdaa8744fbdc1184ff85b7e7864b55ee7ff15d316c5`. Si falta una frase o la huella es otra,
  **para**: la rama no es la buena.

El entorno de Python. **Si ya existe** `estudiantes/lsm_manos/.venv` (de P18), solo comprueba:

```
cd estudiantes/lsm_manos
.venv/bin/python -c "import platform, numpy, scipy, sklearn, mediapipe; print(platform.python_version(), numpy.__version__)"
```

Debe imprimir una versión 3.12 o más nueva y `2.5.5`. **Si no existe**, créalo (cambia `PYTHON` por el del
paso 0) y vuelve a comprobar con la línea de arriba:

```
cd estudiantes/lsm_manos
PYTHON -m venv .venv
.venv/bin/pip install -r requirements-p18.txt
```

## Paso 2 · los datos

Son los mismos de P18: `p18_datos.zip` (528,984,211 bytes; sha256
`e13619a04a7283c0644a05eb987d2cd48631d12e9558437c4b56cfbfb0bacadb`), en la carpeta de datos del Drive del
equipo. Solo puntos: sin video, sin caras y sin nombres.

**Si ya corriste P18 en esta Mac**, ya están en `datos/`. Solo comprueba, desde `estudiantes/lsm_manos`:

```
cd datos
shasum -a 256 -c SHA256SUMS.txt
cd ..
```

**Si no están**, baja el zip con el navegador (queda en `~/Downloads/p18_datos.zip`) y, desde
`estudiantes/lsm_manos`:

```
mkdir -p datos
cd datos
unzip -o ~/Downloads/p18_datos.zip
shasum -a 256 -c SHA256SUMS.txt
cd ..
```

Las 10 líneas tienen que terminar en `OK` (el zip trae también el corpus22, que N25 **no** usa). Si alguna
dice `FAILED`, **no corras nada**: avisa cuál. N25 usa estos 9:

| archivo | sha256 | qué es |
|---|---|---|
| `secuencias_uaemex.npz` | `e949f728b2862a7ed5f883de4e374401145bf85bb8fd0ad1d5250d2219b4a2f2` | UAEMex |
| `secuencias_uaemex_recortes.npz` | `bc670ba68a7fea79fc9ea7ffbc189b917d7f19709e50b67c5b6298834c0f3001` | UAEMex con recortes |
| `secuencias_iteso.npz` | `834c8fbe137e88835c3cf29ae0fb3e596a808c44959c8a53e316ccb1e5d3d145` | ITESO |
| `secuencias_cicese.npz` | `9d7d7ec7a9f5949dbb34dd8f9b8e3442534a9407c9bfe4068410097b1c3c601b` | CICESE |
| `secuencias_p1p2_entrenamiento.npz` | `745d1e2a3420a5929b22f7d3913dcf8baf49d34c1ebc3b3ca30eab6a8d0eaf78` | p1 y p2, las 13 sesiones |
| `secuencias_conadis.npz` | `1820435ad23385f8861d58b799ab34c7b848edb00159640309ccfd2f0354deaf` | canal A, CONADIS |
| `secuencias_canal.npz` | `94c38e42a1dd57ffdd6e3326e3dce8eea4f1cb7e9a641bac85d7c3bdbba29561` | canal B |
| `secuencias_canal_c.npz` | `2bf22224b6a18e6e8a174fc721df0fa98e2e42f025797f6bda3e0440c5ebebf0` | canal C |
| `secuencias_p5p9_validacion.npz` | `39889830595af76c07621b4d64a4d60a077eea56cc2e8ad8d9673914427cf57e` | p5 a p9 (validaron P18; aquí entrenan) |

## Paso 3 · comprobar y prueba rápida (no entrena de verdad)

Desde `estudiantes/lsm_manos`:

```
PYTHONPATH=src .venv/bin/python -m lsm.palabras.experimentos.n25_pagina_a comprobar 2>&1 | tee -a datos/n25.log
```

Tarda menos de un minuto. Debe imprimir exactamente esto:

```
huellas sha256: las 9 coinciden
para entrenar: 6430 señas (contando las 3 extracciones de UAEMex una vez), 280 glosas, las mismas de P18
base por dataset: {'cicese': 239, 'iteso': 2159, 'uaemex': 2198}
extra por persona: {'canal-B': 265, 'canal-C': 108, 'conadis-A': 9, 'propio-p1': 380, 'propio-p2': 380, 'propio-p5': 160, 'propio-p6': 157, 'propio-p7': 160, 'propio-p8': 160, 'propio-p9': 55}
quitadas por glosa fuera de la red: 1
pliegues de P5: 9 (uaemex-01 a uaemex-09), los del P5 con el CICESE
ni corpus22, ni p4, ni uaemex-10/11: ok
```

Si algo es distinto, **para** y repórtalo. Luego la prueba rápida: recorre todo el camino, con los dos
procesos en paralelo, pero con un modelo diminuto (menos de un minuto). Sus números no significan nada y no
toca `resultados/`:

```
PYTHONPATH=src .venv/bin/python -m lsm.palabras.experimentos.n25_pagina_a humo 2>&1 | tee -a datos/n25.log
```

Debe terminar con `humo ok (es solo una prueba: sus números no significan nada)`.

## Paso 4 · correr

1. Revisa la memoria libre: `memory_pressure | tail -1`. Si dice menos de ~40 % libre en una Mac de 16 GB,
   cierra programas y vuelve a mirar.
2. Corre, desde `estudiantes/lsm_manos` (`caffeinate -i` evita que la Mac se duerma mientras corre):
   ```
   caffeinate -i env PYTHONPATH=src .venv/bin/python -m lsm.palabras.experimentos.n25_pagina_a correr 2>&1 | tee -a datos/n25.log
   ```
3. Si la Mac se pone muy lenta o un error dice que se acabó la memoria, para con Control-C y corre lo mismo con
   `correr --uno-a-la-vez`: hace primero el modelo y luego P5 (usa la mitad de memoria y tarda ~15 min más). Lo
   que ya terminó no se repite.

- **Avance:** cada vez que algo cambia imprime una línea como `14:05 · modelo listo; P5 3 de 18`, y
  `terminó modelo: 16.2 min` cuando acaba el modelo. Al final son 18 de 18.
- **Si se interrumpe** (se apagó, se durmió, se acabó la memoria): vuelve a correr **el mismo comando**. Lo
  terminado se salta y el resultado es el mismo.
- **Al terminar** imprime `listo: datos/n25/palabras.json (… bytes, sha256 …), temperatura …, umbral …` y
  `escrito resultados/p5_no_se_pagina_a.json y resultados/n25_modelo_pagina.json`.

## Paso 5 · revisar antes de entregar (sin decidir nada)

```
.venv/bin/python - <<'EOF' 2>&1 | tee datos/n25_revision.txt
import hashlib, json, subprocess
r = json.load(open("resultados/n25_modelo_pagina.json"))
p5 = json.load(open("resultados/p5_no_se_pagina_a.json"))
rama = subprocess.run(["git", "branch", "--show-current"], capture_output=True, text=True).stdout.strip()
assert rama == "nadia/n25-pagina-receta-a", rama
assert subprocess.run(["git", "diff", "--quiet", "061960be5b00f2eb68835726b32e91313383ba98", "HEAD", "--", "src"]).returncode == 0, "el código cambió"
assert subprocess.run(["git", "diff", "--quiet", "--", "src"]).returncode == 0, "hay cambios sin guardar en src"
# Se revisan las PERSONAS que entrenaron, no el texto: el json nombra la prueba final para decir que no se usó.
extra = set(r["senas_extra_por_persona"])
assert extra == {"canal-B", "canal-C", "conadis-A"} | {f"propio-p{i}" for i in (1, 2, 5, 6, 7, 8, 9)}, extra
assert set(r["senas_base_por_dataset"]) == {"uaemex", "iteso", "cicese"}, "base"
assert not extra & {"uaemex-10", "uaemex-11", "propio-p4"}, "algo de la prueba final"
assert not any(p.startswith("corpus22") for p in extra), "el corpus22 no entrena"
assert r["glosas"] == 280
assert p5["personas_validadas"] == [f"uaemex-0{i}" for i in range(1, 10)], "pliegues de P5"
modelo = open("datos/n25/palabras.json", "rb").read()
assert hashlib.sha256(modelo).hexdigest() == r["modelo"]["sha256"], "el modelo no es el del resumen"
m = json.loads(modelo)
assert m["temperatura"] == p5["temperatura_final"] and m["umbral"] == p5["umbral_operacion"]["umbral"], "calibración"
assert len(m["glosas"]) == 280
print("todas las comprobaciones pasan")
print("modelo:", r["modelo"]["bytes"], "bytes, sha256", r["modelo"]["sha256"])
print("temperatura:", p5["temperatura_final"])
print("umbral elegido (regla de P5):", {k: p5["umbral_elegido"][k] for k in ("umbral", "cobertura", "exactitud")})
print("umbral de operación:", {k: p5["umbral_operacion"][k] for k in ("umbral", "cobertura", "exactitud")})
print("ECE sin calibrar / calibrado:", p5["sin_calibrar"]["ece"], p5["calibrado"]["ece"])
print("AUROC conocidas/desconocidas:", p5["senas_desconocidas"]["auroc_conocidas_vs_desconocidas"])
print("minutos:", r["minutos"])
print("entorno:", r["entorno"])
EOF
```

Si algún `assert` falla, no entregues como bueno: entrega el error.

## Paso 6 · qué entregar

Arma un solo zip y pásalo al equipo por el Drive (súbelo con el navegador) o cópialo a la computadora de
siempre. **No por GitHub.** Va el modelo (`palabras.json`, ~6 MB), que no se sube a git.

```
shasum -a 256 datos/*.npz > datos/n25_sha256.txt
{ sw_vers; sysctl -n machdep.cpu.brand_string; echo "RAM bytes: $(sysctl -n hw.memsize)"; .venv/bin/python -c "import platform, numpy; print('python', platform.python_version(), 'numpy', numpy.__version__)"; git log --oneline -1; } > datos/n25_maquina.txt
zip -j ~/Downloads/n25_resultados_$(date +%Y-%m-%d).zip datos/n25/palabras.json resultados/n25_modelo_pagina.json resultados/p5_no_se_pagina_a.json datos/n25.log datos/n25_revision.txt datos/n25_sha256.txt datos/n25_maquina.txt
```

No borres `datos/n25` hasta que el equipo confirme que le llegó todo.

## Lo que hace el equipo después (no le toca a quien corre)

En la computadora de siempre: se ponen los dos json en `resultados/` de esta rama; se revisa el modelo
(la paridad de la página con Python y que cargue en `web/`); se actualizan las huellas del modelo publicado
(`descargar_modelos.py`), el README, el REPARTO (N25), las notas y la bitácora. Cuando estén unidos el #72, el
#82 y este PR, alguien con permiso lo publica en la demo y lo sube al Drive.

## Nota para Linux o Windows con WSL

Lo mismo, con tres cambios: Python 3.12+ del sistema (`sudo apt install python3.12-venv` o parecido), sin
`caffeinate -i` (configura la computadora para que no se suspenda) y `sha256sum` en vez de `shasum -a 256`.
Los datos de la máquina: `uname -a`, `lscpu | head -20` y `free -g`.
