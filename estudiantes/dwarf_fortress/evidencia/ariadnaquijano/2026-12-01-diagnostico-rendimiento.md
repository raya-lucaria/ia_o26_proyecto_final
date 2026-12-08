# Diagnóstico de rendimiento de Dwarf Fortress

**Fecha de la actividad:** 1 de diciembre de 2026

**Usuario:** ariadnaquijano

## Objetivo

Investigar los problemas de rendimiento del videojuego en
mi computadora e identificar posibles ajustes que permitieran
utilizarlo con mayor fluidez para el desarrollo del proyecto.

## 1. Revisión de los recursos del equipo

Consulté el Administrador de tareas de Windows para revisar
las características del equipo y el consumo de memoria RAM,
CPU y GPU.

El equipo cuenta con 16 GB de memoria RAM, almacenamiento
SSD y una tarjeta gráfica NVIDIA GeForce MX250.

Durante una de las observaciones, el consumo general de
memoria RAM alcanzó el 75 %.

### Evidencia 1. Consumo de memoria

![Consumo de memoria](2026-12-01-rendimiento-memoria.png)

También revisé el consumo de recursos de las aplicaciones
en ejecución, incluyendo Dwarf Fortress.

### Evidencia 2. Procesos en ejecución

![Procesos en ejecución](2026-12-01-rendimiento-procesos.png)

## 2. Ajustes en la configuración del videojuego

Exploré las opciones gráficas del videojuego e intenté
mejorar su rendimiento mediante los siguientes ajustes:

- Reducción del ancho de cuadrícula de 170 a 120.
- Reducción del límite de FPS gráficos de 50 a 30.

### Evidencia 3. Configuración gráfica inicial

![Configuración gráfica](2026-12-01-configuracion-grafica.png)

## 3. Ajustes en Windows

Configuré la preferencia gráfica de Dwarf Fortress en
Windows para utilizar la opción de alto rendimiento.

### Evidencia 4. Preferencia gráfica

![Preferencia de alto rendimiento](2026-12-01-alto-rendimiento.png)

Posteriormente, revisé nuevamente el comportamiento de
la GPU mediante el Administrador de tareas.

### Evidencia 5. Monitorización de la GPU

![Monitorización de la GPU](2026-12-01-rendimiento-gpu.png)

## Resultados

Los ajustes realizados no resolvieron satisfactoriamente
los problemas de lentitud del videojuego.

No fue posible establecer con certeza la causa del problema
ni cuantificar una mejora en el rendimiento.

## Alcance y limitaciones

El diagnóstico fue exploratorio y no constituyó una prueba
controlada de rendimiento. No se realizaron mediciones
sistemáticas de FPS antes y después de los ajustes.

La investigación y las modificaciones de configuración
se realizaron con apoyo de ChatGPT.

Este documento reúne retrospectivamente las capturas
obtenidas durante la actividad.