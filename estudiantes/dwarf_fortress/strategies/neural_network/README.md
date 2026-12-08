# Estrategia neuronal supervisada

## Objetivo

Implementar una política independiente basada en una red neuronal para seleccionar acciones de producción y administración de recursos que favorezcan la supervivencia de la fortaleza.

La política utiliza únicamente las observaciones públicas proporcionadas por el adaptador portable. No accede al estado interno del simulador durante la inferencia ni modifica sus parámetros mediante aprendizaje en línea.

## Arquitectura

Se utiliza un perceptrón multicapa (MLP) con 3,397 parámetros entrenables:

- Capa de entrada: 17 características.
- Primera capa oculta: 64 neuronas con activación ReLU.
- Segunda capa oculta: 32 neuronas con activación ReLU.
- Capa de salida: cinco neuronas con activación lineal.

Cada salida corresponde a una acción:

- `WAIT`
- `BREW_1`
- `BREW_2`
- `MAKE_BARREL_1`
- `MAKE_BARREL_2`

Las entradas representan información observable sobre población, inventarios, bebidas, recipientes, tiempo y capacidades del adaptador. Se incluyen indicadores explícitos para distinguir información faltante.

La normalización se ajusta exclusivamente con los datos de entrenamiento.

## Metodología de aprendizaje

Se desarrollaron tres versiones de la estrategia:

### V1: predicción de supervivencia futura

Se generaron 300 episodios mediante políticas exploratorias estocásticas. Cada ejemplo recibió una etiqueta correspondiente a los días restantes de supervivencia observados después de ejecutar la acción.

Se obtuvieron 22,612 ejemplos.

La principal limitación de este enfoque es que la supervivencia observada depende tanto de la acción inicial como de las decisiones posteriores.

### V2: evaluación contrafactual

Para distinguir el efecto de las acciones, se generaron 60 episodios distribuidos equitativamente entre tres escenarios.

Se seleccionaron cinco estados por episodio. Desde cada estado se evaluaron las cinco acciones disponibles mediante tres simulaciones por acción, utilizando una política de continuación estocástica fija y semillas comunes entre las alternativas.

En total:

- 300 estados.
- 4,500 simulaciones contrafactuales.
- 1,500 ejemplos.
- 1,125 ejemplos de entrenamiento.
- 375 ejemplos de validación interna.

En 235 de los 300 estados, las cinco acciones recibieron etiquetas iguales. Los 65 estados restantes aportaron información para distinguir entre decisiones.

### V3: aprendizaje de ventajas relativas

Se reutilizaron las simulaciones contrafactuales de v2. Para cada acción se transformó su etiqueta mediante:

`A(s,a) = 0.5 + 0.5 * (Q(s,a) - promedio_b Q(s,b))`

Donde `Q(s,a)` representa la supervivencia futura normalizada estimada para una acción, condicionada a la política de continuación.

Esta transformación conserva el orden de preferencia de las acciones dentro de cada estado y permite que el entrenamiento se concentre en sus diferencias relativas.

La red se entrenó mediante aprendizaje supervisado, utilizando Adam y error cuadrático medio sobre la salida correspondiente a cada acción observada.

No se utilizaron actualizaciones de Bellman ni aprendizaje por refuerzo en línea.

## Control operativo de órdenes

La versión seleccionada incorpora un mecanismo de control de órdenes para evitar solicitudes excesivas.

La acción principal se selecciona mediante el máximo valor predicho por la red, considerando las capacidades del adaptador.

Cuando una orden productiva excede los límites operativos, se pospone mediante `WAIT`. Este mecanismo no sustituye la decisión neuronal por una política heurística de producción.

Parámetros utilizados:

- Máximo estimado de órdenes pendientes por tipo: 2.
- Máximo estimado de órdenes pendientes totales: 4.
- Vigencia de la estimación: 14 decisiones.

Cuando las órdenes pendientes no son observables, la política mantiene una estimación interna. Por lo tanto, estos límites no constituyen una garantía estricta sobre la cola real.

El lector también acepta las órdenes crudas del adaptador DFHack: interpreta
`CustomReaction` con reacción `BREW_DRINK_FROM_PLANT` como `BREW`, y
`MakeBarrel` como `MAKE_BARREL`. La cantidad pendiente se toma de
`amount_left`, por lo que una orden parcialmente completada no vuelve a contar
su cantidad original. Una lista vacía representa una cola conocida sin órdenes;
`null` representa una cola desconocida. Las demás órdenes DFHack se ignoran.

## Instalación

Desde `estudiantes/dwarf_fortress/`, configurar el entorno:

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = "$PWD;$PWD\simulator"
```

El entorno experimental utilizó Python 3.12, NumPy 1.26.4 y PyTorch 2.15.0+cpu.

```powershell
py -3.12 -m pip install numpy==1.26.4
py -3.12 -m pip install torch==2.15.0+cpu --index-url https://download.pytorch.org/whl/cpu
```

## Ejecutar la estrategia seleccionada

Punto de entrada:

```text
strategies.neural_network.policy:OrderControlledNeuralNetworkPolicy
```

Modelo seleccionado:

```text
modelos/neural_network/mlp_v3_relative.pt
```

Normalización:

```text
modelos/neural_network/normalization_v3_relative.json
```

Ejemplo de instanciación:

```python
from strategies.neural_network.policy import (
    OrderControlledNeuralNetworkPolicy,
)

