# Correr P18 en otra computadora

Instrucciones para que quien lo corra (una persona del equipo con una sesión de Claude Code) corra el
experimento P18 en una computadora nueva, empezando desde cero, **y solo entregue los resultados**. Quien lo
corre no decide nada: las reglas ya están escritas en el código
(`src/lsm/palabras/experimentos/p18_mas_datos.py`, fijadas el 2026-12-08 antes de ver ningún número) y el
equipo las aplica después con los números que lleguen.

El camino principal es una **Mac con chip Apple (M1–M4)**. Al final hay una nota corta para Linux y WSL.
Si la sesión de Claude Code es la que ayuda, el bloque para pegarle está en `docs/P18_PROMPT_CLAUDE.md`.

## Qué es

P18 prueba si la red de la página reconoce mejor a personas nuevas si entrena también con más datos de video:
todas las sesiones de `web/grabar.html` de p1 y p2 y los canales de enseñanza A (CONADIS), B y C. Entrena tres
versiones de la red y las compara:

- **base**: la receta de hoy (UAEMex, ITESO y CICESE).
- **A**: base más lo nuevo, contando igual que lo demás.
- **B**: base más lo nuevo, contando un tercio.

Las califica con 10 personas que la red nunca vio (p5 a p9 y las 5 del corpus22) y con una guarda de UAEMex.
En total son **21 entrenamientos** (3 de webcam y 18 de la guarda). Al terminar, el programa aplica las reglas
solo y escribe `resultados/p18_mas_datos.json`.

## Reglas (para la persona y para su sesión de Claude)

1. **No cambiar el código, las reglas ni los datos.** No «arreglar» nada. Si algo falla, parar y reportar el
   error tal cual, con el comando que se corrió.
2. **Solo los 10 archivos de datos de la tabla del paso 2**, comprobados con su sha256. El programa también los
   comprueba y se niega a correr si alguno es distinto.
3. **Nada de la prueba final.** Nunca usar las sesiones p4, ni uaemex-10 ni uaemex-11. El código quita
   uaemex-10 y 11 y se niega a seguir si ve algo reservado; si sale un error que hable de datos «reservados»,
   parar y reportarlo.
4. **Nada de GitHub.** Sin commits, push, PR ni comentarios. `datos/` nunca se sube a ningún lado.
5. **No interpretar ni recomendar.** Solo correr y entregar los números tal como salen del paso 5.
6. **Si se interrumpe, volver a correr el mismo comando.** Lo que ya terminó se salta.
7. **No borrar la caché** (`datos/p18_cache`) hasta que el equipo confirme que le llegó todo.

## Lo que necesitas

| | |
|---|---|
| Computadora | Mac con chip Apple (la principal; probado el camino en macOS). **Conectada a la corriente** y sin suspenderse mientras corre. |
| Memoria | **8 GB libres** como mínimo (cada entrenamiento llega a ~5 GB). Cierra lo pesado mientras corre. |
| Disco | ~2 GB libres (el zip, los datos descomprimidos y la caché). |
| Python | 3.12 o más nuevo (de preferencia **3.13**), con lo que pide `requirements-p18.txt` (numpy 2.5.5, scipy, scikit-learn y mediapipe; no hace falta torch). |
| Tiempo | 21 entrenamientos. Como referencia, P5 (18 entrenamientos de tamaño parecido) tardó 3 h 17 min en una M2 Pro de 16 GB; P18 debería tardar algo parecido, **probablemente entre 2½ y 5 horas**. Un M4 debería ir igual o más rápido, pero no hay una medida. Se puede parar y retomar. |

## Paso 0 · computadora nueva desde cero

1. Abre la Terminal (Aplicaciones → Utilidades → Terminal).
2. Git: escribe `git --version`. Si la Mac ofrece instalar las «herramientas de línea de comandos» (Command
   Line Tools), acepta y espera a que termine; luego vuelve a escribir `git --version`.
3. Python: escribe `python3 --version`. Si dice 3.12 o más nuevo, sigue. Si dice 3.9 (el que trae la Mac) o
   no existe, instala Python 3.13 con **una** de estas dos formas:
   - el instalador de https://www.python.org/downloads/macos/ («macOS 64-bit universal2 installer»); queda
     como `python3.13`;
   - o, si ya tienes Homebrew: `brew install python@3.13`.
   Comprueba con `python3.13 --version`. En lo que sigue, `PYTHON` es `python3.13` (o `python3` si ya era 3.12
   o más nuevo).
