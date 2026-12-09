# Cuatro focos · laboratorio local

El laboratorio usa una red Docker interna sin puertos publicados. Tiene una entrada HTTP, un servidor web, una réplica y un servicio de archivos. Los nodos almacenan su estado en SQLite durante la vida del contenedor. El orquestador es el servicio que se conecta tanto a la arena como al laboratorio.

Con el modo GPU configurado, ejecuta desde la raíz:

```bash
docker compose -f compose.yaml -f compose.gpu.yaml -f compose.laboratorio.yaml up -d --wait lab-entrada lab-archivos
docker compose -f compose.yaml -f compose.gpu.yaml -f compose.laboratorio.yaml run --build --rm --no-deps orquestador python -m orquestador.red jugar
```

El orquestador comprueba el portal y los archivos por HTTP real al inicio y al final. Cuando Qwen elige aislar el web, el árbitro retira ese nodo de servicio y exige que el portal siga respondiendo a través de la réplica. Al terminar restaura el primario. La alerta IDS y los otros focos se reproducen como telemetría sintética. Las otras acciones se evalúan con los oráculos del escenario.

El árbitro abre una ventana de 20 segundos. Los focos aparecen a los 0, 2, 4 y 6 segundos. El registro encadenado conserva la apertura, las entradas y el cierre. La evidencia de ejecución está en evidencia/2026-12-03-laboratorio-reloj.txt.
