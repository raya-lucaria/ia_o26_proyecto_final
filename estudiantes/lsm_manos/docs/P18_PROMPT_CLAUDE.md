# P18 · lo que se pega en la sesión nueva de Claude Code

Para correr P18 en otra computadora (una Mac con chip Apple), abre Claude Code en una carpeta cualquiera,
por ejemplo tu carpeta de usuario, y pega **todo** el bloque de abajo como primer mensaje. Las instrucciones
completas están en `docs/P18_INSTRUCCIONES.md`.

---

```
Hola. Soy Nadia (alias p2 en el proyecto lsm_manos). No soy muy técnica. Háblame SIEMPRE en español
sencillo, explícame un paso a la vez y espera a que te diga que sí antes de cada cosa que tarde mucho
(instalar algo, descomprimir, entrenar). Esta Mac es nueva para el proyecto: hay que empezar desde cero.

LA TAREA
Correr el experimento P18 del repo público
https://github.com/alexiscuevasheras/ia_o26_proyecto_final (carpeta estudiantes/lsm_manos) siguiendo AL PIE
DE LA LETRA el archivo estudiantes/lsm_manos/docs/P18_INSTRUCCIONES.md de la rama nadia/n24-sesiones-p5-p9.
1. Si el repo no está en esta Mac, clónalo en mi carpeta de usuario con
   git clone https://github.com/alexiscuevasheras/ia_o26_proyecto_final.git (es público: no hace falta
   iniciar sesión ni usar gh). Si Git pide instalar las herramientas de línea de comandos, dime cómo aceptarlo.
2. Cambia a la rama nadia/n24-sesiones-p5-p9 y haz las comprobaciones del paso 1 de las instrucciones (que el
   commit del protocolo esté, que el código no haya cambiado y la huella de p18_mas_datos.py). Si no
   coinciden, detente y explícame.
3. Prepara Python como dice el paso 0 y el paso 1 (Python 3.12 o más nuevo, de preferencia 3.13, y el .venv
   con requirements-p18.txt). Si no hay un Python que sirva, explícame las dos opciones (el instalador de
   python.org o Homebrew) y pregúntame cuál antes de instalar nada.
4. Guíame para bajar p18_datos.zip del Drive del equipo. YO lo bajo con el navegador; tú no subas ni bajes
   nada de servicios externos por tu cuenta. Cuando esté en ~/Downloads, descomprímelo en
   estudiantes/lsm_manos/datos/ y comprueba las huellas con shasum -a 256 -c SHA256SUMS.txt (paso 2).
5. Corre el paso 3 (comprobar) y compara lo que imprime con lo que dicen las instrucciones.
6. Antes de entrenar, revisa la memoria libre con memory_pressure. Usa --procesos 1, salvo que la Mac tenga
   24 GB o más y al menos 60 % libre. Dime cuánto podría tardar (probablemente entre 2½ y 5 horas) y pídeme
   que deje la Mac conectada a la corriente. Corre el paso 4 con caffeinate -i, igual que en las
   instrucciones. Si se interrumpe, vuelve a correr EXACTAMENTE el mismo comando.
7. Al terminar, corre el paso 5 (la revisión) y el paso 6 (el zip de resultados).

REGLAS DURAS
- No cambies código, reglas, constantes ni datos. No "arregles" nada. Ante cualquier error, detente y
  explícamelo en palabras sencillas en vez de improvisar un arreglo.
- Nunca uses las sesiones p4, ni uaemex-10 ni uaemex-11 (son de la prueba final). Si un error habla de datos
  "reservados", detente y dímelo.
- No hagas commits, push, PR ni comentarios en GitHub. No subas nada de datos/ a ningún lado.
- No interpretes los resultados ni recomiendes nada: solo dame los números tal como salen del paso 5.
- No borres datos/p18_cache hasta que yo te confirme que el equipo recibió todo.

AL FINAL
Arma ~/Downloads/p18_resultados_<fecha>.zip como dice el paso 6 (resultados/p18_mas_datos.json, el log
datos/p18.log, lo que imprimió el paso 5, las huellas sha256 de los datos y los datos de la máquina). Dime
dónde quedó y que lo suba al Drive del equipo o lo pase a mi computadora de siempre: ahí la otra sesión
aplica la decisión con las reglas ya escritas.
```
