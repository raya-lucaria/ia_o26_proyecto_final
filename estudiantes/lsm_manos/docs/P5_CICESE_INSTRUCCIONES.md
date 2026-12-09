# Correr P5 con el CICESE en otra computadora

Instrucciones para que una persona del equipo (o su agente) corra el experimento P5 del «no sé» con la
receta nueva de la página, que también entrena con el CICESE (N16, PR #72), **y solo mande los
resultados**. Quien lo corre no decide nada: la regla ya está escrita en el código
(`src/lsm/palabras/experimentos/p5_no_se.py`) y Nadia la aplica después con los números que lleguen.

## Qué es y por qué hace falta

La página dice «no sé» cuando la red está poco segura. Para eso usa dos números que salen de P5: la
**temperatura** (τ, suaviza las probabilidades) y el **umbral** (u, la seguridad mínima para contestar).
Los de hoy (τ = 1.22, u = 0.3) se calcularon con la red **sin** CICESE. La red con CICESE está más segura
de sí misma, así que hay que volver a correr P5, igual que antes pero con el CICESE en el entrenamiento.

P5 entrena la red de la página 18 veces, una por pliegue:
- 9 pliegues «dejando una persona fuera» (uaemex-01 a uaemex-09): se entrena sin esa persona y se mide
  qué tan segura está la red con ella.
- 9 pliegues de «señas desconocidas» (también uaemex-01 a 09): además se quita un 20 % de las glosas para
  ver si la red las rechaza.

No toca la validación (T5 ni corpus22) ni la prueba final.

## Copia y pega esto a tu agente

> Vas a correr el experimento P5 del repo lsm_manos siguiendo al pie de la letra
> `estudiantes/lsm_manos/docs/P5_CICESE_INSTRUCCIONES.md` (rama `nadia/n16-publicar-cicese`).
> Reglas:
> 1. No cambies nada del código, de las constantes ni de la regla. No «arregles» nada. Si algo falla,
>    detente y repórtame el error tal cual, con el comando que corriste.
> 2. Usa solo los 4 archivos de datos de la tabla del paso 2 y comprueba su sha256 antes de empezar.
>    Nunca agregues la sesión p4, ni uaemex-10 u 11, ni `--propios`, ni otros datos.
> 3. No hagas commit, push, PR ni comentarios en GitHub. No subas nada de `datos/` a ningún lado.
> 4. No interpretes los resultados ni recomiendes nada. Al final dame solo lo que pide el paso 5.
> 5. Corre exactamente el comando del paso 3. Si se interrumpe, vuelve a correr el mismo comando.

## Reglas (para la persona y para su agente)

- **No cambiar el código ni la regla.** Si algo falla, parar y reportar el error tal cual.
- **Nada de la prueba final.** No usar la sesión p4 de Alexis ni uaemex-10/11. El código ya quita
  uaemex-10/11 y se niega a seguir si ve algo reservado; si sale un error que hable de datos
  «reservados», parar y reportarlo.
- **Nada de GitHub.** Sin commits, push, PR ni comentarios. `datos/` nunca se sube.
- **No decidir.** Solo entrenar y mandar los números; las decisiones las toma el equipo con las reglas
  ya escritas.

## Lo que necesitas

| | |
|---|---|
| Memoria | **8 GB libres** como mínimo (cada pliegue llega a ~4.6 GB). Cierra lo pesado mientras corre. |
| Disco | ~1 GB libre (datos 375 MB + caché). |
| Python | 3.12 o más nuevo, con numpy 2.5.5 (lo que pide `requirements.txt`). |
| Tiempo | 18 pliegues. En una compu tranquila, ~20–30 min cada uno: **6 a 9 horas**. Se puede parar y retomar. |
| Sistema | macOS o Linux. En Windows, usa WSL. |

## Paso 1: el código

Desde la carpeta del repo (`ia_o26_proyecto_final`):

```
git fetch origin
git switch nadia/n16-publicar-cicese
git pull
git log --oneline -1
grep -c -- "--cicese" estudiantes/lsm_manos/src/lsm/palabras/experimentos/p5_no_se.py
```

El último comando tiene que dar un número mayor que 0. Si da 0, la rama no está al día: para y avisa.

Entorno de Python (solo hace falta numpy):

```
cd estudiantes/lsm_manos
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -c "import numpy, platform; print(platform.python_version(), numpy.__version__)"
```

Debe imprimir una versión 3.12 o más nueva y `2.5.5`.

## Paso 2: los datos

Van en `estudiantes/lsm_manos/datos/` (fuera de Git). Los tres primeros están en la carpeta de datos
del Drive del equipo; `secuencias_cicese.npz` lo sube Nadia a esa misma carpeta.

| archivo | bytes | sha256 |
|---|---|---|
| `secuencias_uaemex.npz` | 27,266,092 | `e949f728b2862a7ed5f883de4e374401145bf85bb8fd0ad1d5250d2219b4a2f2` |
| `secuencias_uaemex_recortes.npz` | 33,186,674 | `bc670ba68a7fea79fc9ea7ffbc189b917d7f19709e50b67c5b6298834c0f3001` |
| `secuencias_iteso.npz` | 241,971,066 | `834c8fbe137e88835c3cf29ae0fb3e596a808c44959c8a53e316ccb1e5d3d145` |
| `secuencias_cicese.npz` | 72,946,604 | `9d7d7ec7a9f5949dbb34dd8f9b8e3442534a9407c9bfe4068410097b1c3c601b` |

Comprueba las huellas (en Linux, `sha256sum` en vez de `shasum -a 256`):

```
shasum -a 256 datos/secuencias_uaemex.npz datos/secuencias_uaemex_recortes.npz datos/secuencias_iteso.npz datos/secuencias_cicese.npz
```

Si alguna no coincide, **no corras nada**: avisa cuál.

## Paso 3: correr

Desde `estudiantes/lsm_manos`. En macOS, `caffeinate -i` evita que la compu se duerma:

```
caffeinate -i env PYTHONPATH=src .venv/bin/python -m lsm.palabras.experimentos.p5_no_se \
  datos/secuencias_uaemex.npz \
  --recortes datos/secuencias_uaemex_recortes.npz \
  --iteso datos/secuencias_iteso.npz \
  --cicese datos/secuencias_cicese.npz \
  --modelo pagina --procesos 1 \
  --cache datos/p5_cicese_cache \
  --salida resultados/p5_no_se_pagina_cicese.json 2>&1 | tee -a datos/p5_cicese.log
```

En Linux es lo mismo sin `caffeinate -i` (y con la compu configurada para no suspenderse).

- **Avance:** no imprime nada por pliegue. Cuenta los archivos de la caché: al final son 18
  (`pliegue_uaemex-01.npz` … `pliegue_uaemex-09.npz` y `abierto_uaemex-01.npz` … `abierto_uaemex-09.npz`).
  ```
  ls datos/p5_cicese_cache | grep -c "\.npz$"
  ```
  Ignora los que terminan en `.tmp.npz`: es el pliegue que se está calculando.
- **Si se interrumpe** (se apagó, se durmió, se acabó la memoria): vuelve a correr **el mismo comando**.
  Los pliegues terminados se saltan y el resultado es el mismo.
- **Al terminar** imprime una línea `ECE sin calibrar …; τ = …`, un diccionario de señas desconocidas y
  `escrito resultados/p5_no_se_pagina_cicese.json`.

## Paso 4: revisar antes de mandar (sin decidir nada)

```
.venv/bin/python - <<'EOF'
import json
r = json.load(open("resultados/p5_no_se_pagina_cicese.json"))
texto = json.dumps(r)
assert r["modelo"] == "pagina"
assert r["personas_validadas"] == [f"uaemex-0{i}" for i in range(1, 10)], r["personas_validadas"]
assert any("cicese" in d for d in r["datos"]), r["datos"]
assert not any(x in texto for x in ("uaemex-10", "uaemex-11", "propios", "p4")), "algo de la prueba final"
print("temperatura_final:", r["temperatura_final"])
print("umbral_elegido:", r["umbral_elegido"])
print("umbral_operacion:", {k: r["umbral_operacion"][k] for k in ("umbral", "cobertura", "exactitud")})
print("ece sin calibrar / calibrado:", r["sin_calibrar"]["ece"], r["calibrado"]["ece"])
print("auroc señas desconocidas:", r["senas_desconocidas"]["auroc_conocidas_vs_desconocidas"])
print("entorno:", r["entorno"])
EOF
```

Si algún `assert` falla, no mandes el json como bueno: manda el error.

## Paso 5: qué mandar

Por el chat o el Drive del equipo, **no por GitHub**:

1. El archivo `resultados/p5_no_se_pagina_cicese.json`, completo.
2. El log `datos/p5_cicese.log`.
3. Lo que imprimió el paso 4.
4. Lo que imprimió `shasum -a 256` del paso 2.
5. Sistema operativo, procesador, memoria RAM y cuánto tardó en total.

No borres `datos/p5_cicese_cache` hasta que Nadia confirme que le llegó todo.

## Lo que hace el equipo después (no le toca a quien corre)

Nadia pone el json en `resultados/` de la rama de N16. Compara los pliegues uaemex-01 y 02 con los que ya
se calcularon aquí, para revisar que salga igual en otra computadora. Luego vuelve a exportar
`palabras.json` con la τ y el u nuevos (los pesos de la red no cambian), actualiza las huellas, el
LEEME, el README y el REPARTO, y lo sube al PR #72.

**Resultado (2026-12-08).** Bernardo lo corrió en una M2 Pro de 16 GB (3 h 17 min, todas las
comprobaciones del paso 4 pasaron). τ = 1.22, igual que sin el CICESE. En u = 0.3 responde al 39.9 % y
acierta el 55.6 %: le falta una décima para el 40 % que pide la regla, así que `umbral_operacion` cae a
u = 0 y la página usa su 0.3 de respaldo (`web/en_vivo.js`). Se aplicó tal cual (`palabras.json` con
umbral 0, huella `82e90217ee2b7b3c`); en la página no cambia nada.