policy = OrderControlledNeuralNetworkPolicy(
    model_path="modelos/neural_network/mlp_v3_relative.pt",
    normalization_path="modelos/neural_network/normalization_v3_relative.json",
)
```

Ejemplo de integración con el simulador:

```powershell
py -3.12 -B -m strategies.neural_network.example
```

Los pesos entrenados y la normalización se mantienen localmente en `modelos/`. No se incluyen en Git. Pueden obtenerse mediante el procedimiento de reproducción o mediante una copia de los archivos entrenados.

## Reproducción del modelo seleccionado

### Generación contrafactual

```powershell
py -3.12 -B -m strategies.neural_network.generate_v2 `
  --episodes 60 `
  --states-per-episode 5 `
  --rollouts-per-action 3 `
  --horizon-days 168 `
  --seed 20261205 `
  --output datos/neural_network/dataset_v2_60.jsonl.gz
```

La generación original tardó aproximadamente 35 minutos y 37 segundos en CPU.

### Transformación de etiquetas

```powershell
py -3.12 -B -m strategies.neural_network.generate_v3 `
  --source datos/neural_network/dataset_v2_60.jsonl.gz `
  --output datos/neural_network/dataset_v3_relative.jsonl.gz
```

### Entrenamiento

```powershell
py -3.12 -B -m strategies.neural_network.train `
  --dataset datos/neural_network/dataset_v3_relative.jsonl.gz `
  --model-output modelos/neural_network/mlp_v3_relative.pt `
  --normalization-output modelos/neural_network/normalization_v3_relative.json `
  --history-output modelos/neural_network/training_history_v3_relative.json `
  --learning-rate 0.001 `
  --batch-size 128 `
  --max-epochs 100 `
  --patience 15 `
  --seed 20261205
```

El entrenamiento original completó 100 épocas. El modelo seleccionado corresponde a la época 98, con un MSE de validación interna de 0.00041583.

## Resultados experimentales

### Comparación de versiones en validación oficial

Se utilizaron doce combinaciones de escenario y semilla, con un horizonte de 168 días.

| Estrategia | Supervivencia media (días) | Episodios de 168 días |
|---|---:|---:|
| WAIT | 37.17 | 0/12 |
| Neuronal v1 | 37.17 | 0/12 |
| Neuronal v2 | 72.67 | 4/12 |
| Neuronal v3 | 72.67 | 4/12 |
| Heurística v1 | 120.25 | 8/12 |
| Política de umbrales | 123.00 | 8/12 |

Las versiones neuronales de esta tabla se evaluaron sin control de órdenes.

La generación contrafactual permitió mejorar la supervivencia media respecto a v1 en un 95.5%. La transformación de etiquetas relativas no produjo una mejora adicional en supervivencia.

### Comparación con control de órdenes

Evaluación realizada sobre doce combinaciones de desarrollo:

| Métrica | V2 controlada | V3 controlada |
|---|---:|---:|
| Supervivencia media | 72.17 | 72.17 |
| Episodios de 168 días | 4/12 | 4/12 |
| Acciones rechazadas | 0 | 0 |
| Órdenes pendientes finales (total) | 97 | 93 |
| Bebidas producidas (total) | 605 | 745 |

Se seleccionó la v3 controlada porque conserva la supervivencia de v2, produce más bebidas y deja ligeramente menos órdenes pendientes.

### Evaluación de la versión seleccionada

```powershell
py -3.12 -B -m strategies.neural_network.diagnose_order_control `
  --model modelos/neural_network/mlp_v3_relative.pt `
  --normalization modelos/neural_network/normalization_v3_relative.json `
  --policies controlled `
  --scenarios scarce_drinks container_shortage combined_scarcity `
  --horizon-days 168 `
  --max-pending-per-kind 2 `
  --max-pending-total 4 `
  --estimate-ttl-decisions 14 `
  --output datos/neural_network/order_control_v3_relative.json
```

## Pruebas

```powershell
py -3.12 -B -m unittest strategies.neural_network.test_neural_network -v
```

La ejecución local completó satisfactoriamente las nueve pruebas unitarias y de integración.

## Limitaciones

- La red no aprendió una política eficaz para el escenario de escasez de bebidas.
- Una proporción considerable de los estados contrafactuales no permite distinguir entre acciones mediante las etiquetas obtenidas.
- Las etiquetas dependen de la política de continuación y no representan valores óptimos.
- La supervivencia está censurada por el horizonte de 168 días.
- El control de órdenes depende parcialmente de estimaciones cuando el adaptador no proporciona información sobre la cola.
- Las semillas de validación oficial se consultaron durante el desarrollo y no constituyen una evaluación final independiente.
- Las semillas reservadas para la prueba final permanecen sin utilizar.
- La ejecución de órdenes en el videojuego real depende de las capacidades del adaptador. Los resultados presentados corresponden al simulador.