4. El repo es público, así que no hace falta iniciar sesión en GitHub:
   ```
   cd ~
   git clone https://github.com/alexiscuevasheras/ia_o26_proyecto_final.git
   ```
   Si ya lo tenías clonado, entra a su carpeta y haz `git fetch origin`.

## Paso 1 · el código

```
cd ~/ia_o26_proyecto_final
git fetch origin
git switch nadia/n24-sesiones-p5-p9
git pull
git merge-base --is-ancestor 3fde2875dd4c92318fd59c3cac21428a057a3c98 HEAD && echo "el protocolo está"
git diff --quiet 3fde2875dd4c92318fd59c3cac21428a057a3c98 HEAD -- estudiantes/lsm_manos/src && echo "el código no cambió desde el protocolo"
shasum -a 256 estudiantes/lsm_manos/src/lsm/palabras/experimentos/p18_mas_datos.py
```

Tienen que salir las dos frases y la huella `fe127fd3521abc43fcbdb6a58f8fe951ad9481656f7a20883764f30109292389`. Si falta una frase o la huella es otra, **para**:
la rama no es la buena.

El entorno de Python (cambia `PYTHON` por el del paso 0):

```
cd estudiantes/lsm_manos
PYTHON -m venv .venv
.venv/bin/pip install -r requirements-p18.txt
.venv/bin/python -c "import platform, numpy, scipy, sklearn, mediapipe; print(platform.python_version(), numpy.__version__)"
```

Debe imprimir una versión 3.12 o más nueva y `2.5.5`. Si `pip` no encuentra `mediapipe` para tu versión de
Python, borra `.venv` y créalo con Python 3.13.

## Paso 2 · los datos

Todos los datos van en **un solo archivo**, `p18_datos.zip` (528,984,211 bytes, unos 530 MB; sha256 `e13619a04a7283c0644a05eb987d2cd48631d12e9558437c4b56cfbfb0bacadb`), en la carpeta de datos del Drive
del equipo. Son solo puntos (sin video, sin caras y sin nombres).

1. Bájalo con el navegador. Queda en `~/Downloads/p18_datos.zip`. Puedes comprobarlo entero con
   `shasum -a 256 ~/Downloads/p18_datos.zip` (la huella de arriba).
2. Descomprímelo dentro de `estudiantes/lsm_manos/datos/` y comprueba las huellas:
   ```
   mkdir -p datos
   cd datos
   unzip -o ~/Downloads/p18_datos.zip
   shasum -a 256 -c SHA256SUMS.txt
   cd ..
   ```
   Las 10 líneas tienen que terminar en `OK`. Si alguna dice `FAILED`, **no corras nada**: avisa cuál.

| archivo | bytes | sha256 | qué es |
|---|---|---|---|
| `secuencias_uaemex.npz` | 27,266,092 | `e949f728b2862a7ed5f883de4e374401145bf85bb8fd0ad1d5250d2219b4a2f2` | UAEMex (la de P5) |
| `secuencias_uaemex_recortes.npz` | 33,186,674 | `bc670ba68a7fea79fc9ea7ffbc189b917d7f19709e50b67c5b6298834c0f3001` | UAEMex con recortes (la de P5) |
| `secuencias_iteso.npz` | 241,971,066 | `834c8fbe137e88835c3cf29ae0fb3e596a808c44959c8a53e316ccb1e5d3d145` | ITESO (la de P5) |
| `secuencias_cicese.npz` | 72,946,604 | `9d7d7ec7a9f5949dbb34dd8f9b8e3442534a9407c9bfe4068410097b1c3c601b` | CICESE (la de P5) |
| `secuencias_p1p2_entrenamiento.npz` | 76,192,285 | `745d1e2a3420a5929b22f7d3913dcf8baf49d34c1ebc3b3ca30eab6a8d0eaf78` | p1 y p2, las 13 sesiones (nuevo, entrena en A y B) |
| `secuencias_conadis.npz` | 416,503 | `1820435ad23385f8861d58b799ab34c7b848edb00159640309ccfd2f0354deaf` | canal A, CONADIS (nuevo) |
| `secuencias_canal.npz` | 10,504,367 | `94c38e42a1dd57ffdd6e3326e3dce8eea4f1cb7e9a641bac85d7c3bdbba29561` | canal B (nuevo) |
| `secuencias_canal_c.npz` | 3,524,661 | `2bf22224b6a18e6e8a174fc721df0fa98e2e42f025797f6bda3e0440c5ebebf0` | canal C (nuevo) |
| `secuencias_p5p9_validacion.npz` | 46,410,340 | `39889830595af76c07621b4d64a4d60a077eea56cc2e8ad8d9673914427cf57e` | p5 a p9 (validación) |
| `secuencias_corpus22.npz` | 16,753,000 | `afd868fcc122d2e7878624ed664053311711a38ad180ba36ee8e607b6b2a4c20` | corpus22 (validación) |

