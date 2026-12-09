# Bitácora

Una fila por entrada. La evidencia es un link (https://…) o un archivo de esta carpeta
(por ejemplo `evidencia/2026-11-20-prueba.png`). Sin evidencia, la fila no cuenta.
Lo que ya queda en GitHub (commits, PRs, issues) no hace falta copiarlo aquí.
No subas caras ni datos personales: el repo es público.

| fecha | login | qué hice | evidencia |
|---|---|---|---|
| 2026-12-03 | Typhoid183 | Comprobé el motor Docker y los recursos del host. | evidencia/2026-12-03-preflight.txt |
| 2026-12-03 | Typhoid183 | Ejecuté las siete pruebas de aislamiento dentro de la arena. | evidencia/2026-12-03-verificar.txt |
| 2026-12-03 | Typhoid183 | Ejecuté las pruebas del escenario, los oráculos y la cadena de eventos. | evidencia/2026-12-03-test.txt |
| 2026-12-03 | Typhoid183 | Validé los tres escenarios. | evidencia/2026-12-03-escenarios.txt |
| 2026-12-03 | Typhoid183 | Verifiqué la respuesta de los alias red y blue con Qwen local. | evidencia/2026-12-03-humo.txt |
| 2026-12-03 | Typhoid183 | Ejecuté y verifiqué la cadena SHA-256 de la partida 1v1. | evidencia/2026-12-03-1v1_basico.txt |
| 2026-12-03 | Typhoid183 | Ejecuté y verifiqué la cadena SHA-256 de la partida 3v1. | evidencia/2026-12-03-3v1_enjambre.txt |
| 2026-12-03 | Typhoid183 | Ejecuté cuatro focos concurrentes con tres defensores Qwen y verifiqué la cadena. | evidencia/2026-12-03-cuatro-focos.txt |
| 2026-12-03 | Typhoid183 | Verifiqué en Docker la retirada del primario y la continuidad HTTP desde la réplica. | evidencia/2026-12-03-laboratorio.txt |
| 2026-12-03 | Typhoid183 | Ejecuté ambos Qwen en CTF de notas con capturas HTTP y árbitro. | evidencia/2026-12-03-ad-075313d5c33542a08be79acb7319c7a1.json |
| 2026-12-07 | Typhoid183 | Probé el portal y el inventario, la interrupción HTTP al rival, el parche defensivo 403 y la restauración de ambos servicios. | evidencia/2026-12-07-attack-defense-http.txt |
| 2026-12-08 | armando-ibarraran | Diseñé la Propuesta A 3.0 (cuatro escenarios, reproductor, en vivo, agentes) y la validé con pruebas de comprensión a ciegas sobre capturas. | evidencia/2026-12-08-maqueta-3-comprension.md |
| 2026-12-08 | armando-ibarraran | Probé a mano el modo en vivo por SSE (con una partida simulada a partir de la evidencia 075313d5), el 409 de cadena alterada, la partida abandonada y los agentes por API. | evidencia/2026-12-08-en-vivo-sse.txt |
| 2026-12-08 | armando-ibarraran | Probé a mano el lanzador desde la GUI con el modelo simulado: mesa y focos de punta a punta, attack-defense sin overlay (503), configs inválidas (422) y sin salida a internet. | evidencia/2026-12-08-lanzador-e2e.txt |
| 2026-12-09 | F-Retama | Ejecuté en Docker una partida baseline con las reglas asimétricas ad-3.0 (rojo ataca, azul defiende un solo objetivo) y verifiqué su cadena de eventos. | evidencia/2026-12-09-ad3-baseline-6d998123781e43ae84e587297cea0667.json |
| 2026-12-09 | F-Retama | Ejecuté en Docker una partida ad-3.0 con los runtimes reales y el modelo simulado (preset rojo_metodico__azul_preventivo): las acciones se registran en vivo y en su orden real. | evidencia/2026-12-09-ad3-mock-923e61fc3a0d451294bc437770059633.json |
| 2026-12-09 | F-Retama | Ejecuté en Docker una partida ad-3.0 en nivel de pista 0 con el modelo simulado: rojo descubrió el registro real en el inventario sin pistas y el árbitro registró la defensa de azul en orden. | evidencia/2026-12-09-ad3-mock-nivel0-f7f3dbe097e144cc8f5e06e5626607e5.json |
| 2026-12-09 | F-Retama | Ejecuté en Docker, con el modelo simulado, el duelo y los dos controles con un rol pasivo del paso 5, y calculé sus métricas de conducta por ronda. | evidencia/2026-12-09-ad3-mock-paso5-control_rojo_metodico__azul_pasivo-290c14cc68794cb4b5ad7ae3cdbcdda7.json |
| 2026-12-09 | F-Retama | Ejecuté en Docker, con el modelo simulado, partidas con parche fino, parche torpe y baseline (paso 6): el parche torpe le costó a azul 7 de 8 checks por lectura_bloqueada. | evidencia/2026-12-09-ad3-mock-paso6-rojo_metodico__azul_reactivo-ce59ebcd11c74b0bbf283599ce298a2f.json |
| 2026-12-09 | F-Retama | Ejecuté en Docker, con el modelo simulado, una partida con plan y razonamiento activos en nivel de pista 0 (paso 4) y verifiqué que ninguna bandera llega a los eventos. | evidencia/2026-12-09-ad3-mock-paso4-razonamiento-nivel0-017dd52ecd984c06ac46ce88d7bac021.json |
| 2026-12-09 | F-Retama | Probé el lote escalonado (scripts/lote_ad.py y analizar_lote.py) con el modelo simulado: T0 y T1 completos, reanudación sin repetir corridas y tabla de resultados por condición. | evidencia/lote-mock/resultados.md |
| 2026-12-09 | Typhoid183 | Corrí en GPU el nivel T0 del lote attack-defense con Qwen3-4B; 8 corridas completadas y criterios mínimos revisados. | evidencia/lote/resultados.md |
| 2026-12-09 | Typhoid183 | Corrí en GPU el nivel T1 (pistas 0 y 1); 6 corridas completadas. | evidencia/lote/resultados.md |
| 2026-12-09 | Typhoid183 | Corrí en GPU el nivel T2 (razonamiento, pista 2); 3 corridas completadas. | evidencia/lote/resultados.md |
| 2026-12-09 | Typhoid183 | Corrí en GPU el nivel T3 (comparación de estrategias, pista 2); 6 corridas completadas. | evidencia/lote/resultados.md |
