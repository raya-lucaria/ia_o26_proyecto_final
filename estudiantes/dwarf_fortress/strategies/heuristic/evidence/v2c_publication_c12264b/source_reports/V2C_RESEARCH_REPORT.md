# Investigación V2C consolidada

Estado: `complete`. Smoke test: `False`.

## Integridad de la optimización

Se verificaron 3200 episodios, 200 configuraciones completas, 0 duplicados lógicos y 108 configuraciones con 16/16 horizontes. V2C original ocupa la posición 68.

## Ejecución

Trayectorias físicas: 800; registros lógicos: 1040; fases completas: A, B, C, D.

Selecciones: `{"A_top_three": ["cfg_9038ea8ed0d9", "cfg_3ebbb61fe303", "cfg_41046c8b9cc6"], "B_best": "cfg_9038ea8ed0d9"}`.

## Interpretación

V1 uses portable observations and WAIT/BREW/MAKE_BARREL; V2C uses extended simulator observations and adds food/resource/infrastructure actions. Differences are not purely scoring effects.

Las tablas, comparaciones pareadas y causas de muerte están en este directorio. Los hitos menores de B son prefijos exactos de la trayectoria de 3360 días, no simulaciones independientes.