## Paso 3 · comprobar (no entrena)

Desde `estudiantes/lsm_manos`:

```
PYTHONPATH=src .venv/bin/python -m lsm.palabras.experimentos.p18_mas_datos comprobar 2>&1 | tee -a datos/p18.log
```

Tarda unos minutos (prepara las señas). Debe imprimir exactamente esto:

```
huellas sha256: las 10 coinciden
validación (señas por persona): {'corpus22-c22_01': 360, 'corpus22-c22_02': 63, 'corpus22-c22_03': 69, 'corpus22-c22_04': 46, 'corpus22-c22_05': 149, 'propio-p5': 160, 'propio-p6': 157, 'propio-p7': 160, 'propio-p8': 160, 'propio-p9': 55}
nuevas para entrenar (señas por persona): {'canal-B': 265, 'canal-C': 108, 'conadis-A': 9, 'propio-p1': 380, 'propio-p2': 380}
glosas: 280 en la red, 180 con datos nuevos, 92 en el vigilante (de 249 de UAEMex)
```

Si algo es distinto, **para** y repórtalo.

## Paso 4 · correr

1. Revisa la memoria libre: `memory_pressure | tail -1`. Con **menos de 8 GB libres** (en una Mac de 16 GB,
   menos de ~50 %), cierra programas y vuelve a mirar.
2. Usa `--procesos 1`. Solo si la Mac tiene 24 GB o más y al menos 60 % libre puedes usar `--procesos 2`
   (va más rápido, pero usa el doble de memoria). Si no sabes, usa 1.
3. Corre, desde `estudiantes/lsm_manos` (`caffeinate -i` evita que la Mac se duerma mientras corre):
   ```
   caffeinate -i env PYTHONPATH=src .venv/bin/python -m lsm.palabras.experimentos.p18_mas_datos correr --procesos 1 2>&1 | tee -a datos/p18.log
   ```

- **Avance:** por cada entrenamiento imprime una línea como `[5/21] B · uaemex-01: 7.3 min`. También puedes
  contar la caché (al final son 21):
  ```
  ls datos/p18_cache/*/*.npz | grep -v "\.tmp\.npz$" | wc -l
  ```
  Un archivo que termina en `.tmp.npz` es el que se está guardando: ignóralo.
- **Si se interrumpe** (se apagó, se durmió, se acabó la memoria): vuelve a correr **el mismo comando**. Los
  entrenamientos terminados se saltan y el resultado es el mismo.
- **Al terminar** imprime una línea de base, una de A y una de B, y `DECISIÓN: …`, y escribe
  `resultados/p18_mas_datos.json`. Si sale «la decisión ya se tomó; no se repite», ya estaba hecho: sigue al
  paso 5.

## Paso 5 · revisar antes de entregar (sin decidir nada)

