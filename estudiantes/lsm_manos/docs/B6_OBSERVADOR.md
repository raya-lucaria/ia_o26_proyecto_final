# B6: capturar límites observados y revisar el archivo

Abrir `http://localhost:8000/web/b6.html` con el servidor local encendido.
La página solo requiere los detectores de manos y cuerpo; no usa
`palabras.json`, no adapta la red y no guarda video.

1. La persona que seña usa su alias estable, por ejemplo p1. No usar p4,
   uaemex-10 ni uaemex-11: están reservadas para la prueba final.
2. Si hay otra persona para observar, activar «Otra persona observará y marcará
   las señas» y escribir un alias como obs1, sin nombre real. Si se graba solo,
   dejarlo apagado: esa captura no tendrá límites humanos observados.
3. Encender la cámara e iniciar el intento. Mantener dos segundos con las manos
   abajo. El observador pulsa «Marcar límite observado» al inicio y al fin de
   cada seña, siguiendo el texto «Siguiente». En parejas marca cuatro eventos:
   inicio y fin de la primera, inicio y fin de la segunda.
4. Si se pulsa por error, «Anular última marca» permite corregirla y conserva
   la marca anulada en el JSON. No borra puntos ni elimina el intento.
5. Dejar dos segundos de reposo después de la última seña y terminar el intento.
   La página muestra avisos si faltan marcas o margen de tiempo; permite guardar
   el intento fallido. No repetirlo para quedarse solo con los que salieron bien.
6. Completar el plan y descargar. Guardar en `datos/evaluaciones/B6/` y compartir
   en el Drive privado del equipo. Los originales no van al repo.

Las marcas usan el mismo reloj que los cuadros (`performance.now()`, ms).
Tienen el retraso de la reacción del observador. Su presencia no demuestra
independencia, exactitud temporal ni corrección lingüística; no las tratar como
una referencia perfecta. Un intervalo sin detecciones no demuestra reposo físico.

## Revisión sin modelo

```bash
node herramientas/revisar_captura_b6.mjs \
  datos/evaluaciones/B6/archivo.json > resultados/b6_revision_nueva.json
```

El informe registra la huella original y las del código, errores por intento,
marcas incompletas, márgenes menores de dos segundos, huecos entre cuadros
mayores de 250 ms y segmentos abiertos en producción y en el candidato de
200 ms. Los 250 ms solo señalan huecos para inspección: no son un criterio
de aceptación del segmentador. Los márgenes miden tiempo entre marcas y
captura; no certifican que las manos estuvieran abajo.

Se conserva una fila por intento, incluso si no se puede reproducir por reloj
o puntos inválidos. En ese caso el comando devuelve código 1 y aun así escribe
el reporte por la redirección. Los avisos por sí solos no producen ese código.
Una captura reservada o un contenedor incompatible se rechazan antes del análisis.
No se rellenan, recortan ni descartan cuadros, ni se calculan aciertos de la red.

La captura antigua de p1 se revisó en
`resultados/b6_p1_calidad_20261209.json`: sus 20 intentos son reproducibles,
los 20 carecen de límites observados, producción deja tres segmentos abiertos
y el candidato deja cuatro. No se añadieron marcas retroactivas. El archivo
sirve para diagnóstico, sin convertirlo en una confirmación independiente.
Estas herramientas preparan la comprobación: B6 sigue abierta.
