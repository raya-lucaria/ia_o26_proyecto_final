# B8: arranque de Docker sin modelos preparados

Verificación de Bernardo (`Berny-mk`), 2026-12-07, sobre `main` en `635722b`.
La implementación ya estaba integrada mediante el PR #38.

Se exportó el contenido versionado con `git archive origin/main` a una carpeta
temporal, sin `.venv`, datos ni modelos locales. Docker Engine: 29.1.3.

```sh
docker compose -p lsm-b8-verificacion build
docker compose -p lsm-b8-verificacion run -d --name lsm-b8-check --publish 127.0.0.1:18088:8000 app
```

Se usó el servicio `app` de Compose y un puerto alternativo para aislar la prueba.
No se ejecutó `make modelos`. Al iniciar, el servidor descargó los cinco modelos
de la demo pública y comprobó tamaños y SHA-256 con `lsm.descargar_modelos`.
Una segunda verificación dentro del contenedor confirmó las cinco huellas.

| Recurso | HTTP |
|---|---|
| `/web/` | 200 |
| `/modelos/palabras.json` | 200 |
| `/modelos/pesos.json` | 200 |
| `/modelos/animaciones.json` | 200 |
| `/modelos/hand_landmarker.task` | 200 |
| `/modelos/pose_landmarker_full.task` | 200 |

`pytest -q tests/test_main.py`: **1 passed**. Comprueba descarga solo de archivos
faltantes, conservación del modelo existente, redirección raíz y respuesta de la página.

Resultado: B8 comprobada. El primer arranque requiere internet para descargar los
modelos. Esta prueba verifica el servidor y sus recursos; la cámara real se evalúa en B6.
