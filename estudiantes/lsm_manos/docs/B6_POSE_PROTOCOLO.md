# B6: veto de reposo con muñeca del cuerpo

Regla fijada el 2026-12-09 antes de ejecutar este candidato sobre la captura.
La hipótesis es que perder una mano mientras sigue levantada puede cerrar
una seña y permitir que su reaparición se cuente como otra.

Si falta una mano pero la muñeca correspondiente de Pose está dentro de la
imagen con visibilidad de al menos 0.5, su altura puede vetar el reposo.
Se usa el mismo umbral de bajada de producción. Una muñeca del cuerpo no
inicia una seña ni inventa puntos de mano para la red. Sin muñeca fiable,
se mantiene el comportamiento actual. No se modifica MAXIMO ni B11.
El veto también se aplica a la espera de reposo de B11.

El 0.5 y el requisito de estar dentro de la imagen proceden de la regla de
visibilidad existente en `web/manos.js`, no de una búsqueda en esta captura.
Se compara una única regla, sin barrer duraciones ni alturas.

Evaluación: la misma captura p1, el mismo P9 y los parámetros `actual` del
comparador frente a `resultados/b6_p1_p9_actual_20261209.json`. Reportar
omisiones individuales, extras, parejas con cantidad incorrecta, intentos
abiertos, costo y secuencias exactas. No basta con bajar las salidas totales:
no debe aumentar las omisiones, las parejas incorrectas ni los intentos abiertos,
y debe reducir el costo. Pasar esta regla solo justificaría confirmación nueva
con límites anotados y otras personas, no adopción en producción ni cierre B6.
La captura ya fue usada en desarrollo; este ensayo es exploratorio.
