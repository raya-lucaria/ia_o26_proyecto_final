# B6: persistencia de la ausencia de ambas manos

Regla fijada el 2026-12-09 antes de ejecutar este candidato en p1, después
del resultado negativo del veto de Pose. Ese primer ensayo solo vetó 22 cuadros
y no redujo los conteos. No son comparaciones independientes.

Hipótesis: cinco cuadros sin detección pueden ser una pérdida breve en cámaras
rápidas. El candidato exige 200 ms consecutivos sin ambas manos antes de
empezar a contar el reposo habitual. Es una tolerancia corta fijada como
decisión de latencia, no una duración estimada de estas señas. No se prueban
otras duraciones para elegir la mejor en esta captura.

Si se ve alguna mano, se vuelve a usar la altura y se reinicia la espera de
ausencia. No se rellenan puntos ni se cambian inicio, clasificación, MAXIMO o
B11. Requiere reloj finito creciente. No altera la página de producción.

Se usa el mismo comparador, modelo P9 y captura de 20 intentos. Solo justifica
confirmación nueva si reduce el costo sin aumentar omisiones individuales,
parejas con cantidad incorrecta ni intentos abiertos. Reportar también las
secuencias exactas: menos cortes no prueba mejores límites ni reconocimiento.
No cierra B6 ni reemplaza la evaluación con otras personas.
