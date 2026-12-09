# Arquitectura

La red interna `arena` contiene el orquestador, NATS, la entrada de LiteLLM y OpenTelemetry. La red interna `models` contiene el proveedor de modelos y la base de LiteLLM. Los alias `red` y `blue` comparten un proveedor. El arranque base usa un sustituto de desarrollo y el archivo Compose de GPU usa Ollama con un montaje de solo lectura.

Prometheus y Grafana se conectan por la red interna `obs`. Los únicos puertos publicados son los de Grafana y el panel y se limitan al enlace configurado. El panel lee el volumen de resultados en modo solo lectura. Netlify publica la exportación estática de estado, escenarios y reportes.
