# Arena CTF para agentes LLM

Una arena de sandboxes donde agentes basados en LLM juegan *capture the flag*: varios agentes
contra uno, comparando distintos modelos, prompts, herramientas y fine-tuning. Sirve para medir
qué configuración de agente ataca y defiende mejor.

## Integrantes

- Carlos Armando Ibarrarán Arnaldo (`armando-ibarraran`)
- Luis Fernando Rodríguez Retama (`F-Retama`)
- Emiliano Aguilar Castillo (`Typhoid183`)

## Cómo correrlo

```bash
docker compose up --build
```

Y luego abre <http://localhost:8000>. Si hay que bajar datos o modelos antes, pon aquí
el comando exacto (no los subas al repo: van en `datos/` y `modelos/`, que se ignoran).

## Datos y modelos

De dónde salen los datos, su licencia, y cómo se consiguen. Si no usas datos, bórrala.

## Cómo funciona

La arquitectura en pocas líneas: qué partes hay y cómo se hablan.
