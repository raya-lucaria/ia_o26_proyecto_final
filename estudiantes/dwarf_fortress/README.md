
# Dwarf Fortress: gestión inteligente de inventarios e inversión

## Integrantes

- Ariadna Quijano— @ariadnaquijano
- Alondra Valdivia — @alo54
- Ben Zimbrón — @benbenutoravioli

## Descripción del proyecto

El proyecto consiste en desarrollar un agente de inteligencia artificial capaz de administrar los recursos de una fortaleza dentro del videojuego Dwarf Fortress.

El agente deberá tomar decisiones sobre la producción de alimentos y bebidas, la administración de inventarios y la inversión en infraestructura productiva, considerando restricciones de materiales, tiempo, capacidad de almacenamiento y mano de obra.

El objetivo no es desarrollar un agente que controle la totalidad del videojuego, sino estudiar un problema específico de toma de decisiones secuenciales en un entorno dinámico.

## Aplicación de inteligencia artificial

Se busca representar el problema mediante estados, acciones y una función objetivo que permita evaluar las consecuencias de las decisiones del agente.

Se propone comparar tres estrategias:

- Administración de inventarios mediante umbrales.
- Administración de inventarios con inversión fija en infraestructura.
- Administración de inventarios con decisiones adaptativas de inversión.

El método específico de planificación o aprendizaje se determinará a partir de las pruebas de viabilidad del entorno.

## Evaluación

Se comparará el desempeño de las estrategias bajo condiciones iniciales comparables, considerando las siguientes métricas:

- Disponibilidad de alimentos y bebidas.
- Frecuencia y duración de periodos de escasez.
- Costos de producción e inversión.
- Capacidad productiva.
- Aprovechamiento de los recursos disponibles.

## Herramientas

- Dwarf Fortress Classic 53.17.
- DFHack 53.17-r1.
- Python.
- Git y GitHub.

## Cómo correrlo

El proyecto se encuentra en etapa de desarrollo.

Actualmente se están realizando pruebas de comunicación entre Python y DFHack, lectura del estado de la fortaleza y validación de las mecánicas de producción.

Las instrucciones definitivas de instalación, ejecución y reproducción de los experimentos se incorporarán conforme avance el desarrollo.
