# Bitácora

Una fila por entrada. La evidencia es un link (https://…) o un archivo de esta carpeta
(por ejemplo `evidencia/2026-11-20-prueba.png`). Sin evidencia, la fila no cuenta.
Lo que ya queda en GitHub (commits, PRs, issues) no hace falta copiarlo aquí.
No subas caras ni datos personales: el repo es público.

| fecha | login | qué hice | evidencia |
|---|---|---|---|
| 2026-11-29 | Samirsigno | Primera corrida del bot genético (S41, 400 generaciones) | https://github.com/ozycepeda/GangFight/pull/8 |
| 2026-11-29 | israSanchezFal | Probé el juego completo antes de integrarlo: prueba de humo del simulador, pruebas de reglas, controles de mando y MiniZero en física real | [PR #2](https://github.com/ozycepeda/GangFight/pull/2) |
| 2026-11-30 | israSanchezFal | Medí fps y tiempo de carga de los nueve escenarios: de 120 fps (Trajineras) a 191 (Plataforma), con cargas de 2,1 a 4,0 s | [PR #3](https://github.com/ozycepeda/GangFight/pull/3) |
| 2026-12-02 | israSanchezFal | Probé el juego en red con dos copias en la misma Mac: las posiciones de los luchadores coincidieron en cada paso comparado; después de integrar main, 43 pasos en la azotea sin diferencias | [PR #10](https://github.com/ozycepeda/GangFight/pull/10) |
| 2026-12-02 | israSanchezFal | Corrí 24 partidas de 4 CPU en los 8 escenarios con 3 semillas: 151 rondas sin luchadores atorados ni errores | [PR #11](https://github.com/ozycepeda/GangFight/pull/11) |
| 2026-12-02 | israSanchezFal | Probé un DualSense y un Xbox virtuales con un guion que entra, pausa, desconecta y reconecta mandos, y revisé las capturas de cada pantalla | [PR #12](https://github.com/ozycepeda/GangFight/pull/12) |
| 2026-12-02 | israSanchezFal | Corrí demos de 4 CPU en los 9 escenarios con las semillas 1 a 3: 181 rondas sin tiempos agotados ni excepciones | [PR #15](https://github.com/ozycepeda/GangFight/pull/15) |
| 2026-12-04 | israSanchezFal | Entrené las fases 1 a 6 de Jaguar (PPO con autojuego y LoRA) en un simulador propio de unas 37.000 decisiones por segundo: 257.859.604 decisiones en 4 h 29 min | [docs/Jaguar.md](https://github.com/ozycepeda/GangFight/blob/20752cf0fccc88e238cf9e8797f706a79063cd60/docs/Jaguar.md) |
| 2026-12-05 | israSanchezFal | Entrené las fases 7 a 10 de Jaguar con los luchadores de masa, hasta 444.448.239 decisiones (2 h 55 min más); la fase 11 no se publicó porque la hacía más fácil de explotar | [registro de entrenamientos](https://github.com/ozycepeda/GangFight/blob/20752cf0fccc88e238cf9e8797f706a79063cd60/entrenamientos.md) |
| 2026-12-05 | israSanchezFal | Barrí 72 corridas de la prueba de física de pelea para ajustar los brazos sueltos de los luchadores de masa | [PR #18](https://github.com/ozycepeda/GangFight/pull/18) |
| 2026-12-05 | israSanchezFal | Corrí un torneo de 8.640 rondas para ordenar las redes de la más fuerte a la más débil, e inventarié los archivos de redes: 248, de los que solo 145 son distintos | [docs/Redes.md](https://github.com/ozycepeda/GangFight/blob/20752cf0fccc88e238cf9e8797f706a79063cd60/docs/Redes.md) |
| 2026-12-06 | israSanchezFal | Prueba final de Jaguar fase 10 con una semilla nueva (9601): ganó 97,5 % de 12.600 rondas contra 14 rivales en los 9 escenarios | [prueba-final.txt](https://github.com/ozycepeda/GangFight/blob/20752cf0fccc88e238cf9e8797f706a79063cd60/training/dojo/resultados/prueba-final.txt) |
| 2026-12-06 | israSanchezFal | Medí el volumen del lobby grabándolo con y sin música: −26,3 LUFS con el piano y unos −30 sin él | [PR #20](https://github.com/ozycepeda/GangFight/pull/20) |
| 2026-12-06 | israSanchezFal | Probé Jaguar dentro del juego con su ONNX: 89 de 90 rondas contra la CPU difícil y 30 de 36 sola contra tres | [PR #23](https://github.com/ozycepeda/GangFight/pull/23) |
| 2026-12-07 | Samirsigno | Entrenamiento S47 con fitness v6 y lanzamiento de la CPU difícil (320 generaciones, toda la noche) | https://github.com/ozycepeda/GangFight/pull/31 |
| 2026-12-07 | israSanchezFal | Medí cuánto cuesta precargar los nueve escenarios para la portada: el juego abre unos 4 s después y usa 2,4 GB en vez de 1,0 GB; sin precargar, el primer cambio a cada escenario se detenía de 1 a 2,6 s | [PR #24](https://github.com/ozycepeda/GangFight/pull/24) |
| 2026-12-08 | israSanchezFal | Publiqué la versión web para la demo y la medí en Chrome: 74,9 MB de descarga, portada en 15,8 s sin caché y 9,3 s con caché, y 60 fps en plataforma, coliseo y volcán (el coliseo iba a 11 fps) | [PR #26](https://github.com/ozycepeda/GangFight/pull/26) |
| 2026-12-09 | Samirsigno | Probé la imagen de Docker: el juego abre y se juega en http://localhost:8000 | https://israsanchezfal.github.io/gangfight-web/ |