```
.venv/bin/python - <<'EOF' 2>&1 | tee datos/p18_revision.txt
import json, subprocess
r = json.load(open("resultados/p18_mas_datos.json"))["decision"]
rama = subprocess.run(["git", "branch", "--show-current"], capture_output=True, text=True).stdout.strip()
assert rama == "nadia/n24-sesiones-p5-p9", rama
assert subprocess.run(["git", "diff", "--quiet", "3fde2875dd4c92318fd59c3cac21428a057a3c98", "HEAD", "--", "src"]).returncode == 0, "el código cambió"
assert subprocess.run(["git", "diff", "--quiet", "--", "src"]).returncode == 0, "hay cambios sin guardar en src"
c = r["congelado"]
assert sorted(c["senas_por_persona"]["validacion"]) == sorted(
    [f"propio-p{i}" for i in range(5, 10)] + [f"corpus22-c22_0{i}" for i in range(1, 6)]), "validación"
assert sorted(c["senas_por_persona"]["nuevas"]) == ["canal-B", "canal-C", "conadis-A", "propio-p1", "propio-p2"]
assert not set(c["senas_por_persona"]["nuevas"]) & set(c["senas_por_persona"]["validacion"]), "validación entrenando"
personas = set().union(*map(set, c["senas_por_persona"].values()))
assert not personas & {"uaemex-10", "uaemex-11", "propio-p4"}, "algo de la prueba final"
assert (len(c["glosas_webcam"]), len(c["glosas_con_datos_nuevos"]), len(c["glosas_vigilante"])) == (280, 180, 92)
assert r["umbrales"] == {"mejora": 0.02, "caida_maxima_persona": 0.03, "p_maxima": 0.025, "tolerancia_uaemex": 0.01,
                         "caida_maxima_vigilante": 0.02, "subida_maxima_preferencia": 0.05, "empate": 0.005}
print("todas las comprobaciones pasan")
print("base, promedio de las 10:", r["webcam"]["base"]["top1_macro"])
for v in ("A", "B"):
    w, g = r["webcam"][v], r["guarda_uaemex"]
    print(v, "| promedio:", w["top1_macro"], "| Δ:", w["diferencia"], "| peor persona:", min(w["diferencia_por_persona"].values()),
          "| p celdas:", w["prueba_por_celdas"]["p"], "| guarda Δ:", g[v]["top1"] - g["base"]["top1"],
          "| vigilante Δ:", g[v]["vigilante_top1"] - g["base"]["vigilante_top1"],
          "| preferencia Δ:", g[v]["preferencia"] - g["base"]["preferencia"], "| reglas:", r["reglas"][v], "| pasa:", r["pasa"][v])
print("elegida:", r["elegida"])
print("conclusión:", r["conclusion"])
print("filas del diagnóstico:", r["diagnostico"]["filas"])
print("entorno:", json.load(open("resultados/p18_mas_datos.json"))["entorno"])
EOF
```

Si algún `assert` falla, no entregues el json como bueno: entrega el error.

Corrección del 2026-12-09: la primera versión de este paso buscaba «uaemex-10», «uaemex-11», «propio-p4» y
«sesion_p4» en todo el texto de la decisión, y fallaba siempre, porque el json los nombra para decir que están
reservados (`reservado_para_la_prueba_final` y el protocolo). Ahora revisa las personas que de verdad usó cada
conjunto. El código (`src/`) no cambió.

## Paso 6 · qué entregar

Arma un solo zip con todo y pásalo al equipo por el Drive (súbelo con el navegador) o cópialo a la
computadora de siempre. **No por GitHub.**

```
shasum -a 256 datos/*.npz > datos/p18_sha256.txt
{ sw_vers; sysctl -n machdep.cpu.brand_string; echo "RAM bytes: $(sysctl -n hw.memsize)"; .venv/bin/python -c "import platform, numpy; print('python', platform.python_version(), 'numpy', numpy.__version__)"; git log --oneline -1; } > datos/p18_maquina.txt
zip -j ~/Downloads/p18_resultados_$(date +%Y-%m-%d).zip resultados/p18_mas_datos.json datos/p18.log datos/p18_revision.txt datos/p18_sha256.txt datos/p18_maquina.txt
```

El zip lleva: el json completo, el log, lo que imprimió el paso 5, las huellas de los datos y los datos de la
máquina (con cuánto tardó, que está en el log). No borres `datos/p18_cache` hasta que el equipo confirme
que le llegó todo.

## Lo que hace el equipo después (no le toca a quien corre)

En la computadora de siempre se pone el json en `resultados/` de esta rama y se aplica la decisión con las
reglas ya escritas: si A o B pasa, la receta de la página se reentrena con lo nuevo; si ninguna pasa, se queda
como está. Se actualizan el README, el REPARTO (N24), las notas y la bitácora, y el PR deja de ser borrador.

## Nota para Linux o Windows con WSL

Lo mismo, con tres cambios: Python 3.12+ del sistema (`sudo apt install python3.12-venv` o parecido), sin
`caffeinate -i` (configura la computadora para que no se suspenda) y `sha256sum` en vez de `shasum -a 256`.
Los datos de la máquina: `uname -a`, `lscpu | head -20` y `free -g`.
