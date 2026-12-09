# Ronda 5 de límites del avatar (N18): terminarla en otra computadora

Estas instrucciones son para un agente (Claude Code) que trabaja en otra Mac con la integrante (alias p2). Hay que
seguirlas al pie de la letra. El mensaje para empezar está en `docs/LIMITES_R5_PROMPT_CLAUDE.md`.

## Qué es

El avatar de la página (`web/`) hace las señas a partir de clips de puntos de MediaPipe. La tarea N18 le pone límites
humanos: la muñeca no se tuerce de más, los dedos no se atrofian, nada se atraviesa, las manos que se tocan se tocan.
Las rondas 1 a 4 ya están hechas (PRs #59, #75, #77 y #81); su historia está en `docs/NOTAS_ESTUDIO.md`, sección N18,
partes 1 a 6.

La **ronda 5** quedó **implementada pero sin revisar**. Está en la rama `nadia/limites-avatar-5`, commit `21b18ad`
(Parte 7 de N18, todavía en borrador). Hace dos cosas, cada una con interruptor:

1. **La forma de los dedos se queda como empieza** (`web/limites.js`: `FORMA_INICIAL`, `formaComoEmpieza`, dentro de
   `estabilizarForma`; interruptor `OPCIONES_MANO.formaInicial`). Un tramo a media seña que se aparta de la forma
   del inicio y **regresa** toma la forma del inicio. No se toca si muestra una forma clara de 0.7 s o más, ni si la
   forma nueva dura hasta el final (como lo femenino).
2. **La mano no se voltea por una racha de lecturas malas** (`web/limites.js`: `COHERENCIA`, `rachasDeSaltos`;
   `web/avatar.js`: `orientarSinRuido`; interruptor `OPCIONES_MANO.orientacionCoherente`). Una racha de saltos
   imposibles de la palma, de 0.3 s o más, se planea otra vez sin esa racha, y solo se queda si no mete nada.

Con los dos interruptores en `false`, el avatar dibuja exactamente como en la ronda 4. Lo comprueba la huella
`tests/web/fixtures/huella_ronda4.json`.

**Falta:** la revisión independiente con dos lentes, corregir lo que salga, medir todo al final, poner los números en
los documentos, y entregar un parche y un reporte.

### Lo que dijo la integrante de la ronda 4 (2026-12-08; son sus palabras)

- «La ronda 4 ya se ve muchísimo mejor».
- **FEO**: «igual cambia la configuración de las manos a mitad de la seña, ¿no se supone que le metiste la condición
  al código del avatar y no solo a la palabra?»
- **TÍA**: «estira el dedo índice una vez, luego lo vuelve a meter, como que lo vuelve a intentar sacar y ya después
  cambia de señal».
- **METRO**: «la derecha es la que se voltea».
- Su idea, desde la ronda 3: «en todas las señas, como se empieza la configuración de los dedos, se termina; si la
  lee bien al inicio, con esa se quede mientras hace los movimientos (excepto de algo femenino, porque ahí cambia
  claro)».
- **Aprobadas, no se deben romper:** BRAZO («ya déjalo así»), CABEZA («perfecto»), AÑO, GUANTE, AYUDAR,
  POR-FAVOR («ya está perfecto»), ABRAZAR, ACTOR («ya súper bien»), LIMPIAR (ya mejoró en la ronda 4), CARPINTERO,
  HOLA y el deletreo.

## Reglas

1. **Solo se tocan** `estudiantes/lsm_manos/web/`, `tests/web/`, `herramientas/` y, en los documentos, la Parte 7 de
   N18 en `docs/NOTAS_ESTUDIO.md`, la fila N18 de `docs/REPARTO.md` y **una** fila nueva en `BITACORA.md` (fecha del
   día, autor `nadiamed`). Nunca `src/` (Python), `datos/` ni `resultados/`.
2. **Nada de commits, push, PR ni comentarios en GitHub.** Se entrega un parche (Paso 6). El equipo lo aplica y hace
   el commit desde la cuenta de la integrante.
3. Los arreglos son **generales**, con interruptor, **sin excepciones por glosa**.
4. **Nunca** se usan datos de la prueba final: sesiones p4 ni personas uaemex-10/11 de UAEMex. El zip de este traspaso
   solo trae animaciones del avatar (puntos), que ya usan esos clips por el acuerdo B1 del equipo. Eso no cambia nada,
   pero **no se entrena ni se mide el reconocedor** con nada.
5. **Nada de nombres** de personas ni de canales en los archivos. Los intérpretes son alias.
6. No se modifican ni se borran los archivos del zip.
7. Antes de algo que tarde más de 10 minutos, se le avisa a la integrante y se espera su sí.
8. Si algo falla y no es parte de la tarea (instalación, red, permisos), **se para y se le explica**. No se «arregla»
   nada fuera de la tarea.
9. Se le habla a la integrante en español sencillo y un paso a la vez. No es técnica.

## Lo que necesitas

| | |
|---|---|
| Computadora | Mac (probado en Apple Silicon) |
| Disco libre | ~1 GB |
| Programas | git, Node.js **22 o más nuevo** (probado con v26.12.1) y Python 3 (solo para `herramientas/revisar.py`, sin paquetes extra) |
| Red | para clonar el repo (público, sin cuenta) y para que la integrante baje el zip del Drive |
| Tiempo | de 2 a 4 horas de trabajo del agente; cada corrida de medición tarda de 1 a 10 minutos |

## Paso 0 · Compu nueva, desde cero

1. Abrir la app **Terminal**.
2. `git --version`. Si macOS ofrece instalar las «Command Line Tools», aceptar.
3. `node --version`. Si falta o es menor que 22: explicarle a la integrante cómo instalar la versión LTS desde
   nodejs.org (o `brew install node`, si tiene Homebrew) y **preguntarle antes**.
4. `python3 --version` (cualquier 3.x sirve).
5. `git clone https://github.com/alexiscuevasheras/ia_o26_proyecto_final.git` (el repo es público; no hace falta
   cuenta ni `gh`).

## Paso 1 · El código

```
cd ia_o26_proyecto_final
git switch nadia/limites-avatar-5
git merge-base --is-ancestor 21b18ad HEAD && echo "commit base: bien"
git diff --quiet 21b18ad HEAD -- estudiantes/lsm_manos/web estudiantes/lsm_manos/tests estudiantes/lsm_manos/herramientas && echo "código sin cambios desde 21b18ad"
cd estudiantes/lsm_manos
node --test tests/web/*.test.mjs
```

Debe terminar con **222 pasan, 0 fallan, 17 omitidas y 2 pendientes (todo)** (con `modelos/` presente, 223 y 16). Las omitidas son las que necesitan los
datos de verdad (Paso 2). Si no sale así, parar y avisar.

## Paso 2 · Los datos

La integrante sube al Drive del equipo `limites_r5_datos.zip`, en la misma carpeta de datos donde suben las sesiones.
En la otra computadora lo baja con el navegador a Descargas. La sesión de Claude **no** sube ni baja nada por su
cuenta.

```
cd ia_o26_proyecto_final/estudiantes/lsm_manos
mkdir -p datos
shasum -a 256 ~/Downloads/limites_r5_datos.zip   # debe dar 86c4c7a4f49fcc7b898bb4f6d0d4dad8ab73fdb00ae1c81ad115a35a806e4262
unzip -o ~/Downloads/limites_r5_datos.zip -d datos/
cd datos/limites_r5 && shasum -a 256 -c SHA256SUMS.txt && cd ../..
```

`datos/` no se sube a git (ya está en `.gitignore`).

| Archivo (`datos/limites_r5/`) | Bytes | sha256 | Qué es |
|---|---|---|---|
| `animaciones_vista_ronda4b.json` | 9,045,473 | e995e415c89b6fb65116d016e7d10d4623d80e7fdc7ef3977b4fb87aed97bf0d | **R**: la vista previa con la que la integrante revisó la ronda 4 (280 glosas). Es la base de las medidas de las partes 6 y 7 de N18. |
| `animaciones_vista_final.json` | 8,483,806 | 2f49b11755cfa57a8c90bbd10f8572865ebd0bcccb1beda85b7a6eb10b4a1095 | **F**: la vista previa más nueva (280 glosas), con la prioridad nueva de clips (canal C, propias, canal B, datasets), los clips fijados (PAPÁ, MAYO, CORRER, PANTALÓN, AYUDAR, CARPINTERO, CONSTRUIR, DEPORTE) y las grabaciones de p5–p9. Es lo que la integrante va a ver después. |
| `animaciones_publicada.json` | 8,655,669 | d081e13767e4d78ec0137beb797882a2901571cf10958946512d200ff869f177 | **P**: la animación publicada (263 glosas). |

## Paso 3 · Comprobar sin cambiar nada

Con los datos de verdad, las pruebas que estaban omitidas deben correr. Si alguna falla aquí, todavía no es tu culpa:
anótalo en el reporte (eso ya venía así de la ronda 5 a medias).

```
LSM_ANIMACIONES=datos/limites_r5/animaciones_vista_ronda4b.json node --test tests/web/cruces.test.mjs tests/web/forma_contacto.test.mjs tests/web/forma_inicial.test.mjs
LSM_ANIMACIONES=datos/limites_r5/animaciones_publicada.json node --test tests/web/cruces.test.mjs tests/web/forma_contacto.test.mjs tests/web/forma_inicial.test.mjs
```

Herramientas de medida en `herramientas/`: `medir_forma.mjs`, `comparar_dibujo.mjs`, `medir_cruces.mjs`,
`medir_mano.mjs`, `medir_desviacion.mjs`, `huella_ronda4.mjs` y `avatar_sin_navegador.mjs`. Cada una explica al
principio cómo se usa. Para comparar contra la ronda 4, saca una copia del código de `36131f5` en una carpeta aparte
(`git worktree add ../r4 36131f5`) y mide las dos con las mismas animaciones.

## Paso 4 · La tarea

**A. Revisión con la lente «movimiento»** (escéptica, con tus propios scripts):
- FEO y TÍA: ¿la forma de los dedos se queda como empieza, o sigue cambiando a media seña?
- METRO: ¿la mano derecha ya no se voltea?
- Que las aprobadas no cambien, o cambien lo mínimo y explicado: mídelo con `comparar_dibujo.mjs`.
- Busca señas que **sí** cambian de forma de verdad hasta el final (lo femenino) y que ahora se rompan.
- Revisa que las letras del deletreo y la tabla para señalar (`web/senalar.js`) no se toquen.
- Busca brincos y cruces nuevos.

**B. Revisión con la lente «reglas»:**
- Lee el código y prueba casos límite:
  - la forma del inicio mal leída, o sin mano al empezar;
  - un cambio real que dura poco al final;
  - «Repetir» a media seña;
  - 30, 60 y 120 cuadros por segundo.
- Comprueba que las pruebas nuevas **fallan con la ronda 4** (`36131f5`) y **atrapan errores puestos a propósito** (en una copia).
- Comprueba que los números de la Parte 7 coinciden con lo que mides.

**C. Corregir** lo que sea real, sin excepciones por glosa y conservando los interruptores.

**D. Medir ronda 4 (`36131f5`) → ahora**, con R, F y P:
- formas que cambian a media seña;
- volteos de la palma;
- glosas con algo atravesado más de 3 mm (**debe seguir en 0** en R y en F);
- contacto conservado;
- brincos;
- desviación respecto al clip;
- una tabla por glosa con FEO, TÍA, METRO, LIMPIAR, las aprobadas y las que más cambien.

**E. Documentos:**
- la Parte 7 de N18 con los números finales;
- la fila N18 de REPARTO;
- una fila nueva en BITACORA.

**F. Todo pasa:**
- `node --test tests/web/*.test.mjs`;
- las de datos de verdad del Paso 3;
- desde la raíz del repo, `python3 herramientas/revisar.py estudiantes/lsm_manos`, que debe decir «Todo en orden».

## Paso 5 · Vista previa (si la integrante quiere verla en esa compu)

```
cd ia_o26_proyecto_final/estudiantes/lsm_manos
mkdir -p modelos && cp datos/limites_r5/animaciones_vista_final.json modelos/animaciones.json
python3 -m http.server 8704 --bind 127.0.0.1
```

Abrir http://localhost:8704/web/voz.html. `modelos/` no va a git. Ahí debe revisar FEO, TÍA y METRO, y que las
aprobadas sigan bien.

## Paso 6 · Qué entregar

1. Desde `estudiantes/lsm_manos`, poner en un parche **solo** los archivos de la tarea, sin `datos/` ni `modelos/`:

   ```
   git add -- web tests/web herramientas docs/NOTAS_ESTUDIO.md docs/REPARTO.md BITACORA.md
   git diff --cached --binary > ~/Downloads/limites_r5_cambios.patch
   git reset -q
   ```

2. Escribir `~/Downloads/limites_r5_REPORTE.md` en español sencillo:
   - qué se cambió;
   - la tabla por glosa;
   - qué revisar a ojo;
   - qué queda pendiente;
   - las salidas de las pruebas.
3. Armar `~/Downloads/limites_r5_resultados_<AAAA-MM-DD>.zip` con:
   - el parche;
   - el reporte;
   - las salidas de las medidas (json o txt);
   - `git log -1 --oneline`;
   - `node --version`;
   - `sw_vers`.
4. Decirle a la integrante que suba ese zip al Drive del equipo o que lo traiga a su compu de siempre. **No por
   GitHub.**

## Lo que hace el equipo después

En la compu de siempre, el equipo:
1. aplica el parche sobre `nadia/limites-avatar-5` (`git apply`);
2. corre las pruebas;
3. hace el commit desde la cuenta de la integrante;
4. arma la vista previa con F.

Cuando ella la revise, el PR deja de ser borrador.

## Nota para Linux o WSL

Lo mismo funciona con Node 22 o más nuevo. Usa `sha256sum` en lugar de `shasum -a 256` (y `sha256sum -c` en lugar
de `shasum -a 256 -c`).
