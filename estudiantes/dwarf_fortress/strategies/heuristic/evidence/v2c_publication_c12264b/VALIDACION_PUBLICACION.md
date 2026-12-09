# Validación de publicación

Verificación realizada el 7 de diciembre de 2026, sin ejecutar episodios nuevos.

## Integridad de la evidencia

- El constructor reprodujo 4684 registros experimentales.
- Esos registros representan 4444 trayectorias físicas.
- El desglose fue 84 pilotos, 3200 de optimización, 240 de generalización,
  360 de sostenibilidad derivados de 120 trayectorias, 200 de ablación, 240 de
  robustez y 360 de evaluación final.
- `MANIFEST.json` registra tamaño y SHA-256 de todos los archivos del paquete,
  salvo el propio manifiesto y su archivo lateral.
- `MANIFEST.sha256` permite comprobar el manifiesto.
- Los identificadores lógicos son únicos en cada conjunto: 84, 3200, 240,
  360, 200, 240 y 360 identificadores distintos, respectivamente; también son
  únicos los identificadores de las 200 configuraciones.

## Pruebas

Se ejecutaron 82 pruebas unitarias pertinentes de V1, V2A/V2B, V2C,
optimización, escritura atómica, investigación y evaluación final:

```text
Ran 82 tests in 4.193s
OK
```

La prueba de humo del constructor produjo exactamente 4684 registros y 4444
trayectorias antes de generar la carpeta pública.

## Límites y archivos prohibidos

El validador oficial se ejecutó con Python 3.12 y salida UTF-8:

```powershell
$env:PYTHONIOENCODING = "utf-8"
py -3.12 herramientas/revisar.py estudiantes/dwarf_fortress
```

Resultado: `Todo en orden`. El único aviso no bloqueante indica que el equipo
tiene tres personas. El proyecto versionable contiene 409 archivos y
16 696 487 bytes (15.923 MiB); ningún archivo supera 5 MiB y el total está por
debajo de 50 MiB. El paquete no contiene carpetas de entornos, cachés,
`node_modules`, secretos ni otros nombres prohibidos por el validador.

La exportación opcional de un resumen XLSX no se incluyó porque el servicio de
exportación no estuvo disponible. Los CSV y Markdown del paquete contienen la
misma información verificable y los CSV por episodio son la evidencia
autoritativa.
