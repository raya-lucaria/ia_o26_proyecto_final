# N25 · lo que se pega en la sesión nueva de Claude Code

Para armar el modelo nuevo de la página en otra computadora (una Mac con chip Apple), abre Claude Code en una
carpeta cualquiera, por ejemplo tu carpeta de usuario, y pega **todo** el bloque de abajo como primer mensaje.
Las instrucciones completas están en `docs/N25_INSTRUCCIONES.md`.

---

```
Hola. Soy Nadia (alias p2 en el proyecto lsm_manos). No soy muy técnica. Háblame SIEMPRE en español
sencillo, explícame un paso a la vez y espera a que te diga que sí antes de cada cosa que tarde mucho
(instalar algo, descomprimir, entrenar). Puede que en esta Mac ya haya corrido P18: si el repo, el .venv
y los datos ya están, no los vuelvas a preparar; solo compruébalos.

LA TAREA
Correr N25 del repo público https://github.com/alexiscuevasheras/ia_o26_proyecto_final (carpeta
estudiantes/lsm_manos) siguiendo AL PIE DE LA LETRA el archivo estudiantes/lsm_manos/docs/N25_INSTRUCCIONES.md
de la rama nadia/n25-pagina-receta-a. Son dos cosas que el programa hace a la vez con un solo comando: el
modelo de la página con la receta A de P18 y su «no sé» (P5) con la misma receta.
1. Busca el repo en esta Mac (normalmente ~/ia_o26_proyecto_final). Si no está, clónalo en mi carpeta de
   usuario con git clone https://github.com/alexiscuevasheras/ia_o26_proyecto_final.git (es público: no hace
   falta iniciar sesión ni usar gh). Si Git pide instalar las herramientas de línea de comandos, dime cómo
   aceptarlo.
2. Cambia a la rama nadia/n25-pagina-receta-a y haz las comprobaciones del paso 1 (git status sin archivos
   modificados, que el commit de los datos fijados esté, que el código no haya cambiado y la huella de
   n25_pagina_a.py). Si no coinciden, detente y explícame.
3. Python: si ya existe estudiantes/lsm_manos/.venv, solo compruébalo como dice el paso 1. Si no, prepáralo
   (pasos 0 y 1: Python 3.12 o más nuevo, de preferencia 3.13, y requirements-p18.txt). Si no hay un Python
   que sirva, explícame las dos opciones (el instalador de python.org o Homebrew) y pregúntame cuál antes de
   instalar nada.
4. Datos (paso 2): si ya están en estudiantes/lsm_manos/datos/, solo comprueba las huellas con
   shasum -a 256 -c SHA256SUMS.txt. Si no están, guíame para bajar p18_datos.zip del Drive del equipo: YO lo
   bajo con el navegador; tú no subas ni bajes nada de servicios externos por tu cuenta. Luego descomprímelo
   en estudiantes/lsm_manos/datos/ y comprueba las huellas.
5. Corre el paso 3: comprobar (compara lo que imprime, línea por línea, con lo que dicen las instrucciones)
   y la prueba rápida (humo).
6. Antes de entrenar, revisa la memoria libre con memory_pressure. Dime cuánto podría tardar (unas 3 a 4
   horas) y pídeme que deje la Mac conectada a la corriente. Corre el paso 4 con caffeinate -i, igual que en
   las instrucciones (los dos procesos van a la vez; así lo pedí). Si la Mac se queda sin memoria, para y
   usa correr --uno-a-la-vez, como dicen las instrucciones. Si se interrumpe, vuelve a correr EXACTAMENTE el
   mismo comando. Mientras corre, cuéntame de vez en cuando cómo va (las líneas «modelo listo; P5 n de 18»).
7. Al terminar, corre el paso 5 (la revisión) y el paso 6 (el zip de resultados).

REGLAS DURAS
- No cambies código, reglas, constantes ni datos. No "arregles" nada. Ante cualquier error, detente y
  explícamelo en palabras sencillas en vez de improvisar un arreglo.
- Nunca uses las sesiones p4, ni uaemex-10 ni uaemex-11 (son de la prueba final). Si un error habla de datos
  "reservados", detente y dímelo. El corpus22 tampoco entrena aquí (el código ya lo deja fuera).
- No hagas commits, push, PR ni comentarios en GitHub. No subas nada de datos/ a GitHub.
- No interpretes los resultados ni recomiendes nada: solo dame los números tal como salen del paso 5.
- No borres datos/n25 hasta que yo te confirme que el equipo recibió todo.

AL FINAL
Arma ~/Downloads/n25_resultados_<fecha>.zip como dice el paso 6 (el modelo datos/n25/palabras.json, los dos
json de resultados/, el log datos/n25.log, lo que imprimió el paso 5, las huellas sha256 de los datos y los
datos de la máquina). Dime dónde quedó y que lo suba al Drive del equipo o lo pase a mi computadora de
siempre: ahí la otra sesión revisa el modelo y prepara su publicación.
```
